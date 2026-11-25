# Finna — Implementation Plan (v1)

> MVP: Costa Rica vendor-PDF lead + Poland typo-recovery, local web map, PDF upload in v1. Stretch (test-only): Mérida, Eastern-Europe cruise, Douro cruise.
> Window: Nov 23 → Dec 2, 9PM ET (event build start Nov 23; all commits in this window = new work for this hackathon). Solo. Budget: $10 hard cap. Source of truth for rules: `docs/rules/Details – Muse Ember Hackathon – Cerebral Valley.md`.

## Locked decisions

- **Strictness policy: degrade to city-centroid fallback.** Chain: exact POI query → city-area query → `data/centroids.json` → area-center from the Overpass response itself → country centroid → omit point (stay remains in timeline). Every fallback sets `properties.fallback: true` + `fallback_reason`. Never fail closed on demo day; validator logs which tier served each feature. Never call Ember for coordinates: a token-spending, hallucination-prone lookup is the worst possible safety net, and unknown cities are rare enough to curate into `centroids.json` when logged.
- **Inferred legs: keep labeling.** Any leg/transfer not explicit in source keeps `mode: "... (inferred — ...)"` end-to-end (JSON → GeoJSON properties → map badge). No silent invention.
- **Scope: Poland + Costa Rica are v1; Mérida + 2 cruises are fixtures only** (regression tests, not demo paths).
- **Output: local web map** (MapLibre GL JS static page served by FastAPI itself; no separate Flask service — scope cut for solo week). **Input: text paste + PDF upload in v1** (Ember native PDF; extracted-text fallback if limits hit).

## Architecture (v1) — FastAPI-only (Flask cut)

Part 1 — Compile API (high-concurrency; Ember-bound, scales). Two-pass inside one endpoint call:

```
[ text | PDF bytes ] → POST /compile
  → Pass 1 (Ember, single-shot): extract + canonicalize → strict JSON
    (stays/stops/legs/pois/discarded_chatter + OSM tags; NO query syntax)
  → Pass 2 (local, deterministic, $0): assemble Overpass QL from tested
    templates populated with Ember's tags + bboxes (`scripts/assemble_overpass.py`)
  → { itinerary JSON + overpass_ql[] + usage, cost, cache_hit } → telemetry
```

Repair path (CONDITIONAL — build only if Phase 0 shows real failures): if a query fails local parse or Overpass returns 400, feed the one-line error back to Ember for a single ≤50-token fix (max 1 repair call per compile, result cached). Default: cut it. Ember stays single-shot on the happy path; deterministic assembly is what prevents hallucinated brackets/coords.

Part 2 — Static UI served by Part 1 (single-user; Overpass-bound, sequential per window):

```
[ paste box | PDF upload ] → one POST /compile at a time → [ local validator ]
  → Overpass probe + centroid fallback → GeoJSON → MapLibre map + cost panel
```

Why this shape: Ember calls are independent and tiny (fan out freely); Overpass probes are rate-limited (~2 in flight) and slow. The `/compile` endpoint never touches Overpass; the browser flow calls `/compile` then probes Overpass sequentially. Browser never touches the API key or Ember directly. One service to build, deploy, and demo — Flask cut.

New code (all in `Finna/`):

Part 1 — `api/` (FastAPI + uvicorn; stateless; localhost in v1, horizontally scalable later):

- `api/main.py` — `POST /compile` (text or PDF upload; PDF routing via `scripts/pdf_input.py`) → Ember via `scripts/openai-with-trace.py` → strict JSON + usage/cost. Async handlers, Ember client semaphore, shared cache interface (`scripts/compile_cache.py` on disk in v1, Redis-ready key scheme). `--force` bypass header/query for reprocessing.
- `scripts/sanitize_input.py` — PRIVACY PRE-PASS (local-only, $0, DONE): redaction default-ON (confirmation locators, e-tickets, emails, phones → placeholders + count report); opt-in Private mode shifts absolute dates by random ±7..60 days (relatives like "3 nights" untouched), offset stored per-compile and reversed on ISO date fields in Ember's JSON output. Sanitized fixtures (e.g. Mérida's XXXXXX codes) double as proof redaction doesn't break extraction.
- `scripts/compile_itinerary.py` — thin CLI client of Part 1 for tests: `--text/--pdf [--force]` → saves JSON to `telemetry/`.
- `scripts/assemble_overpass.py` — deterministic QL builder: tested area/POI templates + Ember's tags/bboxes → `overpass_ql[]`. Ember never writes syntax.
- `scripts/run_batch_benchmark.py` — HEADLINE Scale deliverable: N trip snippets (realistic messy corpus: forum-style reports + synthetic typo variants) → timed compiles with cache on → trips/sec, cost/trip, failure rate → README Scale table.

