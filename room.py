"""Yazar odası - the automation's own writers' room.

How a good human team works, done by free models and checked by code:

  1. researcher   30+ checked facts (agents.deepen)
  2. two head writers from DIFFERENT model families each plan the story and write the whole script in one go, so the
     beginning knows the end (before 22 Dec 2026 one middling model wrote eight chapters one by one and six others
     rewrote them: many cooks, no taste)
  3. the ear      code that measures the text against the channel's own best scripts: sentence length, hard words,
     hype, numbers per sentence, repeated openings, dull stretches
  4. the fact judge (a model that did not write the text) holds every sentence against the research
  5. the table read: a third model reads both drafts as an impatient viewer, picks one and names its weak scenes
  6. the winner is rewritten where it is weak - only there - and goes through ear and fact judge again
  7. the exam: a blind comparison with a finished video of the channel. A script that is clearly worse is not made.

The scripts use the same file format as library/ (see library.py), so everything behind the writing desk is shared.
"""
import json
import os
import random
import re

import agents
import ear
import gates
import library
import llm
import objects
import props

# best first; casting.py replaces this list from its monthly audition (writers.json)
DEFAULT_WRITERS = ["gemini:gemini-3.8-flash", "openrouter:z-ai/glm-5.3:free", "gemini:gemini-3.7-flash",
                   "openrouter:nvidia/nemotron-3-ultra-550b-a55b:free", "gemini:gemini-3.6-flash",
                   "openrouter:prime-intellect/intellect-4:free", "gemini:gemini-3.5-flash",
                   "gemini:gemini-flash-latest"]
CAST_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "writers.json")
SIZE = {"long": {"chapters": "7", "scenes": "36-40", "per": "33-42", "words": (1380, 1560), "lo": 1250, "hi": 1850,
                 "facts": 20},
        "short": {"chapters": "1", "scenes": "8", "per": "18-26", "words": (165, 185), "lo": 138, "hi": 200, "facts": 6}}
_dead = set()


def writers():
    """Ranked model ids: the last audition's result, then the built-in list."""
    try:
        with open(CAST_FILE, encoding="utf-8") as fh:
            ranked = [str(x) for x in json.load(fh).get("ranked") or []]
    except (OSError, ValueError, AttributeError):
        ranked = []
    return [w for w in dict.fromkeys(ranked + DEFAULT_WRITERS) if w not in _dead]


def family(mid):
    m = mid.split(":", 1)[1].lower()
    return next((f for f in ("gemini", "gemma", "glm", "nemotron", "intellect", "gpt-oss", "qwen", "deepseek", "llama",
                             "mistral", "kimi", "flint", "particle") if f in m), m.split("/")[0])


def talk(prompt, check, order=None, temperature=0.9, avoid=(), tries=5):
    """(answer, model id): the first model in `order` whose answer passes `check` (which may return a cleaned value)."""
    last = "nobody was free"
    todo = [m for m in (order or writers()) if m not in _dead and family(m) not in avoid]
    for mid in todo[:tries]:
        try:
            text = llm.call_id(mid, prompt, temperature=temperature)
            val = check(text)
            if val:
                return val, mid
            last = f"{mid}: unusable answer"
        except Exception as e:  # noqa: BLE001
            last = f"{mid}: {str(e)[:140]}"
            if re.search(r"\b(429|404|400|401|402|403)\b|quota|rate limited", last):
                _dead.add(mid)   # used up or retired: not asked again in this run
        print("  room:", last)
    raise SystemExit("the writers' room is empty: " + last)


def as_json(ok):
    def go(text):
        d = llm.parse_json(text)
        return d if ok(d) else None
    return go


