"""Yayın kapısı - nothing leaves the house with a nonsense cover or a broken title.

    python prepublish.py short|long     checks output/ right before the upload and repairs what it can
                                        exit 0 = clean (maybe after repairs), 1 = blocked: the video stays unlisted ("hold")

Why it exists: on 15 Dec 2026 a cover said '$12 BILLION MILLION DOLLAR DAY' (a number and a phrase glued together), titles ended in
hashtags that phones cut off ('#bus...'), and the name plate was too small to read on a phone.

wording()  what is wrong with a few words (double scale words, money said twice, repeated words, loose ends, words nobody knows)
title()    a clean title, or the reasons why it cannot be one
gate()     everything together: title, backup titles, description, translations, words and sizes of the covers
"""
import glob
import gzip
import json
import os
import re
import sys

OUT = "output"
SCALE = r"(?:THOUSAND|MILLION|BILLION|TRILLION)"
STOP = {"THE", "A", "AN", "OF", "TO", "IN", "ON", "AT", "FOR", "AND", "OR", "BUT", "WITH", "BY", "FROM", "INTO", "ITS", "HIS", "HER", "THEIR", "THAT", "THIS", "IS", "WAS", "ARE", "WERE", "BE", "AS", "IT", "HE", "SHE", "THEY", "NOT", "NO", "WE",
        "YOU", "I", "MY", "YOUR", "OUR"}
LOOSE = {"THE", "A", "AN", "OF", "TO", "FOR", "AND", "OR", "BUT", "WITH", "BY", "FROM", "INTO", "ITS", "HIS", "HER", "THEIR", "BECAUSE", "THAN", "THAT", "MY", "YOUR", "OUR", "VS"}
MIN_PLATE = {False: 62, True: 92}        # letters of the name plate on a 1280x720 / 1080x1920 cover: below that a phone cannot show them
MIN_WORDS = {False: 84, True: 110}
GENERIC = {"INTERNATIONAL", "AMERICAN", "GENERAL", "NATIONAL", "UNITED", "FIRST", "ROYAL", "GREAT", "NEW", "BRITISH", "JAPANESE", "GERMAN", "WORLD"}
PLATE_MAX = 20                           # characters: a longer name is shortened or left out, never made small
_known = None


def _words(text):
    return re.findall(r"[A-Z]+(?:'[A-Z]+)?", str(text or "").upper().replace("\u2019", "'"))


def _stem(w):
    w = w.replace("'S", "").replace("'", "")
    if w.endswith("IES") and len(w) > 5:
        return w[:-3] + "Y"
    for end in ("INGS", "ING", "ED", "ES", "S"):
        if w.endswith(end) and len(w) - len(end) >= 3:
            return w[:-len(end)]
    return w


def _forms(w):
    """A word and what it can be made of: STOPPED -> STOP, MAKING -> MAKE, BIGGEST -> BIG, COPIED -> COPY."""
    w = w.replace("'S", "").replace("'", "")
    out = {w}
    for end in ("S", "ES", "ED", "D", "ING", "INGS", "ER", "ERS", "R", "RS", "EST", "ST", "LY", "NESS", "Y"):
        if w.endswith(end) and len(w) - len(end) >= 2:
            b = w[:-len(end)]
            out |= {b, b + "E"}
            if len(b) > 2 and b[-1] == b[-2]:
                out.add(b[:-1])
            if b.endswith("I"):
                out.add(b[:-1] + "Y")
    for pre in ("UN", "RE", "NON", "OVER", "OUT", "SUPER"):
        if w.startswith(pre) and len(w) - len(pre) > 3:
            out.add(w[len(pre):])
    return out


def vocabulary(*texts):
    """An English word list (library/words_en.txt.gz), the words of our own checked stories and the words of this story."""
    global _known
    if _known is None:
        here = os.path.dirname(os.path.abspath(__file__))
        try:
            with gzip.open(os.path.join(here, "library", "words_en.txt.gz"), "rt", encoding="utf-8") as fh:
                _known = {w.strip().upper().replace("'", "") for w in fh}
        except OSError:
            _known = set()
        for path in glob.glob(os.path.join(here, "library", "**", "*.story"), recursive=True):
            try:
                with open(path, encoding="utf-8") as fh:
                    _known |= {w.replace("'", "") for w in _words(fh.read())}
            except OSError:
                pass
    return _known | {w.replace("'", "") for t in texts for w in _words(t)}


