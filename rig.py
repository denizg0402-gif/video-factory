"""Code-drawn cartoon 'puppet' characters (round white heads, thick outlines).

Drawn with Pillow, so the same character looks identical in every scene and costs no AI images.
Supports looks (hats, mustache, glasses...), emotions, poses, eye blinks and mouth flaps driven
by the narration's loudness."""
import math
import random
import re

from PIL import Image, ImageDraw

INK = (28, 24, 30, 255)
WHITE = (255, 255, 255, 255)
MOUTH = (120, 30, 40, 255)
TONGUE = (226, 96, 104, 255)

HATS = ["none", "fedora", "cap", "top", "hardhat", "beanie"]
HAIRS = ["none", "spiky", "side", "bun"]
EMOTIONS = ["neutral", "happy", "excited", "shocked", "worried", "angry", "sad", "smug", "thinking"]
POSES_FOR = {
    "neutral": ["down", "point", "wave", "shrug", "presenting", "hands_on_hips"],
    "happy": ["wave", "down", "point", "thumbs_up", "presenting"],
    "excited": ["arms_up", "wave", "point", "fists_up", "thumbs_up"],
    "shocked": ["hands_on_head", "arms_up"],
    "worried": ["hands_on_head", "down", "shrug", "head_scratch"],
    "angry": ["point", "down", "fists_up", "hands_on_hips"],
    "sad": ["down", "head_scratch"],
    "smug": ["down", "point", "thinking", "hands_on_hips", "thumbs_up"],
    "thinking": ["thinking", "down", "head_scratch"],
}

# canvas in character units (U): width 1.1, height 1.32; feet touch the bottom
CW, CH = 1.1, 1.32
CX = CW / 2


def _hex(c, default):
    if isinstance(c, (tuple, list)) and len(c) >= 3:
        return tuple(int(v) for v in c[:3]) + (255,)
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", str(c or "").strip())
    if not m:
        return default
    v = m.group(1)
    return (int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16), 255)


SUITS = ["#2f5fb3", "#3b3b48", "#7a2e3a", "#2d6a4f", "#b5651d", "#5b3f8c", "#1f4e5f"]
HATCOL = ["#4f6b3a", "#2b2b2b", "#8c2f2f", "#c9a227", "#3d5a80", "#6d4c41"]


