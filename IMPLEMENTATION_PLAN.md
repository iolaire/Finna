# Finna — Implementation Plan (v1)

> MVP: Costa Rica vendor-PDF lead + Poland typo-recovery, local web map, PDF upload in v1. Stretch (test-only): Mérida, Eastern-Europe cruise, Douro cruise.
> Window: Nov 23 → Dec 2, 9PM ET (event build start Nov 23; all commits in this window = new work for this hackathon). Solo. Budget: $10 hard cap. Source of truth for rules: `docs/rules/Details – Muse Ember Hackathon – Cerebral Valley.md`.

## Locked decisions

- **Strictness policy: degrade to city-centroid fallback.** Chain: local Overture venue match (on-demand trip box, instant when cached) → exact POI query → city-area query → offline resolution (`centroids.json` curated → 8.8k IATA airports → 70k-town city DB, country-filtered; see `data/README.md`) → OSM place-node center (automatic last resort, no Ember) → omit point with a UI-visible reason (never silent). Builder reports `omitted`; UI shows fallback badges + omission notes. Every fallback sets `properties.fallback: true` + `fallback_reason`. Never fail closed on demo day; validator logs which tier served each feature. Never call Ember for coordinates: a token-spending, hallucination-prone lookup is the worst possible safety net, and unknown cities are rare enough to curate into `centroids.json` when logged.
- **Inferred legs: keep labeling.** Any leg/transfer not explicit in source keeps `mode: "... (inferred — ...)"` end-to-end (JSON → GeoJSON properties → map badge). No silent invention.
- **Scope: Poland + Costa Rica are v1; Mérida + 2 cruises are fixtures only** (regression tests, not demo paths).
- **POI specificity: map ONLY what the source mentions.** Only specifically named places become pins; generic mentions (murals, dwarves) fold into the stay `note`, never pins. A named venue maps to itself only — never its contents (no stores inside a mall). Prompt rule + assembler exact-name fallback for tagless POIs; fixture updated (1 POI, stay notes carry generics).
- **PII-gated native routing.** Before any native PDF send, the text layer is scanned: any redaction hits (codes, emails, phones) force the redacted extracted-text route (`decision.pii_gate` records the trip). Privacy survives the demo-lead path.
- **Image-heavy guard.** >1MB embedded images or >50% of file bytes forces extracted text (vision tokens would dwarf the text estimate); scanned/no-text PDFs still fall to `native_pdf_forced`. Image stats ride on every routing decision.
- **Prompt policy: temp 0, recall over precision.** Ablation showed tightened prompts kill POI recall (3→1); keep the high-recall prompt and canonicalize locally (assembler exonym map). Traces store file *descriptors* (filename/mime/bytes), never binary blobs.
- **Output: local web map** (MapLibre GL JS static page served by FastAPI itself; no separate Flask service — scope cut for solo week). **Input: text paste + PDF upload in v1** (Ember native PDF; extracted-text fallback if limits hit).

## Architecture (v1) — FastAPI-only (Flask cut)

Part 1 — Compile API (high-concurrency; Ember-bound, scales). Two-pass inside one endpoint call. (Boundary: the Ember core — sanitize → extract → trace → cache — is the hackathon substance and is documented in `docs/ember-core.md`; the mapping renderer consumes core JSON one-way, enforced by `scripts/test_boundary.py`. `api/main.py` orchestrates both.)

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

Why this shape: Ember calls are independent and tiny (fan out freely); Overpass probes run strictly one at a time, process-wide (`PROBE_SEM`), and are slow. Local resolution comes first: `data/centroids.json` (curated) → `data/airports.json` (8.8k IATA, OurAirports public domain) → `data/cities.json` (70k towns, GeoNames CC-BY) → on-demand Overture Places boxes (CDL, git-ignored cache) → live OSM place-node — all offline except the last two, none of it Ember. See `data/README.md` and `scripts/geo_lookup.py`. The `/compile` endpoint never touches Overpass; the browser flow calls `/compile` then probes Overpass sequentially. Browser never touches the API key or Ember directly. One service to build, deploy, and demo — Flask cut.

New code (all in `Finna/`):

Part 1 — `api/` (FastAPI + uvicorn; stateless; localhost in v1, horizontally scalable later):

