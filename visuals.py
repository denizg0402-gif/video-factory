"""Visuals shared by Shorts and long videos:
AI images (with a daily budget), the cartoon style, camera motion on stills, animated charts."""
import base64
import io
import os
import re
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


# Image models cannot spell, and 'no text' alone does not stop them: a crate 'labeled Montgomery Ward' came
# back as 'Montgomey Ward ... SHIPPING LEST'. Words that ask for writing are taken out of the place description.
_TEXTY = re.compile(r"[\"“”][^\"“”]*[\"“”]"
                    r"|\b(?:label(?:l)?ed|that\s+reads?|reading|saying|titled|stamped|printed|engraved|inscribed|"
                    r"with\s+the\s+(?:words?|text|name|logo|title|headline)|branded)\b(?:(?!\b(?:in|on|at|inside|near|under|beside|behind)\b)[^,.;])*"
                    r"|\b(?:with\s+)?(?:a\s+|the\s+)?(?:logos?|signs?|signage|labels?|captions?|headlines?|"
                    r"banners?|billboards?|posters?|newspapers?|book\s+covers?|catalog(?:ue)?\s+covers?|"
                    r"price\s+tags?|letters?|words?|texts?|writing)\b", re.I)


_AVOID = {"re": None}


def avoid(*brands):
    """Names the image model must not see (it would paint them on boxes and walls, misspelled - and a real
    company's logo in a picture is a trademark problem). 'The Coca-Cola Company' -> Coca-Cola, Coke."""
    names = set()
    for brand in brands:
        words = [w for w in re.findall(r"[A-Za-z0-9&][\w&.'’-]*", str(brand or ""))
                 if w.lower() not in ("the", "a", "an", "of", "and", "company", "co", "inc", "corp", "corporation")]
        if not words:
            continue
        names.add(" ".join(words))
        if len(words) <= 2:  # ('The Elf on the Shelf' must not ban every shelf)
            names |= {w for w in words if len(w) > 3}
        else:
            names.add(" ".join(str(brand).split()))
        if "coca-cola" in " ".join(words).lower():
            names.add("Coke")
    if not names:
        _AVOID["re"] = None
        return
    alt = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    _AVOID["re"] = re.compile(rf"\b(?:{alt})(?:['’]s)?\b", re.I)


def placeless(desc):
    """The place description without anything that asks the image model to write."""
    d = _TEXTY.sub(" ", str(desc or ""))
    if _AVOID["re"] is not None:
        d = _AVOID["re"].sub(" ", d)
    d = re.sub(r"\s+([,.;])", r"\1", re.sub(r"\s{2,}", " ", d))
    d = re.sub(r"(?:,\s*){2,}", ", ", d).strip(" ,;.")
    for _ in range(3):  # 'with Christmas and' -> 'with Christmas'
        d = re.sub(r"(?:\s+|^)(?:and|or|with|of|a|an|the|on|in|at)\s*(?=[,.;]|$)", "", d, flags=re.I).strip(" ,;.")
        d = re.sub(r"^(?:and|or|with|of|on|in|at)\s+", "", d, flags=re.I)
    return d or "a cozy empty room"


def scene_prompt(desc, character="", vertical=False):
    """Prompt for an EMPTY cartoon background (the puppet characters are added by code).
    `character` is accepted for backwards compatibility and ignored."""
    comp = ("vertical composition, open space in the lower middle for characters" if vertical
            else "wide composition, open floor space in the lower right for characters")
    return ". ".join([STYLE, f"Place: {placeless(desc)}", comp,
                      "plain unmarked surfaces, blank boxes and walls", NEGATIVE])[:900]


# ---------------------------------------------------------------- AI images with a budget
# Cloudflare's free plan allows roughly 40-55 images per day at 4 steps. Seen 12-13 Dec 2026: the allowance
# behaves like a rolling 24 h window (still empty 15 min after 00:00 UTC), so a long video (~32 images) and the
# next day's Short (~9) fit, but extra test runs the day before launch would eat the launch video's pictures.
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
        raise RuntimeError("daily free image budget used up (frees up within 24 h): " + r.text[:160])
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


SCRUB_LOG = []  # what the 'sign painter' worker blurred, for the studio report


