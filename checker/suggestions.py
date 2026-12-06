"""Rule catalogue.

Every accessibility rule lives here with the information the user needs when the
checker reports it: a name, a severity, the WCAG success criterion, why it
matters, how to fix it and a corrected code example.

The explanations are rule based on purpose: no external AI service is called.
"""

CATEGORIES = [
    {"key": "images", "label": "Images and alternative text", "weight": 25},
    {"key": "contrast", "label": "Colour contrast", "weight": 25},
    {"key": "forms", "label": "Form labels", "weight": 20},
    {"key": "headings", "label": "Heading structure", "weight": 15},
    {"key": "structure", "label": "Document and semantics", "weight": 15},
]

CATEGORY_LABELS = {c["key"]: c["label"] for c in CATEGORIES}
CATEGORY_WEIGHTS = {c["key"]: c["weight"] for c in CATEGORIES}

# Severity weight feeds the priority score, not the accessibility score.
SEVERITIES = {
    "critical": {"rank": 4, "weight": 10, "label": "Critical"},
    "serious": {"rank": 3, "weight": 6, "label": "Serious"},
    "moderate": {"rank": 2, "weight": 3, "label": "Moderate"},
    "minor": {"rank": 1, "weight": 1, "label": "Minor"},
}


def _rule(title, category, severity, wcag, why, fix, before="", after=""):
    return {
        "title": title,
        "category": category,
        "severity": severity,
        "wcag": wcag,
        "why": why,
        "fix": fix,
        "before": before.strip(),
        "after": after.strip(),
    }


