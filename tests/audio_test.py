"""Music and sound effects made in code: right length, never silent, never clipping. Run: python tests/audio_test.py"""
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fx  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


tmp = tempfile.mkdtemp()
for mood in ("neutral", "uplift", "dark", "unknown"):
    p = os.path.join(tmp, f"{mood}.wav")
    fx.make_score(p, 45, mood, seed=1)
    d, sr = fx.read_wav(p)
    rms = [float(np.sqrt((d[i:i + sr * 4] ** 2).mean())) for i in range(sr * 2, len(d) - sr * 4, sr * 4)]
    check(f"{mood}: stereo, 45-47 s", d.shape[1] == 2 and 45 <= len(d) / sr <= 47)
    check(f"{mood}: no clipping", float(np.abs(d).max()) <= 0.61)
    check(f"{mood}: never silent for 4 s (no gaps that sound like the audio cut out)", min(rms) > 0.004)


def score(seed):
    p = os.path.join(tmp, f"s{seed}.wav")
    fx.make_score(p, 20, "neutral", seed=seed)
    return fx.read_wav(p)[0]


a, b = score(5), score(6)
check("every video gets different music", not np.allclose(a[:44100 * 10], b[:44100 * 10]))
p = fx.pluck(220.0)
check("pluck decays to silence", float(np.abs(p[-200:]).max()) < 0.05 and float(np.abs(p[:4000]).max()) > 0.5)
s = fx.make_sting()
check("reveal sting is short and loud enough", 0.8 < len(s) / fx.SR < 1.0 and 0.4 < float(np.abs(s).max()) <= 0.5)
out = os.path.join(tmp, "sfx.wav")
fx.sfx_track([(0.5, "sting"), (1.0, "boing"), (2.0, "unknown-kind")], 3.0, out)
check("sfx track built (unknown kinds ignored)", fx.wav_duration(out) > 3.5)
words, t0 = [], 0.0
for w in "By 2007 the chain had 15,000 stores and $10 billion in sales, then it crashed. Nobody saw it.".split():
    words.append((w, t0, t0 + 0.3))
    t0 += 0.32
chunks = [" ".join(x[0] for x in c) for c in fx.caption_chunks(words, 3)]
check("captions never end on 'the' / 'of' / 'and'", not any(c.split()[-1].lower() in ("the", "of", "and", "in")
                                                            for c in chunks))
check("captions break at commas and full stops", "in sales," in chunks and any(c.endswith("crashed.") for c in chunks))
check("every word captioned once, in order", " ".join(chunks).split() == [w[0] for w in words])
# captions: punctuation from the script, so a chunk never runs across a full stop
tw = [("yet", 2.8, 3.0), ("it", 3.0, 3.1), ("dominates", 3.1, 3.4), ("ad", 3.4, 3.5), ("revenue", 3.5, 3.9),
      ("In", 4.2, 4.3), ("October", 4.3, 4.7), ("2000", 4.7, 5.2), ("Google", 5.3, 5.6), ("launches", 5.6, 6.0)]
txt = "Yet it dominates ad revenue. In October 2000, Google launches AdWords."
pw = fx.punctuate(tw, txt)
check("timed words get the script's punctuation", pw[4][0] == "revenue." and pw[7][0] == "2000," and pw[4][1] == 3.5)
ch2 = fx.caption_chunks(pw, 2)
check("no caption chunk crosses a full stop", not any("revenue." in " ".join(w[0] for w in c[:-1]) for c in ch2)
      and all(len(c) <= 3 for c in ch2))

pd = fx.punctuate([("raise", 1.0, 1.3), ("$30,000", 1.3, 2.0), ("enough", 2.1, 2.4), ("to", 2.4, 2.5),
                   ("buy", 2.5, 2.8)], "They raise $30,000—enough to buy")
_t, _w = 0.0, []
for _x in "Forrest Mars, a candy maker, saw soldiers in Spain eating chocolate in a sugar shell. He got a fifth of the business and it was his.".split():
    _d = 0.09 + 0.045 * len(_x)
    _w.append((_x, _t, _t + _d))
    _t += _d
_quick = lambda cs: sum((cs[i + 1][0][1] if i + 1 < len(cs) else cs[i][-1][2] + 0.2) - cs[i][0][1] < 0.22 * len(cs[i]) for i in range(len(cs)))
_a, _b = fx.caption_chunks(_w, 2), fx.steady_chunks(_w, 2)
check("captions do not flash by", _quick(_b) < _quick(_a) and [w for c in _b for w in c] == _w and all(len(" ".join(x[0] for x in c)) <= 17 or c in _a for c in _b))
check("a dash ends a caption chunk", any(c[-1][0] == "$30,000—" for c in fx.caption_chunks(pd, 2)))
check("a full date pops up as month and year", [x[1] for x in fx.find_stats(
    [("on", 9.0, 9.2), ("August", 9.2, 9.6), ("11, 2008", 9.6, 10.4)], start_after=3)] == ["AUGUST 2008"])

