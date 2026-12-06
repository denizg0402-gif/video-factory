"""Video Factory - long video generator (8-10 min, 16:9, business & brand stories).

Reuses helpers from main.py. Output in output/: long.mp4, thumbnail.jpg, upload_info.txt
"""
import asyncio
import base64
import json
import math
import os
import random
import re
import shutil
import time

import requests

from main import (FALLBACK_QUERIES, GRADES, HIST, OUT, VOICES, WORK, ass_time,
                  audio_duration, call_gemini, call_groq, call_openrouter,
                  clean_scene, fake_words, norm_text, parse_json, run, synth)

W, H = 1280, 720
N_CHAPTERS = 8
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


# ---------------------------------------------------------------- LLM
def ask(prompt, check):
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


def outline_prompt(used):
    return (
        "You write scripts for 'Boardroom Tales', a YouTube channel telling business and brand stories "
        "(rises, collapses, comebacks, famous decisions).\n"
        "Pick ONE topic that is NOT in this used list: " + json.dumps(used[-60:]) + "\n"
        "Plan a documentary-style video of 8-10 minutes with exactly 8 chapters.\n"
        "Rules: use only well-known, verifiable facts. Never invent numbers, quotes or dates. "
        "Key points must be facts you are confident about.\n"
        "Return ONLY JSON: {\"topic\": \"...\", \"title\": \"max 70 chars, curiosity-driven but honest\", "
        "\"description\": \"3 sentences\", \"tags\": [\"10 tags\"], "
        "\"thumb_text\": \"2-3 words, no punctuation\", "
        "\"thumb_prompt\": \"one sentence describing a dramatic background image for the thumbnail, "
        "no text, no real people, no logos\", "
        "\"chapters\": [{\"title\": \"...\", \"key_points\": [\"3-4 short facts\"]}]}"
    )


def chapter_prompt(o, i, titles):
    last = len(o["chapters"]) - 1
    ch = o["chapters"][i]
    if i == 0:
        pos = "This is the FIRST chapter: open with a gripping hook in the very first sentence."
    elif i == last:
        pos = ("This is the LAST chapter: finish with the main lesson, then ask viewers a question "
               "and invite them to subscribe.")
    else:
        pos = "Continue the story smoothly from the previous chapter."
    return (
        f"Video topic: {o['topic']}\nVideo title: {o['title']}\n"
        f"All chapters: {json.dumps(titles)}\n"
        f"Now write chapter {i + 1} of {last + 1}: {ch['title']}\n"
        f"Key points: {json.dumps(ch.get('key_points', []))}\n{pos}\n"
        "Write the narration as 3 or 4 scenes. Each scene narration is 45-60 words, conversational "
        "English meant to be spoken aloud, no stage directions. Use only the key points and other facts "
        "you are certain about. Never invent numbers or quotes.\n"
        "Each scene gets 'search': 2-3 generic words for stock footage (never brand names).\n"
        "Also give 'verify': up to 4 specific numbers, dates or claims from this chapter worth double-checking.\n"
        "Return ONLY JSON: {\"scenes\": [{\"narration\": \"...\", \"search\": \"...\"}], \"verify\": [\"...\"]}"
    )


def ok_outline(d):
    ch = d.get("chapters")
    if not isinstance(ch, list) or len(ch) < 6 or not all(isinstance(c, dict) for c in ch):
        return False
    for k in ("topic", "title", "description", "thumb_text", "thumb_prompt"):
        d[k] = norm_text(d.get(k)).strip()
    for c in ch:
        c["title"] = norm_text(c.get("title")).strip() or "Chapter"
        kp = c.get("key_points", [])
        c["key_points"] = [norm_text(x) for x in kp] if isinstance(kp, list) else [norm_text(kp)]
    tags = d.get("tags", [])
    d["tags"] = [norm_text(t) for t in tags] if isinstance(tags, list) else []
    return bool(d["title"] and d["topic"])


def ok_chapter(d):
    sc = d.get("scenes")
    if not isinstance(sc, list):
        return False
    sc[:] = [s for s in sc if clean_scene(s)]
    if not 2 <= len(sc) <= 6:
        return False
    v = d.get("verify", [])
    d["verify"] = [norm_text(x) for x in v if x] if isinstance(v, list) else []
    return True


# ---------------------------------------------------------------- Footage
def download(url, path):
    with requests.get(url, stream=True, timeout=180) as resp:
        resp.raise_for_status()
        with open(path, "wb") as fh:
            for part in resp.iter_content(1 << 20):
                fh.write(part)


