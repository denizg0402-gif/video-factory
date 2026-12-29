"""More toys with a model of their own (30 Dec 2026): what the strange stories are about - puddings, a tower, a paperclip, coal, ice, a horse ...
Until then such a story showed a bag of money, because nobody could draw its thing. Foot on z = 0, about one unit tall, no file downloaded."""
import math
import random

import toy as T


def _arc(cx, cz, r, a0, a1, n=8):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), 0, cz + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def _flat(ob):
    """Cut faces instead of a smooth skin."""
    for f in ob.data.polygons:
        f.use_smooth = False
    return ob


def _pudding(j, s):
    T.lathe([(0.0005, 0), (0.25 * s, 0), (0.35 * s, 0.50 * s), (0.38 * s, 0.52 * s), (0.38 * s, 0.55 * s), (0.34 * s, 0.55 * s)], T.mat("#fff4e2", 0.35, coat=0.5), j, name="cup")
    T.lathe([(0.288 * s, 0.14 * s), (0.292 * s, 0.14 * s), (0.337 * s, 0.38 * s), (0.330 * s, 0.38 * s)], T.mat("#e0567a", 0.4, coat=0.4), j, name="label")
    T.lathe(T.smooth_profile([(0.345 * s, 0.53 * s), (0.31 * s, 0.61 * s), (0.17 * s, 0.68 * s), (0.0005, 0.70 * s)]), T.mat("#6b3d22", 0.25, coat=0.7), j, name="pudding")
    for r, z in ((0.17, 0.72), (0.12, 0.81), (0.07, 0.89)):
        T.ball((r * s, r * s, 0.065 * s), T.mat("#fffaf0", 0.5, soft=0.1), j, (0, 0, z * s), n=28)
    T.ball(0.062 * s, T.mat("#d8232f", 0.15, coat=1.0), j, (0, 0, 0.97 * s), n=22)
    steel = T.mat("#cfd5df", 0.2, metal=0.8)
    T.tube([(0.20 * s, -0.04 * s, 0.60 * s), (0.36 * s, -0.04 * s, 0.86 * s), (0.50 * s, -0.04 * s, 1.08 * s)], 0.022 * s, steel, j)
    T.ball((0.055 * s, 0.02 * s, 0.085 * s), steel, j, (0.52 * s, -0.04 * s, 1.12 * s), (0, 0.55, 0), n=20)


def _tower(j, s):
    iron = T.mat("#8b6748", 0.4, metal=0.35)
    for x in (-1, 1):
        for y in (-1, 1):
            T.tube([(x * 0.36 * s, y * 0.36 * s, 0), (x * 0.20 * s, y * 0.20 * s, 0.32 * s), (x * 0.085 * s, y * 0.085 * s, 0.68 * s), (x * 0.012 * s, y * 0.012 * s, 1.10 * s)], 0.034 * s, iron, j)
    T.block((0.54 * s, 0.54 * s, 0.055 * s), iron, j, (0, 0, 0.31 * s), bevel=0.012 * s)
    T.block((0.30 * s, 0.30 * s, 0.05 * s), iron, j, (0, 0, 0.60 * s), bevel=0.012 * s)
    T.block((0.12 * s, 0.12 * s, 0.05 * s), iron, j, (0, 0, 0.98 * s), bevel=0.012 * s)
    for y in (-1, 1):
        T.tube([(-0.30 * s, y * 0.31 * s, 0.10 * s), (-0.17 * s, y * 0.27 * s, 0.24 * s), (0.17 * s, y * 0.27 * s, 0.24 * s), (0.30 * s, y * 0.31 * s, 0.10 * s)], 0.020 * s, iron, j)
        for x in (-1, 1):
            T.tube([(x * 0.19 * s, y * 0.19 * s, 0.36 * s), (-x * 0.115 * s, y * 0.12 * s, 0.57 * s)], 0.014 * s, iron, j)
            T.tube([(x * 0.10 * s, y * 0.10 * s, 0.65 * s), (-x * 0.05 * s, y * 0.05 * s, 0.82 * s)], 0.011 * s, iron, j)
    T.tube([(0, 0, 1.08 * s), (0, 0, 1.22 * s)], 0.012 * s, iron, j)


