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
check("a told story is not offered again", all("Blockbuster" not in x["topic"] for x in c))
check("a different order on another day", [x["topic"] for x in story_seeds.candidates(
    "THE COLLAPSE: x", [], agents.is_repeat, 1, 5)] != [x["topic"] for x in story_seeds.candidates(
    "THE COLLAPSE: x", [], agents.is_repeat, 2, 5)])
import datetime  # noqa: E402
xmas = story_seeds.candidates("THE COLLAPSE: x", [], agents.is_repeat, datetime.date(2026, 12, 18).toordinal(), 2)
check("late December: a Christmas story first", xmas[0]["wiki"] in {s[3] for s in story_seeds.SEASONAL})
jan = story_seeds.candidates("THE COLLAPSE: x", [], agents.is_repeat, datetime.date(2027, 1, 18).toordinal(), 2)
check("January: back to the angle's stories", jan[0]["wiki"] not in {s[3] for s in story_seeds.SEASONAL})
sys.exit(1 if FAILS else 0)
