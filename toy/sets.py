"""Places: toy rooms, streets and stages, all from the same few blocks. The actor stands around (0, 0), the camera looks
from -y, walls begin around y = 3. A place may return an update(t) for things that move."""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
import toy as T  # noqa: E402

D = math.radians
PASTEL = ["#e4572e", "#f2b134", "#3f8efc", "#4bb36b", "#9b5de5", "#f15bb5", "#17a2a2", "#ff8c61"]
# key light, fill, rim, world colour, world strength, sky (horizon, middle, top)
MOODS = {"day": ("#fff3df", "#cfe0ff", "#ffffff", "#dcecff", 0.62, ("#d8f1ff", "#7cc8ff", "#2f86ea")),
         "warm": ("#ffe9c9", "#ffd9c0", "#ffb27a", "#ffdcc2", 0.52, ("#ff9d5c", "#ffd29a", "#8f7bd0")),
         "gold": ("#ffe7b0", "#ffe3b0", "#ffc65a", "#ffe6b8", 0.58, ("#ffc46b", "#ffe2a4", "#f09a5a")),
         "night": ("#dfe6ff", "#7f9cf0", "#ffb86a", "#5a6bb0", 0.42, ("#6a5fb8", "#2f3a86", "#141a48")),
         "crisis": ("#ffd9cc", "#ff8f7a", "#ff4a36", "#c9736a", 0.44, ("#ff7a52", "#b23a48", "#4a1f4f")),
         "cold": ("#eaf3ff", "#b8d3ff", "#8fc1ff", "#b9cdea", 0.52, ("#c9dcf2", "#8fb0d8", "#5a7db5"))}


# A low warm sun against cool shadows (29 Dec 2026: the measured look of the cartoon Shorts that hold viewers best; ours was evenly lit and flat).
# key, fill, rim, world colour, world strength, power of key, fill and rim
SUN = {"day": ("#ffe3bd", "#a9b8ff", "#ffdca6", "#b9c6ff", 0.40, 250, 48, 380),
       "warm": ("#ffd3a0", "#c39fe6", "#ffa860", "#d8aec6", 0.34, 240, 52, 380),
       "gold": ("#ffd998", "#cfa6d6", "#ffbe4a", "#e6c2a8", 0.36, 250, 50, 400),
       "cold": ("#f1f5ff", "#9dbcff", "#a9d0ff", "#a3bbea", 0.40, 300, 66, 340)}
SUNLIGHT = {"day": ("#ffd9a0", 3.6), "warm": ("#ffb070", 3.4), "gold": ("#ffc45e", 3.8), "cold": ("#e6efff", 2.6)}
FLAT = False
INSIDE = False          # inside a room the sun comes through a window: bright panes on the wall and the floor


def sun(color, power):
    """The sun stands low on the left behind the camera: long soft-edged shadows to the right. In a room it falls through a window beside the picture."""
    la = bpy.data.lights.new("sun", "SUN")
    la.energy, la.angle, la.color = power, D(1.6), T.lin(color)[:3]
    ob = bpy.data.objects.new("sun", la)
    bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = (D(56), 0, D(-44))
    if not INSIDE:
        return
    # the window: a dark sheet with four panes cut out of it (made of bars), square to the light, outside the picture
    way = ob.rotation_euler.to_matrix()
    j = T.joint("window", tuple(way @ Vector((0.25, 0.35, 6.2))))
    j.rotation_euler = ob.rotation_euler
    m = T.mat("#101014", 1.0)
    for x, w in ((-9.0, 14.0), (9.0, 14.0)):
        T.block((w, 26, 0.02), m, j, (x, 0, 0), bevel=0, name="wall")
    for y, h in ((-7.9, 12.0), (7.9, 12.0)):
        T.block((4.2, h, 0.02), m, j, (0, y, 0), bevel=0, name="wall")
    T.block((0.16, 4.0, 0.03), m, j, (0, 0, 0), bevel=0, name="bar")
    T.block((4.2, 0.16, 0.03), m, j, (0, 0.2, 0), bevel=0, name="bar")


def lights(mood="day", power=1.0):
    key, fill, rim, world, strength, _sky = MOODS.get(mood, MOODS["day"])
    kp, fp, rp, size = 400, 110, 260, 1.8
    if mood in SUN and not FLAT:
        key, fill, rim, world, strength, kp, fp, rp = SUN[mood]
        size = 1.2
        sun(*SUNLIGHT[mood])

    def area(loc, rot, size, energy, color):
        la = bpy.data.lights.new("a", "AREA")
        la.shape, la.size, la.energy, la.color = "DISK", size, energy * power, T.lin(color)[:3]
        ob = bpy.data.objects.new("a", la)
        bpy.context.scene.collection.objects.link(ob)
        ob.location, ob.rotation_euler = loc, tuple(D(v) for v in rot)
        return ob
    area((-2.6, -3.4, 4.2), (45, 0, -36), size, kp, key)
    area((3.4, -2.6, 2.6), (62, 0, 54), 3.2, fp, fill)
    area((1.9, 2.3, 3.5), (-58, 0, -34), 1.2, rp, rim)      # from behind: a bright edge on hair and shoulders
    area((-2.1, 2.3, 3.3), (-58, 0, 40), 1.0, 120, rim)
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = T.lin(world)
    w.node_tree.nodes["Background"].inputs[1].default_value = strength


