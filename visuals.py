"""Visuals shared by Shorts and long videos:
AI images (with a daily budget), the cartoon style, camera motion on stills, animated charts."""
import base64
import io
import math
import os
import random
import subprocess
import time

import requests
from PIL import Image, ImageDraw, ImageFont

import fx

# ---------------------------------------------------------------- cartoon style
# One fixed style for every background, so all scenes look like the same show. Characters are NOT
# drawn by the AI: they are code-drawn puppets (rig.py) placed on top, so they never change look.
STYLE = ("2D cartoon background illustration for an animated show, flat colors with soft cel shading, "
         "thick clean outlines, simple shapes, warm cinematic lighting, high contrast, detailed but uncluttered")
NEGATIVE = ("empty scene, no people, no characters, no faces, no text, no letters, no logos, no watermark, "
            "not a photo")


def scene_prompt(desc, character="", vertical=False):
    """Prompt for an EMPTY cartoon background (the puppet characters are added by code).
    `character` is accepted for backwards compatibility and ignored."""
    comp = ("vertical composition, open space in the lower middle for characters" if vertical
            else "wide composition, open floor space in the lower right for characters")
    return ". ".join([STYLE, f"Place: {desc.strip().rstrip('.')}", comp, NEGATIVE])[:900]


# ---------------------------------------------------------------- AI images with a budget
# Cloudflare's free plan allows roughly 40-55 images per day at 4 steps (resets 03:00 Turkey time).
BUDGET = int(os.environ.get("AI_IMAGE_BUDGET", "40"))
CF_PREFERRED = ["@cf/black-forest-labs/flux-1-schnell", "@cf/leonardo/lucid-origin", "@cf/leonardo/phoenix-1.0",
                "@cf/black-forest-labs/flux-2-klein", "@cf/stabilityai/stable-diffusion-xl-base-1.0"]
HF_MODELS = ["black-forest-labs/FLUX.1-schnell", "stabilityai/stable-diffusion-xl-base-1.0"]
_dead = set()
_state = {"fails": 0, "used": 0, "cf_models": None}


def budget_left():
    return max(0, BUDGET - _state["used"])


def providers_alive():
    cf = bool(os.environ.get("CLOUDFLARE_ACCOUNT_ID") and os.environ.get("CLOUDFLARE_API_TOKEN")) \
        and "cloudflare" not in _dead
    hf = bool(os.environ.get("HF_TOKEN")) and any(m not in _dead for m in HF_MODELS)
    return cf or hf


def available():
    """True while AI images can still be made in this run."""
    return budget_left() > 0 and _state["fails"] < 3 and providers_alive()


def valid_image(b):
    try:
        Image.open(io.BytesIO(b)).verify()
        return True
    except Exception:  # noqa: BLE001
        return False


def cf_models(acc, tok):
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


def cf_image(acc, tok, model, prompt, w, h):
    url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{model}"
    headers = {"Authorization": f"Bearer {tok}"}
    # each model accepts different options: try the rich request first, then the bare minimum
    bodies = [{"prompt": prompt, "steps": 4, "width": w, "height": h},
              {"prompt": prompt, "steps": 4}, {"prompt": prompt}]
    if "flux-1-schnell" in model:
        bodies = bodies[1:]
    r = None
    for body in bodies:
        for attempt in range(3):
            r = requests.post(url, headers=headers, json=body, timeout=120)
            budget_gone = "daily free allocation" in r.text or "neurons" in r.text.lower()
            if r.status_code == 429 and not budget_gone and attempt < 2:
                time.sleep(8 * (attempt + 1))  # busy / per-minute limit: wait and retry
                continue
            break
        if r.status_code == 400 and ("properties" in r.text or "Bad input" in r.text):
            continue
        break
    if "daily free allocation" in r.text or ("neurons" in r.text.lower() and r.status_code == 429):
        _dead.add("cloudflare")
        raise RuntimeError("daily free image budget used up (resets 03:00 Turkey time): " + r.text[:160])
    if r.status_code == 429:
        raise RuntimeError("429 busy: " + r.text[:160])
    if r.status_code in (400, 404, 410):
        _dead.add(model)
        raise RuntimeError(f"{r.status_code} {r.text[:120]}")
    if not r.ok:
        raise RuntimeError(f"{r.status_code} {r.text[:120]}")
    if r.headers.get("content-type", "").startswith("image"):
        return r.content
    return base64.b64decode(r.json()["result"]["image"])


