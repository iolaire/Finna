"""Master the five narration files so they sit at the same loudness and a similar tone.

    ../.venv/bin/python tools/master_audio.py

Reads audio/source/N_*-narration.wav, writes audio/master/N_*-narration.{wav,mp3}.
1. Tone match: nudge the low end and the 2-6 kHz presence band toward the average of the five
   (capped at +/-2 dB so nothing sounds processed).
2. Loudness match: two-pass linear loudnorm to -16 LUFS integrated, -1.5 dBTP true peak.
Run the build_*_audio.py scripts first when a section changes, then this.
"""
import glob
import json
import subprocess
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent
OUT = HERE / "audio/master"
TARGET_I, TARGET_TP, CAP_DB = -16.0, -1.5, 2.0
files = sorted(glob.glob(str(HERE / "audio/source/[1-5]_*-narration.wav")))


def bands(path):
    with wave.open(path) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768
    fr = int(0.02 * sr); n = len(x) // fr
    db = 20 * np.log10(np.sqrt((x[: n * fr].reshape(n, fr) ** 2).mean(1)) + 1e-9)
    speech = np.concatenate([x[i * fr:(i + 1) * fr] for i in range(n) if db[i] > np.percentile(db, 90) - 12])
    S = np.abs(np.fft.rfft(speech * np.hanning(len(speech)))) ** 2
    F = np.fft.rfftfreq(len(speech), 1 / sr)
    tot = S.sum()
    return {"low": 10 * np.log10(S[F < 200].sum() / tot), "pres": 10 * np.log10(S[(F >= 2000) & (F < 6000)].sum() / tot)}


def measure(path, af=""):
    chain = (af + "," if af else "") + f"loudnorm=I={TARGET_I}:TP={TARGET_TP}:LRA=11:print_format=json"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", chain, "-f", "null", "-"], capture_output=True, text=True)
    return json.JSONDecoder().raw_decode(r.stderr[r.stderr.rindex("{"):])[0]


meas = {f: bands(f) for f in files}
avg = {k: float(np.mean([m[k] for m in meas.values()])) for k in ("low", "pres")}
OUT.mkdir(parents=True, exist_ok=True)
for f in files:
    name = Path(f).name
    g_low = float(np.clip(avg["low"] - meas[f]["low"], -CAP_DB, CAP_DB))
    g_pres = float(np.clip(avg["pres"] - meas[f]["pres"], -CAP_DB, CAP_DB))
    eq = f"lowshelf=f=150:g={g_low:.2f},equalizer=f=3500:t=q:w=0.7:g={g_pres:.2f}"
    m = measure(f, eq)
    ln = (f"loudnorm=I={TARGET_I}:TP={TARGET_TP}:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    wav = OUT / name
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f, "-af", f"{eq},{ln}", "-ar", "48000", str(wav)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-b:a", "192k", str(wav.with_suffix(".mp3"))], check=True)
    print(f"{name:34s} eq low {g_low:+.1f} dB, presence {g_pres:+.1f} dB")
