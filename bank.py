"""Yedek senaryo deposu (script bank).

If every AI writer is down on a production morning (daily limits, an outage), the day's video is made from
a finished, already fact-checked script saved here earlier. The bank is filled once a week in the evening,
when the daily AI limits are unused (workflow "Script bank").

    python bank.py fill [n]     write up to n Short scripts into bank/ (keeps at most MAX)
    python bank.py list
"""
import datetime
import glob
import json
import os
import sys

import library

BANK = "bank"
MAX = 8        # per kind: more than two weeks of days on which every writer may be down (was 3 until 23 Dec 2026)
SKIPS = 4      # shifts in a row that may wait for the best writer; the next one works with whoever is there
MIN_EAR = 60   # (ear.py) scripts below this sound like a list, not like a story


def files(kind="short"):
    return sorted(glob.glob(os.path.join(BANK, f"{kind}_*.json")))


def load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) and d.get("scenes") and d.get("title") else None
    except (OSError, ValueError):
        return None


def save(kind, data):
    os.makedirs(BANK, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d%H%M%S")
    path = os.path.join(BANK, f"{kind}_{stamp}.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1, ensure_ascii=False)
    return path


def waiting(kind="*"):
    """Finished scripts that only lack their exam: on the evening they were written every examiner had used up the day's limit."""
    return sorted(glob.glob(os.path.join(BANK, f"wait_{kind}_*.json")))


def _write_json(path, x):
    os.makedirs(BANK, exist_ok=True)
    with open(path + ".new", "w", encoding="utf-8") as fh:
        json.dump(x, fh, indent=1, ensure_ascii=False)
    os.replace(path + ".new", path)


def _read_waiting(path):
    try:
        with open(path, encoding="utf-8") as fh:
            w = json.load(fh)
        return w if w["d"]["chapters"] and w["pick"]["topic"] and w["kind"] in ("long", "short") else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def park(kind, name, pick, d):
    """Keeps a finished script without an exam. Never raises: this is only the rescue of work that would be lost."""
    try:
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d%H%M%S")
        pick = dict(pick, source_text=str(pick.get("source_text") or "")[:45000], article=str(pick.get("article") or "")[:45000])
        d = {k: v for k, v in d.items() if k != "pick"}
        _write_json(os.path.join(BANK, f"wait_{kind}_{stamp}.json"), {"kind": kind, "name": name, "pick": pick, "d": d, "tries": 0})
        print("bank: finished but without an exam, it waits for the next shift:", pick.get("topic"))
    except Exception as e:  # noqa: BLE001
        print("bank: could not keep the script:", str(e)[:160])


def _package(w):
    """The scripts of the waiting drawer take the same last steps as every other one: exam, pictures, titles, covers."""
    import room
    from studio import Studio
    kind, pick, S = w["kind"], w["pick"], Studio(w["kind"], out=os.path.join(BANK, "_log"))
    d = room.examine(w["d"], kind, S)
    angle = pick.get("_angle") or ""
    if kind == "short":
        import main
        return main.pack_short(S, room.as_short(d, pick, angle), w["name"], room.ask)
    import long_video
    o, chapters = room.as_long(d, pick, angle)
    o = long_video.pack_long(S, o, chapters, w["name"], room.ask)
    return _long_data(o, chapters)


def examine(used):
    """First job of a shift, while the day's limits are fresh: the waiting scripts get their exam. Returns how many passed."""
    import agents
    import room
    done = 0
    for p in waiting():
        w = _read_waiting(p)
        if not w or _told({"topic": w["pick"]["topic"], "brand": w["pick"].get("brand", ""), "pick": w["pick"]}, used, agents):
            print("bank: waiting script dropped (unreadable or told meanwhile):", p)
            os.remove(p)
            continue
        if len(files(w["kind"])) >= MAX:
            continue
        try:
            data = _package(json.loads(json.dumps(w)))
        except room.NoExaminer as e:
            print("bank:", str(e), "for", w["pick"]["topic"])
            w["tries"] = int(w.get("tries") or 0) + 1
            if w["tries"] >= 20:
                os.remove(p)
            else:
                _write_json(p, w)
            break                                   # nobody is free: the others wait as well
        except (SystemExit, Exception) as e:  # noqa: BLE001
            print("bank: waiting script not taken:", w["pick"]["topic"], "-", str(e)[:200])
            w["tries"] = int(w.get("tries") or 0) + 1
            if "did not pass" in str(e) or w["tries"] >= 4:
                os.remove(p)
            else:
                _write_json(p, w)
            continue
        if _keep(w["kind"], data):
            done += 1
        os.remove(p)
    return done


def _keep(kind, data):
    """Into the bank, when it passes the gates. Returns True when it was kept."""
    pick = data.get("pick") or {}
    for k in ("source_text", "article"):  # enough to check the script against, not a whole library in every file
        pick[k] = str(pick.get(k) or "")[:45000]
    if isinstance(data.get("o"), dict):
        data["o"].pop("_pick", None)
    bad = _problems(data, kind)
    if bad:
        print("bank: not kept:", data["title"], bad)
        return False
    print("banked:", save(kind, data), data["title"], data.get("room"))
    return True


def _waiting_topics():
    return [" - ".join(x for x in (w["pick"].get("brand"), w["pick"]["topic"]) if x) for w in map(_read_waiting, waiting()) if w]


def topics(kind="short"):
    out = []
    for p in files(kind):
        d = load(p)
        if d:
            out.append(" - ".join(x for x in (d.get("brand"), d.get("topic") or d.get("title")) if x))
    return out


def _problems(d, kind):
    import ear  # noqa: PLC0415
    import gates  # noqa: PLC0415
    pick = d.get("pick") or {}
    source = " ".join([str(pick.get("source_text", "")), str(pick.get("article", "")), " ".join(pick.get("facts") or [])])
    bad = gates.check_only(d.get("scenes") or [], source, kind)
    if ear.score(d.get("scenes") or []) < MIN_EAR:
        bad.append("does not sound good enough")
    return bad


def prune(kind="short", used=None):
    """Removes banked scripts that would be skipped anyway (fail today's gates, or the story was used since),
    so they never count as stock and the bank refills with scripts that can really be used."""
    import agents  # noqa: PLC0415
    gone = 0
    for p in files(kind):
        d = load(p)
        why = "unreadable" if not d else None
        if d and used and _told(d, used, agents):
            why = "story used meanwhile"
        if d and not why:
            bad = _problems(d, kind)
            why = f"fails the quality gates {bad}" if bad else None
        if d and not why and library.tries(os.path.basename(p)) >= 2:
            why = "its video failed twice"
        if why:
            print("removed from the bank:", (d or {}).get("title", p), "-", why)
            try:
                os.remove(p)
                gone += 1
            except OSError:
                pass
    return gone


def quality(d):
    """How good the exam found a script of the writers' room: the lead over a finished video of the channel, and how it sounds."""
    note = (d or {}).get("room") if isinstance((d or {}).get("room"), dict) else {}
    try:
        return round(float(note.get("exam") or 0) * 10 + float(note.get("ear") or 0) / 10) / 10
    except (TypeError, ValueError):
        return 0.0


def _worth(d):
    """Which of the waiting scripts comes first: the exam decides, and a story of the kind strangers watch most starts with a lead."""
    return quality(d) + (1.5 if "STRANGE" in str((d or {}).get("angle") or "") else 0)


def _told(d, used, agents):
    return (agents.is_repeat(d.get("topic") or d.get("title"), d.get("brand", ""), used, brand_window=0)
            or agents.wiki_used((d.get("pick") or {}).get("wiki"), used))


def fresh_things(d):
    """What the story is about, looked up again: since it was written the toy box may have got the very thing (30 Dec 2026: a story about
    pantyhose waited here with a bag of money as its thing)."""
    try:
        import room
        o = d.get("o") if isinstance(d.get("o"), dict) else d
        got = room.cover_objects({"title": d.get("title"), "covers": o.get("covers"), "chapters": [{"scenes": d.get("scenes") or []}]})
        if got:
            o["cover_objects"] = got
    except Exception as e:  # noqa: BLE001
        print("bank: the things of the cover stay:", str(e)[:120])


def take(kind, used, room_only=False):
    """The best banked script whose story was not used meanwhile; it is removed from the bank. room_only: only scripts
    of the writers' room (room.py), never one of the older team."""
    import agents
    for p in sorted(files(kind), key=lambda p: -_worth(load(p))):   # (sorted keeps the older one first when they are equal)
        d = load(p)
        if d and room_only and not d.get("room"):
            continue
        try:
            os.remove(p)
        except OSError:
            pass
        if not d:
            continue
        if _told(d, used, agents):
            print("banked script skipped (story used meanwhile):", d.get("title"))
            continue
        bad = _problems(d, kind)
        if bad:  # banked before today's gates existed: it must pass them too, no shortcut around the gates
            print("banked script skipped (fails the quality gates):", d.get("title"), bad)
            continue
        if library.note_try(os.path.basename(p)) > 2:
            print("banked script skipped (its video failed twice):", d.get("title"))
            continue
        d = agents.plain_chars(d)
        d["title"] = agents._dehype(d["title"])  # rules may have improved since it was banked
        pick = d.get("pick") or {}
        agents.drop_invented_quotes(d.get("scenes") or [], " ".join(
            [str(pick.get("source_text", "")), " ".join(pick.get("facts") or [])]))  # no quote the research lacks
        fresh_things(d)
        print("Using a banked script:", d["title"])
        return d
    return None


def _write(kind, used):
    """One finished script with titles and covers, or None."""
    from studio import Studio
    if kind == "short":
        import main
        return main.write_short(used, Studio("short", out=os.path.join(BANK, "_log")), strict=True)
    import long_video
    o, chapters = long_video.room_long(used, Studio("long", out=os.path.join(BANK, "_log")))
    return _long_data(o, chapters)


def _long_data(o, chapters):
    return {"title": o["title"], "topic": o["topic"], "brand": o.get("brand", ""), "room": o.get("room"), "pick": o.get("_pick"),
            "scenes": [s for c in chapters for s in c], "sizes": [len(c) for c in chapters], "o": o}


def open_long(d):
    """(outline, chapters) of a banked long script."""
    chapters, k = [], 0
    for n in d["sizes"]:
        chapters.append(d["scenes"][k:k + n])
        k += n
    import room
    room.settle_places([c for c in chapters if c], room.PLACES["long"])
    o = dict(d["o"], _pick=d.get("pick"))
    return o, [c for c in chapters if c]


def best_writer_free(waits=(0, 240, 300, 420, 600), sleep=None):
    """The best free writer is often busy for some minutes. The evening has time: it knocks a few times before it starts, because
    a script by the second best mostly fails the exam."""
    import time
    import llm
    import room
    top = (room.writers() or [""])[0]
    for w in waits:
        if w:
            print(f"bank: {top} is busy, next try in {w // 60} minutes")
            (sleep or time.sleep)(w)
        try:
            llm.call_id(top, "Answer with the single word: ready", temperature=0, timeout=90, max_tokens=3000)
            return True
        except Exception as e:  # noqa: BLE001
            if " 404" in str(e) or "not found" in str(e).lower() or "no endpoints" in str(e).lower():
                import casting
                print("bank:", top, "does not exist any more: the next shift starts with an audition")
                casting.miss(by=3)
                return False
            if "per-day" in str(e) or "daily" in str(e):
                print("bank:", top, "is used up for today:", str(e)[:90])
                return False
    return False


def wanted(tomorrow=None):
    """What the evening writes, most urgent first: tomorrow's video, then the reserve (a few of each kind)."""
    import datetime as dt
    day = tomorrow or (dt.datetime.now(dt.timezone.utc).date() + dt.timedelta(days=1))
    first = "long" if (day - dt.date(1970, 1, 1)).days % 2 == 0 else "short"
    order = [first, "short" if first == "long" else "long"]
    return sorted(order, key=lambda k: (len(files(k)) >= 1, len(files(k)), order.index(k)))


def touch_up():
    """A finished script whose director had no time (few objects, hardly any places) gets its pictures now."""
    import room
    for kind in ("long", "short"):
        for p in files(kind):
            d = load(p)
            if not d or not d.get("room") or d.get("touched"):
                continue
            scs = d["scenes"]
            if sum(bool(s.get("pops")) for s in scs) >= 0.4 * len(scs) and len({s["background"] for s in scs}) > 1:
                continue
            sizes, chapters, k = d.get("sizes") or [len(scs)], [], 0
            for n in sizes:
                chapters.append({"title": "x", "cliffhanger": "", "scenes": scs[k:k + n]})
                k += n
            x = {"chapters": chapters, "facts": (d.get("pick") or {}).get("facts") or [], "name": (d.get("o") or d).get("name", ""), "cast": "male"}
            charts = {i: s.get("chart") for i, s in enumerate(scs)}
            room.direct(x, kind)
            d["scenes"] = [s for c in x["chapters"] for s in c["scenes"]]
            for i, s in enumerate(d["scenes"]):
                s["chart"] = s.get("chart") or charts.get(i)
            d["touched"] = True
            (d.get("o") or d)["cast"] = library._cast(x["cast"])
            (d.get("o") or d)["cover_objects"] = room.cover_objects(x) or (d.get("o") or d).get("cover_objects")
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(d, fh, indent=1, ensure_ascii=False)
            print("bank: pictures added:", d["title"], sum(bool(s.get("pops")) for s in d["scenes"]), "scenes with objects")


def _skipped(add=None):
    """Shifts in a row that did not write because the best writer was not free (kept in bank/shift.json)."""
    path = os.path.join(BANK, "shift.json")
    try:
        with open(path, encoding="utf-8") as fh:
            k = int(json.load(fh).get("skipped") or 0)
    except (OSError, ValueError, AttributeError):
        k = 0
    if add is not None:
        k = k + 1 if add else 0
        os.makedirs(BANK, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"skipped": k, "date": str(datetime.date.today())}, fh)
    return k


def fill(n=2):
    """The evening shift: with time and unused daily limits, the writers' room fills the reserve for the coming days."""
    import main
    used = main.told()
    for k in ("short", "long"):
        prune(k, used)
    try:
        touch_up()
    except (SystemExit, Exception) as e:  # noqa: BLE001
        print("bank: no touch-up:", str(e)[:160])
    made, misses = 0, 0
    try:
        examine(used + topics("short") + topics("long"))
    except (SystemExit, Exception) as e:  # noqa: BLE001
        print("bank: the waiting scripts stay where they are:", str(e)[:160])
    if all(len(files(k)) >= MAX for k in ("short", "long")):
        print("bank: the reserve is full")
        return 0
    best = best_writer_free()
    if not best and all(files(k) or library.shelf(k, used) for k in ("short", "long")) and _skipped() < SKIPS:
        print("bank: the best writer is not free and nothing is urgent (reserve or shelf): the next shift goes on", _skipped(True))
        return 0
    if _skipped():
        _skipped(False)
        if not best:      # a writer who is busy at every shift for days is no writer: the second time this happens, a new audition comes
            import casting
            casting.miss(by=2)
    while made < n and misses < 2:
        kind = next((k for k in wanted() if len(files(k)) < MAX), None)
        if not kind:
            break
        try:
            data = _write(kind, used + topics("short") + topics("long") + _waiting_topics() + library.reserved())
        except (SystemExit, Exception) as e:  # noqa: BLE001
            print(f"bank: no {kind} script:", str(e)[:200])
            misses += 1
            continue
        if not _keep(kind, data):
            misses += 1
            continue
        made += 1
    if best and (made or misses):   # with the best writer at the table and still nothing good: time to look for better ones
        import casting
        casting.miss(reset=bool(made))
    return made


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "fill":
        fill(int(sys.argv[2]) if len(sys.argv) > 2 else 2)
    for t in topics("short") + topics("long"):
        print("in the bank:", t)
