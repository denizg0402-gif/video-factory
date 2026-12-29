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
import time

import agents
import ear
import gates
import learn
import library
import llm
import objects
import prepublish
import props

# best first; casting.py replaces this list from its monthly audition (writers.json)
DEFAULT_WRITERS = ["openrouter:z-ai/glm-5.3:free", "gemini:gemini-3.8-flash", "openrouter:nvidia/nemotron-3-ultra-550b-a55b:free",
                   "gemini:gemini-3.6-flash", "gemini:gemini-3.7-flash", "openrouter:prime-intellect/intellect-4:free",
                   "openrouter:nvidia/nemotron-3.5-super-vl:free", "gemini:gemini-3.5-flash", "gemini:gemini-flash-latest",
                   llm.RESERVE]
CAST_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "writers.json")
SIZE = {"long": {"chapters": "7", "scenes": "36-40", "per": "33-42", "words": (1380, 1560), "lo": 1250, "hi": 1850,
                 "facts": 20},
        "short": {"chapters": "1", "scenes": "6", "per": "12-20", "words": (86, 102), "lo": 78, "hi": 112, "facts": 5}}      # spoken words: 35-40 seconds (owner, 24 Dec 2026)
_dead = set()    # used up for today or retired
_slow = {}       # {model: how often its answer did not come in time}
_clock = {"end": float("inf")}      # when the room has to be finished (make)
_crowd = set()   # these said 'too many people right now': worth a second visit when nobody delivers
_silent = {}     # {model: how often it gave an empty answer in this run}
_busy = {}       # {model: when it may be asked again}: 'too many people right now' is no reason to wait in line
LAST = {"long": -4.5, "short": -4.0}   # the bar when no other good script is left (see bar)
PASS = {"long": -2.0, "short": -1.5}   # points a script may be behind the channel's best ones (blind, both orders)
HARD = {"long": 85, "short": 45}      # and this is the end of the whole room: a finished script of the shelf is better than no video today
MINUTES = {"long": 32, "short": 20}   # a script takes this long at most; then the best version so far goes to the exam
LOG = []   # why somebody could not write (for the rehearsal's report)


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


def talk(prompt, check, order=None, temperature=0.9, avoid=(), tries=5, effort="medium", limit=200):
    """(answer, model id): the first model in `order` whose answer passes `check` (which may return a cleaned value)."""
    last = "nobody was free"
    todo = list(dict.fromkeys(m for m in (order or writers()) if m not in _dead and family(m) not in avoid))
    todo.sort(key=lambda m: _busy.get(m, 0) > time.time())   # busy ones only when nobody else is free
    for mid in todo[:tries]:
        if time.time() > _clock["end"]:
            raise SystemExit("the writers' room has used up its time")
        try:
            text = llm.call_id(mid, prompt, temperature=temperature, timeout=limit, **({} if effort == "medium" else {"effort": effort}))
            val = check(text)
            if val:
                return val, mid
            last = f"{mid}: unusable answer"
        except Exception as e:  # noqa: BLE001
            last, whole = f"{mid}: {str(e)[:140]}", str(e)
            today = re.search(r"per-day|per day|PerDay|daily|out of quota", whole)
            if "neurons" in whole:                # (Cloudflare: the free amount of the day is gone)
                _dead.add(mid)
            # (27 Dec 2026: read from the whole message. In the shortened one the word 'temporarily' of writers with long names was cut off,
            # and a writer who was busy for a minute counted as gone for the day)
            elif not today and (re.search(r"temporar|high demand|overloaded", whole) or re.search(r"\b(503|502|500|504)\b|timed out", last)):
                _busy[mid] = time.time() + 420
                _crowd.add(mid)
                if "timed out" in last:           # a slow thinker may be slow once; the second time the others go on without him
                    _slow[mid] = _slow.get(mid, 0) + 1
                    if _slow[mid] >= 2:
                        _dead.add(mid)
            elif re.search(r"\b(429|404|400|401|402|403)\b|quota|rate limited", last):
                _dead.add(mid)   # used up or retired: not asked again in this run
            elif "empty answer" in last:      # (25 Dec 2026: one model thought for minutes and said nothing, eight times in a row)
                _silent[mid] = _silent.get(mid, 0) + 1
                if _silent[mid] >= 2:
                    _dead.add(mid)
        print("  room:", last)
        LOG.append(last)
    raise SystemExit("the writers' room is empty: " + last)


SMALL = ["groq:openai/gpt-oss-120b", "groq:openai/gpt-oss-20b", "groq:qwen/qwen3.8-27b"]


def small(prompt, check, temperature=0.4):
    """Jobs with short texts (pictures, single checks) go to Groq: its own daily allowance, so the few calls of the big
    writers are kept for writing and reading."""
    return talk(prompt, check, order=SMALL + writers(), temperature=temperature, tries=6)


def as_json(ok):
    def go(text):
        d = llm.parse_json(text)
        return d if ok(d) else None
    return go


# ---------------------------------------------------------------- what the writers are told
VOICE = """HOW WE TELL A STORY
- You are a clever, calm friend who tells an unbelievable true story at dinner. Dry humour, never loud, never salesy.
- Everyday words, because many viewers are not native speakers. Complete sentences that hang together: but, so, because, then, until.
  Most have 6 to 14 words, now and then one has 3. It must never sound like a telegram, a list or an article. No semicolons, dashes, brackets.
- A scene is one small moment: the situation, what happens, and a last sentence that turns it - a surprise, a dry remark, a small shock.
  Facts that do not cause each other do not share a scene. Leave out half of the facts. Every sentence must earn its place: if it only
  fills the space or says again what we know, it goes.
- The listener always knows who wants what and why the next thing happens. When something needs explaining, explain it before it matters.
- Explain the trick behind the story once with an everyday comparison that works EXACTLY like the real thing, step by step, so that a child gets
  it. Find your own. If no exact one exists, explain it plainly. It may come back once at the end.
- Keep them listening: every second scene leaves a small question in the listener's head (who? why? what now?) that is answered a little later,
  never in the same sentence. Now and then put the listener in the chair of the person who has to decide ("You have one week and no money").
- Change the pace: after two normal sentences a very short one. The strongest word stands at the end of its sentence.
- Humour comes from true facts, said plainly, and then you stop. No puns, no exclamation marks, no explained jokes.
- At most one number in a sentence and two in a scene.
- Simple past tense. Introduce a person once, with the full name and who they are. Few people, few places.
- FORBIDDEN: little did they know, fast forward, game-changer, iconic, revolutionary, phenomenon, empire, skyrocketed, exploded, masterclass,
  the rest is history, not just X but Y, "But here's the thing", "changed everything", "Think about that", lists of three adjectives, two questions
  in a row, "this video", swear words, investment advice, morals ("this shows that...").

THE DIFFERENCE
AN ARTICLE  Hoover required several forms and strict deadlines, hoping that many customers would give up.
US          First you had to send in your receipt. Then you got a form. Then you got a voucher. Then you had to suggest three dates. And then
            Hoover could say no to all of them.
A TELEGRAM  He invented a weak glue. Nobody wanted it. A colleague used it for bookmarks.
US          What he got was so weak that you could pull it off with one finger. For five years he told everybody in the building about it. They were
            very polite. Nobody wanted it. Then a colleague had a problem in church.
AN ARTICLE  Console makers earn money through licensing fees.
US          You see, a games console hardly makes money. The games do, because every company that wants to sell a game has to pay the owner of the
            console. It is like owning the only bridge into a city. You charge every truck.
A MORAL     This shows that success can make companies blind.
US          When the news is bad, everybody checks. When the news is too good, nobody does."""

TRUTH = """THE TRUTH
- Every fact, name, number, date, place and reaction must be in the ARTICLE or on the FACT SHEET. If it is not there, it did not happen.
- Never invent feelings, dialogue, weather, laughing people, expert opinions or "critics said". You may imagine things only
  when it is obvious that you do ("Imagine that you are...").
- Legends are told as legends ("so the story goes", "as he told it later")."""

