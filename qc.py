"""Quality control: checks the finished video BEFORE it is delivered or uploaded.

    python qc.py short|long      -> exit 0 = good, exit 1 = serious problem, exit 2 = only small flaws
    (the workflow remakes the video; on the last attempt small flaws are accepted so a day is never lost)

Checks: file exists, right size/shape, length in range, video + audio streams (sound as long as the picture),
loudness, no long silence,
no long black or frozen picture, thumbnails present (long), title/description present.
"""
import json
import os
import re
import subprocess
import sys

import fx

OUT = "output"
RULES = {
    # Shorts may run up to 3 minutes; ours aim at ~37 s (the owner's rule since 24 Dec 2026: nobody may look away), and a
    # few seconds over must never fail a finished video
    "short": dict(video="short.mp4", w=1080, h=1920, min_s=20, max_s=75),
    "long": dict(video="long.mp4", w=1920, h=1080, min_s=240, max_s=900),
}


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path],
                       capture_output=True, text=True)
    return json.loads(r.stdout or "{}")


def ffmpeg_log(args):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats"] + args + ["-f", "null", "-"], capture_output=True,
                       text=True)
    return r.stderr


SOFT = ("silent gap", "too quiet", "black picture", "frozen picture")


def check(kind):
    rule = RULES[kind]
    problems = []
    path = os.path.join(OUT, rule["video"])
    if not os.path.exists(path) or os.path.getsize(path) < 200_000:
        return [f"{rule['video']} missing or too small"]
    info = probe(path)
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    dur = float(info.get("format", {}).get("duration", 0) or 0)
    if not v:
        problems.append("no video stream")
    elif int(v.get("width", 0)) * rule["h"] != int(v.get("height", 0)) * rule["w"] or int(v.get("width", 0)) < rule["w"]:     # 1080p (2D) or 4K (3D)
        problems.append(f"wrong size {v.get('width')}x{v.get('height')}")
    if not a:
        problems.append("no audio stream")
    if v and a:  # 18 Dec 2026: every video's sound stopped ~2.9 s before its picture (the last line was lost)
        vd, ad = float(v.get("duration") or dur or 0), float(a.get("duration") or 0)
        if ad and vd - ad > 0.5:
            problems.append(f"sound ends {vd - ad:.1f}s before the picture")
    if not rule["min_s"] <= dur <= rule["max_s"]:
        problems.append(f"length {dur:.0f}s outside {rule['min_s']}-{rule['max_s']}s")
    if a:
        log = ffmpeg_log(["-i", path, "-vn", "-af", "silencedetect=noise=-45dB:d=2.5,ebur128", "-ac", "1"])
        sil = [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", log)]
        if sil and max(sil) > 3.0:
            problems.append(f"silent gap of {max(sil):.1f}s")
        m = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
        if m and float(m[-1]) < -24:
            problems.append(f"too quiet ({m[-1]} LUFS)")
    if v:
        log = ffmpeg_log(["-i", fx.light(path), "-an", "-vf", "fps=10,scale=320:-2,blackdetect=d=1.0:pix_th=0.06,"
                          "freezedetect=n=0.002:d=5"])
        blacks = [float(x) for x in re.findall(r"black_duration:([\d.]+)", log)]
        if blacks and max(blacks) > 1.0:
            problems.append(f"black picture for {max(blacks):.1f}s")
        frozen = [float(x) for x in re.findall(r"freeze_duration: ([\d.]+)", log)]
        if frozen and max(frozen) > 9.0:
            problems.append(f"frozen picture for {max(frozen):.1f}s")
    try:
        meta = json.load(open(os.path.join(OUT, "meta.json"), encoding="utf-8"))
        if len(str(meta.get("title", "")).strip()) < 10:
            problems.append("title missing")
        if len(str(meta.get("description", "")).strip()) < 40:
            problems.append("description missing")
        if kind == "long":
            th = os.path.join(OUT, meta.get("thumbnail") or "thumbnail_a.jpg")
            if not os.path.exists(th) or os.path.getsize(th) < 20_000:
                problems.append("thumbnail missing")
    except Exception as e:  # noqa: BLE001
        problems.append(f"meta.json unreadable: {e}")
    return problems


if __name__ == "__main__":
    kind = sys.argv[1] if len(sys.argv) > 1 else "short"
    found = check(kind)
    try:  # for the studio's CEO decision (studio.py)
        with open(os.path.join(OUT, "qc_report.json"), "w", encoding="utf-8") as fh:
            json.dump({"problems": found}, fh)
    except OSError:
        pass
    if found:
        soft_only = all(p.startswith(SOFT) for p in found)
        print("QUALITY CHECK " + ("FLAWS" if soft_only else "FAILED") + ":", "; ".join(found))
        sys.exit(2 if soft_only else 1)
    print("QUALITY CHECK PASSED")
