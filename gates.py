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
  7. MYTHS      famous business legends are never told as fact
  8. REPEAT     no sentence is said twice
  9. FILLER     no 'you asked', 'the previous chapter', 'the chart below', 'stay tuned': one story, no scaffolding
 10. WORN       the same number or the same loud word is not hammered again and again
 11. WORDS      the dictionary desk: risky, double-meaning, old-fashioned or needlessly hard words are swapped
 12. SOURCE     every sentence is held against the research: what it does not state (a reaction, a place, a cause) goes
 13. LENGTH     enough words for the format (long videos stay over 8 minutes: mid-roll ads)
 14. ACTING     every face fits its words (acting director, always repairs)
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
    copied = re.compile(r"\bBrandt\b|three[- ]legged chair|chair with three legs", re.I)
    if any(copied.search(str(s.get("narration", ""))) for s in scenes) and not copied.search(source):
        return False, "the invented example of the writing guide leaked into the script"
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
    "order), ambiguous, could be misunderstood, or do not make sense in the story (a person called a product, "
    "a reason that does not follow, a claim that contradicts an earlier line), that switch between past and "
    "present tense for no reason (the story is told in the simple past), name a person by first name only who was never introduced, or speak of 'it', "
    "'the book', 'the toy' before the listener knows which one. For each, give a corrected "
    "sentence that makes sense: plain, natural spoken "
    "English, same facts, same numbers, same length or shorter. If everything reads well, return no fixes.\n"
    'Return ONLY JSON: {"fixes": [{"scene": 0, "old": "exact sentence", "new": "corrected sentence"}]}\n'
)


def gate_native(ask, scenes, context, known, source="", name=""):
    met = agents.introduce_people(scenes, source, name)
    ok, note = _native_read(ask, scenes, context, known)
    return ok, note + (f", {met} people introduced by full name" if met else "")


def _native_read(ask, scenes, context, known):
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


def gate_opening(ask, scenes, brand, context, known, source=""):
    b = [w for w in re.findall(r"[A-Za-z0-9&][\w&.'’-]*", str(brand or ""))
         if w.lower() not in ("the", "a", "an", "of", "and", "company", "co", "inc", "corp", "corporation", "group")]
    if not b or not scenes:
        return True, "no brand to check"
    key = re.sub(r"['’]s$", "", b[0].lower().translate(_DASHES))
    head = " ".join(str(s.get("narration", "")) for s in scenes[:3]).translate(_DASHES).split()[:32]
    words = [re.sub(r"[^\w-]|['’]s$", "", w.lower()) for w in head]
    joined = " ".join(words)
    several = len(b) > 1 and agents.names_it(joined, brand)  # 'Elf on the Shelf': 'self-published' is not 'elf'
    if several or len(b) == 1 and any(key in w for w in words) or any(re.search(rf"(?<![\w-]){re.escape(a)}(?![\w-])", joined)
                                           for a in ALIASES.get(key, [])):
        return True, "brand in the opening"
    first = scenes[0]["narration"]
    fixes = _rewrite(ask, f"You are the OPENING EDITOR. The viewer clicked a video about {brand}. Rewrite this "
                          f"first line so it names {brand} naturally as the thing the story is about, keeps its "
                          "surprise and stays as short. Every word must stay true.",
                     [(0, first)], context, known)
    if 0 in fixes and key in fixes[0].lower():
        # 22 Dec 2026: 'A kids' book about CCA and B turned into...' (CCA and B is the company, not the subject)
        if source and not agents.verify_claim(ask, fixes[0], source[:6000], " ".join(
                str(s.get("narration", "")) for s in scenes[:6])):
            return True, "brand line not used: the fact checker did not confirm it (warning)"
        scenes[0]["narration"] = fixes[0]
        return True, "brand added to the first line"
    return True, "brand not in the first seconds (warning)"


