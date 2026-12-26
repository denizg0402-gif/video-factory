"""Editing rules: camera cuts land on pauses in the voice; a whip pan only for a change of place.
Run: python tests/editing_test.py"""
import os
import random
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import scene  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


# a 9 s line: sentence ends after "deal." (3.4 s) and a pause before "Nobody" (6.1 s)
words = [("Airbnb", 0.0, 0.5), ("needed", 0.5, 0.9), ("a", 0.9, 1.0), ("miracle", 1.0, 1.6), ("and", 1.6, 1.8),
         ("got", 1.8, 2.1), ("a", 2.1, 2.2), ("cereal", 2.2, 2.8), ("deal.", 2.8, 3.3), ("Two", 3.4, 3.7),
         ("founders", 3.7, 4.2), ("sold", 4.2, 4.6), ("boxes", 4.6, 5.1), ("door", 5.1, 5.4), ("to", 5.4, 5.5),
         ("door", 5.5, 5.9), ("Nobody", 6.1, 6.6), ("laughed", 6.6, 7.1), ("for", 7.1, 7.3), ("long.", 7.3, 7.9)]
cuts = scene.cut_points(words, 9.0)
check("cut points at the sentence end and the pause", any(abs(c - 3.37) < 0.01 for c in cuts)
      and any(abs(c - 6.07) < 0.01 for c in cuts))
check("no cut point in the middle of a phrase", not any(abs(c - 4.6) < 0.05 for c in cuts))

shots = scene.plan_shots(9.0, 3.0, True, random.Random(1), cuts=cuts)
starts = [round(s[0], 2) for s in shots]
check("shot changes snap to the voice", starts[1:] == [3.37, 6.07])
check("shots still cover the whole scene", shots[0][0] == 0.0 and shots[-1][1] == 9.0
      and all(shots[k][1] == shots[k + 1][0] for k in range(len(shots) - 1)))
check("framing never repeats back to back", all(shots[k][2] != shots[k + 1][2] for k in range(len(shots) - 1)))

plain = scene.plan_shots(9.0, 3.0, True, random.Random(1))
check("without voice timing the old even split stays", [round(s[0], 2) for s in plain] == [0.0, 3.0, 6.0])

far = scene.snap_cuts([3.0], [0.4, 5.5], 9.0)
check("a cut point too far away is ignored", far == [3.0])
short = scene.snap_cuts([3.0, 4.5], [3.9, 4.0], 9.0)
check("no shot shorter than the minimum after snapping",
      all(b - a >= scene.MIN_SHOT - 1e-9 for a, b in zip([0.0] + short, short + [9.0])))

room = Image.new("RGB", (640, 360), (40, 80, 120))
street = Image.new("RGB", (640, 360), (200, 160, 90))
check("same place is the same picture", scene.same_picture(room, room.copy()))
check("a new place is a different picture", not scene.same_picture(room, street))
check("after a chart (no picture) there is no whip", not scene.same_picture(room, None))

# a sound on every cut (Shorts), alternating, never on top of another sound
cs_ = scene.cut_sounds([(0, 2.5, "wide"), (2.5, 5.0, "close"), (5.0, 7.0, "medium"), (7.0, 9.0, "close")],
                       [(5.1, "boing")])
check("cut sounds on shot changes, skipped next to a gag", cs_ == [(2.5, "swish"), (7.0, "swish")])
# the camera never sits dead still: every hold creeps in
z_a = scene._camera("wide", 1080, 1920, (540, 700, 1000), 0.0, held=0.0)[0]
z_b = scene._camera("wide", 1080, 1920, (540, 700, 1000), 1.0, held=2.5)[0]
check("holds creep in (~0.1 %/frame)", 1.06 < z_b / z_a < 1.09)
check("creep is capped on long shots", scene._camera("wide", 1080, 1920, (540, 700, 1000), 1.0, held=30)[0]
      <= 1.05 * 1.1 + 1e-9)

