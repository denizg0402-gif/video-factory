"""Runs inside ~/voicebox (voicebox.py starts it): speaks every scene, listens to it, speaks it again when words are missing."""
import json
import os
import sys
import time
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
from voicebox import compare  # noqa: E402

MOOD = {"excited": 0.70, "amazed": 0.70, "shocked": 0.75, "happy": 0.60, "smug": 0.55, "angry": 0.70, "worried": 0.55, "sad": 0.45, "thinking": 0.50}
PACE = {"excited": 0.05, "amazed": 0.03, "shocked": 0.04, "happy": 0.02, "angry": 0.03, "worried": -0.02, "sad": -0.06, "thinking": -0.03}      # Kokoro knows no feelings, but a feeling has a speed
GOOD, LAST = 0.06, 0.14       # share of wrong words: up to GOOD it is taken at once, up to LAST after three tries
RATE = 44100


def speakable(text):
    """Things these programs read in their own strange way."""
    return " ".join(str(text).replace("3M", "three M").replace("&", "and").replace("\u2019", "'").split())


HERE = os.path.dirname(os.path.abspath(__file__))
# the channel's two narrators (owner, 30 Dec 2026: a woman on the picture speaks with a woman's voice). The man's voice is in our package,
# the woman's lies beside this file: nothing is fetched from outside.
VOICES = {"male": "am_michael", "female": os.path.join(HERE, "toy", "voices", "af_heart.pt")}


def speaker(name, pace=1.0, who="male", voice=None):
    if name == "kokoro":
        from kokoro import KPipeline
        pipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
        voice = voice or VOICES[who]

        def say(text, mood, seed):
            parts = [r.audio.numpy() for r in pipe(text, voice=voice, speed=(1.06 + PACE.get(mood, 0.0) + 0.02 * (seed % 10)) * pace)]
            return np.concatenate(parts), 24000
        return say
    import torch
    from chatterbox.tts import ChatterboxTTS
    torch.set_num_threads(os.cpu_count() or 4)
    model = ChatterboxTTS.from_pretrained(device="cpu")

    def say(text, mood, seed):
        torch.manual_seed(1000 + seed)
        a = model.generate(text, exaggeration=MOOD.get(mood, 0.5), cfg_weight=0.4, temperature=0.7 if seed % 3 < 2 else 0.6)
        return a.squeeze(0).cpu().numpy(), model.sr
    return say


def clean(a, rate):
    """Edges cut, always the same loudness, 44.1 kHz."""
    a = np.asarray(a, np.float32)
    loud = np.flatnonzero(np.abs(a) > 0.012 * max(0.3, float(np.abs(a).max())))
    if not len(loud):
        return np.zeros(0, np.float32)
    a = a[max(0, loud[0] - int(0.03 * rate)):loud[-1] + int(0.09 * rate)]
    a = a / max(0.02, float(np.sqrt(np.mean(a * a)))) * 0.10
    n = int(len(a) * RATE / rate)
    a = np.interp(np.arange(n) * rate / RATE, np.arange(len(a)), a).astype(np.float32)
    k = min(n // 2, int(0.008 * RATE))
    a[:k] *= np.linspace(0, 1, k)
    a[-k:] *= np.linspace(1, 0, k)
    return np.clip(a, -0.98, 0.98)


def main():
    with open(sys.argv[1], encoding="utf-8") as fh:
        job = json.load(fh)
    t0 = time.time()
    say = speaker(job["engine"], float(job.get("pace") or 1.0), job.get("who") or "male", job.get("voice"))
    from faster_whisper import WhisperModel
    ears = WhisperModel("small.en", device="cpu", compute_type="int8")
    print(f"VOICE ready after {time.time() - t0:.0f} s", flush=True)
    done = []
    for k, text in enumerate(job["texts"]):
        mood = (job.get("moods") or [])[k:k + 1] or [""]
        best, shares = None, []
        for turn in range(4):
            t1 = time.time()
            a = clean(*say(speakable(text), mood[0], 10 * k + turn))
            sec = len(a) / RATE
            if sec < 0.12 * len(text.split()) or sec > 1.1 * len(text.split()) + 2:        # nobody speaks like that
                print(f"VOICE scene {k} try {turn}: {sec:.1f} s for {len(text.split())} words", flush=True)
                continue
            low = np.interp(np.arange(int(sec * 16000)) * RATE / 16000, np.arange(len(a)), a).astype(np.float32)
            found, _ = ears.transcribe(low, word_timestamps=True, beam_size=5, condition_on_previous_text=False)
            heard = [(w.word.strip(), w.start, w.end) for s in found for w in (s.words or [])]
            wrong, words = compare(text, heard)
            print(f"VOICE scene {k} try {turn}: {sec:.1f} s, {100 * wrong:.0f} % wrong, {time.time() - t1:.0f} s" + (" | heard: " + " ".join(h[0] for h in heard)[:220] if wrong else ""), flush=True)
            shares.append(wrong)
            same = best is not None and abs(best[0] - wrong) < 1e-6 and wrong <= LAST          # (always the same: the listener writes it differently)
            if best is None or wrong < best[0]:
                best = (wrong, words, a, sec)
            if wrong <= GOOD or same:
                break
        # four times the same 'mistakes' are the listener's spelling (a name, a number), not the narrator's tongue
        steady = len(shares) == 4 and max(shares) - min(shares) <= 0.05 and max(shares) <= 0.30
        if best is None or (best[0] > LAST and not steady):
            print(f"VOICE scene {k} never right: {text[:80]}", flush=True)
            return 1
        path = os.path.join(job["out"], f"{job['prefix']}{k}.wav")
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes((best[2] * 32767).astype("<i2").tobytes())
        done.append({"words": best[1], "sec": best[3], "wav": path, "wrong": best[0]})
    with open(os.path.join(job["out"], f"{job['prefix']}done.json"), "w", encoding="utf-8") as fh:
        json.dump(done, fh)
    print(f"VOICE done: {sum(x['sec'] for x in done):.0f} s of sound in {time.time() - t0:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
