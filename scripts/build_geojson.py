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

ALLOWED_STAY_PROPS = {"seq", "kind", "city", "nights", "note", "fallback", "fallback_reason"}
ALLOWED_POI_PROPS = {"kind", "name", "city", "fallback", "fallback_reason", "matched"}
ALLOWED_LEG_PROPS = {"seq", "kind", "mode", "from", "to", "fallback", "fallback_reason"}


def build(compiled, tiers):
    it = compiled.get("itinerary", {})
    by_id = {t.get("id"): t for t in tiers}
    feats, omitted = [], []
    for stay in it.get("stays", []) or []:
        seq = stay.get("seq")
        t = by_id.get("stay-%s" % seq, {})
        pt = t.get("point")
        if not pt:
            omitted.append("stay-%s (no coordinates)" % seq)
            continue
        props = {"seq": seq, "kind": "stay", "city": stay.get("canonical_city"),
                 "nights": stay.get("nights")}
        if stay.get("note"):
            props["note"] = stay.get("note")
        if t.get("fallback"):
            props["fallback"] = True
            props["fallback_reason"] = t.get("fallback_reason")
        feats.append({"type": "Feature", "properties": {k: v for k, v in props.items() if k in ALLOWED_STAY_PROPS},
                      "geometry": {"type": "Point", "coordinates": pt}})
    for i, poi in enumerate(it.get("pois", []) or []):
        t = by_id.get("poi-%d" % (len(it.get("stays", []) or []) + i + 1), {})
        if not t:
            t = next((x for x in tiers if x.get("kind") == "poi" and x.get("label") == poi.get("name")), {})
        pt = t.get("point")
        if not pt:
            omitted.append("poi %s (no coordinates)" % poi.get("name"))
            continue
        props = {"kind": "poi", "name": poi.get("name"), "city": poi.get("city")}
        if t.get("fallback"):
            props["fallback"] = True
            props["fallback_reason"] = t.get("fallback_reason")
        if t.get("matched"):
            props["matched"] = t.get("matched")
        feats.append({"type": "Feature", "properties": {k: v for k, v in props.items() if k in ALLOWED_POI_PROPS},
                      "geometry": {"type": "Point", "coordinates": pt}})
    for leg in it.get("legs", []) or []:
        a = validator._city_centroid(leg.get("from"))
        b = validator._city_centroid(leg.get("to"))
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
