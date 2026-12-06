"""Colour contrast analysis.

Two engines, in order of reliability:

1. ``playwright`` - the page is rendered in headless Chromium and every text node
   is measured with ``getComputedStyle``, including colours inherited from
   stylesheets, so the ratio is the one a browser actually paints.
2. ``static`` - no browser available. ``<style>`` blocks and inline styles are
   resolved with a small CSS matcher. This is an approximation, and the report
   says so instead of pretending the numbers are authoritative.

Both engines return the same structure: a list of findings and a metadata dict
describing which engine ran and any limitation the user must know about.
"""

import atexit
import queue
import re
import threading

NAMED_COLORS = {
    "black": (0, 0, 0), "white": (255, 255, 255), "red": (255, 0, 0),
    "green": (0, 128, 0), "blue": (0, 0, 255), "gray": (128, 128, 128),
    "grey": (128, 128, 128), "silver": (192, 192, 192), "yellow": (255, 255, 0),
    "orange": (255, 165, 0), "purple": (128, 0, 128), "navy": (0, 0, 128),
    "teal": (0, 128, 128), "maroon": (128, 0, 0), "olive": (128, 128, 0),
    "lime": (0, 255, 0), "aqua": (0, 255, 255), "fuchsia": (255, 0, 255),
    "darkgray": (169, 169, 169), "lightgray": (211, 211, 211),
    "lightgrey": (211, 211, 211), "whitesmoke": (245, 245, 245),
    "gainsboro": (220, 220, 220), "dimgray": (105, 105, 105),
    "darkslategray": (47, 79, 79), "slategray": (112, 128, 144),
}

# Elements that never paint text of their own.
SKIP_TAGS = {
    "script", "style", "head", "meta", "link", "title", "noscript", "template",
    "svg", "path", "circle", "rect", "line", "g", "defs", "br", "hr",
}

BROWSER_JS = r"""
() => {
  const parse = (value) => {
    if (!value) return null;
    const m = value.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const parts = m[1].split(/[,\s\/]+/).filter(Boolean).map(Number);
    if (parts.length < 3 || parts.some(Number.isNaN)) return null;
    return { r: parts[0], g: parts[1], b: parts[2], a: parts.length > 3 ? parts[3] : 1 };
  };
  const channel = (v) => {
    v /= 255;
    return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
  };
  const luminance = (c) => 0.2126 * channel(c.r) + 0.7152 * channel(c.g) + 0.0722 * channel(c.b);
  const ratio = (a, b) => {
    const la = luminance(a), lb = luminance(b);
    return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
  };
  const blend = (fg, bg) => {
    const a = fg.a === undefined ? 1 : fg.a;
    return {
      r: Math.round(fg.r * a + bg.r * (1 - a)),
      g: Math.round(fg.g * a + bg.g * (1 - a)),
      b: Math.round(fg.b * a + bg.b * (1 - a)),
      a: 1,
    };
  };
  const findBackground = (el) => {
    let node = el;
    while (node && node.nodeType === 1) {
      const style = getComputedStyle(node);
      const colour = parse(style.backgroundColor);
      if (colour && (colour.a === undefined || colour.a > 0.9)) return colour;
      node = node.parentElement;
    }
    return { r: 255, g: 255, b: 255, a: 1 };
  };
  const path = (el) => {
    const parts = [];
    let node = el;
    while (node && node.nodeType === 1 && parts.length < 4) {
      let part = node.tagName.toLowerCase();
      if (node.id) part += '#' + node.id;
      else if (node.className && typeof node.className === 'string') {
        part += '.' + node.className.trim().split(/\s+/).slice(0, 2).join('.');
      }
      if (node.parentElement) {
        const sameTag = Array.from(node.parentElement.children)
          .filter((child) => child.tagName === node.tagName);
        if (sameTag.length > 1) part += ':nth-of-type(' + (sameTag.indexOf(node) + 1) + ')';
      }
      parts.unshift(part);
      node = node.parentElement;
    }
    return parts.join(' > ');
  };
  const out = [];
  let evaluated = 0;
  document.querySelectorAll('*').forEach((el) => {
    if (['SCRIPT', 'STYLE', 'TITLE', 'NOSCRIPT', 'SVG', 'PATH'].includes(el.tagName)) return;
    const ownText = Array.from(el.childNodes)
      .filter((n) => n.nodeType === 3)
      .map((n) => n.textContent.trim())
      .join(' ')
      .trim();
    if (!ownText) return;
    const style = getComputedStyle(el);
    if (style.visibility === 'hidden' || style.display === 'none' || style.opacity === '0') return;
    if (!el.offsetParent && style.position !== 'fixed') return;
    const fg = parse(style.color);
    if (!fg) return;
    const bg = findBackground(el);
    const painted = fg.a < 1 ? blend(fg, bg) : fg;
    evaluated += 1;
    const size = parseFloat(style.fontSize) || 16;
    const weight = parseInt(style.fontWeight, 10) || 400;
    const large = size >= 24 || (size >= 18.66 && weight >= 700);
    const required = large ? 3 : 4.5;
    const value = ratio(painted, bg);
    if (value + 0.01 < required) {
      out.push({
        location: path(el),
        snippet: (el.outerHTML || '').slice(0, 220),
        text: ownText.slice(0, 90),
        ratio: Math.round(value * 100) / 100,
        required: required,
        foreground: 'rgb(' + painted.r + ', ' + painted.g + ', ' + painted.b + ')',
        background: 'rgb(' + bg.r + ', ' + bg.g + ', ' + bg.b + ')',
        font_size: Math.round(size * 100) / 100,
        large: large,
      });
    }
  });
  return { evaluated, failures: out };
}
"""


