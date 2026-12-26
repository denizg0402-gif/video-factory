"""Asks only the last reserve (Cloudflare), with real jobs: a translation, a short script text and a judgement."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agents  # noqa: E402
import llm  # noqa: E402
import room  # noqa: E402


def off(prompt):
    raise RuntimeError("switched off for this test")


llm.call_groq = llm.call_gemini = llm.call_openrouter = llm.call_small = off
t = time.time()
got = agents.translate_meta(llm.ask, "How Play-Doh Went From Wallpaper Cleaner to Toy Box", "In 1955 a nursery teacher saw what the cleaner really was. More than 2 billion cans were sold.", keep=("Play-Doh",))
for k, v in got.items():
    print(k, "|", v["title"], "|", v["description"][:90])
print(f"{len(got)} languages in {time.time() - t:.0f} s")
t = time.time()
text, who = room.talk("Write exactly three short sentences for a viewer: how Kay Zufall turned a wallpaper cleaner into a toy in 1955. Plain English, no lists.", lambda s: s if s.count(".") >= 2 else None, order=[llm.RESERVE])
print(who, f"{time.time() - t:.0f} s:", text[:400])
print("tokens:", llm._MODELS.get("usage"))
