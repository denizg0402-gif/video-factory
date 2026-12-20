"""Channel strategist: the small 'brain' that decides WHAT the channel makes next, from its own numbers.

It works like a careful chess player, never jumping:
- the channel has a core niche (true business stories) and a ladder of NEIGHBOUR niches that the same
  audience already likes (product origins, famous marketing, the money side of life, tech business history);
- every week it looks at two things: how many unused stories are left in each niche (a niche running out must
  hand over slowly) and how each niche's videos did (median views of videos at least 4 days old);
- it moves the mix by at most 10 points a week, keeps the core at 30 %+ while it still has stories, and gives a
  new neighbour a small share first (5-15 %) so YouTube's audience model is never shaken by a sudden switch;
- every decision is written in strategy.json with the reason, and goes into the weekly report.

No AI call: arithmetic only, so it never fails and never burns quota. Stories inside a niche still come from
the researcher (Wikipedia + Google checks) - the strategist only chooses the shelf, never the facts.
"""
import datetime
import json
import os
import random

PATH = "strategy.json"
MIN_AGE_DAYS = 4
STEP = 0.05        # weekly move for one reason
MAX_MOVE = 0.10    # most a niche can change in one week
CORE_FLOOR = 0.30  # the core keeps at least this while it has stories
LOW_STOCK = 40     # fewer unused stories than this: the niche starts handing over

# the ladder, nearest neighbour first (all of it is 'business & money' for the same viewers)
NICHES = {
    "business": "true business stories: one big decision, mistake, rivalry, gamble, comeback or collapse of a "
                "company people know",
    "products": "the true origin story of a famous everyday product or invention, and the business that made "
                "money from it",
    "marketing": "a famous ad, slogan, mascot, price trick or marketing stunt, and what it really did to sales",
    "money": "the money side of the world: famous bubbles, frauds exposed, record deals and fortunes made or lost",
    "tech": "a turning point in technology business: a lab, a launch, a format war or a deal that changed daily life",
}
ORDER = list(NICHES)
DEFAULT = {"business": 0.85, "products": 0.15, "marketing": 0.0, "money": 0.0, "tech": 0.0}


def load(path=PATH):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        w = {k: float(d.get("weights", {}).get(k, 0.0)) for k in ORDER}
        if sum(w.values()) > 0:
            d["weights"] = _norm(w)
            return d
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return {"weights": dict(DEFAULT), "log": []}


def save(state, path=PATH):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1, ensure_ascii=False)


def _norm(w):
    s = sum(max(0.0, v) for v in w.values()) or 1.0
    return {k: round(max(0.0, v) / s, 4) for k, v in w.items()}


WARMUP = 12  # the first videos of the channel are all core stories: YouTube first learns what the channel IS


def pick_niche(day=None, state=None, produced=None):
    """Today's niche: a weighted draw seeded by the date (the same day always gives the same answer).
    During the warm-up (fewer than WARMUP videos made) it is always the core niche."""
    if produced is None:
        try:
            import learn  # noqa: PLC0415
            produced = len(learn.load())
        except Exception:  # noqa: BLE001
            produced = 0
    if produced < WARMUP:
        return "business"
    state = state or load()
    w = state["weights"]
    day = day or datetime.date.today()
    rnd = random.Random(day.toordinal() * 7919)
    keys = [k for k in ORDER if w.get(k, 0) > 0] or ["business"]
    return rnd.choices(keys, weights=[w[k] for k in keys])[0]


def stock(used, is_repeat):
    """Unused seed stories per niche."""
    import story_seeds  # noqa: PLC0415
    out = {}
    for niche in ORDER:
        pool = story_seeds.niche_pool(niche)
        out[niche] = sum(1 for _a, brand, topic, wiki in pool
                         if not is_repeat(topic, brand, used, brand_window=0)
                         and not is_repeat(wiki, brand, used, brand_window=0))
    return out


def _median(xs):
    xs = sorted(xs)
    n = len(xs)
    return 0.0 if not n else (xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2)


def performance(items, kind=None):
    """Median views of each niche divided by the median of all measured videos of the SAME format
    (1.0 = average); Shorts and long videos are compared separately (a Short has far more views), then the
    two ratios are averaged. Only niches with 3+ measured videos in a format count (fewer is noise)."""
    kinds = [kind] if kind else ["short", "long"]
    ratios = {}
    for k in kinds:
        done = [x for x in items if isinstance(x.get("views"), (int, float))
                and x.get("age_days", 0) >= MIN_AGE_DAYS and x.get("kind") == k]
        base = _median([x["views"] for x in done])
        for niche in ORDER:
            v = [x["views"] for x in done if (x.get("niche") or "business") == niche]
            if len(v) >= 3 and base > 0:
                ratios.setdefault(niche, []).append(_median(v) / base)
    return {n: sum(r) / len(r) for n, r in ratios.items()}


