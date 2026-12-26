"""Titles in the languages of Europe for videos that are already on YouTube (runs every day after the statistics).

New videos get their translations before the upload. This desk looks at our newest videos once more and adds what is missing: a
language that failed that day, the finished scripts of the shelf (written in four languages), and the videos made before 26 Dec 2026.
The English title and everything that is already translated stay as they are.

    python languages.py [HOW MANY VIDEOS]
"""
import os
import sys

import agents
import learn
import llm
import prepublish
import stats
from upload import API, _call, access_token, clip_bytes, load_state, load_token, save_state

TRIES = 3         # a language that is refused three times is left alone


def missing(item, tries):
    """The languages of agents.LANGS this video does not have yet and that were not refused too often."""
    have = item.get("localizations") or {}
    return [k for k in agents.LANGS if not str((have.get(k) or {}).get("title") or "").strip() and int(tries.get(k) or 0) < TRIES]


def parts(description):
    """(the sentences about the story, everything below: chapters, sources, links). Only the first part is translated."""
    head, _, rest = str(description or "").partition("\n\n")
    return head.strip(), rest.strip()


def names_in(title):
    """The brand of the story, when the title says it: it is never translated."""
    low = title.lower()
    return list(dict.fromkeys(str(x.get("brand")) for x in learn.load() if isinstance(x, dict) and x.get("brand") and str(x["brand"]).lower() in low))[:3]


def add(tok, item, ask, tries):
    """Adds the missing languages to one video. Returns how many."""
    want = missing(item, tries)
    if not want:
        return 0
    sn = item["snippet"]
    head, rest = parts(sn.get("description"))
    got = agents.translate_meta(ask, sn["title"], head, keep=names_in(sn["title"]), only=want)
    for k in want:
        if k not in got:
            tries[k] = int(tries.get(k) or 0) + 1
    if not got:
        return 0
    loc = {k: v for k, v in (item.get("localizations") or {}).items() if k != "en"}
    for k, v in got.items():
        text = "\n\n".join(x for x in (v["description"] or head, rest) if x)
        loc[k] = {"title": prepublish.clean_title(v["title"]), "description": clip_bytes(text, 4900)}
    r = _call("PUT", f"{API}/videos", params={"part": "localizations"}, headers={"Authorization": f"Bearer {tok}"}, json={"id": item["id"], "localizations": loc}, timeout=30)
    r.raise_for_status()
    return len(got)


def run(tok, st, ask, ids, most=4):
    """ids: our videos, the newest first. At most `most` videos a day are translated (the free limits belong to tomorrow's video)."""
    log, lines = st.setdefault("languages", {}), []
    for i in range(0, len(ids), 50):
        r = _call("GET", f"{API}/videos", params={"part": "snippet,localizations", "id": ",".join(ids[i:i + 50])}, headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        r.raise_for_status()
        items = {x["id"]: x for x in r.json().get("items") or []}
        for vid in ids[i:i + 50]:
            if len(lines) >= most:
                break
            if vid not in items or not missing(items[vid], log.get(vid) or {}):
                continue
            tries = log.setdefault(vid, {})
            print("languages:", vid, "has", " ".join(sorted(items[vid].get("localizations") or {})))
            try:
                n = add(tok, items[vid], ask, tries)
            except Exception as e:  # noqa: BLE001
                print("languages:", vid, str(e)[:120])
                tries.update({k: int(tries.get(k) or 0) + 1 for k in missing(items[vid], tries)})
                n = 0
            lines.append(f"{items[vid]['snippet']['title'][:60]}: +{n} languages")
    st["languages"] = {k: v for k, v in list(log.items())[-60:] if v}
    return lines


def main():
    cid, secret = os.environ.get("YT_CLIENT_ID"), os.environ.get("YT_CLIENT_SECRET")
    refresh = load_token(secret) if cid and secret else None
    if not refresh:
        print("not connected to YouTube - no translations")
        return 0
    tok, st = access_token(cid, secret, refresh), load_state()
    ids = [v["id"] for v in stats.recent_uploads(tok, stats.channel_numbers(tok)[2], pages=1)]
    for line in run(tok, st, llm.ask, ids, int(sys.argv[1]) if sys.argv[1:] else 4):
        print("languages:", line)
    save_state(st)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Exception, SystemExit) as e:  # noqa: BLE001  (a bonus, never a reason to stop)
        if isinstance(e, SystemExit) and not e.code:
            raise
        print("languages skipped:", str(e)[:200])
        sys.exit(0)