Part 2 — Static UI served by FastAPI (localhost only, one in-flight compile per window):

- `api/main.py` also serves `/` — static `web/index.html` + `web/app.js`; paste box + PDF upload POST to `/compile` sequentially (button disabled while pending). Validator + Overpass probing run STRICTLY server-side (`POST /probe` or inside the compile pipeline — never from the browser: public Overpass enforces CORS + ~2 concurrent slots/IP, requires `User-Agent`, needs backoff); seeded `demo/*.geojson` one-click demos.
- `scripts/validate_overpass.py` — QL check + Overpass probe per block; centroid fallback; tier report.
- `scripts/build_geojson.py` (or part of validator) — JSON + tier report → validated `out/<trip>.geojson`.
- `web/index.html` + `web/app.js` — paste box + PDF upload, MapLibre layers, fallback/inferred badges, cost line from telemetry.
- `out/` (generated, git-ignored scratch) + `demo/` (committed snapshots served as seeded one-click demos + video source).

## Phase 0 — Spike (0.5 day, first)

Goal: kill unknowns before building.

- [ ] Ember contract: confirm model id, structured-output/tool schema, PDF input limits, `cached_tokens` field shape. Record in `docs/ember-notes.md`.
- [ ] Overpass reality: run all Poland (5) + Costa Rica (4) blocks from `examples/poland-trip.md` + `examples/costa-rica-quote.md`; log HTTP + result counts. Flag missing OSM names (Casa Xtakay? Best Western Jacó? krasnale?).
- [ ] PDF cost (extraction-first): local text extraction via `pypdf`/`pymupdf` FIRST, then Ember on condensed text (~800–1,500 tokens) vs. native PDF bytes (~1,500–3,000+ vision/document tokens/page → ~20k for the 8-page quote). Measure token/$ delta; default = extracted text, native PDF retained as an option. Document the trade-off in README.
- [ ] Map spike: bare MapLibre page rendering existing Poland GeoJSON from fixture. Confirms stack.
- **Done when:** spike notes written; fallback tier list per fixture known; PDF path chosen; no new unknowns for Phase 1.

## Phase 1 — Part 1: Compile API (2 days)

- [ ] Extraction prompt + JSON schema: Ember outputs ONLY tags/coords/metadata (stays/stops/legs/pois/discarded_chatter, inferred-label pattern, `budget_terms` isolated from map data for vendor PDFs — invoice line items must never reach coordinates). `scripts/assemble_overpass.py` owns all QL syntax.
- [ ] `api/main.py` (FastAPI): `POST /compile` accepting text or PDF upload; content-hash cache first (`scripts/compile_cache.py`, `.finna-cache/`) — hit = $0, no API call, no spend-trace append; `?force=true` reprocesses. Miss = single Ember call, traced via `openai-with-trace.py`; returns JSON + usage/cost.
- [ ] `scripts/compile_itinerary.py`: thin CLI client of the API for tests (`--text/--pdf [--force]` → save JSON to `telemetry/`).
- [ ] Deps: add `fastapi` + `uvicorn` via `uv pip install` (add to README setup).
- [ ] Fixture tests: Poland nights=12 + canonicalization map (Ponzan→Poznań etc.); Costa Rica nights=7, 2 included vs. 12 optionals, $3,396 terms kept out of tags.
- **Done when:** both MVP fixtures compile via the API to valid JSON matching `examples/*.md` expected blocks; cost per call visible in trace (target: fractions of a cent).

## Phase 2 — Validation + Scale benchmark (1.5 days — BEFORE any UI polish)

- [ ] QL checks: parse + server-side probe each assembled block (`POST /probe`: sequential, `User-Agent` set, backoff); record tier per feature (`exact | area | centroid`).
- [ ] Self-healing — CUT unless Phase 0 shows real parse/400 failures. If needed: max 1 repair call per compile (cached), ≤50-token tag fix, re-assemble deterministically. Never loops.
- [ ] Fallback: `data/centroids.json` (31 cities, done) — exact → area → centroid; sets `fallback:true` + reason; never drops a feature silently.
- [ ] GeoJSON build + validate (FeatureCollection, no chatter in properties, inferred/fallback flags preserved).
- [ ] Update fixture checklists from "block render" to fallback wording (Poland + Costa Rica first).
- [ ] Scale benchmark (headline deliverable): build `data/benchmark_corpus/` (50–100 realistic blurbs: forum-style trip reports + synthetic typo variants) → `scripts/run_batch_benchmark.py` (async, concurrency=8) prints a ready-to-paste Markdown table → README Scale table + project description.
  Expected shape:
  | Metric | Result |
  |---|---|
  | Total Itineraries Evaluated | 100 trips |
  | Wall-clock Runtime | ~18s (async, concurrency=8) |
  | Total Tokens Consumed | ~28k tokens |
  | Total API Cost | ~$0.006 USD |
  | Cost per Processed Trip | ~$0.00006 USD |
  | Schema Conformance | 100% |
  | Fallback Degradation Rate | ~4% (handled gracefully via centroids) |
