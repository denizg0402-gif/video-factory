"""Optional automatic YouTube upload (title, description, tags, thumbnail, scheduled publish time).

OFF by default. It only runs when the repository secret YT_AUTO_UPLOAD is 'on' and the OAuth secrets
YT_CLIENT_ID, YT_CLIENT_SECRET and YT_REFRESH_TOKEN exist.

IMPORTANT: YouTube locks every video uploaded through the API as PRIVATE (no appeal) unless the Google
Cloud project has passed YouTube's API compliance audit. Turn this on only after the audit is approved.
"""
import datetime
import json
import os
import sys

import requests

PUBLISH_HOUR_UTC = int(os.environ.get("YT_PUBLISH_HOUR_UTC", "15"))  # 15:00 UTC = 18:00 Turkey time


def access_token():
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
    r.raise_for_status()
    return r.json()["access_token"]


def publish_time():
    now = datetime.datetime.now(datetime.timezone.utc)
    t = now.replace(hour=PUBLISH_HOUR_UTC, minute=0, second=0, microsecond=0)
    if t - now < datetime.timedelta(hours=1):
        t += datetime.timedelta(days=1)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def main():
    if os.environ.get("YT_AUTO_UPLOAD", "").lower() != "on":
        print("Auto upload is off (set the YT_AUTO_UPLOAD secret to 'on' after the API audit).")
        return
    missing = [k for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN") if not os.environ.get(k)]
    if missing:
        print("Auto upload skipped, missing secrets:", ", ".join(missing))
        return
    meta = json.load(open("output/meta.json", encoding="utf-8"))
    video = os.path.join("output", meta["video"])
    tok = access_token()
    when = publish_time()
    body = {
        "snippet": {"title": meta["title"], "description": meta["description"], "tags": meta.get("tags", []),
                    "categoryId": "27"},  # Education
        "status": {"privacyStatus": "private", "publishAt": when, "selfDeclaredMadeForKids": False},
    }
    size = os.path.getsize(video)
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos",
                      params={"uploadType": "resumable", "part": "snippet,status"},
                      headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json",
                               "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
                      data=json.dumps(body), timeout=60)
    r.raise_for_status()
    url = r.headers["Location"]
    with open(video, "rb") as fh:
        up = requests.put(url, data=fh, headers={"Content-Type": "video/mp4", "Content-Length": str(size)},
                          timeout=3600)
    up.raise_for_status()
    vid = up.json()["id"]
    print(f"Uploaded: https://youtu.be/{vid} (scheduled for {when} UTC)")
    if meta.get("thumbnail"):
        with open(os.path.join("output", meta["thumbnail"]), "rb") as fh:
            t = requests.post("https://www.googleapis.com/upload/youtube/v3/thumbnails/set",
                              params={"videoId": vid}, data=fh,
                              headers={"Authorization": f"Bearer {tok}", "Content-Type": "image/jpeg"}, timeout=120)
        print("Thumbnail:", "ok" if t.ok else f"failed {t.status_code} {t.text[:150]}")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as fh:
            fh.write(f"youtube=https://youtu.be/{vid}\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001  (never fail the whole run because of the upload)
        print("Auto upload failed:", e)
        sys.exit(0)
