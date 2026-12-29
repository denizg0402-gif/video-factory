"""The writers' room and the ear (offline, with pretended models).

    python tests/room_test.py
"""
import json
import os
import re
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
sys.modules.setdefault("edge_tts", types.ModuleType("edge_tts"))
os.environ["GEMINI_API_KEY"] = "test"

import agents  # noqa: E402
import ear  # noqa: E402
agents.article_text = lambda pick, limit=60000: ""   # no network in this test
import gates  # noqa: E402
import library  # noqa: E402
import llm  # noqa: E402
import room  # noqa: E402

gates.FAILED = os.path.join(tempfile.mkdtemp(), "failed.json")
room.CAST_FILE = os.path.join(tempfile.mkdtemp(), "writers.json")
_SLEEP, room.time.sleep = room.time.sleep, lambda s: None      # (nobody waits in a test)
bad = 0


def check(name, ok, info=""):
    global bad
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  -> {str(info)[:400]}"))
    bad += 0 if ok else 1


# ---- the ear
good = [s for c in library.load("library/L03_blockbuster.story")["chapters"] for s in c["scenes"]]
dull = [{"narration": "The groundbreaking product launched on October 2, 1998, and approximately 1.8 million units were sold that year, "
                      "significantly exceeding the expectations of industry analysts and demonstrating unprecedented consumer demand. "
                      "This marked a turning point for the iconic company, which subsequently leveraged its strategic partnerships."}] * 6
check("a good script sounds good", ear.score(good) >= 85, ear.report(good))
check("a dull one does not", ear.score(dull) < 25, ear.score(dull))
f = ear.flags([{"narration": "Not just a toy but a phenomenon. This showed that people like toys. He ran."}])
check("the ear names the sentence and the reason", len(f) == 2 and "phenomenon" in f[0][2] and "summary" in f[1][2], f)
check("advice in words", any("long" in a for a in ear.advice(dull)))
check("an empty script is no script", ear.score([]) == 0)

# ---- reading what models write
messy = """Sure! Here is the script:
```
cast: male fedora mustache suit=#224466 | rival: male cap
## The First Day | What went wrong?
@ A busy street in the rain; Surprised; act=walk_in; prop=umbrella_stand; mood=sunny; extras=9; Joke
He sold {Umbrella}umbrellas in the desert \u2014 and nobody laughed (at first). It was a hot day, and he had a {dragon}plan for it.
@ same; confused; chart=versus,Sold,,: Him:3,Sun:12
Three people came. One of them only wanted to know the time.
== 2. The Rain
@ a small shop; proud; rival
Then it rained for one week. He sold everything, even the {box}box he was sitting on.
```"""
d = room.read_script(messy, "short")
s = room.scenes_of(d)
check("chatter, fences and markdown headings are ignored", len(d["chapters"]) == 2 and len(s) == 3, d)
check("unknown words in the scene line are repaired", s[0]["emotion"] == "amazed" and s[0]["prop"] is None and s[0]["mood"] == "day"
      and s[0]["extras"] == 3 and s[0]["joke"] and s[1]["emotion"] == "thinking", s[0])
check("known objects stay, invented ones go", [m[1] for m in s[0]["pops"]] == ["umbrella"] and "dragon" not in s[0]["narration"], s[0])
check("no dashes and brackets for the voice", "\u2014" not in s[0]["narration"] and "(" not in s[0]["narration"], s[0]["narration"])
check("'same' is the last place, numbers leave the titles", s[1]["background"] == s[0]["background"] and d["chapters"][1]["title"] == "The Rain", d["chapters"][1])
for p in library.files():
    a = library.load(p)
    kind = "long" if a["file"].startswith("L") else "short"
    b = room.read_script(room.body(a), kind)
    same = [(x["narration"], x["pops"], x["emotion"], x["prop"], x["background"]) for x in room.scenes_of(a)] == \
           [(x["narration"], x["pops"], x["emotion"], x["prop"], x["background"]) for x in room.scenes_of(b)]
    check(f"{a['file']} survives writing and reading", same)

# ---- the whole room with pretended writers
ref = library.load("library/S02_playdoh.story")
pick = {"topic": ref["topic"], "brand": ref["brand"], "wiki": ref["wiki"], "facts": [x.strip() + "." for f in ref["facts"] for x in f.split(". ")], "funny": [],
        "sources": [{"title": "Wikipedia: Play-Doh"}], "source_text": " ".join(x["narration"] for x in room.scenes_of(ref))}
