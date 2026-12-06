"""Video Factory - long video generator (9-10 min, 16:9, business & brand stories).

v2: AI scene images with slow zoom + concrete stock footage, highlighted captions,
chapter labels, ambient music with voice ducking, 2 click-optimised thumbnails, 5 title options.
Output in output/: long.mp4, thumbnail_a.jpg, thumbnail_b.jpg, upload_info.txt
"""
import asyncio
import base64
import glob
import io
import json
import math
import os
import random
import re
import shutil
import time

import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

from main import (FALLBACK_QUERIES, GRADES, HIST, OUT, VOICES, WORK, ROOT, ass_time,
                  audio_duration, call_gemini, call_groq, call_openrouter,
                  clean_scene, fake_words, norm_text, parse_json, run, synth)

W, H = 1280, 720
N_CHAPTERS = 8
SEG = 6.5  # seconds per visual segment (a visual change every ~6.5s keeps attention)
FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
BANNED_SLUG = ("abstract", "particle", "hologram", "glitch", "matrix", "binary", "code", "coding",
               "programming", "neon", "loop", "animation", "motion-graphic", "futuristic", "digital",
               "vortex", "tunnel", "streaks", "background", "grid", "3d-render")


def font(size):
    for f in FONTS:
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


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
        "(rises, collapses, comebacks, famous decisions) for a global English-speaking audience.\n"
        "Pick ONE topic that is NOT in this used list: " + json.dumps(used[-60:]) + "\n"
        "Plan a documentary-style video of 9-10 minutes with exactly 8 chapters. The story needs "
        "tension, a clear turning point and a payoff. Chapter 1 opens with a hook and promises what "
        "the viewer will understand by the end.\n"
        "Rules: use only well-known, verifiable facts. Never invent numbers, quotes or dates. "
        "Key points must be facts you are confident about.\n"
        "Titles: write 5 different title options (max 70 characters each) using different formulas "
        "(a surprising number, a question, 'How X built/lost Y', a contrarian claim, a mystery). "
        "Titles must be honest: the video has to deliver on them. best_title is the index (0-4) of the strongest.\n"
        "Thumbnail: thumb_texts = 2 options, each 2-3 words ALL CAPS, emotional or curiosity-driven, "
        "NOT repeating the title's words. thumb_badge = 1-2 words ALL CAPS label such as THE FALL or TRUE STORY. "
        "thumb_prompt = one sentence for an AI image: one strong iconic subject, dramatic cinematic "
        "lighting, high contrast, subject on the right side with empty space on the left, no text, "
        "no logos, no recognizable real people. thumb_query = 2-3 concrete words for a stock photo search.\n"
        "pinned_comment = one engaging question for viewers.\n"
        "Return ONLY JSON: {\"topic\": \"...\", \"titles\": [\"5 titles\"], \"best_title\": 0, "
        "\"description\": \"3 sentences, first one is a hook\", \"tags\": [\"10 tags\"], "
        "\"thumb_texts\": [\"...\", \"...\"], \"thumb_badge\": \"...\", \"thumb_prompt\": \"...\", "
        "\"thumb_query\": \"...\", \"pinned_comment\": \"...\", "
        "\"chapters\": [{\"title\": \"...\", \"key_points\": [\"3-4 short facts\"]}]}"
    )


