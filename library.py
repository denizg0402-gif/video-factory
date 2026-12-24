"""Senaryo kütüphanesi - scripts written by hand and checked against their sources, used before any AI writer.

The daily AI writers are free models with small quotas: they pad, repeat and sometimes invent. The best videos of
the channel therefore come from this shelf. One text file per story in library/ ('L..' = long video, 'S..' =
Short). When the shelf is empty the AI writers take over again, automatically.

File format (see library/OKU.md):
  key: value lines, then 'facts:' with '- ...' lines, then chapters:
  == Chapter title | open question for the end of the chapter | did-you-know fact
  @ place; emotion; act=walk_in; prop=cash; fx=confetti; gag=jump; mood=night; extras=2; sign=TEXT; rival; joke; hide;
    chart=type,title,prefix,suffix: label:value,...; headline=Text|date
  The narration of the scene. {console}console makes a drawn console pop up exactly on the word 'console'.
"""
import datetime
import json
import os
import re

import prepublish
import objects

ROOT = os.path.dirname(os.path.abspath(__file__))
SHELF = os.path.join(ROOT, "library")
TRIES = os.path.join(ROOT, "library_tries.json")   # {file: failed tries}: a script that breaks 3 runs is skipped
MAX_TRIES = 3
ACTS = ("walk_in", "walk_across")
HATS, FACE = ("fedora", "cap", "top", "hardhat", "beanie"), ("mustache", "beard", "glasses")


# ---------------------------------------------------------------- reading
def _cast(text):
    """'male fedora mustache suit=#004b93 | rival: male cap' -> {'main': {...}, 'rival': {...}|None}"""
    def one(t):
        import rig
        look = {"mustache": False, "beard": False, "glasses": False, "hat": "none"}
        for w in t.split():
            if w in ("male", "female"):
                look["gender"], look["gender_checked"] = w, True
            elif w in HATS:
                look["hat"] = w
            elif w in FACE:
                look[w] = True
            elif w.startswith("suit="):
                look["suit_color"] = w[5:]
            elif w in rig.HAIRS + rig.FEMALE_HAIRS and w != "none":
                look["hair"] = w
        return look
    a, _, b = str(text or "male").partition("| rival:")
    return {"main": one(a), "rival": one(b) if b.strip() else None}


def _chart(text):
    head, _, pts = text.partition(":")
    typ, title, prefix, suffix = ([x.strip() for x in head.split(",")] + ["", "", "", ""])[:4]
    points = []
    for p in pts.split(","):
        label, _, val = p.rpartition(":")
        if label.strip():
            points.append({"label": label.strip(), "value": float(val)})
    return {"type": typ, "title": title, "prefix": prefix, "suffix": suffix, "points": points}


def _scene(head, text, last_place):
    parts = [p.strip() for p in head.split(";")]
    place = last_place if parts[0].lower() == "same" else parts[0]
    words, marks = objects.unmark(text)
    s = {"background": place, "image_prompt": place, "search": place, "narration": words, "emotion": "neutral",
         "show_character": True, "rival": False, "extras": 0, "action": "stand", "prop": None, "effect": None,
         "gag": None, "mood": "day", "sign_text": "", "joke": False, "chart": None, "pops": marks or None}
    for i, p in enumerate(parts[1:]):
        key, eq, val = p.partition("=")
        key, val = key.strip(), val.strip()
        if not eq:
            if key in ("joke", "rival"):
                s[key] = True
            elif key == "hide":
                s["show_character"] = False
            elif i == 0:
                s["emotion"] = key
            elif key:
                raise ValueError(f"unknown word '{key}' in: {head}")
        elif key == "chart":
            s["chart"] = _chart(val)
        elif key == "headline":
            t, _, date = val.partition("|")
            s["headline"] = {"text": t.strip(), "date": date.strip()}
        elif key == "extras":
            s["extras"] = int(val)
        elif key in ("act", "fx", "prop", "gag", "mood", "sign"):
            s[{"act": "action", "fx": "effect", "sign": "sign_text"}.get(key, key)] = val
        else:
            raise ValueError(f"unknown key '{key}' in: {head}")
    return s, place


