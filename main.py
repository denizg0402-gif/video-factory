"""Boardroom Tales - animated YouTube Shorts (true business & brand stories), plus helpers the long videos share.

Pipeline: verified story -> script -> agent team (agents.py) -> voice (checked for cut-offs, one voice per video)
-> animated cartoon scenes or charts -> captions, hook text, music, sound effects -> output/short.mp4,
meta.json, upload_info.txt and the studio's work log (studio.py decides publish or hold afterwards).
"""
import asyncio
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
import zlib

import edge_tts
import requests
from PIL import Image, ImageFont

import acting
import agents
import covers
import meeting
import badge
import bank
import gates
import learn
import library
import objects
import prepublish
import story_seeds
import strategy
import newspaper
from llm import (call_small, ask, ask_judge, ask_light,  # noqa: F401
                 call_gemini, call_groq, call_openrouter, check, parse_json)
from studio import Studio
import fx
import rig
import room
import search_desk
import toyfilm
import variety
import scene as scene_mod
import visuals
import voicebox

ROOT = pathlib.Path(__file__).parent.resolve()
WORK = ROOT / "work"
OUT = ROOT / "output"
HIST = ROOT / "topics.json"


def told():
    """Every story of the channel so far. A damaged list must not stop the channel: then the stories we know from the log count."""
    try:
        d = json.loads(HIST.read_text(encoding="utf-8")) if HIST.exists() else []
        if isinstance(d, list):
            return [str(x) for x in d if x]
        print("::warning title=Memory::topics.json is no list")
    except (OSError, ValueError) as e:
        print("::warning title=Memory::topics.json is damaged:", str(e)[:100])
    return [f"{x.get('brand') or ''} - {x.get('title') or ''}" for x in learn.load() if isinstance(x, dict)]

# one narrator for men, one for women, always the same two: a recognisable voice builds a channel (and random voices look like a content farm)
NARRATOR = os.environ.get("NARRATOR_VOICE") or "en-US-AndrewNeural"  # empty GitHub variable = default
NARRATORS = {"male": NARRATOR, "female": os.environ.get("NARRATOR_VOICE_FEMALE") or "en-US-AvaNeural"}      # (the web voices, only when ours fail)
SHE = re.compile(r"\b(she|her|hers|herself)\b", re.I)
HE = re.compile(r"\b(he|him|his|himself)\b", re.I)


def _all_narration(d):
    """Every 'narration' string anywhere in a script (Shorts scenes or long-video chapters)."""
    out = []
    if isinstance(d, dict):
        for k, v in d.items():
            if k == "narration" and isinstance(v, str):
                out.append(v)
            elif isinstance(v, (dict, list)):
                out += _all_narration(v)
    elif isinstance(d, list):
        for v in d:
            out += _all_narration(v)
    return out


def story_gender(text, hint=None):
    """Who the story is about, from the words the narrator actually says (she/her vs he/his): the writer's
    guess only decides when the script itself is unclear."""
    s, h = len(SHE.findall(text or "")), len(HE.findall(text or ""))
    if s >= 2 and s >= 1.5 * h:
        return "female"
    if h >= 2 and h >= 1.5 * s:
        return "male"
    return "female" if str(hint or "").lower() == "female" else "male"


def settle_gender(data, said=""):
    """Fixes the main character's gender once per video (picture, thumbnail and voice all follow it). said: the narration, when it is not in
    data. The words that are heard decide, then the facts, then the writer's guess. The writers' room only guesses too; a story of the
    library was cast by hand."""
    cast = data.get("cast") if isinstance(data.get("cast"), dict) else {}
    data["cast"] = cast
    main_ = cast.get("main") if isinstance(cast.get("main"), dict) else {}
    cast["main"] = main_
    if not main_.get("gender_checked") or (data.get("room") and not main_.get("gender_settled")):
        said = said or " ".join(_all_narration(data))
        s, h = len(SHE.findall(said)), len(HE.findall(said))
        facts = "" if max(s, h) >= 2 and max(s, h) >= 1.5 * min(s, h) else " ".join((data.get("_pick") or data.get("pick") or {}).get("facts") or [])
        was = main_.get("gender")
        main_["gender"] = story_gender(said + " " + facts, was)
        main_["gender_checked"] = main_["gender_settled"] = True
        if was and was != main_["gender"]:
            print(f"cast: the main person is {main_['gender']}, not {was} (she {s}, he {h})")
    return main_["gender"]


def narrator_for(data, said=""):
    """The person on the picture moves the lips, so the voice is hers or his (owner, 30 Dec 2026: a woman who speaks with a man's voice is
    the silliest thing there is). Men's stories keep voice 3 of 24 Dec 2026. One video never has two voices."""
    PIPER["gender"] = "female" if settle_gender(data, said) == "female" else "male"      # (our own voices and the simple backup follow it too)
    return NARRATORS[PIPER["gender"]]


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


def speakable(text):
    """Symbols a narrator cannot say: '<0.2%' was read as '0.2' and captioned '<0.2'. Written out in words,
    so the voice, the captions and the script all say the same thing."""
    t = str(text or "")
    t = re.sub(r"<\s*(?=[$\d])", "less than ", t)
    t = re.sub(r">\s*(?=[$\d])", "more than ", t)
    t = re.sub(r"~\s*(?=[$\d])", "about ", t)
    t = re.sub(r"(?<=\w)\s*&\s*(?=\w)", " and ", t)
    t = re.sub(r"(?<=\d)\s*(?:x|×)(?=\s|$|[.,])", " times", t)  # '10x' -> '10 times'
    # written shorthand a voice reads badly ('US$35' was captioned like that, '$1.5M' was read 'one point five em')
    t = re.sub(r"\bUS\$\s*(?=\d)", "$", t)
    t = re.sub(r"(?<![\d.,$\u00a3\u20ac])3M(?![\w-])", "3\u2060M", t)      # the company, not '3 million' (found 23 Dec)
    for unit, word in (("M|MM|mn|mln", "million"), ("B|bn|bln", "billion"), ("T|tn", "trillion"), ("K|k", "thousand")):
        t = re.sub(rf"(?<=\d)\s?(?:{unit})(?![\w-])", f" {word}", t)
    t = t.replace("\u2060", "")
    t = re.sub(r"(?<![\w])(?:No\.|#)\s?(?=\d)", "number ", t)
    for short, full in (("vs", "versus"), ("approx", "about"), ("incl", "including"), ("dept", "department"),
                        ("govt", "government"), ("yrs", "years"), ("yr", "year")):
        t = re.sub(rf"\b{short}\b\.?(?=\s)", full, t, flags=re.I)
    t = re.sub(r"\s*\be\.g\.,?\s*", " for example ", t)
    t = re.sub(r"\s*\bi\.e\.,?\s*", " that is ", t)
    t = re.sub(r"\s*\(([^()]{1,60})\)", r", \1,", t)         # brackets have no sound
    t = re.sub(r",\s*([.,;!?])", r"\1", t)
    t = t.replace(";", ",").replace(" / ", " or ")
    return re.sub(r"[ \t]+", " ", t).strip()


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


