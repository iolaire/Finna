"""Audio submission tests.
Offline ($0, needs ffmpeg): container sniffing, shrinking (size, mono, 16 kHz, silence removal), duration cap, bad input.
Live (Ember spend, under a cent each): a synthetic narration made with macOS `say` (reproducible), plus any file
passed with --audio. Checks schema, expected places, no coordinates from Ember, small token use, GeoJSON + GPX build.
Usage:
    .venv/bin/python scripts/test_audio.py
    .venv/bin/python scripts/test_audio.py --live
    .venv/bin/python scripts/test_audio.py --live --audio ~/Downloads/narration.aifc --expect "singapore,austin,houston"
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from fastapi.testclient import TestClient  # noqa: E402
from api import main as api  # noqa: E402
import build_geojson  # noqa: E402
import build_gpx  # noqa: E402
import media_prep  # noqa: E402

FIXTURE = ROOT / "examples" / "audio" / "sin-aus-trip-narration.mp3"
FIXTURE_EXPECT = ["singapore", "austin", "houston", "tokyo", "washington"]
failed = 0
SAY_TEXT = ("Last spring we spent three nights in Lisbon, then took a train to Porto for two nights, "
            "and finished with a ferry across to Madeira for four nights before flying home.")


def check(cond, msg):
    global failed
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        failed += 1


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", str(s).lower()) if not unicodedata.combining(c)).strip()


def has_coords(obj):
    if isinstance(obj, dict):
        return any(k in obj for k in ("lat", "lon", "lng", "latitude", "longitude", "coordinates")) or any(has_coords(v) for v in obj.values())
    if isinstance(obj, list):
        return any(has_coords(v) for v in obj)
    return False


def ff(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *args], check=True)


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=channels,sample_rate",
                          "-of", "default=nw=1", str(path)], capture_output=True, text=True).stdout
    d = dict(l.split("=", 1) for l in out.split() if "=" in l)
    return float(d.get("duration", 0)), int(d.get("channels", 0)), int(d.get("sample_rate", 0))


def offline(client, tmp):
    check(media_prep.sniff_audio(b"ID3\x04" + b"0" * 20) == "mp3", "sniff MP3 (ID3)")
    check(media_prep.sniff_audio(b"\xff\xfb\x90\x00" + b"0" * 20) == "mp3", "sniff MP3 (frame sync)")
    check(media_prep.sniff_audio(b"RIFF\x00\x00\x00\x00WAVEfmt ") == "wav", "sniff WAV")
    check(media_prep.sniff_audio(b"FORM\x00\x00\x00\x00AIFC") == "aiff", "sniff AIFC")
    check(media_prep.sniff_audio(b"\x00\x00\x00\x20ftypM4A ") == "m4a", "sniff M4A")
    check(media_prep.sniff_audio(b"hello world, not audio") is None, "plain text is not audio")
    if not media_prep.ffmpeg_available():
        print("SKIP conversion checks: ffmpeg/ffprobe not installed")
        return
    # 40 s stereo 48 kHz AIFF: 5 s tone, 30 s silence, 5 s tone
    src = tmp / "tone.aiff"
    ff("-f", "lavfi", "-i", "sine=frequency=440:duration=5", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=30",
       "-f", "lavfi", "-i", "sine=frequency=660:duration=5", "-filter_complex", "[0][1][2]concat=n=3:v=0:a=1,aformat=sample_rates=48000:channel_layouts=stereo",
       "-c:a", "pcm_s16be", str(src))
    raw = src.read_bytes()
    out, fmt, info = media_prep.prepare_audio(raw, "aiff")
    check(fmt == "mp3" and out[:3] in (b"ID3", b"\xff\xfb\x90") or out[:2] == b"\xff\xfb", "output is MP3")
    check(len(out) < len(raw) * 0.05, "size %d KB -> %d KB (%.1f%% of original)" % (len(raw) // 1024, len(out) // 1024, 100.0 * len(out) / len(raw)))
    outp = tmp / "out.mp3"
    outp.write_bytes(out)
    dur, ch, sr = probe(outp)
    check(ch == 1 and sr == 16000, "mono 16 kHz (got %d ch, %d Hz)" % (ch, sr))
    check(dur < 20, "30 s of silence removed: %.0f s -> %.1f s (fewer audio tokens)" % (info["src_seconds"], dur))
    # duration cap
    long_src = tmp / "long.wav"
    ff("-f", "lavfi", "-i", "anullsrc=r=8000:cl=mono:d=%d" % (media_prep.AUDIO_MAX_SECONDS + 60), "-c:a", "pcm_u8", str(long_src))
    try:
        media_prep.prepare_audio(long_src.read_bytes(), "wav")
        check(False, "over-length audio rejected")
    except media_prep.MediaError as e:
        check(e.status == 413, "over-length audio rejected with 413 (%s)" % e.message)
    # corrupt / spoofed
    try:
        media_prep.prepare_audio(b"RIFF\x00\x00\x00\x00WAVE" + b"garbage" * 100, "wav")
        check(False, "spoofed WAV rejected")
    except media_prep.MediaError as e:
        check(e.status == 422, "spoofed WAV header rejected with 422")
    r = client.post("/compile", files={"file": ("notes.mp3", b"just some text, not audio at all", "audio/mpeg")})
    check(r.status_code == 415, "text renamed .mp3 rejected with 415 (got %s)" % r.status_code)
    msgs = [{"role": "user", "content": [{"type": "input_audio", "input_audio": {"data": "QUJD" * 200, "format": "mp3"}}]}]
    summ = json.dumps(api.tracer_mod._summarize_messages(msgs))
    check("QUJDQUJD" not in summ, "trace stores an audio descriptor, never the audio")


def run_live(client, name, data, mime, expect):
    r = client.post("/compile", files={"file": (name, data, mime)})
    check(r.status_code == 200, "%s: HTTP 200 (got %s)" % (name, r.status_code))
    if r.status_code != 200:
        print("   ", r.text[:300])
        return
    b = r.json()
    it = b["itinerary"]
    ar = b["audio_route"]
    check(all(k in it for k in ("trip", "stays", "legs", "pois", "budget_terms", "discarded_chatter")), "%s: schema keys" % name)
    found = {norm(s.get("canonical_city")) for s in it["stays"]}
    for leg in it["legs"]:
        found |= {norm(leg.get("from")), norm(leg.get("to"))}
    found |= {norm(p.get("city")) for p in it["pois"]}
    miss = {norm(e) for e in expect} - found
    check(not miss, "%s: expected places heard (missing %s; got %s)" % (name, sorted(miss), sorted(found)))
    check(not has_coords(it), "%s: Ember emitted no coordinates" % name)
    check(b["usage"]["prompt_tokens"] < 3000, "%s: input tokens %d (%s s of audio, %d KB sent)" % (
        name, b["usage"]["prompt_tokens"], ar.get("out_seconds"), ar["bytes"] // 1024))
    check(b["cost_usd"] < 0.01, "%s: cost $%s < $0.01" % (name, b["cost_usd"]))
    fc, omitted = build_geojson.build({"itinerary": it}, [])
    pts = [f for f in fc["features"] if f["geometry"]["type"] == "Point"]
    check(len(pts) >= 2, "%s: %d map points (omitted %s)" % (name, len(pts), omitted))
    gpx = ET.fromstring(build_gpx.build(fc))
    check(len(gpx.findall("{http://www.topografix.com/GPX/1/1}wpt")) == len(pts), "%s: GPX waypoints match points" % name)
    print("    $%s in/out %s/%s, %s stays, %s legs, effort=%s, attempts=%s, cache_hit=%s" % (
        b["cost_usd"], b["usage"]["prompt_tokens"], b["usage"]["completion_tokens"], len(it["stays"]), len(it["legs"]),
        ar.get("reasoning_effort"), ar.get("attempts"), b["cache_hit"]))


def live(client, tmp, audio, expect):
    if shutil.which("say") and media_prep.ffmpeg_available():
        say = tmp / "say.aiff"
        subprocess.run(["say", "-o", str(say), SAY_TEXT], check=True)
        run_live(client, "say-lisbon-porto-madeira.aiff", say.read_bytes(), "audio/aiff", ["lisbon", "porto", "madeira", "funchal"][:3])
    else:
        print("SKIP synthetic narration: needs macOS `say` and ffmpeg")
    if not audio and FIXTURE.exists():
        audio, expect = str(FIXTURE), FIXTURE_EXPECT
    if audio:
        p = Path(audio).expanduser()
        run_live(client, p.name, p.read_bytes(), "audio/aiff", expect)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="make real Ember calls (under a cent each)")
    ap.add_argument("--audio", help="run this file instead of examples/audio/sin-aus-trip-narration.mp3")
    ap.add_argument("--expect", default="", help="comma-separated places that must be heard in --audio")
    args = ap.parse_args()
    c = TestClient(api.app)
    with tempfile.TemporaryDirectory(prefix="finna-audio-test-") as td:
        tmp = Path(td)
        offline(c, tmp)
        if args.live:
            live(c, tmp, args.audio, [x.strip() for x in args.expect.split(",") if x.strip()])
        else:
            print("(live audio checks skipped; pass --live)")
    print("FAILED: %d" % failed if failed else "ALL PASS")
    sys.exit(1 if failed else 0)
