"""Listens to women's voices of Kokoro (Apache 2.0) with one of our own stories, exactly the way the daily videos read. Nothing is published.
tests/voice_trigger.txt: "woman S02_play_doh"  -> voice/woman_*.m4a in the release "lab"; the voice files go to toy/voices/."""
import os
import pathlib
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import library  # noqa: E402
import voicebox  # noqa: E402

line = open("tests/voice_trigger.txt", encoding="utf-8").read()
story = (re.findall(r"[SL]0\d_[a-z_]*", line) or ["S02_play_doh"])[0]
story = next(f for f in os.listdir("library") if f.startswith(story[:3]))
scenes = [s for c in library.load(os.path.join("library", story))["chapters"] for s in c["scenes"]][:8]
out = pathlib.Path("voice")
out.mkdir(exist_ok=True)
words = sum(len(s["narration"].split()) for s in scenes)
os.makedirs("toy/voices", exist_ok=True)
for v in re.findall(r"\b[ab]f_[a-z]+", line) or ["af_heart", "af_bella"]:
    path = os.path.join(ROOT, "toy", "voices", v + ".pt")
    if not os.path.exists(path):
        subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", path, f"https://huggingface.co/hexgrad/Kokoro-82M/resolve/main/voices/{v}.pt"], check=True)
    got = voicebox.read("kokoro", [s["narration"] for s in scenes], [s["emotion"] for s in scenes], "work", f"{v}_", who="female", voice=path)
    if not got:
        print("AUDITION", v, "failed")
        continue
    sec = sum(x[1] for x in got)
    print(f"AUDITION {v}: {sec:.1f} s for {words} words, {words / sec * 60:.0f} words a minute, file {os.path.getsize(path)} bytes")
    pathlib.Path("l.txt").write_text("".join(f"file '{os.path.abspath(x[2])}'\n" for x in got))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", "l.txt", "-c:a", "aac", "-b:a", "160k", str(out / f"woman_{v}.m4a")], check=True)
