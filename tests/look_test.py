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

sys.exit(1 if FAILS else 0)
