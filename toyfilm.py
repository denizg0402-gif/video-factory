"""The bridge between the daily video and the toy studio (3D).

    main.py  -> prepare(): everything the 3D film needs goes to work3d/ (plan, captions, voice, music, sounds)
    python toyfilm.py parts [n]          which pictures each drawing machine makes (for the workflow matrix)
    python toyfilm.py assemble FRAMES    pictures + sound + captions -> output/short.mp4; exit code 1 = the 2D video stays

The 2D video is always finished first and is what goes out when anything here fails: the channel never misses a day because
of the 3D studio. toy/settings.json switches it on and off per kind of video.
"""
import glob
import json
import os
import pathlib
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image

import badge
import covers
import fx
import rig
import storyboard
import toyplan

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = pathlib.Path("work3d")
GRADE = "unsharp=5:5:0.35:5:5:0,eq=saturation=1.28:contrast=1.06:gamma=1.02,vignette=PI/10"
LONG = (24, 0.6667)     # long videos: drawn at 720p, and the figures move on every second picture like stop-motion toys (toyplan.STEP)
HOLES = 0.02          # share of missing pictures that may be bridged by the picture before


def on(kind):
    """toy/settings.json decides; TOY3D=1 or 0 overrules it (rehearsals)."""
    if os.environ.get("TOY3D") in ("0", "1"):
        return os.environ["TOY3D"] == "1"
    try:
        with open(os.path.join(HERE, "toy", "settings.json"), encoding="utf-8") as fh:
            return bool(json.load(fh).get(kind))
    except (OSError, ValueError, AttributeError):
        return False


def loudness(wav, frames, fps=toyplan.FPS):
    """How far the mouth is open in every picture (0..1), from the voice itself."""
    data, sr = fx.read_wav(str(wav))
    x = data[:, 0]
    hop = sr / fps
    rms = np.array([float(np.sqrt(np.mean(np.square(x[int(k * hop):int((k + 1) * hop)])) if int((k + 1) * hop) <= len(x) and hop else 0.0)) for k in range(frames)])
    top = float(np.percentile(rms[rms > 0.004], 88)) if (rms > 0.004).any() else 1.0
    lv = np.clip((rms / max(1e-6, top) - 0.10) / 0.90, 0, 1) ** 0.8
    return [round(float(v), 2) for v in lv]


