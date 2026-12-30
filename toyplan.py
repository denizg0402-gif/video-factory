"""3D yönetmen - turns a finished, voiced script into a shooting plan for the toy studio (toy/, drawn by Blender).

The writers do not have to know anything about 3D. The words, their exact times, the director's notes (objects, feelings,
places, gags) and the charts decide which little play fills which second: the number that is said stands there in thick
letters with the people it counts, a named thing falls beside the speaker, a short sentence lands word by word. Everything
between two such moments is acted by the speaker: he walks, works, argues, looks around. No shot stays longer than about
three seconds (the strongest 3D channels cut every 2.5 s: docs/RAKIPLER_VE_3D.md).
"""
import json
import os
import random
import re
import zlib

import acting
import cutaway
import cuts as edits
import objects
import props
import rig
import scene as scene_mod
import stagecraft
import storyboard
import variety

FPS = 60             # pictures a second in the film (profile 4k60)
# base: every how manyth picture is drawn, for a Short and a long video; the ones between are computed (toy/flow.py). scale: drawn size
# compared with 1080 x 1920. out: size of the film compared with it. 4k60 is what we want; the others are the way out when the free
# machines are too slow (toyfilm.profile): a film in hd60 costs half, in hd30 a third
PROFILES = {"4k60": {"fps": 60, "base": (3, 4), "scale": (4 / 3, 1.0), "out": 2, "samples": 3},
            "hd60": {"fps": 60, "base": (3, 4), "scale": (1.0, 0.75), "out": 1, "samples": 3},
            "hd30": {"fps": 30, "base": (2, 2), "scale": (0.85, 0.6667), "out": 1, "samples": 3}}
SHOT_MAX, SHOT_MIN, IDEAL = 3.1, 1.25, 2.3
EARLY, EARLY_MAX, EARLY_IDEAL = 15.0, 2.3, 1.7      # the first seconds of a Short decide who stays: a new picture comes sooner there
HERE = os.path.dirname(os.path.abspath(__file__))
PASTEL = ["#e4572e", "#f2b134", "#3f8efc", "#4bb36b", "#9b5de5", "#f15bb5", "#17a2a2", "#ff8c61"]
STAGES = [("#2f6fd0", "#ffd23e"), ("#d8452e", "#ffe27a"), ("#1f8f86", "#ffd23e"), ("#7a45c4", "#ffd95c"), ("#e08a1e", "#fff1b0"), ("#2a8f4f", "#ffe27a"),
          ("#c2387a", "#ffe27a")]           # backdrop of the studio, colour of the numbers on it
DESK = {"laptop", "phone", "contract", "check", "patent", "note", "book", "newspaper", "envelope", "calendar", "keyboard", "tablet", "pen", "coffee", "chip", "map",
        "magnifier", "clock", "board", "dice", "camera", "disc", "cartridge"}
LIGHT = {"trophy", "crown", "star", "medal", "box", "sandwich", "burger", "pizza", "bear", "heart", "football", "gift", "bucket", "money_bag", "ticket", "lightbulb",
         "ring", "candy", "piggy_bank", "sneaker", "cartridge", "console", "phone", "book"}
BIG = {"submarine", "store", "car", "factory", "ship", "jet", "plane", "bank", "hotel", "house", "rocket", "tractor", "van", "tree", "washer", "bridge", "mountain", "safe"}
GROUP = re.compile(r"^(everybody|everyone|customers|people|crowd|fans|workers|employees|children|kids|families|millions|thousands|viewers|players)$")
DEAL = re.compile(r"^(deal|agreed|agreement|signed|partners|partnership|merged|together|bought|sold)$")
OTHER = re.compile(r"^(boss|rival|partner|manager|president|brother|founder|colleague|company|bank|lawyer|competitor|he|she|they)$")

# What a word can be PLAYED as. (word, words that must follow, words that must not follow, play)
NOT = {"no", "not", "never", "nobody", "without", "would", "could", "might", "if", "almost", "nearly", "until", "hardly", "neither", "none", "nothing", "didn't", "wasn't", "weren't",
       "couldn't", "wouldn't", "don't", "doesn't", "cannot", "can't", "should", "may", "to"}
STAMPS = {"refused": "REFUSED", "rejected": "REJECTED", "banned": "BANNED", "bankrupt": "BANKRUPT", "bankruptcy": "BANKRUPT", "cancelled": "CANCELLED", "canceled": "CANCELLED",
          "illegal": "ILLEGAL", "denied": "DENIED", "fired": "FIRED", "guilty": "GUILTY", "failed": "FAILED", "forbidden": "FORBIDDEN", "unacceptable": "REFUSED"}
GOOD_STAMPS = {"approved": "APPROVED", "patented": "PATENTED", "patent": "PATENTED", "accepted": "ACCEPTED", "signed": "SIGNED"}
TRADE = re.compile(r"^(sales?|prices?|shares?|stocks?|profits?|revenues?|value|numbers?|demand|business|company|market|popularity|economy|orders?|costs?|customers|sold|brand)$")
RISE = re.compile(r"^(grew|rose|soared|doubled|tripled|climbed|growing|boomed|skyrocketed|exploded|rising)$")
FALL = re.compile(r"^(fell|dropped|crashed|collapsed|plunged|sank|shrank|tumbled|falling|shrinking|declined)$")
MAKES = re.compile(r"^(built|made|invented|created|designed|constructed|repaired|assembled|building|making|inventing)$")
FIGHTS = re.compile(r"^(fought|fight|fighting|war|battle|sued|suing|argued|enemies|feud|rivals)$")
RUNS = re.compile(r"^(rushed|raced|hurried|escaped|fled|chased|chasing|racing|rushing)$")
RICH = re.compile(r"^(rich|fortune|millionaires?|billionaires?|wealthy|jackpot|richest)$")
QUEUES = re.compile(r"^(queued?|queues|queuing)$")
TIME = re.compile(r"^(years|months|weeks|decades|hours)$")
SAYS = [(re.compile(p), pose) for p, pose in (
    (r"^(no|not|never|nobody|nothing|none|wrong|impossible|refused|nowhere|n't|didn't|wasn't|couldn't|wouldn't|don't|isn't|can't)$", "no"),
    (r"^(you|your|yours|yourself)$", "point_you"), (r"^(huge|giant|enormous|whole|entire|world|everywhere|biggest|largest|massive|big|all|everything|everyone|everybody)$", "wide"),
    (r"^(small|tiny|little|smallest|smaller|bit|tiniest)$", "tiny"), (r"^(stop|stopped|wait|but|however|except|unless|instead)$", "stop"),
    (r"^(why|how|who|what|strange|nobody's|reason|whether|puzzled)$", "shrug"), (r"^(think|thought|wondered|maybe|perhaps|idea|plan|knew|know|remember|realised|realized|believed)$", "thinking"),
    (r"^(yes|right|exactly|worked|perfect|good|great|correct|true|agreed|best|success)$", "thumbs_up"), (r"^(one|first|only|top|number|once|up|higher|above)$", "point_up"),
    (r"^(love|loved|heart|favourite|favorite|family|friend|friends|dear|proud|thank|wife|mother|dream|dreamed)$", "heart"), (r"^(strong|power|powerful|won|win|winner|champion|beat|strength|tough)$", "flex"),
    (r"^(mistake|disaster|sorry|shame|worst|stupid|terrible|forgot|unfortunately|embarrassing|sadly)$", "facepalm"), (r"^(laughed|laughing|funny|joke|joked)$", "belly"),
    (r"^(applauded|cheered|clapped|celebrated|bravo|congratulations|applause)$", "clap"), (r"^(this|these|here|look|see|that|called|named)$", "presenting"),
    (r"^(afraid|scared|panic|shocked|crazy|unbelievable|incredible|suddenly|exploded)$", "hands_on_head"), (r"^(angry|furious|fight|fought|attack|rage)$", "fists_up"))]
LOWKEY = {"thumbs_up", "flex", "heart", "clap", "belly"}       # never while the feeling is a sad one