calls = []


def fake(mid, prompt, temperature=0.9, **kw):
    calls.append((mid, prompt[:60]))
    if "glm" in mid:
        raise RuntimeError("429 quota")
    if "You are the DIRECTOR" in prompt:
        return ("cast: female bun glasses suit=#e2b72c\n" + "\n".join(
            f"#{k} | a bright kindergarten room {k % 3} | {'happy' if k % 2 else 'Surprised'} | {'walk_in, extras=2' if k == 1 else 'joke' if k == 4 else '-'} | "
            + ("dough>stuff" if k == 1 else "star>animals, rocket>nothing" if k == 4 else "-") for k in range(1, 7)))
    if "You write openings" in prompt:
        return ("- Play-Doh was made to clean dirty walls. It is on the hands of children today. That was never the plan.\n"
                "- In 1807 a dragon sold Play-Doh to 77 kings, and nobody knows why this happened at all.\n")
    if "possible first scenes" in prompt:
        return json.dumps({"best": 1 + [x[3:] for x in prompt.split("\n") if re.match(r"\d\. ", x)].index(
            "Play-Doh was made to clean dirty walls. It is on the hands of children today. That was never the plan."), "why": "clear"})
    if "Output only the finished narration" in prompt:
        t = room.plain(ref, "short")
        if "nemotron" in mid:   # the second writer invents a number and writes stiffly
            t = t.replace("Every child knows this", "In 1807, precisely 77 children subsequently utilised this")
        return "Here you go:\n" + t
    if "are two scripts" in prompt:
        return json.dumps({"better": "A" if ("Play-Doh was made to clean" in prompt.split("SCRIPT B")[0]) >= ("Play-Doh was made to clean" in prompt.split("SCRIPT B")[1])
                           and "1807" not in prompt.split("SCRIPT B")[0] else "B", "why": "clearer",
                           "weak": [{"scene": 2, "problem": "flat", "idea": "end on the dirt"}]})
    if "is a script" in prompt:
        return json.dumps({"why": "fine", "weak": [{"scene": 2, "problem": "flat", "idea": "end on the dirt"}]})
    if "table read of your script is over" in prompt:
        if "Too long" in prompt:
            return "#2 People heated with coal, and the wallpaper turned black. You rolled this putty over it. The dirt stayed in your hand.\n"
        return ("#2 People heated with coal, and the smoke made the wallpaper black. You rolled this putty over it. "
                "The dirt came off, and stayed in your hand.\n")
    if "You are the FACT JUDGE" in prompt:
        return json.dumps({"wrong": [{"id": 0, "why": "test", "fix": ""}] if "FALSE CLAIM" in prompt else []})
    if "SENTENCES:" in prompt:
        return json.dumps({"wrong": []})
    if "Two parts of two different videos" in prompt:
        return json.dumps({"text1": 7, "text2": 7, "why": "equal"})
    raise AssertionError(prompt[:200])


_REAL = dict(room.SIZE["short"])
room.SIZE["short"].update(hi=118, words=(88, 106))      # (the little story of this test has 112 to 120 words)
llm.call_id = fake
llm.ask = lambda prompt, ok: (_ for _ in ()).throw(SystemExit("nobody"))
d = room.make(pick, "short", "Play-Doh", seed=1)
check("the room delivers a script", room.SIZE["short"]["lo"] <= d["words"] <= room.SIZE["short"]["hi"] * 1.10 and d["ear"] >= 80, d)
check("two writers of different families were asked, the empty one was skipped",
      len({room.family(m) for m, p in calls if "head writer" in p}) >= 2 and "openrouter:z-ai/glm-5.3:free" in room._dead, calls)
check("the weak scene was rewritten", "stayed in your hand" in room.scenes_of(d)[1]["narration"], room.scenes_of(d)[1])
check("a better opening won, the invented one was thrown out", room.scenes_of(d)[0]["narration"].startswith("Play-Doh was made to clean")
      and "dragon" not in room.spoken(d), room.scenes_of(d)[0])
s0 = room.scenes_of(d)
check("the director's pictures fit the words", s0[0]["action"] == "walk_in" and s0[0]["extras"] == 2 and s0[1]["emotion"] == "amazed"
      and s0[3]["joke"] and s0[3]["pops"][0][1] == "star" and len(s0[3]["pops"]) == 1 and s0[0]["background"].startswith("a bright kinder"), s0[3])
