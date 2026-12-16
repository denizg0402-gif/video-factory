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
print(json.dumps({"failed": FAILS}))
sys.exit(1 if FAILS else 0)
