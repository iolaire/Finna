# Finna — Muse Ember core (the hackathon substance)

Everything a judge should evaluate lives here. The mapping half (Overpass,
GeoJSON, the web map) is a deterministic renderer: it cannot invent, and it
can be swapped for pins on any basemap without changing a byte of this core.

## The boundary

| Ember core (`scripts/`, `prompts/`) | Mapping renderer (consumes core JSON) |
|---|---|
| `sanitize_input.py` — PII redaction + Private-mode dates (local, $0) | `assemble_overpass.py` — tags→QL templates (Ember never writes syntax) |
| `openai-with-trace.py` — single Ember call + tiered pricing + telemetry | `validate_overpass.py` — server-side probes + fallback tiers |
| `compile_cache.py` — content-hash cache (hit = $0, no trace appended) | `build_geojson.py` — JSON + tiers → validated FeatureCollection |
| Extraction prompt + strict JSON schema (in `api/main.py`, versioned `PROMPT_VERSION`) | `geo_lookup.py` + `data/` — offline resolution (curated → airports → cities → place-node) |
| Optional Presidio PERSON pass (local, graceful when uninstalled) | `web/` map + Overpass itself |
| `disambiguate.py` — opt-in tool-call step: picks a candidate id (never coordinates) | `ambiguity.py` — finds ambiguous places, keeps every candidate's coordinates locally |

Dependency direction is one-way: the renderer consumes core JSON; **no core
module may import a renderer module** (enforced by `scripts/test_boundary.py`).
`api/main.py` is the orchestrator and may use both sides.

## The contract

**Input:** raw pasted text or PDF bytes (PDFs routed native vs extracted-text).
**Pre-pass (local, $0, no Ember):** redaction always on; Private-mode date shift + Presidio opt-in.
**One Ember call** (temp 0, `response_format: json_object`): extract + canonicalize into the strict schema.
**Output:** trip/stays/legs/pois/budget_terms/discarded_chatter JSON. Nothing else is trusted downstream.

## Invariants (non-negotiable)

1. **Single-shot.** One Ember call per compile on the happy path. No loops, no repair calls (cut by default; Phase 0 showed zero parse failures). The one exception is the opt-in disambiguation step below: off by default, at most one extra call, never a loop.
2. **Temperature 0.** Reproducibility beats creativity for extraction; variance measured run-to-run before locking this in.
3. **Ember never emits coordinates, Overpass syntax, or distances.** Tags and city names only. All geometry is resolved locally (offline DBs → OSM).
4. **Recall over precision, canonicalize locally.** Ablation 2026-11-25: tightening the prompt killed POI recall 3→1. Keep the high-recall prompt; fix spelling/scoping in deterministic code (exonym map, name-fallbacks, unions).
5. **POI specificity.** Only named places become pins; generics fold into stay notes. (Prevents the map from asserting things the traveler never said.)
6. **PII never reaches Ember unredacted, binaries never land in telemetry.** Redaction report + trace descriptors on every response.
7. **Cache = $0 and silent.** Hits return full payloads with `cache_hit: true` and append nothing to the spend trace (the trace stays honest proof-of-spend).

## Optional step: bounded disambiguation (off by default)
`POST /disambiguate` (body `{"itinerary": ...}`) runs after `/compile` and before `/geojson`. When the local resolver cannot settle a place alone, one extra call asks Ember to choose among candidates the local gazetteer already found.
- **When it fires:** a stay whose name matches several towns (no curated entry, and no candidate more than 20x larger by population), or a named POI with no confident match but near-miss venues nearby. At most 8 items, 5 candidates each, batched into **one** call. Nothing ambiguous means zero calls.
- **What Ember sees:** item ids, the traveler's wording and note, the other stops on the trip with their countries, the named POIs the traveler mentioned, and per candidate a label, country, region, population, category and distance to the nearest other stop. **No coordinates.** `assert_no_coordinates` rejects a request that carries one.
- **What Ember returns:** a tool call `choose_candidates` with one candidate id or `none` per item. Ids not offered are dropped. A reply with no tool call means no picks (Ember supports `tool_choice: "auto"` only, so the call cannot be forced).
- **What the renderer does:** maps the id back to a point locally. A picked pin carries `source: ember-pick:<gazetteer>` (and flows into GPX descriptions), never an `exact` badge. Anything dropped keeps its normal local pin and fallback badge.
- **Cost control:** `reasoning_effort: minimal`, temperature 0, result cached by candidate set (repeat = $0).

## Measured cost model (Nov 25, live)

- Smoke/typing-test call: ~$0.00002. Text compile: $0.002–0.005. Native vendor-PDF compile: ~$0.0046.
- Extracted-text routing cuts input tokens ~89% vs native (2,628 vs 23,699 measured on the Costa Rica quote).
- 100-trip benchmark: $0.1925 total, $0.0019/trip, 100% schema conformance (`telemetry/benchmark-last.json`).
- Session total at time of writing: $0.59 across 287 traced calls ($10 budget).

## Versioning

`PROMPT_VERSION` (currently `v1`) is part of every cache key: any prompt or schema change invalidates old entries automatically. Bump it with a devlog entry describing what changed and the ablation result.

## What judges should probe

- Paste a typo-ridden narrative: watch canonicalization + inferred-leg labels + chatter isolation in the JSON panel.
- Upload the vendor PDF: watch commercial terms land in `budget_terms`, never in map data (PII gate trips visibly when contact info is present).
- Toggle Private mode: dates shift pre-call and unshift in the output.
- Compare `telemetry/muse_ember_traces.jsonl` against the spend widget: they must agree to the cent.
