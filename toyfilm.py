"""The bridge between the daily video and the toy studio (3D).

    main.py  -> prepare(): everything the 3D film needs goes to work3d/ (plan, captions, voice, music, sounds)
    python toyfilm.py parts [n]          which pictures each drawing machine makes (for the workflow matrix)
    python toyfilm.py piece FRAMES A B   on a drawing machine, after toy/film.py: its pictures get cuts, captions, plate and colours
                                         and become a finished piece of the film in full size (4K, 60 pictures a second)
    python toyfilm.py failed             notes that the 3D film did not come (after that a lighter profile is tried)
    python toyfilm.py assemble FRAMES    pieces + sound -> output/short.mp4; exit code 1 = the 2D video stays

The 2D video is always finished first and is what goes out when anything here fails: the channel never misses a day because
of the 3D studio. toy/settings.json switches it on and off per kind of video.
"""
import glob
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image

import badge
import covers
import cuts
import fx
import prepublish
import rig
import storyboard
import toyplan
import variety

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = pathlib.Path("work3d")
GRADE = "unsharp=5:5:0.35:5:5:0,eq=saturation=1.28:contrast=1.06:gamma=1.02,vignette=PI/10"
ENCODE = {"short": ("medium", "19", "90M"), "long": ("veryfast", "21", "26M")}      # x264: speed, quality, upper limit (a long film must stay under 2 GB)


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
    """How far the mouth is open in every picture (0..1), from the voice itself: 60 ms around the moment, so that lips do not tremble."""
    data, sr = fx.read_wav(str(wav))
    x = np.concatenate([[0.0], np.cumsum(np.square(data[:, 0], dtype=np.float64))])
    at = (np.arange(frames) + 0.5) / fps * sr
    lo, hi = np.clip(at - 0.03 * sr, 0, len(x) - 1).astype(int), np.clip(at + 0.03 * sr, 0, len(x) - 1).astype(int)
    rms = np.sqrt(np.maximum(0, x[hi] - x[lo]) / np.maximum(1, hi - lo))
    top = float(np.percentile(rms[rms > 0.004], 88)) if (rms > 0.004).any() else 1.0
    lv = np.clip((rms / max(1e-6, top) - 0.10) / 0.90, 0, 1) ** 0.8
    return [round(float(v), 2) for v in lv]


