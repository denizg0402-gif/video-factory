"""Ses kutusu - our own voices, made on our own machine (no outside service that can close the door).

The daily voice came from one free web service that nobody promises to keep. Here are two free programs with licenses that allow
videos that earn money: Chatterbox (Resemble AI, MIT) and Kokoro (Apache 2.0). They are installed when they are needed, in their own
corner (~/voicebox), so their old libraries never meet ours. A listener (faster-whisper, MIT) writes down every scene: a scene in which
it does not hear the words of the script is spoken again, and its clock tells the captions when each word is said.

toy/settings.json "voice": "edge" (the web service) | "chatterbox" | "kokoro". Whatever is chosen, the others are the backup.

    python voicebox.py try chatterbox S03_ronald_wayne out/      reads one finished Short (test)
"""
import difflib
import json
import os
import pathlib
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = pathlib.Path(os.environ.get("VOICEBOX_HOME", os.path.expanduser("~/voicebox")))
ENGINES = ("kokoro", "chatterbox")
CHATTERBOX = "git+https://github.com/resemble-ai/chatterbox.git"
CPU = ["--index-url", "https://download.pytorch.org/whl/cpu"]
_dead = set()
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "x x twenty thirty forty fifty sixty seventy eighty ninety".split()
BIG = ((10 ** 12, "trillion"), (10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand"), (100, "hundred"))
NUMBERS = set(ONES) | set(TENS[2:]) | {w for _, w in BIG} | {"point"}
MONEY = {"dollars", "dollar", "percent", "pounds", "pound", "cents", "euros"}


def engine():
    """What toy/settings.json (or VOICE_ENGINE for a test) asks for."""
    want = os.environ.get("VOICE_ENGINE", "")
    if not want:
        try:
            with open(os.path.join(HERE, "toy", "settings.json"), encoding="utf-8") as fh:
                want = json.load(fh).get("voice", "edge")
        except (OSError, ValueError):
            want = "edge"
    return want if want in ENGINES else "edge"


# ---------------------------------------------------------------- what was said, compared with what should be said
def aloud(number):
    """The words of a number as it is said: '20000' -> twenty thousand, '1996' -> nineteen ninety six, '5.1' -> five point one."""
    whole, _, part = str(number).partition(".")
    n = int(whole)

    def say(k):
        if k < 20:
            return [ONES[k]]
        if k < 100:
            return [TENS[k // 10]] + ([ONES[k % 10]] if k % 10 else [])
        size, name = next(x for x in BIG if k >= x[0])
        return say(k // size) + [name] + (say(k % size) if k % size else [])
    if not part and len(whole) == 4 and (1100 <= n < 2000 or 2010 <= n < 2100):      # a year (1500 cars are 'fifteen hundred' as well)
        out = say(n // 100) + (["hundred"] if n % 100 == 0 else (["oh"] if n % 100 < 10 else []) + say(n % 100))
    else:
        out = say(min(n, 10 ** 15 - 1))
    return out + (["point"] + [ONES[int(c)] for c in part] if part else [])


def tokens(text):
    """[(word as it is compared, index of the script word)]: '15,000 dollars.' -> [('fifteen', 0), ('thousand', 0)]. Numbers are compared the
    way they are said: the script writes 'twenty thousand', the listener writes '$20,000' (26 Dec 2026: a perfect voice was thrown away for that)."""
    out = []
    for k, w in enumerate(str(text).split()):
        w = re.sub(r"(?<=\d),(?=\d{3})", "", w.lower().replace("\u2019", "'"))
        for t in re.findall(r"\d+(?:\.\d+)?|[a-z']+", w):
            t = t.strip("'")
            if t[:1].isdigit():
                out += [(x, k) for x in aloud(t)]
            elif t == "and" and out and out[-1][0] in ("hundred", "thousand", "million"):
                continue                        # (one hundred and five)
            elif t and t not in MONEY:
                out.append((t, k))
    return out


def cost(a, b):
    if a == b:
        return 0.0
    if a in NUMBERS or b in NUMBERS:            # fifteen is not fifty
        return 1.0
    return 0.2 if difflib.SequenceMatcher(None, a, b).ratio() >= 0.6 else 1.0      # (a name is written down in many ways)


def compare(script, heard):
    """heard: [(word, start, end)]. Returns (share of wrong words, [(script word, start, end)])."""
    joined = []
    for w, s, e in heard:                       # the listener writes '15' ',000' as two words
        if joined and re.match(r"[,.]\d", w) and re.search(r"\d$", joined[-1][0]):
            joined[-1] = (joined[-1][0] + w, joined[-1][1], e)
        else:
            joined.append((w, s, e))
    heard = joined
    a = tokens(script)
    b = [(t, k) for k, w in enumerate(heard) for t, _ in tokens(w[0])]
    n, m = len(a), len(b)
    d = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        d[i][0] = i
    for j in range(1, m + 1):
        d[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost(a[i - 1][0], b[j - 1][0]))
    at, i, j = {}, n, m
    while i and j:
        if d[i][j] == d[i - 1][j - 1] + cost(a[i - 1][0], b[j - 1][0]):
            w = heard[b[j - 1][1]]
            k = a[i - 1][1]
            at[k] = (min(at[k][0], w[1]), max(at[k][1], w[2])) if k in at else (w[1], w[2])
            i, j = i - 1, j - 1
        elif d[i][j] == d[i - 1][j] + 1:
            i -= 1
        else:
            j -= 1
    words, rows = str(script).split(), []
    end = heard[-1][2] if heard else 0.0
    for k, w in enumerate(words):
        rows.append([w, *at[k]] if k in at else [w, None, None])
    k = 0
    while k < len(rows):                        # words nobody heard stand between their neighbours
        if rows[k][1] is None:
            e = k
            while e < len(rows) and rows[e][1] is None:
                e += 1
            t0, t1 = rows[k - 1][2] if k else 0.0, rows[e][1] if e < len(rows) else end
            step = max(0.0, t1 - t0) / (e - k)
            for q in range(k, e):
                rows[q][1:] = [t0 + step * (q - k), t0 + step * (q - k + 1)]
            k = e
        else:
            k += 1
    last, out = 0.0, []
    for w, s, e in rows:
        s = max(last, float(s))
        e = max(s + 0.02, float(e))
        out.append((w, round(s, 3), round(e, 3)))
        last = s
    return (d[n][m] / n if n else 1.0), out


# ---------------------------------------------------------------- installing and asking
def _python():
    return HOME / "bin" / "python"


def _env():
    e = dict(os.environ, HF_HOME=str(HOME / "hf"), TOKENIZERS_PARALLELISM="false")
    if (HOME / "frozen").exists():
        e["HF_HUB_OFFLINE"] = "1"
    return e


def _frozen():
    """The whole program with its libraries and its voice, exactly as it was tested on 24 Dec 2026, from our own release "models": nothing
    that changes or disappears outside (PyPI, Hugging Face) can stop the voice. False: not there or not fitting, then it is installed anew."""
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if not repo or os.environ.get("NO_FROZEN"):
        return False
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, "-m", "venv", str(HOME)], check=True, capture_output=True, timeout=120)
        lib = HOME / "lib" / f"python{sys.version_info[0]}.{sys.version_info[1]}" / "site-packages"
        url = f"https://github.com/{repo}/releases/download/models/voicebox_kokoro_py{sys.version_info[0]}{sys.version_info[1]}.tar.zst"
        subprocess.run(["bash", "-c", 'set -o pipefail; curl -fsSL --retry 3 "$1" | tar --zstd -xf - -C "$2"', "x", url, str(HOME)], check=True, capture_output=True, timeout=600)
        if not lib.is_dir():
            return False
        (HOME / "frozen").write_text("1")
        subprocess.run([str(_python()), "-c", "import torch, kokoro, faster_whisper"], check=True, capture_output=True, timeout=300, env=_env())
        return True
    except (OSError, subprocess.SubprocessError) as e:
        print("voicebox: our own store does not work:", str(getattr(e, "stderr", b"") or e)[-160:])
        subprocess.run(["rm", "-rf", str(HOME)], check=False)
        return False


def install(name, minutes=14):
    """Puts the program into ~/voicebox. True when it is there."""
    mark = HOME / f"ready_{name}"
    if mark.exists():
        return True
    if name in _dead:
        return False
    t0 = time.time()
    if name == "kokoro" and _frozen():
        mark.write_text("frozen")
        print(f"voicebox: {name} from our own store in {time.time() - t0:.0f} s")
        return True
    try:
        def run(*cmd, sec=600):
            subprocess.run([str(c) for c in cmd], check=True, capture_output=True, text=True, timeout=sec)
        if not _python().exists():
            HOME.mkdir(parents=True, exist_ok=True)
            run(sys.executable, "-m", "venv", HOME)
            run(_python(), "-m", "pip", "install", "-q", "-U", "pip", "wheel", "setuptools<81")
            run(_python(), "-m", "pip", "install", "-q", "torch==2.6.0", "torchaudio==2.6.0", *CPU)
        run(_python(), "-m", "pip", "install", "-q", *([CHATTERBOX] if name == "chatterbox" else ["kokoro==0.9.4", "soundfile"]), "faster-whisper", sec=60 * minutes)
        mark.write_text("ok")
        print(f"voicebox: {name} installed in {time.time() - t0:.0f} s")
        return True
    except (OSError, subprocess.SubprocessError) as e:
        print(f"voicebox: {name} could not be installed:", str(getattr(e, "stderr", "") or e)[-300:])
        _dead.add(name)
        return False


def read(name, texts, moods=(), out="work", prefix="voice_", minutes=None, pace=1.0, who="male", voice=None):
    """All scenes with one voice: [(words, seconds, wav path)] or None. Never a video with two voices, never a man's voice for a woman
    (who): Chatterbox only has one voice, a man's."""
    if who == "female" and name != "kokoro":
        return None
    if not install(name):
        return None
    out = pathlib.Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    job = out / f"{prefix}job.json"
    job.write_text(json.dumps({"engine": name, "texts": list(texts), "moods": list(moods), "out": str(out), "prefix": prefix, "pace": pace, "who": who, "voice": voice}), encoding="utf-8")
    words = sum(len(t.split()) for t in texts)
    limit = 60 * (minutes or max(15, words / 14))       # (measured: 100 words take 3.6 minutes with Chatterbox; twice that is the end)
    try:
        r = subprocess.run([str(_python()), os.path.join(HERE, "voicebox_worker.py"), str(job)], timeout=limit, capture_output=True, text=True, env=_env())
        for line in (r.stdout or "").splitlines():
            if line.startswith("VOICE"):
                print(" ", line[:300])
        done = json.loads((out / f"{prefix}done.json").read_text(encoding="utf-8")) if r.returncode == 0 else None
        if not done or len(done) != len(texts):
            print("voicebox: not finished:", (r.stderr or "")[-300:])
            _dead.add(name)
            return None
        return [([tuple(w) for w in x["words"]], x["sec"], x["wav"]) for x in done]
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print("voicebox:", str(e)[:200])
        _dead.add(name)
        return None


def main():
    import library
    _, name, story, out = sys.argv[1:5]
    scenes = [s for c in library.load(os.path.join(HERE, "library", story + ".story"))["chapters"] for s in c["scenes"]]
    t0 = time.time()
    got = read(name, [s["narration"] for s in scenes], [s["emotion"] for s in scenes], out)
    print("VOICEBOX", name, "ok" if got else "failed", f"{sum(x[1] for x in got or []):.1f} s of sound in {time.time() - t0:.0f} s")
    return 0 if got else 1


if __name__ == "__main__":
    sys.exit(main())
