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
# ---- the reserve and the audition look after themselves
import tempfile as _t  # noqa: E402
import types  # noqa: E402
sys.modules.setdefault('edge_tts', types.ModuleType('edge_tts'))
import casting  # noqa: E402
import room  # noqa: E402
room.CAST_FILE = os.path.join(_t.mkdtemp(), "writers.json")
json.dump({"date": str(datetime.date.today()), "misses": 0, "ranked": ["openrouter:a/b:free"]}, open(room.CAST_FILE, "w"))
check("nobody is auditioned without a reason", not casting.due())
llm.call_id = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("OpenRouter 404: No endpoints found for a/b:free"))
check("a writer who no longer exists brings the audition forward", not bank.best_writer_free(sleep=naps.append) and casting.due() and not naps)
casting.miss(reset=True)
check("a finished script clears the count", not casting.due())
check("shifts that only waited are counted", [bank._skipped(True), bank._skipped(True), bank._skipped()] == [1, 2, 2] and bank._skipped(False) == 0)
bank.BANK = _t.mkdtemp()
for name, exam in (("20260101", -1.0), ("20260102", 1.5), ("20260103", 0.5)):
    json.dump(dict(d, title=f"Script {exam}", room={"exam": exam, "ear": 90}), open(os.path.join(bank.BANK, f"long_{name}.json"), "w"))
got = bank.take("long", [], room_only=True)
check("the best script of the reserve is made first", got and got["title"] == "Script 1.5" and len(bank.files("long")) == 2)
made = []
bank.best_writer_free = lambda *a, **k: False
bank._write = lambda kind, used: made.append(kind) or (_ for _ in ()).throw(SystemExit("nobody"))
for _ in range(bank.SKIPS):
    bank.fill(1)
check("while the shelf has stories the shift waits for the best writer", not made and bank._skipped() == bank.SKIPS)
bank.fill(1)
check("but not for ever", len(made) == 2 and bank._skipped() == 0, )
check("one busy week is no reason for an audition", not casting.due())
for _ in range(bank.SKIPS + 1):
    bank.fill(1)
check("a best writer who is busy again and again is: the next shift looks for a new one", casting.due())
import main  # noqa: E402
import pathlib  # noqa: E402
main.HIST = pathlib.Path(_t.mkdtemp()) / "topics.json"
main.learn.load = lambda *a, **k: [{"brand": "Nokia", "title": "How Nokia Lost"}]
none = main.told()
main.HIST.write_text('["A - B", "C - D"]')
good = main.told()
main.HIST.write_text('["A - B", "C')
check("a damaged list of told stories does not stop the channel", none == [] and good == ["A - B", "C - D"] and main.told() == ["Nokia - How Nokia Lost"])
print(json.dumps({"failed": FAILS}))
sys.exit(1 if FAILS else 0)
