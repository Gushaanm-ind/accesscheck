"""Flask application for the Website Accessibility Checker (RBU-HK-24).

Routes
------
GET  /                 scanner: paste HTML, upload a file, or scan a URL
POST /scan             validate the submission and run the analysis
GET  /report/<id>      score, priority list and explained issues for one scan
POST /report/<id>/fix  apply selected automatic fixes, re-scan the result
GET  /report/<id>/fixed.html  download the auto-fixed HTML
GET  /demo             before/after demonstration using the bundled samples
GET  /sample/<name>    raw sample page, used for the rendered preview
GET  /healthz          liveness probe
"""

import io
import os
import sys
import uuid
from collections import OrderedDict

from flask import (Flask, Response, abort, flash, redirect, render_template, request,
                   send_file, url_for)
from werkzeug.utils import secure_filename

from checker import accessibility, demo, fixer, urlfetch

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MAX_UPLOAD_BYTES = 512 * 1024
MAX_PASTE_CHARS = 400_000
ALLOWED_EXTENSIONS = {".html", ".htm"}
MAX_STORED_RESULTS = 20

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("ACCESSCHECK_SECRET", "accesscheck-local-dev-key")
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES + 128 * 1024

# Results live in memory: this is a single-user teaching tool, not a service
# that needs a database (the brief explicitly lists SQLite as optional).
RESULTS = OrderedDict()


def _remember(scan_id, result):
    RESULTS[scan_id] = result
    while len(RESULTS) > MAX_STORED_RESULTS:
        RESULTS.popitem(last=False)


def _read_submission():
    """Return (payload, error, kind).

    payload = {html, source, title, url_meta}; kind is 'url', 'upload' or 'paste'
    so a rejected submission can re-open the tab the user was working in.
    Priority: a URL if one is typed, then an uploaded file, then the editor text.
    """
    url_input = (request.form.get("url") or "").strip()
    if url_input:
        try:
            page = urlfetch.fetch(url_input)
        except urlfetch.FetchError as exc:
            return None, str(exc), "url"
        title = page["final_url"].split("://", 1)[-1].rstrip("/") or page["final_url"]
        redirected = page["final_url"] != page["requested"]
        source = "URL: {}".format(page["final_url"])
        if redirected:
            source += " (redirected from {})".format(page["requested"])
        page = dict(page, redirected=redirected)
        return {"html": page["html"], "source": source, "title": title,
                "url_meta": page}, None, "url"

    upload = request.files.get("file")
    if upload is not None and upload.filename:
        filename = secure_filename(upload.filename)
        extension = os.path.splitext(filename)[1].lower()
        if extension not in ALLOWED_EXTENSIONS:
            return None, "Only .html or .htm files can be scanned. '{}' is not an HTML file.".format(filename or "that file"), "upload"
        data = upload.read()
        if not data:
            return None, "The uploaded file is empty.", "upload"
        if len(data) > MAX_UPLOAD_BYTES:
            return None, "The file is larger than 512 KB. Trim it, or paste only the markup you need checked.", "upload"
        try:
            html = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            html = data.decode("cp1252", errors="replace")
        if "<" not in html:
            return None, "That file does not look like HTML - no tags were found.", "upload"
        return {"html": html, "source": "Uploaded file: {}".format(filename),
                "title": filename, "url_meta": None}, None, "upload"

    pasted = (request.form.get("html") or "").strip()
    if not pasted:
        return None, "Enter a website address, paste some HTML, or choose an HTML file first.", "paste"
    if len(pasted) > MAX_PASTE_CHARS:
        return None, "The pasted HTML is larger than {} characters.".format(MAX_PASTE_CHARS), "paste"
    if "<" not in pasted:
        return None, "The pasted text does not contain any HTML tags.", "paste"
    return {"html": pasted, "source": "Pasted HTML", "title": "Pasted HTML",
            "url_meta": None}, None, "paste"


def _render_index(error=None, kind="url"):
    """Show the scanner, keeping whatever the user typed so nothing is lost."""
    if error:
        flash(error, "error")
    return render_template(
        "index.html",
        active="scan",
        max_kb=MAX_UPLOAD_BYTES // 1024,
        active_tab=kind,
        url_value=(request.form.get("url") or "").strip(),
        html_value=(request.form.get("html") or ""),
    )


@app.get("/")
def index():
    return render_template("index.html", active="scan", max_kb=MAX_UPLOAD_BYTES // 1024,
                           active_tab="url", url_value="", html_value="")


@app.post("/scan")
def scan():
    submission, error, kind = _read_submission()
    if error:
        return _render_index(error=error, kind=kind)

    result = accessibility.analyze(submission["html"])
    result["source"] = submission["source"]
    result["title"] = submission["title"]
    result["url_meta"] = submission["url_meta"]
    scan_id = uuid.uuid4().hex[:12]
    _remember(scan_id, result)
    return redirect(url_for("report", scan_id=scan_id))


@app.get("/report/<scan_id>")
def report(scan_id):
    result = RESULTS.get(scan_id)
    if result is None:
        flash("That report is no longer in memory. Run a new scan.", "error")
        return redirect(url_for("index"))
    return render_template(
        "results.html", result=result, active="scan", scan_id=scan_id,
        fixable_rules=fixer.fixable_rules(result), review_rules=fixer.REVIEW_REQUIRED,
    )


