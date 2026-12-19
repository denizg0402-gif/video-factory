"""Hata analisti - the error analyst. Once a week (inside `stats.py report`) it studies the channel's own record
and writes down what to do better. No AI call: counting and comparing only, so it can never invent a lesson.

1. Packaging lessons from our own YouTube numbers: videos are split into winners and losers per format (Shorts
   only compete with Shorts), and simple features are compared - a number in the title, the brand in the
   first words, title length, the story angle, the day of the week. A lesson is only written when both sides
   have at least 3 videos and the gap is big (1.5x). The lessons go to lessons.json, which the packaging
   meeting (meeting.py) reads before it votes.
2. Production lessons from the repair workshop's history (workshop_history.json): which flaws keep coming
   back, so the next fix goes where it is needed most.
"""
import datetime
import json
import re
from collections import Counter

LESSONS = "lessons.json"
HISTORY = "workshop_history.json"
MIN_GROUP = 3
MIN_RATIO = 1.5
MIN_AGE_DAYS = 3


def _median(xs):
    xs = sorted(xs)
    if not xs:
        return 0.0
    m = len(xs) // 2
    return float(xs[m]) if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2


def features(item):
    title = str(item.get("title") or "")
    brand = str(item.get("brand") or "").lower()
    first = " ".join(title.lower().split()[:4])
    day = ""
    try:
        day = datetime.date.fromisoformat(str(item.get("date"))[:10]).strftime("%A")
    except ValueError:
        pass
    return {
        "a number in the title": bool(re.search(r"\d", title)),
        "the brand in the first 4 words": bool(brand) and brand.split()[0] in first if brand else False,
        "a title of 45 characters or less": len(title) <= 45,
        "a 'Why/How' title": bool(re.match(r"(why|how)\b", title.lower())),
        f"the angle '{str(item.get('angle') or '').split(':')[0].title()}'": True if item.get("angle") else False,
        f"publishing on {day}": bool(day),
    }


def packaging_lessons(items):
    """[(text, ratio, n_with, n_without)] from videos that are old enough to judge."""
    out = []
    for kind in ("short", "long"):
        vids = [x for x in items if x.get("kind") == kind and x.get("views") is not None
                and int(x.get("age_days") or 0) >= MIN_AGE_DAYS]
        if len(vids) < 2 * MIN_GROUP:
            continue
        feats = [features(v) for v in vids]
        names = set().union(*[f.keys() for f in feats])
        for name in sorted(names):
            yes = [v["views"] for v, f in zip(vids, feats) if f.get(name)]
            no = [v["views"] for v, f in zip(vids, feats) if not f.get(name)]
            if len(yes) < MIN_GROUP or len(no) < MIN_GROUP:
                continue
            my, mn = _median(yes), _median(no)
            label = "Shorts" if kind == "short" else "long videos"
            if mn > 0 and my / max(mn, 1) >= MIN_RATIO:
                out.append((f"{label} with {name} got {my / max(mn, 1):.1f}x the views of those without",
                            my / max(mn, 1), len(yes), len(no)))
            elif my >= 0 and mn / max(my, 1) >= MIN_RATIO:
                out.append((f"{label} WITHOUT {name} got {mn / max(my, 1):.1f}x the views of those with it",
                            mn / max(my, 1), len(no), len(yes)))
    out.sort(key=lambda x: -x[1])
    return out[:6]


def production_lessons(history):
    """Which workshop findings keep coming back (last 30 entries)."""
    recent = history[-30:]
    c = Counter(f"{h.get('worker')}: {re.sub(r'[0-9.,]+', '#', str(h.get('note')))[:60]}" for h in recent
                if h.get("level") != "ok" or h.get("repaired"))
    return [(k, n) for k, n in c.most_common(5) if n >= 2]


def _load(path, empty):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return empty


def weekly(items, today=None, lessons_path=None, history_path=None):
    """Writes lessons.json and returns Turkish report lines."""
    lessons_path, history_path = lessons_path or LESSONS, history_path or HISTORY
    today = today or datetime.date.today()
    pack = packaging_lessons(items)
    prod = production_lessons(_load(history_path, []))
    with open(lessons_path, "w", encoding="utf-8") as fh:
        json.dump({"updated": str(today), "lessons": [p[0] for p in pack]}, fh, indent=1, ensure_ascii=False)
    lines = ["Hata analisti:"]
    if pack:
        lines += [f"  - {p[0]} ({p[2]} video / {p[3]} video)" for p in pack]
        lines.append("  Bu dersler toplantı odasına iletildi; başlık oylamasında kullanılacak.")
    else:
        judged = sum(1 for x in items if x.get("views") is not None and int(x.get("age_days") or 0) >= MIN_AGE_DAYS)
        lines.append(f"  - Henüz ders çıkarmak için yeterli video yok ({judged} video değerlendirilebilir; "
                     f"her grupta en az {MIN_GROUP} video gerekiyor).")
    if prod:
        lines += [f"  - Atölyede tekrar eden kusur ({n} kez): {k}" for k, n in prod]
    else:
        lines.append("  - Atölyede tekrar eden bir üretim kusuru yok.")
    return lines


def remember_workshop(report, kind, path=None, today=None):
    """Called by the workshop: keeps the last 200 findings that were not plain 'ok'."""
    path = path or HISTORY
    hist = _load(path, [])
    day = str(today or datetime.date.today())
    for f in report.get("findings", []):
        if f.get("level") != "ok" or f.get("repaired"):
            hist.append({"date": day, "kind": kind, "worker": f.get("worker"), "level": f.get("level"),
                         "note": f.get("note"), "repaired": f.get("repaired")})
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(hist[-200:], fh, indent=1, ensure_ascii=False)