# pop-up numbers: a month goes with its year; bare years leave room for money and counts
ws = [("In", 3.5, 3.7), ("March", 3.7, 4.1), ("2020", 4.1, 4.6), ("bookings", 4.6, 5.0), ("fell", 5.0, 5.3),
      ("By", 9.0, 9.2), ("2021", 9.2, 9.7), ("it", 9.7, 9.8), ("raised", 9.8, 10.2),
      ("80", 15.0, 15.3), ("percent", 15.3, 15.8), ("$2", 21.0, 21.3), ("billion", 21.3, 21.8)]
st = fx.find_stats(ws, min_gap=5.0, start_after=3.0)
labels = [lab for _t, lab in st]
check("month goes with its year", "MARCH 2020" in labels and abs(st[0][0] - 3.7) < 1e-6)
check("money and percent always shown", "80 PERCENT" in labels and "$2 BILLION" in labels)
check("a bare year too close to another pop-up is skipped", "2021" not in labels)

# big reveals: the music drops just before the sting, and only the biggest few get it
rv = fx.reveal_times([(30.0, "bar"), (50.0, "counter"), (200.0, "line"), (230.0, "donut"), (400.0, "versus")],
                     max_n=3, gap=60.0)
check("counters first, reveals spaced apart, at most 3", rv == [50.35, 200.35, 400.35])
check("no charts, no reveals", fx.reveal_times([]) == [] and fx.dip_expr([]) == "")
import subprocess  # noqa: E402
voice = os.path.join(tmp, "v.wav")
music = os.path.join(tmp, "m.wav")
sfxw = os.path.join(tmp, "s.wav")
for path, src in ((voice, "anullsrc=r=44100:cl=mono"), (music, "sine=f=220:r=44100"),
                  (sfxw, "anullsrc=r=44100:cl=stereo")):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", src, "-t", "8", path], check=True)
mixed = os.path.join(tmp, "mix.wav")
fc = fx.final_audio_filter(8.0, reveals=[4.0])
r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", voice, "-i", voice, "-i", music, "-i", sfxw, "-filter_complex", fc, "-map", "[a]",
                    "-ac", "1", "-ar", "8000", "-c:a", "pcm_s16le", mixed], capture_output=True, text=True)
check("mix with a music dip runs in ffmpeg", r.returncode == 0)
if r.returncode == 0:
    m, sr_m = fx.read_wav(mixed)
    m = m[:, 0] if m.ndim > 1 else m

    def rms(a, b):
        seg = m[int(a * sr_m):int(b * sr_m)]
        return float(np.sqrt(np.mean(seg ** 2)) + 1e-9)
    check("music is much quieter just before the reveal", rms(3.6, 3.9) < 0.45 * rms(2.6, 2.9))
    check("music comes back after the reveal", rms(4.4, 4.7) > 0.8 * rms(2.6, 2.9))

# 18 Dec 2026: loudnorm held back the last ~3 s and the encode stopped at the picture's length first: every
# Short lost its final line. The full chain (picture + -t) must keep sound to the very end.
tone = os.path.join(tmp, "tone.wav")
pic = os.path.join(tmp, "pic.mp4")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=440:r=44100", "-t", "12", "-ac", "1",
                tone], check=True)
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=160x120:r=30:d=12", pic],
               check=True)
for loop in (True, False):
    outp = os.path.join(tmp, f"end_{loop}.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", pic, "-i", tone, "-stream_loop", "-1", "-i", music,
                    "-i", sfxw, "-filter_complex", "[0:v]null[v];" + fx.final_audio_filter(12.0, loop=loop),
                    "-map", "[v]", "-map", "[a]", "-t", "12.00", "-c:v", "libx264", "-preset", "ultrafast",
                    "-c:a", "aac", outp], check=True)
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=duration",
                         "-of", "csv=p=0", outp], capture_output=True, text=True).stdout.strip()
    tail = os.path.join(tmp, "tail.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "11.0", "-i", outp, "-t", "0.8", "-vn", "-ac", "1",
                    "-ar", "8000", tail], check=True)
    tw, _ = fx.read_wav(tail)
    tw = tw[:, 0] if tw.ndim > 1 else tw
    check(f"sound lasts to the last second ({'Short' if loop else 'long'})",
          float(pr or 0) > 11.9 and float(np.sqrt(np.mean(tw ** 2))) > 0.01)

sys.exit(1 if FAILS else 0)