def meanings(words, sec):
    """Moments the words themselves describe: [(points, second, item)]. A sentence that says it did NOT happen is not played."""
    ws, out = cutaway._spread(words), []
    bare = [cutaway._bare(w[0]) for w in ws]
    for i, (w, s, _e) in enumerate(ws):
        b = bare[i]
        near = bare[max(0, i - 9):i + 8]
        nxt = bare[i + 1] if i + 1 < len(bare) else ""
        prev = bare[i - 1] if i else ""
        if set(bare[max(0, i - 4):i]) & NOT and not (b == "no" and prev == "said"):
            continue
        play = None
        if b == "no" and prev in ("said", "answered", "says"):
            play = dict(show="stamp", word="NO", good=False)
        elif b in STAMPS and not (b == "failed" and nxt == "to") and not (b == "fired" and nxt in ("up", "at", "a", "the")) and not (b.startswith("bankrupt") and nxt in ("auction", "court", "judge")):
            play = dict(show="stamp", word=STAMPS[b], good=False)
        elif b in GOOD_STAMPS and prev not in ("the", "no", "first") and not (b == "patent" and prev not in ("a", "got", "his", "her")):
            play = dict(show="stamp", word=GOOD_STAMPS[b], good=True)
        elif b == "sold" and nxt == "out":
            play = dict(show="stamp", word="SOLD OUT", good=True)
        elif b in ("closed", "shut") and nxt in ("", "down", "for", "forever", "the", "its", "in", "their") and any(x in near for x in ("store", "stores", "shop", "shops", "company", "factory", "business", "restaurant")):
            play = dict(show="stamp", word="CLOSED", good=False)
        elif (RISE.match(b) or FALL.match(b)) and any(TRADE.match(x) for x in near) and nxt not in ("asleep", "in", "off", "out", "into", "from", "on"):
            play = dict(show="trend", up=bool(RISE.match(b)))
        elif MAKES.match(b):
            goal = next((x for x in bare[i + 1:i + 7] if x in objects.KEYWORDS and x not in ("dollars", "won", "idea", "founder", "invented", "late")), None)
            if goal:
                play = dict(show="make", name=objects.ALIAS.get(objects.KEYWORDS[goal], objects.KEYWORDS[goal]))
            elif any(x in ("company", "business", "empire", "firm", "chain") for x in bare[i + 1:i + 6]):
                play = dict(show="make", name="store")
        elif FIGHTS.match(b) and prev not in ("world", "civil", "cold", "the") and nxt not in ("i", "ii", "one", "two"):
            play = dict(show="fight")
        elif RUNS.match(b) or (b == "ran" and nxt in ("to", "away", "after", "back", "home")):
            play = dict(show="run", chase=b in ("chased", "chasing", "escaped", "fled") or nxt == "after")
        elif RICH.match(b):
            play = dict(show="rain")
        elif QUEUES.match(b) or (b in ("line", "lines") and prev in ("in", "long", "waiting", "stood", "the") and any(x in near for x in ("wait", "waited", "waiting", "stood", "customers", "people", "outside", "long"))):
            play = dict(show="queue")
        elif b == "laughed" or (b == "laughing" and prev in ("was", "were", "started", "kept")):
            play = dict(show="laugh")
        elif (TIME.match(b) and (nxt in ("later", "passed", "went", "of") or prev in ("for", "many", "several", "few"))) or b in ("waited", "overnight"):
            play = dict(show="clock")
        if play:
            out.append(({"stamp": 5.0, "trend": 5.1, "queue": 5.1, "fight": 4.9, "make": 4.5, "laugh": 5.1, "run": 5.0, "rain": 4.7, "clock": 4.2}[play["show"]], s, play))
    return out


def _lines(sc):
    """The storyboard's lines of a scene: word index, key, words, play, detail, feeling."""
    return [p[:6] for p in sc.get("plays") or []]


def _spots(sc, words):
    """[(second at which a sentence begins, its words, place of the storyboard, person of the storyboard)] of a scene, in order."""
    ws, out, a = cutaway._spread(words), [], 0
    board = {}
    for p in sc.get("plays") or []:
        if len(p) > 8:
            old = board.get(p[8], ("", ""))
            board[p[8]] = (old[0] or p[6], old[1] or p[7])
    said = str(sc.get("narration") or "").split()
    for k, w in enumerate(said):
        if re.search(r"[.!?][\"')\u201d\u2019]*$", w) or k == len(said) - 1:
            i = min(len(ws) - 1, round(a * len(ws) / max(1, len(said)))) if ws else 0
            out.append((ws[i][1] if ws else 0.0, " ".join(said[a:k + 1]), *board.get(a, ("", ""))))
            a = k + 1
    return out


def _here(spots, a, b, sec):
    """The sentence a shot belongs to: the one that is heard longest while it is on the screen (30 Dec 2026: before, the last one that had
    begun, so the person of the next sentence stood in the picture of this one)."""
    best, most = (0.0, "", "", ""), -1.0
    for k, x in enumerate(spots):
        t1 = spots[k + 1][0] if k + 1 < len(spots) else sec
        n = min(b, t1) - max(a, x[0])
        if n > most + 1e-6:
            best, most = x, n
    return best


def says(words, a, b, emo):
    """Gestures that follow the words of a shot: [(second in the shot, pose)], at most one every 0.8 seconds."""
    out, last = [], ""
    for w, s, _e in cutaway._spread(words):
        if not a - 0.05 <= s < b - 0.45:
            continue
        x = cutaway._bare(w)
        pose = next((p for r, p in SAYS if r.match(x)), None)
        if not pose or pose == last or (pose in LOWKEY and emo in ("sad", "worried", "angry", "shocked")):
            continue
        if out and s - a - out[-1][0] < 0.8:
            continue
        out.append([round(max(0.0, s - a), 3), pose])
        last = pose
    return out[:3]


def _said(sc, words, a, b, emo):
    """The gestures of a shot: first what the storyboard wants, then what the words suggest."""
    out = []
    for idx, key, n, play, detail, _feel in _lines(sc):
        s = objects._moment(words, max(0, idx), key, n)
        if play == "say" and a - 0.05 <= s < b - 0.4:
            out.append([round(max(0.0, s - a), 3), detail])
    for x in says(words, a, b, emo):
        if all(abs(x[0] - y[0]) >= 0.9 for y in out) and x[1] not in [y[1] for y in out]:
            out.append(x)
    return sorted(out)[:3]


def place_for(desc, seed=0):
    """The toy place (toy/sets.py, toy/places.py) that fits the description of a scene."""
    got = stagecraft.spoken_place(desc)
    if got:
        return got[0]
    theme = scene_mod.theme_for(f" {str(desc or '').lower()} ", fallback_seed=seed)
    return theme if theme in stagecraft.PLACES else "office"


def look3d(look):
    """The look of a 2D character in plain numbers (JSON), for the toy."""
    out = {}
    for k, v in (look or {}).items():
        out[k] = [int(x) for x in v[:3]] if isinstance(v, (tuple, list)) else v
    return out


GOING = re.compile(r"\b(fl(?:y|ew|own|ight|ights|ying)|dr(?:ive|ove|iven|iving)|travel\w*|trips?|journey|sail\w*|ship(?:s|ped|ping)?|rode|ride|riding|mov(?:e|ed|ing)|went|go(?:es|ing)?|came|come|cross\w*|carr(?:y|ied)|deliver\w*|arriv\w*|"
                   r"left|leave|escap\w*|return\w*|toured?|abroad|overseas|export\w*|import\w*|roads?|sea|ocean|miles|airports?|airlines?)\b", re.I)
DRINKS = re.compile(r"\b(soda|cola|coke|coca|pepsi|beers?|drinks?|drank|fanta|sprite|red bull|energy drink|lemonade|juice|tuna|soup)\b", re.I)


def _sober(d, said, whole, thing):
    """What the storyboard wishes, checked by common sense (30 Dec 2026: 'people changed to oil and gas' was shown as a ride on a fighter jet,
    and Play-Doh came in a can of soda)."""
    for k in ("name", "name2"):
        if d.get(k) == "can" and thing and thing != "can" and not DRINKS.search(whole):
            d[k] = thing
    if d["act"] == "travel" and not GOING.search(said) and str(d.get("name") or "-") not in said.lower() and d.get("name") != thing:
        d["act"] = "walk"
        d.pop("name", None)