# the main character wears the brand's colours: viewers read 'that's the Coca-Cola guy' in a split second
BRAND_COLORS = {
    # (more brands from the trend list; keys are matched inside the brand name, so no short ones)
    "adobe": ("#eb1000", "#ffffff"), "airbus": ("#00205b", "#ffffff"), "alibaba": ("#ff6a00", "#ffffff"),
    "american airlines": ("#0078d2", "#c30019"), "activision": ("#1a1a1a", "#ffffff"), "atari": ("#e4202e", "#1a1a1a"),
    "budweiser": ("#c8102e", "#ffffff"), "bytedance": ("#325ab4", "#ffffff"), "canon": ("#cc0000", "#ffffff"),
    "chanel": ("#1a1a1a", "#f5f5f5"), "chipotle": ("#451400", "#a81612"), "chrysler": ("#0b2e5c", "#c0c0c0"),
    "colgate": ("#d2010d", "#ffffff"), "converse": ("#1a1a1a", "#ffffff"), "costco": ("#005daa", "#e31837"),
    "crocs": ("#5c8a2e", "#1a1a1a"), "de beers": ("#1a1a1a", "#c9a227"), "dell": ("#007db8", "#ffffff"),
    "doritos": ("#e5242b", "#f7a800"), "dr pepper": ("#711f25", "#ffffff"), "dunkin": ("#ff671f", "#da1884"),
    "dyson": ("#7a2a8c", "#c0c0c0"), "epic games": ("#2a2a2a", "#ffffff"), "fanta": ("#ff8200", "#0057b8"),
    "fitbit": ("#00b0b9", "#ffffff"), "fortnite": ("#7a3fd1", "#f9e03b"), "gamestop": ("#e10600", "#1a1a1a"),
    "gatorade": ("#f96302", "#1a1a1a"), "general electric": ("#005eb8", "#ffffff"), "general motors": ("#0170ce", "#ffffff"),
    "gillette": ("#003a70", "#c0c0c0"), "gopro": ("#00a8e1", "#1a1a1a"), "goldman": ("#7399c6", "#1a1a1a"),
    "guinness": ("#1a1a1a", "#c9a227"), "hasbro": ("#0050aa", "#ffffff"), "heineken": ("#007a33", "#e4002b"),
    "hermès": ("#f37021", "#5b3a29"), "hermes": ("#f37021", "#5b3a29"), "hershey": ("#5b3a29", "#c0c0c0"),
    "hilton": ("#104c97", "#ffffff"), "honda": ("#cc0000", "#ffffff"), "huawei": ("#cf0a2c", "#ffffff"),
    "häagen": ("#6b2737", "#c9a227"), "haagen": ("#6b2737", "#c9a227"), "jpmorgan": ("#5a4a3a", "#ffffff"),
    "jack daniel": ("#1a1a1a", "#ffffff"), "johnson & johnson": ("#d51900", "#ffffff"), "juicero": ("#4caf50", "#ffffff"),
    "kellogg": ("#d4202c", "#ffffff"), "kmart": ("#e31837", "#ffffff"), "krispy kreme": ("#006837", "#d71920"),
    "lehman": ("#1a3a6b", "#c0c0c0"), "lenovo": ("#e2231a", "#ffffff"), "levi": ("#c41230", "#ffffff"),
    "linkedin": ("#0a66c2", "#ffffff"), "lyft": ("#ff00bf", "#ffffff"), "marlboro": ("#d0021b", "#ffffff"),
    "marriott": ("#8b1a1a", "#ffffff"), "mastercard": ("#eb001b", "#f79e1b"), "mercedes": ("#1a1a1a", "#c0c0c0"),
    "minecraft": ("#5b8731", "#866043"), "monster energy": ("#1a1a1a", "#7ac943"), "motorola": ("#005eb8", "#ffffff"),
    "myspace": ("#003399", "#ffffff"), "netscape": ("#006b6b", "#ffffff"), "nikon": ("#ffe100", "#1a1a1a"),
    "nissan": ("#c3002f", "#ffffff"), "openai": ("#10a37f", "#ffffff"), "oracle": ("#c74634", "#ffffff"),
    "pan am": ("#0057a0", "#ffffff"), "panasonic": ("#0041c0", "#ffffff"), "paramount": ("#0064ff", "#ffffff"),
    "patagonia": ("#1a2a4a", "#e05a2b"), "peloton": ("#1a1a1a", "#df1c2f"), "pfizer": ("#0093d0", "#ffffff"),
    "philips": ("#0b5ed7", "#ffffff"), "pinterest": ("#e60023", "#ffffff"), "polaroid": ("#1a1a1a", "#e2231a"),
    "porsche": ("#1a1a1a", "#d5001c"), "procter": ("#003da5", "#ffffff"), "qualcomm": ("#3253dc", "#ffffff"),
    "quibi": ("#7b2ff7", "#ffffff"), "reddit": ("#ff4500", "#ffffff"), "reebok": ("#e41d1b", "#1a1a1a"),
    "roblox": ("#1a1a1a", "#e2231a"), "rolls-royce": ("#1a1a1a", "#c0c0c0"), "salesforce": ("#00a1e0", "#ffffff"),
    "sears": ("#0d3b8c", "#ffffff"), "segway": ("#1a1a1a", "#e2231a"), "shein": ("#1a1a1a", "#ffffff"),
    "siemens": ("#009999", "#ffffff"), "southwest": ("#304cb2", "#ffbf27"), "spacex": ("#1a1a1a", "#c0c0c0"),
    "sprite": ("#00a650", "#ffd200"), "supreme": ("#e2231a", "#ffffff"), "tiffany": ("#0abab5", "#ffffff"),
    "tupperware": ("#0072bb", "#ffffff"), "ubisoft": ("#1a1a1a", "#ffffff"), "under armour": ("#1a1a1a", "#e2231a"),
    "unilever": ("#1f36c7", "#ffffff"), "united airlines": ("#002244", "#0070c0"), "warner": ("#004db4", "#ffffff"),
    "whatsapp": ("#25d366", "#ffffff"), "xerox": ("#d81e05", "#ffffff"), "xiaomi": ("#ff6900", "#ffffff"),
    "yahoo": ("#6001d2", "#ffffff"), "zara": ("#1a1a1a", "#ffffff"), "abercrombie": ("#1a2a4a", "#ffffff"),
    "berkshire": ("#1a3a6b", "#ffffff"), "victoria's secret": ("#e0457b", "#1a1a1a"), "bed bath": ("#0d4a8c", "#ffffff"),
    "ben & jerry": ("#6dad3c", "#003a70"), "lay's": ("#ffd100", "#e2231a"), "aston martin": ("#00665e", "#ffffff"),
    "coca-cola": ("#c8102e", "#ffffff"), "coke": ("#c8102e", "#ffffff"), "pepsi": ("#004b93", "#e32934"),
    "starbucks": ("#00704a", "#ffffff"), "mcdonald": ("#da291c", "#ffc72c"), "burger king": ("#502314", "#f5ebdc"),
    "kfc": ("#a3080c", "#ffffff"), "wendy": ("#e2203d", "#ffffff"), "subway": ("#008c15", "#ffc20e"),
    "domino": ("#006491", "#e31837"), "pizza hut": ("#c8102e", "#000000"), "taco bell": ("#702082", "#f2a900"),
    "nike": ("#111111", "#ffffff"), "adidas": ("#000000", "#ffffff"), "puma": ("#1d1d1b", "#e10600"),
    "apple": ("#3a3a3c", "#e8e8ed"), "microsoft": ("#2f2f2f", "#00a4ef"), "google": ("#4285f4", "#fbbc05"),
    "amazon": ("#232f3e", "#ff9900"), "netflix": ("#141414", "#e50914"), "tesla": ("#171a20", "#cc0000"),
    "facebook": ("#1877f2", "#ffffff"), "meta": ("#0467df", "#ffffff"), "twitter": ("#1da1f2", "#ffffff"),
    "instagram": ("#c13584", "#fcaf45"), "youtube": ("#282828", "#ff0000"), "spotify": ("#191414", "#1db954"),
    "samsung": ("#1428a0", "#ffffff"), "nokia": ("#124191", "#ffffff"), "blackberry": ("#1a1a1a", "#bbbbbb"),
    "sony": ("#000000", "#ffffff"), "nintendo": ("#e60012", "#ffffff"), "sega": ("#17569b", "#ffffff"),
    "xbox": ("#107c10", "#ffffff"), "playstation": ("#003791", "#ffffff"), "intel": ("#0071c5", "#ffffff"),
    "nvidia": ("#1a1a1a", "#76b900"), "ibm": ("#1f70c1", "#ffffff"), "kodak": ("#e30613", "#ffb700"),
    "blockbuster": ("#0a2d6e", "#ffd600"), "toys r us": ("#0062a3", "#ffd200"), "walmart": ("#0071ce", "#ffc220"),
    "target": ("#cc0000", "#ffffff"), "ikea": ("#0058a3", "#ffdb00"), "lego": ("#d01012", "#ffcf00"),
    "disney": ("#113ccf", "#ffffff"), "pixar": ("#1a1a1a", "#f5f5f5"), "marvel": ("#ec1d24", "#ffffff"),
    "mattel": ("#e4002b", "#ffffff"), "barbie": ("#e0218a", "#ffffff"), "red bull": ("#1e2a4a", "#db0a40"),
    "uber": ("#000000", "#ffffff"), "airbnb": ("#ff5a5f", "#ffffff"), "ferrari": ("#d40000", "#fff200"),
    "lamborghini": ("#1a1a1a", "#ddb321"), "ford": ("#003478", "#ffffff"), "toyota": ("#eb0a1e", "#ffffff"),
    "volkswagen": ("#001e50", "#ffffff"), "bmw": ("#1c69d4", "#ffffff"), "boeing": ("#0033a1", "#ffffff"),
    "fedex": ("#4d148c", "#ff6600"), "ups": ("#351c15", "#ffb500"), "dhl": ("#d40511", "#ffcc00"),
    "heinz": ("#c8102e", "#ffffff"), "nestl": ("#63513d", "#ffffff"), "cadbury": ("#3c1053", "#ffd700"),
    "oreo": ("#0058a8", "#ffffff"), "pringles": ("#c8102e", "#ffffff"), "harley": ("#000000", "#fa6600"),
    "rolex": ("#006039", "#a37e2c"), "louis vuitton": ("#4b3621", "#d4af37"), "gucci": ("#1b4d3e", "#c8102e"),
    "enron": ("#2b2b2b", "#d71920"), "theranos": ("#1a1a1a", "#bbbbbb"), "wework": ("#000000", "#ffffff"),
    "ftx": ("#11a9bc", "#ffffff"), "zoom": ("#2d8cff", "#ffffff"), "paypal": ("#003087", "#009cde"),
    "ebay": ("#0064d2", "#f5af02"), "tiktok": ("#010101", "#25f4ee"), "snapchat": ("#fffc00", "#000000"),
}


