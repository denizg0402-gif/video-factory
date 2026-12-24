"""Smooth motion: only every second or third picture is drawn, the ones between are computed from Blender's own movement data.

    sh = Flow(move, seconds, folder, w, h)      the acting of a shot becomes real animation (needed for the movement data)
    sh.draw(k) -> Pic                           draws picture k: colours, movement to the next and from the previous one, depth
    mix(a, b, s) -> colours                     the picture at the moment s (0..1) between two drawn ones (toy/between.c)

Without the compiled helper (~/between.so) or without movement data mix() returns the nearer picture: less smooth, never wrong."""
import ctypes
import os
import struct

import bpy
import numpy as np

JUMP = 0.65          # a surface that moves more than this share of the picture's width in one step did not move, it appeared
_lib = None


def lib():
    global _lib
    if _lib is None:
        for p in (os.environ.get("BETWEEN_SO", ""), os.path.expanduser("~/between.so")):
            if p and os.path.exists(p):
                try:
                    _lib = ctypes.CDLL(p)
                    break
                except OSError as e:
                    print("FLOW no helper:", e, flush=True)
        _lib = _lib or False
    return _lib


def _ptr(a):
    return a.ctypes.data_as(ctypes.c_void_p)


def read_exr(path):
    """{channel: (h, w) float32} of an uncompressed EXR as Blender writes it."""
    try:
        import OpenImageIO as oiio
        inp, out, sub = oiio.ImageInput.open(path), {}, 0
        while inp and inp.seek_subimage(sub, 0):
            sp = inp.spec()
            px = inp.read_image(sub, 0, 0, sp.nchannels, oiio.FLOAT)
            for i, n in enumerate(sp.channelnames):
                out.setdefault(n, np.ascontiguousarray(px[:, :, i]))
            sub += 1
        if inp:
            inp.close()
        if out:
            return out
    except ImportError:
        pass
    raw = open(path, "rb").read()
    if raw[:4] != b"\x76\x2f\x31\x01" or struct.unpack("<I", raw[4:8])[0] & 0x1000:
        raise ValueError("this EXR is of another kind")
    p, chans, box = 8, [], None
    while raw[p]:
        e = raw.index(b"\0", p)
        name = raw[p:e]
        p = e + 1
        e = raw.index(b"\0", p)
        p = e + 1
        size = struct.unpack("<I", raw[p:p + 4])[0]
        val = raw[p + 4:p + 4 + size]
        p += 4 + size
        if name == b"channels":
            q = 0
            while val[q]:
                e = val.index(b"\0", q)
                chans.append((val[q:e].decode(), struct.unpack("<I", val[e + 1:e + 5])[0]))
                q = e + 17
        elif name == b"dataWindow":
            box = struct.unpack("<4i", val)
        elif name == b"compression" and val[0] != 0:
            raise ValueError("compressed EXR")
    w, h = box[2] - box[0] + 1, box[3] - box[1] + 1
    p += 1 + 8 * h
    line = sum(w * (2 if t == 1 else 4) for _n, t in chans)
    rows = np.frombuffer(raw, np.uint8, count=h * (line + 8), offset=p).reshape(h, line + 8)[:, 8:]
    out, at = {}, 0
    for n, t in chans:
        b = 2 if t == 1 else 4
        out[n] = np.ascontiguousarray(rows[:, at:at + w * b]).view(np.float16 if t == 1 else np.float32 if t == 2 else np.uint32).astype(np.float32)
        at += w * b
    return out


class Pic:
    __slots__ = ("rgb", "to_next", "to_prev", "zn", "zp")


