"""3D storyboard - which little play shows which sentence.

A model of the writers' room reads the finished script and chooses for every sentence one play of the toy studio (toy/acts.py) and
the word on which it happens: 'He sold it for 800 dollars' -> the thing changes hands on 'sold'. Code checks every line: unknown
plays, things nobody can draw, words that are not in the sentence, a stamp that says something the sentence does not say, jokes
about the dead. Without an answer the rules in toyplan.py choose alone, so a video never waits for this step.
"""
import os
import re
import time

import objects
import props
import stagecraft

FEELINGS = ("neutral", "happy", "excited", "amazed", "shocked", "worried", "angry", "sad", "smug", "thinking")
HANDS = ("point_you", "wide", "tiny", "stop", "no", "heart", "facepalm", "flex", "clap", "belly", "shrug", "thinking", "thumbs_up", "point_up", "arms_up", "hands_on_head",
         "hands_on_hips", "fists_up", "head_scratch", "wave", "presenting", "cover_eyes")
RIDES = {"car", "van", "tractor", "ship", "submarine", "plane", "jet", "rocket"}
FOOD = {"burger", "pizza", "sandwich", "candy", "popcorn", "apple", "bucket", "coffee"}
# play -> (how many things it needs, feeling when none is given, how often in one Short)
PLAYS = {"drop": (1, "amazed", 3), "hold": (1, "excited", 2), "big": (1, "amazed", 3), "many": (1, "amazed", 2), "make": (1, "excited", 2), "give": (1, "happy", 2), "get": (1, "excited", 2),
         "refuse": (1, "sad", 1), "think": (1, "thinking", 2), "smash": (1, "shocked", 1), "eat": (1, "happy", 1), "throw": (1, "angry", 1), "travel": (1, "excited", 2),
         "versus": (2, "amazed", 1), "desk": (1, "thinking", 2), "stamp": (-1, "shocked", 2), "goodstamp": (-1, "excited", 1), "up": (0, "excited", 1), "down": (0, "shocked", 1),
         "queue": (0, "happy", 1), "clock": (0, "thinking", 1), "run": (0, "excited", 1), "chase": (0, "shocked", 1), "rich": (0, "excited", 1), "fight": (0, "angry", 1),
         "laugh": (0, "sad", 1), "crowd": (0, "excited", 2), "deal": (0, "happy", 1), "argue": (0, "angry", 2), "small": (0, "worried", 1), "boss": (0, "smug", 1), "walk": (0, "happy", 2),
         "reveal": (1, "excited", 1), "domino": (0, "shocked", 1), "scales": (2, "amazed", 1), "shut": (0, "shocked", 1), "open": (0, "excited", 1), "call": (0, "amazed", 1), "empty": (0, "sad", 1),
         "belt": (1, "excited", 1), "search": (1, "thinking", 1), "bubble": (0, "shocked", 1), "podium": (0, "excited", 1), "buried": (0, "worried", 1), "jail": (0, "shocked", 1), "tv": (0, "excited", 1),
         "launch": (0, "excited", 1), "climb": (0, "excited", 1), "descend": (0, "sad", 1), "world": (0, "excited", 1), "alone": (0, "sad", 1), "coins": (0, "excited", 1),
         "say": (-2, "", 9)}
GRAVE = re.compile(r"\b(died|dies|dead|death|deaths|killed|kills|suicide|cancer|funeral|murder\w*|victims?|earthquake|tsunami|disease|massacre|slaves?|slavery)\b", re.I)
QUIET = {"say", "walk", "clock", "think", "drop", "big", "desk", "alone", "call"}     # what is allowed beside a grave
STAMP_OK = {"NO", "YES", "REFUSED", "REJECTED", "BANNED", "BANKRUPT", "CANCELLED", "ILLEGAL", "DENIED", "FIRED", "GUILTY", "FAILED", "FORBIDDEN", "CLOSED", "SOLD OUT", "SOLD", "APPROVED",
            "PATENTED", "ACCEPTED", "SIGNED", "LOST", "WON", "SECRET", "TOP SECRET", "FAKE", "FREE", "OVER", "WRONG", "LATE", "STOLEN", "BROKEN", "TROUBLE", "RECALLED", "LAST CHANCE", "TOO LATE"}
ROOT = {"NO": ("no", "refus", "reject", "turned"), "YES": ("yes", "agreed", "accept"), "REFUSED": ("refus", "no", "reject", "turned"), "REJECTED": ("reject", "refus", "no", "turned"),
        "CANCELLED": ("cancel",), "SOLD OUT": ("sold",), "TOP SECRET": ("secret",), "FIRED": ("fired", "sacked"), "OVER": ("over", "end"), "APPROVED": ("approv", "allow"),
        "ACCEPTED": ("accept", "agreed", "yes"), "ILLEGAL": ("illegal", "law"), "BANKRUPT": ("bankrupt",)}


