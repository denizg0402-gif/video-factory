"""Ara çekim masası - full-screen inserts between the shots of the speaker.

A story told by one character in one room gets still after a minute, however much the camera moves. Story channels cut
away: the number fills the screen, the thing itself fills the screen, the year rolls forward. This desk does that by
itself, from the words of the narrator and their exact times, for every script (AI, library, bank):

    number    '$10 billion' counts up between growing stacks of money; '600 stores' above a row of 600-ish shops
    share     '43 percent' fills a ring
    year      'In 1998 ...' rolls from the last year of the story to this one on a time line
    hero      a thing that would pop up small beside the head is shown big: it falls in, stands before its own name, or
              (when there are many) marches past
    words     a very short sentence ('Nobody wanted it.') fills the screen, each word landing when it is spoken

Everything is drawn by our own code (no image quota, no licence). The narrator's words are never changed or repeated
in other words: a number and its label are the words that are being said. Captions stay on top, so their zone is free.
"""
import math
import random
import re

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import objects

FPS = 30
INK = (28, 24, 30)
WIPE = 3.4 / FPS                  # half of the coloured swipe that covers the cut
GAP = {"long": 7.0, "short": 6.0}    # seconds of story between the end of one insert and the start of the next
FIRST = {"long": 6.0, "short": 4.2}  # the opening belongs to the character and the opening words
MOST_HERO = 18                    # per video

# background, a lighter tone of it, accent (numbers), text on it
THEMES = {"navy": ((24, 38, 78), (36, 56, 110), (255, 205, 70), (255, 255, 255)),
          "teal": ((14, 88, 98), (24, 114, 124), (255, 216, 104), (255, 255, 255)),
          "green": ((24, 98, 64), (36, 124, 82), (255, 222, 92), (255, 255, 255)),
          "red": ((150, 34, 40), (180, 50, 52), (255, 232, 170), (255, 255, 255)),
          "purple": ((72, 42, 122), (94, 60, 152), (255, 206, 84), (255, 255, 255)),
          "orange": ((214, 98, 32), (232, 126, 54), (255, 246, 214), (255, 255, 255)),
          "cream": ((246, 234, 210), (236, 220, 188), (214, 58, 42), INK)}
CALM = ("navy", "teal", "purple", "orange", "cream")
SCALE = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}
CROWD = {"people", "customers", "users", "employees", "workers", "subscribers", "viewers", "fans", "families", "players",
         "shoppers", "children", "kids", "drivers", "passengers", "investors", "members", "guests", "buyers", "women", "men",
         "americans", "visitors", "readers", "staff", "engineers", "households", "partners", "readers", "jobs"}
SMALL = {"of", "the", "a", "an", "in", "on", "for", "and", "to", "at", "per", "its", "their", "his", "her", "every", "each",
         "from", "by", "with", "that", "than", "more", "as"}
LEADS = {"of", "in", "a", "per", "worth", "for", "every", "each", "from"}   # words that begin a description of a number
DOWN = re.compile(r"^(lost|lose|loses|losing|loss|losses|fell|fall|falls|dropped|drop|debt|debts|collapsed|shrank|crashed|"
                  r"fined|fine|owed|cut|fired|closed|bankrupt|worthless|vanished|gone|sank|down)$")

MONTHS = {"january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
          "december"}
OPENERS = {"in", "by", "until", "since", "of", "late", "early"}

STATE = {"clock": 0.0, "last": -99.0, "year": None, "heroes": {}, "count": 0, "recent": [], "said": []}   # one video per process


def reset():
    STATE.update(clock=0.0, last=-99.0, year=None, heroes={}, count=0, recent=[], said=[])


# ---------------------------------------------------------------- what to show, and when
def _bare(tok):
    return str(tok).strip(" .,!?;:\"'()\u201c\u201d\u2018\u2019\u2014\u2013").lower()


def _ends(tok, marks=".!?"):
    return bool(re.search(rf"[{re.escape(marks)}][\"'\u201d\u2019)]*$", str(tok).strip()))


def _spread(words):
    """The voice service sometimes returns '$10 billion' as one word: split, sharing the time."""
    out = []
    for tok, s, e in words:
        parts = str(tok).split()
        for k, p in enumerate(parts):
            out.append((p, s + (e - s) * k / len(parts), s + (e - s) * (k + 1) / len(parts)))
    return out


def _is_year(tok):
    return re.fullmatch(r"(1[789]|20)\d\d", _bare(tok)) is not None