def brand_colors(brand):
    """(suit, tie) hex colours for a brand, or None."""
    b = str(brand or "").lower()
    return next((v for k, v in BRAND_COLORS.items() if k in b), None)


def clean_look(look, seed=None):
    """Validates a character look from the script writer (any missing field gets a sensible default)."""
    rnd = random.Random(seed)
    look = look if isinstance(look, dict) else {}
    out = {
        "hat": look.get("hat") if look.get("hat") in HATS else rnd.choice([h for h in HATS if h != "hardhat"]),
        "hair": look.get("hair") if look.get("hair") in HAIRS else rnd.choice(HAIRS),
        "mustache": bool(look.get("mustache")) if "mustache" in look else rnd.random() < 0.4,
        "beard": bool(look.get("beard")) if "beard" in look else rnd.random() < 0.15,
        "glasses": bool(look.get("glasses")) if "glasses" in look else rnd.random() < 0.3,
        "suit": _hex(look.get("suit_color"), _hex(rnd.choice(SUITS), None)),
        "tie": _hex(look.get("tie_color"), _hex(rnd.choice(["#d64045", "#e9b44c", "#ffffff", "#50a2a7"]), None)),
        "hat_color": _hex(look.get("hat_color"), _hex(rnd.choice(HATCOL), None)),
        "skin": WHITE,
    }
    if out["hat"] == "hardhat":
        out["hat_color"] = (242, 196, 48, 255)
    return out


