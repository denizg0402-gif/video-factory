"""More little plays (see acts.py): surprises, machines, falls, victories. The same rules: an act builds what it needs, returns
update(t), everything is a function of the time since the shot began, s.at is the moment of the word."""
import math
import random

import acts as C
import actor as A
import things as O
import toy as T

D = math.radians


def _rival(s, **kw):
    return A.Actor(s.d.get("rival") or s.d["main"], "rival", s.d.get("seed", 1) + 5, fps=s.d["fps"], **kw)


def reveal(s):
    """A big present jumps, its lid flies off, the thing rises out of it."""
    a = s.man()
    a.mark(-1, pose="presenting", emo=s.emo, x=-0.62, turn=(16, 4, 0), face=16)
    a.mark(s.at, pose="arms_up", emo=s.emo2, turn=(20, -6, 0), gaze=(0.6, 0.6)).hop(s.at + 0.05, 0.16).hop(s.at + 0.5, 0.10)
    x, w = 0.52, 0.86
    c, rib = T.mat(s.colors[1 % len(s.colors)], 0.45, coat=0.3), T.mat("#ffffff", 0.4, coat=0.3)
    box = T.joint("box", (x, 0, 0))
    for sx, sy, px, py in ((w, 0.05, 0, -w / 2), (w, 0.05, 0, w / 2), (0.05, w, -w / 2, 0), (0.05, w, w / 2, 0)):
        T.block((sx, sy, 0.62), c, box, (px, py, 0.31), bevel=0.015)
    T.block((0.16, w + 0.09, 0.63), rib, box, (0, 0, 0.31), bevel=0.01)
    lid = T.joint("lid", (x, 0, 0.62))
    T.block((w + 0.12, w + 0.12, 0.16), c, lid, (0, 0, 0.08), bevel=0.03)
    T.block((0.17, w + 0.14, 0.17), rib, lid, (0, 0, 0.08), bevel=0.02)
    for q in (-1, 1):
        T.ball((0.17, 0.07, 0.10), rib, lid, (0.13 * q, 0, 0.24), (0, 0.5 * q, 0), n=24)
    j = O.thing(s.d.get("name") or "star", 0.95)
    glow = T.lathe([(0.001, 0), (w * 0.44, 0)], T.mat("#fff2b0", 0.6, glow=5), loc=(x, 0, 0.55), n=40)
    conf = C.confetti(46, 5, 3.4)
    cam = C.camera(s, "wide", x=0.02, z=1.30, up=1.6, d=6.0)

    def update(t):
        a.update(t)
        shake = math.sin(34 * t) * (0.035 if s.at - 0.42 < t < s.at else 0.0)
        box.rotation_euler.y = lid.rotation_euler.y = shake
        box.location.z = max(0.0, 0.05 * math.sin(20 * t)) if s.at - 0.42 < t < s.at else 0.0
        u = max(0.0, t - s.at)
        lid.location = (x + 0.95 * u, 0.7 * u, 0.62 + box.location.z + 5.0 * u - 5.2 * u * u)
        if u > 0:
            lid.rotation_euler = (2.5 * u, 4.2 * u, 0)
        if lid.location.z < 0.05 and u > 0.3:
            lid.location, lid.rotation_euler = (x + 0.92, 0.75, 0.05), (0.0, 0.35, 0.4)
        q = A.spring((t - s.at) / 0.55)
        j.location = (x, 0, 0.10 + 0.86 * q)
        k = max(0.0001, min(1.1, q)) if t > s.at else 0.0001
        j.scale = (k, k, k)
        j.rotation_euler.z = D(30 * math.sin(1.7 * (t - s.at)))        # (many things are flat: they never show their edge)
        glow.scale = (1, 1, 1) if t > s.at else (0.001,) * 3
        conf(t, s.at + 0.05)
        cam(t)
    return update


def domino(s):
    """One falls, all fall: a row of blocks tips over and the last one hits him."""
    n = 9 if s.v else 13
    a = s.man()
    x1, gap = 0.44 if s.v else 1.75, 0.235 if s.v else 0.29
    a.mark(-1, pose="hands_on_hips", emo=s.emo, x=x1 + 0.05, y=0.15, face=-34, turn=(-10, 0, 0), size=0.72 if s.v else 0.86)
    speed = 0.085
    hit = s.at + speed * n + 0.05
    a.mark(s.at + 0.2, pose="stop", emo="shocked", turn=(-16, 4, 0)).mark(hit, pose="hands_on_head", emo=s.emo2, x=x1 + (0.08 if s.v else 0.22), roll=12, dur=0.18).mark(hit + 0.45, roll=0, emo=s.emo2)
    js = []
    for k in range(n):
        q = k / (n - 1)
        x = x1 - 0.62 - gap * (n - 1 - k)
        h = 0.62 + 0.62 * q
        j = T.joint("dom", (x + 0.05, -0.18, 0))
        T.block((0.10, 0.46 + 0.16 * q, h), T.mat(C.S.PASTEL[(k + s.d.get("seed", 1)) % 8], 0.4, coat=0.4), j, (-0.05, 0, h / 2), bevel=0.02)
        T.block((0.104, 0.30, 0.02), T.mat("#ffffff", 0.5), j, (-0.05, 0, h * 0.5), bevel=0)
        js.append((j, h, s.at + speed * k))
    cam = C.camera(s, "wide", x=-0.05 if s.v else 0.3, z=1.05, up=1.7, d=5.9 if s.v else 6.4)

    def update(t):
        for k, (j, h, t0) in enumerate(js):
            u = min(1.0, max(0.0, (t - t0) / 0.26))
            stop = math.asin(min(1.0, gap / h)) if k < n - 1 else 0.55
            j.rotation_euler = (0, (math.pi / 2 - stop * 0.95) * u * u if k < n - 1 else 0.62 * u * u, 0)
        a.update(t)
        cam(t)
    return update


