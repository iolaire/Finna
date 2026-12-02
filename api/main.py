"""Finna Part 1 — Compile API (FastAPI, localhost:8000).

POST /compile (text or PDF upload) -> single Ember extraction call
-> deterministic Overpass assembly -> JSON + usage/cost.
Also serves the static MapLibre page (/). No Flask, one service.
"""
import asyncio
import base64
import hashlib
import io
import json
import os
import sys
import time
from pathlib import Path

from fastapi import FastAPI, File, Form, Query, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import ambiguity  # noqa: E402
import assemble_overpass  # noqa: E402
import disambiguate as disambig  # noqa: E402
import compile_cache as cache  # noqa: E402
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location("tracer_mod", str(ROOT / "scripts" / "openai-with-trace.py"))  # noqa: E402
tracer_mod = importlib.util.module_from_spec(_spec)  # noqa: E402
_spec.loader.exec_module(tracer_mod)  # noqa: E402
import media_prep  # noqa: E402
from media_prep import sniff_image, sniff_audio  # noqa: E402,F401
import pdf_input  # noqa: E402
import sanitize_input as sanitizer  # noqa: E402

PROMPT_VERSION = "v1"
MODEL = "muse-ember-1.0"

EXTRACTION_SYSTEM = """You extract travel itineraries into strict JSON. Rules:
- Canonicalize typos to correct spellings (Ponzan->Poznan, keep diacritics where standard).
- stays: chronological seq, input_label (verbatim), canonical_city, country code, nights (integer), optional place (hotel/hostel name as written — airports and transit points are NEVER stays, they belong in legs), optional address (street address verbatim when the source gives one, e.g. check-in lines), optional note (generic mentions like murals/dwarves live here, never as pins).
- legs: seq, from/to canonical cities, mode; if a leg mode is unspecified, continue the last explicit mode ONLY between same-kind endpoints (city-to-city continues rail/ground, airport-to-airport continues flight) — otherwise use ground transfer (inferred -- mode not specified), never invent flights between cities; append " (inferred -- <reason>)" when not explicit in source.
- pois: ONLY specifically named places (e.g. Manufaktura). Generic mentions (murals, dwarves, shopping, churches) are NOT pois — fold them into the stay note instead. A named venue maps to itself only, never its contents (no stores inside a mall, no individual murals). NEVER emit coordinates.
- budget_terms: isolate ALL pricing/commercial/optional-tour mentions here [{label, amount}]. They must NEVER appear in tags or pois.
- discarded_chatter: opinions and filler verbatim.
- Output JSON ONLY, exactly this schema, no markdown fences:
{"trip": {"title": str, "start": str, "end": str, "total_nights": int},
 "stays": [{"seq": int, "input_label": str, "canonical_city": str, "country": str, "nights": int, "place": str, "address": str, "note": str}],
 "legs": [{"seq": int, "from": str, "to": str, "mode": str}],
 "pois": [{"name": str, "city": str, "tags": {}}],
 "budget_terms": [{"label": str, "amount": str}],
 "discarded_chatter": [str]}
"""

IMAGE_MAX_BYTES = 8_000_000
# Reasoning is about 95% of output tokens. Measured: 5 screenshots per set, max $0.0117 | medium $0.0076 | low $0.0052 |
# minimal $0.0028. The hardest screenshot (map with unlabeled pins) found Johannesburg 3 of 3 at max, 2 of 3 at medium and high,
# so images default to max. The narration (87 s) came out the same at minimal, low and medium: $0.0053 at max, $0.0018 at medium.
# Applies to image and audio only; the text path keeps the default so the 100-trip benchmark stays valid.
def _effort(env, default):
    v = os.environ.get(env, default).strip().lower()
    return None if v in ("", "max", "default") else v
