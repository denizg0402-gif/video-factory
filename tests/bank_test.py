"""Script bank: save, take (skips used stories), and main() falls back to it when every AI writer is down."""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import bank  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


os.chdir(tempfile.mkdtemp())
bank.library.TRIES = os.path.join(tempfile.mkdtemp(), "tries.json")
bank.MIN_EAR = 0  # (these little texts only test the drawers; the ear has its own check below)
check("empty bank gives nothing", bank.take("short", []) is None)
LINE = "Nobody at the company believed the idea would work, and then it did. "  # 14 words
s1 = {"title": "How Nokia Lost", "topic": "Nokia's smartphone miss", "brand": "Nokia",
      "scenes": [{"narration": LINE * 2} for _ in range(5)]}
s2 = {"title": "The Typo That Named Google", "topic": "Google's name", "brand": "Google",
      "scenes": [{"narration": LINE * 2} for _ in range(5)]}
bank.save("short", s1)
import time  # noqa: E402
time.sleep(1.1)
bank.save("short", s2)
check("two scripts banked", len(bank.files("short")) == 2 and len(bank.topics()) == 2)
d = bank.take("short", ["Nokia - Nokia's smartphone miss"])
check("used story skipped, next one taken", d and d["title"] == s2["title"])
check("bank emptied (taken + skipped removed)", bank.files("short") == [])
with open(os.path.join("bank", "short_bad.json"), "w") as fh:
    fh.write("{broken")
check("broken file ignored", bank.take("short", []) is None)
bank.save("short", dict(s1, scenes=[{"narration": "Too short."}]))
check("a banked script that fails the quality gates is never used", bank.take("short", []) is None)
bank.save("short", dict(s1, scenes=[{"narration": "Too short."}]))
time.sleep(1.1)
bank.save("short", s2)
time.sleep(1.1)
bank.save("short", s1)
gone = bank.prune("short", ["Google - Google's name"])
left = [bank.load(p)["title"] for p in bank.files("short")]
check("prune drops scripts that fail the gates or whose story was used, so they never count as stock",
      gone == 2 and left == [s1["title"]])
# ---- 23 Dec 2026: long scripts, the ear, and what the evening writes first
bank.MIN_EAR = 60
for f in bank.files("short"):
    os.remove(f)
dull = ("The company subsequently leveraged its groundbreaking strategy in 1998, 1999 and 2001, significantly exceeding the "
        "expectations of numerous industry analysts and demonstrating unprecedented consumer demand worldwide. ")
bank.save("short", dict(s1, scenes=[{"narration": dull} for _ in range(6)]))
check("a script that sounds like a report is thrown out", bank.prune("short", []) == 1)
ref = bank.library.load(os.path.join(ROOT, "library", "L03_blockbuster.story"))
o, ch = bank.library.as_long(ref)
o["room"] = {"writer": "x"}
bank.save("long", {"title": o["title"], "topic": o["topic"], "brand": o["brand"], "room": o["room"], "pick": o.pop("_pick"),
                   "scenes": [s for c in ch for s in c], "sizes": [len(c) for c in ch], "o": o})
check("older scripts are not taken for the room's", bank.take("short", [], room_only=True) is None)
d = bank.take("long", [], room_only=True)
o2, ch2 = bank.open_long(d)
check("a long script comes back whole", [len(c) for c in ch2] == [len(c) for c in ch] and o2["covers"] == o["covers"]
      and o2["_pick"]["facts"] and ch2[0][0]["pops"] == ch[0][0]["pops"])
import datetime  # noqa: E402
check("the evening writes tomorrow's kind first", bank.wanted(datetime.date(2026, 12, 23))[0] == "long"
      and bank.wanted(datetime.date(2026, 12, 24))[0] == "short")
bank.save("long", d)
check("then the kind that is missing", bank.wanted(datetime.date(2026, 12, 23))[0] == "short")
import llm  # noqa: E402
tries, naps = [], []


def knock(mid, prompt, **kw):
    tries.append(mid)
    if len(tries) < 3:
        raise RuntimeError("429 temporarily rate-limited upstream")
    return "ready"


llm.call_id = knock
check("the shift waits for the best writer", bank.best_writer_free(sleep=naps.append) and len(naps) == 2)
llm.call_id = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("429 free-models-per-day"))
naps.clear()
check("used up for today: no waiting", not bank.best_writer_free(sleep=naps.append) and not naps)
print(json.dumps({"failed": FAILS}))
sys.exit(1 if FAILS else 0)
