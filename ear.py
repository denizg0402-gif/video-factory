"""Kulak - measures how a script SOUNDS, without any AI.

The yardstick is the channel's own best writing (library/): how long its sentences are, how many hard words it uses,
how its scenes end. score() says how close a new script comes (100 = just as good to listen to), flags() names the
sentences that stick out, so a writer can repair exactly those and nothing else.
"""
import re
import statistics

# (28 Dec 2026: "a man named E. Dean Butler" was cut in two after the "E.", and the fact judge threw the second half away)
SENT = re.compile(r"(?<=[.!?])(?<!\b[A-Z]\.)(?<!\b(?:Mr|Dr|St|Jr|Sr|vs|Co)\.)(?<!\b(?:Mrs|Inc|Ltd)\.)\s+")
HYPE = re.compile(
    r"\b(little did (?:they|he|she|anyone) know|fast[- ]forward|game[- ]chang\w+|iconic|revolution(?:ary|ized|ised|ize)|phenomen\w+|"
    r"skyrocket\w*|unprecedented|groundbreaking|legendary|unstoppable|jaw[- ]dropping|mind[- ]blowing|the rest is history|"
    r"in the world of|a testament to|tapestry|landscape|realm|delve\w*|unleash\w*|unlock\w*|journey of|embark\w*|"
    r"cutting[- ]edge|state[- ]of[- ]the[- ]art|household name|took the world by storm|changed everything|changed forever|"
    r"forever chang\w+|here'?s the thing|here is the thing|but wait|buckle up|let'?s dive|in this video|stay tuned|"
    r"seismic|meteoric|juggernaut|behemoth|titan of|powerhouse|frenzy|craze that|stakes were high|against all odds|"
    r"marketing genius|masterclass|cautionary tale|perfect storm|turning point|double[- ]edged|silver lining)\b", re.I)
ABSTRACT = re.compile(
    r"\b(strateg\w+|innovati\w+|leverag\w+|consumer\w*|demographic\w*|initiative\w*|implement\w*|subsequent\w*|"
    r"significant\w*|approximately|additional\w*|numerous|commenc\w+|acquisition\w*|utili[sz]\w+|facilitat\w+|"
    r"infrastructure|operational|executive decision|market share|revenue stream\w*|stakeholder\w*|perception|"
    r"recognition|narrative|dynamic\w*|paradigm|ultimately|essentially|effectively|consequently|furthermore|moreover|"
    r"nevertheless|albeit|amid|garner\w*|bolster\w*|showcas\w+|underscor\w+|highlight\w*)\b", re.I)
SUMMARY = re.compile(
    r"^(this (?:showed|proved|was proof|meant that|marked|demonstrated|highlighted)|it (?:showed|proved|was a reminder|was a lesson)|"
    r"the lesson|in the end, it was all|that is the power|and that is why (?:it|this) matters|the message was clear)", re.I)
NOTJUST = re.compile(r"\bnot (?:just|only|merely|simply)\b[^.]{3,60}\b(?:but|it was|they were|it's)\b", re.I)
REACT = re.compile(r"\b(critics|experts|analysts|observers|the internet|everyone|the world) (?:said|laughed|mocked|agreed|gasped|"
                   r"called|wondered|watched)\b", re.I)


def sentences(scenes):
    out = []
    for i, s in enumerate(scenes):
        for x in SENT.split(str(s.get("narration", "")).strip()):
            if x.strip():
                out.append((i, x.strip()))
    return out


def _hard(words):
    """Long everyday words are fine; long words that are not names make a sentence heavy."""
    return [w for k, w in enumerate(words) if len(w) >= 10 and not (w[0].isupper() and k)]


def measure(scenes):
    sents = sentences(scenes)
    if not sents:
        return {}
    ws = [re.findall(r"[A-Za-z0-9$%'\u2019-]+", s) for _, s in sents]
    n = sum(len(w) for w in ws) or 1
    lens = [len(w) for w in ws]
    ends = [re.findall(r"\S+", SENT.split(s["narration"].strip())[-1]) for s in scenes if s.get("narration", "").strip()]
    first = [w[0].lower() for w in ws if w]
    top = max((first.count(x) for x in set(first)), default=0) / len(first)
    return {
        "mean": statistics.mean(lens),                                    # words in a sentence
        "short": 100 * sum(x <= 6 for x in lens) / len(lens),             # % of very short sentences
        "long": 100 * sum(x > 19 for x in lens) / len(lens),              # % of long ones
        "vary": statistics.pstdev(lens),                                  # rhythm: long and short mixed
        "hard": 100 * sum(len(_hard(w)) for w in ws) / n,                 # heavy words per 100
        "numbers": 100 * sum(bool(re.search(r"\d", x)) for w in ws for x in w) / n,
        "questions": 100 * sum(s.endswith("?") for _, s in sents) / len(sents),
        "you": 100 * sum(x.lower() in ("you", "your", "imagine", "think", "look") for w in ws for x in w) / n,
        "end": statistics.mean(len(e) for e in ends),                     # how long the last sentence of a scene is
        "same_start": 100 * top,
        "hype": 100 * sum(len(HYPE.findall(s)) for _, s in sents) / n,
        "abstract": 100 * sum(len(ABSTRACT.findall(s)) for _, s in sents) / n,
    }


# (value of the channel's best scripts, how far a script may be away before it costs points, points per unit, direction)
_YARD = {}
WEIGHT = {"mean": (1.3, 5.0, 1), "long": (4.0, 1.2, 1), "short": (9.0, 0.6, -1), "vary": (1.0, 4.0, -1), "hard": (0.7, 6.0, 1),
          "numbers": (0.8, 7.0, 1), "questions": (6.0, 0.8, 1), "you": (1.0, 4.0, -1), "end": (2.5, 2.5, 1),
          "same_start": (6.0, 0.8, 1), "hype": (0.05, 45.0, 1), "abstract": (0.15, 22.0, 1)}