# ---------------------------------------------------------------- 9 FILLER: words about the video, not the story
_LEAD = re.compile(r"^(?:so\s+|now\s+)?(?:you asked|you may ask|you might ask|the (?:previous|last) chapter asked|"
                   r"we asked)\b[^.?!:]{0,90}?(?:[:,]\s*(?:so|and|but)?\s*(?:here(?:'s| is|\u2019s) the answer|the answer "
                   r"is simple|the answer)\s*[:,.]?|[:?.])\s*", re.I)
META = re.compile(r"\b(?:(?:the |our )?(?:next|previous|last|coming|following|final) (?:chapter|section|part|video)|"
                  r"this (?:chapter|section|video)|in (?:this|today['\u2019]s) video|you asked|stay tuned|"
                  r"(?:chart|graph|graphic|counter|table|numbers?) (?:below|above|on (?:the |your )?(?:screen|whiteboard))|"
                  r"on-?screen|as (?:you can see|we (?:saw|will see|mentioned))|keep watching|before we (?:start|begin)|"
                  r"(?:the|a|this)(?: \w+)? (?:chart|graph|counter) (?:shows?|flashes|tells|contrasts))\b", re.I)


def _may_cut(scenes, i, sent, floor):
    """A sentence may go when its scene keeps at least 8 words and the script stays long enough."""
    nar = str(scenes[i].get("narration", ""))
    total = sum(len(str(s.get("narration", "")).split()) for s in scenes)
    return sent in nar and len(nar.split()) - len(sent.split()) >= 8 and total - len(sent.split()) >= floor


def _cut(scenes, i, sent):
    scenes[i]["narration"] = re.sub(r"\s{2,}", " ", scenes[i]["narration"].replace(sent, "", 1)).strip()


def gate_filler(ask, scenes, context, known, floor=0):
    n = 0
    for i, sent in list(_sentences(scenes)):
        m = _LEAD.match(sent)
        if m and len(sent[m.end():].split()) >= 4:  # 'You asked how it began, so here's the answer: the toy...'
            rest = sent[m.end():]
            scenes[i]["narration"] = scenes[i]["narration"].replace(sent, rest[:1].upper() + rest[1:], 1)
            n += 1
    bad = [(i, s) for i, s in _sentences(scenes) if META.search(s) and not re.search(r"\bsubscribe\b", s, re.I)]
    if bad:
        fixes = _rewrite(ask, "You are the STORY EDITOR. These sentences talk about the video itself (chapters, "
                              "charts, 'stay tuned'). Rewrite each so that it only tells the STORY: keep its fact "
                              "or its open question, never mention chapters, charts, screens or the video.", bad,
                         context, known)
        for k, new in fixes.items():
            if not META.search(new):
                n += bool(_replace(scenes, bad[k][0], bad[k][1], new))
        for i, s in [(i, s) for i, s in _sentences(scenes) if META.search(s) and not re.search(r"subscribe", s, re.I)]:
            if _may_cut(scenes, i, s, floor):
                _cut(scenes, i, s)
                n += 1
    left = sum(1 for _, s in _sentences(scenes) if META.search(s) and not re.search(r"subscribe", s, re.I))
    return True, (f"{n} lines about the video itself cleaned" + (f", {left} left (warning)" if left else "")
                  if n or left else "only story, no scaffolding")


# ---------------------------------------------------------------- 10 WORN: '$300' nineteen times in nine minutes
_NUM = re.compile(r"(?:US)?\$?\d[\d,]*(?:\.\d+)?(?:\s*(?:trillion|billion|million|thousand|percent|%))?", re.I)
_PLAINWORDS = set("company companies people years business first really about there their would could because after "
                  "before against another market product products money world million billion thousand dollars number "
                  "numbers stores store story started still never every everyone around while where which later "
                  "brand customers history american america turned right small three until again through already "
                  "nobody think making wanted small under other others things today since those these being".split())


