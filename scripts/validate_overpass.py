"""Server-side Overpass validation (local + requests, no Ember).

probe() tries mirrors sequentially with backoff and a proper User-Agent.
tier_for() grades each assembled block: exact (named hit) | area
(query returned features) | centroid (fallback from data/centroids.json).

Usage:
    .venv/bin/python scripts/validate_overpass.py compiled.json
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
CENTROIDS = json.loads((ROOT / "data" / "centroids.json").read_text(encoding="utf-8"))
from assemble_overpass import _canonical_city

MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
UA = "FinnaValidator/0.1 (contact: finna-local; hackathon research, low cadence)"
PROBE_CACHE_DIR = ROOT / ".finna-cache" / "probes"
PROBE_TTL_S = 7 * 24 * 3600


def _probe_cache_get(key):
    import hashlib
    p = PROBE_CACHE_DIR / (hashlib.sha256(key.encode("utf-8")).hexdigest()[:32] + ".json")
    try:
        rec = json.loads(p.read_text(encoding="utf-8"))
        if time.time() - rec.get("at", 0) < PROBE_TTL_S:
            meta = dict(rec["meta"])
            meta["cache_hit"] = True
            return rec["elements"], meta
    except (FileNotFoundError, ValueError, KeyError, json.JSONDecodeError):
        pass
    return None


def _probe_cache_put(key, elements, meta):
    import hashlib
    try:
        PROBE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        p = PROBE_CACHE_DIR / (hashlib.sha256(key.encode("utf-8")).hexdigest()[:32] + ".json")
        p.write_text(json.dumps({"at": time.time(), "elements": elements, "meta": meta}), encoding="utf-8")
    except OSError:
        pass


def probe(ql, timeout=60, cache=True):
    if cache:
        hit = _probe_cache_get(ql)
        if hit is not None:
            return hit
    data = urllib.parse.urlencode({"data": ql}).encode()
    last_err = "no mirrors tried"
    for url in MIRRORS:
        t0 = time.time()
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read().decode("utf-8", "ignore")
            ms = int((time.time() - t0) * 1000)
            try:
                els = json.loads(body).get("elements", [])
            except Exception:
                return None, {"mirror": url, "ms": ms, "error": "non-JSON: " + body[:120]}
            _probe_cache_put(ql, els, {"mirror": url, "ms": ms, "http": 200})
            return els, {"mirror": url, "ms": ms, "http": 200}
        except Exception as e:
            last_err = str(e)[:160]
            time.sleep(3)
    return None, {"mirror": None, "ms": 0, "error": last_err}


def _el_point(el):
    if "lon" in el and "lat" in el:
        return [el["lon"], el["lat"]]
    c = el.get("center") or {}
    if "lon" in c and "lat" in c:
        return [c["lon"], c["lat"]]
    return None


def _city_centroid(city, country=None):
    import geo_lookup
    pt, _src = geo_lookup.resolve(city, country)
    return pt


def _place_fallback(city):
    """Last resort: OSM place-node center (deterministic, no Ember)."""
    city = _canonical_city(city) if isinstance(city, str) else city
    if not city or not _clean_value(city):
        return None
    ql = '[out:json][timeout:25];nwr["name"="%s"]["place"~"city|town|village|hamlet|municipality"];out center 1;' % city
    els, meta = probe(ql, timeout=40)
    if not els:
        return None
    for el in els:
        pt = _el_point(el)
        if pt:
            return pt
    return None


def _clean_value(v):
    if not isinstance(v, str) or not v:
        return None
    if any(ord(ch) < 32 or ch in ';{}()[]"' for ch in v):
        return None
    return v


def places_tier(block):
    """Instant local exact tier from the Overture slice. Returns tier dict or None."""
    import geo_lookup
    if block.get("kind") != "poi":
        return None
    label = block.get("label") or ""
    center, _csrc = geo_lookup.resolve(block.get("city"), block.get("country"))
    pt, src = geo_lookup.places_lookup(label, block.get("country"), center)
    if not pt:
        return None
    return {
        "id": block.get("id"), "kind": "poi", "city": block.get("city"),
        "label": label, "mirror": "local", "ms": 0, "elements": 1,
        "tier": "exact", "fallback": False, "fallback_reason": None,
        "point": pt, "matched": label, "source": src, "cached": True,
    }


def stay_local_tier(block):
    """Instant local tier for a stay. The Overpass stay query only counts attractions in a city area and the
    pin was always the local city point anyway, so a city the offline resolver knows needs no network call
    (large cities took 30-55 s per probe). Returns tier dict or None when the city is not known locally."""
    if block.get("kind") != "stay":
        return None
    pt, src = _city_centroid_src(block.get("city"), block.get("country"))
    if not pt:
        return None
    return {
        "id": block.get("id"), "kind": "stay", "city": block.get("city"),
        "label": block.get("label"), "mirror": "local", "ms": 0, "elements": 0,
        "tier": "centroid", "fallback": False, "fallback_reason": None,
        "point": pt, "source": src, "cached": True,
    }
def _city_centroid_src(city, country=None):
    import geo_lookup
    return geo_lookup.resolve(city, country)
def _target_name(block):
    label = (block.get("label") or "").lower()
    return label


def _tier_for(block, elements, meta):
    city = block.get("city")
    centroid = _city_centroid(city, block.get("country"))
    base = {
        "id": block.get("id"), "kind": block.get("kind"), "city": city,
        "label": block.get("label"), "mirror": meta.get("mirror"), "cached": bool(meta.get("cache_hit")),
        "ms": meta.get("ms"), "elements": len(elements) if elements is not None else 0,
    }
    if elements is None:
        base.update({"tier": "centroid", "fallback": True,
                     "fallback_reason": "probe failed (%s); city centroid" % meta.get("error", "?")[:100],
                     "point": centroid})
        return base
    target = _target_name(block)
    if block.get("kind") == "poi" and target:
        for el in elements:
            nm = ((el.get("tags") or {}).get("name") or "").lower()
            if nm and (nm in target or target in nm):
                pt = _el_point(el)
                base.update({"tier": "exact", "fallback": False, "fallback_reason": None,
                             "point": pt or centroid, "matched": nm})
                return base
    if elements:
        pt = None
        if block.get("kind") == "poi":
            for el in elements:
                pt = _el_point(el)
                if pt:
                    break
        base.update({"tier": "area", "fallback": False, "fallback_reason": None,
                     "point": pt or centroid})
        return base
    base.update({"tier": "centroid", "fallback": True,
                 "fallback_reason": "query returned 0 elements; city centroid",
                 "point": centroid})
    return base


def tier_for(block, elements, meta):
    base = _tier_for(block, elements, meta)
    if base.get("point") is None and block.get("city"):
        pt = _place_fallback(block.get("city"))
        if pt:
            base["point"] = pt
            base["tier"] = "area"
            base["fallback"] = True
            prev = base.get("fallback_reason") or "no coordinates"
            base["fallback_reason"] = prev + " | OSM place-node center"
    return base


def validate_blocks(blocks, sleep_s=2):
    report = []
    for b in blocks:
        pt = places_tier(b) or stay_local_tier(b)
        if pt is not None:
            report.append(pt)
            continue
        from assemble_overpass import validate_ql
        errs = validate_ql(b["overpass_ql"])
        if errs:
            report.append({"id": b.get("id"), "tier": "centroid", "fallback": True,
                           "fallback_reason": "QL parse: " + "; ".join(errs),
                           "point": _city_centroid(b.get("city")), "elements": 0})
            continue
        els, meta = probe(b["overpass_ql"])
        report.append(tier_for(b, els, meta))
        time.sleep(sleep_s)
    return report


def main():
    compiled = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    blocks = compiled.get("overpass", [])
    report = validate_blocks(blocks)
    for r in report:
        print("%s | %s | %s | els=%s | %sms | %s | pt=%s" % (
            r["id"], r["kind"], r["tier"], r["elements"], r.get("ms"),
            r["mirror"], r["point"]))
        if r.get("fallback_reason"):
            print("   fallback: " + r["fallback_reason"])
    tiers = {}
    for r in report:
        tiers[r["tier"]] = tiers.get(r["tier"], 0) + 1
    print("tiers:", tiers)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps(report, indent=1), encoding="utf-8")
        print("saved:", sys.argv[2])


if __name__ == "__main__":
    main()
