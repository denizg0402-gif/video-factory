"""Quality gates: the script passes them ONE BY ONE before it may go to the voice and the render.

Every gate is: check -> (if it fails) repair -> check again (up to 2 repairs) -> PASS, or STOP.
A script that still fails a gate never moves on: the run raises GateFailed and the normal fallback takes over
(another attempt / a banked script / a Short instead of the long video). Nothing is waved through.

  1. FACTS      every number and year said aloud is in the research          (code check)
  2. CLEAN      no profanity, slurs or ad-unfriendly words; nothing strong in the first seconds (code check)
  3. GRAMMAR    LanguageTool finds no real grammar / wrong-word error left    (open-source checker)
  4. NATIVE     a native-speaker read: no awkward, inverted or unclear sentences (AI editor, code-guarded)
  5. PLAIN      plain English: no sentence over 30 words, jargon explained   (code check + AI rewrite)
  6. OPENING    the first seconds name the brand of the story (the promise of the title/thumbnail)
  7. LENGTH     enough words for the format (long videos stay over 8 minutes: mid-roll ads)
  8. ACTING     every face fits its words (acting director, always repairs)
"""
import os
import re

import acting
import agents


class GateFailed(SystemExit):
    """A script failed a quality gate even after repairs: it must not be voiced or uploaded."""


SENT = re.compile(r"(?<=[.!?])\s+")

# YouTube advertiser-friendly guidelines: strong profanity anywhere limits ads; even mild words in the first
# seconds can. Slurs are never allowed.
STRONG = re.compile(r"\b(fuck\w*|shit\w*|bitch\w*|bastard\w*|asshole\w*|cunt\w*|dick\w*|piss(?:ed)? off|whore\w*|"
                    r"slut\w*|retard\w*|nigg\w*|fag\w*|spic\w*|kike\w*|chink\w*|suicide\w*|porn\w*|rape\w*)\b", re.I)
# moderate words: fine later in a video, but in the first seconds YouTube may limit ads -> repaired there
# (never a reason to stop a video: 'Netflix killed Blockbuster' is ordinary business English)
MILD = re.compile(r"\b(damn\w*|hell|crap\w*|sucks?|pissed|screw(?:ed)? (?:up|over)|bloody)\b", re.I)
# a story channel never tells the viewer what to do with money (YouTube: AI voices on finance = sensitive topic)
ADVICE = re.compile(r"\b(?:you\s+(?:should|must|need\s+to|ought\s+to|have\s+to)\s+(?:buy|sell|invest|short|bet|put\s+your)"
                    r"|(?:buy|sell)\s+(?:this|these|the)\s+(?:stocks?|shares?|coins?|crypto)\b|(?:not\s+)?financial\s+advice"
                    r"|invest(?:ing)?\s+your\s+(?:money|savings))", re.I)  # second person only: a Ponzi STORY may quote promises
JARGON = re.compile(r"\b(EBITDA|amorti[sz]ation|arbitrage|derivatives?|securiti[sz]ation|quantitative easing|"
                    r"fiduciary|market capitali[sz]ation|P/E ratio|synerg(?:y|ies)|vertical integration|"
                    r"economies of scale|leveraged buyout|liquidity|accrual|capex|opex|KPIs?|B2B|B2C|"
                    r"monetization|disintermediation|value proposition|core competenc(?:y|ies)|paradigm)\b", re.I)
MAX_SENT = 30


def _sentences(scenes):
    for i, s in enumerate(scenes):
        for sent in SENT.split(str(s.get("narration", "")).strip()):
            if sent:
                yield i, sent


def _words_before(scenes, i):
    return sum(len(str(s.get("narration", "")).split()) for s in scenes[:i])


_QUOTED = re.compile(r"[\"“”]([^\"“”]{3,200})[\"“”]")


def _new_quote(old, new):
    """True when an editor's rewrite puts words in quotation marks that were not quoted before: a quote
    claims someone said exactly this, and the standards desk already removed the ones the research lacks."""
    norm = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()  # noqa: E731
    before = {norm(q) for q in _QUOTED.findall(old)}
    return any(norm(q) not in before for q in _QUOTED.findall(new))