# Rotating story angles keep the channel from repeating the same kind of video.
ANGLES = learn.ANGLES  # the story angles live in learn.py, next to their view statistics


def real_claim(x):
    """Drops template echoes like '...' or 'claims a human should still verify' from the writer's lists."""
    x = str(x or "").strip()
    return len(x) >= 6 and "..." not in x and "should still verify" not in x.lower()


def build_prompt(used, angle, pick=None):
    name = agents.famous_name(pick) if pick else ""
    chosen = (f"Tell THIS story: {pick['topic']} (brand: {pick['brand']}). "
              + (f"Viewers know it as '{name}': use that name in the title and say it in the first sentence.\n"
                 if name and name != pick["brand"] else "")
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
        + agents.RHYTHM +
        "- Do NOT list events like a timeline. Pick the single most surprising thread of the story and leave out facts "
        "that do not serve it. A Short is one punchline, not a summary. The beats (the formula of the most-watched "
        "cartoon-story Shorts): 1 = HOOK, a paradox stated as a plain fact, no setup, 8-13 words ('A company sold "
        "the ugliest shoe in America and made a billion dollars.'); 2 = SETTING in ONE line, past tense, one exact "
        "number or year; 3 = ESCALATION: an obstacle or a doubter FROM THE FACT SHEET (what they really "
        "did, e.g. 'Seven investors passed.'; when the sheet has no doubters leave them out - 'investors sneered' "
        "and 'jewelers whispered' are inventions), the stakes climbing; 4 = a MYSTERY beat ('So why did it work?' or "
        "'Wait...'); 5 = the PIVOT, start with 'You see,' and explain the real business trick with an everyday "
        "comparison the viewer knows ('like a restaurant that loses money on fries to sell you the drink'); "
        "6 = the ironic PAYOFF in one or two short lines - the biggest reveal is the VERY LAST line, nothing after it: "
        "no moral, no lesson, no question (the most-watched story Shorts end on the reveal and loop back to the hook). "
        "Around second 12 (scene 3) put ONE short open question the story answers later ('So why would a store "
        "give its best idea away?'): it keeps people watching past the first swipe point. "
        "Each scene follows from the previous one ('but', 'so', 'then'), never a list of dates. Simple past "
        "tense from the first line to the last, contractions, sentences around 12 words.\n"
        "- Tell ONE flowing story: never mention the video, a chart, a counter, the screen or 'stay tuned'. Stay in "
        "one tense. Introduce every person with full name and role the first time.\n"
        "- Humor is observational: point out the irony or absurdity of what REALLY happened (e.g. 'They had one "
        "job.'), not random comparisons with unrelated things.\n"
        "- Use only well-known, verifiable facts. Never invent numbers, quotes or dates. "
        "If unsure, say 'around' or leave the detail out. Tell stories; never give investment advice.\n"
        "- Total narration 92-112 words (35-40 seconds: nobody may look away for a moment), 6 scenes, conversational English, short punchy sentences, "
        "told like a cartoon story: a character, a goal, a problem, ONE surprising twist near the end. Avoid clichés such as "
        "'jaw-dropping', 'buckle up', 'let's dive in', 'game-changer'.\n"
        "- Scene 1 is a strong hook in the first 2 seconds: a strange true statement, no date, no setup. "
        "Include at least 2 concrete numbers or years. The last scene lands the payoff in one short punchy line and "
        "STOPS - no question, no moral. Shorts replay in a loop: write the very last line so it leads naturally back "
        "into the first line (the viewer keeps watching the start again).\n"
        "- comment_question: ONE specific question for the comments, answerable in a few words, best a choice the "
        "viewer would make in the story (e.g. 'Would you have said yes?'), never a vague 'what do you think?'. It goes "
        "in the description, NOT in the narration.\n"
        "- cast: the main cartoon character (an archetype like 'the founder' or 'the CEO', NOT a real person's "
        "likeness) and optionally a rival. Each look uses ONLY these options: hat one of none|fedora|cap|top|"
        "hardhat|beanie, gender male|female (the gender of the real person the story is about - a woman's story "
        "gets a woman), hair one of none|spiky|side|bun|short (men) or long|bob|ponytail|bun (women), mustache "
        "true/false, beard true/false, glasses true/false, suit_color and hat_color as hex like '#2f5fb3'. "
        "Pick a look that fits the story's era/industry.\n"
        "- For each scene:\n"
        "  * 'emotion' of the main character: one of neutral|happy|excited|amazed|shocked|worried|angry|sad|smug|"
        "thinking. It must FIT what this scene says: amazed = a GOOD surprise, shocked = a BAD surprise, worried = "
        "stress (the only ones that sweat). Good news never gets worried/shocked. Vary it with the story beats.\n"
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
        "- Title max 60 characters, includes the brand name, in the style of the most-watched story Shorts: 'Why ...', "
        "'The ... That ...', 'How a ... ' or 'What ... Really ...', naming a surprising object or outcome WITHOUT "
        "giving the answer (e.g. 'Why Crocs Gave Away 100,000 Free Shoes', 'The Ugly Shoe That Saved Crocs'). "
        "At most one number. No clickbait lies.\n"
        "- hook_text: 2-5 words ALL CAPS shown on screen during the first 3 seconds (e.g. 'THE $1 BILLION MISTAKE'). "
        "Any number in it must be a real number from the story (fact sheet), never invented.\n"
        "- verify: every number, date and claim in the script (including chart numbers).\n"
        "Return ONLY JSON in this shape:\n"
        '{"topic": "...", "title": "...", "hook_text": "...", "description": "2 sentences", "comment_question": "...", "tags": ["..."], '
        '"cast": {"main": {"gender": "male", "hat": "fedora", "hair": "none", "mustache": true, "beard": false, "glasses": false, '
        '"suit_color": "#2f5fb3", "hat_color": "#4f6b3a"}, "rival": null}, '
        '"scenes": [{"narration": "...", "emotion": "...", "background": "...", "show_character": true, '
        '"rival": false, "action": "walk_in", "prop": "none", "effect": "none", "gag": "none", "extras": 0, "mood": "day", "sign_text": "", '
        '"search": "...", "chart": null}], "verify": ["..."]}'
    )


def choose_short(used):
    """The story of the day with its research: (pick or None, angle)."""
    used = list(used) + gates.failed_today()  # a story that failed a quality gate today is not tried again
    angle = learn.pick_angle(ANGLES, "short")
    niche = strategy.pick_niche()
    print("Story angle:", angle, "| niche:", niche)
    pick = agents.choose_story(ask, used, angle, "Short (37 seconds)", niche)
    return pick, story_seeds.fit_angle(angle, pick, ANGLES)


