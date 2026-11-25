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
import sys
import time
from pathlib import Path

from fastapi import FastAPI, File, Form, Query, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import assemble_overpass  # noqa: E402
import compile_cache as cache  # noqa: E402
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location("tracer_mod", str(ROOT / "scripts" / "openai-with-trace.py"))  # noqa: E402
tracer_mod = importlib.util.module_from_spec(_spec)  # noqa: E402
_spec.loader.exec_module(tracer_mod)  # noqa: E402
import pdf_input  # noqa: E402
import sanitize_input as sanitizer  # noqa: E402

PROMPT_VERSION = "v1"
MODEL = "muse-ember-1.0"

EXTRACTION_SYSTEM = """You extract travel itineraries into strict JSON. Rules:
- Canonicalize typos to correct spellings (Ponzan->Poznan, keep diacritics where standard).
- stays: chronological seq, input_label (verbatim), canonical_city, country code, nights (integer), optional note (generic mentions like murals/dwarves live here, never as pins).
- legs: seq, from/to canonical cities, mode; if a leg mode is unspecified but the trip already uses one transit mode, continue it as inferred; append " (inferred -- <reason>)" when not explicit in source.
- pois: ONLY specifically named places (e.g. Manufaktura). Generic mentions (murals, dwarves, shopping, churches) are NOT pois — fold them into the stay note instead. A named venue maps to itself only, never its contents (no stores inside a mall, no individual murals). NEVER emit coordinates.
- budget_terms: isolate ALL pricing/commercial/optional-tour mentions here [{label, amount}]. They must NEVER appear in tags or pois.
- discarded_chatter: opinions and filler verbatim.
- Output JSON ONLY, exactly this schema, no markdown fences:
{"trip": {"title": str, "start": str, "end": str, "total_nights": int},
 "stays": [{"seq": int, "input_label": str, "canonical_city": str, "country": str, "nights": int, "note": str}],
 "legs": [{"seq": int, "from": str, "to": str, "mode": str}],
 "pois": [{"name": str, "city": str, "tags": {}}],
 "budget_terms": [{"label": str, "amount": str}],
 "discarded_chatter": [str]}
"""

app = FastAPI(title="Finna compile API", version="0.1.0")

WEB_DIR = ROOT / "web"
if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")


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
    clean = sanitizer.sanitize(raw_text, date_offset=date_offset, presidio=use_presidio)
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
            return payload
    resp = _ember_extract(clean["sanitized"])
    usage = getattr(resp, "usage", None)
    itinerary = json.loads(resp.choices[0].message.content)
    if clean["offset_days"]:
        itinerary = sanitizer.unshift_dates_in_json(itinerary, clean["offset_days"])
    blocks = assemble_overpass.assemble(itinerary)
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
        "latency_ms": int((time.time() - t0) * 1000),
    }
    cache.put_cached(key, payload)
    return payload


@app.post("/probe")
async def probe_endpoint(block: dict):
    import validate_overpass as validator
    errs = assemble_overpass.validate_ql(block.get("overpass_ql", ""))
    if errs:
        return {"id": block.get("id"), "tier": "centroid", "fallback": True,
                "fallback_reason": "QL parse: " + "; ".join(errs), "elements": 0}
    els, meta = validator.probe(block.get("overpass_ql", ""))
    return validator.tier_for(block, els, meta)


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
    resp = tracer_mod.call_muse_ember_with_trace(
        messages, response_format={"type": "json_object"}
    )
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
    }
    cache.put_cached(key, payload)
    return payload