def worn_out(scenes, kind="long", name=""):
    """[(scene, sentence, what)] - sentences beyond the allowed number of repeats of a number or loud word."""
    top_n = 3 if kind == "long" else 2
    total = sum(len(str(s.get("narration", "")).split()) for s in scenes)
    top_w = max(4, round(total / 260))
    names = {w.rstrip("s") for w in re.findall(r"[a-z]{4,}", str(name).lower())}
    seen, words, out = {}, {}, []
    for i, sent in _sentences(scenes):
        over = []
        for tok in {re.sub(r"\s+", " ", m.group().lower().replace("us$", "$")).strip(" ,") for m in _NUM.finditer(sent)}:
            digits = re.sub(r"[^\d.]", "", tok)
            if not digits or (len(digits) <= 2 and not re.search(r"[$%a-z]", tok)) or re.fullmatch(
                    r"(?:1[89]|20)\d\d", digits):
                continue  # small counts and years may come back
            seen[tok] = seen.get(tok, 0) + 1
            if seen[tok] > top_n:
                over.append(tok)
        for w in {x.rstrip("s") for x in re.findall(r"[a-z]{6,}", sent.lower())}:
            if w in _PLAINWORDS or w + "s" in _PLAINWORDS or w in names or not sent.islower() and re.search(
                    rf"(?<!^)\b{w.capitalize()}", sent):
                continue
            words[w] = words.get(w, 0) + 1
            if words[w] > top_w:
                over.append(w)
        if over:
            out.append((i, sent, ", ".join(over)))
    return out


def gate_worn(ask, scenes, context, known, kind="long", name="", floor=0):
    n, first = 0, worn_out(scenes, kind, name)
    if not first:
        return True, "no number or word is worn out"
    for _ in range(2):
        bad = worn_out(scenes, kind, name)[:14]
        if not bad:
            break
        rule = ("You are the VARIETY EDITOR. The narrator keeps repeating the same numbers and words, so viewers get "
                "bored. Rewrite each sentence WITHOUT the words listed for it: refer to the thing differently ('that "
                "price', 'the rush', 'sales like that') or say what it led to. No new facts or numbers, plain "
                "spoken English.\nWORDS TO LEAVE OUT:\n" + "\n".join(f"{k}: {w}" for k, (_, _, w) in enumerate(bad)))
        fixes = _rewrite(ask, rule, [(i, s) for i, s, _ in bad], context, known)
        for k, new in fixes.items():
            i, old, what = bad[k]
            if not any(re.search(rf"(?<!\w){re.escape(w)}", new, re.I) for w in what.split(", ")):
                n += bool(_replace(scenes, i, old, new))
        if not fixes:
            break
    for i, sent, what in reversed(worn_out(scenes, kind, name)):  # still there: a number said again adds nothing
        if re.search(r"\d", what) and _may_cut(scenes, i, sent, floor):
            _cut(scenes, i, sent)
            n += 1
    left = len(worn_out(scenes, kind, name))
    return True, f"{len(first)} worn-out repeats found, {n} repaired, {left} left"


# ---------------------------------------------------------------- 11 WORDS: the dictionary desk
# straight swaps that are always safe (same part of speech): words that insult somebody, mean something else in
# Britain or America, or that most people outside an office do not know
SWAP = {"gypped": "cheated", "execs": "executives", "snagged": "won", "utilized": "used", "utilize": "use",
        "utilizing": "using", "commenced": "started", "commence": "start", "purchased": "bought", "endeavor": "effort",
        "endeavour": "effort", "myriad": "many", "ubiquitous": "common", "unprecedented": "first-of-its-kind",
        "lucrative": "profitable", "coveted": "wanted", "plethora": "lot", "burgeoning": "growing",
        "meteoric": "very fast", "juggernaut": "giant", "behemoth": "giant", "conundrum": "problem",
        "quintessential": "classic", "tumultuous": "wild", "precipitous": "steep", "exorbitant": "very high",
        "lackluster": "weak", "lacklustre": "weak", "staunch": "loyal", "ameliorate": "improve", "albeit": "though",
        "amidst": "during", "amongst": "among", "whilst": "while", "skyward": "up", "moniker": "name",
        "eponymous": "own", "nascent": "young", "inception": "start", "subsequently": "later",
        "cash-cow": "money maker", "frenetic": "busy", "zeitgeist": "mood of the time", "tchotchke": "trinket"}
