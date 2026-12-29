"""The channel learns from its own numbers.

- every produced video is logged in produced.json (title, other titles, story angle, brand)
- stats.py fills in the YouTube views once a week (matched by title, so hand uploads count too)
- pick_angle() then chooses story angles that got more views more often, while still trying the others
"""
import datetime
import json
import random
import re

PRODUCED = "produced.json"

ANGLES = [
    "THE RISE: the one move that turned a small start into a giant",
    "THE COLLAPSE: how a giant fell",
    "THE COMEBACK: a company that almost died and came back",
    "THE RIVALRY: two companies fighting for the same customers",
    "THE GAMBLE: one risky decision that changed everything",
    "THE BIG MISTAKE: a famous business blunder and what it cost",
    "THE HIDDEN MACHINE: how a company really makes its money",
    "THE NUMBERS: one shocking number and the true story behind it",
    "WENT HILARIOUSLY WRONG: a real business plan, launch or ad that backfired in a funny way",
    "THE ABSURD DETAIL: a true, weird fact behind a famous brand and how it made (or lost) money",
    "THE EVERYDAY QUESTION: something everybody has seen in a shop, on a plane or at home, why it really works that way and who earns money with it",
    "THE STRANGE MOVE: somebody did something with money that looked insane, and the reason behind it was clever, crooked or both",
]

# Until our own numbers speak: the business videos with 10 to 13 million views on the biggest 3D channel are one mistake with a huge
# consequence; the strange story behind a famous name or logo got 4 to 5 million (docs/RAKIPLER_VE_3D.md, December 2026).
PRIOR = {"THE BIG MISTAKE": 1.6, "WENT HILARIOUSLY WRONG": 1.5, "THE ABSURD DETAIL": 1.3, "THE COLLAPSE": 1.2, "THE HIDDEN MACHINE": 0.8, "THE NUMBERS": 0.8}

# 27 Dec 2026, seen by the owner: a small channel with drawn still pictures got 394,000, 104,000 and 93,000 views in three weeks for LONG videos about
# things everybody has met and nobody has thought about, while its Shorts got 40 to 70. Our long brand histories got 0 to 11. A long video is chosen
# by its question, so about every third one asks such a question; our own numbers decide how it goes on.
PRIOR_LONG = {"THE EVERYDAY QUESTION": 6.0, "THE STRANGE MOVE": 1.2}
# 29 Dec 2026: the 15 newest Shorts of the most watched cartoon-story channel (497,000 to 33 million views) name no brand at all. Each one is a strange thing
# somebody did, with the reason held back. Our own best one (KFC at Christmas, 1,290) was such a story too; the brand histories after it got 75 to 150.
PRIOR_SHORT = {"THE EVERYDAY QUESTION": 0.9, "THE STRANGE MOVE": 9.0}

MIN_AGE_DAYS = 7  # views are compared after a video has had a week