def clean_emotion(e):
    e = str(e or "").lower().strip()
    return e if e in EMOTIONS else "neutral"


def pick_pose(emotion, rnd=random):
    return rnd.choice(POSES_FOR.get(emotion, ["down"]))


# ---------------------------------------------------------------- drawing
class _Pen:
    def __init__(self, d, s):
        self.d, self.s = d, s

    def p(self, x, y):
        return (x * self.s, y * self.s)

    def ell(self, cx, cy, rx, ry, fill, w=0.012, outline=INK):
        s = self.s
        self.d.ellipse((cx * s - rx * s, cy * s - ry * s, cx * s + rx * s, cy * s + ry * s), fill=fill,
                       outline=outline if w else None, width=max(1, int(w * s)) if w else 0)

    def poly(self, pts, fill, w=0.012, outline=INK):
        self.d.polygon([self.p(x, y) for x, y in pts], fill=fill, outline=outline if w else None,
                       width=max(1, int(w * self.s)) if w else 0)

    def line(self, pts, fill=INK, w=0.012):
        self.d.line([self.p(x, y) for x, y in pts], fill=fill, width=max(1, int(w * self.s)), joint="curve")

    def rrect(self, x0, y0, x1, y1, r, fill, w=0.012):
        s = self.s
        self.d.rounded_rectangle((x0 * s, y0 * s, x1 * s, y1 * s), radius=r * s, fill=fill, outline=INK,
                                 width=max(1, int(w * s)))

    def arc(self, cx, cy, rx, ry, a0, a1, w=0.012, fill=INK):
        s = self.s
        self.d.arc((cx * s - rx * s, cy * s - ry * s, cx * s + rx * s, cy * s + ry * s), a0, a1, fill=fill,
                   width=max(1, int(w * s)))


# arm angles: degrees from straight down, positive = away from the body; (upper, forearm)
POSES = {
    "down": ((12, 6), (12, 6)),
    "wave": ((12, 6), (150, 175)),
    "point": ((12, 6), (82, 88)),
    "arms_up": ((155, 168), (155, 168)),
    "hands_on_head": ((140, 210), (140, 210)),
    "thinking": ((12, 6), (35, 200)),
    "shrug": ((48, 115), (48, 115)),
    "hands_on_hips": ((40, -40), (40, -40)),
    "head_scratch": ((12, 6), (115, 205)),
    "fists_up": ((70, 165), (70, 165)),
    "presenting": ((12, 6), (75, 55)),
    "thumbs_up": ((12, 6), (55, 165)),
}


def _arm(pen, sx, sy, side, upper, fore, sleeve, length=0.21):
    """side = -1 (left of screen) or +1 (right)."""
    a1 = math.radians(upper)
    ex, ey = sx + side * math.sin(a1) * length, sy + math.cos(a1) * length
    a2 = math.radians(fore)
    hx, hy = ex + side * math.sin(a2) * length * 0.95, ey + math.cos(a2) * length * 0.95
    pen.line([(sx, sy), (ex, ey), (hx, hy)], fill=INK, w=0.078)
    pen.line([(sx, sy), (ex, ey), (hx, hy)], fill=sleeve, w=0.056)
    pen.ell(hx, hy, 0.042, 0.042, WHITE, w=0.011)


def _hat(pen, look, hx, top):
    c = look["hat_color"]
    h = look["hat"]
    if h == "fedora":
        pen.ell(hx, top + 0.075, 0.27, 0.045, c)
        pen.rrect(hx - 0.16, top - 0.06, hx + 0.16, top + 0.08, 0.06, c)
        pen.poly([(hx - 0.155, top + 0.035), (hx + 0.155, top + 0.035), (hx + 0.155, top + 0.07),
                  (hx - 0.155, top + 0.07)], (35, 30, 30, 255), w=0)
    elif h == "cap":
        pen.d.chord(tuple(v * pen.s for v in (hx - 0.2, top - 0.02, hx + 0.2, top + 0.2)), 180, 360, fill=c,
                    outline=INK, width=max(1, int(0.012 * pen.s)))
        pen.ell(hx + 0.17, top + 0.09, 0.14, 0.03, c)
    elif h == "top":
        pen.ell(hx, top + 0.075, 0.24, 0.04, c)
        pen.rrect(hx - 0.13, top - 0.2, hx + 0.13, top + 0.08, 0.02, c)
        pen.poly([(hx - 0.125, top + 0.0), (hx + 0.125, top + 0.0), (hx + 0.125, top + 0.04),
                  (hx - 0.125, top + 0.04)], (180, 40, 40, 255), w=0)
    elif h == "hardhat":
        pen.d.chord(tuple(v * pen.s for v in (hx - 0.2, top - 0.04, hx + 0.2, top + 0.22)), 180, 360, fill=c,
                    outline=INK, width=max(1, int(0.012 * pen.s)))
        pen.rrect(hx - 0.25, top + 0.07, hx + 0.25, top + 0.105, 0.015, c)
    elif h == "beanie":
        pen.d.chord(tuple(v * pen.s for v in (hx - 0.195, top - 0.03, hx + 0.195, top + 0.24)), 180, 360, fill=c,
                    outline=INK, width=max(1, int(0.012 * pen.s)))
        pen.rrect(hx - 0.2, top + 0.07, hx + 0.2, top + 0.12, 0.02, c)
        pen.ell(hx, top - 0.035, 0.035, 0.035, c)