def sky(mood, y=26, wide=70, top=17.0):
    T.block((wide, 0.1, 44), T._sky(MOODS.get(mood, MOODS["day"])[5]), loc=(0, y, 10), bevel=0, name="sky")


def town(mood, y0=11, y1=17, n=26, seed=8, tones=None):
    """Toy houses on the horizon; at night their windows glow."""
    rnd = random.Random(seed)
    dark = mood in ("night", "warm", "crisis")
    tones = tones or (["#7b4fa3", "#8d5cb8", "#6a4796", "#a066c0"] if mood == "warm" else ["#3a4790", "#46539f", "#2f3a7c", "#5563b5"] if mood == "night" else
                      ["#8a3f55", "#a04a5a", "#6f3450"] if mood == "crisis" else ["#6fa3e6", "#8bb8f0", "#f0b67f", "#f2d16b", "#7cc6a4", "#ef8a7a"])
    lit = T.mat("#ffe08a", 0.6, glow=2.2) if dark else T.mat("#eaf6ff", 0.2, coat=0.8)
    verts, faces = [], []
    for k in range(n):
        hgt, wid = rnd.uniform(2.4, 7.5), rnd.uniform(1.0, 1.9)
        x, yy = -17 + k * 34 / n + rnd.uniform(-0.3, 0.3), rnd.uniform(y0, y1)
        T.block((wid, 1.2, hgt), T.mat(rnd.choice(tones), 0.8), loc=(x, yy, hgt / 2 - 1.2), bevel=0.05, name="tower")
        for r in range(int(hgt / 0.62)):
            for c in range(int(wid / 0.42)):
                if rnd.random() < (0.5 if dark else 0.85):
                    cx, cz, i = x - wid / 2 + 0.28 + c * 0.42, r * 0.62 - 0.7, len(verts)
                    verts += [(cx - 0.085, yy - 0.612, cz - 0.135), (cx + 0.085, yy - 0.612, cz - 0.135), (cx + 0.085, yy - 0.612, cz + 0.135), (cx - 0.085, yy - 0.612, cz + 0.135)]
                    faces.append((i, i + 1, i + 2, i + 3))
    if faces:
        T._add("windows", verts, faces, lit, smooth=False)


def tiles(a, b, size=0.7, rough=0.35):
    m = bpy.data.materials.new("tiles")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    ch, co = n.new("ShaderNodeTexChecker"), n.new("ShaderNodeTexCoord")
    ch.inputs["Color1"].default_value, ch.inputs["Color2"].default_value, ch.inputs["Scale"].default_value = T.lin(a), T.lin(b), 1 / size
    l.new(co.outputs["Object"], ch.inputs["Vector"])
    l.new(ch.outputs["Color"], n["Principled BSDF"].inputs["Base Color"])
    n["Principled BSDF"].inputs["Roughness"].default_value = rough
    return m


def bricks(a, b, mortar, w=0.62, h=0.24):
    m = T.planks(a, b)
    br = next(x for x in m.node_tree.nodes if x.type == "TEX_BRICK")
    br.inputs["Mortar"].default_value, br.inputs["Mortar Size"].default_value = T.lin(mortar), 0.012
    br.inputs["Brick Width"].default_value, br.inputs["Row Height"].default_value = w, h
    mp = next(x for x in m.node_tree.nodes if x.type == "MAPPING")
    mp.inputs["Rotation"].default_value = (D(90), 0, 0)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    return m


def floor(material, size=(18, 14), y=1.5):
    return T.block((size[0], size[1], 0.1), material, loc=(0, y, -0.05), bevel=0, name="floor")


def wall(material, y=3.2, h=7.0, w=18):
    T.block((w, 0.2, h), material, loc=(0, y, h / 2), bevel=0, name="wall")
    T.block((w, 0.26, 0.22), T.mat("#fbf7ee", 0.5), loc=(0, y - 0.03, 0.11), bevel=0.02, name="skirting")


def plant(x, y, s=1.0):
    T.lathe([(0.17 * s, 0), (0.24 * s, 0.34 * s), (0.20 * s, 0.34 * s)], T.mat("#e07a4b", 0.6), loc=(x, y, 0))
    leaf = T.mat("#3f9b57", 0.55)
    for k in range(9):
        a = k * 2.4
        T.ball((0.07 * s, 0.045 * s, 0.34 * s), leaf, loc=(x + 0.13 * s * math.cos(a), y + 0.13 * s * math.sin(a), (0.60 + 0.05 * (k % 3)) * s),
               rot=(-0.55 * math.sin(a), 0.55 * math.cos(a), 0), n=14)


def frame_picture(x, z, y, w, h, color):
    T.block((w, 0.07, h), T.mat("#fbf7ee", 0.4), loc=(x, y, z), bevel=0.02)
    T.block((w - 0.12, 0.03, h - 0.12), T.mat(color, 0.6), loc=(x, y - 0.035, z), bevel=0.01)


def lamp_hanging(x, y, z, color="#e4572e"):
    T.tube([(x, y, z + 0.2), (x, y, 7)], 0.012, T.mat("#2d2a33", 0.5))
    T.lathe(T.smooth_profile([(0.36, 0), (0.30, 0.10), (0.12, 0.22), (0.05, 0.30)]), T.mat(color, 0.4, coat=0.4), loc=(x, y, z))
    T.ball(0.10, T.mat("#fff1c4", 0.4, glow=6), loc=(x, y, z + 0.02), n=18)


