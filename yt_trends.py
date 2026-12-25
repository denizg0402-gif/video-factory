"""YouTube trend watcher: which famous brands are doing well in OUR kind of video right now?

YouTube Studio's 'Trends' tab cannot be read through the API, but YouTube search can. Once a day (inside the
health check) a few searches ask for the most-watched English business-story videos of the last 7 days in the
US and the UK. Famous brands in those titles (the same list as the Wikipedia trend scout, trends.BRANDS) are
saved with their views in yt_trends.json.

What the factory does with it:
  * the story scout is told 'these brands are watched in business stories this week' and gets the trending
    titles as a list of stories NOT to copy (find a different true story, or a new angle);
  * seed stories about those brands move to the front (still only when they fit today's angle and were not
    told before).

Every day it asks a different few of the searches in QUERY_POOL (the kinds of searches Studio's Trends tab
showed for our niche: business success stories, millionaire and entrepreneur stories, why companies fail...),
so within a few days the whole pool is covered and nobody has to send screenshots.

Cost: 4 searches x 100 quota units + 1 unit for the view counts, about 4% of the daily YouTube quota.
Never stops anything: no token, no network, no answer -> no trends that day.
"""
import datetime
import json
import os
import re

import requests

API = "https://www.googleapis.com/youtube/v3"
FILE = "yt_trends.json"
FRESH_DAYS = 4
QUERY_POOL = [("business story", "US"), ("why the company failed", "US"), ("brand history", "GB"),
              ("business success story", "US"), ("rise and fall of a company", "GB"), ("millionaire story", "US"),
              ("entrepreneur story", "GB"), ("business documentary", "US"), ("company history", "GB"),
              ("biggest business mistake", "US"), ("how this brand became famous", "US"), ("business story", "GB")]
PER_DAY = 4
QUERIES = QUERY_POOL[:PER_DAY]  # kept for old callers


def queries_for(today):
    """PER_DAY searches from the pool, a different set each day (the whole pool every few days)."""
    n = len(QUERY_POOL)
    start = (today.toordinal() * PER_DAY) % n
    return [QUERY_POOL[(start + k) % n] for k in range(PER_DAY)]
COMMON = {"apple", "amazon", "target", "shell", "gap", "meta", "visa", "dove", "subway", "mars", "puma",
          "chase", "delta", "ford", "x / twitter", "universal"}


def brand_names():
    import trends
    return sorted(set(trends.BRANDS.values()), key=len, reverse=True)


def brands_in(title, names=None):
    """Famous brands named in a title. Everyday words (Apple, Target...) count only when capitalised."""
    out = []
    for b in names or brand_names():
        flags = 0 if b.lower() in COMMON else re.I
        pat = r"(?<![\w-])" + re.escape(b.split(" / ")[0]) + r"(?:['’]s)?(?![\w-])"
        if re.search(pat, title, flags) and b not in out:
            out.append(b)
    return out


_EN = re.compile(r"\b(the|and|how|why|what|of|in|is|was|that|this|with|from|her|his|who|for|to|a|an)\b", re.I)


def is_english(title):
    """The API's 'English' filter lets Tamil, Hindi and Russian titles through; the scout must not read those."""
    letters = [c for c in title if c.isalpha()]
    return bool(letters) and sum(c.isascii() for c in letters) >= 0.95 * len(letters) and len(_EN.findall(title)) >= 2


def search(tok, q, region, since, get=requests.get):
    r = get(f"{API}/search", headers={"Authorization": f"Bearer {tok}"}, timeout=30, params={
        "part": "snippet", "q": q, "type": "video", "order": "viewCount", "publishedAfter": since,
        "regionCode": region, "relevanceLanguage": "en", "maxResults": 25, "safeSearch": "strict"})
    r.raise_for_status()
    return [(i["id"]["videoId"], i["snippet"]["title"]) for i in r.json().get("items", [])
            if i.get("id", {}).get("videoId")]


def views(tok, ids, get=requests.get):
    out = {}
    for k in range(0, len(ids), 50):
        r = get(f"{API}/videos", headers={"Authorization": f"Bearer {tok}"}, timeout=30,
                params={"part": "statistics", "id": ",".join(ids[k:k + 50])})
        if r.ok:
            for it in r.json().get("items", []):
                out[it["id"]] = int(it.get("statistics", {}).get("viewCount") or 0)
    return out


def update(tok, today=None, get=requests.get, path=None):
    path = path or FILE
    today = today or datetime.datetime.now(datetime.timezone.utc)
    since = (today - datetime.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    found = {}
    for q, region in queries_for(today.date()):
        try:
            for vid, title in search(tok, q, region, since, get):
                found.setdefault(vid, title)
        except Exception as e:  # noqa: BLE001
            print(f"trend search '{q}' skipped:", str(e)[:80])
    if not found:
        return None
    seen = views(tok, list(found), get)
    names = brand_names()
    score, titles = {}, []
    for vid, title in found.items():
        v = seen.get(vid, 0)
        title = re.sub(r"&#39;|&quot;|&amp;", lambda m: {"&#39;": "'", "&quot;": '"', "&amp;": "&"}[m.group()], title)
        for b in brands_in(title, names):
            score[b] = score.get(b, 0) + v
        if v >= 20000 and is_english(title):
            titles.append((v, title[:110]))
    top = sorted(score.items(), key=lambda x: -x[1])[:8]
    data = {"date": str(today.date()), "brands": [[b, v] for b, v in top if v >= 20000],
            "titles": [t for _, t in sorted(titles, reverse=True)[:15]]}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1, ensure_ascii=False)
    return data


def load(today=None, path=None):
    """Today's trend data, or {} when it is missing or older than FRESH_DAYS."""
    path = path or FILE
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        day = datetime.date.fromisoformat(data["date"])
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    if ((today or datetime.date.today()) - day).days > FRESH_DAYS:
        return {}
    return data


def trending_brands(today=None, path=None):
    return [b for b, _ in load(today, path).get("brands", [])]


def hint(used_brands=(), today=None, path=None):
    data = load(today, path)
    used = {u.lower() for u in used_brands}
    brands = [b for b, _ in data.get("brands", []) if b.lower() not in used]
    if not brands:
        return ""
    return ("WATCHED IN BUSINESS-STORY VIDEOS ON YOUTUBE THIS WEEK: " + ", ".join(brands[:5]) + ". One candidate "
            "may be about one of these brands, but it must be a DIFFERENT true story from these trending videos "
            "(never copy them): " + " | ".join(data.get("titles", [])[:8]) + "\n")


def main():
    import rescue  # the same YouTube connection the daily rescue uses
    cid, secret = os.environ.get("YT_CLIENT_ID"), os.environ.get("YT_CLIENT_SECRET")
    if not (cid and secret):
        print("not connected to YouTube - no trend watch")
        return 0
    refresh = rescue.load_token(secret)
    if not refresh:
        print("no YouTube token - no trend watch")
        return 0
    data = update(rescue.access_token(cid, secret, refresh))
    if data:
        print("YouTube trends:", ", ".join(f"{b} ({v:,} views)" for b, v in data["brands"]) or "no famous brand")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except BaseException as e:  # noqa: BLE001  (trends are a bonus: never a failed health check)
        print("trend watch skipped:", repr(e)[:160])
        raise SystemExit(0)