def scales(s):
    """What weighs more? The scale tips to one side."""
    gold = T.mat("#e8b93c", 0.25, metal=0.6, coat=0.4)
    z = 2.15 if s.v else 1.85
    T.lathe([(0.52, 0), (0.55, 0.04), (0.50, 0.10), (0.10, 0.16), (0.06, 0.3), (0.05, z - 0.1), (0.09, z), (0.001, z + 0.12)], gold, n=48, loc=(0, 0.4, 0))
    beam = T.joint("beam", (0, 0.34, z))
    r = 0.82 if s.v else 1.35
    T.tube([(-r, 0, 0), (-r * 0.5, 0, 0.09), (0, 0, 0.05), (r * 0.5, 0, 0.09), (r, 0, 0)], 0.035, gold, beam)
    pans = []
    for q, name in ((-1, s.d.get("name") or "cash"), (1, s.d.get("name2") or "box")):
        p = T.joint("pan", (q * r, 0.34, z))
        for k in range(3):
            g = 2 * math.pi * k / 3 + 0.5
            T.tube([(0, 0, 0), (0.42 * math.cos(g), 0.42 * math.sin(g), -0.80)], 0.010, gold, p)
        T.lathe(T.smooth_profile([(0.02, -0.93), (0.30, -0.90), (0.46, -0.80)]), gold, p, n=44)
        O.thing(name, 0.62, p, (0, 0, -0.88))
        pans.append((p, q))
    a = s.man()
    a.mark(-1, pose="thinking", emo=s.emo, y=-0.55, x=0.0 if s.v else -0.05, size=0.52 if s.v else 0.62, turn=(-12, -14, 0)).mark(s.at, pose="point_up", emo=s.emo2, turn=(14, -12, 0)).hop(s.at + 0.3, 0.12)
    cam = C.camera(s, "wide", z=1.42, up=1.5, d=6.1)
    side = -1 if s.d.get("seed", 1) % 2 and not s.d.get("heavy") else 1

    def update(t):
        q = A.spring((t - s.at + 0.1) / 0.9)
        tilt = D(5) * math.sin(2.2 * t) * (1 - min(1, max(0, q))) + side * D(15) * q
        beam.rotation_euler = (0, tilt, 0)
        for p, k in pans:
            p.location = (k * r * math.cos(tilt), 0.34, z - k * r * math.sin(tilt))
            p.rotation_euler = (0, 0.04 * math.sin(3 * t + k), 0.25 * math.sin(0.9 * t + k))
        a.update(t)
        cam(t)
    return update


def door(s):
    """He knocks; the door flies shut in front of him (or, when it goes well, open)."""
    good = s.d.get("good")
    a = s.man()
    x = 0.55
    wood, frame = T.mat(s.colors[0], 0.5, coat=0.2), T.mat("#fffaf0", 0.5)
    for q in (-1, 1):
        T.block((0.12, 0.24, 2.55), frame, loc=(x + q * 0.68, 0.55, 1.27), bevel=0.02)
    T.block((1.48, 0.24, 0.14), frame, loc=(x, 0.55, 2.60), bevel=0.02)
    T.block((1.24, 0.03, 2.5), T.mat("#fff1c2", 0.6, glow=1.3 if good else 0.35), loc=(x, 0.86, 1.25), bevel=0)
    j = T.joint("door", (x + 0.62, 0.52, 0))
    T.block((1.22, 0.09, 2.50), wood, j, (-0.61, 0, 1.25), bevel=0.02)
    for z in (0.70, 1.80):
        T.block((0.86, 0.03, 0.78), T.mat(T.shade(s.colors[0], 0.82), 0.5), j, (-0.61, -0.05, z), bevel=0.02)
    T.ball(0.07, T.mat("#e8b93c", 0.25, metal=0.6), j, (-1.10, -0.10, 1.22), n=22)
    a.mark(-1, pose="hammer" if good else "presenting", emo=s.emo, x=-0.42, face=42, turn=(10, 0, 0))
    if good:
        a.mark(s.at + 0.1, pose="arms_up", emo=s.emo2, face=20).hop(s.at + 0.15, 0.16)
    else:
        a.mark(s.at + 0.02, pose="stop", emo="shocked", x=-0.62, dur=0.16).mark(s.at + 0.6, pose="shrug", emo=s.emo2, face=4, turn=(0, 0, 0)).hop(s.at, 0.08)
        s.d.setdefault("shakes", [(s.at, 1.1)])
    puff = C.dust((x, 0.4, 0.05), n=10, r=0.6)
    cam = C.camera(s, "wide", x=0.05, z=1.35, up=1.5, d=5.9)

    def update(t):
        a.update(t)
        q = A.ease((t - s.at + 0.05) / 0.5) if good else min(1.0, max(0.0, (t - s.at + 0.22) / 0.22)) ** 2
        rest = math.exp(-9 * max(0, t - s.at)) * 0.10 * abs(math.cos(22 * (t - s.at))) if not good and t > s.at else 0.0
        j.rotation_euler = (0, 0, D(-96 * q) if good else D(-88 * (1 - q) - 60 * rest))
        puff(t, s.at if not good else 99)
        cam(t)
    return update


