"""Kanal bakımı - keeps the channel page itself in order through the official YouTube API.

    python channel_care.py look      prints what the channel page says now (nothing is changed)
    python channel_care.py care      banner, description, search words, trailer for new visitors, watermark, rows of the page

Rules: the name and the country are never touched. The description is only replaced when it is empty or one of our own older
versions (branding/about_old.json keeps their fingerprints): a text the owner wrote himself stays. What was done is noted in
yt_state.json ("page"), so every step happens once and again only when its file in branding/ changes. The profile picture can only
be changed by hand in YouTube Studio.
"""
import datetime
import hashlib
import json
import os
import re
import sys

import requests

import prepublish
import upload

HERE = os.path.dirname(os.path.abspath(__file__))
UP = "https://www.googleapis.com/upload/youtube/v3"
WORDS = ["business stories", "true business stories", "business documentary", "company history", "brand stories", "history of brands", "animated documentary", "3d animation", "how companies started",
         "business explained", "entrepreneur stories", "biggest business mistakes", "business shorts", "boardroom tales"]


def _path(name):
    return os.path.join(HERE, "branding", name)


def _print(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:16]


def _norm(text):
    return re.sub(r"\s+", " ", str(text or "")).strip().lower()


def read(h):
    r = upload._call("GET", f"{upload.API}/channels", params={"part": "id,snippet,brandingSettings,statistics,contentDetails", "mine": "true"}, headers=h, timeout=30)
    r.raise_for_status()
    return r.json()["items"][0]


def videos(h, ch, n=50):
    """The newest public videos: [(id, title, views, seconds, published)]."""
    up = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    r = upload._call("GET", f"{upload.API}/playlistItems", params={"part": "contentDetails", "playlistId": up, "maxResults": n}, headers=h, timeout=30)
    r.raise_for_status()
    ids = [x["contentDetails"]["videoId"] for x in r.json().get("items", [])]
    r = upload._call("GET", f"{upload.API}/videos", params={"part": "snippet,statistics,contentDetails,status", "id": ",".join(ids)}, headers=h, timeout=30)
    r.raise_for_status()
    out = []
    for v in r.json().get("items", []):
        m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", v["contentDetails"].get("duration", ""))
        sec = sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else 0
        if v["status"].get("privacyStatus") == "public":
            out.append((v["id"], v["snippet"]["title"], int(v["statistics"].get("viewCount", 0)), sec, v["snippet"]["publishedAt"]))
    return out


def look(h):
    ch = read(h)
    b = ch["brandingSettings"].get("channel", {})
    print("NAME", ch["snippet"]["title"], "| COUNTRY", b.get("country"), "| TRAILER", b.get("unsubscribedTrailer"), "| BANNER", bool(ch["brandingSettings"].get("image", {}).get("bannerExternalUrl")))
    print("KEYWORDS", b.get("keywords"))
    print("DESCRIPTION", json.dumps(b.get("description", ""), ensure_ascii=False))
    r = upload._call("GET", f"{upload.API}/channelSections", params={"part": "snippet,contentDetails", "mine": "true"}, headers=h, timeout=30)
    print("SECTIONS", [(s["snippet"].get("type"), s["snippet"].get("title"), s.get("contentDetails")) for s in r.json().get("items", [])] if r.ok else r.text[:200])
    r = upload._call("GET", f"{upload.API}/playlists", params={"part": "snippet,contentDetails", "mine": "true", "maxResults": 50}, headers=h, timeout=30)
    print("PLAYLISTS", [(p["id"], p["snippet"]["title"], p["contentDetails"]["itemCount"]) for p in r.json().get("items", [])] if r.ok else r.text[:200])
    vids = videos(h, ch)
    r = upload._call("GET", f"{upload.API}/videos", params={"part": "status,contentDetails,statistics", "id": ",".join(v[0] for v in vids)}, headers=h, timeout=30)
    more = {x["id"]: x for x in r.json().get("items", [])} if r.ok else {}
    for v in vids:
        s, c = (more.get(v[0]) or {}).get("status", {}), (more.get(v[0]) or {}).get("contentDetails", {})
        # (a cartoon that YouTube takes for a children's video is hardly recommended: this must be False)
        print("VIDEO", v, "| for kids", s.get("madeForKids"), s.get("selfDeclaredMadeForKids"), "| embed", s.get("embeddable"), "| ai", s.get("containsSyntheticMedia"), "| blocked", c.get("regionRestriction"), c.get("contentRating") or "",
              c.get("definition"), "captions", c.get("caption"))