def load(path=None):
    try:
        with open(path or PRODUCED, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def save(items, path=None):
    with open(path or PRODUCED, "w", encoding="utf-8") as f:
        json.dump(items[-400:], f, indent=1, ensure_ascii=False)


def log_produced(kind, title, alt_titles=(), angle="", brand="", path=None, niche="business", begins=""):
    items = load(path)
    items.append({"date": str(datetime.date.today()), "kind": kind, "title": str(title),
                  "alt_titles": [str(t) for t in alt_titles or [] if t][:6], "angle": angle, "brand": brand or "",
                  "niche": niche or "business", "begins": " ".join(str(begins).split()[:48])})
    save(items, path)


def openings(kind, path=None):
    """What our own viewers did with our own beginnings, for the writers: the two that held them best and the two that lost them.
    '' until four videos of this kind have a measured curve (insights.py)."""
    got = sorted((x for x in load(path) if x.get("kind") == kind and x.get("kept15") and x.get("begins")), key=lambda x: -x["kept15"])
    if len(got) < 4 or got[0]["kept15"] - got[-1]["kept15"] < 8:
        return ""
    line = lambda x: f"- {x['kept15']:.0f} of 100 viewers were still there after 15 seconds: \"{x['begins']} ...\""  # noqa: E731
    return ("MEASURED ON OUR OWN VIEWERS (learn why, never copy the words)\nThese beginnings held them best so far (still too few: 70 of 100 is the goal, so be better than these):\n" + "\n".join(line(x) for x in got[:2])
            + "\nThese lost them:\n" + "\n".join(line(x) for x in got[-2:]) + "\n\n")


def note_id(video_id, kind, path=None):
    """Right after the upload: the newest video of this kind gets its YouTube number, so its views are found even when the title changes
    later (27 Dec 2026: two videos with repaired titles had lost their numbers, and the channel could not learn from them)."""
    items = load(path)
    x = next((x for x in reversed(items) if x.get("kind") == kind), None)
    if not x or x.get("video_id") or not video_id:
        return False
    x["video_id"] = video_id
    save(items, path)
    return True


def _norm(t):
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", str(t).lower()).split())


def _median(xs):
    xs = sorted(xs)
    n = len(xs)
    return 0 if not n else (xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2)


def angle_weights(angles, kind, items=None):
    """Weight per angle: median views of that angle compared with the median of all videos of this kind.
    Angles with fewer than 2 measured videos keep weight 1 (keep exploring)."""
    items = load() if items is None else items
    done = [x for x in items if x.get("kind") == kind and isinstance(x.get("views"), (int, float))
            and x.get("age_days", 0) >= MIN_AGE_DAYS]
    held = [x["watched_pct"] for x in done if x.get("watched_pct")]
    usual = _median(held) if len(held) >= 4 else 0

    def worth(x):
        """Views, and (when insights.py knows it) whether the people who came also stayed."""
        stay = max(0.6, min(1.6, x["watched_pct"] / usual)) if usual and x.get("watched_pct") else 1.0
        return x["views"] * stay
    base = _median([worth(x) for x in done])
    w = {}
    for a in angles:
        v = [worth(x) for x in done if x.get("angle") == a]
        head = a.split(":")[0]
        first = (PRIOR_LONG if kind == "long" else PRIOR_SHORT).get(head, PRIOR.get(head, 1.0))
        if len(v) >= 2 and base > 0:
            # (a kind that starts with a big share keeps it when it is watched as much as the others, and loses it when it is not)
            w[a] = max(0.4, min(2.5, _median(v) / base)) * max(1.0, first / 2.5)
        else:
            w[a] = first
    return w


def pick_angle(angles, kind, items=None, rng=random, quiet=False):
    items = load() if items is None else items
    w = angle_weights(angles, kind, items)
    last = [x.get("angle") for x in items[-2:]]  # never the same angle as the last two videos
    pool = [a for a in angles if a not in last] or list(angles)
    choice = rng.choices(pool, weights=[w[a] for a in pool])[0]
    if not quiet and any(abs(v - 1) > 1e-9 for v in w.values()):
        print("Angle weights from past views:", {a.split(":")[0]: round(v, 2) for a, v in w.items()})
    return choice


def match_uploads(items, uploads, today=None):
    """Puts YouTube numbers on the logged videos. uploads: [{id, title, published (YYYY-MM-DD), views}].
    Returns how many logged videos were matched."""
    today = today or datetime.date.today()
    by_title = {}
    for u in uploads:
        by_title.setdefault(_norm(u.get("title")), u)
    n = 0
    for x in items:
        u = next((v for v in uploads if v.get("id") == x["video_id"]), None) if x.get("video_id") else None
        u = u or next((by_title[t] for t in [_norm(x.get("title"))] + [_norm(a) for a in x.get("alt_titles") or []]
                       if t in by_title), None)
        if not u:
            continue
        x["video_id"] = u.get("id")
        x["views"] = int(u.get("views") or 0)
        x["likes"] = int(u.get("likes") or 0)
        try:
            pub = datetime.date.fromisoformat(str(u.get("published"))[:10])
            x["age_days"] = (today - pub).days
        except ValueError:
            pass
        n += 1
    return n
