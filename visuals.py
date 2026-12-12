"""Visuals shared by Shorts and long videos:
AI images (with a daily budget), the cartoon style, camera motion on stills, animated charts."""
import base64
import io
import os
import random
import time

import requests
from PIL import Image

import fx

# ---------------------------------------------------------------- cartoon style
# One fixed style for every background, so all scenes look like the same show. Characters are NOT
# drawn by the AI: they are code-drawn puppets (rig.py) placed on top, so they never change look.
STYLE = ("stylized 3D animated movie environment, cute low-poly 3D render like a modern animated film set, "
         "soft global illumination, warm volumetric light, gentle depth of field, rich saturated colors, "
         "clean simple shapes, clear perspective with a visible floor, cinematic lighting, uncluttered")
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


# free backup painter (no key) when Cloudflare's daily budget is used up: slower, so used for a few images only
POLLINATIONS = "https://image.pollinations.ai/prompt/"
POLL_MAX = int(os.environ.get("POLLINATIONS_MAX", "12"))


def providers_alive():
    cf = bool(os.environ.get("CLOUDFLARE_ACCOUNT_ID") and os.environ.get("CLOUDFLARE_API_TOKEN")) \
        and "cloudflare" not in _dead
    hf = bool(os.environ.get("HF_TOKEN")) and any(m not in _dead for m in HF_MODELS)
    return cf or hf or poll_alive()


def poll_alive():
    return "pollinations" not in _dead and _state.get("poll_used", 0) < POLL_MAX and \
        os.environ.get("POLLINATIONS", "on").lower() != "off"


def poll_image(prompt, w, h):
    """One picture from the free Pollinations service. Two failures in a run switch it off for the run."""
    from urllib.parse import quote
    seed = random.randint(1, 10 ** 6)
    url = POLLINATIONS + quote(prompt[:400], safe="")
    r = requests.get(url, params={"width": w, "height": h, "nologo": "true", "model": "flux", "seed": seed},
                     timeout=90)
    if not r.ok or not r.headers.get("content-type", "").startswith("image") or not valid_image(r.content):
        _state["poll_fails"] = _state.get("poll_fails", 0) + 1
        if _state["poll_fails"] >= 2:
            _dead.add("pollinations")
        raise RuntimeError(f"{r.status_code} {r.headers.get('content-type', '')} {r.text[:80] if not r.ok else ''}")
    _state["poll_used"] = _state.get("poll_used", 0) + 1
    return r.content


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
    if poll_alive():
        try:
            data = poll_image(prompt, w, h)
            _state["fails"] = 0
            _state["used"] += 1
            print("  picture from the backup painter (Pollinations)")
            return data
        except Exception as e:  # noqa: BLE001
            print("Pollinations failed:", str(e)[:120])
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
# The charts now live in charts.py (5 chart types, counters, callouts, reacting puppet).
# These wrappers keep the old names working.
def clean_chart(c):
    import charts
    return charts.clean_chart(c)


def chart_segment(chart, sec, out, w, h, puppet=None, voice=None, sr=44100):
    import charts
    return charts.chart_segment(chart, sec, out, w, h, puppet, voice, sr)