# ---------------------------------------------------------------- the places
def office(mood, seed, colors):
    floor(T.planks())
    y, frame = 3.2, T.mat("#fbfaf6", 0.5)
    w = T.mat(random.Random(seed).choice(["#ffe2b8", "#dcecf7", "#e8e3f7", "#f7ded6"]), 0.8)
    T.block((18, 0.2, 1.0), w, loc=(0, y, 0.5), bevel=0)
    T.block((18, 0.2, 3.0), w, loc=(0, y, 7.2), bevel=0)
    T.block((18, 0.42, 0.10), frame, loc=(0, y - 0.05, 1.03), bevel=0.03)
    for x in (-5.4, -2.7, 0.35, 3.0, 5.7):
        T.block((0.13, 0.16, 5), frame, loc=(x, y, 3.4), bevel=0.03)
    T.block((18, 0.14, 0.11), frame, loc=(0, y, 3.75), bevel=0.03)
    sky(mood)
    town(mood, seed=seed % 50)
    plant(-1.75, 2.5, 1.1)
    cab = T.mat(colors[0], 0.5)
    T.block((0.9, 0.5, 1.15), cab, loc=(2.05, 2.75, 0.57), bevel=0.03)
    for k in range(3):
        T.block((0.78, 0.03, 0.31), T.mat(T.shade(colors[0], 1.25), 0.5), loc=(2.05, 2.485, 0.22 + 0.36 * k), bevel=0.02)
        T.block((0.18, 0.05, 0.04), frame, loc=(2.05, 2.46, 0.27 + 0.36 * k), bevel=0.012)


def street(mood, seed, colors):
    rnd = random.Random(seed)
    floor(T.mat("#6b6f7d", 0.8), (60, 9), y=-1.6)
    T.block((60, 6, 0.16), T.mat("#d9cfc0", 0.75), loc=(0, 5.6, 0.03), bevel=0.02)
    for k in range(-8, 9):
        T.block((1.0, 0.16, 0.012), T.mat("#fff3c9", 0.6), loc=(k * 2.0, -0.9, 0.004), bevel=0)
    sky(mood)
    town(mood, 14, 19, 22, seed % 40)
    x = -10.5
    lit = T.mat("#ffe6a3", 0.5, glow=1.6) if mood in ("night", "warm", "crisis") else T.mat("#cfeaff", 0.15, coat=0.8)
    while x < 10.5:
        w, h = rnd.uniform(2.1, 2.9), rnd.uniform(3.0, 5.2)
        c = rnd.choice(PASTEL)
        cx = x + w / 2
        T.block((w - 0.06, 2.4, h), T.mat(T.shade(c, 1.28), 0.8), loc=(cx, 5.4, h / 2 + 0.1), bevel=0.04)
        T.block((w + 0.08, 2.5, 0.18), T.mat(T.shade(c, 0.7), 0.6), loc=(cx, 5.35, h + 0.15), bevel=0.04)
        T.block((w * 0.52, 0.06, 0.95), lit, loc=(cx - w * 0.16, 4.18, 0.95), bevel=0.02)
        T.block((0.48, 0.08, 1.25), T.mat(T.shade(c, 0.6), 0.5), loc=(cx + w * 0.30, 4.17, 0.72), bevel=0.03)
        n = 6
        for k in range(n):
            T.block((w * 0.94 / n, 0.62, 0.05), T.mat("#fffaf0" if k % 2 else c, 0.6), loc=(cx - w * 0.47 + w * 0.94 * (k + 0.5) / n, 3.92, 1.70), rot=(D(24), 0, 0), bevel=0.012)
        for r in range(int((h - 2.1) / 0.95)):
            for q in (-1, 1):
                T.block((0.42, 0.05, 0.55), lit, loc=(cx + q * w * 0.22, 4.18, 2.6 + r * 0.95), bevel=0.02)
        x += w
    for lx in (-3.1, 3.3):
        T.lathe([(0.10, 0), (0.05, 0.15), (0.04, 2.5)], T.mat("#2f3a45", 0.4), loc=(lx, 2.9, 0.1), n=20)
        T.ball(0.17, T.mat("#fff0bd", 0.4, glow=5 if mood != "day" else 0.8), loc=(lx, 2.9, 2.72), n=22)


def city(mood, seed, colors):
    floor(T.mat("#8d93a8", 0.8))
    for x in range(-6, 7):
        T.lathe([(0.06, 0), (0.09, 0.1), (0.055, 0.28), (0.09, 0.58), (0.06, 0.66)], T.mat("#f1ece2", 0.6), loc=(x * 0.62, 3.0, 0), n=18)
    T.block((18, 0.32, 0.12), T.mat("#f7f3ea", 0.6), loc=(0, 3.0, 0.72), bevel=0.03)
    sky(mood)
    town(mood, 8, 16, 34, seed % 60)
    if mood == "night":
        T.ball(1.3, T.mat("#fff4d2", 0.9, glow=2.4), loc=(-4.2, 24, 13.2), n=36)