SHAPE_LONG = """THE SHAPE (long video, 8 to 9 minutes)
- Chapter 1 is the cold open, 4 scenes: start inside the single most unbelievable true moment. Second scene: it gets
  stranger. Then a small comparison from daily life. Fourth scene: what the viewer will understand by the end - without
  giving the answer away.
- Tell it in things one can SEE, because toy figures act every sentence out: a person does something with a thing. Not "demand
  increased", but "people stood in line around the block". Abstract sentences are rare guests, at most one in a scene.
- Then tell it in the order it happened. Each chapter answers the question that was left open and opens a new one.
- About two thirds in, things look settled - and then they turn.
- Last chapter: go back to the place or picture of the first scene and show that it now means something else. Give the
  viewer one thought to take home, in plain words, as a friend would. Last scene: ONE question the viewer can answer in
  five words, then "subscribe" with a small joke from this story."""

SHAPE_SHORT = """THE SHAPE (YouTube Short, 35 to 40 seconds, 6 scenes)
- It is short, so nothing may be there that the story can live without. Tell the shortest version that still makes a friend say "no way".
- One video answers ONE question. The first sentence opens it, nothing else is told, and when it is answered the video is over.
- Every sentence is something one can SEE: a person does something with a thing (toy figures will act it out). Not "demand increased",
  but "people stood in line around the block". Not "they had doubts", but "they sent it back".
- Use only 4 or 5 facts: the ones that make ONE story. Everything else stays on the sheet, also when it is interesting.
- Scene 1: the strangest true thing somebody DID, in a first sentence of 7 to 13 words that anybody understands without knowing the story.
- HOLD THE REASON BACK. Scene 1 shows the act and never says why; the viewer stays to find out. The reason comes in scene 4 or 5, not before.
  If scene 1 already tells everything, he swipes on.
- Scene 2 (seconds 5 to 15) is where most viewers leave, so the story starts there at once: one person wants something and does something.
  Never a statistic, never background, never "millions of people do this every year": a number that proves the story comes later.
  (Measured on our KFC Short: half of the viewers left while scene 2 gave numbers; the rest stayed from the moment "So why chicken?" was asked.)
- Scenes 2-4 climb: every scene is stranger than the one before (three steps are best). If the facts name somebody who laughed, refused or warned, let
  him do it on the screen; never invent him. Then the reason, once, so simply that a child gets it. Scene 5: how it
  ended, with the best number or the best joke. Scene 6: one short thought or question, and a last unfinished half-sentence that runs
  straight into the first sentence of scene 1, because the Short plays in a loop."""


def format_rules(kind):
    if kind == "short":
        return ("FORMAT: plain text, exactly 6 paragraphs with an empty line between them. One paragraph is one scene (one picture on the screen) of 12 to 22 "
                "words. No headings, no numbers in front, no stage directions, nothing else.")
    return ("FORMAT: plain text. A chapter starts with a line '== Title | Question' (title: 2-5 plain, curious words; question: the open question at the "
            "end of the chapter, 3-8 words; the last chapter has none). Under it the scenes: one paragraph is one scene (one picture on the screen) of 30 "
            "to 44 words, with an empty line between the paragraphs. No stage directions, nothing else.")


DIRECTOR = """You are the DIRECTOR of a cartoon channel. The script is finished; you decide what each scene looks like. You never change a word.
For every scene write one line:
#NUMBER | PLACE | EMOTION | OPTIONS | OBJECTS
- PLACE: a cartoon background in under 75 characters, matching what is told and its time. Only the place: no people, no brand names, no words on
  signs. Scenes that happen in the same place get exactly the same text; come back to places. At most {places} different places.
- EMOTION of the main character while he tells it: happy excited amazed (GOOD surprise) shocked (BAD surprise) worried angry sad smug (dry joke)
  thinking neutral. Follow the words, change often, never the same three times in a row.
- OPTIONS, separated by commas, only when useful, or "-": walk_in | walk_across | prop=X (X one of {props}) | fx=money_rain or confetti or sparkles or
  smoke or fire (rare) | gag=jump or fall_over or spin or shiver or shrink (one scene in five) | mood=warm or gold (success) or night or crisis or cold
  (failure) | extras=1..3 (people in the background) | rival (the opponent is there too) | joke (the scene ends on a dry punchline)
- OBJECTS: one or two things that pop up on the screen when their word is spoken, written NAME>WORD. NAME comes from the list below, WORD is one word
  copied from that scene (phone>pager means: when the voice says "pager", a phone appears). At least two of three scenes get one: the pictures must
  show what the voice says. If nothing from the list fits, write "-". The list: {objects}
First line of your answer: cast: male or female, then what fits the person this story follows: fedora cap top beanie hardhat glasses mustache beard, one
hair word (short side spiky bun long bob ponytail), suit=#hexcolour | rival: the same for the opponent (leave "| rival:" out when there is none).
{chart}Answer with these lines only.

{sample}
THE SCRIPT
"""


def director_sample(avoid=""):
    """A few scenes of a finished video with the lines its director wrote."""
    for p in library.files("long"):
        try:
            d = library.load(p)
        except Exception:  # noqa: BLE001
            continue
        if agents._words(d.get("brand", "") + " " + d.get("name", "")) & agents._words(avoid):
            continue
        said, lines = [], []
        for k, s in enumerate(scenes_of(d)[3:10], 1):
            opts = [s["action"]] if s["action"] != "stand" else []
            opts += [f"{b}={s[a]}" for a, b in (("prop", "prop"), ("effect", "fx"), ("gag", "gag")) if s.get(a)]
            opts += [f"mood={s['mood']}"] if s["mood"] != "day" else []
            opts += [f"extras={s['extras']}"] if s["extras"] else []
            opts += [x for x in ("rival", "joke") if s.get(x)]
            said.append(f"#{k} {s['narration']}")
            lines.append(f"#{k} | {s['background']} | {s['emotion']} | {', '.join(opts) or '-'} | "
                         + (", ".join(f"{m[1]}>{m[2]}" for m in s.get("pops") or []) or "-"))
        return "EXAMPLE (another story)\n" + "\n".join(said) + "\nits lines:\n" + "\n".join(lines) + "\n"
    return ""


def sheet(pick, full=True):
    """What the writers may know: the checked facts and, for the people who write, the whole article they come from - a good
    writer finds the telling detail and the reason behind it himself."""
    art = str(pick.get("article") or "")[:42000] if full else ""
    return ("THE ARTICLE (everything true is in here or in the facts below; read it like a detective: who wanted what, why did it seem clever, what did "
            "they overlook, which small detail would you tell a friend?)\n<<<\n" + art + "\n>>>\n\n" if art else "") + "FACT SHEET\n" + "\n".join(f"F{i + 1}. {f}" for i, f in enumerate(pick["facts"])) + "\n" + (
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


def plain(d, kind="long"):
    """Only the words: chapters and paragraphs."""
    out = []
    for c in d["chapters"]:
        if kind == "long":
            out.append(f"== {c['title']}" + (f" | {c['cliffhanger']}" if c.get("cliffhanger") else ""))
        out += [s["narration"] for s in c["scenes"]]
    return "\n\n".join(out)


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
        if "S01_" in p:             # (its second scene is made of numbers, and that is where its viewers left: no model for writers)
            continue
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
            "which facts we left out. Never copy its facts, comparisons, jokes or phrases.\nTHE FACTS WE HAD\n" + "\n".join("- " + f for f in d["facts"])
            + "\nTHE STORY WE MADE OF THEM\n<<<\n" + plain(d, kind) + "\n>>>\n\n")


