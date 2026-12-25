"""Kapak odası - the cover room: the few words and the picture that make somebody stop scrolling.

The rule of this room: a cover may sound impossible, but it must be TRUE. 'LAMBORGHINI MADE TRACTORS' stops a
thumb because it is odd AND real. 'APPLE IS DEAD' over a story about a bad year is a lie: YouTube shows
misleading videos to fewer people (and can strike the channel), and viewers leave after ten seconds.

  write()  one AI call: 8 cover lines, each with the fact that proves it
  judge()  one AI call: a sceptic throws out what is not literally true and scores the rest
  pick()   code: length, numbers, banned hype words, no echo of the title; keeps the best two
  draw()   the picture: a bright colour world per video (never the same two days running), a big face with a
           white cut-out edge, light rays, the famous name, two short lines
Any problem -> [] and the old cover is used. Nothing here can stop a video.
"""
import datetime
import json
import math
import os
import re

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

import fx
import prepublish

MAX_WORDS, MAX_CHARS = 5, 28
HYPE = re.compile(r"\b(shocking|insane|crazy|unbelievable|epic|omg|wow|amazing|incredible|genius|legendary|"
                  r"unstoppable|exposed|secrets?|truth|must watch|gone wrong|empire|frenzy|craze|boom|surge)\b", re.I)
WRITE = (
    "You write the words on YouTube covers for a channel of TRUE business stories. A cover has 2 short lines, "
    "together 2 to 5 words, ALL CAPS. It must make a stranger think 'wait, WHAT?' and it must be LITERALLY TRUE "
    "for this story.\n"
    "What works: a true fact that sounds impossible or upside down. Examples of the style: 'LAMBORGHINI MADE / "
    "TRACTORS', 'REJECTED / 12 TIMES', 'BANNED BY / THE NSA', 'SOLD / FOR $1', 'SAVED BY / ITS RIVAL', "
    "'NINTENDO SOLD / PLAYING CARDS', 'THEY SAID NO / TO GOOGLE', 'IT WAS / A MISTAKE'.\n"
    "What fails: a bare number ('75 MILLION'), a label ('FURBY SALES', 'THE RISE'), hype words, office words, "
    "anything a 13-year-old must think about. A number is good only when the cover says what is strange about "
    "it ('$35 TOY / SOLD FOR $300').\n"
    "The stranger sees only these words, one picture and a small plate with the name. He must know at once WHICH THING it is about: "
    "'STONES / NEVER RETURNED' fails (what stones?), '4 WORDS / SOLD DIAMONDS' works. Use the everyday word for the thing.\n"
    "Never write a claim the script does not support, never exaggerate ('dead', 'destroyed', 'stole' only when "
    "that really happened). Do not repeat the title's words; add a second surprise.\n")


def clean(line):
    t = str(line or "").translate(str.maketrans({"\u2019": "'", "\u2018": "'", "\u2013": "-", "\u2014": "-",
                                                 "\u2011": "-", "\u202f": " ", "\u00a0": " "})).upper()
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9 $\u00a3\u20ac%?!'&.,+-]", "", t)).strip(" .,-")


def usable(l1, l2, title, known, vocabulary=None):
    import agents
    from studio import ad_words
    text = f"{l1} {l2}".strip()
    wrong = prepublish.wording(text, vocabulary)
    if wrong:
        print(f"Cover room: '{text}' refused: {'; '.join(wrong)}")
        return False
    words = text.split()
    if not l1 or not 2 <= len(words) <= MAX_WORDS or max(len(l1), len(l2)) > 17 or len(text) > MAX_CHARS:
        return False
    if HYPE.search(text) or ad_words(text) or not agents._nums_ok(text, known):
        return False
    if not re.search(r"[A-Z]{3,}", re.sub(r"\b(MILLION|BILLION|TRILLION|THOUSAND)\b", "", text)):
        return False  # a bare number says nothing
    stem = lambda s: {w.rstrip("S") for w in re.findall(r"[A-Z0-9]{3,}", s.upper())}  # noqa: E731
    return not stem(text) <= stem(str(title))


