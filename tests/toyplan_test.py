"""The 3D director (toyplan.py) and the bridge (toyfilm.py), offline: every script of the shelf gets a complete shooting plan."""
import ast
import json
import os
import re
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.modules.setdefault("edge_tts", types.ModuleType("edge_tts"))
import library  # noqa: E402
import main  # noqa: E402
import objects  # noqa: E402
import toyfilm  # noqa: E402
import toyplan  # noqa: E402
from PIL import Image  # noqa: E402

FAILS = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -> {str(info)[:300]}"))
    if not cond:
        FAILS.append(name)


def spoken(text, wps=3.05):
    out, t = [], 0.05
    for w in text.split():
        d = max(0.12, (0.10 + 0.052 * len(w)) * 2.9 / wps * 0.86)
        out.append((w, round(t, 3), round(t + d * 0.93, 3)))
        t += d + (0.35 if w[-1] in ".!?" else 0.15 if w[-1] in ",;:" else 0)
    return out, round(t + 0.12, 3)


source = open(os.path.join(ROOT, "toy", "acts.py"), encoding="utf-8").read()
acts = set(re.findall(r"[a-z]+", re.search(r"for f in \(([^)]*)\)", source).group(1)))
places = set(re.findall(r'"(\w+)": \w+', re.search(r"PLACES = \{(.*?)\}", open(os.path.join(ROOT, "toy", "sets.py"), encoding="utf-8").read(), re.S).group(1)))
models = set(re.findall(r'"(\w+)": _\w+', open(os.path.join(ROOT, "toy", "things.py"), encoding="utf-8").read()))
for name in ("toy.py", "actor.py", "sets.py", "things.py", "acts.py", "film.py", "catalog.py"):
    ast.parse(open(os.path.join(ROOT, "toy", name), encoding="utf-8").read())
check("the toy box knows today's objects", json.loads(json.dumps(toyplan.vocab())) == json.load(open(os.path.join(ROOT, "toy", "vocab.json"), encoding="utf-8")),
      "run: python toyplan.py")
drawable = models | set(objects.O)
kinds = {}
for path in library.files("short"):
    d = library.as_short(library.load(path))
    voiced = [(*spoken(main.speakable(s["narration"])), None) for s in d["scenes"]]
    total = sum(v[1] for v in voiced)
    levels = [0.5] * (round(total * toyplan.FPS) + 3)
    r = toyplan.build(d["scenes"], voiced, main.make_cast(d, 1920, 1080), d["title"], d.get("brand", ""), d.get("cover_objects") or (), levels)
    shots, plan = r["plan"]["shots"], r["plan"]
    film, name = shots[:-1], os.path.basename(path)
    ok = film[0]["f0"] == 0 and all(a["f0"] + a["n"] == b["f0"] for a, b in zip(film, film[1:])) and film[-1]["f0"] + film[-1]["n"] == plan["frames"]
    check(f"{name}: every picture belongs to exactly one shot", ok)
    check(f"{name}: known plays, places and things", all(s["act"] in acts and s["place"] in places and (not s.get("name") or s["name"] in drawable) for s in shots),
          [(s["act"], s["place"], s.get("name")) for s in shots if s["act"] not in acts or s["place"] not in places or (s.get("name") and s["name"] not in drawable)])
    check(f"{name}: no long shots, no flashes", max(s["sec"] for s in film) <= 3.9 and min(s["sec"] for s in film) >= 0.9, [(s["act"], s["sec"]) for s in film if s["sec"] > 3.9 or s["sec"] < 0.9])
    check(f"{name}: begins and ends with the same picture", film[0]["act"] == film[-1]["act"] == "loop" and film[-1].get("ending") and all(
        film[0].get(k) == film[-1].get(k) for k in ("name", "seed", "set_seed", "place", "mood", "emo", "colors")))
    check(f"{name}: the voice moves the mouth in every shot", all(len(s["voice"] or []) == s["n"] for s in film))
    check(f"{name}: sounds and silence inside the video", all(0 <= t <= total + 1 for t, _ in r["sfx"]) and all(b > a for a, b in r["mute"]))
    check(f"{name}: the plan is plain JSON", json.loads(json.dumps(plan)) == json.loads(json.dumps(plan)) and shots[-1]["act"] == "cover" and shots[-1]["f0"] == plan["frames"])
    for s in film:
        kinds[s["act"]] = kinds.get(s["act"], 0) + 1
        if s["act"] == "words":
            check(f"{name}: words land inside their shot", all(0 <= t < s["sec"] for _, t in s["words"]), s)
print(kinds)
check("many different plays, not a talking head", len(kinds) >= 10 and kinds.get("talk", 0) < 0.42 * sum(kinds.values()), kinds)
check("places are understood", [toyplan.place_for(x) for x in ("a crowded harbour in Odessa", "a chemistry laboratory", "a small bedroom", "a courtroom in New York",
                                                              "a big toy factory", "the trading floor with many screens")] == ["harbor", "lab", "home", "court", "factory", "tech"])
check("the plate comes once the story has given something", toyplan.plate_time([(0, 9), (24, 27.6), (30, 31)], 50) == 24.05 and toyplan.plate_time([(0, 9)], 50) is None)

