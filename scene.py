"""Animated scene renderer: background (AI image or drawn in code) + talking puppet characters,
camera framings that change every few seconds, zoom punches, shakes and flashes."""
import math
import random
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import acting
import badge
import cutaway
import depth3d
import objects
import rig

FPS = 30
MOVE_SEC = 0.45  # camera move between framings (reference channels hold ~80% and move in bursts)
SHAKE_WORDS = ("crash", "collapse", "bankrupt", "fail", "disaster", "lost", "plunge", "fired", "scandal",
               "panic", "dead", "destroy", "sank", "sunk", "broke", "shut", "fell", "fall", "ruin")


# ---------------------------------------------------------------- backgrounds drawn in code (no AI needed)
def _grad(w, h, top, bottom):
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    a, b = np.array(top, np.float32), np.array(bottom, np.float32)
    arr = (a * (1 - t) + b * t).repeat(w, axis=1)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def drawn_background(theme, w, h, seed=0):
    """3D-looking set drawn in code (stage3d). The old flat drawings stay as a fallback."""
    try:
        import stage3d
        return stage3d.make(theme, w, h, seed)
    except Exception as e:  # noqa: BLE001
        print("3D set failed, flat background used:", e)
        return drawn_background_flat(theme, w, h, seed)


def drawn_background_flat(theme, w, h, seed=0):
    rnd = random.Random(seed)
    if theme == "city":
        img = _grad(w, h, (255, 170, 110), (120, 80, 140))
        d = ImageDraw.Draw(img)
        d.ellipse((w * 0.62, h * 0.12, w * 0.78, h * 0.12 + w * 0.16), fill=(255, 225, 150))
        for layer, col in enumerate([(90, 60, 110), (60, 40, 80)]):
            x = -20
            while x < w:
                bw = rnd.randint(int(w * 0.05), int(w * 0.11))
                bh = rnd.randint(int(h * (0.25 + 0.1 * layer)), int(h * (0.55 + 0.1 * layer)))
                d.rectangle((x, h * 0.88 - bh, x + bw, h), fill=col, outline=(30, 20, 40), width=4)
                for wy in range(int(h * 0.88 - bh + 20), int(h * 0.85), 34):
                    for wx in range(x + 10, x + bw - 14, 24):
                        if rnd.random() < 0.45:
                            d.rectangle((wx, wy, wx + 10, wy + 14), fill=(255, 214, 120))
                x += bw + rnd.randint(4, 18)
        d.rectangle((0, h * 0.88, w, h), fill=(70, 60, 70))
    elif theme == "office":
        img = _grad(w, h, (236, 214, 178), (214, 186, 146))
        d = ImageDraw.Draw(img)
        wx0, wy0, wx1, wy1 = w * 0.08, h * 0.12, w * 0.46, h * 0.58
        d.rectangle((wx0, wy0, wx1, wy1), fill=(140, 200, 235), outline=(60, 45, 40), width=10)
        x = wx0 + 6
        while x < wx1 - 10:
            bw = rnd.randint(30, 70)
            d.rectangle((x, wy1 - rnd.randint(60, int((wy1 - wy0) * 0.8)), min(x + bw, wx1 - 6), wy1 - 5),
                        fill=(90, 120, 150))
            x += bw + 6
        d.line(((wx0 + wx1) / 2, wy0, (wx0 + wx1) / 2, wy1), fill=(60, 45, 40), width=8)
        d.rectangle((w * 0.62, h * 0.18, w * 0.84, h * 0.42), fill=(255, 250, 240), outline=(60, 45, 40), width=8)
        pts = [(w * 0.64, h * 0.38), (w * 0.69, h * 0.33), (w * 0.73, h * 0.35), (w * 0.78, h * 0.26),
               (w * 0.82, h * 0.22)]
        d.line(pts, fill=(220, 70, 50), width=8)
        d.rectangle((0, h * 0.78, w, h), fill=(120, 80, 55))
        d.rectangle((0, h * 0.78, w, h * 0.8), fill=(90, 60, 40))
    elif theme == "stage":
        img = _grad(w, h, (40, 30, 60), (15, 10, 25))
        d = ImageDraw.Draw(img)
        for k in range(14):
            a = -math.pi / 2 + (k - 7) * 0.22
            d.polygon([(w / 2, h * 0.05), (w / 2 + math.cos(a - 0.06) * w, h * 0.05 + math.sin(a - 0.06) * w * -1),
                       (w / 2 + math.cos(a + 0.06) * w, h * 0.05 + math.sin(a + 0.06) * w * -1)],
                      fill=(70, 50, 100) if k % 2 else (55, 40, 85))
        d.ellipse((w * 0.2, h * 0.72, w * 0.8, h * 1.05), fill=(255, 230, 160))
        img = img.filter(ImageFilter.GaussianBlur(2))
    elif theme == "money":
        img = _grad(w, h, (40, 90, 70), (20, 50, 40))
        d = ImageDraw.Draw(img)
        for _ in range(26):
            x, y = rnd.randint(0, w), rnd.randint(0, h)
            sz = rnd.randint(int(h * 0.05), int(h * 0.1))
            d.rounded_rectangle((x, y, x + sz * 2, y + sz), radius=8, fill=(120, 190, 120), outline=(30, 70, 40),
                                width=4)
            d.ellipse((x + sz * 0.7, y + sz * 0.2, x + sz * 1.3, y + sz * 0.8), outline=(30, 70, 40), width=4)
        d.rectangle((0, h * 0.85, w, h), fill=(30, 60, 45))
    elif theme == "store":
        img = _grad(w, h, (250, 236, 210), (236, 214, 180))
        d = ImageDraw.Draw(img)
        cols = [(230, 72, 51), (36, 123, 160), (242, 177, 52), (91, 170, 98), (142, 84, 170)]
        for row in range(4):
            y = h * (0.14 + row * 0.16)
            d.rectangle((0, y + h * 0.12, w, y + h * 0.135), fill=(150, 100, 60), outline=(60, 40, 30), width=4)
            x = rnd.randint(0, 30)
            while x < w:
                bw, bh = rnd.randint(int(w * 0.025), int(w * 0.05)), rnd.randint(int(h * 0.06), int(h * 0.11))
                d.rounded_rectangle((x, y + h * 0.12 - bh, x + bw, y + h * 0.12), radius=6,
                                    fill=rnd.choice(cols), outline=(40, 30, 30), width=3)
                x += bw + rnd.randint(3, 12)
        d.rectangle((0, h * 0.8, w, h), fill=(200, 170, 130))
        for k in range(0, w, int(w * 0.08)):
            d.line((k, h * 0.8, k - w * 0.05, h), fill=(180, 150, 110), width=3)
    elif theme == "factory":
        img = _grad(w, h, (170, 190, 205), (120, 140, 160))
        d = ImageDraw.Draw(img)
        for k in range(5):
            x = w * (0.05 + k * 0.2)
            d.rectangle((x, h * 0.18, x + w * 0.12, h * 0.6), fill=(95, 110, 130), outline=(40, 45, 55), width=5)
            d.ellipse((x + w * 0.03, h * 0.25, x + w * 0.09, h * 0.25 + w * 0.06), fill=(240, 200, 80),
                      outline=(40, 45, 55), width=4)
        d.rectangle((0, h * 0.62, w, h * 0.7), fill=(70, 75, 85), outline=(30, 30, 35), width=5)
        for x in range(0, w, int(w * 0.07)):
            d.rounded_rectangle((x + 10, h * 0.56, x + w * 0.05, h * 0.62), radius=6, fill=(200, 120, 60),
                                outline=(40, 30, 30), width=3)
        d.rectangle((0, h * 0.8, w, h), fill=(90, 95, 105))
    elif theme == "tech":
        img = _grad(w, h, (30, 40, 70), (15, 20, 40))
        d = ImageDraw.Draw(img)
        for k in range(6):
            x, y = w * (0.04 + (k % 3) * 0.32), h * (0.1 + (k // 3) * 0.3)
            d.rounded_rectangle((x, y, x + w * 0.26, y + h * 0.24), radius=14, fill=(40, 120, 180),
                                outline=(10, 15, 30), width=6)
            pts = [(x + w * 0.02 + i * w * 0.04, y + h * (0.2 - rnd.random() * 0.15)) for i in range(6)]
            d.line(pts, fill=(120, 240, 200), width=5)
        d.rectangle((0, h * 0.8, w, h), fill=(25, 30, 50))
    elif theme == "street":
        img = _grad(w, h, (140, 200, 240), (200, 230, 250))
        d = ImageDraw.Draw(img)
        x = 0
        cols = [(230, 120, 90), (240, 200, 120), (130, 170, 210), (160, 200, 140), (210, 150, 190)]
        while x < w:
            bw = rnd.randint(int(w * 0.12), int(w * 0.2))
            bh = rnd.randint(int(h * 0.35), int(h * 0.6))
            d.rectangle((x, h * 0.78 - bh, x + bw, h * 0.78), fill=rnd.choice(cols), outline=(50, 40, 40), width=5)
            d.rectangle((x + bw * 0.2, h * 0.78 - bh * 0.35, x + bw * 0.8, h * 0.78), fill=(250, 240, 220),
                        outline=(50, 40, 40), width=4)
            d.polygon([(x + bw * 0.1, h * 0.78 - bh * 0.38), (x + bw * 0.9, h * 0.78 - bh * 0.38),
                       (x + bw, h * 0.78 - bh * 0.3), (x, h * 0.78 - bh * 0.3)], fill=rnd.choice(cols),
                      outline=(50, 40, 40))
            x += bw
        d.rectangle((0, h * 0.78, w, h), fill=(120, 120, 130))
        d.rectangle((0, h * 0.78, w, h * 0.81), fill=(200, 200, 205))
    else:  # warm studio with rays
        img = _grad(w, h, (255, 196, 120), (232, 120, 80))
        d = ImageDraw.Draw(img)
        cx, cy = w * 0.5, h * 0.45
        for k in range(18):
            a0 = k * 2 * math.pi / 18
            d.polygon([(cx, cy), (cx + math.cos(a0) * w, cy + math.sin(a0) * w),
                       (cx + math.cos(a0 + 0.17) * w, cy + math.sin(a0 + 0.17) * w)], fill=(255, 210, 140))
        d.rectangle((0, h * 0.84, w, h), fill=(170, 90, 60))
    return img


THEMES = ["office", "city", "store", "factory", "tech", "street", "stage", "money", "studio", "court", "garage",
          "restaurant"]


def theme_for(text, fallback_seed=None):
    """Picks a drawn background that matches the place description."""
    t = (text or "").lower()
    for theme, words in (("court", ("court", "judge", "lawsuit", "trial", "jury", "legal", "lawyer", "senate",
                                    "hearing", "congress")),
                         ("garage", ("garage", "basement", "dorm", "bedroom startup", "workshop")),
                         ("restaurant", ("restaurant", "diner", "kitchen", "burger", "pizza", "fast food", "cafe",
                                         "coffee shop", "bar ")),
                         ("factory", ("factory", "warehouse", "plant", "assembly", "supply")),
                         ("store", ("store", "shop", "shelf", "shelves", "supermarket", "mall", "coffee",
                                    "retail", "aisle")),
                         ("tech", ("lab", "computer", "server", "screen", "code", "software", "app", "data",
                                   "digital", "online", "website", "tech")),
                         ("office", ("office", "boardroom", "meeting", "desk", "headquarters", "conference")),
                         ("stage", ("launch", "stage", "event", "keynote", "crowd", "arena", "stadium", "spotlight")),
                         ("street", ("street", "town", "neighborhood", "sidewalk", "road")),
                         ("city", ("city", "skyline", "skyscraper", "world", "global", "night")),
                         ("money", ("vault", "cash", "bank", "money pile", "pile of money"))):
        if any(wd in t for wd in words):
            return theme
    if fallback_seed is not None:
        return random.Random(fallback_seed).choice(THEMES)
    return "studio"


# ---------------------------------------------------------------- shot planning
CUT_SNAP = 0.9      # a camera cut may move this far to land on a pause in the voice
MIN_SHOT = 1.2      # no shot shorter than this after snapping


def cut_points(words, sec):
    """Natural places for a camera cut: the start of a word after a sentence/clause end or after a short
    pause. Cutting there (like an editor cuts on the voice) feels intentional; cutting mid-phrase feels random."""
    out = []
    for k in range(1, len(words)):
        prev, (_tok, s, _e) = words[k - 1], words[k]
        if not 0 < s < sec:
            continue
        if str(prev[0]).rstrip()[-1:] in ".!?,;:" or s - prev[2] >= 0.12:
            out.append(round(s - 0.03, 3))  # a hair before the word, so the new picture leads the voice
    return out


def snap_cuts(bounds, cuts, sec):
    """Moves each inner cut to the nearest natural cut point within CUT_SNAP seconds, keeping order and
    every shot at least MIN_SHOT long. bounds: inner cut times (sorted)."""
    out, lo = [], 0.0
    for k, b in enumerate(bounds):
        hi = (bounds[k + 1] if k + 1 < len(bounds) else sec) - MIN_SHOT
        near = [c for c in cuts if abs(c - b) <= CUT_SNAP and lo + MIN_SHOT <= c <= hi]
        nb = min(near, key=lambda c: abs(c - b)) if near else b
        out.append(nb)
        lo = nb
    return out


def plan_shots(sec, shot_len, has_char, rnd, first_wide=False, first=None, cuts=()):
    """Splits a scene into shots with different framings (a new 'camera angle' every few seconds).
    cuts: natural cut points from the voice (cut_points); the shot changes snap to them."""
    n = max(1, int(round(sec / shot_len)))
    frames = ["wide", "medium", "close"] if has_char else ["wide", "left", "right"]
    bounds = [k * sec / n for k in range(1, n)]
    if cuts:
        bounds = snap_cuts(bounds, cuts, sec)
    edges = [0.0] + bounds + [sec]
    shots, last = [], None
    for k in range(n):
        opts = [f for f in frames if f != last]
        if k == 0 and first:
            f = first
        else:
            f = "wide" if k == 0 and (first_wide or rnd.random() < 0.5) else rnd.choice(opts)
        shots.append((edges[k], edges[k + 1], f))
        last = f
    return shots


CREEP = 0.03       # zoom per second while a shot holds (the top channels never sit dead still: ~0.1 %/frame)
CREEP_MAX = 0.10


def _camera(framing, w, h, char_box, p, held=None):
    """Returns (zoom, centre_x, centre_y) in world pixels; p = 0..1 progress inside the shot, held = seconds
    since the shot began (every hold creeps in slowly; moves still come in short bursts)."""
    cx0, cy_head, cy_body = char_box
    drift = 1 + (min(CREEP_MAX, CREEP * held) if held is not None else 0.02 * p)

    def headroom(z, cy):
        # never cut the top of the head (or the hat): its top stays >= 7 % below the frame edge, even after
        # a zoom punch (+12 %) - cropped heads were the most common framing flaw in the dry runs
        head_top = cy_head - 1.38 * (cy_body - cy_head)
        return min(cy, head_top + (h / (z * 1.12)) * 0.43)
    if framing == "medium" and cx0 is not None:
        return 1.35 * drift, cx0, headroom(1.35 * drift, cy_body)
    if framing == "close" and cx0 is not None:
        return 1.85 * drift, cx0, headroom(1.85 * drift, cy_head + h * 0.02)
    if framing == "deadpan" and cx0 is not None:  # dead still, a little tighter than a close-up
        return 2.0, cx0, headroom(2.0, cy_head + h * 0.03)
    if framing == "left":
        return 1.25 * drift, w * (0.42 - 0.04 * p), h * 0.5
    if framing == "right":
        return 1.25 * drift, w * (0.58 + 0.04 * p), h * 0.5
    return 1.05 * drift, w * 0.5 + w * 0.02 * (p - 0.5), h * 0.5


# ---------------------------------------------------------------- the cameraman (moves through the 3D set)
MOVES = ("orbit", "truck", "crane", "dolly_in", "dolly_out")


def plan_moves(shots, rnd, reveal=False):
    """One camera move per shot, never the same twice in a row; the side it goes to alternates. reveal: the
    first look at a new place flies in, like an establishing shot."""
    out, last, side = [], None, rnd.choice((-1, 1))
    for k, (_a, _b, framing) in enumerate(shots):
        if framing == "deadpan":
            out.append(("still", side))
            continue
        if k == 0 and reveal:
            mv = "reveal"
        else:
            pool = [m for m in MOVES if m != last and not (framing == "close" and m in ("crane", "truck"))]
            mv = rnd.choice(pool)
        side = -side
        out.append((mv, side))
        last = mv
    return out


def camera_path(move, p, held, w, h):
    """(sideways, up/down, drive-in, turn) of the camera at progress p (0..1) of a shot, `held` seconds in.
    Moves speed up and slow down softly and never stop completely, like a hand on a real camera."""
    kind, side = move
    e = 0.45 * p + 0.55 * p * p * (3 - 2 * p)
    dx = dy = push = yaw = 0.0
    if kind == "orbit":        # walks around the subject: the room slides behind them
        dx, yaw = side * w * 0.07 * (2 * e - 1), side * (2 * e - 1)
    elif kind == "truck":      # walks along
        dx, dy = side * w * 0.09 * (2 * e - 1), -h * 0.012
    elif kind == "crane":      # rises or sinks
        dy, dx = side * h * 0.065 * (1 - 2 * e), side * w * 0.02 * e
    elif kind == "dolly_in":   # drives in
        push, dx = 0.06 + 0.26 * e, side * w * 0.025 * e
    elif kind == "dolly_out":
        push, dx = 0.30 - 0.26 * e, -side * w * 0.025 * e
    elif kind == "reveal":     # flies into a new place, then settles into a slow drift
        q = 1 - (1 - min(1.0, held / 1.9)) ** 3
        dx = side * w * (0.095 * (1 - q) - 0.035 * e)
        dy, push, yaw = -h * 0.04 * (1 - q), -0.10 + 0.26 * q + 0.05 * e, side * (1 - q)
    if kind != "still":        # a breath of hand-held life
        dx += w * 0.0028 * (math.sin(held * 1.9) + 0.6 * math.sin(held * 3.3 + 1))
        dy += h * 0.0030 * (math.sin(held * 1.5 + 2) + 0.5 * math.sin(held * 2.9))
    return dx, dy, push, yaw


# ---------------------------------------------------------------- rendering
def render_scene(out, w, h, sec, bg, cast, voice=None, sr=44100, events=(), shot_len=4.5, seed=0,
                 punch_times=(), shake_times=(), flash_at_start=False, crf=16, flash=None, whip=False,
                 prop=None, effect=None, extras=(), first_framing=None, gag=None, gag_at=None,
                 foreground=None, beat=0.0, cuts=(), pops=(), inserts=(), badge_at=None):
    """pops: [(seconds, object name)] things that appear on screen when the narrator names them (objects.py).
    inserts: [(from, to, item)] full-screen inserts (cutaway.py). badge_at: when the channel's name plate slides in (badge.py).
    bg: PIL RGB image (any size); cast: list of dicts {puppet, emotion, pose, x (0..1), talks,
    walk=(x_from, x_to, t_from, t_to) optional}. voice: mono samples of the narration (drives the mouth).
    prop: name from props.PROPS shown next to the main character; effect: money_rain/confetti/sparkles;
    extras: list of small background Puppets (a crowd/staff) that idle behind the main characters."""
    import props as props_mod
    rnd = random.Random(seed)
    frames = max(2, int(round(sec * FPS)))
    horizon = float(bg.info.get("horizon", 0.45)) if hasattr(bg, "info") else 0.45
    world = bg.convert("RGB").resize((w, h), Image.LANCZOS) if bg.size != (w, h) else bg.convert("RGB")
    world_soft = world.filter(ImageFilter.GaussianBlur(3))  # depth of field for medium / close shots
    light = scene_light(world)
    set3d = None
    if depth3d.available():
        try:
            set3d = depth3d.Set3D(world, horizon, drawn=bool(getattr(bg, "info", {}).get("horizon")))
        except Exception as e:  # noqa: BLE001
            print("3D camera not used for this scene:", str(e)[:100])
    mouths = rig.mouth_levels(voice, sr, FPS, frames) if voice is not None and len(voice) else [0] * frames
    walking_start = any(c.get("walk") for c in cast)
    beat = beat if (cast and 0 < beat < sec * 0.5) else 0.0
    shots = plan_shots(sec - beat, shot_len, bool(cast), rnd, first_wide=flash_at_start or walking_start,
                       first=None if walking_start else first_framing, cuts=cuts)
    if gag == "fall_over" and gag_at is not None:  # who falls down is on the floor: only a wide shot shows it (23 Dec)
        shots = [(a, b, "wide" if a < gag_at + 2.0 and b > gag_at - 0.05 else f) for a, b, f in shots]
    if beat:  # comedy timing: after the punchline, a hard cut to a deadpan close-up and a moment of silence
        shots.append((sec - beat, sec, "deadpan"))
    moves = plan_moves(shots, random.Random(seed * 31 + 5), reveal=whip or bool(flash_at_start))
    vertical = h > w
    # character placement in world pixels
    placed = []
    for c in cast:
        size = h * (0.66 if vertical else 0.92)  # reference Shorts: main character >= half the frame height
        feet_y = h * (0.9 if vertical else 1.0)
        placed.append((c, c.get("x", 0.68 if not vertical else 0.5) * w, feet_y, size))
    main = placed[0] if placed else None
    prop_img = None
    if prop and main:
        psz = h * (0.22 if vertical else 0.3)
        prop_img = props_mod.draw_prop(prop, psz)
        prop_shadow = Image.new("RGBA", (int(psz), int(psz * 0.12)), (0, 0, 0, 0))
        ImageDraw.Draw(prop_shadow).ellipse((psz * 0.1, 0, psz * 0.9, psz * 0.12), fill=(0, 0, 0, 80))
        side = -1 if (main[1] > w * 0.5 or vertical) else 1
        prop_x = main[1] + side * w * (0.2 if vertical else 0.16)
        if len(placed) > 1:
            prop_x = (main[1] + placed[1][1]) / 2
    parts_fx = props_mod.Particles(effect, w, h, seed) if effect else None
    dust = props_mod.Particles("dust", w, h, seed + 7) if not effect else None  # the air is never dead still
    crowd = []
    for k, pup in enumerate(extras):
        # background people stand on the side away from the main character, a bit further back
        left = not main or main[1] > w * 0.5
        span = (0.06, 0.42) if left else (0.58, 0.94)
        cxw = w * (span[0] + (span[1] - span[0]) * (k + 0.5) / max(1, len(extras)))
        crowd.append((pup, cxw, h * (0.80 if not vertical else 0.72), h * (0.46 if not vertical else 0.3),
                      rnd.choice(acting.crowd_moods(cast[0]["emotion"] if cast else "neutral"))))
    # each shot gets its own pose, so the character keeps 'acting' through the scene
    shot_poses = []
    for k, shot in enumerate(shots):
        if shot[2] == "deadpan":
            shot_poses.append(["down" for _ in cast])  # arms down, staring at the viewer
        else:
            shot_poses.append([c["pose"] if k == 0 else rig.pick_pose(c["emotion"], rnd) for c in cast])
    char_box = ((main[1], main[2] - main[3] * 0.667, main[2] - main[3] * 0.45) if main else (None, None, None))
    char_box_live = {}
    pop_h = h * (0.195 if vertical else 0.40)
    pop_xy, pop_side = {}, {}
    gag_t = gag_at if gag_at is not None else sec * 0.45
    fg = foreground_sprite(foreground, w, h, seed) if foreground else None
    fg_side = (1 if (not main or main[1] < w * 0.5) else -1) if fg is not None else 0
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-frames:v", str(frames),
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p",
                             str(out)], stdin=subprocess.PIPE)
    try:
        for fi in range(frames):
            t = fi / FPS
            ins = cutaway.at(inserts, t) if inserts else None
            if ins:  # the number / the thing / the year fills the screen; the speaker looks in from the corner
                c0 = cast[0] if cast else None
                frame = cutaway.frame(w, h, ins[2], t - ins[0], ins[1] - ins[0], c0["puppet"] if c0 else None,
                                      c0["emotion"] if c0 else "neutral", mouths[fi] if c0 and c0.get("talks", True) else 0,
                                      clock=t)
                sw = cutaway.swipe_at(inserts, t, sec)
                proc.stdin.write((cutaway.wipe(frame, *sw) if sw else frame).tobytes())
                continue
            s_idx = next((k for k, s in enumerate(shots) if s[0] <= t < s[1]), len(shots) - 1)
            s0, s1, framing = shots[s_idx]
            p = (t - s0) / max(0.01, s1 - s0)
            z, cx, cy = _camera(framing, w, h, char_box, p, held=t - s0)
            if s_idx > 0 and t - s0 < MOVE_SEC and framing != "deadpan":
                # instead of a hard cut, the camera glides to the new framing in a quick ease-out burst
                ps0, ps1, pframing = shots[s_idx - 1]
                pz, pcx, pcy = _camera(pframing, w, h, char_box, 1.0, held=ps1 - ps0)
                q = 1 - (1 - (t - s0) / MOVE_SEC) ** 3
                z, cx, cy = pz + (z - pz) * q, pcx + (cx - pcx) * q, pcy + (cy - pcy) * q
            for pt in punch_times:  # quick zoom punch on big numbers
                dt = t - pt
                if 0 <= dt < 0.45:
                    z *= 1 + 0.12 * math.sin(math.pi * min(1, dt / 0.45)) * (1 - dt / 0.6)
            ox = oy = 0.0
            for st in shake_times:  # camera shake on dramatic words
                dt = t - st
                if 0 <= dt < 0.3:  # a hit: the offset flips every frame and is gone in ~8 frames
                    amp = 12 * (1 - dt / 0.3)
                    flip = 1 if int(dt * FPS) % 2 == 0 else -1
                    ox += amp * flip
                    oy += amp * 0.4 * -flip
            vw, vh = w / z, h / z
            x0 = min(max(0, cx - vw / 2 + ox / z), w - vw)
            y0 = min(max(0, cy - vh / 2 + oy / z), h - vh)
            mx = my = push = yaw = 0.0
            if set3d is not None:
                mx, my, push, yaw = camera_path(moves[s_idx], p, t - s0, w, h)
                if s_idx > 0 and t - s0 < MOVE_SEC and framing != "deadpan":  # flows on from the last move
                    qs0, qs1, _f = shots[s_idx - 1]
                    old = camera_path(moves[s_idx - 1], 1.0, qs1 - qs0, w, h)
                    q = 1 - (1 - (t - s0) / MOVE_SEC) ** 3
                    mx, my, push, yaw = (a + (b - a) * q for a, b in zip(old, (mx, my, push, yaw)))
                mx += (x0 + vw / 2 - w / 2) * 0.55
                my += (y0 + vh / 2 - h / 2) * 0.30
                push += (z - 1) * 0.30
                try:
                    frame = Image.fromarray(set3d.shot(x0, y0, z, mx, my, push, yaw,
                                                       soft=framing in ("medium", "close", "deadpan") and bool(placed)))
                except Exception as e:  # noqa: BLE001
                    print("3D camera stopped, flat camera used:", str(e)[:100])
                    set3d = None
            # parallax: the background moves a little less than the characters -> depth
            bx0 = min(max(0, w / 2 + (x0 + vw / 2 - w / 2) * 0.82 - vw / 2), w - vw)
            src = world_soft if (framing in ("medium", "close") and placed) else world
            # 2.5D camera: when the camera sits left/right of centre, the floor (near) shifts more than the
            # back wall at the horizon and the ceiling shifts the other way -> the room reads as real 3D
            off = (x0 + vw / 2 - w / 2)
            shear = off * 0.45 / h
            hy = (horizon * h - y0) * z            # horizon in output pixels
            reach = max(hy, h - hy) * vw / w
            room_l, room_r = bx0, w - (bx0 + vw)
            if abs(shear) * reach > 0:
                lim = (room_r if shear > 0 else room_l) / reach
                shear = max(-lim, min(lim, shear))
                lim2 = (room_l if shear > 0 else room_r) / reach
                shear = max(-lim2, min(lim2, shear))
            a_, e_ = vw / w, vh / h
            if set3d is None:
                frame = src.transform((w, h), Image.AFFINE,
                                      (a_, shear * a_, bx0 - shear * a_ * hy, 0, e_, y0), Image.BILINEAR)
            emph = any(0 <= t - pt < 0.7 for pt in punch_times) or any(0 <= t - st < 0.9 for st in shake_times)

            def paste_world(spr_, wx_, wy_, size_, ref_h=None, lit=False):
                scale_ = z * size_ / (ref_h or spr_.size[1])
                sw_, sh_ = max(1, int(spr_.size[0] * scale_)), max(1, int(spr_.size[1] * scale_))
                sx_, sy_ = int((wx_ - x0) * z - sw_ / 2), int((wy_ - y0) * z - sh_)
                if sx_ > w or sy_ > h or sx_ + sw_ < 0 or sy_ + sh_ < 0:
                    return
                if set3d is not None:
                    depth3d.paste_sprite(frame, spr_, (wx_ - x0) * z - spr_.size[0] * scale_ / 2,
                                         (wy_ - y0) * z - spr_.size[1] * scale_, scale_, light if lit else None)
                    return
                spr2_ = spr_.resize((sw_, sh_), Image.BILINEAR) if (sw_, sh_) != spr_.size else spr_
                if lit and light is not None:
                    spr2_ = apply_light(spr2_, light)
                frame.paste(spr2_, (sx_, sy_), spr2_)

            cdx, cdy = depth3d.shift_at(0.42, mx, my) if set3d is not None else (0.0, 0.0)
            for k, (pup, cxw, fyw, csz, emo_c) in enumerate(crowd):  # background people, glued to the 3D set
                cxw, fyw = cxw + cdx, fyw + cdy
                paste_world(pup.act(t + k, emo_c, "down", 0, pup.blink_at(t + k)), cxw, fyw, csz, lit=True)
            if prop_img is not None:
                bob = math.sin(t * 2.2) * h * 0.006
                paste_world(prop_shadow, prop_x, main[2] - h * 0.005, prop_shadow.size[1])
                paste_world(prop_img, prop_x, main[2] - h * 0.02 + bob, prop_img.size[1], lit=True)
            for k, (c, wx, wy, size) in enumerate(placed):
                pup = c["puppet"]
                talking = c.get("talks", k == 0)
                m = mouths[fi] if talking else 0
                emo = c["emotion"]
                if emo == "excited" and (t + k) % 4.4 > 1.5:
                    emo = "happy"   # laughing with shut eyes comes in bursts; a whole scene of it looked asleep (23 Dec)
                if emph and k == 0 and emo not in ("shocked", "excited"):
                    emo = "shocked" if any(0 <= t - st < 0.9 for st in shake_times) else "excited"
                walk = c.get("walk")
                walking = False
                facing = None
                if walk:
                    xa, xb, ta, tb = walk
                    p_ = min(1.0, max(0.0, (t - ta) / max(0.01, tb - ta)))
                    wx = (xa + (xb - xa) * (1 - (1 - p_) ** 2)) * w  # ease out: slows down on arrival
                    walking = ta <= t < tb
                    facing = 1 if xb >= xa else -1
                    if walking:
                        char_box_live[k] = wx
                spr = pup.act(t + k * 0.37, emo, shot_poses[s_idx][k], m, pup.blink_at(t), walking=walking,
                              facing=facing, px=z * size)
                ref_h = None
                if gag and k == 0:
                    ref_h = spr.size[1]
                    wy_rest = wy
                    spr, wx, wy = apply_gag(spr, gag, t - gag_t, wx, wy, size,
                                            dirn=-1 if wx > w * 0.55 else 1, max_ang=50 if vertical else 80)
                    if wy < wy_rest:  # a jump never lifts the head out of the frame (17 Dec: hat and eyes cut off)
                        wy = jump_headroom(spr, ref_h, wy, wy_rest, y0, z, size, h)
                paste_world(spr, wx, wy, size, ref_h, lit=True)
            if fg is not None and framing != "close":
                # foreground object close to the camera: blurred, moves MORE than everything else (depth)
                fx_ = (w * (0.5 + fg_side * 0.5)) - (x0 + vw / 2 - w / 2) * z * 1.5 + fg_side * fg.size[0] * 0.05
                fx_ -= mx * 0.9
                fy_ = h - fg.size[1] + (z - 1.05) * h * 0.25
                frame.paste(fg, (int(fx_ - fg.size[0] / 2), int(fy_)), fg)
            if dust is not None:
                dust.draw(frame, t)
            if parts_fx is not None:
                parts_fx.draw(frame, t)
            for k, (pt, pname) in enumerate(pops):  # the thing the narrator names, exactly when it is named
                stay = min(objects.POP_SEC, (pops[k + 1][0] - pt) if k + 1 < len(pops) else 9)
                sc_ = objects.scale_at(t - pt, stay)
                if sc_ <= 0.02:
                    continue
                art = objects.draw(pname, int(pop_h))
                want, pop_side[k] = _pop_spot(w, h, pop_h, placed, char_box_live, x0, y0, z, pop_side.get(k))
                old_xy = pop_xy.get(k, want)
                pop_xy[k] = (old_xy[0] + (want[0] - old_xy[0]) * 0.2, old_xy[1] + (want[1] - old_xy[1]) * 0.2)
                art = art.resize((max(2, int(art.width * sc_)), max(2, int(art.height * sc_))), Image.BILINEAR)
                if t - pt < 0.4:
                    art = art.rotate(9 * math.sin((t - pt) * 22) * (1 - (t - pt) / 0.4), resample=Image.BILINEAR)
                bob = math.sin((t - pt) * 3.1) * h * 0.004
                frame.paste(art, (int(pop_xy[k][0] - art.width / 2), int(pop_xy[k][1] - art.height / 2 + bob)), art)
            if badge_at is not None:
                badge.draw(frame, t - badge_at)
            if whip and fi < 6:
                # whip-pan transition: the new scene slides in with motion blur
                k = 1 - fi / 6
                off = int(w * 0.35 * k * k)
                blur = frame.resize((max(8, w // (2 + int(14 * k))), h), Image.BILINEAR).resize((w, h), Image.BILINEAR)
                moved = Image.new("RGB", (w, h))
                moved.paste(blur, (off, 0))
                if off:
                    moved.paste(blur.crop((w - off, 0, w, h)), (0, 0))  # wrap around, no black gap
                frame = moved
            if (flash_at_start if flash is None else flash) and fi < 2:
                frame = Image.blend(frame, Image.new("RGB", (w, h), (255, 255, 255)), 0.7 if fi == 0 else 0.35)
            sw = cutaway.swipe_at(inserts, t, sec) if inserts else None
            if sw:
                frame = cutaway.wipe(frame, *sw)
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        if proc.wait() != 0:
            raise SystemExit("scene render failed")
    return shots


def _pop_spot(w, h, size, placed, live, x0, y0, z, side=None):
    """Where an object appears: beside the speaker's head, between two speakers, above the head in a vertical
    video. Always inside the picture and never on a face. Returns ((x, y), side); the side chosen when the object
    appears is kept, so it never slides across the face when the camera moves."""
    if not placed:
        return (w * 0.5, h * 0.38), 0
    heads = sorted(((live.get(k, wx) - x0) * z for k, (_c, wx, _wy, _s) in enumerate(placed)))
    _c, _wx, wy, csz = placed[0]
    if h > w:
        top = (wy - csz * 0.97 - y0) * z                  # top of the hair in this shot
        if side is None:
            side = 0 if top > size * 0.95 or len(heads) > 1 else (-1 if heads[0] >= w * 0.5 else 1)
        if side == 0:
            return (w * 0.5, min(h * 0.19, max(h * 0.12, top - size * 0.55))), 0
        return (w * (0.21 if side < 0 else 0.79), h * 0.15), side
    if len(heads) > 1 and heads[-1] - heads[0] > size * 1.5:
        return (min(w - size * 0.6, max(size * 0.6, (heads[0] + heads[-1]) / 2)), h * 0.27), side or 0
    half = csz * z * 0.27                                 # half the width of the head
    if side is None or side == 0:
        side = -1 if heads[0] - half > size * 0.8 or heads[0] >= w * 0.5 else 1
    x = heads[0] - half - size * 0.56 if side < 0 else heads[-1] + half + size * 0.56
    return (min(w - size * 0.52, max(size * 0.52, x)), h * 0.34), side


# ---------------------------------------------------------------- characters lit by the scene
def scene_light(bg):
    """Colour and brightness of the light in the set, so the 2D characters sit IN it instead of on top:
    returns (r, g, b) multipliers (1.0 = unchanged) or None for a neutral, bright set."""
    small = np.asarray(bg.convert("RGB").resize((32, 18), Image.BILINEAR)).astype(np.float32)
    avg = small.reshape(-1, 3).mean(0)
    lum = float(avg @ np.array([0.299, 0.587, 0.114]))
    tint = avg / max(1.0, avg.max())                      # hue of the light, brightest channel = 1
    bright = min(1.0, max(0.8, lum / 160.0))             # dark sets (night, crisis) darken the cast
    bright = 0.5 + 0.5 * bright                          # the cast is the star: it never sinks into a dark set
    mult = (0.92 + 0.08 * tint) * bright                  # gentle: characters stay readable
    if np.all(np.abs(mult - 1.0) < 0.04):
        return None
    return tuple(float(x) for x in mult)


def apply_light(spr, mult):
    r, g, b, a = spr.split()
    lut = lambda m: [min(255, int(v * m)) for v in range(256)]  # noqa: E731
    return Image.merge("RGBA", (r.point(lut(mult[0])), g.point(lut(mult[1])), b.point(lut(mult[2])), a))


# ---------------------------------------------------------------- physical gags + foreground depth
GAGS = ("jump", "fall_over", "spin", "shiver", "shrink", "none")


def clean_gag(g):
    g = str(g or "").lower().strip().replace(" ", "_")
    return g if g in GAGS and g != "none" else None


def jump_headroom(spr, ref_h, wy, wy_rest, y0, z, size, h, margin=0.02):
    """The highest the feet may go (world y) so the top of the drawing stays inside the frame: never above a
    small margin, or above where the head already was at rest when the shot itself sits tighter than that."""
    bb = spr.getbbox()
    if not bb:
        return wy
    sc = z * size / (ref_h or spr.size[1])
    top = lambda y: (y - y0) * z - spr.size[1] * sc + bb[1] * sc  # noqa: E731
    limit = min(h * margin, top(wy_rest))
    if top(wy) < limit:
        wy += (limit - top(wy)) / z
    return min(wy, wy_rest)


def apply_gag(spr, gag, dt, wx, wy, size, dirn=1, max_ang=82):
    """Whole-body cartoon acting on top of the puppet: returns (sprite, x, y). dt = seconds since the gag."""
    if dt < 0:
        return spr, wx, wy
    if gag == "jump" and dt < 0.7:
        q = dt / 0.7
        lift = math.sin(math.pi * q) * size * 0.22
        sq = 1 + (0.12 * math.sin(math.pi * q) if 0.1 < q < 0.9 else -0.1)  # stretch in the air, squash on land
        sw, sh = spr.size
        spr = spr.resize((max(1, int(sw / sq)), max(1, int(sh * sq))), Image.BILINEAR)
        return spr, wx, wy - lift
    if gag == "fall_over":
        q = min(1.0, dt / 0.45)
        ang = max_ang * (q ** 2) if dt < 1.6 else max_ang * max(0.0, 1 - (dt - 1.6) / 0.4)  # tips, lies, gets up
        if ang <= 0:
            return spr, wx, wy
        # pivot on the feet: put them in the middle of a square canvas, rotate, keep the top half
        sw, sh = spr.size
        sq = Image.new("RGBA", (2 * sh, 2 * sh), (0, 0, 0, 0))
        sq.paste(spr, (sh - sw // 2, 0), spr)
        rot = sq.rotate(-ang * dirn, resample=Image.BILINEAR, center=(sh, sh)).crop((0, 0, 2 * sh, sh))
        return rot, wx, wy
    if gag == "spin" and dt < 0.8:
        k = abs(math.cos(dt / 0.8 * 2 * math.pi))
        sw, sh = spr.size
        spr = spr.resize((max(2, int(sw * max(0.08, k))), sh), Image.BILINEAR)
        if math.cos(dt / 0.8 * 2 * math.pi) < 0:
            spr = spr.transpose(Image.FLIP_LEFT_RIGHT)
        return spr, wx, wy
    if gag == "shiver" and dt < 1.4:
        return spr, wx + math.sin(dt * 70) * size * 0.012, wy
    if gag == "shrink" and dt < 2.2:
        q = min(1.0, dt / 0.35) if dt < 1.6 else max(0.0, 1 - (dt - 1.6) / 0.6)
        f = 1 - 0.45 * q
        sw, sh = spr.size
        return spr.resize((max(1, int(sw * f)), max(1, int(sh * f))), Image.BILINEAR), wx, wy
    return spr, wx, wy


_fg_cache = {}


def foreground_sprite(kind, w, h, seed=0):
    """A blurred object right in front of the camera (plant, lamp, chair back, rope post)."""
    key = (kind, w, h, seed)
    if key in _fg_cache:
        return _fg_cache[key]
    rnd = random.Random(seed)
    S = int(h * (0.55 if w > h else 0.38))
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if kind == "plant":
        d.rectangle((S * 0.35, S * 0.62, S * 0.65, S), fill=(150, 80, 55, 255))
        for k in range(14):
            a = -math.pi / 2 + rnd.uniform(-1.3, 1.3)
            ln = S * rnd.uniform(0.3, 0.55)
            x1, y1 = S * 0.5 + math.cos(a) * ln, S * 0.62 + math.sin(a) * ln
            g = rnd.randint(70, 120)
            d.line((S * 0.5, S * 0.62, x1, y1), fill=(30, g, 45, 255), width=int(S * 0.05))
            d.ellipse((x1 - S * 0.07, y1 - S * 0.04, x1 + S * 0.07, y1 + S * 0.04), fill=(40, g + 20, 55, 255))
    elif kind == "lamp":
        d.rectangle((S * 0.46, S * 0.3, S * 0.54, S), fill=(40, 36, 44, 255))
        d.polygon([(S * 0.25, S * 0.32), (S * 0.75, S * 0.32), (S * 0.62, S * 0.05), (S * 0.38, S * 0.05)],
                  fill=(240, 200, 120, 255))
    else:  # chair back / rope post silhouette
        d.rounded_rectangle((S * 0.15, S * 0.25, S * 0.85, S * 1.1), radius=int(S * 0.12), fill=(50, 40, 48, 255))
    img = img.filter(ImageFilter.GaussianBlur(max(2, S // 40)))  # out of focus: it is close to the lens
    _fg_cache[key] = img
    return img


FOREGROUNDS = ("plant", "lamp", "chair")


# ---------------------------------------------------------------- one call per scene (used by both pipelines)
def scene_effect_times(words):
    """Zoom punches on big numbers, shakes on dramatic words (scene-relative seconds)."""
    import fx
    punches = [t for t, _ in fx.find_stats(words, min_gap=2.5, start_after=0.3)]
    shakes, last = [], -9.0
    for tok, s, _e in words:
        low = tok.lower().strip(".,!?;:\"'")
        if any(low.startswith(k) for k in SHAKE_WORDS) and s - last > 2.5:
            shakes.append(s)
            last = s
    return punches[:3], shakes[:2]


def scene_pops(scene, words, length):
    """The objects of a scene and their moments. '_pop_from'/'_pop_to' keep the picture free for the opening
    words, a newspaper page or the closing question."""
    try:
        end = length - float(scene.get("_beat") or 0) - float(scene.get("_pop_to") or 0)
        return objects.pops(words, end, scene.get("pops"), start=float(scene.get("_pop_from") or 0.15),
                            memory=objects.MEMORY)
    except Exception as e:  # noqa: BLE001  (a bonus: never lose the scene over it)
        print("objects skipped:", str(e)[:100])
        return []


def scene_inserts(scene, words, length, pops, vertical, avoid=(), first=0.0):
    """The full-screen inserts of a scene (cutaway.py). They keep away from the opening words, a newspaper page, the
    joke's silence, the closing question and the end of a Short (which must flow into its beginning)."""
    if scene.get("_plain"):
        return []
    try:
        end = length - float(scene.get("_beat") or 0) - float(scene.get("_pop_to") or 0) - float(scene.get("_loop_end") or 0)
        return cutaway.plan(words, length, pops, scene.get("pops") or (), start=max(first, float(scene.get("_pop_from") or 0)),
                            end=end, vertical=vertical, avoid=avoid, people=scene.get("show_character", True))
    except Exception as e:  # noqa: BLE001  (a bonus: never lose the scene over it)
        print("inserts skipped:", str(e)[:120])
        return []


MOODS = ("day", "warm", "gold", "night", "crisis", "cold")


def apply_mood(img, mood):
    """Light mood per story beat (reference shorts use 3-5 moods per video): success = gold/warm,
    trouble = crisis red, collapse = night/cold. Applied to the background only."""
    from PIL import ImageEnhance
    mood = (mood or "").lower()
    if mood not in MOODS or mood == "day":
        return img
    tint = {"warm": (255, 170, 90), "gold": (255, 205, 80), "night": (40, 50, 110), "crisis": (200, 40, 40),
            "cold": (90, 140, 200)}[mood]
    amount = {"warm": 0.16, "gold": 0.2, "night": 0.35, "crisis": 0.25, "cold": 0.25}[mood]
    out = Image.blend(img, Image.new("RGB", img.size, tint), amount)
    if mood in ("night", "crisis", "cold"):
        out = ImageEnhance.Brightness(out).enhance(0.8 if mood == "night" else 0.94)
        out = ImageEnhance.Color(out).enhance(1.0)  # (0.8 made half the video look grey-brown)
    else:
        out = ImageEnhance.Brightness(out).enhance(1.05)
    if mood == "night":  # a pool of light behind the character, like a lamp
        glow = Image.new("L", img.size, 0)
        gw, gh = img.size
        ImageDraw.Draw(glow).ellipse((gw * 0.45, gh * 0.15, gw * 0.95, gh * 1.1), fill=120)
        glow = glow.filter(ImageFilter.GaussianBlur(gw // 12))
        out = Image.composite(Image.blend(out, Image.new("RGB", img.size, (255, 220, 150)), 0.3), out, glow)
    return out


def add_sign(img, text, seed=0):
    """A board with lettering on the wall (store name, 'CLOSED', 'SALE'...): set dressing with words."""
    import fx
    from PIL import ImageFont
    text = "".join(ch for ch in str(text or "").upper() if ch.isalnum() or ch in " $%!&-.'")[:16].strip()
    if not text:
        return img
    img = img.copy()
    w, h = img.size
    d = ImageDraw.Draw(img)
    size = int(h * (0.075 if w > h else 0.05))
    f = ImageFont.truetype(fx.big_font_path(), size)
    while d.textlength(text, font=f) > w * (0.36 if w > h else 0.7) and size > 12:
        size -= 2
        f = ImageFont.truetype(fx.big_font_path(), size)
    tw = d.textlength(text, font=f)
    vertical = h > w
    x0 = w * (0.08 if not vertical else 0.5 - 0.0) - (tw / 2 + size * 0.6 if vertical else 0)
    y0 = h * (0.08 if not vertical else 0.24)
    rnd = random.Random(seed)
    col = rnd.choice([(230, 72, 51), (36, 123, 160), (40, 40, 50), (91, 120, 70), (120, 60, 140)])
    box = (x0, y0, x0 + tw + size * 1.2, y0 + size * 1.6)
    d.rounded_rectangle((box[0] + 8, box[1] + 8, box[2] + 8, box[3] + 8), radius=size // 4, fill=(0, 0, 0))
    d.rounded_rectangle(box, radius=size // 4, fill=col, outline=(25, 20, 25), width=max(3, size // 10))
    d.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, font=f, fill=(255, 245, 220), anchor="mm")
    for xx in (box[0] + size * 0.4, box[2] - size * 0.4):  # hanging strings
        d.line((xx, box[1], xx + (box[2] - box[0]) * 0.0, max(0, box[1] - size * 0.8)), fill=(25, 20, 25), width=3)
    return img


def same_picture(a, b):
    """True when two backgrounds are the same picture (same place): then the next scene simply cuts,
    a whip pan is only for a change of place."""
    if a is None or b is None:
        return False
    try:
        return a.convert("RGB").resize((16, 9)).tobytes() == b.convert("RGB").resize((16, 9)).tobytes()
    except Exception:  # noqa: BLE001
        return False


def dress_for(look, place, k=0):
    """Background people belong to the place: helmets in a factory, caps behind a counter, no top hats in an
    office. (A gentleman in a yellow top hat stood between the boxes of a 1998 toy warehouse.)"""
    t = theme_for(place)
    if t == "factory" and k % 3 != 2:
        look.update(hat="hardhat", hat_color=(242, 196, 48, 255), suit=rig._hex("#d9772b" if k % 2 else "#3d5a80", None))
        if look.get("hair") in ("long", "bob"):
            look["hair"] = "bun"
    elif t in ("restaurant", "store") and k == 0 and look.get("gender") != "female":
        look.update(hat="cap", hat_color=look["suit"])
    elif t in ("office", "court", "stage", "tech", "money") and look.get("hat") in ("top", "beanie", "cap", "hardhat"):
        look["hat"] = "none"
    if look.get("hat") == "top":
        look["hat"] = "none"
    return look


def build_scene(out, w, h, length, scene, words, voice_wav, cast, bg, shot_len, seed, flash=False, whip=False,
                first_framing=None):
    """scene: dict with emotion/show_character/rival; cast: {'main': Puppet, 'rival': Puppet|None};
    bg: PIL image for this scene."""
    import fx
    rnd = random.Random(seed)
    emotion = rig.clean_emotion(scene.get("emotion"))
    members = []
    vertical = h > w
    if scene.get("show_character", True):
        members.append({"puppet": cast["main"], "emotion": emotion, "pose": rig.pick_pose(emotion, rnd),
                        "x": 0.5 if vertical else 0.68, "talks": True})
        if scene.get("rival") and cast.get("rival") is not None:
            remo = {"happy": "smug", "excited": "smug", "amazed": "shocked", "smug": "happy", "shocked": "smug",
                    "sad": "smug", "worried": "smug", "angry": "angry"}.get(emotion, "neutral")
            members.append({"puppet": cast["rival"], "emotion": remo, "pose": rig.pick_pose(remo, rnd),
                            "x": 0.24 if not vertical else 0.24, "talks": False})
            if vertical:
                members[0]["x"] = 0.72
    # staging: walk in from the side / walk across, like a real cartoon scene
    action = str(scene.get("action") or "").lower()
    if members:
        m0 = members[0]
        if action == "walk_in":
            start = -0.15 if m0["x"] > 0.5 else 1.15
            m0["walk"] = (start, m0["x"], 0.0, min(1.4, length * 0.4))
        elif action == "walk_across" and len(members) == 1:
            m0["walk"] = (0.2, 0.8, 0.0, length * 0.85)
            m0["x"] = 0.8
    import props as props_mod
    prop = props_mod.clean_prop(scene.get("prop"))
    effect = props_mod.clean_effect(scene.get("effect"))
    extras = []
    try:
        n_extra = max(0, min(3, int(scene.get("extras") or 0)))
    except (TypeError, ValueError):
        n_extra = 0
    for k in range(n_extra if members else 0):
        look = dress_for(rig.clean_look({}, seed * 7 + k, gender="random"), scene.get("background"), k)  # mixed crowd
        extras.append(rig.Puppet(look, int(h * (0.5 if not vertical else 0.34)), seed * 7 + k,
                                 facing=rnd.choice([-1, 1])))
    horizon = bg.info.get("horizon")
    bg = bg.convert("RGB").resize((w, h), Image.LANCZOS) if bg.size != (w, h) else bg.convert("RGB")
    bg = apply_mood(bg, scene.get("mood"))
    pops = scene_pops(scene, words, length)
    if prop and prop in {objects.ALIAS.get(n, n) for _, n in pops}:
        prop = None  # one light bulb is enough: the one that pops up on its word
    if scene.get("sign_text") and not (vertical and pops):  # (in a Short both would hang above the head)
        bg = add_sign(bg, scene["sign_text"], seed)
    if horizon is not None:
        bg.info["horizon"] = horizon
    samples = None
    if voice_wav:
        data, sr = fx.read_wav(voice_wav)
        samples = data[:, 0]
    punches, shakes = scene_effect_times(words)
    gag = clean_gag(scene.get("gag")) if members else None
    gag_at = (shakes[0] if shakes else (punches[0] if punches else length * 0.45)) if gag else None
    if gag_at is not None:
        gag_at = min(gag_at, max(0.0, length - 1.0))
    inserts = scene_inserts(scene, words, length, pops, vertical, [gag_at] if gag_at is not None else [],
                            first=2.4 if flash else 0.0)   # (a chapter card was just on screen)
    hidden = {it["pop"] for _a, _b, it in inserts if it.get("pop")}   # shown big: not small as well
    pops = [p for p in pops if tuple(p) not in hidden and not any(a - 0.6 < p[0] < b for a, b, _ in inserts)]
    scene["_pops"], scene["_inserts"], scene["_mute"] = pops, cutaway.windows(inserts), cutaway.windows(inserts, "words")
    punches = [p for p in punches if not any(a <= p <= b for a, b, _ in inserts)]
    scene["_badge_at"] = None
    if scene.get("_badge") and not scene.get("_plain"):
        scene["_badge_at"] = badge.slot(length, scene["_inserts"] + [(a - 0.1, a + objects.POP_SEC) for a, _ in pops],
                                        start=max(0.4, float(scene.get("_pop_from") or 0)),
                                        end=length - float(scene.get("_beat") or 0) - float(scene.get("_pop_to") or 0))
    foreground = rnd.choice(FOREGROUNDS) if (members and rnd.random() < 0.45) else None
    shots = render_scene(out, w, h, length, bg, members, samples, 44100, shot_len=shot_len, seed=seed,
                         punch_times=punches, shake_times=shakes, flash_at_start=flash, whip=whip and not flash,
                         prop=prop, effect=effect, extras=extras, first_framing=first_framing, gag=gag, gag_at=gag_at,
                         foreground=foreground, beat=float(scene.get("_beat") or 0), cuts=cut_points(words, length),
                         pops=pops, inserts=inserts, badge_at=scene["_badge_at"])
    scene["_sfx"] = scene_sounds(members, length, gag, gag_at, effect, len(extras)) + [(t, "pop") for t, _ in pops]
    scene["_sfx"] += cutaway.sounds(inserts, length)
    if scene["_badge_at"] is not None:
        scene["_sfx"] += badge.sounds(scene["_badge_at"])
    if shot_len < 4.0:  # Shorts: a soft swish or tick on every camera cut, like the top story Shorts
        seen = [s for s in shots or [] if not any(a - 0.3 < s[0] < b + 0.3 for a, b, _ in inserts)]
        scene["_sfx"] += cut_sounds(seen, scene["_sfx"])
    return punches, shakes


REPAIRS = []   # scenes that needed the backup way of drawing (read by the workshop's 'Render ustası')


def _good_clip(path, length):
    """The finished part really has all its pictures (a full disk or a killed encoder leaves a short file)."""
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream=duration", "-of", "default=nw=1:nk=1", str(path)], capture_output=True,
                             text=True, timeout=60).stdout.strip().split("\n")[0]
        return abs(float(out) - length) <= 0.12
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def _note_repair(seed, how, why):
    REPAIRS.append(f"scene {seed}: {how}")
    print(f"RENDER REPAIR scene {seed}: {how} ({str(why)[:120]})")
    try:
        import os
        folder = os.environ.get("STUDIO_OUT", "output")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "render_repairs.txt"), "a", encoding="utf-8") as fh:
            fh.write(REPAIRS[-1] + "\n")
    except OSError:
        pass


def still_scene(out, w, h, length, bg, puppet=None, emotion="neutral"):
    """The last resort: the place with the character in it and one slow zoom, made by ffmpeg alone."""
    img = bg.convert("RGB").resize((w, h), Image.LANCZOS)
    if puppet is not None:
        spr = rig.draw_character(puppet.look, emotion, "down", size=int(h * (0.6 if h > w else 0.86)))
        img.paste(spr, (int(w * (0.5 if h > w else 0.68) - spr.width / 2), int(h * 0.98 - spr.height)), spr)
    still = str(out) + ".png"
    img.save(still)
    frames = max(2, int(round(length * FPS)))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", still, "-vf",
                    f"scale={w * 2}:{h * 2},zoompan=z='1+0.08*on/{frames}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':"
                    f"d={frames}:s={w}x{h}:fps={FPS},format=yuv420p", "-frames:v", str(frames), "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "17", str(out)], check=True, timeout=600)


def safe_scene(out, w, h, length, scene, words, voice_wav, cast, bg, shot_len, seed, **kw):
    """build_scene that cannot lose a video: full scene -> the same scene without extras and with the simple
    camera -> one picture with a slow zoom. The result is measured each time. One broken scene used to stop
    the whole run (and 40 minutes of work)."""
    try:
        res = build_scene(out, w, h, length, scene, words, voice_wav, cast, bg, shot_len, seed, **kw)
        if _good_clip(out, length):
            return res
        raise RuntimeError("the clip came out too short")
    except (Exception, SystemExit) as e:  # noqa: BLE001
        _note_repair(seed, "drawn again without extras", repr(e))
    scene["_pops"], scene["_inserts"], scene["_mute"], scene["_badge_at"] = [], [], [], None
    plain = dict(scene, _plain=True, pops=[], prop=None, effect=None, gag=None, extras=0, sign_text="", action="stand", rival=False)
    old = depth3d.cv2
    try:
        depth3d.cv2 = None  # the simple camera
        res = build_scene(out, w, h, length, plain, words, voice_wav, cast, bg, shot_len, seed, **kw)
        scene["_sfx"] = plain.get("_sfx", [])
        if _good_clip(out, length):
            return res
        raise RuntimeError("the clip came out too short")
    except (Exception, SystemExit) as e:  # noqa: BLE001
        _note_repair(seed, "one picture with a slow zoom", repr(e))
    finally:
        depth3d.cv2 = old
    scene["_sfx"] = []
    still_scene(out, w, h, length, bg, cast.get("main") if scene.get("show_character", True) else None)
    return [], []


def safe_chart(scene, length, out, w, h, puppet, samples):
    """The chart of a scene, or None when it cannot be drawn: the scene then plays as a normal cartoon scene."""
    import visuals
    try:
        ev = visuals.chart_segment(scene["chart"], length, out, w, h, puppet, samples,
                                   narration=scene.get("narration", ""))
        if _good_clip(out, length):
            return ev
        raise RuntimeError("the chart clip came out too short")
    except (Exception, SystemExit) as e:  # noqa: BLE001
        _note_repair(str((scene.get("chart") or {}).get("title", ""))[:30], "chart replaced by a cartoon scene",
                     repr(e))
        scene["chart"] = None
        return None


def cut_sounds(shots, taken=()):
    """(time, 'swish'|'tick') at each shot change after the first, alternating; skipped when another sound
    already plays within 0.25 s (a cut sound never covers a gag or a footstep pattern)."""
    out = []
    for k, sh in enumerate(shots[1:]):
        t = round(float(sh[0]), 3)
        if any(abs(t - x[0]) < 0.25 for x in list(taken) + out):
            continue
        out.append((t, "swish" if k % 2 == 0 else "tick"))
    return out


GAG_SOUND = {"jump": "boing", "fall_over": "slide_down", "spin": "zip", "shiver": "wobble", "shrink": "deflate"}
EFFECT_SOUND = {"money_rain": "kaching", "confetti": "confetti", "sparkles": "sparkle", "fire": "crackle",
                "smoke": "puff"}


def scene_sounds(members, length, gag, gag_at, effect, n_extras):
    """Cartoon sound effects that match what happens on screen: (seconds from scene start, kind)."""
    ev = []
    for m in members[:1]:
        walk = m.get("walk")
        if walk:
            xa, xb, ta, tb = walk
            t = ta + 0.1
            while t < min(tb, length - 0.1):
                ev.append((t, "step"))
                t += 0.27
    if gag and gag_at is not None:
        ev.append((gag_at, GAG_SOUND.get(gag, "pop")))
    if effect in EFFECT_SOUND:
        ev.append((0.15, EFFECT_SOUND[effect]))
    if n_extras >= 2:
        ev.append((0.0, "murmur"))
    return ev


# ---------------------------------------------------------------- full-screen chapter card
def chapter_card(out, w, h, number, title, sec=1.7, seed=0, thing=None):
    """Bold animated card between chapters: big number slams in, title slides up. A clear 'new part'
    moment that resets the viewer's attention. seed: the look of this video (colours, pattern), so two videos never share the
    same set of cards; thing: an object of the chapter that lands beside the number (objects.py)."""
    import fx
    from PIL import ImageFont
    looks = [k for k in cutaway.THEMES if k != "cream"]
    item = {"theme": looks[(number + seed) % len(looks)], "texture": ("rays", "dots", "stripes")[(seed // 7) % 3]}
    accent = cutaway.THEMES[item["theme"]][2]
    thing = thing if thing and objects.exists(thing) else None
    frames = max(2, int(round(sec * FPS)))
    small = ImageFont.truetype(fx.big_font_path(), int(h * 0.055))
    words = title.upper().split()
    lines, cur = [], ""
    for wd in words:
        if len(cur + " " + wd) > 22 and cur:
            lines.append(cur)
            cur = wd
        else:
            cur = (cur + " " + wd).strip()
    if cur:
        lines.append(cur)
    tsize = int(h * (0.1 if w > h else 0.06))
    tf = ImageFont.truetype(fx.big_font_path(), tsize)
    while any(ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(ln, font=tf) > w * 0.86 for ln in lines) \
            and tsize > 20:
        tsize -= 4
        tf = ImageFont.truetype(fx.big_font_path(), tsize)
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-frames:v", str(frames),
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
                             str(out)], stdin=subprocess.PIPE)
    try:
        for fi in range(frames):
            t = fi / FPS
            img = cutaway._stage(w, h, item, t, sec)
            d = ImageDraw.Draw(img)
            cx, cy = w * (0.5 if not thing else 0.40), h * 0.42
            slam = min(1.0, t / 0.18)
            scale = 2.2 - 1.2 * slam if slam < 1 else 1 + 0.03 * math.sin((t - 0.18) * 10) * math.exp(-(t - 0.18) * 4)
            f = ImageFont.truetype(fx.big_font_path(), max(10, int(h * 0.30 * scale)))
            num = f"{number:02d}"
            d.text((cx + 10, cy + 10), num, font=f, fill=(0, 0, 0), anchor="mm")
            d.text((cx, cy), num, font=f, fill=(255, 255, 255), anchor="mm", stroke_width=int(h * 0.012),
                   stroke_fill=(30, 25, 30))
            d.text((cx, cy - h * 0.2 * scale), "CHAPTER", font=small, fill=(255, 255, 255), anchor="mm",
                   stroke_width=4, stroke_fill=(30, 25, 30))
            if thing:
                s = cutaway._spring((t - 0.18) / 0.45) if t > 0.18 else 0
                if s > 0.03:
                    art = objects.draw(thing, int(h * (0.40 if w > h else 0.24)))
                    art = art.resize((max(2, int(art.width * s)), max(2, int(art.height * s))), Image.BILINEAR)
                    art = art.rotate(6 * math.sin(t * 3), resample=Image.BICUBIC)
                    img.paste(art, (int(w * 0.655 - art.width / 2), int(h * 0.40 - art.height / 2)), art)
                    d = ImageDraw.Draw(img)
            cx = w / 2
            up = 1 - min(1.0, max(0.0, (t - 0.15) / 0.35)) ** 0.5
            ty = h * 0.72 + up * h * 0.3
            for i, ln in enumerate(lines[:3]):
                yy = ty + i * tsize * 1.08
                d.text((cx + 6, yy + 6), ln, font=tf, fill=(0, 0, 0), anchor="mm")
                d.text((cx, yy), ln, font=tf, fill=accent, anchor="mm", stroke_width=max(3, tsize // 14),
                       stroke_fill=(30, 25, 30))
            if fi >= frames - 4:  # quick fade to white into the next shot
                img = Image.blend(img, Image.new("RGB", (w, h), (255, 255, 255)), (fi - frames + 5) / 5)
            proc.stdin.write(img.tobytes())
    finally:
        proc.stdin.close()
        if proc.wait() != 0:
            raise SystemExit("chapter card failed")
