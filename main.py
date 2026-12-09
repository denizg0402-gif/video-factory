"""Video Factory v4 - fully free animated YouTube Shorts (business & brand stories).

Pipeline: LLM script (rotating story angles) -> edge-tts voice (checked for cut-offs)
-> cartoon AI image per scene with camera motion, or an animated chart, or stock footage as backup
-> captions, hook text, stat pop-ups, music bed, sound effects -> output/short.mp4 + upload_info.txt
"""
import asyncio
import atexit
import json
import math
import os
import pathlib
import random
import re
import shutil
import subprocess
import sys
import time

import edge_tts
import requests
from PIL import Image

import agents
import bank
import learn
from studio import Studio
import fx
import rig
import scene as scene_mod
import visuals

ROOT = pathlib.Path(__file__).parent.resolve()
WORK = ROOT / "work"
OUT = ROOT / "output"
HIST = ROOT / "topics.json"

# one narrator for every video: a recognisable voice builds a channel (and random voices look like a content farm)
NARRATOR = os.environ.get("NARRATOR_VOICE", "en-US-AndrewNeural")
VOICES = [
    "en-US-AndrewNeural", "en-US-GuyNeural", "en-US-ChristopherNeural",
    "en-US-BrianNeural", "en-GB-RyanNeural", "en-US-EricNeural",
]
GRADES = [
    "eq=saturation=1.15:contrast=1.05",
    "eq=saturation=0.9:contrast=1.1:brightness=-0.03",
    "colorbalance=rs=0.05:bs=-0.05",
    "eq=saturation=1.05:contrast=1.08:gamma=0.95",
]
FALLBACK_QUERIES = ["city skyline", "business meeting", "stock market screen", "busy street", "office work"]


def run(cmd, cwd=None):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if r.returncode != 0:
        print("COMMAND FAILED:", " ".join(map(str, cmd))[:300])
        print(r.stderr[-2500:])
        raise SystemExit(1)
    return r.stdout


# ---------------------------------------------------------------- LLM
def norm_text(x):
    if isinstance(x, (list, tuple)):
        return " ".join(str(i) for i in x)
    return "" if x is None else str(x)


def clean_scene(s):
    if not isinstance(s, dict):
        return False
    s["narration"] = norm_text(s.get("narration")).strip()
    s["search"] = norm_text(s.get("search")).strip() or random.choice(FALLBACK_QUERIES)
    s["image_prompt"] = norm_text(s.get("image_prompt")).strip()
    s["background"] = norm_text(s.get("background")).strip() or s["image_prompt"]
    s["emotion"] = norm_text(s.get("emotion")).strip().lower()
    s["show_character"] = s.get("show_character") is not False
    s["rival"] = bool(s.get("rival"))
    s["chart"] = visuals.clean_chart(s.get("chart"))
    return bool(s["narration"])


def parse_json(text):
    a, b = text.find("{"), text.rfind("}")
    raw = text[a:b + 1]
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return json.loads(re.sub(r",\s*([}\]])", r"\1", raw))


class RateLimited(RuntimeError):
    pass


def _retry_after(text):
    """Seconds from 'try again in 1h2m3.5s' / '7m12s' / '450ms' (Groq style). None if not given."""
    mm = re.search(r"try again in ((?:\d+h)?(?:\d+m(?!s))?(?:[\d.]+(?:ms|s))?)", text)
    if not mm or not mm.group(1):
        return None
    s = mm.group(1)
    total = 0.0
    for val, unit in re.findall(r"([\d.]+)(h|ms|m|s)", s):
        total += float(val) * {"h": 3600, "m": 60, "s": 1, "ms": 0.001}[unit]
    return total


def check(r):
    if r.status_code == 429:
        wait = _retry_after(r.text)
        if wait is None:
            wait = 3600.0 if ("per day" in r.text or "(TPD)" in r.text or "(RPD)" in r.text) else 20.0
        raise RateLimited(wait, r.text[:200])
    if not r.ok:
        raise RuntimeError(f"{r.status_code} {r.text[:200]}")
    return r


def with_retry(fn, tries=3, max_wait=65):
    """Retries a request when the provider says 'rate limited, try again in Xs'. A wait longer than
    max_wait (daily limit) is not waited for: the caller switches to another model instead."""
    for k in range(tries):
        try:
            return fn()
        except RateLimited as e:
            if e.args[0] > max_wait or k == tries - 1:
                raise RuntimeError(f"429 rate limited (retry in {e.args[0]:.0f}s): {e.args[1]}") from None
            wait = e.args[0] + 1.5
            print(f"  rate limited, waiting {wait:.0f}s")
            time.sleep(wait)


_MODELS = {}


GROQ_PREF = ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "moonshotai/kimi-k2-instruct", "openai/gpt-oss-20b",
             "llama-3.1-8b-instant"]
# simple jobs (translations, title checks) go to a smaller model first: every Groq model has its OWN daily
# token limit, so spreading the work keeps the big model free for writing
GROQ_LIGHT = ["openai/gpt-oss-20b", "qwen/qwen3-32b", "qwen/qwen3.8-27b"]


def _usage_report():
    use = _MODELS.get("usage")
    if use:
        print("LLM tokens this run:", ", ".join(f"{k.split('/')[-1]} {v}" for k, v in sorted(use.items())))


atexit.register(_usage_report)


def _model_size(model_id):
    """Billions of parameters read from a model id ('qwen3-32b' -> 32), 0 if unknown."""
    sizes = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)b(?![a-z])", model_id.lower())]
    return max(sizes) if sizes else 0


