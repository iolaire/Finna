"""Multimodal narration from audio/recordings/4 Multimodal.aifc (mono 48 kHz copy at work/multimodal-audio/take48.wav).
    ../.venv/bin/python tools/build_multimodal_audio.py
Sentences: s1 Finna is multimodal because Muse Ember is multimodal / s2 It handles audio narrations, screenshots, PDFs /
s3 On this eight-page Costa Rica quote, our smart router... / s4 We can export the final trip to GeoJSON or GPX.
Edit PICK to swap takes per sentence; times are Whisper's rough sentence bounds in the source."""
from pathlib import Path
from narration import build

HERE = Path(__file__).resolve().parent.parent
CANDS = {
    "s1": {"t1": (4.56, 8.60), "t2": (43.76, 47.72), "t3": (81.40, 85.26), "t4": (116.44, 119.62), "t5": (147.88, 151.30)},
    "s2": {"t1": (8.88, 14.10), "t2": (47.72, 52.90), "t3": (85.42, 90.52), "t4": (119.74, 124.58), "t5": (151.30, 156.72)},
    "s3": {"t1": (14.62, 33.42), "t2": (53.26, 70.50), "t3": (90.94, 105.52), "t4": (124.58, 137.54), "t5": (157.38, 170.90)},
    "s4": {"t1": (34.42, 39.36), "t2": (70.50, 76.18), "t3": (106.08, 112.40), "t4": (138.22, 142.74), "t5": (170.90, 175.82)},
}
PICK = {s: "t5" for s in CANDS}
GAPS = {"s1": 0.4, "s2": 0.4, "s3": 0.45, "s4": 0.0}
build(HERE / "work/multimodal-audio/take48.wav", HERE / "audio", CANDS, PICK, GAPS, list(CANDS), "4_multimodal-narration", "multimodal")
