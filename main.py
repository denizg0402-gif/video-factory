"""Video Factory v1 - fully free YouTube Shorts generator (business & brand stories).

Pipeline: LLM script -> edge-tts voice -> Pexels footage -> ffmpeg render with captions.
Output: output/short.mp4 + output/upload_info.txt (title, description, tags).
"""
import asyncio
import json
import os
import pathlib
import random
import re
import shutil
import subprocess

import edge_tts
import requests

ROOT = pathlib.Path(__file__).parent.resolve()
WORK = ROOT / "work"
OUT = ROOT / "output"
HIST = ROOT / "topics.json"

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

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
    s["search"] = norm_text(s.get("search")).strip()
    return bool(s["narration"] and s["search"])


def parse_json(text):
    a, b = text.find("{"), text.rfind("}")
    raw = text[a:b + 1]
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return json.loads(re.sub(r",\s*([}\]])", r"\1", raw))


def check(r):
    if not r.ok:
        raise RuntimeError(f"{r.status_code} {r.text[:200]}")
    return r


_MODELS = {}


def groq_model(key):
    if os.environ.get("GROQ_MODEL"):
        return os.environ["GROQ_MODEL"]
    if "groq" not in _MODELS:
        r = check(requests.get("https://api.groq.com/openai/v1/models",
                               headers={"Authorization": f"Bearer {key}"}, timeout=30))
        ids = [m["id"] for m in r.json()["data"]]
        skip = ("whisper", "tts", "guard", "playai", "orpheus", "distil", "safeguard", "compound")
        pref = ["llama-3.3-70b-versatile", "openai/gpt-oss-120b", "openai/gpt-oss-20b",
                "llama-3.1-70b-versatile", "llama-3.1-8b-instant"]
        chosen = next((p for p in pref if p in ids), None)
        if not chosen:
            chosen = next(i for i in ids if not any(x in i for x in skip))
        print("Groq model:", chosen)
        _MODELS["groq"] = chosen
    return _MODELS["groq"]


def openrouter_model():
    if os.environ.get("OPENROUTER_MODEL"):
        return os.environ["OPENROUTER_MODEL"]
    if "or" not in _MODELS:
        r = check(requests.get("https://openrouter.ai/api/v1/models", timeout=30))
        ids = [m["id"] for m in r.json()["data"] if m["id"].endswith(":free")]
        chosen = None
        for kw in ("llama-3.3-70b", "gpt-oss-120b", "qwen3", "gemma", "llama", "deepseek"):
            chosen = next((i for i in ids if kw in i), None)
            if chosen:
                break
        chosen = chosen or ids[0]
        print("OpenRouter model:", chosen)
        _MODELS["or"] = chosen
    return _MODELS["or"]


def call_groq(prompt):
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY missing")
    url = "https://api.groq.com/openai/v1/chat/completions"
    body = {"model": groq_model(key), "temperature": 0.9,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}]}
    headers = {"Authorization": f"Bearer {key}"}
    r = requests.post(url, headers=headers, json=body, timeout=90)
    if r.status_code == 400:
        body.pop("response_format")
        r = requests.post(url, headers=headers, json=body, timeout=90)
    return check(r).json()["choices"][0]["message"]["content"]


def call_gemini(prompt):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY missing")
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
        headers={"x-goog-api-key": key},
        json={"contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"temperature": 0.9, "responseMimeType": "application/json"}},
        timeout=90)
    return check(r).json()["candidates"][0]["content"]["parts"][0]["text"]


def call_openrouter(prompt):
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY missing")
    r = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={"model": openrouter_model(), "temperature": 0.9,
              "messages": [{"role": "user", "content": prompt}]},
        timeout=120)
    return check(r).json()["choices"][0]["message"]["content"]


def build_prompt(used):
    return (
        "You write scripts for a YouTube Shorts channel about business and brand stories "
        "(rises, collapses, comebacks, smart decisions, famous mistakes).\n"
        "Pick ONE topic that is NOT in this list of used topics: " + json.dumps(used[-60:]) + "\n"
        "Rules:\n"
        "- Use only well-known, verifiable facts. Never invent numbers, quotes or dates. "
        "If unsure, say 'around' or leave the detail out.\n"
        "- Total narration 120-150 words, 7-9 scenes, conversational English.\n"
        "- Scene 1 is a strong hook (a surprising claim or question). The last scene asks viewers a question.\n"
        "- For each scene give a 'search' query of 2-3 generic words that works for stock footage "
        "(e.g. 'empty store', 'stock chart', 'factory workers'). Never use brand names in 'search'.\n"
        "- Title max 70 characters, curiosity-driven, no clickbait lies.\n"
        "Return ONLY JSON in this shape:\n"
        '{"topic": "...", "title": "...", "description": "2 sentences", '
        '"tags": ["..."], "scenes": [{"narration": "...", "search": "..."}]}'
    )


def generate_script(used):
    for attempt in range(3):
        prompt = build_prompt(used)
        for fn in (call_groq, call_gemini, call_openrouter):
            try:
                data = parse_json(fn(prompt))
                data["title"] = norm_text(data.get("title"))
                data["topic"] = norm_text(data.get("topic"))
                data["description"] = norm_text(data.get("description"))
                scenes = [x for x in data["scenes"] if clean_scene(x)]
                data["scenes"] = scenes
                if len(scenes) >= 5 and data["title"]:
                    print(f"Script by {fn.__name__}: {data['title']}")
                    return data
                print(fn.__name__, "returned an unusable script")
            except Exception as e:  # noqa: BLE001
                print(fn.__name__, "failed:", e)
    raise SystemExit("Could not generate a script with any provider")


