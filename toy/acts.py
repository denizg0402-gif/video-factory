"""Scenes: every kind of moment has a little play (an act). An act builds what it needs and returns update(t); all times are
seconds from the start of the shot. The plan (toyplan.py, outside Blender) chooses the act, the words and the exact moments."""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
import actor as A  # noqa: E402
import sets as S  # noqa: E402
import things as O  # noqa: E402
import toy as T  # noqa: E402

D = math.radians
INK = "#241f2b"
CAP = 0.80            # height of a capital letter (Anton) for size 1
LIVELY = {"happy": ["wave", "presenting", "thumbs_up", "point_up", "heart"], "excited": ["arms_up", "fists_up", "point_up", "wave", "flex"], "amazed": ["arms_up", "present_both", "wide", "point_up"],
          "shocked": ["hands_on_head", "wide", "cover_eyes"], "worried": ["head_scratch", "shrug", "hands_on_head", "facepalm"], "angry": ["fists_up", "hands_on_hips", "point", "no"],
          "sad": ["down", "head_scratch", "facepalm"], "smug": ["hands_on_hips", "thumbs_up", "thinking"], "thinking": ["thinking", "head_scratch"],
          "neutral": ["presenting", "shrug", "point_up", "hands_on_hips", "present_both"]}


class Shot:
    def __init__(self, d, vertical=True):
        self.d, self.v = d, vertical
        self.rnd = random.Random(d.get("seed", 1))
        self.sec = d["n"] / d["fps"]
        self.at = min(max(0.0, d.get("at", 0.3)), max(0.1, self.sec - 0.5))
        self.emo, self.emo2 = d.get("emo", "neutral"), d.get("emo2") or d.get("emo", "neutral")
        self.colors = d.get("colors", ["#3f8efc", "#f2b134"])
        self.accent = d.get("accent", "#ffd23e")

    def man(self, seed=0, **kw):
        return A.Actor(self.d["main"], "main", self.d.get("seed", 1) + seed, voice=self.d.get("voice"), fps=self.d["fps"], **kw)

    def pose(self, emo, not_=()):
        pool = [p for p in LIVELY[emo] if p not in not_] or LIVELY[emo]
        return self.rnd.choice(pool)


def sign(text, size, color, parent=None, loc=(0, 0, 0), deep=0.05, rot=(math.pi / 2, 0, 0)):
    """Thick letters with a dark, shifted copy behind them: readable on every background. Returns the joint (its children are the
    letters)."""
    j = T.joint("sign", loc, parent)
    T.text3d(text, size, T.mat(color, 0.35, coat=0.4), j, (0, 0, 0), rot, deep=deep * size)
    T.text3d(text, size, T.mat(INK, 0.6), j, (0.032 * size, 0.14 * size, -0.034 * size), rot, deep=deep * size * 1.6)
    return j


def width_of(text, size):
    """Roughly how wide Anton letters are."""
    narrow = sum(1 for c in text if c in "iIl1.,'!|: ")
    return (len(text) - narrow) * size * 0.335 + narrow * size * 0.18


def fit(text, size, wide):
    return min(size, size * wide / max(0.01, width_of(text, size)))


def pop(j, t, t0, dur=0.42, size=1.0):
    s = max(0.0001, A.spring((t - t0) / dur) * size) if t > t0 else 0.0001
    j.scale = (s, s, s)


def drop(j, t, t0, z0, z1, dur=0.30, tilt=0.0):
    """Falls to z1 at t0 + dur, bounces once and is squashed a little."""
    q = (t - t0) / dur
    if q < 1:
        z, sq = z0 + (z1 - z0) * max(0.0, q) ** 2, 1.0
    else:
        u = (t - t0 - dur) / 0.32
        z = z1 + (abs(4 * u * (1 - u)) * 0.10 * min(1.0, abs(z0 - z1) / 3) if u < 1 else 0)
        sq = 1 - 0.16 * math.exp(-7 * u) * math.cos(16 * u) if u < 1 else 1.0
    j.location.z = z
    j.scale = (2 - sq, 2 - sq, sq)
    j.rotation_euler.y = tilt * (1 - min(1.0, max(0.0, q)))


def dust(loc, n=9, r=0.5, color="#fff7e8", seed=1):
    """A ring of small puffs when something heavy lands."""
    rnd = random.Random(seed)
    m = T.mat(color, 0.95)
    ps = []
    for k in range(n):
        a = 2 * math.pi * k / n + rnd.uniform(-0.2, 0.2)
        ps.append((T.ball(0.1, m, loc=loc, n=14), a, rnd.uniform(0.8, 1.25)))

    def update(t, t0):
        for b, a, k in ps:
            u = (t - t0) / 0.55
            if not 0 < u < 1:
                b.scale = (0.0001,) * 3
                continue
            d = r * (0.4 + 0.9 * A.out(u)) * k
            b.location = (loc[0] + math.cos(a) * d, loc[1] + math.sin(a) * d * 0.7, loc[2] + 0.05 + 0.16 * u)
            s = 0.13 * k * math.sin(math.pi * min(1, u * 0.9 + 0.1))
            b.scale = (s, s, s * 0.85)
    return update


def confetti(n=70, seed=2, z=4.6):
    rnd, cols = random.Random(seed), ["#ff5a4a", "#ffd23e", "#59d08a", "#5aa9ff", "#c57bff"]
    bits = [(T.block((0.085, 0.05, 0.012), T.mat(rnd.choice(cols), 0.5), loc=(0, 0, -5), bevel=0), rnd.uniform(-1.7, 1.7), rnd.uniform(-1.2, 1.3), rnd.uniform(0, 3.2),
             rnd.uniform(1.1, 1.9), rnd.uniform(0, 6.28)) for _ in range(n)]

    def update(t, t0=0.0):
        for b, x, y, off, v, ph in bits:
            z_ = z + off - v * (t - t0) if t >= t0 else -5
            b.location = (x + 0.16 * math.sin(3 * t + ph), y, max(0.01, z_) if t >= t0 else -5)
            b.rotation_euler = (5 * t + ph, 3 * t, ph) if z_ > 0.02 else (0, 0, ph)
    return update


def camera(s, frame=None, x=0.0, z=None, move=None, y=0.0, turn=0.0, d=None, up=None):
    """The camera of a shot: how close, from where, and how it moves. Returns update(t)."""
    frame, move = frame or s.d.get("frame", "medium"), move or s.d.get("move", "in")
    if s.d.get("zoom"):         # the move is made later, on the finished pictures (toyfilm.glide)
        move = "still"
    dist, height, tz = {"wide": (6.1, 1.35, 1.35), "medium": (4.3, 1.55, 1.36), "close": (3.15, 1.62, 1.46), "low": (4.7, 0.55, 1.45), "high": (5.0, 3.2, 1.05)}[frame]
    dist, tz, height = d or dist, tz if z is None else z, height if up is None else up
    if not s.v:
        dist, tz = (dist * 0.95, tz - 0.20) if frame == "wide" else (dist * 0.86, tz)
    cam, aim = T.camera((x, y - dist, height), (x, y, tz), 50, s.v)
    cam.data.dof.aperture_fstop = {"close": 1.6, "medium": 1.2}.get(frame, 1.0)
    side = 1 if s.d.get("seed", 1) % 2 else -1

    def update(t):
        q = min(1.0, max(0.0, t / s.sec))
        k, yaw, dz, dx = 1.0, turn, 0.0, 0.0
        if move == "in":
            k = 1 - 0.13 * A.ease(q)
        elif move == "out":
            k = 0.84 + 0.20 * A.out(q)
        elif move == "orbit":
            yaw += side * (-11 + 22 * q)
        elif move == "rise":
            dz = -0.55 + 0.75 * A.ease(q)
        elif move == "side":
            dx = side * (-0.28 + 0.56 * q)
        elif move == "punch":     # quick push at the key moment
            k = 1 - 0.05 * q - 0.17 * A.out((t - s.at) / 0.22) if t > s.at else 1 - 0.05 * q
        shake = 0.0
        for t0, power in s.d.get("shakes") or []:
            if 0 <= t - t0 < 0.4:
                shake += power * math.exp(-7 * (t - t0)) * math.sin(70 * (t - t0))
        a = D(yaw)
        r = dist * k
        cam.location = (x + dx + math.sin(a) * r + 0.012 * math.sin(1.1 * t + 1), y - math.cos(a) * r, height + dz + 0.010 * math.sin(1.4 * t) + 0.05 * shake)
        aim.location = (x + dx, y, tz + dz * 0.3 + 0.04 * shake)
    update.aim, update.cam = aim, cam
    return update


def crowd(s, n, y=1.35, emo="happy", wide=2.9, seed=0, x0=0.0, voice=False):
    """People in the second row."""
    men, looks = [], s.d.get("crowd") or [s.d["main"]]
    for k in range(n):
        a = A.Actor(looks[k % len(looks)], f"c{k}", seed + 11 + k, simple=True)
        x = x0 - wide / 2 + wide * (k + 0.5) / n
        a.mark(-1, pose=s.rnd.choice(LIVELY[emo]), emo=emo, x=x, y=y + 0.45 * (k % 2), size=0.92, turn=(-14 * x, 0, 0))
        men.append(a)
    return men


# ---------------------------------------------------------------- the acts
def talk(s):
    """The speaker alone, or with people behind; two gestures, a look aside."""
    a = s.man()
    p1 = s.pose(s.emo)
    p2 = s.pose(s.emo2, (p1,))
    tw = s.rnd.choice((-1, 1)) * s.rnd.uniform(5, 13)
    a.mark(-1, pose="down" if s.d.get("start") != "in" else p1, emo=s.emo, turn=(tw, 0, 0), face=tw * 0.5)
    a.mark(min(0.18, s.at), pose=p1, emo=s.emo)
    says = [(float(x), q) for x, q in s.d.get("says") or [] if q in A.POSES and x < s.sec - 0.35]
    if says:                    # the hands show what the words say, exactly when they are said
        for k, (x, q) in enumerate(says):
            side = tw * (-0.7) ** (k + 1)
            a.mark(max(0.05 if k == 0 and x < 0.3 else 0.22, x - 0.12), pose=q, emo=s.emo2, turn=(side, 0, 3 if side < 0 else -3), face=side * 0.5, dur=0.28)
    elif s.sec > 1.7:
        a.mark(max(0.9, min(s.at if s.at > 0.8 else s.sec * 0.55, s.sec - 0.6)), pose=p2, emo=s.emo2, turn=(-tw * 0.7, 0, 3 if tw > 0 else -3), face=-tw * 0.4)
    gag, conf = s.d.get("gag"), None
    if gag == "jump" or s.emo2 == "excited":
        a.hop(s.at, 0.20).hop(s.at + 0.42, 0.12)
    if gag == "fall_over":
        a.mark(s.at, roll=84, x=-0.72, z=0.16, emo="shocked", pose="arms_up", face=0, turn=(0, 0, 0), dur=0.40)      # sideways: he stays in the picture
        if s.sec - s.at > 1.3:
            a.mark(s.at + 0.95, roll=0, x=0.0, z=0.0, emo="worried", pose="head_scratch", dur=0.36)
    if gag == "spin":
        a.mark(s.at, face=360, dur=0.6)
    men = crowd(s, s.d["extras"], emo=s.d.get("crowd_emo", "happy")) if s.d.get("extras") else []
    for k, m in enumerate(men):
        m.hop(0.4 + 0.31 * k, 0.07)
    if s.d.get("effect") == "confetti":
        conf = confetti()
    j, side = None, 1 if tw < 0 else -1
    if s.d.get("item") and not s.v:             # the wide picture has room: what this is about stands beside him
        a.marks = [dict(m, x=m["x"] - 0.42 * side) for m in a.marks]
        T.lathe([(0.0005, 0.70), (0.36, 0.70), (0.38, 0.67), (0.36, 0.64), (0.16, 0.60), (0.13, 0.10), (0.32, 0.03), (0.33, 0.0), (0.0005, 0.0)], T.mat(T.shade(s.colors[1], 0.8), 0.4, coat=0.4), loc=(0.92 * side, 0.15, 0), n=48)
        j = O.thing(s.d["item"], 0.62, loc=(0.92 * side, 0.15, 0.70))
    cam = camera(s)

    def update(t):
        a.update(t)
        if j:
            j.rotation_euler.z = D(-14 * side + 14 * math.sin(1.1 * t + s.d.get("seed", 1)))
        for m in men:
            m.update(t)
        if conf:
            conf(t, max(0.0, s.at - 0.2))
        cam(t)
    return update