def read_number(ws, i):
    """The number that starts at word i: {'value','prefix','suffix','kind','noun','label','end','last'} or None."""
    tok = _bare(ws[i][0])
    m = re.fullmatch(r"([$\u00a3\u20ac])?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(%)?", tok)
    if not m:
        return None
    if ws[i][0].strip().endswith("-") or (i and re.search(r"\d,?$", str(ws[i - 1][0])) and not _ends(ws[i - 1][0], ".!?,")):
        return None
    value = float(m.group(2).replace(",", "") + (m.group(3) or ""))
    prefix, suffix, last = m.group(1) or "", "", i
    decimals = min(2, len(m.group(3) or ".") - 1)
    closed = _ends(ws[i][0], ".!?,;:")   # the clause is over: the next word has nothing to do with the number
    nxt = _bare(ws[i + 1][0]) if i + 1 < len(ws) and not closed else ""
    if m.group(4) or nxt in ("percent", "%"):
        last = i + (0 if m.group(4) else 1)
        kind, suffix = "share", "%"
    elif nxt in SCALE:
        last, suffix = i + 1, " " + nxt.upper()
        kind = "money" if prefix else "count"
        closed = _ends(ws[last][0], ".!?,;:")
        after = _bare(ws[last + 1][0]) if last + 1 < len(ws) and not closed else ""
        if after in ("dollars", "pounds", "euros"):
            kind, last = "money", last + 1
            prefix = prefix or {"dollars": "$", "pounds": "\u00a3", "euros": "\u20ac"}[after]
    elif prefix or nxt in ("dollars", "pounds", "euros"):
        kind = "money"
        if not prefix:
            prefix, last = {"dollars": "$", "pounds": "\u00a3", "euros": "\u20ac"}[nxt], i + 1
        elif nxt in ("thousand", "hundred"):
            return None
    elif _is_year(tok) and "," not in tok:
        return None
    else:
        kind = "count"
    real = value * SCALE.get(suffix.strip().lower(), 1)
    if (kind == "money" and real < 100) or (kind == "count" and real < 20) or (kind == "share" and value < 1):
        return None   # '3 friends' is no spectacle
    # the label: the words that follow, only when the whole phrase is short enough to be shown complete
    label, noun, k = [], "", last
    while not _ends(ws[k][0], ".!?,;:\u2014") and k + 1 < len(ws):
        k += 1
        label.append(ws[k][0].strip(" .,!?;:\"\u201c\u201d\u2014"))
        if len(label) > 5:
            break
    if kind == "count":
        for j in range(last + 1, min(last + 4, len(ws))):
            if _ends(ws[j - 1][0], ".!?,;:"):
                break
            b = _bare(ws[j][0])
            if b in CROWD or objects.KEYWORDS.get(b):
                noun = b
                break
        if not noun and not suffix and not label:
            return None
        near = _bare(ws[last + 1][0]) if last + 1 < len(ws) and not _ends(ws[last][0], ".!?,;:") else ""
        if near in ("degrees", "percent", "times", "years", "days", "weeks", "months", "hours", "minutes", "seconds", "miles",
                    "feet", "meters", "a", "p", "am", "pm", "o'clock") and not noun:
            noun = near
        if re.fullmatch(r"(1st|2nd|3rd|\d+th)", near):
            return None
    if len(label) > 5 or sum(len(x) + 1 for x in label) > 34:
        label = [ws[last + 1][0].strip(" .,!?;:\"")] if noun and _bare(ws[last + 1][0]) == noun else []
    if label and _bare(label[0]) not in LEADS and _bare(label[0]) != noun:
        label = [noun] if noun else []   # '$5 million before anybody noticed' : not a description of the money
    if noun and len(label) > 1 and _bare(label[0]) == noun and _bare(label[1]) not in LEADS | {"on", "old"}:
        label = label[:1]                    # '220,000 people did fly' : PEOPLE
    while label and _bare(label[-1]) in SMALL:
        label.pop()
    if label and _bare(label[-1]) in ("them", "it", "that", "this", "which", "him", "her", "us"):
        label = []
    if len(label) == 1 and _bare(label[0]) in SMALL:
        label = []
    return {"value": value, "decimals": decimals, "comma": "," in m.group(2), "prefix": prefix, "suffix": suffix,
            "kind": kind, "noun": noun, "label": " ".join(label).upper(), "last": last, "real": real,
            "t": ws[i][1], "end": ws[last][2]}


