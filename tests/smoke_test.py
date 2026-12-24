"""Offline smoke test: builds a short Short and a short long video with ALL network calls faked
(no API keys needed). Catches code errors before the daily scheduled run does.

    python tests/smoke_test.py short|long|library|all
"""
import io
import json
import os
import random
import subprocess
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.modules.setdefault("edge_tts", types.ModuleType("edge_tts"))
os.environ.update(CLOUDFLARE_ACCOUNT_ID="test", CLOUDFLARE_API_TOKEN="test", AI_IMAGE_BUDGET="3")
# the fake writers make tiny scripts: the length gate is tested in gates_test, not here
os.environ.update(NO_VOICEBOX="1", GATE_MIN_WORDS_SHORT="20", GATE_MIN_WORDS_LONG="20")

os.environ["NO_LIBRARY"] = "1"   # the hand-written shelf has its own part below

import learn  # noqa: E402
import llm  # noqa: E402
import trends  # noqa: E402
trends.trending_brands = lambda *a, **k: [("Starbucks", 1000)]  # no network in the smoke test
import agents  # noqa: E402
import search_desk  # noqa: E402
search_desk._ask = lambda q, country="US": [q + " history", "why " + q + " failed", q + " porn"]
agents._wiki = lambda params, tries=3: {"query": {"search": [], "pages": []}}  # no Wikipedia either
import long_video as lv  # noqa: E402
import main  # noqa: E402
import scene as sc  # noqa: E402
import bank as _bank  # noqa: E402
import gates as _gates  # noqa: E402
import tempfile as _tf  # noqa: E402
# never touch the REAL script bank, story history or failed-story list of the repository (a test that fell
# back to the bank once deleted the banked scripts - 15 Dec)
_bank.BANK = _tf.mkdtemp()
_bank.MIN_EAR = 0  # (the tiny pretend scripts are no literature)
_gates.FAILED = os.path.join(_tf.mkdtemp(), "failed.json")
_REAL_HIST = main.HIST
main.HIST = main.pathlib.Path(_tf.mkdtemp()) / "topics.json"
lv.HIST = main.HIST
import visuals  # noqa: E402

import tempfile  # noqa: E402
learn.PRODUCED = os.path.join(tempfile.mkdtemp(), "produced.json")  # never touch the real log

NARR = ["In 1971, three friends opened a tiny shop selling coffee beans in Seattle.",
        "By 2007 the chain had 15,000 stores and $10 billion in sales. Then it started to crash.",
        "In 2008 the founder came back and closed about 600 stores in one summer!",
        "Why would a giant shrink on purpose? The answer changed retail forever."]
CHARTS = [{"type": "line", "title": "Stores", "points": [["1992", 165], ["2000", 3501], ["2007", 15011]]},
          {"type": "versus", "title": "Revenue", "prefix": "$", "suffix": "B", "points": [["A", 30], ["B", 12]]},
          {"type": "counter", "title": "Stores closed", "points": [["stores", 600]]},
          {"type": "donut", "title": "Share", "suffix": "%", "points": [["A", 60], ["B", 40]]},
          {"type": "bar", "title": "Share", "suffix": "%", "points": [["2007", 49], ["2010", 33], ["2013", 3]]}]


def fake_ai(prompt, important=False, w=1280, h=720):
    if visuals.budget_left() <= 0:
        return None
    visuals._state["used"] += 1
    img = sc.drawn_background(random.choice(sc.THEMES), 1024, 1024, visuals._state["used"])
    b = io.BytesIO()
    img.save(b, "JPEG")
    return b.getvalue()


async def fake_synth(text, voice, path, how=None):
    toks = text.split()
    dur = len(toks) / 2.7
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=frequency=200:duration={dur:.2f}",
                    "-ac", "1", str(path)], check=True)
    step = dur / len(toks)
    return [(t.strip(".,!?"), i * step, (i + 0.9) * step) for i, t in enumerate(toks)]