_SAD = re.compile(r"\b(NO|NOBODY|NEVER|REJECT\w*|REGRET\w*|BETRAY\w*|FAIL\w*|WRONG|LOST|LOSE|BROKE\w*|FEES?|LAUGHED|"
                  r"INSULT\w*|DESTROY\w*|COLLAPS\w*|CRASH\w*|FIRED|QUIT|SUED|BANNED|STOLEN|STOLE|DIED|DYING|JOKE|"
                  r"BANKRUPT\w*|BLUNDER|MISTAKE|MISTAKES|CLOSED|SPLIT|ACCOUNT)\b")


def face_for(l1, l2, emotion, second=False):
    """The face fits the words of ITS cover: nobody beams over 'REJECTED 3 TIMES'."""
    if _SAD.search(f"{l1} {l2}".upper()):
        return "worried" if second else "shocked"
    return "amazed" if emotion in ("happy", "excited", "amazed", "neutral") else emotion


def pose_for(emotion, seed=0):
    """Poses with the arms close to the body: spread arms make the whole figure small on a wide cover. seed: another one every time."""
    pool = {"shocked": ("hands_on_head", "down"), "amazed": ("arms_up", "down", "thumbs_up"), "worried": ("hands_on_head", "thinking", "down"), "angry": ("hands_on_hips", "down"),
            "excited": ("arms_up", "thumbs_up"), "happy": ("thumbs_up", "wave", "down"), "smug": ("hands_on_hips", "thumbs_up"), "sad": ("down", "thinking"), "thinking": ("thinking",)}.get(emotion, ("down",))
    return pool[seed % len(pool)]


def appeal(l1, l2):
    """What code knows about a cover: an odd fact beats a figure. 22 Dec rehearsal: '45 MILLION / COPIES SOLD' won
    over '6 PUBLISHERS / REJECTED IT'."""
    from agents import CONTRAST
    text = f"{l1} {l2}"
    odd = bool(CONTRAST.search(text) or re.search(r"\b(made him up|made it up|no one|nobody|never|only|on purpose|ran out|"
                                                  r"riots?|sued|fired|stole|copied|forgot|by accident)\b", text, re.I))
    big = bool(re.search(r"\d|\b(MILLION|BILLION)\b", text))
    plain = big and bool(re.search(r"\b(sold|copies|sales|units|stores|users|customers|revenue|years?|fans)\b", text, re.I))
    return (2.5 if odd else 0) - (3.0 if plain and not odd and not re.search(r"\$.*\$", text) else 0)


def write(ask, name, title, script, sheet="", refused=()):
    prompt = (WRITE + (("\nTHESE WERE REFUSED AS UNTRUE OR WEAK, write clearly different and strictly literal ones: "
                        + "; ".join(refused)[:500] + "\n") if refused else "") +f"\nTHE STORY IS ABOUT: {name}\nTITLE OF THE VIDEO: {title}\n{sheet[:3500]}\nSCRIPT:\n{script[:10000]}\n"
              "The cover promises the MAIN event of the video - what the whole story is about, the thing a viewer will still be hearing about after five "
              "minutes. Never a side detail that is mentioned once, however funny.\n"
              'Write 8 different covers. Return ONLY JSON: {"covers": [{"line1": "...", "line2": "...", '
              '"proof": "the sentence in the script or fact sheet that proves it"}]}')
    data = ask(prompt, lambda d: isinstance(d.get("covers"), list) and len(d["covers"]) >= 3)
    return [c for c in data["covers"] if isinstance(c, dict)]