class Flow:
    def __init__(self, move, seconds, folder, w, h):
        """seconds: the moments of all pictures of this shot that are drawn here, in order."""
        self.move, self.secs, self.dir, self.w, self.h = move, list(seconds), folder, w, h
        os.makedirs(folder, exist_ok=True)
        self.ok = bool(lib()) and len(self.secs) > 1
        if self.ok:
            self._bake()

    def _bake(self):
        """Blender only knows the movement of things that are animated: every object gets the positions of all its moments."""
        obs, n = list(bpy.data.objects), len(self.secs)
        rec = {c: np.zeros((n, len(obs), 3), np.float32) for c in ("location", "rotation_euler", "scale")}
        for k, t in enumerate(self.secs):
            self.move(t)
            for c, a in rec.items():
                buf = np.zeros(3 * len(obs), np.float32)
                bpy.data.objects.foreach_get(c, buf)
                a[k] = buf.reshape(-1, 3)
        frames = np.arange(1, n + 1, dtype=np.float32)
        for c, a in rec.items():
            for i, axis in zip(*np.nonzero(np.ptp(a, axis=0) > 1e-6)):
                ob = obs[i]
                ob.keyframe_insert(c, index=int(axis), frame=1)
                fc = ob.animation_data.action.fcurves.find(c, index=int(axis))
                kp = fc.keyframe_points
                kp.add(n - len(kp))
                kp.foreach_set("co", np.stack([frames, a[:, i, axis]], 1).ravel())
                kp.foreach_set("interpolation", np.ones(n, np.int32))       # straight lines
                fc.update()

    def draw(self, k, path=None):
        """Draws picture k; path: also as a finished file."""
        sc = bpy.context.scene
        r, im = sc.render, sc.render.image_settings
        self.move(self.secs[k])             # (texts that count are not animation)
        sc.frame_set(k + 1 if self.ok else 1)
        fmt, q, depth = im.file_format, im.quality, im.color_depth
        p = Pic()
        p.to_next = p.to_prev = p.zn = p.zp = None
        jpg = path or os.path.join(self.dir, "now.png")
        if self.ok:
            lay = bpy.context.view_layer
            lay.use_pass_vector = lay.use_pass_z = True
            exr = os.path.join(self.dir, "now.exr")
            im.file_format, im.color_depth, im.exr_codec = "OPEN_EXR_MULTILAYER", "16", "NONE"
            r.filepath = exr
            bpy.ops.render.render(write_still=True)
            im.file_format = fmt if path else "PNG"
            im.color_mode, im.color_depth, im.quality = "RGB", "8", q
            bpy.data.images["Render Result"].save_render(jpg, scene=sc)
            try:
                self._read(p, exr)
            except Exception as e:  # noqa: BLE001
                print("FLOW no movement data:", repr(e)[:200], flush=True)
        else:
            r.filepath = jpg
            if not path:
                im.file_format = "PNG"
            bpy.ops.render.render(write_still=True)
        im.file_format, im.quality, im.color_depth = fmt, q, "8"
        p.rgb = load(jpg)
        return p

    def _read(self, p, exr):
        ch = read_exr(exr)
        get = lambda *ends: next(v for n, v in ch.items() if n.endswith(ends))  # noqa: E731
        z = get("Depth.Z", "Depth.V")
        v = [get("Vector." + c) for c in "XYZW"]
        z = np.ascontiguousarray(np.where(np.isfinite(z), z, 1e9), np.float32)
        lim = ctypes.c_float(JUMP * self.w)
        # Cycles: X, Y = the place in the previous picture seen from here, Z, W = from here back from the next one; y grows upwards
        prev = np.ascontiguousarray(np.stack([v[0], -v[1]], -1), np.float32)
        nxt = np.ascontiguousarray(np.stack([-v[2], v[3]], -1), np.float32)
        p.to_prev, p.to_next, p.zp, p.zn = np.empty_like(prev), np.empty_like(nxt), np.empty_like(z), np.empty_like(z)
        lib().nearest(self.w, self.h, _ptr(prev), _ptr(z), lim, _ptr(p.to_prev), _ptr(p.zp))
        lib().nearest(self.w, self.h, _ptr(nxt), _ptr(z), lim, _ptr(p.to_next), _ptr(p.zn))


def load(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return np.ascontiguousarray((a.reshape(h, w, 4)[::-1, :, :3] * 255 + 0.5).astype(np.uint8))


def save(rgb, path, quality=96):
    h, w = rgb.shape[:2]
    img = bpy.data.images.new("between", w, h, alpha=False, float_buffer=False)
    a = np.ones((h, w, 4), np.float32)
    a[:, :, :3] = rgb[::-1].astype(np.float32) / 255
    img.pixels.foreach_set(a.ravel())
    img.file_format = "JPEG" if path.endswith(".jpg") else "PNG"
    img.save(filepath=path, quality=quality)
    bpy.data.images.remove(img)


def mix(a, b, s):
    if a.to_next is None or b.to_prev is None or not lib():
        return a.rgb if s < 0.5 else b.rgb
    out = np.empty_like(a.rgb)
    h, w = out.shape[:2]
    bad = lib().between(w, h, _ptr(a.rgb), _ptr(b.rgb), _ptr(a.to_next), _ptr(b.to_prev), _ptr(a.zn), _ptr(b.zp), ctypes.c_float(s), _ptr(out))
    return (a.rgb if s < 0.5 else b.rgb) if bad else out
