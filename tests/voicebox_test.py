"""Our own voices: the listener's comparison, the clock for the captions, shorter pauses, and that a broken voice never stops a video."""
import json
import os
import sys
import tempfile
import types
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.modules.setdefault("edge_tts", types.ModuleType("edge_tts"))
import fx  # noqa: E402
import main  # noqa: E402
import voicebox as v  # noqa: E402

FAILS = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -> {str(info)[:400]}"))
    if not cond:
        FAILS.append(name)


def heard(text, t=0.3):
    return [(w, k * t, k * t + 0.25) for k, w in enumerate(text.split())]


wrong, words = v.compare("Then Jobs borrowed 15,000 dollars. Twelve days later, Wozniak stayed.", heard("Then Jobs borrowed $15,000 12 days later Wosniak stayed"))
check("numbers, money and a name written differently are the same words", wrong < 0.05, wrong)
check("every word of the script gets a time, in order", [w[0] for w in words] == "Then Jobs borrowed 15,000 dollars. Twelve days later, Wozniak stayed.".split() and all(a[2] <= b[1] + 1e-6 for a, b in zip(words, words[1:])), words)
check("a number in two pieces is one number", v.compare("He borrowed 15,000 dollars.", [("He", 0, .2), ("borrowed", .2, .5), ("$15", .5, .8), (",000.", .8, 1.2)])[0] == 0.0)
check("a skipped sentence is noticed", v.compare("He sold it. Nobody wanted the company anymore.", heard("He sold it"))[0] > 0.4)
check("a wrong number is noticed", v.compare("It cost 700,000 dollars.", heard("It cost $70,000"))[0] > 0.2)
check("invented words are noticed", v.compare("He sold it for one dollar.", heard("He sold it for one dollar uh uh thank you for watching"))[0] > 0.5)
check("silence is noticed", v.compare("He sold it.", [])[0] == 1.0)

os.chdir(tempfile.mkdtemp())
RATE = 44100
tone = (np.sin(np.arange(RATE) * 0.06) * 9000).astype("<i2")
sound = np.concatenate([tone, np.zeros(int(0.9 * RATE), "<i2"), tone, np.zeros(int(0.2 * RATE), "<i2"), tone])
with wave.open("a.wav", "wb") as w:
    w.setnchannels(1), w.setsampwidth(2), w.setframerate(RATE)
    w.writeframes(sound.tobytes())
out = fx.tighten("a.wav", [("one", 0.0, 1.0), ("two", 1.9, 2.9), ("three", 3.1, 4.1)], 0.34)
check("a long pause is shortened, a short one stays, the words move along", abs(fx.wav_duration("a.wav") - 3.54) < 0.03 and abs(out[1][1] - 1.34) < 0.03 and abs(out[2][1] - 2.54) < 0.03 and out[0][1] == 0.0, (fx.wav_duration("a.wav"), out))

main.WORK = __import__("pathlib").Path("work")
main.WORK.mkdir()
calls, whos = [], []


def fake_read(name, texts, moods=(), out="work", prefix="", minutes=None, pace=1.0, who="male", voice=None):
    calls.append(name)
    whos.append(who)
    if name == os.environ.get("BROKEN"):
        return None
    res = []
    for k, t in enumerate(texts):
        p = os.path.join("work", f"{prefix}{k}.wav")
        with wave.open(p, "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(RATE)
            w.writeframes(tone.tobytes())
        res.append(([(x, 0.1 * j, 0.1 * j + 0.1) for j, x in enumerate(t.split())], 1.0, p))
    return res


_real_read, v.read = v.read, fake_read
os.environ["VOICE_ENGINE"] = "kokoro"
got = main.voice_all(["one two", "three four"], "x", "t_", moods=["happy", "sad"])
check("the chosen own voice reads everything", calls == ["kokoro"] and len(got) == 2 and got[0][0][1][0] == "two" and got[0][2].exists() and got[0][1] >= 1.0, (calls, got))
main.PIPER["gender"] = "female"
main.voice_all(["one two", "three four"], "x", "t_")
main.PIPER["gender"] = "male"
check("the voice belongs to the person on the picture", whos == ["male", "female"], whos)
_keep = v.read
v.read = _real_read
check("a man's voice never stands in for a woman", v.read("chatterbox", ["one"], who="female") is None)
v.read = _keep
_paces = []
v.read = lambda *x, **k: _paces.append(k.get("pace", 1.0)) or fake_read(*x, **k)
main.voice_all(["one two", "three four"], "x", "t_", most=1.95)
main.voice_all(["one two", "three four"], "x", "t_", most=42)
v.read = fake_read
check("only a Short that is too long is read again, a little faster", len(_paces) == 3 and _paces[0] == 1.0 and 1.0 < _paces[1] <= 1.10, _paces)
os.environ["VOICE_ENGINE"] = "edge"
os.environ["BROKEN"] = "kokoro"
calls.clear()
main.VOICE_GAP = 0


async def dead(*a, **k):
    raise RuntimeError("close code 1006")
main.synth, main.time = dead, types.SimpleNamespace(sleep=lambda s: None, time=__import__("time").time)
main.piper_synth = lambda *a: (_ for _ in ()).throw(RuntimeError("no simple voice either"))
try:
    got = main.voice_all(["one two", "three four"], "x", "u_")
except SystemExit as e:
    got = str(e)
check("when the web voice is gone, our own voices take over", calls == ["kokoro", "chatterbox"] and isinstance(got, list) and len(got) == 2, (calls, got))
os.environ.pop("VOICE_ENGINE")
def _heard(s):
    return [(w, 0.3 * k, 0.3 * k + 0.28) for k, w in enumerate(s.split())]


for _said, _written in (("They got twenty thousand dollars from it.", "They got $20 ,000 from it."), ("It burned eight hundred million dollars.", "It burned $800 million."),
                        ("In nineteen ninety-six he left.", "In 1996 he left."), ("It was five point one billion dollars, up eighty-five percent.", "It was $5.1 billion, up 85%."),
                        ("one hundred and five men", "105 men"), ("In two thousand one it closed.", "In 2001, it closed.")):
    check("the same number, written differently: " + _written, v.compare(_said, _heard(_written))[0] == 0)
check("a wrong number is still a mistake", v.compare("It cost fifteen dollars.", _heard("It cost $50."))[0] > 0.3)
with open(os.path.join(ROOT, "voicebox_worker.py"), encoding="utf-8") as fh:
    _src = fh.read()
check("both narrators are our own: his voice in the package, hers beside the program", '"male": "am_michael"' in _src and '"toy", "voices", "af_heart.pt"' in _src
      and 400000 < os.path.getsize(os.path.join(ROOT, "toy", "voices", "af_heart.pt")) < 700000)
check("the setting is read", v.engine() in ("edge",) + v.ENGINES and json.load(open(os.path.join(ROOT, "toy", "settings.json"))).get("voice", "edge") in ("edge",) + v.ENGINES)
print(json.dumps({"failed": FAILS}))
sys.exit(1 if FAILS else 0)
