"""The studio's inspectors and CEO decision with made-up videos (no network). Run: python tests/studio_test.py"""
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image, ImageDraw  # noqa: E402

import studio  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


def make_video(path, seconds):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=blue:s=320x240:d={seconds}",
                    "-c:v", "libx264", "-preset", "ultrafast", path], check=True)


def good_thumb(path):
    im = Image.new("RGB", (1280, 720), (20, 90, 200))
    d = ImageDraw.Draw(im)
    for i in range(0, 1280, 80):
        d.rectangle([i, 400, i + 40, 720], fill=(250, 200, 30))
    d.rectangle([60, 60, 700, 260], fill=(255, 255, 255))
    d.rectangle([90, 100, 650, 220], fill=(10, 10, 10))
    im.save(path, quality=90)


def setup(kind, seconds, title="How LEGO Nearly Went Bankrupt", producer=7.2, unverified=0, thumb="good"):
    out = tempfile.mkdtemp()
    video = "long.mp4" if kind == "long" else "short.mp4"
    make_video(os.path.join(out, video), seconds)
    desc = ("LEGO was weeks from running out of money in 2003. Here is how a toy company with too many ideas "
            "found its way back.\n\n0:00 Intro\n1:10 The crisis\n\n#business #brandstory")
    if kind == "short":
        desc += " #shorts"
    meta = {"kind": kind, "title": title, "description": desc, "tags": ["LEGO", "business", "toys", "history",
                                                                       "brand story", "bankruptcy"],
            "thumbnail": "thumbnail_a.jpg" if kind == "long" else None, "video": video,
            "localizations": {"es": {"title": "x", "description": ""}}}
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"))
    if kind == "long":
        p = os.path.join(out, "thumbnail_a.jpg")
        if thumb == "good":
            good_thumb(p)
        else:
            Image.new("RGB", (1280, 720), (25, 25, 28)).save(p)
    s = studio.Studio(kind, out)
    s.log("content", "Senarist", "ok", "9 scenes", topic="LEGO's 2003 crisis")
    s.log("quality", "Yapımcı", "ok", "scores", producer_overall=producer)
    s.log("quality", "Kaynak + web kontrolü", "ok", "", unverified=unverified)
    return out


out = setup("short", 40)
d, holds, warns = studio.decide("short", out)
check("good Short is published", d == "publish" and not holds)
summ = open(os.path.join(out, "studio_summary.txt"), encoding="utf-8").read()
check("Turkish summary written", "GENEL MÜDÜR: ONAYLANDI" in summ and "yapımcı puanı 7.2/10" in summ)
check("decision stored for the uploader", json.load(open(os.path.join(out, "meta.json")))["hold"] == [])

d, holds, _ = studio.decide("short", setup("short", 40, producer=3.9))
check("weak script is held", d == "hold" and any("yapımcı" in h for h in holds))
d, holds, _ = studio.decide("short", setup("short", 40, title=""))
check("missing title is held", d == "hold" and "başlık yok" in holds)
d, holds, _ = studio.decide("short", setup("short", 12))
check("too short Short is held", d == "hold")
d, holds, _ = studio.decide("short", setup("short", 40, unverified=7))
check("many unconfirmed facts are held", d == "hold")
d, holds, warns = studio.decide("short", setup("short", 80))
check("80 s Short only warned", d == "publish" and any("hedeften uzun" in w for w in warns))

d, holds, warns = studio.decide("long", setup("long", 560))
check("good long video published", d == "publish")
d, holds, warns = studio.decide("long", setup("long", 560, thumb="dark"))
check("dark thumbnail warned, not held", d == "publish" and any("karanlık" in w for w in warns))
w, score = studio.inspect_thumbnail(None)
check("missing thumbnail scores 0", score == 0)
d, holds, _ = studio.decide("long", setup("long", 200))
check("3-minute long video held", d == "hold")

still = os.path.join(tempfile.mkdtemp(), "still.mp4")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=320x240:d=20", "-c:v", "libx264",
                "-preset", "ultrafast", still], check=True)
w, sc = studio.inspect_frames(still, 20)
check("black, frozen video found by the frame inspector", sc is not None and sc <= 2 and len(w) == 3)
moving = os.path.join(tempfile.mkdtemp(), "moving.mp4")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:d=20:r=10", "-c:v", "libx264",
                "-preset", "ultrafast", moving], check=True)
w, sc = studio.inspect_frames(moving, 20)
check("moving, bright video passes the frame inspector", sc == 10 and not w)
f, w, sc = studio.inspect_metadata({"title": "YOU WON'T BELIEVE THIS INSANE CRAZY STORY " * 3, "description": "x",
                                    "tags": []}, "long")
check("bad metadata found", "açıklama yok" in f and "başlık 100 karakterden uzun" in f and sc <= 2)
h, w = studio.inspect_policy({"title": "How Netflix Killed Blockbuster", "description": "A true story."},
                             "The plan was a massacre of margins. Heroin chic ads. Nazi-era factory.",
                             ["How Netflix Killed Blockbuster!", "Kodak's Big Miss"])
check("business talk allowed, narration words and a repeated title warned",
      not h and any("anlatımda" in x for x in w) and any("benziyor" in x for x in w))
h, w = studio.inspect_policy({"title": "The Cocaine Deal That Built a Soda Empire", "description": "x"})
check("ad-unfriendly title held", h and "cocaine" in h[0])
# pacing: how often the picture changes, and the longest still stretch
n, rate, longest, at = studio.pacing([2.0, 4.5, 7.0, 9.0, 21.0, 23.0], 30.0)
check("pacing measured", n == 6 and rate == 2.0 and longest == 12.0 and at == 9.0)
pv = os.path.join(tempfile.mkdtemp(), "still.mp4")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=320x180:d=12", "-pix_fmt",
                "yuv420p", pv], check=True)
w, pace = studio.inspect_pacing("short", pv, 12.0)
check("a picture that never changes is flagged", pace.get("changes") == 0 and len(w) == 2)
broken = tempfile.mkdtemp()
try:
    studio.decide("short", broken)
    check("missing meta raises (caught by the CLI)", False)
except OSError:
    check("missing meta raises (caught by the CLI)", True)
print(json.dumps({"failed": FAILS}))
sys.exit(1 if FAILS else 0)
