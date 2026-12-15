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
HAIRS = ["none", "spiky", "side", "bun", "short"]
# light to deep skin tones: the cast looks like real people, not white blobs
SKINS = [(255, 228, 206, 255), (246, 208, 178, 255), (226, 176, 136, 255), (176, 122, 86, 255), (120, 80, 56, 255)]
HAIR_COLORS = [(52, 38, 30, 255), (28, 24, 26, 255), (110, 70, 40, 255), (196, 150, 80, 255), (150, 150, 155, 255)]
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


FEMALE_HAIRS = ["long", "bob", "ponytail", "bun"]
LIPS = [(196, 60, 80, 255), (170, 70, 70, 255), (214, 96, 110, 255)]
BLOUSES = ["#faf4ec", "#f6d6d0", "#d8e6f5", "#f3e3b0"]


def clean_look(look, seed=None, gender=None):
    """Validates a character look from the script writer (any missing field gets a sensible default).
    gender: 'male' / 'female' wins over the look; 'random' picks one (about 40 % women, for crowds);
    otherwise the look's own 'gender' field, default male."""
    rnd = random.Random(seed)
    look = look if isinstance(look, dict) else {}
    g = gender or look.get("gender")
    if g == "random":
        g = "female" if rnd.random() < 0.4 else "male"
    female = str(g).lower() in ("female", "woman", "f")
    hairs = FEMALE_HAIRS if female else HAIRS
    hat_ok = look.get("hat") in HATS and not (female and look.get("hat") in ("top", "hardhat"))
    out = {
        "gender": "female" if female else "male",
        "hat": look.get("hat") if hat_ok else ("none" if female and rnd.random() < 0.75
                                                else rnd.choice([h for h in HATS if h not in ("hardhat", "top")]
                                                                if female else [h for h in HATS if h != "hardhat"])),
        "hair": look.get("hair") if look.get("hair") in hairs else rnd.choice(hairs),
        "mustache": False if female else (bool(look.get("mustache")) if "mustache" in look else rnd.random() < 0.4),
        "beard": False if female else (bool(look.get("beard")) if "beard" in look else rnd.random() < 0.15),
        "glasses": bool(look.get("glasses")) if "glasses" in look else rnd.random() < 0.3,
        "suit": _hex(look.get("suit_color"), _hex(rnd.choice(SUITS), None)),
        "tie": _hex(look.get("tie_color"), _hex(rnd.choice(["#d64045", "#e9b44c", "#ffffff", "#50a2a7"]), None)),
        "hat_color": _hex(look.get("hat_color"), _hex(rnd.choice(HATCOL), None)),
        "skin": SKINS[rnd.choices(range(len(SKINS)), weights=[4, 4, 3, 2, 2])[0]],
        "hair_color": HAIR_COLORS[rnd.choices(range(len(HAIR_COLORS)), weights=[4, 3, 2, 1, 1])[0]],
    }
    if female:
        out["skirt"] = bool(look.get("skirt")) if "skirt" in look else rnd.random() < 0.5
        out["lips"] = rnd.choice(LIPS)
        out["blouse"] = _hex(rnd.choice(BLOUSES), None)
        if out["hat"] != "none" and out["hair"] in ("long", "bob"):
            out["hair"] = "bun"  # long hair under a hat would be hidden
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
    "hands_on_head": ((150, 185), (150, 185)),  # hands on the upper sides of the head, eyes free
    "thinking": ((12, 6), (35, 200)),
    "shrug": ((48, 115), (48, 115)),
    "hands_on_hips": ((40, -40), (40, -40)),
    "head_scratch": ((12, 6), (115, 205)),
    "fists_up": ((70, 165), (70, 165)),
    "presenting": ((12, 6), (75, 55)),
    "thumbs_up": ((12, 6), (55, 165)),
}


OUT = 0.013  # outline width (character units): one thick dark contour around every body part


