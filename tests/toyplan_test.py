"""The 3D director (toyplan.py) and the bridge (toyfilm.py), offline: every script of the shelf gets a complete shooting plan."""
import ast
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.modules.setdefault("edge_tts", types.ModuleType("edge_tts"))
import cuts  # noqa: E402
import library  # noqa: E402
import fx  # noqa: E402
import main  # noqa: E402
import stagecraft  # noqa: E402
import numpy as np  # noqa: E402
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


acts = set()
for name, table in (("acts.py", r"for f in \(([^)]*)\)"), ("acts2.py", r"for f in \(([^)]*)\)")):
    acts |= set(re.findall(r"[a-z]+(?:_[a-z]+)?", re.search(table, open(os.path.join(ROOT, "toy", name), encoding="utf-8").read().split("ACTS")[-1] if name == "acts2.py" else re.search(r"(?m)^ACTS = .*$", open(os.path.join(ROOT, "toy", name), encoding="utf-8").read()).group(0)).group(1)))
places = set()
for name, table in (("sets.py", "PLACES"), ("places.py", "PLACES2")):
    places |= set(re.findall(r'"(\w+)": [\w_]+', re.search(table + r" = \{(.*?)\}\n", open(os.path.join(ROOT, "toy", name), encoding="utf-8").read(), re.S).group(1)))
models = set(re.findall(r'"(\w+)": _\w+', open(os.path.join(ROOT, "toy", "things.py"), encoding="utf-8").read()))
for name in ("toy.py", "actor.py", "sets.py", "things.py", "acts.py", "acts2.py", "film.py", "catalog.py", "flow.py", "kit.py", "places.py"):
    ast.parse(open(os.path.join(ROOT, "toy", name), encoding="utf-8").read())
check("the toy box knows today's objects", json.loads(json.dumps(toyplan.vocab())) == json.load(open(os.path.join(ROOT, "toy", "vocab.json"), encoding="utf-8")),
      "run: python toyplan.py")
drawable = models | set(objects.O)
# 28 Dec 2026: a story about a pink pen showed a blue pen, and a car behind it
check("a thing has the colour of the story", toyplan.paints("How Bic Turned a Pink Pen Into a Flop", ["The blue pen"], "pen") == {"pen": toyplan.HUES["pink"]} and toyplan.paints("x", ["It came in pink and purple."], "pen") == {"pen": toyplan.HUES["pink"]})
check("a colour said about something else stays there", toyplan.paints("x", ["The smoke made the wallpaper black. You rolled this putty over it."], "dough") == {} and toyplan.paints("x", ["They made it pink."], "pen") == {"pen": toyplan.HUES["pink"]})
check("sayings are no colours", toyplan.paints("x", ["The year ended in the red.", "He sold black market shoes.", "It was Black Friday."], "sneaker") == {} and toyplan.paints("", [None], None) == {})
check("cars are only for stories about cars", bool(toyplan.CARS.search("A car dealer")) and not toyplan.CARS.search("The carpet of Oscar cartoons"))
check("the opening words name the brand", main.hook_words("Bic", ["FOR HER", "MUSEUM OF FAILURE"]) == "Bic FOR HER\nMUSEUM OF FAILURE" and main.hook_words("KFC", ["KFC FOR CHRISTMAS?", ""]) == "KFC FOR CHRISTMAS?" and main.hook_words("", []) == "")
_w, _x = spoken("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty", 2.6)
_slow, _fast = toyplan._starts(_w, _x, []), toyplan._starts(_w, _x, [], 15.0)
check("the first seconds of a Short get a new picture sooner", len(_fast) > len(_slow) and max(b - a for a, b, _ in _fast) <= toyplan.EARLY_MAX + 0.01 and min(b - a for a, b, _ in _fast) >= toyplan.SHOT_MIN - 0.01, (_slow, _fast))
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
    check(f"{name}: known cuts, none longer than its shot", all((s.get("cut") or "cut") in cuts.LENGTH and cuts.LENGTH[s.get("cut") or "cut"] < s["n"] for s in film) and len({s.get("cut") for s in film}) >= 4,
          [s.get("cut") for s in film])
    check(f"{name}: the voice moves the mouth in every shot", all(len(s["voice"] or []) == s["n"] for s in film if not s.get("who")) and sum(bool(s.get("who")) for s in film) <= 0.3 * len(film))
    runs, longest = 0, 0
    for a_, b_ in zip(film, film[1:]):
        runs = runs + 1 if a_["place"] == b_["place"] and b_["place"] != "studio" else 0
        longest = max(longest, runs)
    check(f"{name}: the story travels", len({s["place"] for s in film}) >= 6 and longest <= 2, ([s["place"] for s in film]))
    story = stagecraft.relevance(" ".join([d["title"]] + [s["narration"] for s in d["scenes"]]))
    odd = [s["place"] for s in film if s["place"] != "studio" and stagecraft.CONTEXT[s["place"]][0] < 5 and not story.get(s["place"]) and s["place"] not in [toyplan.place_for(x.get("background")) for x in d["scenes"]]
           and not any(s["place"] in stagecraft.spoken_place(x.get("background")) for x in d["scenes"])]
    check(f"{name}: no place without a reason", len(odd) <= 1, odd)
    check(f"{name}: sounds and silence inside the video", all(0 <= t <= total + 1 for t, _ in r["sfx"]) and all(b > a for a, b in r["mute"]))
    check(f"{name}: the plan is plain JSON", json.loads(json.dumps(plan)) == json.loads(json.dumps(plan)) and shots[-1]["act"] == "cover" and shots[-1]["f0"] == plan["frames"])
    for s in film:
        kinds[s["act"]] = kinds.get(s["act"], 0) + 1
        if s["act"] == "words":
            check(f"{name}: words land inside their shot", all(0 <= t < s["sec"] for _, t in s["words"]), s)
