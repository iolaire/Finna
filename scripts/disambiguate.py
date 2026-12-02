"""Optional bounded disambiguation (Ember core side). OFF by default.

When the local resolver cannot settle a place alone (see ambiguity.py), ONE extra Ember call
batches every ambiguous item and asks the model to choose a candidate id through a tool call.
(Ember supports tool_choice "auto" only, so the call is not forced: a reply without a tool call is treated as no picks.)

Contract (differs from the single-shot compile on purpose, and is opt-in):
  - At most one extra call per compile, never a loop, never a retry on a bad answer.
  - Ember sees labels, countries, categories and ids. It never sees or returns coordinates.
  - Only an offered id, or "none", is accepted. Anything else is dropped and the place keeps
    its normal local pin and fallback badge.
  - temperature 0, minimal reasoning (a pick among five labels needs no deep reasoning).

This module imports nothing from the renderer: candidates arrive as plain data and the Ember
call is injected, so the whole step is testable offline with a stub.
"""
import json

PROMPT_VERSION = "d1"
REASONING_EFFORT = "minimal"
TOOL_NAME = "choose_candidates"

SYSTEM = (
    "You resolve ambiguous place names for a trip map. For each item you are given what the traveler "
    "wrote, the rest of the trip (trip_stops with countries, and trip_pois, the named places the traveler "
    "mentioned), and a short list of candidate places already found in a gazetteer. "
    "Call choose_candidates once with one choice per item. Pick the candidate the traveler most "
    "plausibly meant given the other stops, the named places on the trip, the country hint and any note. Use "
    "candidate \"none\" when no candidate is plausible. Never invent a candidate, never output "
    "coordinates. Your entire answer must be that single tool call, with no other text."
)

TOOL = {
    "type": "function",
    "function": {
        "name": TOOL_NAME,
        "description": "Record the chosen candidate id for every item, or \"none\".",
        "parameters": {
            "type": "object",
            "properties": {
                "choices": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "item": {"type": "string", "description": "the item key exactly as given"},
                            "candidate": {"type": "string", "description": "an offered candidate id, or none"},
                        },
                        "required": ["item", "candidate"],
                    },
                },
            },
            "required": ["choices"],
        },
    },
}


def build_messages(items):
    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": json.dumps({"items": items}, ensure_ascii=False)},
    ]


def assert_no_coordinates(items):
    """Guard the invariant: nothing sent to Ember may carry a coordinate-like field."""
    blob = json.dumps(items)
    for bad in ('"lat"', '"lon"', '"lng"', '"point"', '"coordinates"'):
        if bad in blob:
            raise ValueError("coordinate field leaked into disambiguation request: " + bad)


def parse_choices(resp, items):
    """Return ({key: candidate_id|None}, n_invalid). Strict: unknown keys and ids are discarded."""
    offered = {it["item"]: {c["id"] for c in it["candidates"]} for it in items}
    try:
        msg = resp.choices[0].message
        call = msg.tool_calls[0]
        args = json.loads(call.function.arguments)
        raw = args.get("choices", [])
    except (AttributeError, IndexError, TypeError, ValueError, KeyError):
        return {}, len(items)
    out, invalid = {}, 0
    for ch in raw if isinstance(raw, list) else []:
        key = ch.get("item") if isinstance(ch, dict) else None
        cid = ch.get("candidate") if isinstance(ch, dict) else None
        if key not in offered or key in out:
            invalid += 1
            continue
        if cid == "none":
            out[key] = None
        elif cid in offered[key]:
            out[key] = cid
        else:
            invalid += 1
    return out, invalid


def run(items, ember_call):
    """One call. `ember_call(messages, tools=..., tool_choice=..., reasoning_effort=...)` returns the response.
    Returns {"choices": {key: id|None}, "invalid": n, "response": resp}. No items -> no call."""
    if not items:
        return {"choices": {}, "invalid": 0, "response": None}
    assert_no_coordinates(items)
    resp = ember_call(
        build_messages(items),
        tools=[TOOL],
        tool_choice="auto",  # the Ember API supports only "auto" (named/required fail with HTTP 400); the prompt makes the tool the only answer
        reasoning_effort=REASONING_EFFORT,
    )
    choices, invalid = parse_choices(resp, items)
    return {"choices": choices, "invalid": invalid, "response": resp}