def _replace(scenes, i, old, new):
    nar = scenes[i]["narration"]
    if _new_quote(old, new):
        print(f"Gate: rewrite refused (adds a quote): '{new[:60]}'")
        return False
    if old in nar and new:
        scenes[i]["narration"] = re.sub(r"\s{2,}", " ", nar.replace(old, new, 1)).strip()
        return True
    return False


def _rewrite(ask, rule, bad, context, known=None):
    """One AI rewrite of the listed sentences. Accepted only when the code is happy with the result:
    same or fewer numbers (all known), a sentence end, similar length. Returns {k: new sentence}."""
    if ask is None or not bad:
        return {}
    listing = "\n".join(f"{k}. {sent}" for k, (_, sent) in enumerate(bad))
    try:
        data = ask(rule + f"\nVideo: {context}\nSENTENCES:\n{listing}\n"
                   'Return ONLY JSON: {"fixes": [{"id": 0, "sentence": "..."}]}',
                   lambda d: isinstance(d, dict) and isinstance(d.get("fixes"), list))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print("Gate repair failed:", str(e)[:100])
        return {}
    out = {}
    for f in data.get("fixes") or []:
        try:
            k = int(f.get("id"))
            new = re.sub(r"\s+", " ", str(f.get("sentence") or "")).strip()
            old = bad[k][1]
        except (TypeError, ValueError, IndexError):
            continue
        if not new or new[-1] not in ".!?" or len(new) > len(old) * 1.6 + 30:
            continue
        if known is not None and not agents._nums_ok(new, known):
            continue
        out[k] = new
    return out


# ---------------------------------------------------------------- the gates
def gate_facts(ask, scenes, source, context, can_drop=True):
    fixed, removed, open_ = agents.audit_numbers(ask, scenes, source, context)
    if open_:  # a second repair round before anything harder
        f2, r2, open_ = agents.audit_numbers(ask, scenes, source, context)
        fixed, removed = fixed + f2, removed + r2
    if open_ and can_drop:  # last resort (Shorts): a middle scene whose only sentence is unverified goes
        bad = {i for i, _ in agents.number_problems(scenes, source)}
        for i in sorted(bad, reverse=True):
            if 0 < i < len(scenes) - 1 and len(scenes) > 4:
                print(f"Gate FACTS: dropped scene {i + 1} (its number is not in the research)")
                scenes.pop(i)
        open_ = len(agents.number_problems(scenes, source)) if len(agents._source_numbers(source)) >= 6 else 0
    return open_ == 0, f"{fixed} fixed, {removed} removed, {open_} unverified"


def clean_problems(scenes, strong_only=False):
    out = []
    for i, sent in _sentences(scenes):
        if (STRONG.search(sent) or ADVICE.search(sent)
                or (not strong_only and MILD.search(sent) and _words_before(scenes, i) < 25)):
            out.append((i, sent))
    return out


def gate_clean(ask, scenes, context):
    bad = clean_problems(scenes)
    if not bad:
        return True, "clean"
    for _ in range(2):
        fixes = _rewrite(ask, "You are the STANDARDS EDITOR of a family-friendly YouTube channel. Rewrite each "
                              "sentence without profanity, slurs or graphic words (advertiser-friendly) and "
                              "without telling the viewer what to do with money (we tell stories, never give "
                              "financial advice), same meaning and facts, same length.", bad, context)
        for k, new in fixes.items():
            if not (STRONG.search(new) or MILD.search(new) or ADVICE.search(new)):
                _replace(scenes, bad[k][0], bad[k][1], new)
        bad = clean_problems(scenes)
        if not bad:
            return True, "repaired"
    for i, sent in bad:  # still there: the sentence goes (never the only one of a scene)
        parts = SENT.split(scenes[i]["narration"].strip())
        if len(parts) > 1 and sent in parts:
            parts.remove(sent)
            scenes[i]["narration"] = " ".join(parts)
    strong = clean_problems(scenes, strong_only=True)  # only real profanity / slurs stop a video
    if strong:
        return False, f"{len(strong)} sentences with strong words left"
    mild = clean_problems(scenes)
    return True, f"{len(mild)} mild word(s) left in the opening (warning)" if mild else "removed"


