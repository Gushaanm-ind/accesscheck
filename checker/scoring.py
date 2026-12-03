"""Accessibility score and prioritisation.

The score is deliberately simple and explainable in a viva:

    rule score    = 100 * (applicable - failed) / applicable
    category score = average of the scores of the rules measured in that category
    overall score  = weighted average of the category scores

Weights: images 25, colour contrast 25, forms 20, headings 15, document
semantics 15. A category with nothing to check (no images on the page, for
example) is left out of the weighted average and listed as not applicable, so an
empty page cannot win points for checks that never ran.
"""

from .suggestions import CATEGORIES, CATEGORY_LABELS, CATEGORY_WEIGHTS, RULES, severity_meta


def _rule_score(metric):
    applicable = metric["applicable"]
    failed = metric["failed"]
    if applicable <= 0:
        return None
    passed = max(applicable - failed, 0)
    return round(100.0 * passed / applicable, 1)


def build(metrics, issues, extra_rules=None):
    """Return category scores, the overall score and the prioritised issue list.

    ``metrics`` maps rule id -> {applicable, failed}.
    ``issues`` is the grouped issue list built by accessibility.analyze().
    """
    extra_rules = extra_rules or {}
    catalogue = dict(RULES)
    catalogue.update(extra_rules)

    rules_by_category = {}
    for rule_id, meta in catalogue.items():
        rules_by_category.setdefault(meta["category"], []).append(rule_id)

    categories = []
    weighted_total = 0.0
    weight_sum = 0.0
    checks_run = 0
    checks_passed = 0
    applicable_elements = 0
    failed_elements = 0

    for category in CATEGORIES:
        key = category["key"]
        rule_scores = []
        measured_rules = 0
        category_applicable = 0
        category_failed = 0

        for rule_id in rules_by_category.get(key, []):
            metric = metrics.get(rule_id)
            if not metric or metric["applicable"] <= 0:
                continue
            score = _rule_score(metric)
            if score is None:
                continue
            measured_rules += 1
            checks_run += 1
            category_applicable += metric["applicable"]
            category_failed += metric["failed"]
            applicable_elements += metric["applicable"]
            failed_elements += metric["failed"]
            rule_scores.append(score)
            if metric["failed"] == 0:
                checks_passed += 1

        if measured_rules:
            category_score = round(sum(rule_scores) / len(rule_scores), 1)
            weighted_total += category_score * CATEGORY_WEIGHTS[key]
            weight_sum += CATEGORY_WEIGHTS[key]
        else:
            category_score = None

        categories.append({
            "key": key,
            "label": CATEGORY_LABELS[key],
            "weight": CATEGORY_WEIGHTS[key],
            "score": category_score,
            "rules": measured_rules,
            "applicable": category_applicable,
            "failed": category_failed,
            "issues": sum(1 for issue in issues if issue["category"] == key),
        })

    score = round(weighted_total / weight_sum) if weight_sum else 0
    score = max(0, min(100, int(score)))

    severity_counts = {"critical": 0, "serious": 0, "moderate": 0, "minor": 0}
    for issue in issues:
        severity_counts[issue["severity"]] = severity_counts.get(issue["severity"], 0) + issue["count"]

    issues_sorted = sorted(
        issues,
        key=lambda item: (
            -severity_meta(item["severity"])["rank"],
            -item["count"],
            item["title"],
        ),
    )

    # Priority score: how much fixing this rule would buy, in severity units.
    for index, issue in enumerate(issues_sorted, start=1):
        issue["priority"] = index
        issue["impact"] = severity_meta(issue["severity"])["weight"] * issue["count"]

    return {
        "score": score,
        "grade": grade(score),
        "categories": categories,
        "severity_counts": severity_counts,
        "checks_run": checks_run,
        "checks_passed": checks_passed,
        "issue_rules": len(issues_sorted),
        "issue_elements": sum(issue["count"] for issue in issues_sorted),
        "applicable_elements": applicable_elements,
        "failed_elements": failed_elements,
        "issues": issues_sorted,
    }


def grade(score):
    if score >= 90:
        return {"label": "Good", "tone": "good", "note": "Only minor automated findings remain."}
    if score >= 75:
        return {"label": "Needs work", "tone": "fair", "note": "Several barriers would affect real users."}
    if score >= 50:
        return {"label": "Poor", "tone": "poor", "note": "Key content is unreachable for some users."}
    return {"label": "Critical", "tone": "bad", "note": "Major sections are unusable with assistive technology."}
