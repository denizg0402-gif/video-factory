"""Kurgu geçişleri - how one shot of the 3D film turns into the next.

draw(kind, a, b, q) -> picture: a is the last picture of the old shot (it stands still), b the running picture of the new one, q the
progress 0..1. Everything is numpy on finished pictures: a few pictures per cut, no matter how the shots were made. The planner
(toyplan.cuts) chooses; "cut" is the plain cut.

swirl, ripple and leak follow the shader transitions "swirl-vortex", "ripple-waves" and "light-leak" of HyperFrames (HeyGen,
https://github.com/heygen-com/hyperframes, Apache License 2.0), rewritten for finished pictures on a plain processor and made calmer.
"""
import numpy as np
from PIL import Image

LENGTH = {"cut": 0, "flash": 9, "whip": 15, "whip_left": 15, "whip_up": 15, "zoom": 15, "bands": 21, "iris": 19, "push": 19, "swirl": 20, "ripple": 20, "leak": 21, "tiles": 21, "star": 20}      # pictures at 60 a second
SOUND = {"flash": "tick", "whip": "swish", "whip_left": "swish", "whip_up": "swish", "zoom": "swish", "bands": "swish", "iris": "pop", "push": "swish", "swirl": "swish", "ripple": "swish", "leak": "swish", "tiles": "swish", "star": "pop", "cut": "tick"}
LONGEST = max(LENGTH.values())


def length(kind, fps=60):
    """How many pictures a cut takes at this speed."""
    return round(LENGTH.get(kind or "cut", 0) * fps / 60)


def _soft(q):
    return q * q * (3 - 2 * q)


def _speed(q):
    return 6 * q * (1 - q)


