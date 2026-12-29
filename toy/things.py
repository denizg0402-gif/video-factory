"""The toy box: every object of objects.py as a thick 3D toy, plus the things worth their own model.

objects.O describes a thing as a few flat shapes on a square (rounded box, ellipse, polygon, line, arc, letters). Here each
shape becomes a bevelled plate, every next one a little thicker, so the picture turns into a relief toy that looks right from
the front, the side and behind. No file is downloaded.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import toy as T  # noqa: E402
from mathutils import Vector  # noqa: E402

PAINT = {}       # {name: "#rrggbb"}: the colour the story gives a thing (28 Dec 2026: a story about a pink pen showed a blue one)
COLORS, SHAPES, ALIAS = {}, {}, {}     # filled from the plan (objects.py needs Pillow, which Blender does not have)
INK = "#2d2a33"


def load(vocab):
    COLORS.update({k: tuple(v) for k, v in vocab["C"].items()})
    SHAPES.update(vocab["O"])
    ALIAS.update(vocab["ALIAS"])


def plate(pts, depth, material, parent, y=0.0, bevel=0.012, name="plate"):
    """A flat shape (x, z points) with thickness, standing upright and facing the camera."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.fill_mode = "2D", "BOTH"
    cu.extrude, cu.bevel_depth, cu.bevel_resolution, cu.offset = max(0.001, depth / 2 - bevel), bevel, 3, -bevel
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, (x, z) in zip(sp.points, pts):
        p.co = (x, z, 0, 1)
    sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    cu.materials.append(material)
    ob.rotation_euler, ob.location, ob.parent = (math.pi / 2, 0, 0), (0, y, 0), parent
    return ob


def rounded(x0, z0, x1, z1, r, n=6):
    r = max(0.0001, min(r, abs(x1 - x0) / 2.01, abs(z1 - z0) / 2.01))
    out = []
    for cx, cz, a0 in ((x1 - r, z1 - r, 0), (x0 + r, z1 - r, 90), (x0 + r, z0 + r, 180), (x1 - r, z0 + r, 270)):
        out += [(cx + r * math.cos(math.radians(a0 + 90 * k / n)), cz + r * math.sin(math.radians(a0 + 90 * k / n))) for k in range(n + 1)]
    return out


def main_colour(shapes):
    """The letter of the colour that covers most of an object (ink and white are never what a story means)."""
    area = {}
    for sh in shapes:
        if sh[0] in "RE":
            n, c = abs(sh[3] - sh[1]) * abs(sh[4] - sh[2]), sh[5]
        elif sh[0] == "P":
            p, c = sh[1], sh[2]
            n = abs(sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))) / 2
        else:
            continue
        area[c] = area.get(c, 0) + n
    return max(area, key=lambda c: area[c] * (0.05 if c in "wk" else 1), default="")