def care(h, page, st, tok):
    """Every step on its own: when one fails, the others are still done. Returns what was changed (Turkish, for the owner)."""
    did = []

    def step(name, fn):
        try:
            text = fn()
            if text:
                did.append(text)
        except Exception as e:  # noqa: BLE001
            print(f"{name}: not possible now: {repr(e)[:300]}")
    ch = read(h)

    def ok(r, what):
        if not r.ok:
            raise RuntimeError(f"{what} {r.status_code} {r.text[:240]}")
        return r

    def banner():
        now = _print(_path("banner_3d.jpg"))
        if page.get("banner") == now:
            return None
        with open(_path("banner_3d.jpg"), "rb") as fh:
            r = ok(requests.post(f"{UP}/channelBanners/insert", params={"uploadType": "media"}, headers={**h, "Content-Type": "image/jpeg"}, data=fh.read(), timeout=120), "banner")
        url, b = r.json()["url"], read(h)["brandingSettings"]
        ok(upload._call("PUT", f"{upload.API}/channels", params={"part": "brandingSettings"}, headers=h, timeout=30,
                        json={"id": ch["id"], "brandingSettings": {"channel": b.get("channel", {}), "image": {"bannerExternalUrl": url}}}), "banner on the page")
        page["banner"] = now
        return "Kanal kapağı (banner) yeni 3D resimle değişti"

    def text():
        about = open(_path("about.txt"), encoding="utf-8").read().strip()
        c = read(h)["brandingSettings"].get("channel", {})
        old = json.load(open(_path("about_old.json"), encoding="utf-8")) if os.path.exists(_path("about_old.json")) else []
        now, new, out = c.get("description", ""), dict(c), []
        mine = not now.strip() or hashlib.sha256(_norm(now).encode()).hexdigest()[:16] in old
        if mine and _norm(now) != _norm(about):
            new["description"] = about
            out.append("kanal açıklaması yenilendi")
        words = " ".join(f'"{w}"' if " " in w else w for w in WORDS)
        if c.get("keywords", "") != words and page.get("words") != words:
            new["keywords"] = words
            out.append("kanalın arama kelimeleri güncellendi")
        vids = [v for v in videos(h, ch) if v[3] >= 25]
        born = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=75)).isoformat()
        best = max((v for v in vids if v[4] > born), key=lambda v: v[2], default=None)
        if best and best[2] >= 100 and c.get("unsubscribedTrailer") != best[0]:
            new["unsubscribedTrailer"] = best[0]
            out.append(f"yeni ziyaretçilere en çok izlenen video gösteriliyor ({best[1]})")
        if not out:
            return None
        ok(upload._call("PUT", f"{upload.API}/channels", params={"part": "brandingSettings"}, headers=h, timeout=30, json={"id": ch["id"], "brandingSettings": {"channel": new}}), "text")
        page["words"] = words
        return ", ".join(out)

    def watermark():
        now = _print(_path("watermark.png"))
        if page.get("watermark") == now:
            return None
        meta = {"timing": {"type": "offsetFromStart", "offsetMs": 3000, "durationMs": 3600000}, "position": {"type": "corner", "cornerPosition": "topRight"}}
        body = (b"--part\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n" + json.dumps(meta).encode() + b"\r\n--part\r\nContent-Type: image/png\r\n\r\n" + open(_path("watermark.png"), "rb").read() + b"\r\n--part--")
        ok(requests.post(f"{UP}/watermarks/set", params={"channelId": ch["id"], "uploadType": "multipart"}, headers={**h, "Content-Type": "multipart/related; boundary=part"}, data=body, timeout=60), "watermark")
        page["watermark"] = now
        return "uzun videoların köşesine 'abone ol' resmi kondu"

    def rows():
        r = ok(upload._call("GET", f"{upload.API}/channelSections", params={"part": "snippet,contentDetails", "mine": "true"}, headers=h, timeout=30), "rows")
        have = r.json().get("items", [])
        lists = ok(upload._call("GET", f"{upload.API}/playlists", params={"part": "snippet,contentDetails", "mine": "true", "maxResults": 50}, headers=h, timeout=30), "lists").json().get("items", [])
        shown = {p for s in have for p in (s.get("contentDetails") or {}).get("playlists", [])}
        done = []
        for p in lists:
            if p["snippet"]["title"] in upload.PLAYLISTS.values() and p["contentDetails"]["itemCount"] >= 3 and p["id"] not in shown and len(have) + len(done) < 9:
                ok(upload._call("POST", f"{upload.API}/channelSections", params={"part": "snippet,contentDetails"}, headers=h, timeout=30,
                                json={"snippet": {"type": "singlePlaylist"}, "contentDetails": {"playlists": [p["id"]]}}), "row")
                done.append(p["snippet"]["title"])
        return f"kanal sayfasına satır eklendi: {', '.join(done)}" if done else None

    def titles():
        """Hashtags and half words leave the titles of videos that are out already ('... #business #bus...' on phones)."""
        import rescue
        done = 0
        for vid, title, _views, _sec, _day in videos(h, ch):
            if prepublish.clean_title(title) == title or done >= 15:
                continue
            r = ok(upload._call("GET", f"{upload.API}/videos", params={"part": "snippet", "id": vid}, headers=h, timeout=30), "video")
            rescue.set_title(tok, vid, r.json()["items"][0]["snippet"], prepublish.clean_title(title))
            done += 1
            print("title cleaned:", prepublish.clean_title(title))
        return f"{done} eski başlıktan etiketler (#) silindi" if done else None

    def longs():
        """The list of our long videos: every new Short leads to the one that fits it (upload.related_long)."""
        have = {x.get("id") for x in st.get("longs") or []}
        new = [{"id": v, "title": prepublish.clean_title(title), "name": "", "tags": []} for v, title, _views, sec, _day in reversed(videos(h, ch)) if sec > 185 and v not in have]
        if new:
            st["longs"] = (new + (st.get("longs") or []))[-60:]
        return None

    for name, fn in (("banner", banner), ("text", text), ("watermark", watermark), ("rows", rows), ("titles", titles), ("longs", longs)):
        step(name, fn)
    return did


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else "look"
    cid, secret = os.environ.get("YT_CLIENT_ID"), os.environ.get("YT_CLIENT_SECRET")
    refresh = upload.load_token(secret) if secret else None
    if not (cid and secret and refresh):
        print("YouTube is not connected")
        return 0
    tok = upload.access_token(cid, secret, refresh)
    h = {"Authorization": f"Bearer {tok}"}
    if what == "look":
        look(h)
        return 0
    st = upload.load_state()
    did = care(h, st.setdefault("page", {}), st, tok)
    print("CHANGED:", "; ".join(did) or "nothing")
    upload.save_state(st)
    return 0


if __name__ == "__main__":
    sys.exit(main())
