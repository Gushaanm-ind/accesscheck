"""Scan orchestration: raw findings -> explained, scored, prioritised issues."""

import datetime
import os
import time

from . import scanner, scoring, suggestions

# Project root (this file lives in checker/), used to find the bundled axe-core file.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AXE_PATH = os.path.join(BASE_DIR, "static", "vendor", "axe.min.js")

# axe-core results are additional evidence, never a replacement for the four
# mandatory checks. Mapped ids merge into our own rules; anything else becomes
# an extra rule so nothing is silently dropped or duplicated.
AXE_MAP = {
    "image-alt": "image-alt",
    "input-image-alt": "image-alt",
    "area-alt": "image-alt",
    "color-contrast": "contrast-text",
    "label": "form-label-missing",
    "select-name": "form-label-missing",
    "heading-order": "heading-skip",
    "page-has-heading-one": "heading-missing-h1",
    "html-has-lang": "html-lang-missing",
    "document-title": "document-title-missing",
    "link-name": "link-empty-name",
    "button-name": "button-empty-name",
    "duplicate-id": "duplicate-id",
    "frame-title": "iframe-title-missing",
    "th-has-data-cells": "table-headers-missing",
}

AXE_CATEGORY = [
    (("image", "alt"), "images"),
    (("color-contrast",), "contrast"),
    (("label", "select-name", "form-field"), "forms"),
    (("heading",), "headings"),
]

IMPACT_SEVERITY = {
    "critical": "critical",
    "serious": "serious",
    "moderate": "moderate",
    "minor": "minor",
}

MAX_ELEMENTS_PER_ISSUE = 8


def _axe_category(rule_id):
    for needles, category in AXE_CATEGORY:
        if any(needle in rule_id for needle in needles):
            return category
    return "structure"


def _wildcard_rule(violation):
    """Build rule metadata for an axe-core rule we do not implement ourselves."""
    severity = IMPACT_SEVERITY.get((violation.get("impact") or "minor").lower(), "minor")
    wcag_tags = [tag for tag in violation.get("tags", []) if tag.startswith("wcag")]
    criterion = wcag_tags[0].replace("wcag", "").replace("a", "") if wcag_tags else ""
    if criterion and not criterion.isdigit() and len(criterion) >= 3:
        criterion = "{}.{}.{}".format(criterion[0], criterion[1], criterion[2])
    return {
        "title": violation.get("help") or violation.get("id"),
        "category": _axe_category(violation.get("id", "")),
        "severity": severity,
        "wcag": "WCAG {} (axe-core)".format(criterion or "automated rule"),
        "why": violation.get("description")
        or "axe-core reported this element as failing an automated WCAG rule.",
        "fix": "See the axe-core documentation for this rule: {}".format(
            violation.get("helpUrl") or "https://dequeuniversity.com/rules/axe/"
        ),
        "before": "",
        "after": "",
        "source": "axe-core",
    }


def _merge_axe(findings, metrics, axe_violations):
    """Add axe-core evidence without duplicating issues we already report."""
    extra_rules = {}
    for violation in axe_violations or []:
        axe_id = violation.get("id", "axe-rule")
        target_rule = AXE_MAP.get(axe_id)
        elements = []
        for node in violation.get("nodes", [])[:MAX_ELEMENTS_PER_ISSUE]:
            elements.append({
                "location": node.get("target") or "document",
                "snippet": (node.get("html") or "").strip(),
                "note": "Confirmed by axe-core.",
                "suggestion": violation.get("helpUrl") or "",
            })
        if not elements:
            continue

        if target_rule is None:
            rule_id = "axe:" + axe_id
            extra_rules[rule_id] = _wildcard_rule(violation)
            findings[rule_id] = elements[:MAX_ELEMENTS_PER_ISSUE]
            metrics[rule_id] = {"applicable": len(elements), "failed": len(elements)}
            continue

        existing = findings.setdefault(target_rule, [])
        if existing:
            # Our own rule already reported this problem. axe-core would only
            # restate the same elements with a different snippet, inflating counts.
            continue
        seen = {element.get("snippet", "")[:80] for element in existing}
        for element in elements:
            signature = element.get("snippet", "")[:80]
            if signature and signature in seen:
                continue
            if len(existing) >= MAX_ELEMENTS_PER_ISSUE:
                break
            existing.append(element)
            seen.add(signature)
    return extra_rules