def _paperclip(j, s):
    p = T.joint("clip", (0, 0, 0), j)
    p.rotation_euler = (0, 0.42, 0)
    pts = [(0.115, 0, 0.34)] + _arc(0, 0.80, 0.115, 0, 180) + _arc(0.045, 0.19, 0.16, 180, 360) + _arc(0, 0.90, 0.205, 0, 180) + [(-0.205, 0, 0.30)]
    T.tube([(x * s, y * s, z * s) for x, y, z in pts], 0.034 * s, T.mat("#e33d32", 0.18, metal=0.35, coat=0.8), p)


def _coal(j, s):
    black, rnd = T.mat("#24242c", 0.28, coat=0.6), random.Random(5)
    for x, y, z, r in ((-0.30, 0, 0.17, 0.22), (0.02, -0.08, 0.18, 0.24), (0.33, 0.02, 0.16, 0.21), (-0.14, 0.05, 0.42, 0.21), (0.18, 0.03, 0.43, 0.21), (0.02, 0.02, 0.66, 0.19)):
        _flat(T.ball((r * s, r * 0.9 * s, r * 0.85 * s), black, j, (x * s, y * s, z * s), (rnd.uniform(0, 3), rnd.uniform(0, 3), rnd.uniform(0, 3)), n=7, name="lump"))


def _ice(j, s):
    ice, light = T.mat("#a9e0fb", 0.06, coat=1.0), T.mat("#f2fcff", 0.3, glow=0.25)
    T.block((0.78 * s, 0.56 * s, 0.58 * s), ice, j, (0, 0, 0.31 * s), bevel=0.07 * s)
    T.block((0.36 * s, 0.34 * s, 0.32 * s), ice, j, (0.12 * s, 0, 0.74 * s), (0, 0, 0.5), bevel=0.05 * s)
    for x, z, h in ((-0.24, 0.40, 0.20), (-0.15, 0.36, 0.12), (0.22, 0.24, 0.16)):
        T.block((0.03 * s, 0.012 * s, h * s), light, j, (x * s, -0.283 * s, z * s), (0, 0.5, 0), bevel=0.005 * s)
    T.lathe([(0.0005, 0), (0.56 * s, 0), (0.54 * s, 0.022 * s), (0.0005, 0.022 * s)], T.mat("#7cc7ee", 0.05, coat=1.0), j, flat=0.7, name="puddle")


def _barrel(j, s):
    wood, hoop = T.mat("#a8672f", 0.55, coat=0.2), T.mat("#5d6370", 0.3, metal=0.7)
    T.lathe(T.smooth_profile([(0.29 * s, 0.0), (0.36 * s, 0.22 * s), (0.385 * s, 0.47 * s), (0.36 * s, 0.72 * s), (0.29 * s, 0.94 * s)]), wood, j, name="staves")
    T.lathe([(0.0005, 0.90 * s), (0.285 * s, 0.90 * s), (0.285 * s, 0.92 * s), (0.0005, 0.92 * s)], T.mat("#8a5122", 0.6), j, name="lid")
    for r, z in ((0.330, 0.10), (0.378, 0.32), (0.378, 0.60), (0.330, 0.82)):
        T.lathe([(r * s, z * s), ((r + 0.018) * s, (z + 0.006) * s), ((r + 0.018) * s, (z + 0.055) * s), (r * s, (z + 0.06) * s)], hoop, j, name="hoop")
    T.lathe([(0.0005, 0), (0.05 * s, 0), (0.045 * s, 0.05 * s), (0.0005, 0.05 * s)], T.mat("#3a2a1c", 0.6), j, (0, -0.375 * s, 0.47 * s), n=20).rotation_euler = (math.pi / 2, 0, 0)


def _potato(j, s):
    skin, eye, rnd = T.mat("#c99c5c", 0.7), T.mat("#8a6233", 0.8), random.Random(4)
    for x, z, k, r in ((-0.14, 0.30, 1.0, 0.25), (0.36, 0.20, 0.66, -0.4), (0.06, 0.66, 0.62, -0.15)):
        T.ball((0.40 * k * s, 0.29 * k * s, 0.29 * k * s), skin, j, (x * s, -0.05 * k * s, z * s), (0, r, 0))
        for _ in range(5):
            a, b = rnd.uniform(-1.0, 1.0), rnd.uniform(-0.8, 0.8)
            T.ball((0.022 * s, 0.012 * s, 0.014 * s), eye, j, ((x + 0.33 * k * math.sin(a)) * s, (-0.05 - 0.285 * math.cos(a) * math.cos(b)) * k * s, (z + 0.24 * k * math.sin(b)) * s), n=10)


