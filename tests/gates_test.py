"""Quality gates: each gate checks, repairs, re-checks - and a script that cannot pass never moves on.
No network. Run: python tests/gates_test.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gates  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


SRC = ("In 1939 Montgomery Ward gave away 2.4 million copies of the booklet. Robert May wrote it in 1938. "
       "By 1946 six million copies had gone out. Revenue was $1.2 billion in 1950. The store had 600 shops.")


def lt_none(url, data, timeout):
    class R:
        status_code = 200

        def json(self):
            return {"matches": []}
    return R()


def good_script():
    base = [{"narration": "In 1939 Montgomery Ward gave away 2.4 million booklets.", "emotion": "amazed"},
            {"narration": "Robert May wrote the story in 1938.", "emotion": "thinking"},
            {"narration": "Nobody expected a reindeer to sell anything.", "emotion": "neutral"},
            {"narration": "By 1946 the store had handed out millions more.", "emotion": "happy"},
            {"narration": "And it became a Christmas legend.", "emotion": "happy"}]
    return [dict(s) for _ in range(6) for s in base]  # separate dicts (edits must not leak between scenes)


class Log:
    def __init__(self):
        self.rows = []

    def log(self, *a, **k):
        self.rows.append(a)


def ok_ask(prompt, check_fn):
    d = {"fixes": []}
    assert check_fn(d)
    return d


S = Log()
rep = gates.run(S, good_script(), ask=ok_ask, source=SRC, context="t", brand="Montgomery Ward", post=lt_none)
check("a clean script passes all 10 gates in order", len(rep) == 10 and all("PASS" in r for r in rep)
      and [r.split(":")[0] for r in rep] == ["1 FACTS", "2 CLEAN", "3 GRAMMAR", "4 NATIVE", "5 PLAIN", "6 OPENING",
                                             "7 MYTHS", "8 REPEAT", "9 LENGTH", "10 ACTING"])
check("every gate is logged for the report", len([r for r in S.rows if r[0] == "gates"]) == 10)

# clean language: strong words anywhere, mild words in the first seconds
bad = good_script()
bad[0]["narration"] = "Damn, in 1939 Montgomery Ward gave away 2.4 million booklets."
bad[7]["narration"] = "The board said the idea was shit. It still worked."
check("profanity is found (anywhere strong, mild only at the start)", len(gates.clean_problems(bad)) == 2)


def clean_ask(prompt, check_fn):
    d = {"fixes": [{"id": 0, "sentence": "In 1939 Montgomery Ward gave away 2.4 million booklets."},
                   {"id": 1, "sentence": "The board said the idea was terrible."}]}
    assert check_fn(d)
    return d


ok, note = gates.gate_clean(clean_ask, bad, "t")
check("the standards editor repairs it and the gate passes", ok and not gates.clean_problems(bad))

s = good_script()
s[0]["narration"] = "Netflix killed Blockbuster, and nobody saw it coming."
check("ordinary business English ('killed') is not 'unclean'", not gates.clean_problems(s))
s[0]["narration"] = "What the hell was Montgomery Ward thinking?"
ok, note = gates.gate_clean(None, s, "t")
check("a mild word in the opening that cannot be repaired is a warning, not a stop", ok and "warning" in note)

# a gate that cannot be passed stops the script: no shortcut
bad = good_script()
bad[3]["narration"] = "The board said the idea was shit."
try:
    gates.run(None, bad, ask=None, source=SRC, context="t", brand="Montgomery Ward", post=lt_none)
    check("an unrepairable gate stops the script", False)
except gates.GateFailed as e:
    check("an unrepairable gate stops the script", "2 CLEAN" in str(e))
check("GateFailed is a stop the fallbacks already handle", issubclass(gates.GateFailed, SystemExit))

# facts
s = good_script()
s[3]["narration"] = "Sales hit 9 million in 1947."
ok, note = gates.gate_facts(None, s, SRC, "t", can_drop=True)
check("Shorts: an unverifiable middle scene is dropped, the gate passes", ok and all(
    "9 million" not in x["narration"] for x in s) and len(s) == 29)
s = good_script()[:5]
s[3]["narration"] = "Sales hit 9 million in 1947."
ok, note = gates.gate_facts(None, s, SRC, "t", can_drop=False)
check("long videos: an unverifiable number that cannot be repaired fails the gate", not ok)

# plain English
s = good_script()
s[2]["narration"] = ("Through aggressive vertical integration and relentless focus on economies of scale across every "
                     "single regional market that the company could possibly reach, Ward grew and grew and grew.")
check("jargon and a 30+ word sentence are found", len(gates.plain_problems(s)) == 1)


def plain_ask(prompt, check_fn):
    d = {"fixes": [{"id": 0, "sentence": "Ward grew by owning every step, from factory to shop."}]}
    assert check_fn(d)
    return d


ok, _ = gates.gate_plain(plain_ask, s, "t", [])
check("the plain-English editor repairs it", ok and not gates.plain_problems(s))

# native read: guarded by code (numbers kept, no profanity)


def native_ask(prompt, check_fn):
    d = {"fixes": [{"scene": 2, "old": "Nobody expected a reindeer to sell anything.",
                    "new": "Nobody expected a reindeer to sell anything at all."},
                   {"scene": 1, "old": "Robert May wrote the story in 1938.",
                    "new": "Robert May wrote the story in 1941."}]}
    assert check_fn(d)
    return d


s = good_script()[:5]
ok, note = gates.gate_native(native_ask, s, "t", gates.agents._numbers(SRC))
check("native editor fixes are applied", s[2]["narration"].endswith("at all."))
check("a native 'fix' that changes a number is refused", "1938" in s[1]["narration"])

# opening promise
s = good_script()[:5]
s[0]["narration"] = "A store once gave away its best idea for free."
s[1]["narration"] = "Nobody understood why."
s[2]["narration"] = "It looked like madness."


def open_ask(prompt, check_fn):
    d = {"fixes": [{"id": 0, "sentence": "Montgomery Ward once gave away its best idea for free."}]}
    assert check_fn(d)
    return d


ok, note = gates.gate_opening(open_ask, s, "Montgomery Ward", "t", [])
check("the opening names the brand of the title", ok and s[0]["narration"].startswith("Montgomery Ward"))

# length
check("long videos stay over 8 minutes (mid-roll ads)", not gates.gate_length([{"narration": "word " * 900}],
                                                                               "long")[0])
check("a full Short passes the length gate", gates.gate_length(good_script(), "short")[0])

# banked scripts get the no-AI recheck
check("banked script with a slur is refused", gates.check_only([{"narration": "That bitch of a deal. " * 40}], SRC))
check("banked clean script passes", not gates.check_only(good_script(), SRC))

import tempfile  # noqa: E402
gates.FAILED = os.path.join(tempfile.mkdtemp(), "failed.json")
bad = good_script()
bad[3]["narration"] = "The board said the idea was shit."
try:
    gates.run(None, bad, ask=None, source=SRC, context="t", brand="Montgomery Ward", post=lt_none,
              story="Montgomery Ward - Rudolph [wiki:Rudolph the Red-Nosed Reindeer]")
except gates.GateFailed:
    pass
check("a story that failed a gate is remembered for today's next attempt",
      gates.failed_today() == ["Montgomery Ward - Rudolph [wiki:Rudolph the Red-Nosed Reindeer]"])
s = good_script()[:5]
s[0]["narration"] = "Coca-Cola once changed its formula."
ok, note = gates.gate_opening(None, s, "The Coca-Cola Company", "t", [])
check("'The X Company': the brand word is found, not 'the'", ok and "brand in the opening" in note)
s = good_script()[:5]
s[2]["narration"] = "Madoff promised steady returns. You should invest your savings in index funds."
check("advice to the viewer is caught; a story's own quote is not",
      [x[1] for x in gates.clean_problems(s, strong_only=True)] == ["You should invest your savings in index funds."])
s = good_script()[:5]
s[1]["narration"] = "Critics scoffed, Santa already wears red."
check("an editor may not turn words back into a quote",
      not gates._replace(s, 1, "Critics scoffed, Santa already wears red.", 'Critics scoffed, "Santa already wears red."')
      and gates._replace(s, 1, "Critics scoffed, Santa already wears red.", "Critics laughed at the idea."))
op = lambda n, b: gates.gate_opening(None, [{"narration": n}], b, "t", [])[1]  # noqa: E731
check("opening: 'Coke' counts for Coca-Cola, 'large' does not count for GE",
      op("Coke painted Santa red.", "Coca-Cola") == "brand in the opening"
      and "warning" in op("A large firm made light bulbs.", "General Electric"))

# 18 Dec 2026 Short: the hook was said twice, and 'Coca-Cola gave Santa a red suit' (a myth) went out
rp = [{"narration": "By 1948 Coca-Cola owned 60% of the soft-drink market and redefined Santa."},
      {"narration": "Sundblom picks up a brush. By 1948 Coca-Cola claimed about 60% of the soft-drink market and "
                    "redefined Santa."},
      {"narration": "Coca-Cola wanted holiday cheer tied to its brand, so it gave Santa a red suit. People loved it."}]
gates.gate_repeat(rp)
check("a sentence said twice is said once", "claimed about 60%" not in rp[1]["narration"]
      and rp[0]["narration"].startswith("By 1948"))
ok_m, _ = gates.gate_myths(None, rp, "t", set())
check("a famous myth never goes out", ok_m and "red suit" not in rp[2]["narration"])
check("the truth about a myth is not a myth", not gates.myth_problems(
    [{"narration": "Many believe Coca-Cola gave Santa his red suit, but he already wore red."},
     {"narration": "Haddon Sundblom painted a jolly Santa in a red coat for Coca-Cola ads."}]))

check("the Netflix '$40 late fee' legend is not told as fact, but may be told as Hastings' story",
      gates.myth_problems([{"narration": "Netflix began after Reed Hastings paid a $40 late fee for Apollo 13."}])
      and not gates.myth_problems([{"narration": "Hastings likes to tell the story of a $40 late fee."}]))

sys.exit(1 if FAILS else 0)
