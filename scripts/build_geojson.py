"""Build validated GeoJSON from a compile + tier report (local-only, $0).

Points: stays + pois from the tier report (exact element center > area >
city centroid; every centroid use sets fallback:true + reason).
Legs: LineStrings between city centroids; unresolvable legs are omitted
with a console note (stays remain in the timeline regardless).

Usage:
    .venv/bin/python scripts/build_geojson.py compiled.json tiers.json out.geojson
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import validate_overpass as validator
import geo_lookup

ALLOWED_STAY_PROPS = {"seq", "kind", "city", "nights", "place", "address", "note", "fallback", "fallback_reason", "source"}
ALLOWED_POI_PROPS = {"kind", "name", "city", "fallback", "fallback_reason", "matched", "source"}
ALLOWED_LEG_PROPS = {"seq", "kind", "mode", "from", "to", "fallback", "fallback_reason"}


def build(compiled, tiers, picks=None):
    """`picks` (optional, from the opt-in disambiguation step): {"stay:<seq>"|"poi:<index>": {point, source, label}}.
    A pick is a model choice among local candidates, so its source says so and it is never badged exact."""
    picks = picks or {}
    picked_cities = set()
    it = compiled.get("itinerary", {})
    by_id = {t.get("id"): t for t in tiers}
    feats, omitted = [], []
    stay_pts = {}
    city_country = {}
    for stay in it.get("stays", []) or []:
        c = stay.get("canonical_city") or stay.get("city")
        if isinstance(c, str) and stay.get("country"):
            city_country[geo_lookup.canonical(c).lower()] = stay.get("country")
    for stay in it.get("stays", []) or []:
        seq = stay.get("seq")
        t = by_id.get("stay-%s" % seq, {})
        pt = t.get("point")
        pick = picks.get("stay:%s" % seq)
        if pick and pick.get("point"):
            pt, t = pick["point"], {}  # an ambiguous name's probe result is untrustworthy: the chosen candidate wins
            picked_cities.add(geo_lookup.canonical(stay.get("canonical_city") or "").lower())
        if not pt:
            pt, _src = geo_lookup.resolve(stay.get("canonical_city"), stay.get("country"))
            if pt and not t.get("fallback"):
                t = dict(t, fallback=True, fallback_reason="local pin — probe pending")
        if not pt:
            omitted.append("stay-%s (no coordinates)" % seq)
            continue
        props = {"seq": seq, "kind": "stay", "city": stay.get("canonical_city"),
                 "nights": stay.get("nights")}
        if stay.get("place"):
            props["place"] = stay.get("place")
        if stay.get("address"):
            props["address"] = stay.get("address")
        if stay.get("note"):
            props["note"] = stay.get("note")
        if t.get("fallback"):
            props["fallback"] = True
            props["fallback_reason"] = t.get("fallback_reason")
        if pick and pick.get("point"):
            props["source"] = pick.get("source")
        stay_pts[geo_lookup.canonical(stay.get("canonical_city") or "").lower()] = pt
        feats.append({"type": "Feature", "properties": {k: v for k, v in props.items() if k in ALLOWED_STAY_PROPS},
                      "geometry": {"type": "Point", "coordinates": pt}})
    for i, poi in enumerate(it.get("pois", []) or []):
        t = by_id.get("poi-%d" % (len(it.get("stays", []) or []) + i + 1), {})
        if not t:
            t = next((x for x in tiers if x.get("kind") == "poi" and x.get("label") == poi.get("name")), {})
        pt = t.get("point")
        pick = picks.get("poi:%d" % i)
        if pick and pick.get("point") and (not pt or t.get("fallback")):
            pt = pick["point"]
            t = dict(t, fallback=False, fallback_reason=None, matched=pick.get("label"), source=pick.get("source"))
        if not pt:
            cc = city_country.get(geo_lookup.canonical(poi.get("city")).lower()) if isinstance(poi.get("city"), str) else None
            _cc, _csrc = geo_lookup.resolve(poi.get("city"), cc)
            pt, psrc = geo_lookup.places_lookup(poi.get("name"), cc, _cc)
            if pt:
                t = dict(t, fallback=False, fallback_reason=None, matched=poi.get("name"), source=psrc)
            else:
                pt, _src = geo_lookup.resolve(poi.get("city"), cc)
                if pt and not t.get("fallback"):
                    t = dict(t, fallback=True, fallback_reason="local pin — probe pending")
        if not pt:
            omitted.append("poi %s (no coordinates)" % poi.get("name"))
            continue
        props = {"kind": "poi", "name": poi.get("name"), "city": poi.get("city")}
        if t.get("fallback"):
            props["fallback"] = True
            props["fallback_reason"] = t.get("fallback_reason")
        if t.get("matched"):
            props["matched"] = t.get("matched")
        if t.get("source"):
            props["source"] = t.get("source")
        feats.append({"type": "Feature", "properties": {k: v for k, v in props.items() if k in ALLOWED_POI_PROPS},
                      "geometry": {"type": "Point", "coordinates": pt}})
    for leg in it.get("legs", []) or []:
        # curated centroid first, then the pin already resolved for that stay (covers towns outside the curated list)
        # pass the stay's country: a bare name like Boston or Portland otherwise lands in the UK or Australia
        fk, tk = geo_lookup.canonical(leg.get("from") or "").lower(), geo_lookup.canonical(leg.get("to") or "").lower()
        a = (stay_pts.get(fk) if fk in picked_cities else None) or validator._city_centroid(leg.get("from"), city_country.get(fk)) or stay_pts.get(fk)
        b = (stay_pts.get(tk) if tk in picked_cities else None) or validator._city_centroid(leg.get("to"), city_country.get(tk)) or stay_pts.get(tk)
        if not a or not b:
            omitted.append("leg %s->%s (unknown city)" % (leg.get("from"), leg.get("to")))
            continue
        props = {"seq": leg.get("seq"), "kind": "leg", "mode": leg.get("mode"),
                 "from": leg.get("from"), "to": leg.get("to")}
        feats.append({"type": "Feature", "properties": {k: v for k, v in props.items() if k in ALLOWED_LEG_PROPS},
                      "geometry": {"type": "LineString", "coordinates": [a, b]}})
    fc = {"type": "FeatureCollection", "features": feats}
    assert fc["type"] == "FeatureCollection"
    assert all(f["type"] == "Feature" and f["geometry"]["type"] in ("Point", "LineString") for f in feats)
    return fc, omitted


def main():
    compiled = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    tiers = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    fc, omitted = build(compiled, tiers)
    Path(sys.argv[3]).write_text(json.dumps(fc, indent=1, ensure_ascii=False), encoding="utf-8")
    print("features=%d omitted=%s" % (len(fc["features"]), omitted))
    print("saved:", sys.argv[3])


if __name__ == "__main__":
    main()