def scene_clips(query, n, used_ids, idx):
    headers = {"Authorization": os.environ["PEXELS_API_KEY"]}
    pool = []
    query = norm_text(query).strip() or random.choice(FALLBACK_QUERIES)
    for q in [query, query.split()[0], random.choice(FALLBACK_QUERIES)]:
        r = requests.get("https://api.pexels.com/videos/search", headers=headers, timeout=30,
                         params={"query": q, "orientation": "landscape", "per_page": 20, "size": "medium"})
        r.raise_for_status()
        have = {p["id"] for p in pool}
        for v in r.json().get("videos", []):
            if v["id"] not in used_ids and v["id"] not in have and v["duration"] >= 4:
                pool.append(v)
        if len(pool) >= n:
            break
    if not pool:
        raise SystemExit(f"No footage found for '{query}'")
    random.shuffle(pool)
    chosen = pool[:n]
    while len(chosen) < n:
        chosen.append(random.choice(chosen))
    res = []
    for j, v in enumerate(chosen):
        files = [f for f in v["video_files"] if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 960]
        if not files:
            files = [f for f in v["video_files"] if f.get("file_type") == "video/mp4"]
        files.sort(key=lambda f: abs((f.get("width") or 0) - W))
        path = WORK / f"clip_{idx}_{j}.mp4"
        download(files[0]["link"], path)
        used_ids.add(v["id"])
        res.append((path, float(v["duration"])))
    return res


# ---------------------------------------------------------------- Captions
def write_ass(words, path):
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1280\nPlayResY: 720\n\n"
        "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,"
        "BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,"
        "Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
        "Style: Default,DejaVu Sans,44,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,3,1,2,80,80,36,1\n\n"
        "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n")
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= 6 or w[0].rstrip().endswith((".", "?", "!")):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    lines = []
    for i, ch in enumerate(chunks):
        start = ch[0][1]
        end = chunks[i + 1][0][1] if i + 1 < len(chunks) else ch[-1][2] + 0.2
        text = " ".join(w[0] for w in ch).replace("{", "").replace("}", "")
        lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,{text}")
    path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- Thumbnail
def ai_background(prompt):
    acc, tok = os.environ.get("CLOUDFLARE_ACCOUNT_ID"), os.environ.get("CLOUDFLARE_API_TOKEN")
    if acc and tok:
        try:
            r = requests.post(
                f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                headers={"Authorization": f"Bearer {tok}"}, json={"prompt": prompt, "steps": 6}, timeout=120)
            r.raise_for_status()
            return base64.b64decode(r.json()["result"]["image"])
        except Exception as e:  # noqa: BLE001
            print("Cloudflare image failed:", e)
    hf = os.environ.get("HF_TOKEN")
    if hf:
        try:
            r = requests.post(
                "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell",
                headers={"Authorization": f"Bearer {hf}"}, json={"inputs": prompt}, timeout=180)
            r.raise_for_status()
            if r.headers.get("content-type", "").startswith("image"):
                return r.content
        except Exception as e:  # noqa: BLE001
            print("HuggingFace image failed:", e)
    return None


def make_thumbnail(o, video_path):
    bg = WORK / "bg.jpg"
    img = ai_background(o.get("thumb_prompt") or o["title"])
    if img:
        bg.write_bytes(img)
        print("Thumbnail background: AI image")
    else:
        run(["ffmpeg", "-y", "-ss", "40", "-i", str(video_path), "-frames:v", "1", str(bg)])
        print("Thumbnail background: video frame")
    words = re.sub(r"[^A-Z0-9 $%?!]", "", (o.get("thumb_text") or o["title"]).upper()).split()[:4]
    lines = [" ".join(words[i:i + 2]) for i in range(0, len(words), 2)]
    (WORK / "thumb.txt").write_text("\n".join(lines), encoding="utf-8")
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},eq=saturation=1.2:contrast=1.1,"
          f"drawtext=fontfile={FONT}:textfile=thumb.txt:expansion=none:fontsize=120:fontcolor=yellow:"
          "borderw=10:bordercolor=black:line_spacing=10:x=60:y=(h-text_h)/2")
    run(["ffmpeg", "-y", "-i", str(bg), "-vf", vf, "-frames:v", "1", "-q:v", "2", str(OUT / "thumbnail.jpg")],
        cwd=WORK)