def store(mood, seed, colors):
    rnd = random.Random(seed)
    floor(tiles("#fff6e6", T.shade(colors[0], 1.45)))
    wall(T.mat(T.shade(colors[1], 1.5), 0.8))
    wood = T.mat("#e8c48e", 0.55)
    for bay in (-2.7, 0.0, 2.7):
        T.block((2.55, 0.12, 3.3), T.mat("#fbf3e2", 0.7), loc=(bay, 3.0, 1.65), bevel=0.02)
        for sh in range(5):
            z = 0.12 + sh * 0.66
            T.block((2.55, 0.62, 0.07), wood, loc=(bay, 2.75, z), bevel=0.015)
            x = bay - 1.15
            while x < bay + 1.1 and sh < 5:
                kind, c = rnd.choice(("box", "can", "jar", "box")), rnd.choice(PASTEL)
                w = rnd.uniform(0.17, 0.30)
                h = rnd.uniform(0.26, 0.46)
                if kind == "box":
                    T.block((w, 0.22, h), T.mat(c, 0.5), loc=(x + w / 2, 2.62, z + 0.035 + h / 2), bevel=0.012)
                else:
                    T.lathe([(w * 0.42, 0), (w * 0.45, 0.02), (w * 0.45, h * 0.86), (w * 0.3, h)], T.mat(c, 0.35, coat=0.4), loc=(x + w / 2, 2.62, z + 0.035), n=18)
                x += w + 0.05
    for k in range(12):
        T.block((0.42, 0.03, 0.34), T.mat(colors[0] if k % 2 else "#fffaf0", 0.6), loc=(-3.3 + k * 0.6, 2.35, 4.0 - 0.10 * math.sin(math.pi * k / 11)), rot=(0, D(45), 0), bevel=0.01)


def factory(mood, seed, colors):
    floor(T.mat("#9aa3ad", 0.55))
    wall(bricks("#c96f4a", "#b5603f", "#e3c7a8"))
    T.block((18, 0.32, 0.03), T.mat("#f2c230", 0.5), loc=(0, 1.15, 0.005), bevel=0)
    pipe = T.mat("#4f8fb0", 0.3, metal=0.4, coat=0.4)
    for z, x0 in ((3.5, -9), (3.95, -9)):
        T.tube([(x0, 2.8, z), (0, 2.8, z), (9, 2.8, z)], 0.13, pipe)
    for x in (-2.6, 2.8):
        T.tube([(x, 2.8, 3.5), (x, 2.8, 0)], 0.13, pipe)
        T.lathe([(0.16, 0), (0.19, 0.02), (0.19, 0.10), (0.16, 0.12)], T.mat("#f2c230", 0.4), loc=(x, 2.8, 2.2))
    gears, steel = [], T.mat("#8b94a3", 0.35, metal=0.5)
    for x, z, r, s in ((-1.25, 2.55, 0.55, 1), (-0.32, 3.05, 0.42, -1.31), (1.35, 2.7, 0.62, 0.9)):
        g = T.joint("gear", (x, 3.0, z))
        T.lathe([(r * 0.86, -0.08), (r * 0.9, -0.06), (r * 0.9, 0.06), (r * 0.86, 0.08)], steel, g).rotation_euler = (D(90), 0, 0)
        for k in range(10):
            a = 2 * math.pi * k / 10
            T.block((r * 0.24, 0.14, r * 0.26), steel, g, (math.cos(a) * r, 0, math.sin(a) * r), (0, -a + math.pi / 2, 0), bevel=0.015)
        T.ball((r * 0.25, 0.12, r * 0.25), T.mat("#f2c230", 0.4), g, n=18)
        gears.append((g, s))
    # a belt with boxes at the back
    T.block((18, 0.75, 0.10), T.mat("#33363f", 0.7), loc=(0, 2.05, 0.72), bevel=0.03)
    T.block((18, 0.80, 0.10), T.mat("#f2c230", 0.5), loc=(0, 2.05, 0.60), bevel=0.02)
    for x in range(-8, 9, 2):
        T.block((0.12, 0.6, 0.56), steel, loc=(x, 2.05, 0.28), bevel=0.02)
    boxes = []
    for k in range(9):
        b = T.block((0.52, 0.46, 0.42), T.mat("#d9a066", 0.7), loc=(0, 2.05, 0.98), bevel=0.02)
        T.block((0.10, 0.466, 0.426), T.mat("#f1dcae", 0.6), b, bevel=0.006)
        boxes.append((b, k * 1.5))

    def update(t):
        for g, s in gears:
            g.rotation_euler = (0, t * 0.9 * s, 0)
        for b, o in boxes:
            b.location.x = (o + t * 0.55) % 13.5 - 6.75
    return update


def tech(mood, seed, colors):
    floor(T.mat("#26304f", 0.3, coat=0.5))
    wall(T.mat("#33406e", 0.7))
    rnd = random.Random(seed)
    for k, x in enumerate((-2.05, 0.0, 2.05)):
        for z in (1.75, 3.05):
            T.block((1.8, 0.10, 1.1), T.mat("#151a2c", 0.3, coat=0.5), loc=(x, 3.02, z), bevel=0.03)
            T.block((1.66, 0.03, 0.96), T.mat(rnd.choice(["#1c4f8f", "#174a73", "#24408a"]), 0.3, glow=0.6), loc=(x, 2.965, z), bevel=0.01)
            pts, y = [], z - 0.2
            for q in range(7):
                y = max(z - 0.36, min(z + 0.36, y + rnd.uniform(-0.18, 0.28)))
                pts.append((x - 0.70 + q * 0.233, 2.94, y))
            T.tube(pts, 0.016, T.mat(rnd.choice(["#59f0c2", "#ffd45c", "#7cc8ff"]), 0.4, glow=3.0))
    for x in (-2.9, 2.9):
        T.block((0.85, 0.8, 2.6), T.mat("#1b2036", 0.4, coat=0.3), loc=(x, 2.2, 1.3), bevel=0.04)
        for r in range(9):
            for q in range(4):
                if rnd.random() < 0.7:
                    T.ball(0.026, T.mat(rnd.choice(["#59f0c2", "#ff6b6b", "#ffd45c"]), 0.4, glow=4), loc=(x - 0.27 + q * 0.18, 1.79, 0.35 + r * 0.25), n=8)