def audit(plan):
    """The last look at a film before it is drawn: things that would look silly, found by code. Returns what it had to repair."""
    me, said = plan["main"].get("gender") or "male", []
    people = plan.get("roles") or {}
    for d in plan["shots"]:
        who = d.get("who")
        if who and who not in people:
            said.append(f"shot {d['id']}: nobody knows '{who}', the main person plays")
            d.pop("who")
        elif who:
            if d.get("voice"):
                said.append(f"shot {d['id']}: {who} moved the lips to the voice of the main person")
                d["voice"] = None
            if people[who].get("gender") != me and not d.get("hush"):
                said.append(f"shot {d['id']}: {who} beside a {me} voice, lips closed")
                d["hush"] = True
        if d.get("other") and d["other"] not in people:
            said.append(f"shot {d['id']}: nobody knows '{d['other']}'")
            d.pop("other")
        if d.get("how") == "deal" and d.get("other") and (str(people[d["other"]].get("hat")) in ("chef", "hardhat", "police", "cap", "crown") or d["other"].startswith("youngman")):
            said.append(f"shot {d['id']}: a {d['other']} signs a contract")
            d["other"] = "rich"
    return said


def _near(a, b, d=150):
    """Two colours (hex or numbers) that look alike from far away."""
    def rgb(c):
        return [int(c[i:i + 2], 16) for i in (1, 3, 5)] if isinstance(c, str) and c.startswith("#") else [int(x) for x in c[:3]] if isinstance(c, (list, tuple)) else None
    a, b = rgb(a), rgb(b)
    return bool(a and b) and sum(abs(x - y) for x, y in zip(a, b)) < d


def _hexes(brand, seed):
    cols = rig.brand_colors(brand)
    rnd = random.Random(seed)
    a = cols[0] if cols else rnd.choice(PASTEL)
    b = cols[1] if cols and cols[1].lower() not in ("#ffffff", "#000000") else rnd.choice([c for c in PASTEL if c != a])
    lum = sum(int(a[i:i + 2], 16) for i in (1, 3, 5))
    return [a if lum > 150 else "#3a4a78", b]


def _starts(words, sec, moments, quick=0.0):
    """Shot boundaries of one scene: every chosen moment opens its own shot at a natural cut just before it; what lies between is
    divided into shots of about IDEAL seconds (shorter ones before the second 'quick'). Returns [(start, end, moment or None)]."""
    cuts = [c for c in scene_mod.cut_points(words, sec) if 0.3 < c < sec - 0.6]
    marks = [(0.0, None)]
    for m in moments:                       # (key second, needs until, item)
        key, need, _item = m
        near = [c for c in cuts if key - 0.70 <= c <= key - 0.12]     # (an empty stage must not wait for its thing)
        t = max(near) if near else key - 0.36
        prev = marks[-1]
        if t < 0.55:
            t = 0.0
            if prev[1] is None:
                marks[-1] = (0.0, m)
            continue
        if t - prev[0] < SHOT_MIN or (prev[1] and t < prev[1][1]):
            continue
        marks.append((round(t, 3), m))
    out = []
    for k, (t, m) in enumerate(marks):
        end = marks[k + 1][0] if k + 1 < len(marks) else sec
        stay = end
        if m and end - t > SHOT_MAX:        # the moment has been seen: the speaker takes over again
            want = max(m[1], t + 1.7)
            near = [c for c in cuts if want <= c <= min(end - SHOT_MIN, t + SHOT_MAX + 0.4)]
            stay = near[0] if near else min(end - SHOT_MIN, max(want, t + 2.2))
            if end - stay < SHOT_MIN:
                stay = end
        if m:
            out.append((t, stay, m))
        a = stay if m else t
        while end - a > 0.05:
            left = end - a
            if left <= (EARLY_MAX if a < quick else SHOT_MAX) or left < 2 * SHOT_MIN:
                out.append((a, end, None))
                break
            n = min(max(2, round(left / (EARLY_IDEAL if a < quick else IDEAL))), int(left / SHOT_MIN))
            want = a + left / n
            near = [c for c in cuts if a + SHOT_MIN <= c <= end - SHOT_MIN and abs(c - want) < 0.75]
            b = min(near, key=lambda c: abs(c - want)) if near else want
            out.append((a, b, None))
            a = b
    return out


def _moments(sc, words, sec, state, first, vertical=True):
    """What the words offer for this scene, best first, not too close together: [(second, needed until, item)]."""
    marks = sc.get("pops") or []
    pops = objects.pops(words, sec, marks, start=0.0, gap=2.4, most=3, memory=state["objects"])
    out, taken = [], []
    most = 1 if vertical else 3
    offers = cutaway.candidates(words, sec, pops, {m[1] for m in marks})
    if sc.get("plays"):                     # the storyboard has read the whole story: its choice comes first, the rules fill the holes
        for idx, key, n, play, detail, feel in _lines(sc):
            if play == "say" or idx < 0:
                continue
            s = objects._moment(words, idx, key, n)
            offers.append((5.75 + 0.01 * (play in ("stamp", "give", "get", "make")), s - 0.1, s + 1.5, dict(show="board", play=play, detail=detail, feel=feel, t=s)))
    offers += [(pts - 0.7 * state["plays"].get(it["show"], 0), s - 0.1, s + 1.5, it) for pts, s, it in meanings(words, sec)]
    for pts, t0, t1, item in sorted(offers, key=lambda c: (-c[0], c[1])):
        show = item["show"]
        if show == "hero" and item["name"].startswith("stamp_") and not sc.get("plays"):        # (the 2D sticker is a real stamp here)
            item = dict(show="stamp", word=item["name"][6:].upper().replace("_", " "), good=False)
            t0, show = item.setdefault("t", t0 + 0.08), "stamp"
        if show in PLAYS and state["plays"].get(show, 0) + sum(1 for o in out if o[2]["show"] == show) >= (most + 1 if show == "stamp" else most):
            continue
        if show in PLAYS:
            item = dict(item, t=item.get("t", t0 + 0.1))
        key = {"hero": lambda: item["pop"][0] + 0.05, "words": lambda: t0 + 0.12, "year": lambda: t0 + 0.35}.get(show, lambda: item["t"])()
        if first and key < 2.6:
            continue
        if key > sec - 0.75 or any(abs(key - x) < (1.7 if sc.get("plays") else 2.0) for x in taken):
            continue
        if show == "hero" and item["name"].startswith("stamp_"):
            continue
        if show == "hero":
            name = objects.ALIAS.get(item["name"], item["name"])
            if state["shown"].get(name, 0) >= 2:
                continue
            item["name"] = name
        if show == "words":
            line = " ".join(cutaway._bare(w) for w, _ in item["words"])
            if line in state["said"] or state["last"] == "words":
                continue
        if show == "year" and state["year"] == item["value"]:
            continue
        taken.append(key)
        until = max(key + (1.25 if show != "words" else item["words"][-1][1] - key + 0.7), key + 1.1)
        out.append((round(key, 3), min(sec, until), item))
    for _k, _u, item in out:
        if item["show"] == "hero":
            state["shown"][item["name"]] = state["shown"].get(item["name"], 0) + 1
        elif item["show"] == "words":
            state["said"].add(" ".join(cutaway._bare(w) for w, _ in item["words"]))
        elif item["show"] in PLAYS:
            state["plays"][item["show"]] = state["plays"].get(item["show"], 0) + 1
    return sorted(out, key=lambda m: m[0])


WHOLE = {"make", "run", "clock", "queue", "rain", "travel", "eat", "trend", "climb", "belt", "empty", "buried", "world", "cash_in"}
PLAYS = {"stamp", "trend", "make", "fight", "run", "rain", "queue", "laugh", "clock"}


