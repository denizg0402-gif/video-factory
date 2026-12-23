"""The 3D storyboard with the real models: which play for which sentence? (tests/probe_trigger.txt: 'board S01 S03')"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import library  # noqa: E402
import storyboard  # noqa: E402

want = re.findall(r"[SL]\d\d", open(os.path.join(ROOT, "tests", "probe_trigger.txt"), encoding="utf-8").read())
for w in want:
    path = next(p for p in library.files("short" if w[0] == "S" else "long") if os.path.basename(p).startswith(w))
    d = library.as_short(library.load(path))
    print("=====", d["title"], flush=True)
    storyboard.board(d["scenes"], d["title"])