def _chaikin(pts, n=3):
    """Rounds the corners of a closed polygon (corner cutting): jackets get soft shoulders, no sharp kinks."""
    for _ in range(n):
        m, out = len(pts), []
        for i in range(m):
            (px, py), (qx, qy) = pts[i], pts[(i + 1) % m]
            out += [(0.75 * px + 0.25 * qx, 0.75 * py + 0.25 * qy), (0.25 * px + 0.75 * qx, 0.25 * py + 0.75 * qy)]
        pts = out
    return pts


def _clip(pts, a, b, c):
    """Part of a convex-ish polygon where a*x + b*y + c >= 0 (Sutherland-Hodgman) - used for cel shading."""
    out = []
    for i in range(len(pts)):
        p, q = pts[i], pts[(i + 1) % len(pts)]
        fp, fq = a * p[0] + b * p[1] + c, a * q[0] + b * q[1] + c
        if fp >= 0:
            out.append(p)
        if (fp >= 0) != (fq >= 0):
            k = fp / (fp - fq)
            out.append((p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k))
    return out


def _shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3]) + (255,)


class _Group:
    """Body parts drawn as ONE piece: first every part's dark outline (slightly bigger), then every fill on top.
    Where parts overlap the inner lines disappear, so joints (shoulder, elbow, hip) never show a gap or a seam -
    the trick cut-out animators use so limbs look attached when they rotate."""

    def __init__(self):
        self.items = []

    def ell(self, cx, cy, rx, ry, fill):
        self.items.append(("e", (cx, cy, rx, ry), fill))
        return self

    def poly(self, pts, fill):
        self.items.append(("p", list(pts), fill))
        return self

    def cap(self, x0, y0, r0, x1, y1, r1, fill):
        """Tapered capsule (a limb segment) from (x0, y0) radius r0 to (x1, y1) radius r1."""
        self.items.append(("c", (x0, y0, r0, x1, y1, r1), fill))
        return self

    @staticmethod
    def _cap_pts(x0, y0, r0, x1, y1, r1):
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy) or 1e-6
        nx, ny = -dy / ln, dx / ln
        return [(x0 + nx * r0, y0 + ny * r0), (x1 + nx * r1, y1 + ny * r1),
                (x1 - nx * r1, y1 - ny * r1), (x0 - nx * r0, y0 - ny * r0)]

    def draw(self, pen, ink=OUT):
        d, s = pen.d, pen.s
        for grow, colour in (((ink, INK), (0.0, None)) if ink > 0 else ((0.0, None),)):
            for kind, g, fill in self.items:
                col = colour or fill
                if kind == "e":
                    cx, cy, rx, ry = g
                    d.ellipse(((cx - rx - grow) * s, (cy - ry - grow) * s, (cx + rx + grow) * s, (cy + ry + grow) * s),
                              fill=col)
                elif kind == "c":
                    x0, y0, r0, x1, y1, r1 = g
                    for (x, y, r) in ((x0, y0, r0), (x1, y1, r1)):
                        d.ellipse(((x - r - grow) * s, (y - r - grow) * s, (x + r + grow) * s, (y + r + grow) * s),
                                  fill=col)
                    d.polygon([(x * s, y * s) for x, y in self._cap_pts(x0, y0, r0 + grow, x1, y1, r1 + grow)],
                              fill=col)
                else:
                    pts = [(x * s, y * s) for x, y in g]
                    d.polygon(pts, fill=col)
                    if grow:
                        d.line(pts + pts[:2], fill=col, width=max(1, int(2 * grow * s)), joint="curve")


def _arm_geom(sx, sy, side, upper, fore, length=0.2):
    """Joint positions of one arm. side = -1 (left of screen) or +1 (right)."""
    a1 = math.radians(upper)
    ex, ey = sx + side * math.sin(a1) * length, sy + math.cos(a1) * length
    a2 = math.radians(fore)
    ux, uy = side * math.sin(a2), math.cos(a2)
    fl = length * 0.95
    wx, wy = ex + ux * fl, ey + uy * fl
    cx_, cy_ = ex + ux * (fl - 0.028), ey + uy * (fl - 0.028)
    hx, hy = wx + ux * 0.03, wy + uy * 0.03
    tx, ty = hx + math.cos(a2) * side * 0.034, hy - math.sin(a2) * 0.034 * 0.6
    return {"s": (sx, sy), "e": (ex, ey), "c": (cx_, cy_), "w": (wx, wy), "hand": (hx, hy, tx, ty), "up": upper,
            "side": side}


