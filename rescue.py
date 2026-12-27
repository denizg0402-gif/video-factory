"""Second chance for a video that did not take off (Yayın Müdürü's job, runs every day after the stats).

A video's first 48 hours decide whether YouTube keeps showing it. If one of our videos is public and still has
very few views after 2 days, it switches - once - to its backup title (already checked for truth by the
standards editor) and, for long videos, to thumbnail B. Big channels do this by hand; here it is automatic.
After 5 days nothing is touched any more. It only ever changes the title and thumbnail of our own uploads.

    python rescue.py
"""
import datetime
import json
import os
import sys

import prepublish
from upload import API, _call, access_token, load_state, load_token, put_cover, save_state, strip_channel, take_back

MIN_AGE_DAYS, MAX_AGE_DAYS = 2, 5
SLOW = {"long": 60, "short": 150}   # fewer views than this after 2 days = it did not take off


def _get(tok, vid):
    r = _call("GET", f"{API}/videos", params={"part": "snippet,status,statistics", "id": vid},
              headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    r.raise_for_status()
    items = r.json().get("items") or []
    return items[0] if items else None


_ODD = str.maketrans({"\u00a0": " ", "\u2007": " ", "\u2009": " ", "\u202f": " ", "\u2010": "-",
                      "\u2011": "-", "\u2012": "-"})


def set_title(tok, vid, snippet, title):
    """videos.update needs the whole snippet back: only the title changes."""
    keep = {k: snippet[k] for k in ("description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage")
            if k in snippet}
    keep["title"] = prepublish.clean_title(str(title).translate(_ODD))  # '2.4\u202fMillion' was saved before the clean-up existed
    r = _call("PUT", f"{API}/videos", params={"part": "snippet"}, headers={"Authorization": f"Bearer {tok}"},
              json={"id": vid, "snippet": keep}, timeout=30)
    r.raise_for_status()


def rescue(tok, st, today=None):
    """Returns a list of short Turkish lines about what was done."""
    today = today or datetime.date.today()
    done = []
    for e in st.get("rescue") or []:
        if e.get("done"):
            continue
        try:
            age = (today - datetime.date.fromisoformat(e["date"])).days
        except (KeyError, ValueError):
            e["done"] = "bad entry"
            continue
        if age > MAX_AGE_DAYS:
            e["done"] = "too old"
        if age < MIN_AGE_DAYS or e.get("done"):
            continue
        item = _get(tok, e["id"])
        if not item:
            e["done"] = "video gone"
            continue
        if item.get("status", {}).get("privacyStatus") != "public":
            continue  # held or not yet public: not judged
        views = int(item.get("statistics", {}).get("viewCount") or 0)
        if views >= SLOW.get(e.get("kind"), 100):
            e["done"] = f"fine ({views} views)"
            continue
        old = item["snippet"]["title"]
        new = next((t for t in e.get("alt_titles") or [] if t and t != old), "")
        changed = []
        if new:
            set_title(tok, e["id"], item["snippet"], new)
            changed.append("başlık")
        if e.get("thumb") and os.path.exists(e["thumb"]):
            if put_cover(tok, st, e["id"], e["thumb"]) == "ok":
                changed.append("kapak")
        e["done"] = "swapped" if changed else "nothing to swap"
        e["old_title"], e["views_at_swap"] = old, views
        if changed:
            done.append(f"\"{old[:50]}\" {age} günde {views} izlenmede kaldı: {' ve '.join(changed)} değişti"
                        + (f" -> \"{new[:50]}\"" if new else ""))
    for e in st.get("rescue") or []:  # backup thumbnails are not needed once a video is decided
        if e.get("done") and e.get("thumb") and os.path.exists(e["thumb"]):
            os.remove(e["thumb"])
            e["thumb"] = ""
    return done


WRITABLE_STATUS = ("privacyStatus", "embeddable", "license", "publicStatsViewable", "selfDeclaredMadeForKids",
                   "containsSyntheticMedia")


def heal_stuck(tok, st, now=None):
    """A video that was uploaded but whose run died before it was scheduled stays UNLISTED forever (nobody sees
    it, and the next run will not upload another one that day). Recognised by: it is the last upload, it was
    never recorded as finished (last_long / last_short) and the studio did not put it on hold. It is made
    public. Videos you set to private or unlisted yourself are never touched (they were finished runs)."""
    vid = st.get("last_video")
    if (not vid or st.get("last_result") == "held"
            or vid in (st.get("last_long"), st.get("last_short")) or vid in (st.get("healed") or [])):
        return None
    item = _get(tok, vid)
    if not item:
        return None
    status = item.get("status") or {}
    if status.get("privacyStatus") != "unlisted" or status.get("publishAt"):
        return None
    now = now or datetime.datetime.now(datetime.timezone.utc)
    try:
        up = datetime.datetime.fromisoformat((item.get("snippet") or {}).get("publishedAt", "").replace("Z", "+00:00"))
    except ValueError:
        return None
    if not datetime.timedelta(hours=2) <= now - up <= datetime.timedelta(days=4):
        return None  # still being finished by its own run, or too old to guess about
    body = {k: status[k] for k in WRITABLE_STATUS if k in status}
    body["privacyStatus"] = "public"
    body["containsSyntheticMedia"] = True   # YouTube accepts our AI label but never sends it back (checked 23 Dec 2026)
    r = _call("PUT", f"{API}/videos", params={"part": "status"}, headers={"Authorization": f"Bearer {tok}"},
              json={"id": vid, "status": body}, timeout=30)
    r.raise_for_status()
    st["healed"] = (st.get("healed") or [])[-20:] + [vid]
    return f"https://youtu.be/{vid} was stuck as unlisted after an interrupted run - now public"


FIXES = "title_fixes.json"


def _fix_one(tok, st, vid, fix, out):
    r = _call("GET", f"{API}/videos", params={"part": "snippet,localizations,status", "id": vid},
              headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    r.raise_for_status()
    item = (r.json().get("items") or [None])[0]
    if item and fix.get("take_back"):
        out.append(f"geri alındı ({vid}): " + take_back(tok, vid))
        for e in st.get("rescue") or []:
            if e.get("id") == vid:
                e["done"] = "taken back"
        return
    if item and fix.get("embed"):               # (26 Dec 2026: a video that was taken back had lost its permission to be shown on other pages)
        state = item.get("status") or {}
        if state.get("privacyStatus") == "public":
            r = _call("PUT", f"{API}/videos", params={"part": "status"}, headers={"Authorization": f"Bearer {tok}"}, timeout=30,
                      json={"id": vid, "status": {"privacyStatus": "public", "embeddable": True, "publicStatsViewable": True, "license": "youtube",
                                                  "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}})
            r.raise_for_status()
            out.append(f"izinler düzeltildi ({vid})")
        return
    if item and fix.get("thumb") and os.path.exists(fix["thumb"]):
        said = put_cover(tok, st, vid, fix["thumb"])
        out.append(f"kapak ({vid}): " + ("değişti" if said == "ok" else "şimdi olmadı, tekrar denenecek - " + said[:60]))
    for e in st.get("rescue") or []:  # corrected by hand: the automatic second chance leaves it alone
        if e.get("id") == vid and not e.get("done"):
            e["done"] = "corrected"
    if item:
        sn = item.get("snippet") or {}
        keep = {k: sn[k] for k in ("description", "tags", "categoryId", "defaultLanguage",
                                   "defaultAudioLanguage") if k in sn}
        keep["title"] = prepublish.clean_title(str(fix.get("title") or sn.get("title", "")).translate(_ODD))
        body, part = {"id": vid, "snippet": keep}, "snippet"
        loc = {**(item.get("localizations") or {}), **(fix.get("localizations") or {})}
        loc.pop("en", None)
        if keep["title"] != prepublish.clean_title(sn.get("title", "")) and not fix.get("localizations"):
            loc = {}  # the old translations belong to the old title
        if loc:
            body["localizations"], part = loc, "snippet,localizations"
        r = _call("PUT", f"{API}/videos", params={"part": part}, headers={"Authorization": f"Bearer {tok}"},
                  json=body, timeout=30)
        r.raise_for_status()
        for x in st.get("longs") or []:             # (new Shorts name this video in their text)
            if x.get("id") == vid:
                x["title"] = keep["title"]
        if st.get("last_long") == vid:
            st["last_long_title"] = keep["title"]
        out.append(f"başlık/çeviri düzeltildi -> \"{keep['title'][:60]}\"")


def apply_fixes(tok, st, path=None):
    """Corrections written by hand into title_fixes.json ({video id: {"title", "localizations"}}): applied once,
    remembered in yt_state.json. Only our own newest uploads can be named there."""
    try:
        with open(path or FIXES, encoding="utf-8") as fh:
            fixes = json.load(fh)
    except (OSError, ValueError):
        return []
    done, out = st.get("fixed_titles") or [], []
    for vid, fix in fixes.items():
        if not isinstance(fix, dict):
            continue
        key = f"{vid}#{fix['rev']}" if fix.get("rev") else vid          # (rev: corrected once more)
        if key in done:
            continue
        try:                                                            # (one that fails does not cost the others)
            _fix_one(tok, st, vid, fix, out)
            done.append(key)
        except Exception as e:  # noqa: BLE001
            print("correction not possible now:", vid, str(e)[:120])
            if "quota" in str(e):
                break
    st["fixed_titles"] = done[-50:]
    return out


def heal_covers(tok, st):
    """Covers YouTube did not take on the first day: tried again at every check, at most 8 times."""
    out, todo = [], st.get("cover_todo") or {}
    for vid in list(todo):
        keep = f"rescue/again_{vid}.jpg"
        if os.path.exists(keep) and int(todo[vid] or 0) < 9:
            if put_cover(tok, st, vid, keep) != "ok":
                continue
            out.append(f"eksik kalan kapak takıldı ({vid})")
        todo.pop(vid, None)
        if os.path.exists(keep):
            os.remove(keep)
    st["cover_todo"] = todo
    return out


def heal_titles(tok, st):
    """Our newest uploads (public or still waiting for their hour): a title that starts with the channel's own
    name is cleaned, in English and in the translations. Anything else is left exactly as it is."""
    ids = [st.get("last_video")] + [e.get("id") for e in (st.get("rescue") or [])[-4:]]
    out = []
    for vid in dict.fromkeys(i for i in ids if i):
        r = _call("GET", f"{API}/videos", params={"part": "snippet,localizations", "id": vid},
                  headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        r.raise_for_status()
        item = (r.json().get("items") or [None])[0]
        if not item:
            continue
        sn, loc = item.get("snippet") or {}, item.get("localizations") or {}
        old = sn.get("title", "")
        new = strip_channel(old)
        fixed = {k: {**v, "title": strip_channel(v.get("title", ""))} for k, v in loc.items() if isinstance(v, dict)}
        if not old or (new == old and fixed == loc):
            continue
        keep = {k: sn[k] for k in ("description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage")
                if k in sn}
        keep["title"] = new.translate(_ODD)
        body, part = {"id": vid, "snippet": keep}, "snippet"
        if fixed:
            body["localizations"], part = fixed, "snippet,localizations"
        r = _call("PUT", f"{API}/videos", params={"part": part}, headers={"Authorization": f"Bearer {tok}"},
                  json=body, timeout=30)
        r.raise_for_status()
        out.append(f"\"{old[:50]}\": kanal adı başlıktan çıkarıldı -> \"{new[:60]}\"")
    return out


def main():
    cid, secret = os.environ.get("YT_CLIENT_ID"), os.environ.get("YT_CLIENT_SECRET")
    if not (cid and secret):
        print("not connected to YouTube - no rescue")
        return 0
    refresh = load_token(secret)
    if not refresh:
        print("no YouTube token - no rescue")
        return 0
    st = load_state()
    tok = access_token(cid, secret, refresh)
    lines = []
    try:
        healed = heal_stuck(tok, st)
        if healed:
            lines.append(healed)
    except Exception as e:  # noqa: BLE001
        print("stuck-video check skipped:", str(e)[:120])
    for job in (heal_covers, apply_fixes, heal_titles):
        try:
            lines += job(tok, st)
        except Exception as e:  # noqa: BLE001
            print("title check skipped:", str(e)[:120])
    if st.get("rescue"):
        lines += rescue(tok, st)
    save_state(st)
    for line in lines:
        print("second chance:", line)
    if lines:
        try:
            with open("rescue_log.json", encoding="utf-8") as fh:
                log = json.load(fh)
        except (OSError, ValueError):
            log = []
        log = (log + [{"date": str(datetime.date.today()), "line": x} for x in lines])[-100:]
        with open("rescue_log.json", "w", encoding="utf-8") as fh:
            json.dump(log, fh, indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001  (a second chance is a bonus, it must never break anything)
        print("rescue skipped:", str(e)[:200])
        sys.exit(0)
