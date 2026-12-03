"""Build a filled hackathon scoring prompt for pasting into your IDE.

No API calls, no Muse Ember usage — just assembles the prompt.

Usage:
    python scripts/score-entry.py
    python scripts/score-entry.py --notes "Muse Ember Hackathon Notes.txt" --readme README.md --out telemetry/score-prompt.md
    python scripts/score-entry.py --stdout  # print only, don't save
"""
import argparse
import json
from datetime import datetime
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
PROMPT_FILE = ROOT_DIR / "prompts" / "hackathon-scoring-prompt.md"
DEFAULT_NOTES = ROOT_DIR / "Muse Ember Hackathon Notes.txt"
TRACE_FILE = ROOT_DIR / "telemetry" / "muse_ember_traces.jsonl"


def read_text(path, max_chars=12000):
    p = Path(path)
    if not p.is_absolute():
        p = ROOT_DIR / p
    if not p.exists():
        rel = p.relative_to(ROOT_DIR) if p.is_relative_to(ROOT_DIR) else p
        return f"(missing: {rel})"
    text = p.read_text(encoding="utf-8", errors="ignore")
    if len(text) > max_chars:
        text = text[:max_chars] + f"\n...[truncated {len(text) - max_chars} chars]"
    return text


def repo_tree(max_files=120):
    files = []
    for p in sorted(ROOT_DIR.rglob("*")):
        if any(part in (".git", "__pycache__", ".DS_Store", "node_modules", ".venv") for part in p.parts):
            continue
        if p.is_file():
            try:
                rel = p.relative_to(ROOT_DIR)
            except ValueError:
                continue
            files.append(str(rel))
        if len(files) >= max_files:
            break
    return "\n".join(files)


def telemetry_summary():
    if not TRACE_FILE.exists():
        return "No trace yet: telemetry/muse_ember_traces.jsonl not found (0 calls)."
    total_cost = 0.0
    total_in = total_out = 0
    n = 0
    for line in TRACE_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        n += 1
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        u = rec.get("usage", {})
        total_in += u.get("prompt_tokens", 0)
        total_out += u.get("completion_tokens", 0)
        total_cost += u.get("estimated_cost_usd", 0) or 0
    return (
        f"{n} traced call(s) in telemetry/muse_ember_traces.jsonl: "
        f"{total_in:,} input / {total_out:,} output tokens, "
        f"${total_cost:.6f} estimated (budget $10)."
    )


def main():
    ap = argparse.ArgumentParser(description="Build filled scoring prompt for IDE")
    ap.add_argument("--notes", default=str(DEFAULT_NOTES))
    ap.add_argument("--readme", default=None)
    ap.add_argument("--prompt-file", default=str(PROMPT_FILE))
    ap.add_argument("--out", default=None, help="Output file (default telemetry/score-prompt-YYYYMMDD-HHMMSS.md)")
    ap.add_argument("--stdout", action="store_true", help="Print to stdout instead of saving")
    args = ap.parse_args()

    template = read_text(args.prompt_file, max_chars=20000)
    pitch_notes = read_text(args.notes)
    extra = f"\n\n--- EXTRA ({args.readme}) ---\n" + read_text(args.readme) if args.readme else ""
    filled = template.replace(
        "PASTE pitch here. Example: Finna is a zero-bloat travel itinerary compiler that transforms freeform, conversational trip narratives into structured, chronologically sequenced OpenStreetMap Overpass queries and GeoJSON layers. By using Muse Ember as a single-shot extraction and canonicalization engine, it discards conversational chatter to isolate routes, transit modes, and POIs, turning messy memories into interactive spatial map features for fractions of a cent per trip.",
        pitch_notes.strip() or "(no pitch provided)",
    )
    filled += (
        f"\n\n---\n\n# Live Entry Materials (auto-filled {datetime.now(ET).date().isoformat()})\n\n"
        f"### 1. Project pitch/notes\n{pitch_notes}\n\n"
        f"### 2. Extra\n{extra or '(none)'}\n\n"
        f"### 3. Repo tree\n{repo_tree()}\n\n"
        f"### 4. Spend\n{telemetry_summary()}\n"
    )

    if args.stdout:
        print(filled)
        return 0

    if args.out:
        out_path = Path(args.out)
        if not out_path.is_absolute():
            out_path = ROOT_DIR / out_path
    else:
        stamp = datetime.now(ET).strftime("%Y%m%d-%H%M%S")
        out_path = ROOT_DIR / "telemetry" / f"score-prompt-{stamp}.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(filled, encoding="utf-8")
    print(f"Wrote IDE-ready prompt to {out_path.relative_to(ROOT_DIR)}")
    print("Paste it into your IDE model to score.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