def plan_prompt(pick, kind, name):
    n = SIZE[kind]
    return (f"You are the head writer of 'Boardroom Tales', a YouTube channel that tells true business stories as cartoons. Plan an 8-9 minute video.\n\n"
            f"STORY: {pick['topic']}\nViewers know it as: {name}\n\n" + sheet(pick) + "\n" + SHAPE_LONG + "\n\n"
            "Before you plan, ask yourself: Who is the ONE person or side we follow? What do they want? What is the moment nobody would believe? What did "
            "everybody in the room get wrong? Which everyday picture explains the trick to a child? How can the last scene give the first scene a new meaning?\n"
            "Leave out facts that do not serve this story. No list of dates, no company history. Plain words, no marketing language.\n"
            "Return ONLY JSON: {\"follow\": \"who, and what they want\", \"moment\": \"the opening moment\", \"question\": \"what the viewer wants to know until "
            "the end\", \"trick\": \"the business trick in one plain sentence\", \"picture\": \"the everyday picture for it, step by step\", \"turn\": \"the big turn\", "
            "\"ending\": \"how the last scene returns to the first\", \"chapters\": [{\"title\": \"2-5 words\", \"facts\": [1, 2], \"beats\": [\"what happens, step by "
            f"step\"], \"ends_with\": \"the open question\"}}]}} with exactly {n['chapters']} chapters, 5 to 6 beats each; a fact number appears in one chapter only.")


def write_prompt(pick, kind, name, plan, seed=0):
    n = SIZE[kind]
    who = pick.get("brand", "") + " " + name
    more = "".join(example("short", who, seed + k) for k in ((2, 4, 6) if kind == "short" else ()))
    return ("You are the head writer of 'Boardroom Tales', a YouTube channel that tells true business stories as cartoons. The best way to learn our "
            "voice is to see what we make of a pile of facts.\n\n" + example(kind, who, seed) + more + VOICE + "\n\n" + TRUTH + "\n\n"
            + (SHAPE_LONG if kind == "long" else SHAPE_SHORT) + "\n\n" + learn.openings(kind) + format_rules(kind)
            + f"\n\nNOW YOUR STORY: {pick['topic']}\nViewers know it as: {name} (this name is said in the first scene)\n\n" + sheet(pick)
            + ("\nYOUR PLAN\n" + json.dumps(plan, ensure_ascii=False, indent=1) + "\n" if plan else "")
            + "\nWork like this, silently: Decide whom we follow and what they want. Find the moment nobody would believe. Choose the facts that make ONE "
            "story and drop the rest. Tell it once in your head from start to end, as if to a friend. Write it down. Then read every sentence aloud: does it "
            "follow from the one before, would a friend say it, does the scene end with a turn? Repair what fails.\n"
            + f"LENGTH: {n['words'][0]}-{n['words'][1]} spoken words"
            + (f" in {n['scenes']} scenes. Shorter is a failure: unfold what happened, never pad.\n" if kind == "long" else ".\n")
            + "Output only the finished narration.")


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
    """Words as they are said aloud (ear.spoken): what counts is the time a script takes."""
    return sum(ear.spoken(s["narration"]) for s in scenes_of(d))


def read_words(text, kind):
    """Plain narration (chapters and paragraphs) -> library dict without pictures yet."""
    text = re.sub(r"```\w*", "", str(text)).replace("<<<", "").replace(">>>", "").replace("**", "").strip()
    text = re.sub(r"(?m)^\s*#{1,3}\s+", "== ", text)
    if "==" in text and kind == "long":
        text = text[text.index("=="):]
    out = []
    for block in re.split(r"\n\s*\n|\n(?=\s*==)|(?<=\n)(?=\s*==)", text):
        lines = [x.strip() for x in block.strip().splitlines() if x.strip()]
        while lines and lines[0].startswith("=="):
            if kind == "long":
                out.append(lines[0])
            lines.pop(0)
        words = re.sub(r"^\s*(?:#?\d+[.):]\s+|scene\s*\d+\s*[:.-]?\s*|\[[^\]]*\]\s*|[-*]\s+)", "", " ".join(lines), flags=re.I).strip().strip('"')
        chatter = re.match(r"(?i)^(here is|here's|here you go|sure|title:|word count|\(?\d+ (?:spoken )?words)", words) or (
            words.endswith(":") and len(words.split()) < 14)
        if chatter:
            words = re.sub(r"(?i)^(here is|here's|here you go|sure)[^.:!]*[:!]\s*", "", words) if len(words.split()) > 14 else ""
        if out and words and not out[-1].startswith("==") and (words[0].islower() or len(words.split()) < 6) and len(words.split()) < 16:
            out[-1] += " " + words   # a dangling half sentence belongs to the scene before it
            continue
        if len(words.split()) >= 4:
            out.append("@ same; neutral\n" + words)
    if kind == "short" or not out or not out[0].startswith("=="):
        out.insert(0, "== The Story")
    return read_script("cast: male\n" + "\n".join(out), kind)


def usable(kind):
    def go(text):
        d = read_words(text, kind)
        n, w = SIZE[kind], words_of(d)
        if not n["lo"] * 0.8 <= w <= n["hi"] * 1.12 or len(d["chapters"]) < (5 if kind == "long" else 1) \
                or not (5 if kind == "short" else 24) <= len(scenes_of(d)) <= (8 if kind == "short" else 56):
            print(f"  room: a draft of {w} words, {len(scenes_of(d))} scenes, {len(d['chapters'])} chapters is not usable")
            return None
        return d
    return go


# ---------------------------------------------------------------- the director: pictures for finished words
PLACES = {"long": 24, "short": 5}


def settle_places(chapters, cap):
    """Every new place costs one AI picture, and the day has about forty. With too many places the story stays longer where it is."""
    chapters = [c["scenes"] if isinstance(c, dict) else c for c in chapters]
    seen = lambda: {s["background"] for c in chapters for s in c}  # noqa: E731
    for step in (2, 3, 1):
        for c in chapters:
            for k in range(1, len(c), step):
                if len(seen()) <= cap:
                    return
                old, new = c[k]["background"], c[k - 1]["background"]
                if old != new and sum(s["background"] == old for x in chapters for s in x) == 1:
                    c[k]["background"] = c[k]["image_prompt"] = c[k]["search"] = new


