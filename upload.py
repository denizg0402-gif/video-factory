"""Automatic YouTube upload: title, description, tags, thumbnail, AI-content label, playlist and a scheduled
publish time (long videos 19:00 UTC = 2 pm New York / 22:00 Turkey, Shorts 18:00 UTC = 1 pm New York / 21:00 Turkey).

It runs by itself as soon as the channel is connected (workflow "YouTube connect"). Nothing to switch on.
Set the secret YT_AUTO_UPLOAD to 'off' only if you want to stop it.

Until 2 Nov 2026 YouTube locked videos uploaded by an API project without an audit as private. YouTube's API
revision history (2 Nov 2026): uploads from unverified projects are no longer restricted to private. The check
stays as a safety net:
  * the video is first uploaded as UNLISTED and we wait until YouTube has processed it;
  * still unlisted  -> fine: the video is scheduled to go public at the format's hour (see PUBLISH_HOURS_UTC);
  * forced private  -> locked (should no longer happen): the copy is deleted, the zip is delivered for a manual
                       upload, and the next try is in 7 days (yt_state.json).

The connection token is stored encrypted in yt_token.enc (the key is the YT_CLIENT_SECRET secret).
"""
import base64
import datetime
import hashlib
import json
import re
import shutil
import os
import sys
import time

import prepublish
import requests

import safe

API = "https://www.googleapis.com/youtube/v3"
# Publish hours (UTC), from the 2026 timing studies (Buffer 1.8M videos, SocialPilot 301k, eClincher):
# long-form does best uploaded at 2-4 pm US Eastern, so YouTube can test it before the 6-9 pm evening peak
# -> 19:00 UTC = 2 pm New York, 7 pm London, 8 pm Berlin (10 pm Istanbul);
# Shorts do best at midday US / early evening Europe, on their own schedule
# -> 18:00 UTC = 1 pm New York, 6 pm London, 7 pm Berlin (9 pm Istanbul).
PUBLISH_HOURS_UTC = {"long": int(os.environ.get("YT_PUBLISH_HOUR_LONG_UTC", "19")),
                     "short": int(os.environ.get("YT_PUBLISH_HOUR_SHORT_UTC", "18"))}
PUBLISH_HOUR_UTC = int(os.environ.get("YT_PUBLISH_HOUR_UTC", "0")) or None  # old single override, if set
STATE = "yt_state.json"
TOKEN_FILE = "yt_token.enc"
RETRY_LOCKED_DAYS = 7
PLAYLISTS = {"short": "Boardroom Tales Shorts", "long": "Boardroom Tales - Full Stories"}


class Failed(Exception):
    """The video is finished but not on YouTube: the next scheduled run must try again."""


class Stop(Exception):
    """Ends the upload with a message for the tablet notification."""


class NotConnected(Stop):
    """The key to the channel is gone (password changed, access withdrawn): every day without a new one is a day without a video, so this is loud."""


class Rejected(Exception):
    """YouTube refused the file (duplicate, corrupt, too long...)."""


def out(key, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"{key}={value}\n")
    print(f"{key}: {value}")


# ---------------------------------------------------------------- token (encrypted in the repo)
def _key(secret):
    return base64.urlsafe_b64encode(hashlib.sha256(("boardroom:" + secret).encode()).digest())


def save_token(refresh_token, secret, path=TOKEN_FILE):
    from cryptography.fernet import Fernet
    with open(path, "wb") as fh:
        fh.write(Fernet(_key(secret)).encrypt(refresh_token.encode()))


def load_token(secret, path=TOKEN_FILE):
    if os.environ.get("YT_REFRESH_TOKEN"):
        return os.environ["YT_REFRESH_TOKEN"]
    if not os.path.exists(path):
        return None
    from cryptography.fernet import Fernet
    return Fernet(_key(secret)).decrypt(open(path, "rb").read()).decode()


def access_token(cid, secret, refresh):
    r = _call("POST", "https://oauth2.googleapis.com/token", timeout=30, data={
        "client_id": cid, "client_secret": secret, "refresh_token": refresh, "grant_type": "refresh_token"})
    if r.status_code == 400 and "invalid_grant" in r.text:
        raise NotConnected("YouTube connection expired - run the 'YouTube connect' workflow once again")
    r.raise_for_status()
    return r.json()["access_token"]


