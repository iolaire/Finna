# Ember + Overpass spike notes (Phase 0, Nov 25)

## Ember contract — CONFIRMED live
- Model id: `muse-ember-1.0` (echoed back in response).
- Usage shape: `prompt_tokens`, `completion_tokens`, `total_tokens` +
  `prompt_tokens_details.cached_tokens` (0 on first call) +
  `completion_tokens_details.reasoning_tokens`. Tracer parses all of these.
- Smoke call (14 in / 38 out): $0.00002, tier below_200k. Trace appended to
  `telemetry/muse_ember_traces.jsonl`.
- Reasoning runs hot on completion side (27/38 smoke, 4069/4377 native-PDF
  probe) — budget output tokens accordingly.

## Native PDF — WORKS, token-hungry (measured, n=1)
- Costa Rica quote (90,369 bytes, 8pp) via file content part: ACCEPTED.
- Measured input: **23,699 tokens** vs extracted text **2,628 tokens** (~9x).
- Old estimator (text*1.25+1024 = 4,309) was ~5.5x low. Factor set to 9.0
  from this measurement; bytes//3 fallback (30,123) was closer — kept as is.
- One native call ≈ $0.0046. Extracted-text path ≈ $0.0003. Batch mode MUST
  force extracted text (~89% fewer input tokens).
- Router unchanged: native when estimate fits 150k (demo lead showcases the
  native document path); batch forces extracted text.

## Overpass — parses everywhere, capacity is the enemy (midday ET)
| Block | Result |
|---|---|
| Warszawa attractions | parses (502 capacity, count unconfirmed) |
| Łódź murals + Manufaktura | 60 els via kumi, 10.6s; mechanics validated BUT product decision: generic murals never become pins (specificity rule) — only named Manufaktura maps |
| Poznań attractions | 192 els via .de, 53s |
| Wrocław krasnale/statues | 64 els via .de, 48s |
| Kraków attractions | 359 els via .de, 41s |
| Manufaktura standalone | UNCONFIRMED (both mirrors saturated at probe time) |
- .de 502s are routine at midday; kumi timed out (curl 28) after 2 quick hits.
- Consequences (locked): server-side `POST /probe`, multi-mirror + backoff,
  generous timeouts, centroid fallback as first-class path, video from cached
  `demo/*.geojson`. Re-probe Manufaktura + Warszawa counts off-peak.
- All queries use proper `User-Agent` (required by Overpass operators).

## Decisions out of spike
1. Estimator factor 1.25 -> 9.0 (measured). Revisit after more native calls.
2. Repair loop stays CUT (no parse failures observed anywhere).
3. README numbers replaced with measured values (was: ~20k/~800-1500 est).
