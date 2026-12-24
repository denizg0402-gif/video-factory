"""Draws the pictures FROM..TO of a planned video:  blender -b --python toy/film.py -- plan.json out/ FROM TO [scale] [peek]

plan.json comes from toyplan.py. Shots are independent, so any machine can draw any piece. A picture that exists already is
skipped; a shot that cannot be built is replaced by the plainest one (the speaker), so a mistake costs one shot, not the video."""
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import acts  # noqa: E402
import things  # noqa: E402
import toy as T  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
plan = json.load(open(args[0], encoding="utf-8"))
out, first, last = os.path.abspath(args[1]), int(args[2]), int(args[3])
scale = float(args[4]) if len(args) > 4 else float(plan.get("scale", 1.0))
every = 0 if len(args) > 5 else 1      # peek: one picture per shot
fmt = plan.get("format", "PNG") if every else "PNG"     # (JPEG: the pictures of a long video would fill the machine)
ext_ = ".jpg" if fmt == "JPEG" else ".png"
os.makedirs(out, exist_ok=True)
things.load(json.load(open(os.path.join(HERE, "vocab.json"), encoding="utf-8")))
w, h = plan["w"], plan["h"]
t_all, drawn = time.time(), 0
for shot in plan["shots"]:
    a, b = max(first, shot["f0"]), min(last, shot["f0"] + shot["n"] - 1)
    step = shot.get("step", 1) if every else 1
    todo = [f for f in range(a, b + 1) if (f - shot["f0"]) % step == 0 and (every == 1 or f - shot["f0"] == shot.get("peek", 0)) and not os.path.exists(os.path.join(out, f"{f:05d}{ext_}"))]
    if not todo:
        continue
    d = dict(shot, fps=plan["fps"], main=plan["main"], rival=plan.get("rival"), crowd=plan.get("crowd"))
    for attempt in (d, dict(d, act="talk", gag=None, extras=0, effect=None, place="studio")):
        try:
            T.fresh()
            move = acts.build(attempt, h > w)
            T.engine("CYCLES", int(w * scale), int(h * scale), plan.get("samples", 8))
            bpy.context.scene.render.image_settings.file_format, bpy.context.scene.render.image_settings.quality = fmt, 96
            move(0.0)
            break
        except Exception:  # noqa: BLE001
            print("SHOT FAILED", shot.get("id"), attempt["act"], traceback.format_exc().replace("\n", " | ")[-900:], flush=True)
    t0 = time.time()
    for f in todo:
        move((f - shot["f0"]) / plan["fps"])
        bpy.context.scene.frame_set(1)
        bpy.context.scene.render.filepath = os.path.join(out, f"{f:05d}{ext_}")
        bpy.ops.render.render(write_still=True)
        drawn += 1
    print(f"SHOT {shot.get('id')} {attempt['act']}: {len(todo)} pictures, {(time.time() - t0) / len(todo):.1f}s each", flush=True)
print(f"DRAWN {drawn} pictures in {time.time() - t_all:.0f}s", flush=True)
