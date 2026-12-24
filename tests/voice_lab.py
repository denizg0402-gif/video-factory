"""Voice laboratory: one finished Short, read by different voice programs on the free machine. How long does it take, how much memory, and
does a listener (whisper) hear exactly the words of the script?     python tests/voice_lab.py edge|kokoro|chatterbox|nano out/ [story]

Only programs whose license allows videos that earn money: Kokoro (Apache 2.0), Chatterbox (MIT). Not here: Fish Speech (its own
community license), AudioCraft music (weights are non-commercial)."""
import json
import os
import re
import resource
import sys
import time
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import library  # noqa: E402

engine, out = sys.argv[1], sys.argv[2]
story = sys.argv[3] if len(sys.argv) > 3 else "S03_ronald_wayne"
os.makedirs(out, exist_ok=True)
scenes = [s for c in library.load(os.path.join(ROOT, "library", story + ".story"))["chapters"] for s in c["scenes"]]
MOOD = {"excited": 0.70, "amazed": 0.70, "shocked": 0.75, "happy": 0.60, "smug": 0.55, "angry": 0.70, "worried": 0.55, "sad": 0.45, "thinking": 0.50}


def spoken(text):
    """Numbers the way people say them (these programs read '$800' or '1976' in their own way)."""
    return text.replace("3M", "three M")


t0 = time.time()
if engine == "edge":
    import asyncio
    import edge_tts
    import subprocess
    os.environ.setdefault("GATE_MIN_WORDS_SHORT", "20")
    import main
    main.VOICE_RATE["value"] = "+2%"

    def say(k, s):
        async def go():
            rate, pitch = main.delivery(s["emotion"], k, len(scenes))
            await edge_tts.Communicate(s["narration"], "en-US-AndrewNeural", rate=rate, pitch=pitch).save("/tmp/e.mp3")
        for wait in (3, 8, 20, 40, 60, 0):
            try:
                asyncio.run(go())
                break
            except Exception as e:  # noqa: BLE001
                print("edge said no:", str(e)[:90], flush=True)
                time.sleep(wait)
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "/tmp/e.mp3", "-f", "f32le", "-ar", "24000", "-ac", "1", "-"], capture_output=True, check=True).stdout
        return np.frombuffer(raw, np.float32), 24000
elif engine == "kokoro":
    from kokoro import KPipeline
    pipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")

    def say(k, s):
        parts = [r.audio.numpy() for r in pipe(spoken(s["narration"]), voice="am_michael", speed=1.06)]
        return np.concatenate(parts), 24000
else:
    import torch
    torch.set_num_threads(os.cpu_count())
    torch.manual_seed(7)
    if engine == "nano":
        from chatterbox.tts_turbo import ChatterboxTurboTTS
        model = ChatterboxTurboTTS.from_pretrained(device="cpu", nano=True)
    else:
        from chatterbox.tts import ChatterboxTTS
        model = ChatterboxTTS.from_pretrained(device="cpu")

    def say(k, s):
        kw = {} if engine == "nano" else dict(exaggeration=MOOD.get(s["emotion"], 0.5), cfg_weight=0.4, temperature=0.7)
        return model.generate(spoken(s["narration"]), **kw).squeeze(0).cpu().numpy(), model.sr
print(f"LOAD {engine}: {time.time() - t0:.1f}s", flush=True)

t0, parts, rate = time.time(), [], 24000
for k, s in enumerate(scenes):
    t1 = time.time()
    a, rate = say(k, s)
    a = np.asarray(a, np.float32)
    loud = np.flatnonzero(np.abs(a) > 0.006)
    a = a[max(0, loud[0] - 400):loud[-1] + 1200] if len(loud) else a
    a = a / max(0.05, float(np.sqrt(np.mean(a * a)))) * 0.09
    parts += [np.clip(a, -0.98, 0.98), np.zeros(int(rate * 0.22), np.float32)]
    print(f"SCENE {k}: {len(a) / rate:.1f}s of sound in {time.time() - t1:.1f}s", flush=True)
whole = np.concatenate(parts)
took, sec = time.time() - t0, len(whole) / rate
path = os.path.join(out, f"voice_{engine}.wav")
with wave.open(path, "wb") as w:
    w.setnchannels(1), w.setsampwidth(2), w.setframerate(rate)
    w.writeframes((whole * 32767).astype("<i2").tobytes())
print(f"DONE {engine}: {sec:.1f}s of sound in {took:.0f}s ({sec / took:.2f} x real time), memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.1f} GB", flush=True)

# a listener writes down what it hears
from faster_whisper import WhisperModel  # noqa: E402
heard, _ = WhisperModel("small.en", device="cpu", compute_type="int8").transcribe(path, word_timestamps=True, beam_size=5)
words = [w for seg in heard for w in seg.words]


def norm(t):
    t = t.lower().replace("\u2019", "'").replace("$", "")
    return re.findall(r"[a-z0-9']+", t.replace(",", ""))


ref, hyp = norm(" ".join(s["narration"] for s in scenes)), norm(" ".join(w.word for w in words))
d = np.zeros((len(ref) + 1, len(hyp) + 1), int)
d[:, 0], d[0, :] = np.arange(len(ref) + 1), np.arange(len(hyp) + 1)
for i in range(1, len(ref) + 1):
    for j in range(1, len(hyp) + 1):
        d[i, j] = min(d[i - 1, j] + 1, d[i, j - 1] + 1, d[i - 1, j - 1] + (ref[i - 1] != hyp[j - 1]))
print(f"HEARD {engine}: {d[-1, -1]} of {len(ref)} words different ({100 * d[-1, -1] / len(ref):.1f} %)", flush=True)
print("TEXT", " ".join(hyp), flush=True)
json.dump([[w.word.strip(), round(w.start, 2), round(w.end, 2)] for w in words], open(os.path.join(out, f"voice_{engine}.json"), "w"))