def ai_image(prompt, important=False, w=1280, h=720):
    """Returns image bytes or None. 'important' images (thumbnails) ignore the failure counter."""
    if not prompt or budget_left() <= 0 or (not important and _state["fails"] >= 3):
        return None
    acc, tok = os.environ.get("CLOUDFLARE_ACCOUNT_ID"), os.environ.get("CLOUDFLARE_API_TOKEN")
    if acc and tok and "cloudflare" not in _dead:
        for model in cf_models(acc, tok):
            try:
                data = cf_image(acc, tok, model, prompt, w, h)
                if valid_image(data):
                    _state["fails"] = 0
                    _state["used"] += 1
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
                    _state["used"] += 1
                    return r.content
            except Exception as e:  # noqa: BLE001
                print(f"HuggingFace {model} failed:", e)
    _state["fails"] += 1
    return None


def save_image(data, path, w=1280, h=720):
    """Saves the image cropped to the video shape. Square images keep a bit more of the top,
    where heads and faces usually are."""
    im = Image.open(io.BytesIO(data)).convert("RGB")
    iw, ih = im.size
    target = w / h
    if iw / ih > target + 0.01:          # too wide -> cut the sides
        nw = int(ih * target)
        x0 = (iw - nw) // 2
        im = im.crop((x0, 0, x0 + nw, ih))
    elif iw / ih < target - 0.01:        # too tall -> cut more from the bottom than the top
        nh = int(iw / target)
        y0 = int((ih - nh) * 0.35)
        im = im.crop((0, y0, iw, y0 + nh))
    im.save(path, quality=93)
    return path


# ---------------------------------------------------------------- camera motion on a still image
MOTIONS = ["in", "out", "pan_l", "pan_r", "bob", "drift_up", "breathe"]