def generate_script(used, chosen=None):
    used = list(used) + gates.failed_today()
    pick, angle = chosen or choose_short(used)
    for attempt in range(3):
        prompt = build_prompt(used, angle, pick)
        writers = (call_groq, call_gemini, call_openrouter)
        if attempt == 2 and not bank.files("short"):
            writers += (call_small,)  # a banked script (written by the big model) is better than a small model's
        for fn in writers:
            try:
                data = parse_json(fn(prompt))
                for k in ("title", "topic", "description", "hook_text"):
                    data[k] = norm_text(data.get(k)).strip()
                data["topic"] = clean_topic(data["topic"], angle, pick, data.get("brand"))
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


# How a feeling sounds: (speed in points on top of VOICE_RATE, pitch in Hz). Small steps, so it stays one calm narrator; without them every
# scene had exactly the same melody, which is what makes a computer voice tiring.
DELIVERY = {"excited": (4, 5), "amazed": (2, 5), "shocked": (3, 4), "happy": (2, 3), "smug": (-1, -2), "angry": (3, -1), "worried": (-2, -2), "sad": (-5, -5), "thinking": (-3, 0)}


def delivery(emotion="", k=0, n=9):
    """(rate, pitch) of one scene for the voice service. The first scene has a little more energy, the last one comes to rest."""
    more, pitch = DELIVERY.get(str(emotion or ""), (0, 0))
    more += 2 if k == 0 else -2 if k == n - 1 and n > 12 else 0
    return f"{max(0, min(20, int(VOICE_RATE['value'].strip('%+') or 0) + more)):+d}%", f"{pitch:+d}Hz"


async def synth(text, voice, path, how=None):
    rate, pitch = how or (VOICE_RATE["value"], "+0Hz")
    try:
        comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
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
PIPER = {"dead_edge": False, "voices": {}, "gender": "male"}
PIPER_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/"
PIPER_URLS = {"male": PIPER_BASE + "ryan/high/en_US-ryan-high.onnx",
              "female": PIPER_BASE + "lessac/high/en_US-lessac-high.onnx"}


def piper_voice():
    g = PIPER.get("gender") if PIPER.get("gender") in PIPER_URLS else "male"
    if g not in PIPER["voices"]:
        print(f"  installing the backup voice (Piper, {g})...")
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "piper-tts>=1.2,<2"], check=True)
        model = WORK / f"piper_{g}.onnx"
        for url, path in ((PIPER_URLS[g], model), (PIPER_URLS[g] + ".json", WORK / f"piper_{g}.onnx.json")):
            if not path.exists():
                r = requests.get(url, timeout=300)
                r.raise_for_status()
                path.write_bytes(r.content)
        from piper import PiperVoice  # noqa: PLC0415
        PIPER["voices"][g] = PiperVoice.load(str(model))
    return PIPER["voices"][g]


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


def fake_words(text, duration):
    ws = text.split()
    total = sum(len(w) for w in ws) or 1
    t, res = 0.0, []
    for w in ws:
        d = duration * len(w) / total
        res.append((w, t, t + d))
        t += d
    return res


VOICE_GAP = float(os.environ.get("VOICE_GAP", "0.7"))  # seconds between calls to the voice service


class WebVoiceGone(Exception):
    """The web voice does not answer any more: the whole script goes to one of our own voices."""


