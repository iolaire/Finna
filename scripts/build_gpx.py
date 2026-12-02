"""Serialize a Finna FeatureCollection to GPX 1.1 (local-only, $0, no Ember).
Mapping (honest about precision):
  stay Point  -> <wpt> (sym Lodging), name = place or city, desc = nights/address/note/provenance
  poi Point   -> <wpt> (sym Flag), desc carries provenance (fallback badge / source)
  leg Line    -> one <rte> per leg, two <rtept>, <type> = transport mode
No <trk>: legs are straight lines between city centroids, not recorded or routed paths.
Usage:
    .venv/bin/python scripts/build_gpx.py trip.geojson out.gpx
"""
import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

NS = "http://www.topografix.com/GPX/1/1"


def _desc_stay(p):
    parts = []
    if p.get("nights"):
        parts.append("%s night(s)" % p["nights"])
    for k in ("address", "note"):
        if p.get(k):
            parts.append(str(p[k]))
    return "; ".join(parts + _provenance(p))


def _desc_poi(p):
    parts = []
    if p.get("city"):
        parts.append(str(p["city"]))
    return "; ".join(parts + _provenance(p))


def _provenance(p):
    if p.get("fallback"):
        return ["approximate: %s" % (p.get("fallback_reason") or "fallback pin")]
    if p.get("source"):
        return ["source: %s" % p["source"]]
    return []


def _wpt(coord, name, desc, sym, typ):
    lon, lat = coord[0], coord[1]
    out = ['  <wpt lat="%.6f" lon="%.6f">' % (lat, lon), "    <name>%s</name>" % escape(str(name))]
    if desc:
        out.append("    <desc>%s</desc>" % escape(desc))
    out.append("    <sym>%s</sym>" % sym)
    out.append("    <type>%s</type>" % typ)
    out.append("  </wpt>")
    return "\n".join(out)


def _rte(p, coords):
    mode = p.get("mode") or "leg"
    name = "%s to %s" % (p.get("from") or "?", p.get("to") or "?")
    out = ["  <rte>", "    <name>%s (%s)</name>" % (escape(name), escape(str(mode))),
           "    <type>%s</type>" % escape(str(mode))]
    for (lon, lat), label in zip(coords, (p.get("from"), p.get("to"))):
        out.append('    <rtept lat="%.6f" lon="%.6f"><name>%s</name></rtept>' % (lat, lon, escape(str(label or ""))))
    out.append("  </rte>")
    return "\n".join(out)


def build(fc, name="Finna itinerary"):
    feats = fc.get("features", []) if isinstance(fc, dict) else []
    stays = sorted((f for f in feats if f["properties"].get("kind") == "stay"),
                   key=lambda f: f["properties"].get("seq") or 0)
    pois = [f for f in feats if f["properties"].get("kind") == "poi"]
    legs = sorted((f for f in feats if f["properties"].get("kind") == "leg"),
                  key=lambda f: f["properties"].get("seq") or 0)
    body = []
    for f in stays:
        p = f["properties"]
        nm = p.get("place") or p.get("city") or "Stay"
        if p.get("place") and p.get("city"):
            nm = "%s (%s)" % (p["place"], p["city"])
        body.append(_wpt(f["geometry"]["coordinates"], nm, _desc_stay(p), "Lodging", "stay"))
    for f in pois:
        p = f["properties"]
        body.append(_wpt(f["geometry"]["coordinates"], p.get("name") or "POI", _desc_poi(p), "Flag", "poi"))
    for f in legs:
        body.append(_rte(f["properties"], f["geometry"]["coordinates"]))
    head = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<gpx version="1.1" creator="Finna (Muse Ember Hackathon)" xmlns="%s">\n'
            "  <metadata><name>%s</name>"
            "<desc>Compiled by Finna. Legs are straight lines between city centroids, not routed paths.</desc></metadata>\n"
            % (NS, escape(name)))
    return head + "\n".join(body) + "\n</gpx>\n"


def main():
    fc = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    Path(sys.argv[2]).write_text(build(fc), encoding="utf-8")
    print("saved:", sys.argv[2])


if __name__ == "__main__":
    main()