def call(s):
    """A telephone rings, he answers, the news makes him jump."""
    a = s.man()
    a.mark(-1, pose="down", emo=s.emo, x=-0.40, turn=(14, 4, 0)).mark(max(0.1, s.at - 0.35), pose="head_scratch", emo="thinking", turn=(6, 0, 0)).mark(s.at + 0.1, pose="head_scratch", emo=s.emo2, turn=(-6, -4, 0)).hop(s.at + 0.12, 0.15)
    j = T.joint("phone", (0.62, -0.1, 0))
    T.lathe([(0.30, 0), (0.32, 0.03), (0.30, 0.86), (0.33, 0.90), (0.0005, 0.90)], T.mat("#fffaf0", 0.5), loc=(0.62, 0.0, 0), n=40)
    red = T.mat("#e0392f", 0.3, coat=0.7)
    T.lathe(T.smooth_profile([(0.27, 0.0), (0.25, 0.08), (0.15, 0.22), (0.12, 0.26)]), red, j, (0, 0, 0.90), n=40)
    T.lathe([(0.105, -0.02), (0.115, 0.0), (0.105, 0.02)], T.mat("#ffffff", 0.4), j, (0, -0.21, 1.03), n=28).rotation_euler = (D(62), 0, 0)
    horn = T.joint("horn", (0.62, -0.1, 1.24))
    T.tube([(-0.22, 0, 0.0), (-0.12, 0, 0.09), (0.12, 0, 0.09), (0.22, 0, 0.0)], 0.045, red, horn)
    for q in (-1, 1):
        T.lathe([(0.06, -0.05), (0.09, -0.06), (0.08, 0.02), (0.03, 0.05)], red, horn, (0.22 * q, 0, -0.01), n=24)
    waves = [T.tube([(r * math.cos(D(g)), 0, r * math.sin(D(g))) for g in range(35, 146, 10)], 0.022, T.mat(s.accent, 0.4, glow=1.5), loc=(0.62, -0.05, 1.30)) for r in (0.34, 0.50, 0.66)]
    cam = C.camera(s, "medium", x=0.05, z=1.26, up=1.5, d=4.9 if s.v else 6.2)

    def update(t):
        a.update(t)
        ring = t < s.at - 0.2
        q = A.ease((t - s.at + 0.32) / 0.28)
        jig = 0.03 * math.sin(60 * t) if ring else 0.0
        z = a.p.root.location.z
        horn.location = (0.62 + (a.p.root.location.x + 0.44 - 0.62) * q + jig, -0.1 - 0.12 * q, 1.26 + 0.26 * q + z * q + abs(jig))
        horn.rotation_euler = (0, D(-78) * q + jig, 0)
        for k, w in enumerate(waves):
            on = ring and (t * 6 + k * 0.7) % 2 < 1.3
            w.scale = (1, 1, 1) if on else (0.0001,) * 3
        cam(t)
    return update


def empty(s):
    """Nobody comes: he waits behind his stall, a tumbleweed rolls by."""
    a = s.man()
    a.mark(-1, pose="wave", emo=s.emo if s.emo != "sad" else "happy", y=0.55).mark(max(0.7, s.at), pose="thinking", emo=s.emo2 if s.emo2 in ("sad", "worried", "shocked", "angry") else "sad", turn=(-10, 8, 0))
    a.mark(max(0.7, s.at) + 0.9, pose="shrug", emo="sad", turn=(10, 4, 0))
    c = s.colors[0]
    T.block((1.9, 0.55, 0.92), T.mat("#d9a066", 0.6), loc=(0, 0.0, 0.46), bevel=0.03)
    T.block((2.0, 0.66, 0.08), T.mat("#fbf3e2", 0.5), loc=(0, 0.0, 0.95), bevel=0.02)
    for x in (-0.93, 0.93):
        T.lathe([(0.035, 0), (0.035, 2.55)], T.mat("#fbf3e2", 0.5), loc=(x, 0.22, 0), n=14)
    for k in range(8):
        T.block((0.262, 0.95, 0.05), T.mat("#fffaf0" if k % 2 else c, 0.6), loc=(-0.92 + 0.263 * k, 0.0, 2.55), rot=(D(20), 0, 0), bevel=0.012)
    if s.d.get("name"):
        O.thing(s.d["name"], 0.46, loc=(-0.55, -0.1, 0.99))
    rnd, ball_ = random.Random(3), T.joint("weed", (0, -0.75, 0.25))
    straw = T.mat("#b98d4f", 0.9)
    for _ in range(16):
        u, v = rnd.uniform(0, 6.28), rnd.uniform(-1.2, 1.2)
        pts = [(0.24 * math.cos(u + k * 0.5) * math.cos(v + 0.3 * k), 0.24 * math.sin(u + k * 0.5) * math.cos(v + 0.3 * k), 0.24 * math.sin(v + 0.3 * k)) for k in range(6)]
        T.tube(pts, 0.012, straw, ball_)
    cam = C.camera(s, "wide", z=1.38, up=1.45, d=5.9 if s.v else 7.4)

    def update(t):
        a.update(t)
        x = -2.3 + 4.6 * (t + 0.1) / (s.sec + 0.2)
        ball_.location = (x, -0.8, 0.25 + 0.16 * abs(math.sin(4.2 * t)))
        ball_.rotation_euler = (0, 6.0 * t, 0.4)
        cam(t)
    return update