def direct(d, kind):
    """Places, faces, props and pop-up objects for the finished words. Code takes only what is allowed; what the model leaves out is filled in
    by simple rules, so a script never fails because of its pictures."""
    import acting
    scs = scenes_of(d)
    chart = ("When a scene compares two to five numbers that are all said in it, add one line for it (at most two in the script): chart #NUMBER | versus | Short "
             "title | prefix like $ or empty | suffix like M or % or empty | Name:12, Name:5\n" if kind == "long" else "")
    cap = PLACES[kind]
    order = DIRECTOR.format(places=cap, props=" ".join(props.PROPS), chart=chart, objects=" ".join(sorted(set(objects.O) | set(props.PROPS))),
                            sample=director_sample(d.get("name", "")))
    lines, got = spoken(d).split("\n"), {"rows": {}, "text": ""}

    def whole(text):
        rows = {int(m.group(1)): [x.strip() for x in m.group(2).split("|")]
                for m in re.finditer(r"(?m)^\s*\**#(\d+)\**\s*\|(.+)$", text)}
        good = [k for k, v in rows.items() if 1 <= k <= len(scs) and len(v) >= 3 and len(v[0]) > 5]
        return {"rows": {k: rows[k] for k in good}, "text": text} if len(good) >= 0.9 * len(scs) else None
    try:  # a good director sees the whole film at once
        got, _ = talk(order + "\n".join(lines), whole, order=sorted(writers(), key=lambda m: "gemini" not in m), temperature=0.6, tries=4)
        lines = []
    except SystemExit as e:
        print("  room: no big director free, the small ones share the work:", str(e)[-80:])
    for a in range(0, len(lines), 13):  # a dozen scenes at a time: short enough for the small models
        part = lines[a:a + 13]
        used = list(dict.fromkeys(v[0] for v in got["rows"].values() if v and v[0]))
        more = (f"(This is a later part of the same story about {d.get('name', '')}. No cast line. Places used so far - come back to them whenever it fits, word "
                f"for word: {' / '.join(used)})\n" if used else f"(The story is about {d.get('name', '')}.)\n")

        def ok(text, part=part):
            rows = {int(m.group(1)): [x.strip() for x in m.group(2).split("|")]
                    for m in re.finditer(r"(?m)^\s*\**#(\d+)\**\s*\|(.+)$", text)}
            good = [k for k, v in rows.items() if a < k <= a + len(part) and len(v) >= 2 and len(v[0]) > 5]
            return {"rows": {k: rows[k] for k in good}, "text": text} if len(good) >= 0.8 * len(part) else None
        try:
            new, _ = small(order + more + "\n".join(part), ok, 0.5)
        except SystemExit as e:
            print("  room: no director for this part, simple pictures:", str(e)[-80:])
            continue
        got["rows"].update(new["rows"])
        got["text"] += "\n" + new["text"]
    m = re.search(r"(?m)^\s*cast:.*$", got["text"])
    head = m.group(0).strip() if m else "cast: male glasses"
    place = "a modern office with large windows"
    for k, s in enumerate(scs, 1):
        row = got["rows"].get(k) or []
        row += [""] * (4 - len(row))
        place = re.sub(r"\s+", " ", row[0])[:78] if len(row[0]) > 5 and row[0].lower() != "same" else place
        emo = row[1] if row[1] else ("worried" if acting.valence(s["narration"]) < 0 else "happy" if acting.valence(s["narration"]) > 0 else "thinking")
        opts = [o.strip() for o in row[2].replace(";", ",").split(",") if o.strip() not in ("", "-")]
        opts = [f"act={o}" if o in library.ACTS else o for o in opts]
        part = read_script(head + "\n== X\n@ " + "; ".join([place, emo] + opts) + "\n" + s["narration"], kind)
        new = scenes_of(part)[0] if scenes_of(part) else None
        if new:
            marks, words = [], s["narration"].split()
            for x in row[3].split(","):
                obj, _, word = x.partition(">")
                obj, word = obj.strip().lower().replace(" ", "_"), objects._norm(word.strip().split(" ")[-1] if word.strip() else "")
                hit = next((n for n, w in enumerate(words) if word and objects._norm(w) == word), None)
                if objects.exists(obj) and hit is not None and all(abs(hit - q[0]) > 5 for q in marks):
                    marks.append([hit, obj, word, len(words)])
            s.update({q: v for q, v in new.items() if q != "narration"}, pops=sorted(marks) or None)
            if s["effect"] in ("confetti", "money_rain", "sparkles") and (s["emotion"] in ("sad", "worried", "angry", "shocked")
                                                                          or acting.valence(s["narration"]) < 0):
                s["effect"] = None   # no confetti over a bankruptcy
    d["cast"] = head.partition(":")[2].strip()
    if "rival:" not in d["cast"]:
        for s in scs:
            s["rival"] = False
    settle_places(d["chapters"], cap)
    known = agents._numbers(" ".join(d.get("facts") or []))
    for m in list(re.finditer(r"(?m)^\s*chart\s*#(\d+)\s*\|\s*(\w+)\s*\|([^|]*)\|([^|]*)\|([^|]*)\|(.+)$", got["text"]))[:2]:
        try:
            import visuals
            c = library._chart(f"{m.group(2)},{m.group(3).strip()},{m.group(4).strip()},{m.group(5).strip()}: {m.group(6)}")
            n = int(m.group(1))
            said = agents._numbers(scs[n - 1]["narration"])
            if visuals.clean_chart(c) and all(agents._nums_ok(f"{p['value']:g}", known) and agents._nums_ok(f"{p['value']:g}", said) for p in c["points"]):
                scs[n - 1]["chart"] = visuals.clean_chart(c)
        except (ValueError, IndexError, KeyError):
            continue
    return d


# ---------------------------------------------------------------- the steps
def draft(pick, kind, name, mid, seed=0):
    """One writer plans (long videos) and writes. Returns the script dict or None."""
    try:
        plan = None
        if kind == "long":
            plan, _ = talk(plan_prompt(pick, kind, name), as_json(lambda p: isinstance(p.get("chapters"), list) and len(p["chapters"]) >= 5),
                           order=[mid], temperature=0.8)
        d, _ = talk(write_prompt(pick, kind, name, plan, seed), usable(kind), order=[mid, mid], temperature=0.95, limit=540 if kind == "long" else 240)
    except SystemExit as e:
        print(f"  room: {mid} has no script ({str(e)[-160:]})")
        return None
    d.update(writer=mid, plan=plan, facts=pick["facts"])
    print(f"Room: {mid} wrote {words_of(d)} words, {len(scenes_of(d))} scenes, ear {ear.score(scenes_of(d)):.0f}")
    return d


def source_of(pick):
    return "\n".join(["- " + str(f) for f in pick["facts"]] + ["- " + str(f) for f in pick.get("funny") or []]
                     + [str(pick.get("article") or pick.get("source_text") or "")])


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


def judge(prompt, ok, writer="", strict=False):
    """An opinion from another model family than the writer's; only if nobody else is free, the normal order (never when
    strict: a small model praises everything)."""
    try:
        return talk(prompt, as_json(ok), order=sorted(writers(), key=lambda m: "gemini" not in m), temperature=0.3,
                    avoid={family(writer)} if writer else (), tries=3)[0]
    except SystemExit:
        if strict:
            raise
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
    flip = len(ds) == 2 and random.random() < 0.5   # the first text read has an advantage: chance decides who that is
    ds = ds[::-1] if flip else ds
    texts = "\n\n".join(f"SCRIPT {'AB'[i]}\n{spoken(d)}" for i, d in enumerate(ds))
    pick_one = ('"better": "A or B: the one you would watch to the end", ' if len(ds) > 1 else "")
    prompt = (READER + f"Below {'are two scripts' if len(ds) > 1 else 'is a script'} for the same "
              f"{'8-minute video' if kind == 'long' else '40-second Short'}; every # is one scene.\n\n{texts}\n\n"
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
    return (1 - best if flip else best), weak, str(data.get("why") or "")[:200]


STATS = re.compile(r"\b(per ?cent|percent|%|on average|every year|each year|a year|worldwide|around the world)\b|\b(million|billion|thousand)s?\b", re.I)
ACTOR = re.compile(r"\b(he|she|they|him|her|his|you)\b|\b(man|woman|men|women|boy|girl|brothers?|sisters?|scientist|founder|owner|boss|manager|student|farmer|baker|inventor|engineer|"
                   r"couple|family|friend|worker|driver|teacher|doctor|king|queen|lawyer|chef|cook|seller|salesman|mechanic)\b", re.I)


def early(d, kind):
    """Seconds 5 to 15 of a Short, where most viewers leave (measured on 27 Dec 2026): {scene number: [what is wrong]}."""
    scs = scenes_of(d)
    if kind != "short" or len(scs) < 3:
        return {}
    by, one, two = {}, scs[0]["narration"], scs[1]["narration"]
    n = ear.spoken(one)
    if n > 22:
        by.setdefault(1, []).append(f"{n} spoken words before the story moves on: 18 are the most. Cut what the viewer does not need yet.")
    names = re.search(r"(?<=[a-z,] )[A-Z][a-z]{2,}", two)
    if STATS.search(two) and not ACTOR.search(two):
        by.setdefault(2, []).append("Seconds 5 to 15 give a statistic, and that is where viewers swipe away. Start the story here instead: one person wants something "
                                    "and does something. The number may come later, as the proof.")
    elif not ACTOR.search(two) and not names:
        by.setdefault(2, []).append("Nobody does anything in this scene. Seconds 5 to 15 decide who stays: show one person who wants something and does something.")
    return by


def swipe(d, kind):
    """The thumb test: a judge hears the first sentences one at a time, as on a phone, and says where he would swipe away.
    Returns {scene number: [note]} for the two weakest places."""
    lines, count = [], 0
    for i, s in ear.sentences(scenes_of(d)):
        lines.append((i, s))
        count += len(s.split())
        if count >= (48 if kind == "short" else 110):
            break
    if len(lines) < 3:
        return {}
    text = "\n".join(f"{n}. {s}" for n, (_i, s) in enumerate(lines, 1))
    try:
        data = judge(READER + f"Your thumb is on the screen. This is how a {'Short' if kind == 'short' else 'long video'} begins, one sentence after the other:\n\n{text}\n\n"
                     "Hear them one at a time; at every sentence you know only what came before. For EVERY sentence give 'stay' from 0 (I swipe now) to 10 (I must hear the "
                     "next one). A sentence that only informs, repeats, or answers everything gets 5 or less. For the weak ones say in a few words what was missing.\n"
                     'Return ONLY JSON: {"s": [{"n": 1, "stay": 7, "why": "..."}]}',
                     lambda v: isinstance(v.get("s"), list) and len(v["s"]) >= len(lines) - 1, d["writer"])
    except SystemExit:
        return {}
    marks = []
    for x in data["s"]:
        try:
            n, stay = int(x["n"]), float(x["stay"])
        except (KeyError, TypeError, ValueError):
            continue
        if 1 <= n <= len(lines) and stay <= 6:
            marks.append((stay, n, str(x.get("why") or "")[:160]))
    by = {}
    for stay, n, why in sorted(marks)[:2]:
        i, s = lines[n - 1]
        by.setdefault(i + 1, []).append(f"Viewers swipe away at \"{s}\" ({why}). Say something here that opens a question or moves the story, or cut the sentence.")
    print(f"Room: thumb test: {len(marks)} of {len(lines)} sentences at the beginning are weak" + (f", scenes {sorted(by)}" if by else ""))
    return by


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
    for n, notes in early(d, kind).items():
        by.setdefault(n, []).extend(notes)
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
              + VOICE + "\n\n" + TRUTH + "\n\n" + sheet(pick) + f"\nTHE SCRIPT ({name}), scene by scene\n" + spoken(d)
              + "\n\nNOTES\n" + notes + "\n" + size + "".join(f"- The whole script: {x}\n" for x in extra)
              + f"\nReturn ONLY the scenes you change, each on its own line as '#7 the new narration of scene 7' ({SIZE[kind]['per']} words each). No other text.")

    def ok(text):
        found = {}
        for m in re.finditer(r"(?ms)^\s*\**#(\d+)([a-z]?)\**[ .:)]*\s*(.+?)(?=^\s*\**#\d|\Z)", text.replace("```", "")):
            try:
                sc = scenes_of(read_words(re.sub(r"(?m)^\s*(==|@).*$", "", m.group(3)).replace("\n", " "), "short"))
            except Exception:  # noqa: BLE001
                continue
            if len(sc) == 1 and 1 <= int(m.group(1)) <= len(scs) and 7 <= len(sc[0]["narration"].split()) <= (75 if kind == "long" else 45):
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
    for c in d["chapters"]:
        out = []
        for s in c["scenes"]:
            k += 1
            if (k, "") in new:
                s, taken = dict(s, narration=new[(k, "")]["narration"]), taken + 1
            out.append(s)
            for (num, letter), add in sorted(new.items()):
                if num == k and letter:
                    out.append(add)
                    taken += 1
        c["scenes"] = out
    bad1, ear1, w1 = len(code_facts(d, pick)), ear.score(scenes_of(d)), words_of(d)
    # (26 Dec 2026: 101 -> 129 -> 140 words, and a good script failed the exam only because it had become too long)
    worse = bad1 > bad0 or ear1 < ear0 - (10 if w > n["hi"] >= w1 else 6) or w1 < n["lo"] * 0.85 or (w1 > n["hi"] and w1 >= w)
    print(f"Room: {taken} scenes rewritten, ear {ear0:.0f} -> {ear1:.0f}, unproven {bad0} -> {bad1}, words {w} -> {w1}"
          + (" - NOT taken" if worse else ""))
    if worse:
        d["chapters"] = json.loads(before)
        return False
    return True