def loop(s):
    """The first shot of a Short and its last one: the same room, the same people, one clock. The last shot counts down to the
    second in which the first one begins, so a replay shows no seam. scene: how it is staged (toyplan.OPENINGS), another one every day."""
    end = s.d.get("ending")
    a = s.man()
    name = s.d.get("name")
    how = s.d.get("scene", "stand")
    if how in ("giant", "fall", "round", "near", "crowd"):
        return _loop_more(s, a, name, how, end)
    x = -0.45 if name else 0.0      # (both stay inside the picture)
    a.mark(-9, pose="present_both" if name else "arms_up", emo=s.emo, x=x, turn=(10 if name else 0, -2, 0), face=8 if name else 0)
    if not end:
        a.mark(max(0.55, s.at), pose=s.pose(s.emo2), emo=s.emo2, turn=(26 if name else -8, 0, 0), gaze=(0.7 if name else 0, 0))
        a.hop(max(0.55, s.at), 0.14)
    j = O.thing(name, 1.02, loc=(0.60, -0.1, 0)) if name else None
    cam = camera(s, "wide", x=0.03 if name else 0.0, z=1.30, up=1.40, d=5.9 if name else 5.2, move="still")

    def update(t):
        u = t - s.sec if end else t
        a.update(u, t)
        if j:
            j.rotation_euler.z = D(-14 + 12 * math.sin(1.3 * u))
            j.location.z = 0.05 * abs(math.sin(1.9 * u))
        cam(0)
        cam.cam.location.y += 0.16 * u
    return update


def _loop_more(s, a, name, how, end):
    """The other stagings of loop(). Everything follows u: seconds since the first picture, below zero in the last shot."""
    hop = max(0.55, s.at)
    more, j = [], None
    cam = camera(s, "wide", z=1.32, up=1.40, d=5.8, move="still")
    if how == "giant" and name:             # a small man, a huge thing
        a.mark(-9, pose="down", emo=s.emo, x=-0.42, y=-1.15, size=0.56, turn=(18, -14, 0), face=16, gaze=(0.6, 0.8))
        a.mark(hop, pose="arms_up", emo=s.emo2, turn=(4, 0, 0), face=6, gaze=(0, 0))
        j = O.thing(name, 1.75 if s.v else 1.9, loc=(0.24, 0.55, 0))
        cam = camera(s, "wide", z=1.16, up=0.95, d=5.9, move="still")
    elif how == "fall" and name:            # it falls into the picture beside him
        a.mark(-9, pose="thinking", emo="thinking", x=-0.50, turn=(8, -14, 0), gaze=(0.4, 0.9), face=6)
        a.mark(0.42, pose="stop", emo="shocked", turn=(22, 4, 0), gaze=(0.8, -0.2), dur=0.12).mark(1.05, pose=s.pose(s.emo2), emo=s.emo2, turn=(12, 0, 0), gaze=(0.3, 0))
        a.hop(0.42, 0.16)
        j = O.thing(name, 1.02, loc=(0.60, -0.1, 0))
    elif how == "near":                     # the face first, then the camera goes back
        a.mark(-9, pose="present_both" if name else "down", emo=s.emo, x=0.0, turn=(0, -2, 0))
        a.mark(hop, pose="arms_up" if not name else "present_both", emo=s.emo2, turn=(-6, 0, 0))
        j = O.thing(name, 0.58, loc=(0.0, -0.70, 0.42)) if name else None
        cam = camera(s, "wide", z=1.42, up=1.55, d=3.9, move="still")
    elif how == "crowd":                    # everybody wants to see it
        a.mark(-9, pose="presenting", emo=s.emo, x=-0.40 if name else 0.0, y=-0.35, turn=(12, -2, 0), face=8)
        a.mark(hop, pose=s.pose(s.emo2), emo=s.emo2, turn=(16 if name else -8, 0, 0))
        more = crowd(s, 5, y=1.0, emo="amazed", wide=2.7, seed=31)
        j = O.thing(name, 0.85, loc=(0.52, -0.55, 0)) if name else None
    else:                                   # round: the camera goes round both
        a.mark(-9, pose="hands_on_hips", emo=s.emo, x=-0.40 if name else 0.0, turn=(10, -2, 0), face=6)
        a.mark(hop, pose=s.pose(s.emo2), emo=s.emo2, turn=(20 if name else -8, 0, 0), gaze=(0.6 if name else 0, 0))
        j = O.thing(name, 1.02, loc=(0.52, 0.05, 0)) if name else None
    r = -cam.cam.location.y

    def update(t):
        u = t - s.sec if end else t
        a.update(u, t)
        for m in more:
            m.update(u, t)
        if j:
            j.rotation_euler.z = D(-14 + 12 * math.sin(1.3 * u))
            if how == "fall":
                q = u - 0.12
                drop = 4.3 - 26.0 * max(0.0, q) ** 2
                j.location.z = max(0.0, drop) if q < 0.407 else 0.20 * abs(math.sin(8.0 * (q - 0.407))) * math.exp(-4.0 * (q - 0.407))
            elif how not in ("giant", "near"):
                j.location.z = 0.05 * abs(math.sin(1.9 * u))
        cam(0)
        if how == "near":
            cam.cam.location.y -= 0.42 * (u + 0.2)
        elif how == "round":
            yaw = D(-9 + 7.5 * u)
            cam.cam.location.x, cam.cam.location.y = math.sin(yaw) * r, -math.cos(yaw) * r
        elif how == "giant":
            cam.cam.location.z += 0.10 * u
        else:
            cam.cam.location.y += 0.16 * u
    return update


def thing(s):
    """The thing that is named lands beside the speaker, or he lifts it over his head."""
    name, size = s.d["name"], min(1.12, s.d.get("size", 1.0))
    way = s.d.get("way", "drop")
    a = s.man()
    if way == "hold":
        a.mark(-1, pose="hold_up", emo=s.emo, y=0).mark(s.at, pose="hold_up", emo=s.emo2)
        a.hop(s.at, 0.14).hop(s.at + 0.45, 0.09)
        j = O.thing(name, 0.95 if s.v else 0.74)
        cam = camera(s, "medium", z=1.72 if s.v else 1.62, up=1.5, d=5.3 if s.v else 6.8)

        def update(t):
            a.update(t)
            z = a.p.root.location.z
            j.location = (0.0, -0.02, 2.03 + z)
            j.rotation_euler = (0, 0, D(9 * math.sin(2.4 * t)))
            pop(j, t, -0.2 if s.at < 0.3 else s.at - 0.3, 0.4)
            cam(t)
        return update
    x = 0.62
    a.mark(-1, pose="down", emo=s.emo, x=-0.52, turn=(6, 0, 0), face=6)
    a.mark(s.at + 0.05, pose=s.pose(s.emo2), emo=s.emo2, turn=(34, 4, 0), gaze=(0.8, -0.2), face=22)
    if s.sec - s.at > 1.3:
        a.mark(s.at + 1.05, pose="presenting", emo=s.emo2, turn=(4, 0, 0), gaze=(0, 0), face=8)
    a.hop(s.at + 0.06, 0.13)
    j = O.thing(name, size, loc=(x, -0.1, 6))
    j.rotation_euler.z = D(-14)
    puff = dust((x, -0.1, 0), r=0.55)
    cam = camera(s, "wide", x=0.04, z=1.30, d=6.1)

    def update(t):
        a.update(t)
        drop(j, t, s.at - 0.27, 4.6, 0.0, 0.27, 0.35)
        puff(t, s.at)
        cam(t)
    return update


def hero(s):
    """Only the thing, big, on a turning stand; many of them when the word is a plural."""
    name = s.d["name"]
    stand = T.mat(T.shade(s.colors[0], 0.72), 0.5, coat=0.3)
    many, js = s.d.get("many"), []
    if many:
        first = O.thing(name, 0.92)
        spots = [(-0.62, -0.5), (0.62, -0.5), (0.0, 0.1), (-1.05, 0.9), (1.05, 0.9), (0.0, 1.5)]
        highs = (0.10, 0.10, 0.75, 1.35, 1.35, 2.0)
        if not s.v:
            spots, highs = [(-0.95, -0.5), (0.95, -0.5), (0.0, -0.1), (-1.75, 0.7), (1.75, 0.7), (0.0, 1.2)], (0.10, 0.10, 0.30, 0.72, 0.72, 1.22)
        js = [first] + [O.copy(first) for _ in spots[1:]]
        rows = [T.lathe([(0.50, 0), (0.52, 0.02), (0.52, h), (0.50, h + 0.02)], stand, loc=(x, y, 0)) for (x, y), h in zip(spots, highs)]
        tops = [h + 0.02 for h in highs]
        del rows
        cam = camera(s, "wide", z=1.42, up=1.7, d=6.4)

        def update(t):
            for k, (j, (x, y)) in enumerate(zip(js, spots)):
                j.location = (x, y, 0)
                drop(j, t, s.at - 0.25 + 0.11 * k, 5.5, tops[k], 0.26, 0.4 * (-1) ** k)
                j.rotation_euler.z = D(16 * math.sin(1.5 * t + k))
            cam(t)
        return update
    big = 1.75
    j = O.thing(name, big)
    T.lathe([(1.0, 0), (1.04, 0.03), (1.04, 0.20), (1.0, 0.23)], stand, n=72)
    T.lathe([(1.045, 0.08), (1.06, 0.10), (1.045, 0.12)], T.mat(s.accent, 0.3, glow=1.2), n=72)
    sparks = [T.ball(0.035, T.mat("#fff3b8", 0.3, glow=5), n=10) for _ in range(12)]
    puff = dust((0, -0.1, 0.23), r=0.8)
    cam = camera(s, "wide", z=1.25, up=1.65, d=5.6)

    def update(t):
        drop(j, t, s.at - 0.26, 5.0, 0.24, 0.26, 0.3)
        j.rotation_euler.z = D(-32 * math.cos(0.9 * (t - s.at)) if t > s.at else -32)
        puff(t, s.at)
        for k, b in enumerate(sparks):
            u = (t - s.at - 0.05 * (k % 4)) / 0.8
            if 0 < u < 1:
                g = 2 * math.pi * k / 12
                b.location = (math.cos(g) * (0.7 + 0.9 * A.out(u)), -0.3, 1.1 + math.sin(g) * (0.6 + 0.8 * A.out(u)))
                b.scale = (0.035 * (1 - u),) * 3
            else:
                b.scale = (0.0001,) * 3
        cam(t)
    return update


def _count(value, share, d):
    v = value * share if share < 1 else value
    n = d.get("decimals", 0)
    if not n and share < 1 and value < 10 and d.get("suffix"):
        n = 1
    txt = f"{v:,.{n}f}" if d.get("comma") or value >= 10000 else f"{v:.{n}f}"
    return f"{d.get('prefix', '')}{txt}"


def _figure(s, z, wide=2.15, size=1.35, y=0.0):
    """The number as thick letters on up to three lines, counting up to what is said. Returns update(t) and the lowest z."""
    d = s.d
    top = _count(d["value"], 1, d) + ("%" if d.get("suffix") == "%" else "")
    word = str(d.get("suffix") or "").strip()
    behind = ""
    if not s.v and word and word != "%":        # wide picture: the number and its word stand on one line
        behind, top, word = " " + word, top + " " + word, ""
    lines = [(top, fit(top, size, wide), s.accent)]
    if word and word != "%":
        lines.append((word, fit(word, size * 0.66, wide * 0.92), "#ffffff"))
    label = str(d.get("label") or "")
    if label:
        ws, rows = label.split(), [label]
        if len(label) > 15 and len(ws) > 1 and s.v:
            cut = min(range(1, len(ws)), key=lambda k: abs(len(" ".join(ws[:k])) - len(" ".join(ws[k:]))))
            rows = [" ".join(ws[:cut]), " ".join(ws[cut:])]
        lines += [(r, fit(r, size * 0.40, wide * 0.95), "#ffffff") for r in rows]
    js, at_z = [], z
    for k, (txt, sz, col) in enumerate(lines):
        at_z -= sz * CAP / 2
        js.append((sign(txt, sz, col, loc=(0, y, at_z)), k))
        at_z -= sz * CAP / 2 + 0.09
    tail = "%" if d.get("suffix") == "%" else behind

    def update(t):
        for j, k in js:
            pop(j, t, s.at - 0.22 + (0.0 if k == 0 else 0.22 + 0.12 * k), 0.4)
        share = A.out((t - s.at + 0.2) / 0.65)
        txt = _count(d["value"], share, d) + tail
        for ch in js[0][0].children:
            if ch.data.body != txt:
                ch.data.body = txt
        j = js[0][0]
        k = 1 + 0.08 * math.sin(min(1.0, max(0.0, (t - s.at - 0.45) / 0.22)) * math.pi)
        j.scale = tuple(v * k for v in j.scale)
    return update, at_z


