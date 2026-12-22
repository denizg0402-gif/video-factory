"""The hand-written scripts, the objects that pop up, and their connection to both pipelines (offline).

    python tests/library_test.py
"""
import datetime
import json
import os
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
sys.modules.setdefault("edge_tts", types.ModuleType("edge_tts"))

import library  # noqa: E402
import objects  # noqa: E402

library.TRIES = os.path.join(tempfile.mkdtemp(), "tries.json")
bad = 0


def check(name, ok, info=""):
    global bad
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  -> {info}"))
    bad += 0 if ok else 1


# ---- every script on the shelf is flawless
wikis = []
for p in library.files():
    d = library.load(p)
    kind = "long" if d["file"].startswith("L") else "short"
    probs = library.problems(d, kind)
    check(f"script {d['file']}", not probs, probs[:4])
    wikis.append(d["wiki"].lower())
    cov = [f"{a} {b}" for a, b in d["covers"]]
    check(f"  covers differ {d['file']}", len(set(cov)) == len(cov))
check("every story has its own Wikipedia page", len(set(wikis)) == len(wikis), wikis)
check("the file format guide is no script", all(p.endswith(".story") for p in library.files()))

# ---- choosing: file order, seasonal first, used never again, broken ones skipped
day = datetime.date(2026, 12, 24)
names = [d["file"] for d in library.shelf("short", [], day)]
if any(n.startswith("S01") for n in names):
    check("Christmas story comes first on 24 Dec", names[0].startswith("S01"), names[:2])
    check("no Christmas story in March", not any(n.startswith("S01") for n in
          [d["file"] for d in library.shelf("short", [], datetime.date(2027, 3, 3))]))
longs = library.shelf("long", [], day)
if longs:
    first = longs[0]
    used = [library.entry(first)]
    rest = [d["file"] for d in library.shelf("long", used, day)]
    check("a used story is gone", first["file"] not in rest)
    for _ in range(library.MAX_TRIES):
        library.take("long", [], day)
    check("a story that failed three times is skipped",
          first["file"] not in [d["file"] for d in library.shelf("long", [], day)])
    check("tries are counted", json.load(open(library.TRIES))[first["file"]] == library.MAX_TRIES)
os.environ["NO_LIBRARY"] = "1"
check("the shelf can be switched off", library.take("long", [], day) is None)
del os.environ["NO_LIBRARY"]
check("season over New Year", library.in_season({"season": "12-28..01-03"}, datetime.date(2027, 1, 2)) is True)
check("reserved names every story", len(library.reserved()) == len(library.files()))

# ---- shapes for the pipelines
import long_video as lv  # noqa: E402
import main  # noqa: E402
for p in library.files("long"):
    o, chapters = library.as_long(library.load(p))
    keep = json.loads(json.dumps(o["chapters"]))
    ok = lv.ok_outline(dict(o, titles=[o["title"]] + o["alt_titles"]))
    check(f"outline accepted {os.path.basename(p)}", ok and [c["title"] for c in o["chapters"]] == [c["title"] for c in keep])
    check("  every scene is clean", all(main.clean_scene(dict(s)) for c in chapters for s in c))
    check("  history entry is recognised", library.agents_used(o) if hasattr(library, "agents_used") else True)
    e = main.history_entry(o["brand"], o["topic"], o["_pick"])
    check("  written history = shelf entry", e == library.entry(library.load(p)), e)
for p in library.files("short"):
    d = library.as_short(library.load(p))
    e = main.history_entry(d["brand"], d["topic"], d["pick"])
    check(f"short {os.path.basename(p)} history", e == library.entry(library.load(p)), e)
    check("  hook words", 2 <= len(d["hook_text"].split()) <= 6, d["hook_text"])
    check("  voice text survives", all(main.speakable(s["narration"]).split() for s in d["scenes"]))

# ---- objects
for n in objects.O:
    img = objects.draw(n, 90)
    check(f"object {n}", img.mode == "RGBA" and img.getbbox() is not None and img.height > 60)
check("keywords point to real objects", all(objects.exists(v) for v in objects.KEYWORDS.values() if v),
      [v for v in objects.KEYWORDS.values() if v and not objects.exists(v)])
