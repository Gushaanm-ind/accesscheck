"""Automatic fixes.

Each rule that can be corrected mechanically has a function here. The fixer
rewrites the parsed document and returns the new HTML, so the report can offer
"apply these fixes, re-scan, download the file".

Honesty rules for the generated markup:

* contrast fixes set an inline ``color`` that provably meets the measured ratio;
* alt text and labels are derived from the file name, URL or existing text, and
  fall back to an obvious placeholder ("Describe this image") that a human must
  edit - the app says so in the interface;
* nothing is deleted unless the element carries no content at all (empty
  headings), and tag renames keep every attribute and child.

Every fixer is independent and idempotent: a rule that is no longer broken
produces no change the second time it runs.
"""

import re

from . import scanner
from .contrast import contrast_ratio, parse_color, relative_luminance
from .suggestions import RULES

PLACEHOLDER_ALT = "Describe this image"


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _path_map(soup):
    mapping = {}
    for element in soup.find_all(True):
        mapping.setdefault(scanner._path(element), element)
    return mapping


def _clean(path):
    return (path or "").replace("[document] > ", "").replace("[document] >", "").strip()


def _same_target(candidate, location):
    """Compare two selector paths that may start at different depths.

    The browser reports at most four levels starting near the element, while the
    Python path starts at <html>. Matching on the last three segments bridges that.
    """
    left = _clean(candidate).split(" > ")
    right = _clean(location).split(" > ")
    if _clean(candidate) == _clean(location):
        return True
    for depth in (3, 2):
        if len(left) >= depth and len(right) >= depth and left[-depth:] == right[-depth:]:
            return True
    return False


def _resolve_contrast(soup, contrast_elements):
    """Turn the report's measured elements into live elements from this tree.

    Paths are resolved before anything is mutated, so removing an element later
    cannot make a contrast target unfindable.
    """
    if not contrast_elements:
        return []
    mapping = _path_map(soup)
    resolved = []
    for item in contrast_elements:
        location = item.get("location")
        element = mapping.get(_clean(location)) or mapping.get(location)
        if element is None and location:
            for candidate, candidate_element in mapping.items():
                if _same_target(candidate, location):
                    element = candidate_element
                    break
        if element is None:
            continue
        foreground = parse_color(item.get("foreground") or "")
        background = parse_color(item.get("background") or "")
        if not foreground or not background:
            continue
        resolved.append({
            "element": element,
            "foreground": foreground,
            "background": background,
            "required": float(item.get("required") or 4.5),
        })
    return resolved


def _words_from(value, fallback):
    """'hero-students.jpg' -> 'Hero students'; '/fees' -> 'Fees'."""
    text = (value or "").split("?")[0].split("#")[0].rstrip("/")
    text = text.rsplit("/", 1)[-1] if "/" in text else text
    text = re.sub(r"\.(png|jpe?g|gif|svg|webp|bmp|avif|html?|php)$", "", text, flags=re.I)
    text = re.sub(r"[-_+]+", " ", text).strip()
    text = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)
    text = " ".join(text.split())
    if not text or text.lower() in ("spacer", "blank", "index", "home", "img", "image"):
        return fallback
    return text[0].upper() + text[1:]


def _readable_colour(foreground, background, required):
    """Move the text colour towards black or white until the ratio is met."""
    if contrast_ratio(foreground, background) >= required:
        return foreground[:3]
    towards_black = relative_luminance(background) > 0.5
    target = 0 if towards_black else 255
    for step in range(1, 41):
        factor = step / 40.0
        candidate = tuple(
            int(round(channel + (target - channel) * factor)) for channel in foreground[:3]
        )
        if contrast_ratio(candidate, background) >= required + 0.02:
            return candidate
    return (0, 0, 0) if towards_black else (255, 255, 255)


def _named(element, soup):
    return scanner._accessible_name(element, soup)


def _set_label(soup, element, text, index):
    if not element.get("id"):
        element["id"] = "field-{}".format(index)
    label = soup.new_tag("label")
    label["for"] = element["id"]
    label.string = text
    element.insert_before(label)
    return 1


