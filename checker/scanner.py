"""HTML parsing and the accessibility checks.

Checks are grouped into the four categories the problem statement requires
(images, contrast, form labels, headings) plus a small document/semantics group
that catches the structural defects beginner pages usually have.

Every check reports:
  * the rule id (see suggestions.RULES)
  * the affected element: a location, the original HTML snippet and any evidence
    the explanation needs (contrast ratio, alt text, heading level ...)
  * how many elements the rule could apply to, so scoring can compute a real
    pass rate instead of guessing.
"""

import re

from bs4 import BeautifulSoup
from bs4.element import Tag

from . import contrast

HEADING_TAG = re.compile(r"^h[1-6]$")
VAGUE_LINK_TEXT = {"click here", "here", "read more", "more", "link", "this", "details", "learn more"}
DEPRECATED_TAGS = ["font", "center", "marquee", "blink", "big", "tt", "frame", "frameset"]
INTERACTIVE_TAGS = {"a", "button", "input", "select", "textarea", "summary", "label"}
NON_TEXT_INPUTS = {"hidden", "submit", "reset", "button", "image"}
ZOOM_BLOCKING = re.compile(r"user-scalable\s*=\s*(?:no|0)|maximum-scale\s*=\s*(?:0|1)(?:\.\d+)?\b", re.I)
FOCUSABLE_TAGS = {"a", "button", "input", "select", "textarea", "summary"}
ICON_ALT = re.compile(r"^(image|img|photo|picture|icon|logo|banner|spacer|untitled)[\d_-]*$", re.I)
# Alt text that is really a file name or an icon label, e.g. "logo.png" or
# "hero.jpg". Searched (not matched) because the file extension sits at the end.
ALT_FILE_LIKE = re.compile(
    r"\.(png|jpe?g|gif|svg|webp|bmp|avif|jfif)$"
    r"|^(image|img|photo|picture|icon|logo|banner|spacer|untitled)[\d_-]*$",
    re.I,
)
ALT_PREFIX = re.compile(r"^(image|img|photo|picture|graphic)\s+(of|showing)\s+", re.I)


def parse(html):
    return BeautifulSoup(html, "html.parser")


def _text(element):
    return " ".join(element.get_text(" ", strip=True).split())


def _path(element):
    """A readable, unique-enough selector, e.g. body > main > form#login > input:nth-of-type(2)."""
    parts = []
    node = element
    while isinstance(node, Tag) and node.name != "[document]" and len(parts) < 4:
        part = node.name
        if node.get("id"):
            part += "#" + node["id"]
        elif node.get("class"):
            part += "." + ".".join(node["class"][:2])
        if node.parent is not None:
            siblings = node.parent.find_all(node.name, recursive=False)
            if len(siblings) > 1:
                part += ":nth-of-type({})".format(siblings.index(node) + 1)
        parts.append(part)
        node = node.parent
    return " > ".join(reversed(parts))


def _snippet(element, limit=240):
    text = str(element)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit] + ("..." if len(text) > limit else "")


def _naturally_focusable(element):
    """True for elements a keyboard reaches without any tabindex help."""
    name = (element.name or "").lower()
    if name == "a":
        return bool((element.get("href") or "").strip())
    if name in ("input", "button", "select", "textarea", "summary"):
        if name == "input" and (element.get("type") or "").lower() == "hidden":
            return False
        return element.get("disabled") is None
    return False


def _main_landmark(soup):
    """Return the page's main landmark, whatever syntax it uses."""
    main = soup.find("main")
    if main is not None:
        return main
    for element in soup.find_all(attrs={"role": True}):
        if "main" in (element.get("role") or "").lower().split():
            return element
    return None


def _accessible_name(element, soup):
    """Best-effort accessible name for a form control, following the usual order."""
    labelledby = element.get("aria-labelledby")
    if labelledby:
        parts = []
        for ref in labelledby.split():
            target = soup.find(id=ref)
            if target is not None:
                parts.append(_text(target))
        if any(parts):
            return " ".join(parts), "aria-labelledby"

    if (element.get("aria-label") or "").strip():
        return element["aria-label"].strip(), "aria-label"

    element_id = element.get("id")
    if element_id:
        label = soup.find("label", attrs={"for": element_id})
        if label is not None and _text(label):
            return _text(label), "label for"

    parent = element.find_parent("label")
    if parent is not None and _text(parent):
        return _text(parent), "wrapping label"

    if (element.get("title") or "").strip():
        return element["title"].strip(), "title"

    return None, None


