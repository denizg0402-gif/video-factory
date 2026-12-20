"""Trend scout with a fake Wikipedia answer (no network). Run: python tests/trends_test.py"""
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import trends  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


class R:
    def __init__(self, code, data):
        self.status_code, self._d = code, data

    def json(self):
        return self._d


calls = []


def fake_get(url, headers=None, timeout=None):
    calls.append(url)
    if "/per-article/" in url:
        name = url.split("/user/")[1].split("/")[0]
        recent = "20261206" in url  # the last 3 days
        if name == "Nvidia":           # in the news: 4x
            return R(200, {"items": [{"views": 40000 if recent else 10000}] * (3 if recent else 30)})
        return R(200, {"items": [{"views": 10000}] * (3 if recent else 30)})  # always popular, no jump
    if "/12/08" in url:
        return R(404, {})
    arts = [{"article": "Main_Page", "views": 9_000_000}, {"article": "Nvidia", "views": 400_000},
            {"article": "Taylor_Swift", "views": 300_000}, {"article": "Google", "views": 900_000},
            {"article": "The_Coca-Cola_Company", "views": 50_000}]
    return R(200, {"items": [{"articles": arts}]})


tr = trends.trending_brands(3, datetime.date(2026, 12, 9), get=fake_get)
tops = [c for c in calls if "/top/" in c]
check("three days of most-read lists asked", len(tops) == 3 and "2026/12/08" in tops[0])
check("only a real jump counts (Google always popular, Taylor Swift no brand)", tr == [("Nvidia", 4.0)])


def broken(url, headers=None, timeout=None):
    raise trends.requests.ConnectionError("offline")


check("offline -> nothing, no crash", trends.trending_brands(3, get=broken) == [])
orig = trends.trending_brands
trends.trending_brands = lambda *a, **k: [("Nvidia", 5), ("Boeing", 3)]
h = trends.hint(["nvidia"])
check("hint skips recently used brands", "Boeing" in h and "Nvidia" not in h)
trends.trending_brands = lambda *a, **k: []
import story_seeds  # noqa: E402
_tn = story_seeds.trending_now
story_seeds.trending_now = lambda day=None: False
check("no trend -> empty hint", trends.hint() == "")
story_seeds.trending_now = lambda day=None: True
check("YouTube Studio's trend searches reach the scout", "blockbuster late fees" in trends.hint())
story_seeds.trending_now = _tn
trends.trending_brands = orig
sys.exit(1 if FAILS else 0)
