"""Rehearsal: 'This man owned ten percent of Apple. He sold it after twelve days. For 800 dollars.' as a 3D toy scene (5 seconds).

blender -b --python toy/scene_test.py -- still CYCLES 1080 1920 24 30,110 out/   |   -- film CYCLES 720 1280 16 1,120 out/
"""
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import toy as T  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
mode, eng, w, h, samples, frames, out = args[:7]
fast = "slow" not in args[7:]
w, h, samples = int(w), int(h), int(samples)
T.fresh()
T.office(True)
T.lights(True)
p = T.Person({"suit": "#2f5aa8", "lapel": "#254a8c", "tie": "#e9b23c", "trousers": "#27304a", "skin": "#e9b591", "hair_color": "#5a3520", "mustache": True,
              "glasses": True})
# the plate with his share
plate = T.joint("plate", (0, -0.10, 2.42))
T.block((1.25, 0.22, 0.66), T.mat("#e23d2e", 0.35, coat=0.5), plate, bevel=0.09)
T.text3d("10%", 0.62, T.mat("#fff8e8", 0.4), plate, (0, -0.125, -0.01), deep=0.03)
for f, z, r in ((1, 2.42, 0.03), (12, 2.47, -0.03), (24, 2.42, 0.03), (34, 2.50, 0.0), (44, 5.6, 0.5)):
    plate.location, plate.rotation_euler = (0, -0.10, z), (0, r, 0)
    plate.keyframe_insert("location", frame=f)
    plate.keyframe_insert("rotation_euler", frame=f)
# what he got
small = T.money(loc=(-0.72, -0.55, 6), rot=0.35)
T.bounce(small, 40, 4.0, 0.055)
T.block((0.62, 0.07, 0.30), T.mat("#ffd23e", 0.4, coat=0.4), small, (0, 0.02, 0.25), (0, 0, -0.35), bevel=0.05)
tag = T.text3d("$800", 0.25, T.mat("#2a1c16", 0.5), small, (-0.013, -0.02, 0.245), (math.pi / 2, 0, -0.35), deep=0.012)
del tag
# what it would have become
for k in range(34):
    m = T.money(loc=(0.98 + 0.05 * math.sin(k * 2.1), 0.55 + 0.04 * math.cos(k * 1.7), 9), rot=0.12 * math.sin(k * 1.3))
    T.bounce(m, 56 + int(k * 1.55), 6.5 + k * 0.1, 0.055 + k * 0.108, drop=6)
down, up = (12, 6, 14), (158, 12, 16)
hold = (152, 8, 8)
shock = (150, 16, 14, 0.8)
p.key(1, l=hold, r=hold, head=(-4, 0, 0), eyes=(0, 0.1), brow=(4, 0.7), wide=1.0, lid=0, mouth=0.9, z=0, lean=(0, 0))
p.key(9, mouth=0.35, z=0.03)
p.key(12, l=(148, 10, 14), r=(148, 10, 14), head=(-6, 4, 3), mouth=0.8)
p.key(15, lid=0)
p.key(17, lid=1)
p.key(19, lid=0)
p.key(20, mouth=0.3, z=0.0)
p.key(24, l=hold, r=hold, head=(-4, -3, -3), mouth=0.95)
p.key(33, l=hold, r=hold, head=(-10, 0, 0), eyes=(0, 0.6), mouth=0.2)
p.key(42, l=(80, 20, 20), r=(80, 20, 20), head=(-20, 0, 0), eyes=(0, 1.0), brow=(8, 1.0), mouth=0.0)
p.key(50, l=(16, 6, 14), r=(16, 6, 14), head=(16, 24, 0), eyes=(-0.6, -0.8), brow=(6, 0.5), mouth=0.0)
p.key(60, l=(40, 30, 70, 0.1), r=(14, 6, 14), head=(14, 22, 2), eyes=(-0.5, -0.7), brow=(4, 0.4), mouth=0.0, lid=0)
p.key(62, lid=1)
p.key(64, lid=0)
p.key(70, l=(16, 6, 14), r=(16, 6, 14), head=(0, -26, 0), eyes=(0.9, 0.1), brow=(8, 0.9), mouth=0.15, wide=1.0, z=0)
p.key(80, l=(80, 20, 20), r=(80, 20, 20), head=(-10, -26, 3), eyes=(0.8, 0.7), brow=(12, 1.2), mouth=0.6, wide=1.08, z=0.05)
p.key(86, l=shock, r=shock, head=(-14, -26, 4), eyes=(0.8, 0.9), brow=(14, 1.4), mouth=1.0, wide=1.14, z=0.0, lean=(-2, 0))
p.key(98, l=(152, 14, 12, 0.8), r=(148, 16, 16, 0.8), head=(-22, -24, 5), eyes=(0.7, 1.0), brow=(16, 1.5), mouth=1.15, wide=1.18, lean=(-4, 0))
p.key(120, l=shock, r=shock, head=(-24, -22, -3), eyes=(0.7, 1.0), brow=(16, 1.5), mouth=1.05, wide=1.18, lean=(-4, 1))
cam, aim = T.camera((0, -5.4, 1.75), (0, 0, 1.50), 50)
for f, c, a in ((1, (0.1, -5.3, 1.70), (0, 0, 1.52)), (36, (0, -5.0, 1.65), (0, 0, 1.55)), (52, (-0.3, -4.6, 1.75), (-0.12, 0, 1.12)), (66, (-0.3, -4.7, 1.6), (-0.05, 0, 1.2)),
                (90, (-0.7, -6.0, 0.85), (0.28, 0, 1.55)), (120, (-0.9, -6.7, 0.55), (0.32, 0, 2.05))):
    cam.location, aim.location = c, a
    cam.keyframe_insert("location", frame=f)
    aim.keyframe_insert("location", frame=f)
s = bpy.context.scene
s.frame_start, s.frame_end = 1, 120
T.engine(eng, w, h, samples, fast)
os.makedirs(out, exist_ok=True)
a, b = (int(x) for x in frames.split(","))
todo = [a, b] if mode == "still" else range(a, b + 1)
print("OBJECTS", len(bpy.data.objects), flush=True)
for f in todo:
    t = time.time()
    s.frame_set(f)
    s.render.filepath = os.path.join(os.path.abspath(out), f"{eng.lower()[:6]}_{f:04d}.png" if mode == "film" else f"{h}_s{samples}_{'fast' if fast else 'slow'}_{f:04d}.png")
    bpy.ops.render.render(write_still=True)
    print(f"TIME {eng} {'fast' if fast else 'slow'} {w}x{h} s{samples} frame {f}: {time.time() - t:.1f}s", flush=True)
