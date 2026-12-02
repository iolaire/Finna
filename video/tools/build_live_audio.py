"""Live-compile narration from audio/recordings/2 Live Compile.aifc (mono 48 kHz copy at work/live-audio/take48.wav).
    ../.venv/bin/python tools/build_live_audio.py
Sentences: a Now let's look at a real example / b Here's a Travelzoo promotional email... /
c I'll paste it in and compile / d Muse Ember runs as a single-turn structured tool call /
e Notice the pipeline stepper / f It runs a local privacy pre-pass... / g In seconds, Ember discards... /
h That single compile cost just four tenths of a cent.
Edit PICK to swap takes per sentence; times are Whisper's rough sentence bounds in the source."""
from pathlib import Path
from narration import build

HERE = Path(__file__).resolve().parent.parent
CANDS = {
    "a": {"t1": (1.28, 3.36), "t4": (147.31, 149.23), "t5": (185.19, 186.57), "t6": (223.03, 224.41)},
    "b": {"t4": (149.53, 153.83), "t5": (186.85, 190.87), "t6": (224.83, 228.79)},
    "c": {"t2": (53.02, 55.48), "t3": (94.86, 96.92), "t5": (191.33, 192.53), "t6": (229.47, 230.77)},
    "d": {"t1": (15.58, 18.58), "t2": (56.76, 59.62), "t4": (157.69, 160.67), "t5": (193.39, 196.45), "t6": (231.89, 234.85)},
    "e": {"t1": (19.16, 20.66), "t2": (60.34, 61.74), "t3": (101.56, 103.40), "t4": (160.97, 162.37), "t5": (196.97, 198.83), "t6": (235.37, 236.73)},
    "f": {"t1": (21.02, 26.20), "t3": (103.80, 109.27), "t4": (162.73, 167.45), "t5": (199.59, 205.53), "t6": (237.03, 242.83)},
    "g": {"t1": (26.86, 39.92), "t3": (109.93, 119.81), "t4": (168.17, 177.71), "t5": (206.55, 216.45), "t6": (243.59, 253.37)},
    "h": {"t1": (40.60, 43.68), "t4": (178.17, 181.69), "t6": (253.93, 256.65)},
}
PICK = {s: "t6" for s in CANDS}
GAPS = {"a": 0.35, "b": 0.4, "c": 0.45, "d": 0.3, "e": 0.3, "f": 0.35, "g": 0.4, "h": 0.0}
build(HERE / "work/live-audio/take48.wav", HERE / "audio", CANDS, PICK, GAPS, list(CANDS), "2_live-narration", "live")