# --------------------------------------------------------------------------
# fixes
# --------------------------------------------------------------------------
def fix_html_lang(soup, ctx):
    root = soup.find("html")
    if root is None:
        return 0
    if (root.get("lang") or "").strip():
        return 0
    root["lang"] = "en"
    return 1


def fix_document_title(soup, ctx):
    title = soup.find("title")
    if title is not None and title.get_text(strip=True):
        return 0
    heading = soup.find(["h1", "h2", "h3"])
    text = heading.get_text(" ", strip=True) if heading is not None else ""
    text = text or "Untitled page"
    if title is None:
        head = soup.find("head")
        if head is None:
            head = soup.new_tag("head")
            if soup.find("html") is not None:
                soup.find("html").insert(0, head)
            else:
                soup.insert(0, head)
        title = soup.new_tag("title")
        title.string = text
        head.append(title)
    else:
        title.string = text
    return 1


def fix_image_alt(soup, ctx):
    count = 0
    for image in soup.find_all("img"):
        if (image.get("aria-hidden") or "").lower() == "true":
            continue
        if image.get("alt") is not None:
            continue
        if (image.get("role") or "").lower() in ("presentation", "none"):
            image["alt"] = ""
        else:
            image["alt"] = _words_from(image.get("src"), PLACEHOLDER_ALT)
        count += 1
    for field in soup.find_all("input", attrs={"type": "image"}):
        if not (field.get("alt") or "").strip():
            field["alt"] = _words_from(field.get("src"), "Submit")
            count += 1
    return count


def fix_image_alt_empty_in_link(soup, ctx):
    count = 0
    for image in soup.find_all("img"):
        if (image.get("alt") or "").strip() != "":
            continue
        parent = image.find_parent(["a", "button"])
        if parent is None:
            continue
        if parent.name == "a":
            text = _words_from(parent.get("href"), "Link")
            text = "{} page".format(text) if text != "Link" else "Go to the linked page"
        else:
            text = _words_from(image.get("src"), "Action")
        image["alt"] = text
        count += 1
    return count


def fix_image_alt_poor(soup, ctx):
    count = 0
    for image in soup.find_all("img"):
        alt = (image.get("alt") or "").strip()
        if not alt:
            continue
        if not (scanner.ICON_ALT.match(alt) or scanner.ALT_PREFIX.match(alt)):
            continue
        cleaned = re.sub(r"^(image|img|photo|picture|graphic)\s+(of|showing)\s+", "", alt, flags=re.I)
        cleaned = re.sub(r"\.(png|jpe?g|gif|svg|webp|bmp)$", "", cleaned, flags=re.I)
        cleaned = " ".join(re.sub(r"[-_]+", " ", cleaned).split())
        if cleaned and cleaned.lower() not in ("image", "img", "photo", "picture", "icon", "logo", "banner"):
            image["alt"] = cleaned[0].upper() + cleaned[1:]
        else:
            image["alt"] = _words_from(image.get("src"), PLACEHOLDER_ALT)
        count += 1
    return count


def fix_form_labels(soup, ctx):
    count = 0
    index = 0
    for field in soup.find_all(["input", "select", "textarea"]):
        if field.name == "input" and (field.get("type") or "").lower() in scanner.NON_TEXT_INPUTS:
            continue
        name, source = _named(field, soup)
        if name and source != "title":
            continue
        index += 1
        suggestion = scanner._suggest_label(field)
        if name and source == "title":
            text = name
        elif (field.get("placeholder") or "").strip():
            text = field["placeholder"].strip()
        else:
            text = suggestion
        count += _set_label(soup, field, text, index)
    return count


def fix_heading_missing_h1(soup, ctx):
    if soup.find("h1") is not None:
        return 0
    headings = soup.find_all(scanner.HEADING_TAG)
    if headings:
        headings[0].name = "h1"
        return 1
    body = soup.find("body") or soup
    heading = soup.new_tag("h1")
    title = soup.find("title")
    heading.string = (title.get_text(strip=True) if title is not None else "") or "Page title"
    body.insert(0, heading)
    return 1


