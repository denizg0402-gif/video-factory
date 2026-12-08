"""One-time YouTube connection, made for a tablet: no copying of tokens.

Run the GitHub workflow "YouTube connect". A notification arrives with a short code: open
google.com/device, type the code, pick the channel's Google account, allow. Done - the token is saved
encrypted in yt_token.enc and the daily runs upload by themselves.

Needs the secrets YT_CLIENT_ID and YT_CLIENT_SECRET from an OAuth client of type
"TVs and Limited Input devices" (Google Cloud > Google Auth Platform > Clients).
"""
import os
import sys
import time

import requests

import upload

SCOPE = "https://www.googleapis.com/auth/youtube"  # upload + playlists (the device flow allows this scope)


def notify(title, msg, click=None):
    topic = os.environ.get("NTFY_TOPIC")
    print(title, "-", msg)
    if not topic:
        return
    h = {"Title": title, "Tags": "key", "Priority": "high"}
    if click:
        h["Click"] = click
    try:
        requests.post(f"https://ntfy.sh/{topic}", data=msg.encode("utf-8"), headers=h, timeout=20)
    except Exception as e:  # noqa: BLE001
        print("notify failed:", e)


def main():
    cid, secret = os.environ.get("YT_CLIENT_ID"), os.environ.get("YT_CLIENT_SECRET")
    if not (cid and secret):
        notify("YouTube connect: secrets missing", "Add YT_CLIENT_ID and YT_CLIENT_SECRET in GitHub secrets.")
        sys.exit(1)
    r = requests.post("https://oauth2.googleapis.com/device/code", data={"client_id": cid, "scope": SCOPE},
                      timeout=30)
    if not r.ok:
        notify("YouTube connect failed", f"Google said: {r.text[:200]}. The client must be type 'TVs and "
                                         "Limited Input devices'.")
        sys.exit(1)
    d = r.json()
    code, url = d["user_code"], d.get("verification_url", "https://www.google.com/device")
    interval, deadline = int(d.get("interval", 5)), time.time() + int(d.get("expires_in", 1800))
    notify(f"YouTube code: {code}", f"Open {url} , type {code} , choose the channel account, then Allow. "
                                    "If Google warns 'not verified': Advanced > Go to (unsafe) > Continue.", url)
    while time.time() < deadline:
        time.sleep(interval)
        t = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
            "client_id": cid, "client_secret": secret, "device_code": d["device_code"],
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
        j = t.json()
        if t.ok and j.get("refresh_token"):
            upload.save_token(j["refresh_token"], secret)
            upload.save_state({})
            ch = requests.get(f"{upload.API}/channels", params={"part": "snippet", "mine": "true"},
                              headers={"Authorization": f"Bearer {j['access_token']}"}, timeout=30).json()
            name = ((ch.get("items") or [{}])[0].get("snippet") or {}).get("title", "?")
            notify("YouTube connected", f"Channel: {name}. Daily videos will now be uploaded automatically.")
            return
        err = j.get("error")
        if err == "slow_down":
            interval += 5
        elif err not in ("authorization_pending",):
            notify("YouTube connect failed", f"{err}: {j.get('error_description', '')}")
            sys.exit(1)
    notify("YouTube connect: code expired", "Run the workflow again and enter the code within 30 minutes.")
    sys.exit(1)


if __name__ == "__main__":
    main()
