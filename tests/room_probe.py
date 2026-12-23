"""Audition / rehearsal of the writers' room with the REAL models (words only: no voice, no pictures, no upload).

tests/probe_trigger.txt, first line:
  write audition short|long wiki=New Coke brand=Coca-Cola topic=...      every candidate writes the same story
  write make short|long wiki=... brand=... topic=...                     the whole room, from research to exam
Results: probe_result.json (numbers) and probe_script.txt (the scripts)."""
import json
import os
import re
import sys
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import agents  # noqa: E402
import ear  # noqa: E402
import llm  # noqa: E402
import room  # noqa: E402

line = open("tests/probe_trigger.txt", encoding="utf-8").read().splitlines()[0]
mode = "make" if " make " in line else "audition"
kind = "long" if re.search(r"\blong\b", line) else "short"
opt = dict(re.findall(r"(\w+)=(.*?)(?=\s+\w+=|$)", line))
CANDIDATES = [x.strip() for x in opt.get("who", "").split(",") if x.strip()] or [
    "gemini:gemini-3.8-flash", "gemini:gemini-3.7-flash", "gemini:gemini-3.6-flash", "gemini:gemini-3.5-flash",
    "gemini:gemini-4-argon", "gemini:gemini-4-carbon", "gemini:gemini-4-hydrogen", "gemini:gemini-4-neon", "gemini:gemini-4-helium",
    "openrouter:z-ai/glm-5.3:free", "openrouter:nvidia/nemotron-3-ultra-550b-a55b:free",
    "openrouter:nvidia/nemotron-3.5-super-vl:free", "openrouter:prime-intellect/intellect-4:free",
    "openrouter:~recursive/flint-latest:free", "openrouter:particle-ai/particle-1:free", "groq:openai/gpt-oss-120b"]
res, texts = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "line": line, "who": {}}, []


def save():
    json.dump(res, open("probe_result.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=str)
    open("probe_script.txt", "w", encoding="utf-8").write("\n\n".join(texts))


if " direct" in line:  # what does the director answer for the scripts in the bank?
    import bank
    old = llm.call_id

    def loud(mid, prompt, **kw):
        a = old(mid, prompt, **kw)
        texts.append(f"#### {mid}\n{a}")
        return a
    llm.call_id = loud
    d = bank.load(bank.files("long")[0])
    k, ch = 0, []
    for n in d["sizes"]:
        ch.append({"title": "x", "cliffhanger": "", "scenes": d["scenes"][k:k + n]})
        k += n
    x = {"chapters": ch, "facts": d["pick"]["facts"], "name": d["o"]["name"], "cast": "male"}
    room.direct(x, "long")
    res["trouble"] = room.LOG
    texts.append(room.body(x))
    save()
    sys.exit(0)
try:
    agents.WIKI_HINT[opt["topic"]] = opt["wiki"]
    t = time.time()
    w = agents.wiki_research(llm.ask, opt["topic"], opt["brand"], "long" if kind == "long" else "Short")
    pick = {"topic": opt["topic"], "brand": opt["brand"], "wiki": opt["wiki"], "facts": w["facts"], "funny": w["funny"],
            "sources": w["sources"], "source_text": w["source_text"]}
    agents.deepen(llm.ask_light, pick, want=34 if kind == "long" else 20, parts=4 if kind == "long" else 2)
    room._with_article(pick)
    res["facts"], res["research_seconds"] = pick["facts"], round(time.time() - t)
    texts.append(room.sheet(pick))
    save()
    if mode == "audition":
        for mid in CANDIDATES:
            t = time.time()
            row = {}
            try:
                d = room.draft(pick, kind, opt.get("name", opt["brand"]), mid, 1)
                if d:
                    d.update(name=opt.get("name", opt["brand"]), brand=opt["brand"], topic=opt["topic"])
                    row = {"words": room.words_of(d), "scenes": len(room.scenes_of(d)), "ear": round(ear.score(room.scenes_of(d))),
                           "advice": ear.advice(room.scenes_of(d)), "unproven": room.code_facts(d, pick)}
                    texts.append(f"######## {mid}\n{json.dumps(d['plan'], ensure_ascii=False)}\n\n{room.plain(d)}")
            except BaseException as e:  # noqa: BLE001
                row = {"error": str(e)[:300]}
            row["seconds"] = round(time.time() - t)
            res["trouble"] = room.LOG
            res["who"][mid] = row
            save()
    else:
        old_draft = room.draft

        def keep(*a, **k):  # every draft is kept for reading, not only the winner
            x = old_draft(*a, **k)
            if x:
                texts.append(f"######## DRAFT {x['writer']} ear {ear.score(room.scenes_of(x)):.0f}\n{room.plain(x)}")
                save()
            return x
        room.draft = keep
        t = time.time()
        d = room.make(pick, kind, opt.get("name", opt["brand"]), seed=int(opt.get("seed", 1)))
        res["room_seconds"] = round(time.time() - t)
        res["made"] = {k: d.get(k) for k in ("writer", "words", "ear", "exam")}
        texts.append(room.plain(d) + "\n\n######## WITH PICTURES\n" + room.body(d))
        res["ok"] = True
except BaseException as e:  # noqa: BLE001
    res["error"] = str(e)[:400] + "\n" + traceback.format_exc()[-1500:]
res["trouble"] = room.LOG
res["usage"] = llm._MODELS.get("usage")
save()