# ---------------------------------------------------------------- what the writers are told
VOICE = """THE VOICE OF THE CHANNEL
- You are a clever, calm friend who tells an unbelievable true story at dinner. Dry humour, never loud, never salesy.
- Many viewers are not native speakers. Everyday words only. Most sentences have 5 to 14 words, some have 3. Hardly any
  has more than 20. One idea per sentence. No semicolons, no dashes, no brackets.
- Every scene moves the story: somebody wants something, something is in the way, something happens. Its LAST sentence
  turns: a surprise, a dry remark, a small shock or an open question. Never a summary, never a moral.
- Show, do not label. Not "it was a huge disaster" but what exactly happened, to whom, and what they did next.
- Explain the business trick behind the story once, with ONE everyday picture (a toll bridge, a gym, a bakery), in words
  a twelve-year-old understands. Let that picture come back later, once or twice, when it means something new.
- Humour comes from true facts: understatement, irony, an absurd comparison. No puns, no exclamation marks, no emojis.
- At most one number in a sentence and two in a scene. Say what the number feels like ("a small house cost more").
- Talk to the viewer now and then: "You see," "Imagine that..." "Think about that for a second."
- Plain past tense. Introduce each person once with a full name and who they are. Few people, few places.
- FORBIDDEN: little did they know, fast forward, game-changer, iconic, revolutionary, phenomenon, empire, skyrocketed,
  the rest is history, in the world of, not just X but Y, it was not X, it was Y (more than once), "But here's the
  thing", "And that's when everything changed", lists of three adjectives, rhetorical questions one after the other,
  anything about "this video", chapters, charts or the screen, swear words, investment advice."""

TRUTH = """THE TRUTH
- Every fact, name, number, date, place and reaction must be on the FACT SHEET. If it is not there, it did not happen.
- Never invent feelings, dialogue, weather, laughing people, expert opinions or "critics said". You may imagine things only
  when it is obvious that you do ("Imagine that you are...").
- Legends are told as legends ("so the story goes", "as he told it later")."""

SHAPE_LONG = """THE SHAPE (long video, about 8 to 9 minutes)
- Chapter 1 is the cold open, 4 scenes: start inside the single most unbelievable true moment. Second scene: it gets
  stranger. Then a small comparison from daily life. Fourth scene: what the viewer will understand by the end - without
  giving the answer away.
- Then tell it in the order it happened. Each chapter answers the question that was left open and opens a new one.
- About two thirds in, things look settled - and then they turn.
- Last chapter: go back to the place or picture of the first scene and show that it now means something else. Give the
  viewer one thought to take home, in plain words, as a friend would. Last scene: ONE question the viewer can answer in
  five words, then "subscribe" with a small joke from this story."""

SHAPE_SHORT = """THE SHAPE (YouTube Short, about 55 seconds, 8 scenes)
- Scene 1, first sentence: the most unbelievable true thing, at most 14 words. No greeting, no date first.
- Scenes 2-3: who wanted what, and why it made sense. Scenes 4-6: what went wrong or was discovered; explain the trick with
  one everyday picture. Scene 7: the outcome with the best number. Scene 8: one short thought or question, and a last
  half-sentence that runs straight back into the first sentence of scene 1 (the Short plays in a loop)."""


def format_rules(kind):
    return f"""THE FORMAT (plain text, exactly like the example; no JSON, no markdown, no comments)
cast: male|female, then any of: fedora cap top beanie hardhat glasses mustache beard, hair: short side spiky bun long bob ponytail,
  suit=#hex | rival: the same (only if the story has an opponent). The main character stands for the person the story follows.
== Chapter title (2-5 words, curious) | open question for the end of the chapter (3-8 words, empty in the last one)
@ PLACE; EMOTION; options
narration of the scene ({SIZE[kind]['per']} words)
- PLACE: a cartoon background in under 80 characters: only the place, no people, no brand names, no text. Write "same" when
  the scene stays there. Come back to earlier places with exactly the same words. At most {'22' if kind == 'long' else '5'} different places.
- EMOTION of the main character, must fit the words: happy excited amazed(good surprise) shocked(bad surprise) worried angry sad
  smug(dry joke) thinking neutral. Change it often.
- options, separated by ";" and only when useful: act=walk_in or walk_across; prop=(one of {' '.join(props.PROPS)});
  fx=money_rain|confetti|sparkles|smoke|fire (rare); gag=jump|fall_over|spin|shiver|shrink (one scene in five);
  mood=warm|gold(success)|night|crisis|cold(failure); extras=1-3 (background people); rival (the opponent stands there too);
  joke (this scene ends on a punchline: the voice pauses){'''; chart=versus,Title,prefix,suffix: Name:12,Name:5 (once or twice
  in the video, only with numbers from the sheet)''' if kind == 'long' else ''}
- {{object}} directly before a word makes that object pop up when the word is spoken. One in nearly every scene, only from:
  {' '.join(sorted(set(objects.O) | set(props.PROPS)))}"""


def sheet(pick):
    return "FACT SHEET\n" + "\n".join(f"F{i + 1}. {f}" for i, f in enumerate(pick["facts"])) + "\n" + (
        "Small odd details (true, good for humour):\n" + "\n".join("- " + str(f) for f in pick.get("funny") or []) + "\n"
        if pick.get("funny") else "")


