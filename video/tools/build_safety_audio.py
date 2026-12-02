"""Deterministic-safety narration from audio/recordings/3 Determininstic Saftey.aifc (mono 48 kHz copy at work/safety-audio/take48.wav).
    ../.venv/bin/python tools/build_safety_audio.py
Sentences: s1 Critically, Muse Ember never outputs coordinates / s2 Small models hallucinate lat and long... /
s3 Our deterministic local compiler... / s4 If an obscure venue isn't in OpenStreetMap... nothing fails.
t1 and t2 end s4 with "fails closed"; t3-t5 end with "fails".
Edit PICK to swap takes per sentence; times are Whisper's rough sentence bounds in the source."""
from pathlib import Path
from narration import build

HERE = Path(__file__).resolve().parent.parent
CANDS = {
    "s1": {"t1": (4.06, 7.82), "t2": (44.46, 47.60), "t3": (78.32, 80.80), "t4": (109.54, 112.58), "t5": (141.66, 144.80)},
    "s2": {"t1": (8.78, 16.16), "t2": (47.60, 54.50), "t3": (81.74, 87.94), "t4": (113.06, 119.48), "t5": (145.56, 152.00)},
    "s3": {"t1": (17.04, 23.48), "t2": (55.60, 61.82), "t3": (88.70, 94.64), "t4": (120.22, 126.58), "t5": (152.00, 159.28)},
    "s4": {"t1": (23.48, 39.06), "t2": (62.80, 76.48), "t3": (95.20, 108.14), "t4": (127.16, 140.44), "t5": (159.92, 171.58)},
}
PICK = {s: "t5" for s in CANDS}
GAPS = {"s1": 0.4, "s2": 0.4, "s3": 0.4, "s4": 0.0}
build(HERE / "work/safety-audio/take48.wav", HERE / "audio", CANDS, PICK, GAPS, list(CANDS), "3_safety-narration", "safety")
