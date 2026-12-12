"""Yorum Masası (comment desk): reads the comments under the channel's newest videos once a day.

Read-only: it never posts, replies or deletes. What it does with the comments:
  * viewer requests: brands the viewers name ("do Nokia next!") go to the story scout as a hint, so the
    channel makes what its audience asks for (the scout still checks that the story is true and strong);
  * the weekly report gets the number of comments, the best-liked one and the requests;
  * spam (links, 'check my channel', crypto) is ignored.

Saved in viewer_requests.json (no author names are stored).
"""
import datetime
import json
import os
import re

import requests

API = "https://www.googleapis.com/youtube/v3"
FILE = "viewer_requests.json"
KEEP_DAYS = 30
SPAM = re.compile(r"https?://|www\.|check (out )?my (channel|video)|sub(scribe)? to me|crypto|whatsapp me|"
                  r"telegram|\+\d{6,}", re.I)
# brand names that are also everyday words: they count only when written with a capital letter
COMMON_WORDS = {"apple", "amazon", "target", "shell", "gap", "meta", "visa", "dove", "subway", "corona", "x",
                "oracle", "square", "zoom", "slack", "uber", "ford", "nike", "chase", "sprint", "delta", "orange",
                "jaguar", "puma", "mars"}
ASK = re.compile(r"\b(do|make|cover|next|please|pls|plz|video (on|about)|story (of|on|about)|what about)\b", re.I)


def fetch(tok, video_ids, per_video=30, get=requests.get):
    """Top comments of each video: [{video, text, likes, replies}]. Videos with comments off are skipped."""
    out = []
    for vid in video_ids:
        try:
            r = get(f"{API}/commentThreads", params={"part": "snippet", "videoId": vid, "maxResults": per_video,
                                                     "order": "relevance", "textFormat": "plainText"},
                    headers={"Authorization": f"Bearer {tok}"}, timeout=30)
            if r.status_code != 200:
                continue
            for it in r.json().get("items") or []:
                sn = it.get("snippet") or {}
                top = ((sn.get("topLevelComment") or {}).get("snippet")) or {}
                text = str(top.get("textDisplay") or top.get("textOriginal") or "").strip()
                if text:
                    out.append({"video": vid, "text": text[:400], "likes": int(top.get("likeCount") or 0),
                                "replies": int(sn.get("totalReplyCount") or 0)})
        except Exception as e:  # noqa: BLE001  (comments are a bonus)
            print("comments skipped for", vid, str(e)[:80])
    return out


def _brand_names():
    import trends  # noqa: PLC0415
    names = {n for v in trends.BRANDS.values() for n in v.split(" / ")}
    return sorted({n for n in names if len(n) >= 3}, key=len, reverse=True)


def requests_in(comments, names=None):
    """{brand: score}: a brand named in a comment that asks for a video counts 2, a plain mention 1;
    liked comments count more. Spam never counts."""
    names = names or _brand_names()
    score = {}
    for c in comments:
        text = c.get("text", "")
        if SPAM.search(text):
            continue
        asks = bool(ASK.search(text))
        for n in names:
            flags = 0 if n.lower() in COMMON_WORDS else re.I  # 'target audience' is not Target the store
            if re.search(r"(?<![A-Za-z])" + re.escape(n) + r"(?![A-Za-z])", text, flags):
                score[n] = score.get(n, 0) + (2 if asks else 1) * (1 + min(c.get("likes", 0), 50) / 10)
                text = re.sub(re.escape(n), " ", text, flags=re.I)  # 'Coca-Cola' never also counts as 'Cola'
    return {k: round(v, 1) for k, v in sorted(score.items(), key=lambda kv: -kv[1])}


def load(path=FILE):
    try:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def update(tok, video_ids, today=None, path=FILE, get=requests.get):
    """Daily: fetch, score and save. Keeps a 30-day window of requests. Returns the saved dict."""
    today = today or datetime.date.today()
    comments = [c for c in fetch(tok, video_ids, get=get) if not SPAM.search(c["text"])]
    d = load(path)
    days = {k: v for k, v in (d.get("days") or {}).items()
            if k >= str(today - datetime.timedelta(days=KEEP_DAYS))}
    days[str(today)] = requests_in(comments)
    total = {}
    for v in days.values():
        for b, s in v.items():
            total[b] = max(total.get(b, 0), s)  # the same comment is read again every day: no double count
    best = max(comments, key=lambda c: c["likes"], default=None)
    d = {"updated": str(today), "comments": len(comments), "days": days,
         "requests": dict(sorted(total.items(), key=lambda kv: -kv[1])[:10]),
         "best": {"text": best["text"][:200], "likes": best["likes"], "video": best["video"]} if best else None}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=1)
    print(f"comments read: {len(comments)}, viewer requests: {list(d['requests'])[:5]}")
    return d


def hint(used_brands=(), path=FILE):
    """One line for the story scout, or '' when viewers asked for nothing new."""
    used = {u.lower() for u in used_brands}
    req = [b for b, s in (load(path).get("requests") or {}).items() if b.lower() not in used and s >= 2]
    if not req:
        return ""
    return ("VIEWERS ASKED FOR (from the channel's comments): " + ", ".join(req[:3]) + ". One candidate may be "
            "about one of them, only if it has a strong, well-documented true story.\n")


def report_lines(path=FILE):
    d = load(path)
    if not d:
        return []
    lines = [f"Yorumlar: {d.get('comments', 0)} (son videolar)"]
    if d.get("best"):
        lines.append(f"En beğenilen yorum ({d['best']['likes']} beğeni): \"{d['best']['text'][:90]}\"")
    if d.get("requests"):
        lines.append("İzleyicilerin istediği markalar: " + ", ".join(list(d["requests"])[:5]))
    return lines


if __name__ == "__main__":
    print(json.dumps(load(), ensure_ascii=False, indent=1)[:2000] if os.path.exists(FILE) else "no comments yet")
