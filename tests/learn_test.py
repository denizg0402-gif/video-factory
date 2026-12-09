"""Learning loop + weekly report with fake data (no network). Run: python tests/learn_test.py"""
import datetime
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import learn  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


A = learn.ANGLES
tmp = os.path.join(tempfile.mkdtemp(), "produced.json")
check("empty log loads", learn.load(tmp) == [])
learn.log_produced("long", "LEGO: The Brick That Almost Broke", ["How LEGO Nearly Went Bankrupt"], A[2], "LEGO", tmp)
learn.log_produced("short", "Zoom's 2020 Surprise", [], A[0], "Zoom", tmp)
items = learn.load(tmp)
check("two videos logged", len(items) == 2 and items[0]["angle"] == A[2])

today = datetime.date(2027, 1, 20)
uploads = [{"id": "v1", "title": "How LEGO Nearly Went Bankrupt", "published": "2027-01-01", "views": 5000},
           {"id": "v2", "title": "zoom's 2020 surprise!", "published": "2027-01-18", "views": 900}]
check("matched by alt title and loose title", learn.match_uploads(items, uploads, today) == 2)
check("views and age stored", items[0]["views"] == 5000 and items[0]["age_days"] == 19 and items[1]["age_days"] == 2)

# angle weights: COMEBACK long videos do 3x better than the rest
hist = []
for i in range(12):
    a = A[2] if i % 3 == 0 else A[i % len(A)]
    hist.append({"kind": "long", "angle": a, "views": 9000 if a == A[2] else 3000, "age_days": 10})
w = learn.angle_weights(A, "long", hist)
check("winning angle weighted up", w[A[2]] > 2)
check("unmeasured angles keep weight 1", w[A[9]] == 1.0)
check("young videos ignored", learn.angle_weights(A, "long", [dict(h, age_days=3) for h in hist])[A[2]] == 1.0)
check("shorts and long kept apart", learn.angle_weights(A, "short", hist)[A[2]] == 1.0)
hist.append({"kind": "long", "angle": A[2]})
rng = random.Random(1)
picks = [learn.pick_angle(A, "long", hist, rng, quiet=True) for _ in range(300)]
check("never repeats the last angle", A[2] not in picks)
hist[-1]["angle"] = A[5]
picks = [learn.pick_angle(A, "long", hist, rng, quiet=True) for _ in range(600)]
share = picks.count(A[2]) / len(picks)
check(f"winning angle picked more often ({share:.2f})", share > 0.15)
check("every other angle still tried", len(set(picks)) == len(A) - 2)

# weekly report text
import stats  # noqa: E402
up = [{"id": "a", "title": "Best one", "published": "2027-01-17", "public": True, "views": 2500, "likes": 1},
      {"id": "b", "title": "Old hit", "published": "2026-12-20", "public": True, "views": 40000, "likes": 1},
      {"id": "c", "title": "Scheduled", "published": "2027-01-19", "public": False, "views": 0, "likes": 0}]
msg = stats.report(340, 81000, up, hist, [{"date": "2027-01-13", "subs": 300, "views": 70000}], today)
print(msg)
check("report has subscribers and change", "Abone: 340 (+40 bu hafta)" in msg and "%34" in msg)
check("report names the best new video", "Best one" in msg and "Scheduled" not in msg)
check("report names the channel's top video", "Old hit" in msg)
check("report says which angles win", "THE COMEBACK" in msg)
sys.exit(1 if FAILS else 0)