# a finished chart never just sits there: slow push, then a cut to a closer framing on long holds
import charts  # noqa: E402

area = (75.6, 364.8, 1004.4, 1152.0)
z0 = charts.hold_camera(2.0, 8.6, area, 1080, 1920)
z1 = charts.hold_camera(5.0, 8.6, area, 1080, 1920)
z2 = charts.hold_camera(6.2, 8.6, area, 1080, 1920)
check("chart is still while it builds", z0 == (1.0, 540.0, 960.0))
check("then the camera pushes in slowly", 1.0 < z1[0] < 1.06)
check("long hold cuts to a closer framing", z2[0] >= 1.16)
check("short chart: only a gentle push, no cut", charts.hold_camera(3.9, 4.0, area, 1080, 1920)[0] < 1.07)
hc = charts.humanize({"type": "counter", "prefix": "", "suffix": "", "points": [["600 billion", 600000000000]]})
check("raw big number shown as 600B", charts.fmt(hc["points"][0][1], hc["prefix"], hc["suffix"]) == "600B")
hb = charts.humanize({"type": "bar", "prefix": "$", "suffix": "", "points": [["a", 4.8e9], ["b", 9e8]]})
check("mixed sizes use the biggest unit", hb["suffix"] == "B" and hb["points"][1][1] == 0.9)
check("a chart with a unit is left alone", charts.humanize({"type": "bar", "suffix": "%", "points": [["a", 5e6]]})
      ["points"][0][1] == 5e6)
im = Image.new("RGB", (108, 192), (10, 20, 30))
check("camera keeps the frame size", charts.apply_camera(im, 1.2, 54, 40).size == (108, 192))

# re-hooks: one short clean question; the next chapter is told to answer it
import types  # noqa: E402

sys.modules.setdefault("edge_tts", types.ModuleType("edge_tts"))  # no voice needed for these checks
import long_video  # noqa: E402

cc = long_video.clean_cliffhanger
check("cliffhanger gets a question mark and a capital", cc("so why did they say no") == "So why did they say no?")
check("only the first question is kept", cc("Why did it fail? And who paid?") == "Why did it fail?")
check("label in front is removed", cc("Cliffhanger: Who blinked first?") == "Who blinked first?")
check("too long a question is dropped, not cut", cc("So what exactly did the two founders decide to do after "
                                                   "the bank said no again?") == "")
check("ad-unfriendly question is dropped", cc("Was it murder?") == "")
check("empty stays empty", cc("") == "" and cc(None) == "")
o = {"topic": "Airbnb", "title": "How Airbnb survived", "_pick": None,
     "chapters": [{"title": "Cereal", "key_points": ["sold cereal"], "cliffhanger": "So who said yes?"},
                  {"title": "Y Combinator", "key_points": ["Paul Graham invested"]},
                  {"title": "The end", "key_points": ["IPO"]}]}
import re  # noqa: E402

lab = long_video.STRUCTURE_LABEL
check("story-structure label removed from chapter titles",
      re.sub(lab, "", "Payoff – Lessons from the Comeback", flags=re.I) == "Lessons from the Comeback"
      and re.sub(lab, "", "Rise of the Machines", flags=re.I) == "Rise of the Machines")
check("brand badge: readable text on the brand colour", long_video.badge_colors("#ffc72c")[1] == (20, 20, 20)
      and long_video.badge_colors("#c8102e")[1] == (255, 255, 255))
check("a white brand colour never vanishes", long_video.badge_colors("#ffffff")[0] == (35, 35, 35))
import main as main_mod  # noqa: E402
lk = main_mod.main_look({"brand": "Coca-Cola", "topic": "x", "cast": {"main": {"suit": "#2255aa"}}})
check("thumbnail and video share the brand-coloured character",
      lk == main_mod.main_look({"brand": "Coca-Cola", "topic": "x", "cast": {"main": {"suit": "#2255aa"}}})
      and tuple(lk["suit"][:3]) == (200, 16, 46))