def _suggest_label(element):
    for attribute in ("name", "id", "placeholder"):
        value = (element.get("name") or "") if attribute == "name" else (element.get(attribute) or "")
        value = str(value).strip()
        if value:
            words = re.sub(r"[_\-\[\]]+", " ", value)
            words = re.sub(r"(?<!^)(?=[A-Z])", " ", words)
            return words.strip().capitalize()
    return "Describe the field"


def _suggest_alt(element):
    src = (element.get("src") or "").split("?")[0].rsplit("/", 1)[-1]
    if not src:
        return "Describe the image content"
    words = re.sub(r"\.(png|jpe?g|gif|svg|webp)$", "", src, flags=re.I)
    words = re.sub(r"[-_]+", " ", words).strip()
    if not words or ICON_ALT.match(src) or ALT_FILE_LIKE.search(src):
        return "Describe the image content, or use alt=\"\" if it is decorative"
    return "Describe what the image shows, e.g. \"{}\"".format(words.capitalize())


# ---------------------------------------------------------------------------
# Image alternative text
# ---------------------------------------------------------------------------
def check_images(soup, found, applicable):
    images = 0
    decorative = 0
    for image in soup.find_all("img"):
        if (image.get("aria-hidden") or "").lower() == "true":
            continue
        if (image.get("role") or "").lower() in ("presentation", "none"):
            images += 1
            decorative += 1
            continue
        images += 1
        alt = image.get("alt")
        location = _path(image)
        snippet = _snippet(image)
        if alt is None:
            found["image-alt"].append({
                "location": location,
                "snippet": snippet,
                "note": "No alt attribute. This is what a screen reader meets first.",
                "suggestion": _suggest_alt(image),
            })
            continue
        alt_text = alt.strip()
        if alt_text == "":
            in_link = image.find_parent(["a", "button"]) is not None
            if in_link:
                found["image-alt-empty-in-link"].append({
                    "location": location,
                    "snippet": snippet,
                    "note": "Empty alt inside a link or button leaves that control with no name.",
                    "suggestion": "Describe the destination, e.g. alt=\"Home page\".",
                })
            else:
                decorative += 1
            continue
        if ALT_FILE_LIKE.search(alt_text) or ALT_PREFIX.match(alt_text):
            found["image-alt-poor"].append({
                "location": location,
                "snippet": snippet,
                "note": "Current alt text: \"{}\"".format(alt_text),
                "suggestion": "Replace it with the information the image conveys.",
            })
    for input_image in soup.find_all("input", attrs={"type": "image"}):
        images += 1
        if not (input_image.get("alt") or "").strip():
            found["image-alt"].append({
                "location": _path(input_image),
                "snippet": _snippet(input_image),
                "note": "An image submit button needs alt text to act as its label.",
                "suggestion": "Add alt text that names the action, e.g. alt=\"Search\".",
            })
    applicable["image-alt"] = images
    applicable["image-alt-empty-in-link"] = images
    applicable["image-alt-poor"] = images
    return {"images": images, "decorative_images": decorative}


# ---------------------------------------------------------------------------
# Headings
# ---------------------------------------------------------------------------
def check_headings(soup, found, applicable):
    headings = soup.find_all(HEADING_TAG)
    applicable["heading-empty"] = len(headings)
    applicable["heading-skip"] = max(len(headings) - 1, 1)
    applicable["heading-missing-h1"] = 1
    applicable["heading-multiple-h1"] = 1

    levels = []
    for heading in headings:
        level = int(heading.name[1])
        text = _text(heading)
        alt_text = " ".join(
            (img.get("alt") or "") for img in heading.find_all("img")
        ).strip()
        levels.append((level, heading))
        if not text and not alt_text:
            found["heading-empty"].append({
                "location": _path(heading),
                "snippet": _snippet(heading),
                "note": "The heading contains no text or image alternative.",
                "suggestion": "Delete it, or add the section title it should carry.",
            })

    h1s = [item for item in levels if item[0] == 1]
    if not h1s:
        first = levels[0][1] if levels else None
        found["heading-missing-h1"].append({
            "location": _path(first) if first is not None else "document",
            "snippet": _snippet(first) if first is not None else "",
            "note": (
                "No h1 in the document. The count of headings read was {}.".format(len(levels))
                if levels else "The page contains no headings at all."
            ),
            "suggestion": "Start the outline with a single h1 naming the page.",
        })
    elif len(h1s) > 1:
        found["heading-multiple-h1"].append({
            "location": "document",
            "snippet": "{} x h1".format(len(h1s)),
            "note": "Heading outlines read: {}".format(
                ", ".join("h{}".format(level) for level, _ in levels[:12])
            ),
            "suggestion": "Keep one h1 and demote the others to h2.",
        })

    previous = None
    for level, heading in levels:
        if previous is not None and level > previous + 1:
            found["heading-skip"].append({
                "location": _path(heading),
                "snippet": _snippet(heading),
                "note": "h{} follows h{}, skipping {}.".format(level, previous, "h{}".format(previous + 1)),
                "suggestion": "Use h{} here, or add the missing h{} section.".format(previous + 1, previous + 1),
            })
        previous = level

    return {"headings": len(headings), "heading_levels": [level for level, _ in levels]}


