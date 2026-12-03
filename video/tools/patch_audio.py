"""Swap single words in the built narrations with re-recorded words (run after build_*_audio.py, before master_audio.py).
    ../.venv/bin/python tools/patch_audio.py
Patches (cut points are inside real silences or at stop-consonant onsets, found with an energy envelope):
  live    "10 transit legs"                -> "8 transit legs"          (replace only the number)
  scale   "deterministic spatula compilation" -> "... spatial ..."      (replace only the middle word)
Each new word is high-passed like the rest, gain-matched to the word it replaces and joined with 8 ms crossfades.
The recordings stay in audio/recordings/ (git-ignored). Originals are backed up to audio/source/orig/ on the first run;
a patched narration is marked in its manifest so a second run does nothing.
"""
import json
import subprocess
import tempfile
import wave
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent.parent
SRC, REC = HERE / "audio/source", HERE / "audio/recordings"
SR = 48000

# name, replacement recording, (new word start, end) in the recording, (cut in, cut out) in the narration, seconds
PATCHES = {
    "2_live-narration": ("8 TRANSIT LEGS.aifc", (0.80, 1.06), (26.25, 26.52), "10 -> 8"),
    "5_scale-narration": ("deterministic spatula compilation.aifc", (5.485, 6.10), (36.385, 37.05), "spatula -> spatial"),
}


def read_wav(p):
    with wave.open(str(p)) as w:
        assert w.getframerate() == SR and w.getnchannels() == 1
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768


def write_wav(p, x):
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def rms(x):
    return float(np.sqrt((x ** 2).mean()) + 1e-9)


def load_recording(name):
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "r.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(REC / name), "-ac", "1", "-ar", str(SR),
                        "-af", "highpass=f=70", str(out)], check=True)
        return read_wav(out)


def main():
    for name, (rec, (ra, rb), (ca, cb), what) in PATCHES.items():
        wav = SRC / f"{name}.wav"
        man = SRC / f"{name}.manifest.json"
        meta = json.loads(man.read_text())
        if what in meta.get("patches", []):
            print(f"{name}: already patched ({what})"); continue
        orig = SRC / "orig"; orig.mkdir(exist_ok=True)
        if not (orig / wav.name).exists():
            (orig / wav.name).write_bytes(wav.read_bytes())
        x = read_wav(wav)
        new = load_recording(rec)[int(ra * SR): int(rb * SR)]
        old = x[int(ca * SR): int(cb * SR)]
        new = new * (rms(old) / rms(new))                     # match the level of the word it replaces
        fade = int(0.008 * SR)
        a, b = int(ca * SR), int(cb * SR)
        left, right = x[:a].copy(), x[b:].copy()
        new[:fade] *= np.linspace(0, 1, fade); new[-fade:] *= np.linspace(1, 0, fade)
        out = np.concatenate([left, new, right])
        write_wav(wav, out)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-b:a", "192k", str(wav.with_suffix(".mp3"))], check=True)
        meta.setdefault("patches", []).append(what)
        man.write_text(json.dumps(meta, indent=1))
        print(f"{name}: {what}; {len(x) / SR:.2f}s -> {len(out) / SR:.2f}s, gain {rms(old) / rms(load_recording(rec)[int(ra * SR): int(rb * SR)]):.2f}x")


if __name__ == "__main__":
    main()
