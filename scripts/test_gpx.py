"""Round-trip check: GeoJSON -> GPX -> parse, compare counts, order, coordinates.
Usage: .venv/bin/python scripts/test_gpx.py  (exit 0 = pass; $0, no Ember)
"""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_gpx

NS = {"g": "http://www.topografix.com/GPX/1/1"}
failed = 0


def check(cond, msg):
    global failed
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        failed += 1


for demo in sorted((ROOT / "demo").glob("*.geojson")):
    fc = json.loads(demo.read_text(encoding="utf-8"))
    root = ET.fromstring(build_gpx.build(fc, name=demo.stem))
    feats = fc["features"]
    pts = [f for f in feats if f["geometry"]["type"] == "Point"]
    legs = sorted((f for f in feats if f["properties"]["kind"] == "leg"), key=lambda f: f["properties"]["seq"])
    wpts = root.findall("g:wpt", NS)
    rtes = root.findall("g:rte", NS)
    check(len(wpts) == len(pts), "%s: %d waypoints == %d points" % (demo.name, len(wpts), len(pts)))
    check(len(rtes) == len(legs), "%s: %d routes == %d legs" % (demo.name, len(rtes), len(legs)))
    check(root.find("g:trk", NS) is None, "%s: no <trk> (legs are not recorded paths)" % demo.name)
    stays = sorted((f for f in pts if f["properties"]["kind"] == "stay"), key=lambda f: f["properties"]["seq"])
    for w, f in zip(wpts[:len(stays)], stays):
        lon, lat = f["geometry"]["coordinates"]
        ok = abs(float(w.get("lat")) - lat) < 1e-5 and abs(float(w.get("lon")) - lon) < 1e-5
        check(ok, "%s: stay %s coords + chronological order" % (demo.name, f["properties"].get("seq")))
    for r, f in zip(rtes, legs):
        rp = r.findall("g:rtept", NS)
        (alon, alat), (blon, blat) = f["geometry"]["coordinates"]
        ok = (len(rp) == 2 and abs(float(rp[0].get("lat")) - alat) < 1e-5 and abs(float(rp[1].get("lon")) - blon) < 1e-5
              and r.find("g:type", NS).text == (f["properties"].get("mode") or "leg"))
        check(ok, "%s: leg %s endpoints + mode" % (demo.name, f["properties"].get("seq")))
# special characters must be escaped
tricky = {"type": "FeatureCollection", "features": [{"type": "Feature",
          "properties": {"kind": "poi", "name": "Tom & <Jerry's> \"Cafe\""},
          "geometry": {"type": "Point", "coordinates": [1.0, 2.0]}}]}
ET.fromstring(build_gpx.build(tricky))
check(True, "XML escaping of & < > quotes")
sys.exit(1 if failed else 0)
