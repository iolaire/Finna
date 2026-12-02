"""Find places the local resolver cannot settle alone (renderer side, local, $0).

Two situations, both of which otherwise end in a city-centroid pin or a wrong-country pin:
  stay  - a city name shared by several towns ("Valencia", "Santiago", "Portland") with
          no curated entry, so the gazetteer returns several candidates.
  poi   - a named venue with no confident match in the offline Overture box, but with
          near-miss candidates nearby (misspelling, partial name, translated name).

This module keeps every coordinate. The core step (disambiguate.py) only ever receives
labels and ids, and returns an id; the id is mapped back to a point here.

Bounded by design: at most MAX_ITEMS items per compile, MAX_CANDIDATES candidates each.
"""
import geo_lookup

MAX_ITEMS = 8
MAX_CANDIDATES = 5


MAX_CONTEXT = 12


def _trip_stops(itinerary):
    """The other stops on the trip, in order, with the country when known (names only, never coordinates)."""
    out, seen = [], set()
    for s in itinerary.get("stays", []) or []:
        c = s.get("canonical_city")
        if c and c not in seen:
            seen.add(c)
            out.append({"city": c, "country": s.get("country") or None})
    return out[:MAX_CONTEXT]


def _trip_pois(itinerary):
    """Named places the traveler mentioned: strong clues for which same-name town is meant."""
    out = []
    for p in itinerary.get("pois", []) or []:
        if p.get("name"):
            out.append({"name": p["name"], "city": p.get("city") or None})
    return out[:MAX_CONTEXT]


def _country_of(itinerary):
    out = {}
    for s in itinerary.get("stays", []) or []:
        c = s.get("canonical_city")
        if isinstance(c, str) and s.get("country"):
            out[geo_lookup.canonical(c).lower()] = s.get("country")
    return out


def _is_settled_stay(city, country):
    """Curated entries and IATA codes are authoritative: never ask."""
    name = geo_lookup.canonical(city)
    pt, _ = geo_lookup.curated_lookup(name)
    if pt:
        return True
    code = (name or "").strip().upper()
    return len(code) == 3 and code.isalpha() and code in geo_lookup.AIRPORTS


DOMINANCE = 20  # the top candidate is this many times larger than the runner-up: settle it by population, don't ask


def _dominant(cands):
    """The largest candidate by population, if it is DOMINANCE times the runner-up (list order is name-match first, not size)."""
    ranked = sorted(cands, key=lambda c: c.get("pop") or 0, reverse=True)
    if ranked[0].get("pop") and ranked[0]["pop"] >= DOMINANCE * max(ranked[1].get("pop") or 0, 1):
        return ranked[0]
    return None


