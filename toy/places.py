"""More places: whole buildings from the free kit (toy/kit.py) in our own light, and rooms made of our own blocks.

Like in sets.py the actor stands around (0, 0), the camera looks from -y; every builder gets (mood, seed, colors) and may return an
update(t). A place must be recognised in half a second: one big thing behind the actor, a clear colour of the ground, few small things."""
import math
import random

import bpy
import kit
import things as O
import toy as T
from sets import D, MOODS, PASTEL, bricks, floor, lamp_hanging, sky, tiles, town, wall

DARK = ("night", "crisis")


# ---------------------------------------------------------------- outside
def ground(color, rough=0.9, y=14):
    T.block((90, 60, 0.1), T.mat(color, rough), loc=(0, y, -0.05), bevel=0, name="ground")


def path(color="#e9dcc3", wide=2.6, y0=-5.0, y1=9.0):
    T.block((wide, y1 - y0, 0.02), T.mat(color, 0.85), loc=(0, (y0 + y1) / 2, 0.005), bevel=0)


def road(y=2.6, wide=2.2):
    T.block((90, wide, 0.02), T.mat("#5f6472", 0.85), loc=(0, y, 0.008), bevel=0)
    for k in range(-9, 10):
        T.block((0.8, 0.09, 0.004), T.mat("#fff3c9", 0.6), loc=(k * 1.7, y, 0.021), bevel=0)


def clouds(mood, seed, n=5, y=24, z=8.5):
    if mood in DARK:
        return None
    rnd, cs = random.Random(seed), []
    white = T.mat({"day": "#ffffff", "cold": "#eef4ff"}.get(mood, "#ffe9d6"), 0.9, glow=0.55)
    for k in range(n):
        s = rnd.uniform(3.2, 5.5)
        c = kit.put("old_cloud_big" if k % 2 else "old_cloud_small", (-11 + 22 * (k + 0.5) / n + rnd.uniform(-1, 1), y + rnd.uniform(-2, 1), z + rnd.uniform(-1.5, 3.2)), wide=s)
        c.data = c.data.copy()
        c.data.materials[0] = white
        cs.append((c, c.location.x, rnd.uniform(0.10, 0.22)))

    def update(t):
        for c, x, v in cs:
            c.location.x = x + v * t
    return update


def trees(seed, spots, kinds=("old_tree_single_a", "old_tree_single_b"), high=(1.5, 2.3)):
    rnd = random.Random(seed)
    for x, y in spots:
        kit.put(rnd.choice(kinds), (x, y, 0), high=rnd.uniform(*high), turn=rnd.uniform(0, 360))


def stars(n=90, y=25, seed=3):
    rnd, v, f = random.Random(seed), [], []
    for _ in range(n):
        x, z, r = rnd.uniform(-16, 16), rnd.uniform(2.5, 18), rnd.uniform(0.03, 0.08)
        i = len(v)
        v += [(x - r, y, z), (x, y, z - r), (x + r, y, z), (x, y, z + r)]
        f.append((i, i + 1, i + 2, i + 3))
    T._add("stars", v, f, T.mat("#fff6d8", 0.6, glow=5), smooth=False)


def _site(main, wide, y, soil="#8fcf6c", x=0.0, way="path", side="trees", turn=0.0):
    """One building behind the actor and what belongs around it."""
    def build(mood, seed, colors):
        rnd = random.Random(seed)
        ground(soil)
        sky(mood)
        if mood == "night":
            stars(seed=seed)
        if way == "path":
            path()
        elif way == "road":
            road()
        elif way == "yard":
            T.block((90, 7.6, 0.02), T.mat("#a9adb8", 0.85), loc=(0, 1.6, 0.004), bevel=0)
        kit.put(main, (x + rnd.uniform(-0.25, 0.25), y, 0), wide=wide, turn=turn + rnd.uniform(-7, 7))
        if side == "trees":
            trees(seed, [(-2.5, 4.3), (2.7, 4.7), (-4.4, 5.6), (4.6, 5.9), (-6.3, 9), (6.6, 9.5)])
        elif side == "lamps":
            for q in (-2.1, 2.2):
                kit.put("town_streetlight", (q, 3.9, 0), high=2.9, turn=0 if q < 0 else 180)
        elif side == "pines":
            trees(seed, [(-2.4, 4.4), (2.6, 4.9), (-4.2, 6), (4.4, 6.6)], ("pine", "old_trees_b_large"), (2.2, 3.4))
        return clouds(mood, seed)
    return build


def suburb(mood, seed, colors):
    rnd = random.Random(seed)
    ground("#8fcf6c")
    sky(mood)
    road()
    homes = ["house_a", "house_b", "house_c", "house_d", "house_e", "villa", "twins"]
    rnd.shuffle(homes)
    for k, x in enumerate((-7.6, -2.5, 2.6, 7.7)):
        kit.put(homes[k], (x, 7.4 + 0.4 * (k % 2), 0), wide=4.3, turn=rnd.uniform(-5, 5))
    for k in range(18):          # the white fence in front
        T.block((0.14, 0.05, 0.55), T.mat("#fffdf6", 0.6), loc=(-5.1 + k * 0.6, 4.35, 0.27), bevel=0.015)
    for z in (0.18, 0.40):
        T.block((10.8, 0.04, 0.07), T.mat("#fffdf6", 0.6), loc=(0, 4.40, z), bevel=0.01)
    car = kit.put(rnd.choice(["town_car_hatchback", "town_car_sedan", "town_car_stationwagon"]), (2.15, 2.75, 0.02), wide=0.95, turn=90)
    del car
    trees(seed, [(-2.9, 5.0), (3.4, 5.1)])
    return clouds(mood, seed)


def headquarters(mood, seed, colors):
    rnd = random.Random(seed)
    ground("#b8bcc8", 0.6)
    sky(mood)
    town(mood, 17, 21, 24, seed % 40)
    kit.put(rnd.choice(["office", "hotel", "techcenter"]), (rnd.choice((-1.2, 1.1)), 9.6, 0), wide=5.4, turn=rnd.uniform(-9, 9))
    kit.put("tower_a", (-6.4, 12, 0), high=9)
    kit.put("tower_b", (6.6, 12.5, 0), high=7.5)
    for x in (-2.3, 2.4):
        T.lathe([(0.45, 0), (0.52, 0.30), (0.46, 0.34)], T.mat("#f6f1e6", 0.6), loc=(x, 4.2, 0), n=36)
        trees(seed + int(x), [(x, 4.2)], high=(1.7, 2.0))
    for k, x in enumerate((-3.6, 3.7)):
        T.lathe([(0.05, 0), (0.03, 3.6)], T.mat("#dfe4ea", 0.3, metal=0.5), loc=(x, 5.4, 0), n=16)
        T.block((1.0, 0.03, 0.6), T.mat(colors[k % 2], 0.6), loc=(x + 0.52, 5.4, 3.2), bevel=0.01)
    return clouds(mood, seed)


