"""Animated, eye-catching charts (drawn in code, no AI needed).

Types: line, bar, versus (horizontal ranking), donut (market share), counter (one giant number).
Every chart: title that pops in, numbers that count up, an automatic callout on the biggest jump or
drop (+329% / -58% / CRASH), a highlighted winner, moving paper background, and optionally the
channel's puppet standing next to the chart reacting to the numbers while it talks."""
import math
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont

import fx
import rig

FPS = 30
CREAM = (247, 238, 220)
STRIPE = (240, 228, 206)
INK = (34, 30, 38)
GREEN = (46, 170, 90)
RED = (226, 60, 52)
PALETTE = [(230, 72, 51), (36, 123, 160), (242, 177, 52), (91, 170, 98), (142, 84, 170), (240, 120, 40),
           (52, 152, 219), (231, 76, 140)]
TYPES = ("line", "bar", "versus", "donut", "counter")


# ---------------------------------------------------------------- data
def _num(v):
    return float(str(v).replace(",", "").replace("$", "").replace("%", "").strip())


def clean_chart(c):
    """Validates a chart from the script writer. Returns a clean dict or None."""
    if not isinstance(c, dict):
        return None
    typ = str(c.get("type", "line")).lower().strip()
    typ = typ if typ in TYPES else "line"
    pts = []
    raw = c.get("points") if isinstance(c.get("points"), list) else []
    for p in raw:
        try:
            if isinstance(p, dict):
                label, val = str(p.get("label", "")).strip(), _num(p.get("value"))
            else:
                label, val = str(p[0]).strip(), _num(p[1])
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if label and math.isfinite(val):
            pts.append((short_label(label, 22 if typ in ("counter", "versus", "donut") else 16), val))
    need = 1 if typ == "counter" else 2 if typ in ("versus", "donut") else 3
    if len(pts) < need or len(pts) > 8:
        return None
    if typ in ("line", "bar") and all(v == pts[0][1] for _, v in pts):
        return None
    if typ == "donut" and (sum(v for _, v in pts) <= 0 or any(v < 0 for _, v in pts)):
        return None
    return {"type": typ, "title": str(c.get("title", "")).strip()[:44] or "The numbers",
            "prefix": str(c.get("prefix", "") or "")[:2], "suffix": str(c.get("suffix", "") or "")[:7],
            "source": str(c.get("source", "") or "")[:60], "points": pts}


def fmt(v, prefix="", suffix=""):
    a = abs(v)
    if a >= 100 or v == int(v):
        s = f"{v:,.0f}"
    elif a >= 10:
        s = f"{v:,.1f}".rstrip("0").rstrip(".")
    else:
        s = f"{v:,.2f}".rstrip("0").rstrip(".")
    sp = " " if suffix and suffix[0].isalpha() and len(suffix) > 2 else ""
    return f"{prefix}{s}{sp}{suffix}"


def biggest_change(vals):
    """Index i of the biggest relative change between point i and i+1, and that change in %."""
    best, idx = 0.0, None
    for i in range(len(vals) - 1):
        a, b = vals[i], vals[i + 1]
        if a == 0:
            continue
        ch = (b - a) / abs(a) * 100
        if abs(ch) > abs(best):
            best, idx = ch, i
    return idx, best


def trend(chart):
    v = [p[1] for p in chart["points"]]
    if chart["type"] in ("line", "bar") and len(v) >= 2:
        return "up" if v[-1] >= v[0] else "down"
    return "up"


# ---------------------------------------------------------------- drawing helpers
_fonts = {}


def F(size):
    size = max(8, int(size))
    if size not in _fonts:
        _fonts[size] = ImageFont.truetype(fx.big_font_path(), size)
    return _fonts[size]


def ease_out(t):
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def spring(t):
    """0 -> 1 with a little overshoot (bouncy growth)."""
    t = min(1.0, max(0.0, t))
    return 1 - math.exp(-6 * t) * math.cos(9 * t) if t < 1 else 1.0


def text_c(d, xy, s, f, fill, stroke=0, sfill=INK, anchor="mm"):
    d.text(xy, s, font=f, fill=fill, stroke_width=stroke, stroke_fill=sfill, anchor=anchor)


_paper_cache = {}


