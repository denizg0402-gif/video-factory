"""Channel strategist + story memory: careful niche drift, no repeated stories. No network.
Run: python tests/strategy_test.py"""
import datetime
import os
import sys
import tempfile
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.modules.setdefault("edge_tts", types.ModuleType("edge_tts"))
import agents  # noqa: E402
import story_seeds  # noqa: E402
import strategy  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


st = strategy.load(os.path.join(tempfile.mkdtemp(), "none.json"))
check("starts on the core niche with a small neighbour share", st["weights"]["business"] >= 0.8
      and abs(sum(st["weights"].values()) - 1) < 1e-6)
d = datetime.date(2026, 12, 20)
check("warm-up: the channel's first videos are all core stories",
      all(strategy.pick_niche(d + datetime.timedelta(k), st, produced=k % strategy.WARMUP) == "business"
          for k in range(60)))
check("the niche of a day is stable", strategy.pick_niche(d, st, 50) == strategy.pick_niche(d, st, 50))
days = [strategy.pick_niche(d + datetime.timedelta(k), st, 50) for k in range(200)]
check("mostly core, sometimes the neighbour", 0.7 < days.count("business") / 200 < 0.97 and "products" in days)
check("niches without a share are never picked", not ({"money", "tech", "marketing"} & set(days)))

# stock running low: one careful step to the next neighbour, never a jump
used_all = [f"{b} - {t} [wiki:{w}]" for _a, b, t, w in story_seeds.SEEDS[:170]]
new, why = strategy.weekly(used_all, agents.is_repeat, [], state={"weights": dict(strategy.DEFAULT), "log": []},
                           today=d)
check("a niche running out hands over a small step", 0.0 < st["weights"]["business"] - new["weights"]["business"]
      <= strategy.MAX_MOVE + 1e-6 and why and "hikaye" in why[0])
check("the core keeps its floor while it still has stories", new["weights"]["business"] >= strategy.CORE_FLOOR - 1e-6)

# performance: a neighbour that does clearly better gets a little more room
items = ([{"kind": "short", "views": 300, "age_days": 10, "niche": "business"} for _ in range(6)]
         + [{"kind": "short", "views": 900, "age_days": 10, "niche": "products"} for _ in range(3)])
new2, why2 = strategy.weekly([], agents.is_repeat, items, state={"weights": dict(strategy.DEFAULT), "log": []},
                             today=d)
check("a better-watched niche grows a step", new2["weights"]["products"] > strategy.DEFAULT["products"])
mixed = ([{"kind": "short", "views": 1000, "age_days": 10, "niche": "business"} for _ in range(3)]
         + [{"kind": "long", "views": 10, "age_days": 10, "niche": "products"} for _ in range(3)]
         + [{"kind": "long", "views": 10, "age_days": 10, "niche": "business"} for _ in range(3)])
check("Shorts and long videos are compared within their own format",
      abs(strategy.performance(mixed).get("products", 0) - 1.0) < 1e-9)
check("but never more than 10 points a week", new2["weights"]["products"] - strategy.DEFAULT["products"]
      <= strategy.MAX_MOVE + 1e-6)
check("every decision is logged with its reason", new2["log"][-1]["why"] and new2["updated"] == d.isoformat())
check("a weekly report line exists", strategy.report_lines(new2)[0].startswith("Konu karışımı"))
check("the scout is told the niche (not for the core)", "NICHE" in strategy.scout_hint("money")
      and strategy.scout_hint("business") == "")

# seeds per niche
for n in ("products", "marketing", "money", "tech"):
    c = story_seeds.candidates("THE RISE: ...", [], agents.is_repeat, d.toordinal(), limit=3, niche=n)
    check(f"'{n}' has its own seeds", len(c) == 3 and all(x["wiki"] for x in c))
core = {s[3] for s in story_seeds.SEEDS}
side = [s[3] for v in story_seeds.NICHE_SEEDS.values() for s in v]
check("no neighbour story is a core story or in two niches", len(side) == len(set(side)) and not core & set(side))
import re  # noqa: E402
check("neighbour topics carry no money amounts, percentages or years (research adds exact ones)",
      not any(re.search(r"[$%]|\b(1[5-9]|20)\d\d\b(?!\))", s[2]) and "'1984'" not in s[2]
              for v in story_seeds.NICHE_SEEDS.values() for s in v))

# the same story in other words is still a repeat
import main  # noqa: E402
h = main.history_entry("Montgomery Ward", "Rudolph Was a Department Store Giveaway",
                       {"wiki": "Rudolph the Red-Nosed Reindeer"})
check("history keeps the story page", h.endswith("[wiki:Rudolph the Red-Nosed Reindeer]"))
check("same page = same story, whatever the words", agents.wiki_used("rudolph the red-nosed reindeer", [h]))
check("a different page is a new story", not agents.wiki_used("New Coke", [h]))
check("Wikipedia URL -> page title", agents.wiki_of(["https://en.wikipedia.org/wiki/New_Coke"]) == "New Coke")

# a second report in the same week (run by hand) never moves the mix twice
import datetime as _dt  # noqa: E402
_s = {"weights": dict(strategy.DEFAULT), "updated": "2026-12-21", "log": [{"day": "2026-12-21"}]}
_s2, _why = strategy.weekly([], lambda *a, **k: False, [], state=_s, today=_dt.date(2026, 12, 24))
check("one strategy step per week", _s2 is _s and "bu hafta zaten" in _why[0])

sys.exit(1 if FAILS else 0)