def stage(mood, seed, colors):
    floor(T.planks("#a4632f", "#93562a"))
    red = T.mat("#b3202c", 0.75)
    for side in (-1, 1):   # curtains: rows of soft folds
        for k in range(8):
            T.lathe(T.smooth_profile([(0.24, 0.0), (0.20, 1.2), (0.17, 3.2), (0.19, 6.0)]), red, loc=(side * (1.35 + k * 0.36), 2.6 + 0.10 * (k % 2), 0), n=20)
    for k in range(-9, 10):
        T.ball((0.34, 0.22, 0.42), red, loc=(k * 0.5, 2.3, 5.1), n=20)
    T.block((18, 0.2, 7), T.mat("#3a1f55", 0.9), loc=(0, 3.6, 3.5), bevel=0)
    for k in range(-8, 9):
        T.ball(0.055, T.mat("#fff0bd", 0.4, glow=7), loc=(k * 0.45, -1.35, 0.03), n=12)
    la = bpy.data.lights.new("spot", "SPOT")
    la.energy, la.spot_size, la.spot_blend, la.color = 900, D(34), 0.35, T.lin("#fff1cf")[:3]
    ob = bpy.data.objects.new("spot", la)
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler = (0, -2.4, 6.6), (D(22), 0, 0)


def bank(mood, seed, colors):
    floor(tiles("#efe6d4", "#d8cbb2", 0.9))
    wall(T.mat("#d9cdb8", 0.7))
    steel, dark = T.mat("#a9b4c2", 0.25, metal=0.65, coat=0.4), T.mat("#6d7888", 0.35, metal=0.5)
    j = T.joint("vault", (0.95, 2.95, 1.85))
    for r, d, m in ((1.55, 0.22, dark), (1.38, 0.32, steel), (1.05, 0.38, dark), (0.98, 0.42, steel)):
        T.lathe([(r - 0.03, -d / 2), (r, -d / 2 + 0.03), (r, d / 2 - 0.03), (r - 0.03, d / 2)], m, j, n=64).rotation_euler = (D(90), 0, 0)
    for k in range(12):
        a = 2 * math.pi * k / 12
        T.ball(0.065, dark, j, (math.cos(a) * 1.21, -0.17, math.sin(a) * 1.21), n=14)
    wheel = T.joint("wheel", (0, -0.30, 0), j)
    for k in range(3):
        T.block((1.05, 0.07, 0.07), T.mat("#e8b93c", 0.25, metal=0.6), wheel, rot=(0, math.pi * k / 3, 0), bevel=0.02)
    T.ball((0.14, 0.10, 0.14), T.mat("#e8b93c", 0.25, metal=0.6), wheel, n=22)
    gold = T.mat("#f3bd38", 0.22, metal=0.65, coat=0.5)
    for k, (x, z) in enumerate(((-2.2, 0), (-1.75, 0), (-1.3, 0), (-1.98, 0.17), (-1.52, 0.17), (-1.75, 0.34))):
        T.block((0.42, 0.62, 0.16), gold, loc=(x, 2.35, z + 0.08), bevel=0.03)

    def update(t):
        wheel.rotation_euler = (0, 0.35 * t, 0)
    return update


def studio(mood, seed, colors):
    """A seamless coloured sweep, like a photo studio: numbers and things stand here."""
    c = T.mat(colors[0], 0.75)
    prof = [(-7.0, 0.0), (1.6, 0.0)] + [(1.6 + 1.9 * math.sin(D(a)), 1.9 - 1.9 * math.cos(D(a))) for a in range(10, 91, 10)] + [(3.5, 11.0)]
    v, f = [], []
    for y, z in prof:
        v += [(-13, y, z), (13, y, z)]
    for k in range(len(prof) - 1):
        f.append((2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2))
    T._add("sweep", v, f, c)
    return _backdrop(seed % 8, seed, colors)