def weekly(used, is_repeat, items, state=None, today=None):
    """One careful step. Returns (new state, list of reasons in plain Turkish for the report)."""
    state = state or load()
    t = today or datetime.date.today()
    try:  # one step per calendar week, even when the report is run again by hand
        last = datetime.date.fromisoformat(str(state.get("updated")))
        if last.isocalendar()[:2] == t.isocalendar()[:2] and state.get("log"):
            return state, ["bu hafta zaten bir adım atıldı; bir sonraki karar gelecek hafta"]
    except ValueError:
        pass
    old = dict(state["weights"])
    w = dict(old)
    reasons = []
    st = stock(used, is_repeat)
    # 1) stock: a niche that runs low hands a step to the next neighbour on the ladder
    for i, niche in enumerate(ORDER):
        # the core's seed shelf is the saturation signal; a neighbour only hands over when nearly empty
        # (its stories also come from the scout); one step per week, no chain reaction
        low = LOW_STOCK if niche == "business" else 3
        if old.get(niche, 0) > 0 and w.get(niche, 0) > 0 and st.get(niche, 0) < low:
            # the next neighbour on the ladder takes it (its seeds are a start; the scout finds more stories)
            nxt = next((n for n in ORDER[i + 1:] if st.get(n, 0) >= 3), None)
            if nxt:
                give = min(STEP, w[niche])
                w[niche] -= give
                w[nxt] = w.get(nxt, 0) + give
                reasons.append(f"'{niche}' konusunda {st[niche]} hikaye kaldı: payın {int(give * 100)} puanı "
                               f"komşu niş '{nxt}'e geçti")
    # 2) performance: what viewers watch more gets a little more room
    perf = performance(items)
    for niche, ratio in perf.items():
        if ratio >= 1.25 and st.get(niche, 0) >= 10:
            w[niche] = w.get(niche, 0) + STEP
            reasons.append(f"'{niche}' videoları ortalamanın {ratio:.1f} katı izlendi: +{int(STEP * 100)} puan")
        elif ratio <= 0.7 and niche != "business":
            w[niche] = max(0.05, w.get(niche, 0) - STEP)
            reasons.append(f"'{niche}' videoları ortalamanın altında kaldı ({ratio:.1f}x): -{int(STEP * 100)} puan")
    # 3) guard rails: no big jumps, the core stays the base while it has stories
    for k in ORDER:
        w[k] = max(old.get(k, 0) - MAX_MOVE, min(old.get(k, 0) + MAX_MOVE, w.get(k, 0)))
    if st.get("business", 0) >= 20:
        w["business"] = max(CORE_FLOOR, w["business"])
    w = _norm(w)
    if not reasons:
        reasons.append("değişiklik yok: hikaye stoku yeterli, izlenmeler henüz yön göstermiyor")
    day = (today or datetime.date.today()).isoformat()
    state = {"weights": w, "stock": st, "performance": {k: round(v, 2) for k, v in perf.items()},
             "updated": day, "log": (state.get("log") or [])[-30:] + [{"day": day, "weights": w,
                                                                       "why": reasons}]}
    return state, reasons


def report_lines(state=None):
    state = state or load()
    w = state["weights"]
    mix = ", ".join(f"{k} %{int(round(v * 100))}" for k, v in w.items() if v > 0)
    lines = [f"Konu karışımı: {mix}"]
    last = (state.get("log") or [])[-1:] or [{}]
    for r in last[0].get("why", [])[:3]:
        lines.append(f"- {r}")
    st = state.get("stock") or {}
    if st:
        lines.append("Kalan hazır hikaye: " + ", ".join(f"{k} {v}" for k, v in st.items()))
    return lines


def scout_hint(niche):
    """One line for the story scout: which shelf to pick from today."""
    if niche == "business" or niche not in NICHES:
        return ""
    return (f"TODAY'S NICHE: {NICHES[niche]}. Stay inside it (still a true, famous, well-documented story with a "
            "business twist). It is a STORY from the past, never tips, predictions or advice about money, health "
            "or investing.\n")


def main():
    """Weekly run (health workflow): update the mix and save it."""
    import agents  # noqa: PLC0415
    import learn  # noqa: PLC0415
    used = json.load(open("topics.json")) if os.path.exists("topics.json") else []
    state, reasons = weekly(used, agents.is_repeat, learn.load())
    save(state)
    print("\n".join(report_lines(state)))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001  (the strategist must never break the weekly run)
        print("strategist skipped:", str(e)[:200])