def parse(text):
    d = {"alt": [], "covers": [], "facts": [], "chapters": [], "loc": {}, "src": []}
    place, head, body, in_facts = "", None, [], False

    def close():
        nonlocal head, body, place
        if head is not None:
            s, place = _scene(head, " ".join(body), place)
            d["chapters"][-1]["scenes"].append(s)
        head, body = None, []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("=="):
            close()
            in_facts = False
            t, c, f = ([x.strip() for x in line.strip("= ").split("|")] + ["", ""])[:3]
            d["chapters"].append({"title": t, "cliffhanger": c, "fact_box": f, "scenes": []})
        elif line.startswith("@"):
            close()
            head = line[1:].strip()
        elif d["chapters"]:
            body.append(line)
        elif in_facts and line.startswith("-"):
            d["facts"].append(line[1:].strip())
        else:
            key, _, val = line.partition(":")
            key, val = key.strip(), val.strip()
            if key == "facts":
                in_facts = True
            elif key == "alt":
                d["alt"].append(val)
            elif key == "cover":
                a, _, b = val.partition("/")
                d["covers"].append([a.strip(), b.strip()])
            elif key == "src":
                d["src"] = [x.strip() for x in val.split(";") if x.strip()]
            elif key in ("es", "pt", "fr", "de"):
                t, _, desc = val.partition(";;")
                d["loc"][key] = {"title": t.strip(), "description": desc.strip()}
            else:
                d[key] = val
    close()
    return d


def load(path):
    with open(path, encoding="utf-8") as fh:
        d = parse(fh.read())
    d["file"] = os.path.basename(path)
    return d


def files(kind=None, shelf=None):
    shelf = shelf or SHELF
    try:
        names = sorted(n for n in os.listdir(shelf) if n.endswith(".story"))
    except OSError:
        return []
    first = {"long": "L", "short": "S"}.get(kind)
    return [os.path.join(shelf, n) for n in names if not first or n.startswith(first)]


# ---------------------------------------------------------------- choosing
def _tries():
    try:
        with open(TRIES, encoding="utf-8") as fh:
            t = json.load(fh)
        return t if isinstance(t, dict) else {}
    except (OSError, ValueError):
        return {}


def entry(d):
    """The same line main.history_entry writes (without loading the voice packages)."""
    return f"{d.get('brand', '')} - {d.get('topic', '')}" + (f" [wiki:{d['wiki']}]" if d.get("wiki") else "")


def _used(d, used):
    import agents
    e = entry(d).lower()
    return agents.wiki_used(d.get("wiki"), used) or any(str(u).lower() == e for u in used)


def in_season(d, day):
    """'season: 12-10..12-25' = only between these days, every year. No season = always."""
    a, dots, b = str(d.get("season") or "").partition("..")
    if not dots:
        return None
    now = day.strftime("%m-%d")
    return a <= now <= b if a <= b else (now >= a or now <= b)


def publish_day():
    """The day viewers see the video (uploads run some hours before the publishing time)."""
    return datetime.datetime.now(datetime.timezone.utc).date()


def shelf(kind, used, day=None):
    """Ready stories in the order they will be used: this week's seasonal ones first, then file order."""
    day, tries, out = day or publish_day(), _tries(), []
    only = os.environ.get("SHELF_ONLY")      # rehearsals: exactly this script, told already or not
    if only:
        return [load(p) for p in files(kind) if os.path.basename(p).startswith(only)]
    for p in files(kind):
        try:
            d = load(p)
        except Exception as e:  # noqa: BLE001  (one broken file never stops the shelf)
            print("library: unreadable", os.path.basename(p), str(e)[:100])
            continue
        season = in_season(d, day)
        if season is False or _used(d, used) or int(tries.get(d["file"], 0)) >= MAX_TRIES:
            continue
        out.append((0 if season else 1, p, d))
    return [d for _, _, d in sorted(out, key=lambda x: (x[0], x[1]))]


def take(kind, used, day=None, seasonal=False):
    """The next finished script, or None. Counts the try: a script that keeps failing the final checks is left out
    after MAX_TRIES runs instead of blocking the channel. seasonal=True: only a story whose season is now."""
    if os.environ.get("NO_LIBRARY"):
        return None
    ready = [d for d in shelf(kind, used, day) if not seasonal or os.environ.get("SHELF_ONLY") or in_season(d, day or publish_day())]
    if not ready:
        return None
    d = ready[0]
    print(f"Library script: {d['file']} (try {note_try(d['file'])}, {len(ready)} on the shelf)")
    return d


def tries(name):
    return int(_tries().get(name, 0))


def note_try(name):
    t = _tries()
    t[name] = int(t.get(name, 0)) + 1
    try:
        with open(TRIES, "w", encoding="utf-8") as fh:
            json.dump(dict(list(t.items())[-60:]), fh, indent=1)
    except OSError as e:
        print("library: try not saved:", e)
    return t[name]


def sample(seed=0, avoid="", words=170):
    """A short passage from a finished script: the best teacher for the AI writers' voice. Never from the same brand."""
    ready = []
    for p in files("long"):
        try:
            d = load(p)
        except Exception:  # noqa: BLE001
            continue
        if str(avoid).lower().strip() and str(avoid).lower().split()[0] in (d.get("brand", "") + d.get("name", "")).lower():
            continue
        for c in d["chapters"][1:-1]:
            t = " ".join(s["narration"] for s in c["scenes"])
            if 90 <= len(t.split()) <= words + 60:
                ready.append(t)
    if not ready:
        return ""
    t = " ".join(ready[seed % len(ready)].split()[:words])
    t = t[:max(t.rfind(". "), t.rfind("? "), t.rfind("! ")) + 1] or t
    return ("A PASSAGE FROM ONE OF OUR FINISHED VIDEOS (another story: copy its voice, sentence length and dry humour, "
            "never its facts, names or phrases):\n\"" + t + "\"\n")