def village(mood, seed, colors):
    """Two hundred years ago."""
    rnd = random.Random(seed)
    ground("#9ccb68")
    sky(mood)
    path("#d8bd8c", 2.2)
    houses = ["old_home_a_blue", "old_home_b_red", "old_home_a_yellow", "old_home_b_green", "old_tavern_red", "old_blacksmith_blue", "old_market_red"]
    rnd.shuffle(houses)
    for k, (x, y, h) in enumerate(((-2.9, 5.6, 2.7), (3.0, 5.9, 2.8), (-5.6, 8.0, 3.2), (5.8, 8.3, 3.2))):
        kit.put(houses[k], (x, y, 0), high=h, turn=rnd.uniform(-20, 20))
    kit.put("old_church_blue", (0.9, 11.5, 0), high=6.2, turn=8)
    kit.put("old_windmill_yellow", (-4.3, 14, 0), high=5.6, turn=-15)
    kit.put("old_hills_a_trees", (7.5, 17, 0), wide=8)
    for n, x, y, w in (("old_barrel", -1.75, 3.1, 0.55), ("old_crate_a_big", 1.95, 3.2, 0.62), ("old_wheelbarrow", 2.75, 3.4, 1.0), ("old_sack", -2.35, 3.0, 0.5)):
        kit.put(n, (x, y, 0), wide=w, turn=rnd.uniform(0, 90))
    return clouds(mood, seed)


def castle(mood, seed, colors):
    ground("#86bf62")
    sky(mood)
    path("#d8bd8c", 2.4, -5, 10)
    kit.put("old_castle_blue", (0.5, 12.5, 0), wide=7.4, turn=6)
    kit.put("old_mountain_b_grass", (-9, 20, 0), wide=10)
    kit.put("old_mountain_c", (9, 21, 0), wide=11)
    trees(seed, [(-2.6, 5), (2.9, 5.3), (-4.5, 7), (4.8, 7.6)], ("old_trees_a_large", "old_trees_b_large"), (1.6, 2.4))
    for x in (-1.9, 2.0):
        kit.put("old_flag_red", (x, 3.6, 0), high=1.9)
    return clouds(mood, seed)


def mountains(mood, seed, colors):
    ground("#8ccb6a")
    sky(mood)
    rnd = random.Random(seed)
    for x, y, h, r in ((-5.2, 18, 7.0, 5.2), (3.4, 20, 9.2, 6.4), (10.5, 19, 7.4, 5.4), (-12, 17, 6.0, 5.0), (-1.4, 16, 4.6, 3.8)):
        rock = T.mat(rnd.choice(["#8a9bc0", "#7f8fb6", "#97a6c8"]), 0.9)
        a = rnd.uniform(0, 1)
        for prof, m in (([(r, 0), (r * 0.62, h * 0.40), (r * 0.30, h * 0.72), (0.02, h)], rock), ([(r * 0.335, h * 0.70), (r * 0.17, h * 0.86), (0.03, h * 1.015)], T.mat("#ffffff", 0.8))):
            T.lathe(prof, m, loc=(x, y, -0.2), n=9).rotation_euler = (0, 0, a)
    kit.put("old_hills_c", (5.5, 10.5, -0.2), wide=6)
    trees(seed, [(-2.4, 4.4), (2.7, 4.8), (-3.9, 6.5), (4.3, 6.6), (-5.6, 8.8), (1.9, 9.2)], ("old_trees_b_large", "old_tree_single_b", "old_trees_a_large"), (1.7, 2.7))
    return clouds(mood, seed)