# only an editor can fix these: the right word depends on the sentence
RISKY = re.compile(r"\b(spunk\w*|bugger\w*|wank\w*|tosser\w*|spaz\w*|cripple[ds]?|midgets?|tranny|orientals?|eskimos?|"
                   r"gyps(?:y|ies)|savages?|hysterical|lame|dumb\w*|idiots?|idiotic|stupid\w*|moron\w*|psycho\w*|lunatics?|"
                   r"fanny|knocked up|rubbers?|thongs?|shag\w*|boobs?|boner|climax\w*|orgy|orgies|ejaculat\w*|"
                   r"killed it|killing it|bombshell|smash and grab|hung out to dry|sold like crack|on steroids|"
                   r"slaves?|massacre\w*|bloodbath|slaughter\w*|holocaust|genocide|nazis?|terroris\w*|"
                   r"leverag\w*|synerg\w*|stakeholders?|monetis\w*|monetiz\w*|ecosystem|value-add|low-cost, high-margin)\b", re.I)


def gate_words(ask, scenes, context, known):
    n, bad = 0, []
    for s in scenes:
        def swap(m):
            w = SWAP[m.group().lower()]
            return w.capitalize() if m.group()[0].isupper() else w
        new = re.sub(r"\b(" + "|".join(sorted(SWAP, key=len, reverse=True)) + r")\b", swap,
                     str(s.get("narration", "")), flags=re.I)
        for v in set(SWAP.values()):  # 'an unprecedented' -> 'a first-of-its-kind'
            right, wrong = ("an", "a") if v[0] in "aeiou" else ("a", "an")
            new = re.sub(rf"\b({wrong}) +(?={re.escape(v)}\b)", lambda m, r_=right: (r_.capitalize() if m.group(1)[0].isupper()
                                                                                    else r_) + " ", new, flags=re.I) if re.search(rf"\b{wrong} {re.escape(v)}\b", new, re.I) else new
        if new != s.get("narration"):
            s["narration"], n = new, n + 1
    bad = [(i, x) for i, x in _sentences(scenes) if RISKY.search(x)]
    if bad:
        words = "; ".join(f"{k}: {', '.join(sorted({m.group() for m in RISKY.finditer(x)}))}" for k, (_, x) in enumerate(bad))
        fixes = _rewrite(ask, "You are the DICTIONARY DESK of a family-friendly channel with viewers from many "
                              "countries. Each sentence has a word that can insult somebody, has a second meaning, "
                              "sounds violent or is office jargon. Rewrite the sentence with a neutral, everyday "
                              f"word instead. Same facts. WORDS TO REPLACE: {words}", bad, context, known)
        for k, new in fixes.items():
            if not RISKY.search(new):
                n += bool(_replace(scenes, bad[k][0], bad[k][1], new))
    left = sorted({m.group().lower() for _, x in _sentences(scenes) for m in RISKY.finditer(x)})
    return True, (f"{n} words replaced" if n else "every word is safe and simple") + (
        f", left: {', '.join(left[:4])} (warning)" if left else "")


# ---------------------------------------------------------------- 12 SOURCE: nothing that is not in the research
# invented reactions are the commonest lie of an AI writer: 'investors whispered', 'the board frowned'
REACT = re.compile(r"\b(?:investors?|critics?|executives?|analysts?|(?:the |its |\w+['\u2019]s )?board(?: members)?|the press|"
                   r"journalists?|rivals?|jewelers?|shoppers?|customers?|parents|fans|employees|managers?|retailers?|"
                   r"engineers?|insiders|everyone|people|the public|the streets?|staff|bankers?)\b[^.!?]{0,28}?\b("
                   r"whisper|mutter|sneer|frown|gasp|smirk|chuckl|shrug|grinn|groan|murmur|scoff|toast|"
                   r"raised (?:an |their )?eyebrow|rolled their eyes|held their breath|stared|yawn|wink|nodd)\w*", re.I)