- `api/main.py` — `POST /compile` (text or PDF upload; PDF routing via `scripts/pdf_input.py`) → Ember via `scripts/openai-with-trace.py` → strict JSON + usage/cost. Async handlers, Ember client semaphore, shared cache interface (`scripts/compile_cache.py` on disk in v1, Redis-ready key scheme). `--force` bypass header/query for reprocessing.
- `scripts/sanitize_input.py` — PRIVACY PRE-PASS (local-only, $0, DONE): redaction default-ON (confirmation locators, e-tickets, emails, phones → placeholders + count report); opt-in Private mode shifts absolute dates by random ±7..60 days (relatives like "3 nights" untouched), offset stored per-compile and reversed on ISO date fields in Ember's JSON output. Sanitized fixtures (e.g. Mérida's XXXXXX codes) double as proof redaction doesn't break extraction.
- `scripts/compile_itinerary.py` — thin CLI client of Part 1 for tests: `--text/--pdf [--force]` → saves JSON to `telemetry/`.
- `scripts/assemble_overpass.py` — deterministic QL builder: tested area/POI templates + Ember's tags/bboxes → `overpass_ql[]`. Ember never writes syntax.
- `scripts/run_batch_benchmark.py` — HEADLINE Scale deliverable: N trip snippets (10 hand-written rich seeds × seeded variants in `data/benchmark_corpus/`) → timed compiles with cache on → trips/sec, cost/trip, failure rate → README Scale table. Smoke default `--n 10` (~$0.02); full runs require `--n 100 --confirm-full` and abort past the $10 budget.

Part 2 — Static UI served by FastAPI (localhost only, one in-flight compile per window):

- `api/main.py` also serves `/` — static `web/index.html` + `web/app.js`; paste box + PDF upload POST to `/compile` sequentially (button disabled while pending). Validator + Overpass probing run STRICTLY server-side (`POST /probe` or inside the compile pipeline — never from the browser: public Overpass enforces CORS + ~2 concurrent slots/IP, requires `User-Agent`, needs backoff); seeded `demo/*.geojson` one-click demos.
- `scripts/validate_overpass.py` — QL check + Overpass probe per block; centroid fallback; tier report.
- `scripts/build_geojson.py` (or part of validator) — JSON + tier report → validated `out/<trip>.geojson`.
- `web/index.html` + `web/app.js` — paste box + PDF upload, MapLibre layers, fallback/inferred badges, cost line from telemetry.
- `out/` (generated, git-ignored scratch) + `demo/` (committed snapshots served as seeded one-click demos + video source).

## Phase 0 — Spike (0.5 day, first)

Goal: kill unknowns before building.

- [x] Ember contract: model `muse-ember-1.0` live; `cached_tokens` in `prompt_tokens_details`; temp 0 + `response_format: json_object` supported. Recorded in `docs/ember-notes.md`. (Smoke $0.00002.)
- [x] Overpass reality: all 5 Poland blocks parse; Łódź murals 60 els, Poznań 192, Wrocław 64, Kraków 359; .de 502s routine midday, kumi throttled after 2 hits → multi-mirror + backoff + centroid fallback locked. Open: Manufaktura standalone + Warszawa counts (off-peak re-probe). Murals mechanics validated but specificity rule means generics never map.
- [x] PDF cost MEASURED (n=1): Costa Rica 90KB/8pp = 23,699 native input tokens vs 2,628 extracted (~9x). Estimator corrected 1.25x → 9.0x. Router: native when estimate fits 150k (demo lead); batch forces extracted text (~89% fewer input tokens). README carries measured numbers.
- [ ] Map spike: bare MapLibre page rendering existing Poland GeoJSON from fixture. Confirms stack.
- **Done when:** spike notes written ✓; fallback tier list per fixture known ✓; PDF path chosen ✓; MapLibre smoke still open (moves to Phase 3).

## Phase 1 — Part 1: Compile API (2 days)

