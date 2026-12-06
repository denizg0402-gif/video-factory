"""Video Factory - long video generator (9-10 min, 16:9, business & brand stories).

v3: number/brand thumbnails, stat pop-ups, opening title card, sound effects.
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

import fx
from main import (FALLBACK_QUERIES, GRADES, HIST, OUT, VOICES, WORK, ass_time,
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
        "Prefer famous brands people instantly recognise, and stories with a dramatic number "
        "(money made or lost, stores, users) and a clear turning point.\n"
        "Plan a documentary-style video of 9-10 minutes with exactly 8 chapters. The story needs "
        "tension, a clear turning point and a payoff. Chapter 1 opens with a hook and promises what "
        "the viewer will understand by the end.\n"
        "Rules: use only well-known, verifiable facts. Never invent numbers, quotes or dates. "
        "Key points must be facts you are confident about.\n"
        "TITLES: write 5 options (max 65 characters). Each must contain the brand name. Use different "
        "formulas: a dramatic number, a question, 'How X built/lost Y', a contrarian claim, a mystery. "
        "Honest: the video must deliver on it. best_title = index (0-4) of the most clickable one; "
        "prefer one with a concrete number.\n"
        "THUMBNAIL (most important for clicks):\n"
        "- thumb_number: the single most dramatic TRUE number of the story, very short, e.g. '$30 BILLION', "
        "'600 STORES CLOSED', '1 BAD DECISION'. Max 3 words. Must be a fact you are sure about.\n"
        "- thumb_texts: 2 options, each 1-3 words ALL CAPS, emotional (e.g. 'HOW?!', 'TOTAL COLLAPSE', "
        "'THE COMEBACK'). The brand name may be used. Do not just repeat the title.\n"
        "- thumb_badge: 1-2 words ALL CAPS label such as THE FALL, THE RISE, TRUE STORY.\n"
        "- thumb_prompt and thumb_prompt_b: two DIFFERENT sentences for AI images. Each shows ONE big, "
        "bright, instantly readable subject related to the story (e.g. a giant coffee cup on fire, a "
        "smartphone shattering, a stack of cash collapsing), vivid saturated colours, dramatic rim light, "
        "subject large on the RIGHT half, simple dark background on the left. No text, no logos, "
        "no recognizable real people.\n"
        "- thumb_query: 2-3 concrete words for a stock photo search.\n"
        "pinned_comment = one engaging question for viewers.\n"
        "verify = every number and claim used in titles, description and thumbnail.\n"
        "Return ONLY JSON: {\"topic\": \"...\", \"brand\": \"brand name\", \"titles\": [\"5 titles\"], "
        "\"best_title\": 0, \"description\": \"3 sentences, first one is a hook\", \"tags\": [\"10 tags\"], "
        "\"thumb_number\": \"...\", \"thumb_texts\": [\"...\", \"...\"], \"thumb_badge\": \"...\", "
        "\"thumb_prompt\": \"...\", \"thumb_prompt_b\": \"...\", \"thumb_query\": \"...\", "
        "\"pinned_comment\": \"...\", \"verify\": [\"...\"], "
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
    for k in ("topic", "brand", "description", "thumb_number", "thumb_badge", "thumb_prompt",
              "thumb_prompt_b", "thumb_query", "pinned_comment"):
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
        tt.append(tt[0] if tt else (d["brand"] or d["title"].split(":")[0])[:20])
    d["thumb_texts"] = tt[:2]
    if len(d["thumb_number"].split()) > 4:
        d["thumb_number"] = ""
    for c in ch:
        c["title"] = norm_text(c.get("title")).strip() or "Chapter"
        kp = c.get("key_points", [])
        c["key_points"] = [norm_text(x) for x in kp] if isinstance(kp, list) else [norm_text(kp)]
    tags = d.get("tags", [])
    d["tags"] = [norm_text(t) for t in tags] if isinstance(tags, list) else []
    v = d.get("verify", [])
    d["verify"] = [norm_text(x) for x in v if x] if isinstance(v, list) else []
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
# Cloudflare's free plan gives a small daily image budget, so thumbnails are made FIRST and
# only every other scene gets an AI image (MAX_SCENE_IMAGES). Dead providers are skipped for the run.
MAX_SCENE_IMAGES = 14
CF_PREFERRED = ["@cf/black-forest-labs/flux-1-schnell", "@cf/leonardo/lucid-origin", "@cf/leonardo/phoenix-1.0",
                "@cf/black-forest-labs/flux-2-klein", "@cf/stabilityai/stable-diffusion-xl-base-1.0"]
HF_MODELS = ["black-forest-labs/FLUX.1-schnell", "stabilityai/stable-diffusion-xl-base-1.0"]
_dead = set()          # providers/models that failed for good this run
_state = {"fails": 0, "cf_models": None}


def valid_image(b):
    try:
        Image.open(io.BytesIO(b)).verify()
        return True
    except Exception:  # noqa: BLE001
        return False


def cf_models(acc, tok):
    """Text-to-image models this Cloudflare account can use right now (catalog changes over time)."""
    if _state["cf_models"] is None:
        found = []
        try:
            r = requests.get(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/models/search",
                             headers={"Authorization": f"Bearer {tok}"},
                             params={"task": "Text-to-Image", "per_page": 50}, timeout=30)
            if r.ok:
                found = [m["name"] for m in r.json().get("result", []) if m.get("name")]
        except Exception as e:  # noqa: BLE001
            print("Cloudflare model list failed:", e)
        ranked = [m for m in CF_PREFERRED if not found or m in found]
        ranked += [m for m in found if m not in ranked]
        _state["cf_models"] = ranked[:4]
        print("Cloudflare image models:", _state["cf_models"])
    return [m for m in _state["cf_models"] if m not in _dead]


def cf_image(acc, tok, model, prompt):
    url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{model}"
    headers = {"Authorization": f"Bearer {tok}"}
    # each model accepts different options: try the rich request first, then the bare minimum
    bodies = [{"prompt": prompt, "steps": 6, "width": 1280, "height": 720},
              {"prompt": prompt, "steps": 6}, {"prompt": prompt}]
    if "flux-1-schnell" in model:
        bodies = bodies[1:]
    r = None
    for body in bodies:
        r = requests.post(url, headers=headers, json=body, timeout=120)
        if r.status_code == 400 and ("properties" in r.text or "Bad input" in r.text):
            continue
        break
    if r.status_code == 429 or "daily free allocation" in r.text:
        _dead.add("cloudflare")
        raise RuntimeError("daily free image budget used up (resets 03:00 Turkey time)")
    if r.status_code in (400, 404, 410):
        _dead.add(model)
        raise RuntimeError(f"{r.status_code} {r.text[:120]}")
    if not r.ok:
        raise RuntimeError(f"{r.status_code} {r.text[:120]}")
    if r.headers.get("content-type", "").startswith("image"):
        return r.content
    return base64.b64decode(r.json()["result"]["image"])


def ai_image(prompt, important=False):
    """Returns image bytes or None. Ordinary scene images stop after 3 failures in a row;
    'important' ones (thumbnails) always try every provider."""
    if not prompt or (not important and _state["fails"] >= 3):
        return None
    prompt = prompt + ", photorealistic, cinematic lighting, vivid colors, highly detailed, no text, no watermark"
    acc, tok = os.environ.get("CLOUDFLARE_ACCOUNT_ID"), os.environ.get("CLOUDFLARE_API_TOKEN")
    if acc and tok and "cloudflare" not in _dead:
        for model in cf_models(acc, tok):
            try:
                data = cf_image(acc, tok, model, prompt)
                if valid_image(data):
                    _state["fails"] = 0
                    return data
            except Exception as e:  # noqa: BLE001
                print(f"Cloudflare {model} failed:", e)
                if "cloudflare" in _dead:
                    break
    hf = os.environ.get("HF_TOKEN")
    if hf:
        for model in [m for m in HF_MODELS if m not in _dead]:
            try:
                r = requests.post(f"https://router.huggingface.co/hf-inference/models/{model}",
                                  headers={"Authorization": f"Bearer {hf}"}, json={"inputs": prompt},
                                  timeout=120)
                if r.status_code in (402, 404, 410):
                    _dead.add(model)
                if not r.ok:
                    raise RuntimeError(f"{r.status_code} {r.text[:120]}")
                if valid_image(r.content):
                    _state["fails"] = 0
                    return r.content
            except Exception as e:  # noqa: BLE001
                print(f"HuggingFace {model} failed:", e)
    if "pollinations" not in _dead:  # free public image service, no key needed
        try:
            r = requests.get("https://image.pollinations.ai/prompt/" + requests.utils.quote(prompt[:400]),
                             params={"width": 1280, "height": 720, "nologo": "true", "model": "flux",
                                     "seed": random.randint(1, 10 ** 6)}, timeout=90)
            if r.ok and valid_image(r.content):
                _state["fails"] = 0
                return r.content
            if r.status_code in (401, 402, 403, 404, 410):
                _dead.add("pollinations")
            print("Pollinations failed:", r.status_code)
        except Exception as e:  # noqa: BLE001
            print("Pollinations failed:", e)
    _state["fails"] += 1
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


def write_ass(words, chapters, path, opener=""):
    stats = fx.find_stats(words, min_gap=7.0, start_after=4.0)
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1280\nPlayResY: 720\n\n"
        "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,"
        "BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,"
        "Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
        "Style: Default,DejaVu Sans,46,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,3.5,1,2,80,80,38,1\n"
        "Style: Chap,DejaVu Sans,30,&H00FFFFFF,&H000000FF,&H00A0561F,&H00000000,-1,0,0,0,100,100,1,0,3,10,0,7,40,40,34,1\n"
        f"Style: Open,{fx.big_font_name()},150,&H00FFFFFF,&H000000FF,&H00000000,&H96000000,{fx.big_bold()},0,0,0,100,100,2,0,1,7,3,5,60,60,0,1\n"
        + fx.stat_style(1280, 720, 130) + "\n\n"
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
    if opener:
        # opening title card = the thumbnail promise, so the viewer knows they clicked the right video
        lines.append(f"Dialogue: 2,{ass_time(0.1)},{ass_time(3.3)},Open,,0,0,0,,"
                     "{\\fad(150,350)\\fscx75\\fscy75\\t(0,220,\\fscx104\\fscy104)\\t(220,400,\\fscx100\\fscy100)}"
                     + clean_tok(opener.upper()))
    for t0, t1, text in fx.stat_events(stats, dur=2.0):
        lines.append(f"Dialogue: 1,{ass_time(t0)},{ass_time(t1)},Stat,,0,0,0,,{text}")
    path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
    return stats


# ---------------------------------------------------------------- Thumbnails
def clean_caps(text):
    return re.sub(r"[^A-Z0-9 $%?!'&.,+-]", "", text.upper()).strip()


def fit_font(d, text, max_w, max_h, start=260):
    size = start
    while size > 40:
        f = ImageFont.truetype(fx.big_font_path(), size)
        l, t, r, b = d.textbbox((0, 0), text, font=f)
        if r - l <= max_w and b - t <= max_h:
            return f, (l, t, r, b)
        size -= 6
    f = ImageFont.truetype(fx.big_font_path(), 40)
    return f, d.textbbox((0, 0), text, font=f)


def draw_text(img, xy, text, f, fill, stroke=12, shadow=10, angle=0):
    """Text with thick outline + drop shadow, optionally tilted."""
    d0 = ImageDraw.Draw(img)
    l, t, r, b = d0.textbbox((0, 0), text, font=f, stroke_width=stroke)
    w, h = r - l + shadow + 20, b - t + shadow + 20
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text((10 - l + shadow, 10 - t + shadow), text, font=f, fill=(0, 0, 0, 200), stroke_width=stroke,
           stroke_fill=(0, 0, 0, 200))
    d.text((10 - l, 10 - t), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0))
    if angle:
        layer = layer.rotate(angle, resample=Image.BICUBIC, expand=True)
    img.paste(layer, xy, layer)
    return layer.size


def draw_arrow(img, tip, color):
    """Classic YouTube arrow pointing at the subject."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = tip
    k = 1.5
    shaft = [(x - 150 * k, y - 92 * k), (x - 55 * k, y - 30 * k), (x - 75 * k, y - 8 * k), (x - 170 * k, y - 70 * k)]
    head = [(x, y), (x - 100 * k, y - 5 * k), (x - 30 * k, y - 95 * k)]
    for poly in (shaft, head):
        d.polygon([(px + 6, py + 6) for px, py in poly], fill=(0, 0, 0, 160))
    d.polygon(shaft, fill=color, outline=(0, 0, 0), width=6)
    d.polygon(head, fill=color, outline=(0, 0, 0), width=6)
    img.alpha_composite(layer)


