"""Scale-benchmark narration from audio/recordings/5 Scale Benchmark.aifc (mono 48 kHz copy at work/scale-audio/take48.wav).
    ../.venv/bin/python tools/build_scale_audio.py
Sentences: s1 To prove unit economics at scale... / s2 Finna compiled all 100 diverse trips in 192 seconds... /
s3 Across development... 476 total calls... / s4 That's Finna, zero bloat, deterministic ... compilation powered by Muse Ember.
t1..t4 are the takes (the aborted take at ~93 s is skipped). Edit PICK to swap takes per sentence;
times are Whisper's rough sentence bounds in the source."""
from pathlib import Path
from narration import build

HERE = Path(__file__).resolve().parent.parent
CANDS = {
    "s1": {"t1": (0.0, 7.90), "t2": (49.78, 55.44), "t3": (103.84, 110.40), "t4": (147.30, 153.80)},
    "s2": {"t1": (8.80, 21.36), "t2": (55.44, 67.10), "t3": (110.40, 122.70), "t4": (154.68, 166.38)},
    "s3": {"t1": (22.40, 35.94), "t2": (68.00, 84.14), "t3": (123.50, 138.20), "t4": (166.38, 181.30)},
    "s4": {"t1": (37.62, 48.28), "t2": (84.14, 91.22), "t3": (139.20, 145.42), "t4": (182.26, 188.22)},
}
PICK = {"s1": "t3", "s2": "t4", "s3": "t3", "s4": "t4"}
GAPS = {"s1": 0.4, "s2": 0.4, "s3": 0.45, "s4": 0.0}
build(HERE / "work/scale-audio/take48.wav", HERE / "audio", CANDS, PICK, GAPS, list(CANDS), "5_scale-narration", "scale")