def _rat(j, s):
    s *= 0.90
    fur, pink = T.mat("#8d8f9c", 0.7, soft=0.15), T.mat("#f2a7b0", 0.5)
    T.ball((0.38 * s, 0.25 * s, 0.27 * s), fur, j, (0.10 * s, 0, 0.31 * s))
    T.ball((0.20 * s, 0.17 * s, 0.17 * s), fur, j, (-0.31 * s, -0.02 * s, 0.40 * s))
    T.lathe(T.smooth_profile([(0.13 * s, 0), (0.08 * s, 0.12 * s), (0.02 * s, 0.20 * s)]), fur, j, (-0.42 * s, -0.02 * s, 0.38 * s), n=28).rotation_euler = (0, -1.75, 0)
    T.ball(0.035 * s, pink, j, (-0.62 * s, -0.02 * s, 0.345 * s), n=16)
    for y in (-0.14, 0.11):
        T.ball((0.10 * s, 0.03 * s, 0.11 * s), fur, j, (-0.24 * s, y * s, 0.58 * s), n=24)
        T.ball((0.07 * s, 0.03 * s, 0.08 * s), pink, j, (-0.245 * s, (y - 0.012) * s, 0.58 * s), n=20)
        T.ball((0.05 * s, 0.09 * s, 0.03 * s), pink, j, (-0.10 * s, y * s, 0.03 * s), n=16)
        T.ball((0.05 * s, 0.09 * s, 0.03 * s), pink, j, (0.28 * s, y * s, 0.03 * s), n=16)
    T.ball(0.032 * s, T.mat("#1f1f26", 0.1, coat=1.0), j, (-0.40 * s, -0.155 * s, 0.46 * s), n=16)
    T.tube([(0.44 * s, 0, 0.24 * s), (0.62 * s, 0, 0.12 * s), (0.72 * s, 0, 0.30 * s), (0.60 * s, 0, 0.52 * s), (0.70 * s, 0, 0.70 * s)], 0.026 * s, pink, j)


def _silk(j, s):
    cloth, core = T.mat("#c63d7c", 0.22, coat=0.7), T.mat("#c89a62", 0.6)
    for x, h, k in ((-0.27, 0.80, 0), (0.02, 0.96, 1), (0.31, 0.74, 2)):
        c = cloth if k == 0 else T.mat(("#e8b13a", "#2f8f8b")[k - 1], 0.22, coat=0.7)
        T.lathe([(0.0005, 0.03 * s), (0.135 * s, 0.03 * s), (0.140 * s, 0.05 * s), (0.140 * s, (h - 0.02) * s), (0.135 * s, h * s), (0.0005, h * s)], c, j, (x * s, 0.03 * k * s, 0), n=40, name="bolt")
        T.lathe([(0.0005, 0), (0.05 * s, 0), (0.05 * s, (h + 0.06) * s), (0.0005, (h + 0.06) * s)], core, j, (x * s, 0.03 * k * s, 0), n=24, name="core")
        T.block((0.016 * s, 0.05 * s, (h - 0.03) * s), c, j, ((x + 0.10) * s, (0.03 * k - 0.115) * s, h / 2 * s), (0, 0, 0.7), bevel=0.006 * s)


def _teacup(j, s):
    china, blue = T.mat("#fbfaf5", 0.15, coat=0.9), T.mat("#3b76c4", 0.2, coat=0.8)
    T.lathe([(0.0005, 0), (0.22 * s, 0), (0.48 * s, 0.06 * s), (0.49 * s, 0.085 * s), (0.22 * s, 0.045 * s), (0.0005, 0.045 * s)], china, j, name="saucer")
    T.lathe(T.smooth_profile([(0.13 * s, 0.05 * s), (0.15 * s, 0.09 * s), (0.29 * s, 0.26 * s), (0.355 * s, 0.58 * s), (0.335 * s, 0.585 * s)]), china, j, name="cup")
    T.lathe([(0.337 * s, 0.44 * s), (0.345 * s, 0.44 * s), (0.360 * s, 0.52 * s), (0.350 * s, 0.52 * s)], blue, j, name="band")
    T.lathe([(0.0005, 0.53 * s), (0.335 * s, 0.53 * s), (0.335 * s, 0.54 * s), (0.0005, 0.54 * s)], T.mat("#a85a22", 0.08, coat=1.0), j, name="tea")
    T.tube([(0.31 * s, 0, 0.50 * s), (0.50 * s, 0, 0.52 * s), (0.50 * s, 0, 0.28 * s), (0.27 * s, 0, 0.22 * s)], 0.030 * s, china, j)
    for x in (-0.09, 0.07):
        T.tube([(x * s, 0, 0.64 * s), ((x + 0.05) * s, 0, 0.74 * s), ((x - 0.04) * s, 0, 0.85 * s), ((x + 0.03) * s, 0, 0.98 * s)], 0.018 * s, T.mat("#ffffff", 0.9, glow=0.2), j)


