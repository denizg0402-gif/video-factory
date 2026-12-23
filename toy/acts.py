"""Scenes: every kind of moment has a little play (an act). An act builds what it needs and returns update(t); all times are
seconds from the start of the shot. The plan (toyplan.py, outside Blender) chooses the act, the words and the exact moments."""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import actor as A  # noqa: E402
import sets as S  # noqa: E402
import things as O  # noqa: E402
import toy as T  # noqa: E402

D = math.radians
INK = "#241f2b"
CAP = 0.80            # height of a capital letter (Anton) for size 1
LIVELY = {"happy": ["wave", "presenting", "thumbs_up", "point_up"], "excited": ["arms_up", "fists_up", "point_up", "wave"], "amazed": ["arms_up", "present_both", "hands_on_head"],
          "shocked": ["hands_on_head", "arms_up", "cover_eyes"], "worried": ["head_scratch", "shrug", "hands_on_head"], "angry": ["fists_up", "hands_on_hips", "point"],
          "sad": ["down", "head_scratch"], "smug": ["hands_on_hips", "thumbs_up", "thinking"], "thinking": ["thinking", "head_scratch"],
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
    dist, height, tz = {"wide": (6.1, 1.35, 1.35), "medium": (4.3, 1.55, 1.36), "close": (3.15, 1.62, 1.46), "low": (4.7, 0.55, 1.45), "high": (5.0, 3.2, 1.05)}[frame]
    dist, tz, height = d or dist, tz if z is None else z, height if up is None else up
    if not s.v:
        dist *= 0.80 if frame != "wide" else 0.86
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
    if s.sec > 1.7:
        a.mark(max(0.9, min(s.at if s.at > 0.8 else s.sec * 0.55, s.sec - 0.6)), pose=p2, emo=s.emo2, turn=(-tw * 0.7, 0, 3 if tw > 0 else -3), face=-tw * 0.4)
    gag, conf = s.d.get("gag"), None
    if gag == "jump" or s.emo2 == "excited":
        a.hop(s.at, 0.20).hop(s.at + 0.42, 0.12)
    if gag == "fall_over":
        a.mark(s.at, tip=88, emo="shocked", pose="arms_up", dur=0.42)
    if gag == "spin":
        a.mark(s.at, face=360, dur=0.6)
    men = crowd(s, s.d["extras"], emo=s.d.get("crowd_emo", "happy")) if s.d.get("extras") else []
    for k, m in enumerate(men):
        m.hop(0.4 + 0.31 * k, 0.07)
    if s.d.get("effect") == "confetti":
        conf = confetti()
    cam = camera(s)

    def update(t):
        a.update(t)
        for m in men:
            m.update(t)
        if conf:
            conf(t, max(0.0, s.at - 0.2))
        cam(t)
    return update


def loop(s):
    """The first shot of a Short and its last one: the same room, the same people, one clock. The last shot counts down to the
    second in which the first one begins, so a replay shows no seam."""
    end = s.d.get("ending")
    a = s.man()
    name = s.d.get("name")
    x = -0.50 if name else 0.0      # (both stay inside the picture)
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


def thing(s):
    """The thing that is named lands beside the speaker, or he lifts it over his head."""
    name, size = s.d["name"], min(1.12, s.d.get("size", 1.0))
    way = s.d.get("way", "drop")
    a = s.man()
    if way == "hold":
        a.mark(-1, pose="hold_up", emo=s.emo, y=0).mark(s.at, pose="hold_up", emo=s.emo2)
        a.hop(s.at, 0.14).hop(s.at + 0.45, 0.09)
        j = O.thing(name, 0.95)
        cam = camera(s, "medium", z=1.72, up=1.5, d=5.3)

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
        js = [first] + [O.copy(first) for _ in spots[1:]]
        rows = [T.lathe([(0.50, 0), (0.52, 0.02), (0.52, h), (0.50, h + 0.02)], stand, loc=(x, y, 0)) for (x, y), h in zip(spots, (0.10, 0.10, 0.75, 1.35, 1.35, 2.0))]
        tops = (0.12, 0.12, 0.77, 1.37, 1.37, 2.02)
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
    lines = [(top, fit(top, size, wide), s.accent)]
    word = str(d.get("suffix") or "").strip()
    if word and word != "%":
        lines.append((word, fit(word, size * 0.66, wide * 0.92), "#ffffff"))
    label = str(d.get("label") or "")
    if label:
        ws, rows = label.split(), [label]
        if len(label) > 15 and len(ws) > 1:
            cut = min(range(1, len(ws)), key=lambda k: abs(len(" ".join(ws[:k])) - len(" ".join(ws[k:]))))
            rows = [" ".join(ws[:cut]), " ".join(ws[cut:])]
        lines += [(r, fit(r, size * 0.40, wide * 0.95), "#ffffff") for r in rows]
    js, at_z = [], z
    for k, (txt, sz, col) in enumerate(lines):
        at_z -= sz * CAP / 2
        js.append((sign(txt, sz, col, loc=(0, y, at_z)), k))
        at_z -= sz * CAP / 2 + 0.09
    tail = "%" if d.get("suffix") == "%" else ""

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
    fig, low = _figure(s, 3.55, y=0.55)
    name, js, men = s.d.get("name"), [], []
    spots = [(-0.72, -0.55), (0.0, -0.65), (0.72, -0.55), (-0.98, 0.0), (-0.33, 0.05), (0.33, 0.05), (0.98, 0.0)]
    if s.d.get("people"):
        looks = s.d.get("crowd") or [s.d["main"]]
        for k, (x, y) in enumerate(spots):
            m = A.Actor(looks[k % len(looks)], f"n{k}", 30 + k, simple=True)
            m.mark(-1, pose=s.rnd.choice(LIVELY[s.emo2]), emo=s.emo2, x=x * 1.02, y=y, size=0.60)
            m.hop(s.at + 0.5 + 0.13 * k, 0.09)
            men.append((m, k))
    elif name:
        first = O.thing(name, 0.62)
        js = [(first if k == 0 else O.copy(first), xy) for k, xy in enumerate(spots)]
    else:
        a = s.man()
        a.mark(-1, pose="down", emo=s.emo, y=-0.45, size=0.86).mark(s.at, pose=s.pose(s.emo2), emo=s.emo2, turn=(0, -8, 0), gaze=(0, 0.7))
        a.hop(s.at + 0.1, 0.14)
        men.append((a, None))
    gone = s.d.get("low")
    cam = camera(s, "wide", z=1.62, up=1.5, d=6.0, y=0.0)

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
    fig, _z = _figure(s, 3.62, wide=2.2, size=1.0, y=0.75)
    cam = camera(s, "wide", x=0.05, z=1.70, up=1.30, d=6.4)

    def update(t):
        a.update(t)
        fig(t)
        for k, j in enumerate(js):
            x, y, z = 0.66 + 0.035 * math.sin(k * 2.1), -0.05 + 0.03 * math.cos(k * 1.7), 0.055 + k * 0.108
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
    j = T.joint("ring", (0, 0.55, 2.05))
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
    state = {"ob": None, "at": -1}
    txt = _count(s.d["value"], 1, s.d) + "%"
    num = sign(txt, fit(txt, 0.70, 0.96), "#ffffff", j, (0, -0.16, 0))
    lab = [sign(r, fit(r, 0.42, 2.1), "#ffffff", loc=(0, 0.3, 0.80 - 0.40 * k)) for k, r in enumerate(_rows(s.d.get("label", "")))]
    a = s.man()
    a.mark(-1, pose="down", emo=s.emo, x=-0.72, y=-0.7, size=0.55).mark(s.at, pose="point_up", emo=s.emo2, turn=(18, -14, 0), gaze=(0.6, 0.9))
    a.hop(s.at + 0.2, 0.1)
    cam = camera(s, "wide", z=1.62, up=1.55, d=5.9)

    def update(t):
        a.update(t)
        pop(j, t, s.at - 0.3, 0.45)
        j.rotation_euler.z = D(-16 + 16 * A.ease((t - s.at + 0.3) / 1.4))
        q = A.out((t - s.at) / 0.75)
        deg = round(max(1.0, 3.6 * v * q), 1)
        if deg != state["at"]:
            if state["ob"]:
                bpy.data.objects.remove(state["ob"], do_unlink=True)
            state["ob"], state["at"] = sector(0, deg, 0.54, 1.00, -0.17, 0.12, acc), deg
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
    steps = min(6, max(2, abs(to - frm)))
    ys = [round(frm + (to - frm) * k / steps) for k in range(steps + 1)]
    gap, way = 1.25, 1 if to >= frm else -1
    cols = [T.shade(s.colors[0], 0.9), T.shade(s.colors[0], 1.25)]
    for k, y in enumerate(ys):
        x = way * gap * (k - steps)
        last = k == steps
        h = 1.30 if last else 0.66
        T.block((1.30 if last else 0.98, 0.62, h), T.mat(s.d.get("hot", "#e4412f") if last else cols[k % 2], 0.45, coat=0.3), loc=(x * (1.0 if not last else 1), 0.35, h / 2), bevel=0.07)
        T.text3d(str(y), 0.74 if last else 0.50, T.mat("#ffffff", 0.4), loc=(x, 0.02, h * (0.42 if last and s.d.get("label") else 0.5)), deep=0.03)
    a = s.man()
    a.mark(-1, pose="arms_up", emo=s.emo, y=0.35, z=1.30, size=0.80).mark(max(0.75, s.at + 0.4), pose=s.pose(s.emo2), emo=s.emo2)
    a.hop(0.95, 0.12)
    if s.d.get("label"):
        T.text3d(s.d["label"], fit(s.d["label"], 0.34, 1.1), T.mat(s.accent, 0.4), loc=(0, 0.02, 1.02), deep=0.03)
    cam = camera(s, "wide", z=1.10, up=1.45, d=6.1, move="still")       # low enough: the captions stay under the year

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
        if len(rows) > 4:
            continue
        size = min([2.05 / max(0.01, width_of(" ".join(ws[k][0] for k in r), 1.0)) for r in rows] + [2.9 / len(rows) / (CAP * 1.22), 1.7])
        if best is None or size > best[0] * 1.03:
            best = (size, rows)
    size, rows = best
    star = max(range(len(ws)), key=lambda k: (len(ws[k][0].strip(".,!?")) - (4 if ws[k][0].strip(".,!?").endswith("LY") else 0), k))
    z = 1.78 + (len(rows) - 1) * size * CAP * 0.61
    js = []
    for r in rows:
        x = -width_of(" ".join(ws[k][0] for k in r), size) / 2
        for k in r:
            wd = width_of(ws[k][0], size)
            js.append((sign(ws[k][0], size, s.accent if k == star else "#ffffff", loc=(x + wd / 2, 0, z)), ws[k][1], z, k))
            x += wd + size * 0.20
        z -= size * CAP * 1.22
    cam = camera(s, "wide", z=1.62, up=1.5, d=5.9, move="orbit" if s.d.get("move") == "orbit" else "in")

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
    """Many people: customers, workers, fans. The speaker in front."""
    men = crowd(s, 8, y=0.75, emo=s.d.get("crowd_emo", s.emo2), wide=3.4)
    for k, m in enumerate(men):
        for q in range(4):
            m.hop(0.15 + 0.09 * (k % 5) + q * (0.62 + 0.05 * (k % 3)), 0.12 if s.emo2 in ("happy", "excited", "amazed", "angry") else 0.04)
    a = s.man()
    a.mark(-1, pose="down", emo=s.emo, y=-0.75, size=0.94).mark(s.at, pose=s.pose(s.emo2), emo=s.emo2, turn=(8, 0, 0))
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
    j = T.joint("paper", (0, 0.35, 1.92))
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
    a.mark(-1, pose="down", emo=s.emo, x=0.55, y=-0.9, size=0.62).mark(0.55, pose=s.pose(s.emo2), emo=s.emo2, turn=(-16, -14, 0), gaze=(-0.5, 0.9)).hop(0.6, 0.12)
    cam = camera(s, "wide", z=1.62, up=1.5, d=5.7)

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
    w = 1.9 / n
    for k, (name, v) in enumerate(pts):
        x = -0.95 + w * (k + 0.5)
        h = max(0.07, 1.75 * v / top)
        j = T.joint("bar", (x, 0.4, 0.0))
        T.block((w * 0.74, 0.55, 1.0), T.mat(cols[k % 4], 0.4, coat=0.4), j, (0, 0, 0.5), bevel=0.035)
        val = f"{s.d.get('prefix', '')}{v:,.{0 if v == int(v) else 1}f}{s.d.get('suffix', '')}"
        num = sign(val, fit(val, 0.50, w * 0.95), "#ffffff", loc=(x, 0.12, h + 0.28))
        lab = sign(name.upper()[:14], fit(name.upper()[:14], 0.34, w * 0.94), "#ffffff", loc=(x, -0.02, 0.16))
        js.append((j, num, lab, h, s.at + 0.28 * k))
    title = s.d.get("title")
    if title:
        sign(str(title).upper()[:22], fit(str(title).upper()[:22], 0.55, 2.15), s.accent, loc=(0, 0.6, 3.05))
    a = s.man()
    a.mark(-1, pose="down", emo=s.emo, x=0.0, y=-1.05, size=0.50).mark(s.at, pose="present_both", emo=s.emo2, turn=(0, -10, 0), gaze=(0, 0.8))
    cam = camera(s, "wide", z=1.50, up=1.6, d=5.8)

    def update(t):
        a.update(t)
        for j, num, lab, h, t0 in js:
            g = max(0.001, A.spring((t - t0) / 0.6)) if t > t0 else 0.001
            j.scale = (1, 1, h * g)
            num.location.z = h * g + 0.28
            pop(num, t, t0 + 0.1)
        cam(t)
    return update


def cover(s):
    """The still for the cover of a Short: a big face, the thing of the story, room for words in the upper half."""
    a = s.man()
    a.mark(-9, pose="hands_on_head" if s.emo == "shocked" else "present_both", emo=s.emo, x=-0.27 if s.d.get("name") else 0.0, turn=(8, 2, -3), gaze=(0.35, 0.25))
    a.voice, a.blinks = [0.9] * 50, []
    if s.d.get("name"):
        j = O.thing(s.d["name"], 0.74, loc=(0.47, -0.50, 0.44))
        j.rotation_euler = (0, D(9), D(-16))
    T.camera((0.02, -5.0, 1.62), (0.02, 0, 2.08), 50)
    bpy.context.scene.camera.data.dof.use_dof = False

    def update(t):
        a.update(0.9)
    return update


ACTS = {f.__name__: f for f in (talk, loop, thing, hero, number, money, share, year, words, two, desk, walk, group, news, bars, cover)}


def build(d, vertical=True):
    """Everything of one shot. Returns update(t)."""
    s = Shot(d, vertical)
    moving = S.build(d.get("place", "studio"), d.get("mood", "day"), d.get("set_seed", 1), s.colors, d.get("festive", False))
    act = ACTS.get(d["act"], talk)(s)

    def update(t):
        if moving:
            moving(t)
        act(t)
    return update