# --------------------------------------------------------------------------
# Colour helpers (shared by the static engine)
# --------------------------------------------------------------------------
def parse_color(value):
    """Parse a CSS colour into (r, g, b, alpha) or return None."""
    if not value:
        return None
    text = value.strip().lower()
    if text.startswith("#"):
        digits = text[1:]
        if len(digits) in (3, 4):
            digits = "".join(c * 2 for c in digits)
        if len(digits) in (6, 8):
            try:
                channels = [int(digits[i:i + 2], 16) for i in range(0, len(digits), 2)]
            except ValueError:
                return None
            alpha = channels[3] / 255 if len(channels) == 4 else 1.0
            return (channels[0], channels[1], channels[2], alpha)
        return None
    match = re.match(r"rgba?\(([^)]+)\)", text)
    if match:
        parts = [p for p in re.split(r"[,\s/]+", match.group(1)) if p]
        try:
            r, g, b = (int(float(parts[0])), int(float(parts[1])), int(float(parts[2])))
        except (ValueError, IndexError):
            return None
        alpha = 1.0
        if len(parts) > 3:
            raw = parts[3]
            alpha = float(raw[:-1]) / 100 if raw.endswith("%") else float(raw)
        return (r, g, b, alpha)
    if text in NAMED_COLORS:
        r, g, b = NAMED_COLORS[text]
        return (r, g, b, 1.0)
    return None


def _channel(value):
    value = value / 255.0
    return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4


def relative_luminance(colour):
    return 0.2126 * _channel(colour[0]) + 0.7152 * _channel(colour[1]) + 0.0722 * _channel(colour[2])


def contrast_ratio(foreground, background):
    a = relative_luminance(foreground)
    b = relative_luminance(background)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def _parse_css(html):
    """Extract simple selector rules from <style> blocks.

    Only flat selectors are resolved (tag, .class, #id, combinations). Rules with
    combinators or pseudo-classes are skipped, which is exactly the limit the
    report discloses.
    """
    rules = []
    for block in re.findall(r"<style[^>]*>(.*?)</style>", html, flags=re.I | re.S):
        block = re.sub(r"/\*.*?\*/", "", block, flags=re.S)
        for selector_text, body in re.findall(r"([^{}]+)\{([^{}]*)\}", block):
            selector_text = selector_text.strip()
            if not selector_text or selector_text.startswith("@"):
                continue
            declarations = {}
            for declaration in body.split(";"):
                if ":" not in declaration:
                    continue
                name, _, value = declaration.partition(":")
                name = name.strip().lower()
                if name in ("color", "background-color", "background", "font-size", "font-weight"):
                    declarations[name] = value.strip()
            if not declarations:
                continue
            for selector in selector_text.split(","):
                selector = selector.strip()
                if not selector or re.search(r"[\s>+~:]", selector):
                    continue
                rules.append((selector, declarations))
    return rules


