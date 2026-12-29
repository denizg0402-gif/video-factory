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
_log = os.path.join(tempfile.mkdtemp(), "log.json")
learn.log_produced("short", "Old Title of the Video", path=_log), learn.log_produced("long", "Another One", path=_log)
check("the upload writes the video's number down once", learn.note_id("abc", "short", _log) and not learn.note_id("xyz", "short", _log) and [x.get("video_id") for x in learn.load(_log)] == ["abc", None])
_it = learn.load(_log)
check("a video with a repaired title keeps its views", learn.match_uploads(_it, [{"id": "abc", "title": "A Completely New Title", "published": str(today), "views": 77}], today) == 1 and _it[0]["views"] == 77)
check("views and age stored", items[0]["views"] == 5000 and items[0]["age_days"] == 19 and items[1]["age_days"] == 2)

# angle weights: COMEBACK long videos do 3x better than the rest
hist = []
for i in range(12):
    a = A[2] if i % 3 == 0 else A[i % len(A)]
    hist.append({"kind": "long", "angle": a, "views": 9000 if a == A[2] else 3000, "age_days": 10})
w = learn.angle_weights(A, "long", hist)
check("winning angle weighted up", w[A[2]] > 2)
check("unmeasured angles keep what the rivals teach, or 1", w[A[9]] == learn.PRIOR["THE ABSURD DETAIL"] and w[A[3]] <= 1.0)
check("young videos ignored", learn.angle_weights(A, "long", [dict(h, age_days=3) for h in hist])[A[2]] == 1.0)
check("shorts and long kept apart", learn.angle_weights(A, "short", hist)[A[2]] == 1.0)
hist.append({"kind": "long", "angle": A[2]})
rng = random.Random(1)
picks = [learn.pick_angle(A, "long", hist, rng, quiet=True) for _ in range(300)]
_sh = sum("STRANGE" in learn.pick_angle(A, "short", [], random.Random(k), quiet=True) for k in range(900)) / 900
check("nearly every second Short is about something strange somebody did", 0.36 < _sh < 0.56, _sh)
_S = next(x for x in A if "STRANGE" in x)
_h = [{"kind": "short", "angle": A[k % 4], "views": 100, "age_days": 20} for k in range(12)]
_w = lambda v: learn.angle_weights(A, "short", _h + [{"kind": "short", "angle": _S, "views": v, "age_days": 20}] * 2)[_S]  # noqa: E731
check("it keeps its share when it is watched, and loses it when it is not", _w(100) > 3 and _w(1000) > 8 and _w(5) < 1.6, (_w(100), _w(1000), _w(5)))
check("a third or so of the long videos asks an everyday question, Shorts seldom", 0.25 < sum("EVERYDAY" in learn.pick_angle(A, "long", [], random.Random(k), quiet=True) for k in range(900)) / 900 < 0.45
      and sum("EVERYDAY" in learn.pick_angle(A, "short", [], random.Random(k), quiet=True) for k in range(900)) / 900 < 0.12)
check("never repeats the last angle", A[2] not in picks)
hist[-1]["angle"] = A[5]
picks = [learn.pick_angle(A[:10], "long", hist, rng, quiet=True) for _ in range(600)]
share = picks.count(A[2]) / len(picks)
check(f"winning angle picked more often ({share:.2f})", share > 0.15)
check("every other angle still tried", len(set(picks)) == 10 - 2)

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
_d0 = datetime.date(2026, 1, 1)
_many = {"o": {"published": "2026-01-01", "views": {str(_d0 + datetime.timedelta(days=k)): k for k in range(300)}},
         "n": {"published": "2026-10-01", "views": {str(datetime.date(2026, 10, 1) + datetime.timedelta(days=k)): k for k in range(27)}}, "x": {}}
stats.snapshot(1, 1, [], [], _many, datetime.date(2026, 10, 28))
check("old videos keep their first month and the newest number only", len(_many["o"]["views"]) == 33 and stats.views_at(_many["o"], 2) == 2
      and stats.views_at(_many["o"], 7) == 7 and max(_many["o"]["views"].values()) == 299 and len(_many["n"]["views"]) == 27)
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

# watch time (YouTube Analytics): used when it is there, invisible when it is switched off
import datetime as _dt  # noqa: E402
import insights  # noqa: E402


class Answer:
    def __init__(self, code, body=None):
        self.status_code, self._b = code, body or {}

    def json(self):
        return self._b

    def raise_for_status(self):
        pass


insights.requests.get = lambda *a, **k: Answer(403)
check("switched off: nothing happens", insights.update("t", {"a": {}}, []) is None and insights.sources("t") == [])


def answer(url, params, **k):
    if params.get("dimensions") == "video":
        return Answer(200, {"columnHeaders": [{"name": x} for x in ("video", "views", "averageViewDuration", "averageViewPercentage", "subscribersGained")],
                            "rows": [["a", 2500, 210, 35.6, 4], ["zz", 3, 1, 2.0, 0]]})
    return Answer(200, {"columnHeaders": [{"name": "insightTrafficSourceType"}, {"name": "views"}], "rows": [["YT_SEARCH", 40], ["SHORTS", 160]]})