LEANS = re.compile(r"(?i)(it|its|they|their|them|he|his|him|she|her|this|that|these|those|both|then|instead|one|everyone)\b")


def trim(d, kind):
    """The last way to a shorter script: whole sentences go. A reader names the ones the story can do without, code makes sure that nothing
    leans on them and that it still sounds good. (Asked for a shorter text the writers often flattened all of it.) Returns how many went."""
    much = words_of(d) - SIZE[kind]["hi"]
    if much <= 0:
        return 0
    scs = scenes_of(d)
    lines = [ear.SENT.split(s["narration"].strip()) for s in scs]
    flat = [(i, j) for i, x in enumerate(lines) for j in range(len(x))]
    prompt = (f"Below is a finished narration for a {'short' if kind == 'short' else 'long'} video, sentence by sentence. It is about {much} words too long. Which sentences "
              "can be left out completely? The viewer must still understand who, what, why and the surprise at the end, and no sentence that stays may "
              "refer to something that is gone. Pick side facts and repetitions, never the turn of the story, never the first or the last sentence.\n\n"
              + "\n".join(f"{n}. {lines[i][j]}" for n, (i, j) in enumerate(flat, 1))
              + '\n\nReturn ONLY JSON: {"out": [numbers, the least important first, at most ' + str(4 if kind == "short" else 14) + "]}")

    def ok(text):
        got = llm.parse_json(text).get("out")
        return [int(x) for x in got if 1 < int(x) < len(flat)] or None
    try:
        out, _ = small(prompt, ok)
    except SystemExit:
        return 0
    gone, before = set(), ear.score(scs)
    for n in out:
        if words_of(d) <= SIZE[kind]["hi"]:
            break
        i, j = flat[n - 1]
        left = [x for k, x in enumerate(lines[i]) if (i, k) not in gone and k != j]
        after = next(((a, b) for a, b in flat[n:] if (a, b) not in gone), None)
        if (i, j) in gone or len(" ".join(left).split()) < 7 or after is None or LEANS.match(lines[after[0]][after[1]]):
            continue
        old, scs[i]["narration"] = scs[i]["narration"], " ".join(left)
        if ear.score(scs) < before - 8:
            scs[i]["narration"] = old
            continue
        gone.add((i, j))
        print(f"Room: left out for the length: {lines[i][j][:100]}")
    return len(gone)


FACTS = """You are the FACT JUDGE of a channel for TRUE stories. Below are the research and the script, sentence by sentence.
Report only sentences that are UNTRUE or INVENTED: a wrong or unproven event, number, date, name, place, quote, cause or reaction of real people; two facts
mixed up; a legend told as a fact; something that contradicts the research.
Leave alone: comparisons from daily life, "imagine...", the narrator's dry remarks and obvious jokes, simplifications that stay true, conclusions that clearly
follow from the research, questions to the viewer.
For each reported sentence give a corrected sentence with the same tone and about the same length that fits between its neighbours (or "" when the
whole sentence has to go).
"""


def fact_desk(d, pick, kind, name):
    """A model that did not write the text holds every sentence against the research. Wrong ones are corrected or cut.
    Returns (ok, note, changed)."""
    src, known = source_of(pick), known_numbers(pick)
    fixed = cut = left = 0
    total = len(ear.sentences(scenes_of(d)))
    for turn in range(2):  # the corrections are read again
        scs = scenes_of(d)
        rows = ear.sentences(scs)
        part = "\n".join(f"{k}. {s}" for k, (_, s) in enumerate(rows))
        try:
            data = judge(FACTS + f"\nSTORY: {pick['topic']}\nRESEARCH\n<<<\n{src[:52000]}\n>>>\n\nSCRIPT\n{part}\n\nReturn ONLY JSON: "
                         '{"wrong": [{"id": 4, "why": "what the research says", "fix": "..."}]}', lambda x: isinstance(x.get("wrong"), list), d.get("writer", ""))
        except SystemExit:
            try:  # no big reader free: the small ones, a part at a time with the paragraphs it is about
                found = gates.source_problems(lambda p, c: small(p, as_json(c))[0], scs, src, pick["topic"], size=16)
                data = {"wrong": [{"id": rows.index((i, s)), "why": w, "fix": f} for i, s, f, w in found if (i, s) in rows]}
            except SystemExit as e:
                return False, f"no judge was free: {str(e)[:80]}", fixed + cut
        bad = []
        for w in data["wrong"]:
            try:
                bad.append((*rows[int(w.get("id"))], re.sub(r"\s+", " ", str(w.get("fix") or "")).strip(), str(w.get("why") or "")[:110]))
            except (TypeError, ValueError, IndexError, AttributeError):
                continue
        left = 0
        for i, sent, fix, why in bad:
            fits = (fix and fix != sent and 3 <= len(fix.split()) <= len(sent.split()) * 1.8 + 6 and agents._nums_ok(fix, known) and not ear.HYPE.search(fix))
            if fits and gates._replace(scs, i, sent, fix):
                fixed += 1
                print(f"Room: fact judge: '{sent[:80]}' ({why}) -> '{fix[:80]}'")
            elif sent in scs[i]["narration"] and len(scs[i]["narration"].split()) - len(sent.split()) >= 8:
                gates._cut(scs, i, sent)
                cut += 1
                print(f"Room: fact judge cut: '{sent[:90]}' ({why})")
            else:
                left += 1
        if not bad:
            break
    note = f"{total} sentences held against the research: {fixed} corrected, {cut} cut, {left} open"
    print("Room: fact judge -", note)
    return left <= (1 if kind == "short" else 4), note, fixed + cut