def analyze(html):
    """Run every check on an HTML string and return the full result payload."""
    started = time.perf_counter()
    axe_available = os.path.exists(AXE_PATH)
    scan = scanner.scan(html, axe_script_path=AXE_PATH if axe_available else None)

    findings = scan["findings"]
    metrics = dict(scan["metrics"])
    extra_rules = _merge_axe(findings, metrics, scan.get("axe", []))

    issues = []
    for rule_id, elements in findings.items():
        if not elements:
            continue
        meta = suggestions.get(rule_id) or extra_rules.get(rule_id)
        if meta is None:
            continue
        issues.append({
            "rule": rule_id,
            "title": meta["title"],
            "category": meta["category"],
            "category_label": suggestions.CATEGORY_LABELS.get(meta["category"], meta["category"]),
            "severity": meta["severity"],
            "severity_label": suggestions.severity_meta(meta["severity"])["label"],
            "wcag": meta["wcag"],
            "why": meta["why"],
            "fix": meta["fix"],
            "before": meta.get("before", ""),
            "after": meta.get("after", ""),
            "source": meta.get("source", "built-in checks"),
            "count": len(elements),
            "elements": elements[:MAX_ELEMENTS_PER_ISSUE],
            "truncated": max(len(elements) - MAX_ELEMENTS_PER_ISSUE, 0),
        })

    report = scoring.build(metrics, issues, extra_rules=extra_rules)
    issues = report["issues"]

    measured = [rule_id for rule_id in metrics if metrics[rule_id]["applicable"] > 0]

    passed_rules = []
    not_applicable = []
    catalogue = dict(suggestions.RULES)
    catalogue.update(extra_rules)
    for rule_id, meta in catalogue.items():
        metric = metrics.get(rule_id)
        if not metric or metric["applicable"] <= 0:
            not_applicable.append({"rule": rule_id, "title": meta["title"]})
        elif metric["failed"] == 0:
            passed_rules.append({"rule": rule_id, "title": meta["title"]})
    criteria = []
    for rule_id in measured:
        meta = suggestions.get(rule_id) or extra_rules.get(rule_id)
        if meta and meta["wcag"] and meta["wcag"] not in criteria:
            criteria.append(meta["wcag"])

    engine = scan["engine"]
    limitations = [
        "Automated checks cannot prove WCAG compliance. They find roughly a third of "
        "real accessibility barriers; keyboard-only testing, screen reader checks and "
        "manual judgement are still required.",
        "Contrast: {}. {}".format(engine.get("label", "unknown engine"), engine.get("limitation", "")),
        "A score of 100 means no automated finding in the rules below - not that the page is accessible for everyone.",
    ]
    if not axe_available or not scan.get("axe"):
        limitations.append(
            "axe-core results were unavailable for this scan, so only the built-in rules ran."
        )

    return {
        "score": report["score"],
        "grade": report["grade"],
        "categories": report["categories"],
        "severity_counts": report["severity_counts"],
        "checks_run": report["checks_run"],
        "checks_passed": report["checks_passed"],
        "issue_rules": report["issue_rules"],
        "issue_elements": report["issue_elements"],
        "applicable_elements": report["applicable_elements"],
        "failed_elements": report["failed_elements"],
        "issues": issues,
        "stats": scan["stats"],
        "engine": engine,
        "criteria": criteria,
        "limitations": limitations,
        "rules_evaluated": measured,
        "passed_rules": passed_rules,
        "not_applicable": not_applicable,
        "html": html,
        "duration_ms": int(round((time.perf_counter() - started) * 1000)),
        "analyzed_at": datetime.datetime.now().strftime("%d %b %Y, %H:%M"),
    }