# ---------------------------------------------------------------- Voice
async def synth(text, voice, path):
    try:
        comm = edge_tts.Communicate(text, voice, boundary="WordBoundary")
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


# ---------------------------------------------------------------- Footage
def get_clip(query, used_ids, idx):
    headers = {"Authorization": os.environ["PEXELS_API_KEY"]}
    first = query.split()[0] if query.split() else "business"
    queries = [query, first, random.choice(FALLBACK_QUERIES)]
    for q in queries:
        r = requests.get("https://api.pexels.com/videos/search", headers=headers, timeout=30,
                         params={"query": q, "orientation": "portrait", "per_page": 15, "size": "medium"})
        r.raise_for_status()
        vids = [v for v in r.json().get("videos", []) if v["id"] not in used_ids and v["duration"] >= 3]
        if not vids:
            continue
        v = random.choice(vids[:10])
        files = [f for f in v["video_files"] if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 540]
        if not files:
            continue
        files.sort(key=lambda f: abs((f["width"] or 0) - 1080))
        path = WORK / f"clip_{idx}.mp4"
        with requests.get(files[0]["link"], stream=True, timeout=120) as resp:
            resp.raise_for_status()
            with open(path, "wb") as fh:
                for part in resp.iter_content(1 << 20):
                    fh.write(part)
        used_ids.add(v["id"])
        return path, float(v["duration"])
    raise SystemExit(f"No footage found for '{query}'")


# ---------------------------------------------------------------- Captions
def ass_time(t):
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def write_ass(words, path):
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
        "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,"
        "BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,"
        "Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
        "Style: Default,DejaVu Sans,86,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,2,2,60,60,560,1\n\n"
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
        start = ch[0][1]
        end = chunks[i + 1][0][1] if i + 1 < len(chunks) else ch[-1][2] + 0.2
        text = " ".join(w[0] for w in ch).upper().replace("{", "").replace("}", "")
        lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,{text}")
    path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- Main
def main():
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir()
    OUT.mkdir(exist_ok=True)

    used = json.loads(HIST.read_text()) if HIST.exists() else []
    data = generate_script(used)
    voice = random.choice(VOICES)
    print("Voice:", voice)

    used_ids, all_words, video_parts, audio_parts = set(), [], [], []
    offset = 0.0
    for i, scene in enumerate(data["scenes"]):
        text = scene["narration"].strip()
        mp3 = WORK / f"voice_{i}.mp3"
        words = asyncio.run(synth(text, voice, mp3))
        dur = audio_duration(mp3)
        if not words:
            words = fake_words(text, dur)
        length = dur + 0.2

        wav = WORK / f"voice_{i}.wav"
        run(["ffmpeg", "-y", "-i", str(mp3), "-af", "apad", "-t", f"{length:.2f}",
             "-ar", "44100", "-ac", "1", str(wav)])
        audio_parts.append(wav)

        clip, cdur = get_clip(scene["search"], used_ids, i)
        start = random.uniform(0, cdur - length - 0.1) if cdur > length + 0.2 else 0
        vf = ("scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30,"
              + random.choice(GRADES))
        part = WORK / f"scene_{i}.mp4"
        cmd = ["ffmpeg", "-y"]
        if cdur < length:
            cmd += ["-stream_loop", "-1"]
        cmd += ["-ss", f"{start:.2f}", "-i", str(clip), "-t", f"{length:.2f}", "-vf", vf, "-an",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", str(part)]
        run(cmd)
        video_parts.append(part)

        all_words += [(w, s + offset, e + offset) for (w, s, e) in words]
        offset += length
        print(f"Scene {i + 1}/{len(data['scenes'])} done ({length:.1f}s)")

    for name, parts in (("video", video_parts), ("audio", audio_parts)):
        (WORK / f"{name}.txt").write_text("".join(f"file '{p}'\n" for p in parts))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(WORK / "video.txt"),
         "-c", "copy", str(WORK / "video.mp4")])
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(WORK / "audio.txt"),
         "-c:a", "aac", "-b:a", "160k", str(WORK / "audio.m4a")])

    write_ass(all_words, WORK / "captions.ass")
    final = OUT / "short.mp4"
    run(["ffmpeg", "-y", "-i", str(WORK / "video.mp4"), "-i", str(WORK / "audio.m4a"),
         "-vf", "subtitles=captions.ass", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
         "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(final)], cwd=WORK)

    tags = [norm_text(t).strip().lstrip("#") for t in data.get("tags", [])][:12]
    info = (f"TITLE:\n{data['title'][:95]}\n\nDESCRIPTION:\n{data.get('description', '')}\n\n"
            f"#Shorts #business #brandstory\n\nTAGS:\n{', '.join(tags)}\n")
    (OUT / "upload_info.txt").write_text(info, encoding="utf-8")

    used.append(data.get("topic", data["title"]))
    HIST.write_text(json.dumps(used, indent=1))
    print(f"DONE: {final} ({offset:.1f}s)")


if __name__ == "__main__":
    main()
