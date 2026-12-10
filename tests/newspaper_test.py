"""Spinning newspaper headline: right size, right length, joins the scene without changing its length."""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import newspaper  # noqa: E402
import studio  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


tmp = tempfile.mkdtemp()
p = newspaper.draw_paper("A very long headline that must wrap onto several lines without falling off the page",
                         "June 2000", 500, 610)
check("paper drawn at the asked size", p.size == (500, 610) and p.mode == "RGBA")
news = os.path.join(tmp, "news.mp4")
ev = newspaper.segment("Blockbuster says no to Netflix", 2.0, news, 640, 360)
check("news clip 2 s long", abs(studio.video_seconds(news) - 2.0) < 0.1)
check("whoosh then a thud when it lands", [k for _, k in ev] == ["whoosh", "boom"])
scene_clip = os.path.join(tmp, "scene.mp4")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=640x360:d=5:r=30", "-c:v", "libx264",
                "-pix_fmt", "yuv420p", scene_clip], check=True)
out = newspaper.with_headline(scene_clip, news, 2.0, os.path.join(tmp, "joined.mp4"))
check("scene keeps its length with the paper first", abs(studio.video_seconds(out) - 5.0) < 0.1)
check("paper stays readable, never most of a scene", newspaper.headline_seconds(3) == 1.4
      and newspaper.headline_seconds(20) == 2.6)
vert = os.path.join(tmp, "v.mp4")
newspaper.segment("Short format", 1.5, vert, 360, 640)
check("vertical clip for Shorts", abs(studio.video_seconds(vert) - 1.5) < 0.1)
sys.exit(1 if FAILS else 0)