def _erase_letters(patch):
    """Removes painted letters but keeps the sign: only the strokes (pixels far from the board's own colour)
    are filled in from their surroundings. Without OpenCV the patch is blurred as before."""
    from PIL import ImageFilter
    try:
        import cv2
        import numpy as np
        a = np.asarray(patch.convert("RGB"))
        board = np.median(a.reshape(-1, 3), axis=0)
        far = np.abs(a.astype(np.int16) - board).max(axis=2)
        mask = (far > max(22, float(np.percentile(far, 55)))).astype(np.uint8) * 255
        k = max(3, min(patch.size) // 12) | 1
        mask = cv2.dilate(mask, np.ones((k, k), np.uint8))
        if mask.mean() < 0.8 * 255:
            b = cv2.inpaint(a, mask, 4, cv2.INPAINT_TELEA)
            return Image.fromarray(cv2.GaussianBlur(b, (0, 0), max(1.5, min(patch.size) / 26)))
    except Exception:  # noqa: BLE001
        pass
    return patch.filter(ImageFilter.GaussianBlur(max(6, patch.height // 4)))


def scrub_text(im):
    """The image model paints letters it cannot spell ('Montgomey Ward', 'SHIPPING LEST', fake Chinese signs).
    Finds them with OCR (tesseract, when the runner has it) and blurs them away - free, no new image.
    Returns (image, words blurred)."""
    import shutil
    import subprocess
    import tempfile
    from PIL import ImageFilter
    if not shutil.which("tesseract"):
        return im, 0
    W, H = im.size
    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False).name
    try:
        im.save(tmp)
        out = subprocess.run(["tesseract", tmp, "-", "--psm", "11", "tsv"], capture_output=True, text=True,
                             timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return im, 0
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    boxes = []
    for line in out.splitlines()[1:]:
        p = line.split("\t")
        if len(p) < 12:
            continue
        try:
            x, y, bw, bh, conf = int(p[6]), int(p[7]), int(p[8]), int(p[9]), float(p[10])
        except ValueError:
            continue
        word = p[11].strip()
        if conf >= 50 and len(re.findall(r"[A-Za-z]", word)) >= 2 and bh >= H * 0.02 and bw < W * 0.6:
            boxes.append((x, y, bw, bh, word))
    area = sum(b[2] * b[3] for b in boxes)
    if not boxes or area > W * H * 0.25:  # nothing found - or so much that it is probably not text
        return im, 0
    for x, y, bw, bh, word in boxes:
        px, py = int(bw * 0.3) + 6, int(bh * 0.4) + 6
        box = (max(0, x - px), max(0, y - py), min(W, x + bw + px), min(H, y + bh + py))
        patch = _erase_letters(im.crop(box))
        soft = Image.new("L", patch.size, 0)  # soft edges: a hard blurred rectangle was plainly visible (21 Dec)
        e = max(2, min(patch.size) // 7)
        soft.paste(255, (e, e, max(e + 1, patch.width - e), max(e + 1, patch.height - e)))
        im.paste(patch, box[:2], soft.filter(ImageFilter.GaussianBlur(e * 0.6)))
    SCRUB_LOG.append(", ".join(b[4] for b in boxes)[:80])
    try:  # for the workshop's 'Tabela ustası' (it runs later, in its own process)
        out = os.environ.get("STUDIO_OUT", "output")
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "sign_painter.txt"), "a", encoding="utf-8") as fh:
            fh.write(SCRUB_LOG[-1] + "\n")
    except OSError:
        pass
    return im, len(boxes)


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
    try:
        im, n = scrub_text(im)
        if n:
            print(f"Sign painter: blurred {n} painted words ({SCRUB_LOG[-1]})")
    except Exception as e:  # noqa: BLE001  (a worker must never cost the picture)
        print("text scrub skipped:", str(e)[:80])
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
        "bob": ("1.1", cx, "(ih-ih/zoom)/2+ih*0.012*sin(on/9)"),       # gentle 'alive' bounce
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
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", str(out)])


ANGLES = [None, (0.0, 0.0, 0.75, 0.75), (0.25, 0.1, 1.0, 0.85), (0.1, 0.2, 0.9, 1.0), (0.2, 0.0, 0.95, 0.75)]


# ---------------------------------------------------------------- animated charts
# The charts now live in charts.py (5 chart types, counters, callouts, reacting puppet).
# These wrappers keep the old names working.
def clean_chart(c):
    import charts
    return charts.clean_chart(c)


def chart_segment(chart, sec, out, w, h, puppet=None, voice=None, sr=44100, narration=""):
    import charts
    return charts.chart_segment(chart, sec, out, w, h, puppet, voice, sr, narration=narration)
