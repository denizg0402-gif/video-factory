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
    if "/12/08" in url:
        return R(404, {})
    arts = [{"article": "Main_Page", "views": 9_000_000}, {"article": "Nvidia", "views": 400_000},
            {"article": "Taylor_Swift", "views": 300_000}, {"article": "Boeing", "views": 120_000},
            {"article": "The_Coca-Cola_Company", "views": 50_000}]
    return R(200, {"items": [{"articles": arts}]})


tr = trends.trending_brands(3, datetime.date(2026, 12, 9), get=fake_get)
check("three days asked, with a User-Agent", len(calls) == 3 and "2026/12/08" in calls[0])
check("only famous brands, summed over the days", tr[0] == ("Nvidia", 800_000) and ("Boeing", 240_000) in tr
      and all(b != "Taylor Swift" for b, _ in tr))
check("missing day skipped", dict(tr)["Coca-Cola"] == 100_000)


def broken(url, headers=None, timeout=None):
    raise trends.requests.ConnectionError("offline")


check("offline -> nothing, no crash", trends.trending_brands(3, get=broken) == [])
orig = trends.trending_brands
trends.trending_brands = lambda *a, **k: [("Nvidia", 5), ("Boeing", 3)]
h = trends.hint(["nvidia"])
check("hint skips recently used brands", "Boeing" in h and "Nvidia" not in h)
trends.trending_brands = lambda *a, **k: []
check("no trend -> empty hint", trends.hint() == "")
trends.trending_brands = orig
sys.exit(1 if FAILS else 0)
