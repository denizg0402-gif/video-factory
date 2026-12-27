"""Analiz Müdürü: channel numbers every day, a Turkish report every Monday.

Every day (quietly) it saves the channel's subscribers and views, and every video's views per day
(video_stats.json). That gives how fast each video starts, how Shorts compare with long videos, and an
estimate of the watch hours that YouTube's Partner Program needs. The views also go into produced.json, so the
automation learns which story angles work (learn.py). Read-only on YouTube: it never changes a video.

    python stats.py           daily snapshot (no notification)
    python stats.py report    snapshot + the weekly report to the tablet
"""
import datetime
import json
import os
import re
import sys

import requests

import learn
from upload import API, access_token, load_token

T = 30
HISTORY = "stats.json"          # channel totals per day
VIDEOS = "video_stats.json"     # views per video per day
WATCH_SHARE = 0.35              # assumed share of a long video that viewers watch (for the estimate only)
# YouTube Partner Program steps (as YouTube Studio shows them for the channel):
TIER1 = {"subs": 500, "hours": 3000, "shorts": 3_000_000}      # memberships, Supers, shopping
TIER2 = {"subs": 1000, "hours": 4000, "shorts": 10_000_000}    # ad revenue (applications until 31 Jan 2027)
# YouTube's 10 Aug 2026 announcement: from 1 Feb 2027 NEW applicants need twice as much
TIER2_2027 = {"subs": 1000, "hours": 8000, "shorts": 20_000_000}
TIER2_FROM = datetime.date(2027, 2, 1)


def get(tok, path, **params):
    r = requests.get(f"{API}/{path}", params=params, headers={"Authorization": f"Bearer {tok}"}, timeout=T)
    r.raise_for_status()
    return r.json()


def iso_seconds(d):
    """'PT9M53S' -> 593"""
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", str(d or ""))
    if not m:
        return 0
    dd, h, mi, s = (int(x or 0) for x in m.groups())
    return dd * 86400 + h * 3600 + mi * 60 + s


def channel_numbers(tok):
    ch = get(tok, "channels", part="statistics,contentDetails", mine="true")["items"][0]
    s = ch.get("statistics", {})
    if s.get("hiddenSubscriberCount"):
        print("subscriber count is hidden on the channel (YouTube Studio > Settings > Channel > Advanced)")
    return (int(s.get("subscriberCount") or 0), int(s.get("viewCount") or 0),
            ch["contentDetails"]["relatedPlaylists"]["uploads"])


def recent_uploads(tok, playlist, pages=8):   # (400 videos: more than a year)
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
        d = get(tok, "videos", part="snippet,statistics,status,contentDetails", id=",".join(ids[k:k + 50]))
        for v in d.get("items", []):
            st = v.get("statistics", {})
            sec = iso_seconds(v.get("contentDetails", {}).get("duration"))
            out.append({"id": v["id"], "title": v["snippet"]["title"],
                        "published": v["snippet"].get("publishedAt", "")[:10],
                        "public": v.get("status", {}).get("privacyStatus") == "public",
                        "publish_at": v.get("status", {}).get("publishAt", ""),
                        "seconds": sec, "kind": "short" if 0 < sec <= 180 else "long",
                        "views": int(st.get("viewCount") or 0), "likes": int(st.get("likeCount") or 0),
                        "comments": int(st.get("commentCount") or 0)})
    return out


def _load(path, empty):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, type(empty)) else empty
    except (OSError, ValueError):
        return empty


def _save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)


def snapshot(subs, total_views, uploads, history, vids, today):
    """Adds today's numbers (one entry per day)."""
    day = str(today)
    history = [h for h in history if h.get("date") != day] + [{"date": day, "subs": subs, "views": total_views}]
    for u in uploads:
        v = vids.setdefault(u["id"], {})
        v.update(title=u["title"], published=u["published"], kind=u["kind"], seconds=u["seconds"],
                 public=u["public"], likes=u["likes"], comments=u["comments"])
        v.setdefault("views", {})[day] = u["views"]
    old = str(today - datetime.timedelta(days=45))
    for v in vids.values():       # (kept for years: of an old video only the first month and the newest number stay)
        seen = v.get("views") or {}
        if len(seen) > 40 and str(v.get("published") or "9") < old:
            try:
                month = str(datetime.date.fromisoformat(v["published"]) + datetime.timedelta(days=31))
            except ValueError:
                continue
            v["views"] = {d: n for d, n in seen.items() if d <= month or d == max(seen)}
    return history[-400:], vids


def views_at(v, days):
    """Views a video had `days` after it was published (closest snapshot on or after that day)."""
    try:
        pub = datetime.date.fromisoformat(v["published"])
    except (KeyError, ValueError):
        return None
    target, latest = str(pub + datetime.timedelta(days=days)), str(pub + datetime.timedelta(days=days + 1))
    near = sorted(d for d in v.get("views", {}) if target <= d <= latest)  # a later snapshot would overstate it
    return v["views"][near[0]] if near else None