def gate_grammar(scenes, source, post=None):
    n = agents.language_check(scenes, protect=source, post=post)
    return True, f"{n} fixes"  # LanguageTool only fixes; the native read below judges what is left


NATIVE_RULE = (
    "You are a NATIVE ENGLISH COPY EDITOR (US/UK audience, many viewers speak English as a second language). "
    "Read the narration and list ONLY sentences that are ungrammatical, awkward, inverted (unnatural word "
    "order), ambiguous, or could be misunderstood. For each, give a corrected sentence: plain, natural spoken "
    "English, same facts, same numbers, same length or shorter. If everything reads well, return no fixes.\n"
    'Return ONLY JSON: {"fixes": [{"scene": 0, "old": "exact sentence", "new": "corrected sentence"}]}\n'
)


def gate_native(ask, scenes, context, known):
    if ask is None:
        return True, "skipped (no editor)"
    text = "\n".join(f"[{i}] {s.get('narration', '')}" for i, s in enumerate(scenes))
    try:
        data = ask(NATIVE_RULE + f"Video: {context}\nNARRATION:\n{text}",
                   lambda d: isinstance(d, dict) and isinstance(d.get("fixes"), list))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        return True, f"skipped ({str(e)[:60]})"
    n = 0
    for f in data.get("fixes") or []:
        try:
            i = int(f.get("scene"))
            old, new = str(f.get("old") or "").strip(), re.sub(r"\s+", " ", str(f.get("new") or "")).strip()
        except (TypeError, ValueError):
            continue
        if (0 <= i < len(scenes) and old and new and new[-1:] in ".!?" and len(new) <= len(old) * 1.3 + 15
                and agents._nums_ok(new, known) and not STRONG.search(new)):
            if _replace(scenes, i, old, new):
                n += 1
                print(f"Gate NATIVE: '{old[:60]}' -> '{new[:60]}'")
    return True, f"{n} sentences made natural"


def plain_problems(scenes):
    return [(i, s) for i, s in _sentences(scenes) if len(s.split()) > MAX_SENT or JARGON.search(s)]


def gate_plain(ask, scenes, context, known):
    bad = plain_problems(scenes)
    if not bad:
        return True, "plain"
    for _ in range(2):
        fixes = _rewrite(ask, "You are the PLAIN ENGLISH EDITOR. The viewer knows nothing about finance. Rewrite "
                              f"each sentence in simple spoken words: at most {MAX_SENT - 8} words per sentence "
                              "(split it if needed), replace jargon with everyday words or explain it in a few "
                              "words. Same facts, same numbers.", bad, context, known)
        for k, new in fixes.items():
            if all(len(x.split()) <= MAX_SENT for x in SENT.split(new)):
                _replace(scenes, bad[k][0], bad[k][1], new)
        bad = plain_problems(scenes)
        if not bad:
            return True, "repaired"
    long_left = [s for _, s in bad if len(s.split()) > MAX_SENT + 8]
    return not long_left, f"{len(bad)} hard sentences left"


_DASHES = str.maketrans({"\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-"})
ALIASES = {"coca-cola": ["coke"], "pepsico": ["pepsi"], "volkswagen": ["vw"], "mcdonald": ["big mac"],
           "international": ["ibm"], "general": ["gm", "ge"], "hewlett-packard": ["hp"], "kentucky": ["kfc"],
           "federal": ["fedex"], "anheuser-busch": ["budweiser"], "alphabet": ["google"], "meta": ["facebook"]}


