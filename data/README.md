# Finna geographic data
Everything here resolves place names to coordinates locally: no Ember calls, no API keys, no tracking.
Ember returns names only. These tables turn names into pins.

## What is checked in and what is not
| Data | Checked in? | Get it / rebuild it | Licence |
|---|---|---|---|
| `centroids.json` | yes | hand-curated by the Finna author | MIT (this repo) |
| `airports.json` (~1.2 MB) | yes | `python scripts/fetch_geo_data.py --all` | OurAirports, public domain |
| `cities.json` (~5.2 MB) | yes | `python scripts/fetch_geo_data.py --all` | GeoNames-derived, CC BY 4.0 |
| GeoNames `cities500` index (~14 MB download, ~68 MB index) | **no**, `.finna-cache/geonames/` | `python scripts/fetch_geo_data.py` (also auto-fetched on first use) | GeoNames, CC BY 4.0 |
| Overture Maps Places boxes (~5 MB each) | **no**, `.finna-cache/places/` | extracted on first use per 1 degree box, or `python scripts/fetch_geo_data.py --overture "LON LAT"` | Overture, CDL |
| Overpass probe cache | **no**, `.finna-cache/probes/` | created by use | OpenStreetMap, ODbL |
| `benchmark_corpus/` | yes | `python scripts/make_benchmark_corpus.py` | MIT (original, no real PII) |
| `examples/images/*.png` | **no** (git-ignored) | your own screenshots, see `examples/images/README.md` | third party, not redistributed |

Set `FINNA_NO_DOWNLOAD=1` to stop any automatic download (offline use). Missing optional data degrades to "no match", never an error.

## Sources and required attribution
- **OurAirports** `airports.csv` (https://ourairports.com/data/, mirrored at https://davidmegginson.github.io/ourairports-data/). Public domain, no attribution required. Filtered to large, medium and small airports with IATA codes.
- **GeoNames** (https://www.geonames.org). Licensed **CC BY 4.0** (https://creativecommons.org/licenses/by/4.0/). The data is provided "as is" without warranty. Used two ways:
  - `cities.json` is built from `world_cities_5000.csv` in https://github.com/joelacus/world-cities, which derives from GeoNames (towns of 5,000+, about 70k entries).
  - The offline index is built directly from https://download.geonames.org/export/dump/cities500.zip (places with population over 500 or admin seats, about 237k rows today, with alternate spellings so "Fez", "Fes" and "Fès" all match).
  - Attribution: *"City data includes information from GeoNames (https://www.geonames.org), licensed under CC BY 4.0."*
- **Overture Maps Places** (https://overturemaps.org). **CDL** licence (https://cdla.dev/permissive-1-0/). Attribution: *"Place data © Overture Maps Foundation, licensed under CDL."* Slices are extracted per trip-sized box into the git-ignored cache. Nothing is vendored.
- **OpenStreetMap** via public Overpass servers and the CARTO Positron basemap. Data © OpenStreetMap contributors, **ODbL** (https://www.openstreetmap.org/copyright). Probe results are cached locally and not committed. The committed `demo/*.geojson` pins may include OSM-derived coordinates, so the attribution applies to them.

## Lookup order (`scripts/geo_lookup.py`)
1. `centroids.json` curated table (always wins)
2. IATA airport code
3. `cities.json` (country-filtered when the country is known, otherwise first match flagged `~CC`)
4. GeoNames `cities500` index: official names before alternate spellings, then largest population. With a country code it only matches inside that country and never pins another one. Without one, the source carries the country (`geonames~PE`).
5. Named venues: Overture box, then server-side Overpass probes
6. City centroid fallback with a visible badge

Every resolved point carries its source, and the map and the GPX export repeat it.

## Rebuild from scratch
```bash
python scripts/fetch_geo_data.py          # GeoNames index only (git-ignored)
python scripts/fetch_geo_data.py --all    # + regenerate data/airports.json and data/cities.json
python scripts/test_geonames.py           # checks the lookup tiers
```
Downloads go to `.finna-cache/downloads/` (git-ignored). `--all` overwrites the two committed JSON files, so review `git diff --stat data/` before committing.
