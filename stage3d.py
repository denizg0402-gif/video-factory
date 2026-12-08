"""3D-looking sets drawn in code (no AI needed): a real perspective camera projects simple 3D boxes
(walls, floor, desks, shelves, buildings), then light is added on top - a window light pool, soft
shadows in the corners (ambient occlusion), haze in the distance and a little glow. The 2D puppets
stand on the floor in front, like the reference cartoon-story channels (3D-style rooms, 2D people).

Every set also tells the renderer where its horizon is (HORIZON), so the camera can move the floor
more than the back wall - the parallax that makes the room read as 3D."""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SS = 2          # supersampling: draw at 2x, shrink -> smooth edges
EYE = 1.55      # camera height (m)
HORIZON = 0.40  # where the horizon sits on screen (share of the height)


class Cam:
    def __init__(self, w, h, vertical):
        self.w, self.h = w, h
        self.f = (h * 0.95) if vertical else (w * 0.62)   # focal length in pixels
        self.cx, self.cy = w / 2, h * HORIZON

    def p(self, x, y, z):
        z = max(z, 0.05)
        return (self.cx + self.f * x / z, self.cy - self.f * (y - EYE) / z)


def _shade(col, k):
    return tuple(int(max(0, min(255, c * k))) for c in col[:3])


def _quad(d, cam, pts, col, outline=None, width=0):
    d.polygon([cam.p(*q) for q in pts], fill=col, outline=outline, width=width)


def box(d, cam, x0, x1, y0, y1, z0, z1, col, ink=(35, 28, 32), lw=3):
    """Solid 3D box: draws the faces the camera can see, each with its own light."""
    lw = int(lw * SS)
    if y0 <= 0.001:  # soft contact shadow on the floor (ambient occlusion under the object)
        g = 0.18
        _quad(d, cam, [(x0 - g, 0.002, z0 - g), (x1 + g, 0.002, z0 - g), (x1 + g, 0.002, z1 + g),
                       (x0 - g, 0.002, z1 + g)], (0, 0, 0, 55))
    faces = []
    faces.append(([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], 1.0))      # front
    if y1 < EYE:
        faces.append(([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], 1.18))  # top (lit)
    else:
        faces.append(([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], 0.6))   # bottom
    if x1 < 0:
        faces.append(([(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)], 0.78))  # right side
    if x0 > 0:
        faces.append(([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], 0.72))  # left side
    for pts, k in faces[1:] + faces[:1]:
        _quad(d, cam, pts, _shade(col, k), ink, lw)


def _light(img, cam, pools, haze_col, haze=0.25, ao=0.35, vertical=False):
    """Adds light pools (soft bright ellipses), distance haze around the horizon and darker corners."""
    w, h = img.size
    arr = np.asarray(img).astype(np.float32) / 255.0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    lum = np.zeros((h, w), np.float32)
    for (px, py, rx, ry, power) in pools:
        lum += power * np.exp(-(((xx - px * w) / (rx * w)) ** 2 + ((yy - py * h) / (ry * h)) ** 2))
    warm = np.array([1.0, 0.93, 0.78], np.float32)
    arr = arr * (1 + lum[..., None] * 0.55 * warm) + lum[..., None] * 0.08 * warm
    # haze: things near the horizon (far away) get lighter and bluer
    d = np.abs(yy - cam.cy) / h
    fog = haze * np.exp(-(d / 0.16) ** 2)
    hc = np.array(haze_col, np.float32) / 255.0
    arr = arr * (1 - fog[..., None]) + hc * fog[..., None]
    # vignette-like ambient occlusion: corners and edges of the room fall into soft shadow
    vx = (xx / w - 0.5) * 2
    vy = (yy / h - 0.45) * 2
    occ = 1 - ao * np.clip((vx ** 2) * 0.55 + (vy ** 2) * (0.35 if vertical else 0.45), 0, 1)
    arr *= occ[..., None]
    return Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8), "RGB")


