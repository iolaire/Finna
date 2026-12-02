"""GeoNames cities500 tier checks ($0, offline once the index exists).
Usage: .venv/bin/python scripts/test_geonames.py   (fetches the index on first run unless FINNA_NO_DOWNLOAD=1)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geo_lookup  # noqa: E402
import geonames_data  # noqa: E402

failed = 0


def check(cond, msg):
    global failed
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        failed += 1


def near(pt, lon, lat, tol=0.3):
    return pt is not None and abs(pt[0] - lon) < tol and abs(pt[1] - lat) < tol


if geonames_data._load() is None:
    print("SKIP: GeoNames index unavailable (run scripts/fetch_geo_data.py)")
    sys.exit(0)
pt, src = geo_lookup.resolve("Erfoud", "MA")
check(near(pt, -4.23, 31.44) and src.startswith("geonames"), "Erfoud, MA resolves (%s)" % src)
pt, src = geo_lookup.resolve("Ollantaytambo", "PE")
check(near(pt, -72.26, -13.26), "Ollantaytambo, PE resolves (%s)" % src)
pt, src = geo_lookup.resolve("San Gimignano", "IT")
check(near(pt, 11.03, 43.47), "San Gimignano, IT resolves (%s)" % src)
pt, src = geo_lookup.resolve("Machu Picchu", "PE")
check(near(pt, -72.52, -13.16, 0.5) and src.startswith("geonames-alt"), "Machu Picchu via alternate name (%s)" % src)
pt, src = geo_lookup.resolve("Erfoud", None)
check(src == "geonames-alt~MA", "no country: result is tagged with its country (%s)" % src)
pt, src = geo_lookup.resolve("Aguas Calientes", "PE")
check(pt is None, "a country that has no match returns None, not a pin in another country")
pt, src = geo_lookup.resolve("Lima", "PE")
check(src == "city-db", "committed city DB still wins when it has the answer (%s)" % src)
pt, src = geo_lookup.resolve("Warsaw", "PL")
check(src == "curated", "curated table still wins (%s)" % src)
check(geo_lookup.resolve("Xyzzyville", "ZA") == (None, None), "unknown place returns (None, None)")
check(geo_lookup.resolve("", "ZA") == (None, None) and geo_lookup.resolve(None, None) == (None, None), "empty input is safe")
sys.exit(1 if failed else 0)
