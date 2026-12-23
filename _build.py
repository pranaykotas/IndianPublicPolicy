"""Pre-render script: reads projects.yml and generates the HTML for index.qmd.

Cards are emitted as one flat list, not pre-grouped by category. Grouping,
sorting and filtering all happen in search.js, so that sorting by date or name
can drop the category headings entirely.
"""

import html
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import yaml

# Order the facet buttons appear in. Anything not listed falls into "Other".
CATEGORY_ORDER = [
    "Visualisations",
    "Analytical Tools",
    "AI Reports",
    "Admin Tools",
    "Simulations & Games",
    "Other",
]
DOMAIN_ORDER = [
    "Agriculture & Food",
    "Cities & Land",
    "Civic Education",
    "Courts & Justice",
    "Data & Research Tools",
    "Economy & Industry",
    "Environment & Climate",
    "Foreign Policy & Security",
    "Government & Accountability",
    "Parliament & Law",
    "Society & Rights",
    "Welfare & Schemes",
    "Other",
]

# How many tags to show before the "Show all tags" disclosure. Of ~110 tags,
# three-quarters are used once, so an uncapped cloud is unusable.
VISIBLE_TAGS = 16

with open("_data/projects.yml") as f:
    projects = yaml.safe_load(f)


def as_date(value):
    if isinstance(value, date):
        return value
    if isinstance(value, str) and value.strip():
        try:
            return datetime.strptime(value.strip(), "%Y-%m-%d").date()
        except ValueError:
            pass
    return date(1970, 1, 1)


def e(value):
    """Escape for both text nodes and double-quoted attributes."""
    return html.escape(str(value), quote=True)


for p in projects:
    p["_date"] = as_date(p.get("date_added"))
    if p.get("category") not in CATEGORY_ORDER:
        p["category"] = "Other"
    if p.get("domain") not in DOMAIN_ORDER:
        p["domain"] = "Other"

category_counts = Counter(p["category"] for p in projects)
domain_counts = Counter(p["domain"] for p in projects)
tag_counts = Counter(t for p in projects for t in p.get("tags", []))

# Most-used first, then alphabetically so the order is stable between builds.
ranked_tags = sorted(tag_counts.items(), key=lambda kv: (-kv[1], kv[0]))

latest = max(p["_date"] for p in projects)

out = []
w = out.append

w('<div class="dir">')

# ── Masthead ──────────────────────────────────────────────────────────────────
w('<header class="dir-masthead">')
w('  <h1 class="dir-title">AI for Public Policy</h1>')
w('  <p class="dir-standfirst">A directory of tools, dashboards, datasets and '
  'reports built on Indian public data. Everything here is free to open.</p>')
w(f'  <p class="dir-meta">{len(projects)} entries. Last added '
  f'{latest.strftime("%-d %B %Y")}.</p>')
w('</header>')

# ── Controls ──────────────────────────────────────────────────────────────────
w('<form class="dir-controls" id="dir-controls" role="search" '
  'onsubmit="return false;">')

w('  <div class="control-row control-row-primary">')
w('    <div class="field field-search">')
w('      <label class="field-label" for="search-input">Search</label>')
w('      <input type="search" id="search-input" autocomplete="off" '
  'placeholder="Name, description, topic or tag" />')
w('    </div>')
w('    <div class="field field-sort">')
w('      <label class="field-label" for="sort-select">Sort</label>')
w('      <select id="sort-select">')
w('        <option value="newest">Newest first</option>')
w('        <option value="oldest">Oldest first</option>')
w('        <option value="name">Name A to Z</option>')
w('        <option value="category">Grouped by type</option>')
w('        <option value="domain">Grouped by subject</option>')
w('      </select>')
w('    </div>')
w('    <div class="field field-view">')
w('      <span class="field-label" id="view-label">View</span>')
w('      <div class="view-toggle" role="group" aria-labelledby="view-label">')
w('        <button type="button" class="view-btn" data-view="grid" '
  'aria-pressed="true">Cards</button>')
w('        <button type="button" class="view-btn" data-view="list" '
  'aria-pressed="false">List</button>')
w('      </div>')
w('    </div>')
# Shown only on narrow screens: three rows of chips are nearly two phone
# screens tall, so they start collapsed there.
w('    <button type="button" class="filter-toggle" id="filter-toggle" '
  'aria-expanded="false" aria-controls="facet-group">Filters</button>')