RS, RE, RW = 0.046, 0.036, 0.032  # arm radii at shoulder (a deltoid bulge), elbow, wrist


def _hand(pen, hand, skin):
    """Mitten hand with a thumb, outlined on its own so it reads against the cuff (or the face)."""
    hx, hy, tx, ty = hand
    _Group().ell(hx, hy, 0.043, 0.045, skin).ell(tx, ty, 0.019, 0.019, skin).draw(pen)
    pen.ell(hx - 0.012, hy - 0.016, 0.014, 0.01, _tint(skin, 1.12), w=0)  # soft highlight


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
        pen.rrect(hx - 0.13, top - 0.17, hx + 0.13, top + 0.08, 0.02, c)  # stays inside the canvas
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
        for sx in (-1, 1):  # white of the eye, a big pupil, a sparkle: the face reads alive, not dotted
            pen.ell(hx + sx * ex, ey, 0.125 * r, 0.15 * r, WHITE, w=0.008)
            pen.ell(hx + sx * ex + dx * 0.8, ey + 0.015 * r, 0.075 * r, 0.088 * r, INK, w=0)
            pen.ell(hx + sx * ex + dx * 0.8 + 0.026 * r, ey - 0.02 * r, 0.026 * r, 0.026 * r, WHITE, w=0)
            if emotion in ("worried", "sad"):  # heavy upper lids
                pen.d.chord(tuple(v * pen.s for v in (hx + sx * ex - 0.13 * r, ey - 0.16 * r, hx + sx * ex + 0.13 * r,
                                                      ey + 0.1 * r)), 180, 360, fill=_skin(look.get("skin", WHITE),
                                                                                         0.9))
    if look.get("gender") == "female" and not blink and emotion not in ("happy", "excited"):
        for sx in (-1, 1):  # lashes on the outer corner
            x0, y0 = hx + sx * (ex + 0.1 * r), ey - 0.1 * r
            for k in range(2):
                pen.line([(x0 - sx * k * 0.035 * r, y0 - k * 0.02 * r),
                          (x0 + sx * (0.06 - k * 0.02) * r, y0 - (0.07 + k * 0.03) * r)], w=0.008)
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
    if look["beard"]:  # a crescent along the jaw, the mouth stays free
        outer = [(hx + math.cos(math.radians(a)) * r * 0.99, hy + math.sin(math.radians(a)) * r * 0.97)
                 for a in range(12, 169, 6)]
        inner = [(hx + math.cos(math.radians(a)) * r * 0.5, my + 0.05 * r + math.sin(math.radians(a)) * r * 0.28)
                 for a in range(168, 11, -6)]
        pen.poly(outer + inner, look.get("hair_color", (70, 50, 40, 255)), w=0.008)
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
        pen.arc(hx, my - 0.06 * r, 0.14 * r, 0.08 * r, 20, 160, w=0.013,
                fill=look.get("lips", INK) if look.get("gender") == "female" else INK)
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