def paper(w, h, t):
    """Moving diagonal stripes on warm paper (subtle motion even when the chart is still).
    The striped sheet is drawn once and then just slid along, which is fast."""
    step = int(max(w, h) * 0.06)
    key = (w, h)
    if key not in _paper_cache:
        big = Image.new("RGB", (w + step * 2, h), CREAM)
        d = ImageDraw.Draw(big)
        for x in range(-h - step * 2, w + step * 4, step * 2):
            d.polygon([(x, 0), (x + step, 0), (x + step + h, h), (x + h, h)], fill=STRIPE)
        _paper_cache[key] = big
    off = int(t * step * 0.6) % (step * 2)
    return _paper_cache[key].crop((step * 2 - off, 0, step * 2 - off + w, h))


def vignette_mask(w, h):
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    for k in range(18):
        a = int(70 * (1 - k / 18))
        d.rectangle((k * w // 60, k * h // 60, w - k * w // 60, h - k * h // 60), outline=a,
                    width=max(2, w // 60))
    return m


def title_pill(d, w, h, title, t, vertical):
    s = ease_out(t / 0.35)
    size = w * (0.072 if vertical else 0.046)
    f = F(size)
    while d.textlength(title, font=f) > w * 0.82 and size > 18:
        size -= 2
        f = F(size)
    tw = d.textlength(title, font=f)
    cx, cy = w / 2, h * (0.11 if vertical else 0.085)
    bw, bh = (tw + size * 1.2) * (0.6 + 0.4 * s), size * 1.55
    d.rounded_rectangle((cx - bw / 2 + 7, cy - bh / 2 + 7, cx + bw / 2 + 7, cy + bh / 2 + 7), radius=int(bh / 2),
                        fill=INK)
    d.rounded_rectangle((cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2), radius=int(bh / 2),
                        fill=(255, 252, 244), outline=INK, width=max(4, int(w / 260)))
    if s > 0.5:
        text_c(d, (cx, cy + size * 0.04), title, f, INK)


def burst(d, cx, cy, r, color, t, n=12):
    """Star burst behind a highlighted value."""
    rot = t * 0.8
    pts = []
    for k in range(n * 2):
        a = rot + k * math.pi / n
        rr = r if k % 2 == 0 else r * 0.62
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    d.polygon(pts, fill=color, outline=INK)


def callout(d, x, y, change, t, w, vertical, above=None):
    """Bouncy sticker like '+329%' or 'CRASH -58%' pointing at a point."""
    s = spring(t / 0.45)
    if s <= 0.02:
        return
    up = change >= 0
    label = (f"+{change:,.0f}%" if up else (f"CRASH {change:,.0f}%" if change <= -40 else f"{change:,.0f}%"))
    size = w * (0.05 if vertical else 0.034) * s
    f = F(size)
    tw = d.textlength(label, font=f)
    pad = size * 0.45
    go_up = up if above is None else above
    bx, by = x, y - size * (2.4 if go_up else -2.4)
    bx = min(max(bx, tw / 2 + pad + 10), w * (0.66 if not vertical else 1.0) - tw / 2 - pad - 10)
    title_bottom = (w * 16 / 9 * 0.14) if vertical else (w * 9 / 16 * 0.17)
    by = max(by, title_bottom + size * 0.9)  # never hidden behind the chart's title pill
    col = GREEN if up else RED
    d.line([(x, y), (bx, by)], fill=INK, width=max(4, int(w / 300)))
    d.rounded_rectangle((bx - tw / 2 - pad + 6, by - size * 0.75 + 6, bx + tw / 2 + pad + 6, by + size * 0.75 + 6),
                        radius=int(size * 0.4), fill=INK)
    d.rounded_rectangle((bx - tw / 2 - pad, by - size * 0.75, bx + tw / 2 + pad, by + size * 0.75),
                        radius=int(size * 0.4), fill=col, outline=INK, width=max(3, int(w / 380)))
    text_c(d, (bx, by + size * 0.04), label, f, (255, 255, 255))


# ---------------------------------------------------------------- chart types
def draw_line(img, d, ch, area, t, dur, w, vertical, events):
    x0, y0, x1, y1 = area
    pts = ch["points"]
    vals = [v for _, v in pts]
    vmin = min(0.0, min(vals))
    vmax = max(vals) * 1.18 if max(vals) > 0 else 1.0
    n = len(pts)
    xs = [x0 + (x1 - x0) * (i + 0.5) / n for i in range(n)]

    def Y(v):
        return y1 - (v - vmin) / (vmax - vmin) * (y1 - y0)

    lw = max(5, int(w / 110))
    for k in range(1, 4):
        gy = y0 + (y1 - y0) * k / 4
        d.line([(x0, gy), (x1, gy)], fill=(228, 214, 190), width=max(2, lw // 3))
    d.line([(x0 - 10, y1), (x1 + 10, y1)], fill=INK, width=lw)
    lf = F(w * (0.046 if vertical else 0.024))
    for (label, _), x in zip(pts, xs):
        text_c(d, (x, y1 + lf.size * 0.9), label, lf, INK)
    grow = 0.62 * dur
    p = ease_out(t / grow) * (n - 1)
    path = []
    for i in range(n):
        if i <= p:
            path.append((xs[i], Y(vals[i])))
        elif i - 1 < p:
            f_ = p - (i - 1)
            path.append((xs[i - 1] + (xs[i] - xs[i - 1]) * f_, Y(vals[i - 1] + (vals[i] - vals[i - 1]) * f_)))
            break
    col = PALETTE[0] if trend(ch) == "down" else PALETTE[3]
    if len(path) >= 2:
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.polygon(path + [(path[-1][0], y1), (path[0][0], y1)], fill=col + (60,))
        ld.line(path, fill=col + (70,), width=lw * 4, joint="curve")  # soft glow
        img.paste(layer, (0, 0), layer)
        d.line([(x + 3, y + 4) for x, y in path], fill=INK, width=lw + 6, joint="curve")
        d.line(path, fill=col, width=lw + 2, joint="curve")
    vf = F(w * (0.054 if vertical else 0.027))
    for i in range(n):
        if i <= p + 1e-6:
            local = spring((t - grow * i / max(1, n - 1)) / 0.35)
            r = lw * 1.6 * max(0.0, local)
            x, y = xs[i], Y(vals[i])
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255), outline=INK, width=max(3, lw // 2))
            if local > 0.3:
                text_c(d, (x, y - vf.size * 1.05), fmt(vals[i], ch["prefix"], ch["suffix"]), vf, (255, 255, 255),
                       stroke=max(4, int(vf.size / 7)))
    if path:
        hx, hy = path[-1]
        rr = lw * 2.2 * (1 + 0.2 * math.sin(t * 9))
        d.ellipse((hx - rr, hy - rr, hx + rr, hy + rr), fill=col, outline=INK, width=max(3, lw // 2))
    idx, change = biggest_change(vals)
    if idx is not None and abs(change) >= 15:
        t_hit = grow * (idx + 1) / max(1, n - 1)
        if t >= t_hit:
            events.setdefault("callout", t_hit)
            mx = (xs[idx] + xs[idx + 1]) / 2
            my = (Y(vals[idx]) + Y(vals[idx + 1])) / 2
            callout(d, mx, my, change, t - t_hit, w, vertical)


def draw_bar(img, d, ch, area, t, dur, w, vertical, events):
    x0, y0, x1, y1 = area
    pts = ch["points"]
    vals = [v for _, v in pts]
    vmax = max(max(vals), 1e-9) * 1.18
    n = len(pts)
    lw = max(5, int(w / 160))
    slot = (x1 - x0) / n
    bw = slot * 0.62
    d.line([(x0 - 10, y1), (x1 + 10, y1)], fill=INK, width=lw + 2)
    lf = F(w * (0.044 if vertical else 0.024))
    vf = F(w * (0.052 if vertical else 0.028))
    top = vals.index(max(vals))
    for i, (label, v) in enumerate(pts):
        cx = x0 + slot * (i + 0.5)
        local = spring((t - i * 0.18) / 0.7)
        hgt = max(0.0, (y1 - y0) * (v / vmax) * local)
        col = PALETTE[i % len(PALETTE)]
        if hgt > 12:
            rad = int(min(16, hgt / 2 - 1))
            d.rounded_rectangle((cx - bw / 2 + 8, y1 - hgt + 8, cx + bw / 2 + 8, y1), radius=rad, fill=INK)
            d.rounded_rectangle((cx - bw / 2, y1 - hgt, cx + bw / 2, y1), radius=rad, fill=col, outline=INK,
                                width=lw)
            if hgt > lw * 6:
                d.rounded_rectangle((cx - bw / 2 + lw * 2, y1 - hgt + lw * 2, cx - bw / 2 + lw * 4, y1 - lw * 2),
                                    radius=lw, fill=tuple(min(255, c + 60) for c in col))  # shine
        elif hgt > 1:
            d.rectangle((cx - bw / 2, y1 - hgt, cx + bw / 2, y1), fill=col, outline=INK, width=2)
        text_c(d, (cx, y1 + lf.size * 0.9), label, lf, INK)
        if local > 0.08:
            yv = y1 - hgt - vf.size * 0.85
            if i == top and t > 0.9 + i * 0.18:
                events.setdefault("winner", 0.9 + i * 0.18)
                burst(d, cx, yv, vf.size * 1.25, (255, 214, 64), t)
            text_c(d, (cx, yv), fmt(v * min(1.0, local), ch["prefix"], ch["suffix"]), vf, (255, 255, 255),
                   stroke=max(4, int(vf.size / 7)))
    idx, change = biggest_change(vals)
    if idx is not None and abs(change) >= 25:
        t_hit = 0.9 + (idx + 1) * 0.18 + 0.3
        if t >= t_hit:
            events.setdefault("callout", t_hit)
            cx = x0 + slot * (idx + 1.0)  # between the two bars
            hgt = (y1 - y0) * (max(vals[idx], vals[idx + 1]) / vmax)
            callout(d, cx, y1 - hgt - vf.size * 0.6, change, t - t_hit, w, vertical, above=True)


def draw_versus(img, d, ch, area, t, dur, w, vertical, events):
    """Horizontal ranking: who is bigger? Bars race to their value, the winner gets a crown."""
    x0, y0, x1, y1 = area
    pts = sorted(ch["points"], key=lambda p: -p[1])
    vmax = max(max(v for _, v in pts), 1e-9)
    n = len(pts)
    row = (y1 - y0) / n
    bh = row * 0.58
    nf = F(min(row * 0.36, w * (0.05 if vertical else 0.034)))
    vf = F(min(row * 0.34, w * (0.046 if vertical else 0.03)))
    name_w = max(d.textlength(lbl, font=nf) for lbl, _ in pts) + nf.size * 0.6
    bx0 = x0 + name_w
    lw = max(4, int(w / 220))
    for i, (label, v) in enumerate(pts):
        cy = y0 + row * (i + 0.5)
        local = spring((t - i * 0.2) / 0.8)
        length = max(0.0, (x1 - bx0 - vf.size * 4) * v / vmax * local)
        col = PALETTE[i % len(PALETTE)]
        d.text((bx0 - nf.size * 0.3, cy), label, font=nf, fill=INK, anchor="rm")
        if length > 10:
            d.rounded_rectangle((bx0 + 7, cy - bh / 2 + 7, bx0 + length + 7, cy + bh / 2 + 7), radius=int(bh / 3),
                                fill=INK)
            d.rounded_rectangle((bx0, cy - bh / 2, bx0 + length, cy + bh / 2), radius=int(bh / 3), fill=col,
                                outline=INK, width=lw)
        if local > 0.05:
            d.text((bx0 + length + vf.size * 0.4, cy), fmt(v * min(1.0, local), ch["prefix"], ch["suffix"]),
                   font=vf, fill=(255, 255, 255), stroke_width=max(4, int(vf.size / 7)), stroke_fill=INK,
                   anchor="lm")
        if i == 0 and t > 1.2:
            events.setdefault("winner", 1.2)
            s = spring((t - 1.2) / 0.4)
            cx = bx0 - nf.size * 0.3 - d.textlength(label, font=nf) / 2
            cyy, r = cy - nf.size * 1.05, nf.size * 0.5 * s
            if r > 2:
                crown = [(cx - r, cyy + r * 0.6), (cx - r, cyy - r * 0.3), (cx - r * 0.5, cyy + r * 0.1),
                         (cx, cyy - r * 0.6), (cx + r * 0.5, cyy + r * 0.1), (cx + r, cyy - r * 0.3),
                         (cx + r, cyy + r * 0.6)]
                d.polygon(crown, fill=(255, 205, 50), outline=INK)


def draw_donut(img, d, ch, area, t, dur, w, vertical, events):
    x0, y0, x1, y1 = area
    pts = sorted(ch["points"], key=lambda p: -p[1])
    tot = sum(v for _, v in pts)
    cx = (x0 + x1) / 2 if vertical else x0 + (x1 - x0) * 0.36
    cy = (y0 + y1) / 2 - (y1 - y0) * (0.12 if vertical else 0.0)
    r = min((x1 - x0) * (0.42 if vertical else 0.3), (y1 - y0) * (0.36 if vertical else 0.48))
    sweep = ease_out(t / (0.55 * dur)) * 360
    a = -90.0
    lw = max(4, int(w / 240))
    d.ellipse((cx - r + 8, cy - r + 8, cx + r + 8, cy + r + 8), fill=INK)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(236, 226, 206), outline=INK, width=lw)  # empty ring first
    for i, (label, v) in enumerate(pts):
        ang = v / tot * 360
        end = min(a + ang, -90 + sweep)
        if end > a:
            d.pieslice((cx - r, cy - r, cx + r, cy + r), a, end, fill=PALETTE[i % len(PALETTE)], outline=INK,
                       width=lw)
        a += ang
    ri = r * 0.55
    d.ellipse((cx - ri, cy - ri, cx + ri, cy + ri), fill=CREAM, outline=INK, width=lw)
    big = pts[0]
    pf = F(ri * 0.62)
    share = big[1] / tot * 100 * ease_out(t / (0.55 * dur))
    text_c(d, (cx, cy - ri * 0.1), f"{share:.0f}%", pf, PALETTE[0], stroke=max(3, int(pf.size / 10)))
    sf = F(ri * 0.22)
    text_c(d, (cx, cy + ri * 0.45), big[0].upper()[:12], sf, INK)
    # legend
    lf = F(w * (0.038 if vertical else 0.026))
    lx = x0 + (x1 - x0) * (0.1 if vertical else 0.7)
    ly = (cy + r + lf.size * 1.6) if vertical else y0 + (y1 - y0) * 0.15
    for i, (label, v) in enumerate(pts):
        if t < 0.4 + i * 0.25:
            continue
        yy = ly + i * lf.size * 1.5
        xx = lx if not vertical else lx + (i % 2) * (x1 - x0) * 0.45
        if vertical:
            yy = ly + (i // 2) * lf.size * 1.5
        d.rounded_rectangle((xx, yy - lf.size * 0.45, xx + lf.size * 0.9, yy + lf.size * 0.45), radius=6,
                            fill=PALETTE[i % len(PALETTE)], outline=INK, width=3)
        d.text((xx + lf.size * 1.2, yy), f"{label} {v / tot * 100:.0f}%", font=lf, fill=INK, anchor="lm")
    if t > 0.55 * dur:
        events.setdefault("winner", 0.55 * dur)


def short_label(label, n=18):
    """Shortens at a word boundary ('OVERHEATING REPORTS IN THE US' -> 'OVERHEATING REPORTS'), never mid-word."""
    label = " ".join(str(label).split())
    if len(label) <= n:
        return label
    out = ""
    for word in label.split():
        if len((out + " " + word).strip()) > n:
            break
        out = (out + " " + word).strip()
    words = out.split()
    while len(words) > 1 and words[-1].lower() in ("in", "of", "the", "and", "for", "to", "at", "by", "on", "a",
                                                   "an", "per", "with", "from", "&"):
        words.pop()  # no dangling 'in' / 'of'
    return " ".join(words) or label[:n]


def _norm_words(s):
    syn = {"yrs": "years", "yr": "year", "mln": "million", "bn": "billion", "m": "million", "b": "billion"}
    ws = re.findall(r"[a-z]+", str(s).lower())
    return {syn.get(x, x).rstrip("s") for x in ws if len(x) > 1 or x in syn}


def counter_title_repeats(ch):
    """A counter shows '$1.5M' and 'OFFER': a title pill saying '$1.5M OFFER' only repeats it."""
    if ch.get("type") != "counter" or not ch.get("points"):
        return False
    label, v = ch["points"][0]
    title = str(ch.get("title", ""))
    nums = re.findall(r"\d[\d.,]*", title)
    shown = fmt(v, ch.get("prefix", ""), ch.get("suffix", ""))
    same_num = any(n.rstrip(".,") in shown.replace(",", "") or n.replace(",", "") in shown.replace(",", "")
                   for n in nums)
    return bool(nums) and same_num and _norm_words(title) <= (_norm_words(label) | _norm_words(shown))


COUNTER_ROLL = 2.8   # seconds the counter rolls up (a 5 s roll of 600,000,000,000 digits loses the viewer)
SCALES = ((1e12, "T"), (1e9, "B"), (1e6, "M"))


def humanize(ch):
    """A chart of raw big numbers (600000000000) is shown as 600B: readable at a glance, big on screen.
    Only when the writer gave no unit; returns a new chart dict."""
    vals = []
    for p in ch.get("points") or []:
        try:
            vals.append(abs(float(p[1])))
        except (TypeError, ValueError, IndexError):
            return ch
    suf = str(ch.get("suffix") or "").strip()
    if not vals or suf or min(vals) < 1e6:
        return ch
    div, unit = next((d, u) for d, u in SCALES if max(vals) >= d or d == 1e6)  # '$4.8B, $0.9B', not '$4,800M'
    if min(vals) / div < 0.01:
        return ch  # the small values would read as 0
    out = dict(ch)
    out["points"] = [[p[0], round(float(p[1]) / div, 2)] for p in ch["points"]]
    out["suffix"] = unit
    return out


def draw_counter(img, d, ch, area, t, dur, w, vertical, events):
    x0, y0, x1, y1 = area
    label, v = ch["points"][0]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    roll = min(0.6 * dur, COUNTER_ROLL)  # the number lands fast, then the camera keeps it alive
    p = ease_out(t / roll)
    for k in range(16):  # rotating rays
        a0 = t * 0.4 + k * math.pi / 8
        rr = max(x1 - x0, y1 - y0)
        d.polygon([(cx, cy), (cx + math.cos(a0) * rr, cy + math.sin(a0) * rr),
                   (cx + math.cos(a0 + 0.18) * rr, cy + math.sin(a0 + 0.18) * rr)], fill=(250, 220, 160))
    s = fmt(v * p, ch["prefix"], ch["suffix"])
    size = (x1 - x0) * (0.34 if vertical else 0.22)  # the number is the star of this chart
    f = F(size)
    while d.textlength(fmt(v, ch["prefix"], ch["suffix"]), font=f) > (x1 - x0) * 0.9 and size > 20:
        size -= 4
        f = F(size)
    pop = 1 + 0.08 * math.sin(min(1.0, max(0.0, (t - roll) / 0.3)) * math.pi)
    f = F(size * pop)
    text_c(d, (cx + 8, cy + 8), s, f, INK)
    text_c(d, (cx, cy), s, f, PALETTE[0] if trend(ch) == "down" else PALETTE[2], stroke=max(5, int(size / 14)))
    # no label when the number already says it ('86 yrs' + 'YEARS') or the label is only a number ('600B' + '600')
    if re.search(r"[A-Za-z]", str(label)) and not (
            _norm_words(label) and _norm_words(label) <= _norm_words(fmt(v, ch["prefix"], ch["suffix"]))):
        ls = size * 0.32  # (no label when the number already says it: '86 yrs' + 'YEARS')
        lf = F(ls)
        while d.textlength(label.upper(), font=lf) > (x1 - x0) * 0.92 and ls > 14:  # the label always fits
            ls -= 2
            lf = F(ls)
        text_c(d, (cx, cy + size * 0.85), label.upper(), lf, INK)
    if t > roll:
        events.setdefault("winner", roll)


DRAW = {"line": draw_line, "bar": draw_bar, "versus": draw_versus, "donut": draw_donut, "counter": draw_counter}


# ---------------------------------------------------------------- render
HOLD_START = 3.2    # by now the chart has built up; after this the camera keeps the picture alive
HOLD_CUT = 3.5      # a hold longer than this gets a cut to a closer framing of the chart halfway through


def hold_camera(t, sec, area, w, h):
    """The camera of _hold_camera, kept honest: the title at the top is never cut off and (wide charts) the
    last bar never slides under the presenter on the right (both seen in the Furby video, 21 Dec 2026)."""
    z, cx, cy = _hold_camera(t, sec, area, w, h)
    if z <= 1.0005:
        return z, cx, cy
    vw, vh = w / z, h / z
    cy = min(cy, h * 0.03 + vh / 2)
    if w > h and area[2] < w * 0.8:
        cx = max(cx, area[2] - w * 0.735 / z + vw / 2)
    return z, cx, cy


def _hold_camera(t, sec, area, w, h):
    """(zoom, centre_x, centre_y) for a chart that has finished animating: a slow push-in, and on long holds
    a cut to a closer framing of the chart (a still chart for 5+ seconds is where viewers swipe away)."""
    t0 = min(HOLD_START, sec * 0.5)
    if t <= t0:
        return 1.0, w / 2, h / 2
    cx, cy = (area[0] + area[2]) / 2, (area[1] + area[3]) / 2
    span = sec - t0
    if span > HOLD_CUT:
        mid = t0 + span / 2
        if t < mid:
            p = (t - t0) / (mid - t0)
            return 1.0 + 0.05 * p, w / 2 + (cx - w / 2) * p * 0.3, h / 2 + (cy - h / 2) * p * 0.3
        p = (t - mid) / max(1e-6, sec - mid)
        return (1.16 if h > w else 1.09) + 0.05 * p, cx, cy
    p = (t - t0) / max(1e-6, span)
    return 1.0 + 0.06 * p, w / 2 + (cx - w / 2) * p * 0.3, h / 2 + (cy - h / 2) * p * 0.3


def apply_camera(img, zoom, cx, cy):
    if zoom <= 1.0005:
        return img
    w, h = img.size
    cw, ch = w / zoom, h / zoom
    x0 = min(max(0.0, cx - cw / 2), w - cw)
    y0 = min(max(0.0, cy - ch / 2), h - ch)
    return img.resize((w, h), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))


def chart_segment(chart, sec, out, w, h, puppet=None, voice=None, sr=44100, narration=""):
    """Renders the chart (and optionally the puppet reacting beside it). Returns sound-effect events
    as [(seconds, 'pop'|'ding')] relative to the start of the segment."""
    chart = humanize(chart)
    vertical = h > w
    frames = max(2, int(round(sec * FPS)))
    has_char = puppet is not None
    if vertical:
        area = (w * 0.07, h * 0.19, w * 0.93, h * 0.60)  # big chart, captions sit below it
    else:
        area = (w * 0.07, h * 0.22, w * (0.70 if has_char else 0.93), h * 0.72)  # axis labels stay above captions
    draw = DRAW.get(chart["type"], draw_line)
    mouths = rig.mouth_levels(voice, sr, FPS, frames) if voice is not None and len(voice) else [0] * frames
    # the presenter reacts to what the number MEANS: a falling line or bad-news narration = stress (shocked,
    # then worried); a big counter or a rising line = good news (amazed, then happy) - never sweat on a record
    import acting  # noqa: PLC0415
    bad = trend(chart) == "down" or acting.valence(narration) <= -1
    emo_main = "shocked" if bad else ("amazed" if chart["type"] == "counter" else "excited")
    pose_main = "point"
    vig = vignette_mask(w, h)
    dark = Image.new("RGB", (w, h), (60, 40, 30))
    events = {}
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-frames:v", str(frames),
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
                             str(out)], stdin=subprocess.PIPE)
    try:
        for fi in range(frames):
            t = fi / FPS
            img = paper(w, h, t)
            d = ImageDraw.Draw(img)
            draw(img, d, chart, area, t, sec, w, vertical, events)
            if not counter_title_repeats(chart):
                title_pill(d, w, h, chart["title"].upper(), t, vertical)
            if chart["source"]:
                sf = F(w * (0.022 if vertical else 0.014))
                d.text((w * 0.04, h * 0.965), "Source: " + chart["source"], font=sf, fill=(130, 116, 100),
                       anchor="lm")
            # the camera moves over the chart only: the presenter stays whole, beside it
            img = apply_camera(img, *hold_camera(t, sec, area, w, h))
            if has_char:
                hit = any(0 <= t - et < 0.8 for et in events.values())
                emo = emo_main if hit else ("worried" if emo_main == "shocked" else "happy")
                spr = puppet.act(t, emo, pose_main if fi < frames * 0.7 else "down", mouths[fi], puppet.blink_at(t))
                size = h * (0.30 if vertical else 0.78)
                scale = size / spr.size[1]
                s2 = spr.resize((int(spr.size[0] * scale), int(size)), Image.BILINEAR)
                ent = ease_out(t / 0.4)  # slides in from the side
                px = int((w * (0.80 if vertical else 0.86)) - s2.size[0] / 2 + (1 - ent) * w * 0.3)
                py = int(h * (0.98 if vertical else 1.02) - s2.size[1])
                img.paste(s2, (px, py), s2)
            img = Image.composite(dark, img, vig)
            proc.stdin.write(img.tobytes())
    finally:
        proc.stdin.close()
        if proc.wait() != 0:
            raise SystemExit("chart render failed")
    sfx = []
    if "callout" in events:
        sfx.append((events["callout"], "pop"))
    if "winner" in events:
        sfx.append((events["winner"], "ding"))
    return sfx
