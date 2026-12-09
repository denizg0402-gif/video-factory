"""Script-only probe with the REAL language models (no video, no upload, history untouched).
Checks that the story scout, the writer, the agents and the web fact check work with today's models.
Results go to probe_result.json (committed by the workflow so they can be read later)."""
import json
import os
import sys
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import agents  # noqa: E402
import long_video as lv  # noqa: E402
import llm  # noqa: E402
import main  # noqa: E402

res = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": {}}


def step(name, fn):
    t = time.time()
    try:
        out = fn()
        res["steps"][name] = {"ok": True, "sec": round(time.time() - t, 1), "out": out}
        return out
    except BaseException as e:  # noqa: BLE001
        res["steps"][name] = {"ok": False, "sec": round(time.time() - t, 1), "error": str(e)[:400],
                              "trace": traceback.format_exc()[-1500:]}
        return None


used = json.load(open("topics.json")) if os.path.exists("topics.json") else []
step("gemini_models", lambda: agents.gemini_models(os.environ.get("GEMINI_API_KEY", ""), llm.GEMINI_MODELS))
step("groq_model", lambda: llm.groq_model(os.environ.get("GROQ_API_KEY", "")))
res["groq_ids"] = llm._MODELS.get("groq_ids")
import trends  # noqa: E402
step("trends", lambda: trends.trending_brands())
step("wiki_text", lambda: (lambda t: (len(t[0]), t[1]))(agents.wiki_text("How LEGO came back from near bankruptcy",
                                                                           "LEGO")))
pick = step("choose_story_short", lambda: agents.choose_story(main.ask, used, main.ANGLES[0], "Short (45 seconds)"))
data = step("short_script", lambda: main.generate_script(used))
if data:
    res["short_preview"] = {
        "title": data.get("title"), "topic": data.get("topic"), "brand": data.get("brand"),
        "scenes": [{k: s.get(k) for k in ("narration", "emotion", "gag", "effect", "mood", "action", "prop")}
                   for s in data["scenes"]],
        "words": sum(len(s["narration"].split()) for s in data["scenes"])}
    ctx = f"{data.get('topic')} | {data['title']} | YouTube Short"
    step("editor", lambda: agents.edit_for_retention(main.ask, data["scenes"], ctx, max_ratio=1.05))
    step("fact_check", lambda: agents.fact_check(main.ask, data["scenes"], ctx, data.get("verify", []),
                                                 agents.fact_sheet(data.get("pick"))))
    step("web_verify", lambda: agents.web_verify(data["scenes"], ctx, main.ask, data.get("pick")))
    res["before_producer"] = [s["narration"] for s in data["scenes"]]
    step("producer", lambda: agents.producer_review(main.ask, data["scenes"], data["title"], data.get("hook_text", ""),
                                                    "YouTube Short (45 seconds)", agents.fact_sheet(data.get("pick")),
                                                    max_fix=3, max_ratio=1.4))
    step("shorten", lambda: agents.shorten(main.ask, data["scenes"], 125))
    step("packager", lambda: agents.package(main.ask, " ".join(s["narration"] for s in data["scenes"]),
                                            data.get("brand") or data.get("topic", ""),
                                            agents.fact_sheet(data.get("pick"))))
    pk = res["steps"]["packager"].get("out") or {}
    step("standards", lambda: agents.claim_check(main.ask, [data["title"]] + list(pk.get("titles") or []),
                                                 pk.get("description", ""), [data.get("hook_text", "")] +
                                                 list(pk.get("thumb_texts") or []), agents.fact_sheet(data.get("pick")),
                                                 " ".join(s["narration"] for s in data["scenes"])))
    res["short_final"] = [s["narration"] for s in data["scenes"]]
    res["short_facts"] = (data.get("pick") or {}).get("facts")
pick_l = step("choose_story_long", lambda: agents.choose_story(main.ask, used, main.ANGLES[3], "long video (9-10 minutes)"))
o = step("long_outline", lambda: main.ask(lv.outline_prompt(used, main.ANGLES[3], pick_l), lv.ok_outline))
if o:
    res["long_preview"] = {"title": o.get("title") or (o.get("titles") or [""])[0], "topic": o.get("topic"),
                           "chapters": [c.get("title") for c in o.get("chapters", [])]}
    titles = [c["title"] for c in o["chapters"]]
    ch = step("long_chapter_1", lambda: main.ask(lv.chapter_prompt(o, 0, titles), lv.ok_chapter))
    if ch:
        res["long_chapter_1"] = [{k: s.get(k) for k in ("narration", "gag", "effect", "chart")}
                                 for s in ch.get("scenes", [])]
res["ground_log"] = agents.GROUND_LOG
json.dump(res, open("probe_result.json", "w"), indent=1, ensure_ascii=False, default=str)
print(json.dumps({k: v.get("ok") for k, v in res["steps"].items()}, indent=1))
