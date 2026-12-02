"""Offline place resolution (local-only, $0). Order: curated table first,
then IATA airports (exact code match), then 70k-town city DB, then the GeoNames
cities500 index (git-ignored, fetched once; covers towns down to ~500 people).
Returns (lon, lat, source) so the UI can badge provenance.
"""
import json
import unicodedata
from pathlib import Path

import geonames_data

ROOT = Path(__file__).resolve().parent.parent


def norm(s):
    s = (s or "").lower().strip()
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def _load():
    curated = json.loads((ROOT / "data" / "centroids.json").read_text(encoding="utf-8"))
    airports = json.loads((ROOT / "data" / "airports.json").read_text(encoding="utf-8"))
    cities = json.loads((ROOT / "data" / "cities.json").read_text(encoding="utf-8"))
    index = {}
    for c in cities:
        index.setdefault(norm(c["name"]), []).append(c)
    return curated, airports, index


CURATED, AIRPORTS, CITY_INDEX = _load()
_PLACES_CON = {}
BOX_HALF_DEG = 0.5


def _box_path(lon, lat):
    return ROOT / ".finna-cache" / "places" / ("box_%s_%s.parquet" % (round(float(lon) * 2) / 2, round(float(lat) * 2) / 2))


def ensure_box(lon, lat):
    """One-time per region: extract a 1x1deg Overture box to git-ignored cache. Returns path or None."""
    import os
    import tempfile
    path = _box_path(lon, lat)
    if path.exists():
        return path
    home = os.environ.get("HOME", "")
    try:
        test = os.path.join(home, ".duckdb")
        os.makedirs(test, exist_ok=True)
    except Exception:
        os.environ["HOME"] = tempfile.gettempdir()
    try:
        import duckdb
    except ImportError:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    try:
        con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial;")
    except Exception:
        pass
    xmin, xmax, ymin, ymax = float(lon) - BOX_HALF_DEG - 1, float(lon) + BOX_HALF_DEG + 1, float(lat) - BOX_HALF_DEG - 1, float(lat) + BOX_HALF_DEG + 1
    q = "COPY (SELECT names.primary AS name, basic_category AS category, ST_Y(geometry) AS lat, ST_X(geometry) AS lon, addresses[1].country AS country, confidence FROM read_parquet('s3://overturemaps-us-west-2/release/2026-11-18.0/theme=places/type=place/*', hive_partitioning=false) WHERE bbox.xmin > %f AND bbox.xmax < %f AND bbox.ymin > %f AND bbox.ymax < %f) TO '%s' (FORMAT parquet)" % (xmin, xmax, ymin, ymax, str(path))
    try:
        print("geo_lookup: first-seen region (%.2f,%.2f) — one-time Overture box extract…" % (float(lon), float(lat)))
        con.execute(q)
        return path
    except Exception as e:
        print("geo_lookup: box extract failed: " + str(e)[:200])
        return None


def places_lookup(name, country, center=None):
    """Offline box cache (git-ignored). Exact match, else best confident substring."""
    if not name:
        return None, None
    if center:
        path = ensure_box(center[0], center[1])
    else:
        return None, None
    if path is None or not path.exists():
        return None, None
    try:
        import duckdb
    except ImportError:
        return None, None
    key = str(path)
    con = _PLACES_CON.get(key)
    if con is None:
        con = duckdb.connect()
        _PLACES_CON[key] = con
    want = norm(name)
    try:
        rows = con.execute(
            "SELECT name, lat, lon, confidence FROM read_parquet('%s') WHERE lower(name) = ? LIMIT 1" % str(path),
            [want]).fetchall()
        if not rows:
            rows = con.execute(
                "SELECT name, lat, lon, confidence FROM read_parquet('%s') WHERE lower(name) LIKE '%' || ? || '%' AND confidence >= 0.5 ORDER BY confidence DESC LIMIT 1" % str(path),
                [want]).fetchall()
        if rows:
            nm, lat, lon, _conf = rows[0]
            return [lon, lat], "overture-box"
    except Exception:
        pass
    return None, None

CITY_ALIASES = {
    "warsaw": "Warszawa", "lodz": "\u0141\u00f3d\u017a", "poznan": "Pozna\u0144",
    "ponzan": "Pozna\u0144", "wroclaw": "Wroc\u0142aw", "warclaw": "Wroc\u0142aw",
    "krakow": "Krak\u00f3w", "cracow": "Krak\u00f3w",
    "washington": "Washington, D.C.", "washington, d.c.": "Washington, D.C.", "dc": "Washington, D.C.",
    "dca": "Washington, D.C.", "iad": "Washington, D.C.",
    "mia": "Miami", "mid": "M\u00e9rida", "dfw": "Dallas", "ord": "Chicago",
}


def canonical(name):
    if isinstance(name, str) and name.lower() in CITY_ALIASES:
        return CITY_ALIASES[name.lower()]
    return name


def curated_lookup(city):
    hit = CURATED.get(city)
    if isinstance(hit, dict) and "lon" in hit and "lat" in hit:
        return [hit["lon"], hit["lat"]], "curated"
    if isinstance(hit, (list, tuple)) and len(hit) == 2:
        return [hit[0], hit[1]], "curated"
    return None, None


def resolve(name, country=None):
    if not isinstance(name, str) or not name.strip():
        return None, None
    name = canonical(name)
    pt, src = curated_lookup(name)
    if pt:
        return pt, src
    code = name.strip().upper()
    if len(code) == 3 and code.isalpha() and code in AIRPORTS:
        a = AIRPORTS[code]
        return [a["lon"], a["lat"]], "airport:" + code
    cands = CITY_INDEX.get(norm(name), [])
    if country and isinstance(country, str):
        cc = country.strip().upper()
        for c in cands:
            if (c.get("country") or "").upper() == cc:
                return [c["lon"], c["lat"]], "city-db"
        # right name, wrong or unknown country in the 5k DB: try the 500-population index for that country
        gpt, gsrc = geonames_data.lookup(name, cc)
        if gpt:
            return gpt, gsrc
    if cands:
        c = cands[0]
        return [c["lon"], c["lat"]], "city-db~" + (c.get("country") or "?")
    if country and isinstance(country, str):
        return None, None  # a country was given and nothing matched in it: never pin another country
    return geonames_data.lookup(name, None)