print(kinds)
check("many different plays, not a talking head", len(kinds) >= 10 and kinds.get("talk", 0) < 0.42 * sum(kinds.values()), kinds)
asked = {"a crowded harbour in Odessa": "port harbor", "a chemistry laboratory": "lab", "a small bedroom": "bedroom", "a courtroom in New York": "court city", "a big toy factory": "factory", "the trading floor with many screens": "headquarters tech",
         "snow in the Alps": "snow mountains", "a gas station in Kentucky": "gas", "the first astronauts": "moon", "his father's farm": "farm"}
check("places are understood", all(toyplan.place_for(k) in v.split() for k, v in asked.items()), {k: toyplan.place_for(k) for k in asked})
check("every place of the tables is built", stagecraft.PLACES | {"studio"} == places and all(set(p) <= places for _r, p in stagecraft.WORDS) and set(stagecraft.COUSINS) == stagecraft.PLACES
      and all(set(v.split()) <= places for v in stagecraft.COUSINS.values()), stagecraft.PLACES ^ places)
check("every place has a meaning and a weight", set(stagecraft.CONTEXT) == stagecraft.PLACES and all(1 <= w <= 10 and what for w, what in stagecraft.CONTEXT.values()))
check("a place without connection to the story stays out", not stagecraft.belongs("moon", "He sold it for 800 dollars", {}) and stagecraft.belongs("moon", "NASA took it to the moon") and stagecraft.belongs("office")
      and not stagecraft.belongs("cinema", "", {}) and stagecraft.belongs("cinema", "", stagecraft.relevance("They made a movie about it")))
check("the plate comes once the story has given something", toyplan.plate_time([(0, 9), (24, 27.6), (30, 31)], 50) == 24.05 and toyplan.plate_time([(0, 9)], 50) is None)

