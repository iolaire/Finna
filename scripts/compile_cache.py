"""Content-hash cache for Ember compiles: never pay twice for the same input.

Policy: hash(normalized input + prompt version + model) → cached Ember JSON.
Cache hit = zero tokens, zero dollars, no trace appended to the spend log
(`telemetry/muse_ember_traces.jsonl` stays as honest proof of real API spend).
`--force` / `force=True` bypasses the cache for a fresh call.

Usage (Phase 1 compile step):
    from compile_cache import get_cached, put_cached, cache_key_for
    key = cache_key_for(input_bytes, prompt_version=PROMPT_VERSION, model="muse-ember-1.0")
    hit = get_cached(key)
    if hit is not None and not force:
        return hit  # $0.00, no API call
    response_json = call_ember(...)  # real call, traced
    put_cached(key, response_json)

CLI:
    .venv/bin/python scripts/compile_cache.py --stats
    .venv/bin/python scripts/compile_cache.py --clear
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT_DIR / ".finna-cache" / "compiles"

# Bump when the extraction prompt/schema changes → old entries stop matching.
PROMPT_VERSION = "v1"
MODEL = "muse-ember-1.0"


def normalize_input(data):
    """Normalize bytes/str so trivial whitespace differences don't bust the cache."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    text = data.decode("utf-8", errors="ignore")
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").strip().split("\n")]
    return "\n".join(lines).encode("utf-8")


def cache_key_for(data, prompt_version=PROMPT_VERSION, model=MODEL):
    digest = hashlib.sha256()
    digest.update(f"{model}:{prompt_version}:".encode("utf-8"))
    digest.update(normalize_input(data))
    return digest.hexdigest()[:32]


def _path_for(key):
    return CACHE_DIR / f"{key}.json"


def get_cached(key):
    """Return cached payload dict or None. No API calls."""
    p = _path_for(key)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def put_cached(key, payload):
    """Store payload dict under key. Returns cache path."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    record = {
        "key": key,
        "prompt_version": PROMPT_VERSION,
        "model": MODEL,
        "cached_at": time.time(),
        "payload": payload,
    }
    p = _path_for(key)
    p.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return p


def cache_stats():
    files = list(CACHE_DIR.glob("*.json")) if CACHE_DIR.exists() else []
    total_bytes = sum(f.stat().st_size for f in files)
    return {"entries": len(files), "bytes": total_bytes, "dir": str(CACHE_DIR)}


def clear_cache():
    n = 0
    if CACHE_DIR.exists():
        for f in CACHE_DIR.glob("*.json"):
            f.unlink()
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser(description="Inspect the compile cache")
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--clear", action="store_true")
    args = ap.parse_args()
    if args.clear:
        print(f"cleared {clear_cache()} entr(ies)")
        return 0
    s = cache_stats()
    print(f"entries: {s['entries']} | bytes: {s['bytes']} | dir: {s['dir']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
