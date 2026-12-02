"""Fetch and build every geographic lookup Finna uses that is not (or may not be) checked in.
Local-only after the downloads, no Ember calls, no API keys.
    python scripts/fetch_geo_data.py              # GeoNames cities500 offline index (git-ignored, ~14 MB download)
    python scripts/fetch_geo_data.py --all        # also rebuild data/airports.json + data/cities.json from source
    python scripts/fetch_geo_data.py --overture "-85.9 8.0 -82.5 11.3"   # optional: pre-warm an Overture places box
Sources and licences: data/README.md.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import geonames_data  # noqa: E402

DL = ROOT / ".finna-cache" / "downloads"
AIRPORTS_URL = "https://davidmegginson.github.io/ourairports-data/airports.csv"  # OurAirports, public domain
CITIES_URL = "https://raw.githubusercontent.com/joelacus/world-cities/main/world_cities_5000.csv"  # GeoNames-derived, CC BY 4.0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--all", action="store_true", help="also rebuild data/airports.json and data/cities.json")
    ap.add_argument("--force", action="store_true", help="re-download even if cached")
    ap.add_argument("--overture", metavar="'LON LAT'", help="pre-warm one Overture places box around LON LAT")
    args = ap.parse_args()
    n = geonames_data.fetch(force=args.force)
    print("GeoNames cities500: %d places indexed -> %s" % (n, geonames_data.INDEX_PATH))
    if args.all:
        import build_geo_data
        ap_csv = geonames_data.download(AIRPORTS_URL, DL / "airports.csv", force=args.force)
        ct_csv = geonames_data.download(CITIES_URL, DL / "world_cities_5000.csv", force=args.force)
        print("airports.json:", build_geo_data.build_airports(ap_csv, ROOT / "data" / "airports.json"), "entries")
        print("cities.json:", build_geo_data.build_cities(ct_csv, ROOT / "data" / "cities.json"), "entries")
    if args.overture:
        import geo_lookup
        lon, lat = (float(x) for x in args.overture.split())
        print("Overture box:", geo_lookup.ensure_box(lon, lat) or "failed (install dependencies: uv pip install -r requirements.txt)")


if __name__ == "__main__":
    main()
