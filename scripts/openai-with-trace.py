import os
import json
import time
from pathlib import Path
from openai import OpenAI

# Project layout: <root>/scripts/openai-with-trace.py, <root>/.env, <root>/telemetry/
ROOT_DIR = Path(__file__).resolve().parent.parent
TRACE_FILE = ROOT_DIR / "telemetry" / "muse_ember_traces.jsonl"
ENV_FILE = ROOT_DIR / ".env"


def _parse_dotenv_file(path):
    """Parse KEY=val and KEY: val lines (ignores comments/blanks)."""
    values = {}
    try:
        text = Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return values
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        # support both KEY=val and KEY: val (root .env uses "muse-ember-hackathon: <key>")
        key = None
        val = None
        for delim in ("=", ":"):
            if delim in line:
                k, _, v = line.partition(delim)
                k = k.strip().strip("'\"")
                if k and all(c.isalnum() or c in ("_", "-", ".") for c in k):
                    key, val = k, v.strip()
                    break
        if not key:
            continue
        val = val.strip().strip("'\"")
        values[key] = val
        values[key.lower()] = val
    return values


def _load_api_key():
    # 1) environment wins (CI / shell export)
    for env_key in ("MODEL_API_KEY", "MUSE_EMBER_API_KEY", "MUSE_EMBER_HACKATHON"):
        val = os.environ.get(env_key)
        if val:
            return val
    # 2) root .env: primary key is `muse-ember-hackathon: <key>`
    dotenv_vals = _parse_dotenv_file(ENV_FILE)
    for dot_key in ("muse-ember-hackathon", "muse_ember_hackathon", "MODEL_API_KEY"):
        if dotenv_vals.get(dot_key):
            return dotenv_vals[dot_key]
        if dotenv_vals.get(dot_key.lower()):
            return dotenv_vals[dot_key.lower()]
    return None


client = OpenAI(
    base_url="https://api.meta.ai/v1",
    api_key=_load_api_key() or os.environ.get("MODEL_API_KEY"),
)

# Muse Ember pricing per 1M tokens, tiered by context length.
# Source: user-provided table (Nov 25, 2026).
#   Context length              | below 200k tokens | above 200k tokens
#   Input                       | $0.10             | $0.30
#   Cached input                | $0.004            | $0.012
#   Output                      | $0.50             | $1.50
CONTEXT_TIER_THRESHOLD = 200_000
PRICING_BELOW_200K = {
    "input_per_m": 0.10,    # $0.10 / 1M input tokens
    "cached_input_per_m": 0.004,  # $0.004 / 1M cached input tokens
    "output_per_m": 0.50,  # $0.50 / 1M output tokens
}
PRICING_ABOVE_200K = {
    "input_per_m": 0.30,    # $0.30 / 1M input tokens
    "cached_input_per_m": 0.012,  # $0.012 / 1M cached input tokens
    "output_per_m": 1.50,  # $1.50 / 1M output tokens
}


def get_pricing(context_tokens):
    """Return (tier_name, pricing dict) based on context length."""
    if (context_tokens or 0) > CONTEXT_TIER_THRESHOLD:
        return ("above_200k", PRICING_ABOVE_200K)
    return ("below_200k", PRICING_BELOW_200K)


def _get_cached_prompt_tokens(usage):
    """Best-effort extraction of cached input tokens from OpenAI usage."""
    if usage is None:
        return 0
    details = getattr(usage, "prompt_tokens_details", None)
    if details is None and isinstance(usage, dict):
        details = usage.get("prompt_tokens_details")
    if details is None:
        return 0
    if isinstance(details, dict):
        return details.get("cached_tokens", 0) or 0
    return getattr(details, "cached_tokens", 0) or 0


def _get_usage_value(usage, key, default=0):
    if usage is None:
        return default
    if isinstance(usage, dict):
        return usage.get(key, default) or default
    return getattr(usage, key, default) or default


