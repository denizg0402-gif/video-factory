"""İzleyici ölçümü - how long people really watch (YouTube Analytics API).

Views say how often a video was opened, not whether anybody stayed. When the "YouTube Analytics API" is switched on in the
Google Cloud project of the channel, every daily snapshot also gets the watched share, the average time and the new
subscribers per video; learn.py then prefers the kinds of story that hold people. Switched off (403) nothing changes: the
automation works as before. Read-only.
"""
import datetime

import requests

URL = "https://youtubeanalytics.googleapis.com/v2/reports"
SOURCES = {"SHORTS": "Shorts akışı", "YT_SEARCH": "YouTube araması", "SUBSCRIBER": "ana sayfa / abonelikler", "RELATED_VIDEO": "önerilen videolar",
           "YT_CHANNEL": "kanal sayfası", "PLAYLIST": "oynatma listesi", "EXT_URL": "dış siteler", "NO_LINK_OTHER": "doğrudan", "BROWSE": "ana sayfa"}


WHY = []             # what YouTube said when it gave no numbers


def _rows(tok, days=90, **params):
    end = datetime.date.today()
    r = requests.get(URL, params=dict({"ids": "channel==MINE", "startDate": str(end - datetime.timedelta(days=days)), "endDate": str(end)}, **params),
                     headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    if r.status_code in (400, 401, 403):
        try:
            WHY[:] = [str(r.json()["error"]["message"])[:300]]
        except Exception:  # noqa: BLE001
            WHY[:] = [str(r.status_code)]
        return None                      # not switched on (or not allowed): the channel goes on without it
    r.raise_for_status()
    d = r.json()
    names = [h.get("name") for h in d.get("columnHeaders") or []]
    return [dict(zip(names, row)) for row in d.get("rows") or []]


def update(tok, vids, items=()):
    """Adds the watch numbers to the snapshot (video id -> dict) and to the produced log. Returns how many videos, or None
    when the API is switched off."""
    rows = _rows(tok, metrics="views,averageViewDuration,averageViewPercentage,subscribersGained", dimensions="video", sort="-views", maxResults=200)
    if rows is None:
        return None
    n, by_id = 0, {x.get("video_id"): x for x in items if x.get("video_id")}
    for row in rows:
        new = {"watched_pct": round(float(row.get("averageViewPercentage") or 0), 1), "watched_sec": int(float(row.get("averageViewDuration") or 0)),
               "subs_gained": int(row.get("subscribersGained") or 0)}
        for target in (vids.get(row.get("video")), by_id.get(row.get("video"))):
            if target is not None:
                target.update(new)
        n += row.get("video") in vids
    return n


def kept(rows, seconds, at=15.0):
    """The retention curve of one video as two numbers: the share of the viewers of second 2 who are still there at second 15, and the
    second at which most of them leave. rows: [{elapsedVideoTimeRatio, audienceWatchRatio}]."""
    pts = sorted((float(r["elapsedVideoTimeRatio"]) * seconds, float(r["audienceWatchRatio"])) for r in rows)
    if len(pts) < 20 or not seconds or seconds < at:
        return None
    near = lambda t: min(pts, key=lambda p: abs(p[0] - t))[1]  # noqa: E731
    start = near(2.0)
    if start <= 0:
        return None
    span = max(3.0, seconds * 0.08)
    worst = max((p[0] for p in pts if 1.0 <= p[0] <= seconds - span - 2), key=lambda t: near(t) - near(t + span), default=0.0)
    return {"kept15": round(min(1.0, near(at) / start) * 100, 1), "leave_at": round(worst + span / 2, 1)}


def curves(tok, items, seconds, most=8, today=None):
    """Where viewers leave: for videos that are three days old or more, asked once a week until they are a month old.
    seconds: {video id: length}. Returns how many curves were read."""
    today, n = today or datetime.date.today(), 0
    for x in reversed(items):
        vid = x.get("video_id")
        if n >= most:
            break
        if not vid or not seconds.get(vid) or not 3 <= int(x.get("age_days") or 0) <= 35 or int(x.get("views") or 0) < 100:
            continue
        if x.get("kept_on") and (today - datetime.date.fromisoformat(x["kept_on"])).days < 7:
            continue
        rows = _rows(tok, metrics="audienceWatchRatio", dimensions="elapsedVideoTimeRatio", filters=f"video=={vid}")
        if rows is None:
            break
        k = kept(rows, seconds[vid])
        if k:
            x.update(k, kept_on=str(today))
            n += 1
    return n


def sources(tok, days=28):
    """[(where viewers come from, views)], biggest first."""
    rows = _rows(tok, days, metrics="views", dimensions="insightTrafficSourceType") or []
    out = [(SOURCES.get(r.get("insightTrafficSourceType"), str(r.get("insightTrafficSourceType", "")).lower().replace("_", " ")),
            int(r.get("views") or 0)) for r in rows]
    return sorted((x for x in out if x[1]), key=lambda x: -x[1])


def report_lines(vids, where):
    """Turkish lines for the weekly report."""
    out = []
    for kind, name in (("short", "Shorts"), ("long", "Uzun videolar")):
        got = [v["watched_pct"] for v in vids.values() if v.get("kind") == kind and v.get("watched_pct")]
        if got:
            best = max((v for v in vids.values() if v.get("kind") == kind and v.get("watched_pct")), key=lambda v: v["watched_pct"])
            out.append(f"{name}: izleyen ortalama %{sum(got) / len(got):.0f} izliyor. En çok tutan: \"{best['title'][:50]}\" (%{best['watched_pct']:.0f})")
    total = sum(n for _, n in where)
    if total:
        out.append("İzleyici nereden geliyor: " + ", ".join(f"{name} %{n * 100 / total:.0f}" for name, n in where[:4]))
    return out
