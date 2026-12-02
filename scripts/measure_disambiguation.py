"""Measure the opt-in disambiguation step against two $0 baselines (live Ember, a few cents at most).

Each case is a small trip with ONE stay whose name is shared by several towns, and a known
right answer (a point; a pick counts as correct when the chosen town is within TOL_KM of it).
Compared per case:
  first    today's behaviour: the first matching town in the offline DB
  nearest  no model: the candidate closest to the trip's other stops
  ember    the bounded step in scripts/disambiguate.py (one call per case)
Writes telemetry/disambiguation-last.json. Refuses to run if the trace says < $0.50 remains.

Usage: .venv/bin/python scripts/measure_disambiguation.py [--dry]   (--dry lists candidates, no Ember call)
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import ambiguity
import disambiguate
import geo_lookup

TOL_KM = 60
# (name, stops [(city, country)], ambiguous city, country given?, truth [lon, lat])
CASES = [
    ("Portland, Maine", [("Boston", "US"), ("Portland", "US"), ("Bar Harbor", "US")], 1, True, [-70.26, 43.66]),
    ("Portland, Oregon", [("Seattle", "US"), ("Portland", "US"), ("Astoria", "US")], 1, True, [-122.68, 45.52]),
    ("Salem, Massachusetts", [("Boston", "US"), ("Salem", "US"), ("Gloucester", "US")], 1, True, [-70.90, 42.52]),
    ("Birmingham, Alabama", [("Atlanta", "US"), ("Birmingham", "US"), ("Nashville", "US")], 1, True, [-86.80, 33.52]),
    ("Alexandria, Virginia", [("Arlington", "US"), ("Alexandria", "US"), ("Fredericksburg", "US")], 1, True, [-77.05, 38.80]),
    ("Springfield, Massachusetts", [("Boston", "US"), ("Springfield", "US"), ("Hartford", "US")], 1, True, [-72.59, 42.10]),
    ("Richmond, Virginia", [("Charlottesville", "US"), ("Richmond", "US"), ("Williamsburg", "US")], 1, True, [-77.46, 37.54]),
    ("Columbia, South Carolina", [("Charleston", "US"), ("Columbia", "US"), ("Charlotte", "US")], 1, True, [-81.03, 34.00]),
    ("Greenville, South Carolina", [("Charleston", "US"), ("Greenville", "US"), ("Asheville", "US")], 1, True, [-82.39, 34.85]),
    ("Santa Cruz, California", [("Monterey", "US"), ("Santa Cruz", "US"), ("San Francisco", "US")], 1, True, [-122.03, 36.97]),
    ("Victoria, British Columbia", [("Vancouver", "CA"), ("Victoria", "CA"), ("Tofino", "CA")], 1, True, [-123.37, 48.43]),
    ("San Jose, Costa Rica", [("Liberia", "CR"), ("San Jose", "CR"), ("Limon", "CR")], 1, True, [-84.08, 9.93]),
    ("Cordoba, Spain", [("Sevilla", "ES"), ("Cordoba", "ES"), ("Granada", "ES")], 1, True, [-4.78, 37.89]),
    ("Cordoba, Argentina", [("Buenos Aires", "AR"), ("Cordoba", "AR"), ("Mendoza", "AR")], 1, True, [-64.18, -31.42]),
    ("Valencia, Spain (no country)", [("Madrid", "ES"), ("Valencia", ""), ("Sevilla", "ES")], 1, False, [-0.38, 39.47]),
    ("Valencia, Venezuela (no country)", [("Caracas", "VE"), ("Valencia", ""), ("Maracaibo", "VE")], 1, False, [-68.00, 10.16]),
    ("Santiago, Chile (no country)", [("Valparaiso", "CL"), ("Santiago", ""), ("Puerto Montt", "CL")], 1, False, [-70.65, -33.45]),
    ("Santa Cruz, Bolivia (no country)", [("La Paz", "BO"), ("Santa Cruz", ""), ("Sucre", "BO")], 1, False, [-63.18, -17.78]),
    # the only clue is a named place: no other stops to measure distance from
    ("Springfield, Illinois (POI is the clue)", [("Springfield", "US")], 0, True, [-89.65, 39.80], [("Lincoln Presidential Library", "Springfield")]),
    ("Portland, Maine (POI is the clue)", [("Portland", "US")], 0, True, [-70.26, 43.66], [("Portland Head Light", "Portland")]),
    ("Columbia, Missouri (POI is the clue)", [("Columbia", "US")], 0, True, [-92.33, 38.95], [("Mizzou campus", "Columbia")]),
]


def load_tracer():
    spec = importlib.util.spec_from_file_location("tracer_mod", str(ROOT / "scripts" / "openai-with-trace.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def spent():
    total = 0.0
    p = ROOT / "telemetry" / "muse_ember_traces.jsonl"
    if p.exists():
        for ln in p.read_text(encoding="utf-8").splitlines():
            try:
                total += float(json.loads(ln)["usage"]["estimated_cost_usd"])
            except (KeyError, ValueError, TypeError):
                pass
    return total


def itinerary(stops, amb_idx):
    stays = []
    for i, (city, cc) in enumerate(stops):
        stays.append({"seq": i + 1, "canonical_city": city, "country": cc, "nights": 2, "input_label": city})
    return {"stays": stays, "legs": [], "pois": []}


def main():
    dry = "--dry" in sys.argv
    tracer = None if dry else load_tracer()
    if not dry and 10.0 - spent() < 0.50:
        sys.exit("refusing: under $0.50 of budget left")
    rows, tot_cost, tot_in, tot_out, calls = [], 0.0, 0, 0, 0
    for case in CASES:
        name, stops, amb_idx, _given, truth = case[:5]
        it = itinerary(stops, amb_idx)
        it["pois"] = [{"name": n, "city": c} for n, c in (case[5] if len(case) > 5 else [])]
        items, private = ambiguity.find(it)
        row = {"case": name, "ambiguous": bool(items)}
        if not items:
            row["note"] = "not ambiguous locally (single candidate or settled)"
            rows.append(row)
            continue
        tgt = next((i for i in items if i["item"] == "stay:%d" % (amb_idx + 1)), None)
        if tgt is None:
            row["ambiguous"] = False
            row["note"] = "target stay not ambiguous (settled locally)"
            rows.append(row)
            continue
        items = [tgt]
        held = private[tgt["item"]]
        km = {cid: geo_lookup.haversine_km(c["point"], truth) for cid, c in held.items()}
        row["candidates"] = len(held)
        row["truth_offered"] = min(km.values()) <= TOL_KM
        city = stops[amb_idx][0]
        cc_given = stops[amb_idx][1] or None
        today, _src = geo_lookup.resolve(city, cc_given)  # what the app does today without the step
        row["first_ok"] = bool(today) and geo_lookup.haversine_km(today, truth) <= TOL_KM
        near = min(items[0]["candidates"], key=lambda c: c.get("km_to_nearest_other_stop", 1e9))["id"]
        row["nearest_ok"] = km[near] <= TOL_KM
        if not dry:
            out = disambiguate.run(items, tracer.call_muse_ember_with_trace)
            calls += 1
            usage = getattr(out["response"], "usage", None)
            pt, ct = int(getattr(usage, "prompt_tokens", 0) or 0), int(getattr(usage, "completion_tokens", 0) or 0)
            _t, _r, cost = tracer.calculate_cost(pt, ct, 0, pt)
            tot_cost, tot_in, tot_out = tot_cost + cost, tot_in + pt, tot_out + ct
            cid = out["choices"].get(items[0]["item"])
            row["ember_pick"] = cid
            row["ember_ok"] = bool(cid) and km[cid] <= TOL_KM
            row["invalid"] = out["invalid"]
        rows.append(row)
        print(row)
    amb = [r for r in rows if r["ambiguous"]]
    offered = [r for r in amb if r["truth_offered"]]
    summary = {
        "cases": len(rows), "ambiguous": len(amb), "truth_offered": len(offered),
        "first_correct": sum(r["first_ok"] for r in amb),
        "nearest_correct": sum(r["nearest_ok"] for r in amb),
    }
    if not dry:
        summary.update({"ember_correct": sum(bool(r.get("ember_ok")) for r in amb),
                        "ember_none": sum(r.get("ember_pick") is None for r in amb),
                        "calls": calls, "in_tokens": tot_in, "out_tokens": tot_out, "cost_usd": round(tot_cost, 6),
                        "cost_per_call_usd": round(tot_cost / calls, 6) if calls else 0})
    print(json.dumps(summary, indent=1))
    if not dry:
        (ROOT / "telemetry" / "disambiguation-last.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