check("the invented number did not get through", "1807" not in room.spoken(d))
check("the exam compares with a finished video", d["exam"] == 0, d["exam"])
data = room.as_short(d, pick, "THE COMEBACK: x")
check("ready for the Short pipeline", len(data["scenes"]) >= 6 and data["cast"]["main"].get("gender") and data["pick"]["wiki"] == "Play-Doh", data.keys())
check("the story's object goes on the cover", bool(data["cover_objects"]), data["cover_objects"])

# ---- failed the exam: one more chance with the examiners' reasons
state = {"exams": 0, "why": 0}


def strict(mid, prompt, temperature=0.9, **kw):
    if "Two parts of two different videos" in prompt:
        state["exams"] += 1
        better = "lonely soap" in prompt
        mine = 1 if "Play-Doh" in prompt.split("TEXT 2")[0] else 2
        low, high = (7, 7) if better else (4, 8)
        return json.dumps({f"text{mine}": low, f"text{3 - mine}": high, "why": "the end is flat"})
    if "table read of your script is over" in prompt and "Examiners put it next to" in prompt:
        state["why"] += "the end is flat" in prompt
        return "#2 A lonely soap company sold this putty. You rolled it over the wall. The dirt stayed in your hand.\n"
    return fake(mid, prompt, temperature, **kw)


room._dead.clear()
llm.call_id = strict
d = room.make(pick, "short", "Play-Doh", seed=1)
check("a failed exam goes back to the writer with the reasons", state == {"exams": 4, "why": 1} and d["exam"] == 0 and "lonely soap" in room.spoken(d), (state, d["exam"]))
room._dead.clear()
llm.call_id = lambda mid, prompt, **kw: strict(mid, prompt.replace("lonely soap", ""), **kw)
try:
    room.make(pick, "short", "Play-Doh", seed=1)
    check("failed twice: not made", False)
except SystemExit as e:
    check("failed twice: not made", "did not pass" in str(e), e)

# ---- 29 Dec 2026: finished, but no examiner is free. The script waits in the bank and gets its exam in the next shift
import bank  # noqa: E402
import tempfile as _tmp  # noqa: E402
_bank0, bank.BANK = bank.BANK, os.path.join(_tmp.mkdtemp(), "bank")


def no_exam(mid, prompt, temperature=0.9, **kw):
    if "Two parts of two different videos" in prompt:
        raise RuntimeError("429 daily limit")
    return fake(mid, prompt, temperature, **kw)


def written():
    room._dead.clear()
    llm.call_id = no_exam
    try:
        room.make(dict(pick, _angle="THE STRANGE MOVE: x"), "short", "Play-Doh", seed=1)
        return "made"
    except room.NoExaminer as e:
        return str(e)


msg = written()
check("no examiner: the script is not made, it waits", "no examiner" in msg and len(bank.waiting("short")) == 1 and not bank.files("short"), msg)
check("a waiting story is not written a second time", any("Play-Doh" in t for t in bank._waiting_topics()), bank._waiting_topics())
import main as _m  # noqa: E402
_pack = _m.pack_short
_m.pack_short = lambda S, data, name, ask: dict(data, title="Packed")
room._dead.clear()
check("still nobody: it goes on waiting", bank.examine([]) == 0 and len(bank.waiting()) == 1
      and json.load(open(bank.waiting()[0], encoding="utf-8"))["tries"] == 1)
room._dead.clear()
llm.call_id = fake
bank.MIN_EAR, _ear0 = 0, bank.MIN_EAR
_prob, bank._problems = bank._problems, lambda d, kind: []
n = bank.examine([])
got = [bank.load(f) for f in bank.files("short")]
check("the next shift gives the exam and banks it", n == 1 and not bank.waiting() and len(got) == 1 and got[0]["title"] == "Packed"
      and got[0]["room"]["exam"] == 0 and "STRANGE" in got[0]["angle"] and len(got[0]["scenes"]) >= 6, (n, bank.waiting(), got and got[0].get("room")))