def wording(text, known=None):
    """What is wrong with these words? [] = nothing. known: vocabulary() to look for misspelt words."""
    t = " ".join(str(text or "").upper().replace("\u202f", " ").replace("\u00a0", " ").replace("\u2019", "'").split())
    bad = []
    if re.search(rf"\b{SCALE}S?\b\W+{SCALE}\b", t):
        bad.append("two scale words in a row (BILLION MILLION)")
    if re.search(rf"\d\s*[KMB]\b\W+{SCALE}\b", t):
        bad.append("a short and a long scale word together (12B BILLION)")
    if re.search(r"[$\u20ac\u00a3]\s?[\d.,]+\s*(?:[KMB]\b|" + SCALE + r"\b)?[^\d$\u20ac\u00a3]{0,26}\b(?:DOLLARS?|EUROS?|POUNDS?|BUCKS)\b", t):
        bad.append("the currency is said twice ($ ... DOLLAR)")
    if re.search(r"[$\u20ac\u00a3]\s*(?:[$\u20ac\u00a3]|$|[A-Z])", t):
        bad.append("a currency sign without a number")
    if re.search(r"%\s*PERCENT\b", t):
        bad.append("per cent is said twice")
    if len(re.findall(rf"\b{SCALE}S?\b", t)) > 1 and len(re.findall(r"\d[\d.,]*", t)) < len(re.findall(rf"\b{SCALE}S?\b", t)):
        bad.append("more scale words than numbers")
    ws = _words(t)
    for a, b in zip(ws, ws[1:]):
        if a == b:
            bad.append(f"the same word twice ({a})")
            break
    stems = [_stem(w) for w in ws if w not in STOP and len(w) > 2 and not re.fullmatch(SCALE, w)]
    half = len(ws) // 2
    twin = len(ws) in (4, 6) and ws[half - 1] == ws[-1] and ws[:half - 1] != ws[half:-1]      # 'EAT MORE / DRIVE MORE' is a figure of speech
    twice = {s for s in stems if stems.count(s) > (2 if twin and s == _stem(ws[-1]) else 1)}
    if twice:
        bad.append("a word is repeated (" + ", ".join(sorted(twice)) + ")")
    end = re.sub(r"[^A-Z0-9']+$", "", t.split()[-1]) if t.split() else ""
    if (end in LOOSE and not re.search(r"[!?.]$", t)) or re.search(rf"\b{SCALE} DOLLAR$", t):
        bad.append(f"it breaks off ({end})")
    if known:
        odd = [w for w in ws if len(w) > 3 and w not in STOP and not _forms(w) & known]
        if odd:
            bad.append("unknown word (" + ", ".join(odd[:3]) + ")")
    return bad


def shorten(text, limit):
    """Cuts at the end of a word, never inside one, and leaves no loose end."""
    t = " ".join(str(text or "").split())
    if len(t) <= limit:
        return t
    t = t[:limit + 1].rsplit(" ", 1)[0]
    while t and _words(t) and _words(t)[-1] in LOOSE and " " in t:
        t = t.rsplit(" ", 1)[0]
    return t.rstrip(" ,;:-\u2013\u2014")


def clean_title(text, limit=100):
    """No hashtags, no strange blanks, no half words."""
    t = str(text or "").translate(str.maketrans({"\u00a0": " ", "\u2007": " ", "\u2009": " ", "\u202f": " ", "\u2010": "-", "\u2011": "-", "\u2012": "-"}))
    t = re.sub(r"(?<!\w)#(?!\d+\b)\w[\w-]*(?:\.{3}|\u2026)?", " ", t)           # '#business', '#bus...' ('C#' and '#1' stay)
    t = re.sub(r"\s+([,.!?:;])", r"\1", " ".join(t.split()))
    t = re.sub(r"(?<=[a-z]s)(['\u2019])s\b", r"\1", t)                         # 'De Beers's vaults' -> 'De Beers' vaults'
    t = re.sub(r"(?<=\d)\s?M\b(?!\w)", " Million", t) if re.search(r"[$\u00a3\u20ac]\d[\d.,]*\s?M\b", t) else t        # '$800 M' -> '$800 Million'
    t = re.sub(r"(?<=\d)\s?B\b(?!\w)", " Billion", t) if re.search(r"[$\u00a3\u20ac]\d[\d.,]*\s?B\b", t) else t
    t = re.sub(r"\b([Aa]) (?=[$\u00a3\u20ac]?(?:8|11\b|18\b))", r"\1n ", t)              # 'a $800' -> 'an $800'
    return shorten(t.rstrip(" #|-\u2013\u2014,:;"), limit)