def body(d, facts=False):
    """The script part of a library file, as an example or for a rewrite."""
    out = [f"cast: {d.get('cast', 'male')}"]
    for c in d["chapters"]:
        out.append(f"\n== {c['title']}" + (f" | {c['cliffhanger']}" if c.get("cliffhanger") else ""))
        for s in c["scenes"]:
            out.append(scene_text(s))
    return "\n".join(out)


def scene_text(s):
    opts = [s["background"], s["emotion"]]
    for key, name in (("action", "act"), ("prop", "prop"), ("effect", "fx"), ("gag", "gag"), ("mood", "mood")):
        if s.get(key) and s[key] not in ("stand", "day", "none"):
            opts.append(f"{name}={s[key]}")
    if s.get("extras"):
        opts.append(f"extras={s['extras']}")
    opts += [k for k in ("rival", "joke") if s.get(k)]
    if s.get("chart"):
        c = s["chart"]
        pts = [(p["label"], p["value"]) if isinstance(p, dict) else p for p in c["points"]]
        opts.append(f"chart={c['type']},{c['title']},{c['prefix']},{c['suffix']}: " + ",".join(f"{a}:{b:g}" for a, b in pts))
    words = s["narration"].split()
    for m in sorted(s.get("pops") or [], key=lambda m: -m[0]):
        if m[0] < len(words):
            words[m[0]] = "{" + m[1] + "}" + words[m[0]]
    return "@ " + "; ".join(opts) + "\n" + " ".join(words)


def example(kind, avoid="", seed=0):
    """A finished script of the channel: the strongest teacher there is. Never one about the same brand."""
    pool = []
    for p in library.files(kind):
        try:
            d = library.load(p)
        except Exception:  # noqa: BLE001
            continue
        if not (agents._words(d.get("brand", "")) | agents._words(d.get("name", ""))) & agents._words(avoid):
            pool.append(d)
    if not pool:
        return ""
    d = pool[seed % len(pool)]
    return (f"EXAMPLE - a finished script of ours about another story ({d['topic']}). Learn its rhythm, its humour, how scenes end and "
            "how the picture comes back. Never copy its facts, jokes or phrases.\n<<<\n" + body(d) + "\n>>>\n")


def plan_prompt(pick, kind, name):
    n = SIZE[kind]
    return (f"You are the head writer of 'Boardroom Tales', a YouTube channel that tells true business stories as cartoons. Plan "
            f"{'an 8-9 minute video' if kind == 'long' else 'a 55-second YouTube Short'}.\n\nSTORY: {pick['topic']}\nViewers know it as: {name}\n\n"
            + sheet(pick) + "\n" + (SHAPE_LONG if kind == "long" else SHAPE_SHORT) + "\n\n"
            "Before you plan, ask yourself: Who is the ONE person or side we follow? What do they want? What is the moment nobody "
            "would believe? What did everybody in the room get wrong? Which everyday picture explains the trick? How can the last "
            "scene give the first scene a new meaning?\n"
            "Leave out facts that do not serve this story. No list of dates, no company history.\n"
            f"Return ONLY JSON: {{\"follow\": \"who and what they want\", \"moment\": \"the opening moment (fact numbers)\", \"question\": \"what the viewer "
            "wants to know until the end\", \"trick\": \"the business trick in one plain sentence\", \"picture\": \"the everyday picture for it\", "
            "\"turn\": \"the big turn\", \"ending\": \"how the last scene returns to the first\", "
            f"\"chapters\": [{{\"title\": \"2-5 words\", \"facts\": [1, 2], \"beats\": [\"what happens, step by step\"], \"ends_with\": \"the turn or question\"}}]}} "
            f"with exactly {n['chapters']} chapter(s)"
            + (", 5 to 6 beats each, and every fact number used in one chapter only." if kind == "long" else " and 8 beats, one for each scene."))


