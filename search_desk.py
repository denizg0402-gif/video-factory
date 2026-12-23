"""Arama masası - what do people really type into YouTube about this story?

YouTube's own search box completes a word with the searches people make most ('monopoly' -> 'monopoly history',
'who invented monopoly'). This desk asks it (free, no key) for the story's name and hands the answers to the
packager (words for titles and the first line of the description) and to the tags. Never stops anything: no
network, no answer -> an empty list and everything works as before.
"""
import json
import re

import requests

URL = "https://suggestqueries.google.com/complete/search"
BAD = re.compile(r"\b(tamil|hindi|telugu|malayalam|bangla|urdu|marathi|kannada|arabic|spanish|espa\w*|deutsch|turkish|in english|esl|quiz|ppt|porn|sex\w*|nude|naked|kill\w*|murder|suicide|drug\w*|weapon|gun|scam|torrent|crack|hack|free download|"
                 r"mod|apk|cheat\w*|asmr|unboxing|gameplay|remix|lyrics|song|roblox|fortnite|minecraft|for kids|"
                 r"cartoon|reddit|near me|jobs?|careers|login|customer service|phone number|stock price|"
                 r"logo|channel|wikipedia|wiki|slogan|theme|intro|shirt|toys?|review|menu|recipe|price|buy|sell|coupon|election|trump|biden|war)\b", re.I)
GOOD = re.compile(r"\b(history|story|stories|documentary|rise|fall|fail\w*|collapse|bankrupt\w*|invent\w*|founder|"
                  r"founded|started|origin|explained|why|how|who|what|happened|scandal|mistake|secret|true)\b", re.I)


def _ask(query, country="US"):
    r = requests.get(URL, params={"client": "firefox", "ds": "yt", "hl": "en", "gl": country, "q": query}, timeout=12)
    r.raise_for_status()
    d = json.loads(r.content.decode("utf-8", "replace"))
    return [str(x) for x in d[1]] if isinstance(d, list) and len(d) > 1 and isinstance(d[1], list) else []


def clean(words, name):
    """Only searches that are really about this name, in plain English letters, and fit a business story."""
    from studio import ad_words
    key = re.findall(r"[a-z0-9]+", str(name).lower())
    out = []
    for s in words:
        s = " ".join(str(s).lower().split())
        if (not key or not all(k in s for k in key[:2]) or not re.fullmatch(r"[a-z0-9 '&.$-]{4,45}", s)
                or BAD.search(s) or ad_words(s) or s in out):
            continue
        out.append(s)
    return sorted(out, key=lambda s: 0 if GOOD.search(s) else 1)   # stable: the box's own order inside each group


def suggestions(name, topic="", limit=8):
    """The searches people make around this story, best first. [] when the search box does not answer."""
    name = " ".join(str(name or "").split())
    if not 2 <= len(name) <= 40:
        return []
    seen = []
    for q in (f"{name} history", f"how {name}", f"why {name}", name):
        try:
            seen += _ask(q)
        except Exception as e:  # noqa: BLE001
            print("Search desk: no answer:", str(e)[:80])
            if not seen:
                return []
            break
    out = clean(seen, name)[:limit]
    print("Search desk:", ", ".join(out) or "nothing that fits")
    return out


def prompt_line(found):
    """For the packager: real search phrases, to be used only where they fit the true story."""
    if not found:
        return ""
    return ("PEOPLE TYPE THIS INTO YOUTUBE (use such words in one or two titles and in the first sentence of the "
            "description when they fit the story, never as a bare keyword list): " + "; ".join(found[:8]) + "\n")