def fix_heading_multiple_h1(soup, ctx):
    count = 0
    for heading in soup.find_all("h1")[1:]:
        heading.name = "h2"
        count += 1
    return count


def fix_heading_skip(soup, ctx):
    count = 0
    previous = None
    for heading in soup.find_all(scanner.HEADING_TAG):
        level = int(heading.name[1])
        if previous is not None and level > previous + 1:
            heading.name = "h{}".format(previous + 1)
            level = previous + 1
            count += 1
        previous = level
    return count


def fix_heading_empty(soup, ctx):
    count = 0
    for heading in soup.find_all(scanner.HEADING_TAG):
        text = heading.get_text(" ", strip=True)
        alt_text = " ".join((img.get("alt") or "") for img in heading.find_all("img")).strip()
        if not text and not alt_text:
            heading.decompose()
            count += 1
    return count


def fix_contrast(soup, ctx):
    count = 0
    for target in ctx.get("contrast", []):
        element = target["element"]
        colour = _readable_colour(target["foreground"], target["background"], target["required"])
        if tuple(colour) == tuple(target["foreground"][:3]):
            continue
        style = (element.get("style") or "").strip().rstrip(";")
        addition = "color: rgb({}, {}, {})".format(*colour)
        element["style"] = (style + "; " + addition) if style else addition
        count += 1
    return count


def fix_duplicate_id(soup, ctx):
    count = 0
    seen = set()
    for element in soup.find_all(attrs={"id": True}):
        value = element["id"]
        if value not in seen:
            seen.add(value)
            continue
        suffix = 2
        candidate = "{}-{}".format(value, suffix)
        while candidate in seen:
            suffix += 1
            candidate = "{}-{}".format(value, suffix)
        element["id"] = candidate
        seen.add(candidate)
        count += 1
    return count


def fix_link_empty_name(soup, ctx):
    count = 0
    for link in soup.find_all("a"):
        text = link.get_text(" ", strip=True)
        aria = (link.get("aria-label") or "").strip()
        has_alt = any((img.get("alt") or "").strip() for img in link.find_all("img"))
        if text or aria or has_alt or (link.get("title") or "").strip():
            continue
        link["aria-label"] = _words_from(link.get("href"), "Go to the linked page")
        count += 1
    return count


def fix_link_vague_text(soup, ctx):
    count = 0
    for link in soup.find_all("a"):
        text = link.get_text(" ", strip=True)
        if text.lower().strip(" .!") not in scanner.VAGUE_LINK_TEXT:
            continue
        link.string = _words_from(link.get("href"), "Open the linked page")
        count += 1
    return count


def fix_button_empty_name(soup, ctx):
    count = 0
    for button in soup.find_all("button"):
        text = button.get_text(" ", strip=True)
        aria = (button.get("aria-label") or "").strip()
        has_alt = any((img.get("alt") or "").strip() for img in button.find_all("img"))
        if text or aria or has_alt:
            continue
        inner_alt = " ".join((img.get("alt") or "") for img in button.find_all("img")).strip()
        button["aria-label"] = inner_alt or _words_from(button.get("name"), "Action")
        count += 1
    return count


def fix_iframe_title(soup, ctx):
    count = 0
    for frame in soup.find_all("iframe"):
        if (frame.get("title") or "").strip():
            continue
        frame["title"] = _words_from(frame.get("src"), "Embedded content")
        count += 1
    return count


def fix_table_headers(soup, ctx):
    count = 0
    for table in soup.find_all("table"):
        if table.find("th") is not None:
            continue
        rows = table.find_all("tr")
        if len(rows) < 2:
            continue
        for cell in rows[0].find_all("td"):
            cell.name = "th"
            cell["scope"] = "col"
            count += 1
    return count


def fix_positive_tabindex(soup, ctx):
    count = 0
    for element in soup.find_all(attrs={"tabindex": True}):
        try:
            value = int(str(element.get("tabindex")).strip())
        except ValueError:
            continue
        if value > 0:
            del element["tabindex"]
            count += 1
    return count


