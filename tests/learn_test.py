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

# weekly report text + daily snapshots
import stats  # noqa: E402
check("ISO duration parsed", stats.iso_seconds("PT9M53S") == 593 and stats.iso_seconds("PT45S") == 45
      and stats.iso_seconds("PT1H2M") == 3720 and stats.iso_seconds(None) == 0)
up = [{"id": "a", "title": "Best one", "published": "2027-01-17", "public": True, "views": 2500, "likes": 30,
       "comments": 2, "seconds": 590, "kind": "long"},
      {"id": "b", "title": "Old hit", "published": "2026-12-20", "public": True, "views": 40000, "likes": 900,
       "comments": 40, "seconds": 600, "kind": "long"},
      {"id": "s", "title": "A Short", "published": "2027-01-18", "public": True, "views": 9000, "likes": 100,
       "comments": 1, "seconds": 48, "kind": "short"},
      {"id": "c", "title": "Scheduled", "published": "2027-01-19", "public": False, "views": 0, "likes": 0,
       "comments": 0, "seconds": 550, "kind": "long"}]
hist0 = [{"date": "2027-01-06", "subs": 250, "views": 60000}, {"date": "2027-01-13", "subs": 300, "views": 70000}]
vids = {}
h, vids = stats.snapshot(330, 80000, [dict(u, views=u["views"] // 2) for u in up], hist0, vids,
                         datetime.date(2027, 1, 19))
h, vids = stats.snapshot(340, 81000, up, h, vids, today)
h, vids = stats.snapshot(340, 81000, up, h, vids, today)  # same day twice -> one entry
check("one snapshot per day", [x["date"] for x in h].count("2027-01-20") == 1 and len(h) == 4)
check("per-video daily views kept", vids["a"]["views"] == {"2027-01-19": 1250, "2027-01-20": 2500})
check("views 2 days after publishing", stats.views_at(vids["a"], 2) == 1250 and stats.views_at(vids["a"], 7) is None)
msg = stats.report(340, 81000, up, hist, h, today, vids)
print(msg)
check("report has subscribers and change, first step 500", "Abone: 340 (+40 bu hafta)" in msg and "%68" in msg
      and "1. basamak" in msg)
check("week-on-week trend", "geçen haftaya göre %+10" in msg)
check("report names the best new videos", "Best one" in msg and "A Short" in msg and "Scheduled" not in msg)
check("Shorts vs long counted", "(2 uzun, 1 Shorts)" in msg or "(1 uzun, 1 Shorts)" in msg)
check("report names the channel's top video", "Old hit" in msg)
check("watch-hour estimate for the first step", "Tahmini izlenme saati" in msg and "/ 3000 saat" in msg)
check("report says which angles win", "THE COMEBACK" in msg)
sys.exit(1 if FAILS else 0)
