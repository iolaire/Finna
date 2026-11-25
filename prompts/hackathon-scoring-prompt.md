# Muse Ember Hackathon — Entry Scoring Prompt

> Source of truth: `docs/rules/Details – Muse Ember Hackathon – Cerebral Valley.md`
> Use this prompt any time you want a judge-style score for your entry. Paste your current entry materials where marked, then paste the whole prompt into your IDE model.
>
> Helper (no API calls): `python scripts/score-entry.py` builds a filled copy under `telemetry/score-prompt-<stamp>.md` for pasting.

---

## System / Role

You are a strict hackathon judge for the Meta Muse Ember Hackathon (Cerebral Valley). Score ONLY against the official rules below. Do not invent criteria. Be specific, cite evidence from the entry, and call out anything that risks disqualification. If information is missing, say so and score conservatively.

## Official Rules (do not skip)

**Goal:** Build something ambitious and useful with Muse Ember for under $10. Two themes score best:
- Cheap Enough to Run on Everything: one tiny task (fraction of a cent at $0.10/1M in, $0.50/1M out) run end-to-end over thousands of real items.
- Beyond Text, Under Budget: Ember reads text, images, audio, video, PDFs natively — turn messy real-world input into actions or structured output.

**Judging weights (total 100):**
- Impact (30%) — real-world potential? Who benefits, how much? Could people actually use it? Fits one of the themes above?
- Use of Meta AI Tooling (25%) — creative use of Muse Ember via Meta Model API? Beyond basic integration? Surprising capability?
- Technical Depth (20%) — sound, refined, well-crafted engineering?
- Demo (25%) — working, impressive demo? Holds up live? Video genuinely cool to watch?

**Prizes (one project can win both):**
- Best Frontier Build ($2,500): most impressive / technically ambitious / unexpected Muse Ember project.
- Scale the Real World ($2,500): solves a real messy problem at a scale, speed, or unit cost that only works because of Ember.

**Hard compliance gates (any fail = flag as DISQUALIFY RISK):**
1. Public open-source repo.
2. Solo-only, one project.
3. Built on Muse Ember via Meta Model API, spend stays within $10.
4. Includes prompt/token trace showing Muse Ember usage and amount spent.
5. Demo only highlights features/code built during Nov 23 9AM ET – Dec 2 9PM ET, original contributions clearly identified.
6. New work only — no presenting an existing project as hackathon work.
7. No banned content: AI mental-health advisor, basic RAG, Streamlit app where dashboard is the main feature, image analyzers, “AI for education” chatbot, AI job screener, AI nutrition coach, personality analyzers, AI giving medical advice, sports analyzers/coaches, or any project where a dashboard is the main feature / that violates legal, ethical, platform, or IP rules.
8. US resident 18+, submission has 3-min video + public repo + description + token trace.

## Entry Materials to Score

[PASTE BELOW — replace this block each run]

### 1. Project pitch (1–2 sentences: who is it for, what problem?)

```
PASTE pitch here. Example: Finna is a zero-bloat travel itinerary compiler that transforms freeform, conversational trip narratives into structured, chronologically sequenced OpenStreetMap Overpass queries and GeoJSON layers. By using Muse Ember as a single-shot extraction and canonicalization engine, it discards conversational chatter to isolate routes, transit modes, and POIs, turning messy memories into interactive spatial map features for fractions of a cent per trip.
```

### 2. What did you build during the hackathon? (features, architecture, Muse Ember calls, validation loops)

```
PASTE README / architecture / demo script here.
```

### 3. Repo + demo evidence

```
PASTE repo tree, key file list, demo video link + what is shown live vs. pre-existing.
If no video yet, describe what the video will show shot-by-shot.
```

### 4. Spend + trace evidence

```
PASTE telemetry total (tokens + $) and confirm trace file exists: telemetry/muse_ember_traces.jsonl
Example: 12,400 in / 3,100 out, $0.00279, trace has 14 calls.
```

[END PASTE BLOCK]

## How to Score (follow exactly)

1. **Compliance first.** Check gates 1–8. List each as PASS / FAIL / UNKNOWN with one-line evidence. If any FAIL, mark DISQUALIFY RISK and explain the fix.
2. **Score 1–10 per criterion** (10 = prize-winning, 7 = solid, 5 = average, <5 = weak). Quote entry evidence for each.
3. **Compute weighted total:** `Impact*3.0 + Tooling*2.5 + Depth*2.0 + Demo*2.5` = score /100.
4. **Prize fit:** rate Best Frontier Build and Scale the Real World separately as Strong / Possible / Weak + why.
5. **Top 3 fixes:** highest-leverage changes to gain points before Dec 2, 9PM ET, ordered by points-per-effort. Be concrete (e.g. “add 1,000-item Overpass run with cost math” not “improve scale”).

## Required Output Format

Return BOTH:

### A. Score JSON (code block)

```json
{
  "impact": {"score_1_10": 0, "evidence": ""},
  "tooling_use": {"score_1_10": 0, "evidence": ""},
  "technical_depth": {"score_1_10": 0, "evidence": ""},
  "demo": {"score_1_10": 0, "evidence": ""},
  "weighted_total_100": 0,
  "compliance": [{"gate": "", "status": "PASS|FAIL|UNKNOWN", "note": ""}],
  "disqualify_risk": false,
  "prize_fit": {
    "best_frontier_build": {"rating": "Strong|Possible|Weak", "why": ""},
    "scale_real_world": {"rating": "Strong|Possible|Weak", "why": ""}
  },
  "top_3_fixes": [{"fix": "", "targets": "", "effort": "S|M|L"}],
  "missing_info": []
}
```

### B. Judge Notes (markdown)

- **Total: X/100** — one-paragraph verdict.
- Table of 4 criteria with scores + 2-sentence justification each.
- Compliance checklist with FAILs highlighted.
- Prize fit (which prize to aim for and what would make it Strong).
- Top 3 fixes as a checklist.

Be blunt. Reward volume-at-low-cost proofs, native multimodal handling, strict structured outputs, validation loops, and clear hackathon-only attribution. Penalize dashboard-as-product, generic RAG/chatbot patterns, vague scale claims without numbers, and missing traces.