# ---------------------------------------------------------------- state (locked / approved)
def load_state():
    try:
        with open(STATE, encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        print(f"::warning title=Upload memory damaged::{STATE} cannot be read ({str(e)[:80]}); starting a new one, the old one is kept as {STATE}.broken")
        try:
            os.replace(STATE, STATE + ".broken")
        except OSError:
            pass
        return {}


def save_state(st):
    with open(STATE, "w", encoding="utf-8") as fh:
        json.dump(st, fh, indent=1)


def today():
    return datetime.datetime.now(datetime.timezone.utc).date()


SUNDAY_LONG_HOUR_UTC = 15


def publish_time(now=None, kind="short"):
    """Today at the format's publish hour (long 19:00 UTC, Shorts 18:00 UTC). GitHub sometimes starts
    scheduled runs hours late: a video that is ready after that goes public 30 minutes later the same day -
    never tomorrow, where it would land on top of tomorrow's own video."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    hour = PUBLISH_HOUR_UTC or PUBLISH_HOURS_UTC.get(kind, PUBLISH_HOURS_UTC["short"])
    if not PUBLISH_HOUR_UTC and kind == "long" and now.weekday() == 6:
        # Sunday morning is the strongest long-video slot of the week in the 2026 studies (Buffer, 1.8M
        # videos; vidIQ, 40M US uploads): 15:00 UTC = 10 am New York, 3 pm London, 4 pm Berlin, 18:00 Turkey
        hour = SUNDAY_LONG_HOUR_UTC
    t = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    if t - now < datetime.timedelta(minutes=30):
        t = (now + datetime.timedelta(minutes=30)).replace(second=0, microsecond=0)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- metadata
def clean_tags(tags):
    """YouTube allows 500 characters of tags in total (and no < >)."""
    res, total = [], 0
    for t in tags or []:
        t = str(t).replace("<", "").replace(">", "").replace(",", " ").strip().lstrip("#")
        if not t or t.lower() in (x.lower() for x in res):
            continue
        cost = len(t) + (2 if " " in t else 0) + 1
        if total + cost > 480:
            break
        res.append(t)
        total += cost
    return res


def clip_bytes(text, limit):
    """YouTube counts description limits in bytes (5000): an em dash or a curly quote is 3 bytes, so a cut by
    characters can still be rejected. Cuts on a line or word boundary."""
    text = str(text or "")
    raw = text.encode("utf-8")
    if len(raw) <= limit:
        return text
    cut = raw[:limit].decode("utf-8", errors="ignore")
    for sep in ("\n", " "):
        k = cut.rfind(sep)
        if k > limit * 0.8:
            return cut[:k].rstrip()
    return cut


_CHANNEL = re.compile(r"^\s*[\"'\[(]*boardroom tales[\"'\])]*\s*[:|\-\u2013\u2014.,]*\s*|"
                      r"\s*[:|\-\u2013\u2014(\[]+\s*boardroom tales[)\]]*\s*$", re.I)


def strip_channel(text):
    """'Boardroom Tales Why Netflix...' -> 'Why Netflix...': the channel name is shown under every video anyway,
    in the title it only pushes the interesting words out of sight."""
    t = " ".join(str(text or "").split())
    short = _CHANNEL.sub("", t).strip()
    if len(short) < 8:
        return t  # nothing useful would be left
    return short[0].upper() + short[1:] if short != t else t


def clean_title(text, fallback="Boardroom Tales"):
    """The last look at a title: no hashtags ('#bus...' on phones), no half words, no channel name."""
    t = prepublish.clean_title(strip_channel(str(text or "").replace("<", "").replace(">", "")))
    return t or fallback


SMALL = {"the", "and", "for", "how", "why", "that", "with", "from", "into", "its", "was", "were", "who", "what", "their", "than", "this", "one", "company", "story", "business", "brand", "history", "stories", "documentary",
         "true", "biggest", "world", "billion", "million", "went", "became", "made"}


def _topic(*texts):
    return {w for x in texts for w in re.findall(r"[a-z0-9]{3,}", str(x or "").lower()) if w not in SMALL}


def related_long(meta, st):
    """The long video a Short should lead to: the one with the most words in common (brand, title, tags), else the newest one."""
    longs = [x for x in st.get("longs") or [] if x.get("id") and x.get("title")]
    if not longs and st.get("last_long"):
        longs = [{"id": st["last_long"], "title": st.get("last_long_title") or "our newest full story"}]
    if not longs:
        return None
    mine = _topic(meta.get("title"), meta.get("name"), " ".join(str(x) for x in (meta.get("tags") or [])[:12]))
    score = [(len(mine & _topic(x["title"], x.get("name"), " ".join(x.get("tags") or []))), k) for k, x in enumerate(longs)]
    best = max(score)
    return dict(longs[best[1] if best[0] >= 2 else -1], match=best[0])


def build_body(meta, privacy, st=None):
    st = st or {}
    kind = meta.get("kind", "long")
    odd = str.maketrans({"\u00a0": " ", "\u2007": " ", "\u2009": " ", "\u202f": " ", "\u2010": "-",
                         "\u2011": "-", "\u2012": "-"})  # 'Cost\u2011Cut' breaks YouTube search for 'cost-cut'
    title = clean_title(str(meta.get("title") or "").translate(odd))
    desc = str(meta.get("description", "")).translate(odd).replace("<", "").replace(">", "")
    # cross-promotion: every Short points to the newest full story, every long video to the playlist
    if kind == "short":
        full = related_long(meta, st)
        if full:  # (links under Shorts cannot be tapped, a name can be remembered and searched; the tappable one is Studio's 'Related video')
            desc = desc.rstrip() + f"\n\n\u25b6 Full story on this channel: {full['title']}\nhttps://youtu.be/{full['id']}"
    if kind == "long" and st.get("last_long"):  # the viewer who finished one story gets the next one
        nxt = st.get("last_long_title") or "the previous full story"
        desc = desc.rstrip() + f"\n\nWatch next: {nxt}\nhttps://youtu.be/{st['last_long']}"
    if kind == "long" and st.get("playlist_long"):
        desc = desc.rstrip() + f"\n\nMore full stories: https://www.youtube.com/playlist?list={st['playlist_long']}"
    if kind == "short" and "#shorts" not in desc.lower():
        desc = desc.rstrip() + "\n\n#shorts #business #brandstory"
    tags = clean_tags((meta.get("tags") or []) + ["business stories", "brand history", "animated story",
                                                  "Boardroom Tales"])
    return {
        "snippet": {"title": title, "description": clip_bytes(desc, 4900), "tags": tags, "categoryId": "27",  # Education
                    "defaultLanguage": "en", "defaultAudioLanguage": "en"},
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": True,   # honest label: AI voice and AI-made visuals
                   "embeddable": True, "publicStatsViewable": True, "license": "youtube"},
    }


# ---------------------------------------------------------------- YouTube calls
def _call(method, url, tries=4, **kw):
    """requests call that rides out short hiccups (5xx, timeouts, too many requests) with growing pauses - not client errors.
    An empty daily quota is no hiccup: it stops the work with a clear message."""
    for k in range(tries):
        pause = 5 * 2 ** k
        try:
            r = requests.request(method, url, **kw)
            why = r.text[:2000] if r.status_code in (403, 429) else ""
            if re.search(r"quotaExceeded|dailyLimitExceeded|uploadLimitExceeded", why):
                raise Stop(f"YouTube daily quota reached ({'uploads' if 'uploadLimit' in why else 'API'}) - it is free again at 08:00 UTC")
            busy = r.status_code >= 500 or r.status_code == 429 or (r.status_code == 403 and re.search(r"rateLimitExceeded|userRateLimitExceeded|SLOW_DOWN", why))
            if not busy or k == tries - 1:
                return r
            pause = max(pause, min(120, int(r.headers.get("Retry-After") or 0))) if str(r.headers.get("Retry-After") or "").isdigit() else pause
            print(f"YouTube {r.status_code}, retrying in {pause} s")
        except (requests.ConnectionError, requests.Timeout) as e:
            if k == tries - 1:
                raise
            print("network hiccup, retrying:", safe.scrub(e)[:80])
        time.sleep(pause)
    return r


def upload_video(tok, path, body):
    size = os.path.getsize(path)
    r = _call("POST", "https://www.googleapis.com/upload/youtube/v3/videos",
                      params={"uploadType": "resumable", "part": "snippet,status", "notifySubscribers": "true"},
                      headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                               "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
                      data=json.dumps(body), timeout=60)
    if r.status_code == 403 and "quota" in r.text.lower():
        raise Stop("YouTube daily upload quota reached - the zip is ready for a manual upload")
    r.raise_for_status()
    url = r.headers["Location"]
    sent = 0  # bytes YouTube has confirmed
    for attempt in range(6):  # network hiccups: ask YouTube how far it got and continue from there
        try:
            with open(path, "rb") as fh:
                fh.seek(sent)
                hdr = {"Content-Type": "video/mp4"}
                if sent:
                    hdr["Content-Range"] = f"bytes {sent}-{size - 1}/{size}"
                up = requests.put(url, data=fh, headers=hdr, timeout=3600)
            if up.status_code in (200, 201):
                return up.json()["id"]
            if up.status_code not in (308, 429, 500, 502, 503, 504):
                raise RuntimeError(f"upload failed {up.status_code} {up.text[:200]}")
        except requests.RequestException as e:
            print("upload interrupted:", safe.scrub(e)[:100])
        time.sleep(min(60, 10 * (attempt + 1)))
        sent, done = _upload_progress(url, size)
        if done:  # it had arrived completely, only the answer was lost: no second copy
            return done
    raise RuntimeError("upload failed after 6 tries")


def _upload_progress(url, size):
    """Asks a resumable upload session how many bytes arrived. Returns (bytes, video id if complete)."""
    try:
        q = requests.put(url, headers={"Content-Range": f"bytes */{size}", "Content-Length": "0"}, timeout=60)
    except requests.RequestException:
        return 0, None
    if q.status_code in (200, 201):
        return size, q.json().get("id")
    rng = q.headers.get("Range", "")  # e.g. "bytes=0-524287"
    if q.status_code == 308 and rng.startswith("bytes=0-"):
        try:
            return int(rng.split("-")[1]) + 1, None
        except ValueError:
            pass
    return 0, None


def video_status(tok, vid):
    r = _call("GET", f"{API}/videos", params={"part": "status,processingDetails", "id": vid},
              headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    r.raise_for_status()
    items = r.json().get("items") or []
    return items[0] if items else None


def wait_processed(tok, vid, minutes=20):
    item = None
    for _ in range(minutes * 2):
        item = video_status(tok, vid)
        st = (item or {}).get("status", {})
        proc = (item or {}).get("processingDetails", {}).get("processingStatus")
        if st.get("uploadStatus") in ("rejected", "failed"):
            raise Rejected(st.get("rejectionReason") or st.get("failureReason") or "unknown reason")
        if st.get("uploadStatus") == "processed" or proc == "succeeded":
            return item
        time.sleep(30)
    return item


def seconds_of(path):
    import subprocess
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0.0


def arrived_whole(tok, vid, path):
    """Half a video must never go public: is it on YouTube as long as it is here? True also when nobody can tell."""
    here = seconds_of(path)
    if not here:
        return True
    r = _call("GET", f"{API}/videos", params={"part": "contentDetails", "id": vid}, headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    items = r.json().get("items") if r.ok else None
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", ((items or [{}])[0].get("contentDetails") or {}).get("duration", ""))
    there = sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else 0
    if there and there < here - 3:
        print(f"YouTube has {there} s of {here:.0f} s")
        return False
    return True


def _small_jpeg(path, limit=2_000_000):
    """YouTube refuses thumbnails over 2 MB: re-save smaller if needed."""
    if os.path.getsize(path) <= limit:
        return path
    from PIL import Image
    im = Image.open(path).convert("RGB")
    if im.width > 1280:
        im = im.resize((1280, round(im.height * 1280 / im.width)))
    small = path.rsplit(".", 1)[0] + "_yt.jpg"
    for q in (88, 80, 70, 60):
        im.save(small, "JPEG", quality=q, optimize=True)
        if os.path.getsize(small) <= limit:
            break
    return small


def set_thumbnail(tok, vid, path):
    try:
        path = _small_jpeg(path)
    except Exception as e:  # noqa: BLE001
        print("thumbnail resize skipped:", e)
    with open(path, "rb") as fh:
        body = fh.read()
    t = _call("POST", "https://www.googleapis.com/upload/youtube/v3/thumbnails/set", params={"videoId": vid},
              data=body, headers={"Authorization": f"Bearer {tok}", "Content-Type": "image/jpeg"}, timeout=120)
    if t.ok:
        return "ok"
    if "verif" in t.text.lower() or t.status_code == 403:
        return "not allowed yet (verify the channel with your phone number in YouTube Studio to allow thumbnails)"
    return f"failed {t.status_code}"


def put_cover(tok, st, vid, path):
    """Puts the cover on. If YouTube does not take it now, a copy is kept and the daily check (rescue.py) tries again:
    a video must not stay for ever with a random frame as its cover."""
    try:
        said = set_thumbnail(tok, vid, path)
    except (Exception, Stop) as e:  # noqa: BLE001
        said = "failed: " + safe.scrub(e)[:120]
    if said != "ok":
        try:
            os.makedirs("rescue", exist_ok=True)
            keep = f"rescue/again_{vid}.jpg"
            if os.path.abspath(path) != os.path.abspath(keep):
                shutil.copyfile(path, keep)
            todo = st.setdefault("cover_todo", {})
            todo[vid] = int(todo.get(vid) or 0) + 1
        except Exception as e:  # noqa: BLE001
            print("cover could not be kept for later:", str(e)[:100])
    return said


def schedule_public(tok, vid, body, when):
    st = dict(body["status"], privacyStatus="private", publishAt=when)
    r = _call("PUT", f"{API}/videos", params={"part": "status"}, headers={"Authorization": f"Bearer {tok}"},
              json={"id": vid, "status": st}, timeout=30)
    r.raise_for_status()


def take_back(tok, vid):
    """A finished video that must not go public after all: private, without a date. Nothing is deleted. Returns the state YouTube reports."""
    head = {"Authorization": f"Bearer {tok}"}
    s = {}
    for _ in range(3):       # (26 Dec 2026: 'private' alone kept the date. A date belongs to private videos only: unlisted first takes it away)
        for state in ("unlisted", "private"):
            r = _call("PUT", f"{API}/videos", params={"part": "status"}, headers=head, timeout=30,
                      json={"id": vid, "status": {"privacyStatus": state, "embeddable": True, "publicStatsViewable": True, "license": "youtube",
                                                          "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}})
            r.raise_for_status()
            time.sleep(4)
        r = _call("GET", f"{API}/videos", params={"part": "status", "id": vid}, headers=head, timeout=30)
        r.raise_for_status()
        s = ((r.json().get("items") or [{}])[0].get("status")) or {}
        if s.get("privacyStatus") == "private" and not s.get("publishAt"):
            return "private, date: none"
    raise RuntimeError(f"still {s.get('privacyStatus')} with the date {s.get('publishAt')}")


def set_localizations(tok, vid, loc):
    """Translated title/description for viewers in other languages (the video itself stays English)."""
    loc = {k: {"title": clean_title(v["title"], ""),
               "description": clip_bytes(str(v.get("description") or "").replace("<", "").replace(">", ""), 4900)}
           for k, v in (loc or {}).items() if isinstance(v, dict) and clean_title(v.get("title"), "")}
    if not loc:
        return 0
    r = _call("PUT", f"{API}/videos", params={"part": "localizations"}, headers={"Authorization": f"Bearer {tok}"},
                     json={"id": vid, "localizations": loc}, timeout=30)
    r.raise_for_status()
    return len(loc)


def declare_no_paid_placement(tok, vid):
    """Since 16 Nov 2026 YouTube no longer assumes 'no paid product placement' when the field is missing: a
    video that does not say it is undeclared. Our stories name brands but nobody pays us - so we say so.
    A separate call (never part of the upload itself), so a refusal can never stop an upload."""
    r = _call("PUT", f"{API}/videos", params={"part": "paidProductPlacementDetails"},
              headers={"Authorization": f"Bearer {tok}"},
              json={"id": vid, "paidProductPlacementDetails": {"hasPaidProductPlacement": False}}, timeout=30)
    r.raise_for_status()
    return True


def add_to_playlist(tok, vid, kind):
    """Adds the video to the channel's playlist for its kind (made once). Returns the playlist id."""
    name = PLAYLISTS.get(kind)
    if not name:
        return None
    h = {"Authorization": f"Bearer {tok}"}
    r = _call("GET", f"{API}/playlists", params={"part": "snippet", "mine": "true", "maxResults": 50}, headers=h,
                     timeout=30)
    r.raise_for_status()
    pid = next((p["id"] for p in r.json().get("items", []) if p["snippet"]["title"] == name), None)
    if not pid:
        r = requests.post(f"{API}/playlists", params={"part": "snippet,status"}, headers=h, timeout=30, json={
            "snippet": {"title": name, "description": "True business stories, animated.", "defaultLanguage": "en"},
            "status": {"privacyStatus": "public"}})
        r.raise_for_status()
        pid = r.json()["id"]
    for k in range(3):
        r = _call("POST", f"{API}/playlistItems", params={"part": "snippet"}, headers=h, timeout=30, json={
            "snippet": {"playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": vid}}})
        if r.status_code != 409:
            r.raise_for_status()
            return pid
        # 409 = 'already in the playlist' or 'conflict' (the video was still being updated: 17 Dec 2026, right
        # after the thumbnail). Already there -> done; otherwise wait and try again.
        chk = _call("GET", f"{API}/playlistItems", params={"part": "id", "playlistId": pid, "videoId": vid},
                    headers=h, timeout=30)
        if chk.ok and chk.json().get("items"):
            return pid
        time.sleep(15 * (k + 1))
    r.raise_for_status()
    return pid