def _hair(pen, look, hx, hy, r, facing):
    """Hair drawn as an outlined cap over the skull (the forehead line stays visible)."""
    style, col = look["hair"], look.get("hair_color", HAIR_COLORS[0])
    if style == "none":
        return
    g = _Group()
    if style == "spiky":
        a0, a1 = math.pi + 0.36, 2 * math.pi - 0.36   # hairline above the eyebrows
        pts = []
        for k in range(8):
            a = a0 + (a1 - a0) * k / 7
            pts.append((hx + math.cos(a) * r * 1.0, hy + math.sin(a) * r * 1.0))
            if k < 7:
                a2 = a + (a1 - a0) / 14
                pts.append((hx + math.cos(a2) * r * 1.24, hy + math.sin(a2) * r * 1.24))
        g.poly(pts + [(hx + r * 0.55, hy - r * 0.42), (hx - r * 0.55, hy - r * 0.42)], col)
    elif style == "bun":
        g.ell(hx, hy - r * 1.02, r * 0.3, r * 0.26, col)
    if style in ("side", "short", "bun"):
        # skull cap: upper part of a slightly bigger circle, fringe swept to one side
        pts = [(hx + math.cos(math.radians(a)) * r * 1.04, hy - 0.02 * r + math.sin(math.radians(a)) * r * 1.04)
               for a in range(190, 351, 8)]
        f = facing or 1
        fringe = [(hx + f * r * 0.99, hy - r * 0.22), (hx + f * r * 0.4, hy - r * 0.5),
                  (hx - f * r * 0.15, hy - r * (0.4 if style == "side" else 0.56)), (hx - f * r * 0.99, hy - r * 0.22)]
        g.poly((pts if f > 0 else pts[::-1]) + fringe if f > 0 else pts + fringe[::-1], col)
    g.draw(pen, ink=OUT * 0.85)


def _tint(c, k, cool=False):
    """Lighter (k > 1) or darker colour; darker shades drift a little towards blue-violet like painted
    cel shading (plain black-mixed shadows look muddy)."""
    r_, g_, b_ = c[:3]
    if k >= 1:
        return tuple(min(255, int(v + (255 - v) * (k - 1))) for v in (r_, g_, b_)) + (255,)
    sh = (int(r_ * k * 0.92), int(g_ * k * 0.95), int(min(255, b_ * k * 1.08 + 10)))
    return tuple(max(0, v) for v in sh) + (255,)


def _skin(c, k):
    """Skin shading stays warm (reddish-brown), never violet."""
    r_, g_, b_ = c[:3]
    if k >= 1:
        return _tint(c, k)
    return (int(r_ * k), int(g_ * k * 0.93), int(b_ * k * 0.88), 255)


def _hair_back(pen, look, hx, hy, r):
    """Long hair, bob and ponytail have a part BEHIND the head (drawn before it)."""
    style, col = look["hair"], look.get("hair_color", HAIR_COLORS[0])
    g = _Group()
    if style == "long":
        g.poly(_chaikin([(hx - r * 1.08, hy - r * 0.2), (hx - r * 1.15, hy + r * 1.25), (hx - r * 0.5, hy + r * 1.45),
                         (hx + r * 0.5, hy + r * 1.45), (hx + r * 1.15, hy + r * 1.25), (hx + r * 1.08, hy - r * 0.2),
                         (hx, hy - r * 1.1)], 3), col)
    elif style == "bob":
        g.poly(_chaikin([(hx - r * 1.12, hy - r * 0.3), (hx - r * 1.1, hy + r * 0.75), (hx - r * 0.7, hy + r * 0.9),
                         (hx + r * 0.7, hy + r * 0.9), (hx + r * 1.1, hy + r * 0.75), (hx + r * 1.12, hy - r * 0.3),
                         (hx, hy - r * 1.12)], 3), col)
    elif style == "ponytail":
        g.ell(hx - r * 0.95, hy - r * 0.1, r * 0.28, r * 0.5, col)
    if g.items:
        g.draw(pen)