# long videos: chapter cards, open questions, two covers, figures on twos
for path in library.files("long")[:4]:
    o, chapters = library.as_long(library.load(path))
    flat, said = [], []
    for ci, scenes in enumerate(chapters):
        if ci:
            flat.append({"card": o["chapters"][ci]["title"], "number": ci + 1})
            said.append(([], 1.3, None))
        for si, sc in enumerate(scenes):
            flat.append(dict(sc, narration=main.speakable(sc["narration"]), ask=o["chapters"][ci].get("cliffhanger") if si == len(scenes) - 1 and ci < len(chapters) - 1 else ""))
            said.append((*spoken(flat[-1]["narration"], 2.8), None))
    total = sum(v[1] for v in said)
    r = toyplan.build(flat, said, main.make_cast(o, 720), o["title"], o.get("brand", ""), o.get("cover_objects") or (), [0.5] * (round(total * 24) + 3), vertical=False, fps=24, scale=0.67)
    plan, name = r["plan"], os.path.basename(path)
    film = plan["shots"][:-2]
    check(f"{name}: no gap, no overlap, two covers", film[0]["f0"] == 0 and all(a["f0"] + a["n"] == b["f0"] for a, b in zip(film, film[1:])) and film[-1]["f0"] + film[-1]["n"] == plan["frames"]
          and [s["f0"] for s in plan["shots"][-2:]] == [plan["frames"], plan["frames"] + 1])
    check(f"{name}: known plays, places and things", all(s["act"] in acts and s["place"] in places and (not s.get("name") or s["name"] in drawable) for s in plan["shots"]))
    check(f"{name}: a card for every chapter, a question before it", sum(s["act"] == "card" for s in film) == len(chapters) - 1 and sum(s["act"] == "ask" for s in film) >= len(chapters) - 3)
    check(f"{name}: no shot is long", max(s["sec"] for s in film) <= 4.2, [(s["act"], s["sec"]) for s in film if s["sec"] > 4.2])
    talk = sum(s["act"] == "talk" for s in film) / len(film)
    check(f"{name}: not a talking head", talk < 0.5, round(talk, 2))
    drawn = len(toyfilm.wanted(plan))
    check(f"{name}: about half of the pictures are drawn", 0.48 < drawn / plan["frames"] < 0.72, drawn)
    print(f"   {name}: {len(film)} shots in {total:.0f} s, {drawn} of {plan['frames']} pictures drawn, talk {talk:.0%}")

# the storyboard: what a model answers is checked line by line
import storyboard  # noqa: E402
sc = [dict(narration="He sold it for one dollar. Nobody laughed. Then the bank said no. Two people died that night. He bought a car and he drove to the factory.")]
got = storyboard.read("""#1 | give apple | sold | sad
#2 | laugh | laughed | sad
#3 | stamp NO | no | shocked
#4 | laugh | died | sad
#4 | stamp FIRST | night | sad
#5 | travel banana | car | happy
#5 | travel car | drove | excited
#5 | hold unicorn | factory | happy
#9 | walk | he | happy
#1 | dance | sold | happy""", sc)[0]
check("the storyboard is checked", [(m[3], m[4], m[1]) for m in got] == [("give", "apple", "sold"), ("stamp", "NO", "no"), ("travel", "car", "drove")], got)
check("every play of the storyboard exists in the studio", all(storyboard.act(k, "car phone", "happy")["act"] in acts for k in storyboard.PLAYS if k != "say"))
pose = set(re.findall(r'"(\w+)": \(\(|"(\w+)": \(REST', open(os.path.join(ROOT, "toy", "actor.py"), encoding="utf-8").read()))
pose = {x for y in pose for x in y if x}
check("every gesture exists in the studio", set(storyboard.HANDS) | {q for _r, q in toyplan.SAYS} <= pose, (set(storyboard.HANDS) | {q for _r, q in toyplan.SAYS}) - pose)

# the bridge: ranges, holes, the way back
os.chdir(tempfile.mkdtemp())
toyfilm.DIR.mkdir()
(toyfilm.DIR / "plan.json").write_text(json.dumps({"frames": 100, "w": 90, "h": 160, "fps": 24}))
p = toyfilm.parts(18)
check("the work is divided without gaps, the cover included", p[0][0] == 0 and p[-1][1] == 100 and all(a[1] + 1 == b[0] for a, b in zip(p, p[1:])), p)
os.makedirs("frames/x")
noise = Image.effect_noise((90, 160), 90).convert("RGB")
for k in range(101):
    if k not in (40, 41):
        noise.save(f"frames/x/{k:05d}.png")
files, _ = toyfilm.found("frames", 100)
check("a tiny hole is bridged and reported", files and files[40].endswith("00039.png") and toyfilm.missing("frames") == ([[40, 41]], 2), files and files[40])
for k in range(10, 40):
    os.remove(f"frames/x/{k:05d}.png")
check("too much is missing: no film", toyfilm.found("frames", 100)[0] is None)
os.environ["TOY3D"] = "0"
check("a rehearsal can switch it off", not toyfilm.on("short"))
print(json.dumps({"failed": FAILS}))
sys.exit(1 if FAILS else 0)