def write_prompt(pick, kind, name, plan, seed=0):
    n = SIZE[kind]
    return ("You are the head writer of 'Boardroom Tales'. Write the complete script of one video. It must be so good that a viewer who "
            "clicked by accident stays to the end.\n\n" + VOICE + "\n\n" + TRUTH + "\n\n" + (SHAPE_LONG if kind == "long" else SHAPE_SHORT) + "\n\n"
            + format_rules(kind) + "\n\n" + example(kind, pick.get("brand", "") + " " + name, seed)
            + (example("short", pick.get("brand", "") + " " + name, seed + 3) if kind == "short" else "")
            + f"\nNOW YOUR STORY: {pick['topic']}\nViewers know it as: {name} (say this name in the first scene)\n\n" + sheet(pick)
            + "\nYOUR PLAN\n" + json.dumps(plan, ensure_ascii=False, indent=1)
            + f"\n\nLENGTH: {n['words'][0]}-{n['words'][1]} spoken words in {n['scenes']} scenes. Shorter is a failure: use the facts, not filler.\n"
            "Write the whole script now, from 'cast:' to the last scene. Read every sentence aloud in your head: if a friend would not say it "
            "at dinner, write it again. Output only the script.")


# ---------------------------------------------------------------- reading what they wrote
NEAR = {"surprised": "amazed", "confused": "thinking", "proud": "smug", "nervous": "worried", "scared": "worried",
        "determined": "excited", "calm": "neutral", "curious": "thinking", "disappointed": "sad", "relieved": "happy",
        "frustrated": "angry", "sceptical": "thinking", "skeptical": "thinking", "serious": "neutral", "hopeful": "happy"}


def read_script(text, kind):
    """Model text -> library dict. Small slips (unknown words in the scene line) are repaired, not punished."""
    import rig
    import scene as scene_mod
    text = re.sub(r"```\w*", "", str(text)).replace("<<<", "").replace(">>>", "").replace("**", "")
    text = text.translate(str.maketrans({"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u2011": "-", "\u00a0": " "}))
    k = re.search(r"(?m)^\s*cast:", text)
    text = text[k.start():] if k else "cast: male\n" + text[max(0, text.find("==")):]
    lines = []
    for raw in text.splitlines():
        ln = raw.strip()
        if re.match(r"^#+ ", ln):
            ln = "== " + ln.lstrip("# ")
        if ln.startswith("@"):
            parts = [p.strip() for p in ln[1:].split(";") if p.strip()]
            place, rest, emo = parts[0][:80].rstrip(" .,") if parts else "same", [], None
            for p in parts[1:]:
                key, eq, val = p.partition("=")
                key, val = key.strip().lower(), val.strip()
                low = re.sub(r"\(.*?\)", "", key).strip()
                if not eq:
                    if low in rig.EMOTIONS or low in NEAR:
                        emo = emo or NEAR.get(low, low)
                    elif low in ("rival", "joke"):
                        rest.append(low)
                    continue
                v = val.lower().replace(" ", "_")
                if key in ("act", "action") and v in library.ACTS:
                    rest.append(f"act={v}")
                elif key == "prop" and v in props.PROPS:
                    rest.append(f"prop={v}")
                elif key in ("fx", "effect") and v in props.EFFECTS and v != "none":
                    rest.append(f"fx={v}")
                elif key == "gag" and v in scene_mod.GAGS and v != "none":
                    rest.append(f"gag={v}")
                elif key == "mood" and v in scene_mod.MOODS:
                    rest.append(f"mood={v}")
                elif key == "extras" and v.isdigit():
                    rest.append(f"extras={min(3, int(v))}")
                elif key == "chart":
                    try:
                        import visuals
                        if visuals.clean_chart(library._chart(val)):
                            rest.append(f"chart={val}")
                    except (ValueError, KeyError):
                        pass
                elif key == "emotion" and (v in rig.EMOTIONS or v in NEAR):
                    emo = NEAR.get(v, v)
            ln = "@ " + "; ".join([place, emo or "neutral"] + rest)
        elif not ln.startswith(("==", "cast:")):
            ln = re.sub(r"\{\s*([A-Za-z_ ]+?)\s*\}", lambda m: "{" + m.group(1).lower().replace(" ", "_") + "}"
                        if objects.exists(m.group(1).lower().replace(" ", "_")) else "", ln)
            ln = re.sub(r"\s*[\u2014\u2013]\s*|\s+-\s+", ", ", ln).replace(";", ",")
            ln = re.sub(r"\s*\(([^)]*)\)", r", \1,", ln).replace(",.", ".").replace(",,", ",")
            ln = re.sub(r"\s{2,}", " ", ln)
        lines.append(ln)
    d = library.parse("\n".join(lines))
    d["chapters"] = [c for c in d["chapters"] if c["scenes"]]
    for c in d["chapters"]:
        c["title"] = re.sub(r"^\s*(chapter\s*)?\d+[.:)]?\s*", "", c["title"], flags=re.I)[:34].strip()
        c["scenes"] = [s for s in c["scenes"] if len(s["narration"].split()) >= 4]
        if len(c["cliffhanger"].split()) > 10:
            c["cliffhanger"] = ""
    if d["chapters"]:
        d["chapters"][-1]["cliffhanger"] = ""
    if "rival:" not in d.get("cast", ""):
        for s in scenes_of(d):
            s["rival"] = False
    return d


