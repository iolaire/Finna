"""Scale benchmark: N corpus blurbs through POST /compile (local server).

Pass 1 (cold, force=true): measures real Ember cost + schema conformance.
Pass 2 (warm, cache): measures cached throughput ($0 new spend).
Prints a ready-to-paste Markdown table.

Usage: .venv/bin/python scripts/run_batch_benchmark.py [--n 100] [--concurrency 8]
"""
import argparse
import asyncio
import json
import time
from pathlib import Path

import httpx

API = "http://localhost:8000"
ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "benchmark_corpus"

REQUIRED_KEYS = {"trip", "stays", "legs", "pois", "budget_terms", "discarded_chatter"}


def conforms(body):
    it = (body or {}).get("itinerary")
    if not isinstance(it, dict) or not REQUIRED_KEYS.issubset(it.keys()):
        return False
    stays = it.get("stays") or []
    if not stays or not isinstance(it.get("trip", {}).get("total_nights"), int):
        return False
    seqs = [s.get("seq") for s in stays]
    return seqs == sorted(seqs)


async def one(client, sem, text, force):
    async with sem:
        t0 = time.time()
        try:
            r = await client.post(API + "/compile", data={"text": text},
                                  params={"force": "true"} if force else {}, timeout=300.0)
            ms = int((time.time() - t0) * 1000)
            if r.status_code != 200:
                return {"ok": False, "ms": ms, "error": "HTTP %d" % r.status_code}
            body = r.json()
            u = body.get("usage", {})
            return {"ok": True, "ms": ms, "cache_hit": body.get("cache_hit"),
                    "cost": body.get("cost_usd", 0) or 0,
                    "in": u.get("prompt_tokens", 0), "out": u.get("completion_tokens", 0),
                    "conform": conforms(body),
                    "blocks": len(body.get("overpass", [])),
                    "invalid": sum(1 for b in body.get("overpass", []) if False)}
        except Exception as e:
            return {"ok": False, "ms": int((time.time() - t0) * 1000), "error": str(e)[:120]}


async def run_all(texts, concurrency, force):
    sem = asyncio.Semaphore(concurrency)
    async with httpx.AsyncClient() as client:
        return await asyncio.gather(*[one(client, sem, t, force) for t in texts])


def summarize(results, elapsed, label):
    ok = [r for r in results if r.get("ok")]
    return {
        "label": label, "n": len(results), "ok": len(ok),
        "elapsed": elapsed, "tps": len(ok) / elapsed if elapsed else 0,
        "cost": sum(r.get("cost", 0) for r in ok),
        "in_tok": sum(r.get("in", 0) for r in ok), "out_tok": sum(r.get("out", 0) for r in ok),
        "conform": sum(1 for r in ok if r.get("conform")),
        "median_ms": sorted([r["ms"] for r in ok])[len(ok) // 2] if ok else 0,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10,
                      help="Smoke default is 10 trips (~$0.02). Full runs need explicit --n N AND --confirm-full.")
    ap.add_argument("--confirm-full", action="store_true",
                      help="REQUIRED for --n > 25: acknowledges real Ember spend (see estimate below).")
    ap.add_argument("--concurrency", type=int, default=8)
    args = ap.parse_args()
    all_files = sorted(CORPUS.glob("*.md"))
    if args.n >= len(all_files):
        files = all_files
    else:
        step = len(all_files) / args.n
        files = [all_files[int(i * step)] for i in range(args.n)]
    print("mode: %s (%d trips, est. max ~$%.2f at $0.006/trip ceiling)" % (
        "FULL milestone" if args.n >= len(all_files) else "smoke", len(files), len(files) * 0.006))
    if args.n > 25 and not args.confirm_full:
        print("REFUSED: --n %d would spend real money. Re-run with --confirm-full to proceed." % args.n)
        print("(Full 100-trip runs are milestone-only: final numbers refresh, major prompt changes.)")
        return 1
    try:
        import json as _json
        spent = sum(_json.loads(l)["usage"]["estimated_cost_usd"]
                      for l in open(ROOT / "telemetry" / "muse_ember_traces.jsonl") if l.strip())
        print("session spend so far: $%.4f / $10 budget" % spent)
        if spent + len(files) * 0.006 > 10.0:
            print("REFUSED: this run could breach the $10 budget. Aborting.")
            return 1
    except FileNotFoundError:
        pass
    texts = [f.read_text(encoding="utf-8") for f in files]
    print("blurbs: %d (concurrency=%d)" % (len(texts), args.concurrency))
    t0 = time.time()
    cold = asyncio.run(run_all(texts, args.concurrency, True))
    cold_s = summarize(cold, time.time() - t0, "cold")
    t0 = time.time()
    warm = asyncio.run(run_all(texts, args.concurrency, False))
    warm_s = summarize(warm, time.time() - t0, "warm")
    fails = [r for r in cold if not r.get("ok")][:5]
    if fails:
        print("cold failures:", json.dumps(fails)[:600])
    n = cold_s["ok"] or 1
    print("")
    print("| Metric | Result |")
    print("|---|---|")
    print("| Itineraries (cold, uncached) | %d/%d ok |" % (cold_s["ok"], cold_s["n"]))
    print("| Wall-clock, cold | %.1fs (concurrency=%d) |" % (cold_s["elapsed"], args.concurrency))
    print("| Wall-clock, warm (cached) | %.1fs → %.1f trips/sec |" % (warm_s["elapsed"], warm_s["tps"]))
    print("| Input tokens, cold | %d |" % cold_s["in_tok"])
    print("| Output tokens, cold | %d |" % cold_s["out_tok"])
    print("| API cost, cold total | $%.4f |" % cold_s["cost"])
    print("| Cost per trip | $%.6f |" % (cold_s["cost"] / n))
    print("| Schema conformance | %d/%d (%.0f%%) |" % (cold_s["conform"], cold_s["ok"], 100.0 * cold_s["conform"] / n))
    print("| Median compile latency | %d ms |" % cold_s["median_ms"])
    out = {"cold": cold_s, "warm": warm_s}
    full = args.n >= len(all_files)
    name = "benchmark-last.json" if full else "benchmark-smoke.json"
    (ROOT / "telemetry" / name).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("saved telemetry/%s (full-run file untouched by smoke)" % name)


if __name__ == "__main__":
    raise SystemExit(main() or 0)