def _slide(a, b, q, axis, back, blur):
    """The camera is torn from one place to the next: both pictures on one long strip, smeared along the way."""
    if axis == 0:
        a, b = a.transpose(1, 0, 2), b.transpose(1, 0, 2)
    if back:
        a, b = a[:, ::-1], b[:, ::-1]
    n = a.shape[1]
    at = int(round(_soft(q) * n))
    smear = int(blur * _speed(q) * n)
    if smear < 3:
        out = np.concatenate([a[:, at:], b[:, :at]], 1)
    else:
        lo, hi = max(0, at - smear // 2), min(2 * n, at + n + smear - smear // 2)
        strip = np.concatenate([a[:, lo:n], b[:, max(0, lo - n):max(0, hi - n)]], 1).astype(np.uint32)
        pad = [(at - smear // 2) - lo, (at + n + smear - smear // 2) - hi]          # beyond the ends the edge goes on
        strip = np.concatenate([np.repeat(strip[:, :1], -pad[0], 1), strip, np.repeat(strip[:, -1:], pad[1], 1)], 1)
        s = np.concatenate([np.zeros_like(strip[:, :1]), np.cumsum(strip, 1, dtype=np.uint32)], 1)
        out = ((s[:, smear:smear + n] - s[:, :n]) // smear).astype(np.uint8)
    if back:
        out = out[:, ::-1]
    return np.ascontiguousarray(out.transpose(1, 0, 2) if axis == 0 else out)


def _grow(img, z, cx=0.5, cy=0.44):
    h, w = img.shape[:2]
    cw, ch = w / z, h / z
    return np.asarray(Image.fromarray(img).transform((w, h), Image.AFFINE, (cw / w, 0, (w - cw) * cx, 0, ch / h, (h - ch) * cy), resample=Image.BILINEAR))


def _rays(img, z0, z1, n=9):
    """A picture on the move towards the viewer: the mean of several sizes."""
    sum_ = np.zeros(img.shape, np.uint16)
    for k in range(n):
        sum_ += _grow(img, z0 + (z1 - z0) * k / (n - 1))
    return (sum_ // n).astype(np.uint8)


def _zoom(a, b, q):
    if q < 0.5:
        u = q * 2
        return _rays(a, 1 + 0.55 * u * u, 1 + 0.55 * u * u + 0.30 * u)
    u = (q - 0.5) * 2
    v = (1 - u) ** 2
    return b if v < 0.004 else _rays(b, 1 + 0.42 * v, 1 + 0.42 * v + 0.22 * v)


def _mix(a, b, m):
    m = (np.clip(m, 0, 1) * 256).astype(np.uint16)[..., None]
    return ((a.astype(np.uint16) * (256 - m) + np.asarray(b, np.uint8).astype(np.uint16) * m) >> 8).astype(np.uint8)


def _bands(a, b, q, colors):
    """Slanted bands of colour run over the picture; behind the last one the new shot is there."""
    h, w = a.shape[:2]
    slant, wide = 0.42 * min(w, h), 0.34 * w + 0.10 * min(w, h)
    x = np.arange(w, dtype=np.float32)[None, :] + (h - np.arange(h, dtype=np.float32)[:, None]) / h * slant
    front = _soft(q) * (w + slant + len(colors) * wide)
    out = a
    for c in list(colors) + [None]:
        m = np.clip(front - x, 0, 1.5) / 1.5
        out = _mix(out, b if c is None else np.broadcast_to(np.array(c, np.uint8), a.shape), m)
        front -= wide
    return out


def _iris(a, b, q, colors):
    h, w = a.shape[:2]
    cx, cy = w * 0.5, h * 0.44
    r = np.sqrt((np.arange(w, dtype=np.float32)[None, :] - cx) ** 2 + (np.arange(h, dtype=np.float32)[:, None] - cy) ** 2)
    full = float(np.hypot(max(cx, w - cx), max(cy, h - cy)))
    rad = full * (q ** 1.7) * 1.08
    ring = 0.075 * min(w, h) * min(1.0, q * 5)
    out = _mix(a, np.broadcast_to(np.array(colors[0], np.uint8), a.shape), np.clip(rad + ring - r, 0, 1.5) / 1.5)
    return _mix(out, b, np.clip(rad - r, 0, 1.5) / 1.5)


def _push(a, b, q):
    """The new picture pushes the old one up and settles with a tiny swing."""
    h = a.shape[0]
    e = 1 - np.exp(-6.2 * q) * np.cos(6.6 * q)
    e = e if q < 0.92 else e + (1 - e) * (q - 0.92) / 0.08
    at = int(round(e * h))
    if at <= h:
        return np.concatenate([a[at:], b[:at]], 0)
    over = at - h
    return np.concatenate([b[over:], b[:-over - 1:-1]], 0)


def _bend(img, way, cell=54):
    """Moves the picture along a field. way(x, y) -> where the colour comes from; all in shares of the picture (0..1)."""
    h, w = img.shape[:2]
    nx, ny = max(8, w // cell), max(8, h // cell)
    xs, ys = np.round(np.linspace(0, w, nx + 1)).astype(int), np.round(np.linspace(0, h, ny + 1)).astype(int)
    gx, gy = np.meshgrid(xs / w, ys / h)
    fx, fy = way(gx, gy)
    fx, fy = np.clip(fx, 0, 1) * (w - 1), np.clip(fy, 0, 1) * (h - 1)
    mesh = [((int(xs[i]), int(ys[j]), int(xs[i + 1]), int(ys[j + 1])),
             (fx[j, i], fy[j, i], fx[j + 1, i], fy[j + 1, i], fx[j + 1, i + 1], fy[j + 1, i + 1], fx[j, i + 1], fy[j, i + 1])) for j in range(ny) for i in range(nx)]
    return np.asarray(Image.fromarray(img).transform((w, h), Image.MESH, mesh, resample=Image.BILINEAR))


def _swirl(a, b, q):
    asp = a.shape[1] / a.shape[0]

    def turn(ang):
        def way(x, y):
            u, v = (x - 0.5) * asp, y - 0.5
            r = np.minimum(1.0, np.hypot(u, v) / (0.5 * np.hypot(asp, 1)))
            k = ang * (1 - r) ** 1.4
            return (u * np.cos(k) - v * np.sin(k)) / asp + 0.5, u * np.sin(k) + v * np.cos(k) + 0.5
        return way
    if q < 0.5:
        out = _bend(a, turn(5.2 * (2 * q) ** 2 / 2))
        return out if q < 0.38 else _mix(out, _bend(b, turn(-5.2 * (2 - 2 * q) ** 2 / 2)), np.full(a.shape[:2], (q - 0.38) / 0.24, np.float32))
    out = _bend(b, turn(-5.2 * (2 - 2 * q) ** 2 / 2))
    return out if q > 0.62 else _mix(_bend(a, turn(5.2 * (2 * q) ** 2 / 2)), out, np.full(a.shape[:2], (q - 0.38) / 0.24, np.float32))


def _ripple(a, b, q):
    """A drop falls into the picture; behind the ring the new shot is there."""
    asp = a.shape[1] / a.shape[0]
    full = float(np.hypot(asp, 1)) / 2
    front = 1.25 * full * _soft(q)

    def way(x, y):
        u, v = (x - 0.5) * asp, y - 0.5
        r = np.hypot(u, v) + 1e-5
        d = (r - front) / (0.16 * full)
        k = 0.045 * np.sin(d * 3.1) * np.exp(-d * d) * min(1.0, 6 * q, 5 * (1 - q))
        return x + u / r * k / asp, y + v / r * k
    h, w = a.shape[:2]
    r = np.hypot((np.arange(w, dtype=np.float32)[None, :] / w - 0.5) * asp, np.arange(h, dtype=np.float32)[:, None] / h - 0.5)
    return _mix(_bend(a, way), _bend(b, way), (front - r) / (0.05 * full) + 0.5)


def _leak(a, b, q):
    """Warm light falls into the lens from a corner: for a jump in time."""
    h, w = a.shape[:2]
    x, y = np.arange(0, w, 8, dtype=np.float32)[None, :] / w, np.arange(0, h, 8, dtype=np.float32)[:, None] / h
    d = np.hypot(x - 1.15, y + 0.15)
    s = np.sin(np.pi * q) ** 1.2
    light = np.clip(np.exp(-d * 1.75) * s * 2.3, 0, 1) + 0.35 * s * np.exp(-np.abs(y - 0.10 - 0.55 * x) * 9)
    glow = np.stack([np.clip(light * c, 0, 1) for c in (1.0, 0.80, 0.52)], 2)
    glow = np.asarray(Image.fromarray((glow * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)).astype(np.uint16)
    m = np.full((h, w), _soft(min(1.0, max(0.0, (q - 0.28) / 0.44))), np.float32)
    base = _mix(a, b, m).astype(np.uint16)
    return (255 - (255 - base) * (255 - glow) // 255).astype(np.uint8)          # (screen: light on light never gets dirty)


def _tiles(a, b, q, colors):
    """The picture is a wall of cards that turn over, one after the other."""
    h, w = a.shape[:2]
    nx, ny = (3, 5) if h > w else (6, 3)
    out = np.empty_like(a)
    out[:] = np.array(colors[-1], np.uint8)
    xs, ys = np.round(np.linspace(0, w, nx + 1)).astype(int), np.round(np.linspace(0, h, ny + 1)).astype(int)
    for j in range(ny):
        for i in range(nx):
            u = min(1.0, max(0.0, (q - 0.52 * (i / nx + j / ny) / 2) / 0.48))
            c = np.cos(np.pi * _soft(u))
            x0, x1, y0, y1 = xs[i], xs[i + 1], ys[j], ys[j + 1]
            img = (a if c > 0 else b)[y0:y1, x0:x1]
            if abs(c) > 0.995:
                out[y0:y1, x0:x1] = img
                continue
            n = max(2, int(abs(c) * (x1 - x0)))
            at = x0 + (x1 - x0 - n) // 2
            card = np.asarray(Image.fromarray(img).resize((n, y1 - y0), Image.BILINEAR)).astype(np.uint16)
            out[y0:y1, at:at + n] = (card * int(256 * (0.62 + 0.38 * abs(c))) >> 8).astype(np.uint8)
    return out


def _star(a, b, q, colors):
    """The new shot opens in a growing, slowly turning star."""
    h, w = a.shape[:2]
    x, y = np.arange(w, dtype=np.float32)[None, :] - w * 0.5, np.arange(h, dtype=np.float32)[:, None] - h * 0.44
    r = np.hypot(x, y)
    ang = np.arctan2(x, -y) - 0.5 * q
    k = np.abs((ang * 5 / (2 * np.pi) + 0.5) % 1 - 0.5) * 2                     # 0 at a point of the star, 1 between two
    edge = 1.0 / (1.0 + 0.95 * k)                                              # how far the star reaches in this direction
    rad = float(np.hypot(w, h)) * 1.12 * q ** 1.9
    ring = 0.085 * min(w, h) * min(1.0, q * 5)
    out = _mix(a, np.broadcast_to(np.array(colors[0], np.uint8), a.shape), np.clip((rad + ring) * edge - r, 0, 1.5) / 1.5)
    return _mix(out, b, np.clip(rad * edge - r, 0, 1.5) / 1.5)


def draw(kind, a, b, q, colors=((255, 255, 255), (241, 178, 52), (63, 142, 252))):
    if kind == "flash":
        return _mix(b, np.full_like(b, 255), np.full(b.shape[:2], 0.88 * (1 - q) ** 1.6, np.float32))
    if kind in ("whip", "whip_left", "whip_up"):
        return _slide(a, b, q, 0 if kind == "whip_up" else 1, kind == "whip_left", 0.075)
    if kind == "zoom":
        return _zoom(a, b, q)
    if kind == "bands":
        return _bands(a, b, q, colors)
    if kind == "iris":
        return _iris(a, b, q, colors)
    if kind == "push":
        return _push(a, b, q)
    if kind == "swirl":
        return _swirl(a, b, q)
    if kind == "ripple":
        return _ripple(a, b, q)
    if kind == "leak":
        return _leak(a, b, q)
    if kind == "tiles":
        return _tiles(a, b, q, colors)
    if kind == "star":
        return _star(a, b, q, colors)
    return b
