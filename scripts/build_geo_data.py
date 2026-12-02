"""Build trimmed geo datasets from downloaded sources (local-only, run once).

Inputs (not committed): /tmp/airports.csv (OurAirports, public domain),
/tmp/world_cities_5000.csv (GeoNames-derived, CC-BY 4.0 — see data/README).
Outputs (committed): data/airports.json (IATA airports), data/cities.json.
"""
import csv
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build_airports(src, dst):
    ap = {}
    with open(src, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            code = (r["iata_code"] or "").strip().upper()
            if not code or r["type"] not in ("large_airport", "medium_airport", "small_airport"):
                continue
            ap[code] = {
                "iata": code,
                "name": r["name"],
                "city": r["municipality"],
                "country": r["iso_country"],
                "lat": float(r["latitude_deg"]),
                "lon": float(r["longitude_deg"]),
            }
    dst.write_text(json.dumps(ap, ensure_ascii=False), encoding="utf-8")
    return len(ap)


def build_cities(src, dst):
    cities = []
    with open(src, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            cities.append({
                "name": r["name"],
                "country": r["country"],
                "lat": float(r["lat"]),
                "lon": float(r["lng"]),
            })
    dst.write_text(json.dumps(cities, ensure_ascii=False), encoding="utf-8")
    return len(cities)


def main():
    n_ap = build_airports("/tmp/airports.csv", ROOT / "data" / "airports.json")
    n_ct = build_cities("/tmp/world_cities_5000.csv", ROOT / "data" / "cities.json")
    print("airports:", n_ap, "cities:", n_ct)
    print("bytes:", os.path.getsize(ROOT / "data" / "airports.json"), os.path.getsize(ROOT / "data" / "cities.json"))


if __name__ == "__main__":
    main()