def _face(pen, look, emotion, hx, hy, r, mouth, blink, look_dx=0.0):
    ex = 0.36 * r
    ey = hy - 0.06 * r
    dx = look_dx * r * 0.11
    if emotion == "thinking":
        ey -= 0.05 * r
    # eyes
    if blink:
        for sx in (-1, 1):
            pen.line([(hx + sx * ex - 0.09 * r, ey), (hx + sx * ex + 0.09 * r, ey)], w=0.012)
    elif emotion == "shocked":
        for sx in (-1, 1):
            pen.ell(hx + sx * ex, ey, 0.17 * r, 0.2 * r, WHITE, w=0.01)
            pen.ell(hx + sx * ex + dx, ey + 0.02 * r, 0.065 * r, 0.065 * r, INK, w=0)
    elif emotion in ("happy", "excited"):
        for sx in (-1, 1):
            pen.arc(hx + sx * ex, ey + 0.05 * r, 0.11 * r, 0.1 * r, 200, 340, w=0.014)
    elif emotion == "smug":
        for sx in (-1, 1):
            pen.ell(hx + sx * ex + dx, ey + 0.02 * r, 0.07 * r, 0.05 * r, INK, w=0)
            pen.line([(hx + sx * ex - 0.11 * r, ey - 0.02 * r), (hx + sx * ex + 0.11 * r, ey - 0.02 * r)], w=0.01)
    else:
        for sx in (-1, 1):
            pen.ell(hx + sx * ex + dx, ey, 0.075 * r, 0.085 * r, INK, w=0)
            pen.ell(hx + sx * ex + dx + 0.025 * r, ey - 0.03 * r, 0.022 * r, 0.022 * r, WHITE, w=0)  # sparkle
    # eyebrows
    by = ey - 0.24 * r
    brows = {
        "angry": (0.08, -0.06), "worried": (-0.08, 0.06), "sad": (-0.07, 0.05), "shocked": (0.0, 0.0),
        "thinking": (0.0, 0.0), "smug": (0.0, 0.0),
    }
    if emotion in brows:
        inner, outer = brows[emotion]
        lift = -0.08 * r if emotion == "shocked" else 0
        for sx in (-1, 1):
            o_lift = (-0.08 * r if (emotion in ("thinking", "smug") and sx == 1) else 0)
            pen.line([(hx + sx * (ex - 0.13 * r), by + inner * r + lift),
                      (hx + sx * (ex + 0.13 * r), by + outer * r + lift + o_lift)], w=0.016)
    if look["glasses"]:
        for sx in (-1, 1):
            pen.ell(hx + sx * ex, ey, 0.17 * r, 0.15 * r, None, w=0.011)
        pen.line([(hx - ex + 0.17 * r, ey), (hx + ex - 0.17 * r, ey)], w=0.01)
    # mouth
    my = hy + 0.42 * r
    if look["beard"]:
        pen.d.chord(tuple(v * pen.s for v in (hx - 0.8 * r, hy - 0.2 * r, hx + 0.8 * r, hy + 1.0 * r)), 20, 160,
                    fill=(70, 50, 40, 255))
    if mouth > 0:
        w_ = (0.2 if mouth == 1 else 0.26) * r
        h_ = (0.1 if mouth == 1 else 0.2) * r
        if emotion == "shocked":
            w_, h_ = w_ * 0.9, h_ * 1.4
        pen.ell(hx, my, w_, h_, MOUTH, w=0.011)
        if mouth == 2:
            pen.ell(hx, my + h_ * 0.45, w_ * 0.55, h_ * 0.35, TONGUE, w=0)
    elif emotion in ("happy", "excited"):
        pen.d.chord(tuple(v * pen.s for v in (hx - 0.24 * r, my - 0.18 * r, hx + 0.24 * r, my + 0.16 * r)), 0, 180,
                    fill=MOUTH, outline=INK, width=max(1, int(0.011 * pen.s)))
    elif emotion in ("sad", "worried"):
        pen.arc(hx, my + 0.12 * r, 0.18 * r, 0.1 * r, 200, 340, w=0.013)
    elif emotion == "shocked":
        pen.ell(hx, my, 0.1 * r, 0.13 * r, MOUTH, w=0.011)
    elif emotion == "smug":
        pen.line([(hx - 0.16 * r, my), (hx + 0.08 * r, my), (hx + 0.2 * r, my - 0.07 * r)], w=0.013)
    elif emotion == "angry":
        pen.line([(hx - 0.17 * r, my + 0.03 * r), (hx + 0.17 * r, my + 0.03 * r)], w=0.016)
    else:
        pen.arc(hx, my - 0.06 * r, 0.14 * r, 0.08 * r, 20, 160, w=0.013)
    # cartoon emotion symbols make the feeling readable at a glance
    if emotion in ("worried", "shocked"):
        sx0, sy0 = hx + r * 1.02, hy - r * 0.15
        pen.d.polygon([pen.p(sx0, sy0 - 0.24 * r), pen.p(sx0 - 0.13 * r, sy0 + 0.03 * r),
                       pen.p(sx0 + 0.13 * r, sy0 + 0.03 * r)], fill=(120, 190, 255, 255), outline=INK)
        pen.ell(sx0, sy0 + 0.07 * r, 0.14 * r, 0.14 * r, (120, 190, 255, 255), w=0.007)
        pen.ell(sx0 - 0.04 * r, sy0 + 0.04 * r, 0.035 * r, 0.035 * r, WHITE, w=0)
    elif emotion in ("happy", "excited"):
        for sx in (-1, 1):
            pen.ell(hx + sx * r * 0.58, hy + r * 0.22, 0.13 * r, 0.07 * r, (255, 150, 150, 150), w=0)
        if emotion == "excited":
            for k, (ox, oy) in enumerate(((-1.15, -0.85), (1.15, -0.95))):
                cx, cy, rr = hx + ox * r, hy + oy * r, 0.2 * r
                pen.d.polygon([pen.p(cx, cy - rr), pen.p(cx + rr * 0.3, cy - rr * 0.3), pen.p(cx + rr, cy),
                               pen.p(cx + rr * 0.3, cy + rr * 0.3), pen.p(cx, cy + rr), pen.p(cx - rr * 0.3, cy + rr * 0.3),
                               pen.p(cx - rr, cy), pen.p(cx - rr * 0.3, cy - rr * 0.3)], fill=(255, 210, 60, 255))
    elif emotion == "angry":
        cx, cy, rr = hx + r * 0.98, hy - r * 0.3, 0.2 * r
        for a in (45, 135, 225, 315):
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            pen.line([(cx + ca * rr * 0.35, cy + sa * rr * 0.35), (cx + ca * rr, cy + sa * rr)], fill=(220, 40, 40, 255),
                     w=0.02)
    if look["mustache"]:
        mz = hy + 0.25 * r
        pen.ell(hx - 0.13 * r, mz, 0.15 * r, 0.07 * r, INK, w=0)
        pen.ell(hx + 0.13 * r, mz, 0.15 * r, 0.07 * r, INK, w=0)


