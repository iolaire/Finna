# Finna devlog

Running build journal. Newest entries FIRST. Updated at each milestone (phase completion, major decision, submission).

## 2026-12-02 (15:11 UTC) — Bounded disambiguation step (opt-in tool calling)
**iolaire (pairing with Kiro)**
- New `POST /disambiguate`: when the local resolver cannot settle a place, one extra Ember call picks among gazetteer candidates through a `choose_candidates` tool call. Off by default, at most 1 call and 8 items per compile, `reasoning_effort: minimal`, cached. Ember sees ids, labels, region, population and distance to the nearest other stop; never coordinates (`assert_no_coordinates` guards it). Picks render with `source: ember-pick:*`, never an exact badge.
- Different from the repair loop cut earlier: no retries, no loop, never on the default path. The single-shot invariant now notes this one opt-in exception.
- Live finding: Ember accepts `tool_choice: "auto"` only (forced and named choices return HTTP 400). The first live run failed on this, so the call is not forced and a reply without a tool call counts as no picks.
- Measured on 13 hand-written ambiguous-stay trips: today's resolver 1/13, nearest-stop heuristic (free) 10/13, Ember 12/13 at $0.0019 total. The miss was a town absent from the candidate list; Ember answered `none`. Candidate recall was the real bottleneck: with the small city DB the right town was often missing from the list. With GeoNames (population, US/CA state) it was offered in 12/13. `geonames_data` index is now version 2 (adds admin1) and `candidates()`.
- Scan of 168 cached compiles: country was filled for 445/446 stays and 20 stays (4.5%) were ambiguous, so the step rarely fires. Same-country duplicates (San José, Austin) dominate. A population-dominance rule (top candidate 20x the runner-up) skips questions like Paris FR vs Paris TX.
- POI candidates were noisy ("Park Hotel Kyoto" for "Iwatayama monkey park" via the word "park"). Generic words no longer count and at least half of the distinctive tokens must match. One live POI batch (8 items) picked sensibly; judged by eye, not scored.
- Tests: `scripts/test_disambiguate.py` (21 offline checks, stubbed model), boundary test registers `disambiguate` as core and `ambiguity` as renderer. Web UI: new checkbox (off by default) calls `/disambiguate` between compile and render, passes `picks` to `/geojson`, lists each decision in the panel, and badges picked pins. Browser check: Boston, Portland, Bar Harbor with the box checked made one call ($0.000148) and drew Portland, Maine; a repeat was cached at $0.
- Bug found while checking the map (predates this step): leg endpoints were looked up by bare city name, so Boston became Boston, Lincolnshire (UK) and Portland became Portland, Victoria (Australia), drawing legs across oceans. `build_geojson` now passes the stay's country to the leg lookup. Stays and legs now agree.

## 2026-12-02 (15:40 UTC) — Disambiguation context: stop countries, trip POIs, population rule
**iolaire (pairing with Kiro)**
- Ember now receives `trip_stops` (city plus country for every stop) and `trip_pois` (named places the traveler mentioned) with each ambiguous item, instead of bare city names. Still no coordinates.
- Added 3 measurement cases where a named place is the only clue (Lincoln Presidential Library, Portland Head Light, Mizzou campus). Ember 3/3; the nearest-stop heuristic cannot work there. Totals over 16 cases: today's resolver 1, heuristic 10, Ember 15 at $0.0024 total ($0.000148 per call). The one miss is the Bolivia case where the right town was not offered; Ember answered `none`.
- Two bugs found while inspecting the payload: the dominance rule compared the first two candidates in name-match order instead of the two largest (so St. Louis, MO at 37x was still asked about), and a skipped question left the old resolver free to pin the small town (Saint Louis, MI). Dominant towns now get a free local pick (`population-dominant:*`), shown in the panel, no model call.
- Tests: 23 offline checks pass.

