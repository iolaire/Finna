"""GeoNames cities500 offline gazetteer (local-only lookups, $0).
Source: https://download.geonames.org/export/dump/cities500.zip (~14 MB zipped, ~185k places with
population > 500 or admin seats). CC BY 4.0: see data/README.md for the required attribution.
Nothing here is committed: the zip and the compact index live in git-ignored .finna-cache/geonames/.
Fetch once with `python scripts/fetch_geo_data.py`; geo_lookup also fetches on first miss unless
FINNA_NO_DOWNLOAD=1 is set. All failures degrade to "no match", never an exception.
"""
import os
import sqlite3
import sys
import unicodedata
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".finna-cache" / "geonames"
URL = "https://download.geonames.org/export/dump/cities500.zip"
ZIP_PATH = CACHE / "cities500.zip"
INDEX_PATH = CACHE / "cities500.sqlite"
INDEX_VERSION = 2
MAX_ALT_LEN = 40
USER_AGENT = "Finna-hackathon/0.1 (+https://github.com/iolaire/Finna)"


def norm(s):
    s = (s or "").lower().strip()
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def download(url, dest, force=False):
    """Download url to dest (atomic rename). Returns dest. Raises on network failure."""
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
    if tmp.stat().st_size == 0:
        tmp.unlink()
        raise IOError("empty download from " + url)
    tmp.replace(dest)
    return dest


def build_index(zip_path=ZIP_PATH, out=INDEX_PATH):
    """Parse cities500.txt into SQLite: place(id, name, cc, lat, lon, pop, admin1) + alias(key, is_primary, place_id).
    is_primary=1 for the official and ASCII names, 0 for alternate spellings (<= 40 chars)."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".part")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(str(tmp))
    con.executescript(
        "CREATE TABLE place(id INTEGER PRIMARY KEY, name TEXT, cc TEXT, lat REAL, lon REAL, pop INTEGER, admin1 TEXT);"
        "CREATE TABLE alias(key TEXT, is_primary INTEGER, place_id INTEGER);"
        "CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT);")
    n = 0
    with zipfile.ZipFile(zip_path) as z:
        with z.open("cities500.txt") as f:
            places, aliases = [], []
            for raw in f:
                p = raw.decode("utf-8").rstrip("\n").split("\t")
                if len(p) < 15:
                    continue
                try:
                    lat, lon, pop = float(p[4]), float(p[5]), int(p[14] or 0)
                except ValueError:
                    continue
                n += 1
                places.append((n, p[1], p[8], round(lat, 5), round(lon, 5), pop, p[10]))
                prim = {norm(p[1]), norm(p[2])} - {""}
                for k in prim:
                    aliases.append((k, 1, n))
                for a in set(p[3].split(",")):
                    k = norm(a)
                    if k and len(k) <= MAX_ALT_LEN and k not in prim:
                        aliases.append((k, 0, n))
    con.executemany("INSERT INTO place VALUES (?,?,?,?,?,?,?)", places)
    con.executemany("INSERT INTO alias VALUES (?,?,?)", aliases)
    con.execute("CREATE INDEX alias_key ON alias(key)")
    con.execute("INSERT INTO meta VALUES ('v', ?)", (str(INDEX_VERSION),))
    con.commit()
    con.close()
    tmp.replace(out)
    return n


def fetch(force=False):
    """Download (if needed) and index. Returns row count."""
    download(URL, ZIP_PATH, force=force)
    return build_index()


_CON = None
_TRIED = False


def _load():
    global _CON, _TRIED
    if _CON is not None:
        return _CON
    if not INDEX_PATH.exists():
        if _TRIED or os.environ.get("FINNA_NO_DOWNLOAD") == "1":
            return None
        _TRIED = True
        try:
            print("geonames: first use, downloading cities500 (~14 MB, one time)...", file=sys.stderr)
            fetch()
        except Exception as e:  # offline, disk, bad zip: degrade quietly
            print("geonames: unavailable (%s); run scripts/fetch_geo_data.py" % str(e)[:120], file=sys.stderr)
            return None
    try:
        con = sqlite3.connect("file:%s?mode=ro" % INDEX_PATH, uri=True, check_same_thread=False)
        v = con.execute("SELECT v FROM meta WHERE k='v'").fetchone()
        if not v or v[0] != str(INDEX_VERSION):
            con.close()
            return None
        _CON = con
    except Exception:
        return None
    return _CON


def lookup(name, country=None):
    """Return ([lon, lat], source) or (None, None). Official names outrank alternate spellings, then population.
    With a country code, only that country matches. Without one, the most populous match wins and the
    source carries its country, e.g. geonames~PE."""
    con = _load()
    if con is None or not isinstance(name, str) or not name.strip():
        return None, None
    key = norm(name)
    cc = country.strip().upper() if isinstance(country, str) and len(country.strip()) == 2 else None
    sql = ("SELECT p.lon, p.lat, p.cc, a.is_primary FROM alias a JOIN place p ON p.id = a.place_id WHERE a.key = ?"
           + (" AND p.cc = ?" if cc else "") + " ORDER BY a.is_primary DESC, p.pop DESC LIMIT 1")
    try:
        row = con.execute(sql, (key, cc) if cc else (key,)).fetchone()
    except Exception:
        return None, None
    if not row:
        return None, None
    label = "geonames" if row[3] else "geonames-alt"
    return [row[0], row[1]], (label if cc else "%s~%s" % (label, row[2]))


def candidates(name, country=None, limit=10):
    """All distinct places answering to `name` (optionally within one country), best first:
    official names before alternates, then population. Returns [{name, cc, region, pop, point}].
    `region` is the admin-1 code when it is a readable label (US/CA state or province), else ''."""
    con = _load()
    if con is None or not isinstance(name, str) or not name.strip():
        return []
    cc = country.strip().upper() if isinstance(country, str) and len(country.strip()) == 2 else None
    sql = ("SELECT p.name, p.cc, p.admin1, p.pop, p.lon, p.lat, MAX(a.is_primary) FROM alias a JOIN place p ON p.id = a.place_id "
           "WHERE a.key = ?" + (" AND p.cc = ?" if cc else "") + " GROUP BY p.id ORDER BY MAX(a.is_primary) DESC, p.pop DESC LIMIT ?")
    try:
        rows = con.execute(sql, (norm(name), cc, limit) if cc else (norm(name), limit)).fetchall()
    except Exception:
        return []
    out = []
    for nm, c, adm, pop, lon, lat, _prim in rows:
        region = adm if isinstance(adm, str) and adm and not adm.isdigit() else ""
        out.append({"name": nm, "cc": c, "region": region, "pop": pop or 0, "point": [lon, lat]})
    return out
if __name__ == "__main__":
    print("indexed %d places -> %s" % (fetch(force="--force" in sys.argv), INDEX_PATH))