def voice_scene(text, voice, base, tail=0.25, how=None, own_first=False):
    """Text -> clean wav with exact length. Retries when the voice service sends back
    cut-off audio (one cause of 'the sound stops in some places')."""
    mp3, wav = WORK / f"{base}.mp3", WORK / f"{base}.wav"
    expected = max(1, len(text.split()))
    words, dur = [], 0.0
    # the free voice service drops connections (close code 1006) when it is called back to back - in the
    # 14 Dec dry run 29 of ~100 calls failed once or more. A short breath between calls and a patient back-off
    # (up to ~3 minutes in total) keep the main voice; the robotic backup voice is the very last resort.
    waits = (3, 6, 12, 20, 30, 45, 60, 0)
    for attempt in range(0 if PIPER["dead_edge"] else len(waits)):
        try:
            time.sleep(VOICE_GAP)
            words = asyncio.run(synth(text, voice, mp3, how if attempt < 4 else None))
            run(["ffmpeg", "-y", "-i", str(mp3), "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(wav)])
            dur = fx.wav_duration(wav)
        except (Exception, SystemExit) as e:  # noqa: BLE001
            print(f"  voice attempt {attempt + 1} failed: {str(e)[:120]}")
            time.sleep(waits[attempt])
            continue
        too_short = dur < expected * 0.2          # nobody speaks 5 words per second
        cut = bool(words) and (len(words) < expected * 0.6 or words[-1][2] > dur + 0.3)
        if not too_short and not cut:
            break
        print(f"  voice looked cut off (attempt {attempt + 1}), retrying")
        time.sleep(2)
    if dur <= 0 and own_first and not PIPER["dead_edge"]:
        PIPER["dead_edge"] = True
        raise WebVoiceGone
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
    if PAUSE["most"]:
        words = fx.tighten(wav, words, PAUSE["most"])
        dur = fx.wav_duration(wav)
    # round up to a whole video frame, so picture and sound never drift apart over a long video
    length = math.ceil((dur + tail) * 30) / 30
    padded = WORK / f"{base}_p.wav"
    run(["ffmpeg", "-y", "-i", str(wav), "-af", "apad", "-t", f"{length:.3f}", "-ar", "44100", "-ac", "1",
         "-c:a", "pcm_s16le", str(padded)])
    return words, length, padded


PAUSE = {"most": 0.34}   # seconds: longer pauses inside a scene are shortened (Shorts and long videos)
BEAT_SEC = 0.5  # silence after a punchline (with a deadpan close-up): the viewer gets time to laugh


def add_beat(voiced, beat=BEAT_SEC):
    """(words, length, wav) -> the same with `beat` seconds of silence added at the end."""
    words, length, wav = voiced
    longer = math.ceil((length + beat) * 30) / 30
    out = wav.with_name(wav.stem + "_beat.wav")
    run(["ffmpeg", "-y", "-i", str(wav), "-af", "apad", "-t", f"{longer:.3f}", "-ar", "44100", "-ac", "1",
         "-c:a", "pcm_s16le", str(out)])
    return words, longer, out


def add_headline(clip, scene, length, bg, cast, w, h, brand=""):
    """If the scene has a news moment: the spinning front page first, then the rest of the cartoon scene.
    Returns (clip, [(time, sound)]). Any problem -> the plain scene (a headline is a bonus)."""
    news = scene.get("headline")
    if not news:
        return clip, []
    try:
        sec = newspaper.headline_seconds(length)
        colors = rig.brand_colors(brand)
        color = rig._hex(colors[0], (200, 40, 40, 255))[:3] if colors else (200, 40, 40)
        portrait = rig.draw_character(cast["main"].look, rig.clean_emotion(scene.get("emotion")), "hands_up",
                                      mouth=1, size=500)
        paper = clip.with_name(clip.stem + "_news.mp4")
        events = newspaper.segment(news["text"], sec, paper, w, h, bg, news.get("date", ""), color, portrait)
        final = clip.with_name(clip.stem + "_headline.mp4")
        newspaper.with_headline(clip, paper, sec, final)
        return final, events
    except Exception as e:  # noqa: BLE001
        print("headline skipped:", str(e)[:120])
        return clip, []


def own_voice(texts, name, prefix, tail, moods, most=None):
    """The whole script with one of our own voices (voicebox.py), in the form voice_scene() gives. None when it does not work.
    most: the length in seconds a Short should not pass; a longer one is read once more, up to a tenth faster."""
    if os.environ.get("NO_VOICEBOX"):
        return None
    got = voicebox.read(name, texts, moods, WORK, prefix + "own_", who=PIPER["gender"])
    if not got:
        return None
    total = sum(x[1] for x in got)
    if most and total > most and name == "kokoro":
        pace = round(min(1.10, total / (most - 1)), 3)
        quick = voicebox.read(name, texts, moods, WORK, prefix + "quick_", pace=pace, who=PIPER["gender"])
        if quick:
            print(f"voice: {total:.0f} s is long for a Short, read a little faster: {sum(x[1] for x in quick):.0f} s (pace {pace})")
            got = quick
    out = []
    for words, _sec, path in got:
        wav = pathlib.Path(path)
        words = fx.tighten(wav, words, PAUSE["most"]) if PAUSE["most"] else words
        length = math.ceil((fx.wav_duration(wav) + tail) * 30) / 30
        padded = wav.with_name(wav.stem + "_p.wav")
        run(["ffmpeg", "-y", "-i", str(wav), "-af", "apad", "-t", f"{length:.3f}", "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(padded)])
        out.append((words, length, padded))
    print(f"voice: {name}, {PIPER['gender']}")
    return out


def voice_all(texts, voice, prefix="voice_", tail=0.25, moods=(), most=None):
    """Voices every scene BEFORE the picture is made. If the main voice dies half way, the scenes already done
    are voiced again with the backup voice: one video never switches voices in the middle."""
    own = voicebox.engine()
    if own != "edge":
        got = own_voice(texts, own, prefix, tail, moods, most)
        if got:
            return got
        print("::warning title=Own voice failed::the web voice reads today")
    out = []
    for i, text in enumerate(texts):
        try:
            out.append(voice_scene(text, voice, f"{prefix}{i}", tail, delivery(moods[i], i, len(texts)) if i < len(moods) else None, own_first=not PIPER["dead_edge"]))
        except WebVoiceGone:            # our own voices first, the simple one last
            print("::warning title=Web voice gone::the whole script is read by another voice")
            for name in voicebox.ENGINES:
                got = own_voice(texts, name, prefix, tail, moods)
                if got:
                    return got
            print("the simple backup voice reads everything, from the first scene")
            return [voice_scene(t, voice, f"{prefix}{k}", tail) for k, t in enumerate(texts)]
    return out


# ---------------------------------------------------------------- Footage


# ---------------------------------------------------------------- Captions
def ass_time(t):
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def hook_words(name, lines):
    """The words over the first seconds, made of the two lines of the cover. On a cover the name of the brand stands beside them; here it is said
    first (28 Dec 2026: 'FOR HER MUSEUM OF FAILURE' made no sense without 'BIC')."""
    lines = [str(x).strip() for x in lines if str(x or "").strip()]
    if not lines:
        return ""
    if name and not any(w.lower() in " ".join(lines).lower() for w in str(name).split() if len(w) > 2) and len(name) + len(lines[0]) <= 19:
        lines[0] = f"{name} {lines[0]}"
    return "\n".join(lines[:2])


def write_ass(words, path, hook_text="", skip=(), mute=(), hook_end=2.9):
    stats = [st for st in fx.find_stats(words, min_gap=5.0, start_after=3.2)
             if not re.fullmatch(r"(?:[A-Z]+ )?(1[89]|20)\d\d", st[1])  # a year alone says nothing
             and not any(a - 0.5 <= st[0] <= b for a, b in skip)]  # no pop-ups on top of charts
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
        "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,"
        "BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,"
        "Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
        f"Style: Default,{fx.caption_font()[0]},100,&H00FFFFFF,&H000000FF,&H00000000,&H78000000,{fx.caption_font()[1]},"
        "0,0,0,100,100,1,0,1,9,3,2,50,50,560,1\n"
        f"Style: Hook,{fx.big_font_name()},172,&H00FFFFFF,&H000000FF,&H00000000,&H96000000,{fx.big_bold()},0,0,0,100,100,1,0,1,9,3,8,70,70,150,1\n"
        + fx.stat_style(1080, 1920, 210) + "\n\n"
        "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n")
    chunks = fx.steady_chunks(words, 2)  # top Shorts swap 1-2 words at a time: eyes stay on the action; none flashes by
    lines = []
    free = 0.0      # when the last word went: two words that the listener heard at the same moment must not lie on top of each other
    for i, ch in enumerate(chunks):
        chunk_end = chunks[i + 1][0][1] if i + 1 < len(chunks) else ch[-1][2] + 0.2
        for k, w in enumerate(ch):
            start = w[1]
            end = ch[k + 1][1] if k + 1 < len(ch) else chunk_end
            start = max(start, free)
            end = max(end, start + 0.05)
            free = end
            if any(a - 0.05 <= start < b for a, b in mute):
                continue
            parts = []
            for j, t in enumerate(ch):
                tok = fx.ass_safe(str(t[0]).rstrip(".,;:—")).upper()  # captions show no full stops
                # the spoken word turns yellow and pops (118 % -> 110 % in 0.1 s): the eye follows the voice
                parts.append("{\\c&H00FFFF&\\fscx118\\fscy118\\t(0,100,\\fscx110\\fscy110)}" + tok
                             + "{\\c&HFFFFFF&\\fscx100\\fscy100}" if j == k else tok)
            lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,{' '.join(parts)}")
    if hook_text and hook_end >= 0.8:
        hook = r"\N".join(fx.ass_safe(x.upper()) for x in hook_text.split("\n") if x.strip())
        lines.append(f"Dialogue: 2,{ass_time(0)},{ass_time(hook_end)},Hook,,0,0,0,,"
                     "{\\fad(0,300)\\fscx80\\fscy80\\t(0,180,\\fscx105\\fscy105)\\t(180,320,\\fscx100\\fscy100)}" + hook)
    for t0, t1, text in fx.stat_events(stats, dur=1.6):
        lines.append(f"Dialogue: 1,{ass_time(t0)},{ass_time(t1)},Stat,,0,0,0,,{text}")
    path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
    return stats


def sources_line(sources):
    """'Sources: ...' for the description - shows the facts were checked (trust + original-content signal)."""
    s = [str(x).strip() for x in (sources or []) if str(x).strip()]
    made = ("\U0001F514 A new true business story every day - subscribe so you don't miss the next one.\n"
            "Original characters, animation and music by Boardroom Tales. Story researched and fact-checked; "
            "script and voice made with AI assistance.\n\n")
    return ("Sources checked: " + ", ".join(s[:6]) + "\n" + made) if s else made


def write_meta(kind, title, description, tags, thumbnail, localizations=None, rest="", alt_titles=(), covers_=(), name=""):
    """Machine-readable upload data (used by upload.py and handy for any assistant).
    localizations: {lang: {title, description}}; `rest` (chapters, sources) is added under each translation.
    alt_titles: checked backup titles - rescue.py uses one if the video does not take off."""
    loc = {}
    for k, v in (localizations or {}).items():
        d = (v.get("description") or "").strip()
        loc[k] = {"title": prepublish.clean_title(v["title"]), "description": ((d + "\n\n" if d else "") + rest).strip()[:4900]}
    (OUT / "meta.json").write_text(json.dumps({
        "kind": kind, "title": prepublish.clean_title(title), "covers": [list(c) for c in covers_ or []][:4], "name": name, "description": description[:4900],
        "tags": [t for t in tags if t][:15], "thumbnail": thumbnail, "localizations": loc,
        "alt_titles": [prepublish.clean_title(t) for t in alt_titles or [] if t and str(t) != title][:3],
        "video": "short.mp4" if kind == "short" else "long.mp4"}, indent=1, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- Main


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


def main_look(data):
    """The main character's look: the writer's choice, dressed in the brand's colours. The video and the
    thumbnail use this same function, so the thumbnail shows the character the viewer will see."""
    settle_gender(data)
    looks = data.get("cast") or {}
    seed = sum(map(ord, data.get("topic", "x")))
    look = rig.clean_look(looks.get("main"), seed)
    colors = rig.brand_colors(data.get("brand"))
    if colors and data.get("library") and (looks.get("main") or {}).get("suit_color"):
        colors = None  # hand-written stories chose their colours on purpose
    if colors:  # (the writers always name a suit colour, usually the same blue: the brand wins)
        suit, tie = colors
        if sum(rig._hex(tie, (0, 0, 0, 255))[:3]) > 640:  # a white tie would vanish on the white shirt
            tie = "#1a1a1a"
        look["suit"], look["tie"] = rig._hex(suit, look["suit"]), rig._hex(tie, look["tie"])
    return look


def _fit(draw, text, path, max_w, max_h, top=240):
    for size in range(top, 40, -6):
        f = ImageFont.truetype(path, size)
        box = draw.textbbox((0, 0), text, font=f, stroke_width=max(4, size // 14))
        if box[2] - box[0] <= max_w and box[3] - box[1] <= max_h:
            return f
    return ImageFont.truetype(path, 40)


def _wrap(words, n):
    if n <= 1 or len(words) < 2:
        return [" ".join(words)]
    best = min(range(1, len(words)), key=lambda k: abs(len(" ".join(words[:k])) - len(" ".join(words[k:]))))
    return [" ".join(words[:best]), " ".join(words[best:])]


def clean_topic(topic, angle, pick=None, brand=""):
    """The story's topic, never the angle: writers copy 'THE RISE: the one move that turned a small start into a
    giant' into the topic. The label is removed; if what is left is the angle's own description, the
    researched story topic is used instead (it is what the video is about)."""
    t = re.sub(r"^\s*(?:" + "|".join(re.escape(x.split(":")[0]) for x in ANGLES) + r")\s*[:\-–—]\s*", "",
               str(topic or ""), flags=re.I).strip()
    desc = set(re.findall(r"[a-z]+", str(angle or "").split(":", 1)[-1].lower())) - {"a", "the", "and", "of", "to"}
    words = set(re.findall(r"[a-z]+", t.lower())) - {"a", "the", "and", "of", "to"}
    copied = bool(desc) and len(words & desc) >= max(3, 0.6 * len(words))
    fallback = str((pick or {}).get("topic") or "").strip()
    bare = len(t.split()) <= 2 or (brand and t.lower().strip(" .") == str(brand).lower())  # 'Lego' says nothing
    if (copied or not t or bare) and fallback:
        return fallback
    if copied and brand:
        return f"{brand}: {t}"
    return t


def make_cast(data, h, w=None):
    """Puppets are drawn at about their on-screen size (bigger = slower, not sharper)."""
    if w is not None and h > w:
        h = int(h * 0.62)
    looks = data.get("cast") or {}
    seed = sum(map(ord, data.get("topic", "x")))
    look = main_look(data)
    cast = {"main": rig.Puppet(look, int(h * 0.9), seed)}
    cast["rival"] = (rig.Puppet(rig.clean_look(looks["rival"], seed + 1), int(h * 0.9), seed + 1, facing=-1)
                     if looks.get("rival") else None)
    # the same character, facing the chart, drawn at the size it has next to a chart
    cast["chart"] = rig.Puppet(look, int(h * (0.6 if w is not None and h > w else 0.8)), seed + 2, facing=-1)
    return cast


def recheck(S, scenes, checked, context, sheet):
    """Final fact check: every line a later agent wrote (comedy writer, producer, hook doctor...) is checked
    against the fact sheet once more, so no new sentence reaches the video unchecked."""
    changed = [s for s, old in zip(scenes, checked) if s["narration"] != old]
    if not changed:
        return 0
    notes, still = agents.fact_check(ask, changed, context, [], sheet)
    S.log("quality", "Son doğruluk kontrolü", "fixed" if notes else "ok",
          f"{len(changed)} rewritten scenes checked again, {len(notes)} fixes")
    return len(notes)


def final_desks(S, scenes, pick, web_notes, context, brand="", kind="short", story=""):
    """The quality gates, after every writer is done and before the voice (see gates.py): facts, clean
    language, grammar, native English, plain English, opening, length, acting - one by one. A gate that
    cannot be passed stops this script (gates.GateFailed); the normal fallback takes over."""
    pick = pick or {}
    for s in scenes:  # shorthand ('US$1.5M') is written out before the desks read it
        s["narration"] = speakable(s["narration"])
    source = "\n".join([agents.fact_sheet(pick), str(pick.get("source_text", "")), " ".join(pick.get("facts") or []),
                        " ".join(str(n) for n in (web_notes or []))])
    report = gates.run(S, scenes, ask=ask_light, strong=lambda p, c: ask_judge(p, c, ask), source=source, context=context, brand=brand, kind=kind,
                       story=history_entry(pick.get("brand") or brand, pick.get("topic", ""), pick))
    dropped = agents.check_counters(scenes)  # last, because every desk above may have changed the words
    if dropped and S is not None:
        S.log("quality", "Grafik denetçisi (son)", "fixed", f"{dropped} anlamsız sayaç kaldırıldı")
    return report


def history_entry(brand, topic, pick=None):
    """'Brand - topic [wiki:Page]': the Wikipedia page marks the STORY, so the same story told in other
    words is still recognised as used (agents.wiki_used)."""
    wiki = (pick or {}).get("wiki") or ""
    base = " - ".join(x for x in (brand, topic) if x)
    return f"{base} [wiki:{wiki}]" if wiki else base


SHORT_WORDS = 102  # Short narration target, about 37 s (owner, 24 Dec 2026: a minute is too long to keep the eyes on the screen)


def write_short(used, S, strict=False):
    """strict=True: only a script of the writers' room, never one of the older team. Everything with words. The writers' room (room.py) first; the older writers when it is empty or its script does
    not pass the exam. Returns the finished script (render-ready). Raises SystemExit when no AI writer works."""
    chosen = None
    if room.open_today():
        try:
            chosen = choose_short(used)
            pick, angle = chosen
            if pick:
                agents.deepen(ask_light, pick, want=22, parts=2)
                name = agents.famous_name(pick, pick.get("brand", "")) or pick.get("brand", "")
                S.log("content", "Hikaye avcısı + araştırmacı", "ok", pick["topic"], topic=pick["topic"], angle=angle)
                pick["_angle"] = angle
                data = room.as_short(room.make(pick, "short", name, S), pick, angle)
                return pack_short(S, data, name, room.ask)
        except (SystemExit, Exception) as e:  # noqa: BLE001
            print("Writers' room:", str(e)[:200])
            S.log("content", "Yazar odası", "warn", f"bugün senaryo çıkmadı: {str(e)[:120]}")
            gates.remember_failed(history_entry(pick.get("brand"), pick.get("topic"), pick) if chosen and chosen[0] else "")
            # (told(), not `used`: there the stories of the shelf are marked as taken. Until 26 Dec 2026 the shelf looked empty here and the older team wrote)
            if strict or library.shelf("short", told()) or bank.files("short"):
                raise SystemExit(f"writers' room: {str(e)[:150]}") from None
    if strict:
        raise SystemExit("the writers' room is closed or has no story")
    return old_short(used, S, chosen)


def old_short(used, S, chosen=None):
    """The older team: one draft, then a row of editors."""
    data = generate_script(used, chosen)
    words0 = sum(len(s["narration"].split()) for s in data["scenes"])
    name = agents.famous_name(data.get("pick"), data.get("brand", "")) or data.get("brand", "")
    data["name"] = name
    print("The name viewers know:", name)
    S.log("content", "Hikaye avcısı + araştırmacı", "ok" if data.get("pick") else "warn",
          (data.get("pick") or {}).get("topic", "no verified story, free writing"), topic=data.get("topic") or data["title"])
    S.log("content", "Senarist", "ok", f"{len(data['scenes'])} scenes, {words0} words", angle=data.get("angle", ""))
    # ---- agent team: retention editor -> fact checker -> packager
    context = f"{data.get('topic')} | {data['title']} | YouTube Short, 35-40 seconds"
    agents.edit_for_retention(ask, data["scenes"], context, max_ratio=1.05,
                              length_rule="- this is a Short: make every scene SHORTER or equal, never longer.\n")
    notes, still = agents.fact_check(ask, data["scenes"], context, data.get("verify", []),
                                     agents.fact_sheet(data.get("pick")))
    data["verify"] = still + data.get("verify", [])
    checked = [s["narration"] for s in data["scenes"]]  # what the fact checker approved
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
                                                  "YouTube Short (37 seconds)", agents.fact_sheet(data.get("pick")),
                                                  max_fix=3, max_ratio=1.4)
    data["producer"] = scores
    S.log("quality", "Yapımcı", "ok" if scores else "skip", str(scores or "no score"),
          producer_overall=(scores or {}).get("overall"))
    if better_title:
        data["title"] = better_title
    # length: about 37 seconds; a very thin draft gets more true detail, a long one is cut
    agents.expand(ask, data["scenes"], SHORT_WORDS, agents.fact_sheet(data.get("pick")))
    agents.shorten(ask, data["scenes"], 120)  # at most ~43 seconds
    hook = agents.hook_doctor(ask, data["scenes"], agents.fact_sheet(data.get("pick")), "YouTube Short",
                              topic=f"{data.get('brand', '')}: {data.get('topic') or data['title']}")
    S.log("content", "Kanca doktoru", "fixed" if hook else "ok", hook or "kept the opening")
    recheck(S, data["scenes"], checked, context, agents.fact_sheet(data.get("pick")))
    agents.drop_invented_quotes(data["scenes"], agents.fact_sheet(data.get("pick")) + " " +
                                str((data.get("pick") or {}).get("source_text", "")))
    data["gates"] = final_desks(S, data["scenes"], data.get("pick"), web_notes, context,
                                brand=name, kind="short")
    data["agent_notes"] = notes + web_notes
    data["sources"] = list(dict.fromkeys((data.get("research_sources") or []) + sources))
    return pack_short(S, data, name, ask)


def pack_short(S, data, name, ask):  # noqa: F811  (the packaging uses the writers it is given)
    """Front page, titles, cover, description and translations for a finished Short script."""
    n = agents.headlines(ask_light, data["scenes"], agents.fact_sheet(data.get("pick")), n=1, gap=3,
                         skip=(0, len(data["scenes"]) - 1))
    S.log("content", "Manşet yazarı", "ok", f"{n} newspaper front pages")
    data["searches"] = search_desk.suggestions(name or data.get("brand", ""))
    S.log("publishing", "Arama masası", "ok" if data["searches"] else "warn",
          "; ".join(data["searches"][:4]) or "cevap yok")
    pk = agents.package(ask, " ".join(s["narration"] for s in data["scenes"]), name or data.get("topic", ""),
                        agents.fact_sheet(data.get("pick")), kind="short", searches=data["searches"])
    known = "\n".join([" ".join(s["narration"] for s in data["scenes"]), agents.fact_sheet(data.get("pick")),
                       str((data.get("pick") or {}).get("source_text", ""))])
    agents.clean_package(pk, known)
    own = agents.clean_package({"titles": [data["title"]], "description": data.get("description", "")}, known)
    data["title"] = own["titles"][0] if own.get("titles") else agents._calm_caps(data["title"])
    data["description"] = own.get("description", data.get("description", ""))
    # standards editor: no title / on-screen text / description may promise something untrue
    seed = agents.seed_title(data.get("pick"), name, "short")
    if seed and pk.get("titles"):  # the hand-written headline of a seed story competes too
        pk["titles"] = list(dict.fromkeys(pk["titles"] + [seed]))
    data["title"] = (agents.plain_titles([data["title"]]) or [data["title"]])[0]
    cand = list(dict.fromkeys([data["title"]] + [str(t) for t in (pk.get("titles") or [])]))
    good, data["description"], bad_screen, safe = agents.claim_check(
        ask_light, cand, data.get("description", ""), [data.get("hook_text", "")], agents.fact_sheet(data.get("pick")),
        " ".join(s["narration"] for s in data["scenes"]),
        topic=f"{data.get('brand', '')}: {data.get('topic') or data['title']}")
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
        titles = [agents.fix_brand_glue(agents.fix_brand_glue(t, name), data.get("brand", "")) for t in titles]
        best = agents.pick_title(titles, best, name, "short")
        best, mins = meeting.decide(ask, titles, best, " ".join(s["narration"] for s in data["scenes"]),
                                    [data.get("hook_text", "")], "short",
                                    craft=[agents.title_score(t, name, "short") for t in titles])
        S.log("publishing", "Toplantı odası", "fixed" if mins.get("changed") else "ok", meeting.summary(mins))
        data["title"] = prepublish.clean_title(titles[best if 0 <= best < len(titles) else 0], 95)
        data["alt_titles"] = [t for t in titles if t != data["title"]]
    data["tags"] = agents.smart_tags(name or data.get("brand"), data.get("topic"), data.get("angle"), data["searches"][:4] +
                                     [norm_text(t).strip().lstrip("#") for t in data.get("tags", [])])
    q = re.sub(r"\s+", " ", norm_text(data.get("comment_question") or pk.get("pinned_comment") or "")).strip()
    if 10 <= len(q) <= 110 and q.endswith("?") and agents._nums_ok(q, agents._numbers(known)):
        data["description"] = f"{q} 👇\n\n{data.get('description', '')}".strip()  # the comment prompt
    found = covers.pick(ask, name, data["title"], " ".join(s["narration"] for s in data["scenes"]),
                        agents.fact_sheet(data.get("pick")), ask_light)
    data["covers"] = [list(c) for c in found]
    if found and not data.get("hook_text"):  # the opening words were judged misleading: use the cover's
        data["hook_text"] = hook_words(name, found[0])
    S.log("publishing", "Kapak odası", "ok" if found else "warn",
          " | ".join(" / ".join(c) for c in found[:2]) or "yeni kapak sözü çıkmadı")
    data["localizations"] = agents.translate_meta(ask, prepublish.clean_title(data["title"], 95), data.get("description", ""),
                                                  keep=(name, data.get("brand")))
    S.log("publishing", "Çevirmen", "ok" if data["localizations"] else "warn",
          f"{len(data['localizations'])} languages")
    return data


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir()
    OUT.mkdir(exist_ok=True)

    used = told()
    S = Studio("short")
    story = library.take("short", used, seasonal=True)  # (only the few weeks a seasonal story has its moment)
    data = None
    try:
        if not story and room.wanted():  # written in the evening by the room, with time and unused limits
            data = bank.take("short", used, room_only=True)
        if data is None and not story and room.open_today():
            try:
                data = write_short(used + library.reserved(), S)
            except SystemExit as e:
                print("No script from the writers today:", str(e)[:200])
        if data is None:
            story = story or library.take("short", used)
        if data is not None:
            pass
        elif story:  # a finished script of the shelf: straight to voice and pictures
            data = library.as_short(story)
            data["tags"] = agents.smart_tags(data["name"], data["topic"], data["angle"],
                                             search_desk.suggestions(data["name"])[:4] + data["tags"], limit=18)
            S.log("content", "Senaryo kütüphanesi", "ok", f"{story['file']}: {data['title'][:70]}", topic=data["topic"],
                  angle=data["angle"])
        else:
            data = write_short(used + library.reserved(), S)
    except SystemExit as e:  # every AI writer is down (daily limits): use a ready script from the bank
        data = bank.take("short", used)
        if not data:
            raise
        for desk in (gates.gate_filler, gates.gate_words):  # older banked scripts pass the newer desks (no AI)
            desk(None, data["scenes"], "", agents._numbers(" ".join(s["narration"] for s in data["scenes"])))
        agents.check_counters(data["scenes"])
        S.log("content", "Yedek senaryo deposu", "warn", f"{e} - used a banked script: {data['title'][:60]}",
              topic=data.get("topic") or data["title"], producer_overall=(data.get("producer") or {}).get("overall"))
    voice = narrator_for(data)
    print("Voice:", voice, "| Cast:", data.get("cast"))

    W_, H_ = 1080, 1920
    VOICE_RATE["value"] = "+2%"  # ~185 words a minute (measured 22 Dec: +5 % = 191): lively, but every word is clear
    visuals.avoid(data.get("brand"), data.get("name"))  # the image model would try to write the brand name (and misspell it)
    cast = make_cast(data, H_, W_)
    all_words, video_parts, audio_parts, pool, chart_times, kinds, chart_sfx = [], [], [], [], [], {}, []
    chart_kinds, pop_times, mute, badged = [], [], [], False
    offset = 0.0
    first_bg = None
    for s in data["scenes"]:
        s["narration"] = speakable(s["narration"])
    voiced = voice_all([s["narration"] for s in data["scenes"]], voice, "voice_", tail=0.06, moods=[s.get("emotion", "") for s in data["scenes"]], most=42)
    for i, s in enumerate(data["scenes"]):
        if s.get("joke") and i < len(data["scenes"]) - 1:  # (the last scene loops back to the start)
            voiced[i] = add_beat(voiced[i], 0.4)
            s["_beat"] = 0.4
    prev_bg = None
    look = zlib.crc32(data["title"].encode()) % 997   # every video has its own colours, poses, camera moves and patterns
    scene_mod.cutaway.STATE["count"] = look
    for i, scene in enumerate(data["scenes"]):
        words, length, wav = voiced[i]
        words = fx.punctuate(words, scene["narration"])  # captions end chunks at full stops
        audio_parts.append(wav)
        out = WORK / f"scene_{i}.mp4"
        if i == 0 and data.get("hook_text"):
            scene["_pop_from"] = 3.0  # the opening words come first
        if scene.get("headline"):
            scene["_pop_from"] = 2.6
        chart_ev = (scene_mod.safe_chart(scene, length, out, W_, H_, cast["chart"], fx.read_wav(wav)[0][:, 0])
                    if scene.get("chart") else None)
        if chart_ev is not None:
            for et, ek in chart_ev:
                chart_sfx.append((offset + et, ek))
            chart_times.append((offset, offset + length))
            chart_kinds.append((offset, scene["chart"].get("type")))
            kind = "chart"
            prev_bg = None
        else:
            last = i == len(data["scenes"]) - 1
            if last and first_bg is not None:
                # seamless loop: the last scene ends where the first begins (same place, same framing),
                # so when the Short replays, the cut back to the start is invisible
                bg, kind = first_bg, "loop"
                scene["action"], scene["sign_text"] = "stand", ""
                scene["_loop_end"] = 1.6  # the last picture is the first one: no insert there
                for key in ("mood", "prop", "effect", "rival", "extras"):  # same light, props and people
                    scene[key] = data["scenes"][0].get(key)
                scene["show_character"] = True  # the narrator stands where the first frame begins
            else:
                bg, kind = pick_background(scene, i, W_, H_, pool, allow_new=True, seed=look * 100 + i)
            if i == 0:
                first_bg = bg
                scene["action"], scene["show_character"] = "stand", True  # the first frame shows the character
                if data.get("hook_text"):
                    scene["sign_text"] = ""  # the hook text sits at the top: no wall sign behind it
            # whip pan (and its whoosh) only for a change of place between two cartoon scenes;
            # after a chart or into the same room it is a clean cut
            whip = 0 < i and not last and prev_bg is not None and not scene_mod.same_picture(bg, prev_bg)
            # the channel's name plate: once, after the viewer got something for it
            scene["_badge"] = not badged and not last and offset + length > 0.5 * sum(v[1] for v in voiced)
            punches, shakes = scene_mod.safe_scene(out, W_, H_, length, scene, words, str(wav), cast, bg,
                                                    shot_len=length + 1 if last else 2.6, seed=look * 100 + i, flash=False,
                                                    whip=whip,
                                                    first_framing="medium" if i == 0 or last else None)
            if whip:
                chart_sfx.append((offset, "whoosh"))
            chart_sfx.extend((offset + st, "boom") for st in shakes)
            chart_sfx.extend((offset + st, k) for st, k in scene.get("_sfx", []))
            pop_times += [(offset + pt, offset + pt + objects.POP_SEC) for pt, _ in scene.get("_pops") or []]
            pop_times += [(offset + a, offset + b) for a, b in scene.get("_inserts") or []]
            mute += [(offset + a, offset + b) for a, b in scene.get("_mute") or []]
            if scene.get("_badge_at") is not None:
                badged = True
                pop_times.append((offset + scene["_badge_at"], offset + scene["_badge_at"] + badge.SEC))
            out, news_sfx = add_headline(out, scene, length, bg, cast, W_, H_, data.get("brand", ""))
            chart_sfx.extend((offset + st, k) for st, k in news_sfx)
            prev_bg = bg
        video_parts.append(out)
        kinds[kind] = kinds.get(kind, 0) + 1
        all_words += [(w, s + offset, e + offset) for (w, s, e) in words]
        offset += length
        print(f"Scene {i + 1}/{len(data['scenes'])} done ({length:.1f}s, {kind})")

    for track, parts in (("video", video_parts), ("audio", audio_parts)):
        (WORK / f"{track}.txt").write_text("".join(f"file '{p}'\n" for p in parts))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(WORK / "video.txt"),
         "-c", "copy", str(WORK / "video.mp4")])
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(WORK / "audio.txt"),
         "-c:a", "pcm_s16le", str(WORK / "voice.wav")])

    stats = write_ass(all_words, WORK / "captions.ass", data.get("hook_text", ""),
                      chart_times + [(a - 1.6, b) for a, b in pop_times], mute)
    reveals = fx.reveal_times(chart_kinds, max_n=1)  # one big reveal per Short
    events = ([(a, "whoosh") for a, _ in chart_times] + [(r, "sting") for r in reveals]
              + chart_sfx  # (no whoosh at 0: it would mark the loop)
              + [(t, "pop") for t, _ in stats])
    fx.sfx_track(events, offset, WORK / "sfx.wav")
    music = fx.music_input(str(WORK), offset, fx.mood_for(data.get("angle")))
    final = OUT / "short.mp4"
    fc = (f"[0:v]{fx.CINEMA},{fx.subtitles_filter()}[v];"
          + fx.final_audio_filter(offset, voice_lufs=-14, loop=True, reveals=reveals))
    run(["ffmpeg", "-y", "-i", str(WORK / "video.mp4"), "-i", str(WORK / "voice.wav"),
         "-stream_loop", "-1", "-i", music, "-i", str(WORK / "sfx.wav"),
         "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-t", f"{offset:.2f}",
         *fx.final_encode("short"), str(final)], cwd=WORK)

    tags = data.get("tags", [])
    info = (f"TITLE:\n{prepublish.clean_title(data['title'], 95)}\n\nDESCRIPTION:\n{data.get('description', '')}\n\n"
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
          f"{offset:.0f}s, {visuals._state['used']} AI images, scenes {kinds}", seconds=round(offset, 1),
          script=" ".join(s["narration"] for s in data["scenes"]))
    rest = sources_line(data.get("sources")) + "#Shorts #business #brandstory"
    thumb = None
    try:
        mood = acting.valence(" ".join([data.get("title", ""), data.get("hook_text", "")]))
        emo = "shocked" if mood < 0 else "amazed"
        # (words of the cover room, or words that are always true: a hook line on a cover was cut in the middle)
        words = next((c for c in data.get("covers") or [] if len(c) >= 2 and not prepublish.wording(" ".join(c))), None) or prepublish.safe_words(data.get("name") or data.get("brand", ""), data["title"])
        data["covers"] = [list(words)] + [list(c) for c in data.get("covers") or [] if list(c) != list(words)]
        emo = covers.face_for(words[0], words[1], emo)
        cols = rig.brand_colors(data.get("brand"))
        covers.draw(OUT / "thumbnail_short.jpg", first_bg or Image.new("RGB", (W_, H_), (90, 80, 120)),
                    words[0], words[1], data.get("name") or data.get("brand", ""),
                    rig.draw_character(main_look(data), emo, covers.pose_for(emo, seed=len(variety.history("short"))), mouth=2, size=1500, facing=1),
                    covers.palette_for(), next((objects.plain(n, 420) for n in data.get("cover_objects") or []
                                                if objects.exists(n)), None), (W_, H_),
                    ((rig._hex(cols[0], (225, 20, 30, 255))[:3], (255, 255, 255)) if cols and sum(
                        rig._hex(cols[0], (0, 0, 0, 255))[:3]) < 480 else ((225, 20, 30), (255, 255, 255))))
        thumb = "thumbnail_short.jpg"
    except Exception as e:  # noqa: BLE001  (a cover is a bonus: never lose the video over it)
        print("Short cover skipped:", str(e)[:120])
    write_meta("short", prepublish.clean_title(data["title"], 95), f"{data.get('description', '')}\n\n" + rest, tags, thumb,
               data.get("localizations"), rest, data.get("alt_titles"), data.get("covers"), data.get("name") or data.get("brand", ""))

    used.append(history_entry(data.get("brand"), data.get("topic") or data["title"], data.get("pick")))
    HIST.write_text(json.dumps(used, indent=1))
    learn.log_produced("short", prepublish.clean_title(data["title"], 95), data.get("alt_titles"), data.get("angle", ""), data.get("brand", ""),
                       niche=(data.get("pick") or {}).get("niche", "business"), begins=" ".join(str(s.get("narration") or "") for s in data["scenes"][:4]))
    variety.note(data.get("_style") or {})
    print(f"DONE: {final} ({offset:.1f}s)")
    if toyfilm.on("short"):   # the toy studio gets its own plan of the same story; without it this 2D video goes out
        try:
            toyfilm.prepare("short", data["scenes"], voiced, cast, data, offset, WORK / "voice.wav", music,
                            lambda path, mute, _plates: write_ass(all_words, path, data.get("hook_text", ""), [(0.0, 1e9)], mute,
                                                                  data.get("_hook_end", 2.9)))
        except Exception as e:  # noqa: BLE001
            print("::warning title=No 3D plan::" + repr(e)[:300])
            shutil.rmtree(toyfilm.DIR, ignore_errors=True)
            toyfilm.failed(drew=False)


if __name__ == "__main__":
    main()
