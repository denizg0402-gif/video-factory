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
MAX = 3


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


def topics(kind="short"):
    out = []
    for p in files(kind):
        d = load(p)
        if d:
            out.append(" - ".join(x for x in (d.get("brand"), d.get("topic") or d.get("title")) if x))
    return out


def _problems(d, kind):
    import gates  # noqa: PLC0415
    pick = d.get("pick") or {}
    source = " ".join([str(pick.get("source_text", "")), " ".join(pick.get("facts") or [])])
    return gates.check_only(d.get("scenes") or [], source, kind)


def prune(kind="short", used=None):
    """Removes banked scripts that would be skipped anyway (fail today's gates, or the story was used since),
    so they never count as stock and the bank refills with scripts that can really be used."""
    import agents  # noqa: PLC0415
    gone = 0
    for p in files(kind):
        d = load(p)
        why = "unreadable" if not d else None
        if d and used and agents.is_repeat(d.get("topic") or d.get("title"), d.get("brand", ""), used, brand_window=0):
            why = "story used meanwhile"
        if d and not why:
            bad = _problems(d, kind)
            why = f"fails the quality gates {bad}" if bad else None
        if why:
            print("removed from the bank:", (d or {}).get("title", p), "-", why)
            try:
                os.remove(p)
                gone += 1
            except OSError:
                pass
    return gone


def take(kind, used):
    """The oldest banked script whose story was not used meanwhile; it is removed from the bank."""
    import agents
    for p in files(kind):
        d = load(p)
        try:
            os.remove(p)
        except OSError:
            pass
        if not d:
            continue
        if agents.is_repeat(d.get("topic") or d.get("title"), d.get("brand", ""), used, brand_window=0):
            print("banked script skipped (story used meanwhile):", d.get("title"))
            continue
        bad = _problems(d, kind)
        if bad:  # banked before today's gates existed: it must pass them too, no shortcut around the gates
            print("banked script skipped (fails the quality gates):", d.get("title"), bad)
            continue
        d = agents.plain_chars(d)
        d["title"] = agents._dehype(d["title"])  # rules may have improved since it was banked
        pick = d.get("pick") or {}
        agents.drop_invented_quotes(d.get("scenes") or [], " ".join(
            [str(pick.get("source_text", "")), " ".join(pick.get("facts") or [])]))  # no quote the research lacks
        print("Using a banked script:", d["title"])
        return d
    return None


def fill(n=2):
    import main
    from studio import Studio
    used = json.loads(main.HIST.read_text()) if main.HIST.exists() else []
    prune("short", used)
    have = len(files("short"))
    made = 0
    while have + made < MAX and made < n:
        try:
            data = main.write_short(used + topics("short") + library.reserved(), Studio("short", out=os.path.join(BANK, "_log")))
        except SystemExit as e:
            print("bank fill stopped:", e)
            break
        if len(json.dumps(data.get("pick") or {})) > 60000:
            data.pop("pick", None)  # the research text is not needed to render
        print("banked:", save("short", data), data["title"])
        made += 1
    return made


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "fill":
        fill(int(sys.argv[2]) if len(sys.argv) > 2 else 2)
    for t in topics("short"):
        print("in the bank:", t)