def find(itinerary, max_items=MAX_ITEMS):
    """Return (items, private). `items` is safe to send to Ember: ids, labels, context, no coordinates.
    `private[key][candidate_id]` holds {point, source, label} for local use only."""
    items, private = [], {}
    stops, trip_pois = _trip_stops(itinerary), _trip_pois(itinerary)
    ctry = _country_of(itinerary)
    # Pass 1: which stays are ambiguous. The rest are anchors for "how far is each candidate from the trip".
    amb, anchors = {}, []
    for s in itinerary.get("stays", []) or []:
        city = s.get("canonical_city")
        if not isinstance(city, str) or not city.strip():
            continue
        cands = [] if _is_settled_stay(city, s.get("country")) else geo_lookup.city_candidates(city, s.get("country"), limit=MAX_CANDIDATES)
        top = _dominant(cands) if len(cands) >= 2 else None
        if top:
            anchors.append((s.get("seq"), top["point"]))  # e.g. Paris FR vs Paris TX: no question to ask
            continue
        if len(cands) >= 2:
            amb[s.get("seq")] = cands
            continue
        pt, _ = geo_lookup.resolve(city, s.get("country"))
        if pt:
            anchors.append((s.get("seq"), pt))
    for s in itinerary.get("stays", []) or []:
        if len(items) >= max_items:
            break
        city = s.get("canonical_city")
        cands = amb.get(s.get("seq"))
        if not cands:
            continue
        key = "stay:%s" % s.get("seq")
        shown, held = [], {}
        for i, c in enumerate(cands, 1):
            cid = "c%d" % i
            entry = {"id": cid, "label": c["label"], "country": c["country"]}
            if c.get("region"):
                entry["region"] = c["region"]
            if c.get("pop"):
                entry["population"] = c["pop"]
            near = [geo_lookup.haversine_km(c["point"], pt) for sq, pt in anchors if sq != s.get("seq")]
            if near:
                entry["km_to_nearest_other_stop"] = int(round(min(near), -1))  # derived context, not a coordinate
            shown.append(entry)
            held[cid] = {"point": c["point"], "source": c["source"],
                         "label": "%s (%s)" % (c["label"], ", ".join(x for x in (c.get("region"), c["country"]) if x))}
        items.append({"item": key, "kind": "stay", "written_as": s.get("input_label") or city,
                      "country_hint": s.get("country") or None, "note": s.get("note") or None,
                      "trip_stops": stops, "trip_pois": trip_pois, "candidates": shown})
        private[key] = held
    for i, p in enumerate(itinerary.get("pois", []) or []):
        if len(items) >= max_items:
            break
        name, city = p.get("name"), p.get("city")
        if not name or not isinstance(city, str):
            continue
        cc = ctry.get(geo_lookup.canonical(city).lower())
        center, _ = geo_lookup.resolve(city, cc)
        if not center:
            continue
        geo_lookup.ensure_box(center[0], center[1])  # same one-time extract the renderer would do next
        hit, _ = geo_lookup.places_lookup(name, cc, center)
        if hit:
            continue  # a confident local match already exists
        cands = geo_lookup.place_candidates(name, center, limit=MAX_CANDIDATES)
        if not cands:
            continue
        key = "poi:%d" % i
        shown, held = [], {}
        for j, c in enumerate(cands, 1):
            cid = "c%d" % j
            shown.append({"id": cid, "label": c["label"], "category": c["category"], "km_from_city": c["km_from_city"]})
            held[cid] = {"point": c["point"], "source": c["source"], "label": c["label"]}
        items.append({"item": key, "kind": "poi", "written_as": name, "city": city,
                      "trip_stops": stops, "trip_pois": trip_pois, "candidates": shown})
        private[key] = held
    return items, private


def population_picks(itinerary):
    """Free, local, no model: when one same-name town is DOMINANCE times larger than the runner-up, use it.
    Only returned when the default resolver would pin somewhere else (e.g. 'Saint Louis' -> a 7,000-person town in Michigan,
    because it matches the official name exactly, instead of St. Louis, Missouri)."""
    out = {}
    for s in itinerary.get("stays", []) or []:
        city = s.get("canonical_city")
        if not isinstance(city, str) or not city.strip() or _is_settled_stay(city, s.get("country")):
            continue
        cands = geo_lookup.city_candidates(city, s.get("country"), limit=MAX_CANDIDATES)
        top = _dominant(cands) if len(cands) >= 2 else None
        if not top:
            continue
        cur, _ = geo_lookup.resolve(city, s.get("country"))
        if cur and geo_lookup.haversine_km(cur, top["point"]) <= 25:
            continue  # already right
        label = "%s (%s)" % (top["label"], ", ".join(x for x in (top.get("region"), top["country"]) if x))
        out["stay:%s" % s.get("seq")] = {"point": top["point"], "source": "population-dominant:" + top["source"], "label": label}
    return out


def picks_from_choices(choices, private):
    """Map {key: candidate_id|None} to {key: {point, source, label}} for the map builder.
    The source records that a model chose among local candidates, so the badge never claims 'exact'."""
    out = {}
    for key, cid in (choices or {}).items():
        cand = (private.get(key) or {}).get(cid) if cid else None
        if cand:
            out[key] = {"point": cand["point"], "source": "ember-pick:" + cand["source"], "label": cand["label"]}
    return out
