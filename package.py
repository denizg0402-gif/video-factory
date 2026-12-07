"""Packs everything in output/ into ONE zip, so the tablet only downloads a single file."""
import datetime
import json
import os
import re
import sys
import zipfile

kind = sys.argv[1] if len(sys.argv) > 1 else "video"
run_no = sys.argv[2] if len(sys.argv) > 2 else "0"
meta = {}
if os.path.exists("output/meta.json"):
    meta = json.load(open("output/meta.json", encoding="utf-8"))
slug = re.sub(r"[^A-Za-z0-9]+", "-", meta.get("title", kind)).strip("-")[:50] or kind
day = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
name = f"BoardroomTales_{kind}-{run_no}_{day}_{slug}.zip"
with zipfile.ZipFile(name, "w", zipfile.ZIP_STORED) as z:  # videos are already compressed
    for f in sorted(os.listdir("output")):
        z.write(os.path.join("output", f), f)
print(name)
out = os.environ.get("GITHUB_OUTPUT")
if out:
    with open(out, "a") as fh:
        fh.write(f"zip={name}\ntitle={meta.get('title', kind)}\n")