def make_thumb(bg, big, small, badge, accent, arrow, path):
    img = ImageOps.fit(bg, (W, H), Image.LANCZOS, centering=(0.65, 0.45))
    img = ImageEnhance.Brightness(img).enhance(1.12)
    img = ImageEnhance.Contrast(img).enhance(1.25)
    img = ImageEnhance.Color(img).enhance(1.45)
    img = ImageEnhance.Sharpness(img).enhance(1.6)
    img = img.convert("RGBA")
    # dark fade on the left 55% only, so the subject on the right stays bright
    grad = Image.new("L", (W, H))
    gd = ImageDraw.Draw(grad)
    for x in range(W):
        gd.line([(x, 0), (x, H)], fill=int(245 * min(1.0, max(0.0, 1.15 - x / (W * 0.62))) ** 1.2))
    img = Image.composite(Image.new("RGBA", (W, H), (0, 0, 0, 255)), img, grad)
    # subtle vignette
    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).rectangle((0, 0, W, H), outline=110, width=60)
    from PIL import ImageFilter
    vig = vig.filter(ImageFilter.GaussianBlur(60))
    img = Image.composite(Image.new("RGBA", (W, H), (0, 0, 0, 255)), img, vig)

    d = ImageDraw.Draw(img)
    big, small = clean_caps(big), clean_caps(small)
    y, right = 128, 0
    if big:
        f, _ = fit_font(d, big, 780, 270, start=300)
        w, h = draw_text(img, (30, y), big, f, accent, stroke=13, shadow=12, angle=3)
        y += h - 14
        right = max(right, 30 + w)
    if small:
        words = small.split()
        half = len(words) // 2 + len(words) % 2
        lines = [small] if len(small) <= 13 or len(words) == 1 else [" ".join(words[:half]), " ".join(words[half:])]
        space = max(120, H - y - 30)
        for line in lines:
            f, _ = fit_font(d, line, 720, min(170, space // len(lines)), start=190)
            w, h = draw_text(img, (44, y), line, f, (255, 255, 255), stroke=11, shadow=10)
            y += h - 20
            right = max(right, 44 + w)
    bf = ImageFont.truetype(fx.big_font_path(), 50)
    badge = clean_caps(badge) or "TRUE STORY"
    l, t, r, b = d.textbbox((0, 0), badge, font=bf)
    d.rounded_rectangle((40, 30, 40 + (r - l) + 44, 30 + (b - t) + 30), radius=12, fill=(225, 20, 30),
                        outline=(255, 255, 255), width=3)
    d.text((62 - l, 45 - t), badge, font=bf, fill=(255, 255, 255))
    if arrow:
        tip_x = min(W - 60, max(right + 290, 960))
        if tip_x - 255 > right - 10:  # only draw when it does not cover the text
            draw_arrow(img, (tip_x, 470), (255, 40, 40, 255))
    img.convert("RGB").save(path, "JPEG", quality=92)


def thumb_background(data, query, plain_video, name):
    src = "AI image"
    if not data:
        try:
            data = stock_photo(query)
            src = "stock photo"
        except Exception as e:  # noqa: BLE001
            print("Stock photo failed:", e)
    if data:
        bg = Image.open(io.BytesIO(data)).convert("RGB")
    else:
        frame = WORK / f"{name}.jpg"
        run(["ffmpeg", "-y", "-ss", str(random.randint(30, 120)), "-i", str(plain_video), "-frames:v", "1", str(frame)])
        bg = Image.open(frame).convert("RGB")
        src = "video frame"
    print(f"Thumbnail {name}: {src}")
    return bg


def fetch_thumb_images(o):
    """Called first, while the free AI image budget is still available."""
    a = ai_image(o.get("thumb_prompt"), important=True)
    b = ai_image(o.get("thumb_prompt_b") or o.get("thumb_prompt"), important=True)
    print("Thumbnail AI images:", int(bool(a)) + int(bool(b)), "of 2")
    return a, b


def thumbnails(o, plain_video, ai_bgs):
    q = o.get("thumb_query") or o["topic"]
    bg_a = thumb_background(ai_bgs[0], q, plain_video, "bg_a")
    bg_b = thumb_background(ai_bgs[1] or ai_bgs[0], q, plain_video, "bg_b")
    num = o.get("thumb_number", "")
    t1, t2 = o["thumb_texts"]
    brand = o.get("brand", "")
    # A: big number + emotional words, yellow;  B: brand name + second text, red arrow
    make_thumb(bg_a, num or t1, t1 if num else brand, o["thumb_badge"], (255, 220, 0), False,
               OUT / "thumbnail_a.jpg")
    make_thumb(bg_b, brand or t2, t2, o["thumb_badge"], (255, 70, 50), bool(ai_bgs[1] or ai_bgs[0]),
               OUT / "thumbnail_b.jpg")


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

    chapters, verify = [], list(o.get("verify", []))
    for i in range(len(o["chapters"])):
        cd = ask(chapter_prompt(o, i, titles), ok_chapter)
        chapters.append(cd["scenes"])
        verify += cd.get("verify", [])
        print(f"Chapter {i + 1}/{len(o['chapters'])} written")
        time.sleep(2)

    thumb_imgs = fetch_thumb_images(o)
    voice = random.choice(VOICES)
    print("Voice:", voice)

    used_ids, all_words, video_parts, audio_parts, ch_marks = set(), [], [], [], []
    offset, n_scene, ai_used = 0.0, 0, 0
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
            data = None
            if n_scene % 2 == 0 and ai_used < MAX_SCENE_IMAGES:
                data = ai_image(scene.get("image_prompt"))
                ai_used += 1 if data else 0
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

    opener = o.get("thumb_number") or o["thumb_texts"][0]
    stats = write_ass(all_words, ch_marks, WORK / "captions.ass", opener)
    events = [(0.0, "whoosh")] + [(t, "whoosh") for t, _ in ch_marks[1:]] + [(t, "pop") for t, _ in stats]
    fx.sfx_track(events, offset, WORK / "sfx.wav", str(WORK))
    music = fx.music_input(str(WORK))
    final = OUT / "long.mp4"
    fc = f"[0:v]{fx.subtitles_filter()}[v];" + fx.final_audio_filter(offset)
    run(["ffmpeg", "-y", "-i", str(WORK / "video.mp4"), "-i", str(WORK / "voice.wav"),
         "-stream_loop", "-1", "-i", music, "-i", str(WORK / "sfx.wav"),
         "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
         "-t", f"{offset:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
         "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(final)], cwd=WORK)

    thumbnails(o, WORK / "video.mp4", thumb_imgs)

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