def draw_character(look, emotion="neutral", pose="down", mouth=0, blink=False, phase=0.0, size=600,
                   facing=1, arms=None, look_dx=None, sway=0.0, walk=None):
    """Returns an RGBA sprite (feet at the bottom centre). size = total canvas height in px.
    arms = (left_upper, left_fore, right_upper, right_fore) in degrees overrides the pose;
    look_dx = -1..1 eye direction; sway = -1..1 sideways lean of the upper body;
    walk = 0..1 walk-cycle phase (legs swing, body bounces) or None when standing."""
    ss = 2  # draw at 2x, then shrink -> smooth outlines
    s = size / CH * ss
    img = Image.new("RGBA", (int(CW * s), int(CH * s)), (0, 0, 0, 0))
    pen = _Pen(ImageDraw.Draw(img), s)
    bob = 0.006 * math.sin(phase * 2 * math.pi)
    lean = 0.018 * sway
    hx, hy, r = CX + lean * 1.6, 0.44 + bob, 0.235  # big head = more expressive
    suit, tie = look["suit"], look["tie"]
    sleeve = tuple(max(0, int(c * 0.85)) for c in suit[:3]) + (255,)
    # soft floor shadow grounds the character in the scene
    pen.ell(CX, 1.285, 0.24, 0.03, (0, 0, 0, 70), w=0)
    # legs + shoes
    if walk is None:
        for sx in (-1, 1):
            pen.rrect(CX + sx * 0.075 - 0.045, 1.0, CX + sx * 0.075 + 0.045, 1.25, 0.02, (45, 45, 58, 255))
            pen.ell(CX + sx * 0.09, 1.27, 0.075, 0.035, INK, w=0)
    else:
        for k, sx in enumerate((-1, 1)):
            a = math.radians(28 * math.sin(2 * math.pi * walk + k * math.pi))  # legs swing in opposite phase
            hipx, hipy, ln = CX + sx * 0.06, 1.0, 0.25
            fx_, fy_ = hipx + math.sin(a) * ln * facing, hipy + math.cos(a) * ln
            pen.line([(hipx, hipy), (fx_, fy_)], fill=INK, w=0.104)
            pen.line([(hipx, hipy), (fx_, fy_)], fill=(45, 45, 58, 255), w=0.08)
            pen.ell(fx_ + 0.02 * facing, fy_ + 0.015, 0.075, 0.035, INK, w=0)
    # arms behind the body for down-poses look better in front; draw after body
    (lu, lf), (ru, rf) = POSES.get(pose, POSES["down"])
    wig = 6 * math.sin(phase * 2 * math.pi)
    # body
    pen.poly([(CX - 0.15 + lean, 0.66 + bob), (CX + 0.15 + lean, 0.66 + bob), (CX + 0.19, 1.03), (CX - 0.19, 1.03)],
             suit)
    pen.poly([(CX - 0.05, 0.665 + bob), (CX + 0.05, 0.665 + bob), (CX, 0.77 + bob)], WHITE, w=0.008)
    pen.poly([(CX - 0.025, 0.69 + bob), (CX + 0.025, 0.69 + bob), (CX + 0.035, 0.9), (CX, 0.94),
              (CX - 0.035, 0.9)], tie, w=0.008)
    shoulder_y = 0.7 + bob
    left = (lu + (wig if pose in ("wave", "shrug", "arms_up") else 0), lf + wig * 0.5)
    right = (ru + (wig if pose in ("wave", "point", "arms_up", "shrug") else 0), rf + wig)
    if arms is not None:
        left, right = (arms[0], arms[1]), (arms[2], arms[3])
    side_r = facing
    _arm(pen, CX - 0.14 * side_r + lean, shoulder_y, -side_r, left[0], left[1], sleeve)
    _arm(pen, CX + 0.14 * side_r + lean, shoulder_y, side_r, right[0], right[1], sleeve)
    # neck + head
    pen.rrect(CX - 0.04, hy + r * 0.85, CX + 0.04, 0.69 + bob, 0.01, WHITE, w=0.01)
    if look["hair"] == "bun" and look["hat"] == "none":
        pen.ell(hx, hy - r * 1.05, 0.07, 0.06, (60, 40, 30, 255))
    pen.ell(hx, hy, r, r, look["skin"], w=0.014)
    if look["hat"] == "none":
        if look["hair"] == "spiky":
            pts = []
            for k in range(7):
                a = math.pi * (1.05 + k * 0.15)
                pts.append((hx + math.cos(a) * r * 1.0, hy + math.sin(a) * r * 1.0))
                a2 = a + 0.075 * math.pi
                pts.append((hx + math.cos(a2) * r * 1.25, hy + math.sin(a2) * r * 1.25))
            pen.poly([(hx - r * 0.98, hy - r * 0.05)] + pts + [(hx + r * 0.98, hy - r * 0.05)], (50, 38, 30, 255), w=0.01)
        elif look["hair"] == "side":
            pen.d.chord(tuple(v * pen.s for v in (hx - r * 1.02, hy - r * 1.02, hx + r * 1.02, hy + r * 0.7)),
                        190, 350, fill=(60, 45, 35, 255), outline=INK, width=max(1, int(0.012 * s)))
    _face(pen, look, emotion, hx, hy, r, mouth, blink, look_dx=(0.6 * facing if look_dx is None else look_dx))
    if look["hat"] != "none":
        _hat(pen, look, hx, hy - r - 0.02)
    out = img.resize((int(CW * size / CH), int(size)), Image.LANCZOS)
    return out


