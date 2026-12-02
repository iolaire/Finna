# Finna geographic data

All files here are generated or curated locally — no API calls, no tracking.

## Sources & licenses

- `airports.json` — built from **OurAirports** (`airports.csv`, all airports worldwide). OurAirports data is released into the **public domain**. Filtered to large/medium/small airports with IATA codes (8,799 entries): iata, name, city, country, lat, lon. Rebuild: `scripts/build_geo_data.py` (needs `/tmp/airports.csv` from https://ourairports.com/data/).
- `cities.json` — built from **joelacus/world-cities** `world_cities_5000.csv` (towns of 5,000+, ~70k entries): name, country, lat, lon. That repo derives from **GeoNames**, licensed **CC-BY 4.0** — attribution: "City data includes information from GeoNames (https://www.geonames.org), licensed under CC-BY 4.0." Rebuild: `scripts/build_geo_data.py` (needs `/tmp/world_cities_5000.csv`).
- Named venues (restaurants, hotels, theaters…) resolve via **Overture Maps Places** (Microsoft/Meta/Amazon/TomTom, **CDL license** — attribution: "Place data © Overture Maps Foundation (https://overturemaps.org), licensed under CDL."). Slices are extracted **on demand per trip-sized box** (1°×1°, ~5MB) into git-ignored `.finna-cache/places/` on first use, then instant forever — nothing vendored, any country works. Manual pre-warm: `scripts/extract_overture_country.py CR -85.9 8.0 -82.5 11.3`.
- `centroids.json` — hand-curated by the Finna author (fixture cities + demo hubs). Always wins over the generated DBs; add cities here when logs show misses.
- `benchmark_corpus/` + `seeds/` — original Finna-authored test narratives (no real PII; two seeds carry clearly-fake 555 numbers to exercise redaction).

## Lookup order (`scripts/geo_lookup.py`)

curated table → IATA airport code → city DB (country-filtered when known, first-match flagged `~CC` otherwise) → live OSM place-node query (last resort, never Ember). Every resolved point carries its source so the map can badge it.

## Sizes

`airports.json` ~1.2MB, `cities.json` ~5.2MB. Both committed — offline-first is the point.
