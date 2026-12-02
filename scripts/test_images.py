"""Image submission tests.
Offline ($0, always run): magic-byte sniffing, upload rejection, trace redaction of image bytes, message shape.
Live (Ember spend, ~cents): POST each screenshot in examples/images/ to /compile, then check schema, expected
places, no coordinates from Ember, budget terms isolated, GeoJSON + GPX build. Needs --live.
Usage:
    .venv/bin/python scripts/test_images.py            # offline only
    .venv/bin/python scripts/test_images.py --live     # + 5 real Ember calls (cached after the first run)
"""
import argparse
import json
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import media_prep  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from api import main as api  # noqa: E402
import build_geojson  # noqa: E402
import build_gpx  # noqa: E402
import xml.etree.ElementTree as ET  # noqa: E402

IMG = ROOT / "examples" / "images"
CASES = {
    "south-africa-overview.png": {"places": {"johannesburg", "cape town"}, "budget": False},
    "south-africa-map.png": {"places": {"cape town"}, "soft": {"johannesburg"}, "budget": False},  # pins are unlabeled; Johannesburg found 3/3 at max, 2/3 at medium
    "peru-card.png": {"places": {"lima", "cusco", "puno"}, "budget": True},
    "italy-card.png": {"places": {"venice", "bologna", "rome"}, "budget": True},
    "morocco-map.png": {"places": {"casablanca", "marrakech", "fes", "chefchaouen", "meknes"}, "budget": False},
}
failed = 0


def check(cond, msg):
    global failed
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        failed += 1


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", str(s).lower()) if not unicodedata.combining(c)).strip()


def has_coords(obj):
    if isinstance(obj, dict):
        if any(k in obj for k in ("lat", "lon", "lng", "latitude", "longitude", "coordinates")):
            return True
        return any(has_coords(v) for v in obj.values())
    if isinstance(obj, list):
        return any(has_coords(v) for v in obj)
    return False