def fake_ask(prompt, check):
    d = None
    if "PACKAGING MEETING" in prompt:
        n = len([x for x in prompt.split("TITLES:\n")[1].split("\n\nSCRIPT")[0].split("\n") if x.strip()])
        import meeting
        d = {"scores": {m: [7] * n for m in meeting.MEMBERS}, "note": "fine"}
    elif "words on YouTube covers" in prompt:
        d = {"covers": [{"line1": "THEY CLOSED", "line2": "600 STORES", "proof": "x"},
                        {"line1": "SHRANK", "line2": "ON PURPOSE", "proof": "x"},
                        {"line1": "SHOCKING", "line2": "SECRET", "proof": "x"}]}
    elif "sceptical fact checker" in prompt:
        d = {"covers": [{"i": 0, "true": True, "click": 8}, {"i": 1, "true": True, "click": 7}]}
    elif "native proofreaders" in prompt:
        tr = json.loads(prompt.split("TRANSLATIONS: ")[1].split("\nReturn ONLY")[0])
        d = {k: dict(v, ok=True) for k, v in tr.items()}
    if d is not None:
        assert check(d), "fake data rejected"
        return d
    if "strict FACT CHECKER" in prompt:  # the hook doctor's single-sentence check
        return {"supported": True, "why": "test"}
    if "COMEDY WRITER" in prompt or "STORY EDITOR" in prompt or "LENGTH EDITOR" in prompt:
        scenes = json.loads(prompt[prompt.index("Scenes (JSON):") + 14:].split("\nReturn ONLY JSON")[0])
        if "COMEDY WRITER" in prompt:
            d = {"fixes": [{"i": 1, "narration": scenes[1]["narration"] + " Nobody had read the plan."}]}
        elif "LENGTH EDITOR" in prompt:
            d = {"scenes": [{"i": s["i"], "narration": s["narration"] + " That was the whole plan."} for s in scenes]}
        else:
            d = {"scenes": scenes}
        assert check(d), "fake data rejected"
        return d
    if "RETENTION EDITOR" in prompt or "FACT CHECKER" in prompt:
        scenes = json.loads(prompt[prompt.index("Scenes (JSON):") + 14:].split("\nReturn ONLY JSON")[0])
        if "FACT CHECKER" in prompt:
            d = {"fixes": [{"i": 0, "narration": scenes[0]["narration"] + " Reportedly.", "why": "softened"}],
                 "still_check": ["opening year"]}
        else:
            d = {"scenes": [{"i": s["i"], "narration": s["narration"].replace("tiny", "small")} for s in scenes]}
    elif "HEADLINE WRITER" in prompt:
        first = int(prompt.split("\nScenes:\n")[1].split(":")[0])
        d = {"headlines": [{"i": first, "text": "Starbucks closes every store for one afternoon", "date": "2008"}]}
    elif "HOOK DOCTOR" in prompt:
        d = {"current_score": 5, "options": [{"text": "Starbucks once closed every US store on one afternoon.",
                                              "score": 9}]}
    elif "Translate this YouTube title" in prompt:
        d = {k: {"title": f"[{k}] Starbucks: la tienda", "description": f"[{k}] historia"}
             for k in ("es", "pt", "fr", "de")}
    elif "STANDARDS EDITOR" in prompt:
        d = {"false_titles": [1], "false_screen_texts": ["ALMOST DIED"], "description_ok": True,
             "fixed_description": "", "safe_title": "Starbucks: The Shop That Shrank To Grow", "why": "test"}
    elif "You are the PRODUCER" in prompt:
        d = {"scores": {"hook": 6, "story": 7, "humor": 5, "clarity": 8, "pacing": 7, "packaging": 6},
             "weakest": "the hook", "fixes": [{"i": 0, "narration": "In 1971, three friends opened one tiny shop. "
                                                                  "Nobody expected what came next.", "why": "hook"},
                                               {"i": 1, "narration": "It made $999 trillion.", "why": "bad number"}],
             "better_title": "Starbucks: The Shop That Shrank To Grow"}
    elif "STORY SCOUT" in prompt:
        d = {"candidates": [{"topic": "How Starbucks closed 600 stores", "brand": "Starbucks", "hook": "h",
                             "fame": 9, "twist": 8, "funny": 6, "facts": 9},
                            {"topic": "Shaky rumor", "brand": "X", "hook": "h", "fame": 9, "twist": 9, "funny": 9,
                             "facts": 3},
                            {"topic": "Nokia fall", "brand": "Nokia", "hook": "h", "fame": 7, "twist": 6, "funny": 5,
                             "facts": 8}]}
    elif "PACKAGING EXPERT" in prompt:
        d = {"titles": ["Starbucks: The $10 Billion Comeback", "Why Starbucks Shrank"], "best_title": 0,
             "thumb_number": "$10 BILLION", "thumb_texts": ["UNBELIEVABLE!", "THE COMEBACK"], "thumb_badge": "TRUE STORY",
             "thumb_emotion": "shocked", "description": "Hook. Two. Three.", "tags": ["starbucks"],
             "pinned_comment": "What would you do?"}
    elif "Plan a documentary" in prompt:
        d = {"topic": "Starbucks", "brand": "Starbucks", "titles": ["Starbucks Comeback"], "best_title": 0,
             "description": "Hook.", "tags": ["starbucks"], "thumb_number": "$10 BILLION",
             "thumb_texts": ["ALMOST DIED", "THE COMEBACK"], "thumb_badge": "TRUE STORY", "thumb_prompt": "cup on fire",
             "thumb_prompt_b": "cash", "thumb_query": "coffee", "thumb_emotion": "shocked",
             "cast": {"main": {"hat": "fedora", "mustache": True}, "rival": {"hat": "top"}},
             "pinned_comment": "Q?", "verify": ["x"],
             "chapters": [{"title": f"Chapter {i}", "key_points": ["a"]} for i in range(6)]}
    else:
        k = random.randint(0, 9)
        scenes = [{"narration": n, "emotion": random.choice(["shocked", "happy", "worried", "smug"]),
                   "background": random.choice(["a coffee shop", "a boardroom"]), "show_character": True,
                   "rival": j == 1, "search": "coffee", "chart": CHARTS[k % 5] if j == 1 else None,
                   "action": "walk_in", "prop": random.choice(["money_bag", "phone", "none"]),
                   "effect": random.choice(["money_rain", "confetti", "smoke", "fire", "none"]), "gag": random.choice(["jump", "fall_over", "spin", "shiver", "shrink", "none"]), "extras": 2,
                   "mood": random.choice(["warm", "night", "cold"]), "sign_text": "HQ"}
                  for j, n in enumerate(NARR[:2])]
        d = {"scenes": scenes, "fact_box": "The first store still exists today.",
             "cliffhanger": "So why did they shrink?", "verify": ["Founded 1971"]}
    assert check(d), "check rejected fake data"
    return d


