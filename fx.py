"""Shared effects: fonts, stat pop-ups, sound effects, music bed, final audio mix."""
import glob
import os
import random
import re
import subprocess
import tempfile
import wave

import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(ROOT, "fonts")
ANTON = os.path.join(FONT_DIR, "Anton-Regular.ttf")
# bundled copy first (no system font package needed), the system one as backup
DEJAVU = next((p for p in (os.path.join(FONT_DIR, "DejaVuSansCondensed-Bold.ttf"),
                           "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf") if os.path.exists(p)),
              "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf")
SR = 44100
# caption faces: a heavy grotesque for the 1-2 word Shorts captions (what top Shorts use: Montserrat
# ExtraBold / Archivo Black class), a rounded bold sans for full sentences in long videos
ARCHIVO = os.path.join(FONT_DIR, "ArchivoBlack-Regular.ttf")
POPPINS = os.path.join(FONT_DIR, "Poppins-Bold.ttf")


def caption_font():
    """(font name, ASS bold flag) for Shorts captions."""
    return ("Archivo Black", "0") if os.path.exists(ARCHIVO) else ("DejaVu Sans", "-1")


def sentence_font():
    """(font name, ASS bold flag) for long-video captions."""
    return ("Poppins", "-1") if os.path.exists(POPPINS) else ("DejaVu Sans", "-1")

UNITS = {"billion", "million", "trillion", "thousand", "percent", "%", "stores", "shops", "employees",
         "countries", "users", "customers", "cars", "phones", "units", "years", "locations", "restaurants",
         "dollars", "subscribers", "people", "workers", "jobs", "products", "cities", "outlets"}
WORD_NUM = {"billion", "million", "trillion"}
MONTHS = {"january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"}


def run(cmd, cwd=None):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if r.returncode != 0:
        print("COMMAND FAILED:", " ".join(map(str, cmd))[:300])
        print(r.stderr[-2500:])
        raise SystemExit(1)
    return r.stdout


def big_font_path():
    return ANTON if os.path.exists(ANTON) else DEJAVU


def big_font_name():
    return "Anton" if os.path.exists(ANTON) else "DejaVu Sans"


def big_bold():
    return "0" if os.path.exists(ANTON) else "-1"


# cinematic finish applied to the whole video (before captions): gentle contrast, vignette, film grain
CINEMA = "eq=contrast=1.05:saturation=1.14:gamma=1.04,vignette=PI/8,noise=alls=2:allf=t"  # grain only as dither (no banding)


def final_encode(kind):
    """x264 + AAC settings for the delivered file. YouTube re-encodes everything, so a clean, high-bitrate
    master keeps the outlines crisp after its compression: -tune animation suits flat cartoon colour and
    hard edges, a 2 s keyframe interval and 48 kHz AAC at 256k are what YouTube's upload guide asks for.
    Shorts are short, so they get the slower, better preset; long videos stay fast enough for the time limit."""
    preset, crf = ("medium", "18") if kind == "short" else ("faster", "20")
    return ["-c:v", "libx264", "-preset", preset, "-tune", "animation", "-crf", crf, "-profile:v", "high",
            "-pix_fmt", "yuv420p", "-g", "60", "-bf", "2",
            "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart"]


