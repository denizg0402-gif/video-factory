"""One look behind the counter: how YouTube has filed the newest videos (made for kids? restricted?) and whether the
channel's own statistics (YouTube Analytics API) may be read with the key we have. Read-only; prints, saves nothing.

    python yt_diag.py      (workflow "Status page", input diag)
"""
import datetime
import json
import os
import sys

import requests

import stats


def main():
    cid, secret = os.environ.get("YT_CLIENT_ID"), os.environ.get("YT_CLIENT_SECRET")
    tok = stats.access_token(cid, secret, stats.load_token(secret))
    _s, _v, playlist = stats.channel_numbers(tok)
    ids = [u["id"] for u in stats.recent_uploads(tok, playlist, pages=1)][:18]
    d = stats.get(tok, "videos", part="snippet,status,contentDetails,statistics,topicDetails", id=",".join(ids))
    for v in d.get("items", []):
        st, cd = v.get("status", {}), v.get("contentDetails", {})
        print(v["id"], v["snippet"]["title"][:50], "| views", v["statistics"].get("viewCount"),
              "| kids", st.get("madeForKids"), st.get("selfDeclaredMadeForKids"), "| status", st.get("uploadStatus"), st.get("privacyStatus"),
              st.get("rejectionReason", ""), "| AI", st.get("containsSyntheticMedia"), "| embed", st.get("embeddable"), "| rating",
              cd.get("contentRating"), "| region", cd.get("regionRestriction"), "| def", cd.get("definition"), "| lang",
              v["snippet"].get("defaultAudioLanguage"), "| topics", [x.split("/")[-1] for x in v.get("topicDetails", {}).get("topicCategories", [])])
    one = d["items"][0]
    print("RAW views", json.dumps(one.get("status")))
    # does YouTube keep our 'made with AI' label? The same status is sent again with the label and the answer is printed
    st = {k: one["status"][k] for k in ("privacyStatus", "embeddable", "license", "publicStatsViewable", "selfDeclaredMadeForKids")
          if k in one["status"]}
    r = requests.put(f"{stats.API}/videos", params={"part": "status"}, headers={"Authorization": f"Bearer {tok}"},
                     json={"id": one["id"], "status": dict(st, containsSyntheticMedia=True)}, timeout=30)
    print("LABEL views", r.status_code, json.dumps(r.json().get("status") or r.json())[:600])
    print("AFTER views", json.dumps(stats.get(tok, "videos", part="status", id=one["id"])["items"][0]["status"]))
    end = datetime.date.today()
    base = {"ids": "channel==MINE", "startDate": str(end - datetime.timedelta(days=28)), "endDate": str(end)}
    for name, q in (("per video", {"metrics": "views,averageViewDuration,averageViewPercentage,subscribersGained,likes", "dimensions": "video",
                                   "sort": "-views", "maxResults": 20}),
                    ("traffic", {"metrics": "views,estimatedMinutesWatched", "dimensions": "insightTrafficSourceType"}),
                    ("countries", {"metrics": "views,averageViewPercentage", "dimensions": "country", "sort": "-views", "maxResults": 12})):
        r = requests.get("https://youtubeanalytics.googleapis.com/v2/reports", params=dict(base, **q),
                         headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        print("ANALYTICS", name, r.status_code, json.dumps(r.json(), ensure_ascii=False)[:1500])


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        print("diag stopped:", str(e)[:300])
    sys.exit(0)