def belt(s):
    """Mass production: the same thing again and again on a moving belt."""
    a = s.man()
    a.mark(-1, pose="hands_on_hips", emo=s.emo, y=0.95, x=-0.15, size=0.98).mark(s.at, pose=s.pose(s.emo2), emo=s.emo2, turn=(8, 2, 0)).hop(s.at + 0.1, 0.12)
    steel, black = T.mat("#8b94a3", 0.35, metal=0.5), T.mat("#33363f", 0.7)
    T.block((9, 0.72, 0.10), black, loc=(0, -0.1, 0.62), bevel=0.03)
    T.block((9, 0.78, 0.12), T.mat("#f2c230", 0.5), loc=(0, -0.1, 0.52), bevel=0.02)
    for x in range(-4, 5):
        T.block((0.10, 0.6, 0.46), steel, loc=(x * 1.05 + 0.4, -0.1, 0.23), bevel=0.02)
    press = T.joint("press", (0.78, -0.1, 1.95))
    T.block((0.62, 0.62, 0.34), T.mat(s.colors[0], 0.4, coat=0.4), press, (0, 0, 0.0), bevel=0.05)
    T.lathe([(0.09, 0), (0.09, 1.5)], steel, press, (0, 0, 0.1), n=20)
    gap, v = 0.80, 1.05
    first = O.thing(s.d.get("name") or "box", 0.50)
    js = [first] + [O.copy(first) for _ in range(7)]
    marks = [T.block((0.05, 0.73, 0.012), T.mat("#5a5e6b", 0.7), loc=(0, -0.1, 0.675), bevel=0) for _ in range(12)]
    cam = C.camera(s, "wide", z=1.32, up=1.75, d=5.9)

    def update(t):
        a.update(t)
        for k, j in enumerate(js):
            x = ((k * gap - v * t) % (len(js) * gap)) - 3.0
            j.location = (x, -0.1, 0.68)
            fresh = x < 0.78                    # behind the press it is finished: it appears there
            j.scale = (1, 1, 1) if fresh else (0.45, 0.45, 0.45)
            j.rotation_euler.z = D(-12)
        for k, m in enumerate(marks):
            m.location.x = ((k * 0.6 - v * t) % 7.2) - 3.6
        phase = ((0.78 + 3.0 - 0 + v * t) % gap) / gap
        press.location.z = 1.95 - 0.62 * max(0.0, 1 - abs(phase - 0.5) / 0.28)
        cam(t)
    return update


def search(s):
    """He looks for it with a huge magnifying glass."""
    a = s.man()
    a.mark(-1, pose="presenting", emo="thinking", x=-0.25, turn=(10, 6, 0), face=8).mark(s.at, pose="point_up", emo=s.emo2, turn=(4, 0, 0)).hop(s.at + 0.05, 0.14)
    ring = T.joint("glass", (0, -0.55, 1.42))
    gold = T.mat("#e8b93c", 0.25, metal=0.6, coat=0.4)
    T.lathe([(0.44, -0.035), (0.50, -0.035), (0.50, 0.035), (0.44, 0.035), (0.44, -0.035)], gold, ring, n=60).rotation_euler = (D(90), 0, 0)
    T.capsule(0.62, 0.06, 0.07, T.mat("#6d4128", 0.5, coat=0.3), ring, (0.33, 0, -0.36)).rotation_euler = (0, D(-42), 0)
    j = O.thing(s.d.get("name") or "coins", 0.52)
    steps = [T.ball((0.09, 0.15, 0.012), T.mat("#7b5a45", 0.9), loc=(-0.95 + 0.27 * k, -0.45 - 0.10 * (k % 2), 0.012), rot=(0, 0, -1.2), n=18) for k in range(7)]
    del steps
    cam = C.camera(s, "wide", x=0.04, z=1.28, up=1.5, d=5.7)

    def update(t):
        a.update(t)
        q = A.ease((t - s.at + 0.25) / 0.35)
        look = (0.30 * math.sin(2.3 * t) - 0.05, 1.40 + 0.12 * math.sin(3.1 * t))
        x, z = look[0] + (0.66 - look[0]) * q, look[1] + (0.86 - look[1]) * q
        ring.location = (x, -0.62, z)
        ring.rotation_euler = (0, D(8 * math.sin(2 * t)), 0)
        k = max(0.0001, A.spring((t - s.at + 0.05) / 0.4)) if t > s.at - 0.05 else 0.0001
        j.location, j.scale, j.rotation_euler = (0.66, -0.15, 0.60), (k, k, k), (0, 0, 0.5 * math.sin(2 * t))
        cam(t)
    return update