w('  </div>')

w('  <div class="facet-group" id="facet-group">')


def facet_row(row_id, label, name, order, counts):
    w(f'  <div class="control-row facet" data-facet="{name}">')
    w(f'    <span class="facet-label" id="{row_id}-label">{label}</span>')
    w(f'    <div class="facet-options" role="group" aria-labelledby="{row_id}-label">')
    w(f'      <button type="button" class="chip is-on" data-{name}="all" '
      f'aria-pressed="true">All</button>')
    for value in order:
        if not counts.get(value):
            continue
        w(f'      <button type="button" class="chip" data-{name}="{e(value)}" '
          f'aria-pressed="false">{e(value)}'
          f'<span class="chip-count">{counts[value]}</span></button>')
    w('    </div>')
    w('  </div>')


facet_row("facet-type", "Type", "category", CATEGORY_ORDER, category_counts)
facet_row("facet-subject", "Subject", "domain", DOMAIN_ORDER, domain_counts)

# ── Tags ──────────────────────────────────────────────────────────────────────
w('  <div class="control-row facet facet-tags">')
w('    <span class="facet-label" id="facet-tag-label">Tags</span>')
w('    <div class="facet-options" role="group" aria-labelledby="facet-tag-label" '
  'id="tag-filters">')
for index, (tag, count) in enumerate(ranked_tags):
    extra = "" if index < VISIBLE_TAGS else " is-extra"
    hidden = "" if index < VISIBLE_TAGS else ' hidden=""'
    w(f'      <button type="button" class="chip chip-tag{extra}" data-tag="{e(tag)}" '
      f'aria-pressed="false"{hidden}>{e(tag)}'
      f'<span class="chip-count">{count}</span></button>')
w(f'      <button type="button" class="chip chip-more" id="tag-toggle" '
  f'aria-expanded="false">Show all {len(ranked_tags)} tags</button>')
w('    </div>')
w('  </div>')

w('  </div>')

w('  <div class="control-row control-row-status">')
w('    <p class="result-count" aria-live="polite"><span id="result-count">'
  f'{len(projects)}</span> of {len(projects)} entries</p>')
w('    <button type="button" class="clear-btn" id="clear-filters" hidden="">'
  'Clear filters</button>')
w('  </div>')
w('</form>')

# ── Results ───────────────────────────────────────────────────────────────────
w('<div class="results is-grid" id="results">')

for p in projects:
    tags = p.get("tags", [])
    haystack = " ".join(
        [p["name"], p["description"], p["category"], p["domain"], " ".join(tags)]
    ).lower()
    tags_html = "".join(
        f'<li><button type="button" class="card-tag" data-tag="{e(t)}">{e(t)}'
        f"</button></li>"
        for t in tags
    )
    w(
        f'  <article class="card" data-category="{e(p["category"])}" '
        f'data-domain="{e(p["domain"])}" data-tags="{e("|".join(tags))}" '
        f'data-date="{p["_date"].isoformat()}" '
        f'data-name="{e(p["name"].lower())}" '
        f'data-haystack="{e(haystack)}">\n'
        f'    <h3 class="card-name"><a href="{e(p["url"])}" target="_blank" '
        f'rel="noopener">{e(p["name"])}</a></h3>\n'
        f'    <p class="card-subject">{e(p["domain"])}</p>\n'
        f'    <p class="card-desc">{e(p["description"])}</p>\n'
        f'    <ul class="card-tags">{tags_html}</ul>\n'
        f'    <p class="card-date"><time datetime="{p["_date"].isoformat()}">'
        f'Added {p["_date"].strftime("%-d %b %Y")}</time></p>\n'
        f"  </article>"
    )

w('</div>')

w('<p class="no-results" id="no-results" hidden="">'
  'Nothing matches those filters. Try removing a tag, or clearing the search.</p>')

w('</div>')
w('<script src="search.js"></script>')

Path("_includes").mkdir(exist_ok=True)
Path("_includes/projects.html").write_text("```{=html}\n" + "\n".join(out) + "\n```\n")
print(f"Generated HTML for {len(projects)} projects, {len(ranked_tags)} tags")