def prepare(kind, scenes, voiced, cast, data, total, voice_wav, music, captions, sfx=(), busy=()):
    """Writes work3d/. captions(path, mute, plates) is the caption writer of the 2D pipeline; sfx: sounds of boxes that both looks share;
    busy: seconds in which a box stands on the picture (no name plate there)."""
    shutil.rmtree(DIR, ignore_errors=True)
    DIR.mkdir()
    short = kind == "short"
    fps, scale = (toyplan.FPS, toyplan.SCALE) if short else LONG
    levels = loudness(voice_wav, round(total * fps), fps)
    storyboard.board(scenes, data["title"], vertical=short)
    r = toyplan.build(scenes, voiced, cast, data["title"], data.get("brand", ""), data.get("cover_objects") or (), levels, vertical=short, fps=fps, scale=scale)
    if short:
        plates = [toyplan.plate_time(r["free"], total)]
    else:                                            # after the first fifth, and once more near the end
        plates = [toyplan.plate_time(r["free"], total, 0.17, 0.45, busy=busy), toyplan.plate_time(r["free"], total, 0.72, 0.95, busy=busy)]
    plates = [p for p in plates if p is not None]
    captions(DIR / "captions.ass", r["mute"], plates)
    fx.sfx_track(r["sfx"] + list(sfx) + [x for p in plates for x in badge.sounds(p)], total, DIR / "sfx.wav")
    shutil.copy(voice_wav, DIR / "voice.wav")
    shutil.copy(music, DIR / "bed.wav")
    cols = rig.brand_colors(data.get("brand"))
    dark = cols and sum(rig._hex(cols[0], (0, 0, 0, 255))[:3]) < 480
    finish = {"kind": kind, "total": total, "plates": plates, "covers": [list(c) for c in (data.get("covers") or [])[:2]], "name": data.get("name") or data.get("brand", ""),
              "badge": [list(rig._hex(cols[0], (225, 20, 30, 255))[:3]) if dark else [225, 20, 30], [255, 255, 255]], "title": data["title"]}
    (DIR / "finish.json").write_text(json.dumps(finish, ensure_ascii=False), encoding="utf-8")
    (DIR / "plan.json").write_text(json.dumps(r["plan"], ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    text = toyplan.describe(r["plan"])
    (DIR / "plan.txt").write_text(text + "\n", encoding="utf-8")
    print(f"3D plan: {len(r['plan']['shots']) - 1} shots, {r['plan']['frames']} pictures, plates at {plates}\n{text}")
    return r["plan"]


def parts(n=18):
    """[[from, to], ...] for the drawing machines; [] when there is nothing to draw."""
    try:
        plan = json.loads((DIR / "plan.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    total = plan["frames"] + plan.get("covers", 1)   # the last ones are the covers
    n = max(1, min(n, total // 20 or 1))
    edges = [round(total * k / n) for k in range(n + 1)]
    return [[a, b - 1] for a, b in zip(edges, edges[1:]) if b > a]


def wanted(plan):
    """The numbers of all pictures that are drawn (a shot with step 2 shows each of its pictures twice)."""
    out = set()
    for s in plan.get("shots") or [{"f0": 0, "n": plan["frames"]}]:
        if s["f0"] < plan["frames"]:
            out |= set(range(s["f0"], s["f0"] + s["n"], s.get("step", 1)))
    return out


def found(folder, frames, want=None):
    """Path per picture; short holes are bridged. None when too much is missing. want: the pictures that are drawn at all."""
    have = {int(pathlib.Path(p).stem): p for p in glob.glob(os.path.join(folder, "**", "*.*"), recursive=True) if p.endswith((".png", ".jpg")) and pathlib.Path(p).stem.isdigit() and os.path.getsize(p) > 5000}
    out, holes = [], 0
    for k in range(frames):
        if k in have:
            out.append(have[k])
            continue
        if want is not None and k not in want and k - 1 in have:
            out.append(have[k - 1])
            continue
        holes += want is None or k in want
        near = next((have[j] for d in range(1, 9) for j in (k - d, k + d) if j in have), None)
        if near is None:
            print("3D: picture", k, "and its neighbours are missing", file=sys.stderr)
            return None, have
        out.append(near)
    if holes > max(1, frames * HOLES):
        print(f"3D: {holes} of {frames} pictures are missing")
        return None, have
    if holes:
        print(f"3D: {holes} missing pictures bridged")
    return out, have


def missing(folder):
    """[(from, to), ...] of the pictures nobody delivered (a machine died): the last job draws a few of them itself."""
    plan = json.loads((DIR / "plan.json").read_text(encoding="utf-8"))
    want = wanted(plan)
    _files, have = found(folder, plan["frames"], want)
    gone = [k for k in range(plan["frames"] + plan.get("covers", 1)) if k not in have and (k in want or k >= plan["frames"])]
    out = []
    for k in gone:
        if out and k <= out[-1][1] + 2:
            out[-1][1] = k
        else:
            out.append([k, k])
    return out, len(gone)


def glide(img, w, h, zoom, q):
    """The camera move of a stop-motion shot, done on the finished picture 24 times a second: perfectly smooth while the figures
    move on twos. zoom: [size at the beginning, at the end, drift to the side]."""
    q = q * q * (3 - 2 * q)
    z = zoom[0] + (zoom[1] - zoom[0]) * q
    cw, ch = img.width / z, img.height / z
    x = (img.width - cw) * (0.5 + zoom[2] * (q - 0.5))
    y = (img.height - ch) * 0.42
    return img.transform((w, h), Image.AFFINE, (cw / w, 0, x, 0, ch / h, y), resample=Image.BICUBIC)


def assemble(folder):
    plan = json.loads((DIR / "plan.json").read_text(encoding="utf-8"))
    fin = json.loads((DIR / "finish.json").read_text(encoding="utf-8"))
    files, have = found(folder, plan["frames"], wanted(plan))
    if files is None:
        return 1
    w, h, fps, total = plan["w"], plan["h"], plan["fps"], fin["total"]
    name = "short.mp4" if fin["kind"] == "short" else "long.mp4"
    out = DIR / name
    smooth = "" if fps >= 24 else "fps=24,"
    fc = (f"[0:v]{smooth}{GRADE},{fx.subtitles_filter()}[v];" + fx.final_audio_filter(total, voice_lufs=-14, loop=fin["kind"] == "short"))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-i", "voice.wav",
           "-stream_loop", "-1", "-i", "bed.wav", "-i", "sfx.wav", "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-t", f"{total:.2f}",
           *fx.final_encode(fin["kind"]), name]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, cwd=DIR)
    plates = fin.get("plates") or []
    try:
        moves = [None] * len(files)
        for s in plan["shots"]:
            if s.get("zoom") and s["f0"] < len(files):
                for q in range(s["n"]):
                    moves[s["f0"] + q] = (s["zoom"], q / max(1, s["n"] - 1))
        last, img0 = None, None
        for k, p in enumerate(files):
            if p != last:
                last, img0 = p, Image.open(p).convert("RGB")
            img = img0
            if moves[k]:
                img = glide(img, w, h, *moves[k])
            elif img.size != (w, h):
                img = img.resize((w, h), Image.LANCZOS)
            else:
                img = img.copy()
            for plate in plates:
                if 0 <= k / fps - plate < badge.SEC:
                    img = badge.draw(img, k / fps - plate)
            proc.stdin.write(img.tobytes())
    finally:
        proc.stdin.close()
    if proc.wait() != 0:
        print("3D: the film could not be put together")
        return 1
    real = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)], capture_output=True, text=True).stdout.strip() or 0)
    if abs(real - total) > 0.4:
        print(f"3D: the film has the wrong length ({real:.1f} s instead of {total:.1f} s)")
        return 1
    os.makedirs("output", exist_ok=True)
    target = pathlib.Path("output") / name
    if target.exists():
        shutil.move(str(target), str(DIR / ("flat_" + name)))   # the 2D version, in case the 3D one fails the inspection
    shutil.move(str(out), str(target))
    for n, name in enumerate(["thumbnail_short.jpg"] if fin["kind"] == "short" else ["thumbnail_a.jpg", "thumbnail_b.jpg"]):
        still, words = have.get(plan["frames"] + n), (fin.get("covers") or [])[n:n + 1] or (fin.get("covers") or [])[:1]
        if not still or not words:
            continue
        try:
            flat = pathlib.Path("output") / name
            if flat.exists():
                shutil.copy(flat, DIR / ("flat_" + name))
            covers.draw_still(flat, Image.open(still).convert("RGB").resize((w, h), Image.LANCZOS), words[0][0], words[0][1], fin["name"], covers.palette_for(shift=2 * n),
                              (tuple(fin["badge"][0]), tuple(fin["badge"][1])))
        except Exception as e:  # noqa: BLE001  (the 2D cover stays)
            print("3D cover skipped:", str(e)[:160])
    mark("3d")
    print(f"3D film ready: {target} ({real:.1f} s, {len(files)} pictures)")
    return 0


