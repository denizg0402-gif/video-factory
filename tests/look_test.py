"""Look and packaging rules: one-piece character outlines (no gap at the shoulder), close-ups drawn sharp,
the head never cropped, high-quality final encode, caption fonts, research-based title choice.
Run: python tests/look_test.py"""
import os
import subprocess
import sys
import types

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.modules.setdefault("edge_tts", types.ModuleType("edge_tts"))
import agents  # noqa: E402
import fx  # noqa: E402
import rig  # noqa: E402
import scene  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


# --- character: the sleeve grows out of the jacket at any arm angle (no background pixels at the shoulder)
look = rig.clean_look({"hat": "none", "hair": "short", "suit_color": "#c8102e"}, 3)
check("looks get a skin tone and a hair colour", look["skin"] in rig.SKINS and look["hair_color"] in rig.HAIR_COLORS)
size = 660
s = size / rig.CH
for pose in ("down", "arms_up", "shrug", "point", "hands_on_hips", "fists_up"):
    spr = np.asarray(rig.draw_character(look, "happy", pose, size=size))
    hole = False
    for side in (-1, 1):
        x, y = int((rig.CX + side * 0.118) * s), int(0.73 * s)
        patch = spr[y - 12:y + 13, x - 12:x + 13]
        hole |= bool((patch[..., 3] < 250).any())
    check(f"shoulder joint is solid in pose '{pose}'", not hole)
for up in (40, 70, 100, 130):  # a raised arm grows out of the shoulder: no dark seam at the joint
    spr = np.asarray(rig.draw_character(look, "happy", "down", size=size, arms=(12, 8, up, up + 20)))
    x, y = int((rig.CX + 0.135) * s), int(0.722 * s)
    win = spr[y - 8:y + 9, x - 8:x + 9, :3].astype(int).sum(axis=2)
    check(f"no seam inside the shoulder with the arm at {up} degrees", int((win < 150).sum()) == 0)
woman = rig.clean_look({}, 4, gender="female")
check("female looks: no beard or moustache, a women's hairstyle",
      woman["gender"] == "female" and not woman["beard"] and not woman["mustache"]
      and woman["hair"] in rig.FEMALE_HAIRS)
check("crowds mix men and women", len({rig.clean_look({}, k, gender="random")["gender"] for k in range(20)}) == 2)
check("main character defaults to male when the story does not say", rig.clean_look({}, 1)["gender"] == "male")
check("a woman is drawn", rig.draw_character(woman, "happy", "wave", size=400).size[1] == 400)
spr = np.asarray(rig.draw_character(look, "neutral", "down", size=size))
edge = spr[int(0.85 * s), :, :]
ink = [i for i in range(edge.shape[0]) if edge[i, 3] > 200 and edge[i, :3].sum() < 120]
check("the body has a dark outline", len(ink) >= 2)

pup = rig.Puppet(look, 600, 1)
check("base size for wide shots", pup.tier(500) == 600 and pup.tier(None) == 600)
big = pup.tier(1000)
check("close-ups are drawn bigger, never blown up", big >= 1000 and big <= 600 * 1.7 * 1.12 + 1)
check("size steps are shared (few cache entries)", pup.tier(1001) == pup.tier(1005))
a = pup.act(0.0, "happy", "down", 1, False, px=1000)
check("act() returns the bigger drawing", a.size[1] == big)

# --- camera: the head (and hat) stays inside the frame in medium and close shots, both formats
for w, h in ((1280, 720), (1080, 1920)):
    size_c = h * (0.66 if h > w else 0.92)
    feet = h * (0.9 if h > w else 1.0)
    box = (w * 0.6, feet - size_c * 0.667, feet - size_c * 0.45)
    head_top = feet - size_c * 0.667 - size_c * 0.3
    for framing in ("medium", "close", "deadpan"):
        z, cx, cy = scene._camera(framing, w, h, box, 0.5, held=3.0)
        top = cy - h / (z * 1.12) / 2  # worst case: during a zoom punch
        check(f"{w}x{h} {framing}: head top inside the frame", head_top >= top)

# --- encoding and captions
enc = fx.final_encode("short")
check("Shorts master: tune animation, crf 18, 48 kHz AAC 256k",
      "animation" in enc and enc[enc.index("-crf") + 1] == "18" and "256k" in enc and "48000" in enc)
check("long master stays fast", fx.final_encode("long")[fx.final_encode("long").index("-preset") + 1] == "faster")
check("bold caption fonts are bundled", fx.caption_font()[0] == "Archivo Black" and fx.sentence_font()[0] == "Poppins")
r = subprocess.run(["fc-scan", "--format", "%{family}", fx.ARCHIVO], capture_output=True, text=True)
check("Archivo Black font file is readable", r.returncode != 0 or "Archivo Black" in r.stdout)
check("voice chain cleans and compresses the narration",
      all(k in fx.VOICE_CHAIN for k in ("highpass", "deesser", "acompressor")))
check("music sits further under the voice in long videos", "I=-33" in fx.final_audio_filter(10.0)
      and "I=-30" in fx.final_audio_filter(10.0, loop=True))