def _act_for(item, sc, emo, rnd, state):
    """The play for one moment: its fields for toy/acts.py."""
    show = item["show"]
    bad = item.get("low") or emo in ("sad", "worried", "shocked", "angry")
    if show == "board":
        return storyboard.act(item["play"], item["detail"], item["feel"])
    if show == "stamp":
        return dict(act="stamp", word=item["word"], good=item["good"], emo2="excited" if item["good"] else emo if bad else "shocked")
    if show == "trend":
        return dict(act="trend", up=item["up"], emo2="excited" if item["up"] else "shocked")
    if show == "make":
        return dict(act="make", name=item["name"], emo2=emo if bad else "excited")
    if show == "fight":
        return dict(act="two", how="fight", emo2="angry")
    if show == "run":
        return dict(act="run", chase=item["chase"], emo2="shocked" if item["chase"] else emo if bad else "excited")
    if show == "rain":
        return dict(act="rain", emo2="excited")
    if show == "queue":
        return dict(act="queue", emo2="happy")
    if show == "laugh":
        return dict(act="group", laugh=True, crowd_emo="excited", emo2="sad")
    if show == "clock":
        return dict(act="clock", emo2=emo)
    if show in ("money", "count", "share"):
        d = {k: item[k] for k in ("value", "decimals", "comma", "prefix", "suffix", "label")}
        d["low"] = bool(item.get("low"))
        d["emo2"] = "shocked" if d["low"] else "amazed" if show == "money" else (emo if bad else "excited")
        if show == "share" or (show == "money" and state["last"] != "money"):
            return dict(d, act="share" if show == "share" else "money")
        noun = item.get("noun") or ""
        if noun in cutaway.CROWD:
            d["people"] = True
        elif objects.KEYWORDS.get(noun):
            d["name"] = objects.ALIAS.get(objects.KEYWORDS[noun], objects.KEYWORDS[noun])
        elif show == "money":
            d["name"] = "cash"
        return dict(d, act="number")
    if show == "year":
        d = dict(act="year", value=item["value"], label=item.get("label", ""), emo2=emo)
        d["from"] = state["year"]
        return d
    if show == "words":
        return dict(act="words", words=item["words"], emo2=emo)
    name, word = item["name"], item.get("said") or ""
    many = word.endswith("s") and not word.endswith("ss") and len(word) > 3 and name not in ("scissors", "coins", "cash", "headphones")
    good = "amazed" if not bad else emo
    if many or (name in BIG and state["last"] != "hero" and rnd.random() < 0.65):
        return dict(act="hero", name=name, many=many, emo2=good)
    if name in DESK and state["last"] != "desk" and rnd.random() < 0.45:
        return dict(act="desk", name=name, emo2=good)
    if name in LIGHT and rnd.random() < 0.4:
        return dict(act="thing", way="hold", name=name, emo2=good if not bad else emo)
    if state["last"] not in ("hero", "words", "number", "share", "year") and rnd.random() < 0.35:
        return dict(act="hero", name=name, many=False, emo2=good)
    return dict(act="thing", way="drop", name=name, size=1.45 if name in BIG else 1.1, emo2=good)


FRAMES = ("medium", "close", "low", "wide", "high")
MOVES = ("in", "orbit", "side", "out", "punch", "rise")


def _filler(sc, words, a, b, k, emo, rnd, state):
    """A shot without a special moment: the speaker acts what the scene is about."""
    said = [cutaway._bare(w) for w, s, _e in words if a - 0.2 <= s < b]
    low = {w for w in said}
    d = dict(emo2=emo)
    for idx, key, n, play, _detail, feel in _lines(sc):      # he only speaks here: the feeling of this sentence
        if play == "say" and feel and a - 0.05 <= objects._moment(words, max(0, idx), key, n) < b:
            d["emo2"] = emo = feel
    gag = sc.get("gag") if sc.get("gag") in ("jump", "fall_over", "spin") and not sc.get("_gag_done") else None
    extras = max(0, min(3, int(sc.get("extras") or 0)))
    if gag:
        sc["_gag_done"] = True
        d.update(act="talk", gag=gag, frame="wide", at=round(min(0.8, (b - a) * 0.4), 2))
        return d
    if k == 0 and sc.get("action") in ("walk_in", "walk_across") and state["last"] != "walk":
        return dict(d, act="walk")
    if (any(GROUP.match(w) for w in low) or extras >= 2) and state["last"] != "group" and rnd.random() < 0.75:
        return dict(d, act="group", crowd_emo=emo if emo in ("angry", "sad", "worried", "shocked") else "excited", says=_said(sc, words, a, b, emo))
    if any(DEAL.match(w) for w in low) and state["last"] != "two" and state["deals"] < 2:
        state["deals"] += 1
        return dict(d, act="two", how="deal")
    if (sc.get("rival") or len(low & {"boss", "rival", "partner", "manager", "brother", "lawyer", "president", "colleague"}) > 0) and state["last"] != "two":
        return dict(d, act="two")
    if state["since_walk"] >= 6 and state["last"] not in ("walk", "loop"):
        return dict(d, act="walk")
    frame = next(f for f in rnd.sample(FRAMES, len(FRAMES)) if f != state["frame"])
    state["frame"] = frame
    d.update(act="talk", frame=frame, move=rnd.choice(MOVES), extras=extras if frame in ("wide", "medium", "high") else 0)
    if sc.get("effect") == "confetti":
        d["effect"] = "confetti"
    d["says"] = _said(sc, words, a, b, emo)
    if state.get("wide") and frame in ("medium", "wide", "low") and not d.get("extras") and state["thing"] and state["items"] % 2 == 0:
        d["item"] = state["thing"]
    state["items"] += 1
    return d


SOUND = {"thing": [(-0.27, "swish"), (0.0, "pop")], "hero": [(-0.26, "swish"), (0.0, "boom")], "number": [(-0.2, "pop"), (0.42, "ding")], "share": [(-0.25, "pop"), (0.7, "ding")],
         "money": [(-0.2, "whoosh"), (0.45, "kaching")], "year": [(0.05 + 0.13 * k, "tick") for k in range(7)] + [(0.98, "pop")], "news": [(0.0, "whoosh"), (0.5, "pop")],
         "bars": [(0.0, "swish"), (0.3, "pop"), (0.6, "pop")], "stamp": [(-0.24, "whoosh"), (0.0, "boom")], "give": [(-0.2, "swish"), (0.22, "pop")], "giant": [(0.0, "boom"), (0.15, "boing")], "card": [(0.0, "whoosh"), (0.2, "boom"), (0.4, "pop")], "ask": [(0.0, "pop"), (0.15, "pop"), (0.3, "ding")], "open": [(0.0, "whoosh"), (0.3, "boing")], "travel": [(0.0, "zip")], "think": [(-0.4, "tick"), (-0.3, "tick"), (-0.2, "pop"), (0.0, "sparkle")],
         "smash": [(0.0, "boom"), (0.05, "crackle")], "eat": [(0.42 * k, "tick") for k in range(3)], "versus": [(0.0, "boom"), (0.25, "ding"), (0.48, "boom")], "trash": [(-0.05, "swish"), (0.4, "pop")], "trend": [(-0.2, "zip"), (0.9, "ding")], "queue": [(0.0, "murmur")],
         "reveal": [(-0.35, "crackle"), (0.0, "pop"), (0.08, "sparkle"), (0.05, "confetti")], "domino": [(0.085 * k, "tick") for k in range(8)] + [(0.82, "boom")], "scales": [(-0.05, "ding"), (0.3, "swish")],
         "door": [(-0.02, "boom")], "call": [(-0.55, "ding"), (-0.42, "ding"), (0.1, "pop")], "empty": [(0.0, "slide_down")], "belt": [(0.0, "step"), (0.38, "step"), (0.76, "step"), (1.14, "step")], "search": [(-0.3, "swish"), (0.0, "sparkle")],
         "bubble": [(-0.45, "zip"), (0.0, "pop"), (0.02, "boom"), (0.35, "deflate")], "podium": [(-0.2, "boing"), (0.05, "sparkle"), (0.0, "confetti")], "buried": [(0.12 * k, "swish") for k in range(4)], "jail": [(-0.15, "whoosh"), (0.0, "boom")],
         "tv": [(-0.1, "tick"), (0.0, "pop")], "launch": [(-0.3, "crackle"), (0.0, "whoosh"), (0.12, "boom")], "climb": [(0.32 * k, "step") for k in range(5)] + [(1.75, "ding")], "world": [(0.11 * k, "pop") for k in range(7)], "alone": [(0.0, "tick")],
         "cash_in": [(0.0, "kaching"), (0.5, "sparkle"), (0.9, "ding")],
         "clock": [(0.12 * k, "tick") for k in range(14)], "make": [], "run": [], "rain": [(0.0, "kaching"), (0.5, "sparkle")], "two": [], "desk": [(-0.05, "tick")], "group": [(0.0, "murmur")], "walk": [], "talk": [], "words": [], "loop": []}


