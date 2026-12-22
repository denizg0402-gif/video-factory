"""Real depth for the painted backgrounds, so the camera can move THROUGH the place like a cameraman.

A small neural network (MiDaS v2.1 small, MIT licence, 66 MB, ~0.1 s per picture on the CPU) looks at each
background once and says how far away every part of it is. The renderer then moves near things more than far
things when the camera slides, circles, rises or drives in: the flat picture behaves like a 3D set.

Nothing here can stop a video. Every step has a fallback:
  no OpenCV           -> available() is False, the renderer uses its old flat camera
  no network / model  -> a room-shaped depth (floor near, back wall far) made in code
"""
import hashlib
import os
import pathlib

import numpy as np
from PIL import Image

try:
    import cv2
    cv2.setNumThreads(2)
except Exception:  # noqa: BLE001
    cv2 = None

SHA = "2d8c6cb8f415229daf1eb041024208e2608c9f98e17c81cc7c6ecb449c56fd58"
URLS = ("https://github.com/isl-org/MiDaS/releases/download/v2_1/model-small.onnx",
        "https://github.com/denizg0402-gif/video-factory/releases/download/models/midas_small.onnx")  # our own copy
CACHE = pathlib.Path(os.environ.get("DEPTH_CACHE") or pathlib.Path.home() / ".cache" / "video-factory")
STATE = {"session": None, "tried": False, "maps": {}, "ai": 0, "drawn": 0}
NEAR = 0.62      # depth of the plane the characters stand on (0 = far wall, 1 = touching the lens)
MARGIN = 1.10    # the background is shown 10 % tighter, so a moving camera never sees its edge


def available():
    return cv2 is not None and os.environ.get("FLAT_CAMERA") != "1"


def _model_file():
    path = CACHE / "midas_small.onnx"

    def good():
        return path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == SHA
    if good():
        return path
    import requests
    CACHE.mkdir(parents=True, exist_ok=True)
    for url in URLS:
        try:
            r = requests.get(url, timeout=(15, 120))
            r.raise_for_status()
            path.write_bytes(r.content)
            if good():
                return path
            print("depth model: the file does not match its fingerprint, not used")
            path.unlink()
        except Exception as e:  # noqa: BLE001
            print("depth model download failed:", str(e)[:100])
    return None


def _session():
    if not STATE["tried"]:
        STATE["tried"] = True
        if os.environ.get("NO_DEPTH_MODEL") == "1":
            return None
        try:
            import onnxruntime as ort
            path = _model_file()
            if path:
                opt = ort.SessionOptions()
                opt.intra_op_num_threads = 2
                STATE["session"] = ort.InferenceSession(str(path), opt, providers=["CPUExecutionProvider"])
        except Exception as e:  # noqa: BLE001
            print("depth model not available, using the room shape:", str(e)[:100])
    return STATE["session"]