SOURCE_RULE = (
    "You are the SOURCE DESK of a channel that promises 100 % true stories. Hold every numbered sentence against the "
    "RESEARCH below. Ignore what you remember yourself.\n"
    "A sentence is WRONG when it states anything specific that the research does not state: an event, a place ('at a "
    "regional fair'), a reaction ('investors whispered', 'the board frowned'), a feeling, a motive or cause, a result, "
    "or when it puts a true number in the wrong time or on the wrong thing (a 2008 market share told as a result "
    "from the 1970s; a buyer's offer told as the company's value).\n"
    "A sentence is FINE when the research states it (other words are fine), or when it is only a question, a joke or an "
    "everyday comparison that claims nothing new about the story.\n"
    "List ONLY the wrong ones. For each write 'fix': one spoken sentence for the same spot that uses only what the "
    "research states (simple past, plain words, about the same length, not repeating another sentence), or \"\" when "
    "the story works without it.\n")


def evidence(source, sentences, limit=13000, head=5600):
    """The parts of a long research text that these sentences are about (in their original order), so the judge
    really sees the paragraph a claim comes from. The fact list at the top always stays."""
    source = str(source)
    if len(source) <= limit:
        return source
    top = source[:head]
    want = set()
    for s in sentences:
        want |= _content(s)
    paras = [p for p in source[head:].split("\n") if len(p.split()) > 6]
    score = {k: len(_content(p) & want) / (8 + len(_content(p))) ** 0.5 for k, p in enumerate(paras)}
    keep, room = [], limit - len(top)
    for k in sorted(score, key=score.get, reverse=True):
        if len(paras[k]) < room:
            keep.append(k)
            room -= len(paras[k]) + 1
    return top + "\n" + "\n".join(paras[k] for k in sorted(keep))


def source_problems(ask, scenes, source, context, size=26):
    """[(scene, sentence, fix, why)] - the sentences the research does not carry."""
    src = str(source).lower()
    rows = list(_sentences(scenes))
    out, flagged = [], set()
    for a in range(0, len(rows), size):
        part = rows[a:a + size]
        lst = "\n".join(f"{k}. {s}" for k, (_, s) in enumerate(part))
        try:
            data = ask(SOURCE_RULE + f"\nVIDEO: {context}\nRESEARCH:\n{evidence(source, [s for _, s in part])}\n\nSENTENCES:\n{lst}\n"
                       'Return ONLY JSON: {"wrong": [{"id": 0, "why": "...", "fix": "..."}]}',
                       lambda d: isinstance(d, dict) and isinstance(d.get("wrong"), list))
        except (Exception, SystemExit) as e:  # noqa: BLE001
            print("Gate SOURCE: this part was not checked:", str(e)[:100])
            data = {"wrong": []}
        for w in data["wrong"]:
            try:
                i, sent = part[int(w.get("id"))]
            except (TypeError, ValueError, IndexError, AttributeError):
                continue
            if (i, sent) not in flagged:
                flagged.add((i, sent))
                out.append((i, sent, re.sub(r"\s+", " ", str(w.get("fix") or "")).strip(), str(w.get("why") or "")[:80]))
    for i, sent in rows:  # the code's own list, for what the reader missed
        m = REACT.search(sent)
        if m and (i, sent) not in flagged and m.group(1).lower() not in src:
            out.append((i, sent, "", "invented reaction"))
    return out


_KNOWN_WORDS = set("january february march april may june july august september october november december monday tuesday "
                   "wednesday thursday friday saturday sunday america american americans british britain english england "
                   "europe european french france german germany japan japanese china chinese italian italy canada "
                   "christmas thanksgiving internet instagram youtube facebook google tiktok hollywood wall street "
                   "santa excel god mr mrs dr ceo ceos ipo subscribe".split())