def forest(mood, seed, colors):
    rnd = random.Random(seed)
    ground("#5f9e4c")
    sky(mood)
    path("#b98f5e", 1.9)
    for k in range(26):
        side = -1 if k % 2 else 1
        y = 3.6 + (k // 2) * 0.95
        kit.put(rnd.choice(["pine", "old_tree_single_a", "old_tree_single_b", "old_trees_b_large"]), (side * rnd.uniform(1.7, 2.6 + y * 0.42), y, 0), high=rnd.uniform(2.6, 4.8), turn=rnd.uniform(0, 360))
    kit.put("old_rock_single_c", (-1.9, 2.6, 0), wide=0.8)
    kit.put("old_resource_lumber", (2.1, 2.7, 0), wide=1.0, turn=30)


def camp(mood, seed, colors):
    forest(mood, seed, colors)
    kit.put("old_tent", (-1.75, 3.0, 0), wide=1.9, turn=25)
    logs = T.mat("#7b4a2a", 0.8)
    for k in range(3):
        T.capsule(0.62, 0.06, 0.06, logs, loc=(1.75 + 0.2 * math.cos(k * 2.1), 2.2 + 0.2 * math.sin(k * 2.1), 0.12)).rotation_euler = (D(80), 0, k * 2.1)
    fire = [T.ball((0.15 - 0.035 * k, 0.15 - 0.035 * k, 0.24 - 0.03 * k), T.mat(("#ff7a2a", "#ffb52e", "#fff0a0")[k], 0.5, glow=(3, 5, 8)[k]), loc=(1.75, 2.2, 0.26 + 0.05 * k), n=18) for k in range(3)]

    def update(t):
        for k, f in enumerate(fire):
            f.scale.z = f.scale.x * (1.5 + 0.25 * math.sin(9 * t + k) + 0.12 * math.sin(17 * t + 2 * k))
    return update


def _water(z, y0, color="#2f9ac8", deep=24, wide=60):
    v, f, n = [], [], 56
    for a in range(n + 1):
        for b in range(n + 1):
            x, y = -wide / 2 + wide * a / n, y0 + deep * b / n
            v.append((x, y, z + 0.06 * math.sin(x * 1.5 + y * 0.7) + 0.05 * math.sin(y * 2.1 - x * 0.5)))
    for a in range(n):
        for b in range(n):
            k = a * (n + 1) + b
            f.append((k, k + n + 1, k + n + 2, k + 1))
    return T._add("sea", v, f, T.mat(color, 0.10, coat=0.8))


def beach(mood, seed, colors):
    ground("#f3d9a0", 0.95, y=-23.2)
    water = _water(-0.10, 6.2)
    sky(mood)
    kit.put("palm", (-1.95, 3.7, 0), high=4.3, turn=20)
    kit.put("palm", (3.0, 4.8, 0), high=4.8, turn=200)
    pole, c = T.joint("umbrella", (2.05, 2.7, 0), None), colors[0]
    T.lathe([(0.035, 0), (0.03, 2.0)], T.mat("#fff8ea", 0.5), pole, n=16)
    for k in range(10):
        a0, a1 = 2 * math.pi * k / 10, 2 * math.pi * (k + 1) / 10
        T._add("cloth", [(0, 0, 2.12), (1.0 * math.cos(a0), 1.0 * math.sin(a0), 1.72), (1.0 * math.cos(a1), 1.0 * math.sin(a1), 1.72)], [(0, 1, 2)], T.mat("#fffaf0" if k % 2 else c, 0.7), pole, smooth=False)
    pole.rotation_euler = (D(-8), D(10), 0)
    T.block((0.8, 1.5, 0.05), T.mat(colors[1], 0.9), loc=(1.6, 2.2, 0.03), rot=(0, 0, D(-18)), bevel=0.02)
    boat = kit.put("boat", (-5.5, 13, -0.15), wide=2.6, turn=70)
    up = clouds(mood, seed)

    def update(t):
        water.location.x = 0.4 * math.sin(0.6 * t)
        boat.rotation_euler.y = D(3) * math.sin(1.2 * t)
        if up:
            up(t)
    return update


def desert(mood, seed, colors):
    rnd = random.Random(seed)
    ground("#eebf74", 0.95)
    sky("gold" if mood == "day" else mood)
    sand = T.mat("#e8b364", 0.95)
    for x, y, r in ((-9, 17, 6.5), (7, 19, 8), (0, 23, 9)):
        T.ball((r, r * 0.6, r * 0.26), sand, loc=(x, y, -0.3), n=40)
    rock = T.mat("#c9743f", 0.9)
    for x, y, h, w in ((-5.0, 12, 4.2, 2.4), (5.6, 13.5, 5.4, 3.0), (8.6, 14.5, 3.4, 2.2)):
        T.lathe([(w * 0.62, 0), (w * 0.55, h * 0.5), (w * 0.50, h * 0.86), (w * 0.44, h)], rock, loc=(x, y, 0), n=9)
    green = T.mat("#4f9b57", 0.7)
    for x, y, s in ((-2.0, 3.4, 1.0), (2.5, 4.6, 1.35), (-4.0, 6.5, 1.1)):
        j = T.joint("cactus", (x, y, 0))
        j.scale = (s, s, s)
        T.capsule(1.5, 0.19, 0.19, green, j, (0, 0, 1.6))
        for q, h in ((-1, 0.75), (1, 1.0)):
            T.capsule(0.36, 0.10, 0.10, green, j, (0, 0, h)).rotation_euler = (0, D(-90 * q), 0)
            T.capsule(0.42, 0.10, 0.10, green, j, (q * 0.36, 0, h + 0.44))
    for _ in range(8):
        T.ball(rnd.uniform(0.06, 0.16), rock, loc=(rnd.uniform(-3, 3), rnd.uniform(2.4, 5), 0.03), n=10)


def snow(mood, seed, colors):
    rnd = random.Random(seed)
    ground("#f3f8ff", 0.8)
    sky("cold" if mood == "day" else mood)
    white = T.mat("#ffffff", 0.8)
    for x, y, r in ((-8, 15, 6), (7, 17, 8), (0, 21, 8)):
        T.ball((r, r * 0.6, r * 0.30), white, loc=(x, y, -0.3), n=40)
    for x, y, h in ((-2.3, 4.2, 2.6), (2.7, 4.8, 3.0), (-4.1, 6.4, 3.3), (4.6, 7.0, 3.4), (-6, 9.5, 4), (6.6, 10, 4)):
        T.lathe([(0.10, 0), (0.10, 0.5)], T.mat("#7b4a2a", 0.8), loc=(x, y, 0), n=14)
        for k in range(3):
            r = h * (0.30 - 0.07 * k)
            T.lathe([(r, 0), (r * 0.94, 0.04), (0.02, h * 0.36)], T.mat("#3f8f6a", 0.8), loc=(x, y, h * (0.16 + 0.22 * k)), n=20)
            T.lathe([(r * 0.70, 0.0), (0.02, h * 0.27)], white, loc=(x, y - 0.01, h * (0.16 + 0.22 * k) + h * 0.105), n=20)
    kit.put("house_e", (0.8, 10.5, 0), wide=4.8, turn=10)
    flakes = [(T.ball(rnd.uniform(0.018, 0.035), white, loc=(0, 0, -9), n=8), rnd.uniform(-2.6, 2.6), rnd.uniform(-1.4, 5.0), rnd.uniform(0, 5), rnd.uniform(0.5, 0.9), rnd.uniform(0, 6)) for _ in range(90)]

    def update(t):
        for b, x, y, z, v, ph in flakes:
            b.location = (x + 0.18 * math.sin(1.3 * t + ph), y, 4.8 - (z + v * t) % 5.0)
    return update


def moon(mood, seed, colors):
    rnd = random.Random(seed)
    ground("#b9bcc8", 0.95)
    T.block((70, 0.1, 44), T.mat("#0d1030", 1.0), loc=(0, 26, 10), bevel=0, name="space")
    stars(150, 25.5, seed)
    grey, rim = T.mat("#a3a7b6", 0.95), T.mat("#c9ccd6", 0.95)
    for x, y, r in ((-2.4, 3.6, 0.8), (3.2, 5.0, 1.1), (-4.5, 8.5, 1.6), (1.4, 9.5, 1.2), (0.2, 14, 2.2)):
        T.lathe([(r * 0.7, 0.012), (r, 0.10), (r * 1.25, 0.0)], rim, loc=(x, y, 0), n=30)
        T.lathe([(0.001, 0.02), (r * 0.72, 0.016)], grey, loc=(x, y, 0), n=30)
    earth = T.joint("earth", (4.2, 24, 11.5))
    T.ball(2.4, T.mat("#3f8fe0", 0.4, coat=0.5, glow=0.25), earth, n=48)
    for _ in range(7):
        a, b = rnd.uniform(-1.0, 1.0), rnd.uniform(-1.1, 1.1)
        T.ball((0.75, 0.25, 0.5), T.mat("#59b368", 0.7, glow=0.2), earth, (2.2 * math.sin(a) * math.cos(b), -2.2 * math.cos(a) * math.cos(b), 2.2 * math.sin(b)), rot=(0, rnd.uniform(-1, 1), a), n=20)
    kit.put("space_lander_a", (-2.6, 5.6, 0), high=2.7, turn=20)
    kit.put("space_basemodule_b", (3.4, 9.5, 0), wide=3.4, turn=-20)
    kit.put("space_spacetruck", (2.3, 4.2, 0), wide=1.1, turn=60)
    for x, y in ((-5.5, 11), (6.5, 12.5), (-1.6, 12)):
        T.ball((rnd.uniform(1.2, 2.2), 1.0, rnd.uniform(0.8, 1.6)), grey, loc=(x, y, 0), n=14)

    def update(t):
        earth.rotation_euler = (0, 0, 0.12 * t)
    return update


def graveyard(mood, seed, colors):
    rnd = random.Random(seed)
    ground("#6d7f5a")
    sky("night" if mood == "day" else mood)
    stars(60, 25, seed)
    path("#8b8577", 1.8)
    kit.put("dark_crypt", (0.9, 9.8, 0), wide=3.6, turn=-8)
    kit.put("dark_tree_dead_large", (-3.0, 5.6, 0), high=4.2)
    kit.put("dark_tree_dead_medium", (3.6, 6.8, 0), high=3.6, turn=100)
    for k, (x, y) in enumerate(((-1.7, 3.2), (1.75, 3.0), (2.8, 4.2), (-2.9, 4.4), (-1.6, 5.6), (1.9, 6.2))):
        kit.put(("dark_gravestone", "dark_grave_a", "dark_gravemarker_a")[k % 3], (x, y, 0), wide=0.8, turn=rnd.uniform(-12, 12))
    for x in (-4.6, 4.7):
        kit.put("dark_post_lantern", (x, 5, 0), high=2.4)
    T.ball(1.1, T.mat("#fff4d2", 0.9, glow=2.2), loc=(-4.6, 24, 11.5), n=36)


def harvest(mood, seed, colors):
    """A farm: barn, silos, a field in rows."""
    ground("#8fcb62")
    sky(mood)
    for k in range(14):
        T.block((0.34, 5.2, 0.10), T.mat("#8a5a34", 0.95), loc=(-6.4 + k * 0.98, 5.4, 0.02), bevel=0.04)
        for q in range(7):
            T.ball((0.13, 0.13, 0.17), T.mat("#4fa04a" if k % 3 else "#e8b93c", 0.8), loc=(-6.4 + k * 0.98, 3.3 + q * 0.7, 0.16), n=10)
    kit.put("farm", (2.6, 12.5, 0), wide=7.5, turn=-6)
    kit.put("silos", (-4.6, 13.5, 0), wide=6.5, turn=8)
    kit.put("old_windmill_yellow", (6.8, 17, 0), high=6)
    return clouds(mood, seed)


def stadium(mood, seed, colors):
    """On the pitch: stands full of people on the far side, floodlights."""
    rnd = random.Random(seed)
    for k in range(-7, 8):
        T.block((3.2, 14, 0.1), T.mat("#54b04c" if k % 2 else "#63c058", 0.95), loc=(k * 3.2, 3.0, -0.05), bevel=0)
    line = T.mat("#ffffff", 0.7)
    T.block((60, 0.10, 0.012), line, loc=(0, 4.6, 0.004), bevel=0)
    T.lathe([(1.9, 0.0), (1.9, 0.012), (2.0, 0.012), (2.0, 0.0), (1.9, 0.0)], line, loc=(0, 0.6, 0), n=60)
    sky(mood)
    T.block((40, 0.25, 0.9), T.mat(colors[0], 0.6), loc=(0, 9.0, 0.45), bevel=0.02)
    for k in range(-6, 7):
        T.block((2.6, 0.05, 0.62), T.mat(PASTEL[(k + seed) % 8] if k % 2 else "#ffffff", 0.6), loc=(k * 2.9, 8.86, 0.46), bevel=0.02)
    groups = {}
    for r in range(9):
        T.block((40, 0.7, 0.5 + 0.44 * r), T.mat("#c9ced8", 0.8), loc=(0, 9.5 + 0.7 * r, 0.6 + 0.22 * r), bevel=0)
        for q in range(46):
            x, z = -11.5 + q * 0.5 + 0.25 * (r % 2) + rnd.uniform(-0.05, 0.05), 1.05 + 0.44 * r
            groups.setdefault((rnd.randrange(8), rnd.randrange(3)), []).append((x, 9.35 + 0.7 * r, z))
    men = []
    for (c, wave), spots in groups.items():
        body, head = _many(spots, 0.17, 0.26, (0, 0, 0.18), T.mat(PASTEL[c], 0.8)), _many(spots, 0.12, 0.13, (0, 0, 0.50), T.mat(("#f2c9a4", "#c98f66", "#7b4f35")[wave], 0.7))
        men.append((body, head, wave + c * 0.7))
    for x in (-7.5, 7.5):
        T.lathe([(0.12, 0), (0.09, 9)], T.mat("#8b94a3", 0.4), loc=(x, 17, 0), n=14)
        T.block((2.4, 0.3, 1.3), T.mat("#fffbe8", 0.4, glow=4 if mood != "day" else 1.2), loc=(x, 16.8, 9.4), rot=(D(18), 0, 0), bevel=0.05)

    def update(t):
        for b, h, ph in men:
            b.location.z = h.location.z = 0.07 * abs(math.sin(3.1 * t + ph))
    return update


def _many(spots, r, hz, off, material):
    """The same little ball at many places as one mesh (thousands of single objects would cost more than the picture)."""
    v, f, n, m = [], [], 8, 5
    for x, y, z in spots:
        b = len(v)
        for a in range(m + 1):
            th = math.pi * a / m
            for k in range(n):
                ph = 2 * math.pi * k / n
                v.append((x + off[0] + r * math.sin(th) * math.cos(ph), y + off[1] + r * math.sin(th) * math.sin(ph), z + off[2] + hz * math.cos(th)))
        for a in range(m):
            for k in range(n):
                f.append((b + a * n + k, b + (a + 1) * n + k, b + (a + 1) * n + (k + 1) % n, b + a * n + (k + 1) % n))
    return T._add("crowd", v, f, material)


def fair(mood, seed, colors):
    ground("#e9cf9c")
    sky(mood)
    if mood == "night":
        stars(seed=seed)
    path("#f6e6c2", 3.0)
    kit.put("fair", (2.4, 13.5, 0), wide=11, turn=-10)
    wheel, hub = T.joint("wheel", (-3.0, 10.5, 3.9)), T.mat("#fffaf0", 0.5)
    for y in (-0.35, 0.35):
        T.tube([(2.9 * math.cos(2 * math.pi * k / 40), y, 2.9 * math.sin(2 * math.pi * k / 40)) for k in range(41)], 0.07, T.mat(colors[0], 0.4), wheel)
    seats = []
    for k in range(10):
        a = 2 * math.pi * k / 10
        T.tube([(0, 0, 0), (2.9 * math.cos(a), 0, 2.9 * math.sin(a))], 0.05, hub, wheel)
        T.ball(0.09, T.mat("#ffe9a8", 0.4, glow=4), wheel, (2.98 * math.cos(a + 0.3), -0.4, 2.98 * math.sin(a + 0.3)), n=10)
        seats.append((T.block((0.72, 0.6, 0.62), T.mat(PASTEL[k % 8], 0.5), loc=(0, 0, 0), bevel=0.12), a))
    for q in (-1, 1):
        T.tube([(-3.0, 10.9, 3.9), (-3.0 + 1.6 * q, 10.9, 0)], 0.11, hub)
    for k in range(-3, 4):
        if k:
            T.lathe([(0.03, 0), (0.03, 3.0)], T.mat("#fffaf0", 0.5), loc=(k * 1.35, 4.6, 0), n=12)
            T._add("flag", [(k * 1.35, 4.6, 2.95), (k * 1.35 + 0.65, 4.6, 2.72), (k * 1.35, 4.6, 2.5)], [(0, 1, 2)], T.mat(PASTEL[k % 8], 0.7), smooth=False)
    up = clouds(mood, seed, 4)

    def update(t):
        r = 0.16 * t
        wheel.rotation_euler = (0, -r, 0)
        for s, a in seats:
            s.location = (-3.0 + 2.9 * math.cos(a + r), 10.5, 3.9 + 2.9 * math.sin(a + r) - 0.35)
        if up:
            up(t)
    return update


def ship(mood, seed, colors):
    """On the deck of a ship: planks, railing, funnels, the sea all around."""
    floor(T.planks("#c99a62", "#b98a54"), (12, 8), y=0.2)
    white = T.mat("#fffdf6", 0.4, coat=0.3)
    for z in (0.45, 0.85):
        T.tube([(-6, 3.4, z), (6, 3.4, z)], 0.035, white)
    for x in range(-6, 7):
        T.lathe([(0.04, 0), (0.035, 0.9)], white, loc=(x * 0.95, 3.4, 0), n=12)
    T.block((3.6, 1.6, 1.7), white, loc=(-3.7, 5.4, 0.6), bevel=0.05)
    water = _water(-1.6, 3.6, "#2f7fb8" if mood not in DARK else "#1d3a70")
    sky(mood)
    for x in (-2.7, 0.9, 4.4):
        T.lathe([(0.62, -1.5), (0.55, 3.4)], T.mat("#e8953a", 0.5), loc=(x, 6.6, 0), n=36)
        T.lathe([(0.565, 0), (0.55, 0.75)], T.mat("#2b2b33", 0.5), loc=(x, 6.6, 3.4), n=36)
    ring = T.lathe([(0.36, -0.07), (0.46, -0.07), (0.50, 0.0), (0.46, 0.07), (0.36, 0.07), (0.32, 0.0), (0.36, -0.07)], T.mat("#e4483a", 0.5), loc=(2.0, 3.28, 0.62), n=40)
    ring.rotation_euler = (D(90), 0, 0)
    up = clouds(mood, seed, 4, 23, 6)

    def update(t):
        water.location.z = 0.10 * math.sin(0.9 * t)
        water.location.x = -0.5 * t
        if up:
            up(t)
    return update


# ---------------------------------------------------------------- inside
def boardroom(mood, seed, colors):
    rnd = random.Random(seed)
    floor(T.mat(T.shade(colors[0], 0.62), 0.9))
    wall(T.mat("#e9e2d6", 0.8))
    wood = T.mat("#7b4a2e", 0.3, coat=0.6)
    for x in range(-7, 8):
        T.block((1.1, 0.06, 1.3), T.mat("#8a5636", 0.45, coat=0.3), loc=(x * 1.2, 3.07, 0.78), bevel=0.03)
    T.block((4.9, 1.15, 0.10), wood, loc=(0.0, 2.1, 0.86), bevel=0.05)
    for x in (-1.9, 1.9):
        T.block((0.35, 0.7, 0.82), wood, loc=(x, 2.1, 0.41), bevel=0.04)
    seat = T.mat("#2d3348", 0.6)
    for x in (-2.0, -1.25, 1.25, 2.0):
        T.block((0.52, 0.12, 0.72), seat, loc=(x, 2.82, 1.18), bevel=0.10)
    for x in (-1.6, 1.55):
        T.block((0.34, 0.26, 0.015), T.mat("#ffffff", 0.7), loc=(x, 1.85, 0.92), rot=(0, 0, D(8)), bevel=0)
        T.lathe([(0.05, 0), (0.06, 0.14), (0.05, 0.14)], T.mat("#bfe3ff", 0.1, coat=1.0), loc=(x + 0.35, 1.9, 0.91), n=20)
    T.block((3.3, 0.08, 1.75), T.mat("#1d2438", 0.4), loc=(0.35, 3.05, 3.0), bevel=0.04)
    T.block((3.1, 0.03, 1.56), T.mat("#f7fbff", 0.5, glow=0.5), loc=(0.35, 3.0, 3.0), bevel=0.01)
    h, up = 0.35, rnd.random() < 0.6
    for k in range(6):
        h = max(0.15, h + rnd.uniform(0.02, 0.24) * (1 if up else -0.4))
        T.block((0.30, 0.03, h), T.mat(PASTEL[k % 8], 0.5, glow=0.2), loc=(-0.85 + k * 0.48, 2.97, 2.35 + h / 2), bevel=0.01)
    lamp_hanging(-1.3, 1.9, 3.9, "#2d3348")
    lamp_hanging(1.9, 1.9, 3.9, "#2d3348")


def warehouse(mood, seed, colors):
    rnd = random.Random(seed)
    floor(T.mat("#aab0b8", 0.5, coat=0.2))
    wall(T.mat("#8fa2b5", 0.7), y=6.5, h=9)
    blue, orange = T.mat("#2f5fa8", 0.5), T.mat("#ef7d32", 0.5)
    card = [T.mat(c, 0.75) for c in ("#d9a066", "#c98f55", "#e6b57c")]
    tape = T.mat("#f3e2b8", 0.6)
    for y0, xs in ((3.3, (-3.4, -1.15, 1.15, 3.4)), (5.6, (-3.4, -1.15, 1.15, 3.4))):
        for x in xs[:-1]:
            for q in (0.0, 2.25):
                T.block((0.10, 0.9, 5.6), blue, loc=(x + q, y0, 2.8), bevel=0.015)
        for z in (0.12, 1.45, 2.78, 4.11):
            T.block((6.9, 0.9, 0.12), orange, loc=(0, y0, z), bevel=0.02)
            x = -3.25
            while x < 3.0:
                w, h = rnd.uniform(0.45, 0.85), rnd.uniform(0.45, 0.95)
                if rnd.random() < 0.88:
                    T.block((w, 0.7, h), rnd.choice(card), loc=(x + w / 2, y0 - 0.05, z + 0.06 + h / 2), bevel=0.02)
                    T.block((0.09, 0.71, h + 0.005), tape, loc=(x + w / 2, y0 - 0.05, z + 0.06 + h / 2), bevel=0)
                x += w + 0.06
    T.block((18, 0.14, 0.01), T.mat("#f2c230", 0.6), loc=(0, 2.5, 0.004), bevel=0)
    kit.put("old_pallet", (-1.9, 2.0, 0), wide=1.1, turn=8)
    for k, (x, z) in enumerate(((-2.15, 0.16), (-1.62, 0.16), (-1.9, 0.66))):
        T.block((0.5, 0.5, 0.48), card[k], loc=(x, 2.0, z + 0.24), rot=(0, 0, D(6 * k)), bevel=0.02)


def classroom(mood, seed, colors):
    rnd = random.Random(seed)
    floor(T.planks("#dba874", "#cf9a62"))
    wall(T.mat("#f7e7b8", 0.85))
    T.block((4.6, 0.10, 2.1), T.mat("#b9793f", 0.5), loc=(0.1, 3.05, 2.35), bevel=0.04)
    T.block((4.4, 0.04, 1.9), T.mat("#2f6b55", 0.85), loc=(0.1, 2.99, 2.35), bevel=0.01)
    chalk = T.mat("#f4f7ef", 0.9)
    for r in range(4):
        T.block((rnd.uniform(0.7, 1.4), 0.01, 0.035), chalk, loc=(-1.25, 2.965, 2.95 - 0.25 * r), bevel=0)
    pts = [(0.75, 2.965, 1.85), (1.0, 2.965, 2.1), (1.25, 2.965, 2.05), (1.55, 2.965, 2.5), (1.9, 2.965, 2.9)]
    T.tube(pts, 0.02, chalk)
    T.tube([(0.65, 2.965, 3.0), (0.65, 2.965, 1.75), (2.05, 2.965, 1.75)], 0.015, chalk)
    T.block((4.4, 0.14, 0.05), T.mat("#b9793f", 0.5), loc=(0.1, 2.95, 1.33), bevel=0.01)
    for x in (-2.35, 2.45):
        T.block((1.1, 0.6, 0.07), T.mat("#d9a066", 0.5), loc=(x, 1.95, 0.72), bevel=0.02)
        for q in (-0.45, 0.45):
            T.block((0.06, 0.5, 0.7), T.mat("#6d7888", 0.4, metal=0.3), loc=(x + q, 1.95, 0.35), bevel=0.01)
        for k in range(3):
            T.block((0.34, 0.24, 0.06), T.mat(PASTEL[(k * 3 + seed) % 8], 0.6), loc=(x - 0.2, 1.95, 0.79 + 0.065 * k), rot=(0, 0, D(6 * k)), bevel=0.012)
    globe = T.joint("globe", (2.65, 1.9, 1.05))
    T.lathe([(0.15, -0.29), (0.03, -0.25), (0.03, -0.20)], T.mat("#e8b93c", 0.3, metal=0.5), loc=(2.65, 1.9, 1.05), n=24)
    T.ball(0.22, T.mat("#4aa0e6", 0.3, coat=0.6), globe, n=30)
    for a, b in ((0.3, 0.4), (1.5, -0.2), (3.0, 0.5), (4.2, -0.4), (5.2, 0.1)):
        T.ball((0.11, 0.05, 0.08), T.mat("#59b368", 0.6), globe, (0.185 * math.sin(a) * math.cos(b), -0.185 * math.cos(a) * math.cos(b), 0.185 * math.sin(b)), rot=(0, 0, a), n=14)
    T.lathe([(0.34, -0.04), (0.36, 0), (0.34, 0.04)], T.mat("#ffffff", 0.4), loc=(-2.75, 3.0, 3.6), n=40).rotation_euler = (D(90), 0, 0)
    T.block((0.03, 0.02, 0.24), T.mat("#2d2a33", 0.5), loc=(-2.75, 2.92, 3.70), bevel=0)
    T.block((0.17, 0.02, 0.03), T.mat("#2d2a33", 0.5), loc=(-2.68, 2.92, 3.60), bevel=0)

    def update(t):
        globe.rotation_euler = (0, 0, 0.8 * t)
    return update


def library(mood, seed, colors):
    rnd = random.Random(seed)
    floor(T.planks("#8c5a34", "#7d4e2c"))
    wall(T.mat("#6d4128", 0.6))
    wood = T.mat("#7c4a2a", 0.45, coat=0.3)
    mats = [T.mat(c, 0.6) for c in ("#a63a3a", "#2f5f8f", "#3f7f5b", "#c9973a", "#6a4a8c", "#d9cbb0", "#2f4858", "#b5603f")]
    piles = {k: ([], []) for k in range(8)}
    for bay in (-3.9, -1.3, 1.3, 3.9):
        for q in (-1.27, 1.27):
            T.block((0.09, 0.5, 6.2), wood, loc=(bay + q, 2.95, 3.1), bevel=0.015)
        for sh in range(9):
            z = 0.10 + sh * 0.66
            T.block((2.5, 0.5, 0.06), wood, loc=(bay, 2.95, z), bevel=0.01)
            x = bay - 1.2
            while x < bay + 1.12:
                w, h = rnd.uniform(0.05, 0.11), rnd.uniform(0.36, 0.54)
                v, f = piles[rnd.randrange(8)]
                i = len(v)
                y0, y1, z0, z1 = 2.72, 3.1, z + 0.03, z + 0.03 + h
                v += [(x, y0, z0), (x + w, y0, z0), (x + w, y0, z1), (x, y0, z1), (x, y1, z0), (x + w, y1, z0), (x + w, y1, z1), (x, y1, z1)]
                f += [(i, i + 1, i + 2, i + 3), (i + 1, i + 5, i + 6, i + 2), (i + 4, i, i + 3, i + 7), (i + 3, i + 2, i + 6, i + 7)]
                x += w + 0.008 + (rnd.uniform(0.1, 0.3) if rnd.random() < 0.06 else 0)
    for k, (v, f) in piles.items():
        T._add("books", v, f, mats[k], smooth=False)
    kit.put("old_ladder", (-1.45, 2.5, 0), high=3.6)
    T.block((1.3, 0.7, 0.08), wood, loc=(2.1, 1.9, 0.78), bevel=0.03)
    for q in (-0.5, 0.5):
        T.block((0.08, 0.5, 0.76), wood, loc=(2.1 + q, 1.9, 0.38), bevel=0.015)
    kit.put("room_book_set", (1.9, 1.85, 0.82), wide=0.5)
    T.lathe([(0.10, 0), (0.02, 0.04), (0.02, 0.34)], T.mat("#e8b93c", 0.3, metal=0.6), loc=(2.45, 1.9, 0.82), n=20)
    T.ball((0.18, 0.10, 0.08), T.mat("#3f9b6a", 0.3, glow=1.4, coat=0.6), loc=(2.45, 1.85, 1.18), n=22)
    T.lathe([(1.6, 0), (1.62, 0.015), (1.56, 0.02)], T.mat("#a63a3a", 0.95), loc=(0, 0.6, 0), n=60)


def kitchen(mood, seed, colors):
    floor(tiles("#fff8ec", T.shade(colors[0], 1.35), 0.6))
    wall(tiles("#fdfdf8", "#e9f3f3", 0.35))
    y = 2.55
    for n, x in (("food_fridge_a_decorated", -3.35), ("food_kitchencounter_straight_a_decorated", -2.05), ("food_oven", 1.95), ("food_kitchencounter_sink", 3.2), ("food_kitchencounter_straight_b", -0.85), ("food_kitchencounter_straight_b", 0.55)):
        kit.put(n, (x, y, 0), wide=1.28)
    kit.put("food_extractorhood", (1.95, 2.75, 2.25), wide=1.2)
    for x in (-2.05, -0.75, 0.55):
        kit.put("food_kitchencabinet", (x, 2.85, 2.25), wide=1.25)
    kit.put("food_pot_large", (0.55, 2.4, 1.25 * 0.98), wide=0.5)
    pan = [T.ball((0.05, 0.05, 0.05), T.mat("#ffffff", 0.9), loc=(1.75, 2.3, 1.5), n=10) for _ in range(6)]

    def update(t):
        for k, p in enumerate(pan):         # steam over the stove
            u = (t * 0.45 + k / 6) % 1.0
            s = 0.6 + 1.6 * u
            p.location = (1.75 + 0.10 * math.sin(4 * u + k), 2.3, 1.45 + 0.75 * u)
            p.scale = (0.05 * s * (1 - u),) * 3
    return update


def tvstudio(mood, seed, colors):
    rnd = random.Random(seed)
    floor(T.mat("#2a3158", 0.25, coat=0.6))
    wall(T.mat("#25306a", 0.7), h=8)
    glow = T.mat(rnd.choice(["#3f8efc", "#7a5cff", "#ff5a7a"]), 0.4, glow=2.2)
    for r in (1.15, 1.75, 2.4):
        T.tube([(r * 1.35 * math.cos(math.pi * k / 24), 3.0, 1.3 + r * math.sin(math.pi * k / 24)) for k in range(25)], 0.045, glow)
    for x in (-2.35, 2.45):
        T.block((1.7, 0.10, 1.1), T.mat("#11162c", 0.4), loc=(x, 2.95, 2.55), bevel=0.03)
        T.block((1.56, 0.03, 0.96), T.mat("#2f7fd8", 0.4, glow=0.9), loc=(x, 2.89, 2.55), bevel=0.01)
        T.ball(0.26, T.mat("#bfe3ff", 0.5, glow=0.9), loc=(x, 2.86, 2.55), n=26)
    T.lathe([(1.5, 0), (1.55, 0.05), (1.55, 0.16), (1.5, 0.2), (0.001, 0.2)], T.mat("#3b4684", 0.4, coat=0.4), loc=(0, 1.7, -0.19), n=60)
    black, lens = T.mat("#20222c", 0.45), T.mat("#6fb0ff", 0.1, coat=1.0)
    for q, x in ((-1, -1.95), (1, 2.05)):          # two cameras look at the speaker
        j = T.joint("cam", (x, 1.25, 1.25))
        j.rotation_euler = (0, 0, D(-58 * q))
        T.block((0.34, 0.62, 0.36), black, j, bevel=0.05)
        T.lathe([(0.13, 0), (0.15, 0.24), (0.12, 0.26)], black, j, (0, -0.31, 0), n=26).rotation_euler = (D(90), 0, 0)
        T.ball((0.11, 0.03, 0.11), lens, j, (0, -0.56, 0), n=22)
        T.ball(0.03, T.mat("#ff4a36", 0.4, glow=7), j, (0.11, -0.32, 0.21), n=10)
        for k in range(3):
            T.capsule(1.15, 0.035, 0.03, black, loc=(x, 1.25, 1.08)).rotation_euler = (D(22) * math.cos(k * 2.1), D(22) * math.sin(k * 2.1), 0)
    for x in (-1.9, 0.0, 1.9):
        T.lathe([(0.22, 0), (0.15, 0.30)], black, loc=(x, 1.2, 4.1), n=22)
        T.ball((0.19, 0.19, 0.04), T.mat("#fff4d2", 0.4, glow=6), loc=(x, 1.2, 4.1), n=20)


def cinema(mood, seed, colors):
    floor(T.mat("#5a1f2c", 0.9))
    wall(T.mat("#3a1424", 0.9), h=9)
    T.block((5.8, 0.10, 3.1), T.mat("#15101c", 0.5), loc=(0, 3.05, 2.55), bevel=0.03)
    screen = T.block((5.5, 0.03, 2.8), T.mat("#f4f8ff", 0.6, glow=1.5), loc=(0, 2.99, 2.55), bevel=0)
    del screen
    for k, c in enumerate(("#ffcf5a", "#ff8a5a", "#e85a7a", "#7a5cff", "#3f8efc")):          # a sunset is showing
        T.block((5.5, 0.012, 0.56), T.mat(c, 0.6, glow=1.1), loc=(0, 2.968, 3.67 - k * 0.56), bevel=0)
    T.ball((0.62, 0.02, 0.62), T.mat("#fff3b0", 0.6, glow=2.4), loc=(-1.0, 2.955, 2.55), n=36)
    red = T.mat("#b3202c", 0.8)
    for side in (-1, 1):
        for k in range(5):
            T.lathe(T.smooth_profile([(0.24, 0.0), (0.20, 1.4), (0.18, 3.6), (0.20, 7.0)]), red, loc=(side * (2.95 + k * 0.36), 2.75 + 0.1 * (k % 2), 0), n=18)
    for y, n in ((2.2, 5), (1.45, 0)):
        for k in range(n):
            x = -2.4 + k * 1.2
            T.block((0.92, 0.18, 0.85), red, loc=(x, y, 0.62), bevel=0.14)
            T.block((0.92, 0.5, 0.20), red, loc=(x, y + 0.22, 0.42), bevel=0.08)
    beam = bpy.data.lights.new("beam", "SPOT")
    beam.energy, beam.spot_size, beam.color = 260, D(40), T.lin("#ffe9c9")[:3]
    ob = bpy.data.objects.new("beam", beam)
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler = (0, -3.0, 5.5), (D(32), 0, 0)


STORY = {"cars": True, "thing": None}       # what the film is about (toyplan.build): the showroom shows that, and a car only in stories about cars


def showroom(mood, seed, colors):
    rnd = random.Random(seed)
    floor(T.mat("#f1f3f6", 0.12, coat=0.8))
    wall(T.mat("#ffffff", 0.6), y=5.2, h=9)
    for x in (-4.0, -1.35, 1.35, 4.0):
        T.block((2.45, 0.05, 4.6), T.mat(colors[0] if abs(x) < 2 else T.shade(colors[0], 1.25), 0.4, glow=0.15), loc=(x, 5.05, 2.6), bevel=0.02)
    turn = T.joint("turn", (0, 3.6, 0))
    T.lathe([(2.0, 0), (2.05, 0.05), (2.05, 0.22), (1.95, 0.27), (0.001, 0.27)], T.mat("#ffffff", 0.3, coat=0.6), turn, n=72)
    T.lathe([(2.07, 0.10), (2.07, 0.16)], T.mat(colors[1], 0.4, glow=3), turn, n=72)
    if STORY.get("cars"):
        kit.put(rnd.choice(["town_car_hatchback", "town_car_sedan", "town_car_stationwagon"]), (0, 0, 0.27), wide=1.55, turn=70, parent=turn)
    elif STORY.get("thing"):
        O.thing(STORY["thing"], 1.7, turn, (0, 0, 0.27))
    for x in (-2.2, 0.0, 2.2):
        T.lathe([(0.20, 0), (0.12, 0.28)], T.mat("#2d2a33", 0.5), loc=(x, 2.6, 4.7), n=20)
        T.ball((0.16, 0.16, 0.04), T.mat("#fff8e0", 0.4, glow=8), loc=(x, 2.6, 4.7), n=18)

    def update(t):
        turn.rotation_euler = (0, 0, 0.35 * t)
    return update


def gallery(mood, seed, colors):
    rnd = random.Random(seed)
    floor(tiles("#f6efe2", "#e6dac4", 0.9))
    wall(T.mat("#8c3f46" if seed % 2 else "#2f5a5a", 0.8), h=8)
    gold, stone = T.mat("#e8b93c", 0.25, metal=0.6, coat=0.4), T.mat("#fbf7ee", 0.5)
    for x, w, h in ((-2.35, 1.35, 1.7), (0.0, 1.9, 1.35), (2.4, 1.35, 1.7)):
        T.block((w + 0.2, 0.09, h + 0.2), gold, loc=(x, 3.04, 2.75), bevel=0.04)
        T.block((w, 0.04, h), T.mat("#f7e9cf", 0.7), loc=(x, 2.985, 2.75), bevel=0.01)
        kind = rnd.randrange(3)
        for k in range(5):
            c = T.mat(rnd.choice(PASTEL), 0.7)
            if kind == 0:
                T.block((w * 0.92, 0.012, h * 0.17), c, loc=(x, 2.96, 2.75 - h * 0.4 + k * h * 0.2), bevel=0)
            elif kind == 1:
                T.ball((w * rnd.uniform(0.10, 0.2), 0.012, w * rnd.uniform(0.10, 0.2)), c, loc=(x + rnd.uniform(-0.3, 0.3) * w, 2.958, 2.75 + rnd.uniform(-0.32, 0.32) * h), n=24)
            else:
                T.block((w * 0.3, 0.012, h * 0.3), c, loc=(x + rnd.uniform(-0.3, 0.3) * w, 2.958 - 0.002 * k, 2.75 + rnd.uniform(-0.32, 0.32) * h), rot=(0, rnd.uniform(0, 1.5), 0), bevel=0)
    for x in (-1.95, 2.0):
        T.block((0.62, 0.62, 1.05), stone, loc=(x, 2.15, 0.52), bevel=0.03)
        T.block((0.72, 0.72, 0.08), stone, loc=(x, 2.15, 1.07), bevel=0.02)
        T.lathe(T.smooth_profile([(0.14, 0), (0.05, 0.10), (0.06, 0.2), (0.20, 0.36), (0.22, 0.55), (0.12, 0.70), (0.15, 0.76)]), T.mat(rnd.choice(["#3f8efc", "#e4572e", "#17a2a2"]), 0.2, coat=0.9), loc=(x, 2.15, 1.11), n=36)
    for k in range(4):
        x = -1.65 + k * 1.1
        T.lathe([(0.13, 0), (0.03, 0.04), (0.025, 0.72), (0.05, 0.76), (0.001, 0.80)], gold, loc=(x, 1.65, 0), n=20)
        if k < 3:
            T.tube([(x, 1.65, 0.70), (x + 0.55, 1.65, 0.52), (x + 1.1, 1.65, 0.70)], 0.03, T.mat("#b3202c", 0.8))


def bedroom(mood, seed, colors):
    floor(T.planks("#d9a870", "#cc985e"))
    wall(T.mat(T.shade(colors[0], 1.5), 0.85))
    T.block((1.9, 0.06, 1.7), T.mat("#fffaf0", 0.5), loc=(1.9, 3.06, 2.65), bevel=0.03)
    T.block((1.7, 0.03, 1.5), T._sky(MOODS["night"][5]), loc=(1.9, 3.01, 2.65), bevel=0)
    T.ball((0.2, 0.02, 0.2), T.mat("#fff4d2", 0.9, glow=3), loc=(2.3, 2.98, 3.0), n=24)
    for q in (0.0,):
        T.block((0.05, 0.05, 1.5), T.mat("#fffaf0", 0.5), loc=(1.9 + q, 2.97, 2.65), bevel=0.01)
    kit.put("room_bed_double_a", (-1.55, 2.0, 0), wide=2.3, turn=0)
    kit.put("room_cabinet_small", (0.35, 2.6, 0), wide=0.8)
    kit.put("room_lamp_table", (0.35, 2.55, kit.height("room_cabinet_small", 0.8)), wide=0.45)
    kit.put("room_shelf_a_big", (-1.5, 2.95, 2.6), wide=1.7)
    kit.put("room_rug_oval_a", (0.2, 0.4, 0), wide=2.6)
    kit.put("room_cactus_medium_a", (2.75, 2.6, 0), wide=0.75)
    la = bpy.data.lights.new("lamp", "POINT")
    la.energy, la.color, la.shadow_soft_size = 45, T.lin("#ffcf8a")[:3], 0.2
    ob = bpy.data.objects.new("lamp", la)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = (0.35, 2.2, 1.6)


def prison(mood, seed, colors):
    floor(T.mat("#8b8f98", 0.8))
    wall(bricks("#a3a8b4", "#9499a6", "#c9ccd4"))
    T.block((1.1, 0.08, 0.9), T.mat("#6fa8dc", 0.5, glow=0.9), loc=(1.35, 3.06, 3.3), bevel=0.01)
    iron = T.mat("#4a4f5c", 0.35, metal=0.6)
    for k in range(4):
        T.lathe([(0.03, 0), (0.03, 0.95)], iron, loc=(0.97 + k * 0.25, 2.96, 2.83), n=12)
    T.block((2.0, 0.75, 0.10), T.mat("#6d7888", 0.5), loc=(-1.75, 2.6, 0.62), bevel=0.02)
    T.block((1.95, 0.7, 0.16), T.mat("#d9dde6", 0.9), loc=(-1.75, 2.6, 0.75), bevel=0.06)
    T.ball((0.30, 0.22, 0.09), T.mat("#ffffff", 0.9), loc=(-2.45, 2.6, 0.88), n=22)
    for x in range(-9, 10):              # the bars stand in front of him only at the sides
        if abs(x) > 3:
            T.lathe([(0.045, 0), (0.045, 5.5)], iron, loc=(x * 0.36, 0.9, 0), n=14)
    for z in (0.35, 3.2):
        for q in (-1, 1):
            T.block((3.0, 0.08, 0.10), iron, loc=(q * 2.75, 0.9, z), bevel=0.01)
    lamp_hanging(-0.4, 2.0, 3.9, "#6d7888")


def arcade(mood, seed, colors):
    rnd = random.Random(seed)
    floor(tiles("#2a2350", "#1f1a40", 0.8, 0.25))
    wall(T.mat("#3a2a78", 0.8), h=8)
    for k, x in enumerate((-2.95, -1.9, 1.85, 2.9)):
        c = PASTEL[(seed + 3 * k) % 8]
        j = T.joint("cabinet", (x, 2.45, 0))
        T.block((0.88, 0.78, 1.05), T.mat(c, 0.4, coat=0.4), j, (0, 0, 0.52), bevel=0.04)
        T.block((0.88, 0.50, 1.0), T.mat(c, 0.4, coat=0.4), j, (0, 0.14, 1.5), bevel=0.04)
        T.block((0.88, 0.66, 0.30), T.mat("#fff3b0", 0.4, glow=2.0), j, (0, 0.05, 2.12), bevel=0.04)
        T.block((0.72, 0.03, 0.62), T.mat(rnd.choice(["#1a5fb0", "#13406e", "#3a1f6e"]), 0.3, glow=1.3), j, (0, -0.12, 1.55), rot=(D(-10), 0, 0), bevel=0.01)
        for q in range(9):
            T.block((0.075, 0.012, 0.075), T.mat(rnd.choice(["#ffe14d", "#59f0c2", "#ff6b9a", "#ffffff"]), 0.4, glow=4), j, (-0.27 + 0.09 * rnd.randrange(7), -0.15, 1.33 + 0.09 * rnd.randrange(6)), bevel=0)
        T.block((0.86, 0.34, 0.07), T.mat("#20222c", 0.5), j, (0, -0.42, 1.05), rot=(D(12), 0, 0), bevel=0.015)
        T.lathe([(0.015, 0), (0.015, 0.14)], T.mat("#dddddd", 0.3), j, (-0.2, -0.44, 1.08), n=10)
        T.ball(0.05, T.mat("#ff4a4a", 0.3, coat=0.8), j, (-0.2, -0.44, 1.25), n=16)
        for q in range(3):
            T.ball((0.035, 0.035, 0.02), T.mat(("#ffe14d", "#59d08a", "#5aa9ff")[q], 0.3, glow=1), j, (0.05 + 0.11 * q, -0.44, 1.10), n=12)
    neon = [T.mat(c, 0.4, glow=4) for c in ("#ff4a9a", "#4ad8ff", "#ffe14d")]
    for k, z in enumerate((3.0, 3.25, 3.5)):
        T.tube([(-6, 3.0, z), (-1.6, 3.0, z), (-0.9, 3.0, z + 0.7), (0.9, 3.0, z + 0.7), (1.6, 3.0, z), (6, 3.0, z)], 0.03, neon[k])


PLACES2 = {"museum": _site("museum", 9.5, 11.5, side="lamps"), "university": _site("university", 11, 12.5), "townhall": _site("townhall", 8.5, 10.5), "hospital": _site("hospital", 8.5, 11, way="road", side="lamps"),
           "schoolyard": _site("school", 9.5, 11), "bankfront": _site("bank", 7.0, 9.6, way="road", side="lamps"), "police": _site("police", 7.0, 9.5, way="road", side="lamps"), "hotel": _site("hotel", 6.2, 11, way="road"),
           "mall": _site("mall", 11, 12, way="yard", side="lamps"), "market": _site("market", 9.5, 8.6, soil="#cfc3ae", way="none", side="none"), "gas": _site("gas", 8.0, 9.4, way="yard", side="lamps"),
           "airport": _site("airport", 20, 15.5, soil="#8fcf6c", way="yard", side="none"), "station": _site("station", 11, 11, way="yard", side="lamps"), "construction": _site("construction", 9.5, 11, soil="#c99b63", way="none", side="none"),
           "port": _site("port", 12, 11.5, soil="#b9bec8", way="none", side="none", turn=180), "powerplant": _site("coalplant", 12, 13, soil="#9fbf7a", way="yard", side="none"), "windfarm": _site("windpark", 9, 13, way="path"),
           "quarry": _site("quarry", 13, 13, soil="#cdb68c", way="none", side="none"), "sawmill": _site("sawmill", 8.5, 9.5, soil="#b99a6a", way="none", side="pines"), "plant": _site("factory", 10, 11, soil="#a9adb8", way="yard", side="lamps"),
           "lawn": _site("park", 9, 9.5, way="path"), "suburb": suburb, "headquarters": headquarters, "village": village, "castle": castle, "mountains": mountains, "forest": forest, "camp": camp, "beach": beach, "desert": desert, "snow": snow,
           "moon": moon, "graveyard": graveyard, "farm": harvest, "stadium": stadium, "fair": fair, "ship": ship,
           "boardroom": boardroom, "warehouse": warehouse, "classroom": classroom, "library": library, "kitchen": kitchen, "tvstudio": tvstudio, "cinema": cinema, "showroom": showroom, "gallery": gallery, "bedroom": bedroom, "prison": prison,
           "arcade": arcade}