def groq_model(key):
    """Best Groq model that has not hit its daily limit in this run (each model has its own daily quota)."""
    if os.environ.get("GROQ_MODEL") and os.environ["GROQ_MODEL"] not in _MODELS.get("groq_dead", set()):
        return os.environ["GROQ_MODEL"]
    dead = _MODELS.setdefault("groq_dead", set())
    if "groq_ids" not in _MODELS:
        r = check(requests.get("https://api.groq.com/openai/v1/models",
                               headers={"Authorization": f"Bearer {key}"}, timeout=30))
        _MODELS["groq_ids"] = [m["id"] for m in r.json()["data"]]
    ids = _MODELS["groq_ids"]
    skip = ("whisper", "tts", "guard", "playai", "orpheus", "distil", "safeguard", "compound", "allam", "embed",
            "prompt", "vision", "audio")
    pref = (GROQ_LIGHT + GROQ_PREF) if _MODELS.get("tier") == "light" else GROQ_PREF
    chosen = next((p for p in pref if p in ids and p not in dead), None)
    if not chosen:  # Groq changes its models often: take the biggest general model that is left
        left = [i for i in ids if not any(x in i.lower() for x in skip) and i not in dead]
        chosen = max(left, key=_model_size, default=None)
    if not chosen:
        raise RuntimeError("all Groq models hit their daily limit")
    if _MODELS.get("groq") != chosen and _MODELS.get("tier") != "light":
        print("Groq model:", chosen)
        _MODELS["groq"] = chosen
    return chosen


def openrouter_models():
    if os.environ.get("OPENROUTER_MODEL"):
        return [os.environ["OPENROUTER_MODEL"]]
    if "or" not in _MODELS:
        r = check(requests.get("https://openrouter.ai/api/v1/models", timeout=30))
        ids = [m["id"] for m in r.json()["data"] if m["id"].endswith(":free")]
        ranked = []
        for kw in ("llama-3.3-70b", "gpt-oss-120b", "deepseek", "qwen3", "gemma", "mistral", "llama"):
            ranked += [i for i in ids if kw in i and i not in ranked]
        ranked = (ranked or ids)[:3]
        print("OpenRouter models:", ranked)
        _MODELS["or"] = ranked
    return _MODELS["or"]


def call_groq(prompt):
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY missing")
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {key}"}
    last = None
    for _ in range(4):  # on a daily limit, move to the next Groq model (separate quota)
        model = groq_model(key)
        body = {"model": model, "temperature": 0.7,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": prompt}]}
        if "gpt-oss" in model:
            body["reasoning_effort"] = "low"  # fewer hidden tokens -> fewer rate limits

        def go():
            r = requests.post(url, headers=headers, json=body, timeout=120)
            if r.status_code == 400:
                body.pop("response_format", None)
                body.pop("reasoning_effort", None)
                r = requests.post(url, headers=headers, json=body, timeout=120)
            if r.status_code == 413:  # prompt too big for this model's per-minute budget
                raise RateLimited(9999.0, r.text[:200])
            j = check(r).json()
            use = _MODELS.setdefault("usage", {})
            use[model] = use.get(model, 0) + int((j.get("usage") or {}).get("total_tokens") or 0)
            return j["choices"][0]["message"]["content"]
        try:
            return with_retry(go)
        except RuntimeError as e:
            last = e
            if "429" in str(e) and "retry in" in str(e):
                print(f"  Groq {model} hit its limit, trying the next Groq model")
                _MODELS["groq_dead"].add(model)
                continue
            raise
    raise RuntimeError(f"Groq failed: {last}")


GEMINI_MODELS = [m for m in [os.environ.get("GEMINI_MODEL"), "gemini-2.5-flash", "gemini-2.5-flash-lite",
                             "gemini-2.0-flash"] if m]


def call_gemini(prompt):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY missing")
    last = None
    if agents.GEMINI_STATE["dead"]:
        raise RuntimeError("Gemini key is out of quota today")
    for model in agents.gemini_models(key, GEMINI_MODELS):
        try:
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": key},
                json={"contents": [{"parts": [{"text": prompt}]}],
                      "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"}},
                timeout=60)
            if agents.gemini_quota_gone(r.status_code, r.text):
                raise RuntimeError("Gemini key is out of quota today")
            return check(r).json()["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as e:  # noqa: BLE001  (503 busy / 404 retired / 429 quota -> next model)
            last = e
            print(f"  gemini {model}: {str(e)[:90]}")
            if agents.GEMINI_STATE["dead"]:
                break
    raise RuntimeError(f"all Gemini models failed: {last}")


def call_openrouter(prompt):
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY missing")
    last = None
    for model in openrouter_models():
        try:
            r = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={"model": model, "temperature": 0.7,
                      "messages": [{"role": "user", "content": prompt}]},
                timeout=150)
            return check(r).json()["choices"][0]["message"]["content"]
        except Exception as e:  # noqa: BLE001
            last = e
            print(f"  openrouter {model}: {str(e)[:90]}")
    raise RuntimeError(f"all OpenRouter models failed: {last}")


# Rotating story angles keep the channel from repeating the same kind of video.
ANGLES = learn.ANGLES  # the story angles live in learn.py, next to their view statistics


def ask(prompt, check):
    """Asks the LLMs (Groq -> Gemini -> OpenRouter) until one returns JSON that passes `check`."""
    for _ in range(3):
        for fn in (call_groq, call_gemini, call_openrouter):
            try:
                data = parse_json(fn(prompt))
                if check(data):
                    return data
                print(fn.__name__, "returned unusable data")
            except Exception as e:  # noqa: BLE001
                print(fn.__name__, "failed:", e)
        time.sleep(15)
    raise SystemExit("All LLM providers failed")


def real_claim(x):
    """Drops template echoes like '...' or 'claims a human should still verify' from the writer's lists."""
    x = str(x or "").strip()
    return len(x) >= 6 and "..." not in x and "should still verify" not in x.lower()


def ask_light(prompt, check):
    """ask() for simple jobs: a smaller model first (see GROQ_LIGHT), the big ones as backup."""
    _MODELS["tier"] = "light"
    try:
        return ask(prompt, check)
    finally:
        _MODELS["tier"] = ""