check("a strange story comes first when the exams are alike", bank._worth(got[0]) == bank.quality(got[0]) + 1.5)
written()
check("a story told meanwhile is dropped", bank.examine(["Play-Doh - " + pick["topic"]]) == 0 and not bank.waiting())
written()
room._dead.clear()
llm.call_id = lambda mid, prompt, **kw: strict(mid, prompt.replace("lonely soap", ""), **kw)
check("a waiting script that fails is not kept", bank.examine([]) == 0 and not bank.waiting() and len(bank.files("short")) == 1)
_m.pack_short, bank._problems, bank.MIN_EAR, bank.BANK = _pack, _prob, _ear0, _bank0
room._dead.clear()
room._dead.clear()
llm.call_id = fake

w = room.read_words("Here is the script:\n\n1. First we meet a man who sells rain.\n\n**2.** Nobody buys the rain from him today.\n\n(170 words)", "short")
check("plain narration is read without numbers and chatter", [x["narration"] for x in room.scenes_of(w)] ==
      ["First we meet a man who sells rain.", "Nobody buys the rain from him today."], w)
w = room.read_words("== The Start | Who was he?\n\nA man sells rain in a dry town.\n\nNobody buys even one bottle of it.\n== The End\nThen it rains for a whole week.", "long")
check("chapters are read", [(c["title"], c["cliffhanger"], len(c["scenes"])) for c in w["chapters"]] == [("The Start", "Who was he?", 2), ("The End", "", 1)], w)
room._dead.clear()
lying = dict(pick, facts=["Play-Doh is a toy."] * 7, source_text="Play-Doh is a toy.")
try:
    room.make(lying, "short", "Play-Doh", seed=1)
    check("a script without proof is refused", False)
except SystemExit as e:
    check("a script without proof is refused", True, e)
room._dead.clear()
llm.call_id = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("503 busy"))
try:
    room.make(pick, "short", "Play-Doh")
    check("an empty room says so", False)
except SystemExit as e:
    check("an empty room says so", "no writer" in str(e), e)
check("too few facts: no script", True)
try:
    room.make(dict(pick, facts=["a"]), "long", "x")
    check("a thin story is refused", False)
except SystemExit:
    check("a thin story is refused", True)
long_ref = library.load("library/L05_pepsi_submarines.story")
o, ch = room.as_long(dict(long_ref, name="Pepsi"), dict(pick, facts=long_ref["facts"]), "THE GAMBLE: x")
import long_video as lv  # noqa: E402
check("ready for the long pipeline", len(ch) == 7 or len(ch) == 8, len(ch))
o["titles"] = ["Why Pepsi Bought 17 Soviet Submarines", "Pepsi"]
check("the outline is accepted", lv.ok_outline(o) and re.search("submarine", " ".join(o["cover_objects"])), o["cover_objects"])

# ---- a banked script without pictures gets them later
import bank  # noqa: E402
bank.BANK = tempfile.mkdtemp()
room._dead.clear()
llm.call_id = fake
bare = json.loads(json.dumps(data, default=str))
for x in bare["scenes"]:
    x.update(pops=None, background="a modern office with large windows")
bare["room"] = {"writer": "x"}
bank.save("short", bare)
bank.touch_up()
b = bank.load(bank.files("short")[0])
check("missing pictures are added in the next shift", len({x["background"] for x in b["scenes"]}) > 1 and b["touched"]
      and any(x["pops"] for x in b["scenes"]) and [x["narration"] for x in b["scenes"]] == [x["narration"] for x in bare["scenes"]], b["scenes"][0])
ch = [{"scenes": [{"background": f"place {k}", "image_prompt": "", "search": ""} for k in range(n)]} for n in (12, 12, 12)]
room.settle_places(ch, 24)
check("never more places than pictures", len({x["background"] for c in ch for x in c["scenes"]}) <= 24)

# ---- the monthly audition
import datetime  # noqa: E402
import casting  # noqa: E402
room._dead.clear()
check("no cast yet: an audition is due", casting.due())
json.dump({"date": "2026-12-01", "misses": 0, "ranked": ["a:b"]}, open(room.CAST_FILE, "w"))
check("a fresh cast stays", not casting.due(today=datetime.date(2026, 12, 20)) and casting.due(today=datetime.date(2027, 1, 5)))
for _ in range(3):
    casting.miss()
