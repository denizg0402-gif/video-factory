"""Abone rozeti - the channel's name plate that slides in once (a Short) or twice (a long video) and gets clicked.

Viewers of a Short see the name of a channel only in small print. For three seconds a plate shows the channel picture, the
name and a button that a cursor presses: red SUBSCRIBE turns into grey SUBSCRIBED with a
small bell sound. No word of the
narrator is spent on it. Drawn by our own code; it says nothing that is not true and asks for nothing in return.
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import fx

SEC = 3.0
CLICK = 1.25
NAME, LINE = "BOARDROOM TALES", "A true story every day"
INK = (28, 24, 30)
RED, GREY = (230, 33, 23), (112, 112, 118)
_cache = {}


def _face(size):
    key = ("face", size)
    if key not in _cache:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "branding", "profile.png")
        try:
            img = Image.open(path).convert("RGB").resize((size, size), Image.LANCZOS)
        except OSError:
            img = Image.new("RGB", (size, size), (36, 56, 110))
        mask = Image.new("L", (size * 4, size * 4), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
        out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        out.paste(img, (0, 0), mask.resize((size, size), Image.LANCZOS))
        _cache[key] = out
    return _cache[key]


def _plate(wide, clicked, press):
    """The plate at `wide` px, drawn at double size. press 0..1: the button is pushed in."""
    key = (wide, clicked, round(press, 1))
    if key in _cache:
        return _cache[key]
    S = 2
    W, H = wide * S, int(wide * 0.212) * S
    pad = int(H * 0.12)
    img = Image.new("RGBA", (W + pad * 2, H + pad * 3), (0, 0, 0, 0))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((pad, pad * 2, pad + W, pad * 2 + H), radius=H // 2, fill=(0, 0, 0, 110))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(pad * 0.5)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((pad, pad, pad + W, pad + H), radius=H // 2, fill=(255, 255, 255, 255), outline=INK + (255,), width=max(3, H // 34))
    f = _face(int(H * 0.8))
    img.alpha_composite(f, (pad + int(H * 0.1), pad + int(H * 0.1)))
    x = pad + int(H * 1.0)
    bw = W * 0.315
    room = W - H * 1.0 - bw - H * 0.42
    size = H * 0.36
    big = ImageFont.truetype(fx.big_font_path(), int(size))
    while d.textlength(NAME, font=big) > room and size > 8:
        size *= 0.96
        big = ImageFont.truetype(fx.big_font_path(), int(size))
    small_size = size * 0.62
    small = ImageFont.truetype(fx.POPPINS if os.path.exists(fx.POPPINS) else fx.DEJAVU, int(small_size))
    while d.textlength(LINE, font=small) > room and small_size > 6:
        small_size *= 0.96
        small = ImageFont.truetype(fx.POPPINS if os.path.exists(fx.POPPINS) else fx.DEJAVU, int(small_size))
    d.text((x, pad + H * 0.37), NAME, font=big, fill=INK, anchor="lm")
    d.text((x, pad + H * 0.70), LINE, font=small, fill=(96, 92, 100), anchor="lm")
    k = 1 - 0.07 * press
    bx1, by = pad + W - H * 0.2, pad + H / 2
    cx, bh = bx1 - bw / 2, H * 0.60
    d.rounded_rectangle((cx - bw / 2 * k, by - bh / 2 * k, cx + bw / 2 * k, by + bh / 2 * k), radius=bh * 0.5 * k,
                        fill=(GREY if clicked else RED) + (255,))
    text = "SUBSCRIBED" if clicked else "SUBSCRIBE"
    ts = bh * 0.56
    tf = ImageFont.truetype(fx.big_font_path(), int(ts))
    while d.textlength(text, font=tf) > bw * 0.80:
        ts *= 0.96
        tf = ImageFont.truetype(fx.big_font_path(), int(ts))
    d.text((cx, by), text, font=tf, fill=(255, 255, 255), anchor="mm")
    out = img.resize((img.width // S, img.height // S), Image.LANCZOS)
    out.info["button"] = ((cx + bw * 0.2) / S, (by + bh * 0.18) / S)
    _cache[key] = out
    return out


def _cursor(size):
    key = ("cursor", size)
    if key not in _cache:
        S = size * 4
        img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        pts = [(0.12, 0.06), (0.12, 0.80), (0.31, 0.63), (0.44, 0.93), (0.58, 0.87), (0.45, 0.58), (0.70, 0.56)]
        d = ImageDraw.Draw(img)
        d.polygon([(x * S, y * S) for x, y in pts], fill=(255, 255, 255, 255))
        d.line([(x * S, y * S) for x, y in pts + pts[:2]], fill=INK + (255,), width=int(S * 0.055), joint="curve")
        _cache[key] = img.resize((size, size), Image.LANCZOS)
    return _cache[key]


def draw(frame, t):
    """Puts the plate on a finished picture, t seconds after it came. In the top of a Short (above the captions, below the
    symbols of the app), in the free upper left of a long video."""
    if not 0 <= t < SEC:
        return frame
    w, h = frame.size
    vertical = h > w
    wide = int(w * (0.80 if vertical else 0.40))
    press = max(0.0, 1 - abs(t - CLICK) / 0.12)
    plate = _plate(wide, t >= CLICK, press)
    q = min(1.0, t / 0.4)
    come = 1 - math.exp(-6 * q) * math.cos(7 * q) if q < 1 else 1.0
    if t > SEC - 0.25:
        come = max(0.0, (SEC - t) / 0.25) ** 0.7
    x = int(w * 0.5 - plate.width / 2) if vertical else int(w * 0.035)
    rest = h * (0.075 if vertical else 0.05)
    y = int(rest - (1 - come) * (rest + plate.height))
    frame.paste(plate, (x, y), plate)
    if 0.45 < t < 2.0:   # the cursor comes, presses, leaves
        cs = int(wide * 0.085)
        bx, by = plate.info["button"]
        go = min(1.0, (t - 0.45) / 0.6)
        go = 1 - (1 - go) ** 3
        away = max(0.0, t - 1.5) / 0.5
        cx = x + bx + (1 - go) * wide * 0.25 + away * wide * 0.2
        cy = y + by + (1 - go) * wide * 0.42 + away * wide * 0.42
        cur = _cursor(cs)
        frame.paste(cur, (int(cx), int(cy)), cur)
    return frame


def slot(sec, busy, start=0.4, end=None):
    """The first moment of a scene with SEC seconds of free picture, or None. busy: [(from, to)]."""
    end = sec - 0.2 if end is None else min(end, sec - 0.2)
    t = max(0.0, start)
    for a, b in sorted(busy) + [(9e9, 9e9)]:
        if t + SEC <= min(a - 0.1, end):
            return round(t, 3)
        t = max(t, b + 0.15)
    return None


def sounds(at):
    return [(at, "pop"), (at + CLICK, "tick"), (at + CLICK + 0.08, "ding")]
