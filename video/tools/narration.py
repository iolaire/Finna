"""Shared helpers: cut a clean narration out of a multi-take recording.

Per sentence: pick a take, cut at quiet moments around the sentence boundaries,
shorten long mid-sentence pauses, join with room tone, then loudness-normalize.
Every candidate sentence is also written (to alternates/) so takes can be swapped.
Run with the repo venv, e.g. ../.venv/bin/python tools/build_intro_audio.py
"""
import json
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 48000
FR = int(0.01 * SR)
MAX_PAUSE, KEEP_PAUSE = 0.45, 0.28   # shorten mid-sentence pauses above this (seconds)


def _runs(mask):
    out, start = [], None
    for i, m in enumerate(mask):
        if m and start is None:
            start = i
        if not m and start is not None:
            out.append((start, i)); start = None
    if start is not None:
        out.append((start, len(mask)))
    return out


def _db(x):
    n = len(x) // FR
    return 20 * np.log10(np.sqrt((x[: n * FR].reshape(n, FR) ** 2).mean(1)) + 1e-9)


def build(src, audio_dir, cands, pick, gaps, order, name, section):
    """Write audio/source/<name>.wav|mp3, audio/alternates/<section>/*.wav, audio/source/<name>.manifest.json."""
    src, audio_dir = Path(src), Path(audio_dir)
    out, alt = audio_dir / "source", audio_dir / "alternates" / section
    with wave.open(str(src)) as w:
        assert w.getframerate() == SR and w.getnchannels() == 1
        audio = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768
    db = _db(audio)
    thr = np.percentile(db, 90) - 26
    sil = [(a / 100, b / 100) for a, b in _runs(db < thr) if b - a >= 12]   # >= 120 ms

    def snap_start(a):
        for s, e in sil:
            if e >= a - 0.4:
                return max(s, e - 0.07) if e - s > 0.07 else s
        return a

    def snap_end(b):
        for s, e in sil:
            if s >= b - 0.4:
                if s <= b + 0.7:
                    return min(e, s + 0.14)
                break
        lo, hi = int((b - 0.1) * 100), int((b + 0.3) * 100)
        return (lo + int(np.argmin(db[lo:hi]))) / 100 + 0.03

    def tighten(x):
        d, pieces, pos = _db(x), [], 0
        for a, b in _runs(d < thr):
            if (b - a) * 0.01 > MAX_PAUSE:
                keep = int(KEEP_PAUSE * SR / 2)
                pieces.append(x[pos: a * FR + keep]); pos = b * FR - keep
        pieces.append(x[pos:])
        return np.concatenate(pieces)

    def fade(x, ms=15):
        n = int(SR * ms / 1000); x = x.copy()
        x[:n] *= np.linspace(0, 1, n); x[-n:] *= np.linspace(1, 0, n)
        return x

    def clip(sid, take):
        a, b = cands[sid][take]
        s, e = snap_start(a), snap_end(b)
        return fade(tighten(audio[int(s * SR): int(e * SR)])), (s, e)

    def write(path, x):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp.wav")
        with wave.open(str(tmp), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
        # high-pass rumble, then normalize to -16 LUFS
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af",
                        "highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=7", "-ar", str(SR), str(path)], check=True)
        tmp.unlink()

    q = int(np.argmin(np.convolve(10 ** (db / 20), np.ones(50) / 50, "valid")))   # quietest 0.5 s = room tone
    room = audio[q * FR: q * FR + int(0.5 * SR)]
    gap = lambda sec: np.resize(room, int(sec * SR)) if sec else np.zeros(0, np.float32)

    manifest = {}
    for sid, takes in cands.items():
        for take in takes:
            x, (s, e) = clip(sid, take)
            write(alt / f"{sid}_{take}.wav", x)
            manifest[f"{sid}_{take}"] = {"source_start": round(s, 2), "source_end": round(e, 2), "seconds": round(len(x) / SR, 2)}

    parts = []
    for sid in order:
        x, _ = clip(sid, pick[sid]); parts += [x, gap(gaps.get(sid, 0.4))]
    final = np.concatenate(parts)
    write(out / f"{name}.wav", final)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out / f"{name}.wav"), "-b:a", "192k", str(out / f"{name}.mp3")], check=True)
    (out / f"{name}.manifest.json").write_text(json.dumps({"pick": pick, "clips": manifest}, indent=1))
    print(f"{name}: {len(final) / SR:.1f}s")