def bubble(s):
    """A price, a hope, a bubble: it swells and swells, then it bursts."""
    a = s.man()
    a.mark(-1, pose="arms_up", emo="excited", y=-0.1, turn=(0, -10, 0)).mark(s.at + 0.02, pose="hands_on_head", emo="shocked", dur=0.12).mark(s.at + 0.75, pose="shrug", emo=s.emo2 if s.emo2 not in ("happy", "excited") else "sad", turn=(6, 4, 0))
    c = s.colors[1 % len(s.colors)]
    big = T.joint("bubble", (0, 0.35, 2.0))
    T.ball(0.5, T.mat(c, 0.12, coat=1.0), big, n=64)
    T.ball((0.12, 0.02, 0.08), T.mat("#ffffff", 0.2, glow=1.2), big, (-0.20, -0.44, 0.20), (0, 0.6, 0), n=20)
    word = str(s.d.get("word") or "").upper()[:9]
    if word:
        C.sign(word, C.fit(word, 0.34, 0.78), "#ffffff", big, (0, -0.52, -0.10))
    bits = [(T.ball((0.09, 0.02, 0.07), T.mat(c, 0.3), n=12), 2 * math.pi * k / 18, 0.6 + 0.5 * ((k * 7) % 5) / 5) for k in range(18)]
    s.d.setdefault("shakes", [(s.at, 1.0)])
    cam = C.camera(s, "wide", z=1.55, up=1.5, d=6.1)

    def update(t):
        a.update(t)
        if t < s.at:
            k = 0.55 + 1.25 * min(1.0, max(0.0, (t + 0.4) / (s.at + 0.4))) ** 1.4 + 0.02 * math.sin(16 * t)
            big.scale = (k * (1 + 0.02 * math.sin(9 * t)), k, k * (1 - 0.02 * math.sin(9 * t)))
        else:
            big.scale = (0.0001,) * 3
        big.location.z = 2.12 + 0.04 * math.sin(3 * t)
        for b, g, v in bits:
            u = t - s.at
            if 0 < u < 0.8:
                b.location = (math.cos(g) * (0.7 + 2.2 * v * u), 0.2 - 0.6 * u, 2.1 + math.sin(g) * (0.7 + 2.0 * v * u) - 3.0 * u * u)
                b.rotation_euler = (9 * u, 7 * u, g)
                b.scale = (0.09, 0.02, 0.07)
            else:
                b.location = (0, 0, -5)
        cam(t)
    return update


def podium(s):
    """First place: he jumps onto the highest step, confetti."""
    a, b = s.man(), _rival(s)
    c = T.mat(T.shade(s.colors[0], 0.78), 0.5, coat=0.3)
    wide = 1.0 if s.v else 1.35
    for x, h, n in ((0.0, 0.82, "1"), (-0.80 * wide, 0.50, "2"), (0.80 * wide, 0.34, "3")):
        T.block((0.78 * wide, 0.8, h), c, loc=(x, 0.1, h / 2), bevel=0.03)
        C.sign(n, 0.42 if h > 0.6 else 0.30, s.accent if n == "1" else "#ffffff", loc=(x, -0.34, h * 0.5))
    looks = s.d.get("crowd") or [s.d["main"]]
    third = A.Actor(looks[1 % len(looks)], "third", 9, simple=True)
    third.mark(-1, pose="clap", emo="happy", x=0.80 * wide, y=0.15, z=0.34, size=0.66, face=-14)
    b.mark(-1, pose="hands_on_hips", emo="angry", x=-0.80 * wide, y=0.15, z=0.50, size=0.72, face=14, turn=(12, -4, 0)).mark(s.at + 0.2, pose="facepalm", emo="sad")
    a.mark(-1, pose="fists_up", emo=s.emo, y=-0.62, size=0.70).mark(s.at - 0.22, y=0.12, z=0.82, dur=0.30, pose="arms_up", emo=s.emo2)
    a.hop(s.at - 0.20, 0.42, 0.30).hop(s.at + 0.35, 0.12).hop(s.at + 0.8, 0.10)
    cup = O.thing(s.d.get("name") or "trophy", 0.46)
    conf = C.confetti(80, 3, 4.4)
    cam = C.camera(s, "wide", z=1.42, up=1.45, d=6.0)

    def update(t):
        for m in (a, b, third):
            m.update(t)
        r = a.p.root.location
        k = A.spring((t - s.at) / 0.4) if t > s.at else 0.0001
        cup.location, cup.scale = (r.x, r.y - 0.02, r.z + 1.43), (max(0.0001, k),) * 3
        cup.rotation_euler.z = 0.4 * math.sin(2 * t)
        conf(t, s.at)
        cam(t)
    return update


def buried(s):
    """Papers rain on him until only the head looks out: debts, orders, letters."""
    a = s.man()
    a.mark(-1, pose="hold_up", emo=s.emo, y=0.0).mark(s.at, pose="hands_on_head", emo=s.emo2, turn=(0, -8, 0)).mark(s.at + 0.8, emo=s.emo2, turn=(8, 4, 0))
    rnd = random.Random(s.d.get("seed", 1))
    n, papers = 96, []
    mats = [T.mat(c, 0.7) for c in ("#ffffff", "#f4efe2", "#fff6d9", "#e8eef6")]
    for k in range(n):
        g, r = rnd.uniform(0, 6.28), 0.34 + 0.72 * math.sqrt(rnd.random())
        x, y = r * math.cos(g), 0.55 * r * math.sin(g) - 0.10
        layer = k / n
        z = 0.03 + 0.92 * layer * max(0.10, 1.12 - 0.72 * r)
        p = T.block((0.34, 0.25, 0.012), mats[k % 4], loc=(0, 0, -5), bevel=0)
        papers.append((p, x, y, z, 0.05 + (s.at + 0.85) * layer + rnd.uniform(-0.06, 0.06), rnd.uniform(0, 6.28), rnd.uniform(-0.35, 0.35)))
    cam = C.camera(s, "wide", z=1.20, up=1.5, d=5.4)

    def update(t):
        a.update(t)
        for p, x, y, z, t1, ph, tip in papers:
            u = (t - t1 + 0.55) / 0.55
            if u < 0:
                p.location = (x, y, 6.0)
            elif u < 1:
                p.location = (x + 0.16 * math.sin(5 * u + ph) * (1 - u), y, z + 3.4 * (1 - u))
                p.rotation_euler = (tip + 1.6 * math.sin(4 * u + ph) * (1 - u), tip + 1.8 * (1 - u), ph)
            else:
                p.location, p.rotation_euler = (x, y, z), (tip, 0.6 * tip, ph)
        cam(t)
    return update