def _backdrop(kind, seed, colors):
    """What makes the coloured sweep lively, always in tones of the same colour so that numbers stay readable. Returns update(t) or None."""
    rnd = random.Random(seed)
    light, dark, y = T.mat(T.shade(colors[0], 1.16), 0.75), T.mat(T.shade(colors[0], 0.86), 0.75), 3.30
    flat = (D(90), 0, 0)
    if kind == 0:                                   # rings around the middle
        j = T.joint("rings", (0, y, 2.3))
        for k in range(5):
            T.lathe([(0.9 + 1.0 * k, 0.0), (0.9 + 1.0 * k, 0.05), (1.4 + 1.0 * k, 0.05), (1.4 + 1.0 * k, 0.0), (0.9 + 1.0 * k, 0.0)], light, j, n=72).rotation_euler = flat
        return lambda t: setattr(j, "scale", (1 + 0.03 * math.sin(1.5 * t),) * 3)
    if kind == 1:                                   # sun rays that turn slowly
        j = T.joint("rays", (0, y + 0.10, 2.0))
        v, f = [], []
        for k in range(14):
            a, b, i = 2 * math.pi * k / 14, 2 * math.pi * (k + 0.5) / 14, len(v)
            v += [(0, 0, 0), (14 * math.cos(a), 0, 14 * math.sin(a)), (14 * math.cos(b), 0, 14 * math.sin(b))]
            f.append((i, i + 1, i + 2))
        T._add("rays", v, f, light, j, smooth=False)
        return lambda t: setattr(j, "rotation_euler", (0, 0.10 * t, 0))
    if kind == 2:                                   # big dots
        for r in range(8):
            for q in range(-6, 7):
                T.lathe([(0.001, 0.03), (0.30, 0.03), (0.30, 0.0)], light, loc=(q * 1.15 + 0.57 * (r % 2), y, 0.75 + r * 0.95), n=32).rotation_euler = flat
        return None
    if kind == 3:                                   # toys floating in the background
        j, out = [T.mat(c, 0.4, coat=0.4) for c in (colors[1 % len(colors)], "#ffffff", T.shade(colors[0], 1.3))], []
        for k in range(12):
            x, z, s, m = rnd.uniform(-4.4, 4.4), rnd.uniform(0.5, 6.0), rnd.uniform(0.14, 0.34), j[k % 3]
            if k % 3 == 0:
                o = T.ball(s, m, loc=(x, 2.4, z), n=26)
            elif k % 3 == 1:
                o = T.lathe([(s * 0.62, -s * 0.3), (s, -s * 0.3), (s, s * 0.3), (s * 0.62, s * 0.3), (s * 0.62, -s * 0.3)], m, loc=(x, 2.4, z), n=36)
            else:
                o = T.block((1.4 * s,) * 3, m, loc=(x, 2.4, z), bevel=0.05)
            out.append((o, z, rnd.uniform(0, 6), rnd.uniform(-0.6, 0.6)))

        def update(t):
            for o, z, ph, v in out:
                o.location.z = z + 0.14 * math.sin(1.1 * t + ph)
                o.rotation_euler = (0.5 + v * t, 0.4 + 0.7 * v * t, ph)
        return update
    if kind == 4:                                   # slanted stripes
        for k in range(-9, 10):
            T.block((0.62, 0.03, 16), light if k % 2 else dark, loc=(k * 1.24, y + 0.05, 5), rot=(0, D(28), 0), bevel=0)
        return None
    if kind == 5:                                   # an arch with steps, like a shop window
        for k, (r, m) in enumerate(((2.9, light), (2.35, dark), (1.8, light))):
            pts = [(r * math.cos(math.pi * q / 30), 1.6 + r * math.sin(math.pi * q / 30)) for q in range(31)]
            v = [(x, 3.05 - 0.05 * k, z) for x, z in pts] + [(-r, 3.05 - 0.05 * k, 0), (r, 3.05 - 0.05 * k, 0)]
            T._add("arch", v, [tuple(range(len(v)))], m, smooth=False)
        for q in (-1, 1):
            T.lathe([(0.55, 0), (0.55, 0.42), (0.50, 0.46), (0.001, 0.46)], light, loc=(q * 2.3, 2.0, 0), n=40)
            T.ball(0.30, T.mat(colors[1 % len(colors)], 0.35, coat=0.5), loc=(q * 2.3, 2.0, 0.76), n=30)
        return None
    if kind == 6:                                   # skyline of blocks
        for k in range(19):
            h = rnd.uniform(0.7, 3.4)
            T.block((0.62, 0.3, h), light if k % 2 else dark, loc=(-5.9 + k * 0.655, 3.0, h / 2), bevel=0.03)
        return None
    waves = []                                      # paper waves
    for k in range(4):
        v, f = [], []
        for q in range(61):
            x = -10 + q / 3
            v += [(x, 0, -8), (x, 0, 0.22 * math.sin(1.5 * x + k))]
            if q:
                f.append((2 * q - 2, 2 * q, 2 * q + 1, 2 * q - 1))
        waves.append((T._add("wave", v, f, T.mat(T.shade(colors[0], 0.84 + 0.10 * k), 0.75), loc=(0, 3.1 - 0.10 * (3 - k), 4.6 - 0.95 * (3 - k)), smooth=False), k))

    def update(t):
        for o, k in waves:
            o.location.x = 0.35 * math.sin(0.7 * t + k)
    return update


def court(mood, seed, colors):
    floor(T.planks("#9c6136", "#8c5530"))
    wood, dark = T.mat("#a9693a", 0.5), T.mat("#7c4826", 0.5)
    wall(T.mat("#c98a55", 0.6))
    for x in (-3.0, -1.5, 0, 1.5, 3.0):
        T.block((1.3, 0.08, 2.9), wood, loc=(x, 3.06, 1.75), bevel=0.04)
    for x in (-3.4, 3.4):
        T.lathe([(0.34, 0), (0.28, 0.2), (0.24, 3.8), (0.34, 4.1)], T.mat("#f4ecdc", 0.6), loc=(x, 2.7, 0))
    T.block((3.4, 0.8, 1.35), dark, loc=(0.6, 2.35, 0.67), bevel=0.05)
    T.block((3.6, 0.95, 0.10), wood, loc=(0.6, 2.32, 1.40), bevel=0.03)
    T.lathe([(0.42, -0.05), (0.45, 0.0), (0.42, 0.05)], T.mat("#f0c04a", 0.25, metal=0.6), loc=(0.6, 2.98, 2.7)).rotation_euler = (D(90), 0, 0)