def undo():
    """The 3D film did not pass the inspection: the 2D one comes back."""
    for name in ("short.mp4", "long.mp4", "thumbnail_short.jpg", "thumbnail_a.jpg", "thumbnail_b.jpg"):
        flat = DIR / ("flat_" + name)
        if flat.exists():
            shutil.move(str(flat), os.path.join("output", name))
            print("back to 2D:", name)
    mark("2d")


def mark(look):
    """Notes in the production log how this video was drawn: the numbers will show what viewers prefer."""
    import learn
    items = learn.load()
    if items:
        items[-1]["look"] = look
        learn.save(items)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "parts":
        p = parts(int(sys.argv[2]) if len(sys.argv) > 2 else 18)
        print("parts=" + json.dumps(p))
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
                fh.write("parts=" + json.dumps(p) + "\n")
    elif what == "assemble":
        try:
            sys.exit(assemble(sys.argv[2] if len(sys.argv) > 2 else "frames"))
        except Exception as e:  # noqa: BLE001
            print("3D stopped:", repr(e)[:300])
            sys.exit(1)
    elif what == "undo":
        undo()
    elif what == "missing":       # prints "from to" per line, nothing when all is there or far too much is gone
        try:
            rows, n = missing(sys.argv[2] if len(sys.argv) > 2 else "frames")
            if 0 < n <= 130:
                print("\n".join(f"{a} {b}" for a, b in rows))
            print(f"3D: {n} pictures missing", file=sys.stderr)
        except Exception as e:  # noqa: BLE001
            print("3D:", repr(e)[:200], file=sys.stderr)