def scenes_of(d):
    return [s for c in d["chapters"] for s in c["scenes"]]


def words_of(d):
    return sum(len(s["narration"].split()) for s in scenes_of(d))


def usable(kind):
    def go(text):
        d = read_script(text, kind)
        n, w = SIZE[kind], words_of(d)
        if not n["lo"] * 0.8 <= w <= n["hi"] * 1.1 or len(d["chapters"]) < (5 if kind == "long" else 1):
            print(f"  room: a draft of {w} words in {len(d['chapters'])} chapters is not usable")
            return None
        return d
    return go


# ---------------------------------------------------------------- the steps
def draft(pick, kind, name, mid, seed=0):
    """One writer plans and writes. Returns the script dict or None."""
    try:
        plan, _ = talk(plan_prompt(pick, kind, name), as_json(lambda p: isinstance(p.get("chapters"), list) and p["chapters"]),
                       order=[mid], temperature=0.8)
        d, _ = talk(write_prompt(pick, kind, name, plan, seed), usable(kind), order=[mid, mid], temperature=0.95)
    except SystemExit as e:
        print(f"  room: {mid} has no script ({str(e)[-120:]})")
        return None
    d.update(writer=mid, plan=plan, facts=pick["facts"])
    print(f"Room: {mid} wrote {words_of(d)} words, {len(scenes_of(d))} scenes, ear {ear.score(scenes_of(d)):.0f}")
    return d


def source_of(pick):
    return "\n".join(["- " + str(f) for f in pick["facts"]] + ["- " + str(f) for f in pick.get("funny") or []]
                     + [str(pick.get("source_text") or "")])


def known_numbers(pick):
    return agents._numbers(source_of(pick)) | agents._source_numbers(source_of(pick))


def refresh(scenes):
    """After a rewrite: objects whose word is gone disappear, positions are counted again."""
    for s in scenes:
        words, marks = s["narration"].split(), []
        for m in s.get("pops") or []:
            hits = [k for k, w in enumerate(words) if objects._norm(w) == m[2]]
            if hits:
                k = min(hits, key=lambda j: abs(j - m[0]))
                marks.append([k, m[1], m[2], len(words)])
        s["pops"] = marks or None


def judge(prompt, ok, writer=""):
    """An opinion from another model family than the writer's; only if nobody else is free, the normal order."""
    try:
        return talk(prompt, as_json(ok), order=sorted(writers(), key=lambda m: "gemini" not in m), temperature=0.3,
                    avoid={family(writer)} if writer else (), tries=3)[0]
    except SystemExit:
        return llm.ask(prompt, ok)


GEO = set("""africa african asia asian australia australian austria austrian belgium belgian brazil brazilian britain british canada
canadian chicago china chinese denmark danish dutch england english europe european finland finnish france french german germany
greece greek holland india indian ireland irish israel israeli italian italy japan japanese korea korean london mexican mexico moscow
netherlands norway norwegian paris poland polish portugal portuguese russia russian scotland scottish soviet spain spanish sweden
swedish swiss switzerland taiwan texas tokyo turkey turkish ukraine york california florida ohio boston seattle olympic olympics games
black christian catholic bible latin roman world internet monday tuesday wednesday thursday friday saturday sunday sir lady lord queen
president minister congress senate supreme court""".split())


def code_facts(d, pick):
    """[(scene, sentence, why)] found by code alone: numbers and names the research does not have."""
    src, known = source_of(pick), known_numbers(pick)
    out = []
    for i, s in ear.sentences(scenes_of(d)):
        odd = [x for x in gates.unknown_names(s, src, d.get("name", "") + " " + d.get("brand", "")) if x.lower() not in GEO]
        if not agents._nums_ok(s, known):
            out.append((i, s, "a number that is not on the fact sheet"))
        elif odd:
            out.append((i, s, "not in the research: " + ", ".join(odd)))
    return out


