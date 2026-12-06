# AccessCheck — Complete Project Guide

**A website accessibility checker that reads a page and explains, in plain words, what is wrong and how to fix it.**

Built by **Gushaan Mittal** for **RBU-HK-24 · Website Accessibility Checker** (Open Innovation),
Rayat Bahra University × Sunstone 6-hour hackathon.

This guide is written in simple language. It answers: why this exists, who it is for, how to use it,
how the score works, what logic runs behind every number, and why each technology was chosen.

---

## 1. What this project is, in one minute

You give it a website address, paste the page's HTML, or upload the `.html` file. The app checks it
for the four barriers that most often shut people out of a website:

1. images with no text description (`alt` text),
2. text that is too faint to read against its background (colour contrast),
3. form fields with no label,
4. a broken heading structure (missing `h1`, skipped levels).

It then gives a score out of 100, lists every problem with the exact element, explains why that
problem matters, shows the corrected code, and ranks what to fix first.

Finally, a built-in demo shows the same page before and after being fixed: **64 → 100**.

### The five mandatory items from RBU-HK-24 — all implemented

| # | What the brief asks | Status | Where |
|---|---|---|---|
| 1 | Load a page: pasted HTML or an uploaded file | Done (plus live URL scanning) | `app.py`, `checker/urlfetch.py`, editor + upload + URL tabs |
| 2 | Run checks: missing alt text, low contrast, missing labels, heading problems | Done | `checker/scanner.py`, `checker/contrast.py` |
| 3 | Explain fixes, with the element | Done, and each fix can be applied and downloaded | `checker/suggestions.py`, `checker/fixer.py`, element list on every issue |
| 4 | Give a score and a prioritised list | Done | `checker/scoring.py`, formula printed on the report |
| 5 | Demonstrate improvement (score rising) | Done: 64 → 100 | `checker/demo.py`, `samples/`, `/demo` |

Beyond the brief, the app also runs axe-core as extra evidence, checks document semantics
(`lang`, `title`, duplicate ids, nameless links and buttons, frames, tables, tabindex,
click-only divs), lists checks that passed and rules that did not apply, and warns where
automated testing stops.

---

## 2. Why it was made (the real problem)

The problem statement says it best: *"Many websites exclude users with disabilities through missing
text alternatives, poor contrast and keyboard traps. Developers find out only after complaints."*

Think about what that sentence actually means:

- A blind student using a screen reader hears **"image"** instead of the timetable photo caption, so
  the timetable is simply missing for them.
- A low-vision student cannot read grey `#b9b9b9` text on a white background — the contrast is about
  `1.97:1`, while the WCAG minimum is `4.5:1`. It is not "a bit light"; it is invisible.
- A student using only a keyboard cannot reach a `<div onclick="...">` menu at all, because a div is
  not focusable. The mouse-only user never notices.
- A form with `placeholder="Full name"` and no `<label>` is announced as just *"edit text"*. The user
  has to guess what to type, then the placeholder disappears as soon as they start typing.

None of these are exotic bugs. They are the default output of beginner HTML. And nobody notices
until a person complains — or simply leaves.

**So the question became:** *how can we build a checker that reviews a page and explains the issues
with fixes?* That is exactly what this app does: it turns invisible problems into a visible,
prioritised, explained list.

---

## 3. Who uses it, and who benefits

| Who | How they use it | What they gain |
|---|---|---|
| **Student developers** (the main user) | Paste their project's HTML before submitting or deploying | Find and fix the four classic mistakes in minutes instead of after feedback |
| **Teachers / lab instructors** | Scan a starter page given to students, then scan the fixed version | Teach accessibility with a live number instead of a lecture; show the same page improving |
| **Hackathon teams and judges** | Demo the before/after page | Proves the tool works on real HTML, not on hardcoded numbers |
| **College / department web volunteers** | Upload a saved page from the college site | Get a plain-language to-do list to hand to whoever maintains the site |
| **Non-technical site owners** | Upload the HTML, read the report | Understand the problem without learning WCAG first |
| **Accessibility testers** | Use it as a first automated pass | Spend manual testing time on the hard things automated tools cannot see |

**Who ultimately benefits, even though they never open the app:** the blind, low-vision, motor-impaired
and cognitively diverse users of whatever site gets fixed. That is the real user of this project.