## 2026-12-02 (14:36 UTC) — Audio narration input and media size limits
**iolaire (pairing with Kiro)**
- `/compile` accepts spoken narrations (MP3, WAV, AIFF/AIFC, M4A, OGG, FLAC, WebM). Ember takes MP3 and WAV, so `scripts/media_prep.py` converts to mono 16 kHz 32 kbps MP3 with pauses over 0.7 s removed and rejects over 10 minutes. ffmpeg is told the container explicitly and restricted to local files.
- Measured: the 87 s AIFC went 16.7 MB to 316 KB, 1,642 input tokens, one call. Audio tokens track duration, not bitrate (about 1,000 for 87 s at 24k and 32k). One call in testing answered "No audio was provided", so audio retries once.
- Images are capped at 1280 px on the longest edge (3200x2400 test: 408 KB to 97 KB); small screenshots pass byte-for-byte.
- Reasoning is about 95% of output tokens. Narration at `medium` cost $0.0018 vs $0.0053 at max with the same legs, so audio defaults to medium. Images stay at max: the unlabeled-pin map found Johannesburg 3/3 at max and 2/3 at medium and high. Added optional `reasoning_effort` to the tracer; the text path is untouched.
- Tests: `scripts/test_audio.py` (offline conversion, cap and spoof checks; live synthetic `say` narration plus the real file) and resize checks in `test_images.py`. UI: audio preview, privacy warning, route stats in the cost line. Browser check: upload, compile and exports worked with no page errors.

## 2026-12-02 (01:42 UTC) — GeoNames cities500 tier and data setup docs
**iolaire (pairing with Kiro)**
- New offline tier in `geo_lookup`: GeoNames `cities500` (237,572 places, alternate spellings) built into a git-ignored SQLite index (68 MB, 105 MB process RSS vs 794 MB for the first JSON attempt). Official names outrank alternates, then population. With a country code it never pins another country.
- `scripts/fetch_geo_data.py` fetches or rebuilds every non-checked-in lookup (`--all` regenerates `cities.json`, which reproduced byte-for-byte; `airports.json` differed by one new upstream airport, so the committed copy was kept). `scripts/test_geonames.py` covers the tiers.
- Image test results improved: Italy 3 of 4 pins became 4 of 4, Peru 4 to 6, Morocco 6 to 8. Places under ~500 people or not populated places (Dades, Ouirgane, Sahara Camp, Ait Benhaddou, Kruger) still need a web lookup.
- Docs: `requirements.txt`, README Setup table of non-checked-in files, `data/README.md` rewritten with licences (CC BY 4.0, CDL, ODbL, public domain) and attribution; attribution line added to the UI.

## 2026-12-02 (01:34 UTC) — Screenshot input
**iolaire (pairing with Kiro)**
- `/compile` now accepts PNG/JPEG/WebP: magic-byte sniff, 8 MB cap, 415 for other files, one Ember vision call, cache by image hash. Image rules are appended to the user message only, so the benchmarked system prompt and cache keys are unchanged.
- UI: file picker accepts images, preview thumbnail, clipboard paste, PII warning, image route shown in the cost line.
- `scripts/test_images.py`: 7 offline checks plus a `--live` run over 5 screenshots (South Africa x2, Peru, Italy, Morocco). All pass. Live cost $0.0117 total, $0.0020 to $0.0030 per image.
- Fixtures are git-ignored (third-party marketing and Google Maps content).
- Gap found: towns outside the local gazetteer resolve only through Overpass probes. Legs now reuse the pin resolved for the matching stay.