IMAGE_EFFORT = _effort("FINNA_IMAGE_EFFORT", "max")
AUDIO_EFFORT = _effort("FINNA_AUDIO_EFFORT", "medium")
AUDIO_PROMPT = (
    "Extract the itinerary from this spoken trip narration into the strict JSON schema. Audio rules: speech is informal, so drop fillers "
    "(uh, um, sort of, repeated words) into discarded_chatter and fix misheard or mispronounced place names to the most plausible real "
    "place given the route. A city where the narrator stayed, ate, toured or attended something is a stay: use the spoken number of "
    "days or nights as nights, otherwise nights 0. Airports, airlines, layovers and transit cities belong in legs only (a layover is "
    "a leg stop, not a stay). Hotels and restaurants named aloud go in place or pois. Cabin class, fares and prices go in budget_terms. "
    "Order everything chronologically as told. Never invent places that were not spoken. Never emit coordinates."
)
IMAGE_PROMPT = (
    "Extract the itinerary from the attached image (a trip map, tour card or itinerary screenshot) into the strict JSON schema. "
    "Image rules: use only what is visible. Do not guess durations: if nights are not shown set nights to 0 (a card that says "
    "'9 days' may set trip.total_nights to 8). Take the visit order from numbering, labels or the route line; if the order is "
    "ambiguous, list stays in the most plausible order and mark each leg mode with ' (inferred -- <reason>)'. Read transport icons "
    "(train, plane, boat, bus) as leg modes. Starred or large labels are start/end cities. Put prices, discounts and operator "
    "codes in budget_terms, never in stays or pois. Small italic labels (landmarks, regions) are pois or stay notes, never stays "
    "unless they are towns. Never emit coordinates."
)
app = FastAPI(title="Finna compile API", version="0.1.0")


