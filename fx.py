"""Shared effects: fonts, stat pop-ups, sound effects, music bed."""
import array
import glob
import os
import random
import re
import subprocess
import wave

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


def subtitles_filter(ass_name="captions.ass"):
    if os.path.isdir(FONT_DIR):
        return f"subtitles={ass_name}:fontsdir={FONT_DIR}"
    return f"subtitles={ass_name}"


def ass_safe(t):
    return re.sub(r"[{}\\]", "", t)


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
        money = "$" in clean or nxt in WORD_NUM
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


def stat_style(play_x, play_y, size):
    font = big_font_name()
    return (f"Style: Stat,{font},{size},&H0000D7FF,&H000000FF,&H00000000,&H96000000,"
            f"{big_bold()},0,0,0,100,100,1,0,1,{max(4, size // 14)},{max(2, size // 30)},8,40,40,{int(play_y * 0.12)},1")


def stat_events(stats, dur=1.9):
    out = []
    for t, label in stats:
        anim = "{\\fad(120,250)\\fscx60\\fscy60\\t(0,160,\\fscx112\\fscy112)\\t(160,320,\\fscx100\\fscy100)}"
        out.append((t, t + dur, anim + ass_safe(label)))
    return out


# ---------------------------------------------------------------- sound effects
def _read_mono(path):
    with wave.open(path, "rb") as w:
        data = array.array("h", w.readframes(w.getnframes()))
    return data


def make_sfx(work):
    whoosh = os.path.join(work, "whoosh.wav")
    pop = os.path.join(work, "pop.wav")
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"anoisesrc=color=pink:duration=0.7:sample_rate={SR}:amplitude=0.6",
         "-af", "highpass=f=300,lowpass=f=5000,afade=t=in:d=0.35:curve=exp,afade=t=out:st=0.35:d=0.35,volume=0.9",
         "-ac", "1", "-c:a", "pcm_s16le", whoosh])
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=1200:duration=0.09:sample_rate={SR}",
         "-f", "lavfi", "-i", f"sine=frequency=600:duration=0.09:sample_rate={SR}",
         "-filter_complex", "[0][1]amix=2:normalize=0,afade=t=out:d=0.09,volume=0.5",
         "-ac", "1", "-c:a", "pcm_s16le", pop])
    return whoosh, pop


def sfx_track(events, duration, path, work):
    """events = [(time, 'whoosh'|'pop')]. Writes a mono wav of the full duration."""
    whoosh, pop = make_sfx(work)
    clips = {"whoosh": _read_mono(whoosh), "pop": _read_mono(pop)}
    total = int(duration * SR) + SR
    buf = array.array("h", bytes(2 * total))
    for t, kind in events:
        clip = clips[kind]
        start = max(0, int(t * SR))
        for k, v in enumerate(clip):
            j = start + k
            if j >= total:
                break
            s = buf[j] + v
            buf[j] = 32767 if s > 32767 else (-32768 if s < -32768 else s)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(buf.tobytes())


# ---------------------------------------------------------------- music bed
def make_bed(path, work, seconds=24):
    """Soft ambient pad generated with ffmpeg (no downloads, no copyright issues)."""
    root = random.choice([98.0, 110.0, 123.47, 87.31, 103.83])
    chords = [(1, [1, 6 / 5, 3 / 2]), (8 / 5, [1, 5 / 4, 3 / 2]), (6 / 5, [1, 5 / 4, 3 / 2]),
              (9 / 5, [1, 5 / 4, 3 / 2])]
    random.shuffle(chords)
    files = []
    for i, (mult, ratios) in enumerate(chords):
        cmd = ["ffmpeg", "-y"]
        n = 0
        for r in ratios:
            for det in (1.0, 1.004):
                f = root * mult * r * det
                cmd += ["-f", "lavfi", "-i", f"sine=frequency={f:.2f}:duration={seconds}:sample_rate={SR}"]
                n += 1
        cmd += ["-f", "lavfi", "-i", f"sine=frequency={root * mult / 2:.2f}:duration={seconds}:sample_rate={SR}"]
        n += 1
        ins = "".join(f"[{k}:a]" for k in range(n))
        fc = (f"{ins}amix=inputs={n}:normalize=0,volume=0.5,lowpass=f=1100,tremolo=f=0.15:d=0.35,"
              f"aecho=0.8:0.6:700:0.3,afade=t=in:d=4,afade=t=out:st={seconds - 4}:d=4")
        out = os.path.join(work, f"chord_{i}.wav")
        run(cmd + ["-filter_complex", fc, "-ac", "2", out])
        files.append(out)
    lst = os.path.join(work, "chords.txt")
    with open(lst, "w") as fh:
        fh.write("".join(f"file '{p}'\n" for p in files))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", str(path)])


def music_input(work):
    tracks = sorted(glob.glob(os.path.join(ROOT, "music", "*.mp3")))
    if tracks:
        t = random.choice(tracks)
        print("Music: custom track", os.path.basename(t))
        return t
    bed = os.path.join(work, "bed.wav")
    make_bed(bed, work)
    print("Music: generated ambient pad")
    return bed


def final_audio_filter(total, sfx=True):
    """Inputs: 1=voice, 2=music, 3=sfx. Returns filter_complex audio part ending in [a]."""
    fc = ("[1:a]loudnorm=I=-16:TP=-1.5:LRA=11,asplit=2[vo][sc];"
          "[2:a]loudnorm=I=-32:TP=-3:LRA=7,afade=t=in:d=2[bed];"
          "[bed][sc]sidechaincompress=threshold=0.02:ratio=6:attack=15:release=600[duck];")
    if sfx:
        fc += ("[3:a]volume=0.55[fx];"
               "[vo][duck][fx]amix=inputs=3:duration=first:normalize=0,")
    else:
        fc += "[vo][duck]amix=inputs=2:duration=first:normalize=0,"
    fc += f"alimiter=limit=0.95,afade=t=out:st={max(0.0, total - 2.5):.2f}:d=2.5[a]"
    return fc
