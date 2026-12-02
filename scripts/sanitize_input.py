"""Finna privacy pre-pass — local-only PII redaction + optional date offset.

Runs BEFORE any Ember call ($0, no tokens). Two layers:

1. Redaction (default ON): confirmation/record locators, e-ticket numbers,
   emails, phone numbers → inert placeholders. Report counts, never values.
2. Date offset (OPT-IN, "Private mode"): shifts absolute calendar dates by a
   random ±N days so real travel dates never reach the model. Relative
   durations ("3 nights", "2h layover") are untouched. The offset is stored
   alongside the compile and reversed on structured date fields in Ember's
   JSON output via unshift_dates_in_json().

Usage:
    python scripts/sanitize_input.py --file trip.txt [--date-offset] [--seed 7]
    python scripts/sanitize_input.py --text "Six nights in ..." --date-offset
"""

import argparse
import json
import random
import re
import sys
from datetime import date, timedelta

PLACEHOLDERS = {
    "confirmation": "XXXXXX",
    "eticket": "0000000000000",
    "email": "redacted@example.com",
    "phone": "(555) 000-0000",
}

# Confirmation / record locator only when booking context is nearby
# (avoids false positives on random 6-char tokens).
_LOCATOR_CTX = re.compile(
    r"(confirmation|confirm(?:ation)?\s*(?:no|number|#)?|booking\s*(?:ref(?:erence)?|number|code)|"
    r"record\s*locator|pnr|e-?ticket|reservation\s*(?:no|number|code))",
    re.IGNORECASE,
)
_LOCATOR_CODE = re.compile(r"\b([A-Z0-9]{6}|\d{6,10})\b")

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_PHONE = re.compile(
    r"(?<!\d)(?:\+?\d[\d\s().-]{6,}\d)(?!\d)"
)
_ETICKET = re.compile(r"\b\d{13}\b")

_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10,
    "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_MONTH_NAMES = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]
# "Feb 19", "February 19, 2026", "19 Feb 2026"
_DATE_RE = re.compile(
    r"\b([A-Z][a-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s*(\d{4})(?!-\d))?"
    r"|\b(\d{1,2})\s+([A-Z][a-z]+)(?:,?\s*(\d{4})(?!-\d))?"
    r"|\b(\d{4})-(\d{2})-(\d{2})\b"
    r"|\b(\d{1,2})/(\d{1,2})/(\d{2,4})\b"
)


def redact_pii(text):
    """Redact booking codes, e-tickets, emails, phones. Returns (clean, report)."""
    report = {"confirmations": 0, "etickets": 0, "emails": 0, "phones": 0}

    def _locator_sub(m):
        if re.fullmatch(r"X+|Y+|0+", m.group(1)):  # already a placeholder
            return m.group(0)
        # only redact the code if booking context appears in the prior ~40 chars
        window = m.string[max(0, m.start() - 40):m.start()]
        if _LOCATOR_CTX.search(window):
            report["confirmations"] += 1
            return PLACEHOLDERS["confirmation"]
        return m.group(0)

    text = _LOCATOR_CODE.sub(_locator_sub, text)

    def _eticket_sub(m):
        window = m.string[max(0, m.start() - 40):m.start()]
        if _LOCATOR_CTX.search(window) or "ticket" in window.lower():
            report["etickets"] += 1
            return PLACEHOLDERS["eticket"]
        return m.group(0)

    text = _ETICKET.sub(_eticket_sub, text)
    text, n = _EMAIL.subn(PLACEHOLDERS["email"], text)
    report["emails"] = n
    # phone pass runs after eticket pass so 13-digit tickets aren't eaten
    def _phone_sub(m):
        raw = m.group(0)
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):  # ISO date, not a phone
            return raw
        if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{2,4}", raw):  # slash date, not a phone
            return raw
        digits = re.sub(r"\D", "", raw)
        if len(digits) < 7 or len(digits) > 15:
            return m.group(0)
        if re.fullmatch(r"0+", digits):  # already a placeholder
            return m.group(0)
        report["phones"] += 1
        return PLACEHOLDERS["phone"]

    text = _PHONE.sub(_phone_sub, text)
    return text, report


def _shift_month_day(mon_name, day, year, delta):
    mon = _MONTHS[mon_name.lower()]
    y = int(year) if year else 2026
    try:
        shifted = date(y, mon, int(day)) + timedelta(days=delta)
    except ValueError:
        return None
    out = "%s %d" % (_MONTH_NAMES[shifted.month - 1], shifted.day)
    if year:
        out += ", %d" % shifted.year
    return out


