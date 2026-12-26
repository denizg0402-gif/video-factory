"""Nesne masası - the thing the narrator names pops up on screen exactly when it is said.

Top cartoon-story channels show what they say: 'console' -> a console, 'submarine' -> a submarine. Every object
here is drawn by our own code in the look of the characters (thick dark line, flat bright colours), so it costs
no AI image, needs no download and no licence. KEYWORDS finds objects by itself in scripts written by the AI;
scripts from the library say exactly which word triggers which object.
"""
import math
import re

from PIL import Image, ImageDraw, ImageFilter, ImageFont

INK = (28, 24, 30, 255)
C = {"w": (255, 255, 255), "k": (40, 38, 48), "g": (98, 178, 92), "G": (50, 122, 62), "r": (230, 72, 51), "R": (170, 40, 36),
     "b": (52, 140, 219), "B": (28, 74, 140), "y": (250, 200, 60), "Y": (212, 154, 34), "o": (244, 140, 50),
     "s": (170, 176, 188), "S": (112, 118, 132), "c": (130, 206, 250), "p": (232, 110, 160), "v": (128, 84, 190),
     "n": (166, 112, 66), "N": (110, 72, 44), "t": (222, 178, 122), "e": (247, 238, 220), "l": (198, 230, 140)}


def _star(cx, cy, r, k=0.42, n=5, rot=-math.pi / 2):
    return [(cx + math.cos(rot + i * math.pi / n) * (r if i % 2 == 0 else r * k),
             cy + math.sin(rot + i * math.pi / n) * (r if i % 2 == 0 else r * k)) for i in range(2 * n)]


def _poly(cx, cy, r, n, rot=0.0):
    return [(cx + math.cos(rot + i * 2 * math.pi / n) * r, cy + math.sin(rot + i * 2 * math.pi / n) * r) for i in range(n)]