# ---------------------------------------------------------------------------
# Form labels
# ---------------------------------------------------------------------------
def check_forms(soup, found, applicable):
    fields = 0
    for element in soup.find_all(["input", "select", "textarea"]):
        input_type = (element.get("type") or "").lower()
        if element.name == "input" and input_type in NON_TEXT_INPUTS:
            continue
        fields += 1
        name, source = _accessible_name(element, soup)
        location = _path(element)
        snippet = _snippet(element)
        placeholder = (element.get("placeholder") or "").strip()
        if name is None:
            rule = "form-label-placeholder-only" if placeholder else "form-label-missing"
            found[rule].append({
                "location": location,
                "snippet": snippet,
                "note": (
                    "Only a placeholder (\"{}\") is present.".format(placeholder)
                    if placeholder else "No label, aria-label or aria-labelledby was found."
                ),
                "suggestion": "Use <label for=\"...\"> with the text \"{}\".".format(
                    _suggest_label(element)
                ),
            })
        elif source == "title":
            found["form-label-title-only"].append({
                "location": location,
                "snippet": snippet,
                "note": "The title attribute is the only label.",
                "suggestion": "Add a visible label with the text \"{}\".".format(name),
            })
    applicable["form-label-missing"] = fields
    applicable["form-label-placeholder-only"] = fields
    applicable["form-label-title-only"] = fields
    return {"fields": fields}


