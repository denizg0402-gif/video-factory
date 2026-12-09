"""Shared effects: fonts, stat pop-ups, sound effects, music bed, final audio mix."""
import glob
import os
import random
import re
import subprocess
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

UNITS = {"billion", "million", "trillion", "thousand", "percent", "%", "stores", "shops", "employees",
         "countries", "users", "customers", "cars", "phones", "units", "years", "locations", "restaurants",
         "dollars", "subscribers", "people", "workers", "jobs", "products", "cities", "outlets"}
WORD_NUM = {"billion", "million", "trillion"}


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
CINEMA = "eq=contrast=1.05:saturation=1.06,vignette=PI/6,noise=alls=4:allf=t"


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
        parts = clean.split()  # the voice engine sometimes merges words, e.g. "By 2004"
        first = next(k for k, p in enumerate(parts) if re.search(r"\d", p))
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
        cands.append((score, s, label.upper()))
    picked = []
    for score, s, label in sorted(cands, key=lambda c: (-c[0], c[1])):
        if all(abs(s - p[0]) >= min_gap for p in picked):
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


def sfx_track(events, duration, path, work=None):
    """events = [(time, kind)] with kind one of the clips below. Writes a mono wav for the whole video.
    A riser is placed so that it ENDS at the given time."""
    clips = {"whoosh": make_whoosh(), "pop": make_pop(), "ding": make_ding(), "boom": make_boom(),
             "riser": make_riser(), "boing": make_boing(), "slide_down": make_slide_down(), "zip": make_zip(),
             "wobble": make_wobble(), "deflate": make_deflate(), "step": make_step(), "kaching": make_kaching(),
             "sparkle": make_sparkle(), "crackle": make_crackle(), "murmur": make_murmur(),
             "confetti": make_confetti(), "puff": make_whoosh(1.0) * 0.5}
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
    make_bed(bed, seconds, mood)
    print("Music: generated ambient pad,", mood)
    return bed


def final_audio_filter(total, sfx=True, voice_lufs=-16, loop=False):
    """Inputs: 1=voice, 2=music, 3=sfx. Music dips gently under the voice (no pumping).
    Shorts use -14 LUFS like top story channels; music sits well under the voice.
    loop=True (Shorts): no fade in or out, so the replay runs on without a seam."""
    fade_in, fade_out = (0.03, 0.06) if loop else (2.0, 2.5)
    fc = (f"[1:a]loudnorm=I={voice_lufs}:TP=-1.5:LRA=11,asplit=2[vo][sc];"
          f"[2:a]loudnorm=I={voice_lufs - 12}:TP=-3:LRA=7,afade=t=in:d={fade_in}[bed];"
          "[bed][sc]sidechaincompress=threshold=0.05:ratio=3:attack=40:release=1500[duck];")
    if sfx:
        fc += ("[3:a]volume=0.5[fx];"
               "[vo][duck][fx]amix=inputs=3:duration=first:normalize=0,")
    else:
        fc += "[vo][duck]amix=inputs=2:duration=first:normalize=0,"
    fc += f"alimiter=limit=0.95,afade=t=out:st={max(0.0, total - fade_out):.2f}:d={fade_out}[a]"
    return fc