def _ads(text):
    """Words that cost a video its advertising (the studio's list)."""
    try:
        import studio
        return studio.ad_words(str(text or ""))
    except Exception as e:  # noqa: BLE001
        print("ad word list not readable:", str(e)[:80])
        return []


def title_problems(text):
    """[] when a title may go out."""
    t = str(text or "")
    bad = ["a word advertisers avoid (" + ", ".join(_ads(t)) + ")"] if _ads(t) else []
    bad += [b for b in wording(t) if not b.startswith("a word is repeated") and not re.match(r"it breaks off \((WITH|FOR|TO|FROM|BY|INTO|THAT)\)", b)]      # ('... Not to Play With' is a whole sentence)
    if "#" in re.sub(r"#\d", "", t):
        bad.append("a hashtag in the title")
    if len(t) < 12:
        bad.append("too short")
    if len(t) > 90:
        bad.append(f"too long ({len(t)} characters, phones show about 60)")
    if t.count('"') % 2 or t.count("(") != t.count(")"):
        bad.append("an open quotation mark or bracket")
    if sum(w.isupper() and len(w) > 3 and not re.fullmatch(SCALE, w) for w in re.findall(r"[A-Za-z]+", t)) > 2:
        bad.append("too many capital letters")
    if re.search(r"(?:\.{3}|\u2026)\s*$|[:,\-\u2013\u2014]\s*$", t):
        bad.append("it breaks off")
    return bad


def plate(name):
    """The words of the small name plate: short enough to be big. '' = no plate."""
    n = " ".join(re.sub(r"[^A-Z0-9 &'.!+-]", "", str(name or "").upper().replace("\u2019", "'")).split())
    n = re.sub(r"^THE\s+(?=\S+\s\S+)|\s+(?:COMPANY|CORPORATION|INC\.?|CO\.?|LTD\.?|GROUP|INTERNATIONAL)$", "", n).strip()
    if len(n) > PLATE_MAX:
        parts = n.split()
        while len(parts) > 1 and len(" ".join(parts)) > PLATE_MAX:
            parts.pop()
        n = "" if len(parts) == 1 and parts[0] in GENERIC else " ".join(parts)
    n = n.rstrip(" &-+")
    return n if 2 <= len(n) <= PLATE_MAX and not (_words(n) and _words(n)[-1] in LOOSE) else ""


def safe_words(name, title=""):
    """Words for a cover that are always true and always read well; the last resort."""
    n = plate(name)
    return (n, "THE TRUE STORY") if n else ("THE TRUE", "STORY")