def relief(shapes, size, parent, paint=None):
    """The plates of one object; its foot stands on z = 0."""
    main = main_colour(shapes) if paint else ""
    d0, k = 0.17 * size, 0
    px = lambda x: (x - 0.5) * size  # noqa: E731
    pz = lambda y: (1 - y) * size  # noqa: E731
    col = lambda c: T.mat(paint if main and c == main else T.shade(paint, 0.72) if main and c == main.upper() else COLORS.get(c, (200, 200, 200)), 0.42, coat=0.25)  # noqa: E731
    for sh in shapes:
        depth = d0 * (1 + 0.085 * min(k, 11))
        bevel = 0.014 * size
        if sh[0] == "R":
            _, x0, y0, x1, y1, c, r = sh
            bevel = min(bevel, abs(x1 - x0) * size * 0.24, abs(y1 - y0) * size * 0.24)
            plate(rounded(px(x0), pz(y1), px(x1), pz(y0), max(r, 0.012) * size), depth, col(c), parent, bevel=bevel)
        elif sh[0] == "E":
            _, x0, y0, x1, y1, c = sh
            cx, cz, rx, rz = px((x0 + x1) / 2), pz((y0 + y1) / 2), abs(x1 - x0) / 2 * size, abs(y1 - y0) / 2 * size
            plate([(cx + rx * math.cos(a), cz + rz * math.sin(a)) for a in [2 * math.pi * i / 40 for i in range(40)]], depth, col(c), parent,
                  bevel=min(bevel, rx * 0.4, rz * 0.4))
        elif sh[0] == "P":
            plate([(px(x), pz(y)) for x, y in sh[1]], depth, col(sh[2]), parent, bevel=bevel * 0.6)
        elif sh[0] == "L":
            pts = [(px(x), 0, pz(y)) for x, y in sh[1]]
            r = max(0.0095, 0.0092 * float(sh[3])) * size
            T.tube([(x, -depth / 2, z) for x, _y, z in pts], r, col(sh[2]), parent)
        elif sh[0] == "A":
            _, x0, y0, x1, y1, a0, a1, _c, w = sh
            cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
            aa = [math.radians(a0 + (a1 - a0) * i / 14) for i in range(15)]
            T.tube([(px(cx + rx * math.cos(a)), -0.02 * size, pz(cy + ry * math.sin(a))) for a in aa], (0.014 + 0.006 * w) * size,
                   T.mat(INK, 0.4), parent)
        elif sh[0] == "T":
            _, x, y, s, c, h = sh[:6]
            T.text3d(str(s), h * size * 1.15, col(c), parent, (px(x), -depth / 2 - 0.004 * size, pz(y)), deep=0.012 * size)
        k += 1


# ---------------------------------------------------------------- things with a model of their own (foot on z = 0, about 1 unit tall)
def _cash(j, s):
    for k, (dx, r) in enumerate(((0, 0.05), (0.03, -0.08), (-0.02, 0.04), (0.02, -0.03))):
        T.money(j, (dx * s, 0, (0.055 + 0.108 * k) * s), r).scale = (s, s, s)


def _coins(j, s):
    gold = T.mat("#f2b632", 0.25, metal=0.55, coat=0.4)
    for x, n in ((-0.30, 4), (0.02, 8), (0.34, 6)):
        for k in range(n):
            T.lathe([(0.15 * s, 0), (0.165 * s, 0.012 * s), (0.165 * s, 0.063 * s), (0.15 * s, 0.075 * s)], gold, j,
                    ((x + 0.012 * math.sin(k * 2.3)) * s, 0.012 * math.cos(k * 1.9) * s, k * 0.079 * s), n=36, name="coin")


def _money_bag(j, s):
    cloth = T.mat("#c99a52", 0.8)
    T.lathe(T.smooth_profile([(0.18 * s, 0.0), (0.40 * s, 0.10 * s), (0.44 * s, 0.32 * s), (0.30 * s, 0.58 * s), (0.13 * s, 0.70 * s)]), cloth, j, name="bag")
    T.lathe(T.smooth_profile([(0.13 * s, 0.70 * s), (0.17 * s, 0.76 * s), (0.25 * s, 0.86 * s), (0.20 * s, 0.88 * s)]), cloth, j, name="frill")
    T.lathe([(0.145 * s, 0.685 * s), (0.165 * s, 0.70 * s), (0.145 * s, 0.725 * s)], T.mat("#8a4b2a", 0.6), j, name="rope")
    T.text3d("$", 0.42 * s, T.mat("#2f6b3a", 0.5), j, (0, -0.445 * s, 0.31 * s), deep=0.02 * s)


def _phone(j, s):
    T.block((0.52 * s, 0.09 * s, 1.0 * s), T.mat("#23232b", 0.25, coat=0.6), j, (0, 0, 0.5 * s), bevel=0.04 * s)
    T.block((0.45 * s, 0.02 * s, 0.84 * s), T.mat("#5db7f5", 0.3, glow=0.7), j, (0, -0.042 * s, 0.52 * s), bevel=0.008 * s)
    T.ball((0.035 * s, 0.012 * s, 0.035 * s), T.mat("#e8e8ee", 0.3), j, (0, -0.045 * s, 0.05 * s))