def build_prompt(used, angle, pick=None):
    chosen = (f"Tell THIS story: {pick['topic']} (brand: {pick['brand']}). "
              + (f"In one sentence: {pick['story']}\n" if pick.get("verified") and pick.get("story")
                 else f"Possible opening: {pick['hook']}\n")
              + agents.fact_sheet(pick) if pick else
              "Only tell a story that really happened and is well documented. If you are not sure it is real, "
              "pick a more famous story.\n")
    return (
        "You write scripts for 'Boardroom Tales', an animated YouTube Shorts channel about business and brand "
        "stories, told like a cartoon short.\n"
        f"Story angle for this video: {angle}.\n"
        + chosen +
        "The story must NOT repeat any of these earlier videos (newest first): " + agents.used_digest(used) + "\n"
        "Rules:\n"
        "Voice of the channel (like the top cartoon-story channels): a calm, dry, witty narrator telling a crazy TRUE story to a friend. Every 2-3 sentences land a small joke that comes from a REAL fact: irony, an absurd contrast, understatement (e.g. \"This went about as well as you would expect.\"). Never bend a fact for a joke. Explain WHY things happened in simple words (the business trick behind it), so the viewer learns something and feels smart. Talk to the viewer as 'you' now and then.\n"
        "- Do NOT list events like a timeline. Pick the single most surprising thread of the story and leave out facts "
        "that do not serve it. A Short is one punchline, not a summary. Scene roles: 1 = hook (the most surprising "
        "true claim or question), 2-3 = setup (who wanted what), 4-5 = the problem or the bold move, 6 = the twist, "
        "7 = the payoff with a punchline, last = a short question. Each scene follows from the previous one "
        "('but', 'so', 'then'), never a list of dates.\n"
        "- Humor is observational: point out the irony or absurdity of what REALLY happened (e.g. 'They had one "
        "job.'), not random comparisons with unrelated things.\n"
        "- Use only well-known, verifiable facts. Never invent numbers, quotes or dates. "
        "If unsure, say 'around' or leave the detail out. Tell stories; never give investment advice.\n"
        "- Total narration 105-130 words (about 45 seconds), 7-9 scenes, conversational English, short punchy sentences, "
        "told like a cartoon story: a character, a goal, a problem, ONE surprising twist near the end. Avoid clichés such as "
        "'jaw-dropping', 'buckle up', 'let's dive in', 'game-changer'.\n"
        "- Scene 1 is a strong hook in the first 2 seconds (a surprising number, claim or question). "
        "Include at least 2 concrete numbers or years. The last scene lands the payoff in one short punchy line, then a quick question for the comments. Shorts replay in a loop: write the very last line so it leads naturally back into the first line (the viewer keeps watching the start again).\n"
        "- cast: the main cartoon character (an archetype like 'the founder' or 'the CEO', NOT a real person's "
        "likeness) and optionally a rival. Each look uses ONLY these options: hat one of none|fedora|cap|top|"
        "hardhat|beanie, hair one of none|spiky|side|bun, mustache true/false, beard true/false, glasses "
        "true/false, suit_color and hat_color as hex like '#2f5fb3'. Pick a look that fits the story's era/industry.\n"
        "- For each scene:\n"
        "  * 'emotion' of the main character: one of neutral|happy|excited|shocked|worried|angry|sad|smug|thinking. "
        "Vary it with the story beats.\n"
        "  * 'background': one sentence describing the PLACE only (no people), e.g. 'a cozy 1970s coffee shop "
        "with sacks of beans', 'a glass skyscraper boardroom at night'.\n"
        "  * 'show_character': false only for scenes that should show just the place; 'rival': true when the "
        "rival should appear next to the main character.\n"
        "  * 'action': walk_in (character enters, good for a new place), walk_across, or stand.\n"
        "  * 'prop': one object shown next to the character, from: money_bag, cash, coins, phone, laptop, coffee, "
        "shopping_bag, contract, trophy, briefcase, rocket, lightbulb, box, burger, sneaker, car, crown, bomb, "
        "or none.\n"
        "  * 'effect' for big moments only: money_rain, confetti, sparkles, smoke (failure, things going up in "
        "smoke), fire (a disaster), or none.\n"
        "  * 'gag': whole-body cartoon reaction of the main character on the funniest or most dramatic beat: jump (joy, a win), fall_over (shock, a disaster), spin (sudden change of plan), shiver (fear), shrink (embarrassed, losing), or none. Use gags in about 1 of every 3 scenes.\n"
        "  * 'extras': 0-3 background people (staff, customers, investors) when the place would be busy.\n"
        "  * 'mood': light of the beat: day, warm, gold (success), night, crisis (trouble), cold (collapse). "
        "Use 3-5 different moods across the video.\n"
        "  * 'sign_text': optional words on a sign in the place (store name, 'GRAND OPENING', 'CLOSED', 'SALE'), "
        "max 14 characters, or empty.\n"        "  * 'search': 2-3 words naming a concrete filmable thing (backup), no brand names.\n"
        "- ONE scene should have a 'chart' when the story has well-known numbers: "
        "{\"type\": one of \"line\" (growth over years), \"bar\" (a few years compared), \"versus\" "
        "(companies compared, 2-5 names), \"donut\" (market share %), \"counter\" (one shocking number, 1 point), "
        "\"title\": \"short title\", \"prefix\": \"$ or empty\", \"suffix\": \"B, M, % or empty\", "
        "\"points\": [[\"label\", number], ...]}. Only numbers you are sure about.\n"
        "- Title max 70 characters, curiosity-driven, includes the brand name, no clickbait lies.\n"
        "- hook_text: 2-5 words ALL CAPS shown on screen during the first 3 seconds (e.g. 'THE $1 BILLION MISTAKE'). "
        "Any number in it must be a real number from the story (fact sheet), never invented.\n"
        "- verify: every number, date and claim in the script (including chart numbers).\n"
        "Return ONLY JSON in this shape:\n"
        '{"topic": "...", "title": "...", "hook_text": "...", "description": "2 sentences", "tags": ["..."], '
        '"cast": {"main": {"hat": "fedora", "hair": "none", "mustache": true, "beard": false, "glasses": false, '
        '"suit_color": "#2f5fb3", "hat_color": "#4f6b3a"}, "rival": null}, '
        '"scenes": [{"narration": "...", "emotion": "...", "background": "...", "show_character": true, '
        '"rival": false, "action": "walk_in", "prop": "none", "effect": "none", "gag": "none", "extras": 0, "mood": "day", "sign_text": "", '
        '"search": "...", "chart": null}], "verify": ["..."]}'
    )