def garage(mood, seed, colors):
    floor(T.mat("#b3aca2", 0.7))
    wall(T.mat("#e9dcc6", 0.8))
    for k in range(9):
        T.block((3.2, 0.10, 0.30), T.mat("#8fa6b8" if k % 2 else "#9db4c6", 0.5), loc=(-1.9, 3.04, 0.2 + k * 0.34), bevel=0.02)
    T.block((2.4, 0.7, 0.10), T.mat("#b9793f", 0.6), loc=(1.7, 2.55, 0.92), bevel=0.02)
    for x in (0.65, 2.75):
        T.block((0.12, 0.6, 0.88), T.mat("#8a5a30", 0.6), loc=(x, 2.55, 0.44), bevel=0.02)
    T.block((2.2, 0.05, 1.2), T.mat("#d3a56b", 0.7), loc=(1.7, 3.05, 2.05), bevel=0.02)
    tool = T.mat("#c8322b", 0.4)
    for k in range(5):
        T.block((0.06, 0.05, 0.55), tool if k % 2 else T.mat("#3f6fb0", 0.4), loc=(0.95 + k * 0.38, 3.0, 2.0), bevel=0.02)
        T.block((0.22, 0.06, 0.12), T.mat("#8b94a3", 0.3, metal=0.6), loc=(0.95 + k * 0.38, 3.0, 2.30), bevel=0.02)
    T.block((0.6, 0.45, 0.42), T.mat("#4bb36b", 0.4), loc=(1.35, 2.5, 1.18), bevel=0.03)
    lamp_hanging(0.9, 1.7, 3.5, "#f2b134")


def restaurant(mood, seed, colors):
    floor(tiles("#fff6e6", colors[0], 0.6))
    wall(T.mat(T.shade(colors[1], 1.45), 0.8))
    T.block((9, 0.9, 1.05), T.mat(colors[0], 0.5), loc=(0, 2.45, 0.52), bevel=0.05)
    T.block((9.1, 1.05, 0.10), T.mat("#fbf3e2", 0.35, coat=0.4), loc=(0, 2.42, 1.10), bevel=0.03)
    for x in (-2.6, -1.55, 1.75, 2.8):
        T.lathe([(0.17, 0), (0.05, 0.05), (0.045, 0.58)], T.mat("#aab3c0", 0.3, metal=0.5), loc=(x, 1.65, 0), n=22)
        T.lathe(T.smooth_profile([(0.20, 0.58), (0.25, 0.62), (0.25, 0.70), (0.18, 0.74)]), T.mat("#d8402f", 0.4), loc=(x, 1.65, 0), n=26)
    T.block((3.8, 0.08, 1.25), T.mat("#2c3b36", 0.7), loc=(-0.2, 3.05, 2.75), bevel=0.04)
    rnd = random.Random(seed)
    for r in range(4):
        for q, x in ((0, -1.75), (1, 0.15)):
            T.block((rnd.uniform(0.8, 1.3), 0.02, 0.06), T.mat("#f4efe0", 0.7), loc=(x + 0.55, 3.0, 3.12 - r * 0.25), bevel=0.01)
    for x in (-1.9, 0.6, 2.7):
        lamp_hanging(x, 2.0, 3.35, colors[0])


def home(mood, seed, colors):
    floor(T.planks("#d9a066", "#cf955a"))
    wall(T.mat(T.shade(colors[1], 1.5), 0.85))
    T.lathe([(1.7, 0), (1.72, 0.02), (1.65, 0.03)], T.mat(T.shade(colors[0], 1.3), 0.95), loc=(0, 0.6, 0), n=60)
    sofa = T.mat(colors[0], 0.8)
    T.block((2.5, 0.95, 0.45), sofa, loc=(-1.35, 2.35, 0.33), bevel=0.12)
    T.block((2.5, 0.35, 0.95), sofa, loc=(-1.35, 2.75, 0.70), bevel=0.14)
    for x in (-2.6, -0.1):
        T.block((0.32, 0.98, 0.70), sofa, loc=(x, 2.35, 0.42), bevel=0.12)
    T.ball((0.26, 0.12, 0.26), T.mat("#f2c230", 0.8), loc=(-0.65, 2.42, 0.78), rot=(-0.3, 0, 0))
    frame_picture(-2.0, 2.75, 3.06, 0.95, 0.75, "#7cc6a4")
    frame_picture(-0.8, 2.95, 3.06, 0.70, 0.95, "#ef8a7a")
    T.lathe([(0.20, 0), (0.05, 0.05), (0.035, 1.75)], T.mat("#3a3640", 0.4), loc=(2.0, 2.5, 0), n=22)
    T.lathe([(0.42, 1.72), (0.27, 2.25), (0.25, 2.25)], T.mat("#ffe9bd", 0.7, glow=1.6), loc=(2.0, 2.5, 0))
    plant(2.9, 2.6, 1.0)


