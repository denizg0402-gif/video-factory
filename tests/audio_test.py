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
# pop-up numbers: a month goes with its year; bare years leave room for money and counts
ws = [("In", 3.5, 3.7), ("March", 3.7, 4.1), ("2020", 4.1, 4.6), ("bookings", 4.6, 5.0), ("fell", 5.0, 5.3),
      ("By", 9.0, 9.2), ("2021", 9.2, 9.7), ("it", 9.7, 9.8), ("raised", 9.8, 10.2),
      ("80", 15.0, 15.3), ("percent", 15.3, 15.8), ("$2", 21.0, 21.3), ("billion", 21.3, 21.8)]
st = fx.find_stats(ws, min_gap=5.0, start_after=3.0)
labels = [lab for _t, lab in st]
check("month goes with its year", "MARCH 2020" in labels and abs(st[0][0] - 3.7) < 1e-6)
check("money and percent always shown", "80 PERCENT" in labels and "$2 BILLION" in labels)
check("a bare year too close to another pop-up is skipped", "2021" not in labels)

sys.exit(1 if FAILS else 0)
