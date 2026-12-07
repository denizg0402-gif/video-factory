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
DEJAVU = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"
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


def sfx_track(events, duration, path, work=None):
    """events = [(time, 'whoosh'|'pop'|'ding'|'boom'|'riser')]. Writes a mono wav for the whole video.
    A riser is placed so that it ENDS at the given time."""
    clips = {"whoosh": make_whoosh(), "pop": make_pop(), "ding": make_ding(), "boom": make_boom(),
             "riser": make_riser()}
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


def final_audio_filter(total, sfx=True, voice_lufs=-16):
    """Inputs: 1=voice, 2=music, 3=sfx. Music dips gently under the voice (no pumping).
    Shorts use -14 LUFS like top story channels; music sits well under the voice."""
    fc = (f"[1:a]loudnorm=I={voice_lufs}:TP=-1.5:LRA=11,asplit=2[vo][sc];"
          f"[2:a]loudnorm=I={voice_lufs - 12}:TP=-3:LRA=7,afade=t=in:d=2[bed];"
          "[bed][sc]sidechaincompress=threshold=0.05:ratio=3:attack=40:release=1500[duck];")
    if sfx:
        fc += ("[3:a]volume=0.5[fx];"
               "[vo][duck][fx]amix=inputs=3:duration=first:normalize=0,")
    else:
        fc += "[vo][duck]amix=inputs=2:duration=first:normalize=0,"
    fc += f"alimiter=limit=0.95,afade=t=out:st={max(0.0, total - 2.5):.2f}:d=2.5[a]"
    return fc
