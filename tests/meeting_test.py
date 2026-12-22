"""Packaging meeting (8 colleagues vote, two can veto) and the error analyst (lessons from our own numbers)."""
import datetime
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import analyst  # noqa: E402
import meeting  # noqa: E402

FAILS = []


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)


tmp = tempfile.mkdtemp()
meeting.LESSONS = analyst.LESSONS = os.path.join(tmp, "lessons.json")
analyst.HISTORY = os.path.join(tmp, "history.json")
T = ["How Montgomery Ward's Cost-Cut Became the Rudolph Phenomenon",
     "Montgomery Ward's Free Booklet That Created Rudolph",
     "You Won't Believe What Rudolph Really Was"]


def room(scores, note="clear and true"):
    def ask(prompt, check_fn):  # the REAL signature: a one-argument fake hid a dead meeting room for three days
        room.prompt = prompt
        d = {"scores": scores, "note": note}
        room.accepted = check_fn(d)
        return d
    return ask


all8 = {m: [5, 8, 9] for m in meeting.MEMBERS}
all8["Policy officer"] = [8, 8, 1]  # the clickbait one is vetoed
w, mins = meeting.decide(room(all8), T, 0, "script", ["2.4 MILLION"], "long")
check("the room picks the clearly better title, and a veto beats a high average", w == 1 and 2 in mins["vetoed"])
check("the minutes read well in Turkish", "8 kişilik toplantı" in meeting.summary(mins))

close = {m: [7, 7.5, 7] for m in meeting.MEMBERS}
w, _ = meeting.decide(room(close), T, 0)
check("a small lead does not overturn the current choice", w == 0)

w, mins = meeting.decide(room({"US viewer": [1, 9, 9]}), T, 0)
check("a half-empty room keeps the old choice", w == 0 and "eksik" in mins["note"])


def broken(prompt, check_fn):
    raise SystemExit("All LLM providers failed")


w, mins = meeting.decide(broken, T, 2)
check("the meeting never breaks a video when the AI fails", w == 2)
flat = {m: [8, 8, 8] for m in meeting.MEMBERS}
w, _ = meeting.decide(room(flat), T, 0, craft=[-3, 3, 0])
check("the craft score settles a polite draw", w == 1)
check("one title = no meeting", meeting.decide(room(all8), T[:1], 0)[0] == 0)

# the error analyst: Shorts with a number did far better -> the lesson reaches the meeting
today = datetime.date(2026, 12, 30)
items = []
for i in range(4):
    items.append({"kind": "short", "title": f"Why Nokia Lost {i + 2} Billion", "views": 900 + i, "age_days": 6,
                  "brand": "Nokia", "angle": "THE COLLAPSE: x", "date": "2026-12-20"})
    items.append({"kind": "short", "title": "Why Nokia Lost Its Crown", "views": 200 + i, "age_days": 6,
                  "brand": "Nokia", "angle": "THE COLLAPSE: x", "date": "2026-12-21"})
lines = analyst.weekly(items, today=today)
saved = json.load(open(analyst.LESSONS))["lessons"]
check("the analyst finds what worked in our own numbers",
      any("number in the title" in s for s in saved) and any("Hata analisti" in x for x in lines))
meeting.decide(room(all8), T, 0)
check("its lessons are read out in the meeting", "WHAT OUR OWN NUMBERS TAUGHT US" in room.prompt)
check("too few videos = no made-up lesson", not analyst.packaging_lessons(items[:4]))

analyst.remember_workshop({"findings": [{"worker": "Ses seviyesi ustası", "level": "minor", "note": "-21.8 LUFS",
                                         "repaired": True}]}, "short")
analyst.remember_workshop({"findings": [{"worker": "Ses seviyesi ustası", "level": "minor", "note": "-20.1 LUFS",
                                         "repaired": True}]}, "long")
lines = analyst.weekly(items, today=today)
check("a flaw that keeps coming back is reported", any("tekrar eden kusur (2 kez)" in x for x in lines))

sys.exit(1 if FAILS else 0)