def _laptop(j, s):
    shell = T.mat("#b9bec9", 0.3, metal=0.3)
    T.block((1.05 * s, 0.70 * s, 0.05 * s), shell, j, (0, 0, 0.03 * s), bevel=0.02 * s)
    T.block((0.90 * s, 0.36 * s, 0.012 * s), T.mat("#2c2c35", 0.5), j, (0, 0.04 * s, 0.058 * s), bevel=0.004 * s)
    lid = T.joint("lid", (0, 0.33 * s, 0.05 * s), j)
    lid.rotation_euler = (-0.22, 0, 0)
    T.block((1.05 * s, 0.045 * s, 0.70 * s), shell, lid, (0, 0, 0.35 * s), bevel=0.02 * s)
    T.block((0.95 * s, 0.01 * s, 0.60 * s), T.mat("#6cc2ff", 0.3, glow=0.8), lid, (0, -0.025 * s, 0.36 * s), bevel=0.003 * s)


def _coffee(j, s):
    T.lathe([(0.21 * s, 0), (0.30 * s, 0.70 * s), (0.27 * s, 0.70 * s)], T.mat("#faf6ee", 0.5), j)
    T.lathe([(0.245 * s, 0.20 * s), (0.255 * s, 0.20 * s), (0.292 * s, 0.50 * s), (0.28 * s, 0.50 * s)], T.mat("#2f8a57", 0.5), j)
    T.lathe([(0.32 * s, 0.69 * s), (0.33 * s, 0.72 * s), (0.30 * s, 0.78 * s), (0.27 * s, 0.79 * s)], T.mat("#4a3428", 0.4), j)


def _shopping_bag(j, s):
    T.block((0.70 * s, 0.34 * s, 0.72 * s), T.mat("#e4572e", 0.55), j, (0, 0, 0.36 * s), bevel=0.02 * s)
    for y in (-0.12, 0.12):
        T.tube([(-0.17 * s, y * s, 0.70 * s), (-0.15 * s, y * s, 0.98 * s), (0.15 * s, y * s, 0.98 * s), (0.17 * s, y * s, 0.70 * s)], 0.02 * s, T.mat("#fff3df", 0.5), j)
    T.ball((0.15 * s, 0.02 * s, 0.15 * s), T.mat("#fff3df", 0.5), j, (0, -0.17 * s, 0.38 * s))


def _contract(j, s):
    T.block((0.74 * s, 0.05 * s, 1.0 * s), T.mat("#fdfaf0", 0.7), j, (0, 0, 0.5 * s), bevel=0.012 * s)
    for k, w in enumerate((0.40, 0.54, 0.54, 0.48, 0.54)):
        T.block((w * s, 0.012 * s, 0.028 * s), T.mat("#8b90a0", 0.6), j, ((-0.27 + w / 2) * s, -0.028 * s, (0.86 - 0.105 * k) * s), bevel=0.004 * s)
    T.tube([((-0.24 + 0.07 * k) * s, -0.032 * s, (0.17 + 0.05 * (k % 2)) * s) for k in range(6)], 0.010 * s, T.mat("#2455b8", 0.4), j)
    T.lathe([(0.075 * s, 0), (0.085 * s, 0.01 * s), (0.07 * s, 0.03 * s)], T.mat("#c8322b", 0.35, coat=0.4), j, (0.24 * s, -0.025 * s, 0.17 * s)).rotation_euler = (math.pi / 2, 0, 0)