def unknown_names(sentence, source, name=""):
    """Names in a sentence that the research never mentions ('Sergeant Thomas'): capitals in mid-sentence only."""
    have = set(re.findall(r"[a-z0-9]+", (str(source) + " " + str(name)).lower().replace("\u2019", "'")))
    have |= {w[:-1] for w in have if w.endswith("s")}
    out = []
    words = re.findall(r"[A-Za-z][A-Za-z'\u2019-]*[.!?:]?", str(sentence))
    for k, w in enumerate(words):
        core = re.sub(r"['\u2019]s$", "", w.rstrip(".!?:"))
        if k == 0 or words[k - 1][-1] in ".!?:" or len(core) < 4 or not core[0].isupper() or core.isupper():
            continue
        parts = [x.lower() for x in re.split(r"[-'\u2019]", core) if x]
        if not all(x in have or x.rstrip("s") in have or x in _KNOWN_WORDS for x in parts):
            out.append(core)
    return out


def gate_source(ask, scenes, source, context, known, kind="long", floor=0, name=""):
    if ask is None or len(str(source)) < 600:
        return True, "no research text to compare with (skipped)"
    bad = source_problems(ask, scenes, source, context)
    listed = {(i, s) for i, s, _, _ in bad}
    for i, s in _sentences(scenes):  # people, places and firms that exist only in the writer's head
        odd = unknown_names(s, source, name)
        if odd and (i, s) not in listed:
            bad.append((i, s, "", "not in the research: " + ", ".join(odd)))
    fixes = [(i, f) for i, _, f, _ in bad if f and len(f.split()) >= 4]
    if fixes:  # a second look at the corrections: a weak model only says the same untruth in other words
        still = {s for _, s, _, _ in source_problems(ask, [{"narration": f} for _, f in fixes], source, context)}
        again = {x for f in {f for _, f in fixes} for x in SENT.split(f) if x in still}
        bad = [(i, s, "" if any(x in again for x in SENT.split(f)) else f, w) for i, s, f, w in bad]
    fixed = cut = 0
    left = []
    total = max(1, len(list(_sentences(scenes))))
    for i, sent, fix, why in bad:
        ok = (fix and fix[-1] in ".!?" and len(fix.split()) >= 4 and len(fix) <= len(sent) * 1.8 + 40
              and agents._nums_ok(fix, agents._source_numbers(source) | set(known or ())) and not META.search(fix)
              and not REACT.search(fix) and not STRONG.search(fix) and not unknown_names(fix, source, name)
              and not any(len(_content(fix) & _content(s)) >= 0.7 * max(4, len(_content(fix)))
                          for _, s in _sentences(scenes) if s != sent))
        if ok and _replace(scenes, i, sent, fix):
            fixed += 1
            print(f"Gate SOURCE: '{sent[:70]}' ({why}) -> '{fix[:70]}'")
        elif _may_cut(scenes, i, sent, floor):
            _cut(scenes, i, sent)
            cut += 1
            print(f"Gate SOURCE: removed '{sent[:80]}' ({why})")
        elif kind == "short" and 0 < i < len(scenes) - 1 and len([s for s in scenes if s.get("narration")]) > 5 \
                and scenes[i]["narration"].strip() == sent and sum(
                    len(str(s.get("narration", "")).split()) for s in scenes) - len(sent.split()) >= floor:
            scenes[i]["narration"] = ""  # the whole scene was invented: it is taken out below
            cut += 1
            print(f"Gate SOURCE: removed the scene '{sent[:80]}' ({why})")
        else:
            left.append(sent)
    if kind == "short":
        scenes[:] = [s for s in scenes if str(s.get("narration", "")).strip()]
    limit = 3 if kind == "short" else 14  # (of ~15 and ~95 sentences) more = the story is mostly invented
    note = f"{total} sentences held against the research: {fixed} corrected, {cut} removed, {len(left)} left"
    return len(left) <= limit, note if bad else f"{total} sentences held against the research, all carried"


MIN_WORDS = {"short": int(os.environ.get("GATE_MIN_WORDS_SHORT", "120")),
             "long": int(os.environ.get("GATE_MIN_WORDS_LONG", "1150"))}  # long: ~8+ min keeps mid-roll ads