EGG = [(0.0005, 0.0), (0.17, 0.03), (0.30, 0.17), (0.335, 0.34), (0.29, 0.56), (0.18, 0.74), (0.0005, 0.82)]


def _egg(j, s):
    T.lathe(T.smooth_profile([(r * s, z * s) for r, z in EGG]), T.mat("#f4dfc3", 0.4, coat=0.3), j, (0, 0, 0.13 * s), name="egg")
    T.lathe([(0.16 * s, 0), (0.20 * s, 0.02 * s), (0.10 * s, 0.09 * s), (0.21 * s, 0.22 * s), (0.19 * s, 0.22 * s)], T.mat("#4aa3df", 0.3, coat=0.6), j, name="stand")


def _golden_egg(j, s):
    gold = T.mat("#ffc02e", 0.22, metal=0.30, coat=0.7)
    T.lathe(T.smooth_profile([(r * s, z * s) for r, z in EGG]), gold, j, (0, 0, 0.17 * s), name="egg")
    T.lathe([(0.20 * s, 0), (0.23 * s, 0.03 * s), (0.08 * s, 0.10 * s), (0.19 * s, 0.25 * s), (0.17 * s, 0.25 * s)], gold, j, name="stand")
    for r, z in ((0.330, 0.52), (0.262, 0.77)):
        for k in range(14):
            a = 2 * math.pi * k / 14
            T.ball(0.030 * s, T.mat("#e23a5e" if k % 2 else "#4fb4ff", 0.05, coat=1.0), j, (r * math.cos(a) * s, r * math.sin(a) * s, z * s), n=12, name="stone")
    T.ball(0.055 * s, T.mat("#4fb4ff", 0.05, coat=1.0), j, (0, 0, 1.02 * s), n=18)


def _banana(j, s):
    peel, tip = T.mat("#ffd23a", 0.4, coat=0.3), T.mat("#5b3d1e", 0.7)
    n = 26
    for k in range(n + 1):
        q = k / n
        a = math.radians(212 + 116 * q)
        r = 0.155 * min(1.0, 0.42 + 2.6 * min(q, 1 - q))
        T.ball((r * s, r * s, r * s), peel, j, (0.62 * math.cos(a) * s, 0, (0.95 + 0.72 * math.sin(a)) * s), n=26, name="peel")
    for q, up in ((-0.045, 0.05), (1.04, 0.06)):
        a = math.radians(212 + 116 * q)
        T.ball((0.055 * s, 0.055 * s, up * 1.4 * s), tip, j, (0.62 * math.cos(a) * s, 0, (0.95 + 0.72 * math.sin(a)) * s), (0, -0.5 if q < 0 else 0.5, 0), n=16)


