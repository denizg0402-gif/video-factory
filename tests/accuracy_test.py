"""Extra accuracy layer: the numbers desk (every number said aloud must be in the research, checked by code)
and the English copy desk (LanguageTool fixes that never touch names or numbers). No network.
Run: python tests/accuracy_test.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agents  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


SRC = ("Montgomery Ward gave away 2.4 million copies of the booklet in 1939. Robert L. May wrote it in 1938. "
       "By 1946 the company had handed out six million copies. Revenue was $1.2 billion.")

sc = [{"narration": "In 1939 the store printed 2.4 million booklets."},
      {"narration": "In the 1930s money was tight. The 20th century loved catalogs."},
      {"narration": "It took 24 hours to print. That made $1.2 billion."},
      {"narration": "It cost $50,000 to make. Sales hit 9 million in 1947."}]
bad = agents.number_problems(sc, SRC)
check("numbers that are in the research pass (2.4 million, 1939, $1.2 billion)",
      all(i != 0 for i, _ in bad) and all(i != 2 for i, _ in bad))
check("a decade of a known year, an ordinal and '24 hours' are not claims", all(i != 1 for i, _ in bad))
check("invented numbers are caught", {s for _, s in bad} == {"It cost $50,000 to make.",
                                                              "Sales hit 9 million in 1947."})
check("spelled numbers in the research count ('six million')",
      not agents.number_problems([{"narration": "By 1946 they gave out 6 million copies."}], SRC))


def desk(prompt, check_fn):
    d = {"fixes": [{"id": 0, "sentence": "It cost very little to make."},
                   {"id": 1, "sentence": "Sales hit 12 million in 1950."}]}
    assert check_fn(d)
    return d


scenes = [{"narration": "It cost $50,000 to make. The idea spread."},
          {"narration": "The idea spread fast. Sales hit 9 million in 1947."},
          {"narration": "Nobody knew. It sold 3 billion in 1990."}]
fixed, removed, open_ = agents.audit_numbers(desk, scenes, SRC, "test")
check("a good rewrite from the numbers desk is used", scenes[0]["narration"].startswith("It cost very little"))
check("a rewrite with new unchecked numbers is refused and the sentence is removed",
      scenes[1]["narration"] == "The idea spread fast.")
check("counts are reported", (fixed, removed) == (1, 2) and open_ == 0)
only = [{"narration": "Sales hit 9 million in 1947."}]
check("a scene is never emptied", agents.audit_numbers(None, only, SRC)[2] == 1 and only[0]["narration"])
check("a broken AI desk never crashes the video",
      agents.audit_numbers(lambda p, c: (_ for _ in ()).throw(SystemExit("down")),
                           [{"narration": "Fine. Sales hit 9 million in 1947."}], SRC)[1] == 1)


class R:
    status_code = 200

    def __init__(self, j):
        self.j = j

    def json(self):
        return self.j


def lt(url, data, timeout):
    t = data["text"]
    m = lambda w, rep, rid, cat: {"offset": t.index(w), "length": len(w), "replacements": [{"value": rep}],  # noqa
                                  "rule": {"id": rid, "category": {"id": cat}}}
    return R({"matches": [m("an booklet", "a booklet", "EN_A_VS_AN", "MISC"),
                          m("Montgomry", "Montgomery", "MORFOLOGIK_RULE_EN_US", "TYPOS"),
                          m("there plan", "their plan", "CONFUSED_THEIR", "CONFUSED_WORDS"),
                          m("Crocs", "Crocks", "MORFOLOGIK_RULE_EN_US", "TYPOS"),
                          m("1939", "1940", "X", "GRAMMAR"),
                          m("the the", "the", "ENGLISH_WORD_REPEAT_RULE", "MISC")]})


sc2 = [{"narration": "Montgomry Ward printed an booklet in 1939."},
       {"narration": "Crocs said there plan was the the best."}]
n = agents.language_check(sc2, "Crocs Montgomery Ward", post=lt)
check("grammar fixes are applied across scenes", sc2[0]["narration"] == "Montgomry Ward printed a booklet in 1939."
      and sc2[1]["narration"] == "Crocs said their plan was the best.")
check("names and numbers are never changed", "Crocs" in sc2[1]["narration"] and "1939" in sc2[0]["narration"])
check("fix count", n == 3)
down = [{"narration": "Fine text."}]
check("LanguageTool down: video goes on", agents.language_check(
    down, post=lambda *a, **k: (_ for _ in ()).throw(OSError("offline"))) == 0 and down[0]["narration"] == "Fine text.")

sys.exit(1 if FAILS else 0)
