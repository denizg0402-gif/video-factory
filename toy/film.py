"""Draws the pictures FROM..TO of a planned video:  blender -b --python toy/film.py -- plan.json out/ FROM TO [scale] [peek]

plan.json comes from toyplan.py. Shots are independent, so any machine can draw any piece. The film shows plan["fps"] pictures a
second; only every plan["base"]-th is drawn, the ones between are computed from Blender's movement data (toy/flow.py). Every piece
of a shot becomes one small film out/raw/<first picture>_<number>.mkv (toyfilm.py puts them together); the covers are single
pictures. A piece that exists already is skipped; a shot that cannot be built is replaced by the plainest one (the speaker), so a
mistake costs one shot, not the video."""
import json
import os
import resource
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import acts  # noqa: E402
import flow  # noqa: E402
import places  # noqa: E402
import things  # noqa: E402
import toy as T  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
plan = json.load(open(args[0], encoding="utf-8"))
out, first, last = os.path.abspath(args[1]), int(args[2]), int(args[3])
scale = float(args[4]) if len(args) > 4 else float(plan.get("scale", 1.0))
peek = len(args) > 5                   # one picture per shot, to look at
raw, tmp = os.path.join(out, "raw"), tempfile.mkdtemp()
os.makedirs(raw, exist_ok=True)
things.load(json.load(open(os.path.join(HERE, "vocab.json"), encoding="utf-8")))
things.PAINT.update(plan.get("paint") or {})
places.STORY.update(plan.get("story") or {})
fps, base = plan["fps"], max(1, int(plan.get("base", 1)))
W, H = int(plan["w"] * scale) // 2 * 2, int(plan["h"] * scale) // 2 * 2
FFMPEG = shutil.which("ffmpeg") or os.path.expanduser("~/bin/ffmpeg")
LIMIT = float(os.environ.get("DRAW_MINUTES") or 0) * 60        # so long may this machine draw; when it gets tight, the rest is drawn with less effort
t_all, drawn, shown, failed, pace = time.time(), 0, 0, 0, []


def tight(left):
    """0: enough time. 1: the rest with fewer rays. 2: also only every second picture (the ones between are computed anyway)."""
    if not LIMIT or len(pace) < 3:
        return 0
    need = left / base * sum(pace[-12:]) / len(pace[-12:])
    have = LIMIT - (time.time() - t_all)
    return 0 if need < have else 1 if need * 0.8 < have else 2



def studio(shot, less=0):
    """Builds a shot; returns (its acting, the act that is really shown)."""
    roles = plan.get("roles") or {}
    main = roles.get(shot.get("who")) or plan["main"]
    if shot.get("suit") and not shot.get("who"):
        main = dict(main, suit=shot["suit"])
    if shot.get("hat") and not shot.get("who"):         # the main person, dressed for the place
        main = dict(main, hat=shot["hat"][0], hat_color=shot["hat"][1])
    d = dict(shot, fps=fps, main=main, rival=roles.get(shot.get("other")) or plan.get("rival"), crowd=plan.get("crowd"))
    for attempt in (d, dict(d, act="talk", gag=None, extras=0, effect=None, place="studio")):
        try:
            T.fresh()
            move = acts.build(attempt, H > W)
            T.engine("CYCLES", W, H, max(2, plan.get("samples", 8) - (1 if less else 0)) if shot["f0"] < plan["frames"] else plan.get("cover_samples", 24))
            bpy.context.scene.render.image_settings.quality = 96
            move(0.0)
            return move, attempt["act"]
        except Exception:  # noqa: BLE001
            print("SHOT FAILED", shot.get("id"), attempt["act"], traceback.format_exc().replace("\n", " | ")[-900:], flush=True)
    return None, None


def still(shot, k, path):
    move, act = studio(shot)
    if move is None:
        return
    move(k / fps)
    bpy.context.scene.frame_set(1)
    im = bpy.context.scene.render.image_settings
    im.file_format, im.quality = "JPEG", 97
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print(f"SHOT {shot.get('id')} {act}: one picture", flush=True)


def piece(shot, a, b, path, less=0):
    """Pictures a..b of a shot (counted from its beginning) as a film without loss worth mentioning."""
    global drawn, shown
    base = max(1, int(plan.get("base", 1))) * (2 if less > 1 else 1)
    move, act = studio(shot, less)
    if move is None:
        return False
    g0, g1 = a // base, -(-b // base)
    ks = list(range(max(0, g0 - 1), g1 + 2 if g1 > g0 else g0 + 1))         # one moment more on both sides: how the ways bend
    t0 = time.time()
    fl = flow.Flow(move, [k * base / fps for k in ks], tmp, W, H)
    part = path[:-4] + ".part.mkv"
    pipe = subprocess.Popen([FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                             "-c:v", "libx264rgb", "-preset", "ultrafast", "-crf", "7", "-threads", "2", part], stdin=subprocess.PIPE)
    n, left = 0, fl.draw(ks.index(g0))
    for g in range(g0, g1 + 1):
        t1 = time.time()
        right = fl.draw(ks.index(g + 1)) if g < g1 else None
        for s in range(base):
            k = g * base + s
            if a <= k <= b:
                pipe.stdin.write((left.rgb if s == 0 else flow.mix(left, right, s / base)).tobytes())
                n += 1
        drawn, left = drawn + 1, right
        if g < g1:
            pace.append(time.time() - t1)
    pipe.stdin.close()
    if pipe.wait() != 0 or n != b - a + 1:
        raise RuntimeError(f"ffmpeg stopped ({n} of {b - a + 1} pictures)")
    os.replace(part, path)
    shown += n
    print(f"SHOT {shot.get('id')} {act}: {n} pictures, {g1 - g0 + 1} drawn, {(time.time() - t0) / (g1 - g0 + 1):.1f}s each", flush=True)
    return True


for shot in plan["shots"]:
    a, b = max(first, shot["f0"]), min(last, shot["f0"] + shot["n"] - 1)
    if a > b:
        continue
    if peek or shot["f0"] >= plan["frames"]:
        path = os.path.join(out, f"{a if not peek else shot['f0']:06d}.jpg")
        if not os.path.exists(path):
            still(shot, shot.get("peek", 0) if peek else 0, path)
        continue
    path = os.path.join(raw, f"{a:06d}_{b - a + 1}.mkv")
    if os.path.exists(path):
        continue
    less = tight(min(last, plan["frames"] - 1) - a + 1)
    if less:
        print(f"TIME IS SHORT: shot {shot.get('id')} is drawn with less effort ({less})", flush=True)
    for attempt in (shot, dict(shot, act="talk", gag=None, extras=0, effect=None, place="studio")):
        try:
            if piece(attempt, a - shot["f0"], b - shot["f0"], path, less):
                break
        except Exception:  # noqa: BLE001
            print("SHOT FAILED while drawing", shot.get("id"), attempt["act"], traceback.format_exc().replace("\n", " | ")[-900:], flush=True)
    else:
        failed += 1
shutil.rmtree(tmp, ignore_errors=True)
peak = (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss + resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss) / 1e6
free = shutil.disk_usage(out)
print(f"DRAWN {drawn} pictures for {shown} in {time.time() - t_all:.0f}s, memory {peak:.1f} GB, pieces {sum(os.path.getsize(os.path.join(raw, f)) for f in os.listdir(raw)) / 1e9:.2f} GB, disk free {free.free / 1e9:.0f} GB"
      + (f", {failed} pieces FAILED" if failed else ""), flush=True)
if failed:
    raise SystemExit(1)
