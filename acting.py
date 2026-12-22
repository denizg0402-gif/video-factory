"""Acting director: the face must fit the words. The script writer picks an emotion per scene; this check
reads what the narrator actually says in that scene and fixes clear mismatches (a sweating, worried face on
good news confuses viewers and makes them leave). Pure code, no AI, so it never fails."""
import re

POS = re.compile(r"\b(record|records|success|successful|won|wins?|winning|profit|profits|profitable|boom(?:ed|ing)?|"
                 r"soar(?:ed|ing)?|skyrocket(?:ed|ing)?|loved?|bestsell(?:er|ing)|best-selling|hit|hits|saved?|"
                 r"comeback|breakthrough|genius|legend(?:ary)?|phenomenon|outlived|outlasted|classic|beloved|famous|celebrated?|doubled|tripled|triumph|"
                 r"thriv(?:e|ed|ing)|grew|growth|rich|richest|sold out|sell-out|overnight success|exploded|fortune|"
                 r"worked|paid off|cheered|crowds?|fans|biggest|icon(?:ic)?|millions of (?:fans|customers|copies)|"
                 r"brilliant|clever|smart|beloved|winner|perfect|jackpot|took off|went viral)\b", re.I)
NEG = re.compile(r"\b(fail(?:ed|ing|ure|s)?|bankrupt(?:cy)?|collaps(?:e|ed|ing)|crash(?:ed|es|ing)?|lost|losing|"
                 r"loss(?:es)?|debt|debts|fired|sued|lawsuit|scandal|disaster|mistake|blunder|closed|shut down|"
                 r"recall(?:ed)?|plung(?:e|ed)|died|death|crisis|panic(?:ked)?|rejected|refused|laughed at|mocked|"
                 r"doubt(?:ed|s)?|worr(?:y|ied)|risk(?:y)?|warning|broke|ruin(?:ed)?|flop(?:ped)?|nightmare|"
                 r"angry|furious|boycott|fine[ds]?|penalt(?:y|ies)|layoffs?|struggl(?:e|ed|ing)|desperate|"
                 r"embarrass(?:ing|ed|ment)?|axed|axing|slashed|laid off|vanish(?:ed)?|jobs? (?:cuts?|lost)|disappear(?:ed)?|humiliat(?:ed|ing)|backlash|outrage|dropped|fell|falling)\b", re.I)

POSITIVE = {"happy", "excited", "amazed"}
NEGATIVE = {"worried", "sad", "shocked", "angry"}
TO_POS = {"worried": "happy", "sad": "happy", "shocked": "amazed", "angry": "neutral"}
TO_NEG = {"happy": "worried", "excited": "worried", "amazed": "shocked"}


def valence(text):
    """+ for good news, - for bad news (count of clear words)."""
    t = str(text or "")
    return len(POS.findall(t)) - len(NEG.findall(t))


def fit_emotion(narration, emotion):
    """The emotion to use for this narration. Only CLEAR mismatches change; smug, thinking and neutral are
    left alone (a smug face before a fall is the joke of the format)."""
    v = valence(narration)
    e = str(emotion or "neutral").lower()
    if e in NEGATIVE and v >= 2:
        return TO_POS[e]
    if e in POSITIVE and v <= -2:
        return TO_NEG.get(e, e)
    if e == "shocked" and v >= 1:
        return "amazed"
    if e == "amazed" and v <= -1:
        return "shocked"
    return e


def fit_scenes(scenes):
    """Applies fit_emotion to every scene; returns the number of faces changed (logged)."""
    n = 0
    for i, s in enumerate(scenes):
        old = str(s.get("emotion") or "neutral").lower()
        new = fit_emotion(s.get("narration", ""), old)
        if new != old:
            s["emotion"] = new
            n += 1
            print(f"Acting director: scene {i + 1} '{old}' -> '{new}' ({str(s.get('narration', ''))[:60]})")
    if not n:
        print("Acting director: every face fits its scene")
    return n


def crowd_moods(main_emotion):
    """Background people react like the room would: cheering on good news, nervous on bad news."""
    e = str(main_emotion or "neutral").lower()
    if e in POSITIVE:
        return ["happy", "amazed", "neutral", "happy"]
    if e in NEGATIVE:
        return ["worried", "neutral", "sad", "thinking"]
    return ["neutral", "thinking", "happy", "neutral"]