def cover_problems(rep, known=None):
    """rep: what covers.py measured while it painted: {line1, line2, name, plate_px, line1_px, line2_px, inside, tall}."""
    tall = bool(rep.get("tall"))
    bad = wording(f"{rep.get('line1', '')} {rep.get('line2', '')}", known)
    if rep.get("name") and rep.get("plate_px", 0) < MIN_PLATE[tall]:
        bad.append(f"the name plate is too small for a phone ({rep.get('plate_px', 0):.0f} px)")
    if len(str(rep.get("name") or "")) > PLATE_MAX:
        bad.append("the name plate has too many letters")
    for k in ("line1", "line2"):
        if rep.get(k) and rep.get(k + "_px", 0) < MIN_WORDS[tall]:
            bad.append(f"the words are too small ({rep[k]}: {rep.get(k + '_px', 0):.0f} px)")
    if rep.get("inside") is False:
        bad.append("words run out of the picture")
    return bad


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def gate(kind, out=OUT, repaint=None):
    """Checks and repairs output/. Returns (repairs, blocked). repaint(file, (line1, line2)) paints a cover again; it returns the new
    measurements or None."""
    path = os.path.join(out, "meta.json")
    meta = _load(path, None)
    if not isinstance(meta, dict):
        return [], ["meta.json is missing"]
    did, stop = [], []
    # the title: cleaned, else one of the checked backup titles
    now = clean_title(meta.get("title"))
    if now != meta.get("title"):
        did.append(f"title cleaned: {meta.get('title')!r} -> {now!r}")
    if title_problems(now):
        better = next((t for t in (clean_title(x) for x in meta.get("alt_titles") or []) if not title_problems(t)), "")
        short = shorten(now, 88)
        if better:
            did.append(f"title replaced ({'; '.join(title_problems(now))}): {better!r}")
            now = better
        elif not title_problems(short):
            did.append(f"title shortened: {short!r}")
            now = short
        elif plate(meta.get("name")) and not title_problems(f"The True Story of {meta['name']}"):       # never blocked for days: nobody may be looking
            now = clean_title(f"The True Story of {meta['name']}")
            did.append(f"title replaced by a plain one: {now!r}")
        else:
            stop.append("title: " + "; ".join(title_problems(now)))
    meta["title"] = now
    alts = [t for t in dict.fromkeys(clean_title(x) for x in meta.get("alt_titles") or []) if t and t != now and not title_problems(t)]
    if alts != (meta.get("alt_titles") or []):
        meta["alt_titles"] = alts
        did.append("backup titles cleaned")
    for lang, v in (meta.get("localizations") or {}).items():
        if isinstance(v, dict) and v.get("title") and clean_title(v["title"]) != v["title"]:
            v["title"] = clean_title(v["title"])
            did.append(f"title in {lang} cleaned")
    # the description: nothing half-finished, at most three hashtags
    desc = str(meta.get("description") or "")
    fixed = re.sub(r"(?im)^\s*(?:TODO|TBD|\[[^\]]*(?:insert|link|here)[^\]]*\]|\{[^}]*\}|undefined|null|none)\s*$\n?", "", desc)
    tags = re.findall(r"#\w+", fixed)
    for extra in tags[3:]:
        fixed = re.sub(re.escape(extra) + r"\b\s?", "", fixed, count=1)
    if fixed != desc:
        meta["description"] = fixed.strip()
        did.append("description cleaned")
    lines = fixed.strip().split("\n")
    if [b for b in wording(lines[0]) if "scale" in b or "currency" in b]:        # (the first line is what people see under the video)
        rest = [s for s in re.split(r"(?<=[.!?])\s+", lines[0]) if not [b for b in wording(s) if "scale" in b or "currency" in b]]
        meta["description"] = "\n".join(([" ".join(rest)] if rest else []) + lines[1:]).strip()
        did.append("a sentence with doubled money words left the description")
    # the covers
    rep_path = os.path.join(out, "cover_report.json")
    known = vocabulary(now, meta.get("name"), desc, " ".join(str(x) for x in meta.get("tags") or []))
    reps = _load(rep_path, {})
    for name in [n for n in ("thumbnail_a.jpg", "thumbnail_b.jpg", "thumbnail_short.jpg") if os.path.exists(os.path.join(out, n))]:
        rep = reps.get(name)
        bad = cover_problems(rep, known) if rep else ["nobody measured this cover"]
        tried = 0
        others = [tuple(c[:2]) for c in (meta.get("covers") or []) if len(c) >= 2]
        for words in others + [safe_words(meta.get("name"), now)]:
            if not bad or repaint is None:
                break
            if rep and words == (rep.get("line1"), rep.get("line2")):
                continue
            if wording(" ".join(words), known):
                continue
            tried += 1
            again = repaint(name, words)
            if again:
                did.append(f"{name} painted again ({'; '.join(bad)}): {' / '.join(words)}")
                rep, bad = again, cover_problems(again, known)
                reps[name] = again
        if bad and name == (meta.get("thumbnail") or name):
            stop.append(f"{name}: " + "; ".join(bad))
        elif bad:
            did.append(f"{name} is not used: {'; '.join(bad)}")
            os.remove(os.path.join(out, name))
    if reps:
        with open(rep_path, "w", encoding="utf-8") as fh:
            json.dump(reps, fh, indent=1, ensure_ascii=False)
    # blocked: it is uploaded, but nobody sees it before the owner has looked at it
    hold = [h for h in meta.get("hold") or [] if not str(h).startswith("yayın kapısı")]
    if not _ads(now + " " + str(meta.get("description") or "").split("\n")[0]):       # the studio held it for a word that is gone now
        hold = [h for h in hold if not str(h).startswith("başlıkta/açıklamada reklam dostu olmayan")]
    if stop:
        hold.append("yayın kapısı: " + " | ".join(stop)[:240])
    if hold or meta.get("hold"):
        meta["hold"] = hold
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=1, ensure_ascii=False)
    with open(os.path.join(out, "gate_report.json"), "w", encoding="utf-8") as fh:
        json.dump({"repairs": did, "blocked": stop}, fh, indent=1, ensure_ascii=False)
    return did, stop


def main():
    import covers
    kind = sys.argv[1] if len(sys.argv) > 1 else "long"
    did, stop = gate(kind, repaint=covers.repaint)
    print("PUBLISHING GATE:", "BLOCKED: " + " | ".join(stop) if stop else "open", ("; repaired: " + " | ".join(did)) if did else "")
    if stop:
        print("::error title=Publishing gate::" + " | ".join(stop)[:300])
    return 1 if stop else 0


if __name__ == "__main__":
    sys.exit(main())
