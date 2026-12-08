"""Code-drawn cartoon props and particle effects, in the same thick-outline style as the puppets.
A scene can show a prop next to the character (money bag, phone, coffee cup...) and an effect
(money rain, confetti, sparkles) for big moments."""
import math
import random

from PIL import Image, ImageDraw

INK = (28, 24, 30, 255)
WHITE = (255, 255, 255, 255)

PROPS = ["money_bag", "cash", "coins", "phone", "laptop", "coffee", "shopping_bag", "contract", "trophy",
         "briefcase", "rocket", "lightbulb", "box", "burger", "sneaker", "car", "crown", "bomb"]
EFFECTS = ["money_rain", "confetti", "sparkles", "smoke", "fire", "none"]


def clean_prop(p):
    p = str(p or "").lower().strip().replace(" ", "_")
    return p if p in PROPS else None


def clean_effect(e):
    e = str(e or "").lower().strip().replace(" ", "_")
    return e if e in EFFECTS and e != "none" else None


_cache = {}


def draw_prop(name, size):
    """RGBA image of a prop, about `size` px tall, bottom-centred."""
    key = (name, int(size))
    if key in _cache:
        return _cache[key]
    ss = 2
    S = int(size * ss)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = max(2, int(S * 0.03))

    def P(x, y):
        return (x * S, y * S)

    def E(x0, y0, x1, y1, fill):
        d.ellipse((x0 * S, y0 * S, x1 * S, y1 * S), fill=fill, outline=INK, width=w)

    def R(x0, y0, x1, y1, fill, r=0.05):
        d.rounded_rectangle((x0 * S, y0 * S, x1 * S, y1 * S), radius=int(r * S), fill=fill, outline=INK, width=w)

    def POLY(pts, fill):
        d.polygon([P(x, y) for x, y in pts], fill=fill, outline=INK, width=w)

    def TXT(x, y, s, fill=INK, scale=0.3):
        from PIL import ImageFont
        import fx
        f = ImageFont.truetype(fx.big_font_path(), max(8, int(S * scale)))
        d.text(P(x, y), s, font=f, fill=fill, anchor="mm")

    g, dg = (98, 178, 92, 255), (60, 130, 60, 255)
    gold, dgold = (250, 200, 60, 255), (200, 150, 30, 255)
    if name == "money_bag":
        E(0.18, 0.32, 0.82, 0.98, (214, 170, 110, 255))
        POLY([(0.38, 0.36), (0.3, 0.18), (0.7, 0.18), (0.62, 0.36)], (214, 170, 110, 255))
        R(0.34, 0.3, 0.66, 0.38, (150, 100, 60, 255), 0.02)
        TXT(0.5, 0.67, "$", (60, 130, 60, 255), 0.36)
    elif name == "cash":
        for k in range(4):
            y = 0.62 - k * 0.12
            R(0.1, y, 0.9, y + 0.3, g, 0.03)
            E(0.42, y + 0.07, 0.58, y + 0.23, dg)
    elif name == "coins":
        for k, (cx, n) in enumerate(((0.3, 5), (0.55, 7), (0.78, 4))):
            for j in range(n):
                y = 0.88 - j * 0.09
                E(cx - 0.13, y - 0.05, cx + 0.13, y + 0.05, gold if j % 2 == 0 else dgold)
    elif name == "phone":
        R(0.3, 0.05, 0.7, 0.98, (40, 40, 50, 255), 0.08)
        R(0.34, 0.12, 0.66, 0.86, (120, 200, 250, 255), 0.03)
        E(0.46, 0.89, 0.54, 0.95, (90, 90, 100, 255))
    elif name == "laptop":
        R(0.12, 0.25, 0.88, 0.8, (60, 60, 70, 255), 0.04)
        R(0.17, 0.3, 0.83, 0.75, (120, 200, 250, 255), 0.02)
        POLY([(0.02, 0.8), (0.98, 0.8), (0.9, 0.92), (0.1, 0.92)], (150, 150, 160, 255))
    elif name == "coffee":
        POLY([(0.22, 0.3), (0.78, 0.3), (0.7, 0.96), (0.3, 0.96)], WHITE)
        R(0.2, 0.22, 0.8, 0.32, (90, 60, 40, 255), 0.03)
        R(0.3, 0.5, 0.7, 0.72, (40, 120, 80, 255), 0.03)
        for k in range(3):
            d.arc((S * (0.32 + k * 0.12), S * 0.02, S * (0.42 + k * 0.12), S * 0.18), 200, 340, fill=INK, width=w)
    elif name == "shopping_bag":
        d.arc((S * 0.35, S * 0.1, S * 0.65, S * 0.45), 180, 360, fill=INK, width=int(w * 1.5))
        R(0.18, 0.3, 0.82, 0.98, (230, 90, 70, 255), 0.03)
    elif name == "contract":
        R(0.2, 0.05, 0.8, 0.95, WHITE, 0.03)
        for k in range(6):
            d.line((S * 0.28, S * (0.18 + k * 0.1), S * 0.72, S * (0.18 + k * 0.1)), fill=(150, 150, 160), width=w)
        d.line((S * 0.3, S * 0.84, S * 0.55, S * 0.8, S * 0.7, S * 0.86), fill=(40, 60, 200), width=w)
    elif name == "trophy":
        d.pieslice((S * 0.2, S * 0.0, S * 0.8, S * 0.62), 0, 180, fill=gold, outline=INK, width=w)
        R(0.44, 0.6, 0.56, 0.8, gold, 0.01)
        R(0.28, 0.8, 0.72, 0.96, (120, 80, 50, 255), 0.02)
        d.arc((S * 0.05, S * 0.12, S * 0.32, S * 0.42), 90, 270, fill=INK, width=w)
        d.arc((S * 0.68, S * 0.12, S * 0.95, S * 0.42), 270, 90, fill=INK, width=w)
    elif name == "briefcase":
        R(0.38, 0.22, 0.62, 0.36, None, 0.04)
        R(0.08, 0.32, 0.92, 0.96, (120, 72, 40, 255), 0.06)
        R(0.44, 0.52, 0.56, 0.62, gold, 0.01)
    elif name == "rocket":
        POLY([(0.5, 0.02), (0.68, 0.3), (0.68, 0.75), (0.32, 0.75), (0.32, 0.3)], WHITE)
        E(0.42, 0.3, 0.58, 0.46, (120, 200, 250, 255))
        POLY([(0.32, 0.55), (0.16, 0.82), (0.32, 0.75)], (230, 72, 51, 255))
        POLY([(0.68, 0.55), (0.84, 0.82), (0.68, 0.75)], (230, 72, 51, 255))
        POLY([(0.38, 0.75), (0.5, 0.98), (0.62, 0.75)], (250, 170, 40, 255))
    elif name == "lightbulb":
        E(0.2, 0.02, 0.8, 0.62, (255, 230, 90, 255))
        R(0.36, 0.6, 0.64, 0.86, (160, 160, 170, 255), 0.03)
        for k in range(8):
            a = k * math.pi / 4
            d.line((S * (0.5 + math.cos(a) * 0.36), S * (0.32 + math.sin(a) * 0.36),
                    S * (0.5 + math.cos(a) * 0.46), S * (0.32 + math.sin(a) * 0.46)), fill=(255, 200, 40), width=w)
    elif name == "box":
        POLY([(0.1, 0.35), (0.5, 0.2), (0.9, 0.35), (0.5, 0.5)], (220, 170, 110, 255))
        POLY([(0.1, 0.35), (0.5, 0.5), (0.5, 0.98), (0.1, 0.83)], (200, 150, 95, 255))
        POLY([(0.9, 0.35), (0.5, 0.5), (0.5, 0.98), (0.9, 0.83)], (180, 130, 80, 255))
    elif name == "burger":
        d.chord((S * 0.12, S * 0.18, S * 0.88, S * 0.7), 180, 360, fill=(230, 160, 70, 255), outline=INK, width=w)
        R(0.1, 0.44, 0.9, 0.56, (90, 170, 70, 255), 0.03)
        R(0.12, 0.54, 0.88, 0.7, (110, 60, 40, 255), 0.04)
        R(0.12, 0.7, 0.88, 0.86, (230, 160, 70, 255), 0.05)
    elif name == "sneaker":
        POLY([(0.05, 0.85), (0.08, 0.5), (0.4, 0.45), (0.62, 0.62), (0.95, 0.72), (0.95, 0.85)], WHITE)
        R(0.04, 0.82, 0.96, 0.94, (230, 72, 51, 255), 0.03)
        d.line((S * 0.25, S * 0.6, S * 0.7, S * 0.78), fill=(230, 72, 51), width=w * 2)
    elif name == "car":
        R(0.05, 0.45, 0.95, 0.8, (52, 152, 219, 255), 0.08)
        POLY([(0.25, 0.47), (0.35, 0.25), (0.68, 0.25), (0.8, 0.47)], (52, 152, 219, 255))
        R(0.38, 0.29, 0.66, 0.45, (200, 235, 255, 255), 0.02)
        E(0.15, 0.68, 0.35, 0.92, (40, 40, 50, 255))
        E(0.65, 0.68, 0.85, 0.92, (40, 40, 50, 255))
    elif name == "crown":
        POLY([(0.1, 0.85), (0.1, 0.3), (0.3, 0.55), (0.5, 0.2), (0.7, 0.55), (0.9, 0.3), (0.9, 0.85)], gold)
        for x in (0.3, 0.5, 0.7):
            E(x - 0.05, 0.62, x + 0.05, 0.72, (230, 72, 51, 255))
    elif name == "bomb":
        E(0.14, 0.3, 0.86, 0.98, (40, 40, 50, 255))
        R(0.42, 0.22, 0.58, 0.34, (90, 90, 100, 255), 0.02)
        d.line((S * 0.5, S * 0.22, S * 0.62, S * 0.06), fill=(150, 110, 60), width=w)
        E(0.6, 0.0, 0.7, 0.1, (255, 170, 40, 255))
    out = img.resize((int(size), int(size)), Image.LANCZOS)
    _cache[key] = out
    return out


