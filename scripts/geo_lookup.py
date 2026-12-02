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
# --- candidate lists for the optional disambiguation step (local, $0) ---
def haversine_km(a, b):
    from math import asin, cos, radians, sin, sqrt
    (lon1, lat1), (lon2, lat2) = a, b
    p = sin(radians(lat2 - lat1) / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(radians(lon2 - lon1) / 2) ** 2
    return 12742.0 * asin(sqrt(p))
def city_candidates(name, country=None, limit=5):
    """Distinct same-name towns, narrowed to `country` when given. GeoNames (population, US/CA state) first,
    the small city DB as fallback. Returns [{label, country, region, pop, point, source}] best first
    (the point is for local use and is never sent to Ember). Towns within 25 km are merged."""
    if not isinstance(name, str) or not name.strip():
        return []
    name = canonical(name)
    cc = country.strip().upper() if isinstance(country, str) and country.strip() else None
    raw = [{"label": g["name"], "country": g["cc"], "region": g["region"], "pop": g["pop"], "point": g["point"], "source": "geonames"}
           for g in geonames_data.candidates(name, cc, limit=40)]
    if not raw:
        raw = [{"label": c["name"], "country": (c.get("country") or "?").upper(), "region": "", "pop": 0,
                "point": [c["lon"], c["lat"]], "source": "city-db"}
               for c in CITY_INDEX.get(norm(name), []) if not cc or (c.get("country") or "").upper() == cc]
    out = []
    for c in raw:
        if any(haversine_km(c["point"], o["point"]) < 25 for o in out):
            continue  # same place for mapping purposes
        if not cc and sum(1 for o in out if o["country"] == c["country"]) >= 2:
            continue  # no country given: keep the list spread across countries
        out.append(c)
        if len(out) >= limit:
            break
    return out
GENERIC_WORDS = {"park", "palace", "market", "temple", "hotel", "restaurant", "store", "station", "museum", "castle", "garden",
                 "gardens", "church", "square", "tower", "bridge", "cafe", "shop", "grove", "center", "centre", "plaza", "beach",
                 "national", "old", "town", "city", "street", "road", "with", "from", "bamboo", "monkey", "shrine", "cathedral"}
def place_candidates(name, center, limit=5):
    """Near-miss venue candidates from the cached Overture box around `center` ([lon, lat]).
    Only used when places_lookup found no confident match. Generic words (park, temple, market...) never
    count as evidence; at least half of the name's distinctive tokens must appear in the candidate.
    Returns [{label, category, km_from_city, point, source}], best match first."""
    if not name or not center:
        return []
    path = _box_path(center[0], center[1])
    if not path.exists():
        return []
    try:
        import duckdb
    except ImportError:
        return []
    toks = sorted({t for t in norm(name).replace("-", " ").split() if len(t) >= 4 and t not in GENERIC_WORDS})
    if not toks:
        return []
    key = str(path)
    con = _PLACES_CON.get(key)
    if con is None:
        con = duckdb.connect()
        _PLACES_CON[key] = con
    where = " OR ".join(["lower(name) LIKE '%' || ? || '%'"] * len(toks))
    try:
        rows = con.execute(
            "SELECT name, category, lat, lon, confidence FROM read_parquet('%s') WHERE (%s) AND confidence >= 0.3 ORDER BY confidence DESC LIMIT 60" % (str(path), where),
            toks).fetchall()
    except Exception:
        return []
    scored, seen = [], set()
    for nm, cat, lat, lon, conf in rows:
        k = norm(nm)
        if k in seen:
            continue
        seen.add(k)
        hit = sum(1 for t in toks if t in k) / float(len(toks))
        pt = [lon, lat]
        km = haversine_km(pt, center)
        if hit < 0.5 or km > 60:
            continue
        scored.append((hit, conf or 0, {"label": nm, "category": cat or "", "km_from_city": round(km), "point": pt, "source": "overture-box"}))
    scored.sort(key=lambda r: (-r[0], -r[1]))
    return [r[2] for r in scored[:limit]]