def packaging_examples(avoid="", n=4, seed=0):
    """Titles, cover words and descriptions of finished videos: what good packaging of this channel looks like."""
    rows = []
    for p in files():
        try:
            d = load(p)
        except Exception:  # noqa: BLE001
            continue
        if str(avoid).lower().strip() and str(avoid).lower().split()[0] in (d.get("brand", "") + d.get("name", "")).lower():
            continue
        rows.append(f"- STORY {d['topic']} | TITLES {' / '.join([d['title']] + d['alt'])} | COVER WORDS "
                    + " / ".join(f"{a} {b}".strip() for a, b in d["covers"]) + f" | DESCRIPTION {d['desc']} | QUESTION {d.get('q', '')}")
    rows = rows[seed % max(1, len(rows)):] + rows[:seed % max(1, len(rows))]
    return ("HOW OUR BEST VIDEOS ARE PACKAGED (other stories; learn the plainness and the pull, never copy):\n" + "\n".join(rows[:n]) + "\n") if rows else ""


def reserved():
    """History entries of all library stories: the AI story desk must not tell them first."""
    out = []
    for p in files():
        try:
            out.append(entry(load(p)))
        except Exception:  # noqa: BLE001
            continue
    return out


# ---------------------------------------------------------------- the shapes the two pipelines need
def _angle(d):
    import learn
    key = str(d.get("angle") or "THE RISE").strip().upper()
    return next((a for a in learn.ANGLES if a.upper().startswith(key)), learn.ANGLES[0])


def _pick(d):
    return {"topic": d["topic"], "brand": d.get("brand", ""), "wiki": d.get("wiki", ""), "facts": d["facts"],
            "sources": [{"title": t} for t in d["src"]], "niche": d.get("niche") or "business"}


def _describe(d):
    q = str(d.get("q") or "").strip()
    return (f"{q} \U0001F447\n\n" if q else "") + d.get("desc", "")


def _scenes(d):
    out = []
    for c in d["chapters"]:
        for k, s in enumerate(c["scenes"]):
            s = json.loads(json.dumps(s))
            import visuals
            s["chart"] = visuals.clean_chart(s["chart"]) if s.get("chart") else None
            if c.get("cliffhanger") and k == len(c["scenes"]) - 1:
                s["_pop_to"] = 3.3   # the closing question stands there
            out.append((c, s))
    return out


def as_short(d):
    scenes = [s for _, s in _scenes(d)]
    return {"title": prepublish.clean_title(d["title"], 95), "alt_titles": d["alt"], "topic": d["topic"], "brand": d.get("brand", ""),
            "name": d.get("name") or d.get("brand", ""), "angle": _angle(d), "hook_text": " ".join(d["covers"][0]),
            "covers": d["covers"], "description": _describe(d), "scenes": scenes, "cast": _cast(d.get("cast")),
            "tags": [t.strip() for t in d.get("tags", "").split(",") if t.strip()], "localizations": d["loc"],
            "sources": d["src"], "pick": _pick(d), "verify": [], "agent_notes": [], "producer": {}, "library": d["file"],
            "cover_objects": d.get("obj", "").split()}