- **Done when:** `demo/costa-rica.geojson` + `demo/poland.geojson` build with zero validator crashes; every feature carries provenance; empty-Overpass case demonstrably falls back; benchmark table (trips/sec, $/trip, failure %) pasted into README — Scale story locked BEFORE UI work starts.

## Phase 3 — Static UI on FastAPI (1 day; Flask cut)

- [ ] Static `web/`: `index.html` + `app.js` served by FastAPI; paste box + PDF upload POST to `/compile` **one at a time per window** (button disabled while pending); then validate → render.
- [ ] Layers: stays (numbered), POIs, legs (flight vs. ground/river styles); click shows provenance (fallback/inferred badges, confirmations, prices).
- [ ] Budget tracker widget: per-compile input/output/cached tokens, latency ms, tier, $ + running balance vs. $10 ceiling (reads telemetry).
- [ ] Polish for video: seeded Poland + Costa Rica one-click demos.
- **Done when:** cold-load → paste Poland → map in <60s; upload Costa Rica PDF → map + cost line; screenshots captured.

## Phase 4 — Video + submission (1 day, buffer included)

- [ ] 3-min beats (video recorded from CACHED `demo/*.geojson`; exactly ONE live compile = Poland typo moment): 0:00–0:30 problem (freeform itineraries trapped in text; Overpass too brittle for humans) → 0:30–1:15 LEAD: Costa Rica vendor PDF (cached; native PDF in, $3,396 pricing + 12 optionals kept out of map data, 2 included stops locked) → 1:15–1:45 live Poland typo compile ("Ponzan"/"Warclaw" → rail corridor + dwarf POIs + cost $0.000x) → 1:45–2:15 resilience (missing POI → centroid fallback badge + tier report; self-heal ONLY if built) → 2:15–3:00 batch benchmark table (trips/sec, $/trip, failure %) + usage dashboard + under-$10 story.
- [ ] Record, export. Attribution in the FIRST 20 seconds (verbatim): "Finna is a completely new open-source project built solo from scratch during this hackathon. While the inspiration came from messy personal travel notes and previous experiments with spatial mapping, 100% of the repository, prompts, and pipeline were written and committed during the build window."
- [ ] Repo polish: `LICENSE` (MIT, done), `.env.example` (done), README benchmark table + demo GIF/screenshots, `git commit`.
- [ ] Proof pack: Usage-page screenshot (Nov 23–Dec 2, Ember filter) + `telemetry/muse_ember_traces.jsonl` + Muse Code `/export` if used. Submit.
- **Done when:** submitted before Dec 2, 9PM ET with public repo + video + description + trace.

## Risks

| Risk | Mitigation |
|---|---|
| OSM missing hotel/POI names | Fallback policy already decided; centroid tier covers demo |
| PDF too big/costly | Text-extraction fallback; cost measured in Phase 0 |
| Overpass rate limits on video day | Pre-cache `demo/*.geojson`; video from cache, ONE live compile only |
| Scope creep (3 stretch fixtures) | Test-only; no demo paths; no new UI for them |
| $10 overrun | Telemetry per call + spend-limit alert; video uses cached outputs |

## Why Ember, not just geocoding (judge answer + demo proof)

Geocoding answers "where is X?". Finna answers "what is the trip?" — extracting stays/legs/POIs, canonicalizing typos (Ponzan→Poznań), discarding chatter, isolating commercial terms ($3,396, optionals) from map data, and emitting tags+bboxes that deterministic templates turn into QUERIES, not pins. Demo proof: a generated query that answers something useful, e.g. "drinking water within 500m of this route" — geocoding alone cannot produce that.

## Vegrún note (originality)

Vegrún contributed technique learnings only (schema-enforced extraction + deterministic validation loops) — no reused code in Finna. All Finna code is new work committed in the Nov 23 → Dec 2 window; early commits + clear history are the proof.

## Next actions (Scale story locked before UI)

1. Phase 0 spike FIRST (Ember contract + PDF token-cost comparison + centroid sanity check) — no other code before this.
2. Phase 1 core (`api/main.py` `/compile` + `assemble_overpass.py` + CLI client): Costa Rica PDF path first (demo lead), then Poland fixtures.
3. Phase 2 scale: validator + `POST /probe` + batch benchmark → README metrics table (locks the Scale prize story before touching frontend UI).
4. Phase 3 UI (FastAPI static mount + MapLibre + budget widget) → Phase 4 ship (cached demo geojson + ONE live typo compile).