def chapter_prompt(o, i, titles):
    last = len(o["chapters"]) - 1
    ch = o["chapters"][i]
    if i == 0:
        pos = ("This is the FIRST chapter: open with a gripping hook in the very first sentence, then "
               "promise what the viewer will understand by the end.")
    elif i == last:
        pos = ("This is the LAST chapter: finish with the main lesson, then ask viewers a question "
               "and invite them to subscribe.")
    else:
        pos = ("Continue the story smoothly from the previous chapter and end with a short teaser line "
               "that makes the viewer want the next chapter.")
    return (
        f"Video topic: {o['topic']}\nVideo title: {o['title']}\n"
        f"All chapters: {json.dumps(titles)}\n"
        f"Now write chapter {i + 1} of {last + 1}: {ch['title']}\n"
        f"Key points: {json.dumps(ch.get('key_points', []))}\n{pos}\n"
        "Write the narration as exactly 4 scenes. Each scene narration is 50-60 words, conversational "
        "English meant to be spoken aloud, short punchy sentences, no stage directions. Use only the key "
        "points and other facts you are certain about. Never invent numbers or quotes.\n"
        "Each scene gets:\n"
        "- 'search': 2-3 words naming a concrete, filmable thing for stock footage (e.g. 'mobile phone', "
        "'factory workers', 'stock exchange floor', 'stressed businessman'). Never abstract, digital, "
        "code, futuristic or background imagery. No brand names.\n"
        "- 'image_prompt': one vivid sentence describing a photorealistic cinematic still that literally "
        "illustrates the scene (objects, place, era). No text, no logos, no recognizable real people.\n"
        "Also give 'verify': up to 4 specific numbers, dates or claims from this chapter worth double-checking.\n"
        "Return ONLY JSON: {\"scenes\": [{\"narration\": \"...\", \"search\": \"...\", "
        "\"image_prompt\": \"...\"}], \"verify\": [\"...\"]}"
    )


def ok_outline(d):
    ch = d.get("chapters")
    if not isinstance(ch, list) or len(ch) < 6 or not all(isinstance(c, dict) for c in ch):
        return False
    for k in ("topic", "description", "thumb_badge", "thumb_prompt", "thumb_query", "pinned_comment"):
        d[k] = norm_text(d.get(k)).strip()
    titles = d.get("titles")
    if not isinstance(titles, list):
        titles = [d.get("title")]
    titles = [norm_text(t).strip() for t in titles if t and norm_text(t).strip()]
    if not titles or not d["topic"]:
        return False
    try:
        best = int(d.get("best_title", 0))
    except (TypeError, ValueError):
        best = 0
    best = best if 0 <= best < len(titles) else 0
    d["title"] = titles[best][:95]
    d["alt_titles"] = [t for i, t in enumerate(titles) if i != best]
    tt = d.get("thumb_texts")
    tt = [norm_text(x).strip() for x in (tt if isinstance(tt, list) else [tt]) if x]
    while len(tt) < 2:
        tt.append(tt[0] if tt else d["title"].split(":")[0][:20])
    d["thumb_texts"] = tt[:2]
    for c in ch:
        c["title"] = norm_text(c.get("title")).strip() or "Chapter"
        kp = c.get("key_points", [])
        c["key_points"] = [norm_text(x) for x in kp] if isinstance(kp, list) else [norm_text(kp)]
    tags = d.get("tags", [])
    d["tags"] = [norm_text(t) for t in tags] if isinstance(tags, list) else []
    return True


def ok_chapter(d):
    sc = d.get("scenes")
    if not isinstance(sc, list):
        return False
    sc[:] = [s for s in sc if clean_scene(s)]
    if not 2 <= len(sc) <= 6:
        return False
    for s in sc:
        s["image_prompt"] = norm_text(s.get("image_prompt")).strip()
    v = d.get("verify", [])
    d["verify"] = [norm_text(x) for x in v if x] if isinstance(v, list) else []
    return True


# ---------------------------------------------------------------- Images (AI + stock)
CF_MODELS = [("@cf/black-forest-labs/flux-1-schnell", "json"),
             ("@cf/bytedance/stable-diffusion-xl-lightning", "bin")]
HF_MODELS = ["black-forest-labs/FLUX.1-schnell", "stabilityai/stable-diffusion-xl-base-1.0"]
_ai_fails = 0


def valid_image(b):
    try:
        Image.open(io.BytesIO(b)).verify()
        return True
    except Exception:  # noqa: BLE001
        return False