# --- titles (vidIQ 2026: concrete story promises win, question titles lose)
check("vague 'secret / money machine' title scores low",
      agents.title_score("Nike's $46 BILLION Secret: The Real Money Machine", "Nike") < 0)
check("question-ending title scores below the same story as a statement",
      agents.title_score("Why Did Crocs Give Away Free Shoes?", "Crocs")
      < agents.title_score("Why Crocs Gave Away 100,000 Free Shoes", "Crocs"))
check("concrete story title scores well", agents.title_score("Inside Nokia's Meeting That Laughed at the iPhone",
                                                             "Nokia") >= 2)
titles = ["Nike's $46 BILLION Secret: The Real Money Machine", "How Nike Paid a Student $35 for Its Logo"]
check("a clearly better title replaces a vague first choice", agents.pick_title(titles, 0, "Nike") == 1)
check("close calls keep the writer's choice", agents.pick_title(
    ["How Nokia Ruled Phones and Lost the Crown", "Why Nokia Lost the Phone War"], 0, "Nokia") == 0)

check("a brand glued in front of a title gets a colon",
      agents.fix_brand_glue("Montgomery Ward The 2.4 Million Copy Blitz", "Montgomery Ward")
      == "Montgomery Ward: The 2.4 Million Copy Blitz")
check("a normal sentence with the brand first is left alone",
      agents.fix_brand_glue("Montgomery Ward Turned Free Booklets Into an Icon", "Montgomery Ward")
      == "Montgomery Ward Turned Free Booklets Into an Icon")
check("hands on the head are drawn in front of the head", rig.POSES["hands_on_head"][0][1] < 200)

import acting  # noqa: E402


def blue(img):
    a = np.asarray(img).astype(int)
    return int(((a[..., 2] > 230) & (a[..., 0] < 150) & (a[..., 1] > 170) & (a[..., 3] > 200)).sum())


lk = rig.clean_look({"hat": "none", "hair": "short"}, 3)
for emo in ("happy", "excited", "amazed", "neutral", "smug"):
    check(f"no sweat drop on a '{emo}' face", blue(rig.draw_character(lk, emo, "down", size=500)) == 0)
for emo in ("worried", "shocked"):
    check(f"stress ('{emo}') shows the sweat drop", blue(rig.draw_character(lk, emo, "down", size=500)) > 30)
d0 = blue(rig.draw_character(lk, "worried", "down", size=500, phase=0.0))
check("the sweat drop slides (it moves with the animation phase)",
      np.asarray(rig.draw_character(lk, "worried", "down", size=500, phase=0.0)).tobytes()
      != np.asarray(rig.draw_character(lk, "worried", "down", size=500, phase=0.5)).tobytes() and d0 > 0)
check("good news is never told with a worried face",
      acting.fit_emotion("Sales exploded and the booklet became a bestseller.", "worried") == "happy")
check("a good surprise becomes 'amazed', not 'shocked'", acting.fit_emotion("Sales exploded overnight.",
                                                                             "shocked") == "amazed")
check("bad news is never told laughing",
      acting.fit_emotion("The company went bankrupt and lost everything.", "excited") == "worried")
check("the smug face before a fall is kept (the joke)", acting.fit_emotion("Then it failed.", "smug") == "smug")
check("unclear lines keep the writer's choice", acting.fit_emotion("The meeting started at nine.", "worried")
      == "worried")
check("crowds cheer on good news and look nervous on bad news",
      "worried" not in acting.crowd_moods("amazed") and "happy" not in acting.crowd_moods("worried"))
check("every emotion has body language", all(e in rig.MOTION for e in rig.EMOTIONS))
check("arms are a bit shorter (more natural)", 0.17 <= rig._arm_geom.__defaults__[0] <= 0.19)

import main  # noqa: E402
check("a woman's story shows a woman",
      main.story_gender("Sara Blakely cut the feet off her pantyhose. She had $5,000 and her idea.") == "female")
check("a man's story shows a man",
      main.story_gender("Robert May wrote the poem. His boss doubted him, but he kept going.") == "male")
check("unclear script: the writer's hint decides", main.story_gender("The company grew fast.", "female") == "female")
d = {"cast": {"main": {"gender": "male"}},
     "scenes": [{"narration": "Estee Lauder mixed creams in her kitchen."}, {"narration": "She sold them herself."}]}