NOT = {"no", "not", "never", "nobody", "without", "neither", "none", "nothing", "hardly", "didn't", "wasn't", "weren't", "couldn't", "wouldn't", "don't", "doesn't", "cannot", "can't", "isn't"}
HAPPENS = {"laugh", "fight", "run", "chase", "rich", "deal", "up", "down", "queue", "goodstamp", "make", "give", "get", "crowd", "travel", "smash", "eat", "reveal", "domino", "shut", "open", "call", "belt",
           "bubble", "podium", "buried", "jail", "tv", "launch", "climb", "descend", "world", "coins"}   # shown = it happened


def sentences(scenes):
    """[(scene, first word, [words])] of the whole script."""
    out = []
    for i, s in enumerate(scenes):
        ws, a = str(s.get("narration") or "").split(), 0
        for k, w in enumerate(ws):
            if re.search(r"[.!?][\"')\u201d\u2019]*$", w) or k == len(ws) - 1:
                out.append((i, a, ws[a:k + 1]))
                a = k + 1
    return out


def things():
    names = {n for n in set(objects.O) | set(props.PROPS) if not n.startswith("stamp_") and n not in ("bubble", "quake", "question", "none", "santa_hat")}
    return sorted(names)


def prompt(scenes, title):
    lines = [f"#{k} {' '.join(ws)}" for k, (_i, _a, ws) in enumerate(sentences(scenes), 1)]
    return f"""You are the storyboard artist of a 3D animated channel with toy-like characters. Every sentence of the script must be SHOWN: somebody who watches
without sound has to understand what happens. Choose for every sentence the play that shows its real meaning, and the word on which it happens.

PLAYS (THING = one name from the list of things)
drop THING: it falls from the sky beside him | hold THING: he lifts it proudly over his head | big THING: only the thing, huge | many THING: lots of them
make THING: he hammers it together (built, invented, founded) | give THING: he hands it to somebody (sold, paid, offered, lent) | get THING: somebody hands it to him (bought, received, won)
refuse THING: he offers it, the other one shakes his head | think THING: a cloud over his head with the thing in it (wanted, planned, dreamed, remembered)
smash THING: it breaks into pieces | eat THING: he bites into it | throw THING: he throws it into the bin (gave up, got rid of) | travel THING: he rides on it ({', '.join(sorted(RIDES))})
versus THING THING: two rivals, two choices | desk THING: he works with it at a desk
stamp WORD: a huge red stamp (NO, REJECTED, FAILED, BANNED, CLOSED, BANKRUPT, FIRED, SECRET ...) | goodstamp WORD: a green one (APPROVED, SOLD OUT, SIGNED, YES ...)
up: he rides a rising arrow (sales grew) | down: he falls with a red arrow | queue: people in a long line | clock: the hands race (years later, waiting) | run: he runs | chase: somebody runs after him
rich: bank notes rain | fight: two rivals strike at each other | laugh: everybody laughs at him | crowd: many people around him | deal: two shake hands | argue: two people talk or argue
small: he is tiny in front of a giant rival | boss: he is the giant | walk: he walks through the place
reveal THING: a present bursts open and the thing rises out of it (launched, unveiled, surprise) | belt THING: a machine makes one after the other (mass production) | search THING: he looks for it with a huge magnifying glass
scales THING THING: a balance tips to one side (worth more, compared) | domino: a row of blocks falls (one thing led to the next, collapse) | bubble: it swells and bursts (hype, prices) | buried: papers bury him (debts, orders, letters)
shut: a door slams in his face | open: a door opens for him (a chance) | call: the telephone rings and he jumps | empty: he waits at his stall, nobody comes | alone: one spotlight in the dark, nobody believes him
podium: he jumps on the first place (number one, beat them) | tv: he stands in a huge television (advert, show, famous) | launch: a rocket takes off (sudden success, the start) | climb: he climbs step by step | descend: step by step down
world: pins pop up on a turning globe (countries, worldwide) | coins: coins pile up in front of him (earned, saved) | jail: bars come down in front of him
say GESTURE: he only speaks, with a gesture: {', '.join(HANDS)}

THINGS: {', '.join(things())}
PLACES (what they stand for): {'; '.join(f"{k} = {v[1]}" for k, v in stagecraft.CONTEXT.items())}
PEOPLE: {' '.join(stagecraft.ROLES)}

RULES
- Think about what the sentence MEANS in this story, not about single words. A thing must really belong to the sentence.
- Never the same play twice in a row. No play more than twice in the whole script, except 'say', 'drop' and 'big' (three times).
- The first three sentences decide whether people stay: something must HAPPEN there, no 'say' among them.
- 'say' for at most one sentence in three: for questions to the viewer, for dry remarks, and when nothing else is honest.
- What did NOT happen is not shown as if it happened. A stamp may only say what the sentence says. Nothing funny about death or suffering.
- Numbers, money sums and years appear by themselves. A long sentence may have two lines with two different words.
- WORD is copied exactly from the sentence: the moment at which the picture must change.
- FEELING of the main person in that moment: {', '.join(FEELINGS)}.
- PLACE: where this moment happens in the story (one of the places). Travel through the story: never more than two lines in a row in the same place. A place must have to do with the sentence: a special one (moon, castle, stadium, prison ...) only when the story really goes there.
- WHO: me = the main person. When the sentence is about somebody else (a customer, a chef, a rich buyer, a woman ...), or when the main person deals with somebody, name that other person from the list of people.

SCRIPT: {title}
{chr(10).join(lines)}

Answer only with lines like these, one or two per sentence, no other text:
#1 | get car | bought | excited | showroom | rich
#2 | say shrug | why | thinking | street | me"""


