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


def probe(ql, timeout=60):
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


def _city_centroid(city):
    hit = CENTROIDS.get(_canonical_city(city) if isinstance(city, str) else city)
    if isinstance(hit, dict) and "lon" in hit and "lat" in hit:
        return [hit["lon"], hit["lat"]]
    if isinstance(hit, (list, tuple)) and len(hit) == 2:
        return [hit[0], hit[1]]
    return None


def _target_name(block):
    label = (block.get("label") or "").lower()
    return label


def tier_for(block, elements, meta):
    city = block.get("city")
    centroid = _city_centroid(city)
    base = {
        "id": block.get("id"), "kind": block.get("kind"), "city": city,
        "label": block.get("label"), "mirror": meta.get("mirror"),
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


def validate_blocks(blocks, sleep_s=2):
    report = []
    for b in blocks:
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