def jail(s):
    """The bars come down in front of him."""
    a = s.man()
    a.mark(-1, pose="shrug", emo=s.emo, y=0.35).mark(s.at, pose="fists_up", emo=s.emo2, turn=(0, 6, 0)).mark(s.at + 0.9, pose="down", emo="sad", turn=(-10, 12, 0)).hop(s.at + 0.02, 0.10)
    j = T.joint("bars", (0, -0.35, 5))
    iron = T.mat("#59606f", 0.3, metal=0.7)
    for k in range(-4, 5) if s.v else range(-7, 8):
        T.lathe([(0.045, 0), (0.045, 2.7)], iron, j, (k * 0.28, 0, 0), n=20)
    for z in (0.18, 1.55, 2.62):
        T.block((2.5 if s.v else 4.2, 0.10, 0.12), iron, j, (0, 0, z), bevel=0.02)
    lock = T.joint("lock", (0.42, -0.12, 1.30), j)
    T.block((0.30, 0.12, 0.26), T.mat("#e8b93c", 0.3, metal=0.6), lock, (0, 0, 0), bevel=0.03)
    T.tube([(-0.09, 0, 0.12), (-0.09, 0, 0.24), (0, 0, 0.31), (0.09, 0, 0.24), (0.09, 0, 0.12)], 0.028, iron, lock)
    puff = C.dust((0, -0.35, 0.02), n=14, r=1.0)
    s.d.setdefault("shakes", [(s.at, 1.5)])
    cam = C.camera(s, "wide", z=1.34, up=1.5, d=5.8)

    def update(t):
        a.update(t)
        q = min(1.0, max(0.0, (t - s.at + 0.20) / 0.20))
        u = t - s.at
        j.location.z = 3.6 * (1 - q * q) + (0.07 * abs(math.sin(24 * u)) * math.exp(-9 * u) if u > 0 else 0)
        lock.rotation_euler.y = 0.35 * math.sin(9 * u) * math.exp(-2.4 * u) if u > 0 else 0.0
        puff(t, s.at)
        cam(t)
    return update


def tv(s):
    """On television: he stands in a huge set, the light of the screen behind him."""
    a = s.man()
    a.mark(-1, pose="presenting", emo=s.emo, y=0.18, z=0.42, size=0.74, turn=(-8, 0, 0)).mark(s.at, pose=s.pose(s.emo2), emo=s.emo2, turn=(8, 0, 0)).hop(s.at + 0.05, 0.10)
    w, h = (1.95, 1.75) if s.v else (3.1, 1.9)
    c = T.mat(s.colors[1 % len(s.colors)], 0.4, coat=0.4)
    z0 = 0.32
    for sx, sz, x, z in ((w + 0.36, 0.20, 0, z0 + 0.0), (w + 0.36, 0.20, 0, z0 + h + 0.16), (0.20, h + 0.3, -w / 2 - 0.08, z0 + h / 2 + 0.08), (0.20, h + 0.3, w / 2 + 0.08, z0 + h / 2 + 0.08)):
        T.block((sx, 0.95, sz), c, loc=(x, 0.25, z), bevel=0.06)
    back = T.block((w, 0.05, h), T.mat("#8fd0ff", 0.5, glow=0.7), loc=(0, 0.68, z0 + h / 2 + 0.08), bevel=0)
    del back
    bars = [T.block((w, 0.01, 0.035), T.mat("#ffffff", 0.5, glow=0.8), loc=(0, 0.64, 1), bevel=0) for _ in range(3)]
    for q in (-1, 1):
        T.capsule(0.95, 0.022, 0.022, T.mat("#8b94a3", 0.3, metal=0.6), loc=(0.08 * q, 0.3, z0 + h + 0.24)).rotation_euler = (0, D(180 - 26 * q), 0)
        T.lathe([(0.10, 0), (0.07, 0.24)], T.mat("#2d2a33", 0.5), loc=(q * w * 0.36, 0.2, 0), n=20)
    if s.d.get("name"):
        O.thing(s.d["name"], 0.56, loc=(0.60 if s.v else 0.95, 0.05, z0 + 0.11))
        for m in a.marks:
            m["x"] = -0.36 if s.v else -0.6
    cam = C.camera(s, "wide", z=1.30, up=1.45, d=5.9)

    def update(t):
        a.update(t)
        for k, b in enumerate(bars):
            b.location.z = z0 + 0.12 + (h - 0.05) * ((0.35 * t + k / 3) % 1.0)
        cam(t)
    return update