def delete_video(tok, vid):
    _call("DELETE", f"{API}/videos", params={"id": vid}, headers={"Authorization": f"Bearer {tok}"}, timeout=30)


def uploaded_today_on_channel(tok):
    """Asks YouTube itself whether the channel already got a video today (UTC). yt_state.json can miss an
    upload when a run dies before its state is saved; then a backup run would upload a second video.
    Returns the video id, or '' (also when the check itself fails: it never blocks a normal day)."""
    h = {"Authorization": f"Bearer {tok}"}
    try:
        r = _call("GET", f"{API}/channels", params={"part": "contentDetails", "mine": "true"}, headers=h, timeout=30)
        r.raise_for_status()
        items = r.json().get("items") or []
        pl = ((items[0].get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads") if items else None
        if not pl:
            return ""
        r = _call("GET", f"{API}/playlistItems", params={"part": "snippet,contentDetails", "playlistId": pl,
                                                         "maxResults": 5}, headers=h, timeout=30)
        r.raise_for_status()
        day = str(today())
        for it in r.json().get("items") or []:
            when = str((it.get("snippet") or {}).get("publishedAt") or "")
            if when.startswith(day):
                return str((it.get("contentDetails") or {}).get("videoId") or "?")
    except Exception as e:  # noqa: BLE001
        print("channel check skipped:", str(e)[:100])
    return ""


# ---------------------------------------------------------------- main
def main():
    if os.environ.get("YT_AUTO_UPLOAD", "").lower() == "off":
        raise Stop("auto upload switched off - upload the zip by hand")
    cid, secret = os.environ.get("YT_CLIENT_ID"), os.environ.get("YT_CLIENT_SECRET")
    if not (cid and secret):
        raise Stop("not connected to YouTube yet - upload the zip by hand")
    try:
        refresh = load_token(secret)
    except Exception:  # noqa: BLE001  (token saved with another client secret, or the file is damaged)
        raise NotConnected("YouTube connection unreadable - run the 'YouTube connect' workflow once again") from None
    if not refresh:
        raise Stop("not connected to YouTube yet - run the 'YouTube connect' workflow")
    st = load_state()
    if st.get("last_upload_date") == str(today()) and not os.environ.get("YT_ALLOW_SECOND"):
        raise Stop(f"a video was already uploaded today (https://youtu.be/{st.get('last_video', '')}) - "
                   "this one was not uploaded")
    if st.get("locked_until") and str(today()) < st["locked_until"]:
        raise Stop(f"YouTube still locks API uploads (audit pending) - upload by hand; next try {st['locked_until']}")
    meta = json.load(open("output/meta.json", encoding="utf-8"))
    video = os.path.join("output", meta["video"])
    tok = access_token(cid, secret, refresh)
    if not os.environ.get("YT_ALLOW_SECOND"):
        prev = uploaded_today_on_channel(tok)
        if prev:  # fail closed: never two videos on one day because a saved state got lost
            st.update(last_upload_date=str(today()), last_video=prev)
            save_state(st)
            raise Stop(f"the channel already has a video from today (https://youtu.be/{prev}) - "
                       "this one was not uploaded")
    if not os.path.exists("output/gate_report.json") and os.path.exists("output/cover_report.json"):       # the gate itself broke: a video never passes unseen
        did, stop = prepublish.gate(meta.get("kind", "long"))
        print("publishing gate (inside the upload):", did, stop)
        meta = json.load(open("output/meta.json", encoding="utf-8"))
    body = build_body(meta, "unlisted", st)
    vid = upload_video(tok, video, body)
    print("uploaded as unlisted:", vid)
    st.update(last_upload_date=str(today()), last_video=vid)
    save_state(st)  # from here on the video exists: never ask for a manual upload of it again
    try:
        try:  # a fresh key for the next steps (a key lasts one hour; processing alone may take 20 minutes)
            tok = access_token(cid, secret, refresh)
        except Exception as e:  # noqa: BLE001
            print("token refresh skipped:", str(e)[:80])
        finish(tok, vid, meta, body, st)
    except Stop:
        raise
    except Rejected as e:
        delete_video(tok, vid)
        st.update(last_upload_date="", last_video="")
        save_state(st)
        if "part of the file" in str(e):
            raise Failed(f"YouTube rejected the file ({e})") from None
        raise Stop(f"YouTube rejected the file ({e}) - upload the zip by hand") from None
    except Exception as e:  # noqa: BLE001
        raise Stop(f"uploaded (https://youtu.be/{vid}) but a later step failed ({str(e)[:80]}) - open YouTube "
                   "Studio and set this video to Public; do NOT upload it again") from None


RESCUE_DIR = "rescue"


def remember_for_rescue(st, vid, meta):
    """Keeps the checked backup title (and thumbnail B) so rescue.py can give a slow video a second chance."""
    entry = {"id": vid, "kind": meta.get("kind", "long"), "date": str(today()),
             "alt_titles": [t for t in meta.get("alt_titles") or [] if t and t != meta.get("title")][:3],
             "thumb": ""}
    b = os.path.join("output", "thumbnail_b.jpg")
    if entry["kind"] == "long" and os.path.exists(b):
        try:
            import shutil
            os.makedirs(RESCUE_DIR, exist_ok=True)
            entry["thumb"] = os.path.join(RESCUE_DIR, f"{vid}.jpg")
            shutil.copyfile(_small_jpeg(b), entry["thumb"])
        except OSError as e:
            print("backup thumbnail not kept:", e)
            entry["thumb"] = ""
    st["rescue"] = (st.get("rescue") or [])[-19:] + [entry]


def finish(tok, vid, meta, body, st):
    """Everything after the upload: lock check, thumbnail, playlist, scheduled publish."""
    item = wait_processed(tok, vid)
    if not arrived_whole(tok, vid, os.path.join("output", meta["video"])):
        raise Rejected("only a part of the file arrived")
    privacy = ((item or {}).get("status") or {}).get("privacyStatus")
    if privacy == "private":
        delete_video(tok, vid)
        st.update(locked_until=str(today() + datetime.timedelta(days=RETRY_LOCKED_DAYS)), last_result="locked",
                  last_upload_date="", last_video="")
        save_state(st)
        raise Stop("YouTube locked the upload as private (API audit not approved yet) - copy deleted, "
                   "upload the zip by hand")
    try:
        declare_no_paid_placement(tok, vid)
        print("declared: no paid product placement")
    except Exception as e:  # noqa: BLE001
        print("paid-placement declaration skipped:", str(e)[:120])
    if meta.get("thumbnail") and os.path.exists(os.path.join("output", meta["thumbnail"])):
        # a cover that fails (network, a refused Short cover) never stops the video from going out; it is tried again later
        print("thumbnail:", put_cover(tok, st, vid, os.path.join("output", meta["thumbnail"])))
    hold = [str(x) for x in meta.get("hold") or [] if x]
    if hold:  # the studio's CEO did not approve it: stays unlisted until you look at it
        try:
            set_localizations(tok, vid, meta.get("localizations"))
        except Exception:  # noqa: BLE001
            pass
        st.update(locked_until="", last_result="held", last_video=vid, approved=True)
        save_state(st)
        out("youtube", f"https://youtu.be/{vid}")
        raise Stop("ON HOLD (not public): " + "; ".join(hold)[:200] + " - watch it; if it is fine, set it to "
                   "Public in YouTube Studio")
    try:
        pid = add_to_playlist(tok, vid, meta.get("kind"))
        if pid:
            st[f"playlist_{meta.get('kind')}"] = pid
    except Exception as e:  # noqa: BLE001
        print("playlist skipped:", e)
    when = publish_time(kind="long" if meta.get("kind") == "long" else "short")
    for attempt in range(3):
        try:
            schedule_public(tok, vid, body, when)
            break
        except Exception as e:  # noqa: BLE001
            if attempt == 2:
                raise
            print("scheduling failed, retrying:", str(e)[:100])
            time.sleep(10)
    try:  # nice to have: never risks the upload
        n = set_localizations(tok, vid, meta.get("localizations"))
        if n:
            print(f"titles in {n} more languages")
    except Exception as e:  # noqa: BLE001
        print("translations skipped:", str(e)[:100])
    st.update(locked_until="", last_result="uploaded", last_video=vid, approved=True)
    kind = meta.get("kind", "long")
    st[f"last_{kind}"], st[f"last_{kind}_title"] = vid, body["snippet"]["title"]
    if kind == "long":
        st["longs"] = [x for x in st.get("longs") or [] if x.get("id") != vid][-59:] + [{"id": vid, "title": body["snippet"]["title"], "name": meta.get("name", ""), "tags": [str(x) for x in (meta.get("tags") or [])[:10]]}]
    else:   # YouTube has no API for the tappable 'Related video' of a Short: the status page shows which one belongs to it
        full = related_long(meta, st)
        if full:
            st["link_todo"] = (st.get("link_todo") or [])[-4:] + [{"short": vid, "short_title": body["snippet"]["title"], "long": full["id"], "long_title": full["title"]}]
    remember_for_rescue(st, vid, meta)
    save_state(st)
    try:
        import learn
        learn.note_id(vid, kind)
    except Exception as e:  # noqa: BLE001
        print("the learning log did not get the video's number:", str(e)[:80])
    out("youtube", f"https://youtu.be/{vid}")
    tr = (int(when[11:13]) + 3) % 24  # Turkey is UTC+3 all year
    out("ytmsg", f"uploaded, goes public {when[11:16]} UTC ({tr:02d}:{when[14:16]} Turkey)")


def note_pending(why):
    """Remembers that a finished video still waits for its upload: the next scheduled run fetches it from its download page and
    tries again (job 'again' of the workflows) instead of losing the day."""
    st = load_state()
    p = st.get("pending") or {}
    tag = os.environ.get("RELEASE_TAG", "") or p.get("tag", "")
    if tag:
        st["pending"] = {"tag": tag, "tries": p.get("tries", 0) + 1 if p.get("tag") == tag else 1, "why": safe.scrub(why)[:160], "date": str(today())}
        if st["pending"]["tries"] > 6:
            st.pop("pending")
    st["last_result"] = "failed"
    save_state(st)


if __name__ == "__main__":
    try:
        main()
        state = load_state()
        if state.pop("pending", None):
            save_state(state)
        sys.exit(0)
    except Stop as e:               # nothing is broken: held, switched off, already done today, quota empty
        text = safe.scrub(e)
        print("upload:", text)
        out("ytmsg", text)
        if "quota" in text or isinstance(e, NotConnected):
            note_pending(text)      # the finished video waits for the next run
            print(f"::error title=Not uploaded::{text[:200]}")
            sys.exit(1)
        sys.exit(0)
    except Exception as e:  # noqa: BLE001
        text = safe.scrub(e)[:160]
        print("UPLOAD FAILED:", repr(type(e).__name__), text)
        out("ytmsg", f"upload error ({text}) - the next scheduled run tries again; the zip is on the download page")
        note_pending(text)
        sys.exit(1)                 # loud: the run turns red after the state has been saved