def _trophy(j, s):
    g = T.mat("#f4bc34", 0.2, metal=0.6, coat=0.5)
    T.block((0.40 * s, 0.30 * s, 0.16 * s), T.mat("#4a3020", 0.4), j, (0, 0, 0.08 * s), bevel=0.02 * s)
    T.lathe(T.smooth_profile([(0.13 * s, 0.16 * s), (0.05 * s, 0.24 * s), (0.05 * s, 0.38 * s), (0.18 * s, 0.50 * s), (0.27 * s, 0.70 * s), (0.30 * s, 0.94 * s), (0.27 * s, 0.94 * s)]), g, j)
    for q in (-1, 1):
        T.tube([(q * 0.27 * s, 0, 0.86 * s), (q * 0.47 * s, 0, 0.86 * s), (q * 0.44 * s, 0, 0.62 * s), (q * 0.22 * s, 0, 0.56 * s)], 0.028 * s, g, j)


def _briefcase(j, s):
    b = T.mat("#7a4a28", 0.45, coat=0.3)
    T.block((0.95 * s, 0.28 * s, 0.62 * s), b, j, (0, 0, 0.31 * s), bevel=0.05 * s)
    T.block((0.97 * s, 0.30 * s, 0.03 * s), T.mat("#4f2e18", 0.5), j, (0, 0, 0.40 * s), bevel=0.008 * s)
    T.tube([(-0.17 * s, 0, 0.61 * s), (-0.16 * s, 0, 0.75 * s), (0.16 * s, 0, 0.75 * s), (0.17 * s, 0, 0.61 * s)], 0.03 * s, T.mat("#4f2e18", 0.4), j)
    for q in (-1, 1):
        T.block((0.09 * s, 0.03 * s, 0.08 * s), T.mat("#f0c04a", 0.25, metal=0.6), j, (q * 0.28 * s, -0.15 * s, 0.42 * s), bevel=0.01 * s)


def _rocket(j, s):
    T.lathe(T.smooth_profile([(0.12 * s, 0.14 * s), (0.20 * s, 0.30 * s), (0.22 * s, 0.55 * s), (0.15 * s, 0.82 * s), (0.01 * s, 1.0 * s)]), T.mat("#f7f5ef", 0.35, coat=0.4), j)
    red = T.mat("#e2402f", 0.4, coat=0.3)
    T.lathe(T.smooth_profile([(0.155 * s, 0.80 * s), (0.105 * s, 0.90 * s), (0.01 * s, 1.012 * s)]), red, j)
    for k in range(3):
        a = k * 2 * math.pi / 3 + math.pi / 2
        f = T.block((0.05 * s, 0.24 * s, 0.30 * s), red, j, (math.cos(a) * 0.22 * s, math.sin(a) * 0.22 * s, 0.20 * s), (0, 0, a - math.pi / 2), bevel=0.02 * s)
        del f
    T.lathe([(0.085 * s, 0), (0.09 * s, 0.02 * s), (0.07 * s, 0.035 * s)], T.mat("#5db7f5", 0.2, coat=0.8), j, (0, -0.20 * s, 0.58 * s)).rotation_euler = (math.pi / 2, 0, 0)
    T.lathe(T.smooth_profile([(0.02 * s, -0.10 * s), (0.10 * s, 0.05 * s), (0.10 * s, 0.14 * s)]), T.mat("#ffab2e", 0.5, glow=2.5), j)


def _lightbulb(j, s):
    T.lathe(T.smooth_profile([(0.13 * s, 0.24 * s), (0.17 * s, 0.36 * s), (0.31 * s, 0.60 * s), (0.27 * s, 0.86 * s), (0.02 * s, 1.0 * s)]), T.mat("#ffe169", 0.15, glow=1.3, coat=0.6), j)
    for k in range(4):
        T.lathe([(0.12 * s, 0), (0.145 * s, 0.02 * s), (0.12 * s, 0.045 * s)], T.mat("#9aa0ab", 0.3, metal=0.7), j, (0, 0, (0.06 + 0.045 * k) * s), n=30)
    T.ball((0.07 * s, 0.07 * s, 0.05 * s), T.mat("#3a3a42", 0.4), j, (0, 0, 0.05 * s))