def judge(ask, covers, name, title, script, sheet=""):
    """{index: score}; a cover that is not literally true gets no score."""
    lst = "\n".join(f"{i}: {a} / {b}" for i, (a, b) in enumerate(covers))
    prompt = ("You are two people. First a sceptical fact checker: for each cover, would the average viewer "
              "understand something that is NOT true according to the script and fact sheet? Then it is false. "
              "Then a tired 30-year-old scrolling YouTube at night in the US: how much does he want to click "
              "(1-10)? Confusing or boring = low; if he cannot tell from the words and the name which thing it is about, at most 4. And say what the cover is about: 'main' = the central event or question of the whole "
              "video, 'side' = a detail that only one or two scenes mention. And is it correct, natural English, a phrase a native speaker would say "
              "out loud ('$12 BILLION MILLION DOLLAR DAY' is not)?\n"
              f"STORY: {name}\nTITLE SHOWN NEXT TO IT: {title}\n{sheet[:3500]}\nSCRIPT:\n{script[:10000]}\nCOVERS:\n{lst}\n"
              'Return ONLY JSON: {"covers": [{"i": 0, "true": true, "understood_as": "...", "about": "main", "english": true, "click": 7}]}')
    data = ask(prompt, lambda d: isinstance(d.get("covers"), list) and len(d["covers"]) >= 1)
    out = {}
    for c in data["covers"]:
        try:
            i, sc = int(c.get("i")), float(c.get("click"))
        except (TypeError, ValueError, AttributeError):
            continue
        if c.get("true") is True and c.get("english", True) is not False and 0 <= i < len(covers):
            out[i] = max(1.0, min(10.0, sc - (3.0 if str(c.get("about", "")).lower().startswith("side") else 0)))
    return out


def pick(ask, name, title, script, sheet="", judge_ask=None, refused=()):
    """The best cover lines [(line1, line2), ...] (best first, at most 3), or []."""
    import agents
    known = agents._numbers(script + " " + sheet)
    words = prepublish.vocabulary(script, sheet, title, name)
    try:
        raw = [(clean(c.get("line1")), clean(c.get("line2"))) for c in write(ask, name, title, script, sheet, refused)]
        good = [c for c in dict.fromkeys(raw) if usable(*c, title, known, words)]
        if not good:
            print("Cover room: no usable cover words", raw[:4])
            return [] if refused else pick(ask, name, title, script, sheet, judge_ask, [" / ".join(c) for c in raw[:8]])
        scores = {i: v + appeal(*good[i]) for i, v in judge(judge_ask or ask, good, name, title, script, sheet).items()}
        order = sorted(scores, key=lambda i: -scores[i])
        print("Cover room:", "; ".join(f"{good[i][0]} / {good[i][1]} ({scores[i]:.0f})" for i in order[:4]) or
              "every cover was judged untrue")
        best = [good[i] for i in order[:3] if scores[i] >= 5]
        if not best and not refused:  # one more round, now knowing what did not work
            return pick(ask, name, title, script, sheet, judge_ask, [" / ".join(c) for c in good])
        return best
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Cover room skipped:", str(e)[:120])
        return []


# ---------------------------------------------------------------- the picture
# (world colour, second world colour, first line, block behind the second line, words on the block)
PALETTES = [
    ((92, 24, 170), (255, 72, 140), (255, 226, 40), (255, 48, 72), (255, 255, 255)),     # violet - pink
    ((0, 96, 214), (0, 214, 230), (255, 236, 60), (255, 92, 20), (255, 255, 255)),       # blue - cyan
    ((214, 40, 24), (255, 150, 20), (255, 255, 255), (255, 224, 40), (20, 16, 24)),      # red - orange
    ((0, 128, 92), (150, 232, 60), (255, 255, 255), (255, 60, 110), (255, 255, 255)),    # green - lime
    ((232, 20, 120), (255, 176, 60), (255, 255, 255), (60, 30, 160), (255, 255, 255)),   # magenta - amber
    ((16, 24, 92), (60, 130, 255), (120, 255, 150), (255, 210, 30), (20, 16, 24)),       # night - electric
    ((250, 176, 0), (255, 236, 90), (20, 16, 24), (228, 28, 44), (255, 255, 255)),       # yellow world
]