def calculate_cost(prompt_tokens, completion_tokens, cached_tokens=0, context_tokens=None):
    """Calculate dollar cost using tiered pricing."""
    if context_tokens is None:
        context_tokens = prompt_tokens
    tier_name, rates = get_pricing(context_tokens)
    uncached_input = max((prompt_tokens or 0) - (cached_tokens or 0), 0)
    cost = (
        (uncached_input / 1_000_000 * rates["input_per_m"])
        + ((cached_tokens or 0) / 1_000_000 * rates["cached_input_per_m"])
        + ((completion_tokens or 0) / 1_000_000 * rates["output_per_m"])
    )
    return tier_name, rates, cost


def _summarize_messages(messages):
    """Replace non-text content parts with small descriptors.

    File/image/audio parts (base64 payloads) are NEVER written to the trace:
    store {filename, bytes, mime} instead. Keeps telemetry lean and private.
    """
    import base64

    def _summarize_part(part):
        if not isinstance(part, dict):
            return part
        ptype = part.get("type")
        if ptype in ("file", "image_url", "input_audio"):
            payload = part.get("file") or part.get("image_url") or part.get("input_audio") or {}
            data = payload.get("file_data") or payload.get("url") or payload.get("data") or ""
            size = 0
            mime = ""
            if isinstance(data, str) and "," in data and ";base64" in data.split(",")[0]:
                header, b64 = data.split(",", 1)
                mime = header.split(";")[0].split(":")[-1]
                try:
                    size = len(base64.b64decode(b64, validate=False))
                except Exception:
                    size = len(b64)
            elif isinstance(data, str):
                size = len(data)
            return {
                "type": ptype,
                "filename": payload.get("filename"),
                "mime": mime or None,
                "bytes": size,
                "omitted": True,
            }
        return part

    out = []
    for m in messages:
        if isinstance(m, dict) and isinstance(m.get("content"), list):
            m = dict(m)
            m["content"] = [_summarize_part(pt) for pt in m["content"]]
        out.append(m)
    return out


def call_muse_ember_with_trace(messages, tools=None, tool_choice=None, response_format=None, temperature=0, reasoning_effort=None):
    payload = {
        "model": "muse-ember-1.0",
        "messages": messages,
    }
    if tools:
        payload["tools"] = tools
    if tool_choice:
        payload["tool_choice"] = tool_choice
    if response_format:
        payload["response_format"] = response_format
    if temperature is not None:
        payload["temperature"] = temperature
    if reasoning_effort:
        payload["reasoning_effort"] = reasoning_effort

    t_call = time.time()
    response = client.chat.completions.create(**payload)
    latency_ms = int((time.time() - t_call) * 1000)

    # Extract token metrics
    usage = getattr(response, "usage", None)
    prompt_tokens = _get_usage_value(usage, "prompt_tokens", 0)
    completion_tokens = _get_usage_value(usage, "completion_tokens", 0)
    total_tokens = _get_usage_value(
        usage, "total_tokens", (prompt_tokens or 0) + (completion_tokens or 0)
    )
    cached_tokens = _get_cached_prompt_tokens(usage)

    # Context length determines the pricing tier (prompt/context tokens).
    # Fall back to total_tokens if prompt_tokens is missing.
    context_tokens = prompt_tokens if prompt_tokens else total_tokens
    tier_name, rates, cost = calculate_cost(
        prompt_tokens, completion_tokens, cached_tokens, context_tokens
    )

    # Construct trace record
    trace_record = {
        "timestamp": time.time(),
        "call_id": response.id,
        "model": response.model,
        "input_messages": _summarize_messages(messages),
        "output_message": response.choices[0].message.to_dict(),
        "usage": {
            "prompt_tokens": prompt_tokens,
            "cached_input_tokens": cached_tokens,
            "uncached_input_tokens": max(prompt_tokens - cached_tokens, 0),
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "context_tokens": context_tokens,
            "pricing_tier": tier_name,
            "rates_per_m": rates,
            "estimated_cost_usd": round(cost, 6),
            "latency_ms": latency_ms,
        },
    }

    TRACE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(TRACE_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(trace_record) + "\n")

    return response