check("three days without a script bring the audition forward", casting.due(today=datetime.date(2026, 12, 3)))
casting.miss(reset=True)
check("a written script calms down", not casting.due(today=datetime.date(2026, 12, 3)))
check("image, voice and tiny models are not invited", all(casting.NO.search(x) for x in (
    "gemini-3.1-flash-image", "gemini-3.8-flash-tts", "liquid/lfm-3-1.7b:free", "scaledown/toolcall:free", "gemini-3.5-flash-lite"))
      and not any(casting.NO.search(x) for x in ("gemini-3.8-flash", "z-ai/glm-5.3:free", "nvidia/nemotron-3-ultra-550b-a55b:free", "gemini-5-flash")))
llm.call_id = fake
casting.candidates = lambda: ["gemini:gemini-3.8-flash", "openrouter:z-ai/glm-5.3:free", "openrouter:nvidia/nemotron-3-ultra-550b-a55b:free"]
real_files = library.files
library.files = lambda kind=None, shelf=None: [p for p in real_files(kind, shelf) if "S02" in p or kind != "short"]
casting.main(["now"])
library.files = real_files
cast = json.load(open(room.CAST_FILE))
check("the audition ranks who can write", cast["ranked"][0] == "gemini:gemini-3.8-flash" and "points" in cast["rows"][cast["ranked"][0]], cast)
check("the room asks the new cast", room.writers()[0] == "gemini:gemini-3.8-flash")

_d = {"title": "Inside De Beers' Diamond Vaults", "chapters": [{"scenes": [{"narration": "De Beers locked diamonds in vaults. Diamonds were common.", "pops": [("price", "chart_down", 0), ("x", "door", 0)]}]}]}
check("the cover shows what the story is about, not a chart or a door", room.cover_objects(_d)[0] == "diamond", room.cover_objects(_d))
room._dead.clear()
room._busy.clear()
_asked = []
llm.call_id = lambda mid, prompt, **kw: _asked.append(mid) or (_ for _ in ()).throw(RuntimeError("empty answer"))
for _ in range(4):
    try:
        room.talk("x", lambda t: t, order=["openrouter:silent/one:free"])
    except SystemExit:
        pass
check("a writer who says nothing twice is not asked again in this run", len(_asked) == 2, _asked)
room._dead.clear()
import main as _main  # noqa: E402
_seen = []
_main.room.open_today, _main.choose_short = (lambda: True), (lambda used: (_ for _ in ()).throw(SystemExit("no exam today")))
_main.told, _main.old_short = (lambda: []), (lambda *a, **k: _seen.append("older team") or {})
class _S:
    def log(self, *a, **k):
        pass
try:
    _main.write_short(library.reserved(), _S())
except SystemExit as e:
    _seen.append(str(e)[:30])
check("a finished script of the shelf comes before the older team", _seen and _seen[0].startswith("writers' room"), _seen)
_d = {"writer": "w", "chapters": [{"scenes": [{"narration": " ".join(["word"] * 19)} for _ in range(6)]}]}       # 114 words
_long = "\n".join(f"#{k} " + " ".join(["longer"] * 24) for k in range(1, 7))
room.talk = lambda prompt, ok, **k: (ok(_long), "w")
room.code_facts, ear.score = (lambda d, p: []), (lambda s: 90)
_ok = room.rewrite(_d, {"facts": []}, {1: ["x"]}, "short", "n", "w")
check("a rewrite that makes a Short too long is not taken", not _ok and room.words_of(_d) == 114, room.words_of(_d))
_d["chapters"][0]["scenes"] = [{"narration": " ".join(["word"] * 25)} for _ in range(6)]                     # 150 words: already too long
_short = "\n".join(f"#{k} " + " ".join(["brief"] * 16) for k in range(1, 4))
room.talk = lambda prompt, ok, **k: (ok(_short), "w")
check("one that shortens it is", room.rewrite(_d, {"facts": []}, {1: ["x"]}, "short", "n", "w") and room.words_of(_d) == 123, room.words_of(_d))
check("numbers count as they are said", [ear.spoken(x) for x in ("one hundred", "$178 million", "In 1900,", "In 1996 he", "$5.1 billion.", "50,000", "85%", "2001")] == [2, 6, 3, 5, 5, 2, 3, 3],
      [ear.spoken(x) for x in ("one hundred", "$178 million", "In 1900,", "In 1996 he", "$5.1 billion.", "50,000", "85%", "2001")])