def ai_image(prompt):
    """Returns image bytes or None. Gives up after 3 failed requests in a row (saves time)."""
    global _ai_fails
    if _ai_fails >= 3 or not prompt:
        return None
    prompt = prompt + ", photorealistic, cinematic lighting, highly detailed, no text, no watermark"
    acc, tok = os.environ.get("CLOUDFLARE_ACCOUNT_ID"), os.environ.get("CLOUDFLARE_API_TOKEN")
    if acc and tok:
        for model, kind in CF_MODELS:
            try:
                body = ({"prompt": prompt, "steps": 5} if kind == "json"
                        else {"prompt": prompt, "num_steps": 8, "width": 1344, "height": 768})
                r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{model}",
                                  headers={"Authorization": f"Bearer {tok}"}, json=body, timeout=120)
                if not r.ok:
                    raise RuntimeError(f"{r.status_code} {r.text[:150]}")
                data = base64.b64decode(r.json()["result"]["image"]) if kind == "json" else r.content
                if valid_image(data):
                    _ai_fails = 0
                    return data
            except Exception as e:  # noqa: BLE001
                print(f"Cloudflare {model} failed:", e)
    hf = os.environ.get("HF_TOKEN")
    if hf:
        for model in HF_MODELS:
            try:
                r = requests.post(f"https://router.huggingface.co/hf-inference/models/{model}",
                                  headers={"Authorization": f"Bearer {hf}"}, json={"inputs": prompt},
                                  timeout=180)
                if not r.ok:
                    raise RuntimeError(f"{r.status_code} {r.text[:150]}")
                if valid_image(r.content):
                    _ai_fails = 0
                    return r.content
            except Exception as e:  # noqa: BLE001
                print(f"HuggingFace {model} failed:", e)
    _ai_fails += 1
    return None


def stock_photo(query):
    headers = {"Authorization": os.environ["PEXELS_API_KEY"]}
    r = requests.get("https://api.pexels.com/v1/search", headers=headers, timeout=30,
                     params={"query": query, "orientation": "landscape", "per_page": 15, "size": "large"})
    r.raise_for_status()
    photos = r.json().get("photos", [])
    if not photos:
        return None
    p = random.choice(photos[:8])
    resp = requests.get(p["src"]["large2x"], timeout=60)
    resp.raise_for_status()
    return resp.content


def download(url, path):
    with requests.get(url, stream=True, timeout=180) as resp:
        resp.raise_for_status()
        with open(path, "wb") as fh:
            for part in resp.iter_content(1 << 20):
                fh.write(part)


def scene_clips(query, n, used_ids, idx):
    if n <= 0:
        return []
    headers = {"Authorization": os.environ["PEXELS_API_KEY"]}
    query = norm_text(query).strip() or random.choice(FALLBACK_QUERIES)
    pool, backup = [], []
    for q in [query, query.split()[0], random.choice(FALLBACK_QUERIES)]:
        r = requests.get("https://api.pexels.com/videos/search", headers=headers, timeout=30,
                         params={"query": q, "orientation": "landscape", "per_page": 20, "size": "medium"})
        r.raise_for_status()
        have = {p["id"] for p in pool + backup}
        for v in r.json().get("videos", []):
            if v["id"] in used_ids or v["id"] in have or v["duration"] < 4:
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
        files = [f for f in v["video_files"] if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 960]
        if not files:
            files = [f for f in v["video_files"] if f.get("file_type") == "video/mp4"]
        files.sort(key=lambda f: abs((f.get("width") or 0) - W))
        path = WORK / f"clip_{idx}_{j}.mp4"
        download(files[0]["link"], path)
        used_ids.add(v["id"])
        res.append((path, float(v["duration"])))
    return res


# ---------------------------------------------------------------- Segment rendering
def enc(out):
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", str(out)]