def _horse(j, s):
    s *= 0.86
    coat, mane = T.mat("#9a5a2e", 0.55, coat=0.2), T.mat("#3b2317", 0.7)
    T.ball((0.37 * s, 0.19 * s, 0.21 * s), coat, j, (0.08 * s, 0, 0.56 * s))
    for x, y in ((-0.18, -0.10), (-0.14, 0.10), (0.31, -0.10), (0.35, 0.10)):
        T.lathe([(0.045 * s, 0.05 * s), (0.050 * s, 0.25 * s), (0.085 * s, 0.50 * s)], coat, j, (x * s, y * s, 0), n=24, name="leg")
        T.lathe([(0.0005, 0), (0.062 * s, 0), (0.052 * s, 0.07 * s), (0.0005, 0.07 * s)], mane, j, (x * s, y * s, 0), n=24, name="hoof")
    T.lathe(T.smooth_profile([(0.15 * s, 0), (0.115 * s, 0.22 * s), (0.10 * s, 0.42 * s)]), coat, j, (-0.17 * s, 0, 0.62 * s), n=30, name="neck").rotation_euler = (0, -0.62, 0)
    T.ball((0.21 * s, 0.105 * s, 0.115 * s), coat, j, (-0.50 * s, 0, 0.96 * s), (0, -0.55, 0))
    T.ball((0.095 * s, 0.085 * s, 0.085 * s), T.mat("#d9a679", 0.6), j, (-0.65 * s, 0, 0.87 * s))
    for y in (-0.055, 0.055):
        T.lathe([(0.035 * s, 0), (0.028 * s, 0.07 * s), (0.0005, 0.13 * s)], coat, j, (-0.38 * s, y * s, 1.05 * s), n=14, name="ear")
    T.ball(0.026 * s, T.mat("#1c1c22", 0.1, coat=1.0), j, (-0.52 * s, -0.10 * s, 1.0 * s), n=14)
    for k in range(6):
        T.ball((0.065 * s, 0.05 * s, 0.085 * s), mane, j, ((-0.345 + 0.052 * k) * s, 0, (1.07 - 0.075 * k) * s), n=16, name="mane")
    T.tube([(0.42 * s, 0, 0.66 * s), (0.56 * s, 0, 0.62 * s), (0.60 * s, 0, 0.44 * s), (0.55 * s, 0, 0.26 * s)], 0.045 * s, mane, j)


def _chess(j, s):
    def king(x, y, k, c):
        m = T.mat(c, 0.22, coat=0.7)
        T.lathe(T.smooth_profile([(0.0005, 0), (0.23 * k * s, 0.0), (0.235 * k * s, 0.07 * k * s), (0.15 * k * s, 0.14 * k * s), (0.085 * k * s, 0.32 * k * s), (0.08 * k * s, 0.56 * k * s), (0.165 * k * s, 0.62 * k * s),
                                  (0.10 * k * s, 0.67 * k * s), (0.15 * k * s, 0.90 * k * s), (0.06 * k * s, 0.95 * k * s), (0.0005, 0.96 * k * s)]), m, j, (x * s, y * s, 0), n=44)
        T.block((0.045 * k * s, 0.045 * k * s, 0.16 * k * s), m, j, (x * s, y * s, 1.03 * k * s), bevel=0.01 * s)
        T.block((0.12 * k * s, 0.045 * k * s, 0.045 * k * s), m, j, (x * s, y * s, 1.05 * k * s), bevel=0.01 * s)
    king(-0.16, 0, 1.0, "#f4ead3")
    king(0.24, -0.06, 0.74, "#2b2b34")


def _stone_money(j, s):
    stone = T.mat("#b9b0a0", 0.9)
    d = T.lathe([(0.10 * s, -0.10 * s), (0.30 * s, -0.115 * s), (0.49 * s, -0.08 * s), (0.52 * s, 0.0), (0.49 * s, 0.08 * s), (0.30 * s, 0.115 * s), (0.10 * s, 0.10 * s), (0.085 * s, 0.0), (0.10 * s, -0.10 * s)], stone, j, (0, 0, 0.52 * s), n=30, name="disc")
    d.rotation_euler = (math.pi / 2, 0, 0)
    rnd = random.Random(9)
    for _ in range(16):
        a, r = rnd.uniform(0, 6.28), rnd.uniform(0.18, 0.44)
        T.ball((0.035 * s, 0.012 * s, 0.026 * s), T.mat("#9c9384", 0.95), j, (r * math.cos(a) * s, -0.105 * s, (0.52 + r * math.sin(a)) * s), n=10)
    T.ball((0.30 * s, 0.2 * s, 0.05 * s), T.mat("#6fae57", 0.9), j, (0.05 * s, 0, 0.03 * s))


def _pants(j, s):
    c, dark = T.mat("#3f6fb0", 0.7), T.mat("#6b4a2c", 0.5)
    T.block((0.52 * s, 0.24 * s, 0.24 * s), c, j, (0, 0, 0.88 * s), bevel=0.05 * s)
    for x in (-1, 1):
        g = T.block((0.235 * s, 0.22 * s, 0.84 * s), c, j, (x * 0.145 * s, 0, 0.44 * s), (0, -x * 0.045, 0), bevel=0.05 * s)
        del g
        T.block((0.245 * s, 0.235 * s, 0.06 * s), c, j, (x * 0.165 * s, 0, 0.05 * s), bevel=0.02 * s)
        T.tube([(x * 0.10 * s, -0.128 * s, 0.94 * s), (x * 0.14 * s, -0.128 * s, 0.86 * s), (x * 0.24 * s, -0.128 * s, 0.84 * s)], 0.007 * s, T.mat("#f1e6cf", 0.6), j)
    T.block((0.535 * s, 0.255 * s, 0.06 * s), dark, j, (0, 0, 0.975 * s), bevel=0.015 * s)
    T.block((0.08 * s, 0.02 * s, 0.07 * s), T.mat("#f0c04a", 0.2, metal=0.7), j, (0, -0.135 * s, 0.975 * s), bevel=0.01 * s)