def motion_segment(img_path, sec, out, w, h, motion=None, grade="", crop=None):
    """Still image -> moving shot. crop=(x0,y0,x1,y1) in 0..1 lets one image give several 'camera angles'."""
    frames = max(2, int(round(sec * 30)))
    motion = motion or random.choice(MOTIONS)
    big_w, big_h = w * 2, h * 2
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    f = frames
    z, x, y = {
        "in": (f"1+0.18*on/{f}", cx, cy),
        "out": (f"1.18-0.18*on/{f}", cx, cy),
        "pan_l": ("1.15", f"(iw-iw/zoom)*(1-on/{f})", cy),
        "pan_r": ("1.15", f"(iw-iw/zoom)*on/{f}", cy),
        "bob": ("1.1", cx, f"(ih-ih/zoom)/2+ih*0.012*sin(on/9)"),       # gentle 'alive' bounce
        "drift_up": ("1.14", cx, f"(ih-ih/zoom)*(1-on/{f})"),
        "breathe": ("1.08+0.03*sin(on/22)", cx, cy),                    # slow push in and out
    }[motion]
    pre = ""
    if crop:
        x0, y0, x1, y1 = crop
        pre = f"crop=iw*{x1 - x0:.3f}:ih*{y1 - y0:.3f}:iw*{x0:.3f}:ih*{y0:.3f},"
    vf = (f"{pre}scale={big_w}:{big_h}:force_original_aspect_ratio=increase,crop={big_w}:{big_h},"
          f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={w}x{h}:fps=30,setsar=1"
          + (f",{grade}" if grade else ""))
    fx.run(["ffmpeg", "-y", "-i", str(img_path), "-vf", vf, "-frames:v", str(frames),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", str(out)])


ANGLES = [None, (0.0, 0.0, 0.75, 0.75), (0.25, 0.1, 1.0, 0.85), (0.1, 0.2, 0.9, 1.0), (0.2, 0.0, 0.95, 0.75)]


# ---------------------------------------------------------------- animated charts
CREAM, INK = (247, 236, 216), (34, 30, 38)
PALETTE = [(230, 72, 51), (36, 123, 160), (242, 177, 52), (91, 170, 98), (142, 84, 170), (240, 120, 40)]


def fmt_value(v, prefix="", suffix=""):
    if abs(v) >= 1000 and not suffix:
        s = f"{v:,.0f}"
    elif abs(v) < 10 and v != int(v):
        s = f"{v:.1f}"
    else:
        s = f"{v:,.0f}" if v == int(v) else f"{v:,.1f}"
    return f"{prefix}{s}{suffix}"


def clean_chart(c):
    """Validates a chart dict from the script writer. Returns None if unusable."""
    if not isinstance(c, dict):
        return None
    pts = []
    for p in c.get("points", []) if isinstance(c.get("points"), list) else []:
        try:
            if isinstance(p, dict):
                label, val = str(p.get("label", "")).strip(), float(str(p.get("value")).replace(",", ""))
            else:
                label, val = str(p[0]).strip(), float(str(p[1]).replace(",", ""))
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if label and math.isfinite(val):
            pts.append((label[:10], val))
    if not 3 <= len(pts) <= 8 or all(v == pts[0][1] for _, v in pts):
        return None
    return {"type": "bar" if str(c.get("type", "")).lower() == "bar" else "line",
            "title": str(c.get("title", "")).strip()[:46] or "The numbers",
            "prefix": str(c.get("prefix", "") or "")[:2], "suffix": str(c.get("suffix", "") or "")[:6],
            "source": str(c.get("source", "") or "")[:60], "points": pts}


def _font(size):
    return ImageFont.truetype(fx.big_font_path(), size)


def _ease(t):
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def chart_frames(chart, w, h, frames):
    """Yields RGB frames: paper background, chart drawing itself, values popping in."""
    pts = chart["points"]
    vals = [v for _, v in pts]
    vmax = max(vals) * 1.15
    vmin = min(0.0, min(vals))
    vertical = h > w
    pad_l, pad_r = int(w * 0.10), int(w * 0.07)
    top = int(h * (0.26 if vertical else 0.22))
    bottom = int(h * (0.58 if vertical else 0.76))  # leaves room for captions
    title_f = _font(int(w * (0.075 if vertical else 0.052)))
    lab_f = _font(int(w * (0.04 if vertical else 0.026)))
    val_f = _font(int(w * (0.045 if vertical else 0.03)))
    color = random.choice(PALETTE)
    n = len(pts)
    xs = [pad_l + (w - pad_l - pad_r) * (i + 0.5) / n for i in range(n)]

    def ypos(v):
        return bottom - (v - vmin) / (vmax - vmin) * (bottom - top)

    base = Image.new("RGB", (w, h), CREAM)
    d = ImageDraw.Draw(base)
    rng = random.Random(7)
    for _ in range(int(w * h / 900)):  # paper texture
        x, y = rng.randrange(w), rng.randrange(h)
        c = rng.randint(-14, 8)
        d.point((x, y), fill=(CREAM[0] + c, CREAM[1] + c, CREAM[2] + c))
    for k in range(1, 4):  # light grid
        gy = top + (bottom - top) * k / 4
        d.line([(pad_l * 0.7, gy), (w - pad_r * 0.6, gy)], fill=(222, 208, 186), width=3)
    d.line([(pad_l * 0.7, bottom), (w - pad_r * 0.6, bottom)], fill=INK, width=8)
    tsize = int(w * (0.075 if vertical else 0.052))
    while tsize > 20:
        title_f = _font(tsize)
        tl, tt, tr, tb = d.textbbox((0, 0), chart["title"].upper(), font=title_f)
        if tr - tl <= w * 0.84:
            break
        tsize -= 3
    tx, ty = (w - (tr - tl)) / 2, int(h * (0.12 if vertical else 0.06))
    d.rounded_rectangle((tx - 30, ty - 16, tx + (tr - tl) + 30, ty + (tb - tt) + 28), radius=24,
                        fill=(255, 250, 240), outline=INK, width=6)
    d.text((tx - tl, ty - tt + 6), chart["title"].upper(), font=title_f, fill=INK)
    for (label, _), x in zip(pts, xs):
        l, t, r, b = d.textbbox((0, 0), label, font=lab_f)
        d.text((x - (r - l) / 2 - l, bottom + 18), label, font=lab_f, fill=INK)
    if chart["source"]:
        sf = _font(int(w * (0.025 if vertical else 0.016)))
        d.text((pad_l * 0.7, h - int(h * 0.05)), "Source: " + chart["source"], font=sf, fill=(120, 108, 96))

    grow = 0.65  # share of the shot spent drawing
    for fi in range(frames):
        t = fi / max(1, frames - 1)
        p = _ease(t / grow)
        img = base.copy()
        dr = ImageDraw.Draw(img)
        if chart["type"] == "bar":
            bw = (w - pad_l - pad_r) / n * 0.62
            for i, ((label, v), x) in enumerate(zip(pts, xs)):
                local = _ease((t / grow) * 1.6 - i * (0.6 / n))
                yv = ypos(vmin + (v - vmin) * local)
                c = PALETTE[i % len(PALETTE)] if len(set(vals)) > 1 else color
                hgt = bottom - yv
                if hgt > 14:
                    rad = int(min(14, hgt / 2 - 1))
                    dr.rounded_rectangle((x - bw / 2 + 7, yv + 7, x + bw / 2 + 7, bottom), radius=rad, fill=(0, 0, 0))
                    dr.rounded_rectangle((x - bw / 2, yv, x + bw / 2, bottom), radius=rad, fill=c, outline=INK, width=6)
                elif hgt > 1:
                    dr.rectangle((x - bw / 2, yv, x + bw / 2, bottom), fill=c, outline=INK, width=3)
                if local > 0.05:
                    s = fmt_value(v * local, chart["prefix"], chart["suffix"])
                    l, tt2, r, b = dr.textbbox((0, 0), s, font=val_f, stroke_width=5)
                    dr.text((x - (r - l) / 2 - l, yv - (b - tt2) - 16), s, font=val_f, fill=(255, 255, 255),
                            stroke_width=5, stroke_fill=INK)
        else:
            seg = p * (n - 1)
            path = []
            for i in range(n):
                if i <= seg:
                    path.append((xs[i], ypos(vals[i])))
                else:
                    if i - 1 < seg:
                        f = seg - (i - 1)
                        path.append((xs[i - 1] + (xs[i] - xs[i - 1]) * f,
                                     ypos(vals[i - 1] + (vals[i] - vals[i - 1]) * f)))
                    break
            if len(path) >= 2:
                poly = path + [(path[-1][0], bottom), (path[0][0], bottom)]
                fill = tuple(int(c * 0.25 + 247 * 0.75) for c in color)
                dr.polygon(poly, fill=fill)
                dr.line([(x + 3, y + 4) for x, y in path], fill=INK, width=18, joint="curve")
                dr.line(path, fill=color, width=14, joint="curve")
            for i in range(n):
                if i <= seg + 1e-6:
                    x, y = xs[i], ypos(vals[i])
                    dr.ellipse((x - 16, y - 16, x + 16, y + 16), fill=(255, 255, 255), outline=INK, width=6)
                    s = fmt_value(vals[i], chart["prefix"], chart["suffix"])
                    l, tt2, r, b = dr.textbbox((0, 0), s, font=val_f, stroke_width=5)
                    dr.text((x - (r - l) / 2 - l, y - (b - tt2) - 34), s, font=val_f, fill=(255, 255, 255),
                            stroke_width=5, stroke_fill=INK)
            if path:
                hx, hy = path[-1]
                pulse = 1 + 0.25 * math.sin(fi / 3)
                rr = 22 * pulse
                dr.ellipse((hx - rr, hy - rr, hx + rr, hy + rr), fill=color, outline=INK, width=6)
        yield img


def chart_segment(chart, sec, out, w, h):
    frames = max(2, int(round(sec * 30)))
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{w}x{h}", "-r", "30", "-i", "-", "-frames:v", str(frames),
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                             str(out)], stdin=subprocess.PIPE)
    for img in chart_frames(chart, w, h, frames):
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit("chart render failed")
