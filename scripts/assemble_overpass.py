"""Deterministic Overpass QL assembly (local-only, $0).

Ember outputs tags/metadata ONLY. Every bracket of QL is produced here from
tested templates, so hallucinated syntax can never reach Overpass.

Usage:
    .venv/bin/python scripts/assemble_overpass.py itinerary.json
"""
import json
import re
import sys
from pathlib import Path

# Tag keys Ember is allowed to emit. Anything else is dropped (never fails).
_KEY_RE = re.compile("^[A-Za-z_:~-][A-Za-z0-9_:~.-]*$")
# Values must not contain QL control characters or ASCII control codes.
_BAD_CHARS = set(";{}()[]\"") | set(chr(i) for i in range(32))


def _clean_value(v):
    if not isinstance(v, str) or not v:
        return None
    if any(ch in _BAD_CHARS for ch in v):
        return None
    return v


EXONYM_MAP = {
    "warsaw": "Warszawa", "lodz": "Łódź", "poznan": "Poznań",
    "ponzan": "Poznań", "wroclaw": "Wrocław", "warclaw": "Wrocław",
    "krakow": "Kraków", "cracow": "Kraków",
    "washington": "Washington, D.C.", "washington, d.c.": "Washington, D.C.", "dc": "Washington, D.C.",
}


def _canonical_city(city):
    if isinstance(city, str) and city.lower() in EXONYM_MAP:
        return EXONYM_MAP[city.lower()]
    return city


def _area_line(var, city):
    city = _clean_value(_canonical_city(city))
    if not city:
        return None
    return 'area["name"="%s"]["admin_level"="8"]->.%s;' % (city, var)


def stay_query(var, city):
    area = _area_line(var, city)
    if area is None:
        return None
    lines = []
    lines.append("[out:json][timeout:25];")
    lines.append(area)
    lines.append("(")
    lines.append('  nwr(area.%s)["tourism"="attraction"];' % var)
    lines.append('  nwr(area.%s)["tourism"="museum"];' % var)
    lines.append(");")
    lines.append("out center;")
    return "\n".join(lines)


def _split_filters(tags):
    exact, regex = {}, {}
    for k, v in (tags or {}).items():
        if not isinstance(k, str) or not _KEY_RE.match(k):
            continue
        v = _clean_value(v)
        if v is None:
            continue
        (regex if k.endswith("~") else exact)[k] = v
    return exact, regex


def _one_filter(exact, regex):
    parts = []
    for k, v in exact.items():
        parts.append('["%s"="%s"]' % (k, v))
    for k, v in regex.items():
        parts.append('["%s"~"%s",i]' % (k[:-1], v))
    return "".join(parts)


def _country_area_line(var, country):
    country = _clean_value(country)
    if not country:
        return None
    return 'area["ISO3166-1"="%s"][admin_level=2]->.%s;' % (country, var)


def poi_query(var, city, tags, name=None, country=None):
    area = _area_line(var, city)
    if area is None:
        return None
    named = bool((name or "").strip())
    exact, regex = _split_filters(tags)
    if not exact and not regex:
        # Named place, no tags: pin the venue itself by name (never its contents).
        name = _clean_value(name)
        if not name:
            return None
        exact = {"name": name}
    arms = []
    if regex:
        # arm 1: tourism scope (if any) + name regex (fixture block 4 pattern)
        scope = {k: v for k, v in exact.items() if k == "tourism"}
        arms.append(_one_filter(scope, regex))
        # arm 2: all exact filters
        arms.append(_one_filter(exact, {}))
    else:
        arms.append(_one_filter(exact, {}))
    arms = [a for a in arms if a]
    if not arms:
        return None
    # Name-filtered POI + known country: search country-wide (fixes ambiguous
    # city areas like San José). Tag-only POIs keep the tighter city scope —
    # a bare tourism tag across a whole country would flood.
    scope_line = area
    has_name_filter = "name" in exact or "name" in regex
    if has_name_filter and country:
        cline = _country_area_line(var, country)
        if cline is not None:
            scope_line = cline
    lines = [
        "[out:json][timeout:25];",
        scope_line,
        "(",
    ]
    for a in arms:
        lines.append("  nwr(area.%s)%s;" % (var, a))
    lines.append(");")
    lines.append("out center;")
    return "\n".join(lines)


def validate_ql(ql):
    errors = []
    if "out center;" not in ql and "out;" not in ql:
        errors.append("missing out statement")
    for a, b in [("(", ")"), ("[", "]"), ("{", "}")]:
        if ql.count(a) != ql.count(b):
            errors.append("unbalanced %s%s" % (a, b))
    if ";" not in ql:
        errors.append("no statements")
    return errors


def assemble(itinerary):
    blocks = []
    n = 0
    city_country = {}
    for stay in itinerary.get("stays", []) or []:
        c = stay.get("canonical_city") or stay.get("city") or stay.get("input_label")
        if isinstance(c, str) and stay.get("country"):
            city_country[_canonical_city(c).lower()] = stay.get("country")
    for stay in itinerary.get("stays", []) or []:
        n += 1
        city = stay.get("canonical_city") or stay.get("city") or stay.get("input_label")
        ql = stay_query("q%d" % n, city)
        if ql is None:
            continue
        blocks.append({
            "id": "stay-%s" % (stay.get("seq", n)),
            "kind": "stay",
            "city": city,
            "label": "%s (%sn)" % (city, stay.get("nights", "?")),
            "overpass_ql": ql,
        })
    for poi in itinerary.get("pois", []) or []:
        n += 1
        city = poi.get("city")
        country = city_country.get(_canonical_city(city).lower()) if isinstance(city, str) else None
        ql = poi_query("q%d" % n, city, poi.get("tags"), poi.get("name"), country)
        if ql is None:
            continue
        blocks.append({
            "id": "poi-%d" % n,
            "kind": "poi",
            "city": city,
            "label": poi.get("name", "poi"),
            "overpass_ql": ql,
        })
    return blocks


def main():
    path = Path(sys.argv[1])
    itinerary = json.loads(path.read_text(encoding="utf-8"))
    blocks = assemble(itinerary)
    bad = 0
    for b in blocks:
        errs = validate_ql(b["overpass_ql"])
        bad += len(errs)
        tag = "ERRORS: %s" % errs if errs else "ok"
        print("=== %s | %s | %s [%s]" % (b["id"], b["kind"], b["city"], tag))
        print(b["overpass_ql"])
        print()
    print("blocks=%d invalid=%d" % (len(blocks), bad))


if __name__ == "__main__":
    main()