def yardstick():
    """Average of the finished scripts in library/ (fixed numbers when the shelf is empty)."""
    if not _YARD:
        import library
        rows = []
        for p in library.files():
            try:
                d = library.load(p)
                rows.append(measure([s for c in d["chapters"] for s in c["scenes"]]))
            except Exception:  # noqa: BLE001
                continue
        base = {"mean": 9.2, "long": 3.0, "short": 32.0, "vary": 4.6, "hard": 2.0, "numbers": 1.6, "questions": 7.0, "you": 2.4,
                "end": 8.0, "same_start": 12.0, "hype": 0.0, "abstract": 0.1}
        _YARD.update({k: statistics.mean(r[k] for r in rows) if len(rows) >= 5 else v for k, v in base.items()})
    return _YARD


def report(scenes):
    """{'mean': (value, wanted, points lost), ...} - only what costs points."""
    m, y, out = measure(scenes), yardstick(), {}
    if m and (m["mean"] < 6.6 or m["short"] > 58):  # a telegram is no story either
        out["choppy"] = (round(m["mean"], 1), round(y["mean"], 1), round(min(30.0, max(0, 6.6 - m["mean"]) * 18 + max(0, m["short"] - 58) * 0.9), 1))
    for k, (free, cost, sign) in WEIGHT.items():
        if k not in m:
            continue
        off = (m[k] - y[k]) * sign - free
        if off > 0:
            out[k] = (round(m[k], 2), round(y[k], 2), round(min(25.0, off * cost), 1))
    return out


def _said(n):
    """How many words a whole number is when it is read aloud: 525 -> five hundred twenty five -> 4."""
    if n < 100:
        return 1 if n <= 20 or n % 10 == 0 else 2
    for size in (10 ** 9, 10 ** 6, 1000, 100):
        if n >= size:
            return _said(n // size) + 1 + (_said(n % size) if n % size else 0)
    return 1


def spoken(text):
    """How many words the narrator really says. '$178 million' are two words on paper and six in the ear. (26 Dec 2026: a Short of 122
    words with many numbers took 50 seconds instead of 40. The narrator needs about 0.345 seconds for one spoken word.)"""
    total = 0
    for w in re.sub(r"[-\u2013\u2014/]", " ", str(text or "")).split():
        m = re.search(r"\d(?:[\d,]*\d)?(?:\.\d+)?", w)
        if not m:
            total += 1 if re.search(r"\w|&", w) else 0
            continue
        whole, _, part = m.group(0).replace(",", "").partition(".")
        n = int(whole)
        if "," not in m.group(0) and not part and len(whole) == 4 and (1100 <= n < 2000 or 2010 <= n < 2100):
            total += _said(n // 100) + (_said(n % 100) if n % 100 else 1)
        else:
            total += _said(min(n, 10 ** 12))
        total += (1 + len(part) if part else 0) + (1 if re.search(r"[$\u00a3\u20ac%]", w) else 0)
    return total


def score(scenes):
    if not scenes:
        return 0.0
    return max(0.0, 100.0 - sum(v[2] for v in report(scenes).values()))


def flags(scenes, limit=30):
    """[(scene number, sentence, what is wrong)] - the sentences a listener would stumble over."""
    out = []
    for i, s in sentences(scenes):
        words = re.findall(r"[A-Za-z0-9$%'\u2019-]+", s)
        why = None
        if len(words) > 22:
            why = f"{len(words)} words: too long to follow by ear, make two sentences"
        elif HYPE.search(s):
            why = f"worn-out phrase '{HYPE.search(s).group(0)}': say what really happened"
        elif ABSTRACT.search(s) and not s.startswith('"'):
            why = f"office word '{ABSTRACT.search(s).group(0)}': use an everyday word"
        elif SUMMARY.search(s):
            why = "a summary: end with something that happens, or cut it"
        elif NOTJUST.search(s):
            why = "'not just X but Y': say it straight"
        elif REACT.search(s):
            why = "a crowd nobody can prove: say who, or cut it"
        elif re.match(r"You (thought|wondered|knew|asked|felt|believed|were told|had to pay)\b", s):
            why = "the viewer was not there: say what the people in the story did"
        elif len(_hard(words)) >= 3:
            why = "too many heavy words: " + ", ".join(_hard(words)[:3])
        elif len(re.findall(r"\d[\d,.]*", s)) >= 3:
            why = "three numbers in one sentence: keep the one that matters"
        if why:
            out.append((i, s, why))
    return out[:limit]


def advice(scenes):
    """The report in words, for the writer."""
    say = {"mean": "sentences are too long on average ({0} words, ours have {1})", "long": "too many long sentences ({0} %, ours {1} %)",
           "short": "too few very short sentences ({0} %, ours {1} %)", "vary": "every sentence has the same length: mix short and long",
           "hard": "too many heavy words ({0} in 100, ours {1})", "numbers": "too many numbers ({0} in 100 words, ours {1})",
           "questions": "too many questions ({0} % of the sentences, ours {1} %)", "you": "it never talks to the viewer (you, imagine, think)",
           "end": "scenes end on long sentences: the last one should be short and turn", "same_start": "too many sentences start with the same word",
           "hype": "worn-out phrases", "abstract": "office language instead of everyday words",
           "choppy": "it sounds like a telegram ({0} words a sentence): join sentences that belong together with but, so, because, until"}
    return [say[k].format(v[0], v[1]) for k, v in sorted(report(scenes).items(), key=lambda x: -x[1][2])]
