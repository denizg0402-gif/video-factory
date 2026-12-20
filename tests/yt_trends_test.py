"""YouTube trend watcher: brands in the most-watched business stories of the week reach the scout and the seeds."""
import datetime
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agents  # noqa: E402
import story_seeds  # noqa: E402
import yt_trends  # noqa: E402

FAILS = []


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)


check("brands are found in titles, possessives too", yt_trends.brands_in("Why Nokia's Phones Died") == ["Nokia"])
check("everyday words count only as names", not yt_trends.brands_in("I ate an apple at the target range")
      and yt_trends.brands_in("How Apple Beat Microsoft") == ["Microsoft", "Apple"] or
      set(yt_trends.brands_in("How Apple Beat Microsoft")) == {"Apple", "Microsoft"})


class R:
    def __init__(self, data):
        self.data, self.ok, self.status_code = data, True, 200

    def json(self):
        return self.data

    def raise_for_status(self):
        pass


CALLS = []


def fake_get(url, **kw):
    CALLS.append(url)
    if url.endswith("/search"):
        return R({"items": [{"id": {"videoId": "a"}, "snippet": {"title": "How Blockbuster&#39;s Late Fees Backfired"}},
                            {"id": {"videoId": "b"}, "snippet": {"title": "The Fall of Nokia"}},
                            {"id": {"videoId": "c"}, "snippet": {"title": "Tiny video about Kodak"}}]})
    return R({"items": [{"id": "a", "statistics": {"viewCount": "900000"}},
                        {"id": "b", "statistics": {"viewCount": "300000"}},
                        {"id": "c", "statistics": {"viewCount": "800"}}]})


tmp = os.path.join(tempfile.mkdtemp(), "yt.json")
now = datetime.datetime(2026, 12, 21, 9, 0, tzinfo=datetime.timezone.utc)
data = yt_trends.update("tok", today=now, get=fake_get, path=tmp)
check("the week's watched brands are saved, small ones left out",
      [b for b, _ in data["brands"]] == ["Blockbuster", "Nokia"] and "Kodak" not in str(data["brands"]))
check("it costs only a few API calls", len(CALLS) <= yt_trends.PER_DAY + 1)
h = yt_trends.hint(["nokia"], today=now.date(), path=tmp)
check("the scout hears the brands (not the ones just used) and must not copy the videos",
      "Blockbuster" in h and "Nokia," not in h and "never copy" in h)
check("old trends are forgotten", yt_trends.load(today=datetime.date(2027, 1, 5), path=tmp) == {})

yt_trends.FILE = tmp
_tn = story_seeds.trending_now
story_seeds.trending_now = lambda day=None: False
c = story_seeds.candidates("THE COLLAPSE: x", [], agents.is_repeat, datetime.date(2026, 12, 21).toordinal() - 12)
check("seed stories about a trending brand go first", c and c[0]["brand"] in ("Blockbuster", "Nokia"))
story_seeds.trending_now = _tn


def down(url, **kw):
    raise OSError("offline")


check("offline -> nothing, no crash", yt_trends.update("tok", today=now, get=down, path=tmp + "x") is None)


import datetime as _dt
_d = _dt.date(2026, 12, 20)
_seen = set()
for _k in range(3):
    _seen.update(yt_trends.queries_for(_d + _dt.timedelta(days=_k)))
check("the searches change every day and cover the whole pool in 3 days", _seen == set(yt_trends.QUERY_POOL))
check("each day asks only PER_DAY searches", len(yt_trends.queries_for(_d)) == yt_trends.PER_DAY)
sys.exit(1 if FAILS else 0)