def numbered(d):
    out, k = [], 0
    for c in d["chapters"]:
        out.append(f"== {c['title']}" + (f" | {c['cliffhanger']}" if c.get("cliffhanger") else ""))
        for s in c["scenes"]:
            k += 1
            out.append(f"#{k}\n{scene_text(s)}")
    return "\n".join(out)


def spoken(d):
    out, k = [], 0
    for c in d["chapters"]:
        for s in c["scenes"]:
            k += 1
            out.append(f"#{k} {s['narration']}")
    return "\n".join(out)


READER = ("You are the TEST AUDIENCE of a YouTube channel with cartoon business stories: a 27-year-old who watches on the phone, is "
          "tired after work and leaves the moment it gets dull, confusing, preachy or sounds like a machine. You love clear, dry, "
          "clever storytelling where every sentence makes you want the next one. You are honest and hard to please.\n")


def table_read(ds, kind, writer=""):
    """Reads one or two drafts. Returns (index of the better one, [(scene number, problem, idea)], reason)."""
    texts = "\n\n".join(f"SCRIPT {'AB'[i]}\n{spoken(d)}" for i, d in enumerate(ds))
    pick_one = ('"better": "A or B: the one you would watch to the end", ' if len(ds) > 1 else "")
    prompt = (READER + f"Below {'are two scripts' if len(ds) > 1 else 'is a script'} for the same "
              f"{'8-minute video' if kind == 'long' else '55-second Short'}; every # is one scene.\n\n{texts}\n\n"
              + ("Decide which script is better: the opening, the pull from scene to scene, humour that really is funny, clearness, "
                 "the ending. Ignore small spelling details.\n" if len(ds) > 1 else "")
              + f"Then name the up to {9 if kind == 'long' else 4} weakest scenes{' of the better script' if len(ds) > 1 else ''}: where you would "
              "swipe away, where you did not understand something, where it repeats itself, where a joke falls flat, where a scene ends "
              "without a turn, where it sounds like an article. For each: what is wrong, and one concrete idea how to fix it with what the "
              "story already contains (no new facts).\n"
              f'Return ONLY JSON: {{{pick_one}"why": "one sentence", "weak": [{{"scene": 3, "problem": "...", "idea": "..."}}]}}')
    data = judge(prompt, lambda x: isinstance(x.get("weak"), list), writer)
    best = 1 if len(ds) > 1 and str(data.get("better", "A")).strip().upper().startswith("B") else 0
    weak = []
    for w in data["weak"]:
        try:
            n = int(re.sub(r"\D", "", str(w.get("scene"))) or 0)
        except (AttributeError, ValueError):
            continue
        if 1 <= n <= len(scenes_of(ds[best])):
            weak.append((n, str(w.get("problem") or "")[:200], str(w.get("idea") or "")[:220]))
    return best, weak, str(data.get("why") or "")[:200]


def notes_for(d, pick, weak, kind):
    """Everything the writer has to repair, scene by scene (numbers from 1)."""
    by = {}
    for n, problem, idea in weak:
        by.setdefault(n, []).append(f"{problem} Idea: {idea}")
    for i, s, why in code_facts(d, pick):
        by.setdefault(i + 1, []).append(f"NOT TRUE OR NOT PROVEN: \"{s}\" ({why}). Only facts from the sheet.")
    for i, s, why in ear.flags(scenes_of(d)):
        by.setdefault(i + 1, []).append(f"\"{s}\": {why}.")
    for i, s in enumerate(scenes_of(d)):
        n = len(s["narration"].split())
        if n > (62 if kind == "long" else 40):
            by.setdefault(i + 1, []).append(f"{n} words are too many for one picture: shorten it or tell only half of it.")
    return by