def presidio_person_pass(text):
    """Optional Microsoft Presidio pass for PERSON names (the one entity class
    regex cannot cover). Graceful no-op unless presidio + a spaCy model are
    installed — never a hard dependency:

        pip install presidio-analyzer presidio-anonymizer
        python -m spacy download en_core_web_sm
    """
    try:
        from presidio_analyzer import AnalyzerEngine
        from presidio_anonymizer import AnonymizerEngine
    except ImportError:
        return text, {"presidio_persons": 0, "presidio_status": "not-installed"}
    try:
        from presidio_analyzer.nlp_engine import NlpEngineProvider
        provider = NlpEngineProvider(nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
        })
        analyzer = AnalyzerEngine(nlp_engine=provider.create_engine())
    except Exception as e:
        return text, {"presidio_persons": 0, "presidio_status": "model-missing: " + str(e)[:100]}
    results = analyzer.analyze(text=text, entities=["PERSON"], language="en")
    if not results:
        return text, {"presidio_persons": 0, "presidio_status": "ok"}
    from presidio_anonymizer.entities import OperatorConfig
    anonymized = AnonymizerEngine().anonymize(
        text=text,
        analyzer_results=results,
        operators={"PERSON": OperatorConfig("replace", {"new_value": "[TRAVELER]"})},
    )
    return anonymized.text, {"presidio_persons": len(results), "presidio_status": "ok"}


def shift_dates(text, offset_days):
    """Shift absolute calendar dates by offset_days. Returns (shifted, offset)."""
    def _sub(m):
        if m.group(1):  # "Feb 19[, 2026]"
            if m.group(1).lower() not in _MONTHS:
                return m.group(0)  # capitalized word + number, not a month (e.g. "Booked 6")
            out = _shift_month_day(m.group(1), m.group(2), m.group(3), offset_days)
            return out if out else m.group(0)
        if m.group(4):  # "19 Feb[ 2026]"
            if m.group(5).lower() not in _MONTHS:
                return m.group(0)
            out = _shift_month_day(m.group(5), m.group(4), m.group(6), offset_days)
            if not out:
                return m.group(0)
            parts = out.split()
            return "%s %s" % (parts[1].rstrip(","), parts[0]) + (", " + parts[2] if len(parts) > 2 else "")
        if m.group(7):  # ISO
            try:
                d = date(int(m.group(7)), int(m.group(8)), int(m.group(9))) + timedelta(days=offset_days)
                return d.isoformat()
            except ValueError:
                return m.group(0)
        if m.group(10):  # MM/DD/YYYY
            try:
                mm, dd, yy = int(m.group(10)), int(m.group(11)), int(m.group(12))
                if yy < 100:
                    yy += 2000
                d = date(yy, mm, dd) + timedelta(days=offset_days)
                return "%02d/%02d/%04d" % (d.month, d.day, d.year)
            except ValueError:
                return m.group(0)
        return m.group(0)

    return _DATE_RE.sub(_sub, text), offset_days


_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def unshift_dates_in_json(obj, offset_days):
    """Reverse a date offset on ISO date strings inside Ember's JSON output."""
    if isinstance(obj, dict):
        return {k: unshift_dates_in_json(v, offset_days) for k, v in obj.items()}
    if isinstance(obj, list):
        return [unshift_dates_in_json(v, offset_days) for v in obj]
    if isinstance(obj, str) and _ISO_DATE.match(obj):
        try:
            y, m, d = map(int, obj.split("-"))
            return (date(y, m, d) - timedelta(days=offset_days)).isoformat()
        except ValueError:
            return obj
    return obj


def sanitize(text, date_offset=False, seed=None, presidio=False):
    """Full pre-pass. Returns dict with sanitized text, offset, redaction report."""
    rng = random.Random(seed)
    cleaned, report = redact_pii(text)
    if presidio:
        cleaned, prep = presidio_person_pass(cleaned)
        report.update(prep)
    offset = 0
    if date_offset:
        choices = [d for d in range(-60, 61) if abs(d) >= 7]
        offset = rng.choice(choices)
        cleaned, _ = shift_dates(cleaned, offset)
    return {"sanitized": cleaned, "offset_days": offset, "redactions": report}


def main():
    ap = argparse.ArgumentParser(description="Finna privacy pre-pass (local-only).")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--text", help="Raw itinerary text")
    src.add_argument("--file", help="File containing itinerary text")
    ap.add_argument("--date-offset", action="store_true",
                    help="Opt-in: shift absolute dates by random ±7..60 days")
    ap.add_argument("--seed", type=int, default=None, help="RNG seed (tests)")
    ap.add_argument("--presidio", action="store_true",
                    help="Opt-in: Presidio PERSON-name pass (needs presidio + spacy model)")
    args = ap.parse_args()

    raw = args.text if args.text is not None else open(args.file, encoding="utf-8").read()
    result = sanitize(raw, date_offset=args.date_offset, seed=args.seed, presidio=args.presidio)
    # report goes to stderr so stdout stays pipeable into --text
    print(json.dumps(result["redactions"]) + " offset=%d" % result["offset_days"], file=sys.stderr)
    print(result["sanitized"])


if __name__ == "__main__":
    main()
