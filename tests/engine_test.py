"""The picture engine after 22 Dec 2026: open eyes, 3D camera with fallbacks, a render that cannot lose a video,
cover rules, spoken text, the two new workshop workers. No network. Run: python tests/engine_test.py"""
import os
import subprocess
import sys
import tempfile
import types

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.modules.setdefault("edge_tts", types.ModuleType("edge_tts"))
os.environ["NO_DEPTH_MODEL"] = "1"  # the room shape is enough here
TMP = tempfile.mkdtemp()
os.environ["STUDIO_OUT"] = TMP
import charts  # noqa: E402
import covers  # noqa: E402
import depth3d  # noqa: E402
import main  # noqa: E402
import rig  # noqa: E402
import scene  # noqa: E402
import workshop  # noqa: E402

FAILS = []


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)


# --- the eyes: the same puppet plays in many scenes and each scene's clock starts at 0
look = rig.clean_look({"gender": "male"}, 1)
p = rig.Puppet(look, 200, 3)
shut = []
for sec in (12, 9, 14, 8, 11):
    n = [p.blink_at(f / 30) for f in range(sec * 30)]
    shut.append(sum(n) / len(n))
check("eyes are open in every scene, not only the first (they were shut 70-100 % of the time)", max(shut) < 0.12)
check("and they still blink", sum(shut) > 0.03)
p = rig.Puppet(look, 200, 3)
gaze = []
for _ in range(3):
    seen = set()
    for f in range(300):
        p.act(f / 30, "happy", "down", 1, False)
        seen.add(round(p.eye_target, 1))
    gaze.append(len(seen))
check("the gaze keeps wandering in later scenes", min(gaze) >= 2)
p = rig.Puppet(look, 200, 3)
steps = []
for f in range(60):
    before = p.arms
    p.act(f / 30, "happy", "down" if f < 20 else "arms_up", 0, False)
    if before:
        steps.append(max(abs(a - b) for a, b in zip(before, p.arms)))
check("arms start and stop softly (no jump into the pose)", max(steps) < 38 and abs(p.arms[0] - 155) < 25)
spr = np.asarray(rig.draw_character(look, "happy", "down", size=500))
s = 500 / rig.CH
yy, xx = int((0.44 + 0.235 * 0.22) * s), int((rig.CX + 0.235 * 0.58) * s)
check("cheeks are solid (the wall used to shine through them)", spr[yy - 3:yy + 4, xx - 5:xx + 6, 3].min() == 255)

# --- the 3D camera
bg = scene.drawn_background("office", 640, 360, 2)
if depth3d.available():
    st = depth3d.Set3D(bg, drawn=True)
    a, b = st.shot(16, 9, 1.05, dx=-40), st.shot(16, 9, 1.05, dx=40)
    check("the camera returns a full frame", a.shape == (360, 640, 3))
    check("far things move, so the room has depth", np.abs(a.astype(int) - b.astype(int)).mean() > 2)
    d = depth3d.room_depth()
    check("room shape: floor in front near, back wall far", d[-1, 128] > 0.7 and d[110, 128] < 0.1)
    from PIL import Image
    f1 = Image.new("RGB", (200, 200), (10, 200, 10))
    sp = Image.new("RGBA", (50, 50), (255, 0, 0, 255))
    depth3d.paste_sprite(f1, sp, 20, 30, 1.0)
    check("sprites land where they should", f1.getpixel((45, 55)) == (255, 0, 0) and f1.getpixel((10, 10)) == (10, 200, 10))
    depth3d.paste_sprite(f1, sp, -500, 30, 1.0)
    check("a sprite outside the frame is no problem", True)
mv = scene.plan_moves([(0, 3, "wide"), (3, 6, "medium"), (6, 9, "close"), (9, 10, "deadpan")], __import__("random").Random(1), True)
check("new place: the camera flies in; never the same move twice; the deadpan look stands still",
      mv[0][0] == "reveal" and mv[1][0] != mv[2][0] and mv[3][0] == "still")
for kind in scene.MOVES + ("reveal",):
    path = [scene.camera_path((kind, 1), k / 90, k / 30, 1280, 720) for k in range(91)]
    jump = max(abs(x[0] - y[0]) for x, y in zip(path, path[1:]))
    check(f"camera move '{kind}' is smooth", jump < 12 and all(abs(x[0]) < 1280 * 0.13 for x in path))

# --- one broken scene never costs the video
cast = {"main": rig.Puppet(look, 300, 1), "rival": None}
sc = {"narration": "One two three.", "emotion": "happy", "background": "an office", "show_character": True}
real = scene.render_scene
calls = {"n": 0}


def boom(*a, **k):
    calls["n"] += 1
    raise SystemExit("scene render failed")


scene.render_scene = boom
out = os.path.join(TMP, "x.mp4")
res = scene.safe_scene(out, 640, 360, 1.5, sc, [("One", 0, .4), ("two", .5, .8)], None, cast, bg, 3.0, 0)
check("a scene that cannot be drawn becomes one picture with a slow zoom, the right length",
      res == ([], []) and calls["n"] == 2 and scene._good_clip(out, 1.5))