EXAM_WHY = []   # what the examiners said last (the writer gets it when the script failed)


def bar(kind):
    """How far behind the channel's best ones a script may be. While hand-checked scripts are on the shelf, the strict bar holds. When the shelf is used
    up (some weeks from now), a true and well-sounding script that lost the comparison is still better than what comes next: the older team, whose
    scripts take no exam at all. So the bar goes down then, but only for scripts that sound good (28 Dec 2026)."""
    try:
        import main  # noqa: PLC0415
        if not library.shelf(kind, main.told()):
            return LAST[kind]
    except Exception as e:  # noqa: BLE001
        print("room: the shelf could not be read:", str(e)[:80])
    return PASS[kind]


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
    EXAM_WHY.clear()
    for flip in (False, True):
        a, b = (cut(ref), cut(d)) if flip else (cut(d), cut(ref))
        prompt = (READER + "Two parts of two different videos of the same kind (the topics differ; judge only how well they are TOLD: pull, clearness, "
                  "rhythm, humour, human voice).\n\nTEXT 1\n" + a + "\n\nTEXT 2\n" + b + "\n\nGive each text 0-10 points, with halves. Use the whole "
                  'scale: 5 = I would leave, 7 = good, 9 = the best I heard this month.\nReturn ONLY JSON: {"text1": 7.5, "text2": 6, "why": "one sentence"}')
        try:
            x = judge(prompt, lambda v: isinstance(v.get("text1"), (int, float)) and isinstance(v.get("text2"), (int, float)), writer, strict=True)
        except SystemExit:
            continue
        lead = float(x["text1"]) - float(x["text2"])
        leads.append(-lead if flip else lead)
        EXAM_WHY.append(f"{str(x.get('why') or '')[:260]} (your script was text {2 if flip else 1})")
    return sum(leads) / len(leads) if leads else None


LEXICON = re.compile(r"(?i)^(?:in \d{4},? )?(?:(?:[\w'&.-]+ ){1,5}(?:was|were|is) (?:started|founded|created|born|established|launched|set up|an? (?:american|british|online|company))\b|(?:[\w'&.-]+ ){1,4}(?:founded|started|established) (?:it|a|an|the|his|her|their)\b)")


def opening(d, pick, kind, name):
    """The first scene decides who stays, so it gets its own contest: two writers offer other first scenes, code throws out what is not
    proven, a judge who wrote none of them picks blind (the present one takes part). Returns True when a better one was found."""
    scs = scenes_of(d)
    now, second = scs[0]["narration"], scs[1]["narration"]
    lo, hi = (22, 48) if kind == "long" else (13, 28)
    prompt = ("You write openings for 'Boardroom Tales' (true business stories, told dry and calm). Below is the first scene of a script and what follows. Write 5 "
              "other first scenes. Each starts from a DIFFERENT true moment or detail of the fact sheet. The first sentence has at most 13 words, needs no "
              "knowledge, and is so strange, concrete and true that nobody scrolls on. The next sentences make it stranger but never answer it: the viewer must want to know how or why. The scene ends where scene 2 "
              f"can begin. {lo}-{hi} words each. Plain words. No question as the first sentence, no date first, no hype. The name '{name}' is said.\n\n"
              "EXAMPLES of our openings\n- This man owned ten percent of Apple. He sold it after twelve days. For 800 dollars.\n- In 1989, an American soft drink company bought "
              "seventeen submarines. It also bought a cruiser, a frigate and a destroyer. Nobody at Pepsi knew how to sail them. Nobody needed to. They were payment.\n"
              "- The best cooks in the world are afraid of a company that makes car tires. And that was the plan from the start.\n\n"
              + sheet(pick, full=False) + f"\nSCENE 1 NOW: {now}\nSCENE 2: {second}\n\nAnswer with 5 lines, each starting with a dash. Nothing else.")

    def ok(text):
        found = [re.sub(r"^\s*(?:[-*\u2022]|\d+[.)])\s*", "", x).strip().strip('"') for x in text.splitlines()
                 if re.match(r"^\s*(?:[-*\u2022]|\d+[.)])\s*\S", x)]
        return [x for x in found if lo - 4 <= len(x.split()) <= hi + 8] or None
    pool = [now]
    for mid in [d["writer"]] + [m for m in writers() if family(m) != family(d["writer"])][:2]:
        if len(pool) >= 9:
            break
        try:
            new, _ = talk(prompt, ok, order=[mid], temperature=1.0)
        except SystemExit:
            continue
        for x in new:
            x = scenes_of(read_words(x, "short"))[0]["narration"]
            trial = dict(d, chapters=[{"title": "", "cliffhanger": "", "scenes": [{"narration": x}]}])
            names = set(re.findall(r"[a-z0-9]{3,}", (name + " " + pick.get("brand", "")).lower()))
            if names and not names & set(re.findall(r"[a-z0-9]{3,}", (x + " " + second).lower())):
                continue
            if x not in pool and not code_facts(trial, pick) and not ear.flags([{"narration": x}]) and len(ear.SENT.split(x)[0].split()) <= 15:
                pool.append(x)
    # 'Webvan was started by a man who ...' is the first line of a lexicon (26 Dec 2026): it only stays when nothing else was found
    strong = [x for x in pool if not LEXICON.match(x)]
    weak_now = bool(strong) and now not in strong
    pool = [now] + [x for x in (strong or pool) if x != now]
    if len(pool) < 2:
        return False
    rest = " ".join(s["narration"] for s in scs[1:4])
    votes = []
    for _ in range(2):  # the same question twice, in another order: only a clear winner replaces the writer's own opening
        order = list(range(len(pool)))
        random.shuffle(order)
        lines = "\n".join(f"{n + 1}. {pool[k]}" for n, k in enumerate(order))
        try:
            x = judge(READER + f"Here are {len(pool)} possible first scenes of the same {'video' if kind == 'long' else 'Short'} about {name}. This follows after it: "
                      f"\"{rest}\"\n\n" + lines + "\n\nWhich ONE makes you stop scrolling AND leads straight into what follows, so that it all sounds like one "
                      "story told by one person? It must be clear at the first hearing to somebody who knows nothing.\n"
                      'Return ONLY JSON: {"best": 2, "why": "one sentence"}', lambda v: 1 <= int(v.get("best") or 0) <= len(pool), d["writer"])
            votes.append(order[int(x["best"]) - 1])
        except (SystemExit, TypeError, ValueError):
            return False
        if votes[-1] == 0 and not weak_now:
            return False
    votes = [v for v in votes if v] if weak_now else votes
    if not votes or (len(set(votes)) != 1 and not weak_now):
        return False
    print(f"Room: new opening: {pool[votes[0]]}")
    scs[0]["narration"] = pool[votes[0]]
    return True


