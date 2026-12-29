"""Story seeds: every angle has stories, every seed names its Wikipedia article, no story twice.
Run: python tests/seeds_test.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agents  # noqa: E402
import learn  # noqa: E402
import story_seeds  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


keys = {story_seeds.angle_key(a) for a in learn.ANGLES}
check("every angle maps to a seed key", "" not in keys and len(keys) == len(learn.ANGLES))
check("every angle has at least 5 seeds", all(sum(k in s[0] for s in story_seeds.SEEDS) >= 5 for k in keys))
check("every seed names brand, topic and article", all(s[1] and s[2] and s[3] for s in story_seeds.SEEDS))
check("no story twice", len({s[2] for s in story_seeds.SEEDS}) == len(story_seeds.SEEDS))
used = ["Blockbuster - Why Blockbuster Laughed Netflix Out of the Room"]
c = story_seeds.candidates("THE BIG MISTAKE: x", used, agents.is_repeat, 5, limit=50)
_k = [x["brand"].lower() in story_seeds.LITTLE_KNOWN for x in story_seeds.candidates("THE COLLAPSE: x", [], agents.is_repeat, 5, limit=80, known_first=True)]
check("a Short takes the names everybody knows first, no story is lost", _k == sorted(_k) and any(_k) and len(_k) == len(story_seeds.candidates("THE COLLAPSE: x", [], agents.is_repeat, 5, limit=80)))
check("a told story is not offered again", all("Blockbuster" not in x["topic"] for x in c))
check("a different order on another day", [x["topic"] for x in story_seeds.candidates(
    "THE COLLAPSE: x", [], agents.is_repeat, 1, 5)] != [x["topic"] for x in story_seeds.candidates(
    "THE COLLAPSE: x", [], agents.is_repeat, 2, 5)])
import datetime  # noqa: E402
xmas = story_seeds.candidates("THE COLLAPSE: x", [], agents.is_repeat, datetime.date(2026, 12, 18).toordinal(), 2)
check("late December: a Christmas story first", xmas[0]["wiki"] in {s[3] for s in story_seeds.SEASONAL})
jan = story_seeds.candidates("THE COLLAPSE: x", [], agents.is_repeat, datetime.date(2027, 1, 18).toordinal(), 2)
check("January: back to the angle's stories", jan[0]["wiki"] not in {s[3] for s in story_seeds.SEASONAL})
# 20 Dec 2026: what YouTube Studio's Trends tab showed goes first for a while (a different story may reuse a brand)
import datetime as _d  # noqa: E402
_used = ["Blockbuster's rejection of Netflix"] + [f"Old story {i}" for i in range(15)]
_c = story_seeds.candidates("THE BIG MISTAKE: x", _used, agents.is_repeat, _d.date(2027, 1, 5).toordinal())
check("a trending search's story comes first", _c and "Late-Fee" in _c[0]["topic"])
_c2 = story_seeds.candidates("THE BIG MISTAKE: x", _used, agents.is_repeat, _d.date(2027, 3, 1).toordinal())
check("after the trend window the normal mix is back", not any("Late-Fee" in c["topic"] for c in _c2))

_e = [story_seeds.candidates("THE EVERYDAY QUESTION: x", [], agents.is_repeat, _d.date(2027, 2, 10).toordinal(), 30, niche=n) for n in ("business", "money", "tech")]
_s = [story_seeds.candidates("THE STRANGE MOVE: x", [], agents.is_repeat, _d.date(2027, 2, 10).toordinal(), 40, niche=n, known_first=True) for n in ("business", "tech")]
check("strange moves come on every shelf", all(len(x) >= 25 and all("STRANGE" in c["angles"] for c in x) for x in _s), [len(x) for x in _s])
check("everyday questions come on every shelf", all(len(x) >= 22 and all("EVERYDAY" in c["angles"] for c in x) for x in _e))

sys.exit(1 if FAILS else 0)