def _box(j, s):
    T.block((0.86 * s, 0.70 * s, 0.70 * s), T.mat("#c8935a", 0.75), j, (0, 0, 0.35 * s), bevel=0.02 * s)
    T.block((0.15 * s, 0.712 * s, 0.712 * s), T.mat("#e9cd97", 0.6), j, (0, 0, 0.35 * s), bevel=0.008 * s)


def _burger(j, s):
    bun = T.mat("#d98b3a", 0.45, soft=0.1)
    T.lathe(T.smooth_profile([(0.36 * s, 0.0), (0.44 * s, 0.05 * s), (0.43 * s, 0.16 * s)]), bun, j)
    T.lathe([(0.45 * s, 0.16 * s), (0.48 * s, 0.19 * s), (0.45 * s, 0.22 * s)], T.mat("#6fb23f", 0.5), j)
    T.lathe([(0.43 * s, 0.22 * s), (0.45 * s, 0.27 * s), (0.43 * s, 0.33 * s)], T.mat("#5b3320", 0.6), j)
    T.block((0.70 * s, 0.70 * s, 0.03 * s), T.mat("#ffc83d", 0.4), j, (0, 0, 0.345 * s), (0, 0, 0.78), bevel=0.012 * s)
    T.lathe(T.smooth_profile([(0.44 * s, 0.37 * s), (0.45 * s, 0.44 * s), (0.36 * s, 0.60 * s), (0.18 * s, 0.68 * s), (0.01 * s, 0.70 * s)]), bun, j)
    rnd = random.Random(3)
    for _ in range(26):
        a, r = rnd.uniform(0, 6.28), rnd.uniform(0.05, 0.30)
        T.ball((0.018 * s, 0.012 * s, 0.010 * s), T.mat("#fbeccb", 0.5), j, (math.cos(a) * r * s, math.sin(a) * r * s, (0.705 - 1.1 * r * r) * s), n=10)


def _sneaker(j, s):
    red = T.mat("#e33d32", 0.45)
    T.block((1.05 * s, 0.38 * s, 0.13 * s), T.mat("#faf7f0", 0.5), j, (0, 0, 0.065 * s), bevel=0.05 * s)
    T.ball((0.30 * s, 0.17 * s, 0.17 * s), red, j, (-0.24 * s, 0, 0.20 * s))
    T.ball((0.30 * s, 0.17 * s, 0.30 * s), red, j, (0.22 * s, 0, 0.27 * s))
    T.block((0.40 * s, 0.31 * s, 0.24 * s), red, j, (0.24 * s, 0, 0.44 * s), bevel=0.08 * s)
    for k in range(3):
        T.block((0.05 * s, 0.26 * s, 0.03 * s), T.mat("#faf7f0", 0.5), j, ((-0.10 + 0.085 * k) * s, 0, (0.375 + 0.045 * k) * s), (0, -0.45, 0), bevel=0.01 * s)


def _car(j, s, color="#e33d32"):
    c = T.mat(color, 0.25, coat=0.8)
    T.block((1.15 * s, 0.50 * s, 0.26 * s), c, j, (0, 0, 0.27 * s), bevel=0.08 * s)
    T.block((0.62 * s, 0.44 * s, 0.26 * s), c, j, (0.04 * s, 0, 0.48 * s), bevel=0.09 * s)
    glass = T.mat("#bfe6ff", 0.1, coat=1.0)
    for y in (-1, 1):
        T.block((0.46 * s, 0.02 * s, 0.15 * s), glass, j, (0.04 * s, y * 0.222 * s, 0.50 * s), bevel=0.008 * s)
        for x in (-0.34, 0.36):
            w = T.lathe([(0.075 * s, -0.05 * s), (0.135 * s, -0.045 * s), (0.135 * s, 0.045 * s), (0.075 * s, 0.05 * s)], T.mat("#26262c", 0.6), j, (x * s, y * 0.24 * s, 0.135 * s), n=28)
            w.rotation_euler = (math.pi / 2, 0, 0)
            T.ball((0.06 * s, 0.03 * s, 0.06 * s), T.mat("#d9dde4", 0.3, metal=0.5), j, (x * s, y * 0.275 * s, 0.135 * s))
    T.ball((0.03 * s, 0.05 * s, 0.05 * s), T.mat("#fff2b0", 0.3, glow=1.5), j, (-0.57 * s, -0.14 * s, 0.29 * s))