def sounds(shot):
    """[(second in the video, kind)] of one shot."""
    t, at, act = shot["t0"], shot.get("at", 0.3), shot["act"]
    ev = [(t + (at if act not in ("year", "news", "group", "card") else 0) + dt, k) for dt, k in SOUND.get(act, [])]
    if act == "thing" and shot.get("way") == "hold":
        ev = [(t + at, "boing")]
    if act == "money" and shot.get("low"):
        ev = [(t + at + 0.15, "slide_down")]
    if act == "number" and shot.get("low"):
        ev.append((t + at + 0.8, "deflate"))
    if act == "trend" and not shot.get("up"):
        ev = [(t + at - 0.1, "slide_down"), (t + at + 0.85, "boom")]
    if act == "give" and shot.get("refuse"):
        ev = [(t + at - 0.2, "swish"), (t + at + 0.4, "deflate")]
    if act == "make":
        gap = 0.42 if shot["sec"] > 1.9 else 0.32
        ev = [(t + at + gap * k, "tick" if k < 2 else "pop") for k in range(3)] + [(t + at + gap * k, "step") for k in range(3)] + [(t + at + 2 * gap + 0.3, "sparkle")]
    if act == "run":
        ev = [(t + 0.05 + 0.25 * k, "step") for k in range(int(shot["sec"] / 0.25))] + [(t, "zip")]
    if act == "two" and shot.get("how") == "fight":
        ev = [(t + at + 0.62 * k, "pop" if k % 2 else "boom") for k in range(6) if at + 0.62 * k < shot["sec"] - 0.1]
    if act == "clock":
        ev = [x for x in ev if x[0] < t + shot["sec"] - 0.1]
    if act == "words":
        ws = shot["words"]
        ev = [(t + x, "tick" if k < len(ws) - 1 else "boom") for k, (_w, x) in enumerate(ws)]
    if act == "walk":
        ev = [(t + 0.12 + 0.28 * k, "step") for k in range(int(max(0.8, min(shot["sec"] * 0.72, shot["sec"] - 0.45)) / 0.28))]
    if act == "door" and shot.get("good"):
        ev = [(t + at - 0.3, "tick"), (t + at - 0.15, "tick"), (t + at + 0.1, "sparkle")]
    if act == "two" and shot.get("how") == "deal":
        ev = [(t + 0.55, "ding")]
    gag = {"jump": "boing", "fall_over": "slide_down", "spin": "zip"}.get(shot.get("gag"))
    if gag:
        ev.append((t + at, gag))
    if shot.get("effect") == "confetti":
        ev.append((t + max(0.0, at - 0.2), "confetti"))
    return [(round(max(0.0, x), 3), k) for x, k in ev if x < shot["t0"] + shot["sec"] + 0.05]


HUES = {"pink": "#ff6fae", "purple": "#8d5bd6", "violet": "#8d5bd6", "red": "#e5342b", "blue": "#2f7de1", "green": "#35a35a", "yellow": "#ffcf33", "orange": "#ff8a2a", "black": "#26262e", "white": "#f7f5f0",
        "gold": "#f2b632", "golden": "#f2b632", "silver": "#c3c9d4", "brown": "#8a5a34", "turquoise": "#2fb8ac", "teal": "#1f8f8a", "beige": "#e3cfa6", "grey": "#8d929e", "gray": "#8d929e"}
_HUE = "|".join(HUES)
_PAINTED = re.compile(rf"\b(?:(?:came|comes?|sold|offered|painted|dyed|available|launched)\b(?: \w+){{0,3}}?|(?:made|turned)\b(?: it| them)?) (?:in )?(?:bright |hot |light |dark |shocking )?({_HUE})\b(?! (?:friday|monday|market|flag|carpet|tape|house|card|light|ink|numbers?))", re.I)
_COLOURED = re.compile(rf"\b({_HUE})\b(?! (?:friday|monday|market|flag|tape))(?:,? (?:and|or) (?:{_HUE}))?(?: (?!and\b|the\b|of\b|in\b|with\b|his\b|her\b|to\b|for\b|on\b|at\b|or\b|from\b|became\b|was\b|is\b)[\w'-]+)? (?P<noun>[a-z]+)\b", re.I)
_DIRECT = re.compile(rf"\b({_HUE})\b(?! (?:friday|monday|market|flag|tape))(?:,? (?:and|or) (?:{_HUE}))? (?P<noun>[a-z]+)\b", re.I)


def paints(title, narrations, thing=None):
    """{object: colour} as the story tells it: 'a pink pen' is shown as a pink pen. The first colour said about a thing counts, the title first."""
    out = {}
    for text in [title, *narrations]:
        for m in [*_DIRECT.finditer(str(text or "")), *_COLOURED.finditer(str(text or ""))]:
            noun = m.group("noun").lower()
            name = objects.KEYWORDS.get(noun) or objects.KEYWORDS.get(noun.rstrip("s"))
            if name:
                out.setdefault(objects.ALIAS.get(name, name), HUES[m.group(1).lower()])
    if thing and thing not in out:
        m = next((m for t in narrations for m in [_PAINTED.search(str(t or ""))] if m), None)
        if m:
            out[thing] = HUES[m.group(1).lower()]
    return out


CARS = re.compile(r"\b(cars?|automobiles?|vehicles?|trucks?|vans?|suvs?|sedans?|dealerships?|drivers?|ferrari|lamborghini|toyota|tesla|volkswagen|chevrolet|cadillac|chrysler|bmw|honda|nissan|porsche|ford motor)\b", re.I)


LEAFY = {"street", "suburb", "village", "market", "university", "hotel", "museum", "townhall", "forest", "camp", "farm", "harvest", "home", "restaurant", "cafe", "office", "headquarters", "city", "fair"}


def depth(shots, covers=()):
    """Where the sun comes from (in a room through a window), and in about every third suitable shot leaves right before the lens (29 Dec 2026)."""
    since = 2
    for s in [*shots, *covers]:
        s["inside"] = s.get("place") in stagecraft.INDOOR and s.get("place") != "studio"
    for s in shots:
        since += 1
        if since > 2 and s.get("act") in ("talk", "two", "walk", "crowd", "stroll") and s.get("place") in LEAFY and s.get("frame") in (None, "medium", "wide") and not s.get("zoom"):
            s["near"], since = "leaves", 0