def _tights(j, s):
    """A pair of stockings, as they hang in a shop."""
    c = T.mat("#4b3b52", 0.35, coat=0.35)          # (dark: in the colour of skin they looked like bare legs)
    T.lathe(T.smooth_profile([(0.225 * s, 0.76 * s), (0.215 * s, 0.86 * s), (0.20 * s, 1.0 * s), (0.18 * s, 1.0 * s)]), c, j, flat=0.62, name="waist")
    T.lathe([(0.200 * s, 0.975 * s), (0.212 * s, 0.98 * s), (0.208 * s, 1.04 * s), (0.190 * s, 1.04 * s)], T.mat("#e0567a", 0.5), j, flat=0.64, name="band")
    for x in (-1, 1):
        T.lathe(T.smooth_profile([(0.045 * s, 0.09 * s), (0.055 * s, 0.20 * s), (0.085 * s, 0.38 * s), (0.078 * s, 0.50 * s), (0.115 * s, 0.70 * s), (0.120 * s, 0.82 * s)]), c, j, (x * 0.112 * s, 0, 0), n=36, name="leg")
        T.ball((0.055 * s, 0.13 * s, 0.05 * s), c, j, (x * 0.112 * s, -0.06 * s, 0.06 * s), n=28, name="foot")


def _hat(j, s):
    felt = T.mat("#7a5230", 0.7)
    T.lathe([(0.0005, 0.02 * s), (0.30 * s, 0.02 * s), (0.56 * s, 0.07 * s), (0.58 * s, 0.10 * s), (0.55 * s, 0.105 * s), (0.30 * s, 0.07 * s)], felt, j, flat=0.84, name="brim")
    T.lathe(T.smooth_profile([(0.325 * s, 0.06 * s), (0.32 * s, 0.22 * s), (0.28 * s, 0.46 * s), (0.17 * s, 0.53 * s), (0.0005, 0.47 * s)]), felt, j, flat=0.86, name="crown")
    T.lathe([(0.330 * s, 0.09 * s), (0.338 * s, 0.09 * s), (0.332 * s, 0.19 * s), (0.322 * s, 0.19 * s)], T.mat("#2b2b33", 0.5), j, flat=0.87, name="band")


def _milk(j, s):
    white, blue = T.mat("#fdfdf8", 0.35, coat=0.4), T.mat("#3f8efc", 0.35, coat=0.4)
    T.block((0.46 * s, 0.46 * s, 0.70 * s), white, j, (0, 0, 0.35 * s), bevel=0.015 * s)
    T.block((0.468 * s, 0.468 * s, 0.24 * s), blue, j, (0, 0, 0.24 * s), bevel=0.015 * s)
    for y in (-1, 1):
        T.block((0.455 * s, 0.03 * s, 0.30 * s), white, j, (0, y * 0.115 * s, 0.80 * s), (y * 0.86, 0, 0), bevel=0.008 * s)
    T.block((0.455 * s, 0.05 * s, 0.10 * s), blue, j, (0, 0, 0.94 * s), bevel=0.01 * s)
    T.ball((0.09 * s, 0.012 * s, 0.11 * s), white, j, (0, -0.238 * s, 0.24 * s))


def _gold_bar(j, s):
    gold = T.mat("#ffc02e", 0.25, metal=0.30, coat=0.6)
    for x, z in ((-0.27, 0.0), (0.27, 0.0), (0.0, 0.225)):
        v = T.lathe([(0.0005, 0), (0.345 * s, 0), (0.275 * s, 0.21 * s), (0.0005, 0.21 * s)], gold, j, (x * s, 0, z * s), n=4, flat=1.0, name="bar")
        v.rotation_euler = (0, 0, math.pi / 4)
        v.scale = (1.0, 1.0, 1.0)
        _flat(v)