---

## 4. Why it is useful

1. **It is fast.** A page that would take 20 minutes to review by hand is scored in about two seconds.
2. **It explains, it does not just complain.** Every issue carries: severity, the WCAG criterion, why it
   matters, how to fix it, and corrected code you can copy.
3. **It prioritises.** A beginner cannot fix 20 things at once. The report says "fix these first" and
   orders by severity, then by how many elements are affected.
4. **The score is honest and reproducible.** It is calculated from measured pass rates, and the formula
   is printed on the report. Nothing is hardcoded; the same HTML always produces the same score.
5. **It is usable by a beginner.** No account, no install wizard, no command-line flags: one form.
6. **It teaches.** After three scans, the user remembers why `alt` and labels matter.

The problem statement's expected impact — *"make accessibility a quick check rather than an
afterthought"* — is literally the design goal: a scan should take less time than writing the page.

---

## 5. What it checks, and why each check matters

| # | Check | What it looks for | Who is hurt without it | WCAG |
|---|---|---|---|---|
| 1 | **Image alt text** | `<img>` with no `alt`; `alt=""` inside a link (link becomes nameless); `alt="logo.png"` or `alt="image of chart"` | Screen reader users hear a filename or nothing | 1.1.1 (A) |
| 2 | **Colour contrast** | Text whose real foreground/background ratio is below 4.5:1 (or 3:1 for large text) | Low-vision users, anyone on a bright screen or projector | 1.4.3 (AA) |
| 3 | **Form labels** | Field with no `label`, `aria-label` or `aria-labelledby`; placeholder-only fields; title-only labels | Screen reader users hear "edit text" with no purpose | 3.3.2, 4.1.2 (A) |
| 4 | **Headings** | No `h1`; several `h1`s; skipped levels (`h2 → h4`); empty headings | Screen reader users navigate by heading; the outline sounds broken | 1.3.1 (A), 2.4.6 (AA) |
| 5 | **Document semantics** (bonus) | Missing `lang`, missing `title`, duplicate `id`, nameless links/buttons, frames without titles, tables without `<th>`, positive or negative `tabindex`, click-only `div`s, obsolete tags, lists whose children are not `<li>`, a page with no `<main>` landmark, and a viewport meta that blocks pinch zoom | Keyboard and screen reader users lose orientation | 2.4.2, 2.4.4, 2.1.1, 4.1.2, 3.1.1, 1.3.1, 1.4.4 |

The first four are the mandatory ones from the problem statement. The fifth group exists because those
defects appear on almost every beginner page and take a few lines to check; leaving them out would make
the report less useful, not simpler.

---

## 6. How to use it

### 6.1 Start the app

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium        # one time, ~140 MB, gives real browser colours
python app.py
```

Open **http://127.0.0.1:5050**.

**Port.** 5050 is the default because macOS reserves port 5000 for AirPlay Receiver, which
answers `403 Forbidden` whenever Flask is not running - it looks like the app itself failed.
The port is yours to change:

```bash
python app.py --port 8000             # flag wins
ACCESSCHECK_PORT=8000 python app.py   # environment variable
PORT=8000 python app.py               # also honoured (many hosts set this)
```

Order of precedence: `--port`, `ACCESSCHECK_PORT`, `PORT`, then the built-in default 5050.

`playwright install chromium` is optional. Without it, contrast is estimated from inline styles and
flat `<style>` rules, and the report says so on the page. It never pretends the numbers came from a
browser.

### 6.2 Scan your own page — four ways

**A. Scan a live URL.** Open the app, stay on the **Scan a URL** tab, type the address
(`https://example.com/page`, or just `example.com` — `https://` is added for you), press
**Run accessibility scan**. The page is downloaded from this computer and analysed. Rules:
`http`/`https` only, HTML pages only, 2 MB cap, 12 second timeout. Link-local and
cloud-metadata addresses are refused. Your own dev server (`http://127.0.0.1:3000`) is
allowed on purpose. If the URL field is filled it is used instead of the other tabs.

**B. Paste HTML.** Open the app, paste the full document into the editor, press **Run accessibility scan**.
The preview panel under the editor shows roughly how the page looks (scripts are blocked, so nothing
can run).