def build(scenes, voiced, cast, title, brand="", cover_objects=(), levels=None, vertical=True, profile="4k60", cover_lines=()):
    """scenes and voiced = [(words, seconds, wav)] of the video in order. levels: loudness 0..1 per picture of the film.
    A scene {'card': title, 'number': n} without words is the card of a new chapter.
    Returns {'plan', 'sfx', 'mute', 'free'}: the plan for toy/film.py, the sounds, the seconds without captions, the shots in which
    the channel's plate may appear."""
    how, k_ = PROFILES[profile], 0 if vertical else 1
    fps, seed = how["fps"], zlib.crc32(title.encode()) % 9973
    rnd = random.Random(seed)
    colors = _hexes(brand, seed)
    text = " ".join(s.get("narration") or "" for s in scenes).lower()
    festive = "christmas" in text or "santa" in text
    state = {"objects": {"scene": 0, "last": {}, "count": {}}, "shown": {}, "said": set(), "last": "", "year": None, "deals": 0, "frame": "", "since_walk": 0, "stage": seed, "plays": {}, "opening": [], "wide": not vertical, "thing": None, "items": 0, "others": 0, "strangers": 2, "who": "", "main": cast["main"].look.get("gender", "male")}
    total = sum(v[1] for v in voiced)
    w, h = (1080, 1920) if vertical else (1920, 1080)
    shots, offset = [], 0.0
    whole = " ".join([title] + [str(s.get("narration") or "") for s in scenes])
    state["rival"] = bool(cast.get("rival"))
    pairs = re.findall(r"\b[A-Z][a-z]+ [A-Z][a-z]+\b", " ".join(str(s.get("narration") or "") for s in scenes))
    state["stars"] = {n for n in pairs if pairs.count(n) >= 2 or (vertical and state.get("main") == "female" and pairs.count(n) == 1 and n == pairs[0])}
    tour = stagecraft.Tour(rnd, story=stagecraft.relevance(whole))
    thing = next((objects.ALIAS.get(n, n) for n in cover_objects if objects.exists(n)), None)
    if thing is None:
        thing = next((objects.ALIAS.get(m[1], m[1]) for s in scenes for m in s.get("pops") or [] if objects.exists(m[1])), None)
    for i, (sc, (words, sec, _wav)) in enumerate(zip(scenes, voiced)):
        if sc.get("card"):
            state["stage"] += 1
            c = STAGES[state["stage"] % len(STAGES)]
            shots.append(dict(act="card", title=str(sc["card"]), number=sc.get("number", 2), place="studio", mood="day", set_seed=1, colors=[c[0], colors[1]], accent=c[1], festive=False,
                              emo="happy", emo2="excited", at=0.2, seed=seed + 13 * len(shots), t0=round(offset, 3), sec=round(sec, 3), id=len(shots)))
            state.update(last="card", frame="", suit=SUITS[(seed + int(sc.get("number", 2))) % len(SUITS)])
            offset += sec
            continue
        emo = rig.clean_emotion(sc.get("emotion"))
        place = place_for(sc.get("background"), seed + i)
        mood = sc.get("mood") if sc.get("mood") in ("day", "warm", "gold", "night", "crisis", "cold") else "day"
        last_scene = i == len(scenes) - 1
        end = sec
        if last_scene and vertical:         # the last seconds belong to the seam
            cuts = [c for c in scene_mod.cut_points(words, sec) if sec - 2.9 <= c <= sec - 1.3]
            end = cuts[0] if cuts else max(0.0, sec - 1.9)
        base = dict(place=place, mood=mood, set_seed=seed % 97 + sum(ord(c) for c in place), colors=colors, festive=festive, emo=emo)
        pieces = []
        chart = sc.get("chart")
        opener = i == 0 and vertical        # the headline stands at the top for up to three seconds: no big number or newspaper under it
        if isinstance(chart, dict) and chart.get("points") and not opener:
            pts = [[str(p[0]), float(p[1])] for p in chart["points"]]
            if len(pts) > 4:                # four towers tell the story: the first, the highest, the last and one between
                top = max(range(len(pts)), key=lambda k: pts[k][1])
                keep = {0, top, len(pts) - 1}
                keep |= {next(k for k in sorted(range(len(pts)), key=lambda k: abs(k - len(pts) / 2)) if k not in keep)}
                pts = [pts[k] for k in sorted(keep)]
            split = next((c for c in scene_mod.cut_points(words, sec) if 2.6 <= c <= 4.2 and end - c >= SHOT_MIN), min(end, 3.6))
            if end - split < SHOT_MIN:
                split = end
            if chart.get("type") == "counter" or len(pts) == 1:
                v = pts[0][1]
                pieces.append((0.0, split, dict(act="number", value=v, decimals=0 if v == int(v) else 1, comma=v >= 10000, prefix=chart.get("prefix", ""),
                                                suffix=(" " + chart["suffix"].strip()) if chart.get("suffix") else "", label=pts[0][0].upper(), emo2="amazed", at=0.5)))
            else:
                pieces.append((0.0, split, dict(act="bars", points=pts, title=chart.get("title", ""), prefix=chart.get("prefix", ""), suffix=chart.get("suffix", ""), emo2=emo, at=0.45)))
            head = split
        elif sc.get("headline") and not opener:
            head = next((c for c in scene_mod.cut_points(words, sec) if 2.2 <= c <= 3.4), min(end, 2.8))
            pieces.append((0.0, head, dict(act="news", headline=sc["headline"].get("text") if isinstance(sc["headline"], dict) else str(sc["headline"]), emo2="shocked" if emo in (
                "sad", "worried", "angry", "shocked") else "amazed", at=0.5)))
        elif i == 0 and vertical:           # the opening picture: speaker and thing, before anything else happens
            cuts = [c for c in scene_mod.cut_points(words, sec) if 1.3 <= c <= 2.6]
            head = cuts[0] if cuts else min(end, 1.9)
            pieces.append((0.0, head, dict(act="loop", scene=variety.pick(OPENINGS if thing else OPENINGS[1:4], "opening", "short", seed=seed), name=thing, emo2="shocked" if acting.valence(sc["narration"]) < 0 else "amazed", at=round(head * 0.5, 2))))
        elif i == 0:                        # long: the promise of the cover stands on the left for three seconds
            cuts = [c for c in scene_mod.cut_points(words, sec) if 2.8 <= c <= 4.0]
            head = cuts[0] if cuts else min(end, 3.1)
            pieces.append((0.0, head, dict(act="open", scene=variety.pick(OPENINGS if thing else OPENINGS[1:4], "opening", "long", seed=seed), name=thing, emo2="shocked" if acting.valence(sc["narration"]) < 0 else "amazed", at=round(head * 0.45, 2))))
        else:
            head = 0.0
        asks = str(sc.get("ask") or "").strip()
        if asks and end - head > 5.0:       # the open question at the end of a chapter
            cuts = [c for c in scene_mod.cut_points(words, sec) if sec - 3.9 <= c <= sec - 2.6]
            end = cuts[0] if cuts else sec - 3.1
        if end - head > 0.05:
            rest = [(x[0], x[1] - head, x[2] - head) for x in words if x[1] >= head - 0.05 and x[1] < end]
            sub = dict(sc, pops=[m for m in sc.get("pops") or []]) if head == 0 else dict(sc, pops=None)
            if head and sc.get("pops"):     # the director's marks count words from the start of the scene
                gone = sum(1 for x in words if x[1] < head - 0.05)
                sub["pops"] = [[m[0] - gone, m[1], m[2], max(1, m[3] - gone)] for m in sc["pops"] if m[0] >= gone]
            if head and sc.get("plays"):
                gone = sum(1 for x in words if x[1] < head - 0.05)
                sub["plays"] = [[m[0] - gone, m[1], max(1, m[2] - gone)] + m[3:] for m in sc["plays"] if m[0] >= gone]
            length = end - head
            for k, (a, b, m) in enumerate(_starts(rest, length, _moments(sub, rest, length, state, i == 0 and head == 0), EARLY - offset - head if vertical else 0.0)):
                if m:
                    d = _act_for(m[2], sc, emo, rnd, state)
                    d["at"] = round(max(0.12, m[0] - a), 3)
                    if d["act"] in WHOLE:       # these need the whole shot: they begin at once
                        d["at"] = min(d["at"], 0.30)
                    if d["act"] == "words":
                        d["words"] = [[x, round(max(0.05, y - a), 3)] for x, y in d["words"]]
                    if m[2]["show"] == "year":
                        state["year"] = m[2]["value"]
                else:
                    d = _filler(sc, rest, a, b, k if head == 0 else k + 1, emo, rnd, state)
                    if i == 0 and d["act"] == "talk" and offset + head + a < 9:     # the first seconds: something to look at in every shot
                        fresh = [x for x in ("hold", "crowd", "many") if x not in state["opening"] and not (x != "crowd" and (thing is None or state["last"] in ("hero", "thing")))
                                 and not (x == "hold" and any(s_[2] and s_[2].get("way") == "hold" for s_ in pieces))]
                        if state["last"] in ("talk", "loop", "open") and fresh:
                            state["opening"].append(fresh[0])
                            d = {"hold": dict(act="thing", way="hold", name=thing, emo2="excited" if emo not in ("sad", "worried", "angry", "shocked") else emo),
                                 "crowd": dict(act="group", crowd_emo=emo if emo in ("angry", "sad", "worried", "shocked") else "excited", emo2=emo, says=_said(sc, rest, a, b, emo)),
                                 "many": dict(act="hero", name=thing, many=thing not in BIG, emo2=emo)}[fresh[0]]
                    d.setdefault("at", round(min(1.0, (b - a) * 0.45), 2))
                state["last"] = d["act"]
                if d.get("name") and d["act"] != "think":
                    state["thing"] = d["name"]              # what the story is about just now
                state["since_walk"] = 0 if d["act"] == "walk" else state["since_walk"] + 1
                pieces.append((head + a, head + b, d))
        if last_scene and vertical:
            pieces.append((end, sec, None))
        elif asks and end < sec:
            pieces.append((end, sec, dict(act="ask", text=asks, emo2="thinking", at=0.3)))
            state["last"] = "ask"
        spots = _spots(sc, words)
        for a, b, d in pieces:
            if d is None:                   # exactly the first shot again
                d = dict(shots[0], ending=True) if shots and shots[0]["act"] == "loop" else dict(act="talk", emo2=emo, at=0.4, **base)
            else:
                d = dict(base, **d)
                here = _here(spots, a, b, sec) if d["act"] in ("talk", "walk", "group", "loop", "open") else _here(spots, a + d.get("at", 0.0), min(b, a + d.get("at", 0.0) + 0.4), sec)
                _sober(d, here[1], whole, thing)
                if d["act"] in STUDIO:
                    state["stage"] += 1
                    c = STAGES[state["stage"] % len(STAGES)]
                    if d.get("low"):
                        c = STAGES[1]
                    elif d["act"] in ("money",):
                        c = STAGES[5]
                    d.update(place="studio", colors=[c[0], colors[1]], accent=c[1], mood="day", festive=False, set_seed=state["stage"])
                    _people(d, here, state, rnd)
                else:
                    near = f"{here[1]} {sc.get('background') or ''}"
                    wish = [x for x in ([here[2]] if here[2] else []) + stagecraft.spoken_place(here[1]) if stagecraft.belongs(x, near, tour.story)]
                    wish = {"jail": ["prison"], "belt": ["factory", "plant", "warehouse"], "empty": ["market", "street", "suburb"], "tv": ["home", "tvstudio"]}.get(d["act"]) or wish or ([place] if not tour.now else [])
                    first = not shots and vertical
                    spot = tour.step(wish or [x for x in (place, *stagecraft.COUSINS.get(place, "").split()) if stagecraft.belongs(x, near, tour.story)], act=d["act"], fixed=first)
                    d.update(place=spot, set_seed=seed % 97 + sum(ord(c_) for c_ in spot))
                    _people(d, here, state, rnd, spot if spot in wish else "")
                d["seed"] = seed + 13 * len(shots)
            d.update(t0=round(offset + a, 3), sec=round(b - a, 3), id=len(shots))
            shots.append(d)
        for x in cutaway._spread(words):
            if cutaway._is_year(x[0]):
                state["year"] = int(cutaway._bare(x[0]))
        offset += sec
    n_all = round(total * fps)
    for k, d in enumerate(shots):           # whole pictures, no gap and no overlap
        d["f0"] = round(d["t0"] * fps)
        nxt = round(shots[k + 1]["t0"] * fps) if k + 1 < len(shots) else n_all
        d["n"] = max(1, nxt - d["f0"])
        d["voice"] = None if d.get("who") else [round(float(x), 2) for x in (levels or [])[d["f0"]:d["f0"] + d["n"]]] or None
        d["peek"] = max(0, min(d["n"] - 1, round((d.get("at", 0.3) + 0.6) * fps)))
    _cuts(shots, rnd)
    # the covers: composition, side, face and place change from video to video (variety.py), and the second one is different again
    kind_, other = "short" if vertical else "long", [objects.ALIAS.get(n, n) for n in cover_objects if objects.exists(n) and objects.ALIAS.get(n, n) != thing]
    best = max((x for x in tour.story if x in stagecraft.PLACES), key=lambda x: (tour.story[x], stagecraft.CONTEXT[x][0]), default="")
    grounds = [x for x in dict.fromkeys([tour.home if not shots else next((s["place"] for s in shots if s["place"] != "studio"), ""), best, "studio"]) if x]
    covers, taken = [], []
    for k in range(1 if vertical else 2):
        line = " ".join(str(x) for x in (list(cover_lines)[k:k + 1] or list(cover_lines)[:1] or [()])[0])
        item = (other or [thing])[0] if k else thing
        layouts = [x for x in LAYOUTS if item or x in ("face", "duel", "crowd", "point")]
        if vertical:                                    # upright the words stand above the head: a thing held up there cannot be seen
            layouts = [x for x in layouts if x != "hold"]
        how_ = variety.pick(layouts, "cover", kind_, seed=seed + 3 * k, skip=taken)
        face = variety.pick(cover_faces(line or title), "face", kind_, seed=seed + k)
        ground_ = variety.pick(grounds, "ground", kind_, seed=k, skip=[c_["place"] for c_ in covers])
        c = STAGES[(seed + 3 * k) % len(STAGES)]
        taken.append(how_)
        covers.append(dict(act="cover", peek=0, title="", layout=how_, side="left" if (seed + k + len(variety.history(kind_))) % 3 == 0 and not vertical else "right", place=ground_, mood="day" if ground_ == "studio" else ("day", "warm", "gold")[(seed + k) % 3],
                           set_seed=seed % 97 + sum(ord(c_) for c_ in ground_), colors=[c[0], colors[1]], accent=c[1], festive=False, emo=face, name=item, seed=seed + k, f0=n_all + k, n=1, t0=total, sec=1.0, id=len(shots) + k, at=0.0, voice=None))
        if stagecraft.hat_for(ground_, title) and k:
            covers[-1]["hat"] = list(stagecraft.hat_for(ground_, title))
        if how_ == "hold":
            covers[-1]["hat"] = ["none", "#000000"]          # (the thing is over his head: a tall hat would push it out of the picture)
    looks = [look3d(rig.clean_look({}, seed * 3 + k, gender="random")) for k in range(6)]
    depth(shots, covers)
    plan = {"fps": fps, "w": w, "h": h, "frames": n_all, "title": title, "samples": how["samples"], "cover_samples": 24, "scale": how["scale"][k_], "base": how["base"][k_], "out": [w * how["out"], h * how["out"]], "profile": profile,
            "bands": [[255, 255, 255], _rgb(shots[0].get("accent") or "#ffd23e"), _rgb(colors[0])], "main": look3d(cast["main"].look),
            "rival": look3d(cast["rival"].look) if cast.get("rival") else look3d(rig.clean_look({"hat": "top"}, seed + 5)), "crowd": looks, "roles": stagecraft.PEOPLE, "shots": shots + covers, "covers": len(covers),
            "paint": paints(title, [s.get("narration") for s in scenes], thing), "story": {"cars": thing == "car" or bool(CARS.search(title)) or len(CARS.findall(whole)) >= 3, "thing": thing}}
    a, b = plan["main"].get("suit"), plan["rival"].get("suit")
    if _near(a, b):                         # two people, two colours: the viewer must know at once who is who
        plan["rival"]["suit"] = next(c for c in ("#c8452f", "#2f6fbf", "#2f8f5b", "#8a4fbf", "#d08a1e") if not _near(a, c))
    for x in audit(plan):
        print("3D plan repaired:", x)
    if festive:
        plan["crowd"][0]["hat"] = plan["crowd"][3]["hat"] = "santa_hat"
    ev = [x for d in shots for x in sounds(d)]
    for d in shots[1:]:                     # every cut is heard, unless the shot itself begins with a sound
        kind = edits.SOUND[d.get("cut") or "cut"]
        if d["act"] not in ("money", "news", "card") and not any(abs(d["t0"] - x[0]) < 0.12 or (kind == "tick" and abs(d["t0"] - x[0]) < 0.22) for x in ev):
            ev.append((round(max(0.0, d["t0"] - (0.03 if kind == "swish" else 0.0)), 3), kind))
    mute = [(d["t0"], d["t0"] + d["sec"]) for d in shots if d["act"] == "words"]
    free = [(d["t0"], d["t0"] + d["sec"]) for d in shots if d["act"] in ("talk", "walk", "two", "group", "desk", "clock", "queue", "give", "travel", "make", "run", "eat", "smash", "trash")]
    style = {"cover": [c_["layout"] for c_ in covers], "face": covers[0]["emo"], "ground": covers[0]["place"], "opening": shots[0].get("scene", shots[0]["act"]), "place": shots[0]["place"], "palette": covers[0]["colors"][0]}
    return {"plan": plan, "sfx": sorted(ev), "mute": mute, "free": free, "style": style, "hook_end": hook_end(shots)}


