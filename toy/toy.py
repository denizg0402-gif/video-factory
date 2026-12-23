"""Toy studio: our own cartoon people as 3D toys, built by code inside Blender (no model is downloaded, nothing is copied).

Everything is made of a few rounded shapes: a lathe (body, hats), capsules (arms, legs), balls (head, eyes) and patches that
lie on the body (shirt, tie, lapels). A character is a set of joints (empties); acting = turning the joints.
Run inside Blender:  blender -b --python toy/scene_test.py -- ...
"""
import math
import os
import random

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(ROOT, "fonts", "Anton-Regular.ttf")
_mats = {}


def lin(c):
    """'#ffcc00' or 0..255 tuple -> linear RGBA for Blender."""
    if isinstance(c, str):
        c = tuple(int(c.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    f = lambda v: (v / 255 / 12.92) if v / 255 <= 0.04045 else ((v / 255 + 0.055) / 1.055) ** 2.4  # noqa: E731
    return tuple(f(v) for v in c[:3]) + (1.0,)


def mat(color, rough=0.45, metal=0.0, glow=0.0, soft=0.0, coat=0.0):
    key = (str(color), rough, metal, glow, soft, coat)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new("m%d" % len(_mats))
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    c = lin(color)
    b.inputs["Base Color"].default_value = c
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if soft:
        b.inputs["Subsurface Weight"].default_value = soft
        b.inputs["Subsurface Radius"].default_value = (0.09, 0.035, 0.02)
        b.inputs["Subsurface Scale"].default_value = 0.6
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.15
    if glow:
        b.inputs["Emission Color"].default_value = c
        b.inputs["Emission Strength"].default_value = glow
    _mats[key] = m
    return m


def _add(mesh_name, verts, faces, material, parent=None, loc=(0, 0, 0), smooth=True):
    me = bpy.data.meshes.new(mesh_name)
    me.from_pydata(verts, [], faces)
    me.update()
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ob = bpy.data.objects.new(mesh_name, me)
    bpy.context.scene.collection.objects.link(ob)
    if material:
        me.materials.append(material)
    ob.location = loc
    ob.parent = parent
    return ob


def joint(name, loc, parent=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.05
    bpy.context.scene.collection.objects.link(e)
    e.location = loc
    e.parent = parent
    return e


def lathe(profile, material, parent=None, loc=(0, 0, 0), n=56, flat=1.0, name="lathe"):
    """profile: [(radius, z)] from bottom to top, turned around the z axis; flat: how deep it is compared with its width."""
    verts, faces = [], []
    for r, z in profile:
        for k in range(n):
            a = 2 * math.pi * k / n
            verts.append((math.sin(a) * r, -math.cos(a) * r * flat, z))
    for i in range(len(profile) - 1):
        for k in range(n):
            a, b = i * n + k, i * n + (k + 1) % n
            faces.append((a, b, b + n, a + n))
    faces.append(tuple(reversed(range(n))))
    faces.append(tuple(range((len(profile) - 1) * n, len(profile) * n)))
    return _add(name, verts, faces, material, parent, loc)


def smooth_profile(pts, steps=7):
    """A soft curve (Catmull-Rom) through the given points."""
    out = []
    p = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(p) - 2):
        for s in range(steps):
            t = s / steps
            out.append(tuple(0.5 * ((2 * p[i][k]) + (-p[i - 1][k] + p[i + 1][k]) * t + (2 * p[i - 1][k] - 5 * p[i][k] + 4 * p[i + 1][k] - p[i + 2][k]) * t * t
                                    + (-p[i - 1][k] + 3 * p[i][k] - 3 * p[i + 1][k] + p[i + 2][k]) * t ** 3) for k in (0, 1)))
    return [(max(0.0005, r), z) for r, z in out + [pts[-1]]]


def capsule(length, r0, r1, material, parent=None, loc=(0, 0, 0), name="limb"):
    """A limb: starts at its joint (origin), hangs down along -z."""
    prof = [(max(0.0005, r1 * math.sin(a)), -length - r1 * math.cos(a)) for a in [math.pi / 2 * k / 7 for k in range(8)]]
    prof += [(r1 + (r0 - r1) * k / 6, -length + length * k / 6) for k in range(1, 6)]
    prof += [(max(0.0005, r0 * math.cos(a)), r0 * math.sin(a)) for a in [math.pi / 2 * k / 7 for k in range(8)]]
    return lathe(prof, material, parent, loc, n=32, name=name)


def ball(size, material, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), n=40, name="ball"):
    """size: radius or (rx, ry, rz)."""
    s = (size,) * 3 if isinstance(size, (int, float)) else size
    prof = [(max(0.0005, math.sin(math.pi * k / 20)), -math.cos(math.pi * k / 20)) for k in range(21)]
    ob = lathe(prof, material, parent, loc, n=n, name=name)
    ob.scale, ob.rotation_euler = s, rot
    return ob


def block(size, material, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.02, name="block"):
    x, y, z = (v / 2 for v in size)
    v = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    f = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    ob = _add(name, v, f, material, parent, loc, smooth=False)
    ob.rotation_euler = rot
    if bevel:
        m = ob.modifiers.new("b", "BEVEL")
        m.width, m.segments, m.limit_method = min(bevel, min(size) * 0.45), 4, "NONE"
        for poly in ob.data.polygons:
            poly.use_smooth = True
        ob.modifiers.new("n", "WEIGHTED_NORMAL")
    return ob


def tube(points, r, material, parent=None, loc=(0, 0, 0), name="tube"):
    """A round line through points (mouth, glasses, brows)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", r, 5, True
    sp = cu.splines.new("NURBS")
    sp.points.add(len(points) - 1)
    for p, q in zip(sp.points, points):
        p.co = (*q, 1)
    sp.use_endpoint_u, sp.order_u = True, min(4, len(points))
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    cu.materials.append(material)
    ob.location, ob.parent = loc, parent
    return ob


def text3d(s, size, material, parent=None, loc=(0, 0, 0), rot=(math.pi / 2, 0, 0), deep=0.02, name="text"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.size, cu.extrude, cu.bevel_depth = s, size, deep, min(0.008, size * 0.03)
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    if os.path.exists(FONT):
        cu.offset = -cu.bevel_depth * 0.9   # the rounded edge must not fill the holes of the letters
        cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    cu.materials.append(material)
    ob.location, ob.rotation_euler, ob.parent = loc, rot, parent
    return ob


# ---------------------------------------------------------------- the person
BODY = [(0.10, 0.47), (0.235, 0.50), (0.285, 0.60), (0.292, 0.74), (0.272, 0.90), (0.225, 1.02), (0.13, 1.10), (0.06, 1.13)]
DEEP = 0.80
HEAD_Z, HEAD = 1.50, (0.43, 0.405, 0.425)


def _radius(z):
    p = smooth_profile(BODY)
    for (r0, z0), (r1, z1) in zip(p, p[1:]):
        if z0 <= z <= z1:
            return r0 + (r1 - r0) * (z - z0) / max(1e-6, z1 - z0)
    return p[-1][0]


def patch(rows, off, material, parent, name="patch", cols=8):
    """Cloth on the front of the body. rows: [(z, left angle, right angle)] from bottom to top, radians from the middle."""
    verts, faces = [], []
    for z, a0, a1 in rows:
        r = _radius(z) + off
        for k in range(cols + 1):
            a = a0 + (a1 - a0) * k / cols
            verts.append((math.sin(a) * r, -math.cos(a) * r * DEEP, z))
    for i in range(len(rows) - 1):
        for k in range(cols):
            a = i * (cols + 1) + k
            faces.append((a, a + 1, a + cols + 2, a + cols + 1))
    ob = _add(name, verts, faces, material, parent)
    m = ob.modifiers.new("s", "SOLIDIFY")
    m.thickness, m.offset = 0.012, 1.0
    return ob


class Person:
    """look: suit, tie, skin, hair_color, hat ('none'|'fedora'), hair, mustache, glasses (the same words as the 2D characters)."""

    def __init__(self, look, loc=(0, 0, 0), name="p"):
        self.look, self.name = look, name
        suit, dark = mat(look.get("suit", "#23407a"), 0.62), mat(look.get("trousers", "#1d2740"), 0.65)
        white, skin = mat("#f7f4ee", 0.6), mat(look.get("skin", "#eab894"), 0.42, soft=0.12)
        ink = mat("#221d24", 0.35)
        self.root = joint(name + "_root", loc)
        self.hips = joint(name + "_hips", (0, 0, 0), self.root)
        self.chest = joint(name + "_chest", (0, 0, 0.55), self.hips)
        b = joint(name + "_b", (0, 0, -0.55), self.chest)
        lathe(smooth_profile(BODY), suit, b, flat=DEEP, name="body")
        zs = [0.72 + 0.40 * k / 12 for k in range(13)]
        half = lambda z: 0.02 + 0.62 * ((z - 0.72) / 0.40) ** 0.9  # noqa: E731
        patch([(z, -half(z), half(z)) for z in zs], 0.004, white, b, "shirt")
        lap = mat(look.get("lapel", "#1b3364"), 0.6)
        for s in (-1, 1):
            rows = []
            for z in zs:
                a, w = half(z), 0.10 + 0.13 * math.sin(math.pi * min(1, (z - 0.72) / 0.34)) ** 0.8
                rows.append((z, *sorted((s * a, s * (a + w)))))
            patch(rows, 0.012, lap, b, "lapel", 5)
        tie = mat(look.get("tie", "#e8b23a"), 0.5)
        knot = [(0.745, 0.0, 0.0), (0.775, -0.115, 0.115), (0.90, -0.10, 0.10), (1.00, -0.085, 0.085), (1.035, -0.10, 0.10)]
        patch([(z, a0 - 0.001, a1 + 0.001) for z, a0, a1 in knot], 0.022, tie, b, "tie", 6)
        ball((0.047, 0.035, 0.04), tie, b, (0, -(_radius(1.055) + 0.018) * DEEP, 1.055), name="knot")
        for z in (0.68, 0.60):
            ball((0.016, 0.01, 0.016), ink, b, (0, -(_radius(z) + 0.004) * DEEP, z), name="button")
        lathe([(0.085, 1.06), (0.08, 1.12), (0.08, 1.2)], skin, b, name="neck")
        # legs
        self.legs = []
        for s in (-1, 1):
            hip = joint(name + "_hip%d" % s, (s * 0.125, 0, 0.50), self.hips)
            capsule(0.36, 0.115, 0.095, dark, hip, name="leg")
            shoe = mat(look.get("shoes", "#5a3522"), 0.3, coat=0.4)
            ball((0.105, 0.175, 0.085), shoe, hip, (0, -0.055, -0.425), name="shoe")
            block((0.20, 0.34, 0.035), mat("#2a1c16", 0.6), hip, (0, -0.055, -0.483), bevel=0.016, name="sole")
            self.legs.append(hip)
        # arms: [shoulder, elbow] per side
        self.arms = []
        for s in (-1, 1):
            sh = joint(name + "_sh%d" % s, (s * 0.235, 0, 0.985 - 0.55), self.chest)
            capsule(0.23, 0.088, 0.075, suit, sh, name="upper")
            el = joint(name + "_el%d" % s, (0, 0, -0.23), sh)
            capsule(0.18, 0.076, 0.068, suit, el, name="fore")
            lathe([(0.066, -0.255), (0.073, -0.252), (0.073, -0.205), (0.05, -0.20)], white, el, n=32, name="cuff")
            ball((0.066, 0.058, 0.074), skin, el, (0, 0, -0.305), name="hand")
            ball((0.026, 0.026, 0.045), skin, el, (-s * 0.055, -0.03, -0.288), (0.3, s * 0.6, 0), name="thumb")
            self.arms.append((sh, el))
        self._head(b, skin, ink, white)

    def _on(self, yaw, pitch, out=0.0):
        """A point on the front of the head."""
        return (math.sin(yaw) * math.cos(pitch) * (HEAD[0] + out), -math.cos(yaw) * math.cos(pitch) * (HEAD[1] + out),
                math.sin(pitch) * (HEAD[2] + out))

    def _head(self, b, skin, ink, white):
        look = self.look
        self.head = joint(self.name + "_head", (0, 0, HEAD_Z - 0.30), b)
        h = joint(self.name + "_h", (0, 0, 0.30), self.head)
        self.h = h
        prof = smooth_profile([(0.02, -0.425), (0.20, -0.395), (0.345, -0.27), (0.42, -0.07), (0.425, 0.10), (0.36, 0.28), (0.20, 0.395), (0.02, 0.425)])
        lathe(prof, skin, h, flat=HEAD[1] / HEAD[0], name="skull")
        for s in (-1, 1):
            ball((0.045, 0.075, 0.095), skin, h, (s * 0.425, 0.02, -0.03), (0, s * 0.15, 0), name="ear")
        ball((0.052, 0.05, 0.045), skin, h, self._on(0, -0.10, 0.012), name="nose")
        cheek = mat("#e8877a", 0.6, soft=0.1)
        self.eyes, self.brows = [], []
        for s in (-1, 1):
            e = joint(self.name + "_eye%d" % s, self._on(s * 0.38, 0.10, -0.012), h)
            e.rotation_euler = (-0.10, 0, s * 0.38)
            ball((0.075, 0.03, 0.098), white, e, name="eye")
            pup = joint(self.name + "_pup%d" % s, (0, -0.020, 0), e)
            ball((0.047, 0.018, 0.062), mat("#3a2418", 0.25), pup, name="iris")
            ball((0.030, 0.012, 0.042), mat("#120d10", 0.12, coat=1.0), pup, (0, -0.011, 0), name="pupil")
            ball((0.014, 0.006, 0.016), mat("#ffffff", 0.2, glow=1.2), pup, (0.016, -0.023, 0.026), name="spark")
            lid = ball((0.082, 0.038, 0.105), skin, e, (0, 0, 0), name="lid")
            lid.scale = (0.082, 0.038, 0.0001)
            self.eyes.append((e, pup, lid))
            br = joint(self.name + "_brow%d" % s, self._on(s * 0.38, 0.40, 0.012), h)
            br.rotation_euler = (0, 0, s * 0.38)
            hair = mat(look.get("hair_color", "#4a2c1a"), 0.5)
            tube([(-0.075, 0.006, -0.012), (-0.03, -0.004, 0.012), (0.03, -0.004, 0.012), (0.075, 0.006, -0.012)], 0.0165, hair, br, name="brow")
            self.brows.append(br)
            ck = ball((0.055, 0.008, 0.032), cheek, h, self._on(s * 0.62, -0.16, -0.003), (0.1, 0, s * 0.62), name="cheek")
            del ck
        # mouth: a smile line and an open mouth, one of them visible
        self.smile = joint(self.name + "_smile", self._on(0, -0.42, 0.004), h)
        self.smile.rotation_euler = (0.42, 0, 0)
        tube([(-0.085, 0.012, 0.028), (-0.045, -0.002, -0.012), (0.045, -0.002, -0.012), (0.085, 0.012, 0.028)], 0.011, mat("#7a2f2a", 0.5), self.smile, name="smile")
        self.mouth = joint(self.name + "_mouth", self._on(0, -0.42, -0.012), h)
        self.mouth.rotation_euler = (0.42, 0, 0)
        ball((0.085, 0.022, 0.062), mat("#5c1a1e", 0.6), self.mouth, name="open")
        ball((0.05, 0.016, 0.026), mat("#e0605c", 0.4), self.mouth, (0, -0.011, -0.030), name="tongue")
        block((0.092, 0.012, 0.020), white, self.mouth, (0, -0.017, 0.037), bevel=0.006, name="teeth")
        self.mouth.scale = (1, 1, 0.001)
        hair = mat(look.get("hair_color", "#4a2c1a"), 0.42)
        if look.get("mustache"):
            for s in (-1, 1):
                ball((0.078, 0.032, 0.030), hair, h, self._on(s * 0.16, -0.235, 0.016), (0.1, s * 0.28, s * 0.16), name="mustache")
        if look.get("glasses"):
            rim = mat("#26222a", 0.25, coat=0.6)
            for s in (-1, 1):
                c = self._on(s * 0.36, 0.09, 0.045)
                pts = [(c[0] + math.cos(a) * 0.115 * math.cos(s * 0.3), c[1] + math.cos(a) * 0.115 * math.sin(s * 0.3), c[2] + math.sin(a) * 0.125)
                       for a in [2 * math.pi * k / 16 for k in range(17)]]
                tube(pts, 0.011, rim, h, name="rim")
                tube([(c[0] + s * 0.105, c[1] + 0.05, 0.05), (s * 0.40, -0.10, 0.05), (s * 0.43, 0.02, 0.03)], 0.009, rim, h, name="temple")
            y = self._on(0, 0.1, 0.05)[1]
            tube([(-0.05, y, 0.05), (0, y - 0.01, 0.066), (0.05, y, 0.05)], 0.010, rim, h, name="bridge")
        if look.get("hat") == "fedora":
            felt, band = mat(look.get("hat_color", "#3d5a3a"), 0.75), mat("#1f1a1c", 0.6)
            t = joint(self.name + "_hat", (0, 0.02, 0.20), h)
            t.rotation_euler = (-0.10, 0, 0)
            lathe(smooth_profile([(0.40, 0.0), (0.62, 0.03), (0.645, 0.055), (0.60, 0.05), (0.42, 0.035)]), felt, t, flat=0.95, name="brim")
            lathe(smooth_profile([(0.425, 0.0), (0.43, 0.10), (0.405, 0.24), (0.33, 0.33), (0.16, 0.345), (0.02, 0.315)]), felt, t, flat=0.95, name="crown")
            lathe([(0.41, 0.03), (0.438, 0.03), (0.436, 0.11), (0.41, 0.11)], band, t, flat=0.95, name="band")
        else:
            self._hair(h, hair)

    def _hair(self, h, hair):
        """A cap of hair on the back and top, and a wave of thick locks above the forehead."""
        cap = ball((HEAD[0] * 1.07, HEAD[1] * 1.10, HEAD[2] * 1.05), hair, h, (0, 0.045, 0.045), n=56, name="hair")
        me = cap.data   # cut away what would cover the face
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        gone = [f for f in bm.faces if (lambda c: c.z < 0.42 + 0.95 * -c.y - 0.75 if c.y < 0 else c.z < -0.62)(f.calc_center_median())
                or (f.calc_center_median().y < -0.05 and f.calc_center_median().z < 0.36)]
        bmesh.ops.delete(bm, geom=gone, context="FACES")
        bm.to_mesh(me)
        bm.free()
        m = cap.modifiers.new("s", "SOLIDIFY")
        m.thickness, m.offset = 0.05, -1
        rnd = random.Random(4)
        for k in range(9):
            q = k / 8
            x = -0.30 + 0.60 * q
            lift = math.sin(math.pi * (0.15 + 0.75 * q))
            ball((0.075, 0.20, 0.085 + 0.045 * lift), hair, h, (x, -0.20 - 0.10 * math.sin(math.pi * q), 0.335 + 0.085 * lift),
                 (0.55 + rnd.uniform(-0.08, 0.08), 0.25 - 0.5 * q, 0.5 - 0.9 * q), name="lock")

    # ------------------------------------------------------------ acting
    def key(self, f, **kw):
        """Sets joints at frame f. l/r = (raise sideways, swing forward, bend elbow) in degrees for the left/right arm of the PICTURE;
        head = (nod, turn, tilt); eyes = (x, y) -1..1; brow = angle, lift; mouth 0..1; lid 0..1 (closed); z, x, y = place; lean."""
        d = math.radians
        for i, side in enumerate(("l", "r")):
            if side in kw:
                up, fwd, bend, inward = (*kw[side], 0.35)[:4]   # inward: how much of the bend goes to the body, not to the viewer
                sh, el = self.arms[i]
                s = -1 if i == 0 else 1
                sh.rotation_euler = (d(-fwd), d(-s * up), 0)
                el.rotation_euler = (d(-bend) * (1 - inward), d(-s * bend) * inward, 0)
                sh.keyframe_insert("rotation_euler", frame=f)
                el.keyframe_insert("rotation_euler", frame=f)
        if "head" in kw:
            nod, turn, tilt = kw["head"]
            self.head.rotation_euler = (d(nod), d(tilt), d(turn))
            self.head.keyframe_insert("rotation_euler", frame=f)
        if "lean" in kw:
            self.chest.rotation_euler = (d(kw["lean"][0]), d(kw["lean"][1]), 0)
            self.chest.keyframe_insert("rotation_euler", frame=f)
        if "eyes" in kw:
            for _e, p, _l in self.eyes:
                p.location = (kw["eyes"][0] * 0.026, -0.020, kw["eyes"][1] * 0.032)
                p.keyframe_insert("location", frame=f)
        if "wide" in kw:
            for e, _p, _l in self.eyes:
                e.scale = (kw["wide"], 1, kw["wide"])
                e.keyframe_insert("scale", frame=f)
        if "lid" in kw:
            for _e, _p, l in self.eyes:
                l.scale = (0.082, 0.038, max(0.0001, 0.105 * kw["lid"]))
                l.keyframe_insert("scale", frame=f)
        if "brow" in kw:
            ang, lift = kw["brow"]
            for s, br in zip((-1, 1), self.brows):
                x, y, z = self._on(s * 0.38, 0.40, 0.012)
                br.location = (x, y, z + lift * 0.05)
                br.rotation_euler = (0, d(s * ang), s * 0.38)
                br.keyframe_insert("location", frame=f)
                br.keyframe_insert("rotation_euler", frame=f)
        if "mouth" in kw:
            m = kw["mouth"]
            w = kw.get("mouth_w", 1.0)
            self.mouth.scale = (w if m > 0.04 else 0.001, 1, max(0.001, m))
            self.smile.scale = (0.001, 0.001, 0.001) if m > 0.04 else (1, 1, kw.get("smile", 1.0))
            self.mouth.keyframe_insert("scale", frame=f)
            self.smile.keyframe_insert("scale", frame=f)
        if any(k in kw for k in "xyz"):
            self.root.location = (kw.get("x", self.root.location.x), kw.get("y", self.root.location.y), kw.get("z", self.root.location.z))
            self.root.keyframe_insert("location", frame=f)


# ---------------------------------------------------------------- places and things
def planks(a="#c98a4b", b="#b97a3e"):
    m = bpy.data.materials.new("planks")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.38
    br, co, mp = n.new("ShaderNodeTexBrick"), n.new("ShaderNodeTexCoord"), n.new("ShaderNodeMapping")
    br.inputs["Color1"].default_value, br.inputs["Color2"].default_value, br.inputs["Mortar"].default_value = lin(a), lin(b), lin("#7d4d26")
    br.inputs["Mortar Size"].default_value, br.inputs["Brick Width"].default_value, br.inputs["Row Height"].default_value = 0.006, 2.2, 0.34
    br.inputs["Scale"].default_value = 1.0
    l.new(co.outputs["Object"], mp.inputs["Vector"])
    l.new(mp.outputs["Vector"], br.inputs["Vector"])
    l.new(br.outputs["Color"], p.inputs["Base Color"])
    return m


def _sky(tones):
    """Glowing gradient: horizon, a little above it, high up."""
    m = bpy.data.materials.new("sky")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.clear()
    out, em, ramp, sep, co, rng = (n.new("ShaderNodeOutputMaterial"), n.new("ShaderNodeEmission"), n.new("ShaderNodeValToRGB"),
                                   n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeNewGeometry"), n.new("ShaderNodeMapRange"))
    rng.inputs["From Min"].default_value, rng.inputs["From Max"].default_value = 0.0, 17.0
    e = ramp.color_ramp.elements
    e[0].color, e[0].position, e[1].color, e[1].position = lin(tones[0]), 0.0, lin(tones[2]), 1.0
    mid = e.new(0.38)
    mid.color = lin(tones[1])
    l.new(co.outputs["Position"], sep.inputs[0])
    l.new(sep.outputs["Z"], rng.inputs["Value"])
    l.new(rng.outputs[0], ramp.inputs[0])
    l.new(ramp.outputs[0], em.inputs[0])
    em.inputs[1].default_value = 1.15
    l.new(em.outputs[0], out.inputs[0])
    return m


def office(evening=True):
    """A bright room with a big window and a town of toy houses behind it."""
    floor = block((16, 12, 0.1), planks(), loc=(0, 1.5, -0.05), bevel=0, name="floor")
    del floor
    wall, frame = mat("#ffe2b8", 0.8), mat("#fbfaf6", 0.5)
    y = 3.2
    block((16, 0.2, 1.0), wall, loc=(0, y, 0.5), bevel=0, name="wall_low")
    block((16, 0.2, 3.0), wall, loc=(0, y, 7.2), bevel=0, name="wall_top")
    block((16, 0.42, 0.10), frame, loc=(0, y - 0.05, 1.03), bevel=0.03, name="sill")
    for x in (-5.4, -2.7, 0, 2.7, 5.4):
        block((0.13, 0.16, 5), frame, loc=(x, y, 3.4), bevel=0.03, name="bar")
    block((16, 0.16, 0.11), frame, loc=(0, y, 3.75), bevel=0.03, name="cross")
    sky = _sky(("#ff9d5c", "#ffd9a0", "#8f7bd0") if evening else ("#d9f0ff", "#8ecbff", "#4f9be8"))
    block((60, 0.1, 40), sky, loc=(0, 26, 8), bevel=0, name="sky")
    rnd = random.Random(8)
    tone = ["#7b4fa3", "#8d5cb8", "#6a4796", "#a066c0"] if evening else ["#5c8fd6", "#6fa3e6", "#4f7fc4"]
    for k in range(26):
        hgt, wid = rnd.uniform(2.4, 7.5), rnd.uniform(1.0, 1.9)
        x, yy = -17 + k * 1.35 + rnd.uniform(-0.3, 0.3), rnd.uniform(11, 17)
        block((wid, 1.2, hgt), mat(rnd.choice(tone), 0.8), loc=(x, yy, hgt / 2 - 1.2), bevel=0.05, name="tower")
        lit = mat("#ffe08a", 0.6, glow=2.2)
        for r in range(int(hgt / 0.62)):
            for c in range(int(wid / 0.42)):
                if rnd.random() < 0.5:
                    block((0.17, 0.05, 0.27), lit, loc=(x - wid / 2 + 0.28 + c * 0.42, yy - 0.61, r * 0.62 - 0.7), bevel=0, name="win")


def lights(evening=True):
    def area(loc, rot, size, power, color):
        la = bpy.data.lights.new("a", "AREA")
        la.shape, la.size, la.energy, la.color = "DISK", size, power, lin(color)[:3]
        ob = bpy.data.objects.new("a", la)
        bpy.context.scene.collection.objects.link(ob)
        ob.location, ob.rotation_euler = loc, rot
        return ob
    area((-2.6, -3.4, 4.2), (math.radians(45), 0, math.radians(-36)), 1.8, 380, "#fff1dc")      # key from the left, above the camera
    area((3.4, -2.4, 2.4), (math.radians(65), 0, math.radians(55)), 3.0, 95, "#cfe0ff")           # soft fill
    area((1.8, 2.7, 3.6), (math.radians(-50), 0, math.radians(150)), 1.4, 210, "#ffb27a" if evening else "#ffffff")  # rim from the window
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = lin("#ffd9c2" if evening else "#dcecff")
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.5


def money(parent=None, loc=(0, 0, 0), rot=0.0):
    """A bundle of bank notes with a paper band."""
    j = joint("money", loc, parent)
    j.rotation_euler = (0, 0, rot)
    block((0.62, 0.30, 0.105), mat("#58a65c", 0.6), j, bevel=0.014, name="notes")
    for z in (-0.026, 0.0, 0.026):
        block((0.624, 0.304, 0.004), mat("#3f7f45", 0.7), j, (0, 0, z), bevel=0, name="edge")
    block((0.13, 0.312, 0.117), mat("#f2e7c6", 0.6), j, bevel=0.012, name="band")
    for s in (-1, 1):
        lathe([(0.075, 0.0), (0.075, 0.006), (0.06, 0.009)], mat("#8fd08f", 0.6), j, (s * 0.185, 0, 0.0515), n=28, name="seal")
    return j


def camera(loc, target, lens=50, vertical=True):
    c = bpy.data.cameras.new("cam")
    c.lens, c.sensor_fit = lens, "VERTICAL" if vertical else "HORIZONTAL"
    c.sensor_height = c.sensor_width = 36
    ob = bpy.data.objects.new("cam", c)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.scene.camera = ob
    aim = joint("aim", target)
    ob.location = loc
    t = ob.constraints.new("TRACK_TO")
    t.target, t.track_axis, t.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
    c.dof.use_dof, c.dof.focus_object, c.dof.aperture_fstop = True, aim, 0.9
    return ob, aim


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()


def engine(name="CYCLES", w=1080, h=1920, samples=24, fast=True):
    """fast: bounced light is estimated after the first bounce (looks the same on toys, much quicker)."""
    s = bpy.context.scene
    r = s.render
    r.resolution_x, r.resolution_y, r.resolution_percentage, r.fps = w, h, 100, 24
    r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGB"
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Punchy"
    s.view_settings.exposure = 0.8
    if name == "CYCLES":
        r.engine = "CYCLES"
        c = s.cycles
        c.device, c.samples, c.use_adaptive_sampling, c.adaptive_threshold = "CPU", samples, True, 0.06
        c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
        c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 4, 2, 2, 0
        c.caustics_reflective = c.caustics_refractive = False
        r.use_persistent_data = True
        r.use_motion_blur = False
        c.use_light_tree = False
        c.sample_clamp_indirect, c.sample_clamp_direct = 3.0, 12.0
        c.denoising_prefilter = "FAST"
        if fast:
            c.use_fast_gi, c.fast_gi_method, c.ao_bounces_render = True, "REPLACE", 1
            s.world.light_settings.ao_factor, s.world.light_settings.distance = 1.0, 3.0
    else:
        r.engine = name
        s.eevee.taa_render_samples = samples


def bounce(ob, f0, z0, z1, drop=8):
    """Falls from z0 to z1 and settles."""
    x, y = ob.location.x, ob.location.y
    for f, z in ((f0, z0), (f0 + drop, z1), (f0 + drop + 3, z1 + abs(z0 - z1) * 0.07), (f0 + drop + 6, z1)):
        ob.location = (x, y, z)
        ob.keyframe_insert("location", frame=f)


def ease_all(kind="BEZIER"):
    for a in bpy.data.actions:
        curves = getattr(a, "fcurves", None) or []
        for fc in curves:
            for k in fc.keyframe_points:
                k.interpolation = kind


Vector  # (kept for scene files that import * from here)