def candidates(words, sec, pops=(), marked=()):
    """Every moment of a scene that could fill the screen: [(points, t0, t1, item)]."""
    ws, out = _spread(words), []
    for i in range(len(ws)):
        n = read_number(ws, i)
        if n:
            before = [_bare(w[0]) for w in ws[max(0, i - 6):i]]
            if _bare(ws[i - 1][0]) in ("number", "no", "chapter", "windows", "route", "size") if i else False:
                continue
            low = any(DOWN.match(b) for b in before)
            big = math.log10(max(10.0, n["real"]))
            pts = {"money": 6 + big / 4, "share": 6.5, "count": 4 + big / 4}[n["kind"]] + (1 if n["label"] else 0)
            t0 = n["t"] - 0.22
            t1 = max(t0 + 1.9, min(t0 + 2.7, n["end"] + 0.75))
            out.append((pts, t0, t1, dict(n, show=n["kind"] if n["kind"] != "share" or n["value"] <= 100 else "count", low=low)))
        elif _is_year(ws[i][0]) and i and _bare(ws[i - 1][0]) in OPENERS | MONTHS:
            opens = i < 4 or any(_ends(w[0]) for w in ws[max(0, i - 3):i])   # 'In 1998 ...' opens a new moment
            if opens:
                month = next((_bare(w[0]) for w in ws[max(0, i - 2):i] if _bare(w[0]) in MONTHS), "")
                t0 = ws[i][1] - 0.35
                out.append((4.6, t0, t0 + 1.8, {"show": "year", "value": int(_bare(ws[i][0])), "label": month.upper()}))
    for t, name in pops:
        near = min(ws, key=lambda w: abs(w[1] - t - 0.05), default=("", 0, 0))
        said = _bare(near[0]) if abs(near[1] - t - 0.05) < 0.2 else ""
        out.append((5.2 if name in marked else 3.6, t - 0.08, t + 1.6,
                    {"show": "hero", "name": name, "pop": (t, name), "said": said}))
    a = 0
    for i, w in enumerate(ws):                    # a very short sentence: its words land one by one
        if not _ends(w[0]):
            continue
        s, a = ws[a:i + 1], i + 1
        text = " ".join(x[0] for x in s)
        if 2 <= len(s) <= 5 and 7 <= len(text) <= 30 and a > len(s) and _bare(s[0][0]) not in ("at", "from", "of", "in", "with", "a", "perhaps", "other") \
                and not re.search(r" of (it|them|that)\W*$", text) and not re.search(r"\d|comment|subscribe|tell us", text, re.I) \
                and s[-1][2] - s[0][1] < 2.4:
            low = any(DOWN.match(_bare(x[0])) for x in s) or _bare(s[0][0]) in ("no", "nobody", "nothing", "never")
            out.append((4.4, s[0][1] - 0.12, max(s[-1][2] + 0.6, s[0][1] + 1.3),
                        {"show": "words", "low": low, "words": [(x[0].strip(" \"\u201c\u201d"), x[1]) for x in s]}))
    return [(p, max(0.0, a), b, it) for p, a, b, it in out]


def plan(words, sec, pops=(), marks=(), start=0.0, end=None, vertical=False, avoid=(), state=STATE, people=True):
    """The inserts of one scene: [(t0, t1, item)], in order. `state` keeps the distance between inserts across scenes, the
    last year of the story and the things already shown big. avoid: moments that must stay visible (a gag)."""
    kind = "short" if vertical else "long"
    base, end = state["clock"], sec if end is None else end
    chosen = []
    marked = {m[1] for m in marks or []}
    tired = {show: 1.6 - 0.5 * k for k, show in reversed(list(enumerate(state["recent"][:3])))}   # not the same kind again
    ranked = [(p - tired.get(it["show"], 0), a, b, it) for p, a, b, it in candidates(words, sec, pops, marked)]
    for pts, t0, t1, item in sorted(ranked, key=lambda c: (-c[0], c[1])):
        if t1 > end - 0.55:                       # no half-second shot after it: the insert ends the scene
            if end < sec - 0.01 or t0 > end - 1.25:
                continue
            t1 = end
        if t0 < 0.5 and start <= 0:
            t0 = 0.0                              # no half-second shot before it either: the scene begins with it
        if t0 < max(start, 0.0) or base + t0 < FIRST[kind] or t1 - t0 < 1.2:
            continue
        if any(t0 - 0.9 < a < t1 + 0.1 for a in avoid):
            continue
        if base + t0 - state["last"] < GAP[kind]:
            continue
        if any(t0 - b < GAP[kind] and a - t1 < GAP[kind] for a, b, _ in chosen):
            continue
        if item["show"] == "hero":
            name = objects.ALIAS.get(item["name"], item["name"])
            if state["heroes"].get(name, 0) >= 1 or len(state["heroes"]) >= MOST_HERO:
                continue
        if item["show"] == "words":
            line = " ".join(_bare(x) for x, _ in item["words"])
            if line in state.setdefault("said", []) or any(line == " ".join(_bare(x) for x, _ in c[2].get("words", [])) for c in chosen):
                continue                          # a line that returns is a refrain for the ear, not a second big sign
        if item["show"] == "year":
            if state["year"] is not None and abs(item["value"] - state["year"]) < 1:
                continue
        chosen.append((round(t0, 3), round(t1, 3), item))
    chosen.sort(key=lambda c: c[0])
    rnd = random.Random(int(base * 10) + len(words))
    for t0, t1, item in chosen:
        if item["show"] == "hero":
            name = objects.ALIAS.get(item["name"], item["name"])
            state["heroes"][name] = state["heroes"].get(name, 0) + 1
            word = item.get("said") or ""
            many = word.endswith("s") and not word.endswith("ss") and len(word) > 3
            turn = sum(state["heroes"].values()) % 3
            item["way"] = "parade" if many else ("drop", "word", "stage")[turn] if 3 <= len(word) <= 12 else ("drop", "stage")[turn % 2]
        if item["show"] == "year":
            item["from"] = state["year"]
        if item["show"] == "words":
            state.setdefault("said", []).append(" ".join(_bare(x) for x, _ in item["words"]))
            item["words"] = [(x, x_t - t0) for x, x_t in item["words"]]
        state["recent"] = [item["show"]] + state["recent"][:2]
        state["count"] += 1
        item["theme"] = theme_for(item, state["count"])
        item["texture"] = ("rays", "dots", "stripes")[state["count"] % 3]
        item["peek"] = bool(people) and item["show"] not in ("year", "words") and item.get("way") not in ("parade", "word") \
            and rnd.random() < 0.6
    for tok, *_ in _spread(words):
        if _is_year(tok):
            state["year"] = int(_bare(tok))
    if chosen:
        state["last"] = base + chosen[-1][1]
    state["clock"] = base + sec
    return chosen