STUDIO = {"hero", "number", "share", "words", "year", "bars", "news", "stamp", "trend", "versus", "ask", "scales", "bubble", "podium", "world", "domino", "climb", "door", "alone"}
HIGH = {"number", "year", "words", "bars", "news", "trend", "money"}      # shots with large letters of their own in the upper half


def hook_end(shots, longest=2.9):
    """The headline of a Short goes when the first shot with its own big letters comes (26 Dec 2026: '250 COPIES' stood under it)."""
    t = next((d["t0"] for d in shots if d["act"] in HIGH and d["act"] != "cover"), longest)
    return round(max(0.0 if t < 0.8 else 0.8, min(longest, t - 0.05)), 2)


TWO = {"two", "give", "giant", "run", "podium"}         # the main person and another one


def _people(d, here, state, rnd, place=""):
    """Who acts: usually the main person, dressed for the place; when the sentence is about somebody else, that person for one shot.
    Whoever is alone in the picture is of the narrator's kind, because the narrator has the voice of the main person."""
    who, me = here[3] or stagecraft.person(here[1]), state.get("main") or "male"
    if d["act"] not in TWO:
        who = stagecraft.fits(who, here[1])
    if who == "woman" and me == "female" and not stagecraft.OTHER_WOMAN.search(here[1]):
        who = next((w for r, w in stagecraft.WHO if w != "woman" and d["act"] in TWO and r.search(here[1])), "")                           # (26 Dec 2026: half of Beatrix Potter's film showed another woman, because the text said 'she')
    if who and stagecraft.PEOPLE.get(who, {}).get("gender") == me and any(n in here[1] for n in state.get("stars") or ()):
        who = ""                            # ('The real inventor was a woman named Lizzie Magie': that is the main person herself, not some scientist)
    if d["act"] in TWO:
        if d.get("how") != "fight" and who:
            d["other"] = who
        elif d.get("how") != "fight" and d["act"] not in ("podium", "giant") and (state["others"] % 2 or not state.get("rival")):
            # (the stranger with the top hat is only a rival; whoever gets, takes or talks is somebody who belongs there)
            d["other"] = stagecraft.partner(d.get("place", ""), d.get("how"), rnd, state["who"])
        state["others"] += 1
        state["who"] = d.get("other", "")
    elif who and state["strangers"] >= (1 if here[3] else 2) and d["act"] in ("talk", "walk", "think", "desk", "make", "eat", "call", "search", "thing", "belt", "tv", "buried", "alone") and d.get("way") != "hold" and not d.get("gag"):
        named = stagecraft.WOMEN if me == "male" else stagecraft.MEN
        if stagecraft.ROLES[who]["gender"] != me and not named.search(here[1]):
            who = stagecraft.like(who, me)
        d["who"] = who                      # (at most every second shot when the storyboard names the person, else every third)
        d["voice"] = None
        d["hush"] = stagecraft.PEOPLE[who]["gender"] != me      # (somebody the words name: seen with closed lips)
        state["strangers"] = 0
        return
    if state.get("suit"):
        d["suit"] = state["suit"]           # (a new chapter, new clothes)
    state["strangers"] += 1
    hat = stagecraft.hat_for(place, here[1]) if d["act"] not in ("loop", "open") else None
    if hat:
        d["hat"] = list(hat)