def number(s):
    """The number stands behind; below it the things it counts pop out of the floor (people, shops, phones...)."""
    fig, low = _figure(s, 3.55, y=0.55) if s.v else _figure(s, 2.20, wide=3.6, size=0.92, y=0.75)
    name, js, men = s.d.get("name"), [], []
    spots = [(-0.72, -0.55), (0.0, -0.65), (0.72, -0.55), (-0.98, 0.0), (-0.33, 0.05), (0.33, 0.05), (0.98, 0.0)]
    if not s.v:
        spots = [(x * 1.75, y - 0.1) for x, y in spots]
    if s.d.get("people"):
        looks = s.d.get("crowd") or [s.d["main"]]
        for k, (x, y) in enumerate(spots):
            m = A.Actor(looks[k % len(looks)], f"n{k}", 30 + k, simple=True)
            m.mark(-1, pose=s.rnd.choice(LIVELY[s.emo2]), emo=s.emo2, x=x * 1.02, y=y, size=0.60 if s.v else 0.56)
            m.hop(s.at + 0.5 + 0.13 * k, 0.09)
            men.append((m, k))
    elif name:
        first = O.thing(name, 0.62)
        js = [(first if k == 0 else O.copy(first), xy) for k, xy in enumerate(spots)]
    else:
        a = s.man()
        a.mark(-1, pose="down", emo=s.emo, y=-0.45, size=0.86 if s.v else 0.50).mark(s.at, pose=s.pose(s.emo2), emo=s.emo2, turn=(0, -8, 0), gaze=(0, 0.7))
        a.hop(s.at + 0.1, 0.14)
        men.append((a, None))
    gone = s.d.get("low")
    cam = camera(s, "wide", z=1.62 if s.v else 1.36, up=1.5, d=6.0, y=0.0)

    def update(t):
        fig(t)
        for m, k in men:
            m.update(t)
            if k is not None:
                sc = A.spring((t - s.at + 0.1 - 0.06 * k) / 0.4) if t > s.at - 0.1 + 0.06 * k else 0.0001
                if gone and k > 1:
                    sc *= 1 - A.ease((t - s.at - 0.75 - 0.05 * k) / 0.25)
                m.p.root.scale = tuple(v * max(0.0001, sc) for v in m.p.root.scale)
        for k, (j, (x, y)) in enumerate(js):
            j.location = (x, y, 0)
            pop(j, t, s.at - 0.1 + 0.07 * k, 0.4)
            if gone and k > 1:
                sc = max(0.0001, 1 - A.ease((t - s.at - 0.75 - 0.05 * k) / 0.25))
                j.scale = tuple(v * sc for v in j.scale)
            j.rotation_euler.z = D(8 * math.sin(2 * t + k))
        cam(t)
    return update


def money(s):
    """Bundles of notes rain into a tower beside the speaker; when money is lost, the tower flies away."""
    a, low = s.man(), s.d.get("low")
    real = s.d["value"] * {"THOUSAND": 1e3, "MILLION": 1e6, "BILLION": 1e9, "TRILLION": 1e12}.get(str(s.d.get("suffix", "")).strip(), 1)
    n = max(2, min(24, int((math.log10(max(100.0, real)) - 2) * 3.2)))    # 800 dollars are two bundles, a billion is a tower
    first = T.money()
    js = [first] + [O.copy(first) for _ in range(n - 1)]
    a.mark(-1, pose="down", emo=s.emo, x=-0.55, y=-0.1, turn=(8, 0, 0), size=0.95)
    a.mark(s.at, pose="hands_on_head" if low else s.pose(s.emo2), emo=s.emo2, turn=(26, -12, 0), gaze=(0.7, 0.8), face=14)
    a.hop(s.at + 0.35, 0.15).hop(s.at + 0.85, 0.10)
    px = 0.0 if s.v else 0.62                    # the wide picture has room beside them
    a.marks = [dict(m, x=m["x"] - 0.9 * px) for m in a.marks]
    fig, _z = _figure(s, 3.62, wide=2.2, size=1.0, y=0.75) if s.v else _figure(s, 2.24, wide=2.2, size=0.80, y=0.9)
    cam = camera(s, "wide", x=0.05, z=1.70 if s.v else 1.36, up=1.30, d=6.4)

    def update(t):
        a.update(t)
        fig(t)
        for k, j in enumerate(js):
            x, y, z = 0.66 + px + 0.035 * math.sin(k * 2.1), -0.05 + 0.03 * math.cos(k * 1.7), 0.055 + k * 0.108
            j.rotation_euler = (0, 0, 0.12 * math.sin(k * 1.3))
            if not low:
                t0 = s.at - 0.25 + 0.05 * k
                q = (t - t0) / 0.24
                j.location = (x, y, z + (5.0 * (1 - max(0, q) ** 2) if q < 1 else 0))
            else:
                t0 = s.at + 0.15 + 0.045 * (n - k)
                q = max(0.0, (t - t0) / 0.55)
                j.location = (x + 0.9 * q * math.sin(k * 1.9), y, z + 4.2 * q * q)
                j.rotation_euler = (2.2 * q * math.sin(k), 2.6 * q, 0.12 * math.sin(k * 1.3) + 3 * q)
        cam(t)
    return update