def theme_for(item, n):
    if item.get("low"):
        return "red"
    if item["show"] == "money":
        return "green"
    if item["show"] == "year":
        return "cream"
    return CALM[n % len(CALM)]


def windows(cuts, show=None):
    return [(a, b) for a, b, item in cuts if show in (None, item["show"])]


def sounds(cuts, sec=9e9):
    ev = []
    for t0, t1, item in cuts:
        ev.append((max(0.0, t0 - WIPE), "swish"))
        if item["show"] == "money":
            ev.append((t0 + 0.75, "slide_down" if item.get("low") else "kaching"))
        elif item["show"] in ("count", "share"):
            ev.append((t0 + 0.75, "ding" if not item.get("low") else "boom"))
        elif item["show"] == "year":
            ev += [(t0 + 0.15 + 0.12 * k, "tick") for k in range(5)]
        elif item["show"] == "words":
            ev += [(t0 + x_t, "tick" if k < len(item["words"]) - 1 else "boom") for k, (_x, x_t) in enumerate(item["words"])]
        else:
            ev.append((t0 + (0.2 if item.get("way") == "drop" else 0.05), "boom" if item.get("way") == "drop" else "pop"))
        if t1 < sec - 0.05:
            ev.append((max(0.0, t1 - WIPE), "swish"))
    return ev


# ---------------------------------------------------------------- drawing
_cache = {}


def _font(size):
    import fx
    size = max(10, int(size))
    if ("font", size) not in _cache:
        _cache["font", size] = ImageFont.truetype(fx.big_font_path(), size)
    return _cache["font", size]


def _ease(t):
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def _spring(t):
    t = min(1.0, max(0.0, t))
    return 1 - math.exp(-6 * t) * math.cos(9 * t) if t < 1 else 1.0