def image_segment(img_path, sub, out):
    """Still image -> slow zoom / pan (documentary 'Ken Burns' look)."""
    frames = max(1, int(sub * 30))
    mode = random.choice(["in", "out", "pan_l", "pan_r"])
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    if mode == "in":
        z, x, y = f"1+0.2*on/{frames}", cx, cy
    elif mode == "out":
        z, x, y = f"1.2-0.2*on/{frames}", cx, cy
    elif mode == "pan_l":
        z, x, y = "1.18", f"(iw-iw/zoom)*(1-on/{frames})", cy
    else:
        z, x, y = "1.18", f"(iw-iw/zoom)*on/{frames}", cy
    vf = (f"scale=2560:1440:force_original_aspect_ratio=increase,crop=2560:1440,"
          f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={W}x{H}:fps=30,{random.choice(GRADES)}")
    run(["ffmpeg", "-y", "-i", str(img_path), "-vf", vf, "-frames:v", str(frames)] + enc(out))


def clip_segment(clip, cdur, sub, out):
    start = random.uniform(0, cdur - sub - 0.1) if cdur > sub + 0.2 else 0
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps=30,"
          + random.choice(GRADES))
    cmd = ["ffmpeg", "-y"]
    if cdur < sub + 0.2:
        cmd += ["-stream_loop", "-1"]
    cmd += ["-ss", f"{start:.2f}", "-i", str(clip), "-t", f"{sub:.3f}", "-vf", vf, "-an"] + enc(out)
    run(cmd)


# ---------------------------------------------------------------- Captions (highlighted words + chapter label)
def align_tokens(words, text):
    toks = text.split()
    if len(toks) == len(words):
        return [(t, w[1], w[2]) for t, w in zip(toks, words)]
    return words


def clean_tok(t):
    return re.sub(r"[{}\\]", "", t)


def write_ass(words, chapters, path):
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1280\nPlayResY: 720\n\n"
        "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,"
        "BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,"
        "Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
        "Style: Default,DejaVu Sans,46,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,3.5,1,2,80,80,38,1\n"
        "Style: Chap,DejaVu Sans,30,&H00FFFFFF,&H000000FF,&H00A0561F,&H00000000,-1,0,0,0,100,100,1,0,3,10,0,7,40,40,34,1\n\n"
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
    for ci, ch in enumerate(chunks):
        chunk_end = chunks[ci + 1][0][1] if ci + 1 < len(chunks) else ch[-1][2] + 0.25
        chunk_end = min(chunk_end, ch[-1][2] + 0.4)
        for k, w in enumerate(ch):
            start = w[1]
            end = ch[k + 1][1] if k + 1 < len(ch) else chunk_end
            if end <= start:
                end = start + 0.05
            parts = []
            for j, t in enumerate(ch):
                tok = clean_tok(t[0])
                parts.append("{\\c&H00FFFF&}" + tok + "{\\c&HFFFFFF&}" if j == k else tok)
            lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,{' '.join(parts)}")
    for n, (t0, title) in enumerate(chapters):
        label = clean_tok(f"CHAPTER {n + 1}  -  {title.upper()}")
        lines.append(f"Dialogue: 1,{ass_time(t0 + 0.3)},{ass_time(t0 + 4.8)},Chap,,0,0,0,,{{\\fad(300,400)}}{label}")
    path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- Music bed
def make_bed(path):
    """Soft ambient pad generated with ffmpeg (no downloads, no copyright issues)."""
    root = random.choice([98.0, 110.0, 123.47, 87.31, 103.83])
    chords = [(1, [1, 6 / 5, 3 / 2]), (8 / 5, [1, 5 / 4, 3 / 2]), (6 / 5, [1, 5 / 4, 3 / 2]), (9 / 5, [1, 5 / 4, 3 / 2])]
    files = []
    for i, (mult, ratios) in enumerate(chords):
        cmd = ["ffmpeg", "-y"]
        n = 0
        for r in ratios:
            for det in (1.0, 1.004):
                f = root * mult * r * det
                cmd += ["-f", "lavfi", "-i", f"sine=frequency={f:.2f}:duration=24:sample_rate=44100"]
                n += 1
        cmd += ["-f", "lavfi", "-i", f"sine=frequency={root * mult / 2:.2f}:duration=24:sample_rate=44100"]
        n += 1
        ins = "".join(f"[{k}:a]" for k in range(n))
        fc = (f"{ins}amix=inputs={n}:normalize=0,volume=0.5,lowpass=f=1100,tremolo=f=0.15:d=0.35,"
              "aecho=0.8:0.6:700:0.3,afade=t=in:d=4,afade=t=out:st=20:d=4")
        out = WORK / f"chord_{i}.wav"
        run(cmd + ["-filter_complex", fc, "-ac", "2", str(out)])
        files.append(out)
    (WORK / "chords.txt").write_text("".join(f"file '{p}'\n" for p in files))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(WORK / "chords.txt"), "-c", "copy", str(path)])