def harbor(mood, seed, colors):
    floor(T.planks("#b98a58", "#a87a4a"), (18, 6), y=-0.6)
    for x in range(-8, 9, 2):
        T.lathe([(0.15, -0.6), (0.15, 0.62), (0.12, 0.66)], T.mat("#7c5534", 0.8), loc=(x + 0.3, 2.25, 0), n=20)
    T.tube([(-9, 2.25, 0.50), (0, 2.25, 0.42), (9, 2.25, 0.50)], 0.035, T.mat("#e9d6ae", 0.9))
    sea = T.mat("#2f86b8" if mood != "night" else "#1f3f7d", 0.12, coat=0.7)
    v, f, n = [], [], 60
    for a in range(n + 1):
        for b in range(n + 1):
            x, y = -26 + 52 * a / n, 2.4 + 24 * b / n
            v.append((x, y, -0.55 + 0.075 * math.sin(x * 1.7 + y * 0.6) + 0.06 * math.sin(y * 2.3 - x * 0.4)))
    for a in range(n):
        for b in range(n):
            k = a * (n + 1) + b
            f.append((k, k + n + 1, k + n + 2, k + 1))
    water = T._add("sea", v, f, sea)
    sky(mood, y=27)
    ships = []
    for x, y, s, c in ((-4.4, 13, 1.5, "#d8402f"), (4.2, 18, 2.0, "#3f6fb0")):
        j = T.joint("ship", (x, y, -0.3))
        j.scale = (s, s, s)
        T.block((3.2, 0.9, 0.75), T.mat(c, 0.5), j, (0, 0, 0.25), bevel=0.16)
        T.block((1.5, 0.7, 0.6), T.mat("#fbf7ee", 0.5), j, (0.2, 0, 0.9), bevel=0.06)
        T.lathe([(0.17, 0), (0.17, 0.75)], T.mat("#f2b134", 0.5), j, (0.35, 0, 1.15), n=24)
        ships.append(j)

    def update(t):
        water.location.x = 0.35 * math.sin(t * 0.7)
        for k, s in enumerate(ships):
            s.rotation_euler = (0, D(2.2) * math.sin(t * 1.1 + k * 2), 0)
            s.location.x += 0
    return update


def lab(mood, seed, colors):
    floor(tiles("#f3f7fa", "#dbe7ef", 0.8))
    wall(T.mat("#cfe6e4", 0.8))
    T.block((5.6, 0.85, 0.10), T.mat("#fbfbf8", 0.4), loc=(0.3, 2.45, 1.0), bevel=0.02)
    T.block((5.4, 0.75, 0.94), T.mat("#8fb7c9", 0.6), loc=(0.3, 2.5, 0.48), bevel=0.02)
    rnd = random.Random(seed)
    for k, x in enumerate((-2.0, -1.45, 1.35, 1.95, 2.5)):
        c = rnd.choice(["#4bb36b", "#9b5de5", "#f2b134", "#3f8efc", "#f15bb5"])
        s = rnd.uniform(0.8, 1.15)
        T.lathe(T.smooth_profile([(0.20 * s, 0), (0.24 * s, 0.06 * s), (0.19 * s, 0.24 * s)]), T.mat(c, 0.15, glow=0.35, coat=0.8), loc=(x, 2.35, 1.05), n=28)
        T.lathe(T.smooth_profile([(0.185 * s, 0.24 * s), (0.07 * s, 0.42 * s), (0.07 * s, 0.60 * s), (0.09 * s, 0.62 * s)]), T.mat("#e8f7ff", 0.1, coat=1.0), loc=(x, 2.35, 1.05), n=28)
    T.block((5.6, 0.45, 0.07), T.mat("#fbfbf8", 0.4), loc=(0.3, 2.9, 2.55), bevel=0.015)
    for k in range(10):
        c = rnd.choice(PASTEL)
        T.lathe([(0.12, 0), (0.13, 0.02), (0.13, 0.30), (0.09, 0.36)], T.mat(c, 0.3, coat=0.5), loc=(-2.2 + k * 0.55, 2.85, 2.59), n=20)


PLACES = {"office": office, "street": street, "city": city, "store": store, "factory": factory, "tech": tech, "stage": stage, "money": bank, "studio": studio,
          "court": court, "garage": garage, "restaurant": restaurant, "home": home, "harbor": harbor, "lab": lab}


def build(name, mood="day", seed=1, colors=("#3f8efc", "#f2b134"), festive=False):
    """Lights and place. Returns update(t) or None."""
    import kit
    import places
    kit.forget()
    kit.GLOW = {"night": 2.2, "crisis": 1.2, "warm": 0.8}.get(mood, 0.0)
    lights(mood)
    up = (PLACES.get(name) or places.PLACES2.get(name) or studio)(mood, seed, colors)
    if festive and name != "studio":
        import things
        things.thing("tree", 2.5, loc=(-1.75, 2.0, 0))
        bulbs = ["#ff5a4a", "#ffd23e", "#59d08a", "#5aa9ff"]
        for k in range(26):
            x = -4.4 + k * 0.35
            T.ball(0.055, T.mat(bulbs[k % 4], 0.4, glow=5), loc=(x, 2.2, 3.55 - 0.30 * abs(math.sin(k * math.pi / 6.5))), n=10)
    return up
