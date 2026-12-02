"""Shrink uploaded images and audio before they reach Muse Ember (local-only, $0).
Token cost follows resolution (images) and duration (audio), not file size, so:
  images: longest edge capped at IMAGE_MAX_EDGE (a ~1280 px image is ~1,300-1,500 tokens per the Meta docs).
  audio : mono, 16 kHz, 32 kbps MP3 with long pauses removed. Measured: 87 s of speech is ~1,100 input tokens
          at both 24 and 32 kbps, so bitrate only shrinks the request body, and silence removal and the
          duration cap are what save tokens.
Never trusts filenames or client MIME types: kinds come from magic bytes, and ffmpeg is told the container
explicitly so it cannot be steered into playlist or network demuxers.
"""
import io
import shutil
import subprocess
import tempfile
from pathlib import Path

IMAGE_MAX_EDGE = 1280
IMAGE_PASSTHROUGH_BYTES = 1_500_000   # small images that already fit the edge cap are sent byte-for-byte
IMAGE_MAX_PIXELS = 50_000_000         # decompression-bomb guard
AUDIO_MAX_SECONDS = 600               # 10 minutes of narration
AUDIO_MAX_INPUT_BYTES = 60_000_000
AUDIO_TARGET_BITRATE = "32k"
AUDIO_PASSTHROUGH_BYTES = 3_000_000   # used only when ffmpeg is missing
FFMPEG_TIMEOUT_S = 90
PREP_VERSION = "m1"                   # bump to invalidate caches when the shrinking rules change

# container kind -> ffmpeg -f demuxer name(s)
AUDIO_DEMUXERS = {
    "mp3": "mp3", "wav": "wav", "aiff": "aiff", "m4a": "mov,mp4,m4a,3gp,3g2,mj2",
    "ogg": "ogg", "flac": "flac", "webm": "matroska,webm",
}


class MediaError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


# ---------------------------------------------------------------- images
def sniff_image(raw):
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if raw[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    return None


def prepare_image(raw, mime):
    """Return (bytes, mime, info). Downscales to IMAGE_MAX_EDGE and re-encodes as JPEG when that is needed or smaller."""
    info = {"src_bytes": len(raw), "src_mime": mime}
    try:
        from PIL import Image, ImageOps
    except ImportError:
        info.update(out_bytes=len(raw), resized=False, note="Pillow not installed; sent as-is")
        return raw, mime, info
    Image.MAX_IMAGE_PIXELS = IMAGE_MAX_PIXELS
    try:
        im = Image.open(io.BytesIO(raw))
        im.load()
    except Exception as e:  # corrupt, truncated, or over the pixel cap
        raise MediaError(422, "could not read image: %s" % str(e)[:120])
    im = ImageOps.exif_transpose(im)
    w, h = im.size
    info.update(src_width=w, src_height=h)
    if max(w, h) <= IMAGE_MAX_EDGE and len(raw) <= IMAGE_PASSTHROUGH_BYTES:
        info.update(out_bytes=len(raw), out_width=w, out_height=h, resized=False)
        return raw, mime, info
    scale = min(1.0, IMAGE_MAX_EDGE / float(max(w, h)))
    if scale < 1.0:
        im = im.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.LANCZOS)
    if im.mode in ("RGBA", "LA", "P"):
        rgba = im.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[3])
        im = bg
    elif im.mode != "RGB":
        im = im.convert("RGB")
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=85, optimize=True)
    out = buf.getvalue()
    if scale >= 1.0 and len(out) >= len(raw):
        info.update(out_bytes=len(raw), out_width=w, out_height=h, resized=False)
        return raw, mime, info
    info.update(out_bytes=len(out), out_width=im.size[0], out_height=im.size[1], resized=scale < 1.0)
    return out, "image/jpeg", info


# ---------------------------------------------------------------- audio
def sniff_audio(raw):
    """Return a container kind from magic bytes, or None."""
    h = raw[:16]
    if h[:3] == b"ID3" or (len(h) > 1 and h[0] == 0xFF and (h[1] & 0xE0) == 0xE0):
        return "mp3"
    if h[:4] == b"RIFF" and h[8:12] == b"WAVE":
        return "wav"
    if h[:4] == b"FORM" and h[8:12] in (b"AIFF", b"AIFC"):
        return "aiff"
    if h[4:8] == b"ftyp":
        return "m4a"
    if h[:4] == b"OggS":
        return "ogg"
    if h[:4] == b"fLaC":
        return "flac"
    if h[:4] == b"\x1aE\xdf\xa3":
        return "webm"
    return None


def ffmpeg_available():
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def _run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, timeout=FFMPEG_TIMEOUT_S, check=False)
    except subprocess.TimeoutExpired:
        raise MediaError(422, "audio processing timed out")


def _probe_seconds(path, kind):
    r = _run(["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-f", AUDIO_DEMUXERS[kind],
              "-show_entries", "format=duration:stream=codec_type", "-of", "default=nw=1", str(path)])
    out = r.stdout.decode("utf-8", "replace")
    if r.returncode != 0 or "codec_type=audio" not in out:
        raise MediaError(422, "no readable audio track in this file")
    for line in out.splitlines():
        if line.startswith("duration="):
            try:
                return float(line.split("=", 1)[1])
            except ValueError:
                pass
    raise MediaError(422, "could not determine audio duration")


def prepare_audio(raw, kind):
    """Return (mp3_bytes, 'mp3', info). Mono 16 kHz 32 kbps, pauses over ~0.7 s removed, <= AUDIO_MAX_SECONDS."""
    if len(raw) > AUDIO_MAX_INPUT_BYTES:
        raise MediaError(413, "audio larger than %d MB" % (AUDIO_MAX_INPUT_BYTES // 1_000_000))
    info = {"src_bytes": len(raw), "src_kind": kind}
    if not ffmpeg_available():
        if kind in ("mp3", "wav") and len(raw) <= AUDIO_PASSTHROUGH_BYTES:
            info.update(out_bytes=len(raw), converted=False, note="ffmpeg not installed; sent as-is")
            return raw, kind, info
        raise MediaError(501, "ffmpeg is required to prepare this audio (brew install ffmpeg)")
    with tempfile.TemporaryDirectory(prefix="finna-audio-") as td:
        src, dst = Path(td) / "in.bin", Path(td) / "out.mp3"
        src.write_bytes(raw)
        secs = _probe_seconds(src, kind)
        if secs > AUDIO_MAX_SECONDS:
            raise MediaError(413, "audio is %.0f s; the limit is %d s" % (secs, AUDIO_MAX_SECONDS))
        # stop_periods=-1 trims every pause longer than stop_duration; start_periods=1 trims leading silence.
        af = ("silenceremove=start_periods=1:start_threshold=-45dB:stop_periods=-1:"
              "stop_duration=0.7:stop_threshold=-45dB:stop_silence=0.25")
        r = _run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-protocol_whitelist", "file", "-f", AUDIO_DEMUXERS[kind],
                  "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", "-af", af,
                  "-c:a", "libmp3lame", "-b:a", AUDIO_TARGET_BITRATE, "-f", "mp3", str(dst)])
        if r.returncode != 0 or not dst.exists() or dst.stat().st_size < 1000:
            raise MediaError(422, "could not convert audio: %s" % r.stderr.decode("utf-8", "replace")[-160:])
        out = dst.read_bytes()
        out_secs = _probe_seconds(dst, "mp3")
    if out_secs < 1.0:
        raise MediaError(422, "audio is silent or too short")
    info.update(src_seconds=round(secs, 1), out_seconds=round(out_secs, 1), out_bytes=len(out), converted=True)
    return out, "mp3", info