def _contrast_elements(result):
    return [element for issue in result["issues"] if issue["rule"] == "contrast-text"
            for element in issue["elements"]]


@app.post("/report/<scan_id>/fix")
def apply_fixes(scan_id):
    """Apply the ticked fixes, scan the corrected copy, show and offer it."""
    source = RESULTS.get(scan_id)
    if source is None:
        flash("That report is no longer in memory. Run a new scan.", "error")
        return redirect(url_for("index"))

    requested = request.form.getlist("rule")
    rules = fixer.resolve_rules(source, requested)
    if not rules:
        flash("This report has no automatic fixes to apply.", "error")
        return redirect(url_for("report", scan_id=scan_id))

    fixed_html, applied, examples = fixer.apply_fixes_full(
        source["html"], rules=rules, contrast_elements=_contrast_elements(source)
    )
    if not applied:
        flash("The selected fixes made no changes to this page.", "error")
        return redirect(url_for("report", scan_id=scan_id))

    result = accessibility.analyze(fixed_html)
    result["source"] = "Auto-fixed copy of " + source["source"]
    result["title"] = "Fixed copy of {}".format(source.get("title") or "the previous scan")
    result["url_meta"] = None
    titles = {issue["rule"]: issue["title"] for issue in source["issues"]}
    result["fix_meta"] = {
        "applied": [
            {
                "rule": rule,
                "title": titles.get(rule, rule),
                "count": count,
                "review": rule in fixer.REVIEW_REQUIRED,
                "examples": examples.get(rule, []),
            }
            for rule, count in applied.items()
        ],
        "score_before": source["score"],
        "source": source["source"],
    }

    new_id = uuid.uuid4().hex[:12]
    _remember(new_id, result)
    flash(
        "Applied {} automatic fix{} on {} element{}. Score: {} -> {}.".format(
            len(applied), "" if len(applied) == 1 else "es",
            sum(applied.values()), "" if sum(applied.values()) == 1 else "s",
            source["score"], result["score"],
        )
    )
    return redirect(url_for("report", scan_id=new_id))


@app.get("/report/<scan_id>/fixed.html")
def download_fixed(scan_id):
    """Return the corrected HTML file, applying every available fix."""
    source = RESULTS.get(scan_id)
    if source is None:
        flash("That report is no longer in memory. Run a new scan.", "error")
        return redirect(url_for("index"))

    html = source["html"]
    rules = fixer.resolve_rules(source)
    applied = {}
    if rules:
        html, applied = fixer.apply_fixes(
            html, rules=rules, contrast_elements=_contrast_elements(source)
        )

    return send_file(
        io.BytesIO(html.encode("utf-8")),
        mimetype="text/html",
        as_attachment=True,
        download_name="accesscheck-fixed.html",
        max_age=0,
    )


@app.get("/demo")
def demo_page():
    try:
        payload = demo.comparison()
    except FileNotFoundError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    return render_template("demo.html", demo=payload, active="demo")


@app.get("/sample/<name>")
def sample(name):
    if name not in ("before", "after"):
        abort(404)
    try:
        return Response(demo.read(name), mimetype="text/html")
    except FileNotFoundError:
        abort(404)


@app.get("/healthz")
def healthz():
    return Response("ok", mimetype="text/plain")


@app.errorhandler(413)
def too_large(_error):
    flash("The upload was rejected: files must be 512 KB or smaller.", "error")
    return redirect(url_for("index")), 302


HOST = "127.0.0.1"

# 5000 is avoided on purpose: macOS AirPlay Receiver listens there and answers
# 403 when Flask is stopped, which reads as an application error.
DEFAULT_PORT = 5050


def _as_port(value):
    """Return an int in 1..65535, or None when the value is not a usable port."""
    try:
        port = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return port if 1 <= port <= 65535 else None


def resolve_port(argv=None):
    """Pick the port: --port, then ACCESSCHECK_PORT, then PORT, then the default.

    An explicit flag must be valid and fails loudly. Environment values are
    treated leniently: shells and hosts often export PORT for unrelated reasons
    (this project runs fine alongside a `PORT=0`), so an unusable value is
    reported and skipped instead of stopping the app.
    """
    arguments = list(sys.argv[1:] if argv is None else argv)
    requested = None
    for index, argument in enumerate(arguments):
        if argument in ("--port", "-p") and index + 1 < len(arguments):
            requested = arguments[index + 1]
        elif argument.startswith("--port="):
            requested = argument.split("=", 1)[1]

    if requested is not None:
        port = _as_port(requested)
        if port is None:
            raise SystemExit(
                "Port must be a number between 1 and 65535, got {!r}. Try: python app.py --port 5050"
                .format(requested)
            )
        return port

    for name in ("ACCESSCHECK_PORT", "PORT"):
        raw = os.environ.get(name)
        if raw in (None, ""):
            continue
        port = _as_port(raw)
        if port is not None:
            return port
        print("Ignoring {}={!r}: not a usable port.".format(name, raw), file=sys.stderr)

    return DEFAULT_PORT


if __name__ == "__main__":
    chosen_port = resolve_port()
    print("AccessCheck running on http://{}:{}  (Ctrl+C stops it)".format(HOST, chosen_port))
    app.run(host=HOST, port=chosen_port, debug=False, threaded=True)