# long videos: chapter cards, open questions, two covers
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
    r = toyplan.build(flat, said, main.make_cast(o, 720), o["title"], o.get("brand", ""), o.get("cover_objects") or (), [0.5] * (round(total * toyplan.FPS) + 3), vertical=False)
    plan, name = r["plan"], os.path.basename(path)
    film = plan["shots"][:-2]
    check(f"{name}: no gap, no overlap, two covers", film[0]["f0"] == 0 and all(a["f0"] + a["n"] == b["f0"] for a, b in zip(film, film[1:])) and film[-1]["f0"] + film[-1]["n"] == plan["frames"]
          and [s["f0"] for s in plan["shots"][-2:]] == [plan["frames"], plan["frames"] + 1])
    check(f"{name}: known plays, places and things", all(s["act"] in acts and s["place"] in places and (not s.get("name") or s["name"] in drawable) for s in plan["shots"]))
    check(f"{name}: a card for every chapter, a question before it", sum(s["act"] == "card" for s in film) == len(chapters) - 1 and sum(s["act"] == "ask" for s in film) >= len(chapters) - 3)
    check(f"{name}: no shot is long", max(s["sec"] for s in film) <= 4.2, [(s["act"], s["sec"]) for s in film if s["sec"] > 4.2])
    check(f"{name}: the story travels", len({s["place"] for s in film}) >= 18, len({s["place"] for s in film}))
    talk = sum(s["act"] == "talk" for s in film) / len(film)
    check(f"{name}: not a talking head", talk < 0.5, round(talk, 2))
    print(f"   {name}: {len(film)} shots in {total:.0f} s, {plan['frames'] // plan['base']} of {plan['frames']} pictures drawn, talk {talk:.0%}")

# the storyboard: what a model answers is checked line by line
import storyboard  # noqa: E402
sc = [dict(narration="He sold it for one dollar. Nobody laughed. Then the bank said no. Two people died that night. He bought a car and he drove to the factory.")]
got = storyboard.read("""#1 | give apple | sold | sad | market | customer
#2 | laugh | laughed | sad
#3 | stamp NO | no | shocked | mars | king of france
#4 | laugh | died | sad
#4 | stamp FIRST | night | sad
#5 | travel banana | car | happy
#5 | travel car | drove | excited
#5 | hold unicorn | factory | happy
#9 | walk | he | happy
#1 | dance | sold | happy""", sc)[0]
check("the storyboard is checked", [(m[3], m[4], m[1], m[6], m[7]) for m in got] == [("give", "apple", "sold", "market", "customer"), ("stamp", "NO", "no", "", ""), ("travel", "car", "drove", "", "")], got)
check("every play of the storyboard exists in the studio", all(storyboard.act(k, "car phone", "happy")["act"] in acts for k in storyboard.PLAYS if k != "say"))
pose = set(re.findall(r'"(\w+)": \(\(|"(\w+)": \(REST', open(os.path.join(ROOT, "toy", "actor.py"), encoding="utf-8").read()))
pose = {x for y in pose for x in y if x}
check("every gesture exists in the studio", set(storyboard.HANDS) | {q for _r, q in toyplan.SAYS} <= pose, (set(storyboard.HANDS) | {q for _r, q in toyplan.SAYS}) - pose)

# the bridge: ranges, pieces with cuts, holes, the way back
os.chdir(tempfile.mkdtemp())
toyfilm.DIR.mkdir()
names = [k for k in cuts.LENGTH if k != "cut"]
film = [{"f0": 90 * k, "n": 90, "cut": names[k % len(names)] if k else None} for k in range(len(names) + 1)]
n_all = 90 * len(film)
small = {"frames": n_all, "w": 90, "h": 160, "fps": 60, "base": 3, "scale": 4 / 3, "out": [180, 320], "covers": 1, "bands": [[255, 255, 255], [240, 180, 50]],
         "shots": film + [{"f0": n_all, "n": 1}]}
(toyfilm.DIR / "plan.json").write_text(json.dumps(small))
total = n_all / 60
(toyfilm.DIR / "finish.json").write_text(json.dumps({"kind": "short", "total": total, "plates": [2.0], "covers": [], "name": "T", "badge": [[1, 2, 3], [4, 5, 6]], "title": "T"}))
(toyfilm.DIR / "captions.ass").write_text("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, Alignment, MarginV\nStyle: D,Arial,90,&H00FFFFFF,2,400\n\n"
                                          f"[Events]\nFormat: Layer, Start, End, Style, Text\nDialogue: 0,0:00:00.00,0:00:{total:05.2f},D,HELLO\n")