def generate_script(used):
    angle = learn.pick_angle(ANGLES, "short")
    print("Story angle:", angle)
    pick = agents.choose_story(ask, used, angle, "Short (45 seconds)")
    for attempt in range(3):
        prompt = build_prompt(used, angle, pick)
        for fn in (call_groq, call_gemini, call_openrouter):
            try:
                data = parse_json(fn(prompt))
                for k in ("title", "topic", "description", "hook_text"):
                    data[k] = norm_text(data.get(k)).strip()
                cast = data.get("cast") if isinstance(data.get("cast"), dict) else {}
                data["cast"] = {"main": cast.get("main") if isinstance(cast.get("main"), dict) else {},
                                "rival": cast.get("rival") if isinstance(cast.get("rival"), dict) else None}
                data["angle"] = angle
                scenes = [x for x in data.get("scenes", []) if clean_scene(x)]
                data["scenes"] = scenes
                v = data.get("verify", [])
                data["verify"] = [norm_text(x) for x in v if real_claim(x)] if isinstance(v, list) else []
                if len(scenes) >= 5 and data["title"]:
                    if attempt < 2 and not pick and agents.is_repeat(data.get("topic"), "", used, brand_window=0):
                        print("Script repeats an earlier story, writing another one")
                        break
                    if pick:
                        data["brand"] = pick.get("brand", "")
                        data["research_sources"] = [s["title"] for s in pick.get("sources") or []]
                        data["verified"] = pick.get("verified", False)
                        data["pick"] = pick
                    print(f"Script by {fn.__name__}: {data['title']}")
                    return data
                print(fn.__name__, "returned an unusable script")
            except Exception as e:  # noqa: BLE001
                print(fn.__name__, "failed:", e)
        time.sleep(10)
    raise SystemExit("Could not generate a script with any provider")


# ---------------------------------------------------------------- Voice
# Speaking speed. Top story channels narrate at ~3.5-4 words per second with almost no pauses;
# the default voice speed is slower, so it is raised a little (more for Shorts).
VOICE_RATE = {"value": "+12%"}


async def synth(text, voice, path):
    rate = VOICE_RATE["value"]
    try:
        comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    except TypeError:
        try:
            comm = edge_tts.Communicate(text, voice, rate=rate)
        except TypeError:
            comm = edge_tts.Communicate(text, voice)
    words = []
    with open(path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                s = chunk["offset"] / 1e7
                words.append((chunk["text"], s, s + chunk["duration"] / 1e7))
    return words


# ---------------------------------------------------------------- backup voice (if edge-tts ever breaks)
# Microsoft's free voice service has changed its protocol before. If it fails, a local neural voice (Piper)
# is installed on the fly and used instead, so the video still comes out. Captions then use estimated timings.
PIPER = {"dead_edge": False, "voice": None}
PIPER_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ryan/high/en_US-ryan-high.onnx"


def piper_voice():
    if PIPER["voice"] is None:
        print("  installing the backup voice (Piper)...")
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "piper-tts>=1.2,<2"], check=True)
        model = WORK / "piper.onnx"
        for url, path in ((PIPER_URL, model), (PIPER_URL + ".json", WORK / "piper.onnx.json")):
            if not path.exists():
                r = requests.get(url, timeout=300)
                r.raise_for_status()
                path.write_bytes(r.content)
        from piper import PiperVoice  # noqa: PLC0415
        PIPER["voice"] = PiperVoice.load(str(model))
    return PIPER["voice"]


def piper_synth(text, wav_path):
    import wave  # noqa: PLC0415
    voice = piper_voice()
    speed = 1.0 / (1 + int(VOICE_RATE["value"].strip("%+") or 0) / 100)
    with wave.open(str(wav_path), "wb") as wf:
        try:  # piper-tts 1.3+
            from piper import SynthesisConfig  # noqa: PLC0415
            voice.synthesize_wav(text, wf, syn_config=SynthesisConfig(length_scale=speed))
        except ImportError:  # older piper-tts
            voice.synthesize(text, wf, length_scale=speed)