def music_input():
    tracks = sorted(glob.glob(str(ROOT / "music" / "*.mp3")))
    if tracks:
        t = random.choice(tracks)
        print("Music: custom track", os.path.basename(t))
        return t
    bed = WORK / "bed.wav"
    make_bed(bed)
    print("Music: generated ambient pad")
    return str(bed)


# ---------------------------------------------------------------- Thumbnails
def lines_for(text):
    words = re.sub(r"[^A-Z0-9 $%?!']", "", text.upper()).split()[:4] or ["WATCH"]
    return words if len(words) <= 3 else [" ".join(words[:2]), " ".join(words[2:])]


def make_thumb(bg, text, badge, accent, flip, path):
    img = ImageOps.fit(bg, (W, H), Image.LANCZOS, centering=(0.7, 0.5))
    if flip:
        img = ImageOps.mirror(img)
    img = ImageEnhance.Contrast(img).enhance(1.18)
    img = ImageEnhance.Color(img).enhance(1.3)
    img = ImageEnhance.Brightness(img).enhance(0.92)
    # dark gradient on the left so the text pops
    grad = Image.new("L", (W, H))
    gd = ImageDraw.Draw(grad)
    for x in range(W):
        a = int(255 * 0.88 * max(0.0, 1 - x / (W * 0.78)))
        gd.line([(x, 0), (x, H)], fill=a)
    img = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, grad)
    d = ImageDraw.Draw(img)
    lines = lines_for(text)
    size = 230
    while size > 80:
        f = font(size)
        widths = [d.textlength(line, font=f) for line in lines]
        lh = int(size * 1.02)
        if max(widths) <= 720 and lh * len(lines) <= 470:
            break
        size -= 6
    f = font(size)
    lh = int(size * 1.02)
    y = int((H - lh * len(lines)) / 2) + 40
    for i, line in enumerate(lines):
        fill = (255, 255, 255) if i % 2 == 0 else accent
        d.text((58, y + 8), line, font=f, fill=(0, 0, 0), stroke_width=14, stroke_fill=(0, 0, 0))
        d.text((50, y), line, font=f, fill=fill, stroke_width=11, stroke_fill=(0, 0, 0))
        y += lh
    bf = font(44)
    badge = re.sub(r"[^A-Z0-9 $%?!']", "", badge.upper()) or "TRUE STORY"
    bw = d.textlength(badge, font=bf)
    d.rounded_rectangle((44, 36, 44 + bw + 44, 36 + 72), radius=14, fill=(215, 25, 25))
    d.text((66, 44), badge, font=bf, fill=(255, 255, 255))
    img.save(path, "JPEG", quality=90)