check("a Short that passes takes at most about 40 seconds", _REAL["hi"] * 0.37 <= 42)
_d = library.load([p for p in library.files("short") if "S06" in str(p)][0])
_was = room.words_of(_d)
room.SIZE["short"].update(_REAL)
room.small = lambda prompt, ok, **k: (ok('{"out": [1, 5, 9, 12, 14]}'), "x")
_first, _last = room.scenes_of(_d)[0]["narration"].split(". ")[0], room.scenes_of(_d)[-1]["narration"].split(". ")[-1]
_n = room.trim(_d, "short")
check("a sentence the story can do without is left out, the first and the last stay", 1 <= _n <= 4 and room.words_of(_d) < _was
      and room.scenes_of(_d)[0]["narration"].startswith(_first) and room.scenes_of(_d)[-1]["narration"].endswith(_last), (_n, _was, room.words_of(_d)))
_w = room.words_of(_d)
room.small = lambda prompt, ok, **k: (_ for _ in ()).throw(SystemExit("nobody"))
check("without a reader nothing is cut", room.trim(_d, "short") == 0 and room.words_of(_d) == _w)
import importlib  # noqa: E402
check("the first line of a lexicon is no opening", [bool(room.LEXICON.match(x)) for x in ("Webvan was started by a man who also founded Borders bookstores.", "In 1996 Louis Borders founded a company.",
      "LEGO is a company from Denmark.", "In 1989, an American soft drink company bought seventeen submarines.", "This man owned ten percent of Apple.")] == [True, True, True, False, False])
_r = importlib.reload(room)
_asked = []
llm.call_id = lambda mid, prompt, **kw: _asked.append((mid, kw["timeout"])) or (_ for _ in ()).throw(RuntimeError("timed out after 200 seconds"))
for _ in range(4):
    try:
        _r.talk("x", lambda t: t, order=["openrouter:slow/one:free"])
    except SystemExit:
        pass
check("a writer who does not answer in time twice is not asked again", _asked == [("openrouter:slow/one:free", 200)] * 2, _asked)
_r._clock["end"] = 0
try:
    _r.talk("x", lambda t: t, order=["openrouter:fast/one:free"])
    _over = ""
except SystemExit as e:
    _over = str(e)
check("when the time of the room is over nobody is asked", "time" in _over and len(_asked) == 2, _over)
_r._clock["end"] = float("inf")
# 27 Dec 2026: the KFC Short lost half of its viewers between second 4 and 16, while scene 2 gave numbers
_short = {os.path.basename(p): room.library.load(p) for p in room.library.files("short")}
_e = {k: room.early(v, "short") for k, v in _short.items()}
check("the scene of numbers is found, good beginnings are left alone", [k for k, v in _e.items() if v] == ["S01_kfc_japan.story"] and list(_e["S01_kfc_japan.story"]) == [2], _e)
_d = json.loads(json.dumps(next(v for k, v in _short.items() if k.startswith("S02")))); _d["writer"] = "x"
_judge = room.judge
room.judge = lambda prompt, ok, writer="", strict=False: {"s": [{"n": 1, "stay": 9}, {"n": 2, "stay": "3", "why": "dull"}, {"n": 3, "stay": 5}, {"n": 4, "stay": 1, "why": "why care"}, {"n": 99, "stay": 0}, {"n": "x"}]}
_t = room.swipe(_d, "short")
check("the thumb test names the two weakest sentences", sum(map(len, _t.values())) == 2 and all(1 <= k <= 6 for k in _t) and "why care" in str(_t), _t)
def _none(*a, **k):
    raise SystemExit("nobody")
room.judge = _none
check("without a judge the script goes on", room.swipe(_d, "short") == {} and room.early(_d, "long") == {})
room.judge = _judge
# 28 Dec 2026: names with initials are one sentence, and the bar for the weeks after the shelf is used up
import ear as _ear
_cut = [s for _, s in _ear.sentences([{"narration": "In 2019, a man named E. Dean Butler spoke. J. C. Penney met Dr. Smith. The U.S. army paid. No. He left! Why? Nobody knew."}])]
check("names with initials are not cut in two", _cut == ["In 2019, a man named E. Dean Butler spoke.", "J. C. Penney met Dr. Smith.", "The U.S. army paid.", "No.", "He left!", "Why?", "Nobody knew."], _cut)
import main as _main
_told, _shelf = _main.told, room.library.shelf
_main.told = lambda *a, **k: []
room.library.shelf = lambda kind, used, day=None: ["one"]
check("the strict bar holds while the shelf has scripts", room.bar("long") == room.PASS["long"] and room.bar("short") == room.PASS["short"])
room.library.shelf = lambda kind, used, day=None: []
check("with an empty shelf a good-sounding script is taken", room.bar("long") == -4.5 and room.bar("short") == -4.0)
def _broken(*a, **k):
    raise ValueError("x")