## 2026-12-02 (01:22 UTC) — GPX export
**iolaire (pairing with Kiro)**
- New `scripts/build_gpx.py` serializes the GeoJSON FeatureCollection to GPX 1.1: stays and POIs as waypoints, one route per leg with the transport mode in `<type>`, provenance in descriptions, no `<trk>` because legs are straight centroid lines.
- `POST /gpx` endpoint and Download GeoJSON / Download GPX buttons in the UI. Ember is untouched ($0, no new calls).
- `scripts/test_gpx.py` round-trips both demos (counts, order, coordinates, modes, XML escaping). Added `build_gpx` to the renderer set in `test_boundary.py`; boundary still holds.
- README: new Export and Who this is for sections.
## Build environment (Nov 25)
- Agent coding session: **DeepSeek Harness Web GUI** (local, http://127.0.0.1:64916) — agent name `lead`, model **Muse Spark 1.3 Contributor** (muse-spark-1.3-contributor).
- Execution: shell + file tools via the session sandbox (workspace-write over the session workspace); Python runs in `Finna/.venv` (uv-managed, Python 3.13.15).
- Key venv deps: `openai==3.59.0`, `presidio-analyzer==2.2.366`, `presidio-anonymizer==2.2.366`, `spacy==3.8.18`, `en-core-web-sm==3.8.0`, `pypdf==7.1.1`.
- External services touched: Muse Ember API (`https://api.meta.ai/v1`, model `muse-ember-1.0`), public Overpass instances (`overpass-api.de`, `overpass.kumi.systems`), GitHub (`iolaire/Finna`, SSH).
- Spend ledger: ~$0.005 / $10 budget (2 traced Ember calls, Nov 25).

## Nov 25 — PDF image-heavy guard
- Router hole: 9.0x estimator calibrated on text-only PDF; image-heavy brochures would slip under the text estimate while vision tokens explode. Added `image_stats()` to `scripts/pdf_input.py`: >1MB embedded images or >50% of file bytes forces `extracted_text` (override: `threshold=0`). Scanned (no text layer) still falls to `native_pdf_forced`.
- Verified: text-only CR quote → `native_pdf` unchanged; synthetic 1.1MB-image + text mix → `extracted_text` (86% image bytes); image-only → `native_pdf_forced`. Image stats now on every decision dict for telemetry.
- Near-miss it prevents: mixed PDF estimated 24,685 native tokens (fits tier) while true vision cost would be far higher.
- Note: pillow 13.0.0 added to venv for testing; README setup line still to add at next commit.

## Nov 25 — Phase 1 core DONE (uncommitted)
- `api/main.py`: `POST /compile` (text + PDF upload) on localhost:8000, content-hash cache (`?force`), sanitize pre-pass flags (`date_offset`, `presidio`), PII-gated PDF routing, deterministic assembly, Ember via tracer (temp 0, json_object). Server running (detached, log /tmp/finna-api.log).
- `scripts/assemble_overpass.py`: Ember tags-only → tested templates; name-regex gets its own union arm (matches validated fixture block 4 exactly); exonym backstop (Warsaw→Warszawa etc.); key/value charset guards; `validate_ql` structural check.
- `scripts/compile_itinerary.py`: thin httpx CLI (`--text/--file/--pdf`, `--force`, `--date-offset`, `--presidio`, `--out`).
- Prompt ablation (temp 0): original prompt = 3 POIs + flight but ASCII cities + unknown modes; +train-continuation rule kept (inferred trains perfect), endonym/name-tag lines REVERTED (killed POI recall 3→1). Lesson: optimize for recall, canonicalize locally. Assembler backstop covers QL correctness.
- Poland: 12n/5 stays/4 typos/3 POIs/8 blocks, $0.0025–0.0046. Costa Rica: native accepted but PII gate tripped (operator 1-888 + quote # ×9, 18 hits) → extracted-text, 7n/4 stays/6 POIs/14 budget terms ($3,396 + optionals), $0.0029. Cache hits return full payloads, $0 new spend.
- Known gaps: flight-home leg flaky across runs; reasoning bloat 5–9k completion tokens (~$0.003–0.006/compile — still fractions of a cent, fine for 100-trip benchmark ≈ $0.40); Manufaktura/Warszawa counts still need off-peak Overpass re-probe.
- New venv deps: fastapi 0.165.0, uvicorn 0.54.0, python-multipart 0.0.34, pillow 13.0.0 (README setup line pending).

## Nov 25 — POI specificity principle (uncommitted)
- Rule: map ONLY what the source mentions. Generic 'murals' → 60 mural pins is fabrication; generic 'dwarves' likewise. Named Manufaktura → the mall pin only, never its stores.
- Prompt: pois restricted to specifically named places; generics fold into an (added) optional stay `note`. Assembler: tagless named POI falls back to exact-name filter.
- Fixture updated (1 POI, stay notes, dropped krasnale block, added Wroclaw stay block, checklist). Live verification: 6 blocks, Lodz note carries murals, Wroclaw note carries dwarf-hunting, mall pinned by name.
- Ripple: video beat 'dwarf POIs' becomes a stay-note badge; plan wording to update at next plan touch.

## Nov 25 — Phase 2 DONE (uncommitted)
- Validator (`validate_overpass.py`): parse + multi-mirror server-side probe (proper UA, backoff, sequential) → tiers exact/area/centroid with fallback reasons. `POST /probe` added to API.
- Country-scoped named-POI queries (`area ISO3166-1`): fixes ambiguous cities (San José); name-filter-only gate (tag-only POIs stay city-scoped — a bare tourism tag across a country would flood). Manufaktura verified EXACT via PL scope (21 hits, 42s).
- Exonym handling centralized in assembler (`_canonical_city` reused by validator); Washington, D.C. centroid added (33 cities) for flight legs.
- `build_geojson.py`: points from tier report, legs via centroids, provenance flags, strict validation. `demo/poland.geojson` (10 feats, tiers 4 area/1 exact/1 centroid) + `demo/costa-rica.geojson` (15 feats, 2 area/8 centroid — midday congestion, fallback held).
- Benchmark: 100-blurb seeded corpus + async runner. Infra bug found (sync Ember client serialized the event loop) → `asyncio.to_thread` + 2 workers. Measured: 100/100 ok, 109s cold, 1092 trips/s warm, $0.1925 total ($0.0019/trip), 100% schema conformance. Session spend ≈ $0.44/$10.

## Nov 25 — Benchmark spend guard (uncommitted)
- Full 100-trip runs are milestone-only (~$0.19). Runner now defaults to `--n 10` smoke (~$0.02, 26s, stride-picked across archetypes) with a cost estimate printed up front; full runs need explicit `--n 100`.
- Smoke results save to `telemetry/benchmark-smoke.json`; `benchmark-last.json` is milestone-only (today's smoke overwrote the 100-run raw JSON before the guard — table values survive in README/plan).

## Nov 25 — Rich benchmark corpus v2 (uncommitted)
- Rejected web scraping for corpus (copyright in public repo + strangers' PII + ToS risk). Instead: 10 hand-written rich seeds (150–400 words) across real paste formats — messy memory, Kayak export, airline email, hotel quote, forum post, chat log, day-by-day, cruise brochure, group thread, bleisure.
- Two seeds carry clearly-fake PII (555 numbers, test codes) to exercise the redaction path. Generator now reads `seeds/*.md`. Corpus: 100 files, mean 120 words (was ~45).
- Smoke on v2: 10/10 ok, 100% conformance, $0.0031/trip (richer inputs cost more, as expected). Full 100 re-run deferred to next milestone per spend-guard policy.

## Nov 25 — Phase 3 DONE (uncommitted)
- `web/index.html` + `web/app.js` (MapLibre, Carto basemap, no build step): paste box + PDF upload, one in-flight compile at a time, Private-mode toggle, seeded Poland/CR demo buttons, spend bar.
- New endpoints: `GET /spend` (telemetry sums), `POST /probe-batch`, `POST /geojson`. Fixed two wiring bugs: `/` static mount swallowing API routes (mounts go last), `/probe-batch` raw-list body.
- Full UI path verified live over HTTP: compile → probe → geojson → layers with provenance popups. Screenshots deferred (no headless browser in sandbox).

## Nov 25 — Private-mode crash fix (uncommitted)
- UI report: 500 on `/compile?date_offset=true`. Root cause: date regex matched `Booked 6` (capitalized word + number), `_MONTHS['booked']` → KeyError. Fix: month-membership guard in both `_sub` branches; non-months pass through untouched. Regression-tested, server restarted.

## Nov 25 — Silent-drop fix + place fallback (uncommitted)
- User report: compiled DC→San Miguel trip showed zero pins. Root cause: city absent from centroid table + empty area probe = point None = builder silently omitted everything.
- Fix 1 (automatic): OSM place-node last resort (`nwr[name][place~city|town|…]`, verified live: SMA node -100.744,20.914) wired into `tier_for` wrapper — fires only when table lookup misses.
- Fix 2 (honesty): UI now reports omitted features + fallback counts instead of an empty map; `build_geojson` already returned `omitted`, app.js ignored it.
- Also added San Miguel de Allende to `data/centroids.json` (34 cities). No server restart needed (validator lazy-imported, app.js static).

## Nov 25 — JSON inspector in UI (uncommitted)
- Panel request: show the cleaned Ember JSON. Added open-by-default `<details>` with kept-vs-dropped summary line (stays/nights, legs, POIs, budget terms isolated, chatter dropped, PII redacted, date offset) + pretty-printed itinerary. Demos show an explanatory note instead.

## Nov 25 — Spend widget honesty (uncommitted)
- Widget said "Session spend" but `/spend` sums all-time logs. Now shows both: this-session (client-side accumulator, resets on reload) + all-time from telemetry (auto-refreshes every 30s so parallel sessions show up).

## Nov 25 — Hotels kept, flights un-invented (uncommitted)
- User report: Mérida compile dropped Hotel María Jose + Casa Xtakay; bus rides labeled flights. Root causes: stays schema had no accommodation field; mode-continuation rule ignored endpoint kinds.
- Fixes: optional `place` on stays (airports/transit explicitly never stays) carried through GeoJSON + popup; continuation now only same-kind endpoints (city→city ground/rail, airport→airport flight), else ground transfer.
- Added airport-code aliases (DCA/MIA/MID/DFW/ORD→cities) + Miami/Dallas/Chicago centroids (37 cities) so flight legs resolve. Verified: María Jose 3n + Xtakay 2n, 4 flights + 2 ground transfers, fixture-aligned.

## Nov 25 — Probe caching + honest pipeline (uncommitted)
- User report: live compiles never rendered (demos fine). Diagnosis: multi-minute server-side probes with zero progress UI, buttons re-enabled mid-probe, and probe failures swallowed into an empty map.
- Fixes: 7-day disk cache on probe results (QL-hash keyed; failures never cached) — first probe pays, repeats are instant. UI stays locked through probe→render with elapsed timer + honest copy; failures now loud with retry guidance.
- No restart needed (validator lazy-imported, app.js static). Refresh + recompile reuses the $0 compile cache; first probe of new blocks is live (~1 min each at peak), then cached.

## Nov 25 — Offline geo databases (uncommitted)
- Found + vendored: OurAirports (public domain, 8,799 IATA airports, 1.2MB) and joelacus/world-cities-5000 (GeoNames-derived CC-BY 4.0, attributed in data/README + README; 70k towns, 5.2MB). No scraping, clean licenses.
- `scripts/geo_lookup.py`: curated → airport code → city DB (country-filtered, `~CC`-flagged first matches) → live OSM place-node. Aliases centralized there; assembler imports them.
- Blocks now carry country for disambiguation; QL byte-identical (no re-probes needed); both demo maps rebuilt (10 + 15 feats, 0 omitted).

## Nov 25 — Ember core boundary defined + enforced (uncommitted)
- `docs/ember-core.md`: the contract judges evaluate — components table, one-way dependency, 7 invariants (single-shot, temp 0, no coords/syntax, recall-over-precision, specificity, PII/binaries, silent cache), measured cost model, versioning rule, judge probes.
- `scripts/test_boundary.py`: AST check that no core module imports renderer modules — passes (15 files). Run before every push.

## Nov 25 — Progressive pipeline stepper (uncommitted)
- 4-stage flow (Sanitize, Ember, Probe, Render): gray idle, amber pulse while running, green done, red on error — driven strictly by real fetch boundaries. Ember green = compile response received, the exact moment geocoding wait begins.
- No timings displayed (dropped per feedback); backend keeps `stages` ms in the payload for logs only. Demos reset the flow so gray honestly means did-not-run.

## Nov 25 — Stay addresses captured (uncommitted)
- Ember now captures street addresses verbatim into stays (`place` + `address`), carried through GeoJSON into map popups. Verified: María Jose + Calle 64 address, Casa Xtakay + Calle 43 address.
- Server note: `--workers 2` multiprocess mode is flaky in this sandbox (EADDRINUSE races on restart); running single-worker — the `asyncio.to_thread` offload already fixed benchmark throughput, workers were belt-and-braces.

## Nov 25 — Progressive rendering (uncommitted)
- Map no longer waits for probes: `/geojson` with empty tiers resolves everything offline (geo DB first, "local pin — probe pending" badge) and draws instantly; UI then probes blocks one-by-one via single-block `/probe`, upgrading pins in place with stable layer ids (no flicker, no refit).
- Verified: 10/10 features instantly, 0 omitted, 6 provisional badges awaiting probe upgrades. Probe results carry `cached` flags; UI reports cached counts.

## Nov 25 — One-probe-at-a-time gate (uncommitted)
- `asyncio.Semaphore(1)` around `/probe` + `/probe-batch` (threads offloaded, never blocking the loop). UI chain was already sequential; the gate covers parallel tabs/retries. Verified: 3 parallel probes serialize, all get proper tier responses, zero Overpass errors.
- Ops lesson: `curl` health checks flake in this sandbox (trust the server log + browser, not curl); `pkill` + fixed sleeps race the port — poll for PORT-FREE instead of sleeping blind.

## Nov 26 — Local POI database, no vendoring (uncommitted)
- Found it: Overture Maps Places (CDL, attributed) + OurAirports (public domain, already vendored small). Foursquare OS skipped (bucket moved; HF mirror unverifiable). Rejected scraping wholesale.
- Design fix after pushback on 12MB/country: nothing vendored. Trip-sized 1° boxes extract on demand into git-ignored `.finna-cache/places/` (San José box 4.7MB, extracted in seconds); any country works, repo stays lean.
- `geo_lookup.places_lookup` (exact → confident substring) feeds a new instant-exact tier ahead of all Overpass probing. Teatro Nacional resolves locally at 0.97 confidence.

## Nov 26 — README system diagram (uncommitted)
- Mermaid flowchart under How-it-works: INPUT → Ember core (sanitize/router/cache/1 call/strict JSON) → deterministic renderer (assemble/probe/GeoJSON/map), telemetry tap. Boundary + ember-core doc linked.

## Nov 26 — Cost table + v2 benchmark in README (uncommitted)
- New `Cost & timing` section: per-example rows (Poland/CR-native/CR-gated/Mérida with tokens, $, latency) + full batch rows. Full 100 re-run on rich corpus (benchmark-last.json was clobbered by a smoke run — spend-guard now protects it): 100/100, $0.3248 total ($0.0032/trip), 192s cold, 1,195 trips/s warm. Plan + README benchmark tables updated to v2.

## Nov 26 — Benchmark spend lock (uncommitted)
- `--n 100` without `--confirm-full` now exits 1 before spending a cent; runs that would breach $10 abort (telemetry-checked estimate). Smoke default (`--n 10`, ~$0.02) unaffected. Verified: unconfirmed full run refused, $0 spent.

## Nov 26 — Latency logging (uncommitted)
- Trace records lacked timing entirely. Now: every Ember call logs `latency_ms` (verified live: 7616ms call, stages split sanitize 0 / ember 7618 / assemble 0 — the breakdown is honest, Ember is the whole call).
- New `telemetry/compiles.jsonl`: per-compile source, cache_hit, cost, latency, stage split, tokens, pdf route, redaction counts (hits logged too). `/spend` reports median latency + cache-hit counts.

## Nov 26 — Docs sync sweep (uncommitted)
- README: refreshed repo layout (api/web/scripts/data/docs/telemetry), new Web UI section (stepper, inspector, demos, spend bar), Cost & timing table, v2 benchmark numbers, data attribution.
- Plan: spend-gated benchmark (`--confirm-full`, budget abort), offline geo chain (airports.json/cities.json/Overture boxes), compiles.jsonl + benchmark-last.json in proof pack, progressive rendering + 7-day probe cache.
- Verified no other staleness: fixture Expected blocks match assembler output; ember-core invariants still hold; boundary test passes.

## Next
- Phase 1 core: `api/main.py` (`POST /compile` + static) + `scripts/assemble_overpass.py`, Costa Rica PDF path first.

## Nov 25 — Phase 0 spike (see `docs/ember-notes.md`)
- Ember live: model `muse-ember-1.0`, `cached_tokens` in `prompt_tokens_details`, smoke call $0.00002.
- Native PDF accepted: Costa Rica quote (90KB/8pp) = **23,699 input tokens** vs 2,628 extracted (~9x). Estimator 1.25x → measured 9.0x. One native call ≈ $0.0046.
- Overpass midday: all 5 Poland blocks parse; Łódź murals 60 els, Poznań 192, Wrocław 64, Kraków 359; .de 502s routine, kumi throttled after 2 hits. Consequences locked (mirror+backoff, centroid fallback, cached video). Open: Manufaktura standalone, Warszawa count (off-peak re-probe).
- Total spend: ~$0.005 / $10.
- Trace hygiene: tracer now stores file descriptors (never blobs); scrubbed committed trace (~120KB → 2.5KB); folded into history.

## Nov 25 — Privacy pre-pass
- Sanitized `examples/merida-trip.md` (codes → XXXXXX/YYYYYY, hotel conf → zeros; verified no residual PII in any fixture).
- New `scripts/sanitize_input.py`: default-ON redaction (record locators w/ booking context, e-tickets, emails, phones) + opt-in Private mode (random ±7–60d date shift, reversible on ISO fields).
- Real bugs caught by testing: phone regex ate ISO dates; year pattern swallowed ISO year prefix; 6-char placeholder re-match. All fixed + regression-checked.
- Microsoft Presidio added as optional `--presidio` PERSON pass (local-only, pinned `en_core_web_sm`, graceful when uninstalled; `OperatorConfig` API for v2.2.x). Installed in venv (2.2.366 / spacy 3.8.18).
- Reasoning: regex = deterministic travel-domain fast path; Presidio = names only.

## Nov 25 — First push
- Created https://github.com/iolaire/Finna (public), SSH key auth, initial commit.
- Secrets verified excluded (`.env`, `.venv/`, `.finna-cache/`, `.DS_Store`).

## Nov 25 — Architecture reviews (feedback triage)
- Ember never writes Overpass syntax: Pass 1 extracts tags/metadata only, Pass 2 local deterministic templates assemble QL. Option B (Ember-written QL) discarded.
- Flask cut: single FastAPI service serves `/compile` + static MapLibre page (`localhost:8000`).
- Repair loop cut by default (conditional on spike failures only).
- Demo lead swapped to Costa Rica vendor PDF; Poland = single live typo moment; video from cached `demo/*.geojson`.
- Batch benchmark promoted to headline Scale deliverable (trips/sec, $/trip, failure % → README).
- Overpass probing locked server-side (`POST /probe`): CORS + rate-limit + User-Agent reasons recorded.
- Window fixed to Nov 23 → Dec 2; Vegrún = technique-learnings only (no reused code); verbatim video attribution.
- PDF policy: native when estimate fits 150k, extracted text otherwise; batch forces extracted text.

## Nov 25 — Project scaffolding
- Converted hackathon rules PDF → `docs/rules/Details – Muse Ember Hackathon – Cerebral Valley.md` (212 lines).
- Built `scripts/openai-with-trace.py`: OpenAI-compatible Ember wrapper, tiered pricing (≤/>200k), cached-token parsing, JSONL telemetry, `.env` key loading (`KEY=value` + `KEY: value`).
- IDE-only scoring harness (`scripts/score-entry.py` + prompts) — no Ember spend for self-scoring.
- 5 fixtures (`examples/`): Poland (12n), Mérida Kayak (5n), 2 cruises, Costa Rica vendor PDF+md. 31-city `data/centroids.json`.
- `IMPLEMENTATION_PLAN.md` v1 (two-part FastAPI+Flask), MIT license, `.env.example`, uv venv (openai 3.59.0).