- [x] Extraction prompt + JSON schema (BUILT, `api/main.py`): tags/metadata only + `budget_terms` isolation + inferred-label continuation + POI specificity rule + stay `note` field; temp 0, json_object. `scripts/assemble_overpass.py` owns all QL syntax (regex union arms, exonym backstop, injection guards, `validate_ql`).
- [x] `api/main.py` (FastAPI, localhost:8000): `POST /compile` text + PDF upload; sanitize flags (`date_offset`, `presidio`); PII gate + image-heavy guard in PDF routing; content-hash cache (`?force` reprocesses, hits return full payloads at $0); single traced Ember call; usage/cost per response.
- [x] `scripts/compile_itinerary.py`: thin httpx CLI (`--text/--file/--pdf [--force] [--date-offset] [--presidio] [--out]`).
- [x] Deps in venv: `fastapi` 0.165.0 + `uvicorn` 0.54.0 + `python-multipart` (+ `pypdf`, `pillow`, Presidio stack). README setup line pending at next push.
- [x] Fixture tests: Poland 12n/5 stays/4 typos/3 POIs/6 blocks (generic→notes, mall-by-name); Costa Rica 7n/4 stays/6 POIs/14 budget terms via PII-gated extracted text ($3,396 + optionals isolated). $0.002–0.006/compile.
- **Done when:** both MVP fixtures compile via the API to valid JSON matching `examples/*.md` expected blocks ✓; cost per call visible in trace ✓. Known gaps: flight-home leg flaky run-to-run; reasoning bloat 5–9k completion tokens (still fractions of a cent).

## Phase 2 — Validation + Scale benchmark (1.5 days — BEFORE any UI polish)

- [ ] QL checks: parse + server-side probe each assembled block (`POST /probe`: sequential, `User-Agent` set, backoff); record tier per feature (`exact | area | centroid`).
- [ ] Self-healing — CUT unless Phase 0 shows real parse/400 failures. If needed: max 1 repair call per compile (cached), ≤50-token tag fix, re-assemble deterministically. Never loops.
- [ ] Fallback: `data/centroids.json` (31 cities, done) — exact → area → centroid; sets `fallback:true` + reason; never drops a feature silently.
- [ ] GeoJSON build + validate (FeatureCollection, no chatter in properties, inferred/fallback flags preserved).
- [ ] Update fixture checklists from "block render" to fallback wording (Poland + Costa Rica first).
- [x] Scale benchmark MEASURED (headline deliverable): `data/benchmark_corpus/` (100 seeded blurbs: 10 archetypes x 10 typo/chatter/trim variants, `scripts/make_benchmark_corpus.py`) → `scripts/run_batch_benchmark.py` (async, concurrency=8, cold force=true + warm cache passes) → README Scale table + project description.
  Measured Nov 25 (raw: `telemetry/benchmark-last.json`):
  | Metric | Result |
  |---|---|
  | Itineraries (cold, uncached) | 100/100 ok |
  | Wall-clock, cold | 192.3s (concurrency=8) |
  | Wall-clock, warm (cached) | 0.1s → 1,195 trips/sec |
  | Input tokens, cold | 66,908 |
  | Output tokens, cold | 636,153 (reasoning-heavy) |
  | Total API cost | $0.3248 |
  | Cost per trip | $0.0032 |
  | Schema conformance | 100/100 |
  | Median compile latency | 13504 ms |
  Probe tiers (live, midday): Poland 4 area / 1 exact / 1 centroid; Costa Rica 2 area / 8 centroid (congestion; fallback held, zero crashes).
  Infra lesson: sync Ember client blocked the event loop (100 trips crawled) → `asyncio.to_thread` + `--workers 2` fixed it.
- **Done when:** `demo/costa-rica.geojson` + `demo/poland.geojson` build with zero validator crashes ✓ (10 + 15 features, 0 omitted); every feature carries provenance ✓; empty-Overpass case demonstrably falls back ✓; benchmark table pasted into README ✓ — Scale story locked BEFORE UI work starts.

## Phase 3 — Static UI on FastAPI (1 day; Flask cut)

- [x] Static `web/` (mounts registered AFTER API routes — a `"/"` static mount otherwise swallows them): `index.html` + `app.js` served by FastAPI; paste box + PDF upload POST to `/compile` **one at a time per window** (button disabled while pending); then validate → render.
- [x] Layers: stays (blue numbered), POIs (orange), legs (blue solid ground / red dashed flight); click shows provenance (fallback/inferred badges, matched OSM names, notes).
- [x] Budget tracker widget: `GET /spend` sums telemetry (calls, spent, remaining vs $10 + bar); per-compile cost line from each response.
- [x] Polish for video: seeded Poland + Costa Rica one-click demos (`/demo/*.geojson`, $0, no key needed). UI flow `/compile` → per-block `/probe` → `/geojson` verified live.
- [x] Progressive rendering + pipeline stepper (Sanitize → Ember → Probe → Render, driven by real request boundaries): local pins draw instantly from the offline DB, then upgrade in place as serial probes return; 7-day probe cache makes repeats instant; failures are loud, never silent maps.
- [ ] Screenshots for README (video-day task — no headless browser in dev sandbox).
- **Done when:** cold-load → paste Poland → map <60s ✓ (cached instant; live ~30–60s); upload Costa Rica PDF → map + cost line ✓ (gated extracted-text route); screenshots deferred to video day.