check("a woman's story is read by a woman", main.narrator_for(d) == main.NARRATORS["female"] != main.NARRATOR and main.PIPER["gender"] == "female")
check("the script beats a wrong guess from the writer", d["cast"]["main"]["gender"] == "female")
check("picture and thumbnail follow the same decision", main.main_look(d)["gender"] == "female")
d2 = {"cast": {}, "chapters": [{"scenes": [{"narration": "He built Nokia's phones; his team laughed."}]}]}
check("long videos (chapters) are read too, a man's story by a man", main.narrator_for(d2) == main.NARRATOR and main.PIPER["gender"] == "male")
d3 = {"cast": {"main": {"gender": "male", "gender_checked": True}}, "room": {"writer": "x"}, "chapters": [{"title": "A"}]}
check("the writers' room may guess wrong: the words decide", main.narrator_for(d3, "She cut the feet off. She sold them. He laughed. She kept her job.") == main.NARRATORS["female"])
d4 = {"cast": {"main": {"gender": "female", "gender_checked": True}}, "scenes": [{"narration": "He sold it. He ran. His wife stayed."}]}
check("a story of the library was cast by hand", main.narrator_for(d4) == main.NARRATORS["female"])
main.narrator_for({"cast": {"main": {"gender": "male", "gender_checked": True}}})
check("backup voices exist for both", set(main.PIPER_URLS) == {"male", "female"})

# 18 Dec: arms flapped out sideways while walking, talking swung a stiff arm toward the floor, and a pointing
# hand was cut off at the edge of the drawing
_lk = rig.clean_look({"hat": "fedora", "mustache": True, "gender": "male"}, 3)
_cut = []
for _pose in rig.POSES:
    _p = rig.Puppet(_lk, 200, seed=1)
    for _k in range(60):
        _a = np.asarray(_p.act(_k / 30, "excited", _pose, 2 if _k % 4 < 2 else 1, False))[:, :, 3]
        if max(_a[:, 0].max(), _a[:, -1].max(), _a[0, :].max()) > 20:
            _cut.append(_pose)
            break
check("no pose is cut off at the edge of the drawing", not _cut)
_p = rig.Puppet(_lk, 200, seed=1)
_walk = [_p.act(_k / 30, "happy", "down", 1, False, walking=True) and _p.arms for _k in range(60)]
check("walking arms stay close to the body", all(abs(a[0] - 12) <= 6 and abs(a[2] - 12) <= 6 for a in _walk))
_p = rig.Puppet(_lk, 200, seed=1)
_talk = [_p.act(_k / 30, "excited", "down", 2, False) and _p.arms for _k in range(90)]
check("talking hands bend at the elbow, the upper arm stays low",
      all(a[2] <= 40 and a[0] <= 30 and a[1] >= 0 and a[3] >= 0 for a in _talk))

# 19 Dec: Shorts get their own vertical cover (YouTube opened Short covers to every channel on 23 Nov 2026)
import tempfile as _tf  # noqa: E402
from PIL import Image as _Im1  # noqa: E402
_cov = os.path.join(_tf.mkdtemp(), "c.jpg")
import covers as _covers  # noqa: E402
_covers.draw(_cov, _Im1.new("RGB", (1080, 1920), (90, 80, 120)), "THE $1 BILLION", "MISTAKE", "The Coca-Cola Company", rig.draw_character(rig.clean_look({}, 2), "shocked", "down", size=900), _covers.PALETTES[0], None, (1080, 1920))
from PIL import Image as _Im2  # noqa: E402
_ci = np.asarray(_Im2.open(_cov).convert("L"))
check("Short cover is vertical 1080x1920 with words in the home-page (4:5) band",
      _ci.shape == (1920, 1080) and _ci[285:900].max() > 240 and _ci[1500:1900, 300:780].std() > 20)

# 17 Dec: the excited jump lifted the head (hat, eyes) out of the frame for a third of a second
from PIL import Image as _Im  # noqa: E402
spr_j = _Im.new("RGBA", (300, 600), (0, 0, 0, 0))
spr_j.paste((255, 0, 0, 255), (50, 20, 250, 600))
wy_j = scene.jump_headroom(spr_j, 600, 700 - 132, 700, 0, 1.0, 600, 720)
check("a jump keeps the head inside the frame", (wy_j - 600 + 20) >= 720 * 0.02 - 0.5 and wy_j < 700)
wy_t = scene.jump_headroom(spr_j, 600, 560 - 132, 560, 0, 1.0, 600, 720)
check("in a tight shot the jump never rises above the resting head", abs(wy_t - 560) < 0.5)

# 17 Dec: thumbnail B's AI picture painted 'Montgomey Ward ... SHIPPING LEST' on a crate
import visuals  # noqa: E402
visuals.avoid("Montgomery Ward")
check("image prompts ask for no writing and no brand names",
      visuals.placeless("a wooden crate labeled Montgomery Ward shipping list in a warehouse, warm light")
      == "a wooden crate in a warehouse, warm light"
      and "Ward" not in visuals.scene_prompt("Montgomery Ward's Chicago office"))
visuals.avoid("")

# 17 Dec: the first thumbnail read '2.4MILLION', ran off the bottom and sweated over a success story
import long_video as lv  # noqa: E402
check("odd spaces kept as spaces on covers", _covers.clean("2.4\u202fmillion cost\u2011cut") == "2.4 MILLION COST-CUT")
check("AI replies lose odd spaces and hyphens", agents.plain_chars({"a": ["Cost\u2011Cut 2.4\u202fmillion"]})
      == {"a": ["Cost-Cut 2.4 million"]})
sys.exit(1 if FAILS else 0)