# shapes on a 0..1 canvas: R rounded box, E ellipse, P polygon, L line, A arc, T text; the last box value = corner radius
O = {
    "console": [("R", .04, .42, .96, .84, "s", .06), ("E", .30, .34, .70, .74, "S"), ("E", .45, .49, .55, .59, "w"),
                ("R", .08, .70, .26, .78, "k", .02), ("R", .74, .70, .92, .78, "k", .02), ("E", .10, .50, .20, .60, "g"),
                ("E", .80, .50, .90, .60, "r")],
    "controller": [("P", [(.10, .34), (.90, .34), (.98, .80), (.82, .86), (.70, .64), (.30, .64), (.18, .86), (.02, .80)], "S"),
                   ("R", .16, .44, .34, .50, "k", .01), ("R", .22, .38, .28, .56, "k", .01), ("E", .66, .44, .74, .52, "r"),
                   ("E", .76, .38, .84, .46, "y"), ("E", .76, .50, .84, .58, "g")],
    "cartridge": [("R", .16, .10, .84, .92, "S", .05), ("R", .26, .20, .74, .62, "y", .03), ("P", _star(.5, .41, .15), "r"),
                  ("L", [(.30, .74), (.70, .74)], "k", 1), ("L", [(.30, .82), (.70, .82)], "k", 1)],
    "disc": [("E", .06, .06, .94, .94, "s"), ("E", .16, .16, .84, .84, "c"), ("P", [(.5, .5), (.86, .30), (.92, .48)], "w"),
             ("P", [(.5, .5), (.14, .70), (.08, .52)], "w"), ("E", .34, .34, .66, .66, "w"), ("E", .43, .43, .57, .57, "k")],
    "chip": [("R", .22, .22, .78, .78, "k", .04)] + [("L", [(.30 + .1 * i, .22), (.30 + .1 * i, .08)], "Y", 2) for i in range(5)]
            + [("L", [(.30 + .1 * i, .78), (.30 + .1 * i, .92)], "Y", 2) for i in range(5)] + [("R", .36, .36, .64, .64, "g", .02)],
    "handshake": [("P", [(0, .40), (.34, .34), (.60, .52), (.50, .72), (0, .70)], "b"), ("P", [(1, .40), (.66, .34), (.40, .52),
                  (.50, .72), (1, .70)], "r"), ("P", [(.30, .42), (.52, .36), (.72, .50), (.60, .68), (.42, .70), (.28, .58)], "t"),
                  ("L", [(.44, .48), (.60, .60)], "N", 1), ("L", [(.38, .53), (.54, .66)], "N", 1)],
    "gavel": [("P", [(.24, .20), (.52, .08), (.68, .44), (.40, .56)], "n"), ("P", [(.55, .38), (.96, .74), (.88, .84), (.48, .47)], "N"),
              ("R", .08, .78, .60, .94, "N", .03)],
    "tv": [("L", [(.5, .24), (.30, .04)], "k", 2), ("L", [(.5, .24), (.72, .06)], "k", 2), ("R", .05, .22, .95, .90, "n", .07),
           ("R", .13, .30, .72, .82, "c", .06), ("E", .78, .34, .88, .44, "y"), ("E", .78, .50, .88, .60, "s")],
    "microphone": [("E", .28, .04, .72, .50, "s"), ("L", [(.34, .20), (.66, .34)], "S", 1), ("L", [(.34, .32), (.60, .44)], "S", 1),
                   ("P", [(.36, .46), (.64, .46), (.58, .96), (.42, .96)], "k")],
    "dice": [("P", [(.12, .30), (.52, .12), (.90, .30), (.52, .50)], "w"), ("P", [(.12, .30), (.52, .50), (.52, .96), (.12, .74)], "e"),
             ("P", [(.90, .30), (.52, .50), (.52, .96), (.90, .74)], "s"), ("E", .46, .25, .58, .36, "r"), ("E", .20, .42, .28, .54, "k"),
             ("E", .36, .68, .44, .80, "k"), ("E", .60, .60, .68, .72, "k"), ("E", .74, .42, .82, .54, "k")],
    "house": [("R", .16, .44, .84, .94, "g", .02), ("P", [(.04, .48), (.5, .08), (.96, .48)], "G"), ("R", .42, .62, .58, .94, "N", .01),
              ("R", .22, .56, .34, .70, "c", .01), ("R", .66, .56, .78, .70, "c", .01)],
    "hotel": [("R", .14, .20, .86, .95, "r", .02), ("P", [(.06, .24), (.5, .04), (.94, .24)], "R")] +
             [("R", .22 + .2 * i, .32 + .18 * j, .34 + .2 * i, .44 + .18 * j, "y", .01) for i in range(3) for j in range(2)] +
             [("R", .42, .72, .58, .95, "N", .01)],
    "board": [("P", [(.5, .10), (.98, .50), (.5, .90), (.02, .50)], "l"), ("P", [(.5, .26), (.78, .50), (.5, .74), (.22, .50)], "e"),
              ("P", [(.5, .10), (.62, .20), (.50, .30), (.38, .20)], "r"), ("P", [(.98, .5), (.86, .60), (.74, .50), (.86, .40)], "b"),
              ("P", [(.02, .5), (.14, .60), (.26, .50), (.14, .40)], "y"), ("P", [(.5, .90), (.62, .80), (.5, .70), (.38, .80)], "o")],
    "patent": [("R", .14, .06, .86, .94, "e", .03), ("L", [(.26, .22), (.74, .22)], "k", 2), ("L", [(.26, .34), (.74, .34)], "S", 1),
               ("L", [(.26, .43), (.74, .43)], "S", 1), ("L", [(.26, .52), (.60, .52)], "S", 1), ("P", [(.56, .78), (.56, .98), (.65, .90),
               (.74, .98), (.74, .78)], "R"), ("P", _star(.65, .72, .16, .8, 9), "r")],
    "envelope": [("R", .05, .20, .95, .82, "e", .03), ("P", [(.05, .22), (.95, .22), (.5, .58)], "w"), ("E", .43, .46, .57, .60, "r")],
    "vhs": [("R", .04, .22, .96, .82, "k", .04), ("R", .16, .32, .84, .62, "w", .02), ("E", .24, .36, .42, .56, "k"), ("E", .58, .36, .76, .56, "k"),
            ("R", .24, .70, .76, .80, "b", .02)],
    "popcorn": [("E", .16, .10, .42, .36, "e"), ("E", .36, .02, .64, .30, "w"), ("E", .58, .10, .84, .36, "e"), ("P", [(.14, .32), (.86, .32),
                (.74, .96), (.26, .96)], "w"), ("P", [(.28, .32), (.42, .32), (.42, .96), (.34, .96)], "r"), ("P", [(.58, .32), (.72, .32),
                (.66, .96), (.58, .96)], "r")],
    "clock": [("E", .06, .06, .94, .94, "w"), ("L", [(.5, .5), (.5, .20)], "k", 3), ("L", [(.5, .5), (.72, .62)], "r", 3), ("E", .45, .45, .55, .55, "k")] +
             [("L", [(.5 + math.cos(a) * .36, .5 + math.sin(a) * .36), (.5 + math.cos(a) * .41, .5 + math.sin(a) * .41)], "k", 2)
              for a in [i * math.pi / 2 for i in range(4)]],
    "calendar": [("R", .08, .14, .92, .94, "w", .05), ("R", .08, .14, .92, .36, "r", .05), ("L", [(.28, .06), (.28, .22)], "k", 3),
                 ("L", [(.72, .06), (.72, .22)], "k", 3)] + [("R", .18 + .18 * i, .46 + .16 * j, .28 + .18 * i, .56 + .16 * j, "s", .01)
                 for i in range(4) for j in range(3)] + [("L", [(.50, .60), (.68, .76)], "r", 3), ("L", [(.68, .60), (.50, .76)], "r", 3)],
    "key": [("E", .06, .28, .46, .68, "y"), ("E", .18, .40, .34, .56, "e"), ("R", .42, .43, .94, .54, "y", .01), ("R", .74, .52, .80, .68, "y", .01),
            ("R", .85, .52, .91, .66, "y", .01)],
    "store": [("R", .08, .34, .92, .94, "e", .02), ("R", .44, .54, .66, .94, "c", .01), ("R", .14, .54, .38, .78, "c", .01), ("R", .72, .54, .86, .78, "c", .01)] +
             [("P", [(.04 + .184 * i, .36), (.08 + .168 * i, .14), (.08 + .168 * (i + 1), .14), (.04 + .184 * (i + 1), .36)], "r" if i % 2 == 0 else "w")
              for i in range(5)],
    "football": [("E", .06, .06, .94, .94, "w"), ("P", _poly(.5, .5, .17, 5, -math.pi / 2), "k")] +
                [("L", [(.5 + math.cos(a) * .17, .5 + math.sin(a) * .17), (.5 + math.cos(a) * .32, .5 + math.sin(a) * .32)], "k", 2)
                 for a in [-math.pi / 2 + i * 2 * math.pi / 5 for i in range(5)]] +
                [("P", _poly(.5 + math.cos(a) * .37, .5 + math.sin(a) * .37, .08, 5, a), "k") for a in [-math.pi / 2 + i * 2 * math.pi / 5 for i in range(5)]],
    "medal": [("P", [(.28, .02), (.46, .02), (.56, .42), (.44, .46)], "b"), ("P", [(.72, .02), (.54, .02), (.44, .42), (.56, .46)], "r"),
              ("E", .24, .40, .76, .92, "y"), ("P", _star(.5, .66, .17), "Y")],
    "boot": [("P", [(.10, .16), (.42, .12), (.46, .44), (.88, .56), (.96, .76), (.08, .76)], "k"), ("L", [(.46, .50), (.58, .40)], "w", 2),
             ("L", [(.56, .53), (.67, .44)], "w", 2), ("L", [(.24, .30), (.30, .74)], "w", 3)] +
            [("R", .14 + .2 * i, .76, .24 + .2 * i, .90, "s", .01) for i in range(4)],
    "factory": [("R", .08, .20, .22, .60, "R", .01), ("R", .30, .12, .44, .60, "R", .01), ("P", [(.04, .94), (.04, .52), (.30, .38), (.30, .52),
                (.56, .38), (.56, .52), (.96, .38), (.96, .94)], "o")] + [("R", .14 + .22 * i, .64, .26 + .22 * i, .78, "c", .01) for i in range(4)],
    "map": [("P", [(.04, .20), (.34, .10), (.66, .22), (.96, .12), (.96, .82), (.66, .92), (.34, .80), (.04, .90)], "l"),
            ("L", [(.34, .10), (.34, .80)], "G", 1), ("L", [(.66, .22), (.66, .92)], "G", 1), ("L", [(.14, .70), (.34, .52), (.54, .60), (.70, .40)], "r", 2),
            ("P", [(.70, .42), (.61, .26), (.70, .14), (.79, .26)], "r"), ("E", .67, .21, .73, .27, "w")],
    "can": [("R", .22, .08, .78, .94, "b", .08), ("R", .22, .34, .78, .66, "w", .0), ("P", [(.22, .56), (.78, .38), (.78, .52), (.22, .70)], "r"),
            ("E", .24, .03, .76, .15, "s"), ("R", .44, .06, .56, .10, "S", .01)],
    "bottle": [("P", [(.40, .04), (.60, .04), (.60, .26), (.72, .42), (.72, .92), (.66, .97), (.34, .97), (.28, .92), (.28, .42), (.40, .26)], "N"),
               ("R", .38, .02, .62, .10, "r", .01), ("R", .28, .50, .72, .74, "e", .0)],
    "submarine": [("E", .02, .40, .98, .84, "S"), ("R", .40, .22, .62, .46, "S", .04), ("L", [(.52, .24), (.52, .08), (.64, .08)], "k", 3),
                  ("E", .22, .54, .34, .66, "c"), ("E", .44, .54, .56, .66, "c"), ("E", .66, .54, .78, .66, "c")],
    "ship": [("P", [(.02, .58), (.98, .58), (.86, .86), (.14, .86)], "S"), ("R", .26, .36, .70, .58, "s", .02), ("R", .40, .18, .54, .38, "s", .02),
             ("L", [(.47, .18), (.47, .04)], "k", 2), ("L", [(.72, .48), (.94, .38)], "k", 3), ("E", .33, .43, .41, .51, "c"), ("E", .56, .43, .64, .51, "c")],
    "globe": [("E", .08, .06, .92, .90, "b"), ("P", [(.24, .24), (.46, .16), (.52, .34), (.38, .52), (.22, .44)], "g"), ("P", [(.56, .44), (.78, .38),
              (.84, .58), (.66, .78), (.56, .64)], "g"), ("P", [(.34, .62), (.46, .64), (.44, .82), (.36, .76)], "g")],
    "pizza": [("P", [(.06, .22), (.94, .22), (.5, .96)], "y"), ("R", .02, .10, .98, .26, "o", .06), ("E", .30, .32, .46, .48, "r"), ("E", .54, .36, .70, .52, "r"),
              ("E", .42, .58, .56, .72, "r")],
    "vacuum": [("L", [(.24, .10), (.60, .62)], "k", 4), ("R", .14, .04, .32, .14, "S", .03), ("P", [(.44, .34), (.62, .24), (.86, .64), (.62, .76)], "r"),
               ("P", [(.40, .74), (.92, .66), (.98, .92), (.34, .92)], "S"), ("E", .60, .42, .72, .54, "y")],
    "plane": [("P", [(.36, .44), (.60, .44), (.42, .94), (.30, .94)], "s"), ("P", [(.40, .42), (.58, .42), (.46, .08), (.36, .08)], "s"),
              ("P", [(.04, .30), (.14, .28), (.24, .44), (.12, .48)], "r"), ("P", [(.06, .42), (.78, .38), (.97, .47), (.92, .56), (.14, .56)], "w"),
              ("P", [(.82, .40), (.92, .46), (.82, .47)], "c")] + [("E", .30 + .1 * i, .44, .35 + .1 * i, .49, "b") for i in range(5)],
    "ticket": [("P", [(.03, .28), (.97, .28), (.97, .44), (.92, .50), (.97, .56), (.97, .72), (.03, .72), (.03, .56), (.08, .50), (.03, .44)], "y"),
               ("L", [(.70, .30), (.70, .70)], "N", 1), ("L", [(.16, .42), (.58, .42)], "N", 2), ("L", [(.16, .54), (.48, .54)], "N", 1), ("P", _star(.83, .50, .08), "r")],
    "suitcase": [("A", .34, .06, .66, .36, 180, 360, "k", 4), ("R", .06, .24, .94, .92, "o", .07), ("L", [(.24, .24), (.24, .92)], "N", 3),
                 ("L", [(.76, .24), (.76, .92)], "N", 3), ("E", .40, .44, .60, .64, "b")],
    "van": [("P", [(.03, .24), (.66, .24), (.84, .28), (.97, .54), (.97, .78), (.03, .78)], "w"), ("P", [(.68, .30), (.80, .33), (.90, .52), (.68, .52)], "c"),
            ("R", .10, .40, .56, .56, "r", .02), ("E", .14, .66, .34, .88, "k"), ("E", .68, .66, .88, .88, "k")],
    "washer": [("R", .10, .06, .90, .94, "w", .05), ("E", .24, .32, .76, .84, "s"), ("E", .32, .40, .68, .76, "c"), ("E", .68, .12, .78, .22, "r"),
               ("L", [(.18, .17), (.46, .17)], "S", 2)],
    "bear": [("E", .12, .04, .36, .28, "n"), ("E", .64, .04, .88, .28, "n"), ("E", .18, .50, .82, .98, "n"), ("E", .16, .10, .84, .64, "n"), ("E", .34, .36, .66, .58, "t"),
             ("E", .32, .26, .40, .35, "k"), ("E", .60, .26, .68, .35, "k"), ("E", .45, .38, .55, .45, "k"), ("E", .34, .64, .66, .92, "t")],
    "tag": [("P", [(.06, .46), (.44, .08), (.92, .10), (.94, .56), (.54, .94)], "r"), ("E", .72, .18, .82, .28, "w"), ("L", [(.30, .48), (.52, .70)], "w", 2),
            ("L", [(.40, .38), (.62, .60)], "w", 2)],
    "magnifier": [("L", [(.60, .60), (.92, .94)], "N", 6), ("E", .06, .06, .68, .68, "s"), ("E", .13, .13, .61, .61, "c"), ("L", [(.24, .30), (.34, .21)], "w", 2)],
    "bubble": [("E", .06, .06, .94, .94, "c"), ("E", .22, .18, .42, .36, "w"), ("E", .64, .68, .74, .78, "w")],
    "bank": [("P", [(.04, .34), (.5, .06), (.96, .34)], "s"), ("R", .06, .84, .94, .95, "S", .01), ("R", .08, .33, .92, .42, "s", .01)] +
            [("R", .14 + .20 * i, .42, .26 + .20 * i, .84, "w", .01) for i in range(4)] + [("E", .44, .16, .56, .28, "y")],
    "safe": [("R", .08, .08, .92, .88, "S", .05), ("R", .18, .18, .82, .78, "s", .03), ("E", .36, .32, .64, .60, "w"), ("L", [(.5, .46), (.58, .38)], "k", 2),
             ("R", .16, .86, .30, .96, "k", .01), ("R", .70, .86, .84, .96, "k", .01)],
    "chart_down": [("R", .05, .08, .95, .92, "w", .04), ("L", [(.15, .24), (.34, .38), (.48, .32), (.80, .76)], "r", 5), ("P", [(.86, .84), (.66, .78), (.84, .62)], "r")],
    "chart_up": [("R", .05, .08, .95, .92, "w", .04), ("L", [(.15, .78), (.34, .60), (.48, .66), (.78, .28)], "g", 5), ("P", [(.86, .18), (.86, .40), (.66, .24)], "g")],
    "note": [("P", [(.10, .10), (.90, .10), (.90, .70), (.70, .92), (.10, .92)], "y"), ("P", [(.90, .70), (.70, .70), (.70, .92)], "Y"),
             ("L", [(.22, .30), (.76, .30)], "N", 2), ("L", [(.22, .44), (.70, .44)], "N", 2), ("L", [(.22, .58), (.54, .58)], "N", 2)],
    "cell": [("R", .08, .06, .92, .94, "S", .02), ("R", .16, .14, .84, .86, "k", .01)] + [("R", .22 + .15 * i, .12, .28 + .15 * i, .88, "s", .01) for i in range(4)] +
            [("R", .14, .44, .86, .52, "s", .01)],
    "bucket": [("E", .16, .10, .44, .38, "o"), ("E", .38, .04, .66, .34, "Y"), ("E", .58, .12, .86, .40, "o"), ("P", [(.10, .34), (.90, .34), (.78, .96), (.22, .96)], "w"),
               ("P", [(.24, .34), (.36, .34), (.40, .96), (.32, .96)], "r"), ("P", [(.48, .34), (.60, .34), (.58, .96), (.50, .96)], "r"),
               ("P", [(.72, .34), (.82, .34), (.74, .96), (.68, .96)], "r")],
    "santa_hat": [("P", [(.14, .74), (.34, .20), (.62, .10), (.90, .34), (.78, .40), (.70, .34), (.84, .74)], "r"), ("R", .06, .70, .92, .90, "w", .08),
                  ("E", .78, .30, .96, .48, "w")],
    "tree": [("R", .42, .82, .58, .98, "N", .01), ("P", [(.06, .86), (.5, .40), (.94, .86)], "G"), ("P", [(.14, .62), (.5, .22), (.86, .62)], "g"),
             ("P", [(.24, .38), (.5, .06), (.76, .38)], "g"), ("P", _star(.5, .08, .09), "y"), ("E", .34, .66, .42, .74, "r"), ("E", .58, .50, .66, .58, "y"),
             ("E", .62, .70, .70, .78, "b")],
    "apple": [("E", .08, .26, .58, .92, "r"), ("E", .42, .26, .92, .92, "r"), ("P", [(.26, .40), (.74, .40), (.74, .84), (.26, .84)], "r", 0), ("L", [(.5, .34), (.56, .12)], "N", 4),
              ("P", [(.56, .20), (.72, .04), (.86, .10), (.74, .24)], "g"), ("E", .20, .38, .30, .52, "w")],
    "pen": [("P", [(.70, .06), (.92, .26), (.38, .82), (.16, .62)], "b"), ("P", [(.16, .62), (.38, .82), (.06, .94)], "e"), ("P", [(.12, .82), (.18, .88), (.06, .94)], "k")],
    "dough": [("R", .20, .20, .80, .94, "y", .05), ("R", .16, .06, .84, .26, "r", .05), ("E", .34, .44, .66, .76, "p")],
    "wallpaper": [("R", .22, .10, .92, .90, "l", .02), ("E", .08, .06, .34, .94, "e"), ("E", .16, .38, .26, .62, "N")] +
                 [("E", .44 + .22 * i, .22 + .26 * j, .56 + .22 * i, .34 + .26 * j, "p") for i in range(2) for j in range(3)],
    "tyre": [("E", .04, .04, .96, .96, "k"), ("E", .24, .24, .76, .76, "s"), ("E", .42, .42, .58, .58, "S")] +
            [("L", [(.5 + math.cos(a) * .36, .5 + math.sin(a) * .36), (.5 + math.cos(a) * .45, .5 + math.sin(a) * .45)], "S", 2) for a in [i * math.pi / 6 for i in range(12)]],
    "star": [("P", _star(.5, .54, .48), "y")],
    "book": [("P", [(.06, .16), (.50, .24), (.94, .16), (.94, .82), (.50, .92), (.06, .82)], "R"), ("P", [(.12, .12), (.50, .20), (.50, .84), (.12, .76)], "w"),
             ("P", [(.88, .12), (.50, .20), (.50, .84), (.88, .76)], "w"), ("L", [(.20, .30), (.42, .35)], "S", 1), ("L", [(.20, .42), (.42, .47)], "S", 1),
             ("L", [(.58, .35), (.80, .30)], "S", 1), ("L", [(.58, .47), (.80, .42)], "S", 1)],
    "bird": [("P", [(.70, .34), (.98, .42), (.72, .48)], "y"), ("E", .16, .36, .72, .80, "n"), ("E", .50, .16, .80, .50, "n"), ("P", [(.02, .40), (.26, .52), (.18, .68)], "N"),
             ("P", [(.28, .48), (.56, .50), (.36, .74)], "N"), ("E", .64, .26, .71, .34, "k"), ("L", [(.40, .80), (.40, .96)], "k", 2), ("L", [(.52, .78), (.52, .96)], "k", 2)],
    "jet": [("P", [(.30, .50), (.56, .50), (.30, .90), (.18, .90)], "S"), ("P", [(.04, .22), (.16, .22), (.30, .46), (.10, .50)], "S"), ("P", [(.04, .46), (.70, .38), (.99, .52),
            (.70, .60), (.06, .60)], "s"), ("P", [(.56, .40), (.70, .32), (.84, .46)], "c")],
    "check": [("R", .03, .24, .97, .78, "e", .02), ("L", [(.10, .38), (.46, .38)], "S", 2), ("L", [(.10, .54), (.62, .54)], "S", 1), ("R", .68, .32, .90, .46, "w", .01),
              ("T", .79, .39, "$", "G", .13), ("L", [(.60, .68), (.68, .62), (.76, .70), (.90, .62)], "B", 2)],
    "tractor": [("R", .40, .36, .88, .62, "r", .04), ("R", .22, .12, .52, .48, "c", .03), ("L", [(.74, .36), (.74, .14)], "k", 4), ("E", .04, .40, .54, .92, "k"), ("E", .18, .54, .40, .78, "y"),
                ("E", .66, .60, .94, .90, "k"), ("E", .74, .68, .86, .82, "y")],
    "diamond": [("P", [(.06, .36), (.26, .12), (.74, .12), (.94, .36), (.50, .94)], "c"), ("P", [(.32, .36), (.42, .14), (.58, .14), (.68, .36), (.50, .88)], "w")],
    "ring": [("E", .16, .34, .84, .98, "y"), ("E", .28, .46, .72, .88, "e"), ("P", [(.32, .16), (.42, .04), (.58, .04), (.68, .16), (.5, .40)], "c")],
    "sandwich": [("P", [(.04, .70), (.5, .14), (.96, .70)], "t"), ("R", .04, .66, .96, .76, "g", .02), ("R", .06, .74, .94, .84, "p", .02), ("R", .04, .82, .96, .94, "t", .03)],
    "glass": [("P", [(.24, .08), (.76, .08), (.68, .92), (.32, .92)], "c"), ("P", [(.27, .34), (.73, .34), (.68, .92), (.32, .92)], "Y"), ("L", [(.36, .44), (.40, .80)], "w", 2)],
    "newspaper": [("R", .06, .10, .94, .92, "e", .02), ("T", .5, .24, "NEWS", "k", .20), ("L", [(.12, .36), (.88, .36)], "k", 2), ("R", .12, .44, .46, .72, "s", .01)] +
                 [("L", [(.52, .46 + .08 * i), (.88, .46 + .08 * i)], "S", 1) for i in range(5)] + [("L", [(.12, .80), (.88, .80)], "S", 1)],
    "stamp_no": [("R", .04, .26, .96, .74, "e", .04), ("T", .5, .5, "NO", "r", .44)],
    "stamp_rejected": [("R", .02, .30, .98, .70, "e", .04), ("T", .5, .5, "REJECTED", "r", .22)],
    "question": [("E", .06, .06, .94, .94, "y"), ("T", .5, .5, "?", "k", .66)],
    "warning": [("P", [(.5, .06), (.97, .90), (.03, .90)], "y"), ("T", .5, .62, "!", "k", .50)],
    "quake": [("P", [(.04, .30), (.96, .30), (.96, .92), (.04, .92)], "n"), ("P", [(.44, .30), (.58, .30), (.50, .50), (.64, .62), (.52, .92), (.42, .92), (.50, .66),
              (.36, .54)], "k"), ("R", .10, .12, .28, .30, "r", .01), ("R", .72, .08, .90, .30, "b", .01)],
    "cat": [("P", [(.16, .06), (.40, .24), (.14, .42)], "o"), ("P", [(.84, .06), (.60, .24), (.86, .42)], "o"), ("E", .12, .16, .88, .86, "o"), ("E", .28, .38, .42, .54, "w"),
            ("E", .58, .38, .72, .54, "w"), ("E", .33, .42, .40, .52, "k"), ("E", .60, .42, .67, .52, "k"), ("P", [(.45, .60), (.55, .60), (.5, .67)], "p"),
            ("L", [(.04, .60), (.30, .62)], "k", 1), ("L", [(.96, .60), (.70, .62)], "k", 1)],
    "lock": [("A", .26, .06, .74, .70, 180, 360, "S", 6), ("R", .14, .40, .86, .94, "y", .06), ("E", .42, .56, .58, .72, "k"), ("R", .46, .66, .54, .82, "k", .01)],
    "flag_finish": [("L", [(.14, .04), (.14, .98)], "N", 5)] + [("R", .16 + .2 * i, .08 + .14 * j, .36 + .2 * i, .22 + .14 * j, "k" if (i + j) % 2 else "w", .0)
                    for i in range(4) for j in range(4)],
    "keyboard": [("R", .02, .26, .98, .76, "S", .05)] + [("R", .07 + .098 * i, .32 + .12 * j, .145 + .098 * i, .41 + .12 * j, "w", .01) for i in range(9) for j in range(3)] +
                [("R", .28, .665, .72, .72, "w", .01)],
    "tablet": [("R", .14, .04, .86, .96, "k", .07), ("R", .20, .12, .80, .84, "c", .02), ("E", .46, .87, .54, .94, "s"), ("R", .28, .20, .46, .36, "y", .03),
               ("R", .54, .20, .72, .36, "r", .03), ("R", .28, .46, .46, .62, "g", .03), ("R", .54, .46, .72, .62, "v", .03)],
    "camera": [("R", .30, .14, .58, .32, "S", .03), ("R", .04, .26, .96, .86, "k", .07), ("E", .28, .34, .72, .78, "s"), ("E", .36, .42, .64, .70, "c"), ("E", .80, .32, .90, .42, "r")],
    "door": [("R", .20, .04, .80, .96, "n", .02), ("R", .30, .14, .70, .44, "t", .02), ("R", .30, .54, .70, .86, "t", .02), ("E", .64, .46, .74, .56, "y")],
    "bridge": [("A", .10, .22, .90, 1.20, 180, 360, "S", 5), ("L", [(.30, .30), (.30, .62)], "S", 2), ("L", [(.50, .24), (.50, .62)], "S", 2), ("L", [(.70, .30), (.70, .62)], "S", 2),
               ("R", .01, .60, .99, .72, "r", .01), ("R", .12, .72, .22, .94, "S", .01), ("R", .78, .72, .88, .94, "S", .01)],
    "shield": [("P", [(.5, .04), (.90, .16), (.86, .62), (.5, .96), (.14, .62), (.10, .16)], "b"), ("P", _star(.5, .46, .24), "y")],
    "fire": [("P", [(.50, .02), (.66, .30), (.80, .22), (.92, .60), (.74, .94), (.26, .94), (.08, .60), (.22, .34), (.36, .44)], "r"),
             ("P", [(.52, .42), (.68, .66), (.62, .92), (.38, .92), (.32, .68)], "y")],
    "heart": [("E", .06, .10, .54, .58, "r"), ("E", .46, .10, .94, .58, "r"), ("P", [(.10, .46), (.90, .46), (.50, .94)], "r", 0), ("E", .18, .20, .30, .32, "w")],
    "hourglass": [("P", [(.20, .12), (.80, .12), (.54, .50), (.80, .88), (.20, .88), (.46, .50)], "c"), ("P", [(.30, .24), (.70, .24), (.50, .48)], "y"),
                  ("P", [(.28, .86), (.72, .86), (.50, .66)], "y"), ("R", .12, .04, .88, .14, "n", .02), ("R", .12, .86, .88, .96, "n", .02)],
    "ladder": [("L", [(.26, .04), (.26, .96)], "n", 5), ("L", [(.74, .04), (.74, .96)], "n", 5)] + [("L", [(.26, .16 + .17 * i), (.74, .16 + .17 * i)], "n", 4) for i in range(5)],
    "piggy_bank": [("R", .26, .74, .38, .92, "p", .02), ("R", .62, .74, .74, .92, "p", .02), ("P", [(.24, .30), (.30, .10), (.44, .26)], "p"), ("E", .10, .22, .88, .84, "p"),
                   ("E", .02, .44, .24, .68, "p"), ("E", .26, .38, .33, .46, "k"), ("R", .46, .22, .66, .27, "k", .01), ("E", .48, .02, .64, .18, "y")],
    "clapper": [("R", .06, .36, .94, .94, "k", .03), ("P", [(.05, .22), (.90, .04), (.94, .18), (.09, .36)], "w"), ("P", [(.24, .18), (.36, .155), (.42, .29), (.30, .315)], "k"),
                ("P", [(.54, .12), (.66, .09), (.72, .225), (.60, .25)], "k"), ("P", [(.42, .52), (.42, .80), (.66, .66)], "w")],
    "headphones": [("A", .14, .08, .86, .96, 180, 360, "k", 7), ("R", .04, .48, .26, .88, "r", .07), ("R", .74, .48, .96, .88, "r", .07)],
    "candy": [("P", [(.02, .28), (.30, .50), (.02, .72)], "p"), ("P", [(.98, .28), (.70, .50), (.98, .72)], "p"), ("E", .22, .22, .78, .78, "r"), ("L", [(.36, .34), (.62, .66)], "w", 4)],
    "mountain": [("P", [(.02, .92), (.38, .14), (.66, .92)], "S"), ("P", [(.40, .92), (.70, .36), (.98, .92)], "s"), ("P", [(.27, .38), (.38, .14), (.47, .40), (.38, .34)], "w")],
    "robot": [("L", [(.5, .18), (.5, .04)], "k", 3), ("R", .16, .18, .84, .72, "s", .08), ("E", .28, .32, .44, .48, "c"), ("E", .56, .32, .72, .48, "c"), ("R", .34, .56, .66, .62, "k", .01),
              ("R", .30, .74, .70, .96, "S", .04)],
    "scissors": [("L", [(.30, .66), (.70, .06)], "s", 6), ("L", [(.70, .66), (.30, .06)], "s", 6), ("E", .12, .62, .40, .92, "r"), ("E", .60, .62, .88, .92, "r"), ("E", .47, .37, .53, .43, "k")],
    "umbrella": [("P", [(.04, .50), (.14, .24), (.5, .06), (.86, .24), (.96, .50), (.80, .44), (.66, .50), (.5, .44), (.34, .50), (.20, .44)], "r"),
                 ("L", [(.5, .44), (.5, .86), (.42, .94), (.34, .88)], "N", 4)],
}