def backdrop(w, h, theme, texture):
    """The stage: a flat colour with rays, dots or stripes and a pool of light, a bit larger than the picture so the
    camera can move over it. Drawn once per theme and size."""
    key = ("bg", w, h, theme, texture)
    if key in _cache:
        return _cache[key]
    a, b, _acc, _txt = THEMES[theme]
    W, H = int(w * 1.12), int(h * 1.12)
    S = 2 if W * H < 1.6e6 else 1
    img = Image.new("RGB", (W * S, H * S), a)
    d = ImageDraw.Draw(img)
    if texture == "rays":
        cx, cy, r = W * S / 2, H * S * 0.42, (W + H) * S
        for k in range(16):
            q = k * math.pi / 8
            d.polygon([(cx, cy), (cx + math.cos(q) * r, cy + math.sin(q) * r),
                       (cx + math.cos(q + 0.19) * r, cy + math.sin(q + 0.19) * r)], fill=b)
    elif texture == "dots":
        step = int(max(W, H) * S * 0.034)
        for j, y in enumerate(range(0, H * S + step, step)):
            edge = abs(y / (H * S) - 0.42)
            r = step * (0.12 + 0.34 * min(1.0, edge * 1.7))   # bigger towards the edges: a printed comic page
            for x in range((j % 2) * step // 2, W * S + step, step):
                d.ellipse((x - r, y - r, x + r, y + r), fill=b)
    else:
        step = int(max(W, H) * S * 0.055)
        for x in range(-H * S - step, W * S + step * 2, step * 2):
            d.polygon([(x, H * S), (x + step, H * S), (x + step + H * S, 0), (x + H * S, 0)], fill=b)
    if S > 1:
        img = img.resize((W, H), Image.LANCZOS)
    small = Image.new("L", (W // 8, H // 8), 0)
    ImageDraw.Draw(small).ellipse((W // 8 * 0.12, -H // 8 * 0.05, W // 8 * 0.88, H // 8 * 0.86), fill=150)
    glow = small.filter(ImageFilter.GaussianBlur(max(3, W // 70))).resize((W, H), Image.BILINEAR)
    light = Image.blend(img, Image.new("RGB", (W, H), (255, 255, 255)), 0.2)
    dark = Image.blend(img, Image.new("RGB", (W, H), (0, 0, 0)), 0.2 if theme != "cream" else 0.07)
    img = Image.composite(light, dark, glow)
    for k in [k for k in _cache if k[0] == "bg"][:-5]:
        del _cache[k]
    _cache[key] = img
    return img


def _stage(w, h, item, t, sec):
    """The backdrop with a slow push-in and a little drift."""
    big = backdrop(w, h, item["theme"], item["texture"])
    q = min(1.0, t / max(0.1, sec))
    vw, vh = big.width * (1 - 0.075 * q), big.height * (1 - 0.075 * q)
    x = (big.width - vw) * (0.5 + 0.35 * math.sin(t * 0.8))
    y = (big.height - vh) * 0.5
    return big.resize((w, h), Image.BILINEAR, box=(x, y, x + vw, y + vh))


def number_text(item, share):
    """'$7.4 BILLION' while it counts; the last picture is exactly the number that is said."""
    v = item["value"] * share
    if share >= 1:
        v = item["value"]
    n = item["decimals"]
    if not n and share < 1 and item["value"] < 10 and item["suffix"]:
        n = 1
    s = f"{v:,.{n}f}" if item["comma"] or item["value"] >= 10000 else f"{v:.{n}f}"
    return f"{item['prefix']}{s}{item['suffix']}"


def _fit(d, text, size, width):
    f = _font(size)
    while d.textlength(text, font=f) > width and size > 16:
        size *= 0.94
        f = _font(size)
    return f, size


def _lines(d, text, size, width, most=2):
    """The label on one or two lines, never cut."""
    f = _font(size)
    if d.textlength(text, font=f) <= width:
        return [text], f, size
    ws = text.split()
    cut = min(range(1, len(ws)), key=lambda k: abs(len(" ".join(ws[:k])) - len(" ".join(ws[k:])))) if len(ws) > 1 else 0
    lines = [" ".join(ws[:cut]), " ".join(ws[cut:])] if cut and most > 1 else [text]
    f, size = _fit(d, max(lines, key=lambda s: d.textlength(s, font=f)), size, width)
    return lines, f, size


def _heavy(d, xy, text, f, fill, size, dark=INK):
    off = max(3, int(size * 0.045))
    st = max(3, int(size * 0.05))
    d.text((xy[0] + off, xy[1] + off), text, font=f, fill=dark, anchor="mm", stroke_width=st, stroke_fill=dark)
    d.text(xy, text, font=f, fill=fill, anchor="mm", stroke_width=st, stroke_fill=dark)


def _label(img, item, cx, y, size, width, t, delay=0.35):
    if not item.get("label") or t < delay:
        return y
    d = ImageDraw.Draw(img)
    lines, f, size = _lines(d, item["label"], size, width)
    up = (1 - _ease((t - delay) / 0.25)) * size * 0.9
    col = THEMES[item["theme"]][3]
    for i, ln in enumerate(lines):
        yy = y + i * size * 1.16 + up
        if col == INK:
            d.text((cx, yy), ln, font=f, fill=INK, anchor="mm")
        else:
            d.text((cx, yy), ln, font=f, fill=col, anchor="mm", stroke_width=max(2, int(size * 0.07)), stroke_fill=INK)
    return y + (len(lines) - 1) * size * 1.16


def _person(k, size):
    key = ("man", k, int(size))
    if key not in _cache:
        import rig
        look = rig.clean_look({}, 100 + k * 13, gender="random")
        _cache[key] = rig.draw_character(look, ("happy", "neutral", "excited", "happy")[k % 4], "down", size=int(size))
    return _cache[key]


def _things(item, size):
    """What the row under a number is made of: people for customers, shops for stores, money for money."""
    if item["show"] == "money":
        return None
    if item.get("noun") in CROWD:
        return [_person(k, size * 1.12) for k in range(9)]
    name = objects.KEYWORDS.get(item.get("noun") or "")
    return [objects.draw(name, int(size))] if name else []


def _row(img, sprites, x0, x1, y, size, t, low=False, delay=0.12):
    """A row that fills up one by one (or empties when the story goes down)."""
    n = max(4, min(9, int((x1 - x0) / (size * (0.86 if len(sprites) == 1 else 0.7)))))
    for k in range(n):
        born = delay + 0.075 * k
        s = _spring((t - born) / 0.35) if t > born else 0.0
        if low and k >= n // 3:
            gone = 0.75 + 0.05 * (n - k)
            s *= 1 - _ease((t - gone) / 0.22)
        if s <= 0.03:
            continue
        spr = sprites[k % len(sprites)]
        x = x0 + (x1 - x0) * (k + 0.5) / n
        bob = math.sin(t * 4 + k * 1.7) * size * 0.018
        spr = spr.resize((max(2, int(spr.width * s)), max(2, int(spr.height * s))), Image.BILINEAR) if abs(s - 1) > 0.01 else spr
        img.paste(spr, (int(x - spr.width / 2), int(y - spr.height + bob)), spr)


def _stacks(img, x0, x1, y, room, t, low):
    """Stacks of bank notes that grow with the counter (or shrink away)."""
    n = 7 if x1 - x0 > room * 2 else 5
    size = min((x1 - x0) / n * 0.98, room * 0.62)
    note = objects.draw("cash", int(size))
    grow = _ease(t / 0.85)
    level = (1 - 0.72 * _ease((t - 0.35) / 0.8)) if low else grow
    lift = size * 0.115
    for k in range(n):
        tall = (0.45 + 0.55 * (k / (n - 1))) if not low else (1 - 0.35 * (k / (n - 1)))
        count = max(1, int(round(level * tall * max(1.0, (room - size * 0.6) / lift))))
        x = x0 + (x1 - x0) * (k + 0.5) / n
        for j in range(min(count, 26)):
            wob = math.sin(j * 2.3 + k) * size * 0.03
            img.paste(note, (int(x - note.width / 2 + wob), int(y - note.height * 0.80 - j * lift)), note)


def _ring(img, cx, cy, r, item, t):
    a, b, acc, _ = THEMES[item["theme"]]
    share = item["value"] / 100 * _ease(t / 0.8)
    S, m = 2, int(r * 1.12)
    lay = Image.new("RGBA", (m * 2 * S, m * 2 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    c, R, lw = m * S, r * S, max(6, int(r * S * 0.035))
    d.ellipse((c - R + lw, c - R + lw * 1.6, c + R + lw, c + R + lw * 1.6), fill=INK + (120,))
    d.ellipse((c - R, c - R, c + R, c + R), fill=tuple(int(v * 0.62) for v in a) + (255,), outline=INK + (255,), width=lw)
    if share > 0.002:
        d.pieslice((c - R, c - R, c + R, c + R), -90, -90 + 360 * share, fill=acc + (255,), outline=INK + (255,), width=lw)
    ri = R * 0.66
    d.ellipse((c - ri, c - ri, c + ri, c + ri), fill=b + (255,), outline=INK + (255,), width=lw)
    lay = lay.resize((m * 2, m * 2), Image.LANCZOS)
    img.paste(lay, (int(cx - m), int(cy - m)), lay)
    d = ImageDraw.Draw(img)
    text = number_text(item, _ease(t / 0.75))
    f, size = _fit(d, number_text(item, 1), r * 0.62, r * 1.08)
    _heavy(d, (cx, cy - size * 0.06), text, f, (255, 255, 255) if item["theme"] != "cream" else acc, size)


def draw_number(img, item, t, sec, w, h, cx):
    vertical = h > w
    d = ImageDraw.Draw(img)
    acc = THEMES[item["theme"]][2]
    room = w * (0.9 if vertical else (0.66 if item.get("peek") else 0.86))
    if item["show"] == "share":
        r = w * 0.36 if vertical else h * 0.295
        cy = h * (0.29 if vertical else 0.37)
        _ring(img, cx, cy, r * _spring(t / 0.4), item, t) if t > 0.03 else None
        _label(img, item, cx, cy + r + h * (0.06 if vertical else 0.085), h * (0.048 if vertical else 0.08), room, t)
        return
    full = number_text(item, 1)
    f, size = _fit(d, full, h * (0.13 if vertical else 0.27), room)
    share = _ease(t / 0.7)
    slam = 1 + 0.10 * math.sin(min(1.0, max(0.0, (t - 0.7) / 0.22)) * math.pi)
    grow = 0.55 + 0.45 * _spring(t / 0.45)
    f2 = _font(size * slam * grow)
    things = [] if item["show"] == "money" else _things(item, h * (0.13 if vertical else 0.27))
    y = h * (0.20 if vertical else 0.24)
    if item["show"] != "money" and not things:   # the number alone: in the middle of the stage
        y = h * (0.34 if vertical else 0.38)
    shake = math.sin(t * 60) * h * 0.006 * max(0.0, 1 - max(0.0, t - 0.7) / 0.25) if 0.7 < t < 0.95 else 0
    text = number_text(item, share)
    _heavy(d, (cx + shake, y), text, f2, acc, size)
    below = _label(img, item, cx, y + size * 0.62 + h * (0.045 if vertical else 0.06), h * (0.044 if vertical else 0.08), room, t)
    floor = h * (0.61 if vertical else 0.82)
    top = max(below + h * (0.04 if vertical else 0.06), y + size * 0.62)
    x0, x1 = cx - room / 2, cx + room / 2
    if item["show"] == "money":
        _stacks(img, x0, x1, floor, floor - top, t, item.get("low"))
    elif things:
        rows = 2 if vertical else 1
        size2 = min((floor - top) / rows * 1.02, h * (0.13 if vertical else 0.27))
        if size2 > h * 0.06:
            for k in range(rows):
                _row(img, _things(item, size2)[k:] or things, x0, x1, floor - (rows - 1 - k) * size2 * 1.04, size2, t, item.get("low"),
                     delay=0.12 + 0.3 * k)


def draw_year(img, item, t, sec, w, h, cx):
    """The years roll from the last date of the story to this one, on a line that slides under a marker."""
    vertical = h > w
    acc = THEMES[item["theme"]][2]
    to = item["value"]
    since = item.get("from")
    since = to - 12 if since is None or abs(since - to) > 120 else since
    q = _ease((t - 0.08) / 0.85)
    q = q * q * (3 - 2 * q)
    now = since + (to - since) * q
    d = ImageDraw.Draw(img)
    y = h * (0.40 if vertical else 0.63)
    step = w * (0.115 if vertical else 0.075)
    d.line((0, y, w, y), fill=INK, width=max(5, int(h * 0.009 if not vertical else w * 0.009)))
    first = int(now - w / step / 2) - 2
    f = _font(h * (0.022 if vertical else 0.042))
    for yr in range(first, first + int(w / step) + 5):
        x = cx + (yr - now) * step
        major = yr % 5 == 0
        tick = h * (0.022 if major else 0.012) * (1 if not vertical else 0.7)
        d.line((x, y - tick, x, y + tick), fill=INK, width=max(3, int(w * 0.003)))
        if major and abs(yr - to) > 1.2 and 1600 < yr < 2100:
            d.text((x, y + h * (0.03 if vertical else 0.065)), str(yr), font=f, fill=(120, 104, 92), anchor="mm")
    r = h * (0.014 if vertical else 0.028) * (1 + 0.12 * math.sin(t * 7))
    d.ellipse((cx - r * 1.4, y - r * 1.4, cx + r * 1.4, y + r * 1.4), fill=INK)
    d.ellipse((cx - r, y - r, cx + r, y + r), fill=acc)
    size = h * (0.15 if vertical else 0.34)
    pop = 1 + 0.09 * math.sin(min(1.0, max(0.0, (t - 0.9) / 0.25)) * math.pi)
    yy = h * (0.25 if vertical else 0.34)
    _heavy(d, (cx, yy), str(int(round(now))), _font(size * pop * (0.7 + 0.3 * _spring(t / 0.35))), acc, size, dark=INK)
    if item.get("label") and t > 0.5:
        d.text((cx, yy - size * 0.72), item["label"], font=_font(size * 0.3), fill=INK, anchor="mm")


def _parade(img, item, t, w, h):
    """'cartridges', 'cameras': many of them march across the stage."""
    vertical = h > w
    size = int(w * 0.42 if vertical else h * 0.40)
    art = objects.draw(item["name"], size)
    gap = size * 1.12
    for row, y in enumerate((h * 0.22, h * 0.45) if vertical else (h * 0.30, h * 0.66)):
        way = 1 if row % 2 == 0 else -1
        slide = (t * w * (0.34 if vertical else 0.22) + row * gap * 0.5) * way
        n = int(w / gap) + 3
        for k in range(n):
            x = (k * gap + slide) % (n * gap) - gap
            hop = abs(math.sin(t * 6 + k * 0.9 + row)) * size * 0.07
            a = art.rotate(5 * math.sin(t * 6 + k * 0.9 + row), resample=Image.BILINEAR)
            into = (1 - _spring((t - 0.04 * k) / 0.4)) * h * 0.4 * (-1 if row == 0 else 1) if t < 0.04 * k + 0.4 else 0
            img.paste(a, (int(x - a.width / 2), int(y - a.height / 2 - hop + into)), a)


def _wallpaper(img, item, t, w, h):
    """The word itself runs in rows behind the thing."""
    d = ImageDraw.Draw(img)
    size = h * (0.095 if h > w else 0.19)
    f = _font(size)
    word = item["said"].upper() + "  "
    wide = max(1.0, d.textlength(word, font=f))
    a, b, _acc, _txt = THEMES[item["theme"]]
    tone = tuple(min(255, int(v * 1.28 + 14)) for v in b) if item["theme"] != "cream" else (222, 202, 166)
    y, row = -size * 0.2, 0
    while y < h + size:
        x = -((t * w * 0.10) % wide) if row % 2 == 0 else ((t * w * 0.10) % wide) - wide
        d.text((x, y), word * (int(w / wide) + 3), font=f, fill=tone)
        y, row = y + size * 1.22, row + 1


def draw_words(img, item, t, sec, w, h, cx):
    """A short sentence fills the screen: every word lands when it is spoken."""
    vertical = h > w
    ws = [x.upper() for x, _ in item["words"]]
    d = ImageDraw.Draw(img)
    # the most even way to break it into lines
    best = None
    for cut in range(2 ** (len(ws) - 1)):
        lines, cur = [], [0]
        for i in range(1, len(ws)):
            if cut >> (i - 1) & 1:
                lines.append(cur)
                cur = []
            cur.append(i)
        lines.append(cur)
        if len(lines) > (4 if vertical else 2):
            continue
        f = _font(200)
        wide = max(d.textlength(" ".join(ws[i] for i in ln), font=f) for ln in lines)
        size = min(200 * w * (0.84 if vertical else 0.82) / wide, h * (0.52 if vertical else 0.62) / len(lines) / 1.14,
                   h * (0.16 if vertical else 0.34))
        if best is None or size > best[0] * 1.04:
            best = (size, lines)
    size, lines = best
    f = _font(size)
    acc, plain_ = THEMES[item["theme"]][2], (255, 255, 255) if item["theme"] != "cream" else INK
    star = max(range(len(ws)), key=lambda i: (len(re.sub(r"\W", "", ws[i])) - (4 if re.search(r"LY\W*$", ws[i]) else 0), i))
    y = h * (0.40 if vertical else 0.45) - (len(lines) - 1) * size * 0.57
    space = d.textlength(" ", font=f)
    for ln in lines:
        x = w / 2 - d.textlength(" ".join(ws[i] for i in ln), font=f) / 2
        for i in ln:
            wd = d.textlength(ws[i], font=f)
            q = (t - max(0.0, item["words"][i][1] - 0.04)) / 0.16
            if q > 0:
                k = 1 + 0.55 * (1 - _ease(q)) + 0.012 * math.sin(t * 5 + i)
                col = acc if i == star else plain_
                _heavy(d, (x + wd / 2, y), ws[i], _font(size * k), col, size * 0.9, dark=INK if plain_ != INK or i == star else (246, 234, 210))
            x += wd + space
        y += size * 1.14


def draw_hero(img, item, t, sec, w, h, cx):
    """One thing, big, on its own stage."""
    if item.get("way") == "parade":
        return _parade(img, item, t, w, h)
    if item.get("way") == "word" and item.get("said"):
        _wallpaper(img, item, t, w, h)
    vertical = h > w
    size = w * 0.72 if vertical else h * 0.62
    cy = h * (0.35 if vertical else 0.43)
    art = objects.draw(item["name"], int(size))
    s = _spring(t / 0.5) * (1 + 0.07 * min(1.0, t / max(0.1, sec)))
    if s <= 0.03:
        return
    ang = 7 * math.sin(t * 2.0) + 24 * (1 - _ease(t / 0.45))
    fall, flat = 0.0, 1.0
    if item.get("way") == "drop":   # it falls onto the stage, is squashed for a moment and stands
        s, ang = 1 + 0.07 * min(1.0, t / max(0.1, sec)), 3 * math.sin(t * 2.0)
        fall = -(1 - min(1.0, t / 0.2) ** 2) * h * 0.9
        flat = 1 - 0.22 * math.sin(min(1.0, max(0.0, (t - 0.2) / 0.28)) * math.pi)
    lay = art.resize((max(2, int(art.width * s * (2 - flat))), max(2, int(art.height * s * flat))), Image.BILINEAR)
    lay = lay.rotate(ang, resample=Image.BICUBIC, expand=True)
    sh = Image.new("RGBA", (int(size * 1.1), int(size * 0.16)), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((0, 0, sh.width - 1, sh.height - 1), fill=(0, 0, 0, 70))
    img.paste(sh, (int(cx - sh.width / 2), int(cy + size * 0.50)), sh)
    bob = math.sin(t * 2.6) * h * 0.008 + fall + art.height * s * (1 - flat) / 2
    img.paste(lay, (int(cx - lay.width / 2), int(cy - lay.height / 2 + bob)), lay)
    d = ImageDraw.Draw(img)
    for k in range(6):   # little sparks when it lands
        q = (t - 0.22) / 0.5
        if 0 < q < 1:
            a = k * math.pi / 3 + 0.4
            r0, r1 = size * (0.5 + 0.22 * q), size * (0.56 + 0.30 * q)
            d.line((cx + math.cos(a) * r0, cy + math.sin(a) * r0, cx + math.cos(a) * r1, cy + math.sin(a) * r1),
                   fill=THEMES[item["theme"]][2], width=max(3, int(size * 0.02 * (1 - q)) + 1))


DRAW = {"money": draw_number, "count": draw_number, "share": draw_number, "year": draw_year, "hero": draw_hero,
        "words": draw_words}


def frame(w, h, item, t, sec, puppet=None, emotion="happy", mouth=0, clock=0.0):
    """One picture of an insert, t seconds after it began. puppet: the speaker, who looks in from the corner."""
    vertical = h > w
    img = _stage(w, h, item, t, sec)
    peek = item.get("peek") and puppet is not None
    cx = w * (0.5 if vertical or not peek else 0.375)
    DRAW[item["show"]](img, item, t, sec, w, h, cx)
    if peek:
        size = h * (0.50 if vertical else 0.90)
        spr = puppet.act(clock, emotion, "down", mouth, puppet.blink_at(clock), px=size)
        k = size / spr.height
        spr = spr.resize((max(2, int(spr.width * k)), int(size)), Image.BILINEAR)
        up = 1 - _spring(t / 0.45)
        if vertical:
            x, y = w * 0.5 - spr.width / 2, h * 0.755 + up * h * 0.25
        else:
            x, y = w * 0.86 - spr.width / 2, h * 0.47 + up * h * 0.5
        img.paste(spr, (int(x), int(y)), spr)
    return img


def wipe(img, q, colour, edge_colour=INK):
    """The coloured swipe that covers a cut: q -1..0 the band closes, 0..1 it opens again. It has the colour of the
    insert's own stage (no bright flash between two pictures) and a thin bright edge."""
    w, h = img.size
    lean = h * 0.35
    if q <= 0:
        x0, x1 = -lean - 10, (1 + q) * (w + lean) + 2
    else:
        x0, x1 = q * (w + lean) - lean, w + lean + 10
    d = ImageDraw.Draw(img)
    edge = max(w, h) * 0.022
    d.polygon([(x0 - (edge if q > 0 else 0), h), (x0 + lean - (edge if q > 0 else 0), 0),
               (x1 + lean + (edge if q <= 0 else 0), 0), (x1 + (edge if q <= 0 else 0), h)], fill=edge_colour)
    d.polygon([(x0, h), (x0 + lean, 0), (x1 + lean, 0), (x1, h)], fill=colour)
    return img


def swipe_at(cuts, t, sec=9e9):
    """(q, colour, edge) while a swipe crosses the picture at time t, else None. An insert that ends the scene has a clean cut."""
    for t0, t1, item in cuts:
        for edge in (t0, t1) if t1 < sec - 0.05 else (t0,):
            q = (t - edge) / WIPE
            if -1 < q < 1:
                a, _b, accent, _t = THEMES[item["theme"]]
                return q, a, accent
    return None


def at(cuts, t):
    return next((c for c in cuts if c[0] <= t < c[1]), None)