def _log_compile(payload, source):
    try:
        u = payload.get("usage", {})
        rec = {
            "timestamp": time.time(),
            "source": source,
            "cache_hit": bool(payload.get("cache_hit")),
            "cost_usd": payload.get("cost_usd", 0),
            "latency_ms": payload.get("latency_ms", 0),
            "stages_ms": payload.get("stages", {}),
            "prompt_tokens": u.get("prompt_tokens", 0),
            "completion_tokens": u.get("completion_tokens", 0),
            "pdf_route": (payload.get("pdf_route") or {}).get("route"),
            "redactions": payload.get("redactions", {}),
        }
        logf = ROOT / "telemetry" / "compiles.jsonl"
        logf.parent.mkdir(parents=True, exist_ok=True)
        with open(logf, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
    except Exception:
        pass

WEB_DIR = ROOT / "web"
DEMO_DIR = ROOT / "demo"


@app.get("/spend")
def spend():
    total = 0.0
    calls = 0
    try:
        import json as _json
        for line in (ROOT / "telemetry" / "muse_ember_traces.jsonl").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                total += float(_json.loads(line)["usage"]["estimated_cost_usd"])
                calls += 1
            except (KeyError, ValueError, TypeError):
                continue
    except FileNotFoundError:
        pass
    lats, hits, compiles = [], 0, 0
    try:
        for line in (ROOT / "telemetry" / "compiles.jsonl").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                r = _json.loads(line)
                compiles += 1
                if r.get("cache_hit"):
                    hits += 1
                elif r.get("latency_ms"):
                    lats.append(r["latency_ms"])
            except (KeyError, ValueError, TypeError):
                continue
    except FileNotFoundError:
        pass
    lats.sort()
    return {"calls": calls, "spent_usd": round(total, 4), "budget_usd": 10.0, "remaining_usd": round(10.0 - total, 4),
            "compiles": compiles, "cache_hits": hits,
            "median_latency_ms": lats[len(lats) // 2] if lats else None}


@app.get("/health")
def health():
    return {"ok": True, "model": MODEL, "prompt_version": PROMPT_VERSION}


def _ember_extract(document_text):
    messages = [
        {"role": "system", "content": EXTRACTION_SYSTEM},
        {"role": "user", "content": document_text},
    ]
    return tracer_mod.call_muse_ember_with_trace(
        messages, response_format={"type": "json_object"}
    )


def _compile_document(raw_text, source, force=False, date_offset=False, use_presidio=False, pdf_route=None):
    t0 = time.time()
    stages = {}
    t_san = time.time()
    clean = sanitizer.sanitize(raw_text, date_offset=date_offset, presidio=use_presidio)
    stages["sanitize_ms"] = int((time.time() - t_san) * 1000)
    key = cache.cache_key_for(
        json.dumps({"input": clean["sanitized"], "source": source}, sort_keys=True),
        prompt_version=PROMPT_VERSION, model=MODEL,
    )
    if not force:
        hit = cache.get_cached(key)
        if isinstance(hit, dict) and "payload" in hit:
            payload = dict(hit["payload"])
            payload["cache_hit"] = True
            payload["latency_ms"] = int((time.time() - t0) * 1000)
            _log_compile(payload, source)
            return payload
    t_em = time.time()
    resp = _ember_extract(clean["sanitized"])
    stages["ember_ms"] = int((time.time() - t_em) * 1000)
    usage = getattr(resp, "usage", None)
    itinerary = json.loads(resp.choices[0].message.content)
    if clean["offset_days"]:
        itinerary = sanitizer.unshift_dates_in_json(itinerary, clean["offset_days"])
    t_as = time.time()
    blocks = assemble_overpass.assemble(itinerary)
    stages["assemble_ms"] = int((time.time() - t_as) * 1000)
    invalid = [b["id"] for b in blocks if assemble_overpass.validate_ql(b["overpass_ql"])]
    if invalid:
        return JSONResponse(status_code=422, content={"error": "assembler rejected blocks", "blocks": invalid})
    pt = int(getattr(usage, "prompt_tokens", 0) or 0)
    ct = int(getattr(usage, "completion_tokens", 0) or 0)
    _tier, _rates, cost = tracer_mod.calculate_cost(pt, ct, 0, pt)
    payload = {
        "itinerary": itinerary,
        "overpass": blocks,
        "usage": {"prompt_tokens": pt, "completion_tokens": ct},
        "cost_usd": round(cost, 6),
        "cache_hit": False,
        "redactions": clean["redactions"],
        "offset_days": clean["offset_days"],
        "pdf_route": pdf_route,
        "stages": stages,
        "latency_ms": int((time.time() - t0) * 1000),
    }
    cache.put_cached(key, payload)
    _log_compile(payload, source)
    return payload


PROBE_SEM = asyncio.Semaphore(1)  # one Overpass probe at a time, process-wide


@app.post("/probe")
async def probe_endpoint(block: dict):
    import validate_overpass as validator
    errs = assemble_overpass.validate_ql(block.get("overpass_ql", ""))
    if errs:
        return {"id": block.get("id"), "tier": "centroid", "fallback": True,
                "fallback_reason": "QL parse: " + "; ".join(errs), "elements": 0}
    hit = validator.places_tier(block) or validator.stay_local_tier(block)
    if hit is not None:
        return hit
    async with PROBE_SEM:
        els, meta = await asyncio.to_thread(validator.probe, block.get("overpass_ql", ""))
    return validator.tier_for(block, els, meta)


@app.post("/probe-batch")
async def probe_batch(request: Request):
    import validate_overpass as validator
    blocks = await request.json()
    async with PROBE_SEM:
        return await asyncio.to_thread(validator.validate_blocks, blocks)


@app.post("/geojson")
async def geojson(payload: dict):
    import build_geojson as builder
    compiled = {"itinerary": payload.get("compiled_itinerary", {})}
    fc, omitted = builder.build(compiled, payload.get("tiers", []), payload.get("picks"))
    if omitted:
        fc["omitted"] = omitted
    return fc


def _disambiguate(itinerary, force=False):
    """Opt-in, bounded: at most ONE extra Ember call for the places the local resolver cannot settle.
    Ember sees ids and labels only. Coordinates stay in `private` and are mapped back locally."""
    t0 = time.time()
    items, private = ambiguity.find(itinerary or {})
    auto = ambiguity.population_picks(itinerary or {})  # free local rule, no model
    report = {"items": len(items), "offered": items, "choices": {}, "invalid": 0, "cache_hit": False,
              "cost_usd": 0.0, "usage": None, "calls": 0, "population_picks": {k: v["label"] for k, v in auto.items()}}
    if not items:
        report["latency_ms"] = int((time.time() - t0) * 1000)
        return {"picks": auto, "report": report}
    key = cache.cache_key_for(json.dumps(items, sort_keys=True, ensure_ascii=False),
                              prompt_version=disambig.PROMPT_VERSION, model=MODEL)
    hit = None if force else cache.get_cached(key)
    if isinstance(hit, dict) and "payload" in hit:
        choices, report["invalid"], report["cache_hit"] = hit["payload"]["choices"], hit["payload"]["invalid"], True
    else:
        out = disambig.run(items, tracer_mod.call_muse_ember_with_trace)
        choices, report["invalid"], report["calls"] = out["choices"], out["invalid"], 1
        usage = getattr(out["response"], "usage", None)
        pt = int(getattr(usage, "prompt_tokens", 0) or 0)
        ct = int(getattr(usage, "completion_tokens", 0) or 0)
        _t, _r, cost = tracer_mod.calculate_cost(pt, ct, 0, pt)
        report["usage"], report["cost_usd"] = {"prompt_tokens": pt, "completion_tokens": ct}, round(cost, 6)
        cache.put_cached(key, {"choices": choices, "invalid": out["invalid"]})
    report["choices"] = choices
    report["latency_ms"] = int((time.time() - t0) * 1000)
    return {"picks": dict(auto, **ambiguity.picks_from_choices(choices, private)), "report": report}
@app.post("/disambiguate")
async def disambiguate_endpoint(payload: dict, force: bool = Query(False)):
    """Body: {"itinerary": <itinerary from /compile>}. Returns {"picks", "report"}; pass `picks` to /geojson."""
    return await asyncio.to_thread(_disambiguate, payload.get("itinerary"), force)
@app.post("/gpx")
async def gpx(fc: dict):
    """GeoJSON FeatureCollection -> GPX 1.1 (local, $0). Stays/POIs = waypoints, legs = routes."""
    import build_gpx
    if fc.get("type") != "FeatureCollection":
        return JSONResponse({"error": "expected a GeoJSON FeatureCollection"}, status_code=400)
    return Response(build_gpx.build(fc), media_type="application/gpx+xml",
                    headers={"Content-Disposition": 'attachment; filename="finna-trip.gpx"'})
@app.post("/compile")
async def compile_endpoint(
    text: str = Form(None),
    file: UploadFile = File(None),
    force: bool = Query(False),
    date_offset: bool = Query(False),
    presidio: bool = Query(False),
):
    if file is not None:
        raw_bytes = await file.read()
        fname = file.filename or "upload.pdf"
        if len(raw_bytes) > media_prep.AUDIO_MAX_INPUT_BYTES:
            return JSONResponse(status_code=413, content={"error": "file too large"})
        img_mime = sniff_image(raw_bytes)
        if img_mime:
            if len(raw_bytes) > IMAGE_MAX_BYTES:
                return JSONResponse(status_code=413, content={"error": "image larger than %d MB" % (IMAGE_MAX_BYTES // 1_000_000)})
            return await asyncio.to_thread(_compile_image, raw_bytes, fname, img_mime, force)
        aud_kind = sniff_audio(raw_bytes)
        if aud_kind and raw_bytes[:5] != b"%PDF-":
            return await asyncio.to_thread(_compile_audio, raw_bytes, fname, aud_kind, force)
        if raw_bytes[:5] != b"%PDF-":
            return JSONResponse(status_code=415, content={"error": "unsupported file: upload a PDF, PNG, JPEG, WebP, MP3, WAV, AIFF, M4A, OGG, FLAC or WebM audio"})
        tmp = ROOT / ".finna-cache" / ("upload-%d.pdf" % int(time.time() * 1000))
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(raw_bytes)
        try:
            decision = pdf_input.choose_pdf_path(tmp)
            route = decision["route"]
            if route == "native_pdf":
                peek, _ = pdf_input.extract_text(tmp)
                _scrubbed, report = sanitizer.redact_pii(peek or "")
                if sum(report.values()):
                    decision["pii_gate"] = {"tripped": True, "counts": report}
                    decision["route"] = "extracted_text"
                    route = "extracted_text"
            if route == "native_pdf" or route == "native_pdf_forced":
                return await asyncio.to_thread(_compile_pdf_native, raw_bytes, fname, force, decision)
            extras = pdf_input.get_pdf_text_for_ember(tmp, decision)
            if extras is None:
                return JSONResponse(status_code=422, content={"error": "no extractable text", "pdf_route": decision})
            return await asyncio.to_thread(_compile_document, extras, "pdf-text", force, date_offset, presidio, decision)
        finally:
            try:
                tmp.unlink()
            except OSError:
                pass
    if not text or not text.strip():
        return JSONResponse(status_code=400, content={"error": "provide text or upload a PDF"})
    return await asyncio.to_thread(_compile_document, text, "text", force, date_offset, presidio)


def _compile_pdf_native(raw_bytes, filename, force, decision):
    key = cache.cache_key_for(
        json.dumps({"input": "pdf-sha:%s" % hashlib.sha256(raw_bytes).hexdigest()}, sort_keys=True),
        prompt_version=PROMPT_VERSION, model=MODEL,
    )
    if not force:
        hit = cache.get_cached(key)
        if isinstance(hit, dict) and "payload" in hit:
            payload = dict(hit["payload"])
            payload["cache_hit"] = True
            return payload
    b64 = base64.b64encode(raw_bytes).decode()
    messages = [
        {"role": "system", "content": EXTRACTION_SYSTEM},
        {"role": "user", "content": [
            {"type": "text", "text": "Extract the itinerary from the attached vendor PDF into the strict JSON schema."},
            {"type": "file", "file": {"filename": filename, "file_data": "data:application/pdf;base64," + b64}},
        ]},
    ]
    t_em = time.time()
    resp = tracer_mod.call_muse_ember_with_trace(
        messages, response_format={"type": "json_object"}
    )
    native_stages = {"ember_ms": int((time.time() - t_em) * 1000), "native_pdf": True}
    itinerary = json.loads(resp.choices[0].message.content)
    blocks = assemble_overpass.assemble(itinerary)
    invalid = [b["id"] for b in blocks if assemble_overpass.validate_ql(b["overpass_ql"])]
    if invalid:
        return JSONResponse(status_code=422, content={"error": "assembler rejected blocks", "blocks": invalid})
    usage = getattr(resp, "usage", None)
    pt = int(getattr(usage, "prompt_tokens", 0) or 0)
    ct = int(getattr(usage, "completion_tokens", 0) or 0)
    _t, _r, cost = tracer_mod.calculate_cost(pt, ct, 0, pt)
    payload = {
        "itinerary": itinerary, "overpass": blocks,
        "usage": {"prompt_tokens": pt, "completion_tokens": ct},
        "cost_usd": round(cost, 6), "cache_hit": False,
        "redactions": {"note": "native PDF path; text redaction skipped"},
        "offset_days": 0,
        "pdf_route": decision,
        "stages": native_stages,
    }
    cache.put_cached(key, payload)
    _log_compile(payload, "pdf-native")
    return payload


def _media_key(raw_bytes, tag, effort):
    return cache.cache_key_for(
        json.dumps({"input": "%s-sha:%s" % (tag, hashlib.sha256(raw_bytes).hexdigest()), "prep": media_prep.PREP_VERSION,
                    "effort": effort}, sort_keys=True),
        prompt_version=PROMPT_VERSION, model=MODEL,
    )
def _media_cache_hit(key, t0, source, force):
    if force:
        return None
    hit = cache.get_cached(key)
    if isinstance(hit, dict) and "payload" in hit:
        payload = dict(hit["payload"])
        payload["cache_hit"] = True
        payload["latency_ms"] = int((time.time() - t0) * 1000)
        _log_compile(payload, source)
        return payload
    return None
def _media_extract(messages, validate_retry, effort):
    """One Ember call; for audio, one retry if the reply is not an itinerary (the model sometimes claims no audio arrived)."""
    t_em = time.time()
    attempts, resp, itinerary = 0, None, None
    pt = ct = 0
    while attempts < (2 if validate_retry else 1):
        attempts += 1
        resp = tracer_mod.call_muse_ember_with_trace(messages, response_format={"type": "json_object"},
                                                     reasoning_effort=effort)
        usage = getattr(resp, "usage", None)
        pt += int(getattr(usage, "prompt_tokens", 0) or 0)
        ct += int(getattr(usage, "completion_tokens", 0) or 0)
        try:
            itinerary = json.loads(resp.choices[0].message.content)
        except (ValueError, TypeError):
            itinerary = None
        if isinstance(itinerary, dict) and isinstance(itinerary.get("stays"), list) and (itinerary["stays"] or itinerary.get("legs")):
            break
    ms = int((time.time() - t_em) * 1000)
    if not isinstance(itinerary, dict) or not isinstance(itinerary.get("stays"), list):
        return None, pt, ct, ms, attempts
    return itinerary, pt, ct, ms, attempts
def _media_finish(itinerary, pt, ct, stages, route_key, route, redaction_note, key, source, t0):
    for k, v in (("legs", []), ("pois", []), ("budget_terms", []), ("discarded_chatter", []), ("trip", {})):
        itinerary.setdefault(k, v)
    blocks = assemble_overpass.assemble(itinerary)
    invalid = [b["id"] for b in blocks if assemble_overpass.validate_ql(b["overpass_ql"])]
    if invalid:
        return JSONResponse(status_code=422, content={"error": "assembler rejected blocks", "blocks": invalid})
    _t, _r, cost = tracer_mod.calculate_cost(pt, ct, 0, pt)
    payload = {
        "itinerary": itinerary, "overpass": blocks,
        "usage": {"prompt_tokens": pt, "completion_tokens": ct},
        "cost_usd": round(cost, 6), "cache_hit": False,
        "redactions": {"note": redaction_note},
        "offset_days": 0, route_key: route, "stages": stages,
        "latency_ms": int((time.time() - t0) * 1000),
    }
    cache.put_cached(key, payload)
    _log_compile(payload, source)
    return payload
def _compile_image(raw_bytes, filename, mime, force):
    """Native image path: one Ember vision call on an image downscaled to media_prep.IMAGE_MAX_EDGE.
    Pixels cannot be redacted locally, so this is reported in `redactions` and the UI warns before upload."""
    t0 = time.time()
    key = _media_key(raw_bytes, "img", IMAGE_EFFORT)
    hit = _media_cache_hit(key, t0, "image", force)
    if hit:
        return hit
    try:
        send_bytes, send_mime, prep = media_prep.prepare_image(raw_bytes, mime)
    except media_prep.MediaError as e:
        return JSONResponse(status_code=e.status, content={"error": e.message})
    route = dict(prep, route="image", mime=send_mime, bytes=len(send_bytes), reasoning_effort=IMAGE_EFFORT or "max")
    b64 = base64.b64encode(send_bytes).decode()
    messages = [
        {"role": "system", "content": EXTRACTION_SYSTEM},
        {"role": "user", "content": [
            {"type": "text", "text": IMAGE_PROMPT},
            {"type": "image_url", "image_url": {"url": "data:%s;base64,%s" % (send_mime, b64)}},
        ]},
    ]
    itinerary, pt, ct, ms, _n = _media_extract(messages, False, IMAGE_EFFORT)
    if itinerary is None:
        return JSONResponse(status_code=422, content={"error": "no itinerary found in image", "image_route": route})
    stages = {"ember_ms": ms, "native_image": True}
    return _media_finish(itinerary, pt, ct, stages, "image_route", route,
                         "image path; pixels are sent as-is, no local redaction", key, "image", t0)
def _compile_audio(raw_bytes, filename, kind, force):
    """Native audio path: shrink locally (mono 16 kHz MP3, pauses removed, <= 10 min), then one Ember call.
    Speech cannot be redacted locally, so this is reported in `redactions` and the UI warns before upload."""
    t0 = time.time()
    key = _media_key(raw_bytes, "aud", AUDIO_EFFORT)
    hit = _media_cache_hit(key, t0, "audio", force)
    if hit:
        return hit
    t_prep = time.time()
    try:
        send_bytes, fmt, prep = media_prep.prepare_audio(raw_bytes, kind)
    except media_prep.MediaError as e:
        return JSONResponse(status_code=e.status, content={"error": e.message})
    prep_ms = int((time.time() - t_prep) * 1000)
    route = dict(prep, route="audio", format=fmt, bytes=len(send_bytes), reasoning_effort=AUDIO_EFFORT or "max")
    b64 = base64.b64encode(send_bytes).decode()
    messages = [
        {"role": "system", "content": EXTRACTION_SYSTEM},
        {"role": "user", "content": [
            {"type": "text", "text": AUDIO_PROMPT},
            {"type": "input_audio", "input_audio": {"data": b64, "format": fmt}},
        ]},
    ]
    itinerary, pt, ct, ms, attempts = _media_extract(messages, True, AUDIO_EFFORT)
    route["attempts"] = attempts
    if itinerary is None or not (itinerary.get("stays") or itinerary.get("legs")):
        return JSONResponse(status_code=422, content={"error": "no itinerary heard in this audio", "audio_route": route})
    stages = {"prep_ms": prep_ms, "ember_ms": ms, "native_audio": True}
    return _media_finish(itinerary, pt, ct, stages, "audio_route", route,
                         "audio path; speech is sent as-is, no local redaction", key, "audio", t0)
# Static mounts LAST: "/" would otherwise swallow API routes.
if DEMO_DIR.exists():
    app.mount("/demo", StaticFiles(directory=str(DEMO_DIR)), name="demo")
if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")
