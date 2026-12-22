"""Words-only rehearsal with the REAL language models: a whole Short script through every desk and gate, plus the
outline and the first two chapters of a long video. No voice, no pictures, no upload, story history untouched.
Costs about a third of the day's Groq allowance. Result: probe_result.json (committed by the workflow)."""
import contextlib
import io
import json
import os
import sys
import tempfile
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import agents  # noqa: E402
import gates  # noqa: E402
import long_video as lv  # noqa: E402
import main  # noqa: E402
from studio import Studio  # noqa: E402

gates.MIN_WORDS["long"] = 40  # two chapters only
gates.FAILED = os.path.join(tempfile.mkdtemp(), "failed.json")
res = {"time": time.strftime("%Y-%m-%d %H:%M:%S")}


class Tee(io.StringIO):
    def write(self, s):
        sys.__stdout__.write(s)
        return super().write(s)


def step(name, fn):
    log, t = Tee(), time.time()
    out = None
    with contextlib.redirect_stdout(log):
        try:
            out = fn()
            res[name + "_ok"] = True
        except BaseException as e:  # noqa: BLE001
            res[name + "_ok"] = False
            res[name + "_error"] = str(e)[:300] + "\n" + traceback.format_exc()[-1500:]
    res[name + "_seconds"] = round(time.time() - t, 1)
    res[name + "_log"] = log.getvalue().splitlines()[-90:]
    return out


def short():
    S = Studio("short", out=tempfile.mkdtemp())
    d = main.write_short(json.load(open("topics.json")), S)
    res["short"] = {k: d.get(k) for k in ("title", "alt_titles", "name", "brand", "topic", "covers", "hook_text",
                                          "description", "tags", "localizations", "sources")}
    res["short"]["scenes"] = [{k: s.get(k) for k in ("narration", "emotion", "background", "chart", "prop", "extras")}
                              for s in d["scenes"]]
    res["short"]["words"] = sum(len(s["narration"].split()) for s in d["scenes"])
    res["short_studio"] = [f"{i['role']}: {i['status']} - {i['note']}" for i in S.items]
    return True


def long():
    used = json.load(open("topics.json"))
    angle = main.ANGLES[3]
    pick = agents.choose_story(main.ask, used, angle, "long video (9-10 minutes, needs enough story for 8 chapters)")
    o = main.ask(lv.outline_prompt(used, angle, pick), lv.ok_outline)
    o["_pick"] = pick
    titles = [c["title"] for c in o["chapters"]]
    res["long"] = {"name": agents.famous_name(pick, o.get("brand", "")), "titles": o.get("titles"), "facts": (pick or {}).get("facts"),
                   "chapters": [{"title": c["title"], "key_points": c["key_points"]} for c in o["chapters"]], "text": []}
    for i in range(2):
        cd = main.ask(lv.chapter_prompt(o, i, titles), lv.ok_chapter)
        o["chapters"][i]["cliffhanger"] = lv.clean_cliffhanger(cd.get("cliffhanger"))
        o.setdefault("_told", []).append(" ".join(s["narration"] for s in cd["scenes"])[:900])
        res["long"]["text"].append([s["narration"] for s in cd["scenes"]])
        flat = cd["scenes"]
        main.final_desks(Studio("long", out=tempfile.mkdtemp()), flat, pick, [], o["topic"], brand=res["long"]["name"], kind="long")
        res["long"]["text"].append([s["narration"] for s in flat])
    return True


step("short_run", short)
step("long_run", long)
with open("probe_result.json", "w", encoding="utf-8") as fh:
    json.dump(res, fh, indent=1, ensure_ascii=False, default=str)
print({k: v for k, v in res.items() if k.endswith("_ok")})
