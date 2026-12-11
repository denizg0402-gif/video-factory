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

sys.exit(1 if FAILS else 0)