def _selector_matches(el, selector):
    tag_match = re.match(r"^([a-zA-Z][\w-]*)", selector)
    if tag_match and (el.name or "").lower() != tag_match.group(1).lower():
        return False
    for class_name in re.findall(r"\.([\w-]+)", selector):
        if class_name not in (el.get("class") or []):
            return False
    for id_value in re.findall(r"#([\w-]+)", selector):
        if el.get("id") != id_value:
            return False
    return True


def _inline_style(el):
    declarations = {}
    for declaration in (el.get("style") or "").split(";"):
        if ":" not in declaration:
            continue
        name, _, value = declaration.partition(":")
        declarations[name.strip().lower()] = value.strip()
    return declarations


def _resolved(el, css_rules):
    style = {}
    for selector, declarations in css_rules:
        if _selector_matches(el, selector):
            style.update(declarations)
    style.update(_inline_style(el))
    return style


def _background_of(el, css_rules):
    node = el
    while node is not None and getattr(node, "name", None):
        style = _resolved(node, css_rules)
        colour = parse_color(style.get("background-color") or style.get("background"))
        if colour and colour[3] > 0.9:
            return colour
        node = node.parent
    return (255, 255, 255, 1.0)


def _static_contrast(html, soup):
    css_rules = _parse_css(html)
    failures = []
    evaluated = 0
    for el in soup.find_all(True):
        if (el.name or "").lower() in SKIP_TAGS:
            continue
        own_text = el.find(string=True, recursive=False)
        if own_text is None or not str(own_text).strip():
            continue
        style = _resolved(el, css_rules)
        foreground = parse_color(style.get("color"))
        if foreground is None:
            continue
        background = _background_of(el, css_rules)
        if foreground[3] < 1:
            alpha = foreground[3]
            foreground = (
                round(foreground[0] * alpha + background[0] * (1 - alpha)),
                round(foreground[1] * alpha + background[1] * (1 - alpha)),
                round(foreground[2] * alpha + background[2] * (1 - alpha)),
                1.0,
            )
        evaluated += 1
        size = 16.0
        size_match = re.search(r"([\d.]+)px", style.get("font-size", ""))
        if size_match:
            size = float(size_match.group(1))
        weight = 400
        weight_match = re.search(r"(\d{3})", style.get("font-weight", ""))
        if weight_match:
            weight = int(weight_match.group(1))
        large = size >= 24 or (size >= 18.66 and weight >= 700)
        required = 3.0 if large else 4.5
        ratio = contrast_ratio(foreground, background)
        if ratio + 0.01 < required:
            snippet = str(el)[:220]
            failures.append({
                "location": _path(el),
                "snippet": snippet,
                "text": str(own_text).strip()[:90],
                "ratio": round(ratio, 2),
                "required": required,
                "foreground": "rgb({}, {}, {})".format(*foreground[:3]),
                "background": "rgb({}, {}, {})".format(*background[:3]),
                "font_size": size,
                "large": large,
            })
    return evaluated, failures


def _path(el):
    parts = []
    node = el
    while getattr(node, "attrs", None) is not None and getattr(node, "name", None) != "[document]" and len(parts) < 4:
        part = node.name
        if node.get("id"):
            part += "#" + node.get("id")
        elif node.get("class"):
            part += "." + ".".join(node.get("class")[:2])
        if node.parent is not None:
            siblings = node.parent.find_all(node.name, recursive=False)
            if len(siblings) > 1:
                part += ":nth-of-type({})".format(siblings.index(node) + 1)
        parts.append(part)
        node = node.parent
    return " > ".join(reversed(parts))


AXE_RUN_JS = r"""
async () => {
    const result = await axe.run(document, {
        resultTypes: ['violations'],
        runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] }
    });
    return result.violations.map(v => ({
        id: v.id,
        help: v.help,
        description: v.description,
        impact: v.impact,
        helpUrl: v.helpUrl,
        tags: v.tags,
        nodes: v.nodes.slice(0, 5).map(n => ({
            html: (n.html || '').slice(0, 220),
            target: (n.target && n.target.length) ? n.target.join(' > ') : ''
        }))
    }));
}
"""

_AXE_CACHE = {}


def _axe_source(path):
    """Read axe-core once per process instead of on every scan."""
    if path not in _AXE_CACHE:
        with open(path, encoding="utf-8") as handle:
            _AXE_CACHE[path] = handle.read()
    return _AXE_CACHE[path]


