# Finna devlog

Running build journal. Newest entries at the bottom. Updated at each milestone (phase completion, major decision, submission).

## Build environment (Nov 25)
- Agent coding session: **DeepSeek Harness Web GUI** (local, http://127.0.0.1:64916) — agent name `lead`, model **Muse Spark 1.3 Contributor** (muse-spark-1.3-contributor).
- Execution: shell + file tools via the session sandbox (workspace-write over the session workspace); Python runs in `Finna/.venv` (uv-managed, Python 3.13.15).
- Key venv deps: `openai==3.59.0`, `presidio-analyzer==2.2.366`, `presidio-anonymizer==2.2.366`, `spacy==3.8.18`, `en-core-web-sm==3.8.0`, `pypdf==7.1.1`.
- External services touched: Muse Ember API (`https://api.meta.ai/v1`, model `muse-ember-1.0`), public Overpass instances (`overpass-api.de`, `overpass.kumi.systems`), GitHub (`iolaire/Finna`, SSH).
- Spend ledger: ~$0.005 / $10 budget (2 traced Ember calls, Nov 25).

## Nov 25 — Project scaffolding
- Converted hackathon rules PDF → `docs/rules/Details – Muse Ember Hackathon – Cerebral Valley.md` (212 lines).
- Built `scripts/openai-with-trace.py`: OpenAI-compatible Ember wrapper, tiered pricing (≤/>200k), cached-token parsing, JSONL telemetry, `.env` key loading (`KEY=value` + `KEY: value`).
- IDE-only scoring harness (`scripts/score-entry.py` + prompts) — no Ember spend for self-scoring.
- 5 fixtures (`examples/`): Poland (12n), Mérida Kayak (5n), 2 cruises, Costa Rica vendor PDF+md. 31-city `data/centroids.json`.
- `IMPLEMENTATION_PLAN.md` v1 (two-part FastAPI+Flask), MIT license, `.env.example`, uv venv (openai 3.59.0).

## Nov 25 — Architecture reviews (feedback triage)
- Ember never writes Overpass syntax: Pass 1 extracts tags/metadata only, Pass 2 local deterministic templates assemble QL. Option B (Ember-written QL) discarded.
- Flask cut: single FastAPI service serves `/compile` + static MapLibre page (`localhost:8000`).
- Repair loop cut by default (conditional on spike failures only).
- Demo lead swapped to Costa Rica vendor PDF; Poland = single live typo moment; video from cached `demo/*.geojson`.
- Batch benchmark promoted to headline Scale deliverable (trips/sec, $/trip, failure % → README).
- Overpass probing locked server-side (`POST /probe`): CORS + rate-limit + User-Agent reasons recorded.
- Window fixed to Nov 23 → Dec 2; Vegrún = technique-learnings only (no reused code); verbatim video attribution.
- PDF policy: native when estimate fits 150k, extracted text otherwise; batch forces extracted text.

## Nov 25 — First push
- Created https://github.com/iolaire/Finna (public), SSH key auth, initial commit.
- Secrets verified excluded (`.env`, `.venv/`, `.finna-cache/`, `.DS_Store`).

## Nov 25 — Privacy pre-pass
- Sanitized `examples/merida-trip.md` (codes → XXXXXX/YYYYYY, hotel conf → zeros; verified no residual PII in any fixture).
- New `scripts/sanitize_input.py`: default-ON redaction (record locators w/ booking context, e-tickets, emails, phones) + opt-in Private mode (random ±7–60d date shift, reversible on ISO fields).
- Real bugs caught by testing: phone regex ate ISO dates; year pattern swallowed ISO year prefix; 6-char placeholder re-match. All fixed + regression-checked.
- Microsoft Presidio added as optional `--presidio` PERSON pass (local-only, pinned `en_core_web_sm`, graceful when uninstalled; `OperatorConfig` API for v2.2.x). Installed in venv (2.2.366 / spacy 3.8.18).
- `.env`-style reasoning: regex = deterministic travel-domain fast path; Presidio = names only.

## Nov 25 — Phase 0 spike (see `docs/ember-notes.md`)
- Ember live: model `muse-ember-1.0`, `cached_tokens` in `prompt_tokens_details`, smoke call $0.00002.
- Native PDF accepted: Costa Rica quote (90KB/8pp) = **23,699 input tokens** vs 2,628 extracted (~9x). Estimator 1.25x → measured 9.0x. One native call ≈ $0.0046.
- Overpass midday: all 5 Poland blocks parse; Łódź murals 60 els, Poznań 192, Wrocław 64, Kraków 359; .de 502s routine, kumi throttled after 2 hits. Consequences locked (mirror+backoff, centroid fallback, cached video). Open: Manufaktura standalone, Warszawa count (off-peak re-probe).
- Total spend: ~$0.005 / $10.
- Trace hygiene: tracer now stores file descriptors (never blobs); scrubbed committed trace (~120KB → 2.5KB); folded into history.

## Next
- Phase 1 core: `api/main.py` (`POST /compile` + static) + `scripts/assemble_overpass.py`, Costa Rica PDF path first.
