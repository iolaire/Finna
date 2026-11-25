# Finna devlog

Running build journal. Newest entries FIRST. Updated at each milestone (phase completion, major decision, submission).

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