def read(text, scenes, vertical=True):
    """The checked lines: {scene: [[word index, key word, words in the scene, play, detail, feeling, place, person, first word of the sentence]]}."""
    ss, out, used, last, drawable = sentences(scenes), {}, {}, "", set(things())
    seen = {}
    for m in re.finditer(r"(?m)^\W*#?(\d+)\W*\|([^|\n]+)\|([^|\n]+)(?:\|([^|\n]*))?(?:\|([^|\n]*))?(?:\|([^|\n]*))?", text):
        n = int(m.group(1))
        if not 1 <= n <= len(ss) or seen.get(n, 0) >= 2:
            continue
        i, a, ws = ss[n - 1]
        parts = re.sub(r"[^A-Za-z_ ]", " ", m.group(2)).split()
        play = parts[0].lower() if parts else ""
        if play not in PLAYS:
            continue
        need, feel, most = PLAYS[play]
        sentence, detail = " ".join(ws), ""
        if need > 0:
            rest = " ".join(parts[1:]).lower()
            names = [w for w in rest.split()] if "_" in rest or need == 2 else [rest.replace(" ", "_"), rest.split()[0] if rest else ""]
            names = [objects.ALIAS.get(x, x) for x in names]
            names = [x for x in dict.fromkeys(names) if x in drawable or x in props.PROPS]
            if len(names) < need or (play == "travel" and names[0] not in RIDES) or (play == "eat" and names[0] not in FOOD):
                continue
            detail = " ".join(names[:need])
        elif need == -1:
            detail = " ".join(parts[1:3]).upper()
            low = [objects._norm(w) for w in ws]
            roots = ROOT.get(detail, (detail.lower()[:5],))
            if detail not in STAMP_OK or not any(w == r or (len(r) > 2 and w.startswith(r)) for w in low for r in roots):
                continue
        elif need == -2:
            detail = parts[1].lower() if len(parts) > 1 else ""
            if detail not in HANDS:
                continue
        if GRAVE.search(sentence) and (play not in QUIET or detail in ("belly", "clap", "thumbs_up", "arms_up", "flex")):
            continue
        if play != "say" and (play == last or used.get(play, 0) >= most * (1 if vertical else 3)):
            continue
        key = objects._norm(re.sub(r"^\W+|\W+$", "", m.group(3)).split(" ")[-1])
        hit = next((k for k, w in enumerate(ws) if key and objects._norm(w) == key), None)
        if hit is None:
            hit = next((k for k, w in enumerate(ws) if len(key) > 3 and objects._norm(w).startswith(key[:4])), None)
        if hit is None:
            continue
        before = {re.sub(r"[^a-z']", "", w.lower().replace("\u2019", "'")) for w in ws[max(0, hit - 3):hit]}
        if play in HAPPENS and before & NOT:    # 'nobody laughed' is not a laughing crowd
            continue
        emo = objects._norm(m.group(4) or "")
        emo = emo if emo in FEELINGS else feel
        used[play] = used.get(play, 0) + 1
        seen[n] = seen.get(n, 0) + 1
        last = play
        place, who = (re.sub(r"[^a-z]", "", str(m.group(k) or "").lower()) for k in (5, 6))
        out.setdefault(i, []).append([a + hit, objects._norm(ws[hit]), len(str(scenes[i]["narration"]).split()), play, detail, emo,
                                      place if place in stagecraft.PLACES else "", who if who in stagecraft.ROLES else "", a])
    return {i: sorted(v) for i, v in out.items()}