def audio_duration(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", str(path)])
    return float(out.strip())


def fake_words(text, duration):
    ws = text.split()
    total = sum(len(w) for w in ws) or 1
    t, res = 0.0, []
    for w in ws:
        d = duration * len(w) / total
        res.append((w, t, t + d))
        t += d
    return res


def voice_scene(text, voice, base, tail=0.25):
    """Text -> clean wav with exact length. Retries when the voice service sends back
    cut-off audio (one cause of 'the sound stops in some places')."""
    mp3, wav = WORK / f"{base}.mp3", WORK / f"{base}.wav"
    expected = max(1, len(text.split()))
    words, dur = [], 0.0
    for attempt in range(0 if PIPER["dead_edge"] else 6):  # the voice service often recovers within a minute
        try:
            words = asyncio.run(synth(text, voice, mp3))
            run(["ffmpeg", "-y", "-i", str(mp3), "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(wav)])
            dur = fx.wav_duration(wav)
        except (Exception, SystemExit) as e:  # noqa: BLE001
            print(f"  voice attempt {attempt + 1} failed: {str(e)[:120]}")
            time.sleep((3, 6, 12, 20, 30, 0)[attempt])
            continue
        too_short = dur < expected * 0.2          # nobody speaks 5 words per second
        cut = bool(words) and (len(words) < expected * 0.6 or words[-1][2] > dur + 0.3)
        if not too_short and not cut:
            break
        print(f"  voice looked cut off (attempt {attempt + 1}), retrying")
        time.sleep(2)
    if dur <= 0:
        try:
            PIPER["dead_edge"] = True  # stop wasting retries on the main voice for the rest of the run
            raw = WORK / f"{base}_piper.wav"
            piper_synth(text, raw)
            run(["ffmpeg", "-y", "-i", str(raw), "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(wav)])
            dur, words = fx.wav_duration(wav), []
            print("  used the backup voice")
        except Exception as e:  # noqa: BLE001
            print("  backup voice failed:", str(e)[:150])
    if dur <= 0:
        raise SystemExit("voice service failed")
    if not words:
        words = fake_words(text, dur)
    # round up to a whole video frame, so picture and sound never drift apart over a long video
    length = math.ceil((dur + tail) * 30) / 30
    padded = WORK / f"{base}_p.wav"
    run(["ffmpeg", "-y", "-i", str(wav), "-af", "apad", "-t", f"{length:.3f}", "-ar", "44100", "-ac", "1",
         "-c:a", "pcm_s16le", str(padded)])
    return words, length, padded


BEAT_SEC = 0.5  # silence after a punchline (with a deadpan close-up): the viewer gets time to laugh


def add_beat(voiced, beat=BEAT_SEC):
    """(words, length, wav) -> the same with `beat` seconds of silence added at the end."""
    words, length, wav = voiced
    longer = math.ceil((length + beat) * 30) / 30
    out = wav.with_name(wav.stem + "_beat.wav")
    run(["ffmpeg", "-y", "-i", str(wav), "-af", "apad", "-t", f"{longer:.3f}", "-ar", "44100", "-ac", "1",
         "-c:a", "pcm_s16le", str(out)])
    return words, longer, out


def voice_all(texts, voice, prefix="voice_", tail=0.25):
    """Voices every scene BEFORE the picture is made. If the main voice dies half way, the scenes already done
    are voiced again with the backup voice: one video never switches voices in the middle."""
    out = []
    for i, text in enumerate(texts):
        main_voice_alive = not PIPER["dead_edge"]
        out.append(voice_scene(text, voice, f"{prefix}{i}", tail))
        if main_voice_alive and PIPER["dead_edge"] and i > 0:
            print("main voice failed mid-video: re-voicing the earlier scenes with the backup voice")
            out = [voice_scene(t, voice, f"{prefix}{k}", tail) for k, t in enumerate(texts[:i])] + out[-1:]
    return out


# ---------------------------------------------------------------- Footage
BANNED_SLUG = ("abstract", "particle", "hologram", "glitch", "matrix", "binary", "code", "coding",
               "programming", "neon", "loop", "animation", "motion-graphic", "futuristic", "digital",
               "vortex", "tunnel", "streaks", "background", "grid", "3d-render")


def get_clips(query, n, used_ids, idx):
    headers = {"Authorization": os.environ["PEXELS_API_KEY"]}
    query = norm_text(query).strip() or random.choice(FALLBACK_QUERIES)
    pool, backup = [], []
    for q in [query, query.split()[0], random.choice(FALLBACK_QUERIES)]:
        r = requests.get("https://api.pexels.com/videos/search", headers=headers, timeout=30,
                         params={"query": q, "orientation": "portrait", "per_page": 20, "size": "medium"})
        r.raise_for_status()
        have = {p["id"] for p in pool + backup}
        for v in r.json().get("videos", []):
            if v["id"] in used_ids or v["id"] in have or v["duration"] < 3:
                continue
            slug = (v.get("url") or "").lower()
            (backup if any(b in slug for b in BANNED_SLUG) else pool).append(v)
        if len(pool) >= n:
            break
    pool = pool or backup
    if not pool:
        raise SystemExit(f"No footage found for '{query}'")
    random.shuffle(pool)
    chosen = pool[:n]
    while len(chosen) < n:
        chosen.append(random.choice(chosen))
    res = []
    for j, v in enumerate(chosen):
        files = [f for f in v["video_files"] if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 540]
        if not files:
            files = [f for f in v["video_files"] if f.get("file_type") == "video/mp4"]
        files.sort(key=lambda f: abs((f.get("width") or 0) - 1080))
        path = WORK / f"clip_{idx}_{j}.mp4"
        with requests.get(files[0]["link"], stream=True, timeout=120) as resp:
            resp.raise_for_status()
            with open(path, "wb") as fh:
                for part in resp.iter_content(1 << 20):
                    fh.write(part)
        used_ids.add(v["id"])
        res.append((path, float(v["duration"])))
    return res


# ---------------------------------------------------------------- Captions
def ass_time(t):
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def write_ass(words, path, hook_text="", skip=()):
    stats = [st for st in fx.find_stats(words, min_gap=5.0, start_after=3.2)
             if not any(a - 0.5 <= st[0] <= b for a, b in skip)]  # no pop-ups on top of charts
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
        "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,"
        "BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,"
        "Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
        "Style: Default,DejaVu Sans,86,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,2,2,60,60,560,1\n"
        f"Style: Hook,{fx.big_font_name()},172,&H00FFFFFF,&H000000FF,&H00000000,&H96000000,{fx.big_bold()},0,0,0,100,100,1,0,1,9,3,8,70,70,150,1\n"
        + fx.stat_style(1080, 1920, 210) + "\n\n"
        "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n")
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= 3 or w[0].rstrip().endswith((".", "?", "!")):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    lines = []
    for i, ch in enumerate(chunks):
        chunk_end = chunks[i + 1][0][1] if i + 1 < len(chunks) else ch[-1][2] + 0.2
        for k, w in enumerate(ch):
            start = w[1]
            end = ch[k + 1][1] if k + 1 < len(ch) else chunk_end
            if end <= start:
                end = start + 0.05
            parts = []
            for j, t in enumerate(ch):
                tok = fx.ass_safe(t[0]).upper()
                parts.append("{\\c&H00FFFF&\\fscx110\\fscy110}" + tok + "{\\c&HFFFFFF&\\fscx100\\fscy100}" if j == k else tok)
            lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,{' '.join(parts)}")
    if hook_text:
        hook = fx.ass_safe(hook_text.upper())
        lines.append(f"Dialogue: 2,{ass_time(0)},{ass_time(2.9)},Hook,,0,0,0,,"
                     "{\\fad(0,300)\\fscx80\\fscy80\\t(0,180,\\fscx105\\fscy105)\\t(180,320,\\fscx100\\fscy100)}" + hook)
    for t0, t1, text in fx.stat_events(stats, dur=1.6):
        lines.append(f"Dialogue: 1,{ass_time(t0)},{ass_time(t1)},Stat,,0,0,0,,{text}")
    path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
    return stats


def sources_line(sources):
    """'Sources: ...' for the description - shows the facts were checked (trust + original-content signal)."""
    s = [str(x).strip() for x in (sources or []) if str(x).strip()]
    return ("Sources checked: " + ", ".join(s[:6]) + "\nAnimated with AI-assisted tools; story researched and "
            "fact-checked.\n\n") if s else "Animated with AI-assisted tools; story researched and fact-checked.\n\n"


def write_meta(kind, title, description, tags, thumbnail, localizations=None, rest=""):
    """Machine-readable upload data (used by upload.py and handy for any assistant).
    localizations: {lang: {title, description}}; `rest` (chapters, sources) is added under each translation."""
    loc = {}
    for k, v in (localizations or {}).items():
        d = (v.get("description") or "").strip()
        loc[k] = {"title": v["title"][:100], "description": ((d + "\n\n" if d else "") + rest).strip()[:4900]}
    (OUT / "meta.json").write_text(json.dumps({
        "kind": kind, "title": title[:100], "description": description[:4900],
        "tags": [t for t in tags if t][:15], "thumbnail": thumbnail, "localizations": loc,
        "video": "short.mp4" if kind == "short" else "long.mp4"}, indent=1, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- Main
CARTOON_GRADE = "eq=saturation=1.08:contrast=1.04"


def pick_background(scene, idx, w, h, pool, allow_new=True, seed=0):
    """Background for a scene: new AI cartoon background -> reuse an earlier one -> drawn in code.
    Returns (PIL image, kind)."""
    desc = scene.get("background") or scene.get("image_prompt") or scene["narration"]
    if allow_new and visuals.available():
        data = visuals.ai_image(visuals.scene_prompt(desc, vertical=h > w), w=w if w < h else 1280,
                                h=h if w < h else 720)
        if data:
            path = visuals.save_image(data, WORK / f"bg_{idx}.jpg", w, h)
            pool.append(path)
            return Image.open(path).convert("RGB"), "ai background"
    if pool:
        return Image.open(pool[(idx * 5) % len(pool)]).convert("RGB"), "reused background"
    return scene_mod.drawn_background(scene_mod.theme_for(desc, fallback_seed=seed), w, h, seed), \
        "drawn background"


def make_cast(data, h, w=None):
    """Puppets are drawn at about their on-screen size (bigger = slower, not sharper)."""
    if w is not None and h > w:
        h = int(h * 0.62)
    looks = data.get("cast") or {}
    seed = sum(map(ord, data.get("topic", "x")))
    main_look = rig.clean_look(looks.get("main"), seed)
    colors = rig.brand_colors(data.get("brand"))
    if colors and not (looks.get("main") or {}).get("suit_color"):
        suit, tie = colors
        if sum(rig._hex(tie, (0, 0, 0, 255))[:3]) > 640:  # a white tie would vanish on the white shirt
            tie = "#1a1a1a"
        main_look["suit"], main_look["tie"] = rig._hex(suit, main_look["suit"]), rig._hex(tie, main_look["tie"])
    cast = {"main": rig.Puppet(main_look, int(h * 0.9), seed)}
    cast["rival"] = (rig.Puppet(rig.clean_look(looks["rival"], seed + 1), int(h * 0.9), seed + 1, facing=-1)
                     if looks.get("rival") else None)
    # the same character, facing the chart, drawn at the size it has next to a chart
    cast["chart"] = rig.Puppet(main_look, int(h * (0.6 if w is not None and h > w else 0.8)), seed + 2, facing=-1)
    return cast


def write_short(used, S):
    """Everything with words: story, script, the agent team, titles, description, translations.
    Returns the finished script (render-ready). Raises SystemExit when no AI writer works."""
    data = generate_script(used)
    words0 = sum(len(s["narration"].split()) for s in data["scenes"])
    S.log("content", "Hikaye avcısı + araştırmacı", "ok" if data.get("pick") else "warn",
          (data.get("pick") or {}).get("topic", "no verified story, free writing"), topic=data.get("topic") or data["title"])
    S.log("content", "Senarist", "ok", f"{len(data['scenes'])} scenes, {words0} words", angle=data.get("angle", ""))
    # ---- agent team: retention editor -> fact checker -> packager
    context = f"{data.get('topic')} | {data['title']} | YouTube Short, 40-55 seconds"
    agents.edit_for_retention(ask, data["scenes"], context, max_ratio=1.05,
                              length_rule="- this is a Short: make every scene SHORTER or equal, never longer.\n")
    notes, still = agents.fact_check(ask, data["scenes"], context, data.get("verify", []),
                                     agents.fact_sheet(data.get("pick")))
    data["verify"] = still + data.get("verify", [])
    S.log("quality", "Doğruluk kontrolü", "fixed" if notes else "ok", f"{len(notes)} fixes, {len(still)} unconfirmed")
    web_notes, sources = agents.web_verify(data["scenes"], context, ask, data.get("pick"))
    S.log("quality", "Kaynak + web kontrolü", "fixed" if web_notes else "ok", f"{len(web_notes)} fixes, "
          f"{len(sources)} sources", unverified=len(still), sources=len(sources))
    charts0 = sum(1 for s in data["scenes"] if s.get("chart"))
    agents.validate_charts(data["scenes"], data.get("pick"))
    charts1 = sum(1 for s in data["scenes"] if s.get("chart"))
    S.log("quality", "Grafik denetçisi", "fixed" if charts1 < charts0 else "ok", f"{charts0 - charts1} charts removed")
    n = agents.story_shape(ask, data["scenes"], agents.fact_sheet(data.get("pick")), "YouTube Short", max_ratio=1.3)
    S.log("content", "Hikaye editörü", "fixed" if n else "ok", f"{n} scenes rewritten as a story")
    n = agents.punch_up(ask, data["scenes"], agents.fact_sheet(data.get("pick")), jokes=2, max_ratio=1.3)
    S.log("content", "Komedi yazarı", "fixed" if n else "ok", f"{n} jokes added")
    scores, better_title = agents.producer_review(ask, data["scenes"], data["title"], data.get("hook_text", ""),
                                                  "YouTube Short (45 seconds)", agents.fact_sheet(data.get("pick")),
                                                  max_fix=3, max_ratio=1.4)
    data["producer"] = scores
    S.log("quality", "Yapımcı", "ok" if scores else "skip", str(scores or "no score"),
          producer_overall=(scores or {}).get("overall"))
    if better_title:
        data["title"] = better_title
    agents.shorten(ask, data["scenes"], 125)  # ~45-50 seconds at Shorts speed
    hook = agents.hook_doctor(ask, data["scenes"], agents.fact_sheet(data.get("pick")), "YouTube Short")
    S.log("content", "Kanca doktoru", "fixed" if hook else "ok", hook or "kept the opening")
    data["agent_notes"] = notes + web_notes
    data["sources"] = list(dict.fromkeys((data.get("research_sources") or []) + sources))
    pk = agents.package(ask, " ".join(s["narration"] for s in data["scenes"]), data.get("brand") or data.get("topic", ""),
                        agents.fact_sheet(data.get("pick")))
    known = "\n".join([" ".join(s["narration"] for s in data["scenes"]), agents.fact_sheet(data.get("pick")),
                       str((data.get("pick") or {}).get("source_text", ""))])
    agents.clean_package(pk, known)
    own = agents.clean_package({"titles": [data["title"]], "description": data.get("description", "")}, known)
    data["title"] = own["titles"][0] if own.get("titles") else agents._calm_caps(data["title"])
    data["description"] = own.get("description", data.get("description", ""))
    # standards editor: no title / on-screen text / description may promise something untrue
    cand = list(dict.fromkeys([data["title"]] + [str(t) for t in (pk.get("titles") or [])]))
    good, data["description"], bad_screen, safe = agents.claim_check(
        ask_light, cand, data.get("description", ""), [data.get("hook_text", "")], agents.fact_sheet(data.get("pick")),
        " ".join(s["narration"] for s in data["scenes"]))
    if pk.get("titles"):
        try:
            best_t = pk["titles"][int(pk.get("best_title", 0))]
        except (TypeError, ValueError, IndexError):
            best_t = pk["titles"][0]
        pk["titles"] = [t for t in pk["titles"] if t in good]
        pk["best_title"] = pk["titles"].index(best_t) if best_t in pk["titles"] else 0
    if data["title"] not in good:
        data["title"] = good[0] if good else (safe or data["title"])
    if data.get("hook_text") and data["hook_text"] in bad_screen:
        data["hook_text"] = ""
    S.log("quality", "Standartlar editörü", "fixed" if len(good) < len(cand) or bad_screen else "ok",
          f"{len(cand) - len(good)} misleading titles removed")
    S.log("publishing", "Paketleyici", "ok" if pk.get("titles") else "warn", f"{len(pk.get('titles') or [])} titles")
    titles = [norm_text(t).strip() for t in (pk.get("titles") or []) if norm_text(t).strip()]
    if titles:
        try:
            best = int(pk.get("best_title", 0))
        except (TypeError, ValueError):
            best = 0
        data["title"] = titles[best if 0 <= best < len(titles) else 0][:95]
        data["alt_titles"] = [t for t in titles if t != data["title"]]
    data["tags"] = agents.smart_tags(data.get("brand"), data.get("topic"), data.get("angle"),
                                     [norm_text(t).strip().lstrip("#") for t in data.get("tags", [])])
    data["localizations"] = agents.translate_meta(ask_light, data["title"][:95], data.get("description", ""))
    S.log("publishing", "Çevirmen", "ok" if data["localizations"] else "warn",
          f"{len(data['localizations'])} languages")
    return data


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir()
    OUT.mkdir(exist_ok=True)

    used = json.loads(HIST.read_text()) if HIST.exists() else []
    S = Studio("short")
    try:
        data = write_short(used, S)
    except SystemExit as e:  # every AI writer is down (daily limits): use a ready script from the bank
        data = bank.take("short", used)
        if not data:
            raise
        S.log("content", "Yedek senaryo deposu", "warn", f"{e} - used a banked script: {data['title'][:60]}",
              topic=data.get("topic") or data["title"], producer_overall=(data.get("producer") or {}).get("overall"))
    voice = NARRATOR
    print("Voice:", voice, "| Cast:", data.get("cast"))

    W_, H_ = 1080, 1920
    VOICE_RATE["value"] = "+18%"
    cast = make_cast(data, H_, W_)
    all_words, video_parts, audio_parts, pool, chart_times, kinds, chart_sfx = [], [], [], [], [], {}, []
    offset = 0.0
    first_bg = None
    voiced = voice_all([s["narration"] for s in data["scenes"]], voice, "voice_", tail=0.06)
    for i, s in enumerate(data["scenes"]):
        if s.get("joke") and i < len(data["scenes"]) - 1:  # (the last scene loops back to the start)
            voiced[i] = add_beat(voiced[i], 0.4)
            s["_beat"] = 0.4
    for i, scene in enumerate(data["scenes"]):
        words, length, wav = voiced[i]
        audio_parts.append(wav)
        out = WORK / f"scene_{i}.mp4"
        if scene.get("chart"):
            samples = fx.read_wav(wav)[0][:, 0]
            for et, ek in visuals.chart_segment(scene["chart"], length, out, W_, H_, cast["chart"], samples):
                chart_sfx.append((offset + et, ek))
            chart_times.append((offset, offset + length))
            kind = "chart"
        else:
            last = i == len(data["scenes"]) - 1
            if last and first_bg is not None:
                # seamless loop: the last scene ends where the first begins (same place, same framing),
                # so when the Short replays, the cut back to the start is invisible
                bg, kind = first_bg, "loop"
                scene["action"], scene["sign_text"] = "stand", ""
                for key in ("mood", "prop", "effect"):  # same light and props as the first frame
                    scene[key] = data["scenes"][0].get(key)
            else:
                bg, kind = pick_background(scene, i, W_, H_, pool, allow_new=True, seed=i)
            if i == 0:
                first_bg = bg
                scene["action"] = "stand"  # the very first frame must already show the character big
                if data.get("hook_text"):
                    scene["sign_text"] = ""  # the hook text sits at the top: no wall sign behind it
            punches, shakes = scene_mod.build_scene(out, W_, H_, length, scene, words, str(wav), cast, bg,
                                                    shot_len=length + 1 if last else 2.6, seed=i, flash=False,
                                                    whip=(0 < i and not last),
                                                    first_framing="medium" if i == 0 or last else None)
            if i > 0:
                chart_sfx.append((offset, "whoosh"))
            chart_sfx.extend((offset + st, "boom") for st in shakes)
            chart_sfx.extend((offset + st, k) for st, k in scene.get("_sfx", []))
        video_parts.append(out)
        kinds[kind] = kinds.get(kind, 0) + 1
        all_words += [(w, s + offset, e + offset) for (w, s, e) in words]
        offset += length
        print(f"Scene {i + 1}/{len(data['scenes'])} done ({length:.1f}s, {kind})")

    for name, parts in (("video", video_parts), ("audio", audio_parts)):
        (WORK / f"{name}.txt").write_text("".join(f"file '{p}'\n" for p in parts))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(WORK / "video.txt"),
         "-c", "copy", str(WORK / "video.mp4")])
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(WORK / "audio.txt"),
         "-c:a", "pcm_s16le", str(WORK / "voice.wav")])

    stats = write_ass(all_words, WORK / "captions.ass", data.get("hook_text", ""), chart_times)
    events = ([(a, "whoosh") for a, _ in chart_times] + [(a + 0.35, "sting") for a, _ in chart_times]
              + chart_sfx  # (no whoosh at 0: it would mark the loop)
              + [(t, "pop") for t, _ in stats])
    fx.sfx_track(events, offset, WORK / "sfx.wav")
    music = fx.music_input(str(WORK), offset, fx.mood_for(data.get("angle")))
    final = OUT / "short.mp4"
    fc = f"[0:v]{fx.CINEMA},{fx.subtitles_filter()}[v];" + fx.final_audio_filter(offset, voice_lufs=-14, loop=True)
    run(["ffmpeg", "-y", "-i", str(WORK / "video.mp4"), "-i", str(WORK / "voice.wav"),
         "-stream_loop", "-1", "-i", music, "-i", str(WORK / "sfx.wav"),
         "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-t", f"{offset:.2f}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
         "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(final)], cwd=WORK)

    tags = data.get("tags", [])
    info = (f"TITLE:\n{data['title'][:95]}\n\nDESCRIPTION:\n{data.get('description', '')}\n\n"
            f"#Shorts #business #brandstory\n\nTAGS:\n{', '.join(tags)}\n\n"
            + ("OTHER TITLE OPTIONS:\n" + "\n".join(f"- {t}" for t in data.get("alt_titles", [])) + "\n\n"
               if data.get("alt_titles") else "") +
            f"STORY ANGLE: {data.get('angle', '')}\n"
            "FACT CHECKER AGENT CORRECTED: " + ("; ".join(data.get("agent_notes", [])) or "nothing") + "\n"
            f"PRODUCER SCORES: {data.get('producer') or '-'}\n"
            f"AI IMAGES USED: {visuals._state['used']} | SCENES: {kinds}\n\n"
            "CHECK BEFORE UPLOAD (verify these facts online):\n"
            + "\n".join(f"- {v}" for v in data.get("verify", [])) + "\n")
    (OUT / "upload_info.txt").write_text(info, encoding="utf-8")
    S.log("production", "Ses + görüntü + montaj", "ok" if visuals._state["used"] else "warn",
          f"{offset:.0f}s, {visuals._state['used']} AI images, scenes {kinds}", seconds=round(offset, 1))
    rest = sources_line(data.get("sources")) + "#Shorts #business #brandstory"
    write_meta("short", data["title"][:95], f"{data.get('description', '')}\n\n" + rest, tags, None,
               data.get("localizations"), rest)

    used.append(" - ".join(x for x in (data.get("brand"), data.get("topic") or data["title"]) if x))
    HIST.write_text(json.dumps(used, indent=1))
    learn.log_produced("short", data["title"][:95], data.get("alt_titles"), data.get("angle", ""), data.get("brand", ""))
    print(f"DONE: {final} ({offset:.1f}s)")


if __name__ == "__main__":
    main()