# ---------------------------------------------------------------------------
# Document and semantics
# ---------------------------------------------------------------------------
def check_structure(soup, found, applicable):
    root = soup.find("html") or soup
    lang = (root.get("lang") or "").strip() if getattr(root, "get", None) else ""
    applicable["html-lang-missing"] = 1
    if not lang:
        found["html-lang-missing"].append({
            "location": "<html>",
            "snippet": _snippet(root)[:120],
            "note": "No lang attribute on the root element.",
            "suggestion": "Add lang=\"en\" (or the page's real language) to <html>.",
        })

    title_tag = soup.find("title")
    title_text = _text(title_tag) if title_tag is not None else ""
    applicable["document-title-missing"] = 1
    if not title_text:
        found["document-title-missing"].append({
            "location": "<head>",
            "snippet": _snippet(title_tag) if title_tag is not None else "<head> has no <title>",
            "note": "The document title is empty or missing.",
            "suggestion": "Add <title>Page name - Site name</title>.",
        })

    # duplicate ids
    ids = {}
    for element in soup.find_all(attrs={"id": True}):
        ids.setdefault(element["id"], []).append(element)
    applicable["duplicate-id"] = max(len(ids), 1)
    for value, elements in ids.items():
        if len(elements) > 1:
            found["duplicate-id"].append({
                "location": "#" + value,
                "snippet": _snippet(elements[0]),
                "note": "This id appears {} times; labels, aria-labelledby and anchors can only target one.".format(len(elements)),
                "suggestion": "Give every element a unique id: {}-1, {}-2 ...".format(value, value),
            })

    links = soup.find_all("a")
    applicable["link-empty-name"] = max(len(links), 1)
    applicable["link-vague-text"] = max(len(links), 1)
    for link in links:
        text = _text(link)
        aria = (link.get("aria-label") or "").strip()
        has_image_alt = any((img.get("alt") or "").strip() for img in link.find_all("img"))
        if not text and not aria and not has_image_alt and not (link.get("title") or "").strip():
            found["link-empty-name"].append({
                "location": _path(link),
                "snippet": _snippet(link),
                "note": "href=\"{}\" with no text, image alt or aria-label.".format(link.get("href") or ""),
                "suggestion": "Add link text or aria-label describing the destination.",
            })
        elif text.lower().strip(" .!") in VAGUE_LINK_TEXT:
            found["link-vague-text"].append({
                "location": _path(link),
                "snippet": _snippet(link),
                "note": "Link text: \"{}\"".format(text),
                "suggestion": "Name the destination, e.g. \"Download the fees circular (PDF)\".",
            })

    buttons = soup.find_all("button")
    applicable["button-empty-name"] = max(len(buttons), 1)
    for button in buttons:
        text = _text(button)
        aria = (button.get("aria-label") or "").strip()
        has_image_alt = any((img.get("alt") or "").strip() for img in button.find_all("img"))
        if not text and not aria and not has_image_alt and not (button.get("title") or "").strip():
            found["button-empty-name"].append({
                "location": _path(button),
                "snippet": _snippet(button),
                "note": "Icon-only button with nothing announced.",
                "suggestion": "Add visible text or aria-label=\"action name\".",
            })

    iframes = soup.find_all("iframe")
    applicable["iframe-title-missing"] = max(len(iframes), 1)
    for iframe in iframes:
        if not (iframe.get("title") or "").strip():
            found["iframe-title-missing"].append({
                "location": _path(iframe),
                "snippet": _snippet(iframe),
                "note": "src=\"{}\"".format(iframe.get("src") or ""),
                "suggestion": "Add title=\"what the frame contains\".",
            })

    tables = [t for t in soup.find_all("table") if len(t.find_all("tr")) > 1]
    applicable["table-headers-missing"] = max(len(tables), 1)
    for table in tables:
        if not table.find("th"):
            found["table-headers-missing"].append({
                "location": _path(table),
                "snippet": _snippet(table),
                "note": "{} rows, no <th> cells.".format(len(table.find_all("tr"))),
                "suggestion": "Mark header cells with <th scope=\"col\">.",
            })

    tabindexed = soup.find_all(attrs={"tabindex": True})
    applicable["positive-tabindex"] = max(len(tabindexed), 1)
    for element in tabindexed:
        try:
            value = int(str(element.get("tabindex")).strip())
        except ValueError:
            continue
        if value > 0:
            found["positive-tabindex"].append({
                "location": _path(element),
                "snippet": _snippet(element),
                "note": "tabindex=\"{}\" places it before natural page order.".format(value),
                "suggestion": "Remove the positive tabindex; reorder the HTML instead.",
            })

    clickable = [el for el in soup.find_all(attrs={"onclick": True})]
    applicable["click-handler-not-keyboard"] = max(len(clickable), 1)
    for element in clickable:
        if (element.name or "").lower() in INTERACTIVE_TAGS:
            continue
        role = (element.get("role") or "").lower()
        tabindex = element.get("tabindex")
        if role in ("button", "link") and tabindex is not None:
            continue
        found["click-handler-not-keyboard"].append({
            "location": _path(element),
            "snippet": _snippet(element),
            "note": "onclick on <{}> with no role or tabindex.".format(element.name),
            "suggestion": "Use <button type=\"button\"> for the same behaviour.",
        })

    applicable["deprecated-markup"] = 1
    for tag_name in DEPRECATED_TAGS:
        for element in soup.find_all(tag_name):
            found["deprecated-markup"].append({
                "location": _path(element),
                "snippet": _snippet(element),
                "note": "<{}> is obsolete HTML.".format(tag_name),
                "suggestion": "Replace it with a semantic element styled by CSS.",
            })

    # main landmark
    applicable["main-landmark-missing"] = 1
    if _main_landmark(soup) is None:
        body = soup.find("body") or soup
        found["main-landmark-missing"].append({
            "location": "<body>",
            "snippet": _snippet(body)[:140],
            "note": "No <main> element and no role=\"main\" anywhere on the page.",
            "suggestion": "Wrap the page's own content in <main id=\"main\">.",
        })

    # lists whose children are not list items
    lists = soup.find_all(["ul", "ol"])
    applicable["list-structure"] = len(lists)
    for list_element in lists:
        stray = [
            child for child in list_element.find_all(True, recursive=False)
            if child.name not in ("li", "script", "template")
        ]
        if not stray:
            continue
        found["list-structure"].append({
            "location": _path(list_element),
            "snippet": _snippet(list_element),
            "note": "{} child element{} that {} not <li>: {}.".format(
                len(stray), "" if len(stray) == 1 else "s",
                "is" if len(stray) == 1 else "are",
                ", ".join(sorted({"<{}>".format(child.name) for child in stray})),
            ),
            "suggestion": "Move each item into its own <li>.",
        })

    # controls removed from the tab order
    focusable = [el for el in soup.find_all(True) if _naturally_focusable(el)]
    applicable["negative-tabindex"] = len(focusable) or 1
    for element in focusable:
        try:
            value = int(str(element.get("tabindex")).strip())
        except (TypeError, ValueError):
            continue
        if value >= 0:
            continue
        found["negative-tabindex"].append({
            "location": _path(element),
            "snippet": _snippet(element),
            "note": "tabindex=\"-1\" on a <{}> that users need to reach.".format(element.name),
            "suggestion": "Remove the tabindex attribute so it stays in the tab order.",
        })

    # viewport that blocks zoom
    applicable["meta-viewport-zoom"] = 1
    for meta in soup.find_all("meta", attrs={"name": True}):
        if (meta.get("name") or "").strip().lower() != "viewport":
            continue
        content = meta.get("content") or ""
        blocked = ZOOM_BLOCKING.search(content)
        if blocked:
            found["meta-viewport-zoom"].append({
                "location": _path(meta),
                "snippet": _snippet(meta),
                "note": "content=\"{}\" stops pinch zoom ({}).".format(
                    content, blocked.group(0).strip()
                ),
                "suggestion": "Use content=\"width=device-width, initial-scale=1\" and drop "
                              "user-scalable / maximum-scale.",
            })

    return {
        "links": len(links),
        "buttons": len(buttons),
        "tables": len(tables),
        "iframes": len(iframes),
        "title": title_text,
        "lang": lang,
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
RULE_IDS = [
    "image-alt", "image-alt-empty-in-link", "image-alt-poor", "contrast-text",
    "form-label-missing", "form-label-placeholder-only", "form-label-title-only",
    "heading-missing-h1", "heading-multiple-h1", "heading-skip", "heading-empty",
    "html-lang-missing", "document-title-missing", "duplicate-id",
    "link-empty-name", "link-vague-text", "button-empty-name",
    "iframe-title-missing", "table-headers-missing", "positive-tabindex",
    "click-handler-not-keyboard", "deprecated-markup", "main-landmark-missing",
    "list-structure", "negative-tabindex", "meta-viewport-zoom",
]


def scan(html, axe_script_path=None):
    """Analyse an HTML string. Returns findings, metrics, statistics and engine info."""
    soup = parse(html)
    found = {rule: [] for rule in RULE_IDS}
    applicable = {rule: 0 for rule in RULE_IDS}

    stats = {}
    stats.update(check_images(soup, found, applicable))
    stats.update(check_headings(soup, found, applicable))
    stats.update(check_forms(soup, found, applicable))
    stats.update(check_structure(soup, found, applicable))

    contrast_result = contrast.analyse(html, soup, axe_script_path=axe_script_path)
    contrast_findings = contrast_result["findings"]
    found["contrast-text"].extend(item["element"] for item in contrast_findings)
    applicable["contrast-text"] = max(contrast_result["evaluated"], 1)
    engine = contrast_result["engine"]

    # If no text could be measured at all, say so rather than claiming a pass.
    if contrast_result["evaluated"] == 0:
        engine = dict(engine)
        engine["limitation"] = (
            engine.get("limitation", "") +
            " No text colour could be resolved on this page, so contrast is reported as "
            "not measurable instead of passed."
        ).strip()
        applicable["contrast-text"] = 0

    stats["elements"] = len(soup.find_all(True))
    stats["text_length"] = len(_text(soup))
    stats["measured_text_nodes"] = contrast_result["evaluated"]

    metrics = {}
    for rule in RULE_IDS:
        if applicable[rule]:
            metrics[rule] = {
                "applicable": applicable[rule],
                "failed": len(found[rule]),
            }

    return {
        "findings": found,
        "metrics": metrics,
        "stats": stats,
        "engine": engine,
        "axe": contrast_result.get("axe", []),
    }
