"""
Validates _data/projects.yml against the directory schema.
Run locally: python3 _validate.py
Also runs as a CI check on every pull request.
"""

import re
import sys
from datetime import date

import yaml
from pathlib import Path

ALLOWED_CATEGORIES = {
    "Visualisations",
    "Analytical Tools",
    "AI Reports",
    "Admin Tools",
    "Simulations & Games",
    "Other",
}

# `category` says what kind of thing it is; `domain` says what it is about.
# The two facets are filtered independently on the site.
ALLOWED_DOMAINS = {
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
}

# Tags that are either true of almost every entry, or too vague to filter on.
# The value is the message shown to the contributor.
BANNED_TAGS = {
    "india": "almost every entry is about India — tag the specific subject instead",
    "governance": "too vague — use administration, regulation, oversight, "
    "accountability or implementation",
    "government": "too vague — use government-data, or the specific institution",
    "stakeholders": "use the specific actors, e.g. farmers, regulators, citizens",
    "ecosystem": "use sector, field, network or industry",
    "capacity-building": "use training, skill-development or institution-building",
    "civil-society": "be specific — ngos, community-groups, associations",
    "data": "too vague — use open-data, government-data or data-quality",
    "policy": "too vague — use public-policy or the specific policy area",
    "ai": "almost every entry uses AI — tag what it does with it",
}

MIN_TAGS = 2
MAX_TAGS = 8
MAX_DESCRIPTION_CHARS = 200
URL_PATTERN = re.compile(r"^https?://[^\s]+$")
# lowercase kebab-case only: no spaces, no capitals, no underscores
TAG_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")

errors = []
warnings = []


def fail(entry_index, name, message):
    label = f"Entry {entry_index + 1}" + (f' ("{name}")' if name else "")
    errors.append(f"  {label}: {message}")


# ── Load file ──────────────────────────────────────────────────────────────────

path = Path("_data/projects.yml")
if not path.exists():
    print("ERROR: _data/projects.yml not found.")
    sys.exit(1)

with open(path) as f:
    try:
        projects = yaml.safe_load(f)
    except yaml.YAMLError as e:
        print(f"ERROR: Could not parse YAML.\n{e}")
        sys.exit(1)

if not isinstance(projects, list) or len(projects) == 0:
    print("ERROR: projects.yml must be a non-empty YAML list.")
    sys.exit(1)

# ── Per-entry validation ───────────────────────────────────────────────────────

seen_names = {}
seen_urls = {}
tag_counts = {}
today = date.today()

for i, p in enumerate(projects):
    name = p.get("name", "").strip() if isinstance(p.get("name"), str) else ""

    # Required fields
    for field in ("name", "category", "domain", "description", "url", "date_added", "tags"):
        if field not in p or p[field] is None:
            fail(i, name, f"missing required field `{field}`")
        elif isinstance(p[field], str) and not p[field].strip():
            fail(i, name, f"`{field}` is empty")

    # Category
    category = p.get("category", "")
    if category and category not in ALLOWED_CATEGORIES:
        fail(
            i,
            name,
            f'`category` must be one of: {", ".join(sorted(ALLOWED_CATEGORIES))}. '
            f'Got: "{category}"',
        )

    # Domain
    domain = p.get("domain", "")
    if domain and domain not in ALLOWED_DOMAINS:
        fail(
            i,
            name,
            f'`domain` must be one of: {", ".join(sorted(ALLOWED_DOMAINS))}. '
            f'Got: "{domain}"',
        )

    # Description length
    description = p.get("description", "") or ""
    if len(description) > MAX_DESCRIPTION_CHARS:
        fail(
            i,
            name,
            f"`description` is {len(description)} characters (max {MAX_DESCRIPTION_CHARS})",
        )

    # URL format
    url = p.get("url", "") or ""
    if url and not URL_PATTERN.match(url):
        fail(i, name, f'`url` does not look like a valid URL: "{url}"')

    # Date added
    date_added = p.get("date_added")
    if date_added is not None:
        # YAML parses an unquoted 2026-03-24 as a date object; accept both forms.
        if isinstance(date_added, date):
            parsed = date_added
        elif isinstance(date_added, str) and DATE_PATTERN.match(date_added):
            try:
                parsed = date.fromisoformat(date_added)
            except ValueError:
                parsed = None
                fail(i, name, f'`date_added` is not a real date: "{date_added}"')
        else:
            parsed = None
            fail(i, name, f'`date_added` must be YYYY-MM-DD. Got: "{date_added}"')

        if parsed and parsed > today:
            fail(i, name, f"`date_added` is in the future: {parsed.isoformat()}")

    # Tags
    tags = p.get("tags")
    if tags is not None:
        if not isinstance(tags, list):
            fail(i, name, "`tags` must be a YAML list")
        else:
            if len(tags) < MIN_TAGS:
                fail(i, name, f"`tags` must have at least {MIN_TAGS} items (got {len(tags)})")
            if len(tags) > MAX_TAGS:
                fail(i, name, f"`tags` must have at most {MAX_TAGS} items (got {len(tags)})")
            if len(set(tags)) != len(tags):
                fail(i, name, "`tags` contains duplicates")
            for tag in tags:
                if not isinstance(tag, str) or not tag.strip():
                    fail(i, name, f"each tag must be a non-empty string (found: {tag!r})")
                    continue
                if not TAG_PATTERN.match(tag):
                    fail(
                        i,
                        name,
                        f'tag "{tag}" must be lowercase kebab-case '
                        f"(letters, digits and single hyphens only)",
                    )
                    continue
                if tag in BANNED_TAGS:
                    fail(i, name, f'tag "{tag}" is not allowed — {BANNED_TAGS[tag]}')
                    continue
                tag_counts[tag] = tag_counts.get(tag, 0) + 1

    # Duplicate names
    if name:
        norm_name = name.lower()
        if norm_name in seen_names:
            fail(
                i,
                name,
                f'duplicate name — same as entry {seen_names[norm_name] + 1} ("{projects[seen_names[norm_name]]["name"]}")',
            )
        else:
            seen_names[norm_name] = i

    # Duplicate URLs
    if url:
        norm_url = url.rstrip("/").lower()
        if norm_url in seen_urls:
            fail(
                i,
                name,
                f'duplicate URL — same as entry {seen_urls[norm_url] + 1} ("{projects[seen_urls[norm_url]]["name"]}")',
            )
        else:
            seen_urls[norm_url] = i

# ── Near-duplicate tag check (warning only) ────────────────────────────────────
# Catches singular/plural and hyphen-variant pairs such as farmer/farmers or
# air-quality/airquality, which quietly split a filter in two.


def tag_key(t):
    base = t.replace("-", "")
    return base[:-1] if base.endswith("s") else base


families = {}
for tag in tag_counts:
    families.setdefault(tag_key(tag), []).append(tag)

for variants in families.values():
    if len(variants) > 1:
        warnings.append(
            "  Near-duplicate tags: " + ", ".join(f'"{v}"' for v in sorted(variants))
        )

# ── Report ─────────────────────────────────────────────────────────────────────

if warnings:
    print(f"Warnings ({len(warnings)}) — not fatal, but worth a look:\n")
    for w in warnings:
        print(w)
    print()

if errors:
    print(f"Validation failed — {len(errors)} error(s) in _data/projects.yml:\n")
    for e in errors:
        print(e)
    print("\nSee CONTRIBUTING.md for field rules and allowed category values.")
    sys.exit(1)
else:
    print(
        f"Validation passed — {len(projects)} project(s) OK, "
        f"{len(tag_counts)} distinct tag(s)."
    )