## Phase 4 — Video + submission (1 day, buffer included)

- [ ] 3-min beats (video recorded from CACHED `demo/*.geojson`; exactly ONE live compile = Poland typo moment): 0:00–0:30 problem (freeform itineraries trapped in text; Overpass too brittle for humans) → 0:30–1:15 LEAD: Costa Rica vendor PDF (cached; native PDF in, $3,396 pricing + 12 optionals kept out of map data, 2 included stops locked) → 1:15–1:45 live Poland typo compile ("Ponzan"/"Warclaw" → rail corridor + dwarf-hunting stay-note badge + cost $0.000x) → 1:45–2:15 resilience (missing POI → centroid fallback badge + tier report; self-heal ONLY if built) → 2:15–3:00 batch benchmark table (trips/sec, $/trip, failure %) + usage dashboard + under-$10 story.
- [ ] Record, export. Attribution in the FIRST 20 seconds (verbatim): "Finna is a completely new open-source project built solo from scratch during this hackathon. While the inspiration came from messy personal travel notes and previous experiments with spatial mapping, 100% of the repository, prompts, and pipeline were written and committed during the build window."
- [ ] Repo polish: `LICENSE` (MIT, done), `.env.example` (done), README benchmark table + demo GIF/screenshots, `git commit`.
- [ ] Proof pack: Usage-page screenshot (Nov 23–Dec 2, Ember filter) + `telemetry/muse_ember_traces.jsonl` (tokens, $, latency_ms per call) + `telemetry/compiles.jsonl` (per-compile latency/stages/cache) + `telemetry/benchmark-last.json` (milestone 100-trip table) + Muse Code `/export` if used. Submit.
- **Done when:** submitted before Dec 2, 9PM ET with public repo + video + description + trace.

## Risks

| Risk | Mitigation |
|---|---|
| OSM missing hotel/POI names | Fallback policy already decided; centroid tier covers demo |
| PDF too big/costly | Text-extraction fallback; cost measured in Phase 0 |
| Overpass rate limits on video day | Pre-cache `demo/*.geojson`; video from cache, ONE live compile only |
| Scope creep (3 stretch fixtures) | Test-only; no demo paths; no new UI for them |
| $10 overrun | Telemetry per call + spend-limit alert; video uses cached outputs |
| Vendor PDF with PII going native | PII gate forces redacted extracted-text route; gate recorded in decision |
| Ember reasoning bloat ($0.003–0.006/compile) | Still fractions of a cent; 100-trip benchmark ≈ $0.40 — revisit only if benchmark exceeds |

## Why Ember, not just geocoding (judge answer + demo proof)

Geocoding answers "where is X?". Finna answers "what is the trip?" — extracting stays/legs/POIs, canonicalizing typos (Ponzan→Poznań), discarding chatter, isolating commercial terms ($3,396, optionals) from map data, and emitting tags+bboxes that deterministic templates turn into QUERIES, not pins. Demo proof: a generated query that answers something useful, e.g. "drinking water within 500m of this route" — geocoding alone cannot produce that.

## Vegrún note (originality)

Vegrún contributed technique learnings only (schema-enforced extraction + deterministic validation loops) — no reused code in Finna. All Finna code is new work committed in the Nov 23 → Dec 2 window; early commits + clear history are the proof.

## Next actions (Scale story locked before UI)

1. Phase 0 spike — DONE (see findings above; MapLibre smoke deferred to Phase 3).
2. Phase 1 core — DONE (compile API + assembler + CLI + both fixtures green; server running detached on :8000).
3. Phase 2 scale NEXT: validator + `POST /probe` + batch benchmark → README metrics table (locks the Scale prize story before touching frontend UI).
4. Phase 3 UI (FastAPI static mount + MapLibre + budget widget) → Phase 4 ship (cached demo geojson + ONE live typo compile).
