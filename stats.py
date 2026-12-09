"""Weekly channel report (Turkish, to the tablet) + feeds the views back into produced.json so the channel
learns which story angles work. Read-only on YouTube: it never changes a video. Run: python stats.py"""
import datetime
import json
import os
import sys

import requests

import learn
from upload import API, access_token, load_token

T = 30
HISTORY = "stats.json"


def get(tok, path, **params):
    r = requests.get(f"{API}/{path}", params=params, headers={"Authorization": f"Bearer {tok}"}, timeout=T)
    r.raise_for_status()
    return r.json()


def channel_numbers(tok):
    ch = get(tok, "channels", part="statistics,contentDetails", mine="true")["items"][0]
    s = ch.get("statistics", {})
    return (int(s.get("subscriberCount") or 0), int(s.get("viewCount") or 0),
            ch["contentDetails"]["relatedPlaylists"]["uploads"])


def recent_uploads(tok, playlist, pages=2):
    ids, token = [], None
    for _ in range(pages):
        params = {"part": "contentDetails", "playlistId": playlist, "maxResults": 50}
        if token:
            params["pageToken"] = token
        d = get(tok, "playlistItems", **params)
        ids += [i["contentDetails"]["videoId"] for i in d.get("items", [])]
        token = d.get("nextPageToken")
        if not token:
            break
    out = []
    for k in range(0, len(ids), 50):
        d = get(tok, "videos", part="snippet,statistics,status", id=",".join(ids[k:k + 50]))
        for v in d.get("items", []):
            st = v.get("statistics", {})
            out.append({"id": v["id"], "title": v["snippet"]["title"],
                        "published": v["snippet"].get("publishedAt", "")[:10],
                        "public": v.get("status", {}).get("privacyStatus") == "public",
                        "views": int(st.get("viewCount") or 0), "likes": int(st.get("likeCount") or 0)})
    return out


def load_history():
    try:
        with open(HISTORY, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def report(subs, total_views, uploads, items, history, today):
    week_ago = str(today - datetime.timedelta(days=7))
    new = [u for u in uploads if u["published"] >= week_ago and u["public"]]
    prev = history[-1] if history else None
    lines = [f"Abone: {subs}" + (f" ({subs - prev['subs']:+d} bu hafta)" if prev else "")
             + f" | para kazanma için 1000 gerekiyor (%{min(100, subs / 10):.0f})",
             f"Toplam izlenme: {total_views}" + (f" ({total_views - prev['views']:+d} bu hafta)" if prev else "")]
    if new:
        best = max(new, key=lambda u: u["views"])
        lines.append(f"Bu hafta {len(new)} video yayınlandı. En iyisi: \"{best['title'][:60]}\" - {best['views']} izlenme")
    old = [u for u in uploads if u["public"] and u["published"] < week_ago]
    if old:
        top = max(old, key=lambda u: u["views"])
        lines.append(f"Kanalın en çok izlenen videosu: \"{top['title'][:60]}\" - {top['views']} izlenme")
    w = learn.angle_weights(learn.ANGLES, "long", items)
    good = sorted((a for a in w if w[a] > 1.15), key=lambda a: -w[a])
    if good:
        lines.append("Otomasyon daha çok bu tür hikayeleri seçecek: " + ", ".join(a.split(":")[0] for a in good[:3]))
    if prev and total_views - prev["views"] < 50 and len(history) >= 3:
        lines.append("İzlenmeler çok düşük: YouTube Studio > Analytics'te 'izlenme oranı (CTR)' ve "
                     "'ortalama izlenme süresi'ne bakıp bana ekran görüntüsü at.")
    return "\n".join(lines)


def main():
    cid, secret = os.environ.get("YT_CLIENT_ID"), os.environ.get("YT_CLIENT_SECRET")
    if not (cid and secret):
        print("not connected to YouTube - no report")
        return 0
    try:
        refresh = load_token(secret)
    except Exception:  # noqa: BLE001
        refresh = None
    if not refresh:
        print("no YouTube token - no report")
        return 0
    tok = access_token(cid, secret, refresh)
    subs, total_views, playlist = channel_numbers(tok)
    uploads = recent_uploads(tok, playlist)
    items = learn.load()
    today = datetime.date.today()
    n = learn.match_uploads(items, uploads, today)
    learn.save(items)
    history = load_history()
    msg = report(subs, total_views, uploads, items, history, today)
    history.append({"date": str(today), "subs": subs, "views": total_views})
    with open(HISTORY, "w", encoding="utf-8") as f:
        json.dump(history[-104:], f, indent=1)
    print(msg)
    print(f"matched {n} logged videos with YouTube numbers")
    topic = os.environ.get("NTFY_TOPIC")
    if topic and topic != "none":  # 'none' = quiet test run
        requests.post(f"https://ntfy.sh/{topic}", data=msg.encode("utf-8"), timeout=T,
                      headers={"Title": "Boardroom Tales: haftalik rapor", "Tags": "bar_chart"})
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001  (a report must never break anything)
        print("weekly report skipped:", str(e)[:200])
        sys.exit(0)