check("fact box avoids a chart", long_video.fact_box_time(0.0, 80.0, [(10.0, 20.0)]) == 20.5)
check("fact box never over the closing question", long_video.fact_box_time(0.0, 20.0, [(5.0, 14.0)]) is None)
check("fact box repeating the narration is caught", long_video.same_fact(
    "LEGO makes 1,140 bricks each second.", "LEGO now cranks out about 1,140 bricks every second."))
A = "THE RISE: the one move that turned a small start into a giant"
P = {"topic": "Lego's 1958 brick patent"}
check("topic that copies the angle falls back to the researched story",
      main_mod.clean_topic("the one move that turned a small start into a giant", A, P, "LEGO") == P["topic"])
check("bare brand topic falls back too", main_mod.clean_topic("Lego", A, P, "LEGO") == P["topic"])
check("a real topic only loses its label", main_mod.clean_topic("THE RISE: LEGO's patent war", A, P) == "LEGO's patent war")
sp = main_mod.speakable
check("symbols are written as words for the voice", sp("under <0.2% of phones") == "under less than 0.2% of phones"
      and sp("~$5 million") == "about $5 million" and sp("grew 10x") == "grew 10 times" and sp("R&D") == "R and D"
      and sp("a < b") == "a < b")
p1 = long_video.chapter_prompt(o, 1, ["Cereal", "Y Combinator", "The end"])
check("chapter answers the question the last one left open", "So who said yes?" in p1 and "Answer it" in p1)
check("teaser points at the real next chapter", "The NEXT chapter is 'The end'" in p1)
p2 = long_video.chapter_prompt(o, 2, ["Cereal", "Y Combinator", "The end"])
check("last chapter gets no next-chapter teaser", "The NEXT chapter" not in p2)

check("the company 3M is not three million", sp("a company named 3M. It made $3M.") == "a company named 3M. It made $3 million.")

# captions, chapter cards and question boxes never stand on each other or on a face
import pathlib  # noqa: E402
import tempfile  # noqa: E402
ass = pathlib.Path(tempfile.mkdtemp()) / "x.ass"
w = [("Hello", 0.1, 0.5), ("there.", 0.5, 1.0), ("Nobody", 4.0, 4.4), ("laughed.", 4.4, 4.9)]
long_video.write_ass(w, [(0, "a"), (1.2 + long_video.CARD_SEC, "b")], ass, "", (),
                     [(0.2, 1.2, "Question^", "Why did they shrink on purpose?"), (3, 4, "Question", "Why?")], mute=[(3.9, 5.2)])
rows = [x for x in ass.read_text().splitlines() if x.startswith("Dialogue")]
check("the last caption ends where the chapter card begins", "0:00:01.20,Default" in rows[1] and len([x for x in rows if ",Default," in x]) == 2)
check("no caption while the sentence itself fills the screen", not any("laughed" in x for x in rows))
check("two people in the picture: the question goes above their heads", any("Question," in x and "pos(640,26)" in x and "\\N" not in x for x in rows))

w = [("Kay", 1.0, 1.0), ("had", 1.0, 1.0), ("a", 1.0, 1.3), ("better", 1.3, 1.6), ("name.", 1.6, 2.0)]        # (26 Dec 2026: 'KAY' and 'HAD' for one moment on top of each other)
for writer, args in ((long_video.write_ass, (w, [], ass, "", (), [])), (__import__("main").write_ass, (w, ass))):
    writer(*args)
    times = [x.split(",")[1:3] for x in ass.read_text().splitlines() if x.startswith("Dialogue") and ",Default," in x]
    check("no word lies on another word", len(times) == 5 and all(a[1] <= b[0] for a, b in zip(times, times[1:])))

sys.exit(1 if FAILS else 0)