ALIAS = {"truck": "van", "email": "envelope", "movie": "clapper", "film": "clapper", "music": "headphones", "chocolate": "candy", "smartphone": "phone", "pager": "phone", "piggybank": "piggy_bank", "flame": "fire", "money": "cash", "paper": "contract", "cheque": "check", "shoe": "sneaker", "building": "bank", "letter": "envelope", "cd": "disc", "dvd": "disc",
         "tape": "vhs", "poem": "note", "prison": "cell", "soda": "can", "rejected": "stamp_rejected", "no": "stamp_no"}

# what the narrator says -> what pops up, for scripts nobody marked by hand. Only concrete, harmless things.
KEYWORDS = {
    "console": "console", "consoles": "console", "controller": "controller", "cartridge": "cartridge", "cartridges": "cartridge", "disc": "disc", "discs": "disc", "cd": "disc",
    "chip": "chip", "chips": "chip", "handshake": "handshake", "partnership": "handshake", "auction": "gavel", "judge": "gavel", "court": "gavel", "lawsuit": "gavel", "sued": "gavel",
    "television": "tv", "tv": "tv", "microphone": "microphone", "speech": "microphone", "dice": "dice", "house": "house", "houses": "house", "hotel": "hotel", "hotels": "hotel",
    "patent": "patent", "patents": "patent", "letter": "envelope", "envelope": "envelope", "mail": "envelope", "videotape": "vhs", "videotapes": "vhs", "tapes": "vhs", "popcorn": "popcorn",
    "clock": "clock", "midnight": "clock", "calendar": "calendar", "key": "key", "keys": "key", "store": "store", "shop": "store", "stores": "store", "shops": "store",
    "soccer": "football", "medal": "medal", "factory": "factory", "factories": "factory", "map": "map", "maps": "map", "soda": "can", "cola": "can", "can": "",
    "bottle": "bottle", "bottles": "bottle", "submarine": "submarine", "submarines": "submarine", "ship": "ship", "ships": "ship", "warships": "ship", "worldwide": "globe",
    "pizza": "pizza", "vacuum": "vacuum", "plane": "plane", "airline": "plane", "flight": "plane", "flights": "plane", "ticket": "ticket", "tickets": "ticket", "suitcase": "suitcase",
    "van": "van", "truck": "van", "washing": "washer", "teddy": "bear", "bears": "bear", "magnifying": "magnifier", "bubble": "bubble", "bank": "bank", "banks": "bank", "safe": "",
    "crashed": "chart_down", "collapsed": "chart_down", "plunged": "chart_down", "soared": "chart_up", "doubled": "chart_up", "tripled": "chart_up", "prison": "cell", "jail": "cell",
    "chicken": "bucket", "santa": "santa_hat", "christmas": "tree", "apple": "", "pen": "pen", "tyre": "tyre", "tyres": "tyre", "tire": "tyre", "tires": "tyre", 
    "book": "book", "books": "book", "bird": "bird", "jet": "jet", "cheque": "check", "check": "", "tractor": "tractor", "tractors": "tractor", "ring": "ring", "diamond": "diamond",
    "diamonds": "diamond", "gem": "diamond", "gems": "diamond", "jewel": "diamond", "jewels": "diamond", "jewelry": "ring", "rings": "ring", "sandwich": "sandwich", "beer": "glass", "newspaper": "newspaper", "newspapers": "newspaper", "headlines": "newspaper", "rejected": "stamp_rejected",
    "refused": "stamp_no", "warning": "warning", "warned": "warning", "earthquake": "quake", "cat": "cat", "secret": "lock", "umbrella": "umbrella", "umbrellas": "umbrella",
    "keyboard": "keyboard", "keyboards": "keyboard", "tablet": "tablet", "tablets": "tablet", "touchscreen": "tablet", "camera": "camera", "cameras": "camera", "door": "door", "doors": "door",
    "bridge": "bridge", "burned": "fire", "burning": "fire", "ladder": "ladder", "savings": "piggy_bank", "film": "clapper", "films": "clapper", "movie": "clapper", "movies": "clapper",
    "music": "headphones", "songs": "headphones", "candy": "candy", "chocolate": "candy", "mountain": "mountain", "robot": "robot", "robots": "robot", "scissors": "scissors", "email": "envelope",
    "emails": "envelope", "smartphone": "phone", "smartphones": "phone", "iphone": "phone", "iphones": "phone", "pager": "phone", "app": "phone", "apps": "phone", "trucks": "van",
    "dollars": "cash", "pounds": "coins", "boss": "briefcase", "ceo": "briefcase", "founder": "lightbulb", "invented": "lightbulb", "bankrupt": "chart_down",
    "bankruptcy": "chart_down", "deadline": "clock", "late": "clock", "award": "trophy", "won": "trophy", "security": "lock", "software": "laptop", "website": "laptop", "internet": "globe",
    "toys": "bear", "toy": "bear", "bread": "sandwich", "restaurant": "burger", "restaurants": "burger", "wine": "bottle", "police": "shield", "protect": "shield",
    "phone": "phone", "phones": "phone", "laptop": "laptop", "computer": "laptop", "coffee": "coffee", "contract": "contract", "trophy": "trophy", "rocket": "rocket", "idea": "lightbulb",
    "box": "box", "boxes": "box", "warehouse": "box", "warehouses": "box", "cereal": "box", "grocery": "store", "groceries": "store", "supermarket": "store", "supermarkets": "store", "bookstore": "book", "bookstores": "book", "bookshop": "book", "burger": "burger", "burgers": "burger", "sneakers": "sneaker", "shoes": "sneaker", "cars": "car", "crown": "crown", "king": "crown",
}