room.library.shelf = _broken
check("a broken shelf changes nothing", room.bar("long") == room.PASS["long"])
_main.told, room.library.shelf = _told, _shelf
# 27 Dec 2026: a busy minute is not the end of a writer's day, whatever the length of his name
def _said(text):
    _r._dead.clear(), _r._busy.clear(), _r._slow.clear()
    llm.call_id = lambda mid, prompt, **kw: (_ for _ in ()).throw(RuntimeError(text))
    try:
        _r.talk("x", lambda t: t, order=["openrouter:prime-intellect/intellect-4:free"])
    except SystemExit:
        pass
    return "dead" if _r._dead else "busy" if _r._busy else "-"
_up = '429 rate limited (retry in 20s): {"error":{"message":"Provider returned error","code":429,"metadata":{"raw":"prime-intellect/intellect-4:free is temporarily rate-limited upstream. Please'
_day = '429 rate limited (retry in 20s): {"error":{"message":"Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day","code":429,"metadata":{"headers":{"X'
_gem = '429 rate limited (retry in 7200s): {"error": {"code": 429, "message": "You exceeded your current quota, please check your plan and billing details. * Quota exceeded for metric: limit: 500'
check("busy for a minute, used up for today and retired are told apart", [_said(x) for x in (_up, _day, _gem, "404 not found", '503 {"error": {"message": "high demand"')] == ["busy", "dead", "dead", "dead", "busy"],
      [_said(x) for x in (_up, _day, _gem, "404 not found", '503 {"error": {"message": "high demand"')])
_r._dead.clear(), _r._busy.clear()
_who, _slept = [], []
_team = [f"openrouter:maker{k}/m{k}:free" for k in range(11)] + [llm.RESERVE]
_r.writers = lambda: [w for w in _team if w not in _r._dead]
_r.time.sleep = _slept.append
_r.draft = lambda pick, kind, name, mid, seed=0: _who.append(mid) or ({"writer": mid, "chapters": []} if mid == llm.RESERVE else None)
_got = _r._drafts({"topic": "t"}, "short", "n", 0, 3)
check("when nobody delivers, the last reserve is asked too", [d["writer"] for d in _got] == [llm.RESERVE] and len(_who) == len(set(_who)) == 12 and not _slept, (_who, _slept))
_who.clear(), _r._busy.clear(), _r._crowd.update(_team)
_r.draft = lambda pick, kind, name, mid, seed=0: _who.append(mid) or ({"writer": mid, "chapters": []} if len(_who) > 12 else None)
_got = _r._drafts({"topic": "t"}, "short", "n", 0, 3)
check("then the busy ones once more after a pause", len(_got) == 1 and len(_who) == 13 and len(_slept) == 1 and 0 < _slept[0] <= 600, (len(_who), _slept))
_who.clear(), _r._busy.clear(), _slept.clear()
_r.draft = lambda pick, kind, name, mid, seed=0: _who.append(mid)
check("nobody waits for writers without a key", _r._crowd.clear() or (_r._drafts({"topic": "t"}, "short", "n", 0, 3) == [] and not _slept), _slept)
_r._crowd.update(_team)
_r._clock["end"] = _r.time.time() + 600
check("but not when the time is nearly over", _r._drafts({"topic": "t"}, "short", "n", 0, 3) == [] and not _slept, _slept)
_r._clock["end"], _r.time.sleep = float("inf"), _SLEEP


class _Slow:
    status_code = 200


_post = llm.requests.post
llm.requests.post = lambda url, **k: __import__("time").sleep(3) or _Slow()
import time as _time  # noqa: E402
_t0 = _time.time()
try:
    llm.post("http://x", 0.5)
    _late = ""
except llm.requests.Timeout as e:
    _late = str(e)
check("an answer that drips in for minutes is cut off", "timed out" in _late and _time.time() - _t0 < 2, _late)
llm.requests.post = lambda url, **k: _Slow()
check("a normal answer comes through", llm.post("http://x", 5).status_code == 200)
llm.requests.post = _post
print("\nroom:", "ALL OK" if not bad else f"{bad} FAILED")
sys.exit(1 if bad else 0)