def share(s):
    """A thick ring that fills up to the per cent that are said."""
    v = max(0.5, min(100.0, s.d["value"]))
    j = T.joint("ring", (0, 0.55, 2.05) if s.v else (0.95, 0.35, 1.17))
    dark, acc = T.mat(T.shade(s.colors[0], 0.45), 0.5), T.mat(s.accent, 0.35, coat=0.4)

    def sector(a0, a1, r0, r1, y0, y1, m):
        n = max(2, int(abs(a1 - a0) / 5))
        ring = [(D(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]
        vs = []
        for a in ring:
            for r, y in ((r0, y0), (r1, y0), (r1, y1), (r0, y1)):
                vs.append((math.sin(a) * r, y, math.cos(a) * r))
        fs = []
        for k in range(n):
            for q in range(4):
                fs.append((4 * k + q, 4 * k + (q + 1) % 4, 4 * k + 4 + (q + 1) % 4, 4 * k + 4 + q))
        fs += [(0, 1, 2, 3), (4 * n + 3, 4 * n + 2, 4 * n + 1, 4 * n)]
        return T._add("sector", vs, fs, m, j, smooth=False)
    sector(0, 360, 0.56, 0.98, -0.10, 0.10, dark)
    state, arc = {"at": -1}, sector(0, 1.0, 0.54, 1.00, -0.17, 0.12, acc)
    txt = _count(s.d["value"], 1, s.d) + "%"
    num = sign(txt, fit(txt, 0.70, 0.96), "#ffffff", j, (0, -0.16, 0))
    lab = [sign(r, fit(r, 0.42, 1.34 if s.v else 2.1), "#ffffff", loc=(0.30, 0.3, 0.80 - 0.40 * k) if s.v else (-0.95, 0.5, 1.98 - 0.36 * k)) for k, r in enumerate(_rows(s.d.get("label", "")))]
    a = s.man()
    a.mark(-1, pose="down", emo=s.emo, x=-0.74 if s.v else -0.95, y=-0.35 if s.v else -0.2, size=0.52 if s.v else 0.72).mark(s.at, pose="point_up", emo=s.emo2, turn=(18, -14, 0), gaze=(0.6, 0.9))
    a.hop(s.at + 0.2, 0.1)
    cam = camera(s, "wide", z=1.62 if s.v else 1.36, up=1.55, d=5.9 if s.v else 6.4)

    def update(t):
        a.update(t)
        pop(j, t, s.at - 0.3, 0.45)
        j.rotation_euler.z = D(-16 + 16 * A.ease((t - s.at + 0.3) / 1.4))
        q = A.out((t - s.at) / 0.75)
        deg = round(max(1.0, 3.6 * v * q), 1)
        if deg != state["at"]:
            new = sector(0, deg, 0.54, 1.00, -0.17, 0.12, acc)
            old, arc.data = arc.data, new.data          # (always the same object: toy/flow.py keeps a list of them)
            bpy.data.objects.remove(new, do_unlink=True)
            bpy.data.meshes.remove(old)
            state["at"] = deg
        body = _count(s.d["value"], q, s.d) + "%"
        for ch in num.children:
            if ch.data.body != body:
                ch.data.body = body
        for k, l in enumerate(lab):
            pop(l, t, s.at + 0.35 + 0.12 * k)
        cam(t)
    return update


def _rows(label, n=16):
    ws = str(label or "").split()
    if not ws:
        return []
    if len(label) <= n or len(ws) < 2:
        return [label]
    cut = min(range(1, len(ws)), key=lambda k: abs(len(" ".join(ws[:k])) - len(" ".join(ws[k:]))))
    return [" ".join(ws[:cut]), " ".join(ws[cut:])]


def year(s):
    """A walk through time: blocks with years in a row, the camera runs past them to the one that is said."""
    to = int(s.d["value"])
    frm = s.d.get("from")
    frm = to - 6 if frm is None or frm == to or abs(frm - to) > 150 else int(frm)
    steps = min(6, max(1, abs(to - frm)))         # (1: the year before stands beside it, never the same year twice)
    ys = [round(frm + (to - frm) * k / steps) for k in range(steps + 1)]
    gap, way = 1.25, 1 if to >= frm else -1
    cols = [T.shade(s.colors[0], 0.9), T.shade(s.colors[0], 1.25)]
    for k, y in enumerate(ys):
        x = way * gap * (k - steps)
        last = k == steps
        h = (1.30 if last else 0.66) if s.v else (0.98 if last else 0.60)
        T.block((1.30 if last else 0.98, 0.62, h), T.mat(s.d.get("hot", "#e4412f") if last else cols[k % 2], 0.45, coat=0.3), loc=(x * (1.0 if not last else 1), 0.35, h / 2), bevel=0.07)
        T.text3d(str(y), 0.74 if last else 0.50, T.mat("#ffffff", 0.4), loc=(x, 0.02, h * (0.42 if last and s.d.get("label") else 0.5)), deep=0.03)
    a = s.man()
    a.mark(-1, pose="arms_up", emo=s.emo, y=0.35, z=1.30 if s.v else 0.98, size=0.80 if s.v else 0.50).mark(max(0.75, s.at + 0.4), pose=s.pose(s.emo2), emo=s.emo2)
    a.hop(0.95, 0.12)
    if s.d.get("label"):
        T.text3d(s.d["label"], fit(s.d["label"], 0.34, 1.1), T.mat(s.accent, 0.4), loc=(0, 0.02, 1.02 if s.v else 0.80), deep=0.03)
    cam = camera(s, "wide", z=1.10 if s.v else 1.12, up=1.45, d=6.1, move="still")       # low enough: the captions stay under the year

    def update(t):
        a.update(t)
        cam(t)
        q = A.ease((t + 0.05) / 0.95)
        dx = -way * gap * min(steps, 5) * (1 - q)
        cam.cam.location.x += dx
        cam.aim.location.x += dx
        cam.cam.location.y += 0.5 * A.ease((t - 0.9) / max(0.5, s.sec - 0.9))
    return update


def words(s):
    """A very short sentence: every word is a block of letters that lands when it is spoken."""
    ws = [(str(w).upper(), max(0.0, float(t))) for w, t in s.d["words"]]
    best = None
    for cut in range(2 ** (len(ws) - 1)):
        rows, cur = [], [0]
        for k in range(1, len(ws)):
            if cut >> (k - 1) & 1:
                rows.append(cur)
                cur = []
            cur.append(k)
        rows.append(cur)
        if len(rows) > (4 if s.v else 2):
            continue
        size = min([(2.05 if s.v else 3.1) / max(0.01, width_of(" ".join(ws[k][0] for k in r), 1.0)) for r in rows] + [(2.9 if s.v else 1.9) / len(rows) / (CAP * 1.22), 1.7])
        if best is None or size > best[0] * 1.03:
            best = (size, rows)
    size, rows = best
    star = max(range(len(ws)), key=lambda k: (len(ws[k][0].strip(".,!?")) - (4 if ws[k][0].strip(".,!?").endswith("LY") else 0), k))
    z = (1.78 if s.v else 1.22) + (len(rows) - 1) * size * CAP * 0.61
    js = []
    for r in rows:
        x = -width_of(" ".join(ws[k][0] for k in r), size) / 2
        for k in r:
            wd = width_of(ws[k][0], size)
            js.append((sign(ws[k][0], size, s.accent if k == star else "#ffffff", loc=(x + wd / 2, 0, z)), ws[k][1], z, k))
            x += wd + size * 0.20
        z -= size * CAP * 1.22
    cam = camera(s, "wide", z=1.62 if s.v else 1.36, up=1.5, d=5.9, move="orbit" if s.d.get("move") == "orbit" else "in")

    def update(t):
        for j, t0, zz, k in js:
            q = (t - t0 + 0.05) / 0.17
            if q <= 0:
                j.scale = (0.0001,) * 3
                continue
            j.scale = (1, 1, 1)
            j.location.y = -2.4 * (1 - A.out(q))
            j.location.z = zz + 0.02 * math.sin(2.2 * t + k)
            j.rotation_euler = (0, D((-1) ** k * 14) * (1 - A.spring((t - t0) / 0.5)), 0)
        cam(t)
    return update


def two(s):
    """The speaker and the other side: they talk, argue or shake hands."""
    a, how = s.man(), s.d.get("how", "talk")
    b = A.Actor(s.d.get("rival") or s.d["main"], "rival", s.d.get("seed", 1) + 5, fps=s.d["fps"])
    x = 0.58 if how != "deal" else 0.50
    if how == "deal":
        a.mark(-1, pose="down", emo=s.emo, x=-1.3, face=50).mark(0.05, pose="shake", emo="happy", x=-x, face=62, turn=(8, 0, 0), dur=0.5)
        b.mark(-1, pose="down", emo="smug", x=1.3, face=-50).mark(0.05, pose="shake", emo="happy", x=x, face=-62, turn=(-8, 0, 0), dur=0.5)
    elif how == "fight":
        return _fight(s, a, b)
    else:
        mad = s.emo2 in ("angry", "shocked", "worried", "sad")
        a.mark(-1, pose=s.pose(s.emo), emo=s.emo, x=-x, face=26, turn=(16, 0, 0), gaze=(0.6, 0))
        a.mark(s.at, pose=s.pose(s.emo2), emo=s.emo2, face=20, turn=(14, 0, 0))
        b.mark(-1, pose="hands_on_hips", emo="smug" if mad else "thinking", x=x, face=-26, turn=(-18, 0, 0), gaze=(-0.6, 0))
        b.mark(s.at + 0.35, pose="shrug" if mad else "thumbs_up", emo="smug" if mad else "happy")
    j = O.thing(s.d["name"], 0.8, loc=(0, 0.35, 0)) if s.d.get("name") and how != "deal" else None
    cam = camera(s, "wide", z=1.34, up=1.45, d=6.0)

    def update(t):
        a.update(t)
        b.update(t)
        if j:
            pop(j, t, s.at - 0.2)
        cam(t)
    return update


def desk(s):
    """Work: the speaker behind a desk with the thing the sentence is about."""
    wood = T.mat("#b9793f", 0.45, coat=0.3)
    T.block((2.0, 0.78, 0.09), wood, loc=(0, -0.62, 0.80), bevel=0.03)
    for x in (-0.86, 0.86):
        T.block((0.14, 0.66, 0.76), T.mat("#8a5a30", 0.5), loc=(x, -0.62, 0.38), bevel=0.02)
    T.block((1.6, 0.05, 0.5), T.mat("#a56a36", 0.5), loc=(0, -0.95, 0.50), bevel=0.02)
    name = s.d.get("name") or "laptop"
    j = O.thing(name, 0.52, loc=(0.52, -0.62, 0.845))
    j.rotation_euler.z = D(-16)
    O.thing(s.rnd.choice(["coffee", "book", "phone"]), 0.27, loc=(-0.68, -0.70, 0.845))
    a = s.man()
    a.mark(-1, pose="type", emo=s.emo, y=0.05, turn=(10, 12, 0), gaze=(0.3, -0.7)).mark(s.at, pose=s.pose(s.emo2), emo=s.emo2, turn=(0, 0, 0), gaze=(0, 0))
    if s.emo2 in ("excited", "amazed", "shocked"):
        a.hop(s.at + 0.05, 0.15)
    cam = camera(s, "medium", z=1.32, up=1.85, d=4.6)

    def update(t):
        a.update(t)
        pop(j, t, s.at - 0.3 if s.d.get("name") and s.at > 0.5 else -1)
        cam(t)
    return update


def walk(s):
    """The speaker walks through the place; the camera goes with him, then he turns to us."""
    a = s.man()
    stop = max(0.8, min(s.sec * 0.72, s.sec - 0.45))
    way = 1 if s.d.get("seed", 1) % 2 else -1
    run = 0.95 * stop
    a.mark(-1, pose="down", emo=s.emo, x=-way * run)
    a.walk(-0.1, stop, -way * run, 0.0)
    a.mark(stop, pose=s.pose(s.emo2), emo=s.emo2, x=0.0, turn=(0, 0, 0), dur=0.3)
    j = O.thing(s.d["name"], 0.95, loc=(way * 0.85, 0.35, 0)) if s.d.get("name") else None
    cam = camera(s, "wide", z=1.28, d=5.2, move="still")

    def update(t):
        a.update(t)
        cam(t)
        x = a.p.root.location.x * 0.8
        cam.cam.location.x += x + way * 0.25 * (1 - A.ease(t / stop))
        cam.aim.location.x += x + way * 0.12
        cam.cam.location.y += 0.5 * A.ease((t - stop) / 0.8)
    return update


def group(s):
    """Many people: customers, workers, fans. The speaker in front. laugh: they laugh at him."""
    men, laugh = crowd(s, 8, y=0.75, emo=s.d.get("crowd_emo", s.emo2), wide=3.4), s.d.get("laugh")
    if laugh:
        for k, m in enumerate(men):
            m.voice = [0.55 + 0.45 * math.sin(1.6 * q + k) for q in range(200)]
            m.marks[-1].update(pose=("belly", "point", "belly", "clap")[k % 4], emo="excited", lean=(6 * (-1) ** k, 5 * (-1) ** (k // 2)))
            for q in range(12):
                m.hop(0.05 * (k % 4) + q * 0.27, 0.055, 0.22)
    for k, m in enumerate(men):
        for q in range(4):
            m.hop(0.15 + 0.09 * (k % 5) + q * (0.62 + 0.05 * (k % 3)), 0.12 if s.emo2 in ("happy", "excited", "amazed", "angry") else 0.04)
    a = s.man()
    a.mark(-1, pose="down", emo=s.emo, y=-0.75, size=0.94)
    says = [] if laugh else [(float(x), q) for x, q in s.d.get("says") or [] if q in A.POSES and x < s.sec - 0.35][:2]
    if says:
        for x, q in says:
            a.mark(max(0.1, x - 0.12), pose=q, emo=s.emo2, turn=(8, 0, 0))
    else:
        a.mark(s.at, pose="facepalm" if laugh else s.pose(s.emo2), emo="sad" if laugh else s.emo2, turn=(8, 6 if laugh else 0, 0))
    j = O.thing(s.d["name"], 0.9) if s.d.get("name") else None
    cam = camera(s, "wide", z=1.35, up=1.9, d=6.0)

    def update(t):
        a.update(t)
        for m in men:
            m.update(t)
        if j:
            j.location = (0, 1.7, 2.35 + 0.05 * math.sin(2 * t))
            pop(j, t, s.at - 0.2, 0.5, 1.0)
            j.rotation_euler.z = D(18 * math.sin(1.4 * t))
        cam(t)
    return update


def news(s):
    """A front page as big as a door flies in and is read out."""
    j = T.joint("paper", (0, 0.35, 1.92) if s.v else (-0.62, 0.35, 1.22))
    T.block((1.92, 0.07, 2.30), T.mat("#f8f2e2", 0.8), j, bevel=0.02)
    T.text3d("THE BUSINESS LEDGER", 0.205, T.mat(INK, 0.6), j, (0, -0.045, 1.00), deep=0.012)
    T.block((1.72, 0.02, 0.022), T.mat(INK, 0.6), j, (0, -0.04, 0.87), bevel=0)
    head, rows, cur = str(s.d["headline"]).upper().split(), [], ""
    for w in head:
        if len(cur) + len(w) + 1 > 15 and cur:
            rows.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    rows = (rows + [cur])[:4]
    size = min(0.52, 1.30 / len(rows) / (CAP * 1.25), min(fit(r, 0.52, 1.72) for r in rows))
    z = 0.76 - size * CAP / 2
    for r in rows:
        T.text3d(r, size, T.mat(INK, 0.6), j, (0, -0.045, z), deep=0.015)
        z -= size * CAP * 1.25
    y0 = z + size * 0.40
    T.block((0.80, 0.02, max(0.12, y0 + 1.02)), T.mat(s.colors[0], 0.6), j, (-0.45, -0.04, (y0 - 1.02) / 2), bevel=0.01)
    for k in range(7):
        zz = y0 - 0.06 - k * 0.12
        if zz > -1.05:
            T.block((0.74, 0.015, 0.032), T.mat("#a59f92", 0.7), j, (0.46, -0.04, zz), bevel=0)
    a = s.man()
    a.mark(-1, pose="down", emo=s.emo, x=0.55 if s.v else 1.15, y=-0.9 if s.v else -0.1, size=0.62 if s.v else 0.95).mark(0.55, pose=s.pose(s.emo2), emo=s.emo2, turn=(-16, -14, 0), gaze=(-0.5, 0.9)).hop(0.6, 0.12)
    cam = camera(s, "wide", z=1.62 if s.v else 1.40, up=1.5, d=5.7 if s.v else 6.2)

    def update(t):
        q = A.out(t / 0.5)
        j.rotation_euler = (0, D(-400) * (1 - q), D(-5 + 9 * min(1.0, t / s.sec)))
        j.scale = (max(0.02, q),) * 3
        a.update(t)
        cam(t)
    return update


def bars(s):
    """A comparison as toy towers: they grow while the numbers are said."""
    pts = [(str(k), float(v)) for k, v in s.d["points"]][:4]
    top = max(v for _, v in pts) or 1.0
    n, cols, js = len(pts), [s.d.get("hot", "#e4412f"), "#3f8efc", "#4bb36b", "#f2b134"], []
    w, left, tall = (1.9 / n, -0.95, 1.75) if s.v else (2.8 / n, -0.80, 1.02)
    z0 = 0.0 if s.v else 0.34                   # (wide: the captions stand in the lowest part of the picture)
    if z0:
        T.block((3.1, 0.75, z0), T.mat(T.shade(s.colors[0], 0.72), 0.5, coat=0.3), loc=(0.60, 0.4, z0 / 2), bevel=0.04)
    for k, (name, v) in enumerate(pts):
        x = left + w * (k + 0.5)
        h = max(0.07, tall * v / top)
        j = T.joint("bar", (x, 0.4, z0))
        T.block((min(0.95, w * 0.74), 0.55, 1.0), T.mat(cols[k % 4], 0.4, coat=0.4), j, (0, 0, 0.5), bevel=0.035)
        val = f"{s.d.get('prefix', '')}{v:,.{0 if v == int(v) else 1}f}{s.d.get('suffix', '')}"
        num = sign(val, fit(val, 0.50, w * 0.95), "#ffffff", loc=(x, 0.12, z0 + h + 0.28))
        lab = sign(name.upper()[:14], fit(name.upper()[:14], 0.34, w * 0.94), "#ffffff", loc=(x, -0.02, 0.16 if s.v else 0.52))
        js.append((j, num, lab, h, s.at + 0.28 * k))
    title = s.d.get("title")
    if title:
        sign(str(title).upper()[:22], fit(str(title).upper()[:22], 0.55, 2.15), s.accent, loc=(0, 0.6, 3.05) if s.v else (0.60, 0.9, 2.14))
    a = s.man()
    a.mark(-1, pose="down", emo=s.emo, x=0.0 if s.v else -1.32, y=-1.05 if s.v else -0.1, size=0.50 if s.v else 0.92).mark(s.at, pose="present_both", emo=s.emo2, turn=(0, -10, 0), gaze=(0, 0.8))
    cam = camera(s, "wide", z=1.50 if s.v else 1.38, up=1.6, d=5.8 if s.v else 6.2)

    def update(t):
        a.update(t)
        for j, num, lab, h, t0 in js:
            g = max(0.001, A.spring((t - t0) / 0.6)) if t > t0 else 0.001
            j.scale = (1, 1, h * g)
            num.location.z = z0 + h * g + 0.28
            pop(num, t, t0 + 0.1)
        cam(t)
    return update


def _fight(s, a, b):
    """Two sides at war: they jump at each other, a burst flashes between them."""
    beats = [s.at + 0.62 * k for k in range(6) if s.at + 0.62 * k < s.sec + 0.3]
    a.mark(-1, pose="fists_up", emo="angry", x=-0.64, face=56, turn=(4, 0, 0), gaze=(0.5, 0))
    b.mark(-1, pose="fists_up", emo="angry", x=0.64, face=-56, turn=(-4, 0, 0), gaze=(-0.5, 0))
    for k, x in enumerate(beats):               # they strike in turns, the other one bends back
        (m, way), (o, back) = ((a, 1), (b, -1)) if k % 2 == 0 else ((b, -1), (a, 1))
        m.mark(max(0.0, x - 0.10), pose="point_you", x=-way * 0.52, lean=(14, 0), emo="angry", dur=0.11).mark(x + 0.20, pose="fists_up", x=-way * 0.64, lean=(0, 0), dur=0.20)
        o.mark(max(0.0, x - 0.10), dur=0.1).mark(x, x=-back * 0.74, lean=(-14, 0), emo="shocked", dur=0.10).mark(x + 0.24, x=-back * 0.64, lean=(0, 0), emo="angry", dur=0.22)
        m.hop(x - 0.14, 0.12, 0.28)
    pts = [(math.cos(math.pi * k / 9) * (0.40 if k % 2 else 0.20), math.sin(math.pi * k / 9) * (0.40 if k % 2 else 0.20)) for k in range(18)]
    burst = T.joint("burst", (0, -0.95, 1.52))
    O.plate(pts, 0.05, T.mat("#ffd23e", 0.4, glow=1.6), burst)
    O.plate([(x * 0.6, z * 0.6) for x, z in pts], 0.08, T.mat("#ff6a3d", 0.4, glow=1.2), burst)
    cam = camera(s, "wide", z=1.34, up=1.40, d=5.7, move="in")

    def update(t):
        a.update(t)
        b.update(t)
        u = min([t - x for x in beats if 0 <= t - x] or [9])
        k = max(0.0001, 1.15 * math.sin(math.pi * min(1.0, u / 0.30)) if u < 0.30 else 0.0001)
        burst.scale = (k, k, k)
        burst.rotation_euler = (0, 0.9 * len([x for x in beats if x <= t]), 0)
        cam(t)
    return update


def stamp(s):
    """A decision: a huge rubber stamp comes down on the paper, the word stays."""
    word, good = str(s.d.get("word", "NO")).upper(), s.d.get("good")
    mx, mz = (0.0, 0.0) if s.v else (-0.55, -0.66)
    j = T.joint("sheet", (mx, 0.40, 1.98 + mz))
    T.block((1.98, 0.06, 2.52), T.mat("#fbf6e9", 0.8), j, bevel=0.02)
    ink = T.mat("#b9b2a2", 0.8)
    for k in range(9):
        T.block((1.55 if k % 4 != 3 else 0.9, 0.012, 0.045), ink, j, (0 if k % 4 != 3 else -0.325, -0.034, 1.02 - 0.25 * k), bevel=0)
    hue = "#1f9d55" if good else "#dc2626"
    red = T.mat(hue, 0.45, coat=0.2)
    mark = T.joint("mark", (mx, 0.31, 2.02 + mz))
    size, real = 1.0, 0.0
    ob = T.text3d(word, 1.0, red, mark, deep=0.03, fat=0.008)
    bpy.context.view_layer.update()
    real = max(0.05, ob.dimensions.x)
    size = min(1.10, 1.56 / real)
    ob.scale = (size, size, 1)
    mark.rotation_euler = (0, D(-11), 0)
    w, h = real * size / 2 + 0.12, size * CAP / 2 + 0.11
    for z in (-h, h):
        T.block((2 * w + 0.07, 0.05, 0.07), red, mark, (0, 0, z), bevel=0.012)
    for x in (-w, w):
        T.block((0.07, 0.05, 2 * h), red, mark, (x, 0, 0), bevel=0.012)
    tool = T.joint("tool", (0, 0, 0))
    wood = T.mat("#b5652b", 0.35, coat=0.6)
    T.block((2 * w + 0.16, 0.16, 2 * h + 0.10), T.mat("#2d2a36", 0.5), tool, (0, 0.0, 0), bevel=0.04)
    T.block((2 * w + 0.02, 0.18, 2 * h - 0.02), wood, tool, (0, -0.15, 0), bevel=0.05)
    grip = T.joint("grip", (0, -0.22, 0), tool)
    grip.rotation_euler = (math.pi / 2, 0, 0)
    T.lathe(T.smooth_profile([(0.10, 0.0), (0.075, 0.16), (0.09, 0.34), (0.19, 0.48), (0.20, 0.60), (0.12, 0.72), (0.0, 0.75)]), wood, grip)
    a = s.man()
    side = (-1 if s.d.get("seed", 1) % 2 else 1) if s.v else 1
    a.mark(-1, pose="down", emo=s.emo, x=0.62 * side if s.v else 1.18, y=-0.95 if s.v else 0.0, size=0.60 if s.v else 0.95, turn=(-14 * side, -14, 0), gaze=(-0.5 * side, 0.9))
    a.mark(s.at + 0.02, pose=("arms_up" if good else s.rnd.choice(["hands_on_head", "facepalm", "shrug"])), emo=s.emo2, turn=(-6 * side, -4, 0)).hop(s.at, 0.16)
    s.d.setdefault("shakes", [(s.at, 1.6)])
    cam = camera(s, "wide", z=1.66 if s.v else 1.40, up=1.55, d=5.9 if s.v else 6.2)

    def update(t):
        a.update(t)
        hit = A.ease((t - s.at + 0.24) / 0.24) ** 2
        back = A.ease((t - s.at - 0.13) / 0.34)
        far = 3.2 * (1 - hit) if t < s.at else 3.4 * back
        tool.location = (mx + 1.5 * back * side * -1, 0.24 - far, 2.02 + mz + 0.9 * (1 - hit) + 2.6 * back)
        tool.rotation_euler = (D(-24 * (1 - hit) + 20 * back), D(-11), 0)
        mark.scale = (1, 1, 1) if t >= s.at else (0.0001,) * 3
        j.location.y = 0.40 + 0.05 * math.exp(-9 * max(0, t - s.at)) * math.cos(40 * (t - s.at)) * (t >= s.at)
        cam(t)
    return update


def trend(s):
    """Something goes up or down: the speaker rides the arrow."""
    up = s.d.get("up", True)
    pts = [(-1.0, 0.75), (-0.62, 1.22), (-0.36, 0.98), (0.10, 1.72), (0.34, 1.50), (0.80, 2.42)]
    if not up:
        pts = [(x, 3.10 - z) for x, z in pts]
    if not s.v:
        pts = [(x * 1.65, 0.16 + z * 0.41) for x, z in pts]
    hue = "#22b45f" if up else "#e23b32"
    m, grid = T.mat(hue, 0.35, coat=0.5), T.mat(T.shade(s.colors[0], 0.72), 0.7)
    gw, gh = (1.0, 1.0) if s.v else (1.65, 0.78)
    T.block((2.6 * gw, 0.06, 2.9 * gh), T.mat(T.shade(s.colors[0], 1.12), 0.7), loc=(0, 0.62, 1.70 * gh), bevel=0.05)
    for k in range(5):
        T.block((2.4 * gw, 0.03, 0.022), grid, loc=(0, 0.575, (0.50 + 0.6 * k) * gh), bevel=0)
        T.block((0.022, 0.026, 2.7 * gh), grid, loc=((-1.0 + 0.5 * k) * gw, 0.576, 1.70 * gh), bevel=0)
    lens = [math.dist(p, q) for p, q in zip(pts, pts[1:])]
    parts, total = [], sum(lens)
    for (x0, z0), (x1, z1), ln in zip(pts, pts[1:], lens):
        j = T.joint("seg", (x0, 0.30, z0))
        j.rotation_euler = (0, -math.atan2(z1 - z0, x1 - x0), 0)
        T.block((1, 0.22 - 0.008 * (len(parts) % 2), 0.17), m, j, (0.5, 0, 0), bevel=0)
        knot = T.joint("knot", (x0, 0.30, z0))
        knot.rotation_euler = (math.pi / 2, 0, 0)
        T.lathe([(0.0005, -0.118), (0.092, -0.118), (0.092, 0.118), (0.0005, 0.118)], m, knot, n=28)
        parts.append((j, knot, ln))
    head = T.joint("head", (0, 0.30, 0))
    O.plate([(-0.02, 0.25), (0.36, 0.0), (-0.02, -0.25)], 0.24, m, head)
    a = s.man()
    a.mark(-1, pose="wide", emo=s.emo, size=0.56).mark(s.at, pose="wide", emo=s.emo2)
    a.mark(s.at + 0.9, pose="arms_up" if up else "hands_on_head", emo=s.emo2)
    if up:
        a.hop(s.at + 1.0, 0.16).hop(s.at + 1.45, 0.12)
    else:
        s.d.setdefault("shakes", [(s.at + 0.85, 1.4)])
    cam = camera(s, "wide", z=1.72 if s.v else 1.52, up=1.55, d=6.2 if s.v else 6.7)

    def update(t):
        q = 0.10 + 0.90 * A.ease((t - s.at + 0.25) / 1.1)
        go, tip, ang = q * total, pts[0], 0.0
        for k, (j, knot, ln) in enumerate(parts):
            part = min(1.0, max(0.0, go / ln))
            j.scale = (max(0.0001, part * ln), 1, 1) if part > 0 else (0.0001,) * 3
            knot.scale = (1, 1, 1) if part > 0 else (0.0001,) * 3
            if part > 0:
                (x0, z0), (x1, z1) = pts[k], pts[k + 1]
                tip, ang = (x0 + (x1 - x0) * part, z0 + (z1 - z0) * part), math.atan2(z1 - z0, x1 - x0)
            go -= ln
        head.location = (tip[0], 0.30, tip[1])
        head.rotation_euler = (0, -ang, 0)
        a.update(t)
        r = a.p.root
        r.location = (tip[0] - 0.05, 0.24, tip[1] + 0.10 + r.location.z)
        r.rotation_euler = (r.rotation_euler[0], D(-12 if up else 14) * math.cos(3 * t) * (q < 0.98), r.rotation_euler[2])
        cam(t)
    return update


def queue(s):
    """People in a long line, they shuffle forward to the thing they want."""
    path = [(-0.70, -0.85), (0.00, -0.62), (0.68, -0.25), (0.60, 0.55), (-0.08, 0.85), (-0.74, 1.20), (-0.55, 1.95), (0.15, 2.20), (0.85, 2.45), (1.5, 2.6)]
    looks, men = s.d.get("crowd") or [s.d["main"]], []

    def at(u):
        u = max(0.0, min(len(path) - 1.001, u))
        k = int(u)
        return tuple(p + (q - p) * (u - k) for p, q in zip(path[k], path[k + 1]))
    for k in range(9):
        m = A.Actor(s.d["main"] if k == 1 else looks[k % len(looks)], f"q{k}", 60 + k, simple=k > 2)
        m.mark(-1, pose=s.rnd.choice(["down", "hands_on_hips", "wave", "arms_up", "point_up"]), emo=s.emo2 if k % 3 else "excited", size=0.62)
        for q in range(5):
            m.hop(0.2 + 0.62 * q + 0.05 * k, 0.07, 0.26)
        men.append(m)
    j = O.thing(s.d["name"], 0.62, loc=(-0.80, -1.35, 0)) if s.d.get("name") else None
    cam = camera(s, "high", z=0.72, up=4.3, d=5.9)

    def update(t):
        for k, m in enumerate(men):
            m.update(t)
            n = (t - 0.2 - 0.05 * k) / 0.62
            step = min(1.0, max(0.0, math.floor(max(0, n)) + A.ease((max(0, n) % 1) / 0.42)) * 0.24)
            (x, y), (x2, y2) = at(k + 0.35 - step), at(k - step)
            r = m.p.root
            r.location = (x, y, r.location.z)
            r.rotation_euler = (r.rotation_euler[0], 0, max(-1.15, min(1.15, math.atan2(x2 - x, max(0.12, y - y2)))) * 0.75)
        if j:
            pop(j, t, s.at - 0.3)
        cam(t)
    return update


def clock(s):
    """Time passes: the hands race around, the speaker waits."""
    j = T.joint("clock", (0, 0.55, 2.42) if s.v else (0.95, 0.35, 1.27))
    j.rotation_euler = (math.pi / 2, 0, 0)
    T.lathe([(0.0005, -0.10), (0.98, -0.10), (1.02, -0.05), (1.02, 0.08), (0.95, 0.13), (0.88, 0.09), (0.0005, 0.09)], T.mat(s.accent, 0.3, coat=0.6), j, n=80)
    T.lathe([(0.0005, 0.092), (0.875, 0.092), (0.875, 0.098), (0.0005, 0.10)], T.mat("#fffaf0", 0.6), j, n=80)
    ink = T.mat(INK, 0.5)
    for k in range(12):
        g = T.joint("tick", (0, 0, 0.105), j)
        g.rotation_euler = (0, 0, D(30 * k))
        T.block((0.055 if k % 3 else 0.085, 0.13 if k % 3 else 0.20, 0.03), ink, g, (0, 0.76, 0), bevel=0.008)
    hands = []
    for wide, ln, z, col in ((0.095, 0.44, 0.135, INK), (0.065, 0.68, 0.165, "#e23b32")):
        g = T.joint("hand", (0, 0, z), j)
        T.block((wide, ln + 0.12, 0.03), T.mat(col, 0.45), g, (0, ln / 2 - 0.06, 0), bevel=0.012)
        hands.append(g)
    T.lathe([(0.0005, 0.12), (0.075, 0.12), (0.075, 0.20), (0.0005, 0.205)], ink, j, n=30)
    a = s.man()
    a.mark(-1, pose="hands_on_hips", emo="thinking" if s.emo not in ("sad", "worried") else s.emo, x=0.0 if s.v else -0.95, y=-0.75 if s.v else -0.1, size=0.74 if s.v else 0.95, turn=(12, -10, 0), gaze=(0.3, 0.9))
    a.mark(max(0.9, s.sec * 0.5), pose="head_scratch" if s.emo2 in ("sad", "worried", "shocked") else "shrug", emo=s.emo2, turn=(-8, 0, 0), gaze=(0, 0))
    cam = camera(s, "wide", z=1.72 if s.v else 1.36, up=1.55, d=6.0)

    def update(t):
        a.update(t)
        run = 1080 * A.ease((t + 0.1) / max(1.0, s.sec - 0.1))
        hands[1].rotation_euler = (0, 0, D(-run - 20))
        hands[0].rotation_euler = (0, 0, D(-run / 12 - 60))
        j.rotation_euler = (math.pi / 2, D(2.2 * math.sin(26 * t)), 0)
        cam(t)
    return update


def make(s):
    """Something is built: three blows with the hammer, and it grows with each of them."""
    a, x = s.man(), 0.56
    gap = 0.42 if s.sec > 1.9 else 0.32
    hits = [s.at + gap * k for k in range(3)]
    a.hits = hits
    a.mark(-1, pose="hammer", emo=s.emo, x=-0.58, face=58, turn=(4, 8, 0), gaze=(0.4, -0.3))
    done = hits[-1] + 0.34
    if done < s.sec - 0.3:
        a.mark(done, pose="arms_up" if s.emo2 not in ("sad", "worried") else "present_both", emo=s.emo2, face=16, turn=(6, 0, 0), gaze=(0, 0)).hop(done, 0.14)
    hand = a.p.arms[1][2]
    T.block((0.05, 0.46, 0.05), T.mat("#c98a4b", 0.5), hand, (0, -0.17, 0), bevel=0.015)
    T.block((0.15, 0.15, 0.32), T.mat("#8d97a6", 0.25, metal=0.8), hand, (0, -0.40, 0), bevel=0.03)
    T.block((0.92, 0.72, 0.10), T.mat("#b9793f", 0.45, coat=0.3), loc=(x, -0.05, 0.50), bevel=0.03)
    for dx in (-0.36, 0.36):
        T.block((0.12, 0.58, 0.46), T.mat("#8a5a30", 0.5), loc=(x + dx, -0.05, 0.23), bevel=0.02)
    j = O.thing(s.d.get("name") or "box", 0.76, loc=(x, -0.05, 0.55))
    glow, bits = T.mat("#ffe27a", 0.4, glow=4), []
    for k in range(12):
        bits.append((T.ball(0.03, glow, n=8), 2 * math.pi * k / 12, 0.6 + 0.4 * ((k * 7) % 5) / 4))
    cam = camera(s, "wide", x=0.02, z=1.24, up=1.45, d=5.7)

    def update(t):
        a.update(t)
        n = sum(1 for h in hits if t >= h)
        last = hits[n - 1] if n else -9
        size = (0.30, 0.52, 0.76, 1.0)[n]
        was = (0.30, 0.30, 0.52, 0.76)[n]
        k = was + (size - was) * A.spring((t - last) / 0.30) if n else size
        sq = 0.18 * math.exp(-9 * (t - last)) * math.cos(30 * (t - last)) if n else 0
        j.scale = (k * (1 + sq * 0.6), k * (1 + sq * 0.6), k * (1 - sq))
        j.rotation_euler.z = D(-16 + (6 * math.sin(2 * t) if n == 3 else 0))
        u = (t - last) / 0.42
        for b, g, v in bits:
            if n and 0 < u < 1:
                b.location = (x - 0.2 + math.cos(g) * 0.75 * v * A.out(u), -0.45, 1.05 + math.sin(g) * 0.65 * v * A.out(u) - 0.5 * u * u)
                b.scale = (0.036 * (1 - u),) * 3
            else:
                b.scale = (0.0001,) * 3
        cam(t)
    return update


def run(s):
    """In a great hurry through the place; chase: somebody is after him."""
    way = 1 if s.d.get("seed", 1) % 2 else -1
    half = min(2.7, 1.25 * s.sec)
    a, men = s.man(), []
    men.append((a, 0.0))
    a.fast = True
    a.mark(-1, pose="down", emo=s.emo2, lean=(13, 0), turn=(-14 * way, -6, 0))
    a.walk(-0.05, s.sec + 0.1, -way * half, way * half)
    if s.d.get("chase"):
        b = A.Actor(s.d.get("rival") or s.d["main"], "rival", s.d.get("seed", 1) + 5, fps=s.d["fps"])
        b.fast = True
        b.mark(-1, pose="down", emo="angry", lean=(15, 0), turn=(-10 * way, -4, 0))
        b.walk(-0.05, s.sec + 0.1, -way * (half + 1.0), way * (half - 0.72), 0.42, 0.42)
        men.append((b, 0.42))
    puffs = [(dust((-way * half + 2 * way * half * (k + 0.5) / 7, 0.05, 0), n=5, r=0.26, seed=k), (k + 0.5) / 7) for k in range(7)]
    cam = camera(s, "wide", z=1.22, up=1.15, d=5.5, move="still")

    def update(t):
        for m, _y in men:
            m.update(t)
        for f, u in puffs:
            f(t, u * s.sec + 0.04)
        cam(t)
        x = a.p.root.location.x - way * (0.28 if s.d.get("chase") else 0.0)
        cam.cam.location.x += x
        cam.aim.location.x += x
    return update


def rain(s):
    """Rich: bank notes fall from the sky."""
    a = s.man()
    a.mark(-1, pose="down", emo=s.emo, turn=(6, -4, 0)).mark(s.at, pose="arms_up", emo=s.emo2, turn=(-6, -9, 0), gaze=(0, 0.8))
    a.hop(s.at + 0.1, 0.15).hop(s.at + 0.55, 0.12).hop(s.at + 1.0, 0.10)
    green, edge = T.mat("#5fb865", 0.6), T.mat("#cfeecb", 0.6)
    first = T.joint("note", (0, 0, -5))
    T.block((0.46, 0.22, 0.012), green, first, bevel=0)
    T.block((0.38, 0.145, 0.016), edge, first, bevel=0)
    T.lathe([(0.0005, -0.011), (0.05, -0.011), (0.05, 0.011), (0.0005, 0.011)], green, first, n=24)
    rnd, notes = random.Random(s.d.get("seed", 1)), []
    for k in range(46):
        j = first if k == 0 else O.copy(first)
        notes.append((j, rnd.uniform(-1.35, 1.35), rnd.choice([rnd.uniform(-1.1, -0.45), rnd.uniform(0.45, 1.8)]), rnd.uniform(0, 5.2), rnd.uniform(1.7, 2.5), rnd.uniform(0, 6.28)))
    cam = camera(s, "wide", z=1.40, up=1.25, d=5.6)

    def update(t):
        a.update(t)
        for j, x, y, off, v, ph in notes:
            z = 3.6 + off - v * (t - s.at + 0.75)
            if z <= 0.02:
                j.location = (x, y, 0.015)
                j.rotation_euler = (0, 0, ph)
            else:
                j.location = (x + 0.20 * math.sin(2.6 * t + ph), y, z)
                j.rotation_euler = (1.15 + 0.75 * math.sin(3.1 * t + ph), 0.6 * math.cos(2.7 * t + ph), 0.5 * math.sin(ph + 1.1 * t))
        cam(t)
    return update


def _top(j, x0=0.0, near=0.13):
    """The height of a thing at its middle (for whoever stands on it)."""
    bpy.context.view_layer.update()
    dg, best = bpy.context.evaluated_depsgraph_get(), None
    for o in j.children_recursive:
        if o.type not in ("MESH", "CURVE", "FONT"):
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        pts = [o.matrix_world @ v.co for v in me.vertices]
        for e in me.edges:                      # long flat shapes have no corner in the middle: where their edges cross it counts
            p, q = pts[e.vertices[0]], pts[e.vertices[1]]
            for x in (x0 - near, x0, x0 + near):
                if (p.x - x) * (q.x - x) <= 0 and abs(q.x - p.x) > 1e-6:
                    z = p.z + (q.z - p.z) * (x - p.x) / (q.x - p.x)
                    best = z if best is None else max(best, z)
        ev.to_mesh_clear()
    return best if best is not None else 0.8


def give(s):
    """One hands the thing to the other: a sale, an offer, a present, a payment."""
    a, b = s.man(), A.Actor(s.d.get("rival") or s.d["main"], "rival", s.d.get("seed", 1) + 5, fps=s.d["fps"])
    way = -1 if s.d.get("take") else 1            # take: the speaker gets it
    x, no = 0.70, s.d.get("refuse")
    giver, taker = (a, b) if way == 1 else (b, a)
    sa, sb = (-1, 1) if way == 1 else (1, -1)
    giver.mark(-1, pose="carry", emo=s.emo if giver is a else "happy", x=sa * x, face=-sa * 56, turn=(-sa * 10, 0, 0), gaze=(-sa * 0.6, 0))
    taker.mark(-1, pose="down", emo="thinking", x=sb * x, face=-sb * 40, turn=(-sb * 14, 4, 0), gaze=(-sb * 0.6, -0.3))
    if no:
        taker.mark(s.at, pose="no", emo="smug", face=-sb * 20)
        giver.mark(s.at + 0.45, emo="sad", turn=(-sa * 4, 10, 0))
    else:
        taker.mark(max(0.05, s.at - 0.35), pose="carry", emo=s.emo2 if taker is a else "excited", face=-sb * 56).hop(s.at + 0.35, 0.12)
        giver.mark(s.at + 0.28, pose="thumbs_up" if s.emo2 not in ("sad", "worried", "angry", "shocked") else "shrug", emo=s.emo2 if giver is a else "happy", face=-sa * 26)
    j = O.thing(s.d.get("name") or "money_bag", 0.60)
    cam = camera(s, "wide", z=1.24, up=1.40, d=6.1)

    def update(t):
        a.update(t)
        b.update(t)
        q = 0.0 if no else A.ease((t - s.at + 0.22) / 0.42)
        push = 0.14 * A.ease((t - s.at + 0.35) / 0.2) * (1 - A.ease((t - s.at - 0.5) / 0.3)) if no else 0.0
        side = sa * (0.29 - 0.0 - push) * (1 - q) + sb * 0.29 * q
        near = giver if q < 0.5 else taker
        j.location = (side, -0.36, 0.87 + 0.20 * math.sin(math.pi * q) + near.p.root.location.z)
        j.rotation_euler.z = D(10 * math.sin(2.2 * t))
        cam(t)
    return update


def giant(s):
    """The small one and the big one."""
    small, big = s.man(), A.Actor(s.d.get("rival") or s.d["main"], "rival", s.d.get("seed", 1) + 5, fps=s.d["fps"])
    if s.d.get("speaker") == "big":
        small, big = big, small
        big.voice = s.d.get("voice")
    side = -1 if s.d.get("seed", 1) % 2 else 1
    big.mark(-1, pose="hands_on_hips", emo="smug", x=0.30 * side, y=1.05, size=1.42, turn=(-10 * side, 16, 0), gaze=(-0.4 * side, -0.9))
    big.mark(s.at, pose="point", emo="angry" if s.emo2 in ("angry", "shocked", "worried", "sad") else "smug", lean=(8, 0))
    small.mark(-1, pose="down", emo=s.emo, x=-0.52 * side, y=-0.75, size=0.52, face=150 * side * 0, turn=(16 * side, -20, 0), gaze=(0.5 * side, 0.9))
    small.mark(s.at + 0.15, pose=s.pose(s.emo2), emo=s.emo2, turn=(6 * side, -8, 0))
    small.hop(s.at + 0.05, 0.16)
    s.d.setdefault("shakes", [(s.at, 1.2)])
    cam = camera(s, "wide", z=1.42, up=0.75, d=6.0)

    def update(t):
        small.update(t)
        big.update(t)
        cam(t)
    return update


def travel(s):
    """A journey: he rides through the place on a car, a ship, a plane."""
    name = s.d.get("name") or "car"
    way, fly = 1, name in ("jet", "plane", "rocket", "helicopter", "balloon")
    a = s.man()
    j = O.thing(name, 1.05)
    top, half = _top(j), min(2.5, 1.0 * s.sec)
    a.mark(-1, pose="flex" if s.emo2 == "excited" else "wide", emo=s.emo, size=0.50, face=22 * way)
    a.mark(s.at, pose=s.pose(s.emo2), emo=s.emo2, turn=(-8 * way, 0, 0), face=8 * way)
    clouds = []
    if fly:
        white = T.mat("#ffffff", 0.95)
        for k in range(7):
            c = T.joint("cloud", (-3.6 + 1.2 * k, 0.9 + 0.5 * (k % 3), 0.55 + 0.75 * ((k * 5) % 4)))
            for q in range(4):
                T.ball((0.26 + 0.07 * (q % 2),) * 3, white, c, ((q - 1.5) * 0.24, 0.05 * (q % 2), 0.07 * (q % 3)), n=20)
            clouds.append(c)
    else:
        clouds = []
    if name in ("ship", "submarine"):           # the street becomes the sea
        blue, foam = T.mat("#3f8fd6", 0.25, coat=0.6), T.mat("#eef8ff", 0.8)
        T.block((18, 5.0, 0.10), blue, loc=(0, 0.6, 0.05), bevel=0.02)
        for k in range(34):
            T.ball((0.34, 0.22, 0.13), blue if k % 3 else foam, loc=(-5.1 + 0.62 * (k % 17), -0.62 - 0.55 * (k // 17), 0.09), n=20)
    puffs = [] if fly or name in ("ship", "submarine") else [(dust((-way * half + 2 * way * half * (k + 0.2) / 6 - way * 0.5, 0.05, 0), n=5, r=0.3, seed=k), (k + 0.2) / 6) for k in range(6)]
    cam = camera(s, "wide", z=1.30, up=1.35, d=5.9, move="still")

    def update(t):
        q = min(1.0, max(0.0, (t + 0.05) / (s.sec + 0.1)))
        x = way * half * (2 * q - 1)
        z = (0.55 + 0.14 * math.sin(2.4 * t)) if fly else 0.045 * abs(math.sin(7 * t))
        tilt = D(4 * math.sin(2.4 * t + 1)) if fly or name in ("ship", "boat", "submarine") else D(1.6 * math.sin(9 * t))
        j.location, j.rotation_euler = (x, 0, z), (0, tilt, 0)
        a.update(t)
        r = a.p.root
        r.location = (x, 0.02, z + top - 0.05 + r.location.z)
        for f, u in puffs:
            f(t, u * s.sec)
        cam(t)
        cam.cam.location.x += x + way * 0.12
        cam.aim.location.x += x + way * 0.12
    return update


def think(s):
    """What is in his head stands in a cloud above him."""
    a = s.man()
    a.mark(-1, pose="thinking", emo="thinking" if s.emo2 not in ("sad", "worried") else s.emo2, x=-0.10 if s.v else -1.0, y=-0.2, size=0.84 if s.v else 0.95, turn=(10, -8, 0) if s.v else (20, -5, 0), gaze=(0.5, 0.9) if s.v else (0.8, 0.5))
    if s.sec - s.at > 1.2:
        a.mark(s.at + 0.85, pose="point_up" if s.emo2 not in ("sad", "worried", "shocked") else "head_scratch", emo=s.emo2, turn=(-4, -4, 0))
    white = T.mat("#ffffff", 0.9)
    cx, cz = (0.16, 2.74) if s.v else (0.95, 1.46)
    j = T.joint("cloud", (cx, 0.30, cz))
    for x, z, r in ((0, 0, 0.58), (-0.55, -0.06, 0.40), (0.55, -0.04, 0.42), (-0.30, 0.34, 0.40), (0.32, 0.36, 0.42), (-0.28, -0.32, 0.38), (0.30, -0.32, 0.38), (0.0, 0.46, 0.36)):
        T.ball((r, r * 0.55, r), white, j, (x, 0, z), n=36)
    dots = [T.joint("dot", (0.10 + 0.05 * k, 0.05, 1.72 + 0.17 * k) if s.v else (-0.42 + 0.20 * k, 0.05, 1.42 + 0.07 * k)) for k in range(2)]
    for k, dj in enumerate(dots):
        T.ball((0.07 + 0.035 * k,) * 3, white, dj, n=20)
    o = O.thing(s.d.get("name") or "lightbulb", 0.86, loc=(cx, -0.12, cz - 0.40))
    cam = camera(s, "wide", z=1.72 if s.v else 1.36, up=1.5, d=6.0)

    def update(t):
        a.update(t)
        for k, dj in enumerate(dots):
            pop(dj, t, s.at - 0.42 + 0.09 * k, 0.3)
        pop(j, t, s.at - 0.24, 0.45)
        j.location.z = cz + 0.03 * math.sin(2 * t)
        pop(o, t, s.at - 0.08, 0.42)
        o.location.z = cz - 0.40 + 0.03 * math.sin(2 * t)
        o.rotation_euler.z = D(14 * math.sin(1.9 * t))
        cam(t)
    return update


def smash(s):
    """The thing breaks into a hundred pieces."""
    a = s.man()
    a.mark(-1, pose="down", emo=s.emo, x=-0.58, turn=(20, 2, 0), gaze=(0.7, -0.2), face=16)
    a.mark(s.at + 0.03, pose="hands_on_head", emo=s.emo2, turn=(26, 4, 0), face=22).hop(s.at + 0.02, 0.17)
    x, size = 0.58, 1.05
    j = O.thing(s.d.get("name") or "box", size, loc=(x, -0.05, 0.02))
    mats = []
    for o in j.children_recursive:
        for m in (o.data.materials if getattr(o, "data", None) and hasattr(o.data, "materials") else []):
            if m and m not in mats:
                mats.append(m)
    mats = mats or [T.mat(s.accent, 0.5)]
    rnd, bits = random.Random(s.d.get("seed", 1)), []
    for k in range(40):
        e = rnd.uniform(0.05, 0.15)
        b = T.block((e, e * rnd.uniform(0.3, 0.8), e * rnd.uniform(0.6, 1.3)), mats[k % len(mats)], loc=(0, 0, -5), bevel=0.006)
        g = rnd.uniform(0, 6.28)
        bits.append((b, x + rnd.uniform(-0.3, 0.3), rnd.uniform(0.15, 0.95), math.cos(g) * rnd.uniform(0.5, 2.0), math.sin(g) * rnd.uniform(0.3, 1.2), rnd.uniform(1.4, 4.2), rnd.uniform(-9, 9)))
    puff = dust((x, -0.05, 0.05), n=11, r=0.75)
    s.d.setdefault("shakes", [(s.at, 1.8)])
    cam = camera(s, "wide", x=0.04, z=1.22, up=1.45, d=5.9)

    def update(t):
        a.update(t)
        u = t - s.at
        shiver = max(0.0, 1 + u / 0.5) if u < 0 else 0
        j.location = (x + 0.03 * shiver * math.sin(60 * t), -0.05, 0.02 if u < 0 else -9)
        j.rotation_euler = (0, D(3 * shiver * math.sin(47 * t)), D(-14))
        for b, bx, bz, vx, vy, vz, w in bits:
            if u < 0:
                b.location = (0, 0, -5)
                continue
            land = (vz + math.sqrt(vz * vz + 2 * 9.0 * bz)) / 9.0
            q = min(u, land)
            b.location = (bx + vx * q, -0.05 + vy * q, max(0.03, bz + vz * q - 4.5 * q * q))
            b.rotation_euler = (w * q, w * 0.7 * q, w * 0.4 * q)
        puff(t, s.at)
        cam(t)
    return update


def eat(s):
    """He bites into it, and it gets smaller."""
    a = s.man()
    a.mark(-1, pose="eat", emo=s.emo, turn=(5, 6, 0))
    bites = [s.at + 0.42 * k for k in range(3)]
    for x in bites:
        a.mark(max(0.0, x - 0.16), turn=(5, 2, 0), emo="excited", dur=0.14).mark(x, turn=(3, 14, 0), emo="excited", dur=0.10).mark(x + 0.14, turn=(4, 5, 0), emo="happy", dur=0.12)
    f = s.d["fps"]
    a.voice = [0.9 if any(-0.16 < k / f - x < 0.02 for x in bites) else 0.25 * (k * 24 // f % 4 < 2) for k in range(int(s.sec * f) + f)]
    j = O.thing(s.d.get("name") or "burger", 0.50)
    crumb = T.mat("#e0a24f", 0.8)
    bits = [(T.ball(0.022, crumb, n=8), -1 + 2 * ((k * 7) % 12) / 11, 0.5 + ((k * 5) % 7) / 7, k % 3) for k in range(18)]
    cam = camera(s, "medium", z=1.32, up=1.5, d=4.3)

    def update(t):
        a.update(t)
        n = sum(1 for x in bites if t >= x)
        k = (1.0, 0.84, 0.68, 0.52)[n]
        near = max([0.0] + [math.exp(-((t - x) / 0.09) ** 2) for x in bites])
        j.location = (0.0, -0.56 + 0.10 * near, 1.02 + 0.06 * near + a.p.root.location.z)
        j.scale = (k, k, k)
        j.rotation_euler.z = D(8 * math.sin(3 * t))
        for b, vx, vz, m in bits:
            u = t - bites[m]
            if 0 < u < 0.7:
                b.location = (vx * 0.8 * u, -0.72 - 0.2 * u, 1.18 + vz * 1.3 * u - 4.5 * u * u)
            else:
                b.location = (0, 0, -5)
        cam(t)
    return update


def versus(s):
    """Two things against each other."""
    stand = T.mat(T.shade(s.colors[0], 0.72), 0.5, coat=0.3)
    js = []
    for k, (x, z, n) in enumerate(((-0.42, 2.02, s.d.get("name")), (0.42, 0.42, s.d.get("name2"))) if s.v else ((-1.15, 0.52, s.d.get("name")), (1.15, 0.52, s.d.get("name2")))):
        T.lathe([(0.62, 0), (0.65, 0.03), (0.65, z - 0.24), (0.62, z - 0.20)], stand, loc=(x, (0.95 if k == 0 else -0.35) if s.v else 0.0, 0), n=64)
        js.append((O.thing(n or "box", 1.18, loc=(x, (0.95 if k == 0 else -0.35) if s.v else 0.0, 5)), z - 0.20, s.at + 0.48 * k))
    v = sign("VS", 0.92, s.accent, loc=(0, -0.05, 1.98))
    v.location = (0.62, -0.1, 2.12) if s.v else (0, -0.2, 1.15)
    cam = camera(s, "wide", z=1.62 if s.v else 1.30, up=1.55, d=6.1)

    def update(t):
        for k, (j, z, t0) in enumerate(js):
            drop(j, t, t0 - 0.25, 5.4, z, 0.26, 0.35 * (-1) ** k)
            j.rotation_euler.z = D((-1) ** k * 14 + 12 * math.sin(1.6 * t + k))
        pop(v, t, s.at + 0.22, 0.4)
        v.rotation_euler.y = D(-8 + 5 * math.sin(5 * t))
        cam(t)
    return update


def trash(s):
    """Away with it: he throws the thing into the bin."""
    a = s.man()
    a.mark(-1, pose="hold_up", emo=s.emo, x=-0.58, face=24, turn=(12, 0, 0)).mark(s.at, pose="presenting", emo=s.emo2, face=42, lean=(12, 0), dur=0.16)
    a.mark(s.at + 0.55, pose="clap" if s.emo2 not in ("sad", "worried") else "facepalm", emo=s.emo2, face=12, lean=(0, 0))
    x = 0.62
    can, dark = T.mat("#6f8596", 0.35, metal=0.5), T.mat("#2b3138", 0.8)
    T.lathe([(0.0005, 0.0), (0.33, 0.0), (0.40, 0.80), (0.44, 0.82), (0.44, 0.88), (0.38, 0.88), (0.31, 0.06), (0.0005, 0.06)], can, loc=(x, -0.05, 0), n=48)
    T.lathe([(0.0005, 0.60), (0.36, 0.60)], dark, loc=(x, -0.05, 0), n=40)
    for k in range(3):
        T.lathe([(0.355 + 0.025 * k, 0.18 + 0.22 * k), (0.385 + 0.025 * k, 0.20 + 0.22 * k), (0.36 + 0.025 * k, 0.22 + 0.22 * k)], can, loc=(x, -0.05, 0), n=48)
    j = O.thing(s.d.get("name") or "contract", 0.62)
    puff = dust((x, -0.05, 0.85), n=8, r=0.35)
    cam = camera(s, "wide", x=0.03, z=1.40, up=1.55, d=6.0)

    def update(t):
        a.update(t)
        q = min(1.0, max(0.0, (t - s.at + 0.10) / 0.50))
        z0 = 1.76 + a.p.root.location.z
        j.location = (-0.58 + (x + 0.58) * q, -0.05, z0 + (0.42 - z0) * q + 1.9 * q * (1 - q))
        j.rotation_euler = (0, 5.2 * q, D(8 * math.sin(3 * t)) * (1 - q))
        k = 1 - 0.45 * A.ease((q - 0.7) / 0.3)
        j.scale = (k, k, k)
        puff(t, s.at + 0.40)
        cam(t)
    return update


def ask(s):
    """The open question at the end of a chapter stands beside him."""
    rows, cur = [], ""
    for w in str(s.d.get("text", "")).upper().split():
        if cur and len(cur) + len(w) + 1 > 12:
            rows.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    rows, x0 = (rows + [cur])[:5], 0.62 if not s.v else 0.0
    size = min([0.62, (1.52 if not s.v else 1.95) / (len(rows) * CAP * 1.24)] + [fit(r, 0.62, 2.45 if not s.v else 2.1) for r in rows])
    z = (1.42 if not s.v else 2.60) + (len(rows) - 1) * size * CAP * 0.62      # (the last line was behind the captions of a long video)
    js = []
    for k, row in enumerate(rows):
        js.append((sign(row, size, s.accent if k == len(rows) - 1 else "#ffffff", loc=(x0, 0.1, z)), k))
        z -= size * CAP * 1.24
    a = s.man()
    a.mark(-1, pose="thinking", emo="thinking", x=-1.22 if not s.v else 0.0, y=-0.1, size=0.95 if not s.v else 0.8, turn=(18, -6, 0), gaze=(0.7, 0.5))
    a.mark(max(1.2, s.sec * 0.55), pose="shrug", emo=s.emo2 if s.emo2 != "neutral" else "thinking", turn=(4, 0, 0), gaze=(0, 0))
    cam = camera(s, "wide", z=1.38 if not s.v else 1.75, up=1.5, d=6.1)

    def update(t):
        a.update(t)
        for j, k in js:
            pop(j, t, 0.15 + 0.13 * k, 0.4)
            j.location.y = 0.1 + 0.02 * math.sin(2 * t + k)
        cam(t)
    return update


def open_(s):
    """The first seconds of a long video: he and the thing of the story on the right, the promise of the cover on the left.
    scene: how it is staged (toyplan.OPENINGS), another one every time."""
    a, name, how, more, j = s.man(), s.d.get("name"), s.d.get("scene", "stand"), [], None
    act = max(0.8, s.at)
    cam = dict(z=1.36, up=1.45, d=6.0, move="in")
    if how == "giant" and name:
        a.mark(-9, pose="hands_on_hips", emo=s.emo, x=0.62, y=-1.0, size=0.62, turn=(10, -12, 0), face=10, gaze=(0.5, 0.8))
        a.mark(act, pose="arms_up", emo=s.emo2, turn=(-6, 0, 0), gaze=(0, 0)).hop(act, 0.14)
        j = O.thing(name, 2.0, loc=(1.38, 0.55, 0))
        cam = dict(z=1.30, up=1.05, d=6.2, move="rise")
    elif how == "crowd":
        a.mark(-9, pose="presenting", emo=s.emo, x=0.98, y=-0.45, turn=(-10, -2, 0), face=-8)
        a.mark(act, pose=s.pose(s.emo2), emo=s.emo2, turn=(8, 0, 0)).hop(act, 0.12)
        more = crowd(s, 4, y=0.95, emo="amazed", wide=2.5, seed=31, x0=1.05)
        j = O.thing(name, 0.56, loc=(1.52, -0.90, 0.40)) if name else None
        cam = dict(z=1.36, up=1.50, d=6.0, move="side")
    elif how == "near":
        a.mark(-9, pose="present_both", emo=s.emo, x=0.82, turn=(-8, -2, 0), face=-6)
        a.mark(act, pose=s.pose(s.emo2), emo=s.emo2, turn=(4, 0, 0))
        j = O.thing(name, 0.52, loc=(1.08, -0.80, 0.66)) if name else None
        cam = dict(z=1.46, up=1.55, d=4.5, move="out")
    else:                                   # stand, fall, round: the thing on a little table
        a.mark(-9, pose="present_both", emo=s.emo, x=0.55, turn=(-8, -2, 0), face=-6)
        a.mark(act, pose=s.pose(s.emo2), emo=s.emo2, turn=(16 if name else -10, 0, 0), gaze=(0.6 if name else 0, 0)).hop(act, 0.14)
        if name:
            j = O.thing(name, 0.80, loc=(1.42, 0.0, 0.62))
            T.lathe([(0.0005, 0.62), (0.42, 0.62), (0.44, 0.59), (0.42, 0.56), (0.18, 0.52), (0.15, 0.10), (0.36, 0.03), (0.37, 0.0), (0.0005, 0.0)], T.mat(T.shade(s.colors[1], 0.8), 0.4, coat=0.4), loc=(1.42, 0.0, 0), n=48)
        cam["move"] = {"round": "orbit", "fall": "still"}.get(how, "in")
    cam = camera(s, "wide", **cam)

    def update(t):
        a.update(t)
        for m in more:
            m.update(t)
        if j:
            j.rotation_euler.z = D(-14 + 12 * math.sin(1.3 * t))
            if how == "fall":
                q = t - act + 0.42
                j.location.z = 0.62 + (max(0.0, 4.3 - 26.0 * max(0.0, q) ** 2) if q < 0.407 else 0.20 * abs(math.sin(8.0 * (q - 0.407))) * math.exp(-4.0 * (q - 0.407)))
        cam(t)
    return update


def card(s):
    """A new chapter: its name in thick letters, the speaker shows it."""
    rows, wide, x0 = _rows(str(s.d.get("title", "")).upper(), 13), (2.9 if not s.v else 2.1), (-0.62 if not s.v else 0.0)
    size = min([0.84] + [fit(r, 0.84, wide) for r in rows])
    z = (1.04 if not s.v else 1.95) + (len(rows) - 1) * size * CAP * 0.62
    top = sign(f"PART {s.d.get('number', 1)}", 0.44, "#ffffff", loc=(x0, 0.0, z + size * CAP * 0.5 + 0.34))
    js = []
    for k, row in enumerate(rows):
        js.append((sign(row, size, s.accent, loc=(x0, 0, z)), k))
        z -= size * CAP * 1.24
    a = s.man()
    a.mark(-1, pose="down", emo="happy", x=1.28 if not s.v else 0.0, y=-0.1, size=0.95 if not s.v else 0.6)
    a.mark(0.35, pose="presenting", emo=s.emo2, turn=(-16, 0, 0), face=-14).hop(0.35, 0.16)
    cam = camera(s, "wide", z=1.40, up=1.5, d=6.2)

    def update(t):
        a.update(t)
        pop(top, t, 0.05, 0.35)
        for j, k in js:
            q = (t - 0.18 - 0.14 * k) / 0.20
            j.scale = (1, 1, 1) if q > 0 else (0.0001,) * 3
            j.location.y = -2.6 * (1 - A.out(q))
            j.rotation_euler = (0, D((-1) ** k * 10) * (1 - A.spring((t - 0.2 - 0.14 * k) / 0.5)), 0)
        cam(t)
    return update


COVER_POSES = {"shocked": ("hands_on_head", "wide", "stop"), "amazed": ("arms_up", "present_both", "point_up"), "worried": ("head_scratch", "shrug", "facepalm"), "angry": ("fists_up", "point", "no"),
               "sad": ("facepalm", "down", "shrug"), "smug": ("hands_on_hips", "thumbs_up", "thinking"), "happy": ("thumbs_up", "wave", "present_both"), "excited": ("fists_up", "arms_up", "flex"), "thinking": ("thinking", "head_scratch", "point_up")}


def cover(s):
    """The still for a cover. layout: how the picture is composed (toyplan.LAYOUTS), so that covers of the channel do not look alike;
    side: where the figure stands on a wide cover (the words take the other side). Upright: the words stand in the upper half."""
    how, side = s.d.get("layout", "face"), -1 if s.d.get("side") == "left" else 1
    a, name, emo = s.man(), s.d.get("name"), s.emo
    pose = s.d.get("pose") or s.rnd.choice(COVER_POSES.get(emo, ("present_both",)))
    a.voice, a.blinks = [1.0] * 200 if emo in ("shocked", "amazed", "excited", "angry", "happy", "worried") else [0.35] * 200, []
    X, more, tall = (0.94 * side if not s.v else 0.0), [], s.v          # X: the middle of the figure's half
    look = -10 * side
    cam = [(0.0, -5.0, 1.62), (0.0, 0, 2.08)] if tall else [(0.0, -3.95, 1.46), (0.0, 0, 1.43)]
    if how == "giant" and name:                 # a tiny man in front of a huge thing
        a.mark(-9, pose=pose, emo=emo, x=X - 0.42 * side, y=-1.15, size=0.56, turn=(look * 0.4, -12, 0), face=look * 0.5, gaze=(0.2 * side, 0.7))
        j = O.thing(name, 1.95 if not tall else 1.55, loc=(X + (0.10 * side if not tall else 0.22), 0.25, 0.0))
        j.rotation_euler = (0, D(4), D(-18 * side))
        cam = [(0.0, -5.6, 1.15), (0.0, 0, 1.12 if not tall else 1.95)]
        if tall:
            cam = [(0.0, -5.8, 1.3), (0.0, 0, 1.85)]
    elif how == "duel":                         # two against each other, the thing between them
        b = A.Actor(s.d.get("rival") or s.d["main"], "rival", s.d.get("seed", 1) + 5, fps=s.d["fps"])
        X -= 0.10 * side
        a.mark(-9, pose="fists_up" if emo in ("angry", "shocked") else pose, emo=emo, x=X - 0.52, face=40, turn=(6, 0, 0), size=0.86)
        b.mark(-9, pose="hands_on_hips", emo="angry" if emo != "angry" else "smug", x=X + 0.52, face=-40, turn=(-6, 0, 0), size=0.86)
        b.voice, b.blinks = None, []
        more.append(b)
        if name:
            O.thing(name, 0.50, loc=(X, -0.75, 0.62)).rotation_euler = (0, 0, D(-12 * side))
        cam = [(0.0, -4.7, 1.35), (0.0, 0, 1.22 if not tall else 1.80)]
    elif how == "hold" and name:                # he lifts it over his head
        over = {"none": 0.0, "top": 0.36, "crown": 0.22, "chef": 0.40}.get(str((s.d["main"] or {}).get("hat") or "none"), 0.16)        # (on the hat, not in it)
        a.mark(-9, pose="hold_up", emo=emo, x=X, turn=(look, -4, 0), face=look * 0.5, size=0.80)
        j = O.thing(name, 0.74, loc=(X, -0.02, 1.62 + 0.8 * over))
        j.rotation_euler = (0, D(6 * side), D(-14 * side))
        cam = [(0.0, -5.0, 0.95), (0.0, 0, 1.56 if not tall else 2.02)]
    elif how == "crowd":                        # everybody behind him
        a.mark(-9, pose=pose, emo=emo, x=X - 0.16 * side, y=-0.55, turn=(look * 0.6, 0, 0), size=0.95)
        for k, m in enumerate(crowd(s, 5 if tall else 4, y=0.95, emo="shocked" if emo in ("shocked", "worried", "sad") else "excited", wide=2.9 if tall else 2.1, seed=40, x0=X + (0.0 if tall else 0.34 * side))):
            m.blinks = []
            more.append(m)
        if name:
            O.thing(name, 0.46, loc=(X - 0.02 * side, -1.30, 0.60)).rotation_euler = (0, 0, D(-16 * side))
        cam = [(0.0, -4.5, 1.62), (0.0, 0, 1.36 if not tall else 1.98)]
    elif how == "peek" and name:                # he looks out from behind the thing
        a.mark(-9, pose="cover_eyes" if emo == "worried" else pose, emo=emo, x=X + 0.08 * side, y=0.35, turn=(look * 1.6, 4, 8 * side), face=look, size=1.05)
        j = O.thing(name, 1.05, loc=(X - 0.44 * side, -0.80, 0.18)) if not tall else O.thing(name, 0.60, loc=(-0.40, -0.72, 0.60))      # (upright it was cut off below; higher it hides the mouth)
        j.rotation_euler = (0, 0, D(20 * side))
        cam = [(0.0, -4.0, 1.30), (0.0, 0, 1.30 if not tall else 1.92)]
    elif how == "point":                        # he shows the words
        a.mark(-9, pose="presenting" if side > 0 else "present_both", emo=emo, x=X - 0.06 * side, turn=(-22 * side, 0, -4 * side), face=-26 * side, gaze=(-0.8 * side, 0.1), size=1.0)
        if name:
            O.thing(name, 0.50, loc=(X - 0.34 * side, -0.95, 0.80) if not tall else (-0.42, -0.95, 0.66)).rotation_euler = (0, 0, D(-14 * side))
        cam = [(0.0, -4.1, 1.50), (0.0, 0, 1.36 if not tall else 1.98)]
    else:                                       # the big face
        a.mark(-9, pose=pose, emo=emo, x=X + (-0.0 if not tall else (-0.27 if name else 0.0)), turn=(8 * side, 2, -3 * side), gaze=(0.35 * side, 0.25))
        if name:
            j = O.thing(name, 0.74, loc=(0.47, -0.50, 0.44)) if tall else O.thing(name, 0.54, loc=(X - 0.06 * side, -0.62, 0.78))
            j.rotation_euler = (0, D(9), D(-16 * side))
    T.camera(cam[0], cam[1], 50, tall)
    lens = bpy.context.scene.camera.data
    if s.d.get("place", "studio") == "studio":
        lens.dof.use_dof = False
    else:
        lens.dof.aperture_fstop = 1.1           # the place behind him gets soft: words and face stay clear

    def update(t):
        a.update(0.9)
        for m in more:
            m.update(0.9)
    return update


ACTS = {f.__name__.strip("_"): f for f in (talk, loop, thing, hero, number, money, share, year, words, two, desk, walk, group, news, bars, stamp, trend, queue, clock, make, run, rain, give, giant, travel, think, smash, eat, versus, trash, card, ask, open_, cover)}

import acts2  # noqa: E402  (it needs what stands above)

ACTS.update(acts2.ACTS2)


def near(s, kind):
    """Something out of focus right before the lens, in a lower corner: the eye sees how deep the place is, and it slides past when the camera moves.
    It never reaches the middle, where the face and the captions are."""
    cam = bpy.context.scene.camera
    if not cam:
        return
    bpy.context.view_layer.update()
    side = 1 if s.d.get("seed", 1) % 2 else -1
    d = 1.75
    wide, high = (0.2025, 0.36) if s.v else (0.36, 0.2025)          # half the picture, one unit before a 50 mm lens
    base = cam.matrix_world @ Vector((side * wide * d * 0.98, -high * d * 1.02, -d))
    j = T.joint("near", tuple(base))
    rnd = random.Random(s.d.get("seed", 1))
    if kind == "leaves":
        tones = ["#2f8a4e", "#3fa45c", "#246f44"]
        for k in range(9):
            a = math.pi * (0.10 + 0.80 * k / 8) + rnd.uniform(-0.1, 0.1)
            r = rnd.uniform(0.20, 0.34)
            T.ball((r * 0.55, 0.03, 0.055), T.mat(tones[k % 3], 0.6), j, (math.cos(a) * r * 0.55, rnd.uniform(-0.06, 0.06), math.sin(a) * r * 0.55), (0, -a, 0), n=16)
    else:                                                        # a warm lamp
        T.ball(0.11, T.mat("#ffd58a", 0.5, glow=2.6), j, (0, 0, 0.10), n=20)
        T.lathe([(0.02, -0.4), (0.02, 0.0), (0.05, 0.02)], T.mat("#5a4632", 0.5), j, n=16)


def build(d, vertical=True):
    """Everything of one shot. Returns update(t)."""
    s = Shot(d, vertical)
    S.FLAT, S.INSIDE = d.get("light") == "flat", bool(d.get("inside"))
    moving = S.build(d.get("place", "studio"), d.get("mood", "day"), d.get("set_seed", 1), s.colors, d.get("festive", False))
    act = ACTS.get(d["act"], talk)(s)
    if d.get("near"):
        near(s, d["near"])

    def update(t):
        if moving:
            moving(t)
        act(t)
    return update