def thumbnails(o, plain_video):
    data = ai_image(o.get("thumb_prompt"))
    src = "AI image"
    if not data:
        try:
            data = stock_photo(o.get("thumb_query") or o["topic"])
            src = "stock photo"
        except Exception as e:  # noqa: BLE001
            print("Stock photo failed:", e)
    if data:
        bg = Image.open(io.BytesIO(data)).convert("RGB")
    else:
        run(["ffmpeg", "-y", "-ss", "60", "-i", str(plain_video), "-frames:v", "1", str(WORK / "bg.jpg")])
        bg = Image.open(WORK / "bg.jpg").convert("RGB")
        src = "video frame"
    print("Thumbnail background:", src)
    make_thumb(bg, o["thumb_texts"][0], o["thumb_badge"], (255, 214, 0), False, OUT / "thumbnail_a.jpg")
    make_thumb(bg, o["thumb_texts"][1], o["thumb_badge"], (255, 90, 40), False, OUT / "thumbnail_b.jpg")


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

    used_ids, all_words, video_parts, audio_parts, ch_marks = set(), [], [], [], []
    offset, n_scene = 0.0, 0
    for ci, scenes in enumerate(chapters):
        ch_marks.append((offset, titles[ci]))
        for scene in scenes:
            text = scene["narration"].strip()
            mp3 = WORK / f"voice_{n_scene}.mp3"
            words = asyncio.run(synth(text, voice, mp3))
            dur = audio_duration(mp3)
            if not words:
                words = fake_words(text, dur)
            words = align_tokens(words, text)
            length = dur + 0.25

            wav = WORK / f"voice_{n_scene}.wav"
            run(["ffmpeg", "-y", "-i", str(mp3), "-af", "apad", "-t", f"{length:.2f}",
                 "-ar", "44100", "-ac", "1", str(wav)])
            audio_parts.append(wav)

            n = max(1, math.ceil(length / SEG))
            sub = length / n
            img_path = None
            data = ai_image(scene.get("image_prompt"))
            if data:
                img_path = WORK / f"img_{n_scene}.jpg"
                Image.open(io.BytesIO(data)).convert("RGB").save(img_path, quality=92)
            clips = scene_clips(scene["search"], n - (1 if img_path else 0), used_ids, n_scene)
            for j in range(n):
                part = WORK / f"part_{n_scene}_{j}.mp4"
                if img_path and j == 0:
                    image_segment(img_path, sub, part)
                else:
                    clip, cdur = clips.pop(0)
                    clip_segment(clip, cdur, sub, part)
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
         "-c:a", "pcm_s16le", str(WORK / "voice.wav")])

    write_ass(all_words, ch_marks, WORK / "captions.ass")
    music = music_input()
    final = OUT / "long.mp4"
    fc = ("[0:v]subtitles=captions.ass[v];"
          "[1:a]loudnorm=I=-16:TP=-1.5:LRA=11,asplit=2[vo][sc];"
          "[2:a]loudnorm=I=-34:TP=-3:LRA=7,afade=t=in:d=3[bed];"
          "[bed][sc]sidechaincompress=threshold=0.02:ratio=6:attack=15:release=600[duck];"
          "[vo][duck]amix=inputs=2:duration=first:normalize=0,afade=t=out:st="
          f"{max(0.0, offset - 3):.2f}:d=3[a]")
    run(["ffmpeg", "-y", "-i", str(WORK / "video.mp4"), "-i", str(WORK / "voice.wav"),
         "-stream_loop", "-1", "-i", music, "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
         "-t", f"{offset:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
         "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(final)], cwd=WORK)

    thumbnails(o, WORK / "video.mp4")

    tags = [t.strip().lstrip("#") for t in o.get("tags", [])][:15]
    chapter_lines = "\n".join(f"{mmss(t)} {title}" for t, title in ch_marks)
    seen, checks = set(), []
    for v in verify:
        k = v.lower().strip()
        if k and k not in seen:
            seen.add(k)
            checks.append(v)
    info = (f"TITLE:\n{o['title']}\n\n"
            f"OTHER TITLE OPTIONS (pick one if you like it more):\n" + "\n".join(f"- {t}" for t in o["alt_titles"]) +
            f"\n\nDESCRIPTION:\n{o.get('description', '')}\n\n"
            f"CHAPTERS:\n{chapter_lines}\n\n#business #brandstory #businesshistory\n\n"
            f"TAGS:\n{', '.join(tags)}\n\n"
            f"PINNED COMMENT (post it right after upload):\n{o['pinned_comment']}\n\n"
            "THUMBNAILS: thumbnail_a.jpg and thumbnail_b.jpg (use one, or use YouTube's Test & compare)\n\n"
            "CHECK BEFORE UPLOAD (verify these facts online):\n" + "\n".join(f"- {v}" for v in checks) + "\n")
    (OUT / "upload_info.txt").write_text(info, encoding="utf-8")

    used.append(o["topic"])
    HIST.write_text(json.dumps(used, indent=1))
    print(f"DONE: {final} ({mmss(offset)})")


if __name__ == "__main__":
    main()