def _bloom(img, amount=0.22):
    bright = img.point(lambda v: max(0, v - 170) * 3)
    glow = bright.filter(ImageFilter.GaussianBlur(img.size[0] // 40))
    return Image.blend(img, Image.fromarray(np.clip(np.asarray(img).astype(np.int16) +
                                                    np.asarray(glow).astype(np.int16), 0, 255).astype(np.uint8)),
                       amount)


PALETTES = {
    "office": dict(wall=(226, 206, 176), side=(206, 182, 150), floor=(150, 104, 72), ceil=(240, 232, 218),
                   accent=(36, 123, 160), haze=(255, 236, 205)),
    "store": dict(wall=(246, 232, 204), side=(232, 212, 178), floor=(214, 196, 168), ceil=(250, 246, 236),
                  accent=(230, 72, 51), haze=(255, 245, 225)),
    "tech": dict(wall=(44, 56, 92), side=(34, 44, 74), floor=(30, 36, 58), ceil=(24, 30, 50),
                 accent=(80, 220, 200), haze=(90, 140, 210)),
    "factory": dict(wall=(150, 166, 180), side=(126, 140, 156), floor=(98, 102, 112), ceil=(110, 120, 132),
                    accent=(242, 177, 52), haze=(200, 214, 226)),
    "stage": dict(wall=(48, 34, 70), side=(36, 26, 54), floor=(70, 46, 40), ceil=(20, 14, 30),
                  accent=(255, 214, 120), haze=(120, 90, 160)),
    "money": dict(wall=(70, 96, 84), side=(54, 78, 66), floor=(64, 60, 56), ceil=(40, 52, 46),
                  accent=(242, 196, 60), haze=(150, 190, 160)),
    "studio": dict(wall=(240, 180, 130), side=(224, 156, 110), floor=(140, 90, 66), ceil=(250, 220, 190),
                   accent=(230, 72, 51), haze=(255, 220, 180)),
    "court": dict(wall=(196, 160, 118), side=(176, 138, 98), floor=(110, 70, 48), ceil=(230, 214, 190),
                  accent=(36, 70, 120), haze=(240, 222, 196)),
    "garage": dict(wall=(170, 170, 160), side=(150, 150, 140), floor=(120, 118, 112), ceil=(140, 140, 132),
                   accent=(242, 177, 52), haze=(220, 220, 205)),
    "restaurant": dict(wall=(200, 90, 70), side=(176, 74, 58), floor=(70, 52, 46), ceil=(60, 40, 36),
                       accent=(250, 220, 150), haze=(255, 200, 150)),
}


def room(theme, w, h, seed=0):
    """A 3D interior: back wall, side walls, ceiling and floor in perspective, then furniture."""
    rnd = random.Random(seed)
    vertical = h > w
    W_, H_ = w * SS, h * SS
    cam = Cam(W_, H_, vertical)
    pal = PALETTES.get(theme, PALETTES["studio"])
    img = Image.new("RGB", (W_, H_), pal["wall"])
    d = ImageDraw.Draw(img, "RGBA")  # RGBA mode: shadows and light cones blend
    hw = 2.3 if vertical else 5.2          # half width of the room
    ceil = 3.4 if theme not in ("factory", "stage") else 5.0
    zb = 9.0                               # back wall distance
    zn = 1.0
    ink = (40, 30, 34)
    # floor, ceiling, side walls
    _quad(d, cam, [(-hw, 0, zn), (hw, 0, zn), (hw, 0, zb), (-hw, 0, zb)], pal["floor"])
    _quad(d, cam, [(-hw, ceil, zn), (hw, ceil, zn), (hw, ceil, zb), (-hw, ceil, zb)], pal["ceil"])
    _quad(d, cam, [(-hw, 0, zn), (-hw, 0, zb), (-hw, ceil, zb), (-hw, ceil, zn)], pal["side"])
    _quad(d, cam, [(hw, 0, zn), (hw, 0, zb), (hw, ceil, zb), (hw, ceil, zn)], _shade(pal["side"], 0.92))
    _quad(d, cam, [(-hw, 0, zb), (hw, 0, zb), (hw, ceil, zb), (-hw, ceil, zb)], pal["wall"], ink, 3 * SS)
    # floor planks / tiles converge to the vanishing point (sells the depth)
    fl = _shade(pal["floor"], 0.86)
    for k in range(-8, 9):
        x = k * hw / 6
        d.line([cam.p(x, 0, zn), cam.p(x, 0, zb)], fill=fl, width=2 * SS)
    z = zn
    while z < zb:
        d.line([cam.p(-hw, 0, z), cam.p(hw, 0, z)], fill=fl, width=2 * SS)
        z *= 1.35
    # baseboard + room edges
    for side in (-hw, hw):
        d.line([cam.p(side, 0, zn), cam.p(side, 0, zb)], fill=ink, width=3 * SS)
        d.line([cam.p(side, ceil, zn), cam.p(side, ceil, zb)], fill=ink, width=3 * SS)
    _quad(d, cam, [(-hw, 0, zb - 0.01), (hw, 0, zb - 0.01), (hw, 0.18, zb - 0.01), (-hw, 0.18, zb - 0.01)],
          _shade(pal["wall"], 0.7))
    # ceiling lights
    for k in range(3):
        zz = 2.5 + k * 2.4
        for xx in ((-1.6, 1.6) if not vertical else (0,)):
            _quad(d, cam, [(xx - 0.5, ceil - 0.01, zz), (xx + 0.5, ceil - 0.01, zz),
                           (xx + 0.5, ceil - 0.01, zz + 0.5), (xx - 0.5, ceil - 0.01, zz + 0.5)], (255, 250, 230))
    pools = [(0.5, 0.95, 0.5, 0.25, 0.5)]
    furnish = FURNITURE.get(theme, _studio)
    pools += furnish(d, cam, rnd, pal, hw, ceil, zb, vertical) or []
    img = img.resize((w, h), Image.LANCZOS)
    cam_small = Cam(w, h, vertical)
    img = _light(img, cam_small, pools, pal["haze"], haze=0.22 if theme not in ("tech", "stage") else 0.15,
                 vertical=vertical)
    return _bloom(img)


# ---------------------------------------------------------------- furniture per theme
def _window(d, cam, x0, x1, y0, y1, zb, sky=((140, 200, 240), (220, 238, 250)), skyline=True, rnd=None):
    pts = [cam.p(x0, y0, zb - 0.02), cam.p(x1, y0, zb - 0.02), cam.p(x1, y1, zb - 0.02), cam.p(x0, y1, zb - 0.02)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    bx0, by0, bx1, by1 = int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))
    for yy in range(by0, by1):
        t = (yy - by0) / max(1, by1 - by0)
        col = tuple(int(sky[0][i] * (1 - t) + sky[1][i] * t) for i in range(3))
        d.line([(bx0, yy), (bx1, yy)], fill=col)
    if skyline and rnd is not None:
        x = bx0
        while x < bx1:
            bw = rnd.randint(int((bx1 - bx0) * 0.06), int((bx1 - bx0) * 0.14))
            bh = rnd.randint(int((by1 - by0) * 0.2), int((by1 - by0) * 0.7))
            d.rectangle((x, by1 - bh, min(bx1, x + bw), by1), fill=(120, 150, 180))
            for wy in range(by1 - bh + 8, by1 - 6, 14):
                for wx in range(x + 5, min(bx1, x + bw) - 6, 11):
                    if rnd.random() < 0.4:
                        d.rectangle((wx, wy, wx + 4, wy + 6), fill=(230, 240, 250))
            x += bw + 3
    ink = (40, 30, 34)
    d.rectangle((bx0, by0, bx1, by1), outline=ink, width=5 * SS)
    d.line([((bx0 + bx1) / 2, by0), ((bx0 + bx1) / 2, by1)], fill=ink, width=4 * SS)
    d.line([(bx0, (by0 + by1) / 2), (bx1, (by0 + by1) / 2)], fill=ink, width=3 * SS)


def _plant(d, cam, x, z, rnd):
    box(d, cam, x - 0.25, x + 0.25, 0, 0.55, z, z + 0.5, (200, 110, 70))
    cx, cy = cam.p(x, 1.0, z + 0.25)
    r = cam.f * 0.45 / (z + 0.25)
    for k in range(7):
        a = k / 7 * 2 * math.pi
        ox, oy = math.cos(a) * r * 0.5, math.sin(a) * r * 0.35 - r * 0.2
        d.ellipse((cx + ox - r * 0.45, cy + oy - r * 0.45, cx + ox + r * 0.45, cy + oy + r * 0.45),
                  fill=(70 + rnd.randint(0, 40), 150 + rnd.randint(0, 40), 80), outline=(30, 60, 35), width=3 * SS)


def _office(d, cam, rnd, pal, hw, ceil, zb, vertical):
    _window(d, cam, -hw * 0.75, -hw * 0.05, 0.9, ceil - 0.5, zb, rnd=rnd)
    # chart board on the back wall
    bx = hw * 0.25
    _quad(d, cam, [(bx, 1.2, zb - 0.03), (bx + hw * 0.5, 1.2, zb - 0.03), (bx + hw * 0.5, 2.6, zb - 0.03),
                   (bx, 2.6, zb - 0.03)], (252, 248, 240), (40, 30, 34), 4 * SS)
    pts = [cam.p(bx + hw * 0.5 * (i / 5), 1.4 + 0.2 * i + rnd.uniform(-0.15, 0.15), zb - 0.04) for i in range(6)]
    d.line(pts, fill=pal["accent"], width=6 * SS)
    # desk with monitor, side shelf and plant
    dx = -hw * (0.25 if vertical else 0.45)
    box(d, cam, dx - 1.2, dx + 1.2, 0.72, 0.82, 5.0, 6.0, (150, 100, 66))
    box(d, cam, dx - 1.1, dx - 1.0, 0, 0.72, 5.1, 5.9, (110, 74, 50))
    box(d, cam, dx + 1.0, dx + 1.1, 0, 0.72, 5.1, 5.9, (110, 74, 50))
    box(d, cam, dx - 0.4, dx + 0.4, 0.95, 1.45, 5.6, 5.7, (40, 44, 60))
    _quad(d, cam, [(dx - 0.34, 1.0, 5.59), (dx + 0.34, 1.0, 5.59), (dx + 0.34, 1.4, 5.59), (dx - 0.34, 1.4, 5.59)],
          (90, 170, 220))
    box(d, cam, dx - 0.06, dx + 0.06, 0.82, 0.95, 5.62, 5.68, (40, 44, 60))
    box(d, cam, hw - 0.9, hw - 0.1, 0, 2.2, 6.5, 8.6, (130, 90, 60))
    for k in range(4):
        y = 0.35 + k * 0.5
        for j in range(5):
            col = rnd.choice([(230, 72, 51), (36, 123, 160), (242, 177, 52), (91, 170, 98)])
            box(d, cam, hw - 0.85, hw - 0.6, y, y + 0.38, 6.6 + j * 0.38, 6.9 + j * 0.38, col, lw=2)
    _plant(d, cam, -hw + 0.6, 3.2, rnd)
    return [(0.3, 0.45, 0.35, 0.4, 0.45)]


def _store(d, cam, rnd, pal, hw, ceil, zb, vertical):
    cols = [(230, 72, 51), (36, 123, 160), (242, 177, 52), (91, 170, 98), (142, 84, 170)]
    for side in (-1, 1):  # shelving units along both side walls
        x_in = side * (hw - 0.6)
        x_out = side * hw
        xa, xb = min(x_in, x_out), max(x_in, x_out)
        for zz in (2.6, 5.0, 7.0):
            box(d, cam, xa, xb, 0, 2.3, zz, zz + 1.9, (190, 140, 90))
            for k in range(4):
                y = 0.3 + k * 0.5
                z = zz + 0.1
                while z < zz + 1.8:
                    dz = rnd.uniform(0.18, 0.32)
                    box(d, cam, xa + (0.05 if side < 0 else 0), xb - (0.05 if side > 0 else 0) - 0.3 * (side > 0)
                        + 0.0, y, y + rnd.uniform(0.25, 0.4), z, z + dz, rnd.choice(cols), lw=2)
                    z += dz + 0.03
    # counter at the back with a register
    box(d, cam, -1.6, 1.6, 0, 1.0, zb - 1.6, zb - 0.9, pal["accent"])
    box(d, cam, 0.5, 1.1, 1.0, 1.35, zb - 1.4, zb - 1.0, (60, 60, 70))
    # awning stripes on the back wall
    for k in range(10):
        x0 = -hw + k * hw / 5
        _quad(d, cam, [(x0, ceil - 0.7, zb - 0.02), (x0 + hw / 5, ceil - 0.7, zb - 0.02),
                       (x0 + hw / 5, ceil - 0.2, zb - 0.02), (x0, ceil - 0.2, zb - 0.02)],
              pal["accent"] if k % 2 else (250, 246, 236))
    return [(0.5, 0.55, 0.3, 0.3, 0.3)]


def _tech(d, cam, rnd, pal, hw, ceil, zb, vertical):
    # glowing wall of screens with graphs
    for row in range(2):
        for k in range(3):
            x0 = -hw * 0.8 + k * hw * 0.55
            y0 = 0.9 + row * 1.1
            _quad(d, cam, [(x0, y0, zb - 0.03), (x0 + hw * 0.5, y0, zb - 0.03), (x0 + hw * 0.5, y0 + 0.95, zb - 0.03),
                           (x0, y0 + 0.95, zb - 0.03)], (30, 110, 170), (10, 14, 26), 4 * SS)
            pts = [cam.p(x0 + hw * 0.05 + i * hw * 0.08, y0 + 0.15 + rnd.random() * 0.65, zb - 0.04)
                   for i in range(6)]
            d.line(pts, fill=pal["accent"], width=4 * SS)
    # server racks with blinking dots along the sides
    for side in (-1, 1):
        for zz in (3.0, 5.0, 7.0):
            xa, xb = (side * hw, side * (hw - 0.8)) if side < 0 else (side * (hw - 0.8), side * hw)
            xa, xb = min(xa, xb), max(xa, xb)
            box(d, cam, xa, xb, 0, 2.4, zz, zz + 1.3, (36, 40, 56), (8, 10, 18))
            for k in range(10):
                x = xb if side < 0 else xa
                px, py = cam.p(x, 0.3 + k * 0.2, zz + 0.2 + rnd.random() * 0.9)
                r_ = 4 * SS
                d.ellipse((px - r_, py - r_, px + r_, py + r_),
                          fill=rnd.choice([(80, 240, 160), (240, 90, 80), (120, 200, 255)]))
    # desk in the middle with a laptop glow
    box(d, cam, -1.4, 1.4, 0.72, 0.82, 5.5, 6.3, (60, 66, 90), (8, 10, 18))
    box(d, cam, -0.35, 0.35, 0.82, 1.25, 5.8, 5.85, (20, 24, 36), (8, 10, 18))
    return [(0.5, 0.42, 0.45, 0.25, 0.55), (0.5, 0.6, 0.2, 0.1, 0.4)]


def _factory(d, cam, rnd, pal, hw, ceil, zb, vertical):
    # tall windows high on the back wall
    for k in range(4):
        x0 = -hw * 0.85 + k * hw * 0.45
        _window(d, cam, x0, x0 + hw * 0.32, 2.6, ceil - 0.4, zb, sky=((200, 220, 235), (240, 246, 250)),
                skyline=False)
    # conveyor belt across the room with boxes
    box(d, cam, -hw, hw, 0.7, 0.9, 6.0, 6.8, (70, 75, 85), (20, 22, 28))
    for k in range(-4, 5):
        box(d, cam, k * 0.95 - 0.1, k * 0.95 + 0.1, 0, 0.7, 6.2, 6.6, (60, 64, 72), (20, 22, 28))
    x = -hw + 0.3
    while x < hw - 0.6:
        s = rnd.uniform(0.4, 0.6)
        box(d, cam, x, x + s, 0.9, 0.9 + s * 0.8, 6.1, 6.1 + s, (200, 140, 80))
        x += s + rnd.uniform(0.3, 0.8)
    # stacked crates near the camera
    box(d, cam, -hw + 0.2, -hw + 1.4, 0, 1.1, 3.0, 4.0, (190, 140, 80))
    box(d, cam, -hw + 0.4, -hw + 1.2, 1.1, 1.9, 3.2, 3.9, (176, 126, 70))
    # hanging lamps
    for k in range(3):
        zz = 3 + k * 2.2
        a, b = cam.p(0, ceil, zz), cam.p(0, ceil - 1.0, zz)
        d.line([a, b], fill=(40, 40, 46), width=3 * SS)
        r_ = cam.f * 0.25 / zz
        d.pieslice((b[0] - r_, b[1] - r_ * 0.6, b[0] + r_, b[1] + r_ * 0.6), 180, 360, fill=pal["accent"],
                   outline=(30, 30, 34), width=3 * SS)
    return [(0.5, 0.3, 0.5, 0.3, 0.35)]


def _stage(d, cam, rnd, pal, hw, ceil, zb, vertical):
    # big screen at the back and a raised stage
    _quad(d, cam, [(-hw * 0.6, 1.4, zb - 0.03), (hw * 0.6, 1.4, zb - 0.03), (hw * 0.6, 3.8, zb - 0.03),
                   (-hw * 0.6, 3.8, zb - 0.03)], (40, 70, 140), (10, 8, 16), 5 * SS)
    box(d, cam, -hw, hw, 0, 0.5, 5.5, zb, (90, 60, 50), (20, 14, 18))
    # curtains
    for side in (-1, 1):
        for k in range(5):
            x0 = side * (hw - k * 0.3)
            _quad(d, cam, [(x0, 0.5, zb - 0.05 - k * 0.01), (x0 - side * 0.32, 0.5, zb - 0.05 - k * 0.01),
                           (x0 - side * 0.32, ceil, zb - 0.05 - k * 0.01), (x0, ceil, zb - 0.05 - k * 0.01)],
                  (170 - k * 12, 30, 40))
    # spotlight cones from the ceiling
    out = []
    for k, xx in enumerate((-1.8, 0, 1.8)):
        top = cam.p(xx, ceil, 6.5)
        bl, br = cam.p(xx - 1.0, 0.5, 6.5), cam.p(xx + 1.0, 0.5, 6.5)
        d.polygon([top, bl, br], fill=(255, 236, 190, 46))
        d.polygon([top, cam.p(xx - 0.5, 0.5, 6.5), cam.p(xx + 0.5, 0.5, 6.5)], fill=(255, 240, 200, 40))
        out.append((top[0] / cam.w, br[1] / cam.h, 0.12, 0.06, 0.6))
    return out + [(0.5, 0.85, 0.35, 0.2, 0.5)]


def _money(d, cam, rnd, pal, hw, ceil, zb, vertical):
    # round vault door on the back wall
    cx, cy = cam.p(0, 1.7, zb - 0.03)
    r_ = cam.f * 1.35 / zb
    d.ellipse((cx - r_, cy - r_, cx + r_, cy + r_), fill=(150, 156, 160), outline=(30, 30, 34), width=6 * SS)
    d.ellipse((cx - r_ * 0.8, cy - r_ * 0.8, cx + r_ * 0.8, cy + r_ * 0.8), fill=(176, 182, 186),
              outline=(30, 30, 34), width=4 * SS)
    for k in range(6):
        a = k * math.pi / 3
        d.line([(cx, cy), (cx + math.cos(a) * r_ * 0.5, cy + math.sin(a) * r_ * 0.5)], fill=(60, 60, 66),
               width=8 * SS)
    d.ellipse((cx - r_ * 0.15, cy - r_ * 0.15, cx + r_ * 0.15, cy + r_ * 0.15), fill=(90, 90, 96))
    # stacks of gold bars and cash on the floor
    gold = pal["accent"]
    for (x0, z0) in ((-hw + 0.4, 4.0), (hw - 1.6, 4.5), (-hw + 0.8, 7.0), (hw - 1.8, 7.2)):
        for layer in range(3):
            for k in range(3 - layer):
                xx = x0 + k * 0.42 + layer * 0.21
                box(d, cam, xx, xx + 0.38, layer * 0.16, layer * 0.16 + 0.16, z0, z0 + 0.7, gold, lw=2)
    return [(0.5, 0.42, 0.25, 0.25, 0.4)]


def _studio(d, cam, rnd, pal, hw, ceil, zb, vertical):
    _window(d, cam, -hw * 0.6, hw * 0.6, 1.0, ceil - 0.5, zb, sky=((255, 190, 120), (255, 230, 170)), rnd=rnd)
    box(d, cam, -hw + 0.3, -hw + 2.3, 0, 0.45, 6.0, 7.0, (200, 80, 70))       # couch
    box(d, cam, -hw + 0.3, -hw + 2.3, 0.45, 1.0, 6.8, 7.0, (186, 70, 62))
    _plant(d, cam, hw - 0.7, 4.0, rnd)
    return [(0.5, 0.4, 0.4, 0.35, 0.55)]


def _court(d, cam, rnd, pal, hw, ceil, zb, vertical):
    wood, dark = (130, 82, 50), (96, 60, 38)
    # judge's bench on a raised platform, seal on the wall, flags, jury box on the side
    box(d, cam, -hw * 0.55, hw * 0.55, 0, 0.35, zb - 2.2, zb - 0.6, dark)
    box(d, cam, -hw * 0.4, hw * 0.4, 0.35, 1.5, zb - 2.0, zb - 1.4, wood)
    cx, cy = cam.p(0, 2.4, zb - 0.03)
    r_ = cam.f * 0.55 / zb
    d.ellipse((cx - r_, cy - r_, cx + r_, cy + r_), fill=(220, 180, 70), outline=(60, 40, 30), width=5 * SS)
    d.ellipse((cx - r_ * 0.7, cy - r_ * 0.7, cx + r_ * 0.7, cy + r_ * 0.7), fill=pal["accent"],
              outline=(60, 40, 30), width=3 * SS)
    for side in (-1, 1):
        x = side * hw * 0.75
        a, b = cam.p(x, 0, zb - 0.5), cam.p(x, 2.6, zb - 0.5)
        d.line([a, b], fill=(60, 50, 40), width=4 * SS)
        top = cam.p(x, 2.6, zb - 0.5)
        fw = cam.f * 0.5 / zb
        x0_, x1_ = sorted((top[0], top[0] + side * fw))
        d.rectangle((x0_, top[1], x1_, top[1] + fw * 0.6),
                    fill=pal["accent"] if side < 0 else (200, 40, 40), outline=(40, 30, 30), width=2 * SS)
    box(d, cam, hw - 1.4, hw - 0.1, 0, 0.9, 4.5, 7.0, wood)                 # jury box
    for k in range(4):
        box(d, cam, -hw + 0.4 + k * 0.9, -hw + 1.1 + k * 0.9, 0, 0.55, 4.6, 4.9, dark, lw=2)  # benches
    return [(0.5, 0.35, 0.3, 0.3, 0.5)]


def _garage(d, cam, rnd, pal, hw, ceil, zb, vertical):
    # roll-up door with daylight, workbench with a computer, shelves of boxes, a hanging bulb
    for k in range(8):
        y = 0.2 + k * 0.32
        _quad(d, cam, [(-hw * 0.6, y, zb - 0.02), (hw * 0.6, y, zb - 0.02), (hw * 0.6, y + 0.28, zb - 0.02),
                       (-hw * 0.6, y + 0.28, zb - 0.02)], (200, 200, 190) if k % 2 else (186, 186, 176),
              (90, 90, 84), 2 * SS)
    box(d, cam, -hw + 0.2, -hw + 2.6, 0.8, 0.95, 4.5, 5.4, (140, 100, 60))
    for xx in (-hw + 0.3, -hw + 2.4):
        box(d, cam, xx, xx + 0.12, 0, 0.8, 4.6, 5.3, (100, 70, 44))
    box(d, cam, -hw + 0.9, -hw + 1.6, 0.95, 1.4, 5.0, 5.1, (60, 60, 70))
    _quad(d, cam, [(-hw + 0.95, 1.0, 4.99), (-hw + 1.55, 1.0, 4.99), (-hw + 1.55, 1.35, 4.99),
                   (-hw + 0.95, 1.35, 4.99)], (120, 200, 240))
    box(d, cam, hw - 0.9, hw - 0.1, 0, 2.4, 5.5, 8.5, (120, 120, 116))
    for k in range(4):
        for j in range(3):
            box(d, cam, hw - 0.85, hw - 0.3, 0.3 + k * 0.55, 0.75 + k * 0.55, 5.7 + j * 0.9, 6.4 + j * 0.9,
                (200, 150, 90), lw=2)
    b = cam.p(0, ceil - 0.9, 4.0)
    d.line([cam.p(0, ceil, 4.0), b], fill=(40, 40, 40), width=2 * SS)
    r_ = cam.f * 0.09 / 4.0
    d.ellipse((b[0] - r_, b[1] - r_, b[0] + r_, b[1] + r_ * 1.3), fill=(255, 240, 180))
    return [(0.5, 0.32, 0.25, 0.25, 0.7), (0.5, 0.5, 0.35, 0.3, 0.3)]


def _restaurant(d, cam, rnd, pal, hw, ceil, zb, vertical):
    # counter with stools, menu boards, tables, warm pendant lights
    box(d, cam, -hw * 0.8, hw * 0.8, 0, 1.05, zb - 1.8, zb - 1.1, (120, 70, 50))
    for k in range(5):
        x = -hw * 0.6 + k * hw * 0.3
        box(d, cam, x - 0.15, x + 0.15, 0, 0.7, zb - 2.4, zb - 2.1, (60, 60, 66), lw=2)
    for k in range(3):
        x0 = -hw * 0.75 + k * hw * 0.52
        _quad(d, cam, [(x0, 2.0, zb - 0.03), (x0 + hw * 0.45, 2.0, zb - 0.03), (x0 + hw * 0.45, 2.9, zb - 0.03),
                       (x0, 2.9, zb - 0.03)], (40, 40, 44), (20, 20, 20), 3 * SS)
        for j in range(3):
            a, b = cam.p(x0 + 0.15, 2.7 - j * 0.22, zb - 0.04), cam.p(x0 + hw * 0.35, 2.7 - j * 0.22, zb - 0.04)
            d.line([a, b], fill=pal["accent"], width=3 * SS)
    for (x, z) in ((-hw + 1.0, 3.5), (hw - 1.2, 3.8), (-hw + 1.4, 6.0)):
        box(d, cam, x - 0.5, x + 0.5, 0.72, 0.8, z, z + 0.9, (230, 220, 200))
        box(d, cam, x - 0.06, x + 0.06, 0, 0.72, z + 0.4, z + 0.5, (60, 50, 46))
    out = []
    for k in range(3):
        zz = 3.0 + k * 2.0
        b = cam.p(0, ceil - 0.8, zz)
        d.line([cam.p(0, ceil, zz), b], fill=(30, 20, 20), width=2 * SS)
        r_ = cam.f * 0.22 / zz
        d.pieslice((b[0] - r_, b[1] - r_ * 0.5, b[0] + r_, b[1] + r_ * 0.5), 180, 360, fill=pal["accent"])
        out.append((b[0] / cam.w, b[1] / cam.h + 0.05, 0.12, 0.1, 0.6))
    return out


FURNITURE = {"office": _office, "store": _store, "tech": _tech, "factory": _factory, "stage": _stage,
             "money": _money, "studio": _studio, "court": _court, "garage": _garage, "restaurant": _restaurant}


# ---------------------------------------------------------------- exteriors
def street(theme, w, h, seed=0):
    """A 3D street: road and sidewalks run into the distance, buildings line both sides."""
    rnd = random.Random(seed)
    vertical = h > w
    W_, H_ = w * SS, h * SS
    cam = Cam(W_, H_, vertical)
    night = theme == "city"
    img = Image.new("RGB", (W_, H_))
    d = ImageDraw.Draw(img, "RGBA")
    top, bot = ((40, 40, 90), (240, 130, 110)) if night else ((120, 190, 240), (215, 236, 250))
    for yy in range(H_):
        t = min(1, yy / max(1, cam.cy))
        d.line([(0, yy), (W_, yy)], fill=tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3)))
    if night:
        sx, sy = W_ * 0.7, cam.cy * 0.45
        d.ellipse((sx - W_ * 0.05, sy - W_ * 0.05, sx + W_ * 0.05, sy + W_ * 0.05), fill=(255, 226, 160))
    zf = 60
    _quad(d, cam, [(-30, 0, 1), (30, 0, 1), (30, 0, zf), (-30, 0, zf)], (110, 110, 120))
    _quad(d, cam, [(-3.0, 0.01, 1), (3.0, 0.01, 1), (3.0, 0.01, zf), (-3.0, 0.01, zf)], (70, 70, 80))
    z = 1.5
    while z < zf:  # dashed centre line
        _quad(d, cam, [(-0.08, 0.02, z), (0.08, 0.02, z), (0.08, 0.02, z + 1.2), (-0.08, 0.02, z + 1.2)],
              (250, 220, 120))
        z += 3
    cols = ([(90, 70, 120), (70, 60, 100), (110, 80, 120), (60, 70, 110)] if night else
            [(230, 120, 90), (240, 200, 120), (130, 170, 210), (160, 200, 140), (210, 150, 190)])
    for side in (-1, 1):
        z = zf
        blds = []
        while z > 2:
            depth = rnd.uniform(3, 6)
            blds.append((z - depth, z, rnd.uniform(4, 14) if night else rnd.uniform(3, 8), rnd.choice(cols)))
            z -= depth + rnd.uniform(0.2, 1.0)
        for z0, z1, ht, col in blds:  # far to near
            x_in, x_out = side * 5.0, side * 12.0
            xa, xb = min(x_in, x_out), max(x_in, x_out)
            box(d, cam, xa, xb, 0, ht, z0, z1, col)
            # windows on the street-facing side
            face_x = x_in
            for fy in np.arange(1.0, ht - 0.6, 1.2):
                for fz in np.arange(z0 + 0.5, z1 - 0.4, 1.1):
                    lit = rnd.random() < (0.55 if night else 0.0)
                    wcol = (255, 214, 120) if lit else ((50, 50, 80) if night else (200, 228, 245))
                    _quad(d, cam, [(face_x, fy, fz), (face_x, fy, fz + 0.6), (face_x, fy + 0.7, fz + 0.6),
                                   (face_x, fy + 0.7, fz)], wcol)
    img = img.resize((w, h), Image.LANCZOS)
    pools = [(0.5, 0.95, 0.5, 0.2, 0.25)]
    if night:
        pools += [(0.2, 0.7, 0.1, 0.15, 0.4), (0.8, 0.7, 0.1, 0.15, 0.4)]
    img = _light(img, Cam(w, h, vertical), pools, (255, 200, 170) if night else (225, 238, 250), haze=0.3,
                 ao=0.25, vertical=vertical)
    return _bloom(img, 0.3 if night else 0.15)


def make(theme, w, h, seed=0):
    img = street(theme, w, h, seed) if theme in ("city", "street") else room(theme, w, h, seed)
    img.info["horizon"] = HORIZON
    return img