# ---------------------------------------------------------------- particle effects
class Particles:
    """Money rain / confetti / sparkles falling over the scene."""

    def __init__(self, kind, w, h, seed=0, n=None):
        self.kind, self.w, self.h = kind, w, h
        rnd = random.Random(seed)
        n = n or {"money_rain": 26, "confetti": 70, "smoke": 22, "fire": 40, "dust": 26}.get(kind, 18)
        self.p = [(rnd.uniform(0, w), rnd.uniform(-h, 0), rnd.uniform(0.6, 1.4), rnd.uniform(0, 6.28),
                   rnd.choice([(230, 72, 51), (36, 123, 160), (242, 177, 52), (91, 170, 98), (142, 84, 170)]))
                  for _ in range(n)]

    def draw(self, frame, t):
        d = ImageDraw.Draw(frame, "RGBA")
        w, h = self.w, self.h
        if self.kind == "dust":
            # tiny specks of dust floating in the light: slow drift, soft twinkle
            for k, (x, y0, sp, ph, col) in enumerate(self.p):
                cx = (x + t * w * 0.012 * sp + math.sin(t * 0.7 + ph) * w * 0.01) % w
                cy = ((y0 % h) - t * h * 0.02 * sp + math.cos(t * 0.5 + ph) * h * 0.01) % h
                r = h * (0.0025 + 0.002 * (k % 3))
                a = int(70 + 60 * (math.sin(t * 1.3 + ph) + 1) / 2)
                d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 245, 220, a))
            return
        if self.kind in ("smoke", "fire"):
            # rising puffs from the bottom of the frame (a business 'going up in smoke'), drawn small,
            # blurred and blended so they look soft instead of like bubbles
            from PIL import ImageFilter
            q = 4
            layer = Image.new("RGBA", (w // q, h // q), (0, 0, 0, 0))
            dl = ImageDraw.Draw(layer)
            for k, (x, y0, sp, ph, col) in enumerate(self.p):
                life = ((t * 0.45 * sp + (y0 / -h)) % 1.0)
                cx = (x + math.sin(t * 1.5 + ph) * w * 0.03 + (life * w * 0.04 if k % 2 else -life * w * 0.04)) / q
                cy = h * (1.05 - life * (0.9 if self.kind == "smoke" else 0.45)) / q
                if self.kind == "smoke":
                    r = h * (0.05 + life * 0.14) / q
                    g = int(70 + life * 60)
                    dl.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(g, g, g + 6, int(120 * (1 - life))))
                else:
                    r = h * (0.05 * (1 - life) + 0.012) / q
                    c = (255, int(230 - life * 150), int(90 - life * 80), int(230 * (1 - life)))
                    dl.ellipse((cx - r * 0.8, cy - r * 1.4, cx + r * 0.8, cy + r), fill=c)
            layer = layer.filter(ImageFilter.GaussianBlur(3 if self.kind == "smoke" else 1.5)).resize((w, h))
            frame.paste(layer, (0, 0), layer)
            return
        for x, y0, sp, ph, col in self.p:
            if self.kind == "sparkles":
                tw = (math.sin(t * 6 + ph) + 1) / 2
                if tw < 0.3:
                    continue
                cx, cy = x, (y0 % h + h) % h
                r = h * 0.018 * tw
                d.polygon([(cx, cy - r * 2), (cx + r * 0.5, cy - r * 0.5), (cx + r * 2, cy), (cx + r * 0.5, cy + r * 0.5),
                           (cx, cy + r * 2), (cx - r * 0.5, cy + r * 0.5), (cx - r * 2, cy), (cx - r * 0.5, cy - r * 0.5)],
                          fill=(255, 225, 90))
                continue
            y = y0 + t * h * 0.35 * sp
            if y > h * 1.1:
                continue
            xx = x + math.sin(t * 2 + ph) * w * 0.02
            if self.kind == "money_rain":
                bw, bh = h * 0.07, h * 0.035
                a = math.sin(t * 3 + ph) * 0.5
                ca, sa = math.cos(a), math.sin(a)
                pts = [(xx + (dx * ca - dy * sa), y + (dx * sa + dy * ca))
                       for dx, dy in ((-bw, -bh), (bw, -bh), (bw, bh), (-bw, bh))]
                d.polygon(pts, fill=(110, 185, 105), outline=(40, 90, 40))
            else:
                s = h * 0.012
                d.rectangle((xx - s, y - s * 0.5, xx + s, y + s * 0.5), fill=col)