def palette_for(day=None, shift=0):
    day = day or datetime.date.today()
    return PALETTES[(day.toordinal() * 3 + shift) % len(PALETTES)]


def _font(size):
    return ImageFont.truetype(fx.big_font_path(), max(12, int(size)))


def _fit(text, max_w, max_h, start):
    d = ImageDraw.Draw(Image.new("L", (4, 4)))
    size = start
    while size > 30:
        f = _font(size)
        x0, y0, x1, y1 = d.textbbox((0, 0), text, font=f)
        if x1 - x0 <= max_w and y1 - y0 <= max_h:
            break
        size -= 4
    return f, (x0, y0, x1, y1)


def _world(bg, w, h, pal, face_x, face_y):
    """The story's own place, washed in the day's two colours, with light rays behind the face."""
    a, b = pal[0], pal[1]
    img = ImageOps.fit(bg.convert("RGB"), (w, h), Image.LANCZOS, centering=(0.6, 0.5))
    img = ImageEnhance.Brightness(ImageEnhance.Color(img).enhance(1.35)).enhance(1.18)
    wash = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(wash)
    for x in range(w):
        q = x / (w - 1)
        d.line([(x, 0), (x, h)], fill=tuple(int(a[i] * (1 - q) + b[i] * q) for i in range(3)))
    keep = Image.new("L", (w, h))  # how much of the colour covers the place: strong behind the words
    kd = ImageDraw.Draw(keep)
    for x in range(w):
        kd.line([(x, 0), (x, h)], fill=int(228 - 96 * min(1.0, x / (w * 0.72))))
    if h > w:
        for y in range(h):
            kd.line([(0, y), (w, y)], fill=int(225 - 100 * min(1.0, y / (h * 0.6))))
    img = Image.composite(wash, img, keep).convert("RGBA")
    rays = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rays)
    for k in range(18):
        t = k * 2 * math.pi / 18
        rd.polygon([(face_x, face_y), (face_x + math.cos(t) * w * 2, face_y + math.sin(t) * w * 2),
                    (face_x + math.cos(t + 0.17) * w * 2, face_y + math.sin(t + 0.17) * w * 2)],
                   fill=(255, 255, 255, 38))
    img.alpha_composite(rays)
    glow = Image.new("L", (w // 4, h // 4), 0)
    r = min(w, h) * 0.62 / 4
    ImageDraw.Draw(glow).ellipse((face_x / 4 - r, face_y / 4 - r, face_x / 4 + r, face_y / 4 + r), fill=150)
    glow = glow.filter(ImageFilter.GaussianBlur(r * 0.4)).resize((w, h))
    img.paste((255, 255, 255, 255), (0, 0), glow)
    return img


def _cutout(spr, edge=9):
    """The character with a white sticker edge and a shadow: it jumps out of any background."""
    pad = edge * 3
    big = Image.new("RGBA", (spr.width + 2 * pad, spr.height + 2 * pad), (0, 0, 0, 0))
    big.paste(spr, (pad, pad), spr)
    solid = big.split()[3].point(lambda v: 255 if v > 150 else 0)
    ring = solid.filter(ImageFilter.MaxFilter(edge * 2 + 1)).filter(ImageFilter.GaussianBlur(1.2))
    out = Image.new("RGBA", big.size, (0, 0, 0, 0))
    out.paste((0, 0, 0, 120), (edge, edge), ring.filter(ImageFilter.GaussianBlur(7)))
    out.paste((255, 255, 255, 255), (0, 0), ring)
    out.alpha_composite(big)
    return out


_seen = {}


def _measured(img, key, size, x, y, w, h):
    """Notes how big the words are and whether they stay inside the picture (prepublish.py judges it)."""
    _seen[key + "_px"] = round(float(size), 1)
    if x < 0 or y < 0 or x + w > img.width + 6 or y + h > img.height + 6:
        _seen["inside"] = False


def _start(line1, line2, name, tall):
    _seen.clear()
    _seen.update(line1=line1, line2=line2, name=name, plate_px=0, line1_px=0, line2_px=0, inside=True, tall=bool(tall))


def _report(path):
    """output/cover_report.json: the measurements of every cover, for the publishing gate."""
    rep = dict(_seen)
    file = os.path.join(os.path.dirname(str(path)) or ".", "cover_report.json")
    try:
        with open(file, encoding="utf-8") as fh:
            old = json.load(fh)
    except (OSError, ValueError):
        old = {}
    old[os.path.basename(str(path))] = rep
    with open(file, "w", encoding="utf-8") as fh:
        json.dump(old, fh, indent=1, ensure_ascii=False)
    return rep


def _line_plain(img, x, y, text, max_w, max_h, fill, tilt):
    f, box = _fit(text, max_w * 0.9, max_h, 340)  # (the outline needs the other 10 %)
    st = max(8, f.size // 11)
    tw, th = box[2] - box[0], box[3] - box[1]
    lay = Image.new("RGBA", (tw + st * 4, th + st * 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    dark = (12, 10, 18) if sum(fill) > 200 else (255, 255, 255)
    d.text((2 * st - box[0] + st * 0.7, 2 * st - box[1] + st * 0.7), text, font=f, fill=dark, stroke_width=st, stroke_fill=dark)
    d.text((2 * st - box[0], 2 * st - box[1]), text, font=f, fill=fill, stroke_width=st, stroke_fill=dark)
    lay = lay.rotate(tilt, resample=Image.BICUBIC, expand=True)
    ink = lay.getbbox() or (0, 0, 1, 1)                                  # (what is painted; the turned layer has empty corners)
    x, y = int(max(-ink[0], min(x, img.width - ink[2]))), max(0, int(y))
    _measured(img, "line1", f.size, x + ink[0], y + ink[1], ink[2] - ink[0], ink[3] - ink[1])
    img.alpha_composite(lay.crop((max(0, -x), 0, lay.width, lay.height)), (max(0, x), y))
    return lay.size


def _line_block(img, x, y, text, max_w, max_h, block, fill, tilt):
    for k in range(8):                                  # (a little smaller until the turned block ends above the lower edge)
        f, box = _fit(text, max_w - 60, (max_h - 30) * 0.94 ** k, 300)
        tw, th = box[2] - box[0], box[3] - box[1]
        px, py = 30, max(16, int(th * 0.2))
        lay = Image.new("RGBA", (tw + 2 * px + 30, th + 2 * py + 20), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        bw, bh = tw + 2 * px, th + 2 * py
        d.polygon([(16, 12), (bw + 24, 12), (bw + 10, bh + 12), (2, bh + 12)], fill=(10, 8, 16, 220))
        d.polygon([(10, 0), (bw + 16, 0), (bw + 2, bh), (0, bh)], fill=tuple(block) + (255,))
        d.text((px + 6 - box[0], py - box[1]), text, font=f, fill=fill)
        lay = lay.rotate(tilt, resample=Image.BICUBIC, expand=True)
        if max(0, int(y)) + (lay.getbbox() or (0, 0, 1, 1))[3] <= img.height - 6:
            break
    ink = lay.getbbox() or (0, 0, 1, 1)                                  # (what is painted; the turned layer has empty corners)
    x, y = int(max(-ink[0], min(x, img.width - ink[2]))), max(0, int(y))
    _measured(img, "line2", f.size, x + ink[0], y + ink[1], ink[2] - ink[0], ink[3] - ink[1])
    img.alpha_composite(lay.crop((max(0, -x), 0, lay.width, lay.height)), (max(0, x), y))
    return lay.size


def plate_size(name, tall, room):
    """The name plate is read on a phone or it is not there: big letters, a short name."""
    low = prepublish.MIN_PLATE[tall]
    size = min(low * 1.35, room / max(4.0, 0.47 * len(name) + 0.95))
    return size if size >= low else 0


def _badge(img, x, y, name, size, colour, words=(255, 255, 255)):
    f = _font(size)
    d = ImageDraw.Draw(img)
    b = d.textbbox((0, 0), name, font=f)
    w, h = b[2] - b[0] + size * 0.9, b[3] - b[1] + size * 0.62
    d.rounded_rectangle((x, y, x + w, y + h), radius=int(size * 0.26), fill=colour, outline=(255, 255, 255), width=4)
    d.text((x + size * 0.45 - b[0], y + size * 0.31 - b[1]), name, font=f, fill=words)
    _measured(img, "plate", f.size, int(x), int(y), int(w), int(h))
    return w, h


def draw(path, bg, line1, line2, name, char, pal, prop=None, size=(1280, 720), badge=((225, 20, 30), (255, 255, 255)), side="right"):
    """Draws one cover (wide for long videos, tall for Shorts) and saves it. side: where the figure stands on a wide one."""
    w, h = size
    tall = h > w
    face_x, face_y = (w * (0.5 if prop is None else 0.40), h * 0.66) if tall else (w * (0.79 if side == "right" else 0.21), h * 0.46)
    img = _world(bg, w, h, pal, face_x, face_y)
    bb = char.getbbox() or (0, 0, char.width, char.height)
    char = char.crop((bb[0], bb[1], bb[2], bb[1] + int((bb[3] - bb[1]) * (0.70 if tall else 0.72))))  # head and chest
    s = min((w * 0.98) / char.width, (h * 0.50) / char.height) if tall else min(h * 0.97 / char.height, w * 0.50 / char.width)
    char = _cutout(char.resize((max(1, int(char.width * s)), max(1, int(char.height * s))), Image.LANCZOS))
    thing = None
    if prop is not None:
        prop = prop.crop(prop.getbbox() or (0, 0, prop.width, prop.height))
        k = min((h * (0.20 if tall else 0.31)) / prop.height, (w * (0.42 if tall else 0.24)) / prop.width)
        pr = _cutout(prop.resize((max(1, int(prop.width * k)), max(1, int(prop.height * k))), Image.LANCZOS), 6)
        pr = pr.rotate(10, resample=Image.BICUBIC, expand=True)
        thing = (pr, (w - pr.width - int(w * 0.02), int(h * 0.845) - pr.height) if tall else
                 (int(w * (0.775 if side == "right" else 0.225) - pr.width / 2), h - pr.height - int(h * 0.015)))
    # the cut edge of the bust sits below the frame, never as a visible straight line
    cx = int(face_x - char.width / 2)
    if not tall:
        cx = min(cx, w - int(char.width * 0.93)) if side == "right" else max(cx, -int(char.width * 0.07))
    cy = h - char.height + 40
    img.alpha_composite(char.crop((max(0, -cx), 0, char.width, max(1, h - max(0, cy)))), (max(0, cx), max(0, cy)))
    if thing is not None:  # in front of the character: the viewer sees at once what the story is about
        img.alpha_composite(*thing)
    name = plate_for(name, line1, line2, tall, w - 80 if tall else int(w * 0.555))
    _start(line1, line2, name, tall)
    if tall:
        top = (h - 1350) // 2 + 24    # the 4:5 band the home page shows
        x, room = 40, w - 80
        y = top + _badge(img, x, top, name, plate_size(name, True, room), *badge)[1] + 20 if name else top
        lw, lh = _line_plain(img, x, y, line1, room, 220, pal[2], 2)
        if line2:
            _line_block(img, x, y + lh - 14, line2, room, 230, pal[3], pal[4], 2)
    else:
        room, tilt, foot = int(w * 0.555), 2.2 if side == "right" else -2.0, 0 if side == "right" else 44      # (down on the right YouTube writes the length)
        x, y = 34 if side == "right" else w - room - 6, 26
        if name:
            y += _badge(img, x, y, name, plate_size(name, False, room), *badge)[1] + 14
        left = h - y - 34 - foot
        lw, lh = _line_plain(img, x - 8, y, line1, room, left * (0.50 if line2 else 0.85), pal[2], tilt)
        if line2:
            _line_block(img, x, y + lh - 8, line2, room, min(left * 0.44, h - (y + lh) - 20 - foot), pal[3], pal[4], tilt)
    img.convert("RGB").save(path, "JPEG", quality=92)
    _report(path)
    return path


def plate_for(name, line1, line2, tall, room):
    """The words of the name plate, or '' when they stand on the cover already or would be too small to read."""
    n = prepublish.plate(clean(name))
    if not n or set(n.split()) & {w for w in f"{line1} {line2}".split() if len(w) > 3} or set(n.split()) <= set(f"{line1} {line2}".split()):
        return ""  # never the same word twice on a cover
    return n if plate_size(n, tall, room) else ""


def draw_still(path, still, line1, line2, name, pal, badge=((225, 20, 30), (255, 255, 255)), side="left"):
    """A cover on a finished picture of the toy studio. Tall: the words stand in the free upper half. Wide: on the free side (left or
    right), the face stays untouched."""
    img = ImageEnhance.Contrast(ImageEnhance.Color(still.convert("RGB")).enhance(1.35)).enhance(1.06).convert("RGBA")
    w, h = img.size
    if w > h:
        img = img.resize((1280, 720), Image.LANCZOS)
        w, h, room, y = 1280, 720, 690, 26
        name = plate_for(name, line1, line2, False, room)
        _start(line1, line2, name, False)
        x = 34 if side == "left" else w - room - 6
        if name:
            y += _badge(img, x, y, name, plate_size(name, False, room), *badge)[1] + 14
        left = h - y - 34 - (44 if side != "left" else 0)       # (down on the right YouTube writes the length of the video)
        tilt = 2.2 if side == "left" else -2.0
        _lw, lh = _line_plain(img, x - 8, y, line1, room, left * (0.50 if line2 else 0.85), pal[2], tilt)
        if line2:
            _line_block(img, x, y + lh - 8, line2, room, min(left * 0.44, h - (y + lh) - 20 - (44 if side != "left" else 0)), pal[3], pal[4], tilt)
    else:
        top, x, room = (h - 1350) // 2 + 24, 40, w - 80
        name = plate_for(name, line1, line2, True, room)
        _start(line1, line2, name, True)
        y = top + _badge(img, x, top, name, plate_size(name, True, room), *badge)[1] + 20 if name else top
        _lw, lh = _line_plain(img, x, y, line1, room, 200, pal[2], 2)
        if line2:
            _line_block(img, x, y + lh - 14, line2, room, 210, pal[3], pal[4], 2)
    img.convert("RGB").save(path, "JPEG", quality=92)
    _report(path)
    return path


def repaint(file, words, out="output"):
    """The publishing gate refused a cover: the same picture with other words. The 3D picture is taken again when there is one, else a
    calm frame of the video itself. Returns the new measurements, or None."""
    try:
        import toyfilm
        got = toyfilm.cover_again(file, words)
        if got:
            return got
    except Exception as e:  # noqa: BLE001
        print("3D cover not painted again:", str(e)[:120])
    try:
        import subprocess
        with open(os.path.join(out, "meta.json"), encoding="utf-8") as fh:
            meta = json.load(fh)
        shot = os.path.join(out, "_frame.png")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "4", "-i", os.path.join(out, meta["video"]), "-frames:v", "1", shot], check=True, timeout=120)
        with Image.open(shot) as im:
            tall = im.height > im.width
            pic = im.convert("RGB").resize((1080, 1920) if tall else (1280, 720), Image.LANCZOS).filter(ImageFilter.GaussianBlur(5))
        os.remove(shot)
        draw_still(os.path.join(out, file), ImageEnhance.Brightness(pic).enhance(0.85), words[0], words[1], meta.get("name", ""), palette_for())
        return dict(_seen)
    except Exception as e:  # noqa: BLE001
        print("cover not painted again:", str(e)[:160])
        return None