def _hair(pen, look, hx, hy, r, facing):
    """Hair drawn as an outlined cap over the skull (the forehead line stays visible)."""
    style, col = look["hair"], look.get("hair_color", HAIR_COLORS[0])
    if style == "none":
        return
    g = _Group()
    if style == "spiky":
        a0, a1 = math.pi + 0.36, 2 * math.pi - 0.36   # hairline above the eyebrows
        pts = []
        for k in range(8):
            a = a0 + (a1 - a0) * k / 7
            pts.append((hx + math.cos(a) * r * 1.0, hy + math.sin(a) * r * 1.0))
            if k < 7:
                a2 = a + (a1 - a0) / 14
                pts.append((hx + math.cos(a2) * r * 1.24, hy + math.sin(a2) * r * 1.24))
        g.poly(pts + [(hx + r * 0.55, hy - r * 0.42), (hx - r * 0.55, hy - r * 0.42)], col)
    elif style == "bun":
        g.ell(hx, hy - r * 1.02, r * 0.3, r * 0.26, col)
    if style in ("side", "short", "bun", "long", "bob", "ponytail"):
        # skull cap: upper part of a slightly bigger circle, fringe swept to one side
        pts = [(hx + math.cos(math.radians(a)) * r * 1.04, hy - 0.02 * r + math.sin(math.radians(a)) * r * 1.04)
               for a in range(190, 351, 8)]
        f = facing or 1
        low = 0.05 if style in ("long", "bob") else 0.22  # long hair frames the face lower
        fringe = [(hx + f * r * 0.99, hy - r * low), (hx + f * r * 0.4, hy - r * 0.5),
                  (hx - f * r * 0.15, hy - r * (0.4 if style == "side" else 0.56)), (hx - f * r * 0.99, hy - r * low)]
        g.poly((pts if f > 0 else pts[::-1]) + fringe if f > 0 else pts + fringe[::-1], col)
    g.draw(pen, ink=OUT * 0.85)
    # glossy highlight streak: the hair looks lit, not painted flat
    pen.arc(hx - r * 0.25, hy - r * 0.62, r * 0.32, r * 0.2, 200, 290, w=0.012, fill=_tint(col, 1.35))


