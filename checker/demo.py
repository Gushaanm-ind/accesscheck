"""Built-in before/after demonstration.

The two sample files are scanned with the real engine every time they change on
disk (cached on file mtime), so the improved score comes from the fixed HTML and
CSS, never from a number typed into a template.
"""

import os

from . import accessibility

# Project root (this file lives in checker/); the samples sit next to app.py.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = {
    "before": os.path.join(BASE_DIR, "samples", "sample_before.html"),
    "after": os.path.join(BASE_DIR, "samples", "sample_after.html"),
}

_CACHE = {}


def read(name):
    """Return the raw HTML of a sample file ("before" or "after")."""
    path = SAMPLES.get(name)
    if not path or not os.path.exists(path):
        raise FileNotFoundError("Sample page '{}' is missing.".format(name))
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def analyze(name):
    """Scan a sample, reusing the result until the file changes."""
    path = SAMPLES[name]
    stat = os.stat(path)
    stamp = (name, stat.st_mtime, stat.st_size)
    if stamp in _CACHE:
        return _CACHE[stamp]
    result = accessibility.analyze(read(name))
    _CACHE[stamp] = result
    return result


def comparison():
    """Full before/after payload for the demo page."""
    before = analyze("before")
    after = analyze("after")

    before_rules = {issue["rule"]: issue for issue in before["issues"]}
    after_rules = {issue["rule"]: issue for issue in after["issues"]}

    resolved = []
    for rule, issue in before_rules.items():
        if rule not in after_rules:
            resolved.append({
                "rule": rule,
                "title": issue["title"],
                "category": issue["category_label"],
                "severity": issue["severity"],
                "was": issue["count"],
                "fixed_by": issue["fix"],
                "example": issue["after"],
            })
        elif after_rules[rule]["count"] < issue["count"]:
            resolved.append({
                "rule": rule,
                "title": issue["title"],
                "category": issue["category_label"],
                "severity": issue["severity"],
                "was": issue["count"],
                "now": after_rules[rule]["count"],
                "fixed_by": issue["fix"],
                "example": issue["after"],
            })
    resolved.sort(key=lambda item: item["title"])

    remaining = [
        {"rule": rule, "title": issue["title"], "count": issue["count"]}
        for rule, issue in after_rules.items()
    ]

    return {
        "before": before,
        "after": after,
        "delta": after["score"] - before["score"],
        "resolved": resolved,
        "remaining": remaining,
        "samples": {
            "before": read("before"),
            "after": read("after"),
        },
    }