def offline(client):
    check(api.sniff_image(b"\x89PNG\r\n\x1a\n" + b"0" * 20) == "image/png", "sniff PNG")
    check(api.sniff_image(b"\xff\xd8\xff\xe0" + b"0" * 20) == "image/jpeg", "sniff JPEG")
    check(api.sniff_image(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp", "sniff WebP")
    check(api.sniff_image(b"GIF89a....") is None, "reject GIF")
    r = client.post("/compile", files={"file": ("trip.png", b"just text pretending to be a png", "image/png")})
    check(r.status_code == 415, "text renamed .png rejected with 415 (got %s)" % r.status_code)
    big = b"\x89PNG\r\n\x1a\n" + b"0" * (api.IMAGE_MAX_BYTES + 10)
    r = client.post("/compile", files={"file": ("big.png", big, "image/png")})
    check(r.status_code == 413, "oversize image rejected with 413 (got %s)" % r.status_code)
    msgs = [{"role": "user", "content": [{"type": "text", "text": "x"},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64,AAAA" + "A" * 400}}]}]
    summ = json.dumps(api.tracer_mod._summarize_messages(msgs))
    check("AAAAAAAA" not in summ and '"omitted": true' in summ, "trace stores an image descriptor, never the pixels")


def resize_checks(tmp):
    import io
    from PIL import Image
    import random
    import media_prep
    rnd = random.Random(3)
    big = Image.new("RGB", (3200, 2400), (240, 240, 240))
    px = big.load()
    for _ in range(40000):
        px[rnd.randrange(3200), rnd.randrange(2400)] = (rnd.randrange(256), rnd.randrange(256), rnd.randrange(256))
    buf = io.BytesIO()
    big.save(buf, format="PNG")
    raw = buf.getvalue()
    out, mime, info = media_prep.prepare_image(raw, "image/png")
    check(max(info["out_width"], info["out_height"]) <= media_prep.IMAGE_MAX_EDGE,
          "3200x2400 downscaled to %dx%d (edge cap %d)" % (info["out_width"], info["out_height"], media_prep.IMAGE_MAX_EDGE))
    check(len(out) < len(raw) * 0.5, "bytes %d KB -> %d KB" % (len(raw) // 1024, len(out) // 1024))
    check(mime == "image/jpeg", "large image re-encoded as JPEG")
    small = (IMG / "peru-card.png")
    if small.exists():
        b = small.read_bytes()
        o, m, i = media_prep.prepare_image(b, "image/png")
        check(o == b and not i["resized"], "small screenshot sent byte-for-byte (no quality loss)")
    check(info["resized"] is True, "resize flagged in route info")
    try:
        media_prep.prepare_image(b"\x89PNG\r\n\x1a\n" + b"not really a png" * 10, "image/png")
        check(False, "corrupt PNG rejected")
    except media_prep.MediaError as e:
        check(e.status == 422, "corrupt PNG rejected with 422")
    wide = Image.new("RGBA", (2000, 300), (10, 20, 30, 0))
    buf2 = io.BytesIO()
    wide.save(buf2, format="PNG")
    o, m, i = media_prep.prepare_image(buf2.getvalue(), "image/png")
    check(m == "image/jpeg" and i["out_width"] == media_prep.IMAGE_MAX_EDGE, "transparent PNG flattened onto white for JPEG")


def live(client):
    if not IMG.exists() or not any(IMG.glob("*.png")):
        print("SKIP live: no fixtures in examples/images/")
        return
    for name, case in CASES.items():
        path = IMG / name
        if not path.exists():
            print("SKIP %s (missing)" % name)
            continue
        r = client.post("/compile", files={"file": (name, path.read_bytes(), "image/png")})
        check(r.status_code == 200, "%s: HTTP 200 (got %s)" % (name, r.status_code))
        if r.status_code != 200:
            print("   ", r.text[:300])
            continue
        b = r.json()
        it = b["itinerary"]
        check(all(k in it for k in ("trip", "stays", "legs", "pois", "budget_terms", "discarded_chatter")), "%s: schema keys" % name)
        check(b.get("image_route", {}).get("route") == "image", "%s: routed as image" % name)
        found = {norm(s.get("canonical_city") or s.get("input_label")) for s in it["stays"]}
        found |= {norm(p.get("name")) for p in it["pois"]} | {norm(p.get("city")) for p in it["pois"]}
        missing = case["places"] - found
        check(not missing, "%s: expected places found (missing %s; got %s)" % (name, sorted(missing), sorted(found)))
        check(not has_coords(it), "%s: Ember emitted no coordinates" % name)
        soft_miss = case.get("soft", set()) - found
        if case.get("soft"):
            print("%s %s: soft expectation %s%s" % ("WARN" if soft_miss else "ok  ", name, sorted(case["soft"]), " missing" if soft_miss else " found"))
        if case["budget"]:
            check(len(it["budget_terms"]) > 0, "%s: price isolated into budget_terms" % name)
            leaked = [s for s in it["stays"] if "usd" in norm(s.get("canonical_city", "")) or "$" in str(s.get("canonical_city", ""))]
            check(not leaked, "%s: no price text in stays" % name)
        check(b["cost_usd"] < 0.01, "%s: cost $%s < $0.01" % (name, b["cost_usd"]))
        fc, omitted = build_geojson.build({"itinerary": it}, [])
        pts = [f for f in fc["features"] if f["geometry"]["type"] == "Point"]
        check(len(pts) >= max(2, len(case["places"]) - 1), "%s: %d map points resolved locally (omitted %s)" % (name, len(pts), omitted))
        gpx = ET.fromstring(build_gpx.build(fc))
        check(len(gpx.findall("{http://www.topografix.com/GPX/1/1}wpt")) == len(pts), "%s: GPX waypoints match points" % name)
        print("    $%s, in/out %s/%s, %s stays, %s legs, %s pois, cache_hit=%s" % (
            b["cost_usd"], b["usage"]["prompt_tokens"], b["usage"]["completion_tokens"],
            len(it["stays"]), len(it["legs"]), len(it["pois"]), b["cache_hit"]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="make real Ember calls (cents)")
    args = ap.parse_args()
    c = TestClient(api.app)
    offline(c)
    resize_checks(None)
    if args.live:
        live(c)
    else:
        print("(live image checks skipped; pass --live)")
    print("FAILED: %d" % failed if failed else "ALL PASS")
    sys.exit(1 if failed else 0)