def launch(s):
    """Three, two, one: the rocket takes the thing (or just the hopes) into the sky."""
    a = s.man()
    a.mark(-1, pose="fists_up", emo=s.emo, x=-0.72, y=0.1, face=20, size=0.80).mark(s.at, pose="arms_up", emo=s.emo2, turn=(12, -22, 0), gaze=(0.4, 1)).hop(s.at + 0.3, 0.14).hop(s.at + 0.7, 0.12)
    j = O.thing("rocket", 1.75, loc=(0.42, 0.25, 0))
    steel = T.mat("#8b94a3", 0.35, metal=0.5)
    T.lathe([(0.55, 0), (0.58, 0.04), (0.50, 0.12), (0.001, 0.12)], steel, loc=(0.42, 0.25, 0), n=40)
    flame = [T.ball((0.17 - 0.045 * k, 0.17 - 0.045 * k, 0.5 - 0.1 * k), T.mat(("#ff6a2a", "#ffb52e", "#fff3b0")[k], 0.5, glow=(4, 6, 9)[k]), n=24) for k in range(3)]
    rnd = random.Random(4)
    smoke = [(T.ball(0.2, T.mat("#ffffff", 0.95), loc=(0, 0, -5), n=16), rnd.uniform(0, 6.28), rnd.uniform(0.5, 1.2), rnd.uniform(0, 0.9)) for _ in range(26)]
    s.d.setdefault("shakes", [(s.at, 1.3), (s.at + 0.3, 1.0)])
    cam = C.camera(s, "wide", x=0.0, z=1.55, up=1.2, d=6.2)

    def update(t):
        a.update(t)
        u = max(0.0, t - s.at)
        z = 0.12 + 1.25 * u * u + 0.30 * u
        jig = 0.012 * math.sin(70 * t) if s.at - 0.4 < t < s.at + 0.8 else 0
        j.location = (0.42 + jig, 0.25, z)
        on = t > s.at - 0.25
        for k, f in enumerate(flame):
            g = (1 + 0.18 * math.sin(40 * t + k)) if on else 0.0001
            f.location, f.scale = (0.42 + jig, 0.25, z - 0.28 + 0.06 * k), ((0.17 - 0.045 * k) * g, (0.17 - 0.045 * k) * g, (0.5 - 0.1 * k) * g)
        for b, ph, v, t0 in smoke:
            w = (t - s.at + 0.25 - t0 * 0.6) / 1.0
            if 0 < w < 1:
                r = 0.35 + 1.25 * v * A.out(w)
                b.location = (0.42 + r * math.cos(ph), 0.25 + 0.6 * r * math.sin(ph), 0.12 + 0.35 * w * v)
                k = 0.10 + 0.26 * math.sin(math.pi * min(1, w * 0.85 + 0.12))
                b.scale = (k, k, k * 0.85)
            else:
                b.location = (0, 0, -5)
        cam(t)
        cam.cam.location.z += 0.25 * min(1.4, z - 0.12)
        cam.aim.location.z += 0.42 * min(1.7, z - 0.12)
    return update


def climb(s):
    """Step by step to the top (or down again)."""
    up = s.d.get("up", True)
    a = s.man()
    n = 5
    w, dh = (0.37, 0.27) if s.v else (0.66, 0.25)
    x0 = -w * (n - 1) / 2
    col = [T.mat(T.shade(s.colors[0], 0.70 + 0.10 * k), 0.5, coat=0.3) for k in range(n)]
    tops = []
    for k in range(n):
        h = dh * (k + 1 if up else n - k)
        T.block((w, 0.85, h), col[k], loc=(x0 + w * k, 0.15, h / 2), bevel=0.02)
        tops.append((x0 + w * k, h))
    if s.d.get("name"):
        O.thing(s.d["name"], 0.55, loc=(tops[-1][0] + 0.02, 0.38, tops[-1][1]))
    t0 = 0.10
    dt = max(0.26, min(0.45, (max(s.at + 0.5, s.sec * 0.72) - t0) / n))
    a.mark(-1, pose="down", emo=s.emo, x=tops[0][0] - w * 0.9, z=0.0, size=0.62, face=48)
    for k, (x, h) in enumerate(tops):
        a.mark(t0 + dt * k, x=x, z=h, dur=dt * 0.72, emo=s.emo2 if k > 2 else s.emo).hop(t0 + dt * k, 0.16 if up else 0.08, dt * 0.72)
    a.mark(t0 + dt * n + 0.05, pose="arms_up" if up else "facepalm", emo=s.emo2, face=0).hop(t0 + dt * n + 0.1, 0.14 if up else 0.0)
    cam = C.camera(s, "wide", z=1.30 if s.v else 1.12, up=1.5, d=6.0 if s.v else 6.5)

    def update(t):
        a.update(t)
        cam(t)
        cam.aim.location.z += 0.0 if s.v else 0.34 * a.p.root.location.z
        cam.aim.location.z += 0.10 * min(1.0, t / s.sec) * (1 if up else -1)
        cam.aim.location.x += (0.34 if s.v else 0.20) * a.p.root.location.x      # (the camera goes along)
    return update


