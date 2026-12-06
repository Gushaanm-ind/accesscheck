"""Accessibility checking engine for AccessCheck (RBU-HK-24).

    from checker import analyze
    report = analyze("<html>...</html>")

Modules
-------
scanner       HTML parsing and the built-in checks (images, headings, forms, semantics)
contrast      Colour contrast: headless Chromium computed styles, static CSS fallback
suggestions   Rule catalogue: severity, WCAG criterion, explanation, corrected code
scoring       Score, category weights, prioritisation
accessibility Orchestration and axe-core merging
fixer         Automatic corrections per rule, used for the fixed-file download
urlfetch      Validated HTTP(S) download for the URL scanner (SSRF guard, 2 MB cap)
demo          Before/after scans of the bundled sample pages
"""

from .accessibility import analyze

__all__ = ["analyze"]
