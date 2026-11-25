"""PDF → Ember routing: token estimate, then native PDF or extracted text.

Policy (agreed): use native PDF when it fits the below-200k price bucket;
otherwise extract text with Python/system tools (cheap path, stays under budget).

No API calls — pure local heuristic. The compile step calls `choose_pdf_path()`
and sends either PDF bytes or extracted text to Ember.

Usage:
    .venv/bin/python scripts/pdf_input.py --pdf examples/costa-rica-quote.pdf
    .venv/bin/python scripts/pdf_input.py --pdf some.pdf --threshold 150000
"""
import argparse
import shutil
import subprocess
from pathlib import Path

# Safety margin under the 200k tier boundary: leaves room for the system
# prompt + extraction JSON output on top of the document itself.
DEFAULT_THRESHOLD = 150_000
TIER_BOUNDARY = 200_000  # must match CONTEXT_TIER_THRESHOLD in openai-with-trace.py
CHARS_PER_TOKEN = 4  # standard English heuristic
NATIVE_OVERHEAD_FACTOR = 9.0  # MEASURED 2026-11-25 (n=1): costa-rica-quote 90KB/8pp text 2,628 tok -> native 23,699 tok input. Revisit with more samples.
NATIVE_OVERHEAD_FLAT = 1024  # fixed PDF-structure overhead, tokens


def estimate_text_tokens(text):
    """Rough token estimate: ~4 chars/token. Good enough for routing."""
    return max(1, len(text) // CHARS_PER_TOKEN)


def extract_text(pdf_path):
    """Best-effort text extraction. Prefers pdftotext, falls back to pypdf."""
    pdf_path = Path(pdf_path)
    # 1) pdftotext (poppler) — fastest, handles most vendor PDFs
    if shutil.which("pdftotext"):
        try:
            r = subprocess.run(
                ["pdftotext", "-layout", str(pdf_path), "-"],
                capture_output=True, timeout=60,
            )
            if r.returncode == 0:
                text = r.stdout.decode("utf-8", errors="ignore")
                if text.strip():
                    return text, "pdftotext"
        except (subprocess.SubprocessError, OSError):
            pass
    # 2) pypdf (pip install pypdf) — pure python fallback
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(pdf_path))
        parts = [(p.extract_text() or "") for p in reader.pages]
        text = "\n".join(parts)
        if text.strip():
            return text, "pypdf"
    except Exception:
        pass
    return "", "none"


def estimate_native_pdf_tokens(pdf_path):
    """Estimate native-PDF input tokens from extracted text + overhead.

    Falls back to file-size heuristic when extraction yields nothing
    (e.g. scanned/image PDFs): bytes // 3 as a conservative upper bound.
    """
    pdf_path = Path(pdf_path)
    text, method = extract_text(pdf_path)
    if text.strip():
        text_tokens = estimate_text_tokens(text)
        native = int(text_tokens * NATIVE_OVERHEAD_FACTOR) + NATIVE_OVERHEAD_FLAT
        return native, text_tokens, method
    size = pdf_path.stat().st_size
    return max(1024, size // 3), 0, "bytes-fallback"


def choose_pdf_path(pdf_path, threshold=DEFAULT_THRESHOLD):
    """Return routing decision dict. No API calls."""
    pdf_path = Path(pdf_path)
    native_tokens, text_tokens, method = estimate_native_pdf_tokens(pdf_path)
    if native_tokens <= threshold:
        return {
            "route": "native_pdf",
            "reason": f"native estimate ~{native_tokens:,} tokens <= {threshold:,} (below {TIER_BOUNDARY:,} tier)",
            "native_tokens_est": native_tokens,
            "text_tokens_est": text_tokens,
            "extract_method": method,
            "threshold": threshold,
        }
    # Over budget for native: use extracted text (truncate if still huge)
    text, _ = extract_text(pdf_path)
    if not text.strip():
        return {
            "route": "native_pdf_forced",
            "reason": "text extraction yielded nothing (likely scanned); native PDF is the only option — expect above-tier pricing",
            "native_tokens_est": native_tokens,
            "text_tokens_est": 0,
            "extract_method": method,
            "threshold": threshold,
        }
    if text_tokens > threshold:
        keep_chars = threshold * CHARS_PER_TOKEN
        return {
            "route": "extracted_text_truncated",
            "reason": f"even extracted text ~{text_tokens:,} tokens > {threshold:,}; truncating to ~{threshold:,} tokens with marker",
            "native_tokens_est": native_tokens,
            "text_tokens_est": text_tokens,
            "extract_method": method,
            "threshold": threshold,
            "truncated": True,
        }
    return {
        "route": "extracted_text",
        "reason": f"native estimate ~{native_tokens:,} tokens > {threshold:,}; extracted text ~{text_tokens:,} tokens fits below {TIER_BOUNDARY:,} tier",
        "native_tokens_est": native_tokens,
        "text_tokens_est": text_tokens,
        "extract_method": method,
        "threshold": threshold,
    }


def get_pdf_text_for_ember(pdf_path, decision=None, threshold=DEFAULT_THRESHOLD):
    """Return extracted text (possibly truncated) for the extracted-text routes."""
    decision = decision or choose_pdf_path(pdf_path, threshold)
    if decision["route"] not in ("extracted_text", "extracted_text_truncated"):
        return None
    text, _ = extract_text(pdf_path)
    if decision.get("truncated"):
        keep = threshold * CHARS_PER_TOKEN
        text = text[:keep] + f"\n\n[TRUNCATED by Finna: kept ~{threshold:,} of ~{decision['text_tokens_est']:,} estimated tokens]"
    return text


def main():
    ap = argparse.ArgumentParser(description="Estimate PDF tokens, choose native vs extracted-text route")
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--threshold", type=int, default=DEFAULT_THRESHOLD)
    args = ap.parse_args()
    d = choose_pdf_path(args.pdf, args.threshold)
    print(f"route: {d['route']}")
    print(f"reason: {d['reason']}")
    print(f"native_tokens_est: {d['native_tokens_est']:,}")
    print(f"text_tokens_est: {d['text_tokens_est']:,}")
    print(f"extract_method: {d['extract_method']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