def act(play, detail, emo):
    """The fields for toy/acts.py."""
    one, two = (detail.split() + ["", ""])[:2]
    d = {"drop": dict(act="thing", way="drop", name=one, size=1.1), "hold": dict(act="thing", way="hold", name=one), "big": dict(act="hero", name=one, many=False), "many": dict(act="hero", name=one, many=True),
         "make": dict(act="make", name=one), "give": dict(act="give", name=one), "get": dict(act="give", name=one, take=True), "refuse": dict(act="give", name=one, refuse=True),
         "think": dict(act="think", name=one), "smash": dict(act="smash", name=one), "eat": dict(act="eat", name=one), "throw": dict(act="trash", name=one), "travel": dict(act="travel", name=one),
         "versus": dict(act="versus", name=one, name2=two), "desk": dict(act="desk", name=one), "stamp": dict(act="stamp", word=detail, good=False), "goodstamp": dict(act="stamp", word=detail, good=True),
         "up": dict(act="trend", up=True), "down": dict(act="trend", up=False), "queue": dict(act="queue"), "clock": dict(act="clock"), "run": dict(act="run", chase=False), "chase": dict(act="run", chase=True),
         "rich": dict(act="rain"), "fight": dict(act="two", how="fight"), "laugh": dict(act="group", laugh=True, crowd_emo="excited"),
         "crowd": dict(act="group", crowd_emo=emo if emo in ("angry", "sad", "worried", "shocked") else "excited"), "deal": dict(act="two", how="deal"), "argue": dict(act="two"), "small": dict(act="giant"),
         "boss": dict(act="giant", speaker="big"), "walk": dict(act="walk"), "reveal": dict(act="reveal", name=one), "domino": dict(act="domino"), "scales": dict(act="scales", name=one, name2=two),
         "shut": dict(act="door", good=False), "open": dict(act="door", good=True), "call": dict(act="call"), "empty": dict(act="empty"), "belt": dict(act="belt", name=one), "search": dict(act="search", name=one),
         "bubble": dict(act="bubble"), "podium": dict(act="podium"), "buried": dict(act="buried"), "jail": dict(act="jail"), "tv": dict(act="tv"), "launch": dict(act="launch"), "climb": dict(act="climb", up=True),
         "descend": dict(act="climb", up=False), "world": dict(act="world"), "alone": dict(act="alone"), "coins": dict(act="cash_in")}[play]
    return dict(d, emo2=emo or "happy")


def board(scenes, title, vertical=True, wait=2, most=48):
    """Puts scene['plays'] into the script. Returns how many sentences have a play of their own. A long script is read in parts."""
    parts, cur, n = [], [], 0
    for s in scenes:
        k = len(sentences([s]))
        if cur and n + k > most:
            parts.append(cur)
            cur, n = [], 0
        cur.append(s)
        n += k
    import room
    room._clock["end"] = time.time() + (18 if len(parts) else 9) * 60       # (27 Dec 2026: slow writers took 45 minutes here, and the job ended half a minute too early)
    try:
        return _boards(parts, cur, title, vertical, wait)
    finally:
        room._clock["end"] = float("inf")


def _boards(parts, cur, title, vertical, wait):
    return sum(_board(p, title + (f" (part {k} of {len(parts) + 1})" if parts else ""), vertical, wait if k == 1 else 1) for k, p in enumerate(parts + [cur], 1) if p)


def _board(scenes, title, vertical, wait):
    import room
    n = len(sentences(scenes))

    def ok(text):
        got = read(text, scenes, vertical)
        return (got, text) if sum(len(v) for v in got.values()) >= max(3, 0.5 * n) else None
    # (rehearsal of 23 Dec 2026: Gemini understood the stories best, the small models took single words for the meaning)
    order = sorted((w for w in room.writers() if w.startswith("gemini")), key=lambda w: "flash" not in w)[:3] + room.SMALL + room.writers()
    for again in range(wait + 1):
        try:
            (got, _text), who = room.talk(prompt(scenes, title), ok, order=order, temperature=0.5, tries=9, effort="low")
            break
        except SystemExit as e:
            print("3D storyboard: nobody answered:", str(e)[-120:].replace("\n", " "))
            if again == wait or not any(os.environ.get(k) for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY")):
                return 0                    # the rules in toyplan.py choose
            time.sleep(90)
    for i, s in enumerate(scenes):
        s["plays"] = got.get(i)
    count = sum(len(v) for v in got.values())
    print(f"3D storyboard by {who}: {count} plays for {n} sentences")
    for i, a, ws in sentences(scenes):
        mine = [p for p in got.get(i, []) if a <= p[0] < a + len(ws)]
        print("   ", " ".join(ws)[:90], "->", "; ".join(f"{p[3]} {p[4]} @{p[1]} {p[5]} {p[6]} {p[7]}" for p in mine) or "-")
    return count
