"""Oyuncu seçimi - which free AI models may write for the channel?

Free models come and go every few weeks, and nobody looks after this channel. So once a month (and whenever the room could
not write three times in a row) every free model that exists TODAY gets the same small job: write a Short from the same
facts. Code measures the text (ear, unproven facts, format), a judge from another family compares it with a finished video.
The ranking goes to writers.json; room.py takes its writers from there.

    python casting.py            only when it is time
    python casting.py now        always
"""
import datetime
import json
import os
import re
import sys
import time

import requests

import ear
import library
import llm
import room

EVERY_DAYS, MAX_SECONDS, MOST = 28, 2400, 11
NO = re.compile(r"image|tts|audio|live|robotics|computer|embed|veo|lyria|imagen|guard|safeguard|whisper|orpheus|compound|allam|vision|"
                r"-vl|omni|transcribe|research|antigravity|toolcall|coder|code|banana|lite|nano|(?<!ge)mini|-1\.\d*b|-[1-9]b|-1\db|translate|math|rerank", re.I)


def candidates():
    """Every free text model of today, newest and biggest first, known good ones in front."""
    out = []
    key = os.environ.get("GEMINI_API_KEY")
    if key:
        try:
            ms = requests.get("https://generativelanguage.googleapis.com/v1beta/models", params={"pageSize": 200},
                              headers={"x-goog-api-key": key}, timeout=30).json().get("models", [])
            names = [m["name"].split("/")[-1] for m in ms if "generateContent" in (m.get("supportedGenerationMethods") or [])]
            names = [n for n in names if n.startswith("gemini") and not NO.search(n) and not re.match(r"gemini-[12]\.", n)]
            ver = lambda n: float((re.search(r"(\d+(?:\.\d+)?)", n) or [0, 0])[1])  # noqa: E731
            out += [f"gemini:{n}" for n in sorted(names, key=ver, reverse=True)][:7]
        except Exception as e:  # noqa: BLE001
            print("casting: Gemini list:", str(e)[:100])
    if os.environ.get("OPENROUTER_API_KEY"):
        try:
            ms = requests.get("https://openrouter.ai/api/v1/models", timeout=30).json()["data"]
            free = [m for m in ms if m["id"].endswith(":free") and int(m.get("context_length") or 0) >= 60000 and not NO.search(m["id"])]
            free.sort(key=lambda m: -int(m.get("created") or 0))
            out += [f"openrouter:{m['id']}" for m in free][:9]
        except Exception as e:  # noqa: BLE001
            print("casting: OpenRouter list:", str(e)[:100])
    known = [w for w in room.writers() if w in out]
    return list(dict.fromkeys(known + out))


def due(path=None, today=None):
    try:
        with open(path or room.CAST_FILE, encoding="utf-8") as fh:
            d = json.load(fh)
        age = ((today or datetime.date.today()) - datetime.date.fromisoformat(str(d.get("date"))[:10])).days
        return age >= EVERY_DAYS or int(d.get("misses") or 0) >= 3
    except (OSError, ValueError, AttributeError):
        return True


def miss(reset=False, by=1):
    """The shift notes when it had no script (or by=3: the best writer no longer exists); three misses in a row bring the next
    audition forward."""
    try:
        with open(room.CAST_FILE, encoding="utf-8") as fh:
            d = json.load(fh)
        assert isinstance(d, dict)
    except (OSError, ValueError, AssertionError):
        return
    n = 0 if reset else int(d.get("misses") or 0) + by
    if n != int(d.get("misses") or 0):
        d["misses"] = n
        with open(room.CAST_FILE, "w", encoding="utf-8") as fh:
            json.dump(d, fh, indent=1)


def points(row):
    """One number per writer: how it sounds, what it invented, how the judge compared it."""
    lead = row.get("exam")
    return round(row["ear"] - 7 * row["unproven"] + (9 * lead if lead is not None else -6), 1)


def audition(who, seed, clock=time.time):
    shorts = library.files("short")
    if not shorts:
        return {}
    ref = library.load(shorts[seed % len(shorts)])
    facts = [x.strip().rstrip(".") + "." for f in ref["facts"] for x in re.split(r"(?<=[a-z0-9)])\. (?=[A-Z])|; ", f) if len(x.split()) > 3]
    pick = {"topic": ref["topic"], "brand": ref["brand"], "wiki": ref["wiki"], "facts": facts, "source_text": " ".join(facts), "funny": []}
    rows, start = {}, clock()
    for mid in who:
        if clock() - start > MAX_SECONDS or sum("points" in r for r in rows.values()) >= MOST:
            break
        room._dead.discard(mid)
        t = clock()
        d = room.draft(pick, "short", ref["name"], mid, seed + 1)
        if not d:
            rows[mid] = {"error": "no usable script"}
            continue
        d.update(name=ref["name"], brand=ref["brand"], topic=ref["topic"])
        row = {"ear": round(ear.score(room.scenes_of(d))), "unproven": len(room.code_facts(d, pick)), "words": room.words_of(d),
               "seconds": round(clock() - t)}
        row["exam"] = room.exam(d, "short", mid, seed + 2)
        row["points"] = points(row)
        rows[mid] = row
        print("casting:", mid, row)
    return rows


def main(argv=()):
    if "now" not in argv and not due():
        print("casting: not due yet")
        return 0
    if not room.open_today():
        return 0
    old = [w for w in room.writers()]
    rows = audition(candidates(), datetime.date.today().toordinal())
    good = sorted((m for m, r in rows.items() if r.get("points", -99) >= 45), key=lambda m: -rows[m]["points"])
    if len(good) < 2:
        print("casting: too few answers today, the old cast stays:", rows)
        return 0
    # somebody who was only busy today keeps a place behind the new cast
    ranked = good + [w for w in old if w not in good and "points" not in rows.get(w, {})]
    with open(room.CAST_FILE, "w", encoding="utf-8") as fh:
        json.dump({"date": str(datetime.date.today()), "misses": 0, "ranked": ranked[:14], "rows": rows}, fh, indent=1)
    print("casting: new cast:", ", ".join(ranked[:5]))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:  # noqa: BLE001  (an audition must never break the evening run)
        print("casting skipped:", str(e)[:200])
        sys.exit(0)
    finally:
        print("casting: tokens", llm._MODELS.get("usage"))
