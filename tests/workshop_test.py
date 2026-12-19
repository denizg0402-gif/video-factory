"""The repair workshop: each worker finds its flaw, safe repairs happen, a serious flaw sends the video back."""
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import analyst  # noqa: E402
import workshop  # noqa: E402

FAILS = []


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)


def ff(*args):
    subprocess.run(["ffmpeg", "-y", "-v", "error", *args], check=True)


def make(folder, video_src, audio_s=10, meta=None):
    os.makedirs(folder, exist_ok=True)
    v = os.path.join(folder, "short.mp4")
    ff("-f", "lavfi", "-i", video_src, "-f", "lavfi", "-i", f"sine=f=330:r=44100:d={audio_s}",
       "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
       "-c:a", "aac", v)
    m = {"video": "short.mp4", "title": "How a Tiny Doll Sparked Store Riots in 1983",
         "description": "x" * 300, "tags": ["cabbage patch"]}
    m.update(meta or {})
    with open(os.path.join(folder, "meta.json"), "w", encoding="utf-8") as fh:
        json.dump(m, fh)
    return folder


root = tempfile.mkdtemp()
analyst.HISTORY = os.path.join(root, "history.json")  # never the real file
# a picture that keeps moving (so the freeze worker stays quiet)
MOVING = "testsrc2=s=320x568:r=30:d=12"

clean = make(os.path.join(root, "clean"), MOVING, audio_s=12)
check("a clean video is approved", workshop.main(["", "short", clean]) == 0)
rep = json.load(open(os.path.join(clean, "workshop_report.json")))
check("every department head reports", {"sound", "picture", "images", "packaging"} <= set(rep["heads"]))

short_sound = make(os.path.join(root, "cut"), MOVING, audio_s=9)
code = workshop.main(["", "short", short_sound])
v, a = workshop.durations(os.path.join(short_sound, "short.mp4"))
check("sound that stops early is repaired (picture copied, not re-rendered)", code == 0 and v - a <= 0.3)

black = make(os.path.join(root, "black"), "testsrc2=s=320x568:r=30:d=12,drawbox=c=black:t=fill:"
             "enable='between(t,4,6.5)'", audio_s=12)
check("2.5 s of black picture in the middle sends the video back", workshop.main(["", "short", black]) == 1)

flash = make(os.path.join(root, "flash"), "color=c=black:s=320x568:r=30:d=12,drawbox=c=white:t=fill:"
             "enable='lt(mod(t,0.2),0.1)*between(t,3,5)'", audio_s=12)
f = workshop.w_flash(os.path.join(flash, "short.mp4"), "short")
check("rapid flashing is reported (photosensitive safety)", f["level"] == "minor" and "yanıp" in f["note"])

pk = make(os.path.join(root, "pack"), MOVING, audio_s=12,
          meta={"title": "The 2.4\u202fMillion Booklet  Blitz.", "tags": [f"tag number {i}" for i in range(80)]})
workshop.main(["", "short", pk])
m = json.load(open(os.path.join(pk, "meta.json")))
check("packaging: odd spaces, double spaces and the full stop leave the title",
      m["title"] == "The 2.4 Million Booklet Blitz")
check("packaging: tags cut under YouTube's 500-character limit",
      sum(len(t) + 3 for t in m["tags"]) <= 500 and len(m["tags"]) < 80)

broken = os.path.join(root, "broken")
os.makedirs(broken)
check("no video file = serious, but the workshop itself never crashes",
      workshop.main(["", "short", broken]) == 1)

sys.exit(1 if FAILS else 0)
