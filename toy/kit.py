"""Ready toy models (houses, trees, furniture, machines) from free packs, all CC0 / public domain: see toy/kit_LICENSES.md.

toy/kit.npz holds for every model its corners, triangles and one colour per corner; no textures, so a place with twenty of them is
built in a blink. put(name, (x, y, z), wide=8) sets one down: the middle of its base stands on the given point, its front looks at
the camera, wide or high tells its size."""
import json
import math
import os

import bpy
import numpy as np

import toy as T

HERE = os.path.dirname(os.path.abspath(__file__))
_box, _info, _mesh, _mat = None, None, {}, {}
GLOW = 0.0          # sets.py: at night the windows are lit


def _open():
    global _box, _info
    if _box is None:
        _box = np.load(os.path.join(HERE, "kit.npz"))
        _info = json.loads(bytes(_box["info"]).decode())
    return _info


def names():
    return set(_open())


def _material():
    key = round(GLOW, 2)
    try:
        if key in _mat and _mat[key].name:
            return _mat[key]
    except ReferenceError:
        pass
    m = bpy.data.materials.new("kit")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    p, a = n["Principled BSDF"], n.new("ShaderNodeVertexColor")
    a.layer_name = "Col"
    p.inputs["Roughness"].default_value = 0.55
    p.inputs["Coat Weight"].default_value, p.inputs["Coat Roughness"].default_value = 0.18, 0.3
    l.new(a.outputs["Color"], p.inputs["Base Color"])
    if GLOW:
        mul = n.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = GLOW
        l.new(a.outputs["Alpha"], mul.inputs[0])
        l.new(mul.outputs[0], p.inputs["Emission Strength"])
        p.inputs["Emission Color"].default_value = T.lin("#ffd98a")
    _mat[key] = m
    return m


def _model(name):
    try:
        if name in _mesh and _mesh[name].name:
            return _mesh[name]
    except ReferenceError:
        pass
    r = _open()[name][0]
    v, f, c = _box[name + ".v"].astype(np.float32) * (r / 32000), _box[name + ".f"].astype(np.int32), _box[name + ".c"]
    me = bpy.data.meshes.new("kit_" + name)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(f.size)
    me.loops.foreach_set("vertex_index", f.ravel())
    me.polygons.add(len(f))
    me.polygons.foreach_set("loop_start", np.arange(0, f.size, 3, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))        # (hard edges have double corners already)
    at = me.color_attributes.new("Col", "BYTE_COLOR", "POINT")
    at.data.foreach_set("color_srgb", (c.astype(np.float32) / 255).ravel())
    me.update(calc_edges=True)
    me.validate()
    me.materials.append(_material())
    _mesh[name] = me
    return me


def forget():
    """After a fresh scene nothing of the old one may be used again."""
    _mesh.clear()
    _mat.clear()


def put(name, loc=(0, 0, 0), wide=None, high=None, turn=0.0, parent=None, size=None):
    """wide, high: the size it gets; size: a plain factor. turn: degrees around the upright axis."""
    _r, w, _d, h = _open()[name]
    k = size or (wide / w if wide else high / h if high else 1.0)
    ob = bpy.data.objects.new(name, _model(name))
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler, ob.scale = loc, (0, 0, math.radians(turn)), (k, k, k)
    if parent:
        ob.parent = parent
    return ob


def height(name, wide):
    _r, w, _d, h = _open()[name]
    return h * wide / w
