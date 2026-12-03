# Finna — zero-bloat travel itinerary compiler

> Muse Ember Hackathon entry (Cerebral Valley, Nov 23 – Dec 2, 2026). Solo, open-source, built on Muse Ember for under $10.
> **Scale result:** 100 trips compiled for $0.32 total ($0.0032 per trip), 100/100 schema-conformant. Total traced spend for the whole build: about $1.06 of the $10 budget.

**Demo video (2:43):** [https://youtu.be/nWqUpcaYgQM](https://youtu.be/nWqUpcaYgQM)

**Finna is a zero-bloat travel itinerary compiler that transforms freeform, conversational trip narratives into structured, chronologically sequenced OpenStreetMap Overpass queries and GeoJSON layers.** By using Muse Ember as a single-shot extraction and canonicalization engine, it discards conversational chatter to isolate routes, transit modes, and POIs, turning messy memories into interactive spatial map features for fractions of a cent per trip.

Example input (messy memory): *"Our September Poland trip was three nights in Warsaw, then we took a train to Lodz for a night for the murals nad the Manufaktura shopping center which was a bit of a letdown as it was like a US shopping center, then we proceeded to Ponzan for two nights, and then on to Warclaw for three nights where we enjoyed hunting the dwarves and ended in Krakow for three nights before flying home to DC."*

Finna output: chronologically sequenced stays (Warsaw 3n → Łódź 1n → Poznań 2n → Wrocław 3n → Kraków 3n), train legs between each, POIs (Łódź murals, Manufaktura, Wrocław dwarves) canonicalized from typos — as strict, validated Overpass queries + GeoJSON filters.

## *How this was built.

The code in this repository was written with Muse Spark 1.3 (Contributor mode) in the DeepSeek harness, and in Kiro IDE with the model setting on Auto. The project was designed so that every Muse Ember API call on the information-processing side (extraction, the optional disambiguation step, and the benchmarks) stays within the $10 Muse Ember budget. Each call is traced in `telemetry/muse_ember_traces.jsonl`, and the whole build used about $1.06 across 485 traced calls.


## Who this is for

Mapping a trip today means entering it stop by stop. The trip itself already exists as text: a chat thread with a travel companion, a forum post, a booking confirmation, or a travel agent's PDF quote. Finna lets people paste that in and get a sequenced, mappable itinerary back, for a fraction of a cent.

- **Travelers and trip planners** paste what they already have instead of re-keying every stop.
- **Travel agents and group organizers** turn quotes and email threads into a shareable map. The PDF path keeps prices and optional extras out of the map data.
- **Mapping tools** get a clean, validated itinerary to build on, so they don't need their own natural-language parsing.

The second item is the reason for the batch benchmark. A mapping product or agency can run thousands of these at $0.0032 each.

### Where Vegrún fits (existing product, not part of this entry)

[Vegrún](https://vegrún.com) is my existing travel-mapping platform (not open source). It maps journeys across nine transport modes, including routing on water such as rivers and inland waterways. It predates this hackathon and **no Vegrún code is reused here**. All Finna code was written in the Nov 23 – Dec 2 window.

Finna is designed as a front door for Vegrún. A user pastes a messy river cruise itinerary, for example a cruise line's day-by-day PDF or an email thread. Finna parses out the ports and overnight stops in order, plus the shore excursions as named POIs. Vegrún can then draw clear route maps along the rivers, with the excursions marked at their stops, instead of the user entering each stop by hand. The repo already has river cruise fixtures (`examples/douro-cruise.md`, `examples/eastern-europe-cruise.md`) that show this input.

The handoff format is the GeoJSON/GPX export below. The Vegrún integration is future work and is not part of this submission. Finna's own legs are straight lines between city centroids, and water routing is what Vegrún would add.

## Built for the Meta ecosystem
Finna pairs Muse Ember with Meta-backed open geospatial data:
- **One Ember call, several input types.** Text, vendor PDFs, audio narration and screenshots go through the same strict schema in a single turn.
- **Overture Maps Places.** Named venues are looked up in local Overture Maps Places boxes (Overture Maps Foundation, whose founding members include Meta; CDL licence) before any Overpass probe. Ember never produces a coordinate, so the pins come from Overture, GeoNames, OurAirports or OpenStreetMap, each with a provenance badge.
- **Reasoning control per input type.** Reasoning is about 95% of output tokens, so Finna sets effort by task: `FINNA_AUDIO_EFFORT=medium` (same legs and stays, $0.0053 to $0.0018 on the measured narration) and `FINNA_IMAGE_EFFORT=max` for unlabeled map screenshots (`medium` saves about 35% but found Johannesburg 2 of 3 times instead of 3 of 3).
## Muse Ember behaviors we measured
| Behavior | Observed | What Finna does |
|---|---|---|
| Reasoning dominates cost | About 95% of completion tokens are reasoning. | Effort set per input type (above). Bounded disambiguation picks run cheaply, about $0.000148 per call (minimal reasoning). |
| Native PDF tokens | Costa Rica quote (8 pages): 23,699 input tokens native vs 2,628 as extracted text (~9x). | Router sends native PDF when it fits the budget. Batch mode forces local text extraction (~89% fewer input tokens). |
| Tool choice | `tool_choice` accepts only `"auto"`. `"required"` and named tools return HTTP 400. | The prompt makes the tool call the only valid answer. A reply with no tool call counts as no picks. |
| Coordinates | Models can produce plausible but wrong lat/lon pairs. | Ember returns names only. Local gazetteers and Overpass attach coordinates afterward, and `scripts/test_boundary.py` enforces the split. |
## Why Ember

Two hackathon themes, both fit:

- **Cheap Enough to Run on Everything** — Ember is $0.10/1M in, $0.50/1M out below 200k context ($0.30 / $1.50 above; cached input $0.004 / $0.012). One compile costs a fraction of a cent, so thousands of real queries stay in budget.
- **Beyond Text, Under Budget** — messy text, vendor PDFs, itinerary screenshots and spoken narrations go in through one strict schema; validated GeoJSON and GPX come out.

PDF path (efficiency, MEASURED Nov 25): *Finna supports native PDF upload via Ember's document API, but includes a local text extractor that cuts input tokens by ~89% for high-volume batch processing.* Costa Rica quote (90KB, 8pp): extracted text = 2,628 tokens vs native PDF = 23,699 input tokens (~9x). Router sends native when the estimate fits the 150k budget (demo lead showcases the native document path); batch mode forces extracted text.

Technique learnings from Vegrún (no reused code — all Finna code is new work in the Nov 23 → Dec 2 window): schema-enforced tool calling + deterministic validation loops (local spatial parsers + caching) for 100% schema compliance, zero spatial hallucinations, minimal tokens.

## How it works

1. The user pastes a messy trip narrative (typos, chatter, opinions included), or uploads a vendor PDF, an itinerary screenshot, or a spoken narration.
2. A local pre-pass ($0) redacts PII, optionally shifts dates (Private mode), picks native vs extracted-text for PDFs, and shrinks images and audio.
3. Muse Ember makes **one** extraction call: chronologically sequenced stays, transit legs, POIs, budget terms, and discarded chatter, in a strict schema with no coordinates. Identical inputs are served from a content-hash cache at $0.
4. Deterministic local code assembles the Overpass QL and validates it before anything is probed or drawn. Invalid output never reaches the map.
5. Optional, off by default: when a place name matches several towns, one extra small Ember call picks among local candidates (see [bounded disambiguation](#optional-bounded-disambiguation-tool-calling-off-by-default)).
6. Local resolvers and Overpass attach coordinates, each with a provenance badge. The result draws on the map and downloads as GeoJSON or GPX.
7. One FastAPI service (`localhost:8000`) serves both the API and the static MapLibre page: no Flask, no second port, no CORS. Every Ember call is traced with tokens and dollars.

## Exports: GeoJSON and GPX (deterministic, $0, no Ember)
Exports are the last step of the **renderer**, not the Ember core. Ember never sees or produces a coordinate. Coordinates come from local lookups (curated centroids, OurAirports, city data, Overture boxes) or validated Overpass probes, and they are attached after Ember has returned its itinerary JSON. Keeping coordinates out of Ember removes coordinate hallucination as a failure mode.

Every point carries a **provenance badge** (`exact`, `area`, `centroid`, `fallback`) plus its source, so a downstream tool can tell a confirmed venue from an approximate city pin.

| Format | Produced by | What it contains |
|---|---|---|
| **GeoJSON** | `scripts/build_geojson.py`, `POST /geojson` | Stays (Point, with nights, address, note), POIs (Point), legs (LineString, with transport mode). Each feature has `seq` for chronological order and provenance properties. |
| **GPX 1.1** | `scripts/build_gpx.py`, `POST /gpx` | Stays as `<wpt>` (sym Lodging), POIs as `<wpt>` (sym Flag), each leg as a two-point `<rte>` with the transport mode in `<type>`. Provenance goes in `<desc>`. |

GPX is deliberately conservative about precision. There are **no `<trk>` elements**, because legs are straight lines between city centroids, not recorded or routed paths. The GPX metadata says so. Routing apps can use the waypoints and route endpoints and compute real paths themselves.

```bash
.venv/bin/python scripts/build_gpx.py demo/poland.geojson poland.gpx
.venv/bin/python scripts/test_gpx.py   # GeoJSON -> GPX -> parse round trip, $0
```
`scripts/test_gpx.py` checks that waypoint and route counts match the GeoJSON features, that coordinates and chronological order survive, that each leg keeps its mode, that no `<trk>` is emitted, and that special characters are XML-escaped. It runs against both committed demos (Poland, Costa Rica).

Both formats download from the web UI (**Download GeoJSON** / **Download GPX** buttons). `POST /gpx` accepts a FeatureCollection and returns `finna-trip.gpx`; the builder also runs from the CLI as shown above.

### System diagram

The Ember core (understanding) is the entry; the renderer (pins) is deterministic and swappable. The boundary is enforced by `scripts/test_boundary.py` — see [docs/ember-core.md](docs/ember-core.md).

```mermaid
flowchart TD
    subgraph IN["Input"]
        T["messy text<br/>typos, chatter, opinions"]
        P["vendor PDF<br/>quotes, bookings"]
        IMG["screenshot<br/>PNG, JPEG, WebP"]
        AUD["spoken narration<br/>MP3, WAV, M4A, more"]
    end
    subgraph CORE["Ember core — the hackathon entry"]
        S["sanitize (local, $0)<br/>redact PII, Private-mode dates"]
        R{"PDF router<br/>native or extracted?"}
        MP["media prep (local, $0)<br/>shrink image, trim audio silence"]
        C{"cache hit?"}
        E["Muse Ember<br/>ONE extraction call<br/>temp 0, json_object<br/>effort set per input type"]
        J["strict itinerary JSON<br/>stays, legs, named POIs, budget_terms<br/>no coordinates"]
        D["optional: disambiguate<br/>Muse Ember, 1 extra tool call<br/>picks candidate ids, never coordinates"]
    end
    subgraph RENDER["Deterministic renderer — $0, no tokens"]
        A["assemble QL<br/>templates only, Ember never writes syntax"]
        PR["resolve + probe<br/>curated, airports, cities, GeoNames,<br/>Overture venues, then Overpass"]
        G["GeoJSON + provenance badges<br/>exact, area, centroid, fallback"]
        X["export<br/>GeoJSON, GPX 1.1"]
        M["MapLibre map<br/>instant local pins, live upgrades"]
    end
    TEL[("telemetry<br/>tokens, $, cache_hit")]
    T --> S
    P --> R
    R -->|"native, fits tier"| E
    R -->|"extracted text"| S
    IMG --> MP
    AUD --> MP
    MP --> C
    S --> C
    C -->|"hit — $0, no trace"| J
    C -->|"miss — exactly 1 call"| E
    E --> J
    J --> A
    J -.->|"checkbox, off by default"| D
    D -.->|"picks (ids only)"| PR
    A --> PR
    PR --> G
    G --> X
    G --> M
    E -.-> TEL
    D -.-> TEL
```

## Repo layout

```
Finna/
├── README.md
├── .env                          # NOT committed — see Setup (muse-ember-hackathon: <key>)
├── "Muse Ember Hackathon Notes.txt"  # original pitch + background
├── docs/rules/                   # hackathon rules (PDF + searchable .md)
├── api/main.py                   # FastAPI: POST /compile, /probe, /probe-batch, /geojson, /gpx, /disambiguate, /spend + static map
├── web/                          # static MapLibre UI (paste, PDF/screenshot/audio upload, stepper, JSON inspector, GeoJSON/GPX download, disambiguation checkbox, spend bar)
├── scripts/
│   ├── openai-with-trace.py      # Ember wrapper: tiered pricing + telemetry trace (tokens, $, latency_ms)
│   ├── sanitize_input.py         # local PII pre-pass + Private-mode dates (+ optional Presidio names)
│   ├── compile_cache.py          # content-hash cache (hit = $0, no trace)
│   ├── assemble_overpass.py      # deterministic QL templates (Ember never writes syntax)
│   ├── validate_overpass.py      # server-side probes + fallback tiers (exact/area/centroid)
│   ├── geo_lookup.py             # offline resolution: curated → airports → cities → GeoNames cities500 → Overture boxes
│   ├── geonames_data.py          # GeoNames cities500 download + SQLite index (git-ignored cache)
│   ├── fetch_geo_data.py         # one command to fetch/build every non-checked-in lookup
│   ├── test_geonames.py          # lookup-tier checks
│   ├── build_geojson.py          # validated FeatureCollections with provenance
│   ├── ambiguity.py              # opt-in: finds ambiguous stays/POIs + local candidates (keeps coordinates)
│   ├── disambiguate.py           # opt-in: one bounded tool-call pick among candidates (ids only)
│   ├── build_gpx.py              # GeoJSON -> GPX 1.1 (stays/POIs = waypoints, legs = routes)
│   ├── media_prep.py             # shrinks images (1280 px) and audio (mono 16 kHz MP3, pauses removed) before Ember
│   ├── test_images.py            # image submission tests (offline + --live)
│   ├── test_audio.py             # audio submission tests (offline + --live)
│   ├── test_gpx.py               # round-trip check: GeoJSON -> GPX -> parse (counts, order, coords)
│   ├── test_disambiguate.py      # offline checks for the opt-in step, model stubbed (1 call, no coordinates, bad ids dropped)
│   ├── measure_disambiguation.py # live measurement vs two $0 baselines (writes telemetry/disambiguation-last.json)
│   ├── compile_itinerary.py      # thin CLI client for tests
│   ├── score-entry.py            # builds IDE-ready scoring prompt (no API calls)
│   ├── run_batch_benchmark.py    # Scale benchmark (smoke default; --n 100 needs --confirm-full)
│   ├── make_benchmark_corpus.py   # seeded realistic corpus generator (+ seeds/)
│   └── test_boundary.py          # AST check: core never imports the renderer
├── prompts/
│   └── hackathon-scoring-prompt.md  # paste into your IDE to self-score vs. rubric
├── data/                         # centroids.json (curated) + airports/cities (open data) — see data/README.md
├── examples/                     # trip fixtures (text, PDF), plus images/ and audio/ inputs
├── requirements.txt              # every Python dependency (ffmpeg is a separate binary)
├── demo/                         # committed pre-rendered maps (video source + seeded UI demos)
├── docs/                         # ember-core.md (the contract), ember-notes.md, devlog.md, rules/
└── telemetry/
    ├── muse_ember_traces.jsonl   # proof-of-usage trace (tokens, $, latency_ms per call)
    ├── compiles.jsonl            # per-compile history (latency, stages, cache hits, routes)
    ├── benchmark-last.json       # milestone 100-trip results (smoke writes benchmark-smoke.json)
    ├── disambiguation-last.json  # live disambiguation measurement (16 cases, 3 methods)
    └── score-prompt-*.md         # filled scoring prompts (local only, git-ignored)
```

## Optional: bounded disambiguation (tool calling, off by default)
The compile stays single-shot. When the local resolver cannot settle a place alone, `POST /disambiguate` makes **one** extra, small Ember call that picks among candidates the local gazetteer already found. It never produces coordinates, so the "no coordinates from Ember" guarantee holds. When one same-name town is at least 20 times larger than the next (Austin, Texas; St. Louis, Missouri), a free local rule settles it by population and no call is made. Full contract: [docs/ember-core.md](docs/ember-core.md).

| Piece | File |
|---|---|
| Finds ambiguous stays (same-name towns, GeoNames with population and US/CA state) and POIs (near-miss Overture venues); keeps every coordinate locally | `scripts/ambiguity.py` |
| Builds the tool call, validates the reply (offered ids only), refuses to send coordinates | `scripts/disambiguate.py` |
| `POST /disambiguate` returns `{picks, report}`; pass `picks` to `POST /geojson` | `api/main.py` |
| Offline checks with a stubbed model: bounded to 1 call and 8 items, no coordinates sent, bad ids dropped, no-picks output identical | `scripts/test_disambiguate.py` |
| Live measurement | `scripts/measure_disambiguation.py` → `telemetry/disambiguation-last.json` |

Ember is given the traveler's wording and note, every other stop on the trip with its country, every named POI the traveler mentioned, and per candidate its region, population and distance to the nearest other stop. It is never given a coordinate.

Measured (Dec 2, 16 hand-written trips where one stay name is shared by several towns, right answer known, a pick counts as correct within 60 km; 13 have other stops to measure distance from, 3 have a single stop and a named place as the only clue):

| Method | Correct | Cost |
|---|---|---|
| Today's resolver, no step | 1 / 16 | $0 |
| Nearest-to-the-other-stops heuristic, no model | 10 / 16 (0 / 3 when the only clue is a named place) | $0 |
| **Ember tool-call pick** | **15 / 16** (3 / 3 on the named-place cases) | **$0.0024 total, $0.000148 per call** (15,304 in / 1,680 out tokens) |

The one miss was a trip where the right town was not in the candidate list. Ember answered `none` instead of guessing, so that pin kept its normal fallback badge. The pick was correct in every case where the right town was offered, including Lincoln Presidential Library for Springfield (Illinois), Portland Head Light for Portland (Maine) and the Mizzou campus for Columbia (Missouri). On the 168 compiles in the local cache the extractor filled in `country` for 445 of 446 stays, and 20 stays (4.5%) were still ambiguous, mostly same-country duplicates such as San José and Austin, so the step usually has nothing to do.

Caveats, stated plainly: these cases carry no text clue such as "Portland, ME", which favors the free heuristic, and the heuristic alone already beats today's resolver. The model's added value is on cases the distance rule cannot settle (Birmingham, San José above) and on named POIs, where a live batch of 8 Kyoto, Tokyo, Sintra and Denver items picked sensibly and answered `none` for "Shinjuku" (a district) and "Fushimi Inari" (only a sub-shrine offered). That POI run was one call (2,204 in / 442 out) judged by eye, not scored. Ember accepts `tool_choice: "auto"` only (named and `required` fail with HTTP 400), so the prompt makes the tool the only answer and a reply without a tool call counts as no picks.
In the web UI it is the checkbox **Resolve ambiguous places (1 extra Ember call, off by default)**. When checked, the panel lists each decision (`Portland → Portland (ME, US) [5 candidates]`), the extra cost, and whether it came from cache, and picked pins get a "chosen by Ember among local candidates" badge. Example from a live browser run (`docs/ui-disambiguation-check.png`): "two nights in Boston, drove up the coast to Portland, then Bar Harbor". Without the step, Portland resolves to Portland, Tennessee (the largest same-name match the local resolver finds first); with it, one call for $0.000148 picks Portland, Maine.

## Web UI

`.venv/bin/uvicorn api.main:app --port 8000` (or activate the venv first, see Setup) → http://localhost:8000: paste a narrative or upload a vendor PDF, screenshot or audio narration, watch the pipeline stepper (Sanitize → Ember → Probe → Render) track the real request boundaries, inspect the cleaned Ember JSON vs discarded chatter (or open **View input → output** for a side-by-side popup of the original text, screenshot, audio or PDF next to the structured result), and explore sequenced layers with provenance popups (fallback/inferred badges, pin sources). Seeded Poland + Costa Rica demos render instantly from `demo/*.geojson`; live compiles draw local pins first, then upgrade them as server-side Overpass probes (one at a time, cached) return. Download the result as GeoJSON or GPX, and tick **Resolve ambiguous places** to turn on the extra disambiguation call. The spend bar shows this-session and all-time totals against the $10 budget.

### Screenshot and audio input
Upload or paste (Cmd/Ctrl+V) a screenshot, or upload a spoken trip narration. Files are identified by their first bytes (never the filename), shrunk locally, then sent to Muse Ember in one call with the same strict schema. Ember still returns no coordinates, prices go to `budget_terms`, and unspoken or unshown durations get `nights: 0`.

| Input | Accepted | Shrunk to | Why it saves tokens |
|---|---|---|---|
| Image | PNG, JPEG, WebP, up to 8 MB | longest edge 1280 px (JPEG q85 when resized; small screenshots go byte-for-byte) | vision tokens grow with resolution: a 1,280 px image is about 1,300 to 1,500 |
| Audio | MP3, WAV, AIFF/AIFC, M4A, OGG, FLAC, WebM, up to 10 min | mono, 16 kHz, 32 kbps MP3, pauses over 0.7 s removed | audio tokens grow with duration (87 s measured at about 1,000 input tokens at both 24 and 32 kbps), so the savings are silence removal and the 10-minute cap; the smaller file mainly shrinks the request body |

Measured: your 87 s AIFC narration went from 16.7 MB to 316 KB (80.9 s after silence removal, 1,642 input tokens including the system prompt, 3,171 output, $0.0018). A 3200x2400 test image shrank from 408 KB to 97 KB at 1280x960. Five screenshots cost $0.0117 in total at default reasoning.
- **Reasoning is the real token cost.** About 95% of output tokens are reasoning. The same narration cost $0.0053 at default effort and $0.0018 at `medium` with the same legs and stays. Audio therefore defaults to `medium` (`FINNA_AUDIO_EFFORT`). Images default to the full effort (`FINNA_IMAGE_EFFORT=max`) because the hardest screenshot, a map with unlabeled pins, found Johannesburg 3 of 3 times at max and 2 of 3 at medium. Set `FINNA_IMAGE_EFFORT=medium` to save about 35% (`minimal` is about 4x cheaper and missed more). The text path is unchanged so the 100-trip benchmark stays valid.
- **Audio retry.** If Ember replies that no audio arrived (seen once in testing), the API retries once. `audio_route.attempts` records it.
- **Privacy.** Pixels and speech cannot be redacted locally. The UI warns before upload, and traces store only a descriptor, never the media.
- **Needs ffmpeg for audio:** `brew install ffmpeg` (or `apt install ffmpeg`). Without it, only small MP3/WAV files are accepted.
- **Tests:** `python scripts/test_images.py` and `python scripts/test_audio.py` run offline checks at $0. Add `--live` for real Ember calls (`test_audio.py --live` uses `examples/audio/sin-aus-trip-narration.mp3`; `--audio FILE --expect "a,b,c"` runs your own recording). The synthetic narration uses macOS `say`.
## Setup
```bash
cd Finna
uv venv
source .venv/bin/activate
uv pip install -r requirements.txt     # every Python dependency, including Presidio and its spaCy model
brew install ffmpeg                    # only for audio narration input (apt install ffmpeg on Linux)
cp .env.example .env                   # then put your key in .env, never committed:  muse-ember-hackathon: <your-key>
python scripts/fetch_geo_data.py       # one-time, ~14 MB: GeoNames offline gazetteer (also auto-fetched on first use)
uvicorn api.main:app --port 8000       # http://localhost:8000
scripts/serve.sh                       # same, but first stops any Finna server already on :8000 (use after code changes)
```
> `uvicorn: command not found` means the venv is not active. Run `source .venv/bin/activate` first, or call `.venv/bin/uvicorn api.main:app --port 8000` directly.
> Sandboxed macs: if `uv` complains about its cache, run with `UV_CACHE_DIR=/tmp/uv-cache-finna uv venv` / `UV_CACHE_DIR=/tmp/uv-cache-finna uv pip install -r requirements.txt`.
The tracer reads the key in this order: `MODEL_API_KEY` env → `muse-ember-hackathon` in `.env` → `MODEL_API_KEY` in `.env`. It supports both `KEY=value` and `KEY: value` lines.

### Files that are not in the repo, and how to get them
| What | Where it lands | Command |
|---|---|---|
| API key | `.env` | copy `.env.example`, add your key |
| GeoNames cities500 gazetteer | `.finna-cache/geonames/` | `python scripts/fetch_geo_data.py` |
| Rebuilt `airports.json` / `cities.json` (already committed) | `data/` | `python scripts/fetch_geo_data.py --all` |
| Overture venue boxes | `.finna-cache/places/` | automatic per trip, or `python scripts/fetch_geo_data.py --overture "-84.1 9.9"` |
| Overpass probe cache, compile cache | `.finna-cache/` | created by use |
| Screenshot fixtures | `examples/images/*.png` | add your own PNG/JPEG screenshots (git-ignored, third-party content) |
| Audio fixture | `examples/audio/` (checked in, 316 KB MP3) | `test_audio.py` also synthesizes one with macOS `say`; pass your own with `--audio FILE` |
| Benchmark corpus variants | `data/benchmark_corpus/` | `python scripts/make_benchmark_corpus.py` (already committed) |

Run the checks: `python scripts/test_boundary.py`, `python scripts/test_gpx.py`, `python scripts/test_disambiguate.py`, `python scripts/test_geonames.py`, `python scripts/test_images.py` (add `--live` for the 5 real Ember calls, about $0.012), `python scripts/test_audio.py` (add `--live`, under a cent).
Geographic data sources and licences: [data/README.md](data/README.md).
## Usage

```python
import importlib.util
from pathlib import Path
spec = importlib.util.spec_from_file_location(
    "tracer", Path("scripts/openai-with-trace.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
resp = mod.call_muse_ember_with_trace([
    {"role": "user", "content": "drinking water + bike repair within 500m of this route"}
])
```

Simpler — run the helper directly (from `Finna/`):

```bash
python3 scripts/score-entry.py --stdout   # preview filled scoring prompt
python3 scripts/score-entry.py            # write telemetry/score-prompt-<stamp>.md for IDE pasting
```

Costs append to `telemetry/muse_ember_traces.jsonl` with tier, rates, and `estimated_cost_usd` per call. Budget: **$10 max** (Nov 23 – Dec 2). Context pricing:

| Context | Input /1M | Cached /1M | Output /1M |
|---|---|---|---|
| ≤ 200k | $0.10 | $0.004 | $0.50 |
| > 200k | $0.30 | $0.012 | $1.50 |

## Self-scoring (IDE, no Ember spend)

1. `python3 scripts/score-entry.py` → `telemetry/score-prompt-<stamp>.md`
2. Paste that file into your IDE model.
3. You get: weighted total /100 (Impact 30 / Tooling 25 / Depth 20 / Demo 25), compliance gates, prize fit (Best Frontier Build $2,500 / Scale the Real World $2,500), top-3 fixes.

Rubric source: `docs/rules/Details – Muse Ember Hackathon – Cerebral Valley.md`.

## Submission checklist

- [x] Public repo (this one)
- [x] Demo video (hackathon-only work, clearly attributed): [youtu.be/nWqUpcaYgQM](https://youtu.be/nWqUpcaYgQM)
- [x] Project description
- [x] Prompt/token trace: screenshot of the Usage page ([docs/usage-page-nov23-dec2.png](docs/usage-page-nov23-dec2.png), Nov 23 – Dec 2, Muse Ember filter) + `telemetry/muse_ember_traces.jsonl`
- [x] Spend ≤ $10, new work only, no banned-category content

## Cost & timing (measured, live Ember calls)
Final tally for the whole build (every traced call in `telemetry/muse_ember_traces.jsonl`, Nov 25 – Dec 2): **485 calls, 359,093 input tokens (122,640 of them cached), 2,062,512 output tokens, $1.0554 of the $10 budget.**


Per-example compiles (single-shot extraction, temp 0) and the full batch run. Reproduce any row with `scripts/compile_itinerary.py` / `scripts/run_batch_benchmark.py --n 100 --confirm-full` (full runs refuse without the flag, and abort if they'd breach the $10 budget).

| Input | In / Out tokens | Cost | Latency | Cache |
|---|---|---|---|---|
| Poland narrative (395 chars) | 407 / 8,712 | $0.0044 | 19.3s | miss |
| Poland final (specificity rules) | 473 / 4,520 | $0.0023 | 9.6s | miss |
| Costa Rica vendor PDF, native | 24,014 / 6,743 | $0.0058 | n/a | miss |
| Costa Rica vendor PDF, PII-gated extracted text | 3,003 / 5,301 | $0.0030 | 11.0s | miss |
| Mérida Kayak export (1,857 chars) | 1,094 / 3,391 | $0.0018 | 6.1s | miss |
| Benchmark cold (100 rich blurbs, mean 120 words) | 66,908 / 636,153 | $0.3248 total ($0.0032/trip) | 192s wall | 100/100 ok |
| Benchmark warm (cached) | — | $0 | 0.1s wall (1,195 trips/sec) | 100/100 |

Schema conformance: 100/100 on both the fixtures and the 100-trip batch. Output tokens dominate (Ember reasons heavily) — the unit-economics lever is reasoning, not input size.

## Scale benchmark (measured Nov 26, 100 trips, rich corpus v2)

Corpus: 100 blurbs from 10 hand-written rich seeds x 10 seeded typo/chatter/trim variants (`data/benchmark_corpus/seeds/`, seed 11) — messy narratives, booking exports, airline emails, hotel quotes, forum posts, chat logs, day-by-days, brochures, group threads, bleisure (mean 120 words; two seeds carry clearly-fake PII to exercise redaction). Cold = `force=true` (real Ember spend), warm = cache hits. Concurrency 8, single localhost API worker.

| Metric | Result |
|---|---|
| Itineraries (cold, uncached) | 100/100 ok |
| Wall-clock, cold | 192.3s (concurrency=8) |
| Wall-clock, warm (cached) | 0.1s → 1,195 trips/sec |
| Input tokens, cold | 66,908 |
| Output tokens, cold | 636,153 (Ember reasons heavily — completion dominates) |
| API cost, cold total | $0.3248 |
| Cost per trip | $0.003248 |
| Schema conformance | 100/100 (100%) |
| Median compile latency | 13504 ms |

Probe tiers (live Overpass, midday): Poland 4 area / 1 exact (Manufaktura, country-scoped) / 1 centroid; Costa Rica 2 area / 8 centroid (congestion-driven — the fallback chain held, zero crashes). Raw: `telemetry/benchmark-last.json`.

## Examples

- [`examples/poland-trip.md`](examples/poland-trip.md) — September Poland trip: messy 12-night narrative → sequenced stays, train legs, canonicalized POIs, Overpass QL + GeoJSON.
- [`examples/merida-trip.md`](examples/merida-trip.md) — Mérida / Valladolid Kayak export: 5-night structured bookings → flights, hotel/hostel stays, inferred ground transfers, Overpass QL + GeoJSON.
- [`examples/eastern-europe-cruise.md`](examples/eastern-europe-cruise.md) — Bucharest → Budapest 14-day river cruise: port sequence, optional tours, talks-as-events, Overpass QL + GeoJSON.
- [`examples/douro-cruise.md`](examples/douro-cruise.md) — Lisbon → Porto 11-day Douro cruise (GCT): brochure prose → ship constraints, Salamanca excursion, POIs, Overpass QL + GeoJSON.
- [`examples/costa-rica-quote.md`](examples/costa-rica-quote.md) (+ [`costa-rica-quote.pdf`](examples/costa-rica-quote.pdf)) — Exoticca Costa Rica 8-day quote #24571322: vendor PDF → flights, hotels, included vs. 12 priced optionals, budget terms, Overpass QL + GeoJSON.

## Status
- [x] Compile API: FastAPI single-call extraction, PII sanitizer, deterministic Overpass QL assembly and validation.
- [x] Scale benchmark: 100 trips, $0.0032 per trip, 100/100 schema conformance.
- [x] Inputs: text narratives, vendor PDFs, audio narration, screenshots.
- [x] Exports: GeoJSON and GPX 1.1 with provenance badges.
- [x] Optional bounded disambiguation (tool calling, off by default): 15/16 correct on the measured cases for $0.0024.
- [x] Web UI: static MapLibre page served by FastAPI, with a live spend bar.
- [x] Trace: `telemetry/muse_ember_traces.jsonl` logs every Ember call (about $1.06 of the $10 budget, 485 traced calls).
- [x] Demo video: [youtu.be/nWqUpcaYgQM](https://youtu.be/nWqUpcaYgQM)
- [x] Usage page screenshot: [docs/usage-page-nov23-dec2.png](docs/usage-page-nov23-dec2.png)

Prior work: [Vegrún](https://vegrún.com) — multi-modal mapping platform (Python/Flask, React, MapLibre, PMTiles) that informed Finna's validation-loop design. Finna itself is new hackathon work.

## License

MIT — see [LICENSE](LICENSE). Geographic data: airports from OurAirports (public domain); city coordinates and the offline cities500 index use GeoNames data (https://www.geonames.org, CC BY 4.0); venue lookups use Overture Maps Places (https://overturemaps.org, CDL), extracted on demand and never committed; map data © OpenStreetMap contributors (ODbL) via Overpass and the CARTO basemap. Attribution text and rebuild steps: [data/README.md](data/README.md).

## Privacy (local pre-pass, $0)

`scripts/sanitize_input.py` runs before any Ember call: booking codes, e-ticket numbers, emails, and phone numbers are redacted by default (count report, values never logged). Opt-in **Private mode** shifts absolute travel dates by a random ±7–60 days so real dates never reach the model; the offset is reversed on structured date fields in the output. Paste real itineraries without sending real PII.

Names: regex can't catch person names, so `--presidio` adds an optional [Microsoft Presidio](https://microsoft.github.io/presidio/) `PERSON` pass (installed by `requirements.txt`, including the pinned `en_core_web_sm` wheel, so no `spacy download` is needed, which fails without pip in `uv venv`s). Deliberately optional, not default: Presidio's spaCy models add ~100MB+ and seconds of latency per compile, while travel-domain entities (record locators, e-tickets) are regex-shaped and better handled by the zero-dependency fast path above.