def _crown(j, s):
    g = T.mat("#f6c033", 0.2, metal=0.6, coat=0.5)
    T.lathe([(0.36 * s, 0.0), (0.40 * s, 0.0), (0.42 * s, 0.24 * s), (0.38 * s, 0.24 * s)], g, j)
    for k in range(7):
        a = 2 * math.pi * k / 7 - math.pi / 2
        T.lathe([(0.115 * s, 0), (0.06 * s, 0.17 * s), (0.005 * s, 0.32 * s)], g, j, (math.cos(a) * 0.36 * s, math.sin(a) * 0.36 * s, 0.22 * s), n=16)
        T.ball(0.045 * s, T.mat("#e33d32" if k % 2 else "#3d7be0", 0.15, coat=1.0), j, (math.cos(a) * 0.37 * s, math.sin(a) * 0.37 * s, 0.56 * s), n=18)


def _bomb(j, s):
    T.ball(0.40 * s, T.mat("#2a2a33", 0.25, coat=0.7), j, (0, 0, 0.40 * s))
    T.lathe([(0.11 * s, 0.76 * s), (0.12 * s, 0.86 * s), (0.09 * s, 0.87 * s)], T.mat("#5a5a66", 0.4), j)
    T.tube([(0, 0, 0.86 * s), (0.05 * s, 0, 0.98 * s), (0.18 * s, 0, 1.0 * s)], 0.022 * s, T.mat("#d9b98a", 0.7), j)
    T.ball(0.055 * s, T.mat("#ff9b2e", 0.5, glow=4.0), j, (0.20 * s, 0, 1.0 * s), n=14)


def _gem(j, s, z=0.0):
    """A cut stone: flat faces, so that every one of them catches the light differently."""
    g = T.lathe([(0.0005, 0.0), (0.30 * s, 0.30 * s), (0.31 * s, 0.33 * s), (0.20 * s, 0.45 * s), (0.0005, 0.45 * s)], T.mat("#8fdcff", 0.06, coat=1.0), j, loc=(0, 0, z), n=8, name="gem")
    for f in g.data.polygons:
        f.use_smooth = False
    return g


def _diamond(j, s):
    _gem(j, 2.1 * s)


def _ring(j, s):
    """A gold band, open in the middle, with a big stone held by four claws."""
    gold = T.mat("#f2b632", 0.16, metal=0.9, coat=0.5)
    r, w = 0.27 * s, 0.045 * s
    T.tube([(r * math.sin(2 * math.pi * k / 48), 0, w + r - r * math.cos(2 * math.pi * k / 48)) for k in range(49)], w, gold, j)
    top = 2 * r + 2 * w
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        T.tube([(0.03 * s * math.sin(a), 0.03 * s * math.cos(a), top - 0.03 * s), (0.17 * s * math.sin(a), 0.17 * s * math.cos(a), top + 0.13 * s)], 0.018 * s, gold, j)
    _gem(j, 0.80 * s, top - 0.03 * s)