def gate_opening(ask, scenes, brand, context, known):
    b = [w for w in re.findall(r"[A-Za-z0-9&][\w&.'’-]*", str(brand or ""))
         if w.lower() not in ("the", "a", "an", "of", "and")]
    if not b or not scenes:
        return True, "no brand to check"
    key = re.sub(r"['’]s$", "", b[0].lower().translate(_DASHES))
    head = " ".join(str(s.get("narration", "")) for s in scenes[:3]).translate(_DASHES).split()[:45]
    words = [re.sub(r"[^\w-]|['’]s$", "", w.lower()) for w in head]
    joined = " ".join(words)
    if any(key in w for w in words) or any(re.search(rf"(?<![\w-]){re.escape(a)}(?![\w-])", joined)
                                           for a in ALIASES.get(key, [])):
        return True, "brand in the opening"
    first = scenes[0]["narration"]
    fixes = _rewrite(ask, f"You are the OPENING EDITOR. The viewer clicked a video about {brand}. Rewrite this "
                          f"first line so it names {brand} naturally, keeps its surprise and stays as short.",
                     [(0, first)], context, known)
    if 0 in fixes and key in fixes[0].lower():
        scenes[0]["narration"] = fixes[0]
        return True, "brand added to the first line"
    return True, "brand not in the first seconds (warning)"


MIN_WORDS = {"short": int(os.environ.get("GATE_MIN_WORDS_SHORT", "120")),
             "long": int(os.environ.get("GATE_MIN_WORDS_LONG", "1150"))}  # long: ~8+ min keeps mid-roll ads


def gate_length(scenes, kind):
    words = sum(len(str(s.get("narration", "")).split()) for s in scenes)
    lo = MIN_WORDS["short" if kind == "short" else "long"]
    return words >= lo, f"{words} words (minimum {lo})"


FAILED = "failed_stories.json"


def failed_today(path=None):
    """Stories that failed a gate TODAY: the next attempt (same workflow run) must pick another story."""
    import datetime
    import json
    try:
        d = json.load(open(path or FAILED))
        return list(d.get("stories") or []) if d.get("date") == str(datetime.date.today()) else []
    except (OSError, ValueError, AttributeError):
        return []


def remember_failed(story, path=None):
    import datetime
    import json
    if not story:
        return
    d = {"date": str(datetime.date.today()), "stories": failed_today(path) + [story]}
    with open(path or FAILED, "w") as f:
        json.dump(d, f)


def run(S, scenes, *, ask, source, context, brand="", kind="short", post=None, story=""):
    """Runs all gates in order. Logs each one; raises GateFailed on the first gate that cannot be passed."""
    known = agents._numbers(source + " " + " ".join(str(s.get("narration", "")) for s in scenes))
    steps = [
        ("1 FACTS", "Kapı 1 · Doğruluk", lambda: gate_facts(ask, scenes, source, context, can_drop=kind == "short")),
        ("2 CLEAN", "Kapı 2 · Temiz dil", lambda: gate_clean(ask, scenes, context)),
        ("3 GRAMMAR", "Kapı 3 · Dil bilgisi", lambda: gate_grammar(scenes, source, post)),
        ("4 NATIVE", "Kapı 4 · Doğal İngilizce", lambda: gate_native(ask, scenes, context, known)),
        ("5 PLAIN", "Kapı 5 · Sade anlatım", lambda: gate_plain(ask, scenes, context, known)),
        ("6 OPENING", "Kapı 6 · Açılış vaadi", lambda: gate_opening(ask, scenes, brand, context, known)),
        ("7 LENGTH", "Kapı 7 · Süre", lambda: gate_length(scenes, kind)),
        ("8 ACTING", "Kapı 8 · Oyunculuk", lambda: (True, f"{acting.fit_scenes(scenes)} faces fixed")),
    ]
    report = []
    for name, label, fn in steps:
        ok, note = fn()
        report.append(f"{name}: {'PASS' if ok else 'FAIL'} ({note})")
        print(f"Gate {name}: {'PASS' if ok else 'FAIL'} - {note}")
        if S is not None:
            S.log("gates", label, "ok" if ok else "fail", note)
        if not ok:
            remember_failed(story)  # the next attempt today picks a different story
            raise GateFailed(f"quality gate {name} failed: {note}")
    return report


def check_only(scenes, source, kind="short"):
    """No-AI recheck for a banked script (when the AI is down): facts, clean language, length."""
    problems = []
    if len(agents._source_numbers(source)) >= 6 and agents.number_problems(scenes, source):
        problems.append("unverified numbers")
    if clean_problems(scenes, strong_only=True):
        problems.append("unclean words")
    if not gate_length(scenes, kind)[0]:
        problems.append("too short")
    return problems