text, marks = objects.unmark("Sony showed a new {console}console, and then a {cat}cat's toy.")
check("marks leave the text clean", text == "Sony showed a new console, and then a cat's toy.", text)
W = [(w, i * 0.5, i * 0.5 + 0.4) for i, w in enumerate("Sony showed a new console and then a cats toy for all of us here today".split())]
r = objects.pops(W, 9.0, marks)
check("an object appears on its word", r and r[0][1] == "console" and abs(r[0][0] - 1.95) < 0.02, r)
check("the second mark too", len(r) >= 2 and r[1][1] == "cat", r)
split = W[:3] + [("brand", 1.5, 1.7), ("new", 1.7, 1.9)] + [(w, a + 1, b + 1) for w, a, b in W[4:]]
r = objects.pops(split, 10.0, marks)
check("still on the word when the voice splits words", r and abs(r[0][0] - 2.95) < 0.02, r)
check("nothing during the opening words", all(t >= 3.0 for t, _ in objects.pops(W, 9.0, marks, start=3.0)))
check("nothing at the very end", all(t <= 9.0 - 0.9 for t, _ in objects.pops(W, 9.0, marks)))
mem = {"scene": 0, "last": {}, "count": {}}
K = [(w, i * 0.5, i * 0.5 + 0.4) for i, w in enumerate("The bank was old and the people in it were very quiet all day long".split())]
hits = [bool(objects.pops(K, 8.0, memory=mem)) for _ in range(20)]
check("an automatic object is not repeated all the time", hits[0] and sum(hits) == 3 and not any(hits[1:5]), hits)
check("springs in, stays, leaves", objects.scale_at(-0.1) == 0 and objects.scale_at(0.05) < 0.9 < objects.scale_at(1.0)
      and objects.scale_at(objects.POP_SEC + 0.01) == 0)

# ---- the search desk keeps only searches that fit
import search_desk  # noqa: E402
search_desk._ask = lambda q, country="US": ["monopoly history", "who invented monopoly", "monopoly go cheats", "monopoly song",
                                            "how to win monopoly", "scrabble history", "monopoly \u0438\u0433\u0440\u0430"]
f = search_desk.suggestions("Monopoly")
check("search phrases", f[:2] == ["monopoly history", "who invented monopoly"] and "scrabble history" not in f
      and not any("cheat" in x or "song" in x for x in f), f)


def _down(q, country="US"):
    raise OSError("no network")


search_desk._ask = _down
check("no answer, no problem", search_desk.suggestions("Monopoly") == [] and search_desk.prompt_line([]) == "")
sm = library.sample(2, "Monopoly")
check("a style passage from another story", (not library.files("long")) or (90 < len(sm.split()) < 230 and "Magie" not in sm), sm[:80])

# ---- never on a face
import scene  # noqa: E402
for w, h, xs in ((1280, 720, [0.68]), (1280, 720, [0.68, 0.24]), (1080, 1920, [0.5]), (1080, 1920, [0.72, 0.24]),
                 (1280, 720, [0.2])):
    size = h * (0.92 if w > h else 0.66)
    feet = h * (1.0 if w > h else 0.9)
    placed = [({}, x * w, feet, size) for x in xs]
    ps = h * (0.40 if w > h else 0.195)
    side = None
    for z in (1.0, 1.25, 1.5):
        cx = xs[0] * w if z > 1 else w / 2
        x0 = min(max(0, cx - w / z / 2), w - w / z)
        y0 = 0 if z == 1 else feet - size * 0.95 - h * 0.03
        (px, py), side = scene._pop_spot(w, h, ps, placed, {}, x0, max(0, y0), z, side)
        inside = ps * 0.4 <= px <= w - ps * 0.4 and ps * 0.4 <= py <= h - ps * 0.4
        head = (placed[0][1] - x0) * z
        clear = abs(px - head) > size * z * 0.2 or h > w
        check(f"spot {w}x{h} {xs} zoom {z}", inside and clear, (px, py, head))

print("\nlibrary:", "ALL OK" if not bad else f"{bad} FAILED")
sys.exit(1 if bad else 0)