**C. Upload a file.** Switch to the **Upload .html file** tab, choose a `.html` or `.htm` file up to
512 KB, press scan. If a file is chosen, it is scanned instead of the pasted text.

**D. Load the sample.** Press **Load sample page** to drop the intentionally broken sample into the
editor, then scan it. This is the fastest way to see what a report looks like.

After the scan, you land on the **report** page:

- big score ring and grade, plus how long the scan took,
- counts by severity (critical / serious / moderate / minor),
- category bars (images, contrast, forms, headings, semantics),
- **Fix these first** (top 5),
- one expandable row per issue with: why it matters, how to fix it, before/after code, and the exact
  elements (selector, original HTML snippet, and for contrast the measured colours + ratio),
- **Checks that passed**, **Not applicable here**, the scoring formula, and what the scan cannot tell you.

On a long report, the **Findings** card at the top lets you filter by severity (only rows are hidden,
the score does not change) and switch every row open or closed with **Expand all**. Each row carries a
coloured left edge for its severity, so the serious problems stand out while scrolling.

### 6.3 Fix it for me, then download it

The report does not stop at advice. Below **Fix these first** there is a panel called
**Suggestion fixes and download**:

1. Each fixable issue appears with a tick box (all ticked by default).
2. **Apply fixes and re-scan** writes a corrected copy of your HTML, scans that copy and shows
the new score next to the old one, with a list of what changed.
3. **Download fixed HTML** saves the corrected file as `accesscheck-fixed.html`, ready to drop
back into your project.

What each automatic fix actually writes:

| Problem | What the fixer writes |
|---|---|
| Missing `alt` | Text borrowed from the page where possible (the image's `aria-label`, a `<figure>` caption, the link or button it sits in, its `title`), then the file name turned into words, and only then `Describe this image`. File names like `IMG_20240412_113355` are ignored because they describe nothing |
| `alt=""` inside a link | Alt text built from the link's `href`, so the link gets a name |
| `alt="logo.png"` | The file name turned into words; the extension is removed |
| No form label | A real `<label for>` inserted before the field, with the id generated if needed |
| No `h1` | The first heading is promoted to `h1`; if the page has none, an `h1` is added from the title |
| Skipped heading level | The offending heading is moved to the next level down |
| Low contrast | An inline `color` that provably reaches 4.5:1 (3:1 for large text), found by moving only the lightness of the original colour, so a brand orange stays orange instead of turning grey |
| No `lang` / no `title` | `lang="en"` on `<html>`, and a `<title>` taken from the first heading |
| Duplicate `id` | Later duplicates become `id-2`, `id-3`... |
| Nameless link or button | `aria-label` built from the `href` or the icon's alt text |
| Frame without a title | `title` built from the `src` |
| Table with no headers | First row `<td>` cells become `<th scope="col">` |
| Positive `tabindex` | The attribute is removed; the natural order is restored |
| Click-only `div` | Gains `role="button"` and `tabindex="0"` (add a keydown handler in your JS) |
| `<font>`, `<center>` | Renamed to `<span>` / `<div>`; text and attributes survive |
| No `<main>` landmark | Page content is wrapped in `<main id="main">`, leaving `header`, `nav`, `footer` and scripts outside |
| List with non-`<li>` children | Each stray child is wrapped in its own `<li>` |
| `tabindex="-1"` on a link or button | The attribute is removed so the control returns to the tab order |
| Zoom blocked in the viewport meta | `user-scalable` and `maximum-scale` are removed from the `content` value |

The report shows what changed for the first few fixes (for example `#ffe9a8 becomes #785a00 (4.7:1)`
or `alt="Students at the demo day"`), so you can see the edit instead of trusting the count.

Two honest limits: the generated words are a starting point (the report marks them **check the
generated text**), and fixes only exist for problems a machine can correct - reading order,
focus traps and alt-text *meaning* still need you.

**Copy fixed HTML** sits next to the download button and puts the corrected markup on the clipboard,
which is quicker than downloading and reopening the file when you only want to paste a snippet back.

### 6.4 The demo (for the presentation)

Open **Before / after demo** in the header.

- Left card: the broken sample, scanned live → **64/100**.
- Right card: the fixed sample, scanned live → **100/100**.
- The table lists every issue that disappeared and the fix that removed it.
- Two iframes show the pages side by side, and each sample can be opened on its own.

Nothing on that page is pre-typed: both numbers come from running the engine on the two files in
`samples/`. Change a colour in `samples/sample_after.html` and the number moves.

---

## 7. How the score is calculated (with real numbers)

### The formula

```
rule score      = 100 × (applicable − flagged) / applicable
category score  = average of the rule scores in that category
overall score   = weighted average of the category scores
```

Weights: **images 25, contrast 25, forms 20, headings 15, document semantics 15**.

### Why the denominator is "applicable elements", not "number of problems"

If a page has 40 images and 1 is missing `alt`, that page is in much better shape than a page with
3 images and 3 missing. Counting raw problems would punish large pages; counting the share of
*eligible* items that pass measures the same thing a teacher would: *how much of this page is right?*

### Worked example

Suppose a small page has:

- 5 images, 2 without `alt` → image rule = `100 × (5−2)/5 = 60`
- 10 text elements, 2 low contrast → contrast rule = `80`
- 4 form fields, all labelled → `100`
- 3 headings, one skipped level → `67`
- 4 semantics checks (lang, title, links, tables), 1 failing → `75`

```
score = (60×25 + 80×25 + 100×20 + 67×15 + 75×15) / 100
      = (1500 + 2000 + 2000 + 1005 + 1125) / 100
      = 76
```

Grade bands: **90+ Good**, **75–89 Needs work**, **50–74 Poor**, **below 50 Critical**.

### Why "not applicable" is not a free pass

A page with no images cannot earn image points. Rules with nothing to test are excluded from the
weighted average and listed as "not applicable". Otherwise an empty HTML file would score 100.

### Priority order (separate from the score)

Issues are sorted by severity (critical → serious → moderate → minor), then by how many elements are
affected. The report also shows an **impact** number = severity weight × affected elements, so a team
can see which single fix buys the most.

### Why priority and score are separate

The score answers *"how healthy is this page overall?"*. The priority list answers *"what do I do in
the next 30 minutes?"*. Those are different questions, so they get different numbers.

---

## 8. How it works inside: the logic, step by step

```
HTML (pasted, uploaded, or downloaded from a URL)
        │
        ├── app.py ............ validate: extension, size, encoding, is it really HTML?
        │
        ▼
  checker/accessibility.py  ← the orchestrator
        │
        ├── checker/scanner.py ........ BeautifulSoup parses the DOM once
        │        images → alt rules
        │        headings → outline, skips, empty
        │        forms → label / aria-label / aria-labelledby / title
        │        semantics → lang, title, ids, links, buttons, frames, tables, tabindex
        │
        ├── checker/contrast.py ....... two engines
        │        1) headless Chromium: getComputedStyle on every text element,
        │           walk up the DOM for the painted background, compute WCAG ratio
        │        2) if no browser: resolve inline styles + flat <style> rules,
        │           and say the measurement is approximate
        │
        ├── axe-core (bundled JS) ..... extra automated evidence, merged only where
        │                               our own rule has not already reported
        │
        ▼
  checker/suggestions.py ....... attach title, severity, WCAG criterion,
  checker/scoring.py ........... why, fix, corrected code; compute scores
        │
        ▼
  templates/results.html ....... render report + sandboxed preview
```

### Why parse the HTML instead of searching the text with regex?

Regex cannot tell `<img alt="x">` from the string `<img alt="x">` inside a code example, cannot tell a
real heading from `<h2>` in an attribute, and breaks on the first malformed tag. BeautifulSoup builds a
tree, so "is this image inside a link?" or "is this `h4` after an `h2`?" becomes a simple parent/sibling
question with a correct answer.

### Why render in a real browser for contrast?

Contrast is not written in the HTML. It is the result of CSS: `<body>` colour, a class on an ancestor,
`rgba()` transparency, inherited `font-size`, bold text at 18.66px counting as "large text". A static
parser guesses; a browser knows. So the app renders the page in headless Chromium, asks
`getComputedStyle` for each text element's actual colour and the first non-transparent background behind
it, and computes the ratio the way the WCAG formula defines it.

If Chromium is not installed, the app falls back to a small CSS resolver (inline styles + simple
`<style>` selectors) and clearly labels the result as approximate. **Reporting a limitation is
better than inventing a number.**

### Why axe-core, and why it is not the main checker?

axe-core is the industry-standard automated accessibility library. It is excellent, but relying on it
would mean shipping a black box: the report would show rule ids instead of the explanations this project
promises, and the four mandatory checks would depend on a third-party tool. So the app runs its own
checks first, and merges axe-core only as *extra evidence*: if one of our rules already fired, axe's
duplicate nodes are skipped so the same problem is never counted twice.

### Why rule-based explanations instead of an AI model?

- **Dependable in a demo and a viva:** no network, no API key, no cost, no rate limit, no "the model is
  down".
- **Exact:** a fixed explanation attached to a fixed rule cannot hallucinate a wrong fix.
- **Fast:** explaining 20 issues takes no time at all.
- **The problem statement never asks for AI.** The brief asks for explanations and suggested fixes;
  a rule catalogue with corrected code snippets is a stronger, verifiable answer.

### Why are reports kept in memory, not in a database?

A scan report is only useful while the tab is open. The brief lists SQLite as *optional* and warns
against unnecessary databases. Results live in an ordered dictionary (last 20 scans); the whole app is
one Python process. Adding a database would add migrations, cleanup and failure modes for no benefit.

---

## 9. Why these technologies

| Technology | What it does here | Why it, and not something else |
|---|---|---|
| **Python 3** | All the logic | Readable, available everywhere, ideal for coursework and quick changes |
| **Flask** | Web server, routes, templates | Tiny and explicit. Django would bring an ORM, admin and settings for a 5-route app |
| **Jinja templates** | Server-rendered HTML | No build step, no JavaScript framework, no `node_modules`; the report is plain HTML that works even with JS off |
| **BeautifulSoup** | HTML parsing | Handles broken beginner HTML without crashing; forgiving tree API |
| **Playwright** | Real rendering for contrast | Bundles its own Chromium, one command to install, reliable headless API. Selenium needs a separate driver; raw DevTools protocol needs much more code |
| **axe-core (bundled)** | Extra automated checks | Best-maintained rule set, MIT-licensed, works fully offline from `static/vendor` |
| **Vanilla CSS + JS** | Interface | No framework, no dependency updates, no build tool. ~600 lines of CSS and ~120 lines of JS total |

**Deliberately not used:** React/Vue (nothing here needs client-side state), a database (see above),
ReportLab/PDF (the brief lists it optional and a report is readable on screen), login (no per-user data),
an AI API (see above), URL scraping (the official statement specifies pasted HTML or an uploaded file;
fetching arbitrary URLs adds SSRF and timeouts for no requirement).

---

## 10. File map — what each file is for and why it exists

```
app.py                     routes, upload validation, in-memory store of the last 20 reports
requirements.txt           three dependencies
README.md                  short technical overview and run commands
GUIDE.md                   this document
checker/                   the engine, usable without Flask
  __init__.py              exports analyze() — the one function you need
  scanner.py               BeautifulSoup checks: images, headings, forms, semantics
  contrast.py              contrast engines (Chromium + static fallback) and axe injection
  suggestions.py           the rule catalogue: severity, WCAG, why, fix, before/after code
  fixer.py                 automatic corrections used by "apply fixes" and the file download
  scoring.py               rule scores, category weights, grades, priority ordering
  accessibility.py         orchestrator: run checks, merge axe, attach explanations, limit notices
  demo.py                  loads and scans the two sample pages, diffs them
templates/
  base.html                header, navigation, flash messages, skip link, footer
  index.html               editor / upload tabs, preview, explanation sidebar
  results.html             score ring, severity counts, category bars, issue accordions, formula
  demo.html                before/after comparison, resolved table, side-by-side previews
static/
  css/style.css            dark developer-tool theme, responsive layout
  js/script.js             tab switching, sandboxed preview, sample loading, file checks
  vendor/axe.min.js        axe-core 4.10.2, bundled so the app works offline
samples/
  sample_before.html       the intentionally broken page
  sample_after.html        the same page, fixed
```

Rule of thumb: **`app.py` never analyses HTML, and `checker/` never knows Flask exists.**

---

## 11. Design decisions and trade-offs

| Decision | Why | Trade-off |
|---|---|---|
| Four mandatory checks first, semantics second | Follows the problem statement exactly | The report is longer than a one-line score |
| Weighted categories (25/25/20/15/15) | A page nobody can read (contrast) or navigate (headings) should not be saved by clean images | Any weighting is a judgement; it is printed on the report and easy to change in `suggestions.py` |
| Pass-rate scoring | Fair to large pages; impossible to hardcode | A page with one problem out of 200 elements still scores high |
| Severity separate from score | Tells users what to fix first without distorting the health number | Two numbers to explain instead of one |
| axe-core merged, not primary | No duplicates, full explanations, offline | If axe's rules update, the app does not inherit them automatically |
| Headless Chromium at 1280×900 | Real computed styles | Hover/focus/media-query states are not sampled (disclosed on every report) |
| Reports in memory | No database to maintain in a 6-hour project | Reports vanish on restart; last 20 only |
| Previews in a sandboxed iframe | Uploaded HTML may contain scripts; they must never run on your machine or in your page | Some JS-driven layouts preview imperfectly |
| Uploads limited to `.html`/`.htm`, 512 KB | Prevents accidental huge or wrong-type files; keeps a scan under a second | Big pages must be trimmed |

### Security decisions worth saying out loud in a viva

- Uploaded files are extension-checked, size-checked and decoded safely (`utf-8-sig`, then `cp1252`).
- The preview uses `<iframe sandbox>` **without** `allow-scripts`, so pasted JavaScript cannot execute.
- Rendered analysis runs in headless Chromium with external assets blocked; the analysis is disposable.
- Report data is HTML-escaped by Jinja's autoescaping; the scanned HTML is delivered to the iframe via
  `tojson`, not string concatenation.
- URL scans go through `checker/urlfetch.py`: http/https only, credentials in the address
  refused, link-local and cloud-metadata addresses refused, 2 MB cap, 12 s timeout, and the
  response must be an HTML content type.
- The fetched or uploaded HTML is rendered once in a disposable headless browser to measure
  colours. Scripts in that page run only inside that throwaway browser, never in your app or
  your own browser, and the report preview is a sandboxed iframe without script permission.

---

## 12. What it cannot do (read this before trusting a 100)

Automated checkers find roughly **a third** of real accessibility barriers. This app is honest about it
on every report. Things it will **not** catch:

- whether the `alt` text is *good*, only that it exists and is not obviously a filename;
- keyboard traps inside widgets, focus that disappears behind a modal;
- a meaningful reading order when CSS reorders the page;
- motion, flashing, timed content, autoplay audio;
- error messages that are only shown visually;
- whether a heading's wording makes sense;
- JavaScript-rendered content that only exists after user interaction;
- content a URL scan cannot see because the server sends an empty shell and the browser would
  have to run JavaScript to build the page (paste the rendered HTML in that case).

**Manual tests worth 10 minutes on any page:**

1. Unplug the mouse. Can you reach and use everything with `Tab`, `Enter`, `Space`, arrow keys? Is the
   focus ring always visible?
2. Tab through the page: does the focus order match what you see on screen?
3. Zoom the browser to 200%. Does text stay readable without horizontal scrolling?
4. Turn on a screen reader (VoiceOver on macOS: `Cmd+F5`) and listen to the first 30 seconds.
5. Read every `alt` and every label out loud. Do they still make sense without the picture?

A score of 100 means **"no automated finding"**, not "certified accessible". The app says this in its
own report.

---

## 13. Five-minute demo script (and likely questions)

**Script**

1. Open `/demo`. Point at **64/100** on the left and **100/100** on the right. Say: *"Same page, same
   checker, only the HTML changed."*
2. Open the before sample. Point at the pale grey text, the `<img>` with no `alt`, the fields with only
   placeholders, the page that starts at `h2` and skips to `h4`.
3. Open the after sample. Show the same regions: visible labels, descriptive `alt`, readable colours,
   `h1 → h2 → h3`.
4. Back to `/demo`: the resolved table lists each fixed issue and the fix.
5. Go to the scanner, paste a deliberately bad snippet live, run the scan, and open one issue to show
   the element, the ratio and the corrected code.
6. Tick the suggested fixes, press **Apply fixes and re-scan**, show the score jump, then
   **Download fixed HTML** and open the file to prove it is the corrected page.

**Questions you should be able to answer**

- *Why not just use Lighthouse or axe?* → We do use axe-core, as extra evidence. But the brief asks for
  explanations and fixes, which we control rule by rule, plus a score whose formula we can defend. A
  black-box tool cannot do either.
- *How is the score not arbitrary?* → Rule score is a measured pass rate; categories are weighted and
  the weights are printed; nothing is hardcoded and the same input always gives the same number.
- *What if Chrome is not installed?* → The fallback measures inline and flat `<style>` colours and
  labels the result as approximate instead of pretending.
- *Can it scan a live URL?* → Yes: the **Scan a URL** tab downloads the page and runs the same
  checks. It is an addition to the brief, which asks for pasted HTML or an uploaded file — both
  still work and are the fastest path when a site needs a login.
- *Is this production-ready?* → It is a single-process teaching tool: in-memory history, no auth, no
  rate limiting. The scanning engine is the reusable part (`from checker import analyze`).

---

## 14. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `ModuleNotFoundError: No module named 'flask'` | Virtual environment not active | `source .venv/bin/activate` (Windows: `.venv\Scripts\activate`), then `pip install -r requirements.txt` |
| Report says contrast was measured without a browser | Chromium not installed | `playwright install chromium` |
| `Address already in use` | Another program already uses that port | Run on a free one: `python app.py --port 8000`. To find the owner: `lsof -ti tcp:5050` |
| `403 Forbidden` on a port you expected to be the app | That is macOS AirPlay Receiver on port 5000, not this app | Use the default 5050 (`python app.py`), or any `--port` you like |
| "That file does not look like HTML" | The file has no tags (often a `.txt` saved as `.html`) | Open the file and check it is real markup |
| "The file is larger than 512 KB" | Page too big | Paste only the section you need checked |
| Uploaded page's characters look wrong | File is not UTF-8 | Re-save as UTF-8; the app falls back to Windows-1252 automatically |
| Demo page shows 0 scores | `samples/` files moved | Restore `samples/sample_before.html` and `samples/sample_after.html` |

On a fresh clone, restore the bundled axe-core file (it is excluded from Git to keep the repository
small — the app works without it, simply with fewer extra findings):

```bash
mkdir -p static/vendor
curl -fsSL -o static/vendor/axe.min.js \
  https://cdnjs.cloudflare.com/ajax/libs/axe-core/4.10.2/axe.min.js
```

---

## 15. Glossary

- **WCAG** — Web Content Accessibility Guidelines, the international standard (version 2.2 is current).
- **Level A / AA / AAA** — increasing strictness. A is the minimum; AA is the usual legal and practical
  target; AAA is specialist.
- **Contrast ratio** — how different two colours are in brightness, from 1:1 (identical) to 21:1
  (black on white). AA needs 4.5:1 for normal text and 3:1 for large text.
- **Alt text** — the words a screen reader speaks for an image. `alt=""` is correct for purely
  decorative images.
- **Screen reader** — software that reads the page aloud (VoiceOver, NVDA, JAWS).
- **ARIA** — extra HTML attributes (`aria-label`, `aria-labelledby`, …) that name or describe things
  the plain HTML cannot.
- **Accessible name** — the text a control is announced with: its `<label>`, `aria-label`,
  `aria-labelledby`, or visible text.
- **Tab order** — the sequence `Tab` moves through focusable elements. It should follow the visual order.
- **Landmark** — a structural region such as `<main>`, `<nav>`, `<header>` that screen readers can jump to.
- **Automated vs manual testing** — automated tools catch measurable rule breaks; humans catch meaning,
  flow and usability. You need both.

---

## 16. Where to take it next

Small, honest improvements in priority order:

1. **Multi-page scan** of a small site, with a site-level score (follow internal links from the URL).
2. **PDF export** of a report, if a submission needs a printed artefact.
3. **Saved history in SQLite**, so a team can compare scans over time.
4. **Focus and keyboard simulation** in Chromium (tab through the page, record the focus path) — the
   biggest gap automated tools have.
5. **Authenticated URL scans** (a session cookie or header), for pages behind a login.
6. **Diff view** of the fixed file, so a review can see every changed line before merging.

Each of these adds a real capability without changing the architecture: `app.py` adds a route,
`checker/` adds a module, the scoring weights stay the same.