scene.render_scene = real
res = scene.safe_scene(out, 640, 360, 1.5, sc, [("One", 0, .4), ("two", .5, .8)], None, cast, bg, 3.0, 1)
check("a normal scene is drawn at the first try", scene._good_clip(out, 1.5) and len(scene.REPAIRS) == 2)
old = depth3d.cv2
depth3d.cv2 = None
scene.safe_scene(out, 640, 360, 1.0, sc, [("One", 0, .4)], None, cast, bg, 3.0, 2)
check("without OpenCV the simple camera makes the scene", scene._good_clip(out, 1.0) and len(scene.REPAIRS) == 2)
depth3d.cv2 = old
real_draw = charts.DRAW["counter"]
charts.DRAW["counter"] = boom
sc2 = dict(sc, chart={"type": "counter", "title": "T", "prefix": "$", "suffix": "M", "source": "", "points": [["x", 30]]})
check("a chart that cannot be drawn gives its scene back to the cartoon",
      scene.safe_chart(sc2, 1.0, out, 640, 360, None, np.zeros(44100)) is None and sc2["chart"] is None)
charts.DRAW["counter"] = real_draw
area = (1280 * .07, 720 * .22, 1280 * .70, 720 * .72)
for t in (4.0, 6.0, 9.0):
    z, cx, cy = charts.hold_camera(t, 10.0, area, 1280, 720)
    check(f"chart camera at {t:.0f}s: title inside, last bar left of the presenter",
          (cy - 360 / z) <= 720 * 0.031 and (area[2] - (cx - 640 / z)) * z <= 1280 * 0.7352)

# --- covers: true, short, odd
known = {35.0, 300.0}
ok = lambda a, b, t="Why Stores Ran Out of Furbies": covers.usable(covers.clean(a), covers.clean(b), t, known)  # noqa: E731
check("good covers pass", ok("$35 toy", "sold for $300") and ok("Banned by", "the NSA"))
check("bare numbers, hype, invented numbers and title echoes do not", not ok("75 million", "") and not ok("$300", "")
      and not ok("Shocking", "Furby secret") and not ok("$900 toy", "gone") and not ok("Stores ran", "out")
      and not ok("one two three", "four five six"))


def fake(prompt, chk):
    d = ({"covers": [{"line1": "$35 TOY", "line2": "SOLD FOR $300", "proof": "x"}, {"line1": "FURBY", "line2": "IS DEAD"},
                     {"line1": "BANNED BY", "line2": "THE NSA"}]} if "words on YouTube covers" in prompt else
         {"covers": [{"i": 0, "true": True, "click": 9}, {"i": 1, "true": False, "click": 10}, {"i": 2, "true": True, "click": 7}]})
    assert chk(d)
    return d


got = covers.pick(fake, "Furby", "Why Stores Ran Out", "It cost $35 and sold for $300.", "")
check("an untrue cover is thrown out however clickable it is", set(got) == {("$35 TOY", "SOLD FOR $300"), ("BANNED BY", "THE NSA")})
check("an odd fact beats a bare figure", covers.appeal("6 PUBLISHERS", "REJECTED IT") > covers.appeal("45 MILLION", "COPIES SOLD") + 4)
check("no AI, no problem", covers.pick(lambda p, c: (_ for _ in ()).throw(SystemExit("down")), "x", "y", "z") == [])
import datetime  # noqa: E402
days = [covers.palette_for(datetime.date(2026, 12, 20) + datetime.timedelta(days=k)) for k in range(7)]
check("another colour world every day of the week", len({d[0] for d in days}) == 7)
char = rig.draw_character(look, "amazed", "arms_up", mouth=2, size=700, facing=-1)
for size, name in (((1280, 720), "w.jpg"), ((1080, 1920), "t.jpg")):
    covers.draw(os.path.join(TMP, name), bg, "LAMBORGHINI", "MADE TRACTORS", "Lamborghini", char, covers.PALETTES[0], None, size)
    from PIL import Image
    check(f"cover {size[0]}x{size[1]} is drawn", Image.open(os.path.join(TMP, name)).size == size)

# --- what the narrator reads
say = main.speakable
check("shorthand becomes words", say("It cost US$35, then $1.5M vs. 27M units (No. 1 in 1999).")
      == "It cost $35, then $1.5 million versus 27 million units, number 1 in 1999.")
check("normal text stays as it is", say("In 1999 Barbie met Model T fans at 5 Main Street.") ==
      "In 1999 Barbie met Model T fans at 5 Main Street.")
check("people in the background fit the place", scene.dress_for(dict(look), "a car factory hall", 0)["hat"] == "hardhat"
      and scene.dress_for(dict(look, hat="top"), "a boardroom", 1)["hat"] == "none")

# --- the two new workshop workers
f = workshop.w_repairs(TMP, "short")
check("render repairs reach the head of the picture department", f["repaired"] and f["level"] == "ok")
with open(os.path.join(TMP, "render_repairs.txt"), "w") as fh:
    fh.write("scene 1: one picture with a slow zoom\n" * 6)
check("too many replaced scenes = make the video again", workshop.w_repairs(TMP, "long")["level"] == "serious")
ass = os.path.join(TMP, "captions.ass")
with open(ass, "w") as fh:
    for k in range(10):
        fh.write(f"Dialogue: 0,0:00:{k:02d}.00,0:00:{k:02d}.90,Default,,0,0,0,,{{\\c&H00FFFF&}}two{{\\c&HFFFFFF&}} words\n")
check("readable captions pass", workshop.w_captions(TMP, "long", ass)["level"] == "ok")
with open(ass, "w") as fh:
    for k in range(10):
        fh.write(f"Dialogue: 0,0:00:{k:02d}.00,0:00:{k:02d}.30,Default,,0,0,0,,five words that nobody can read\n")
check("captions that flash by are reported", workshop.w_captions(TMP, "long", ass)["level"] == "minor")

print("subprocess ok:", bool(subprocess.run(["ffmpeg", "-version"], capture_output=True).stdout))
sys.exit(1 if FAILS else 0)