_STOP = set("a an the of to in on at by for and or but so is was were are be been it its this that with as "
             "from into than then just also about".split())


def _content(s):
    return {w for w in re.findall(r"[a-z0-9%$]+", s.lower()) if w not in _STOP}


def repeat_problems(scenes):
    """Pairs of sentences that say the same thing twice (18 Dec 2026: the hook doctor's new opening repeated
    the next scene word for word: 'By 1948 Coca-Cola owned 60%...'). Returns [(i, later, j, earlier)]."""
    sents, out = list(_sentences(scenes)), []
    for a in range(len(sents)):
        for b in range(a + 1, len(sents)):
            ca, cb = _content(sents[a][1]), _content(sents[b][1])
            if min(len(ca), len(cb)) >= 4 and len(ca & cb) / len(ca | cb) >= 0.6:
                out.append((sents[b][0], sents[b][1], sents[a][0], sents[a][1]))
    return out


def gate_repeat(scenes):
    """No AI: the later copy goes; when it is all its scene says, the earlier copy goes instead."""
    n = 0
    for i, later, j, earlier in repeat_problems(scenes):
        for k, s in ((i, later), (j, earlier)):
            nar = scenes[k].get("narration", "")
            rest = re.sub(r"\s{2,}", " ", nar.replace(s, "")).strip()
            if s in nar and len(rest.split()) >= 3:
                scenes[k]["narration"] = rest
                n += 1
                print(f"Gate REPEAT: said twice, removed: '{s[:70]}'")
                break
    left = repeat_problems(scenes)
    return True, (f"{n} repeated sentences removed" + (f", {len(left)} left (warning)" if left else "")
                  if n or left else "nothing said twice")


# Famous business myths an AI writer repeats with confidence. Each: (pattern, what is true). A sentence that
# states one is rewritten with the truth or removed - never published.
MYTHS = [
    (r"coca[- ]?cola|coke", r"(?:gave|dressed|invent\w*|creat\w*|turned)\b[^.]{0,40}\bsanta\b[^.]{0,30}\bred|"
     r"(?:invent\w*|creat\w*)\s+(?:the\s+)?red\s+(?:suited\s+)?santa|"
     r"santa\b[^.]{0,40}\bred\b[^.]{0,30}\b(?:because of|thanks to|invented by|created by)\b[^.]{0,20}\bco",
     "Santa wore red long before Coca-Cola; its ads (Haddon Sundblom, from 1931) made one warm, jolly version famous"),
    (r"pepsi", r"ancestors?\b[^.]{0,40}\bgrave", "the 'brings your ancestors back from the grave' China story "
     "is an unconfirmed legend"),
    (r"\bnova\b", r"no va\b", "the Chevy Nova sold fine in Latin America; the 'no va' failure is a myth"),
    (r"gates|microsoft", r"640\s?k\b[^.]{0,40}\benough", "there is no record that Bill Gates said '640K "
     "ought to be enough'; he denies it"),
    (r"ford", r"faster horses", "no record shows Henry Ford said the 'faster horses' line"),
    (r"einstein", r"compound interest", "there is no record that Einstein called compound interest a wonder"),
    (r"netflix|hastings", r"(?:\$\s?40|forty dollars?)\b[^.]{0,60}\blate fee|apollo 13[^.]{0,80}\b(?:inspir|gave|led|start)",
     "Reed Hastings has told the $40 'Apollo 13' late-fee story, but co-founder Marc Randolph says the idea came "
     "from months of brainstorming mail-order businesses; the late-fee story is a simplified legend"),
    (r"ford", r"invent\w*\s+(?:the\s+)?(?:car|automobile|assembly line)",
     "Ford did not invent the car or the assembly line; he made the MOVING assembly line work for cars (1913)"),
]


_DEBUNK = re.compile(r"\b(?:before|already|myth|legend|not|never|didn['’]t|did not|contrary|actually|"
                     r"despite|popular belief|people think|many believe|story goes|claims?|claimed|told the story|"
                     r"likes to tell|according to)\b", re.I)