def _drafts(pick, kind, name, seed, want):
    """Scripts by different people, written at the same time: first one from each model family, then other models of a family."""
    from concurrent.futures import ThreadPoolExecutor
    out, asked = [], set()
    while len(out) < want and len(asked) < want + 5:
        free = [m for m in writers() if m not in asked]
        free.sort(key=lambda m: _busy.get(m, 0) > time.time())
        fams = {family(x["writer"]) for x in out}
        team = []
        for mid in free:  # one from each family that has not delivered yet
            if family(mid) not in fams | {family(m) for m in team}:
                team.append(mid)
        team = (team + [m for m in free if m not in team])[:want - len(out)]
        if not team:
            break
        asked |= set(team)
        with ThreadPoolExecutor(max_workers=len(team)) as pool:
            done = list(pool.map(lambda x: draft(pick, kind, name, x[1], seed + x[0]), enumerate(team, len(out))))
        for mid, d in zip(team, done):
            if d:
                d.update(name=name, topic=pick["topic"], brand=pick.get("brand", ""))
                out.append(d)
            else:
                _busy[mid] = time.time() + 600
    # Nobody delivered: first those who were not asked yet, down to the last reserve, then once more the ones who were only busy
    # (27 Dec 2026: eight busy writers on a Sunday morning, and the ninth and tenth were never asked)
    for turn in range(3):
        if out:
            break
        rest = [m for m in writers() if m not in asked]
        if not rest:
            rest = sorted((m for m in writers() if m in _crowd), key=lambda m: _busy.get(m, 0))[:4]
            wait = max(0.0, min((_busy.get(m, 0) for m in rest), default=0) - time.time())
            if not rest or time.time() + wait + (25 if kind == "long" else 12) * 60 > _clock["end"]:
                break
            print(f"Room: every writer is busy, next try in {wait / 60:.0f} minutes")
            time.sleep(wait)
        for mid in rest:
            asked.add(mid)
            d = draft(pick, kind, name, mid, seed)
            if d:
                d.update(name=name, topic=pick["topic"], brand=pick.get("brand", ""))
                out.append(d)
                break
            _busy[mid] = time.time() + 600
    return out


def _with_article(pick):
    if not pick.get("article"):
        try:
            pick["article"] = agents.article_text(pick, 60000)
        except Exception as e:  # noqa: BLE001
            print("Room: the article is not available, facts only:", str(e)[:80])
            pick["article"] = ""


def make(pick, kind, name, S=None, seed=None, want=None):
    """The whole way from facts to a finished script. Raises SystemExit when the result is not good enough or the time is over (HARD)."""
    _clock["end"] = time.time() + 60 * HARD[kind]
    try:
        return _make(pick, kind, name, S, seed, want)
    finally:
        _clock["end"] = float("inf")


def _make(pick, kind, name, S=None, seed=None, want=None):
    seed = random.randrange(1000) if seed is None else seed
    start, late = time.time(), lambda: time.time() - start > 60 * MINUTES[kind]
    _with_article(pick)
    if len(pick.get("facts") or []) < SIZE[kind]["facts"]:
        raise SystemExit(f"only {len(pick.get('facts') or [])} facts: too thin for the writers' room")

    def log(role, status, note):
        print(f"Room: {role}: {note}")
        if S is not None:
            S.log("content", role, status, note)
    drafts = _drafts(pick, kind, name, seed, want or (3 if kind == "short" else 2))
    if not drafts:
        raise SystemExit("no writer delivered a script")
    log("Yazar odası", "ok", " | ".join(f"{x['writer'].split(':')[1]}: {words_of(x)} kelime, kulak {ear.score(scenes_of(x)):.0f}" for x in drafts))
    # an untrue or clumsy draft does not go to the table read when another one is clearly cleaner
    pts = [ear.score(scenes_of(x)) - 6 * len(code_facts(x, pick)) for x in drafts]
    drafts = [x for x, p in zip(drafts, pts) if p >= max(pts) - 45]
    d, weak, why = drafts[0], None, ""
    for other in drafts[1:]:
        best, weak, why = table_read([d, other], kind)
        d = [d, other][best]
    if weak is None:
        _, weak, why = table_read([d], kind, d["writer"])
    log("Okuma provası", "ok", f"seçilen: {d['writer'].split(':')[1]} - {why}; {len(weak)} zayıf sahne")
    if words_of(d) < SIZE[kind]["words"][0] * 0.95:  # a good story that is too short first gets the moments it skipped
        old = json.loads(json.dumps(d["chapters"]))
        if rewrite(d, pick, {}, kind, name, d["writer"], ["Do not touch the scenes that exist. Only ADD scenes (#12a, #12b...) where the story jumps over a moment "
                                                          "a listener would love to hear: how something worked, what somebody did next, an odd true detail."]):
            if words_of(d) > sum(ear.spoken(s["narration"]) for c in old for s in c["scenes"]):
                _, weak, why = table_read([d], kind, d["writer"])
            else:
                d["chapters"] = old
    for turn in range(2 if kind == "short" else 3):
        if late():
            log("Okuma provası", "warn", "süre doldu, en iyi hali sınava gidiyor")
            break
        old = json.loads(json.dumps(d["chapters"]))
        todo = notes_for(d, pick, weak, kind)
        for n, notes in (swipe(d, kind) if turn == 0 else {}).items():     # the first seconds decide: they get a test of their own
            todo.setdefault(n, []).extend(notes)
        changed = rewrite(d, pick, todo, kind, name, d["writer"], ear.advice(scenes_of(d)))
        started = opening(d, pick, kind, name) if turn == 0 else False
        if not changed and not started:
            break
        # a reader compares both versions without knowing which is new; no better, no change
        best, weak, why = table_read([dict(d, chapters=old), d], kind, d["writer"])
        log("Okuma provası", "ok", f"{turn + 1}. tur: {'yeni hali daha iyi' if best else 'eski hali daha iyi, geri alındı'} - {why}")
        if not best:
            d["chapters"] = old
        if not weak:
            break
    heard = [s["narration"] for s in scenes_of(d)]
    ok, note, fixes = fact_desk(d, pick, kind, name)
    log("Doğruluk hakemi", "ok" if ok else "fail", note)
    if fixes:  # corrected sentences were written by a judge, not by a storyteller: the writer makes them flow again
        now = [s["narration"] for s in scenes_of(d)]
        hurt = {k + 1: ["Something was corrected here because it was not true. Keep what it says now, but make the scene flow and turn again. "
                        "Do not bring the old claim back: \"" + a[:160] + "\""]
                for k, (a, b) in enumerate(zip(heard, now)) if a != b} if len(now) == len(heard) else {}
        if hurt and rewrite(d, pick, hurt, kind, name, d["writer"]):
            ok, note, _ = fact_desk(d, pick, kind, name)
            log("Doğruluk hakemi", "ok" if ok else "fail", "düzeltilen sahneler akıcı yazıldı, tekrar kontrol: " + note)
    for _ in range(0 if late() else 2):  # what code still hears after the last repair
        again = notes_for(d, pick, [], kind)
        if not again and SIZE[kind]["lo"] <= words_of(d) <= SIZE[kind]["hi"] and ear.score(scenes_of(d)) >= 85:
            break
        if not rewrite(d, pick, again, kind, name, d["writer"], ear.advice(scenes_of(d))):
            break
    cut = False
    for _ in range(2):                    # too long for its kind of video: only that is repaired
        if words_of(d) <= SIZE[kind]["hi"]:
            break
        was = words_of(d)
        long_ones = sorted(range(len(scenes_of(d))), key=lambda i: -len(scenes_of(d)[i]["narration"].split()))[:3 if kind == "short" else 10]
        cut = rewrite(d, pick, {i + 1: ["Too long. Say the same in two thirds of the words: drop side facts, keep the turn at the end."] for i in long_ones},
                      kind, name, d["writer"]) or cut
        log("Uzunluk", "ok" if words_of(d) <= SIZE[kind]["hi"] else "warn", f"{was} -> {words_of(d)} kelime")
    if words_of(d) > SIZE[kind]["hi"]:
        was = words_of(d)
        n_out = trim(d, kind)
        log("Uzunluk", "ok" if words_of(d) <= SIZE[kind]["hi"] else "warn", f"{was} -> {words_of(d)} kelime, {n_out} cümle çıkarıldı")
    if cut:                               # what was said anew has to be true as well
        ok, note, _ = fact_desk(d, pick, kind, name)
        log("Doğruluk hakemi", "ok" if ok else "fail", "kısaltılan metin yeniden kontrol edildi: " + note)
    full = words_of(d)
    for i, s, _why in code_facts(d, pick):  # nothing unproven leaves the room
        gates._cut(scenes_of(d), i, s)
    if words_of(d) < full * (0.88 if kind == "short" else 0.80):           # what is left is a story with holes (in a Short every sentence carries it)
        raise SystemExit(f"the script did not pass the exam: only {words_of(d)} of {full} words are proven by the research")
    for c in d["chapters"]:
        c["scenes"] = [s for s in c["scenes"] if len(s["narration"].split()) >= 4]
    d["chapters"] = [c for c in d["chapters"] if c["scenes"]]
    lead = exam(d, kind, d["writer"], seed)
    if lead is not None and lead < PASS[kind] and ok and not late():   # one more chance, with the examiners' reasons
        log("Bitirme sınavı", "warn", f"fark {lead:.1f}: yazar gerekçeyle bir kez daha düzeltiyor")
        old, why = json.dumps(d["chapters"]), " / ".join(EXAM_WHY)
        if rewrite(d, pick, notes_for(d, pick, [], kind), kind, name, d["writer"],
                   ["Examiners put it next to our best video and liked ours less. They said: " + why + ". Repair exactly that, in the scenes where "
                    "it shows, above all in the first scenes and the ending. Do not make it louder: simpler, more concrete, one surprise per scene."]):
            ok2, note, _ = fact_desk(d, pick, kind, name)
            for i, s, _why in code_facts(d, pick):
                gates._cut(scenes_of(d), i, s)
            lead2 = exam(d, kind, d["writer"], seed) if ok2 else None
            log("Bitirme sınavı", "ok", f"ikinci sınav: {lead:.1f} -> {lead2}")
            if lead2 is None or lead2 <= lead or not SIZE[kind]["lo"] <= words_of(d) <= SIZE[kind]["hi"] * 1.10:
                d["chapters"] = json.loads(old)
            else:
                lead = lead2
    pts = ear.score(scenes_of(d))
    d.update(ear=round(pts), exam=None if lead is None else round(lead, 1), words=words_of(d))
    log("Bitirme sınavı", "ok", f"kulak {pts:.0f}/100, kanalın en iyi videosuna göre fark {d['exam']}, {d['words']} kelime")
    if lead is None and library.files(kind):
        if ok and pts >= 70 and SIZE[kind]["lo"] <= d["words"] <= SIZE[kind]["hi"] * 1.10:
            import bank  # noqa: PLC0415
            bank.park(kind, name, pick, d)     # (29 Dec 2026: six finished long scripts in two days were thrown away here)
        raise NoExaminer("no examiner was free: a script without an exam is not made")
    _pass(d, kind, pts, lead, ok)
    return _staged(d, kind, log)


