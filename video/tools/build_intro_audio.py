"""Intro narration from audio/recordings/1_Into_attribution.aifc (mono 48 kHz copy at work/intro-audio/take48.wav).
    ../.venv/bin/python tools/build_intro_audio.py
Edit PICK to swap takes (t1..t6) per sentence; times are Whisper's rough sentence bounds in the source."""
from pathlib import Path
from narration import build

HERE = Path(__file__).resolve().parent.parent
CANDS = {
    "s1": {"t1": (1.82, 9.08), "t3": (44.12, 51.12), "t4": (77.26, 83.48), "t5": (108.1, 114.6), "t6": (135.44, 142.0)},
    "s2": {"t1": (9.64, 12.38), "t3": (51.50, 53.94), "t4": (83.86, 86.18), "t5": (114.8, 117.2), "t6": (142.3, 145.56)},
    "s3": {"t1": (13.58, 21.24), "t3": (55.06, 62.96), "t4": (86.18, 94.40), "t6": (146.76, 153.41)},
    "s4": {"t3": (62.96, 73.46), "t4": (95.14, 105.34)},
}
PICK = {"s1": "t4", "s2": "t4", "s3": "t4", "s4": "t4"}
GAPS = {"s1": 0.35, "s2": 0.45, "s3": 0.45, "s4": 0.0}
build(HERE / "work/intro-audio/take48.wav", HERE / "audio", CANDS, PICK, GAPS, ["s1", "s2", "s3", "s4"], "1_intro-narration", "intro")
