"""Generate the benchmark corpus (local-only, $0, seeded).

100 blurbs across 10 trip archetypes x 10 seeded variants (typo level,
chatter, date style, trim). No real PII: all names/places are fixture-like
or public cities; no booking codes, no contact info.

Usage: .venv/bin/python scripts/make_benchmark_corpus.py [--n 100] [--seed 11]
"""
import argparse
import random
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "benchmark_corpus"
SEEDS = OUT / "seeds"

BASES = [
    ("rail-poland", "Our September Poland trip was three nights in Warsaw, then we took a train to Lodz for a night for the murals and the Manufaktura shopping center which was a bit of a letdown as it was like a US shopping center, then we proceeded to Poznan for two nights, and then on to Wroclaw for three nights where we enjoyed hunting the dwarves and ended in Krakow for three nights before flying home to DC."),
    ("beach-week", "Flew into San Jose for a night, then three nights in Arenal for the volcano and hot springs, two nights at Jaco Beach for surfing lessons, and a last night in San Jose before flying home."),
    ("city-break", "Long weekend in Lisbon: two nights in Alfama, day trip to Sintra for the palaces, and Pasteis de Belem which lived up to the hype, unlike the overpriced tuk-tuks."),
    ("cruise", "Seven-night cruise from Barcelona with stops in Naples for the pizza, Santorini for the sunset crowds which were intense, Mykonos for one night of beach clubs, then back to Barcelona."),
    ("road-trip", "Drove the Pacific Coast Highway over five days: one night in Monterey for the aquarium, two nights in Big Sur camping under the redwoods, then Santa Barbara for wine tasting before LA."),
    ("ski-trip", "Four nights in Innsbruck for skiing, the funicular up to Seegrube was amazing, day trip to Hallstatt which was crowded but worth it, then the train to Salzburg for two nights of Mozart everything."),
    ("food-tour", "Ate our way through Tokyo for six nights: ramen in Shinjuku, the tuna auction at Toyosu which meant a 4am start, a day trip to Nikko for the shrines, and way too much convenience store egg sandwiches."),
    ("parks-loop", "National parks loop: two nights at the Grand Canyon south rim for sunrise, one night in Page for Antelope Canyon which was unreal, two nights in Zion hiking the Narrows, then home from Vegas."),
    ("island-hop", "Island hopping in Greece: three nights in Naxos for the beaches, ferry to Paros for two nights of sleepy villages, then one chaotic night in Mykonos before flying home from Athens."),
    ("lakes-mountains", "Four nights around Lake Bled for the island church and cream cake, hiked Triglav which destroyed our legs, then two nights in Ljubljana for the castle and riverside dinners."),
]

CHATTER = [
    "Honestly the best part was just wandering with no plan.",
    "The hotel breakfast was fine, nothing to write home about.",
    "Our flight was delayed two hours which threw everything off.",
    "I cannot recommend the overpriced souvenirs near the station.",
    "The weather was perfect the whole time, we got so lucky.",
    "My knee acted up on the stairs but the views were worth it.",
]

TYPO_MAP = {"the": "teh", "and": "nad", "for": "fro", "with": "wit", "nights": "nigths", "train": "trian", "beach": "baech", "museum": "musuem", "cathedral": "cathderal", "market": "makret", "island": "isalnd", "mountain": "moutain"}


def typo_word(w, rng):
    low = w.lower()
    if low in TYPO_MAP and rng.random() < 0.5:
        rep = TYPO_MAP[low]
        return rep.capitalize() if w[0].isupper() else rep
    if len(w) > 5 and rng.random() < 0.12:
        i = rng.randrange(1, len(w) - 2)
        return w[:i] + w[i + 1] + w[i] + w[i + 2:]
    return w


def variant(text, rng, level):
    words = text.split(" ")
    if level >= 1:
        words = [typo_word(w, rng) if rng.random() < 0.09 * level else w for w in words]
    if level >= 1 and rng.random() < 0.7:
        words.insert(rng.randrange(len(words)), rng.choice(CHATTER))
    out = " ".join(words)
    if level >= 2 and rng.random() < 0.5:
        cut = rng.randrange(int(len(out) * 0.6), len(out))
        out = out[:cut].rsplit(" ", 1)[0] + "..."
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=11)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.md"):
        f.unlink()
    seed_files = sorted(SEEDS.glob("*.md"))
    if not seed_files:
        raise SystemExit("no seeds in %s" % SEEDS)
    bases = [(f.stem, f.read_text(encoding="utf-8")) for f in seed_files]
    per = max(1, args.n // len(bases))
    i = 0
    for bi, (slug, base) in enumerate(bases):
        for v in range(per):
            i += 1
            if i > args.n:
                break
            level = rng.choice([0, 1, 1, 2])
            (OUT / ("%03d-%s-v%d.md" % (i, slug, v))).write_text(variant(base, rng, level), encoding="utf-8")
    print("wrote %d blurbs to %s (seed=%d)" % (i, OUT, args.seed))


if __name__ == "__main__":
    main()