# ---------------------------------------------------------------- animation helpers
def _q(v, step):
    return int(round(v / step)) * step


class Puppet:
    """Animated character with continuous 'acting': arms move with the speech, poses blend smoothly
    from shot to shot, the eyes look around, the body sways and breathes, the eyes blink.
    Drawn states are cached (angles are rounded) so long videos still render fast."""

    def __init__(self, look, size_px, seed=0, facing=1):
        self.look, self.size, self.facing = look, int(size_px), facing
        self.cache = {}
        self.rnd = random.Random(seed)
        self.next_blink = self.rnd.uniform(1.0, 3.5)
        self.blink_until = -1.0
        self.arms = None            # current (lu, lf, ru, rf)
        self.eye, self.eye_target, self.next_eye = 0.6 * facing, 0.6 * facing, 0.0
        self.talk = 0.0             # smoothed speaking energy

    def _draw(self, key):
        if key not in self.cache:
            if len(self.cache) > 400:
                self.cache.clear()
            emotion, mouth, blink, lu, lf, ru, rf, eye, bob, sway, walk, facing = key
            self.cache[key] = draw_character(self.look, emotion, "down", mouth, blink, bob / 8.0, self.size,
                                             facing, arms=(lu, lf, ru, rf), look_dx=eye, sway=sway,
                                             walk=None if walk < 0 else walk / 8.0)
        return self.cache[key]

    def sprite(self, emotion, pose, mouth, blink, phase):
        """Old simple interface (static pose)."""
        (lu, lf), (ru, rf) = POSES.get(pose, POSES["down"])
        return self._draw((emotion, mouth, blink, lu, lf, ru, rf, _q(0.6 * self.facing, 0.25),
                           int(phase * 8) % 8, 0.0, -1, self.facing))

    def act(self, t, emotion, pose, mouth, blink, dt=1 / 30, walking=False, facing=None):
        """Sprite for time t with natural motion. Call once per frame, in order.
        walking=True plays a walk cycle (arms swing opposite to the legs)."""
        facing = self.facing if facing is None else facing
        if walking:
            sw = 30 * math.sin(2 * math.pi * t * 1.8)
            target = (14 + sw, 10, 14 - sw, 10)
            self.arms = target if self.arms is None else tuple(a + (b - a) * 0.5 for a, b in zip(self.arms, target))
            lu_, lf_, ru_, rf_ = (_q(v, 8) for v in self.arms)
            wp = int((t * 1.8 % 1.0) * 8) % 8
            return self._draw((emotion, mouth, blink, lu_, lf_, ru_, rf_, _q(0.9 * facing, 0.3), wp, 0.0, wp,
                               facing))
        (lu, lf), (ru, rf) = POSES.get(pose, POSES["down"])
        self.talk += ((mouth / 2.0) - self.talk) * 0.25
        e = self.talk
        # speech 'beat' gestures: the free hand moves with the voice, the other a little
        g1 = math.sin(t * 2 * math.pi * 1.15) * (6 + 22 * e)
        g2 = math.sin(t * 2 * math.pi * 0.8 + 1.3) * (4 + 10 * e)
        if pose in ("down", "point", "thinking"):
            ru, rf = ru + max(0, g1) * 1.4 + 10 * e, rf + g1 * 1.6 + 30 * e
            lu, lf = lu + max(0, g2) * 0.6, lf + g2 * 0.8
        elif pose in ("wave", "arms_up"):
            rf, lf = rf + g1, lf + g2
        else:
            ru, lu = ru + g2 * 0.5, lu - g2 * 0.5
        target = (lu, lf, ru, rf)
        if self.arms is None:
            self.arms = target
        k = 0.45  # snap quickly into the new pose (reference acting: hold, then change sharply)
        self.arms = tuple(a + (b - a) * k for a, b in zip(self.arms, target))
        # eyes look around: a new target every 0.7-2.2 s, quick 'saccade'
        if t >= self.next_eye:
            self.eye_target = self.rnd.choice([-0.9, -0.4, 0.0, 0.4, 0.9, 0.6 * self.facing])
            self.next_eye = t + self.rnd.uniform(0.7, 2.2)
        self.eye += (self.eye_target - self.eye) * 0.45
        sway = math.sin(t * 2 * math.pi * 0.23) * (0.6 + 0.6 * e)
        bob = int(((t * (1.6 if e > 0.15 else 0.45)) % 1.0) * 8) % 8
        lu_, lf_, ru_, rf_ = (_q(v, 8) for v in self.arms)
        return self._draw((emotion, mouth, blink, lu_, lf_, ru_, rf_, _q(self.eye, 0.3), bob, _q(sway, 0.5), -1,
                           facing))

    def blink_at(self, t):
        if t >= self.next_blink:
            self.blink_until = t + 0.12
            gap = self.rnd.uniform(2.5, 5.0)
            if self.rnd.random() < 0.15:
                gap = 0.25  # double blink
            self.next_blink = t + gap
        return t < self.blink_until


def mouth_levels(samples, sr, fps, frames):
    """Loudness per video frame -> mouth shape 0/1/2, never jumping two steps at once."""
    import numpy as np
    hop = sr / fps
    levels = []
    vals = []
    for f in range(frames):
        a, b = int(f * hop), int((f + 1) * hop)
        seg = samples[a:b]
        vals.append(float(np.sqrt((seg ** 2).mean())) if len(seg) else 0.0)
    top = max(vals) if vals else 0
    top = top or 1.0
    prev = 0
    for v in vals:
        x = v / top
        tgt = 2 if x > 0.55 else (1 if x > 0.18 else 0)
        if tgt > prev + 1:
            tgt = prev + 1
        if tgt < prev - 1:
            tgt = prev - 1
        levels.append(tgt)
        prev = tgt
    return levels