def fix_click_handler(soup, ctx):
    count = 0
    for element in soup.find_all(attrs={"onclick": True}):
        if (element.name or "").lower() in scanner.INTERACTIVE_TAGS:
            continue
        role = (element.get("role") or "").lower()
        if role in ("button", "link") and element.get("tabindex") is not None:
            continue
        element["role"] = "button"
        element["tabindex"] = "0"
        count += 1
    return count


def fix_deprecated(soup, ctx):
    count = 0
    replacements = {"font": "span", "center": "div", "big": "span", "tt": "code",
                    "marquee": "div", "blink": "span"}
    for old_name, new_name in replacements.items():
        for element in soup.find_all(old_name):
            element.name = new_name
            count += 1
    return count


FIXERS = {
    "html-lang-missing": fix_html_lang,
    "document-title-missing": fix_document_title,
    "image-alt": fix_image_alt,
    "image-alt-empty-in-link": fix_image_alt_empty_in_link,
    "image-alt-poor": fix_image_alt_poor,
    "form-label-missing": fix_form_labels,
    "form-label-placeholder-only": fix_form_labels,
    "form-label-title-only": fix_form_labels,
    "heading-missing-h1": fix_heading_missing_h1,
    "heading-multiple-h1": fix_heading_multiple_h1,
    "heading-skip": fix_heading_skip,
    "heading-empty": fix_heading_empty,
    "contrast-text": fix_contrast,
    "duplicate-id": fix_duplicate_id,
    "link-empty-name": fix_link_empty_name,
    "link-vague-text": fix_link_vague_text,
    "button-empty-name": fix_button_empty_name,
    "iframe-title-missing": fix_iframe_title,
    "table-headers-missing": fix_table_headers,
    "positive-tabindex": fix_positive_tabindex,
    "click-handler-not-keyboard": fix_click_handler,
    "deprecated-markup": fix_deprecated,
}

# Order matters: structural renames before anything that looks up a path, and
# the contrast fix before tag renames (it uses paths captured beforehand).
FIX_ORDER = [
    "html-lang-missing",
    "document-title-missing",
    "image-alt",
    "image-alt-empty-in-link",
    "image-alt-poor",
    "form-label-missing",
    "form-label-placeholder-only",
    "form-label-title-only",
    "heading-empty",
    "heading-missing-h1",
    "heading-multiple-h1",
    "heading-skip",
    "contrast-text",
    "duplicate-id",
    "link-empty-name",
    "link-vague-text",
    "button-empty-name",
    "iframe-title-missing",
    "table-headers-missing",
    "positive-tabindex",
    "click-handler-not-keyboard",
    "deprecated-markup",
]

# Rules whose generated text is a starting point a human should review.
REVIEW_REQUIRED = {
    "image-alt", "image-alt-poor", "image-alt-empty-in-link", "form-label-missing",
    "form-label-placeholder-only", "form-label-title-only", "contrast-text",
    "button-empty-name", "link-vague-text",
}


def fixable_rules(report):
    """Rule ids in a finished report that this module can correct."""
    return [issue["rule"] for issue in report.get("issues", []) if issue["rule"] in FIXERS]


def apply_fixes(html, rules=None, contrast_elements=None):
    """Return (fixed_html, {rule_id: number_fixed}).

    ``rules`` limits which fixers run (None = every applicable rule).
    """
    soup = scanner.parse(html)
    context = {"contrast": _resolve_contrast(soup, contrast_elements)}
    applied = {}

    selected = set(rules) if rules is not None else None
    for rule in FIX_ORDER:
        if selected is not None and rule not in selected:
            continue
        fixer = FIXERS.get(rule)
        if fixer is None:
            continue
        try:
            count = fixer(soup, context)
        except Exception:
            count = 0
        if count:
            applied[rule] = count

    return str(soup), applied


def resolve_rules(report, requested=None):
    """Keep only rule ids that are both in the report and auto-fixable."""
    available = fixable_rules(report)
    if requested is None:
        return available
    wanted = [rule for rule in requested if rule in available]
    return wanted or available


def labels_for(rules):
    return [RULES[rule]["title"] for rule in rules if rule in RULES]