def room_depth(w=256, h=256, horizon=0.45):
    """Depth of a simple room seen from the front: the floor comes closer towards the bottom, the ceiling
    towards the top, the side walls towards the edges."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = np.abs(x / (w - 1) - 0.5) * 2, y / (h - 1)
    floor = np.clip((y - horizon - 0.12) / (1 - horizon), 0, 1)
    ceil = np.clip((horizon - 0.2 - y) / max(0.1, horizon), 0, 1) * 0.6
    side = np.clip((x - 0.55) / 0.45, 0, 1) * 0.75
    return np.clip(np.maximum(np.maximum(floor, ceil), side), 0, 1).astype(np.float32)


def _predict(rgb):
    s = _session()
    if s is None:
        return None
    x = cv2.resize(rgb, (256, 256), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    x = (x - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
    y = s.run(None, {s.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0]
    lo, hi = np.percentile(y, 2), np.percentile(y, 98)
    if not np.isfinite(hi - lo) or hi - lo < 1e-3:
        return None
    return np.clip((y - lo) / (hi - lo), 0, 1).astype(np.float32)


def depth_of(img, horizon=0.45, drawn=False):
    """256x256 depth picture (1 = near) of a PIL background; remembered per picture."""
    rgb = np.asarray(img.convert("RGB"))
    key = hashlib.md5(cv2.resize(rgb, (48, 48), interpolation=cv2.INTER_AREA).tobytes()).hexdigest()
    if key not in STATE["maps"]:
        d = None
        try:
            d = None if drawn else _predict(rgb)  # our own drawn sets have ruler-straight lines: the room shape
        except Exception as e:  # noqa: BLE001
            print("depth of this picture failed:", str(e)[:100])
        STATE["ai" if d is not None else "drawn"] += 1
        if d is None:
            d = room_depth(horizon=horizon)
        # near things grow a little and every edge is softened: a moving camera then stretches plain
        # background next to an object instead of tearing the object itself
        if not drawn:
            d = cv2.dilate(d, np.ones((5, 5), np.uint8))
        d = cv2.GaussianBlur(d, (0, 0), 2.0 if drawn else 5.0)
        if len(STATE["maps"]) > 80:
            STATE["maps"].clear()
        STATE["maps"][key] = d
    return STATE["maps"][key]


class Set3D:
    """One background as a 3D set. shot(...) returns the picture the camera sees."""

    def __init__(self, img, horizon=0.45, drawn=False):
        self.w, self.h = img.size
        self.src = np.asarray(img.convert("RGB"))
        self.lw, self.lh = 160, max(16, int(160 * self.h / self.w))  # camera maths at low resolution (fast)
        if self.h > self.w:
            self.lh, self.lw = 160, max(16, int(160 * self.w / self.h))
        self.d = cv2.resize(depth_of(img, horizon, drawn), (self.lw, self.lh), interpolation=cv2.INTER_AREA)
        self.gy, self.gx = np.mgrid[0:self.lh, 0:self.lw].astype(np.float32)
        self.gx = (self.gx + 0.5) * self.w / self.lw - 0.5   # output pixel each low-resolution sample stands for
        self.gy = (self.gy + 0.5) * self.h / self.lh - 0.5
        self._soft = None

    def soft(self):
        """The same set with a shallow depth of field: far things blurred, near things sharp."""
        if self._soft is None:
            small = cv2.resize(self.src, (self.w // 2, self.h // 2), interpolation=cv2.INTER_AREA)
            blur = cv2.resize(cv2.GaussianBlur(small, (0, 0), 3.4), (self.w, self.h), interpolation=cv2.INTER_LINEAR)
            a = np.clip((0.75 - cv2.resize(self.d, (self.w, self.h), interpolation=cv2.INTER_LINEAR)) / 0.4, 0.25, 1)
            a = cv2.merge([(a * 255).astype(np.uint8)] * 3)
            self._soft = cv2.add(cv2.multiply(blur, a, scale=1 / 255), cv2.multiply(self.src, 255 - a, scale=1 / 255))
        return self._soft

    def shot(self, x0, y0, z, dx=0.0, dy=0.0, push=0.0, yaw=0.0, soft=False):
        """x0, y0, z: the frame on the character plane (world pixels, zoom). dx, dy: how far the camera has
        moved sideways / up from the middle (world pixels); push: how far it has driven in (0..0.3);
        yaw: how much it has turned (-1..1). Far things follow the camera, near things rush past."""
        w, h = self.w, self.h
        # world position on the character plane of every output pixel
        x = x0 + self.gx / z
        y = y0 + self.gy / z
        cx, cy = w / 2, h / 2
        # the set is drawn a little larger than the frame (MARGIN)
        bx, by = cx + (x - cx) / MARGIN, cy + (y - cy) / MARGIN
        sx, sy = bx, by
        for _ in range(2):  # two steps are enough: which depth ends up at this pixel once everything moved?
            d = cv2.remap(self.d, sx * (self.lw / w), sy * (self.lh / h), cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REPLICATE)
            r = NEAR - d   # > 0: behind the characters, < 0: in front of them
            k = 1 + push * r
            sx = cx + (bx - cx) * k - dx * r
            sy = cy + (by - cy) * k * (1 + 0.10 * yaw * (bx - cx) / w) - dy * r
        mx = cv2.resize(sx, (w, h), interpolation=cv2.INTER_LINEAR)
        my = cv2.resize(sy, (w, h), interpolation=cv2.INTER_LINEAR)
        return cv2.remap(self.soft() if soft else self.src, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


def _premultiplied(spr):
    """The sprite as an array with its colours already multiplied by its transparency; kept on the sprite, so a
    cached drawing pays for this once."""
    a = getattr(spr, "_pm", None)
    if a is None:
        a = np.array(spr if spr.mode == "RGBA" else spr.convert("RGBA"))
        alpha = cv2.merge([a[..., 3]] * 3)
        a[..., :3] = cv2.multiply(a[..., :3], alpha, scale=1 / 255)
        spr._pm = a
    box = getattr(spr, "_box", None)
    if box is None:  # only the part that shows something is worth moving around
        ys, xs = np.flatnonzero(a[..., 3].max(axis=1)), np.flatnonzero(a[..., 3].max(axis=0))
        box = (int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1) if len(xs) and len(ys) else (0, 0, 1, 1)
        spr._box = box
    return a[box[1]:box[3], box[0]:box[2]], box


def paste_sprite(frame, spr, x, y, scale, light=None):
    """Pastes a sprite (PIL RGBA) scaled onto the frame (PIL RGB) with its top-left corner at (x, y) - which may
    lie between two pixels, so slow moves glide instead of jumping pixel by pixel. About four times faster than
    resizing the whole sprite with Pillow. light: (r, g, b) multipliers of the place's light."""
    a, box = _premultiplied(spr)
    W, H = frame.size
    x, y = x + box[0] * scale, y + box[1] * scale
    sw, sh = box[2] - box[0], box[3] - box[1]
    x0, y0 = max(0, int(x)), max(0, int(y))
    x1, y1 = min(W, int(x + sw * scale) + 2), min(H, int(y + sh * scale) + 2)
    if x1 <= x0 or y1 <= y0:
        return
    if scale < 0.6:  # a big reduction needs real averaging
        a = cv2.resize(a, (max(1, round(sw * scale)), max(1, round(sh * scale))), interpolation=cv2.INTER_AREA)
        scale = 1.0
    m = np.array([[scale, 0, x - x0], [0, scale, y - y0]], np.float32)
    part = cv2.warpAffine(a, m, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                          borderValue=(0, 0, 0, 0))
    rgb, alpha = part[..., :3], part[..., 3]
    if light is not None:
        rgb = cv2.multiply(rgb, (float(light[0]), float(light[1]), float(light[2]), 1.0))
    back = np.asarray(frame.crop((x0, y0, x1, y1)))
    back = cv2.multiply(back, cv2.merge([255 - alpha] * 3), scale=1 / 255)
    frame.paste(Image.fromarray(cv2.add(back, rgb)), (x0, y0))


def shift_at(depth, dx, dy, push=0.0):
    """How far something standing at `depth` moves on the character plane (world pixels) for the same camera
    move: used for the people in the background, so they stay glued to the place."""
    r = NEAR - depth
    return dx * r, dy * r


def report():
    return f"3D sets: {STATE['ai']} with real depth, {STATE['drawn']} with a room shape"


if __name__ == "__main__":  # quick self-check used by the workflow: downloads the model once
    im = Image.new("RGB", (320, 180), (120, 90, 60))
    print("OpenCV:", bool(cv2), "| depth model:", _session() is not None)
    if cv2 is not None:
        print(Set3D(im).shot(0, 0, 1.0, dx=10).shape, report())