def _plant(j, s):
    leaf = T.mat("#3fa45c", 0.45, coat=0.3)
    T.lathe([(0.0005, 0), (0.19 * s, 0), (0.26 * s, 0.30 * s), (0.30 * s, 0.30 * s), (0.30 * s, 0.38 * s), (0.25 * s, 0.38 * s)], T.mat("#cf6a3c", 0.6), j, name="pot")
    T.lathe([(0.0005, 0.35 * s), (0.255 * s, 0.35 * s), (0.255 * s, 0.36 * s), (0.0005, 0.36 * s)], T.mat("#4a2f1e", 0.9), j, name="earth")
    T.tube([(0, 0, 0.34 * s), (0.02 * s, 0, 0.60 * s), (-0.01 * s, 0, 0.90 * s)], 0.022 * s, T.mat("#5f8f3c", 0.6), j)
    for x, z, a, k in ((-0.17, 0.62, -0.7, 1.0), (0.19, 0.70, 0.7, 1.0), (-0.14, 0.84, -0.5, 0.8), (0.11, 0.93, 0.45, 0.8)):
        T.ball((0.17 * k * s, 0.05 * s, 0.085 * k * s), leaf, j, (x * s, -0.02 * s, z * s), (0, -a if x < 0 else -a, 0), n=26, name="leaf")


def _flag(j, s):
    T.lathe([(0.0005, 0), (0.17 * s, 0), (0.15 * s, 0.05 * s), (0.0005, 0.05 * s)], T.mat("#5d6370", 0.4, metal=0.5), j, (-0.32 * s, 0, 0), n=30)
    T.tube([(-0.32 * s, 0, 0.02 * s), (-0.32 * s, 0, 1.10 * s)], 0.026 * s, T.mat("#d8dce4", 0.25, metal=0.6), j)
    T.ball(0.05 * s, T.mat("#f0c04a", 0.2, metal=0.7), j, (-0.32 * s, 0, 1.12 * s), n=20)
    cloth = T.mat("#8a4fbf", 0.55)
    for k in range(9):
        x = -0.26 + 0.085 * k
        y = 0.05 * math.sin(k * 0.95)
        T.block((0.100 * s, 0.035 * s, 0.46 * s), cloth, j, (x * s, y * s, (0.84 + 0.012 * math.sin(k * 0.95)) * s), (0, 0, 0.45 * math.cos(k * 0.95)), bevel=0.006 * s)
    T.ball((0.12 * s, 0.05 * s, 0.12 * s), T.mat("#ffd23e", 0.4), j, (0.08 * s, -0.03 * s, 0.84 * s), n=28)


def _paint(j, s):
    tin, colour = T.mat("#cdd3dd", 0.2, metal=0.7), T.mat("#8a4fbf", 0.2, coat=0.9)
    T.lathe([(0.0005, 0), (0.33 * s, 0), (0.34 * s, 0.62 * s), (0.36 * s, 0.63 * s), (0.36 * s, 0.67 * s), (0.31 * s, 0.67 * s)], tin, j, name="tin")
    T.lathe([(0.0005, 0.63 * s), (0.32 * s, 0.63 * s), (0.31 * s, 0.655 * s), (0.0005, 0.655 * s)], colour, j, name="paint")
    T.lathe([(0.336 * s, 0.14 * s), (0.348 * s, 0.14 * s), (0.350 * s, 0.46 * s), (0.340 * s, 0.46 * s)], colour, j, name="label")
    for a, h in ((-1.9, 0.30), (-1.55, 0.18), (-1.2, 0.24)):
        x, y = 0.352 * math.cos(a), 0.352 * math.sin(a)
        T.tube([(x * s, y * s, 0.66 * s), (x * s, y * s, (0.66 - h) * s)], 0.032 * s, colour, j)
        T.ball(0.042 * s, colour, j, (x * s, y * s, (0.65 - h) * s), n=16)
    T.tube([(-0.35 * s, 0, 0.58 * s), (-0.36 * s, 0, 0.95 * s), (0.36 * s, 0, 0.95 * s), (0.35 * s, 0, 0.58 * s)], 0.014 * s, tin, j)