def fake_script(used, chosen=None):
    scenes = [{"narration": n, "emotion": e, "background": "a busy street", "search": "coffee", "rival": k == 2,
               "action": ["walk_in", "walk_across", "stand", "stand"][k], "prop": ["coffee", "cash", "none", "trophy"][k],
               "effect": ["none", "money_rain", "smoke", "sparkles"][k], "gag": ["jump", "none", "fall_over", "shrink"][k], "extras": k % 3,
               "mood": ["day", "gold", "crisis", "night"][k], "sign_text": ["OPEN", "", "CLOSED", "SALE"][k]}
              for k, (n, e) in enumerate(zip(NARR, ["shocked", "happy", "worried", "angry"]))]
    scenes[1]["chart"] = CHARTS[3]
    for x in scenes:
        main.clean_scene(x)
    return {"topic": "Starbucks", "title": "Starbucks bet", "hook_text": "THE $10 BILLION BET", "description": "d",
            "tags": ["a"], "cast": {"main": {"hat": "cap"}, "rival": {"hat": "top"}}, "scenes": scenes,
            "verify": ["v"], "angle": "THE COLLAPSE: x"}


def check_outputs(names):
    for n in names:
        p = os.path.join(ROOT, "output", n)
        minimum = 1000 if n.endswith((".mp4", ".jpg")) else 20
        assert os.path.exists(p) and os.path.getsize(p) > minimum, f"missing output {n}"
    meta = json.load(open(os.path.join(ROOT, "output", "meta.json")))
    assert meta["title"], "empty title"
    slog = json.load(open(os.path.join(ROOT, "output", "studio_log.json"), encoding="utf-8"))
    for i in slog["items"]:  # a room that silently does nothing is a broken room (19-22 Dec 2026)
        assert "missing 1 required" not in i["note"] and "yapılamadı" not in i["note"], i
    print("OK:", ", ".join(names))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    visuals.ai_image = fake_ai
    main.synth = fake_synth
    main.ask = fake_ask
    lv.ask = fake_ask
    llm.ask = fake_ask  # ask_light (translations, title checks) asks through llm.ask
    main.generate_script = fake_script
    random.seed(1)
    if what in ("short", "all"):
        main.main()
        check_outputs(["short.mp4", "upload_info.txt", "meta.json"])
    if what in ("voice", "all"):  # main voice dies half way: every scene must end up in the backup voice
        main.WORK.mkdir(exist_ok=True)
        calls = {"n": 0}

        async def dying_synth(text, voice, path, how=None):
            calls["n"] += 1
            if calls["n"] > 2:
                raise RuntimeError("close code 1006")
            return await fake_synth(text, voice, path)
        used_piper = []

        def fake_piper(text, path):
            used_piper.append(text)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=1.5",
                            "-ar", "22050", str(path)], check=True)
        main.synth, main.piper_synth = dying_synth, fake_piper
        main.time.sleep = lambda s: None
        out = main.voice_all(["one two three", "four five six", "seven eight", "nine ten"], "v", "vt_")
        assert len(out) == 4 and len(used_piper) == 4, f"mixed voices: piper used for {len(used_piper)} of 4"
        main.synth, main.PIPER["dead_edge"] = fake_synth, False
        print("VOICE FALLBACK OK (no mixed voices)")
    if what in ("bank", "all"):  # every AI writer down: the Short must come from the script bank
        import bank
        import studio
        bank.BANK = tempfile.mkdtemp()
        hist = main.HIST
        main.HIST = main.pathlib.Path(tempfile.mkdtemp()) / "topics.json"  # a fresh channel: no story used yet
        bank.save("short", main.write_short([], studio.Studio("short", out=tempfile.mkdtemp())))

        def down(used, chosen=None):
            raise SystemExit("All LLM providers failed")
        main.generate_script = down
        main.main()
        check_outputs(["short.mp4", "upload_info.txt", "meta.json"])
        log = json.load(open(os.path.join(str(main.OUT), "studio_log.json"), encoding="utf-8"))
        assert any(i["role"] == "Yedek senaryo deposu" for i in log["items"]), "bank not used"
        assert bank.files("short") == [], "banked script not removed"
        main.generate_script = fake_script
        main.HIST = hist
        print("BANK FALLBACK OK")
    if what in ("long", "all"):
        visuals._state.update(used=0, fails=0)
        lv.main()
        check_outputs(["long.mp4", "thumbnail_a.jpg", "thumbnail_b.jpg", "upload_info.txt", "meta.json"])
    if what in ("library", "all"):  # a hand-written story goes straight to the voice: no AI writer may be asked
        import library
        del os.environ["NO_LIBRARY"]
        library.TRIES = os.path.join(tempfile.mkdtemp(), "tries.json")
        real_load, hist = library.load, main.HIST

        def short_load(path):  # three chapters, two scenes each: enough to see every part work
            d = real_load(path)
            if d["file"].startswith("L"):
                d["chapters"] = [dict(c, scenes=c["scenes"][:2]) for c in d["chapters"][:2] + d["chapters"][-1:]]
            return d

        def nobody(prompt, check=None, **kw):
            raise AssertionError("a library story must not need an AI writer: " + str(prompt)[:80])
        library.load = short_load
        for mod in (main, lv, llm):
            mod.ask = nobody
        main.ask_light = lv.ask_light = nobody
        main.HIST = lv.HIST = main.pathlib.Path(tempfile.mkdtemp()) / "topics.json"
        for run, kind, name in ((main.main, "short", "short.mp4"), (lv.main, "long", "long.mp4")):
            if not library.shelf(kind, []):
                print("shelf empty:", kind)
                continue
            first = library.shelf(kind, [])[0]
            visuals._state.update(used=0, fails=0)
            run()
            check_outputs([name, "upload_info.txt", "meta.json"])
            meta = json.load(open(os.path.join(ROOT, "output", "meta.json")))
            assert meta["title"] == first["title"], meta["title"]
            assert len(meta["localizations"]) == 4, meta["localizations"]
            assert first["file"] not in [d["file"] for d in library.shelf(kind, json.loads(main.HIST.read_text()))]
        main.HIST = lv.HIST = hist
        print("LIBRARY OK")
    print("SMOKE TEST PASSED")