def as_long(d):
    """(outline, chapters) exactly as the AI writers would hand them over."""
    chapters, scenes = [], _scenes(d)
    for c in d["chapters"]:
        chapters.append([s for cc, s in scenes if cc is c])
    q = d.get("q") or "What would you have done?"
    main_place = chapters[0][0]["background"]
    o = {"topic": d["topic"], "brand": d.get("brand", ""), "name": d.get("name") or d.get("brand", ""),
         "title": prepublish.clean_title(d["title"], 95), "alt_titles": d["alt"], "angle": _angle(d), "covers": d["covers"],
         "description": _describe(d), "tags": [t.strip() for t in d.get("tags", "").split(",") if t.strip()],
         "cast": _cast(d.get("cast")), "thumb_number": "", "thumb_texts": [" ".join(d["covers"][0]), d.get("name", "")],
         "thumb_badge": "TRUE STORY", "thumb_prompt": d.get("thumb") or main_place,
         "thumb_prompt_b": chapters[len(chapters) // 2][0]["background"], "thumb_query": main_place,
         "thumb_emotion": d.get("thumb_emotion") or "shocked", "pinned_comment": q,
         "chapters": [{"title": c["title"], "cliffhanger": c["cliffhanger"], "fact_box": c["fact_box"]}
                      for c in d["chapters"]],
         "sources": d["src"], "_pick": _pick(d), "agent_notes": [], "producer": {}, "localizations": d["loc"],
         "verify": [], "library": d["file"], "cover_objects": d.get("obj", "").split()}
    return o, chapters


# ---------------------------------------------------------------- checks (tests/library_test.py runs them on every change)
def problems(d, kind):
    """Everything that could make a script embarrassing: numbers the facts lack, unknown objects or props, wrong
    length, words the quality gates forbid."""
    import agents
    import covers
    import gates
    import props
    import rig
    import scene as scene_mod
    from studio import ad_words
    bad = []
    scenes = [s for c in d["chapters"] for s in c["scenes"]]
    words = sum(len(s["narration"].split()) for s in scenes)
    lo, hi = (1290, 1850) if kind == "long" else (125, 200)
    if not lo <= words <= hi:
        bad.append(f"{words} words (want {lo}-{hi})")
    if not d["facts"] or not d.get("topic") or not d.get("title") or not d.get("desc"):
        bad.append("facts/topic/title/desc missing")
    source = " ".join(d["facts"])
    known = agents._numbers(source)
    for s in scenes:
        t = s["narration"]
        if not agents._nums_ok(t, known):
            bad.append("number not in the facts: " + t[:90])
        if s["emotion"] not in rig.EMOTIONS:
            bad.append("emotion " + s["emotion"])
        if s["prop"] and s["prop"] not in props.PROPS:
            bad.append("prop " + s["prop"])
        if s["effect"] and s["effect"] not in props.EFFECTS:
            bad.append("effect " + s["effect"])
        if s["gag"] and s["gag"] not in scene_mod.GAGS:
            bad.append("gag " + s["gag"])
        if s["mood"] not in scene_mod.MOODS:
            bad.append("mood " + s["mood"])
        if s["action"] not in ACTS + ("stand",):
            bad.append("action " + s["action"])
        for m in s["pops"] or []:
            if not objects.exists(m[1]):
                bad.append("object " + m[1])
        if s["chart"] and not __import__("visuals").clean_chart(s["chart"]):
            bad.append("chart " + str(s["chart"])[:60])
        if s["rival"] and "rival:" not in d.get("cast", ""):
            bad.append("rival without a look")
        n = len(t.split())
        if not 6 <= n <= (60 if kind == "long" else 45):
            bad.append(f"scene of {n} words: {t[:50]}")
        if not s["background"] or len(s["background"]) > 80:
            bad.append("place: " + s["background"][:90])
        if "{" in t or "}" in t:
            bad.append("mark left in: " + t[:60])
    text = " ".join(s["narration"] for s in scenes)
    if gates.clean_problems(scenes, strong_only=True):
        bad.append("unclean words " + str(gates.clean_problems(scenes, strong_only=True))[:120])
    if ad_words(text):
        bad.append("ad-unfriendly words " + str(ad_words(text))[:100])
    for t in [d["title"]] + d["alt"]:
        if not 15 <= len(t) <= 70:
            bad.append(f"title length {len(t)}: {t}")
    for n in d.get("obj", "").split():
        if not objects.exists(n):
            bad.append("cover object " + n)
    if not d.get("obj"):
        bad.append("no cover object")
    if len(d["covers"]) < 2:
        bad.append("needs two covers")
    for a, b in d["covers"]:
        if (covers.clean(a), covers.clean(b)) != (a, b):
            bad.append(f"cover {a} / {b}")
        if max(len(a), len(b)) > 17:
            bad.append(f"cover too long {a} / {b}")
    for k in ("es", "pt", "fr", "de"):
        t = (d["loc"].get(k) or {}).get("title", "")
        if not 5 <= len(t) <= 100:
            bad.append(f"{k} title {len(t)}")
    if kind == "long":
        if not 6 <= len(d["chapters"]) <= 9 or any(len(c["scenes"]) < 2 for c in d["chapters"]):
            bad.append("chapters")
        for c in d["chapters"]:
            if len(c["title"]) > 34 or len(c["cliffhanger"].split()) > 10:
                bad.append("chapter card: " + c["title"] + " | " + c["cliffhanger"])
    return bad


if __name__ == "__main__":
    for p_ in files():
        d_ = load(p_)
        k_ = "long" if d_["file"].startswith("L") else "short"
        n_ = sum(len(s["narration"].split()) for c in d_["chapters"] for s in c["scenes"])
        print(f"{d_['file']:28s} {n_:5d} words, {sum(len(c['scenes']) for c in d_['chapters'])} scenes, "
              f"{len({s['background'] for c in d_['chapters'] for s in c['scenes']})} places")
        for b_ in problems(d_, k_):
            print("   !", b_)
