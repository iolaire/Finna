"""Offline checks for the opt-in disambiguation step ($0, no Ember: the model is a stub).
Usage: .venv/bin/python scripts/test_disambiguate.py  (exit 0 = pass)
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import ambiguity
import build_geojson
import disambiguate

failed = 0


def check(cond, msg):
    global failed
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        failed += 1


def stub(choices_for):
    """Fake Ember: records calls, answers with a tool call built from the offered items."""
    calls = []

    def call(messages, tools=None, tool_choice=None, reasoning_effort=None):
        calls.append({"messages": messages, "tools": tools, "tool_choice": tool_choice, "effort": reasoning_effort})
        items = json.loads(messages[1]["content"])["items"]
        args = json.dumps({"choices": choices_for(items)})
        msg = NS(tool_calls=[NS(function=NS(arguments=args))])
        return NS(choices=[NS(message=msg)], usage=NS(prompt_tokens=300, completion_tokens=40))
    return call, calls


def pick_country(code):
    def f(items):
        out = []
        for it in items:
            cid = next((c["id"] for c in it["candidates"] if c.get("country") == code), "none")
            out.append({"item": it["item"], "candidate": cid})
        return out
    return f


trip = {"stays": [
    {"seq": 1, "canonical_city": "Madrid", "country": "ES", "nights": 2},
    {"seq": 2, "canonical_city": "Valencia", "country": "", "nights": 3, "input_label": "Valencia"},
    {"seq": 3, "canonical_city": "Warszawa", "country": "PL", "nights": 1},
], "legs": [{"seq": 1, "from": "Madrid", "to": "Valencia", "mode": "train"}], "pois": []}

items, private = ambiguity.find(trip)
check([i["item"] for i in items] == ["stay:2"], "only the unsettled shared name is ambiguous (curated Warszawa and one-match cities are skipped)")
check(len(items[0]["candidates"]) >= 2 and "ES" in {c["country"] for c in items[0]["candidates"]}, "Valencia offers several countries including ES")
disambiguate.assert_no_coordinates(items)
check('"lat"' not in json.dumps(items) and "point" not in json.dumps(items), "nothing sent to Ember carries coordinates")
check(all("point" in v for held in private.values() for v in held.values()), "coordinates are kept locally for every candidate")

call, calls = stub(pick_country("ES"))
out = disambiguate.run(items, call)
check(len(calls) == 1, "exactly one Ember call")
check(calls[0]["effort"] == "minimal" and calls[0]["tool_choice"] == "auto" and calls[0]["tools"][0]["function"]["name"] == "choose_candidates", "tool call at minimal reasoning, tool_choice auto (the only value Ember accepts)")
picks = ambiguity.picks_from_choices(out["choices"], private)
check(picks["stay:2"]["source"].startswith("ember-pick:") and picks["stay:2"]["label"].startswith("Valencia") and "ES" in picks["stay:2"]["label"], "valid id maps back to a local candidate, source says a model chose it")
check(abs(picks["stay:2"]["point"][1] - 39.47) < 0.3, "chosen point is the Spanish Valencia (computed locally)")

# bad answers are dropped, never trusted
for label, answer in (("unknown candidate id", [{"item": "stay:2", "candidate": "c99"}]),
                      ("unknown item key", [{"item": "stay:77", "candidate": "c1"}]),
                      ("none", [{"item": "stay:2", "candidate": "none"}])):
    call2, _ = stub(lambda its, a=answer: a)
    o = disambiguate.run(items, call2)
    p = ambiguity.picks_from_choices(o["choices"], private)
    check("stay:2" not in p, "%s -> no pick, normal local pin kept" % label)
bad = NS(choices=[NS(message=NS(tool_calls=None))], usage=None)
o = disambiguate.run(items, lambda *a, **k: bad)
check(o["choices"] == {} and o["invalid"] == len(items), "response without a tool call -> no picks, no exception")

# bounded: many ambiguous items, still one call and at most MAX_ITEMS items
many = {"stays": [{"seq": i, "canonical_city": n, "country": "", "nights": 1}
                  for i, n in enumerate(["Valencia", "Santiago", "Portland", "Springfield", "Cordoba", "Victoria", "Salem", "Georgetown", "Richmond", "Columbia", "Manchester", "Franklin"], 1)],
        "legs": [], "pois": []}
mitems, _ = ambiguity.find(many)
check(0 < len(mitems) <= ambiguity.MAX_ITEMS, "items bounded to %d (got %d)" % (ambiguity.MAX_ITEMS, len(mitems)))
check(all(len(i["candidates"]) <= ambiguity.MAX_CANDIDATES for i in mitems), "candidates per item bounded to %d" % ambiguity.MAX_CANDIDATES)
call3, calls3 = stub(lambda its: [])
disambiguate.run(mitems, call3)
check(len(calls3) == 1, "many items still cost one call")
call4, calls4 = stub(lambda its: [])
disambiguate.run([], call4)
check(len(calls4) == 0, "nothing ambiguous -> zero calls")
try:
    disambiguate.assert_no_coordinates([{"item": "x", "candidates": [{"id": "c1", "lat": 1.0}]}])
    check(False, "coordinate guard rejects a leaking request")
except ValueError:
    check(True, "coordinate guard rejects a leaking request")

# map builder: picks win for the ambiguous stay and its legs; absent picks change nothing
base, _ = build_geojson.build({"itinerary": trip}, [])
withp, _ = build_geojson.build({"itinerary": trip}, [], picks)
def stay2(fc):
    return next(f for f in fc["features"] if f["properties"].get("kind") == "stay" and f["properties"].get("seq") == 2)
check(stay2(withp)["geometry"]["coordinates"] == picks["stay:2"]["point"], "picked stay is drawn at the chosen candidate")
check(str(stay2(withp)["properties"].get("source")).startswith("ember-pick:"), "provenance says a model chose among local candidates")
leg = next((f for f in withp["features"] if f["properties"]["kind"] == "leg"), None)
check(leg is not None and leg["geometry"]["coordinates"][1] == picks["stay:2"]["point"], "leg ends at the picked stay")
b2, _ = build_geojson.build({"itinerary": trip}, [], None)
check(json.dumps(base, sort_keys=True) == json.dumps(b2, sort_keys=True), "no picks -> output identical to before")
# population rule: St. Louis MO (279k) beats Saint Louis MI (7k) without a model call
stl = {"stays": [{"seq": 1, "canonical_city": "Chicago", "country": "US", "nights": 1}, {"seq": 2, "canonical_city": "Saint Louis", "country": "US", "nights": 1}], "pois": []}
check([i["item"] for i in ambiguity.find(stl)[0]] == [], "a 37x larger town is not sent to the model")
pp = ambiguity.population_picks(stl)
check("stay:2" in pp and "MO" in pp["stay:2"]["label"] and pp["stay:2"]["source"].startswith("population-dominant:"), "population rule picks St. Louis, Missouri locally")
sys.exit(1 if failed else 0)