def _sofa(j, s):
    s *= 0.90
    c, wood = T.mat("#2f8f8b", 0.75), T.mat("#8a5a2b", 0.5)
    T.block((1.20 * s, 0.50 * s, 0.20 * s), c, j, (0, 0, 0.24 * s), bevel=0.05 * s)
    T.block((1.20 * s, 0.16 * s, 0.52 * s), c, j, (0, 0.20 * s, 0.50 * s), bevel=0.06 * s)
    for x in (-1, 1):
        T.block((0.17 * s, 0.52 * s, 0.38 * s), c, j, (x * 0.58 * s, -0.01 * s, 0.36 * s), bevel=0.06 * s)
        T.block((0.50 * s, 0.40 * s, 0.13 * s), T.mat("#37a39e", 0.75), j, (x * 0.252 * s, -0.05 * s, 0.39 * s), bevel=0.045 * s)
        for y in (-0.17, 0.17):
            T.lathe([(0.025 * s, 0), (0.035 * s, 0.15 * s)], wood, j, (x * 0.52 * s, y * s, 0), n=16)


def _sunglasses(j, s):
    dark, frame = T.mat("#2a3350", 0.05, coat=1.0), T.mat("#1f1f26", 0.25, coat=0.7)
    for x in (-1, 1):
        g = T.lathe([(0.0005, -0.02 * s), (0.25 * s, -0.02 * s), (0.25 * s, 0.02 * s), (0.0005, 0.02 * s)], dark, j, (x * 0.31 * s, 0, 0.32 * s), name="glass")
        g.rotation_euler = (math.pi / 2, 0, 0)
        T.tube([(x * 0.31 * s + 0.26 * s * math.cos(2 * math.pi * k / 32), 0, 0.32 * s + 0.26 * s * math.sin(2 * math.pi * k / 32)) for k in range(33)], 0.034 * s, frame, j)
        T.tube([(x * 0.57 * s, 0, 0.38 * s), (x * 0.60 * s, 0.30 * s, 0.38 * s), (x * 0.60 * s, 0.50 * s, 0.24 * s)], 0.028 * s, frame, j)
        T.block((0.03 * s, 0.008 * s, 0.20 * s), T.mat("#ffffff", 0.3, glow=0.4), j, ((x * 0.31 - 0.09) * s, -0.028 * s, 0.38 * s), (0, 0.6, 0), bevel=0.003 * s)
    T.tube([(-0.07 * s, 0, 0.40 * s), (0, 0, 0.45 * s), (0.07 * s, 0, 0.40 * s)], 0.030 * s, frame, j)


def _fries(j, s):
    red, gold, rnd = T.mat("#e33d32", 0.45, coat=0.3), T.mat("#ffc83d", 0.5), random.Random(2)
    for k in range(15):
        x, y = -0.26 + 0.26 * (k % 3) / 1.0 + rnd.uniform(-0.04, 0.04) if k % 5 == 0 else rnd.uniform(-0.27, 0.27), rnd.uniform(-0.08, 0.08)
        h = rnd.uniform(0.62, 0.84)
        T.block((0.075 * s, 0.075 * s, h * s), gold, j, (x * s, y * s, (0.18 + h / 2) * s), (rnd.uniform(-0.08, 0.08), 0.55 * x, 0), bevel=0.012 * s)
    T.lathe([(0.0005, 0), (0.33 * s, 0), (0.42 * s, 0.52 * s), (0.39 * s, 0.52 * s)], red, j, flat=0.55, n=40, name="box")
    T.ball((0.13 * s, 0.02 * s, 0.13 * s), T.mat("#fff3df", 0.5), j, (0, -0.205 * s, 0.27 * s), n=24)


MAIN = {"pants": "#3f6fb0", "tights": "#4b3b52", "hat": "#7a5230", "paint": "#8a4fbf", "sofa": "#2f8f8b", "horse": "#9a5a2e", "paperclip": "#e33d32", "teacup": "#3b76c4", "barrel": "#a8672f", "egg": "#f4dfc3", "silk": "#c63d7c"}
MODELS = {"pudding": _pudding, "tower": _tower, "paperclip": _paperclip, "coal": _coal, "ice": _ice, "barrel": _barrel, "potato": _potato, "rat": _rat, "silk": _silk, "teacup": _teacup, "egg": _egg,
          "golden_egg": _golden_egg, "banana": _banana, "horse": _horse, "chess": _chess, "stone_money": _stone_money, "pants": _pants, "tights": _tights, "hat": _hat, "milk": _milk, "gold_bar": _gold_bar,
          "plant": _plant, "flag": _flag, "paint": _paint, "sofa": _sofa, "sunglasses": _sunglasses, "fries": _fries}