SUITS = ("#7a2f3d", "#2f6b4f", "#5a4a8a", "#8a5a2b", "#1f6f8a", "#3c3f4a", "#b4552d")      # what the main person wears from the second chapter on
OPENINGS = ("stand", "round", "near", "crowd", "giant", "fall")                 # toy/acts.py loop() and open_()
LAYOUTS = ("face", "giant", "hold", "duel", "peek", "crowd", "point")         # toy/acts.py cover()


def cover_faces(line):
    """The faces that fit the words of a cover, several of them: the same open mouth on every cover is what people stop seeing."""
    up = str(line).upper()
    if re.search(r"\b(SUED|BANNED|FIRED|FIGHT|WAR|STOLE|STOLEN|COPIED|LIED|BETRAY\w*|RIVALS?|ANGRY)\b", up):
        return ("angry", "shocked", "worried")
    if re.search(r"\b(NO|NOBODY|NEVER|REJECT\w*|FAIL\w*|LOST|BROKE\w*|BANKRUPT\w*|CLOSED|DIED|MISTAKES?|WRONG|FORGOT|LAUGHED|REFUSED|SOLD OUT|RAN OUT)\b", up) or acting.valence(line) < 0:
        return ("shocked", "worried", "sad", "angry")
    return ("amazed", "excited", "smug", "happy", "thinking")


def _rgb(c):
    c = c.lstrip("#")
    return [int(c[k:k + 2], 16) for k in (0, 2, 4)]


def _cuts(shots, rnd):
    """How every shot begins (cuts.py). A new place: the camera is torn there, or a wipe; a number or a stamp: push, zoom, flash; the
    same place: mostly the plain cut. A new chapter always comes with the coloured bands. Sad moments get no games."""
    last, used = "", {}
    for a, b in zip(shots, shots[1:]):
        sad = b.get("emo2", b.get("emo")) in ("sad",) or b.get("emo") == "sad"
        if b["act"] == "card":
            pool = ["bands"]
        elif b["act"] == "words":
            pool = ["flash", "cut", "zoom"]
        elif sad:
            pool = ["cut", "cut", "whip", "whip_left"]
        elif b.get("ending"):
            pool = ["whip", "zoom"]
        elif b["act"] == "year":                    # a jump in time
            pool = ["leak", "leak", "swirl", "ripple", "flash"]
        elif b["place"] == "studio" and b["act"] != "talk":
            pool = ["push", "zoom", "flash", "bands", "whip_up", "iris", "tiles", "star"]
        elif a["place"] != b["place"] or a.get("set_seed") != b.get("set_seed"):
            pool = ["whip", "whip_left", "iris", "zoom", "bands", "push", "whip_up", "tiles", "ripple", "leak", "star" if b.get("emo") in ("happy", "excited", "amazed") else "swirl"]
        else:
            pool = ["cut", "cut", "cut", "zoom", "whip"]
        pool = [k for k in pool if k != last or k == "cut"] or pool
        kind = min(pool, key=lambda k: (used.get(k, 0) if k != "cut" else 0) + rnd.random() * 1.6)        # (the one that was seen least comes sooner)
        if b["n"] < edits.LENGTH[kind] + 30:
            kind = "cut"
        b["cut"] = kind
        used[kind] = used.get(kind, 0) + 1
        last = kind


def plate_time(free, total, lo=0.45, hi=0.86, need=3.05, busy=()):
    """When the channel's plate slides in: over shots of the speaker, after the middle of the video. None: no place."""
    spans = []
    for a, b in sorted(free):
        if spans and abs(a - spans[-1][1]) < 0.05:
            spans[-1][1] = b
        else:
            spans.append([a, b])
    good = [(a, b) for a, b in spans if b - a >= need and a + need <= total * hi and b >= total * lo + need and not any(x < b and y > a for x, y in busy)]
    return round(max(good[0][0] + 0.05, total * lo if good[0][0] < total * lo else 0), 3) if good else None


def vocab():
    """What toy/things.py knows about the drawn objects (Blender has no Pillow)."""
    return {"C": objects.C, "O": objects.O, "ALIAS": objects.ALIAS}


def known(name):
    return objects.ALIAS.get(name, name) in objects.O or objects.ALIAS.get(name, name) in props.PROPS


def describe(plan):
    """One line per shot, for people."""
    out = []
    for d in plan["shots"]:
        more = (d.get("title") if d["act"] == "card" else "") or " ".join(x for x in (d.get("name"), d.get("name2")) if x) or d.get("headline") or d.get("word") or (("up" if d["up"] else "down") if "up" in d else "") or " ".join(f"{q}@{x}" for x, q in d.get("says") or []) or " ".join(w for w, _ in d.get("words", [])) or (
            f"{d.get('prefix', '')}{d['value']}{d.get('suffix', '')} {d.get('label', '')}" if "value" in d else "")
        out.append(f"{d['t0']:6.2f} {d['sec']:4.1f}s {d['act']:7s} {d.get('way') or d.get('how') or d.get('frame') or '':7s} {d['place']:10s} {d['emo']:>8s}->{d.get('emo2', ''):8s} {d.get('cut') or '-':9s} {more}")
    return "\n".join(out)


if __name__ == "__main__":
    with open(os.path.join(HERE, "toy", "vocab.json"), "w", encoding="utf-8") as fh:
        json.dump(vocab(), fh, separators=(",", ":"))
