"""Kurgu geçişleri - how one shot of the 3D film turns into the next.

draw(kind, a, b, q) -> picture: a is the last picture of the old shot (it stands still), b the running picture of the new one, q the
progress 0..1. Everything is numpy on finished pictures: a few pictures per cut, no matter how the shots were made. The planner
(toyplan.cuts) chooses; "cut" is the plain cut.
"""
import numpy as np
from PIL import Image

LENGTH = {"cut": 0, "flash": 9, "whip": 15, "whip_left": 15, "whip_up": 15, "zoom": 15, "bands": 21, "iris": 19, "push": 19}      # pictures at 60 a second
SOUND = {"flash": "tick", "whip": "swish", "whip_left": "swish", "whip_up": "swish", "zoom": "swish", "bands": "swish", "iris": "pop", "push": "swish", "cut": "tick"}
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
    return b