def _pen(j, s):
    """A ballpoint: clear barrel with the ink inside, cap with a clip, metal tip. It leans like a pen in a hand."""
    ink = T.mat("#2f7de1", 0.35, coat=0.6)
    p = T.joint("pen", (0, 0, 0), j)
    p.rotation_euler = (0, 0.62, 0)
    T.lathe([(0.012 * s, 0), (0.030 * s, 0.05 * s), (0.034 * s, 0.09 * s)], T.mat("#d9b45a", 0.2, metal=0.8), p, n=24, name="tip")
    T.lathe([(0.034 * s, 0.09 * s), (0.085 * s, 0.24 * s), (0.092 * s, 0.26 * s), (0.092 * s, 0.74 * s), (0.0005, 0.74 * s)], ink, p, n=6, name="barrel")
    T.lathe([(0.094 * s, 0.30 * s), (0.098 * s, 0.30 * s), (0.098 * s, 0.33 * s), (0.094 * s, 0.33 * s)], T.mat("#ffffff", 0.3), p, n=6, name="band")
    T.lathe([(0.108 * s, 0.70 * s), (0.112 * s, 0.72 * s), (0.100 * s, 1.08 * s), (0.070 * s, 1.14 * s), (0.0005, 1.15 * s)], ink, p, n=28, name="cap")
    T.block((0.055 * s, 0.035 * s, 0.36 * s), ink, p, (0, -0.135 * s, 0.90 * s), bevel=0.014 * s)
    T.block((0.055 * s, 0.06 * s, 0.045 * s), ink, p, (0, -0.105 * s, 1.07 * s), bevel=0.012 * s)


# the colour that a story means when it names one: the biggest part of each model
MAIN = {"pen": "#2f7de1", "shopping_bag": "#e4572e", "briefcase": "#7a4a28", "sneaker": "#e33d32", "coffee": "#2f8a57", "phone": "#23232b", "box": "#c8935a", "rocket": "#e2402f", "diamond": "#8fdcff"}
MODELS = {"pen": _pen, "money_bag": _money_bag,"ring": _ring, "diamond": _diamond,  "cash": _cash, "coins": _coins, "phone": _phone, "laptop": _laptop, "coffee": _coffee, "shopping_bag": _shopping_bag,
          "contract": _contract, "trophy": _trophy, "briefcase": _briefcase, "rocket": _rocket, "lightbulb": _lightbulb, "box": _box, "burger": _burger,
          "sneaker": _sneaker, "car": _car, "crown": _crown, "bomb": _bomb}
import things2 as T2  # noqa: E402
MODELS.update(T2.MODELS)
MAIN.update(T2.MAIN)


def thing(name, size=1.0, parent=None, loc=(0, 0, 0)):
    """The object as a toy, `size` units tall, standing on z = 0 of the returned joint."""
    name = ALIAS.get(name, name)
    j = T.joint("thing_" + name, loc, parent)
    paint = PAINT.get(name)
    if name in MODELS:
        if paint and name in MAIN:
            T.SWAP[MAIN[name]] = paint
        try:
            MODELS[name](j, size)
        finally:
            T.SWAP.clear()
    elif name in SHAPES:
        relief(SHAPES[name], size, j, paint)
    else:
        MODELS["box"](j, size)
    return ground(j)


def ground(j):
    """Shifts the parts so that the thing really stands on z = 0 and is centred over its joint."""
    bpy.context.view_layer.update()
    inv, xs, zs = j.matrix_world.inverted(), [], []
    parts = [o for o in j.children_recursive if o.type in ("MESH", "CURVE", "FONT")]
    for o in parts:
        for c in o.bound_box:
            v = inv @ (o.matrix_world @ Vector(c))
            xs.append(v.x)
            zs.append(v.z)
    if xs:
        dx, dz = (min(xs) + max(xs)) / 2, min(zs)
        for ch in j.children:
            ch.location.x -= dx
            ch.location.z -= dz
    return j


def copy(j, parent=None, loc=(0, 0, 0)):
    """Another one of the same thing (shares its meshes: costs almost nothing)."""
    new = T.joint(j.name, loc, parent)

    def walk(src, dst):
        for ch in list(src.children):
            c = ch.copy()
            bpy.context.scene.collection.objects.link(c)
            c.parent = dst
            c.location, c.rotation_euler, c.scale = ch.location, ch.rotation_euler, ch.scale
            walk(ch, c)
    walk(j, new)
    return new