def world(s):
    """Around the world: pins and shops pop up on a turning globe."""
    a = s.man()
    a.mark(-1, pose="presenting", emo=s.emo, x=-0.78 if s.v else -1.4, y=-0.55, size=0.62 if s.v else 0.8, face=18, turn=(10, -8, 0)).mark(s.at, pose="point_up", emo=s.emo2, turn=(16, -16, 0)).hop(s.at + 0.1, 0.12)
    r = 1.02
    g = T.joint("globe", (0.16 if s.v else 0.6, 0.55, 1.62))
    T.ball(r, T.mat("#3f97e8", 0.25, coat=0.8), g, n=72)
    rnd, land = random.Random(11), T.mat("#5fbf62", 0.7)

    def on(lon, lat, k=1.0):
        return (k * math.sin(lon) * math.cos(lat), -k * math.cos(lon) * math.cos(lat), k * math.sin(lat))
    for lon0, lat0, size in ((0.0, 0.5, 5), (0.5, -0.25, 4), (1.9, 0.6, 6), (2.6, 0.1, 5), (3.6, -0.4, 3), (4.5, 0.55, 6), (5.2, -0.2, 5), (5.9, 0.9, 3)):
        for _ in range(size):
            lon, lat = lon0 + rnd.uniform(-0.38, 0.38), max(-1.2, min(1.25, lat0 + rnd.uniform(-0.3, 0.3)))
            T.ball((0.22, 0.06, 0.19), land, g, on(lon, lat, r * 0.985), n=20).rotation_euler = (-lat, 0, lon)
    red, pins = T.mat("#ff4338", 0.3, coat=0.7), []
    for k in range(12):
        lon, lat = -1.0 + 0.52 * k, 0.75 * math.sin(2.1 * k)
        p = T.joint("pin", on(lon, lat, r), g)
        p.rotation_euler = (math.pi / 2 - lat, 0, lon)
        T.lathe([(0.004, 0), (0.022, 0.18)], T.mat("#ffffff", 0.4), p, n=10)
        T.ball(0.075, red, p, (0, 0, 0.23), n=20)
        pins.append((p, s.at + 0.11 * k))
    T.lathe([(0.42, 0), (0.45, 0.04), (0.10, 0.14), (0.07, 0.62)], T.mat("#e8b93c", 0.25, metal=0.6), loc=(g.location.x, 0.55, 0), n=40)
    cam = C.camera(s, "wide", z=1.45, up=1.55, d=6.0)

    def update(t):
        g.rotation_euler = (0, 0, -0.75 * t)
        for p, t0 in pins:
            C.pop(p, t, t0, 0.35)
        a.update(t)
        cam(t)
    return update


def alone(s):
    """Dark stage, one cone of light: nobody else believes in it."""
    import bpy
    a = s.man()
    a.mark(-1, pose="down", emo=s.emo2 if s.emo2 in ("sad", "worried", "thinking") else "sad", turn=(-8, 14, 0)).mark(max(0.5, s.at), pose="heart" if s.emo2 not in ("sad", "worried") else "head_scratch", emo=s.emo2, turn=(8, -6, 0))
    for ob in list(bpy.data.objects):
        if ob.type == "LIGHT" and ob.data.type == "AREA":
            ob.data.energy *= 0.16
    bpy.context.scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.10
    la = bpy.data.lights.new("cone", "SPOT")
    la.energy, la.spot_size, la.spot_blend, la.color, la.shadow_soft_size = 1500, D(26), 0.18, T.lin("#fff3d6")[:3], 0.15
    ob = bpy.data.objects.new("cone", la)
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler = (0, -2.2, 6.4), (D(19), 0, 0)
    if s.d.get("name"):
        O.thing(s.d["name"], 0.6, loc=(0.72, -0.15, 0))
        for m in a.marks:
            m["x"] = -0.22
    motes = [(T.ball(0.012, T.mat("#fff6dc", 0.5, glow=3), n=6), math.sin(k * 12.9) * 0.9, math.sin(k * 7.1) * 0.6, (k * 0.37) % 2.6) for k in range(26)]
    cam = C.camera(s, "wide", z=1.25, up=1.6, d=5.8, move="in")

    def update(t):
        a.update(t)
        for k, (b, x, y, z) in enumerate(motes):
            b.location = (x + 0.06 * math.sin(0.9 * t + k), y - 0.3, 0.3 + (z + 0.12 * t) % 2.6)
        cam(t)
    return update


def cash_in(s):
    """The till rings and coins pile up in front of him."""
    a = s.man()
    a.mark(-1, pose="present_both", emo=s.emo, y=0.35).mark(s.at, pose="arms_up", emo=s.emo2, turn=(0, 6, 0)).hop(s.at + 0.05, 0.14).hop(s.at + 0.5, 0.10)
    gold, rnd = T.mat("#f3bd38", 0.22, metal=0.65, coat=0.5), random.Random(s.d.get("seed", 1))
    coins, stacks = [], [(-0.78, 9), (-0.46, 14), (-0.14, 19), (0.18, 23), (0.50, 17), (0.82, 11)]
    first = T.joint("coin", (0, 0, -5))
    T.lathe([(0.0005, 0), (0.135, 0), (0.14, 0.008), (0.14, 0.034), (0.135, 0.042), (0.0005, 0.042)], gold, first, n=26)
    for n_, (x, n) in enumerate(stacks):
        for q in range(n):
            c = first if not coins else O.copy(first)
            coins.append((c, x + rnd.uniform(-0.012, 0.012), 0.043 * q, 0.02 + (s.at + 0.95) * (q / 23) + 0.02 * n_))
    cam = C.camera(s, "wide", z=1.22, up=1.45, d=5.3 if s.v else 6.4)

    def update(t):
        a.update(t)
        for c, x, z, t1 in coins:
            u = (t - t1 + 0.26) / 0.26
            c.location = (x, -0.45, 6) if u < 0 else (x, -0.45, z + 3.2 * (1 - min(1, u)) ** 1.5)
        cam(t)
    return update


ACTS2 = {f.__name__: f for f in (reveal, domino, scales, door, call, empty, belt, search, bubble, podium, buried, jail, tv, launch, climb, world, alone, cash_in)}
