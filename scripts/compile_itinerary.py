"""Thin CLI client for the Finna compile API. Server must be running:

    .venv/bin/python -m uvicorn api.main:app --port 8000
    .venv/bin/python scripts/compile_itinerary.py --text "..."
    .venv/bin/python scripts/compile_itinerary.py --pdf examples/costa-rica-quote.pdf
"""
import argparse
import json
import sys

API = "http://localhost:8000"


def main():
    ap = argparse.ArgumentParser(description="Finna compile client")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--text", help="Raw itinerary narrative")
    src.add_argument("--file", help="Text file to compile")
    src.add_argument("--pdf", help="PDF file to upload")
    src.add_argument("--image", help="Itinerary screenshot (PNG/JPEG/WebP) to upload")
    ap.add_argument("--force", action="store_true", help="Bypass content-hash cache")
    ap.add_argument("--date-offset", action="store_true", help="Private mode: shift dates")
    ap.add_argument("--presidio", action="store_true", help="Presidio PERSON pass")
    ap.add_argument("--out", help="Save full response JSON here")
    args = ap.parse_args()
    import httpx
    params = {}
    if args.force:
        params["force"] = "true"
    if args.date_offset:
        params["date_offset"] = "true"
    if args.presidio:
        params["presidio"] = "true"
    if args.pdf:
        with open(args.pdf, "rb") as f:
            files = {"file": (args.pdf.split("/")[-1], f, "application/pdf")}
            r = httpx.post(API + "/compile", files=files, params=params, timeout=300.0)
    elif args.image:
        import mimetypes
        with open(args.image, "rb") as f:
            mime = mimetypes.guess_type(args.image)[0] or "image/png"
            files = {"file": (args.image.split("/")[-1], f, mime)}
            r = httpx.post(API + "/compile", files=files, params=params, timeout=300.0)
    else:
        text = args.text
        if args.file:
            with open(args.file, encoding="utf-8") as f:
                text = f.read()
        r = httpx.post(API + "/compile", data={"text": text}, params=params, timeout=300.0)
    print("HTTP", r.status_code)
    try:
        body = r.json()
    except Exception:
        print(r.text[:500])
        sys.exit(1)
    if r.status_code != 200:
        print(json.dumps(body, indent=1)[:2000])
        sys.exit(1)
    it = body.get("itinerary", {})
    trip = it.get("trip", {})
    print("nights:", trip.get("total_nights"), "| stays:", len(it.get("stays", [])), "| pois:", len(it.get("pois", [])))
    print("blocks:", len(body.get("overpass", [])), "| cost: $%s" % body.get("cost_usd"), "| cache_hit:", body.get("cache_hit"))
    print("redactions:", json.dumps(body.get("redactions")), "| offset:", body.get("offset_days"))
    if args.out:
        open(args.out, "w").write(json.dumps(body, indent=1, ensure_ascii=False))
        print("saved:", args.out)


if __name__ == "__main__":
    main()