def rewrite(d, pick, by, kind, name, mid, extra=()):
    """The writer repairs only the scenes with notes. The result is taken when code finds it better. Returns True/False."""
    if not by and not extra:
        return False
    scs, w = scenes_of(d), words_of(d)
    notes = "\n".join(f"#{n}: " + " | ".join(x) for n, x in sorted(by.items()))
    n = SIZE[kind]
    size = ("" if n["words"][0] * 0.96 <= w <= n["words"][1] * 1.06 else
            f"The script has {w} spoken words but needs {n['words'][0]}-{n['words'][1]}: "
            + ("add scenes where the story has more to give, with unused facts from the sheet. A new scene gets the number of the scene before "
               "it plus a letter (#12a).\n" if w < n["words"][0] else "make scenes shorter.\n"))
    prompt = ("You are the head writer of 'Boardroom Tales'. The table read of your script is over. Rewrite the scenes below so that every note "
              "is solved and the scene is better than before: more concrete, funnier, with a turn at its end. Do not just swap words.\n\n"
              + VOICE + "\n\n" + TRUTH + "\n\n" + format_rules(kind) + "\n\n" + sheet(pick) + f"\nTHE SCRIPT ({name})\n" + numbered(d)
              + "\n\nNOTES\n" + notes + "\n" + size + "".join(f"- {x}\n" for x in extra)
              + "\nReturn ONLY the scenes you change, each with its number line, its @ line and its narration, exactly in the format of the "
              "script (#7, then @ ..., then the words). No other text.")

    def ok(text):
        found = {}
        for m in re.finditer(r"(?ms)^\s*#(\d+)([a-z]?)\s*\n(\s*@.*?)(?=^\s*#\d|\Z)", text.replace("```", "")):
            try:
                part = read_script("cast: male | rival: male\n== X\n" + re.sub(r"(?m)^\s*==.*$", "", m.group(3)), kind)
                sc = scenes_of(part)
            except Exception:  # noqa: BLE001
                continue
            if len(sc) == 1 and 1 <= int(m.group(1)) <= len(scs):
                found[(int(m.group(1)), m.group(2))] = sc[0]
        return found or None
    try:
        new, _ = talk(prompt, ok, order=[mid] + [m for m in writers() if m != mid], temperature=0.85, tries=3)
    except SystemExit as e:
        print("  room: no rewrite:", str(e)[-100:])
        return False
    before = json.dumps(d["chapters"])
    bad0, ear0 = len(code_facts(d, pick)), ear.score(scs)
    k, taken = 0, 0
    has_rival = "rival:" in d.get("cast", "")
    for c in d["chapters"]:
        out = []
        for s in c["scenes"]:
            k += 1
            n2 = new.get((k, ""))
            if n2 is not None:
                if n2["background"].lower() == "same":
                    n2["background"] = s["background"]
                n2["rival"] = n2["rival"] and has_rival
                s, taken = n2, taken + 1
            out.append(s)
            for (num, letter), add in sorted(new.items()):
                if num == k and letter:
                    if add["background"].lower() == "same":
                        add["background"] = s["background"]
                    add["rival"] = add["rival"] and has_rival
                    out.append(add)
                    taken += 1
        c["scenes"] = out
    bad1, ear1, w1 = len(code_facts(d, pick)), ear.score(scenes_of(d)), words_of(d)
    worse = bad1 > bad0 or ear1 < ear0 - 6 or not n["lo"] * 0.85 <= w1 <= n["hi"] * 1.08
    print(f"Room: {taken} scenes rewritten, ear {ear0:.0f} -> {ear1:.0f}, unproven {bad0} -> {bad1}, words {w} -> {w1}"
          + (" - NOT taken" if worse else ""))
    if worse:
        d["chapters"] = json.loads(before)
        return False
    return True


def fact_desk(d, pick, kind, name):
    """The judge holds every sentence against the research; wrong ones are corrected or cut (gates.gate_source)."""
    scs = scenes_of(d)
    old = [s["narration"] for s in scs]
    ask = lambda p, c: judge(p, c, d.get("writer", ""))  # noqa: E731
    ok, note = gates.gate_source(ask, scs, source_of(pick), pick["topic"], known_numbers(pick), "long", SIZE[kind]["lo"], name)
    for c in d["chapters"]:
        c["scenes"] = [s for s in c["scenes"] if str(s.get("narration", "")).strip()]
    changed = sum(a != s["narration"] for a, s in zip(old, scs))
    print(f"Room: fact judge - {note}")
    return ok, note, changed