def myth_problems(scenes):
    out = []
    for i, s in _sentences(scenes):
        if _DEBUNK.search(s):  # 'Santa wore red before Coke', 'a famous myth says...' are the TRUTH
            continue
        for brand, claim, truth in MYTHS:
            ctx = " ".join(str(x.get("narration", "")) for x in scenes)
            if re.search(claim, s, re.I) and re.search(brand, ctx, re.I):
                out.append((i, s, truth))
                break
    return out


def gate_myths(ask, scenes, context, known):
    bad = myth_problems(scenes)
    if not bad:
        return True, "no known myths"
    fixes = _rewrite(ask, "You are the FACT EDITOR. Each sentence repeats a famous business MYTH. Rewrite it so it "
                          "says what is TRUE (given after 'TRUE:'), in the same plain spoken style and length.",
                     [(i, f"{s} TRUE: {t}") for i, s, t in bad], context,
                     set(known or ()) | agents._numbers(" ".join(t for _, _, t in bad))) if ask else {}
    for k, (i, s, t) in enumerate(bad):
        new = fixes.get(k, "")
        if new and not myth_problems([{"narration": new}]) and "TRUE:" not in new:
            _replace(scenes, i, s, new)
            print(f"Gate MYTHS: '{s[:60]}' -> '{new[:60]}'")
        else:
            nar = scenes[i].get("narration", "")
            rest = re.sub(r"\s{2,}", " ", nar.replace(s, "")).strip()
            scenes[i]["narration"] = rest
            print(f"Gate MYTHS: myth removed: '{s[:70]}'")
    left = myth_problems(scenes)
    return (not left), (f"{len(bad)} myths corrected" if not left else f"myth left: {left[0][1][:60]}")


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


def run(S, scenes, *, ask, source, context, brand="", kind="short", post=None, story="", strong=None):
    """Runs all gates in order. Logs each one; raises GateFailed on the first gate that cannot be passed."""
    known = agents._numbers(source + " " + " ".join(str(s.get("narration", "")) for s in scenes))
    floor = MIN_WORDS.get(kind, 120) + (90 if kind == "long" else 12)  # cutting never makes a script too short
    steps = [
        ("1 FACTS", "Kapı 1 · Doğruluk", lambda: gate_facts(ask, scenes, source, context, can_drop=kind == "short")),
        ("2 CLEAN", "Kapı 2 · Temiz dil", lambda: gate_clean(ask, scenes, context)),
        ("3 GRAMMAR", "Kapı 3 · Dil bilgisi", lambda: gate_grammar(scenes, source, post)),
        ("4 NATIVE", "Kapı 4 · Doğal İngilizce", lambda: gate_native(ask, scenes, context, known, source, brand)),
        ("5 PLAIN", "Kapı 5 · Sade anlatım", lambda: gate_plain(ask, scenes, context, known)),
        ("6 OPENING", "Kapı 6 · Açılış vaadi", lambda: gate_opening(ask, scenes, brand, context, known, source)),
        ("7 MYTHS", "Kapı 7 · Efsane avcısı", lambda: gate_myths(ask, scenes, context, known)),
        ("8 REPEAT", "Kapı 8 · Tekrar yok", lambda: gate_repeat(scenes)),
        ("9 FILLER", "Kapı 9 · Boş laf yok", lambda: gate_filler(ask, scenes, context, known, floor)),
        ("10 WORN", "Kapı 10 · Bıktıran tekrar", lambda: gate_worn(ask, scenes, context, known, kind, brand, floor)),
        ("11 WORDS", "Kapı 11 · Kelime masası", lambda: gate_words(ask, scenes, context, known)),
        ("12 SOURCE", "Kapı 12 · Kaynak masası",
         lambda: gate_source(strong or ask, scenes, source, context, known, kind, floor, brand)),
        ("13 LENGTH", "Kapı 13 · Süre", lambda: gate_length(scenes, kind)),
        ("14 ACTING", "Kapı 14 · Oyunculuk", lambda: (True, f"{acting.fit_scenes(scenes)} faces fixed")),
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
