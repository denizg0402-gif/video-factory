"""Acting: what a toy person does at second t. Everything is a plain function of time (no memory), because the pictures of one
shot are drawn on several machines and must fit together exactly.

An Actor has marks: at second 1.2 'hands_on_head', shocked, looking up right. Between marks it moves with ease and a little
overshoot; on top come breathing, blinking, gestures that follow the voice, steps while it walks.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import toy as T  # noqa: E402

D = math.radians
# (raise sideways, swing forward, bend, roll): roll +1 = the forearm goes on upwards, -1 = back to the body, 0 = to the viewer
REST = (15, 5, 14, 0.2)
POSES = {
    "down": (REST, REST),
    "wave": (REST, (128, 8, 26, 1)),
    "point": (REST, (80, 14, 6, 0)),
    "point_up": (REST, (150, 12, 8, 0.5)),
    "arms_up": ((146, 6, 10, 0.6), (146, 6, 10, 0.6)),
    "hands_on_head": ((150, 14, 14, 0.8), (150, 14, 14, 0.8)),
    "thinking": (REST, (24, 52, 118, -0.18)),
    "shrug": ((30, 22, 74, 0.72), (30, 22, 74, 0.72)),
    "hands_on_hips": ((52, -14, 92, -0.92), (52, -14, 92, -0.92)),
    "head_scratch": (REST, (148, 6, 24, 0.9)),
    "fists_up": ((66, 26, 100, 0.86), (66, 26, 100, 0.86)),
    "presenting": (REST, (52, 34, 58, 0.45)),
    "present_both": ((52, 30, 52, 0.5), (52, 30, 52, 0.5)),
    "thumbs_up": (REST, (30, 44, 88, 0.12)),
    "hold_up": ((153, 6, 6, 0.5), (153, 6, 6, 0.5)),
    "carry": ((22, 62, 30, -0.25), (22, 62, 30, -0.25)),
    "type": ((20, 44, 42, -0.3), (20, 44, 42, -0.3)),
    "shake": (REST, (12, 66, 10, 0)),
    "cover_eyes": ((92, 62, 96, 0.75), (92, 62, 96, 0.75)),
    # gestures for words (toyplan.SAYS)
    "point_you": (REST, (10, 80, 6, 0)),
    "wide": ((84, 14, 8, 0.3), (84, 14, 8, 0.3)),
    "tiny": ((20, 56, 58, -0.42), (20, 56, 58, -0.42)),
    "stop": (REST, (30, 74, 42, 0)),
    "no": (REST, (48, 42, 104, 0.35)),
    "heart": (REST, (20, 34, 116, -0.52)),
    "facepalm": (REST, (92, 62, 96, 0.75)),
    "flex": ((88, 4, 98, 1), (88, 4, 98, 1)),
    "clap": ((16, 56, 50, -0.45), (16, 56, 50, -0.45)),
    "belly": ((26, 26, 96, -0.7), (26, 26, 96, -0.7)),
    "eat": ((8, 68, 74, -0.06), (8, 68, 74, -0.06)),
    "hammer": (REST, (14, 112, 26, 0)),
}
# brows (angle: + worried, - angry; lift), eye size, lid, mouth curve (1 smile .. -1 frown), smallest opening, nod
MOODS = {
    "neutral": (2, 0.35, 1.00, 0.05, 0.55, 0.0, 0), "happy": (3, 0.65, 1.00, 0.02, 1.0, 0.0, -2), "excited": (5, 1.10, 1.08, 0.0, 1.15, 0.35, -5),
    "amazed": (7, 1.45, 1.20, 0.0, 1.0, 0.55, -6), "shocked": (9, 1.55, 1.24, 0.0, -0.8, 0.85, -4), "worried": (17, 0.75, 1.04, 0.06, -0.75, 0.0, 3),
    "angry": (-20, -0.25, 0.97, 0.16, -0.9, 0.0, 6), "sad": (20, 0.25, 0.95, 0.30, -1.0, 0.0, 12), "smug": (-7, 0.55, 0.98, 0.34, 1.05, 0.0, -3),
    "thinking": (-5, 0.70, 1.00, 0.10, 0.15, 0.0, -3),
}
GESTURE = {"excited": 1.5, "amazed": 1.3, "angry": 1.35, "shocked": 1.1, "happy": 1.0, "smug": 0.7, "neutral": 0.8, "worried": 0.7, "thinking": 0.5, "sad": 0.35}


def ease(q):
    q = min(1.0, max(0.0, q))
    return q * q * (3 - 2 * q)


def out(q):
    q = min(1.0, max(0.0, q))
    return 1 - (1 - q) ** 3


def spring(q):
    """0 -> 1 with one soft overshoot."""
    q = min(1.0, max(0.0, q))
    return 1 - math.exp(-5.5 * q) * math.cos(8 * q) * (1 - q) if q < 1 else 1.0


def mix(a, b, q):
    if isinstance(a, (tuple, list)):
        return tuple(mix(x, y, q) for x, y in zip(a, b))
    return a + (b - a) * q


BASE = {"pose": "down", "emo": "neutral", "turn": (0, 0, 0), "gaze": (0, 0), "x": 0.0, "y": 0.0, "z": 0.0, "face": 0.0, "lean": (0, 0), "size": 1.0, "tip": 0.0, "roll": 0.0}


class Actor:
    def __init__(self, look, name="p", seed=0, voice=None, fps=24, simple=False):
        """voice: loudness 0..1 per picture of the shot (None: this person is silent)."""
        self.p = T.Person(look, name=name, simple=simple)
        self.marks, self.walks, self.hops = [], [], []
        self.hits, self.fast = [], False        # seconds of hammer blows; running instead of walking
        self.voice, self.fps, self.seed = voice, fps, seed
        self.hush = False                       # closed lips: this person must not look as if the narrator's voice came out of the mouth
        rnd = random.Random(seed * 7 + 3)
        self.blinks, t = [], rnd.uniform(0.5, 2.2)
        while t < 40:
            self.blinks.append(t)
            t += rnd.uniform(1.6, 3.9)
        self.phase = rnd.uniform(0, 6.28)
        self.jitter = None

    def mark(self, t, **kw):
        """From second t on: pose, emo, turn (yaw, nod, tilt), gaze, x, y, z, face (body turned, degrees), lean, size; dur."""
        last = dict(self.marks[-1]) if self.marks else dict(BASE)
        last.pop("dur", None)
        last.update(kw, t=t)
        self.marks.append(last)
        return self

    def walk(self, t0, t1, x0, x1, y0=None, y1=None):
        self.walks.append((t0, t1, x0, x1, y0, y1))
        return self

    def hop(self, t, height=0.12, dur=0.34):
        self.hops.append((t, height, dur))
        return self

    def loud(self, t):
        if not self.voice:
            return 0.0
        k = int(t * self.fps)
        near = self.voice[max(0, k - 1):k + 2] if self.fps > 16 else self.voice[k:k + 1]
        return sum(near) / len(near) if near else 0.0

    def _at(self, t):
        ms = self.marks or [dict(BASE, t=0)]
        k = max([i for i, m in enumerate(ms) if m["t"] <= t] or [0])
        b, a = ms[k], ms[max(0, k - 1)]
        if k == 0:
            return a, b, 1.0
        return a, b, (t - b["t"]) / b.get("dur", 0.34)

    def update(self, t, heard=None):
        """heard: the second of the voice, when the acting runs on another clock."""
        p = self.p
        a, b, q = self._at(t)
        soft, bouncy = ease(q), spring(q)
        loud = self.loud(t if heard is None else heard)
        wave = lambda hz, ph=0.0: math.sin(2 * math.pi * hz * t + self.phase + ph)  # noqa: E731
        gain = mix(GESTURE[a["emo"]], GESTURE[b["emo"]], soft)
        # place
        x, y, z = (mix(a[k], b[k], soft) for k in "xyz")
        face = mix(a["face"], b["face"], soft)
        step = None
        for t0, t1, x0, x1, y0, y1 in self.walks:
            if t0 <= t < t1:
                u = (t - t0) / (t1 - t0)
                u = u + 0.06 * math.sin(math.pi * u)
                x = x0 + (x1 - x0) * u
                y = y if y0 is None else y0 + (y1 - y0) * u
                dist = abs(x1 - x0) + (abs(y1 - y0) if y0 is not None else 0)
                step = dist * u / 0.62 * math.pi
                face = 62 * (1 if x1 > x0 else -1) if abs(x1 - x0) > 0.3 else 0
                turn_in = min(1.0, (t1 - t) / 0.25)
                face *= ease(turn_in)
            elif t >= t1:
                x, y = (x1 if not any(m["t"] >= t1 and "x" in m and m["x"] != BASE["x"] for m in self.marks) else x), y if y1 is None else y1
        for t0, hgt, dur in self.hops:
            u = (t - t0) / dur
            if 0 < u < 1:
                z += math.sin(math.pi * u) * hgt
        z += abs(math.sin(step)) * (0.10 if self.fast else 0.045) if step is not None else 0
        z += 0.010 * max(0.0, wave(1.9)) * loud * gain
        p.root.location = (x, y, z)
        fall = min(1.0, max(0.0, q)) ** 2
        p.root.rotation_euler = (D(mix(a["tip"], b["tip"], fall)), D(mix(a["roll"], b["roll"], fall)), D(face))
        s = mix(a["size"], b["size"], bouncy)
        squash = 1.0
        for t0, hgt, dur in self.hops:
            u = (t - t0 - dur) / 0.16
            if 0 < u < 1:
                squash = 1 - 0.09 * math.sin(math.pi * u)
        p.root.scale = (s * (2 - squash) ** 0.5, s * (2 - squash) ** 0.5, s * squash)
        # arms
        pa, pb = POSES[a["pose"]], POSES[b["pose"]]
        for i in (0, 1):
            up, fwd, bend, roll = mix(pa[i], pb[i], bouncy)
            beat = (6 + 13 * loud) * gain * (1.0 if i == 1 else 0.6)
            if b["pose"] == "wave" and i == 1:
                up += 17 * math.sin(2 * math.pi * 2.1 * t) * min(1.0, max(0.0, q))
            elif b["pose"] == "type":
                fwd += 7 * math.sin(2 * math.pi * 5.2 * t + i * math.pi)
            elif b["pose"] in ("hold_up", "carry", "hands_on_hips", "thinking", "cover_eyes", "eat", "facepalm", "heart", "belly"):
                beat *= 0.25
            elif b["pose"] == "shake" and i == 1:
                fwd += 9 * math.sin(2 * math.pi * 2.4 * t)
            elif b["pose"] == "no" and i == 1:
                up += 13 * math.sin(2 * math.pi * 2.6 * t)
                beat = 0
            elif b["pose"] == "clap":
                up += 11 * math.sin(2 * math.pi * 3.1 * t)
                beat = 0
            elif b["pose"] == "hammer" and i == 1:
                soon = [h - t for h in self.hits if 0 <= h - t < 0.10]
                past = [t - h for h in self.hits if 0 <= t - h < 0.28]
                fwd -= 74 * (1 - soon[0] / 0.10) if soon else 74 * (1 - ease(past[0] / 0.28)) if past else 0
                beat = 0
            if step is not None:
                up, fwd, bend, roll = (14, 58 * math.sin(step + i * math.pi) + 12, 82, 0) if self.fast else (12, 34 * math.sin(step + i * math.pi), 24, 0)
                beat = 0
            sh, el, _hand = p.arms[i]
            side = -1 if i == 0 else 1
            sh.rotation_euler = (D(-fwd - beat * 0.35 * wave(1.15, i)), D(-side * (up + beat * 0.5 * wave(1.15, i * 1.3))), 0)
            bend += beat * 0.7 * wave(1.15, 0.8 + i)
            el.rotation_euler = (D(-bend) * (1 - abs(roll)), D(-side * bend) * roll, 0)
        # legs
        for i, hip in enumerate(p.legs):
            hip.rotation_euler = (D((-46 if self.fast else -30) * math.sin(step + i * math.pi)), 0, 0) if step is not None else (0, 0, 0)
        # body and head
        lean = mix(a["lean"], b["lean"], soft)
        breath = 1 + 0.010 * math.sin(2 * math.pi * 0.33 * t + self.phase)
        p.chest.rotation_euler = (D(lean[0] + 1.6 * loud * gain * wave(1.15)), D(lean[1] + 1.1 * wave(0.45)), 0)
        p.chest.scale = (breath, breath, 1)
        ma, mb = MOODS[a["emo"]], MOODS[b["emo"]]
        mood = mix(ma, mb, soft)
        yaw, nod, tilt = mix(a["turn"], b["turn"], soft)
        if b["pose"] == "no" and 0 < q:         # the head says no as well
            yaw += 15 * math.sin(2 * math.pi * 1.9 * (t - b["t"])) * math.exp(-0.9 * (t - b["t"]))
        p.head.rotation_euler = (D(nod + mood[6] + 3.2 * loud * wave(2.1)), D(tilt + 1.8 * wave(0.5, 1) + 2.0 * loud * wave(1.05)), D(yaw + 1.6 * wave(0.37, 2)))
        # face
        gx, gy = mix(a["gaze"], b["gaze"], out(q * 1.8))
        gx += 0.12 * math.sin(math.floor(t * 0.9 + self.phase) * 12.9)
        shut = max([1 - abs(t - bt) / 0.085 for bt in self.blinks if abs(t - bt) < 0.085] or [0.0])
        for e, pup, lid, line in p.eyes:
            e.scale = (mood[2], 1, mood[2])
            pup.location = (max(-1, min(1, gx)) * 0.026, -0.020, max(-1, min(1, gy)) * 0.032)
            c = max(mood[3], min(1.0, shut * 1.5))
            lid.scale = (0.082, 0.038, max(0.0001, 0.105 * (1.0 if c > 0.6 else 0.0)))
            line.location, line.scale = ((0, 0, 0), (1, 1, 1)) if c <= 0.6 else ((0, -0.022, 0.0), (1, 1, -0.32))   # closed: a small arc
            if c <= 0.6 and mood[3] > 0.08:   # half-closed: the lid ball is lifted so that it covers the upper part
                lid.scale = (0.0825, 0.0385, 0.105 * 0.62)
                lid.location = (0, 0.0, 0.105 * (1.0 - mood[3] * 0.9))
                line.location, line.scale = (0, -0.006, 0.105 * (0.42 - mood[3] * 0.9)), (1.0, 1, 0.55)
            else:
                lid.location = (0, 0, 0)
        odd = 6 if b["emo"] in ("smug", "thinking") else 0
        for s_, br in zip((-1, 1), p.brows):
            bx, by, bz = p._on(s_ * 0.38, 0.40, 0.012)
            br.location = (bx, by, bz + (mood[1] + (0.5 if odd and s_ > 0 else 0) + 0.25 * loud) * 0.05)
            br.rotation_euler = (0, D(s_ * mood[0]), s_ * 0.38)
        m = max(mood[5] * (0.6 + 0.4 * loud) if not self.voice or loud > 0.05 or b["emo"] in ("shocked", "amazed") else 0.0, loud * 1.05)
        if m > 0.10 and not self.hush:
            p.mouth.scale = (0.80 + 0.25 * min(1.0, m) + (0.10 if mood[4] > 0.8 else 0), 1, max(0.22, m))
            p.smile.scale = (0.001,) * 3
        else:
            p.mouth.scale = (0.001,) * 3
            c = mood[4]
            p.smile.scale = (0.95 + 0.12 * abs(c), 1, c if abs(c) > 0.12 else 0.12)