def draw_character(look, emotion="neutral", pose="down", mouth=0, blink=False, phase=0.0, size=600,
                   facing=1, arms=None, look_dx=None, sway=0.0, walk=None):
    """Returns an RGBA sprite (feet at the bottom centre). size = total canvas height in px.
    arms = (left_upper, left_fore, right_upper, right_fore) in degrees overrides the pose;
    look_dx = -1..1 eye direction; sway = -1..1 sideways lean of the upper body;
    walk = 0..1 walk-cycle phase (legs swing, body bounces) or None when standing.
    Style: a cartoon person with ONE thick dark outline around the body. The jacket and both upper arms are
    outlined as one silhouette (the line runs around their union), so a swinging arm grows out of the
    shoulder at any angle - no seam, no notch, no 'dislocated' look. Forearms get their own outline where
    they cross the body; a crease line shows a lowered upper arm. Cel shading is hue-shifted, eyes have
    whites and a sparkle, hair has a gloss streak."""
    ss = 2  # draw at 2x, then average 2x2 pixels -> smooth (anti-aliased) outlines
    s = size / CH * ss
    img = Image.new("RGBA", (int(CW * s) // ss * ss, int(CH * s) // ss * ss), (0, 0, 0, 0))
    pen = _Pen(ImageDraw.Draw(img), s)
    bob = 0.006 * math.sin(phase * 2 * math.pi)
    lean = 0.018 * sway
    hx, hy, r = CX + lean * 1.6, 0.44 + bob, 0.235  # big head = more expressive
    suit, tie = look["suit"], look["tie"]
    skin = look.get("skin", SKINS[0])
    female = look.get("gender") == "female"
    skirt = female and look.get("skirt", False)
    pants = look.get("pants", (46, 46, 60, 255))
    lit = facing if facing else 1  # the light comes from the side the character faces
    # soft floor shadow grounds the character in the scene
    pen.ell(CX, 1.285, 0.25, 0.032, (0, 0, 0, 70), w=0)
    # legs + shoes
    legs, feet = _Group(), []
    leg_col = _skin(skin, 0.93) if skirt else pants
    leg_r = (0.036, 0.03) if skirt else (0.05, 0.043)
    if walk is None:
        for sx in (-1, 1):
            legs.cap(CX + sx * 0.068, 1.0, leg_r[0], CX + sx * 0.074, 1.228, leg_r[1], leg_col)
            feet.append((CX + sx * 0.088 + 0.012 * facing, 1.262))
    else:
        for k, sx in enumerate((-1, 1)):
            a = math.radians(28 * math.sin(2 * math.pi * walk + k * math.pi))  # legs swing in opposite phase
            hipx, hipy, ln = CX + sx * 0.055, 1.0, 0.24
            fx_, fy_ = hipx + math.sin(a) * ln * facing, hipy + math.cos(a) * ln
            legs.cap(hipx, hipy, leg_r[0], fx_, fy_, leg_r[1], leg_col)
            feet.append((fx_ + 0.022 * facing, fy_ + 0.03))
    legs.draw(pen)
    shoes = _Group()
    shoe_col = _tint(suit, 0.55) if female else (38, 30, 30, 255)
    for fx_, fy_ in feet:
        shoes.ell(fx_, fy_, 0.07 if female else 0.078, 0.032 if female else 0.036, shoe_col)
    shoes.draw(pen)
    for fx_, fy_ in feet:  # a glint on each shoe
        pen.ell(fx_ - 0.025, fy_ - 0.014, 0.022, 0.008, _tint(shoe_col, 1.5), w=0)
    (lu, lf), (ru, rf) = POSES.get(pose, POSES["down"])
    wig = 6 * math.sin(phase * 2 * math.pi)
    # neck (behind the collar) and long hair behind the head
    _Group().cap(hx * 0.5 + CX * 0.5, hy + r * 0.7, 0.046 if female else 0.048, CX + lean, 0.7 + bob, 0.05,
                 skin).draw(pen)
    _hair_back(pen, look, hx, hy, r)
    pen.ell(CX + lean * 0.8, 0.672 + bob, 0.05, 0.02, _skin(skin, 0.75), w=0)  # chin shadow on the neck
    # ---- jacket + both upper arms: ONE outlined silhouette
    t = 0.665 + bob
    waist = 0.165 if female else 0.182
    torso = _chaikin([(CX - 0.105 + lean, t), (CX + 0.105 + lean, t), (CX + 0.178 + lean * 0.7, t + 0.03),
                      (CX + waist, 0.82), (CX + 0.168, 1.045), (CX - 0.168, 1.045), (CX - waist, 0.82),
                      (CX - 0.178 + lean * 0.7, t + 0.03)], 3)
    shoulder_y = 0.722 + bob
    left = (lu + (wig if pose in ("wave", "shrug", "arms_up") else 0), lf + wig * 0.5)
    right = (ru + (wig if pose in ("wave", "point", "arms_up", "shrug") else 0), rf + wig)
    if arms is not None:
        left, right = (arms[0], arms[1]), (arms[2], arms[3])
    side_r = facing
    armg = [_arm_geom(CX - 0.135 * side_r + lean, shoulder_y, -side_r, left[0], left[1]),
            _arm_geom(CX + 0.135 * side_r + lean, shoulder_y, side_r, right[0], right[1])]
    skirt_pts = None
    if skirt:  # a pencil skirt over the legs, outlined with the jacket hem
        skirt_pts = _chaikin([(CX - 0.15, 0.98), (CX + 0.15, 0.98), (CX + 0.13, 1.13), (CX - 0.13, 1.13)], 2)
        _Group().poly(skirt_pts, _tint(suit, 0.8)).draw(pen)
    body = _Group().poly(torso, suit)
    for a in armg:
        body.cap(*a["s"], RS, *a["e"], RE, suit)
        body.cap(*a["e"], RE, *a["c"], RW, suit).cap(*a["c"], RW, *a["w"], RW * 0.92, WHITE)
    # pass 1: the dark outline of the whole union (torso, sleeves, cuffs)
    ink = _Group()
    ink.items = [(k, g, INK) for k, g, _ in body.items]
    ink.draw(pen)  # fills everything with ink, grown by the outline width
    # pass 2: jacket fill + painted shading
    pen.poly(torso, suit, w=0)
    shade = _clip(torso, lit * -1.0, lit * 0.12, lit * (CX + lean) - 0.095 - lit * 0.12 * 0.7)
    shade = _clip(shade, 0.0, 1.0, -(0.8 + bob)) if len(shade) >= 3 else shade
    if len(shade) >= 3:
        pen.poly(shade, _tint(suit, 0.78), w=0)
    rim = _clip(torso, lit * 1.0, 0.0, -lit * (CX + lean) - 0.15)  # thin lit rim on the near side
    if len(rim) >= 3:
        pen.poly(rim, _tint(suit, 1.14), w=0)
    if female:  # blouse V, a necklace; no tie
        pen.poly([(CX - 0.07 + lean, t + 0.004), (CX + 0.07 + lean, t + 0.004), (CX + lean * 0.4, 0.86)],
                 _hex(look.get("blouse"), (250, 244, 236, 255)), w=0.008)
        pen.arc(CX + lean, t + 0.005, 0.05, 0.07, 30, 150, w=0.006, fill=(236, 200, 90, 255))
        pen.ell(CX + lean, t + 0.075, 0.011, 0.011, (236, 200, 90, 255), w=0.004)
    else:  # shirt V, tie, knot
        pen.poly([(CX - 0.066 + lean, t + 0.004), (CX + 0.066 + lean, t + 0.004), (CX + lean * 0.4, 0.835)], WHITE,
                 w=0.008)
        pen.poly([(CX - 0.026 + lean, t + 0.03), (CX + 0.026 + lean, t + 0.03), (CX + 0.034 + lean * 0.3, 0.9),
                  (CX + lean * 0.3, 0.945), (CX - 0.034 + lean * 0.3, 0.9)], tie, w=0.008)
        pen.poly([(CX - 0.03 + lean, t + 0.004), (CX + 0.03 + lean, t + 0.004), (CX + 0.02 + lean, t + 0.04),
                  (CX - 0.02 + lean, t + 0.04)], _tint(tie, 0.8), w=0.007)  # tie knot
        pen.line([(CX - 0.15, 0.81), (CX - 0.085, 0.81)], fill=_tint(suit, 0.6), w=0.007)  # breast pocket
    pen.ell(CX, 0.985, 0.011, 0.011, _tint(suit, 0.55), w=0)
    # pass 3: forearm outlines where they cross the jacket (the arm reads as IN FRONT of the body)
    fore_ink = _Group()
    for a in armg:
        fore_ink.cap(*a["e"], RE, *a["c"], RW, INK).cap(*a["c"], RW, *a["w"], RW * 0.92, INK)
    fore_ink.items = [(k, g, INK) for k, g, _ in fore_ink.items]
    fore_ink.draw(pen)
    # pass 4: sleeve and cuff fills (no line at the shoulder: it is one piece with the jacket)
    for a in armg:
        _Group().cap(*a["s"], RS, *a["e"], RE, suit).cap(*a["e"], RE, *a["c"], RW, suit) \
            .cap(*a["c"], RW, *a["w"], RW * 0.92, WHITE).draw(pen, ink=0.0)
        sx_, sy_ = a["s"]
        ex_, ey_ = a["e"]
        if a["up"] < 55:  # crease along the inner side of a lowered upper arm
            nx_, ny_ = -(ey_ - sy_), (ex_ - sx_)
            ln = math.hypot(nx_, ny_) or 1
            k = a["side"] * RE * 0.95 / ln
            p0 = (sx_ + (ex_ - sx_) * 0.4 + nx_ * k, sy_ + (ey_ - sy_) * 0.4 + ny_ * k)
            pen.line([p0, (ex_ + nx_ * k, ey_ + ny_ * k)], fill=INK, w=OUT * 0.75)
    # hands near the head (hands on head, thinking, scratching) go in FRONT of it, the others now
    hands = [a["hand"] for a in armg]
    late = [hd for hd in hands if math.hypot(hd[0] - hx, hd[1] - hy) < r * 1.3]
    for hd in hands:
        if hd not in late:
            _hand(pen, hd, skin)
    # head with ears (one outlined piece), hue-shifted shading on the far side, a small nose
    _Group().ell(hx - r * 0.96, hy + r * 0.08, r * 0.17, r * 0.22, skin) \
        .ell(hx + r * 0.96, hy + r * 0.08, r * 0.17, r * 0.22, skin).ell(hx, hy, r, r * 0.98, skin).draw(pen)
    pen.ell(hx, hy, r * 0.995, r * 0.975, _skin(skin, 0.86), w=0)
    pen.ell(hx - lit * r * 0.07, hy - r * 0.06, r * 0.925, r * 0.91, skin, w=0)
    pen.ell(hx - lit * r * 0.42, hy - r * 0.5, r * 0.16, r * 0.09, _tint(skin, 1.25), w=0)  # forehead shine
    for sx in (-1, 1):  # inner ear
        pen.arc(hx + sx * r * 0.98, hy + r * 0.08, r * 0.08, r * 0.12, 90 - 70 * sx, 270 - 70 * sx, w=0.006,
                fill=_skin(skin, 0.7))
    if female:  # small earrings
        for sx in (-1, 1):
            pen.ell(hx + sx * r * 0.99, hy + r * 0.3, 0.014, 0.014, (236, 200, 90, 255), w=0.004)
    if look["hat"] == "none":
        _hair(pen, look, hx, hy, r, facing)
    _face(pen, look, emotion, hx, hy, r, mouth, blink, look_dx=(0.6 * facing if look_dx is None else look_dx))
    nx = hx + (look_dx if look_dx is not None else 0.6 * facing) * r * 0.06
    pen.arc(nx, hy + r * 0.12, r * 0.075, r * 0.065, 20, 160, w=0.008, fill=_skin(skin, 0.62))
    if look["hat"] != "none":
        _hat(pen, look, hx, hy - r - 0.02)
    for hd in late:
        _hand(pen, hd, skin)
    return img.reduce(ss)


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

    TIER = 1.12          # close-ups are drawn bigger in 12 % steps instead of being blown up (blurry)
    MAX_UP = 1.7
    CACHE_BYTES = 1.4e9  # memory budget for drawn sprites

    def tier(self, px):
        """Drawing size for a sprite shown `px` pixels tall: the base size, or the next 12 % step above px so
        the sprite is only ever scaled DOWN (sharp outlines in close-ups)."""
        if not px or px <= self.size * 1.04:
            return self.size
        k = math.ceil(math.log(min(px, self.size * self.MAX_UP) / self.size) / math.log(self.TIER) - 1e-9)
        return int(self.size * self.TIER ** k)

    def _draw(self, key, px=None):
        size = self.tier(px)
        key = key + (size,)
        if key not in self.cache:
            if getattr(self, "_bytes", 0) > self.CACHE_BYTES or len(self.cache) > 400:
                self.cache.clear()
                self._bytes = 0
            emotion, mouth, blink, lu, lf, ru, rf, eye, bob, sway, walk, facing, _ = key
            spr = draw_character(self.look, emotion, "down", mouth, blink, bob / 8.0, size,
                                 facing, arms=(lu, lf, ru, rf), look_dx=eye, sway=sway,
                                 walk=None if walk < 0 else walk / 8.0)
            self.cache[key] = spr
            self._bytes = getattr(self, "_bytes", 0) + spr.size[0] * spr.size[1] * 4
        return self.cache[key]

    def sprite(self, emotion, pose, mouth, blink, phase):
        """Old simple interface (static pose)."""
        (lu, lf), (ru, rf) = POSES.get(pose, POSES["down"])
        return self._draw((emotion, mouth, blink, lu, lf, ru, rf, _q(0.6 * self.facing, 0.25),
                           int(phase * 8) % 8, 0.0, -1, self.facing))

    def act(self, t, emotion, pose, mouth, blink, dt=1 / 30, walking=False, facing=None, px=None):
        """Sprite for time t with natural motion. Call once per frame, in order.
        walking=True plays a walk cycle (arms swing opposite to the legs); px = on-screen height (sharpness)."""
        facing = self.facing if facing is None else facing
        if walking:
            sw = 30 * math.sin(2 * math.pi * t * 1.8)
            target = (14 + sw, 10, 14 - sw, 10)
            self.arms = target if self.arms is None else tuple(a + (b - a) * 0.5 for a, b in zip(self.arms, target))
            lu_, lf_, ru_, rf_ = (_q(v, 8) for v in self.arms)
            wp = int((t * 1.8 % 1.0) * 8) % 8
            return self._draw((emotion, mouth, blink, lu_, lf_, ru_, rf_, _q(0.9 * facing, 0.3), wp, 0.0, wp,
                               facing), px)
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
                           facing), px)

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
