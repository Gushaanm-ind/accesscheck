# AccessCheck - Website Accessibility Checker

College project for **RBU-HK-24 (Open Innovation)**, Rayat Bahra University x Sunstone.
Paste HTML, upload a file **or scan a live URL**, run WCAG 2.2 automated checks, read an
explained and prioritised report, and watch the score rise on a fixed sample page.
Every finding comes with a suggested fix, and the fix can be applied in one click: the app
writes a corrected copy of your HTML, scans it again and lets you download (or copy) the file.
Long reports can be filtered by severity, and every scan reports how long it took.

Built by **Gushaan Mittal**.

> New to the project? Read **[GUIDE.md](GUIDE.md)** - why it exists, who it is for, how to use it,
> how the score works, the logic behind every check, and the design decisions.

## Run it

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium        # one-time, ~140 MB, enables real computed styles
mkdir -p static/vendor             # bundled axe-core is not committed (repo size)
curl -fsSL -o static/vendor/axe.min.js \
  https://cdnjs.cloudflare.com/ajax/libs/axe-core/4.10.2/axe.min.js
python app.py
```

Open <http://127.0.0.1:5050>.

The port is configurable and the default avoids a macOS trap: AirPlay Receiver listens on
port 5000 and answers `403 Forbidden`, which looks like the app is broken.

```bash
python app.py --port 8000        # or: ACCESSCHECK_PORT=8000 python app.py
```

Precedence: `--port`, then `ACCESSCHECK_PORT`, then `PORT`, then `5050`.

Chromium is optional: without it the checker falls back to static CSS resolution for
colour contrast and says so in the report instead of inventing ratios.

## The five challenge items

| # | Requirement | Where it lives |
|---|---|---|
| 1 | Load a page: pasted HTML, uploaded file or a URL | `app.py` (`/scan`, `.html`/`.htm` only, 512 KB cap, clear flash errors), `checker/urlfetch.py` (http/https only, SSRF guard, 2 MB cap), `templates/index.html` URL + editor + upload tabs, sandboxed preview |
| 2 | Run checks: alt text, contrast, labels, headings | `scanner.py` (BeautifulSoup), `contrast.py` (Playwright computed styles, static fallback), extra axe-core pass |
| 3 | Explain fixes | `suggestions.py`: severity, WCAG criterion, why it matters, how to fix, corrected code; `checker/fixer.py` applies them and returns a downloadable corrected file |
| 4 | Score and prioritise | `scoring.py`: per-rule pass rate, weighted categories, severity-ordered priority list, formula shown on the report, severity filters and expand-all on long reports |
| 5 | Demonstrate improvement | `demo.py` + `samples/sample_before.html` / `sample_after.html`, scanned fresh on every visit |

## Structure

```
app.py                Flask routes, upload validation, in-memory report store
checker/              the accessibility engine (importable on its own)
  scanner.py          HTML parsing and the built-in checks
  contrast.py         Playwright computed-style contrast, static CSS fallback
  suggestions.py      rule catalogue: explanations and corrected examples
  fixer.py            automatic corrections per rule, re-scan and fixed-file download
  scoring.py          score, category weights, prioritisation
  urlfetch.py         validated HTTP(S) download for the URL scanner
  accessibility.py    orchestration, axe-core merging, limitations
  demo.py             before/after scans of the bundled samples
templates/            base, index, results, demo
static/css            theme
static/js             tabs, previews, sample loader, file validation, findings filter,
                      copy-fixed-HTML, scan progress overlay
static/vendor         axe-core 4.10.2 (fetch once with the command above; no CDN at runtime)
samples/              intentionally broken and fixed sample pages
```

## Using the engine without Flask

```python
from checker import analyze
report = analyze(open("page.html", encoding="utf-8").read())
print(report["score"], [issue["title"] for issue in report["issues"]])
```

## How the score is computed

```
rule score     = 100 * (applicable - flagged) / applicable
category score = average of its rule scores
overall        = weighted average (images 25, contrast 25, forms 20, headings 15, semantics 15)
```

Rules with nothing to test are excluded and listed as "not applicable", so an empty
page cannot collect free points. Priorities are ordered by severity (critical,
serious, moderate, minor), then by how many elements are affected.

## Honest limits

- Automated checks find only part of the barriers real users meet; a 100 is not a WCAG
  certificate. Keyboard-only and screen reader testing are still required.
- Contrast is measured in headless Chromium at a 1280x900 viewport; hover, focus and
  media-query states are not sampled. Without Chromium the ratios come from inline
  styles and flat `<style>` rules, and the report says so.
- axe-core is used only as extra evidence: its findings are merged into the matching
  built-in rule and never duplicate a rule that already fired.
- Auto-fixes are mechanical: generated alt text, labels, link text and colours satisfy the
rule, but the wording still needs a human read before publishing. The report labels those
fixes "check the generated text".
- URL scans fetch the HTML the server sends. Client-side rendered pages may look empty to
the checker, and only `http`/`https` HTML pages are accepted (link-local and cloud-metadata
addresses are refused). Loopback and LAN addresses are allowed on purpose so you can scan
your own dev server - which also means do not expose this app to the public internet.
- Reports live in memory (last 20 scans) - a deliberate choice, per the brief that
  SQLite is optional.

## Demo script (5 minutes)

1. `/demo` - show the before score (64/100) and the categories with findings.
2. Open the before page, point at the grey text, unlabelled fields and missing alt text.
3. Open the after page - same content, fixed.
4. Back on `/demo`: +36 points, list of resolved issues.
5. Paste either sample into the scanner to reproduce both scores live.