def light(path):
    """A small copy (640 px, 15 pictures a second, no sound) of a 4K film for the inspectors, made once: looking at the original several
    times would take them half an hour. Other files are returned as they are."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", str(path)], capture_output=True, text=True, timeout=60)
        w, h = (int(x) for x in r.stdout.strip().split("x")[:2])
        if min(w, h) <= 1440:
            return str(path)
        small = os.path.join(tempfile.gettempdir(), f"light_{os.path.basename(str(path))}_{os.path.getsize(path)}_{int(os.path.getmtime(path))}.mp4")
        if not os.path.exists(small):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-skip_frame", "noref", "-i", str(path), "-an", "-vf", "fps=15,scale=640:-2:flags=fast_bilinear" if w > h else "fps=15,scale=-2:640:flags=fast_bilinear",
                            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", small + ".part.mp4"], check=True, timeout=2400)
            os.replace(small + ".part.mp4", small)
        return small
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print("small copy skipped:", repr(e)[:160])
        return str(path)


def subtitles_filter(ass_name="captions.ass"):
    if os.path.isdir(FONT_DIR):
        return f"subtitles={ass_name}:fontsdir={FONT_DIR}"
    return f"subtitles={ass_name}"


def ass_safe(t):
    return re.sub(r"[{}\\]", "", t)


# ---------------------------------------------------------------- wav helpers
def read_wav(path):
    """Returns float32 array (frames, channels) and sample rate."""
    with wave.open(str(path), "rb") as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        data = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768
    return data.reshape(-1, ch), sr


def write_wav(path, data, sr=SR):
    data = np.clip(data, -1, 1)
    if data.ndim == 1:
        data = data[:, None]
    with wave.open(str(path), "wb") as w:
        w.setnchannels(data.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((data * 32767).astype(np.int16).tobytes())


def tighten(path, words, most=0.32):
    """Shortens long pauses inside a spoken scene to `most` seconds (free voices rest half a second after every sentence, which is where
    viewers swipe away). The words keep their speed; their times move along. Returns the new list of words."""
    with wave.open(str(path), "rb") as w:
        rate, ch, wide, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    if ch != 1 or wide != 2 or n < rate // 2:
        return words
    a = np.frombuffer(raw, "<i2")
    step = max(1, rate // 100)
    m = len(a) // step
    level = np.abs(a[:m * step].reshape(m, step).astype(np.int32)).max(1)
    quiet = level < max(60, 0.018 * int(np.abs(a.astype(np.int32)).max()))
    cuts, start = [], None                  # (from, to) in samples: what is taken out, from the middle of the pause
    for k in range(m + 1):
        q = k < m and bool(quiet[k])
        if q and start is None:
            start = k
        elif not q and start is not None:
            long_ = (k - start) / 100
            if start > 0 and k < m and long_ > most + 0.04:
                take = int((long_ - most) * rate)
                mid = (start + k) * step // 2
                cuts.append((mid - take // 2, mid - take // 2 + take))
            start = None
    if not cuts:
        return words
    parts, at, fade = [], 0, min(200, step)
    for x, y in cuts + [(len(a), len(a))]:
        part = a[at:x].astype(np.float32)
        if at and len(part) > fade:
            part[:fade] *= np.linspace(0, 1, fade)
        if x < len(a) and len(part) > fade:
            part[-fade:] *= np.linspace(1, 0, fade)
        parts.append(part)
        at = y
    b = np.concatenate(parts).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b.tobytes())

    def moved(t):
        s = t * rate
        return (s - sum(min(max(0, s - x), y - x) for x, y in cuts)) / rate
    return [(w, moved(s), moved(e)) for w, s, e in words]


def wav_duration(path):
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


# ---------------------------------------------------------------- stat pop-ups
def find_stats(words, min_gap=6.0, start_after=3.0):
    """Find numbers in narration (money, counts, years). words = [(token, start, end)].
    Picks the most dramatic ones first (money > counts > years), keeping them min_gap apart.
    Returns [(time, label)] sorted by time."""
    cands = []
    for i, (tok, s, _e) in enumerate(words):
        clean = tok.strip(".,!?;:\"'()")
        if not re.search(r"\d", clean) or s < start_after:
            continue
        parts = clean.split()  # the voice engine sometimes merges words, e.g. "By 2004" or "11, 2008"
        first = next(k for k, p in enumerate(parts) if re.search(r"\d", p))
        years = [p.strip(".,!?;:\"'()") for p in parts if re.fullmatch(r"(1[89]|20)\d\d", p.strip(".,!?;:\"'()"))]
        day_first = re.fullmatch(r"\d{1,2}", parts[first].strip(".,!?;:\"'()")) is not None
        if years and day_first and "$" not in clean:
            clean = years[0]  # 'August 11, 2008' -> a date: shown as AUGUST 2008, never '11, 2008'
        else:
            clean = " ".join(parts[first:first + 3]).strip(".,!?;:\"'()")
        nxt = words[i + 1][0].strip(".,!?;:\"'()").lower() if i + 1 < len(words) else ""
        label = f"{clean} {nxt}" if nxt in UNITS else clean
        digits = re.sub(r"[^\d]", "", clean)
        money = "$" in clean or nxt in WORD_NUM or any(u in clean.lower() for u in WORD_NUM)
        is_year = bool(re.fullmatch(r"(1[89]|20)\d\d", digits or "")) and nxt not in UNITS and not money
        if money or "%" in clean or nxt in ("percent", "%"):
            score = 3
        elif nxt in UNITS or len(digits) >= 3 and not is_year:
            score = 2
        elif is_year:
            score = 1
        else:
            continue  # tiny numbers like "3 friends"
        if is_year and i > 0:
            prev = words[i - 1][0].strip(".,!?;:\"'()").lower()
            before = words[i - 2][0].strip(".,!?;:\"'()").lower() if i > 1 else ""
            if prev in MONTHS:  # "MARCH 2020" says what happened when; a bare "2020" says little
                label, s = f"{prev} {clean}", words[i - 1][1]
            elif re.fullmatch(r"\d{1,2}", prev) and before in MONTHS:  # 'August 11, 2008'
                label, s = f"{before} {clean}", words[i - 2][1]
        cands.append((score, s, label.upper()))
    picked = []
    for score, s, label in sorted(cands, key=lambda c: (-c[0], c[1])):
        # a bare year is the weakest pop-up: it needs twice the room, so money and counts get the screen
        gap = min_gap * (2 if score == 1 else 1)
        if all(abs(s - p[0]) >= gap for p in picked):
            picked.append((s, label))
    return sorted(picked)


def stat_style(play_x, play_y, size, align=8):
    """align 8 = top centre (Shorts), 4 = middle left (long videos: the character stands on the right)."""
    font = big_font_name()
    margin_v = int(play_y * 0.12) if align in (7, 8, 9) else 0
    return (f"Style: Stat,{font},{size},&H0000D7FF,&H000000FF,&H00000000,&H96000000,"
            f"{big_bold()},0,0,0,100,100,1,0,1,{max(4, size // 14)},{max(2, size // 30)},{align},50,50,{margin_v},1")


def stat_events(stats, dur=1.9):
    out = []
    for t, label in stats:
        anim = "{\\fad(120,250)\\fscx60\\fscy60\\t(0,160,\\fscx112\\fscy112)\\t(160,320,\\fscx100\\fscy100)}"
        out.append((t, t + dur, anim + ass_safe(label)))
    return out


# ---------------------------------------------------------------- sound effects
def _noise(n):
    white = np.random.randn(n).astype(np.float32)
    low = np.convolve(white, np.ones(25) / 25, mode="same")
    return low * 3 + white * 0.25


def make_whoosh(sec=0.7):
    n = int(sec * SR)
    t = np.linspace(0, 1, n, dtype=np.float32)
    env = np.sin(np.pi * t) ** 2
    sig = _noise(n) * env
    return (sig / (np.abs(sig).max() + 1e-9) * 0.55).astype(np.float32)


def make_swish(sec=0.24):
    """A small, quiet air swish for a camera cut (the top Shorts put a sound on nearly every cut)."""
    n = int(sec * SR)
    t = np.linspace(0, 1, n, dtype=np.float32)
    env = np.sin(np.pi * t ** 0.6) ** 2
    white = np.random.randn(n).astype(np.float32)
    hp = white - np.convolve(white, np.ones(6) / 6, mode="same")  # airy, not a rumble
    sig = hp * env
    return (sig / (np.abs(sig).max() + 1e-9) * 0.22).astype(np.float32)


def make_tick(sec=0.07):
    """A soft wooden tick for a camera cut."""
    n = int(sec * SR)
    t = np.arange(n, dtype=np.float32) / SR
    sig = np.sin(2 * np.pi * 1900 * t) * np.exp(-t * 90) + 0.4 * np.sin(2 * np.pi * 950 * t) * np.exp(-t * 60)
    return (sig * 0.2).astype(np.float32)


def make_pop(sec=0.11):
    n = int(sec * SR)
    t = np.arange(n, dtype=np.float32) / SR
    f = np.linspace(1300, 500, n)
    sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 38)
    return sig.astype(np.float32) * 0.5


def make_ding(sec=0.9):
    """Bright bell for 'did you know' boxes and winners."""
    n = int(sec * SR)
    t = np.arange(n, dtype=np.float32) / SR
    sig = (np.sin(2 * np.pi * 1318.5 * t) + 0.6 * np.sin(2 * np.pi * 2637 * t) + 0.3 * np.sin(2 * np.pi * 3951 * t))
    return (sig * np.exp(-t * 5.5) * 0.28).astype(np.float32)


def make_boom(sec=0.8):
    """Low impact for dramatic moments (crash, collapse)."""
    n = int(sec * SR)
    t = np.arange(n, dtype=np.float32) / SR
    f = np.linspace(90, 38, n)
    sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 5) + _noise(n) * np.exp(-t * 30) * 0.4
    return (sig / (np.abs(sig).max() + 1e-9) * 0.7).astype(np.float32)


def make_riser(sec=1.6):
    """Rising tension before an open question / chapter cliffhanger."""
    n = int(sec * SR)
    t = np.arange(n, dtype=np.float32) / SR
    f = np.linspace(220, 880, n)
    sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.4 + _noise(n) * 0.25
    env = (t / sec) ** 2
    return (sig * env / (np.abs(sig * env).max() + 1e-9) * 0.4).astype(np.float32)


# ---- cartoon sounds for whole-body gags, walking and scene effects (all made in code, no files)
def _sweep(f0, f1, sec, shape="sine"):
    n = int(sec * SR)
    f = np.geomspace(max(1, f0), max(1, f1), n)
    ph = 2 * np.pi * np.cumsum(f) / SR
    if shape == "saw":
        return (2 * ((ph / (2 * np.pi)) % 1.0) - 1).astype(np.float32)
    return np.sin(ph).astype(np.float32)


def make_boing(sec=0.55):
    """Spring 'boing' for a jump: pitch goes up with a wobble."""
    n = int(sec * SR)
    t = np.arange(n, dtype=np.float32) / SR
    f = 160 + 380 * (1 - np.exp(-t * 9)) + 45 * np.sin(2 * np.pi * 18 * t) * np.exp(-t * 4)
    sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4.5)
    return (sig * 0.45).astype(np.float32)


def make_slide_down(sec=0.7):
    """Slide whistle falling, then a soft thud (character falls over)."""
    whistle = _sweep(1400, 260, sec * 0.8) * np.linspace(0.5, 0.25, int(sec * 0.8 * SR), dtype=np.float32)
    thud = make_boom(0.35) * 0.6
    return np.concatenate([whistle * 0.5, thud]).astype(np.float32)


def make_zip(sec=0.28):
    """Fast 'zip' for a spin / sudden change."""
    n = int(sec * SR)
    t = np.linspace(0, 1, n, dtype=np.float32)
    sig = _sweep(300, 2600, sec) * 0.35 + _noise(n) * 0.08
    return (sig * np.sin(np.pi * t)).astype(np.float32)


def make_wobble(sec=0.7):
    """Nervous trembling tone (character shivers)."""
    n = int(sec * SR)
    t = np.arange(n, dtype=np.float32) / SR
    sig = np.sin(2 * np.pi * (330 + 25 * np.sin(2 * np.pi * 14 * t)) * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 16 * t))
    return (sig * np.sin(np.pi * t / sec) * 0.3).astype(np.float32)


def make_deflate(sec=0.85):
    """Balloon losing air: buzzy tone falling (character shrinks, embarrassed)."""
    n = int(sec * SR)
    t = np.linspace(0, 1, n, dtype=np.float32)
    sig = _sweep(420, 90, sec, "saw") * 0.22 + _noise(n) * 0.05
    return (sig * (1 - t) ** 0.6).astype(np.float32)


def make_step(sec=0.09):
    """One soft cartoon footstep."""
    n = int(sec * SR)
    t = np.arange(n, dtype=np.float32) / SR
    sig = np.sin(2 * np.pi * 95 * t) * np.exp(-t * 60) + _noise(n) * np.exp(-t * 90) * 0.15
    return (sig * 0.35).astype(np.float32)


def make_kaching(sec=0.9):
    """Cash register: mechanical click and two bells (money)."""
    n = int(sec * SR)
    t = np.arange(n, dtype=np.float32) / SR
    click = _noise(int(0.04 * SR)) * 0.4
    bell = (np.sin(2 * np.pi * 2093 * t) + 0.7 * np.sin(2 * np.pi * 2637 * t)) * np.exp(-t * 6) * 0.22
    bell2 = np.zeros(n, dtype=np.float32)
    d = int(0.09 * SR)
    bell2[d:] = bell[:n - d] * 0.8
    out = bell + bell2
    out[:len(click)] += click
    return (out / (np.abs(out).max() + 1e-9) * 0.5).astype(np.float32)


def make_sparkle(sec=0.8):
    """Rising chimes (sparkles / a win)."""
    out = np.zeros(int(sec * SR), dtype=np.float32)
    for k, fr in enumerate((1568, 1976, 2349, 3136)):
        s = int(k * 0.09 * SR)
        n = len(out) - s
        t = np.arange(n, dtype=np.float32) / SR
        out[s:] += np.sin(2 * np.pi * fr * t) * np.exp(-t * 8) * 0.16
    return out


def make_crackle(sec=1.6):
    """Fire crackle: random small pops over a low rumble."""
    n = int(sec * SR)
    rng = np.random.default_rng(3)
    sig = _noise(n) * 0.05
    for p in rng.integers(0, n - 400, 45):
        sig[p:p + 300] += rng.uniform(-0.5, 0.5) * np.exp(-np.arange(300) / 40)
    t = np.linspace(0, 1, n, dtype=np.float32)
    return (sig * np.sin(np.pi * t) * 0.6).astype(np.float32)


def make_murmur(sec=2.5):
    """Low crowd murmur for busy places (staff, customers)."""
    n = int(sec * SR)
    base = np.convolve(np.random.randn(n).astype(np.float32), np.ones(60) / 60, mode="same")
    mod = 0.6 + 0.4 * np.sin(2 * np.pi * np.linspace(0, 6, n))
    t = np.linspace(0, 1, n, dtype=np.float32)
    sig = base * mod * np.clip(np.sin(np.pi * t), 0, 1) ** 0.5
    return (sig / (np.abs(sig).max() + 1e-9) * 0.12).astype(np.float32)


def make_confetti(sec=0.6):
    """Party pops for confetti."""
    out = np.zeros(int(sec * SR), dtype=np.float32)
    p = make_pop()
    for k in range(4):
        s = int(k * 0.11 * SR)
        out[s:s + len(p)] += p[:len(out) - s] * (0.8 - k * 0.12)
    return out


def make_sting(sec=0.9):
    """Reveal sting for a big number: a quick plucked chord rising to a bell."""
    n = int(sec * SR)
    out = np.zeros(n, dtype=np.float32)
    for k, fr in enumerate((392.0, 493.88, 587.33, 783.99)):  # G major, plucked upwards
        p = pluck(fr, sec=0.6, bright=0.6)
        s = int(k * 0.045 * SR)
        e = min(n, s + len(p))
        out[s:e] += p[:e - s] * 0.3
    t = np.arange(n, dtype=np.float32) / SR
    bell = np.sin(2 * np.pi * 1567.98 * t) * np.exp(-t * 6) * (t > 0.18)
    out += bell.astype(np.float32) * 0.18
    return out / (np.abs(out).max() + 1e-9) * 0.5


def sfx_track(events, duration, path, work=None):
    """events = [(time, kind)] with kind one of the clips below. Writes a mono wav for the whole video.
    A riser is placed so that it ENDS at the given time."""
    clips = {"whoosh": make_whoosh(), "pop": make_pop(), "ding": make_ding(), "boom": make_boom(),
             "riser": make_riser(), "boing": make_boing(), "slide_down": make_slide_down(), "zip": make_zip(),
             "wobble": make_wobble(), "deflate": make_deflate(), "step": make_step(), "kaching": make_kaching(),
             "sparkle": make_sparkle(), "crackle": make_crackle(), "murmur": make_murmur(),
             "confetti": make_confetti(), "puff": make_whoosh(1.0) * 0.5, "sting": make_sting(),
             "swish": make_swish(), "tick": make_tick()}
    buf = np.zeros(int((duration + 1) * SR), dtype=np.float32)
    for t, kind in events:
        clip = clips.get(kind)
        if clip is None:
            continue
        if kind == "riser":
            t = t - len(clip) / SR
        s = max(0, int(t * SR))
        e = min(len(buf), s + len(clip))
        buf[s:e] += clip[:e - s]
    write_wav(path, buf)


# ---------------------------------------------------------------- music bed
def _chord(freqs, sec):
    n = int(sec * SR)
    t = np.arange(n, dtype=np.float32) / SR
    sig = np.zeros(n, dtype=np.float32)
    for f in freqs:
        for det in (1.0, 1.0035):
            sig += np.sin(2 * np.pi * f * det * t + random.random() * 6.28).astype(np.float32)
    sig *= 1 + 0.25 * np.sin(2 * np.pi * 0.12 * t)  # slow movement
    return sig / len(freqs) / 2


def make_bed(path, seconds, mood="neutral"):
    """Soft ambient pad that NEVER fades to silence: chords overlap with long crossfades.
    (The old version faded every chord to zero, which sounded like the audio cutting out.)
    mood: 'dark' (collapse stories), 'uplift' (rise/comeback) or 'neutral'."""
    minor = [1, 6 / 5, 3 / 2, 2]
    major = [1, 5 / 4, 3 / 2, 2]
    if mood == "dark":
        root = random.choice([87.31, 92.5, 98.0])
        prog = random.choice([[1, 6 / 5, 4 / 3, 6 / 5], [1, 8 / 5, 4 / 3, 15 / 16 * 2 / 2]])
        major = minor
    elif mood == "uplift":
        root = random.choice([110.0, 123.47, 130.81])
        prog = random.choice([[1, 3 / 2, 5 / 3, 4 / 3], [1, 4 / 3, 3 / 2, 4 / 3]])
        minor = major
    else:
        root = random.choice([98.0, 110.0, 123.47, 87.31, 103.83, 116.54])
        prog = random.choice([[1, 8 / 5, 6 / 5, 9 / 5], [1, 4 / 3, 8 / 5, 3 / 2], [1, 6 / 5, 4 / 3, 3 / 2]])
    step, xf = 10.0, 4.0
    total = int((seconds + 2) * SR)
    out = np.zeros(total, dtype=np.float32)
    i, pos = 0, 0
    while pos < total:
        mult = prog[i % len(prog)]
        shape = minor if i % len(prog) == 0 else major
        freqs = [root * mult * r for r in shape] + [root * mult / 2]
        c = _chord(freqs, step + xf)
        n = len(c)
        env = np.ones(n, dtype=np.float32)
        k = int(xf * SR)
        env[:k] = np.sin(np.linspace(0, np.pi / 2, k)) ** 2
        env[-k:] = np.cos(np.linspace(0, np.pi / 2, k)) ** 2
        if i == 0:
            env[:k] = np.linspace(0, 1, k)
        e = min(total, pos + n)
        out[pos:e] += (c * env)[:e - pos]
        pos += int(step * SR)
        i += 1
    out = np.convolve(out, np.ones(12) / 12, mode="same")  # warm it up a little
    out = out / (np.abs(out).max() + 1e-9) * 0.5
    write_wav(path, np.stack([out, np.roll(out, 300)], axis=1))


# ---------------------------------------------------------------- quirky pizzicato score (made in code)
# Plucked strings (Karplus-Strong), a walking bass and soft percussion: the playful 'documentary comedy' sound of
# animated story channels. Made from scratch every time, so it can never get a copyright claim.
_PLUCKS = {}


def pluck(freq, sec=0.45, bright=0.5, decay=0.996):
    """A plucked string: a noise burst in a delay line that averages itself (Karplus-Strong), period by period."""
    key = (round(freq, 2), sec, bright, decay)
    if key in _PLUCKS:
        return _PLUCKS[key]
    n_per = max(2, int(SR / freq))
    periods = int(sec * SR / n_per) + 1
    rng = np.random.default_rng(int(freq * 100))
    buf = rng.uniform(-1, 1, n_per).astype(np.float32)
    buf = buf * bright + np.convolve(buf, np.ones(3) / 3, mode="same") * (1 - bright)
    out = np.empty(periods * n_per, dtype=np.float32)
    for k in range(periods):
        out[k * n_per:(k + 1) * n_per] = buf
        buf = decay * 0.5 * (buf + np.roll(buf, 1))
    out = out[:int(sec * SR)]
    out *= np.minimum(1.0, np.linspace(1.6, 0.0, len(out)) ** 1.5)  # stop before it rings into the next note
    out /= np.abs(out).max() + 1e-9
    _PLUCKS[key] = out
    return out


def _tick(sec=0.05, f=5200.0):
    n = int(sec * SR)
    t = np.arange(n, dtype=np.float32) / SR
    hiss = np.diff(np.random.randn(n + 1)).astype(np.float32)  # bright noise
    return (hiss * np.exp(-t * 90) * 0.25 + np.sin(2 * np.pi * f * t) * np.exp(-t * 160) * 0.1).astype(np.float32)


def _place(buf, clip, t, gain):
    s = int(t * SR)
    if s >= len(buf):
        return
    e = min(len(buf), s + len(clip))
    buf[s:e] += clip[:e - s] * gain


SCORES = {  # mood -> tempo, scale steps of the chord roots, chord shape, melody density
    "neutral": {"bpm": (100, 112), "prog": [[0, 9, 5, 7], [0, 5, 9, 7], [0, 7, 9, 5]], "minor": False, "busy": 0.75},
    "uplift": {"bpm": (108, 120), "prog": [[0, 5, 7, 5], [0, 7, 9, 5], [5, 7, 0, 0]], "minor": False, "busy": 0.85},
    "dark": {"bpm": (88, 98), "prog": [[0, 8, 3, 10], [0, 5, 8, 7], [0, 10, 8, 7]], "minor": True, "busy": 0.55},
}


def make_score(path, seconds, mood="neutral", seed=None):
    """Writes a stereo wav of `seconds` of playful pizzicato music in the mood of the story."""
    rnd = random.Random(seed)
    cfg = SCORES.get(mood, SCORES["neutral"])
    bpm = rnd.uniform(*cfg["bpm"])
    beat = 60.0 / bpm
    root = rnd.choice([196.0, 220.0, 233.08, 246.94, 261.63])  # G3..C4
    prog = rnd.choice(cfg["prog"])
    third = 3 if cfg["minor"] else 4
    total = int((seconds + 2) * SR)
    left = np.zeros(total, dtype=np.float32)
    right = np.zeros(total, dtype=np.float32)
    patterns = [[0, 2, 1, 2, 0, 2, 1, 3], [0, 1, 2, 3, 2, 1, 0, 1], [0, 2, 3, 2, 1, 2, 0, None],
                [0, None, 2, 1, None, 2, 3, 2]]
    bar_len = 4 * beat
    n_bars = int(seconds / bar_len) + 2
    pat = rnd.choice(patterns)
    for bar in range(n_bars):
        t0 = bar * bar_len
        step = prog[bar % len(prog)]
        base = root * 2 ** (step / 12)
        chord = [base, base * 2 ** (third / 12), base * 2 ** (7 / 12), base * 2]
        if bar % 8 == 4:  # every 8 bars a new arpeggio keeps it from looping obviously
            pat = rnd.choice(patterns)
        rest_bar = bar % 16 == 15  # a breath now and then
        for k, idx in enumerate(pat):  # eighth-note arpeggio, alternating left/right a little
            if idx is None or rest_bar and k > 3 or rnd.random() > cfg["busy"] + 0.2:
                continue
            note = pluck(chord[idx], sec=min(0.5, beat * 0.9), bright=0.55)
            g = 0.32 * (1.0 if k % 2 == 0 else 0.8)
            pan = 0.6 if k % 2 == 0 else 0.4
            _place(left, note, t0 + k * beat / 2, g * (1 - pan) * 2)
            _place(right, note, t0 + k * beat / 2, g * pan * 2)
        for k in (0, 2) if not rest_bar else (0,):  # walking bass on beats 1 and 3, a passing note on 4
            b = pluck(base / 2 if k == 0 else base / 2 * 2 ** (7 / 12), sec=beat * 1.6, bright=0.2, decay=0.998)
            _place(left, b, t0 + k * beat, 0.42)
            _place(right, b, t0 + k * beat, 0.42)
        if rnd.random() < 0.5 and not rest_bar:
            b = pluck(base / 2 * 2 ** (10 / 12 if cfg["minor"] else 11 / 12), sec=beat * 0.8, bright=0.2)
            _place(left, b, t0 + 3.5 * beat, 0.25)
            _place(right, b, t0 + 3.5 * beat, 0.25)
        if mood != "dark" or bar % 2:  # soft shaker on the off-beats
            for k in range(4):
                tk = _tick()
                _place(right if k % 2 else left, tk, t0 + (k + 0.5) * beat, 0.5)
    mix = np.stack([left, right], axis=1)[: int((seconds + 1) * SR)]
    fade = int(1.0 * SR)
    mix[:fade] *= np.linspace(0, 1, fade)[:, None]
    mix /= np.abs(mix).max() + 1e-9
    write_wav(path, mix * 0.6)


def mood_for(angle):
    a = (angle or "").upper()
    if any(k in a for k in ("COLLAPSE", "MISTAKE", "RIVALRY")):
        return "dark"
    if any(k in a for k in ("RISE", "COMEBACK", "FUTURE", "NUMBERS")):
        return "uplift"
    return "neutral"


def music_input(work, seconds, mood="neutral"):
    tracks = sorted(glob.glob(os.path.join(ROOT, "music", "*.mp3")))
    if tracks:
        t = random.choice(tracks)
        print("Music: custom track", os.path.basename(t))
        return t
    bed = os.path.join(work, "bed.wav")
    try:
        make_score(bed, seconds, mood)
        print("Music: pizzicato score,", mood)
    except Exception as e:  # noqa: BLE001  (the old pad is the backup)
        print("score failed, ambient pad instead:", e)
        make_bed(bed, seconds, mood)
    return bed


_WEAK_END = {"the", "a", "an", "of", "to", "in", "on", "at", "for", "and", "or", "but", "with", "by", "from", "its",
             "his", "her", "their", "our", "my", "your", "this", "that", "these", "those", "is", "was", "were", "be",
             "as", "into", "than", "who", "which", "very", "so", "not", "no", "$"}


def _norm_tok(t):
    return re.sub(r"[^a-z0-9]", "", str(t).lower())


def punctuate(words, text):
    """The voice service returns words without punctuation; the captions need it to end a chunk at a full stop
    ('REVENUE IN OCTOBER 2000' crossed a sentence). Lines the timed words up with the script (difflib) and gives
    every matched word its written form. Unmatched words stay as they were; timings never change."""
    # '$30,000—enough' is one written token but two spoken words: split at dashes, the dash ends a clause
    toks = re.sub(r"\s*[—–]\s*", "— ", str(text or "")).split()
    if not words or not toks:
        return words
    if len(toks) == len(words):
        return [(t, w[1], w[2]) for t, w in zip(toks, words)]
    import difflib
    a = [_norm_tok(w[0]) for w in words]
    b = [_norm_tok(t) for t in toks]
    out = list(words)
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            w = words[blk.a + k]
            out[blk.a + k] = (toks[blk.b + k], w[1], w[2])
    return out


def caption_chunks(words, max_words=3):
    """Groups timed words into caption chunks that read like phrases: a chunk ends at a full stop, a comma,
    a pause in the voice or max_words - but never on a small word like 'the' or 'of' (it moves to the next)."""
    chunks, cur = [], []
    for k, w in enumerate(words):
        cur.append(w)
        text = str(w[0]).rstrip()
        nxt = words[k + 1] if k + 1 < len(words) else None
        sentence_end = text.endswith((".", "?", "!"))
        clause_end = text.endswith((",", ";", ":", "—")) and len(cur) >= 2
        pause = nxt is not None and nxt[1] - w[2] > 0.35 and len(cur) >= 2
        full = len(cur) >= max_words
        weak = text.lower().strip(",.;:!?\"'") in _WEAK_END and len(cur) < max_words + 1
        if sentence_end or ((clause_end or pause or full) and not weak):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks


def steady_chunks(words, max_words=2, wide=17, need=0.24):
    """caption_chunks, but no group only flashes by: 'of the' was gone after a quarter of a second (30 Dec 2026: a third of all groups in the
    M&M's Short). A group too quick to be read takes the next words in, or joins the group before it, as long as the line stays short."""
    chunks = [list(c) for c in caption_chunks(words, max_words)]

    def shown(i):
        return (chunks[i + 1][0][1] if i + 1 < len(chunks) else chunks[i][-1][2] + 0.2) - chunks[i][0][1]

    def fits(a, b):
        return not str(a[-1][0]).rstrip().endswith((".", "?", "!")) and len(" ".join(str(w[0]) for w in a + b)) <= wide

    i = 0
    while i < len(chunks):
        if shown(i) < need * len(chunks[i]):
            if i + 1 < len(chunks) and fits(chunks[i], chunks[i + 1]):
                chunks[i:i + 2] = [chunks[i] + chunks[i + 1]]
                continue
            if i and fits(chunks[i - 1], chunks[i]):
                chunks[i - 1:i + 1] = [chunks[i - 1] + chunks[i]]
        i += 1
    return chunks


REVEAL_PRIORITY = {"counter": 0, "versus": 1, "line": 2, "bar": 3, "donut": 4}


def reveal_times(charts, max_n=3, gap=60.0):
    """The biggest number reveals of a video get the 'drop the music, then sting' treatment; a sting on
    every chart stops meaning anything. charts: [(start_seconds, chart_type)]. Prefers one-number counters,
    keeps reveals at least `gap` seconds apart, returns sorted reveal times (chart start + 0.35 s)."""
    picked = []
    for start, kind in sorted(charts, key=lambda c: (REVEAL_PRIORITY.get(str(c[1]), 5), c[0])):
        if len(picked) < max_n and all(abs(start - p) >= gap for p in picked):
            picked.append(start)
    return sorted(round(p + 0.35, 3) for p in picked)


def dip_expr(reveals, lead=0.6, depth=0.75):
    """ffmpeg volume expression: the music ducks for `lead` seconds before each reveal (short ramps, no
    clicks) and comes back on the reveal, so the sting lands in a moment of near-silence."""
    terms = []
    for r in reveals:
        a, b = r - lead, r + 0.05
        terms.append(f"between(t,{a:.3f},{b:.3f})*min(1,(t-{a:.3f})/0.12)*min(1,({b:.3f}-t)/0.08)")
    if not terms:
        return ""
    return f"volume='1-{depth}*min(1,{'+'.join(terms)})':eval=frame"


# narrator 'radio' chain: rumble cut, less mud, more presence, tamed S sounds, gentle 3:1 compression -
# the voice sounds close and stays at one level, so no word gets lost under the music on a phone speaker
VOICE_CHAIN = ("highpass=f=80,equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3200:t=q:w=1.2:g=2.5,deesser=i=0.35,"
               "acompressor=threshold=0.125:ratio=3:attack=8:release=120:makeup=1.5")


def final_audio_filter(total, sfx=True, voice_lufs=-14, loop=False, reveals=(), music_gap=None):
    """Inputs: 1=voice, 2=music, 3=sfx. Music dips gently under the voice (no pumping).
    Both formats are mixed to -14 LUFS, YouTube's playback level (quieter uploads are not turned up).
    music_gap: how many LU the music bed sits under the voice before ducking - 16 for Shorts (energy),
    19 for long videos (business narration is easier to follow with the music further back).
    loop=True (Shorts): no fade in or out, so the replay runs on without a seam.
    reveals: times of the big number reveals; the music drops just before each one."""
    fade_in, fade_out = (0.03, 0.06) if loop else (2.0, 2.5)
    gap = music_gap if music_gap is not None else (16 if loop else 19)
    dip = dip_expr(reveals)
    # 18 Dec 2026: loudnorm looks 3 s ahead, so it holds back the LAST ~3 s until the voice ends - and ffmpeg
    # stopped at the video's -t first: every Short lost its final line (52.8 s picture, 49.9 s sound) and every
    # long video its last 2.9 s. The voice and effects get 5 s of silence after them, and the mix is trimmed
    # back to the exact length at the end.
    fc = (f"[1:a]apad=pad_dur=5,{VOICE_CHAIN},loudnorm=I={voice_lufs}:TP=-1.5:LRA=11,asplit=2[vo][sc];"
          f"[2:a]loudnorm=I={voice_lufs - gap}:TP=-3:LRA=7,afade=t=in:d={fade_in}{',' + dip if dip else ''}[bed];"
          "[bed][sc]sidechaincompress=threshold=0.05:ratio=3:attack=40:release=1500[duck];")
    if sfx:
        fc += ("[3:a]apad=pad_dur=5,volume=0.5[fx];"
               "[vo][duck][fx]amix=inputs=3:duration=first:normalize=0,")
    else:
        fc += "[vo][duck]amix=inputs=2:duration=first:normalize=0,"
    fc += (f"alimiter=limit=0.95,afade=t=out:st={max(0.0, total - fade_out):.2f}:d={fade_out},"
           f"atrim=end={total:.3f},asetpts=PTS-STARTPTS[a]")
    return fc