def _entry_before(history, today, days):
    target = str(today - datetime.timedelta(days=days))
    old = [h for h in history if h["date"] <= target]
    return old[-1] if old else None


def _avg(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def report(subs, total_views, uploads, items, history, today, vids=None):
    vids = vids or {}
    week_ago = str(today - datetime.timedelta(days=7))
    prev = _entry_before(history, today, 7)
    prev2 = _entry_before(history, today, 14)
    goal = TIER1 if subs < TIER1["subs"] else (TIER2_2027 if today >= TIER2_FROM else TIER2)
    step = "1. basamak (üyelik)" if goal is TIER1 else "reklam geliri"
    lines = [f"Abone: {subs}" + (f" ({subs - prev['subs']:+d} bu hafta)" if prev else "")
             + f" | {step} için {goal['subs']} gerekiyor (%{min(100, subs * 100 / goal['subs']):.0f})"]
    line = f"Toplam izlenme: {total_views}"
    if prev:
        wk = total_views - prev["views"]
        line += f" ({wk:+d} bu hafta"
        if prev2 and prev["views"] - prev2["views"] > 0:
            line += f", geçen haftaya göre %{(wk / (prev['views'] - prev2['views']) - 1) * 100:+.0f}"
        line += ")"
    lines.append(line)
    new = [u for u in uploads if u["published"] >= week_ago and u["public"]]
    if new:
        ns = sum(1 for u in new if u["kind"] == "short")
        lines.append(f"Bu hafta {len(new)} video yayınlandı ({len(new) - ns} uzun, {ns} Shorts). En iyileri:")
        for u in sorted(new, key=lambda u: -u["views"])[:3]:
            lines.append(f"  - \"{u['title'][:55]}\" {u['views']} izlenme, {u['likes']} beğeni")
    # how videos start: views after 2 and 7 days, Shorts vs long
    for kind, name in (("long", "Uzun videolar"), ("short", "Shorts")):
        d2 = _avg(views_at(v, 2) for v in vids.values() if v.get("kind") == kind and v.get("public"))
        d7 = _avg(views_at(v, 7) for v in vids.values() if v.get("kind") == kind and v.get("public"))
        if d2 is not None or d7 is not None:
            lines.append(f"{name}: ortalama {d2 or 0:.0f} izlenme ilk 2 günde"
                         + (f", {d7:.0f} ilk 7 günde" if d7 is not None else ""))
    fast = [(views_at(v, 2), v) for v in vids.values() if v.get("public") and views_at(v, 2) is not None
            and v.get("published", "") >= str(today - datetime.timedelta(days=30))]
    if fast:
        n, v = max(fast, key=lambda x: x[0])
        lines.append(f"En hızlı başlayan (30 gün): \"{v['title'][:55]}\" ilk 2 günde {n}")
    # Partner Program progress (estimate: views x length x assumed watch share)
    year_ago = str(today - datetime.timedelta(days=365))
    hours = sum(u["views"] * u["seconds"] * WATCH_SHARE / 3600 for u in uploads
                if u["kind"] == "long" and u["public"] and u["published"] >= year_ago)
    lines.append(f"Tahmini izlenme saati (365 gün, uzun videolar): ~{hours:.0f} / {goal['hours']} saat "
                 f"(%{min(100, hours * 100 / goal['hours']):.0f}). Gerçek sayı: YouTube Studio > Gelir")
    q = str(today - datetime.timedelta(days=90))
    sv = sum(u["views"] for u in uploads if u["kind"] == "short" and u["published"] >= q)
    if sv:
        lines.append(f"Shorts izlenmesi (son 90 gün yüklenenler): {sv} / {goal['shorts'] // 1_000_000} milyon")
    old = [u for u in uploads if u["public"] and u["published"] < week_ago]
    if old:
        top = max(old, key=lambda u: u["views"])
        lines.append(f"Kanalın en çok izlenen videosu: \"{top['title'][:55]}\" - {top['views']} izlenme")
    w = learn.angle_weights(learn.ANGLES, "long", items)
    good = sorted((a for a in w if w[a] > 1.15), key=lambda a: -w[a])
    if good:
        lines.append("Otomasyon daha çok bu tür hikayeleri seçecek: " + ", ".join(a.split(":")[0] for a in good[:3]))
    try:
        import comments  # noqa: PLC0415
        lines += comments.report_lines()
    except Exception:  # noqa: BLE001
        pass
    lines += advice(vids, history, today)
    return "\n".join(lines)


def advice(vids, history, today):
    """One or two plain tips from the numbers."""
    tips = []
    longs = [views_at(v, 7) for v in vids.values() if v.get("kind") == "long" and v.get("public")]
    shorts = [views_at(v, 7) for v in vids.values() if v.get("kind") == "short" and v.get("public")]
    lv, sv = _avg(longs), _avg(shorts)
    if lv is not None and len([x for x in longs if x is not None]) >= 3 and lv < 100:
        tips.append("Öneri: uzun videolar ilk haftada 100 izlenmenin altında. Sorun büyük ihtimalle kapak/başlık: "
                    "YouTube Studio > Analytics > 'Gösterimlerin tıklama oranı'na bak, %3'ün altındaysa bana yaz.")
    if lv and sv and sv > 5 * lv:
        tips.append("Öneri: Shorts uzun videolardan çok daha fazla izleniyor; Shorts'taki 'tam hikaye' bağlantısı "
                    "uzun videolara izleyici taşıyor, abone sayısı arttıkça uzunlar da büyür.")
    week = _entry_before(history, today, 7)
    if week and history and history[-1]["views"] - week["views"] < 50 and len(history) >= 14:
        tips.append("Öneri: bu hafta izlenme çok düşük. YouTube Studio > Analytics ekran görüntüsünü bana at.")
    return tips[:2]


def main(argv):
    want_report = "report" in argv
    cid, secret = os.environ.get("YT_CLIENT_ID"), os.environ.get("YT_CLIENT_SECRET")
    if not (cid and secret):
        print("not connected to YouTube - no stats")
        return 0
    try:
        refresh = load_token(secret)
    except Exception:  # noqa: BLE001
        refresh = None
    if not refresh:
        print("no YouTube token - no stats")
        return 0
    tok = access_token(cid, secret, refresh)
    subs, total_views, playlist = channel_numbers(tok)
    uploads = recent_uploads(tok, playlist)
    today = datetime.date.today()
    items = learn.load()
    n = learn.match_uploads(items, uploads, today)
    history, vids = snapshot(subs, total_views, uploads, _load(HISTORY, []), _load(VIDEOS, {}), today)
    watched, where = None, []
    try:  # how long people watch (only when the YouTube Analytics API is switched on)
        import insights  # noqa: PLC0415
        watched = insights.update(tok, vids, items)
        if watched is not None:
            print("retention curves:", insights.curves(tok, items, {u["id"]: u.get("seconds") for u in uploads}))
        if watched is not None and want_report:
            where = insights.sources(tok)
        print("watch time:", "the YouTube Analytics API is switched off: " + " ".join(insights.WHY) if watched is None else f"{watched} videos")
    except Exception as e:  # noqa: BLE001
        print("watch time skipped:", str(e)[:100])
    learn.save(items)
    _save(HISTORY, history)
    _save(VIDEOS, vids)
    print(f"snapshot saved: {subs} subscribers, {total_views} views, {len(uploads)} videos, {n} matched")
    try:  # comment desk: what viewers say and ask for (read-only)
        import comments  # noqa: PLC0415
        newest = sorted((u for u in uploads if u.get("public")), key=lambda u: u.get("published", ""),
                        reverse=True)[:10]
        comments.update(tok, [u["id"] for u in newest])
    except Exception as e:  # noqa: BLE001
        print("comment desk skipped:", str(e)[:100])
    if not want_report:
        return 0
    msg = report(subs, total_views, uploads, items, history, today, vids)
    if watched:
        msg += "\n\n" + "\n".join(insights.report_lines(vids, where))
    try:  # the channel strategist moves the topic mix one careful step a week (strategy.py)
        import json as _json  # noqa: PLC0415
        import agents  # noqa: PLC0415
        import strategy  # noqa: PLC0415
        used = _json.load(open("topics.json")) if os.path.exists("topics.json") else []
        state, _why = strategy.weekly(used, agents.is_repeat, items, today=today)
        strategy.save(state)
        msg += "\n\n" + "\n".join(strategy.report_lines(state))
    except Exception as e:  # noqa: BLE001
        print("strategist skipped:", str(e)[:120])
    try:  # the error analyst: lessons from our own numbers (for the packaging meeting) and from the workshop
        import analyst  # noqa: PLC0415
        msg += "\n\n" + "\n".join(analyst.weekly(items, today=today))
    except Exception as e:  # noqa: BLE001
        print("analyst skipped:", str(e)[:120])
    try:  # hand-written scripts still waiting (library.py)
        import json as _json  # noqa: PLC0415
        import bank  # noqa: PLC0415
        import library  # noqa: PLC0415
        used = _json.load(open("topics.json")) if os.path.exists("topics.json") else []
        msg += (f"\n\nSenaryo rafi: {len(library.shelf('long', used))} uzun, {len(library.shelf('short', used))} Short hazir"
                f"; yazar odasinin yazdigi: {len(bank.files('long'))} uzun, {len(bank.files('short'))} Short")
    except Exception as e:  # noqa: BLE001
        print("library count skipped:", str(e)[:120])
    print(msg)
    topic = os.environ.get("NTFY_TOPIC")
    if topic and topic != "none":  # 'none' = quiet test run
        requests.post(f"https://ntfy.sh/{topic}", data=msg.encode("utf-8"), timeout=T,
                      headers={"Title": "Boardroom Tales: haftalik rapor", "Tags": "bar_chart"})
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:  # noqa: BLE001  (stats must never break anything)
        print("stats skipped:", str(e)[:200])
        sys.exit(0)