def prepare(kind, scenes, voiced, cast, data, total, voice_wav, music, captions, sfx=(), busy=()):
    """Writes work3d/. captions(path, mute, plates) is the caption writer of the 2D pipeline; sfx: sounds of boxes that both looks share;
    busy: seconds in which a box stands on the picture (no name plate there)."""
    shutil.rmtree(DIR, ignore_errors=True)
    DIR.mkdir()
    short = kind == "short"
    look = profile(kind)
    levels = loudness(voice_wav, round(total * toyplan.PROFILES[look]["fps"]), toyplan.PROFILES[look]["fps"])
    storyboard.board(scenes, data["title"], vertical=short)
    r = toyplan.build(scenes, voiced, cast, data["title"], data.get("brand", ""), data.get("cover_objects") or (), levels, vertical=short, profile=look, cover_lines=data.get("covers") or ())
    if short:
        plates = [toyplan.plate_time(r["free"], total)]
    else:                                            # after the first fifth, and once more near the end
        plates = [toyplan.plate_time(r["free"], total, 0.17, 0.45, busy=busy), toyplan.plate_time(r["free"], total, 0.72, 0.95, busy=busy)]
    plates = [p for p in plates if p is not None]
    data["_hook_end"] = r["hook_end"]
    captions(DIR / "captions.ass", r["mute"], plates)
    fx.sfx_track(r["sfx"] + list(sfx) + [x for p in plates for x in badge.sounds(p)], total, DIR / "sfx.wav")
    shutil.copy(voice_wav, DIR / "voice.wav")
    shutil.copy(music, DIR / "bed.wav")
    cols = rig.brand_colors(data.get("brand"))
    dark = cols and sum(rig._hex(cols[0], (0, 0, 0, 255))[:3]) < 480
    finish = {"kind": kind, "total": total, "plates": plates, "covers": [list(c) for c in (data.get("covers") or [])[:2]], "name": data.get("name") or data.get("brand", ""),
              "badge": [list(rig._hex(cols[0], (225, 20, 30, 255))[:3]) if dark else [225, 20, 30], [255, 255, 255]], "title": data["title"]}
    finish["style"] = r["style"]
    (DIR / "finish.json").write_text(json.dumps(finish, ensure_ascii=False), encoding="utf-8")
    (DIR / "plan.json").write_text(json.dumps(r["plan"], ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    text = toyplan.describe(r["plan"])
    (DIR / "plan.txt").write_text(text + "\n", encoding="utf-8")
    print(f"3D plan: {len(r['plan']['shots']) - 1} shots, {r['plan']['frames']} pictures ({look}), {r['plan']['frames'] // r['plan']['base']} of them drawn, plates at {plates}\n{text}")
    return r["plan"]


def _plan():
    return json.loads((DIR / "plan.json").read_text(encoding="utf-8"))


def seams(plan):
    """Pictures at which a machine may begin: on the grid of drawn pictures, and never while a cut is still being played."""
    base, out = max(1, plan.get("base", 1)), []
    for s in plan.get("shots") or [{"f0": 0, "n": plan["frames"]}]:
        if s["f0"] < plan["frames"]:
            first = -(-max(cuts.LONGEST + 1, base) // base) * base
            out += list(range(s["f0"] + first, s["f0"] + s["n"], base))
    return out


def parts(n=18):
    """[[from, to], ...] for the drawing machines; [] when there is nothing to draw."""
    try:
        plan = _plan()
    except (OSError, ValueError):
        return []
    total = plan["frames"] + plan.get("covers", 1)   # the last ones are the covers
    n = max(1, min(n, total // 60 or 1))
    good, edges = seams(plan), [0]
    for k in range(1, n):
        want = total * k / n
        near = min((x for x in good if x > edges[-1]), key=lambda x: abs(x - want), default=None)
        if near:
            edges.append(near)
    edges.append(total)
    out = [[a, b - 1] for a, b in zip(edges, edges[1:]) if b > a]
    (DIR / "parts.json").write_text(json.dumps(out), encoding="utf-8")       # (missing() needs the same division)
    return out


def _size(plan):
    """(drawn size, size of the film)"""
    s = plan.get("scale", 1.0)
    return (int(plan["w"] * s) // 2 * 2, int(plan["h"] * s) // 2 * 2), tuple(plan.get("out") or (plan["w"], plan["h"]))


def _pictures(folder, a, b, w, h):
    """The drawn pictures a..b, one after the other, from the small films of toy/film.py."""
    have = sorted((int(m[1]), int(m[2]), p) for p in glob.glob(os.path.join(folder, "raw", "*.mkv")) for m in [re.match(r"(\d+)_(\d+)\.mkv$", os.path.basename(p))] if m)
    at, size = a, w * h * 3
    for f0, n, p in have:
        if f0 != at:
            raise ValueError(f"picture {at} is missing")
        proc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", p, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        for k in range(n):
            buf = proc.stdout.read(size)
            if len(buf) != size:
                raise ValueError(f"{p} ends after {k} pictures")
            yield at, np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            at += 1
        proc.stdout.close()
        proc.wait()
    if at != b + 1:
        raise ValueError(f"picture {at} is missing")


def piece(folder, a, b):
    """The pictures a..b (all drawn here) become a finished piece of the film: cuts, plate, colours, full size, captions."""
    plan, fin = _plan(), json.loads((DIR / "finish.json").read_text(encoding="utf-8"))
    b = min(b, plan["frames"] - 1)
    if a > b:
        return 0
    (w, h), (ow, oh) = _size(plan)
    fps = plan["fps"]
    starts = {s["f0"]: s for s in plan["shots"]}
    plates = fin.get("plates") or []
    os.makedirs(folder, exist_ok=True)
    out = os.path.join(os.path.abspath(folder), f"piece_{a:06d}_{b - a + 1}.mp4")
    speed, crf, top = ENCODE[fin["kind"]]
    vf = (f"setpts=PTS+{a / fps:.6f}/TB,scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv444p,{GRADE},scale={ow}:{oh}:flags=lanczos,"
          f"{fx.subtitles_filter()},format=yuv420p,setpts=PTS-STARTPTS")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-vf", vf,
           "-c:v", "libx264", "-preset", speed, "-tune", "animation", "-crf", crf, "-maxrate", top, "-bufsize", f"{2 * int(top[:-1])}M",
           "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", str(2 * fps), "-bf", "2", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
           "-video_track_timescale", "15360", out + ".part.mp4"]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, cwd=DIR)
    old = last = kind = None
    since = n = 0
    try:
        for k, img in _pictures(folder, a, b, w, h):
            if k in starts and k > 0:
                kind, old, since = (starts[k].get("cut") or "cut") if last is not None else "cut", last, 0
            last = img
            if kind and since < cuts.length(kind, fps):
                img = cuts.draw(kind, old, img, (since + 0.5) / cuts.length(kind, fps), [tuple(c) for c in plan.get("bands") or []] or ((255, 255, 255),))
                since += 1
            else:
                old = kind = None
            plate = next((p for p in plates if 0 <= k / fps - p < badge.SEC), None)
            if plate is not None:
                img = np.asarray(badge.draw(Image.fromarray(img).copy(), k / fps - plate))
            proc.stdin.write(img.tobytes())
            n += 1
    finally:
        proc.stdin.close()
        bad = proc.wait()
    if bad or n != b - a + 1:
        print(f"3D: the piece {a}..{b} could not be finished")
        return 1
    os.replace(out + ".part.mp4", out)
    shutil.rmtree(os.path.join(folder, "raw"), ignore_errors=True)
    print(f"PIECE {a}..{b}: {n} pictures {ow}x{oh}, {os.path.getsize(out) / 1e6:.0f} MB")
    return 0


def found(folder, frames):
    """[(first picture, number, path)] without gaps from the first to the last picture; None when a piece is missing. And the covers."""
    have, stills = [], {}
    for p in glob.glob(os.path.join(folder, "**", "*.*"), recursive=True):
        m = re.match(r"piece_(\d+)_(\d+)\.mp4$", os.path.basename(p))
        if m and os.path.getsize(p) > 5000:
            have.append((int(m[1]), int(m[2]), p))
        elif re.match(r"\d+\.(jpg|png)$", os.path.basename(p)) and os.path.getsize(p) > 5000:
            stills[int(pathlib.Path(p).stem)] = p
    out, at = [], 0
    for f0, n, p in sorted(have, key=lambda x: (x[0], -x[1])):
        if f0 < at:
            continue                        # the same piece twice
        if f0 > at:
            return None, stills
        out.append((f0, n, p))
        at += n
    return (out if at == frames else None), stills


def missing(folder):
    """[[from, to], ...] of the parts nobody delivered (a machine died): the last job draws one or two of them itself."""
    plan, out = _plan(), []
    _files, stills = found(folder, plan["frames"])
    names = {int(m[1]): int(m[2]) for p in glob.glob(os.path.join(folder, "**", "piece_*.mp4"), recursive=True) for m in [re.match(r"piece_(\d+)_(\d+)\.mp4$", os.path.basename(p))] if m}
    asked = json.loads((DIR / "parts.json").read_text(encoding="utf-8")) if (DIR / "parts.json").exists() else parts()
    for a, b in asked:
        film = min(b, plan["frames"] - 1)
        if a <= film and names.get(a) != film - a + 1:
            out.append([a, b])
        elif any(k not in stills for k in range(max(a, plan["frames"]), b + 1)):
            out.append([max(a, plan["frames"]), b])
    return out


def assemble(folder):
    plan, fin = _plan(), json.loads((DIR / "finish.json").read_text(encoding="utf-8"))
    files, stills = found(folder, plan["frames"])
    if files is None:
        print("3D: pieces are missing")
        return 1
    fps, total = plan["fps"], fin["total"]
    name = "short.mp4" if fin["kind"] == "short" else "long.mp4"
    out = DIR / name
    (DIR / "pieces.txt").write_text("".join(f"file '{os.path.abspath(p)}'\n" for _a, _n, p in files), encoding="utf-8")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "pieces.txt", "-i", "voice.wav", "-stream_loop", "-1", "-i", "bed.wav", "-i", "sfx.wav",
           "-filter_complex", fx.final_audio_filter(total, voice_lufs=-14, loop=fin["kind"] == "short"), "-map", "0:v", "-map", "[a]", "-c:v", "copy",
           "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", name]
    if subprocess.run(cmd, cwd=DIR).returncode != 0:
        print("3D: the film could not be put together")
        return 1
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,nb_frames,duration,width,height", "-of", "json", str(out)], capture_output=True, text=True).stdout or "{}")
    v = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    real, n = float(v.get("duration") or 0), int(v.get("nb_frames") or 0)
    if n != plan["frames"] or abs(real - total) > 0.4:
        print(f"3D: the film has the wrong length ({real:.2f} s, {n} pictures instead of {total:.2f} s, {plan['frames']})")
        return 1
    os.makedirs("output", exist_ok=True)
    target = pathlib.Path("output") / name
    if target.exists():
        shutil.move(str(target), str(DIR / ("flat_" + name)))   # the 2D version, in case the 3D one fails the inspection
    shutil.move(str(out), str(target))
    for k, jpg in enumerate(COVERS[fin["kind"]]):
        try:
            flat = pathlib.Path("output") / jpg
            if flat.exists():
                shutil.copy(flat, DIR / ("flat_" + jpg))
            words = (fin.get("covers") or [])[k:k + 1] or (fin.get("covers") or [])[:1]
            _cover(plan, fin, stills, k, words[0] if words else prepublish.safe_words(fin["name"], fin["title"]))
        except Exception as e:  # noqa: BLE001  (the 2D cover stays)
            print("3D cover skipped:", str(e)[:160])
    mark("3d")
    variety.note(fin.get("style") or {})
    print(f"3D film ready: {target} ({real:.1f} s, {n} pictures, {v.get('width')}x{v.get('height')}, {os.path.getsize(target) / 1e6:.0f} MB)")
    return 0


COVERS = {"short": ["thumbnail_short.jpg"], "long": ["thumbnail_a.jpg", "thumbnail_b.jpg"]}


def _cover(plan, fin, stills, k, words):
    """Paints cover k on its 3D picture. False when the picture is missing."""
    still = stills.get(plan["frames"] + k)
    if not still:
        return False
    shot = [s for s in plan["shots"] if s["f0"] == plan["frames"] + k][0]
    with Image.open(still) as im:
        pic = im.convert("RGB").resize((plan["w"], plan["h"]), Image.LANCZOS)
    covers.draw_still(pathlib.Path("output") / COVERS[fin["kind"]][k], pic, words[0], words[1], fin["name"], covers.palette_for(shift=2 * k), (tuple(fin["badge"][0]), tuple(fin["badge"][1])),
                      side="right" if shot.get("side") == "left" else "left")
    return True


def cover_again(file, words, folder="frames"):
    """The publishing gate refused the words of a cover: the same 3D picture with other ones. Returns its measurements or None."""
    if not (DIR / "plan.json").exists() or not (DIR / "finish.json").exists():
        return None
    plan, fin = _plan(), json.loads((DIR / "finish.json").read_text(encoding="utf-8"))
    if file not in COVERS[fin["kind"]]:
        return None
    _files, stills = found(folder, plan["frames"])
    if not _cover(plan, fin, stills, COVERS[fin["kind"]].index(file), words):
        return None
    return json.loads((pathlib.Path("output") / "cover_report.json").read_text(encoding="utf-8")).get(file)


def undo():
    """The 3D film did not pass the inspection: the 2D one comes back."""
    for name in ("short.mp4", "long.mp4", "thumbnail_short.jpg", "thumbnail_a.jpg", "thumbnail_b.jpg"):
        flat = DIR / ("flat_" + name)
        if flat.exists():
            shutil.move(str(flat), os.path.join("output", name))
            print("back to 2D:", name)
    mark("2d")


def mark(look, **more):
    """Notes in the production log how this video was drawn: the numbers will show what viewers prefer."""
    import learn
    items = learn.load()
    if items:
        items[-1].update(look=look, **more)
        learn.save(items)


def failed(drew=True):
    """The 3D film did not come: the note makes profile() choose a lighter one next time, and the message to the phone says it.
    drew=False: there was no plan at all (that has nothing to do with the size of the picture)."""
    mark("2d", **({"tried3d": True} if drew else {}))
    (pathlib.Path("output") / "note_3d.txt").write_text("3D film bu kez olmadı, video 2D çıktı.\n", encoding="utf-8")
    print("noted: 3D failed")


LADDER = ("4k60", "hd60", "hd30")


def step(films, start=0, trial=6):
    """Which step of the ladder is next. Two failed 3D films in a row: one step lighter. After `trial` good films the better picture gets
    one new chance; if that fails, it is the lighter one again at once. (Until 25 Dec 2026 one good film was enough to go back, so with
    machines that had become too slow two of three videos would have come out in 2D.)"""
    k, bad, good, chance = start, 0, 0, False
    for x in films:
        if x["look"] == "2d":
            if not x.get("tried3d"):
                continue
            bad, good = bad + 1, 0
            if bad >= (1 if chance else 2) and k < len(LADDER) - 1:
                k, bad = k + 1, 0
            chance = False
        else:
            bad, good, chance = 0, good + 1, False
            if k > start and good >= trial:
                k, good, chance = k - 1, 0, True
    return k


def profile(kind):
    """How big and how smooth (toyplan.PROFILES): what toy/settings.json says, lighter when the films fail (step). PROFILE3D overrules
    it (rehearsals)."""
    want = os.environ.get("PROFILE3D", "")
    if not want:
        try:
            with open(os.path.join(HERE, "toy", "settings.json"), encoding="utf-8") as fh:
                want = (json.load(fh).get("profile") or {}).get(kind, "")
        except (OSError, ValueError, AttributeError):
            want = ""
    want = want if want in toyplan.PROFILES else "4k60"
    if not os.environ.get("PROFILE3D"):
        try:
            import learn
            want = LADDER[step([x for x in learn.load() if x.get("kind") == kind and x.get("look")], LADDER.index(want))]
        except Exception as e:  # noqa: BLE001
            print("3D history not readable:", str(e)[:80])
    return want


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
    elif what == "failed":
        failed()
    elif what == "piece":
        try:
            sys.exit(piece(sys.argv[2], int(sys.argv[3]), int(sys.argv[4])))
        except Exception as e:  # noqa: BLE001
            print("3D piece stopped:", repr(e)[:300])
            sys.exit(1)
    elif what == "missing":       # prints "from to" per line, nothing when all is there or too much is gone
        try:
            rows = missing(sys.argv[2] if len(sys.argv) > 2 else "frames")
            if 0 < len(rows) <= 2:
                print("\n".join(f"{a} {b}" for a, b in rows))
            print(f"3D: {len(rows)} parts missing", file=sys.stderr)
        except Exception as e:  # noqa: BLE001
            print("3D:", repr(e)[:200], file=sys.stderr)