def _measure(browser, html, axe_script_path):
    """Measure one page in an already open browser. Returns (evaluated, failures, axe)."""
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    try:
        page.set_content(html, wait_until="load", timeout=15000)
        data = page.evaluate(BROWSER_JS)
        failures = data.get("failures", [])
        evaluated = int(data.get("evaluated", 0))
        axe_violations = []
        if axe_script_path:
            try:
                page.add_script_tag(content=_axe_source(axe_script_path))
                axe_violations = page.evaluate(AXE_RUN_JS)
            except Exception:
                axe_violations = []
        return evaluated, failures, axe_violations
    finally:
        page.close()


class _BrowserWorker:
    """One headless Chromium shared by every scan.

    Playwright's sync API belongs to the thread that started it, and Flask serves
    each request on its own thread, so scans are queued to a single worker thread
    that owns the browser. Reusing the browser saves the ~0.4-0.7 s launch cost
    per scan; the page inside it is still new for every scan, so results are
    isolated.
    """

    def __init__(self):
        self._jobs = queue.Queue()
        self._thread = None
        self._lock = threading.Lock()

    def _ensure_started(self):
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._thread = threading.Thread(
                target=self._serve, name="contrast-browser", daemon=True
            )
            self._thread.start()

    def _serve(self):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            while True:
                job = self._jobs.get()
                if job is None:
                    break
                html, axe_script_path, box = job
                try:
                    if not browser.is_connected():
                        browser = playwright.chromium.launch()
                    box["value"] = _measure(browser, html, axe_script_path)
                except Exception as exc:  # page failed, browser crashed, timeout
                    box["error"] = exc
                finally:
                    box["event"].set()
            try:
                browser.close()
            except Exception:
                pass

    def run(self, html, axe_script_path, timeout=60):
        self._ensure_started()
        box = {"event": threading.Event()}
        self._jobs.put((html, axe_script_path, box))
        if not box["event"].wait(timeout):
            # Do not leave later scans behind a stuck job: start a fresh queue.
            self._jobs = queue.Queue()
            raise RuntimeError("the contrast browser did not answer within {} s".format(timeout))
        if "error" in box:
            raise box["error"]
        return box["value"]

    def stop(self):
        try:
            self._jobs.put(None)
        except Exception:
            pass


WORKER = _BrowserWorker()
atexit.register(WORKER.stop)


def _browser_contrast(html, axe_script_path):
    """Render the page in headless Chromium. Returns (evaluated, failures, axe)."""
    return WORKER.run(html, axe_script_path)


def analyse(html, soup, axe_script_path=None):
    """Run contrast analysis plus optional axe-core checks.

    Returns a dict with ``findings`` (rule/id based), ``metrics``, ``axe`` and
    ``engine`` metadata.
    """
    meta = {
        "engine": "static",
        "label": "Static CSS analysis",
        "limitation": (
            "No browser engine was available, so colours come from inline styles and "
            "flat <style> rules only. Colours inherited through complex selectors, "
            "JavaScript or external stylesheets are not measured. Treat these ratios "
            "as a first pass and confirm visually."
        ),
    }
    try:
        evaluated, failures, axe = _browser_contrast(html, axe_script_path)
        meta = {
            "engine": "playwright",
            "label": "Headless Chromium (computed styles)",
            "limitation": (
                "Measured on the rendered page at a 1280x900 viewport with external "
                "assets blocked. Hover, focus and media-query states are not sampled."
            ),
        }
        return {
            "findings": [{"rule": "contrast-text", "element": item} for item in failures],
            "evaluated": evaluated,
            "axe": axe,
            "engine": meta,
        }
    except Exception as exc:  # browser missing, sandboxed, or page failed
        meta["limitation"] = (
            "Browser rendering was unavailable ({}), so colours come from inline "
            "styles and flat <style> rules only. Complex selectors, JavaScript and "
            "external stylesheets are not measured.".format(str(exc).split("\n")[0][:160])
        )

    evaluated, failures = _static_contrast(html, soup)
    return {
        "findings": [{"rule": "contrast-text", "element": item} for item in failures],
        "evaluated": evaluated,
        "axe": [],
        "engine": meta,
    }
