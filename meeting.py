"""Toplantı odası - the packaging meeting.

Eight colleagues with different jobs look at the title candidates (and the cover words) of today's video and
vote. One AI call plays all eight (cheap: a few thousand tokens); the counting, the vetoes and the final choice
are done in code, so a confused answer can never pick something odd.

  1 US viewer           would a 25-45 year old American scrolling at night stop for this?
  2 UK/EU viewer        the same for London and Berlin
  3 Curiosity editor    does it open a question the video answers?
  4 Clarity editor      would a 13-year-old understand every word at a glance?
  5 Accuracy officer    does the script really deliver this? (VETO for a promise the script does not keep)
  6 Policy officer      advertiser-friendly, not misleading clickbait? (VETO)
  7 Cover designer      does the cover text add to the title instead of repeating it?
  8 Search analyst      are the brand and the key noun early, so search and suggestions understand it?

Returns the index of the winning title (or the old choice when the meeting cannot decide) and the minutes.
"""
import json
import re

MEMBERS = ["US viewer", "UK/EU viewer", "Curiosity editor", "Clarity editor", "Accuracy officer",
           "Policy officer", "Cover designer", "Search analyst"]
VETO = {"Accuracy officer", "Policy officer"}
MIN_LEAD = 1.0          # a challenger must beat the current choice by this much (average of 8 votes, 1-10)
LESSONS = "lessons.json"

RULES = (
    "You are a PACKAGING MEETING of eight colleagues at a YouTube channel that tells true business stories "
    "(English, US/UK/EU audience). Each colleague scores EVERY title candidate from 1 to 10 for their own job:\n"
    + "\n".join(f"- {m}" for m in [
        "US viewer: would a 25-45 year old American scrolling at night stop and click?",
        "UK/EU viewer: the same for London and Berlin.",
        "Curiosity editor: does it open a clear question that the video answers (without giving the answer)?",
        "Clarity editor: would a 13-year-old understand every word at a glance? No office jargon.",
        "Accuracy officer: does the SCRIPT really deliver what the title promises? Give 1 to any promise the "
        "script does not keep (this is a veto).",
        "Policy officer: advertiser-friendly and NOT misleading clickbait? Give 1 to anything misleading or "
        "shocking for its own sake (this is a veto).",
        "Cover designer: with the cover words shown, does the title add new information instead of repeating "
        "them?",
        "Search analyst: are the brand and the key noun early enough for search and suggestions?"])
    + "\nAnswer ONLY JSON: {\"scores\": {\"<member>\": [score for title 1, score for title 2, ...], ...}, "
      "\"note\": \"one sentence: why the winner wins\"}. Use the member names exactly as written above "
      "(before the colon).\n")


def _lessons(path=None):
    path = path or LESSONS
    try:
        with open(path, encoding="utf-8") as fh:
            items = json.load(fh).get("lessons", [])
        return [str(x) for x in items][-5:]
    except (OSError, ValueError, AttributeError):
        return []


def decide(ask, titles, current=0, script="", cover_words=(), kind="long", lessons_path=None, craft=None):
    """craft: what the code thinks of each title (agents.title_score); it counts a little, so eight polite
    colleagues cannot vote '... into a Global Phenomenon' past a concrete title.
    (winner index, minutes dict). Never raises."""
    titles = [str(t) for t in titles if str(t).strip()]
    current = current if 0 <= current < len(titles) else 0
    minutes = {"members": MEMBERS, "titles": titles, "winner": current, "changed": False, "note": ""}
    if len(titles) < 2 or ask is None:
        minutes["note"] = "tek aday - toplantıya gerek yok"
        return current, minutes
    lessons = _lessons(lessons_path)
    prompt = (RULES + f"\nFORMAT: {'a 60-second Short' if kind == 'short' else 'a 9-minute video'}\n"
              + (f"COVER WORDS: {', '.join(str(c) for c in cover_words if c)}\n" if cover_words else "")
              + ("WHAT OUR OWN NUMBERS TAUGHT US:\n- " + "\n- ".join(lessons) + "\n" if lessons else "")
              + "TITLES:\n" + "\n".join(f"{i + 1}. {t}" for i, t in enumerate(titles))
              + "\n\nSCRIPT (what the video really says):\n" + str(script)[:5000])
    try:
        # ask() needs a check function: without it every meeting from 19 to 22 Dec 2026 failed silently and the
        # room never voted ('toplantı yapılamadı: ask() missing 1 required positional argument')
        res = ask(prompt, lambda d: isinstance(d.get("scores"), dict) and len(d["scores"]) >= 6) or {}
        raw = res.get("scores") or {}
    except (Exception, SystemExit) as e:  # noqa: BLE001
        minutes["note"] = f"toplantı yapılamadı: {str(e)[:60]}"
        return current, minutes
    table = {}
    for name, vals in raw.items():
        key = next((m for m in MEMBERS if m.lower() in str(name).lower()), None)
        if key and isinstance(vals, list) and len(vals) == len(titles):
            try:
                table[key] = [max(1.0, min(10.0, float(v))) for v in vals]
            except (TypeError, ValueError):
                continue
    if len(table) < 6:  # most of the room did not answer properly: keep what we had
        minutes["note"] = f"toplantı eksik ({len(table)}/8 oy) - önceki seçim kaldı"
        return current, minutes
    avg = [sum(table[m][i] for m in table) / len(table) for i in range(len(titles))]
    if craft and len(craft) == len(titles):
        avg = [a + 0.35 * max(-3.0, min(3.0, float(c))) for a, c in zip(avg, craft)]
    vetoed = {i for i in range(len(titles)) for m in VETO if m in table and table[m][i] <= 2}
    minutes.update(scores=table, average=[round(a, 2) for a in avg], vetoed=sorted(vetoed),
                   note=re.sub(r"\s+", " ", str(res.get("note") or ""))[:200])
    allowed = [i for i in range(len(titles)) if i not in vetoed]
    if not allowed:
        minutes["note"] = "bütün başlıklar veto aldı - önceki seçim kaldı"
        return current, minutes
    best = max(allowed, key=lambda i: (avg[i], i == current))
    if current in vetoed or avg[best] >= avg[current] + MIN_LEAD:
        minutes.update(winner=best, changed=best != current)
        return best, minutes
    return current, minutes


def summary(minutes):
    """One Turkish line for the studio report."""
    if "average" not in minutes:
        return minutes.get("note") or "toplantı yapılmadı"
    w = minutes["winner"]
    t = minutes["titles"][w]
    v = len(minutes.get("vetoed") or [])
    return (f"8 kişilik toplantı: '{t[:60]}' ({minutes['average'][w]}/10)"
            + (f", {v} başlık veto edildi" if v else "") + (" - başlık değişti" if minutes.get("changed") else ""))