for wav in ("voice", "bed", "sfx"):
    fx.write_wav(toyfilm.DIR / f"{wav}.wav", (np.random.default_rng(1).normal(0, 0.05, (int(fx.SR * total), 2))).astype("float32"))
p = toyfilm.parts(6)
good = set(toyfilm.seams(small))
check("the work is divided without gaps, the cover included", len(p) == 6 and p[0][0] == 0 and p[-1][1] == n_all and all(a[1] + 1 == b[0] for a, b in zip(p, p[1:])), p)
check("no machine begins inside a cut or beside the grid", all(a in good for a, _b in p[1:]) and all((a - s["f0"]) % 3 == 0 and a - s["f0"] > cuts.LONGEST for a, _b in p[1:] for s in film if s["f0"] <= a < s["f0"] + 90), p)


def draw_raw(a, b):
    """What toy/film.py leaves behind."""
    os.makedirs("frames/raw", exist_ok=True)
    for s in film:
        x, y = max(a, s["f0"]), min(b, s["f0"] + s["n"] - 1)
        if x <= y:
            px = bytes([40 + 20 * (s["f0"] // 90 % 10), 200, 90]) * (120 * 212) * (y - x + 1)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "120x212", "-r", "60", "-i", "-", "-c:v", "libx264rgb", "-preset", "ultrafast", "-crf", "7",
                            f"frames/raw/{x:06d}_{y - x + 1}.mkv"], input=px, check=True)


for a, b in p[:2] + p[3:]:
    draw_raw(a, b)
    check(f"piece {a}..{b} is finished", toyfilm.piece("frames", a, b) == 0)
check("a machine died: nothing is put together, its part is named", toyfilm.assemble("frames") == 1 and toyfilm.missing("frames") == [p[2], [n_all, n_all]], toyfilm.missing("frames"))
draw_raw(*p[2])
check("the missing piece is made later", toyfilm.piece("frames", *p[2]) == 0)
Image.effect_noise((900, 1600), 90).convert("RGB").save(f"frames/{n_all:06d}.jpg")
check("everything is there", toyfilm.missing("frames") == [])
check("the film is put together", toyfilm.assemble("frames") == 0)
info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_packets", "-select_streams", "v", "-of", "json", "output/short.mp4"], capture_output=True, text=True).stdout)
v = info["streams"][0]
pts = sorted(float(x["pts_time"]) for x in info["packets"])
check("size, number and rhythm of the pictures", (v["width"], v["height"], int(v["nb_read_frames"])) == (180, 320, n_all) and all(abs((y - x) - 1 / 60) < 0.0007 for x, y in zip(pts, pts[1:])),
      (v["width"], v["height"], v["nb_read_frames"], max(y - x for x, y in zip(pts, pts[1:]))))
import covers  # noqa: E402
rep = covers.repaint("thumbnail_short.jpg", ("LOST", "EVERYTHING"))
check("the publishing gate can put other words on the 3D cover", bool(rep) and rep["line1"] == "LOST" and Image.open("output/thumbnail_short.jpg").height > Image.open("output/thumbnail_short.jpg").width, rep)
json.dump({"kind": "short", "video": "short.mp4", "title": "How Nokia Lost the Crown", "name": "Nokia", "thumbnail": "thumbnail_short.jpg"}, open("output/meta.json", "w"))
os.rename("work3d/plan.json", "work3d/plan_.json")
rep = covers.repaint("thumbnail_short.jpg", ("LOST", "EVERYTHING"))
check("without the 3D picture it takes a frame of the video", bool(rep) and rep["name"] == "NOKIA", rep)
os.rename("work3d/plan_.json", "work3d/plan.json")
for name, how in toyplan.PROFILES.items():            # the lighter profiles are complete plans as well
    tiny = library.as_short(library.load(library.files("short")[0]))
    voiced = [(*spoken(main.speakable(s["narration"])), None) for s in tiny["scenes"]]
    plan = toyplan.build(tiny["scenes"], voiced, main.make_cast(tiny, 1920, 1080), tiny["title"], "", (), None, profile=name)["plan"]
    check(f"profile {name}", plan["fps"] == how["fps"] and plan["out"] == [1080 * how["out"], 1920 * how["out"]] and abs(plan["frames"] / plan["fps"] - sum(v[1] for v in voiced)) < 0.05)
import learn  # noqa: E402
learn.save([{"kind": "short", "look": "2d", "tried3d": True}, {"kind": "short", "look": "2d", "tried3d": True}])
check("after two failed 3D films a lighter one is tried", toyfilm.profile("short") == "hd60" and toyfilm.profile("long") == "4k60", (toyfilm.profile("short"), toyfilm.profile("long")))


check("nobody is shown who contradicts the sentence", [stagecraft.fits(*x) for x in (
    ("customer", "The Michelin brothers gave them a free book."), ("customer", "Customers loved what he sold."), ("scientist", "The chemist lost his notes."), ("scientist", "A chemist found it."),
    ("rich", "She owned the whole street."), ("woman", "He asked his wife."), ("chef", "He cooked for her."), ("", "He left."))] == ["", "customer", "oldman", "scientist", "woman", "woman", "chef", ""],
      [stagecraft.fits("customer", "The Michelin brothers gave them a free book.")])


check("the headline goes before big letters come", [toyplan.hook_end([dict(act=a, t0=t) for a, t in x]) for x in (
    [("loop", 0), ("talk", 1.9), ("number", 5.0)], [("loop", 0), ("number", 1.9)], [("number", 0.0)], [("loop", 0), ("year", 2.8)])] == [2.9, 1.85, 0.0, 2.75])
_o = dict(library.as_short(library.load(library.files("short")[0])))
_s = [dict(s) for s in _o["scenes"]]
_s[0]["chart"] = {"type": "counter", "points": [["COPIES", 250]]}
_s[1]["narration"] = "She sold them herself, and she drew every picture. She never asked anybody."
_c = main.make_cast(dict(_o, cast={"main": {"gender": "female", "gender_checked": True, "hair": "long"}}), 1920, 1080)
_v = [(*spoken(s["narration"], 2.7), None) for s in _s]
_r = toyplan.build(_s, _v, _c, _o["title"], _o.get("brand", ""), (), None, vertical=True)
_f = [x for x in _r["plan"]["shots"] if x["act"] != "cover"]
check("a Short opens with a person, not with a number under the headline", _f[0]["act"] == "loop" and _r["hook_end"] <= 2.9, (_f[0]["act"], _r["hook_end"]))
check("'she' is the heroine herself, not another woman", not [x for x in _f if x.get("who") == "woman"], [x.get("who") for x in _f])


def years(works, n=100):
    films = []
    for _ in range(n):
        films.append({"look": "3d"} if works(toyfilm.LADDER[toyfilm.step(films)], len(films)) else {"look": "2d", "tried3d": True})
    return sum(x["look"] == "2d" for x in films), toyfilm.LADDER[toyfilm.step(films)]


check("machines that became too slow for 4K cost few films", years(lambda p, k: p != "4k60")[0] <= 17, years(lambda p, k: p != "4k60"))
check("the lightest film is found as well", years(lambda p, k: p == "hd30")[0] <= 20, years(lambda p, k: p == "hd30"))
check("after a bad week the best picture comes back", years(lambda p, k: not 10 <= k < 14)[1] == "4k60", years(lambda p, k: not 10 <= k < 14))
os.environ["TOY3D"] = "0"
check("a rehearsal can switch it off", not toyfilm.on("short"))
# ---- 30 Dec 2026: "a woman speaks with a man's voice", a cook signs contracts, a teacher becomes a cook in her kitchen
_st = {"strangers": 5, "others": 1, "who": "", "main": "male"}


def _who(act, text, who="", me="male", place="office", **kw):
    d = dict(act=act, place=place, **kw)
    toyplan._people(d, (0.0, text, "", who), dict(_st, main=me), random.Random(3), place)
    return d


check("a lonely customer is of the narrator's kind", [_who("talk", "One customer said no.", me=g).get("who") for g in ("male", "female")] == ["customer_m", "customer"])
check("a woman the words name is a woman, with closed lips", (lambda d: (d.get("who"), d.get("hush")))(_who("talk", "He asked his wife about it.")) == ("woman", True))
check("a man in a man's story may move as he likes", _who("talk", "The workers went home.").get("hush") is False)
check("'she' in the ladies' room is still the main person", not _who("talk", "She changed in the ladies' restroom.", me="female").get("who"))
check("a teacher gives her clay to children, not to a millionaire", _who("give", "She gave the putty to her children.", me="female").get("other") == "youngman"
      and _who("give", "She gave the putty to her children.", who="woman", me="female").get("other") == "youngman")
_st["others"] = 0
check("without a rival in the story nobody meets the man with the top hat", all(_who("two", "They talked.", place=p).get("other") for p in ("home", "lab", "office")))
_st["others"] = 1
_st["stars"] = {"Lizzie Magie"}
check("the main person is introduced by herself", not _who("talk", "The real inventor was a woman named Lizzie Magie.", me="female").get("who") and _who("talk", "A scientist named Ann Lee agreed.", me="female").get("who") == "scientist")
check("soldiers are soldiers, children are children", stagecraft.person("Soldiers ate it.") == "soldier" and stagecraft.person("She gave it to her children.") == "youngman")
check("nobody signs a contract with a cook", all(stagecraft.PEOPLE[stagecraft.partner(p, "deal", random.Random(k))]["hat"] in ("none", "top") for p in stagecraft.PLACES for k in range(12)))
check("whoever stands there belongs there", {stagecraft.partner("home", "talk", random.Random(k)) for k in range(30)} == {"woman", "oldman", "youngman"})
check("a kitchen makes nobody a cook", stagecraft.hat_for("kitchen", "She stood in her kitchen.") is None and stagecraft.hat_for("kitchen", "He wrote the recipe down.")[0] == "chef" and stagecraft.hat_for("factory", "")[0] == "hardhat")
check("every person has a twin", all(stagecraft.PEOPLE[stagecraft.like(r, g)]["gender"] == g for r in stagecraft.ROLES for g in ("male", "female")))
_d = [dict(act="travel", name="jet"), dict(act="travel", name="jet"), dict(act="give", name="can"), dict(act="give", name="can")]
for _x, _s, _w in zip(_d, ("Then people changed to oil and gas.", "He flew to Japan.", "She gave it away.", "She gave it away."), ("", "", "It was a putty.", "It was a soda.")):
    toyplan._sober(_x, _s, _w, "dough")
check("nobody rides a jet because people changed to oil, and putty comes in no soda can", [(x["act"], x.get("name")) for x in _d] == [("walk", None), ("travel", "jet"), ("give", "dough"), ("give", "can")], _d)
_p = {"main": {"gender": "male"}, "roles": stagecraft.PEOPLE, "shots": [dict(id=0, act="talk", who="woman", voice=[0.5]), dict(id=1, act="two", how="deal", other="chef"), dict(id=2, act="talk", who="nobody")]}
check("the last look repairs what looks silly", len(toyplan.audit(_p)) == 4 and _p["shots"][0]["voice"] is None and _p["shots"][0]["hush"] and _p["shots"][1]["other"] == "rich" and "who" not in _p["shots"][2]
      and toyplan.audit(_p) == [])
_p = {"main": {"gender": "male"}, "roles": stagecraft.PEOPLE, "shots": [dict(id=1, act="two", how="deal", other="youngman"), dict(id=2, act="two", how="talk", other="youngman")]}
check("no boy signs a contract", len(toyplan.audit(_p)) == 1 and [d["other"] for d in _p["shots"]] == ["rich", "youngman"])
check("a picture shows the person of its own sentence", toyplan._here([(0.0, "A", "", ""), (2.0, "B", "", "")], 0.0, 2.7, 5.0)[1] == "A" and toyplan._here([(0.0, "A", "", ""), (2.0, "B", "", "")], 1.5, 4.0, 5.0)[1] == "B")
print(json.dumps({"failed": FAILS}))
sys.exit(1 if FAILS else 0)