class NoExaminer(SystemExit):
    """The script is finished, only nobody was free to judge it: it waits in the bank (bank.park) for the next shift."""


def _pass(d, kind, pts, lead, ok=True):
    if not ok or pts < 70 or (lead is not None and lead < (bar(kind) if pts >= 85 else PASS[kind])) or not SIZE[kind]["lo"] <= d["words"] <= SIZE[kind]["hi"] * 1.10:
        raise SystemExit(f"the script did not pass the exam (ear {pts:.0f}, lead {d['exam']}, words {d['words']}, facts ok: {ok})")


def examine(d, kind, S=None):
    """The exam of a script that found no examiner on the day it was written, then its pictures. NoExaminer: still nobody."""
    def log(role, status, note):
        print(f"Room: {role}: {note}")
        if S is not None:
            S.log("content", role, status, note)
    lead = d.get("exam")
    if lead is None:
        lead = exam(d, kind, d.get("writer", ""), random.randrange(1000))
        if lead is None:
            raise NoExaminer("still no examiner")
    pts = ear.score(scenes_of(d))
    d.update(ear=round(pts), exam=round(lead, 1), words=words_of(d))
    log("Bitirme sınavı", "ok", f"bekleyen senaryo sınava girdi: kulak {pts:.0f}/100, fark {d['exam']}, {d['words']} kelime")
    _pass(d, kind, pts, lead)
    return _staged(d, kind, log)


def _staged(d, kind, log):
    direct(d, kind)
    refresh(scenes_of(d))
    log("Yönetmen", "ok", f"{len({s['background'] for s in scenes_of(d)})} mekân, {sum(len(s.get('pops') or []) for s in scenes_of(d))} nesne")
    return d


# ---------------------------------------------------------------- the connection to the two pipelines
def wanted():
    """False on a second attempt after a failed video (NO_ROOM=1): then a finished script of the shelf is the safe choice."""
    return not os.environ.get("NO_ROOM")


def open_today():
    """The room needs at least one of the big free writers (NO_ROOM=1 switches it off, for tests)."""
    return not os.environ.get("NO_ROOM") and bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("OPENROUTER_API_KEY"))


def ask(prompt, check):
    """ask() with the room's writers first (titles, covers, votes); the normal order is the backup."""
    try:
        return talk(prompt, as_json(check), temperature=0.8, tries=3)[0]
    except SystemExit:
        return llm.ask(prompt, check)


DULL = ("question", "warning", "stamp_no", "stamp_rejected", "star", "chart_up", "chart_down", "calendar", "clock", "contract",
        "note", "globe", "newspaper", "envelope", "lightbulb", "magnifier")
FAINT = ("cash", "coins", "briefcase", "store", "factory", "bank", "door", "gavel", "lock", "shield", "trophy", "house", "key", "clock", "map", "microphone")      # said in every business story: they count only when the writer marked them


def cover_objects(d):
    """The two things this story is about. First what the narration and the title keep talking about (25 Dec 2026: a story about diamonds had
    a chart and a door on its covers, because nobody had marked the word 'diamond'), then the objects the writer let appear most often."""
    count = {}
    title = str(d.get("title") or d.get("topic") or "") + " " + " ".join(" ".join(c) for c in d.get("covers") or [])
    for text, worth in [(s.get("narration", ""), 1.0) for s in scenes_of(d)] + [(title, 12.0)]:
        said = re.findall(r"[a-z]+", text.lower())
        for k, w in enumerate(said):
            n = objects.named(w, said[k + 1] if k + 1 < len(said) else "")
            if n and n not in DULL and n not in FAINT:
                count[n] = count.get(n, 0) + worth
    for s in scenes_of(d):
        for m in s.get("pops") or []:
            n = objects.ALIAS.get(m[1], m[1])
            count[n] = count.get(n, 0) + (0.5 if n in DULL else 1 if n in FAINT else 3)
    best = sorted(count, key=lambda n: -count[n])[:2]
    # (26 Dec 2026: a story about grocery trucks had a red shoe on its cover, because its last sentence named shoes once)
    return best[:1] if len(best) == 2 and count[best[1]] <= 1 else best


def _ready(d, pick, angle):
    """The script with all fields a library file has; titles and covers are filled in by the packaging."""
    d = dict(d)
    d.update(topic=pick["topic"], brand=pick.get("brand", ""), title=prepublish.clean_title(pick["topic"], 95), alt=[], covers=[["", ""]], desc="", q="",
             tags="", src=[s["title"] for s in pick.get("sources") or []], loc={}, facts=pick["facts"], wiki=pick.get("wiki", ""),
             obj=" ".join(cover_objects(d)), file="yazar odası")
    return d


def as_long(d, pick, angle):
    o, chapters = library.as_long(_ready(d, pick, angle))
    o.update(angle=angle, covers=[], description="", pinned_comment="", _pick=pick, thumb_texts=[d.get("name", ""), d.get("name", "")],
             localizations=None, titles=[o["title"]], best_title=0, room=_card(d))
    return o, chapters


def as_short(d, pick, angle):
    data = library.as_short(_ready(d, pick, angle))
    data.update(angle=angle, covers=[], hook_text="", description="", pick=pick, room=_card(d), research_sources=data["sources"])
    return data


def _card(d):
    return {k: d.get(k) for k in ("writer", "ear", "exam", "words")}