_cache = {}


def exists(name):
    import props
    name = ALIAS.get(name, name)
    return name in O or name in props.PROPS


def plain(name, size):
    """The object without its sticker edge, `size` px."""
    name = ALIAS.get(name, name)
    if name not in O:
        import props
        base = props.draw_prop(name, int(size))
    else:
        S = int(size * 2)
        base = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(base)
        lw = max(3, int(S * 0.026))
        col = lambda c: C[c] + (255,)  # noqa: E731
        for sh in O[name]:
            kind = sh[0]
            if kind == "R":
                _, x0, y0, x1, y1, c, r = sh
                d.rounded_rectangle((x0 * S, y0 * S, x1 * S, y1 * S), radius=int(r * S), fill=col(c), outline=INK, width=lw)
            elif kind == "E":
                _, x0, y0, x1, y1, c = sh
                d.ellipse((x0 * S, y0 * S, x1 * S, y1 * S), fill=col(c), outline=INK, width=lw if x1 - x0 > .12 else max(2, lw // 2))
            elif kind == "P":
                pts = [(x * S, y * S) for x, y in sh[1]]
                d.polygon(pts, fill=col(sh[2]))
                if len(sh) == 3:
                    d.line(pts + pts[:2], fill=INK, width=lw, joint="curve")
            elif kind == "L":
                d.line([(x * S, y * S) for x, y in sh[1]], fill=col(sh[2]), width=max(2, int(lw * 0.7 * sh[3])), joint="curve")
            elif kind == "A":
                _, x0, y0, x1, y1, a0, a1, c, k = sh
                d.arc((x0 * S, y0 * S, x1 * S, y1 * S), a0, a1, fill=INK, width=lw * k // 2 + lw)
            elif kind == "T":
                import fx
                f = ImageFont.truetype(fx.big_font_path(), max(8, int(S * sh[5])))
                d.text((sh[1] * S, sh[2] * S), sh[3], font=f, fill=col(sh[4]), anchor="mm")
        base = base.resize((S // 2, S // 2), Image.LANCZOS)
    return base


def draw(name, size):
    """RGBA sticker of an object (white cut-out edge, soft shadow), about `size` px tall."""
    key = (ALIAS.get(name, name), int(size))
    if key in _cache:
        return _cache[key]
    base = plain(name, size * 0.86)
    pad = max(6, int(size * 0.07))
    big = Image.new("RGBA", (base.width + 2 * pad, base.height + 2 * pad), (0, 0, 0, 0))
    big.paste(base, (pad, pad), base)
    edge = max(3, int(size * 0.026))
    solid = big.split()[3].point(lambda v: 255 if v > 120 else 0)
    ring = solid.filter(ImageFilter.MaxFilter(edge * 2 + 1)).filter(ImageFilter.GaussianBlur(1))
    out = Image.new("RGBA", big.size, (0, 0, 0, 0))
    out.paste((0, 0, 0, 90), (edge, edge + 2), ring.filter(ImageFilter.GaussianBlur(edge)).crop((0, 0, big.width - edge, big.height - edge - 2)))
    out.paste((255, 255, 255, 255), (0, 0), ring)
    out.alpha_composite(big)
    _cache[key] = out
    return out


# ---------------------------------------------------------------- when does what pop up?
MARK = re.compile(r"\{([a-z_]+)\}\s*")
POP_SEC, POP_GAP = 2.1, 1.0


def unmark(text):
    """'The {console}console failed' -> ('The console failed', [[1, 'console', 'console', 3]])
    = [word index, object, trigger word, words in the text]."""
    out, marks = [], []
    for tok in MARK.sub(lambda m: f"\u0001{m.group(1)}\u0001", str(text)).split():
        found = re.findall("\u0001([a-z_]+)\u0001", tok)
        tok = re.sub("\u0001[a-z_]+\u0001", "", tok)
        for f in found:
            marks.append((len(out), f))
        if tok:
            out.append(tok)
    return " ".join(out), [[i, f, _norm(out[min(i, len(out) - 1)]) if out else "", len(out)] for i, f in marks]


def _norm(w):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"['\u2019]s$", "", str(w).lower().strip(".,!?;:\"")))


def _moment(words, idx, trigger, total):
    """Start time of the trigger word: the voice service may split or join words, so the same word nearest to
    the expected place wins; without one the proportional place is used."""
    if not words:                 # (nothing is said in this piece: never)
        return -1.0
    want = idx * len(words) / max(1, total)
    same = [k for k, w in enumerate(words) if trigger and _norm(w[0]) == trigger]
    k = min(same, key=lambda j: abs(j - want)) if same else min(len(words) - 1, int(round(want)))
    return words[k][1]


MEMORY = {"scene": 0, "last": {}, "count": {}}   # one video per process: an automatic object never becomes wallpaper


def pops(words, sec, marks=None, start=0.0, gap=5.0, most=2, memory=None):
    """[(time, object)] for one scene. Marks from the library come first; KEYWORDS fill the free time, never two
    within `gap` seconds (3.2 beside a mark), never the same object twice, at most `most` (one more with marks). memory: the automatic
    ones also stay away for 4 scenes and come at most 3 times in a video."""
    out = []
    if not words:
        return out
    for idx, name, trigger, total in marks or []:
        if not exists(name):
            continue
        t = max(0.0, _moment(words, idx, trigger, total) - 0.05)
        if start - 1.5 <= t < start:
            t = start  # the opening words are still on screen: a moment later is fine
        t = max(t - 0.9, min(t, sec - 1.5))  # the last word of a scene: a moment earlier, long enough to see it
        if t >= start and t <= sec - 0.9 and all(abs(t - o[0]) >= POP_GAP for o in out):
            out.append((round(t, 3), name))
    if marks:
        gap, most = 3.2, len(out) + 1
    used = {ALIAS.get(n, n) for _, n in out}
    if memory is not None:
        memory["scene"] += 1
        used |= {n for n, k in memory["last"].items() if memory["scene"] - k <= 4}
        used |= {n for n, k in memory["count"].items() if k >= 3}
    for tok, t, _e in words:
        name = KEYWORDS.get(_norm(tok))
        t = max(0.0, t - 0.05)
        if name and name not in used and start <= t < sec - 1.3 and len(out) < most \
                and all(abs(t - o[0]) >= gap for o in out):
            out.append((round(t, 3), name))
            used.add(name)
    if memory is not None:
        for _, n in out:
            n = ALIAS.get(n, n)
            memory["last"][n] = memory["scene"]
            memory["count"][n] = memory["count"].get(n, 0) + 1
    return sorted(out)


def scale_at(dt, dur=POP_SEC):
    """Size of a pop-up dt seconds after it appeared: springs in with a little overshoot, breathes, shrinks away."""
    if dt < 0 or dt > dur:
        return 0.0
    if dt < 0.32:
        q = dt / 0.32
        return max(0.0, 1 - math.exp(-5 * q) * math.cos(7.5 * q))
    if dt > dur - 0.16:
        return max(0.0, (dur - dt) / 0.16)
    return 1 + 0.025 * math.sin(dt * 5)