RULES = {
    # ------------------------------------------------------------------ images
    "image-alt": _rule(
        "Image has no alternative text",
        "images",
        "critical",
        "1.1.1 Non-text Content (Level A)",
        "A screen reader announces an image by its alternative text. With no alt "
        "attribute the screen reader reads the file name or skips the image "
        "entirely, so a blind user loses information or hears \"hero.jpg\".",
        "Add an alt attribute that describes the information the image conveys. "
        "If the image is purely decorative, use alt=\"\" so assistive technology "
        "ignores it. If the image is inside a link, the alt text becomes the link "
        "name, so describe the destination.",
        '<img src="team-photo.jpg" width="600">',
        '<img src="team-photo.jpg" width="600"\n     alt="The five students on the project team at the campus demo day">',
    ),
    "image-alt-empty-in-link": _rule(
        "Linked image has an empty alternative",
        "images",
        "serious",
        "1.1.1 Non-text Content (Level A)",
        "An image inside a link with alt=\"\" leaves the link with no accessible "
        "name, so screen reader users hear \"link\" with no destination. Visually "
        "the logo is obvious, but nothing announces where it goes.",
        "Give the image alt text describing the link destination, or add visually "
        "hidden text inside the link.",
        '<a href="/"><img src="logo.svg" alt=""></a>',
        '<a href="/"><img src="logo.svg" alt="Campus Access home page"></a>',
    ),
    "image-alt-poor": _rule(
        "Alternative text is not descriptive",
        "images",
        "serious",
        "1.1.1 Non-text Content (Level A)",
        "Alt text such as a file name, \"image\", or \"photo of\" adds no "
        "information. A screen reader user hears the same words but still does "
        "not know what the picture shows.",
        "Describe what the image communicates in context: the people, the result, "
        "the number. Skip words like \"image of\" because the screen reader already "
        "says \"image\". Leave alt empty only when the image is decorative.",
        '<img src="chart-q3.png" alt="chart-q3.png">',
        '<img src="chart-q3.png"\n     alt="Bar chart: accessibility defects fell from 42 in Q3 to 11 in Q4">',
    ),
    # ---------------------------------------------------------------- contrast
    "contrast-text": _rule(
        "Text contrast is below WCAG AA",
        "contrast",
        "critical",
        "1.4.3 Contrast (Minimum) (Level AA)",
        "Low contrast text is hard to read for everyone and effectively invisible "
        "for people with low vision or colour blindness. WCAG AA asks for at least "
        "4.5:1 for normal text and 3:1 for large text (24px, or 18.66px bold).",
        "Darken the text or lighten the background until the ratio reaches 4.5:1. "
        "Use a contrast checker while choosing the palette; never rely on grey text "
        "for important content.",
        ".muted { color: #b3b3b3; background: #ffffff; }",
        ".muted { color: #5a6572; background: #ffffff; } /* 5.3:1 */",
    ),
    # ------------------------------------------------------------------- forms
    "form-label-missing": _rule(
        "Form field has no accessible name",
        "forms",
        "critical",
        "3.3.2 Labels or Instructions (Level A), 4.1.2 Name, Role, Value (Level A)",
        "A sighted user guesses a field from its position; a screen reader user "
        "only hears \"edit text\" with no hint of what to type. Placeholder text "
        "is not a label: it disappears as soon as typing starts and is not "
        "announced reliably.",
        "Add a <label for> pointing at the field id, or aria-label / "
        "aria-labelledby. Keep it visible; placeholders are for examples only.",
        '<input type="email" placeholder="Email">',
        '<label for="email">Email address</label>\n<input type="email" id="email" name="email">',
    ),
    "form-label-placeholder-only": _rule(
        "Field is labelled only by placeholder text",
        "forms",
        "serious",
        "3.3.2 Labels or Instructions (Level A)",
        "The placeholder vanishes once the user types, so the field loses its name "
        "exactly when the user needs it. Some screen readers also skip placeholders "
        "when reading forms in browse mode.",
        "Keep the placeholder for an example value and add a real <label>.",
        '<input type="text" name="city" placeholder="City">',
        '<label for="city">City</label>\n<input type="text" id="city" name="city" placeholder="Chandigarh">',
    ),
    "form-label-title-only": _rule(
        "Field label comes from the title attribute",
        "forms",
        "moderate",
        "3.3.2 Labels or Instructions (Level A)",
        "The browser shows a title attribute only as a hover tooltip, so touch and "
        "keyboard users never see it, and it is not a reliable visible label.",
        "Add a visible <label> and keep the title only as extra help.",
        '<input type="tel" title="Phone number">',
        '<label for="phone">Phone number</label>\n<input type="tel" id="phone">',
    ),
    # ---------------------------------------------------------------- headings
    "heading-missing-h1": _rule(
        "Page has no level-one heading",
        "headings",
        "serious",
        "1.3.1 Info and Relationships (Level A), 2.4.6 Headings and Labels (Level AA)",
        "Screen reader users navigate by heading level. Without an h1 the page has "
        "no announced title and the outline starts in the middle of the hierarchy, "
        "so the structure sounds broken.",
        "Add one h1 that names the page, placed above the content it introduces. "
        "Style it with CSS if you need a different visual size.",
        '<div class="page-title">Accessibility report</div>\n<h2>Summary</h2>',
        '<h1>Accessibility report</h1>\n<h2>Summary</h2>',
    ),
    "heading-multiple-h1": _rule(
        "Page has more than one level-one heading",
        "headings",
        "moderate",
        "1.3.1 Info and Relationships (Level A)",
        "Several h1 elements suggest several page titles. The heading outline "
        "becomes ambiguous for anyone jumping between sections.",
        "Keep one h1 for the page title and use h2 for the sections that follow.",
        "<h1>Courses</h1>\n<h1>Facilities</h1>",
        "<h1>Courses</h1>\n<h2>Facilities</h2>",
    ),
    "heading-skip": _rule(
        "Heading level is skipped",
        "headings",
        "moderate",
        "1.3.1 Info and Relationships (Level A)",
        "Jumping from h2 to h4 implies a missing section. Users who navigate by "
        "level hear a gap and cannot tell whether content was lost.",
        "Use the next level down (h2 to h3). Visual size can be set with CSS; the "
        "level should describe the structure, not the font size.",
        "<h2>Schedule</h2>\n<h4>Week one</h4>",
        "<h2>Schedule</h2>\n<h3>Week one</h3>",
    ),
    "heading-empty": _rule(
        "Heading is empty",
        "headings",
        "moderate",
        "2.4.6 Headings and Labels (Level AA)",
        "An empty heading appears in the outline and in screen reader navigation "
        "but announces nothing, so the user lands on a blank item.",
        "Remove the empty heading, or give it the text it is meant to carry.",
        '<h3 class="divider"></h3>',
        '<h3>Upcoming deadlines</h3>',
    ),
    # --------------------------------------------------------------- structure
    "html-lang-missing": _rule(
        "Page language is not declared",
        "structure",
        "serious",
        "3.1.1 Language of Page (Level A)",
        "Screen readers pick a pronunciation voice from the page language. Without "
        "lang the page may be read with the wrong accent, or with English rules "
        "applied to Hindi or Punjabi text.",
        "Add lang to the root element with the correct BCP 47 code.",
        "<html>",
        '<html lang="en">',
    ),
    "document-title-missing": _rule(
        "Page has no descriptive title",
        "structure",
        "serious",
        "2.4.2 Page Titled (Level A)",
        "The title is the first thing a screen reader announces and the label on "
        "the browser tab. Without it, users cannot tell pages apart in a tab list.",
        "Add a <title> that names the page and the site.",
        "<title></title>",
        "<title>Accessibility report - Campus Access</title>",
    ),
    "link-empty-name": _rule(
        "Link has no accessible name",
        "structure",
        "serious",
        "2.4.4 Link Purpose (In Context) (Level A), 4.1.2 Name, Role, Value (Level A)",
        "A link with no text is announced as just \"link\", so the user cannot know "
        "where it goes before activating it.",
        "Put text inside the link, add alt text to the image inside it, or add an "
        "aria-label describing the destination.",
        '<a href="/dashboard"><svg class="icon"></svg></a>',
        '<a href="/dashboard" aria-label="Open dashboard">\n  <svg class="icon" aria-hidden="true"></svg>\n</a>',
    ),
    "link-vague-text": _rule(
        "Link text does not say where it goes",
        "structure",
        "minor",
        "2.4.4 Link Purpose (In Context) (Level A)",
        "Screen reader users often list every link on the page. Ten links reading "
        "\"click here\" are indistinguishable in that list.",
        "Describe the destination: \"Download the accessibility report\" instead of "
        "\"click here\".",
        '<a href="/report.pdf">click here</a>',
        '<a href="/report.pdf">Download the accessibility report (PDF, 2 pages)</a>',
    ),
    "button-empty-name": _rule(
        "Button has no accessible name",
        "structure",
        "serious",
        "4.1.2 Name, Role, Value (Level A)",
        "A button whose only content is an icon is announced as \"button\" and the "
        "user has to guess what it does.",
        "Add text, an aria-label, or alt text on the icon image. Mark decorative "
        "icons aria-hidden=\"true\".",
        '<button type="button"><svg class="icon-search"></svg></button>',
        '<button type="button" aria-label="Search the site">\n  <svg class="icon-search" aria-hidden="true"></svg>\n</button>',
    ),
    "iframe-title-missing": _rule(
        "Frame has no title",
        "structure",
        "serious",
        "4.1.2 Name, Role, Value (Level A)",
        "A frame is announced as \"frame\" and keyboard users tab into content "
        "they cannot identify.",
        "Add a title that describes the embedded content.",
        '<iframe src="/map"></iframe>',
        '<iframe src="/map" title="Campus map with building names"></iframe>',
    ),
    "table-headers-missing": _rule(
        "Data table has no header cells",
        "structure",
        "moderate",
        "1.3.1 Info and Relationships (Level A)",
        "Without <th> cells a screen reader cannot tie a value to its column, so "
        "the table is read as a flat list of words.",
        "Mark header cells with <th scope=\"col\"> or <th scope=\"row\">.",
        "<table><tr><td>Course</td><td>Seats</td></tr>\n  <tr><td>B.Tech CSE</td><td>120</td></tr></table>",
        "<table>\n  <tr><th scope=\"col\">Course</th><th scope=\"col\">Seats</th></tr>\n  <tr><td>B.Tech CSE</td><td>120</td></tr>\n</table>",
    ),
    "duplicate-id": _rule(
        "The same id is used more than once",
        "structure",
        "serious",
        "1.3.1 Info and Relationships (Level A), 4.1.2 Name, Role, Value (Level A)",
        "Labels, aria-labelledby references and in-page links all point at an id. "
        "When two elements share one, the browser only connects the first: the "
        "second field loses its label and a link can jump to the wrong block.",
        "Give every id a unique value. Keep ids for real landmarks and form "
        "fields, and use classes for styling.",
        '<label for="email">Email</label>\n<input id="email" name="work-email">\n<input id="email" name="home-email">',
        '<label for="work-email">Work email</label>\n<input id="work-email" name="work-email">\n<label for="home-email">Home email</label>\n<input id="home-email" name="home-email">',
    ),
    "positive-tabindex": _rule(
        "Positive tabindex changes the focus order",
        "structure",
        "moderate",
        "2.4.3 Focus Order (Level A)",
        "A positive tabindex lifts an element out of the natural order. Focus then "
        "jumps around the page in a way that does not match what the user sees.",
        "Remove the positive value. Use tabindex=\"0\" if a custom control must be "
        "focusable, and fix the DOM order instead.",
        '<div tabindex="3">Newsletter</div>',
        '<div tabindex="0" role="button">Newsletter</div>',
    ),
    "click-handler-not-keyboard": _rule(
        "Clickable element cannot be reached with the keyboard",
        "structure",
        "serious",
        "2.1.1 Keyboard (Level A)",
        "An onclick handler on a div or span only responds to a mouse. Keyboard and "
        "switch users cannot trigger it at all.",
        "Use a <button> or an <a href>. If you must keep the element, add "
        "role=\"button\", tabindex=\"0\" and a keydown handler for Enter and Space.",
        '<div onclick="toggleMenu()">Menu</div>',
        '<button type="button" onclick="toggleMenu()">Menu</button>',
    ),
    "deprecated-markup": _rule(
        "Obsolete presentational markup",
        "structure",
        "minor",
        "4.1.1 Parsing (Level A), 1.3.1 Info and Relationships (Level A)",
        "Tags such as <font>, <center> and <marquee> are obsolete. They carry no "
        "semantics and can move or blink content in a way users cannot stop.",
        "Use CSS for presentation and semantic elements for structure.",
        '<center><font color="red">Fee due</font></center>',
        '<p class="notice">Fee due</p>',
    ),
    "main-landmark-missing": _rule(
        "Page has no main landmark",
        "structure",
        "moderate",
        "1.3.1 Info and Relationships (Level A), 2.4.1 Bypass Blocks (Level A)",
        "A <main> landmark (or role=\"main\") lets a screen reader jump straight to "
        "the content and skip the header, menus and footer on every page. Without "
        "it the user tabs through around 40 navigation stops just to read one "
        "sentence of content.",
        "Wrap the unique page content in <main id=\"main\">. Keep the header, nav "
        "and footer outside it.",
        '<body>\n  <header>...</header>\n  <h1>Admissions</h1>\n  <p>...</p>\n</body>',
        '<body>\n  <header>...</header>\n  <main id="main">\n    <h1>Admissions</h1>\n    <p>...</p>\n  </main>\n</body>',
    ),
    "list-structure": _rule(
        "List contains elements that are not list items",
        "structure",
        "moderate",
        "1.3.1 Info and Relationships (Level A)",
        "A screen reader announces a list and counts its items. If the items are "
        "plain <div> or <p> children, it announces \"list with 0 items\" and the "
        "structure is lost even though the page looks like a list.",
        "Put each item inside <li>. Nest a second <ul> inside an <li> for "
        "sub-items instead of putting <div>s in the list.",
        '<ul class="steps">\n  <div>Apply</div>\n  <div>Verify</div>\n</ul>',
        '<ul class="steps">\n  <li>Apply</li>\n  <li>Verify</li>\n</ul>',
    ),
    "negative-tabindex": _rule(
        "Control is removed from the keyboard tab order",
        "structure",
        "serious",
        "2.1.1 Keyboard (Level A)",
        "tabindex=\"-1\" takes a link, button or field out of the tab order. It can "
        "still be clicked with a mouse, but a keyboard user can only reach it if "
        "the page moves focus there with script, which most pages do not do.",
        "Remove tabindex=\"-1\" from controls users need. Keep it only on the "
        "container of a dialog or an error summary that script focuses.",
        '<a href="/apply" tabindex="-1">Apply now</a>',
        '<a href="/apply">Apply now</a>',
    ),
    "meta-viewport-zoom": _rule(
        "Page blocks pinch zoom",
        "structure",
        "serious",
        "1.4.4 Resize Text (Level AA)",
        "user-scalable=no, or a maximum-scale below 2, stops people zooming on a "
        "phone. Anyone who needs larger text - a very common low-vision need - is "
        "left with text they cannot enlarge.",
        "Let the page scale: use content=\"width=device-width, initial-scale=1\" "
        "and remove user-scalable and maximum-scale.",
        '<meta name="viewport"\n      content="width=device-width, initial-scale=1, user-scalable=no">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
    ),
}


def get(rule_id):
    """Return the rule metadata, or a safe placeholder for unknown (axe) rules."""
    return RULES.get(rule_id)


def severity_meta(severity):
    return SEVERITIES.get(severity, SEVERITIES["minor"])