def exam(d, kind, writer="", seed=0):
    """Blind comparison of the opening and one part from the middle with a finished video of the channel, in both orders.
    Returns the average lead in points (0 = just as good), or None when nobody could judge."""
    pool = []
    for p in library.files(kind):
        try:
            pool.append(library.load(p))
        except Exception:  # noqa: BLE001
            continue
    pool = [x for x in pool if x["topic"] != d.get("topic")]
    if not pool:
        return None
    ref = pool[seed % len(pool)]

    def cut(x):
        t = [s["narration"] for s in scenes_of(x)]
        if kind == "short":
            return " ".join(t)
        mid = len(t) // 2
        return " ".join(t[:6]) + "\n[...]\n" + " ".join(t[mid:mid + 5])
    leads = []
    for flip in (False, True):
        a, b = (cut(ref), cut(d)) if flip else (cut(d), cut(ref))
        prompt = (READER + "Two parts of two different videos of the same kind (the topics differ; judge only how well they are TOLD: pull, clearness, "
                  "rhythm, humour, human voice).\n\nTEXT 1\n" + a + "\n\nTEXT 2\n" + b + "\n\nGive each text 0-10 points, with halves. Use the whole "
                  'scale: 5 = I would leave, 7 = good, 9 = the best I heard this month.\nReturn ONLY JSON: {"text1": 7.5, "text2": 6, "why": "one sentence"}')
        try:
            x = judge(prompt, lambda v: isinstance(v.get("text1"), (int, float)) and isinstance(v.get("text2"), (int, float)), writer)
        except SystemExit:
            continue
        lead = float(x["text1"]) - float(x["text2"])
        leads.append(-lead if flip else lead)
    return sum(leads) / len(leads) if leads else None


def make(pick, kind, name, S=None, seed=None):
    """The whole way from facts to a finished script. Raises SystemExit when the result is not good enough."""
    seed = random.randrange(1000) if seed is None else seed
    if len(pick.get("facts") or []) < SIZE[kind]["facts"]:
        raise SystemExit(f"only {len(pick.get('facts') or [])} facts: too thin for the writers' room")

    def log(role, status, note):
        print(f"Room: {role}: {note}")
        if S is not None:
            S.log("content", role, status, note)
    order, drafts, seen = writers(), [], set()
    for mid in order:
        if len(drafts) >= 2 or len(seen) >= 5:
            break
        if mid in _dead or any(family(mid) == family(x["writer"]) for x in drafts):
            continue
        seen.add(mid)
        d = draft(pick, kind, name, mid, seed)
        if d:
            d.update(name=name, topic=pick["topic"], brand=pick.get("brand", ""))
            drafts.append(d)
    if not drafts:
        raise SystemExit("no writer delivered a script")
    log("Yazar odası", "ok", " | ".join(f"{x['writer'].split(':')[1]}: {words_of(x)} kelime, kulak {ear.score(scenes_of(x)):.0f}" for x in drafts))
    # an untrue or clumsy draft does not go to the table read when the other one is clearly cleaner
    if len(drafts) == 2:
        pts = [ear.score(scenes_of(x)) - 6 * len(code_facts(x, pick)) for x in drafts]
        if abs(pts[0] - pts[1]) > 45:
            drafts = [drafts[pts.index(max(pts))]]
    best, weak, why = table_read(drafts, kind, drafts[0]["writer"] if len(drafts) == 1 else "")
    d = drafts[best]
    log("Okuma provası", "ok", f"seçilen: {d['writer'].split(':')[1]} - {why}; {len(weak)} zayıf sahne")
    rewrite(d, pick, notes_for(d, pick, weak, kind), kind, name, d["writer"], ear.advice(scenes_of(d)))
    ok, note, _ = fact_desk(d, pick, kind, name)
    log("Doğruluk hakemi", "ok" if ok else "fail", note)
    for _ in range(2):  # what is still weak after the first repair
        again = notes_for(d, pick, [], kind)
        if not again and SIZE[kind]["lo"] <= words_of(d) <= SIZE[kind]["hi"] and ear.score(scenes_of(d)) >= 88:
            break
        if not rewrite(d, pick, again, kind, name, d["writer"], ear.advice(scenes_of(d))):
            break
    left = code_facts(d, pick)
    for i, s, _why in left:  # nothing unproven leaves the room
        gates._cut(scenes_of(d), i, s)
    refresh(scenes_of(d))
    lead = exam(d, kind, d["writer"], seed)
    pts = ear.score(scenes_of(d))
    d.update(ear=round(pts), exam=None if lead is None else round(lead, 1), words=words_of(d))
    log("Bitirme sınavı", "ok", f"kulak {pts:.0f}/100, kanalın en iyi videosuna göre fark {d['exam']}, {d['words']} kelime")
    if not ok or pts < 70 or (lead is not None and lead < -2.0) or not SIZE[kind]["lo"] <= d["words"] <= SIZE[kind]["hi"]:
        raise SystemExit(f"the script did not pass the exam (ear {pts:.0f}, lead {d['exam']}, words {d['words']}, facts ok: {ok})")
    return d