insights.requests.get = answer
log = [{"video_id": "a", "title": "Best one"}]
check("watched share reaches the snapshot and the log", insights.update("t", vids, log) == 1 and vids["a"]["watched_pct"] == 35.6
      and log[0]["subs_gained"] == 4)
lines = insights.report_lines(vids, insights.sources("t"))
check("the report says how long and from where", "%36" in lines[0] and "Shorts akışı %80" in lines[-1])
# where viewers leave (27 Dec 2026): the curve becomes two numbers, and the writers see our own best and worst beginnings
_curve = [{"elapsedVideoTimeRatio": k / 100, "audienceWatchRatio": 1.2 if k < 10 else 1.2 - (k - 10) * 0.03 if k < 30 else 0.6 - (k - 30) * 0.004} for k in range(1, 101)]
_k = insights.kept(_curve, 55)
check("the curve becomes two numbers", 50 <= _k["kept15"] <= 62 and 5 <= _k["leave_at"] <= 16)
check("a broken or short curve is no number", insights.kept([], 55) is None and insights.kept(_curve, 0) is None and insights.kept(_curve[:5], 55) is None)
insights.requests.get = lambda url, params, **k: Answer(200, {"columnHeaders": [{"name": "elapsedVideoTimeRatio"}, {"name": "audienceWatchRatio"}], "rows": [[r["elapsedVideoTimeRatio"], r["audienceWatchRatio"]] for r in _curve]})
_items = [{"video_id": "a", "age_days": 5, "views": 900}, {"video_id": "b", "age_days": 1, "views": 900}, {"video_id": "c", "age_days": 9, "views": 12}, {"age_days": 9}]
check("only videos with enough age and viewers are asked, and not every day", insights.curves("t", _items, {"a": 55, "b": 55, "c": 55}) == 1 and _items[0]["kept15"] == _k["kept15"] and insights.curves("t", _items, {"a": 55}) == 0)
_f = os.path.join(tempfile.mkdtemp(), "p.json")
learn.save([{"kind": "short", "kept15": v, "begins": f"story{v}"} for v in (40, 70, 55)], _f)
check("three measured videos are too few to teach from", learn.openings("short", _f) == "")
learn.save([{"kind": "short", "kept15": v, "begins": f"story{v}"} for v in (40, 70, 55, 62, 30)], _f)
_o = learn.openings("short", _f)
check("the writers see what held and what lost viewers", _o.index("story70") < _o.index("story62") < _o.index("story40") < _o.index("story30") and "story55" not in _o and learn.openings("long", _f) == "")
insights.requests.get = answer
same = [{"kind": "long", "angle": A[k % 2], "views": 1000, "age_days": 20, "watched_pct": 60 if k % 2 else 25} for k in range(8)]
w = learn.angle_weights(A, "long", same)
check("equal views: the stories people finish win", w[A[1]] > 1.2 > 0.8 > w[A[0]])

# the page that opens without signing in
import status_page  # noqa: E402
now = _dt.datetime(2026, 12, 23, 20, 10, tzinfo=_dt.timezone.utc)
page = status_page.page({"title": "Boardroom Tales", "handle": "@x", "id": "c"}, 1234, 5595,
                        [{"id": "a", "title": "A | [B]", "published": "2026-12-22", "public": True, "kind": "short", "views": 1177, "likes": 3},
                         {"id": "b", "title": "Soon", "published": "2026-12-24", "public": False, "kind": "short", "views": 0, "likes": 0,
                          "publish_at": "2026-12-24T18:00:00Z"}], [{"date": "2026-12-22", "subs": 1200, "views": 5000}], now, "x")
check("status page: numbers, growth, next videos in Turkish time", all(x in page for x in (
    "**1.234**", "**5.595**", "Son 1 günde: +595 izlenme, +34 abone", "24 Aralık Perşembe, 21:00**: Soon", "25 Aralık Cuma, 22:00: uzun video",
    "[A / (B)](https://youtu.be/a)")) and "24 Aralık Perşembe, 21:00: Short (o gün" not in page)
_now = _dt.datetime(2026, 12, 30, 9, tzinfo=_dt.timezone.utc)
_ups = [{"id": f"v{k}", "title": f"T{k}", "published": "2026-12-2%d" % (k % 8), "public": True, "kind": "short", "views": 100 * (k + 1)} for k in range(4)]
_look = status_page.look_lines(_ups, [{"title": "T3", "look": "3d"}, {"title": "T0"}, {"title": "T1"}, {"title": "nobody", "video_id": "v2", "look": "3d"}], _now)
check("the page compares the two looks", len(_look) == 1 and "3D: ortanca **350**" in _look[0] and "2D: ortanca **150**" in _look[0])
sunday = status_page.next_slots(_dt.datetime(2026, 12, 27, 1, 0, tzinfo=_dt.timezone.utc), 1)[0]
check("Sunday long video at 18:00 Turkish time", sunday[1] == "long" and sunday[0].hour == 18)
sys.exit(1 if FAILS else 0)