# ---------------------------------------------------------------- Main
def mmss(t):
    return f"{int(t // 60):02d}:{int(t % 60):02d}"


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir()
    OUT.mkdir(exist_ok=True)

    used = json.loads(HIST.read_text()) if HIST.exists() else []
    o = ask(outline_prompt(used), ok_outline)
    o["chapters"] = o["chapters"][:N_CHAPTERS]
    titles = [c["title"] for c in o["chapters"]]
    print("Topic:", o["topic"], "|", o["title"])

    chapters, verify = [], []
    for i in range(len(o["chapters"])):
        cd = ask(chapter_prompt(o, i, titles), ok_chapter)
        chapters.append(cd["scenes"])
        verify += cd.get("verify", [])
        print(f"Chapter {i + 1}/{len(o['chapters'])} written")
        time.sleep(2)

    voice = random.choice(VOICES)
    print("Voice:", voice)

    used_ids, all_words, video_parts, audio_parts, ch_starts = set(), [], [], [], []
    offset, n_scene = 0.0, 0
    for ci, scenes in enumerate(chapters):
        ch_starts.append(offset)
        for scene in scenes:
            text = scene["narration"].strip()
            mp3 = WORK / f"voice_{n_scene}.mp3"
            words = asyncio.run(synth(text, voice, mp3))
            dur = audio_duration(mp3)
            if not words:
                words = fake_words(text, dur)
            length = dur + 0.25

            wav = WORK / f"voice_{n_scene}.wav"
            run(["ffmpeg", "-y", "-i", str(mp3), "-af", "apad", "-t", f"{length:.2f}",
                 "-ar", "44100", "-ac", "1", str(wav)])
            audio_parts.append(wav)

            n = max(1, math.ceil(length / 7.0))
            sub = length / n
            clips = scene_clips(scene["search"], n, used_ids, n_scene)
            for j, (clip, cdur) in enumerate(clips):
                start = random.uniform(0, cdur - sub - 0.1) if cdur > sub + 0.2 else 0
                vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps=30,"
                      + random.choice(GRADES))
                part = WORK / f"part_{n_scene}_{j}.mp4"
                cmd = ["ffmpeg", "-y"]
                if cdur < sub + 0.2:
                    cmd += ["-stream_loop", "-1"]
                cmd += ["-ss", f"{start:.2f}", "-i", str(clip), "-t", f"{sub:.3f}", "-vf", vf, "-an",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", str(part)]
                run(cmd)
                video_parts.append(part)

            all_words += [(w, s + offset, e + offset) for (w, s, e) in words]
            offset += length
            n_scene += 1
        print(f"Chapter {ci + 1} rendered ({mmss(offset)} so far)")

    for name, parts in (("video", video_parts), ("audio", audio_parts)):
        (WORK / f"{name}.txt").write_text("".join(f"file '{p}'\n" for p in parts))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(WORK / "video.txt"),
         "-c", "copy", str(WORK / "video.mp4")])
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(WORK / "audio.txt"),
         "-c:a", "aac", "-b:a", "160k", str(WORK / "audio.m4a")])

    write_ass(all_words, WORK / "captions.ass")
    final = OUT / "long.mp4"
    run(["ffmpeg", "-y", "-i", str(WORK / "video.mp4"), "-i", str(WORK / "audio.m4a"),
         "-vf", "subtitles=captions.ass", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
         "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(final)], cwd=WORK)

    make_thumbnail(o, final)

    tags = [t.strip().lstrip("#") for t in o.get("tags", [])][:15]
    chapter_lines = "\n".join(f"{mmss(t)} {titles[i]}" for i, t in enumerate(ch_starts))
    info = (f"TITLE:\n{o['title'][:95]}\n\nDESCRIPTION:\n{o.get('description', '')}\n\n"
            f"CHAPTERS:\n{chapter_lines}\n\n#business #brandstory #businesshistory\n\n"
            f"TAGS:\n{', '.join(tags)}\n\n"
            "CHECK BEFORE UPLOAD (verify these facts online):\n" + "\n".join(f"- {v}" for v in verify) + "\n")
    (OUT / "upload_info.txt").write_text(info, encoding="utf-8")

    used.append(o["topic"])
    HIST.write_text(json.dumps(used, indent=1))
    print(f"DONE: {final} ({mmss(offset)})")


if __name__ == "__main__":
    main()
