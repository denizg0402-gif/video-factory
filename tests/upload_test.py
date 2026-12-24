"""YouTube upload test against a FAKE YouTube (no network, no account). Runs in the self test so a code
change can never break the daily upload unnoticed.

    python tests/upload_test.py
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import upload  # noqa: E402


class Resp:
    def __init__(self, status=200, data=None, headers=None, text=None):
        self.status_code, self._data, self.headers = status, data or {}, headers or {}
        self.text = text if text is not None else json.dumps(self._data)
        self.ok = 200 <= status < 300
        self.content = self.text.encode()

    def json(self):
        return self._data

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError(f"HTTP {self.status_code}: {self.text[:80]}")


class FakeYouTube:
    """Answers like the YouTube Data API. `mode` picks the scenario."""

    def __init__(self, mode="ok"):
        self.mode, self.calls, self.deleted, self.put_fails, self.sched_fails = mode, [], [], 0, 0
        self.privacy, self.loc, self.statuses = "unlisted", None, []

    def request(self, method, url, **kw):
        if self.mode == "flaky" and method == "GET" and not getattr(self, "flaked", False):
            self.flaked = True
            raise upload.requests.ConnectionError("network hiccup")
        return getattr(self, method.lower())(url, **kw)

    def post(self, url, **kw):
        self.calls.append(("POST", url))
        sent = kw.get("json") or (json.loads(kw["data"]) if isinstance(kw.get("data"), str) else None)
        if isinstance(sent, dict) and "status" in sent and "/videos" in url:  # (not playlists)
            self.statuses.append(sent["status"])
        if "oauth2.googleapis.com/token" in url:
            if self.mode == "expired":
                return Resp(400, {"error": "invalid_grant"})
            return Resp(200, {"access_token": "AT"})
        if "upload/youtube/v3/videos" in url:
            if self.mode == "quota":
                return Resp(403, {"error": {"errors": [{"reason": "quotaExceeded"}]}},
                            text='{"error":"quotaExceeded quota"}')
            return Resp(200, headers={"Location": "https://upload.example/session"})
        if "thumbnails/set" in url:
            return Resp(200, {})
        if url.endswith("/playlists"):
            return Resp(200, {"id": "PL_NEW"})
        if url.endswith("/playlistItems"):
            return Resp(409 if self.mode == "pl409" else 200, {})
        return Resp(404, {})

    def put(self, url, **kw):
        self.calls.append(("PUT", url))
        if isinstance(kw.get("json"), dict) and "status" in kw["json"] and "/videos" in url:
            self.statuses.append(kw["json"]["status"])
        if "upload.example" in url:
            hdr = kw.get("headers", {})
            if hdr.get("Content-Range", "").startswith("bytes */"):  # progress question
                self.calls.append(("ASK", hdr["Content-Range"]))
                if self.mode == "lostanswer":
                    return Resp(200, {"id": "VID123"})
                return Resp(308, headers={"Range": "bytes=0-4"})
            if self.mode == "netdrop" and self.put_fails == 0:
                self.put_fails += 1
                raise upload.requests.ConnectionError("connection reset")
            if self.mode == "lostanswer" and self.put_fails == 0:
                self.put_fails += 1
                raise upload.requests.ReadTimeout("answer lost")
            if self.put_fails:
                self.resumed_from = hdr.get("Content-Range")
            return Resp(200, {"id": "VID123"})
        if url.endswith("/videos") and "paidProductPlacementDetails" in kw.get("json", {}):
            self.ppd = kw["json"]["paidProductPlacementDetails"]
            assert kw.get("params", {}).get("part") == "paidProductPlacementDetails"
            return Resp(400 if self.mode == "ppdfail" else 200, {})
        if url.endswith("/videos") and "localizations" in kw.get("json", {}):
            self.loc = kw["json"]["localizations"]
            return Resp(500 if self.mode == "locfail" else 200, {})
        if url.endswith("/videos"):  # schedule publish
            if self.mode == "schedfail_once" and self.sched_fails < 2:
                self.sched_fails += 1
                return Resp(500, {})
            if self.mode == "schedfail":
                return Resp(500, {})
            assert kw["json"]["status"]["privacyStatus"] == "private" and kw["json"]["status"]["publishAt"]
            return Resp(200, {})
        return Resp(404, {})

    def get(self, url, **kw):
        self.calls.append(("GET", url))
        if url.endswith("/videos"):
            if self.mode == "rejected":
                return Resp(200, {"items": [{"status": {"uploadStatus": "rejected", "rejectionReason": "duplicate"}}]})
            priv = "private" if self.mode == "locked" else self.privacy
            return Resp(200, {"items": [{"status": {"uploadStatus": "processed", "privacyStatus": priv},
                                         "processingDetails": {"processingStatus": "succeeded"}}]})
        if url.endswith("/playlists"):
            return Resp(200, {"items": []})
        if url.endswith("/channels"):
            if self.mode == "chanfail":
                return Resp(500, {})
            return Resp(200, {"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UU1"}}}]})
        if url.endswith("/playlistItems"):
            items = [{"snippet": {"publishedAt": "2020-01-01T10:00:00Z"}, "contentDetails": {"videoId": "OLD"}}]
            if self.mode == "already":
                items.insert(0, {"snippet": {"publishedAt": str(upload.today()) + "T05:01:00Z"},
                                 "contentDetails": {"videoId": "TODAY1"}})
            return Resp(200, {"items": items})
        return Resp(404, {})

    def delete(self, url, **kw):
        self.calls.append(("DELETE", url))
        self.deleted.append(kw.get("params", {}).get("id"))
        return Resp(204, {})


def run(mode, state=None, kind="short", loc=None, hold=None):
    tmp = tempfile.mkdtemp()
    os.chdir(tmp)
    os.makedirs("output")
    with open("output/meta.json", "w") as fh:
        json.dump({"kind": kind, "title": "Test Title For Upload", "description": "Desc.", "tags": ["a"],
                   "alt_titles": ["Test Title For Upload", "Backup Title Two"],
                   "thumbnail": "thumbnail_a.jpg" if kind == "long" else None, "localizations": loc or {}, "hold": hold or [],
                   "video": "short.mp4" if kind == "short" else "long.mp4"}, fh)
    with open(f"output/{'short' if kind == 'short' else 'long'}.mp4", "wb") as fh:
        fh.write(b"0" * 2048)
    if kind == "long":
        with open("output/thumbnail_a.jpg", "wb") as fh:
            fh.write(b"0" * 1024)
    upload.save_token("1//refresh", "SECRET")
    upload.save_state(state or {})
    fake = FakeYouTube(mode)
    for name in ("post", "put", "get", "delete", "request"):
        setattr(upload.requests, name, getattr(fake, name))
    upload.time.sleep = lambda s: None
    os.environ.update(YT_CLIENT_ID="CID", YT_CLIENT_SECRET="SECRET", GITHUB_OUTPUT=os.path.join(tmp, "gh_out"))
    msg = ""
    try:
        upload.main()
    except upload.Stop as e:
        msg = str(e)
    out = open(os.path.join(tmp, "gh_out")).read() if os.path.exists(os.path.join(tmp, "gh_out")) else ""
    return fake, upload.load_state(), msg, out


def check(cond, what):
    if not cond:
        raise SystemExit(f"UPLOAD TEST FAILED: {what}")
    print("ok -", what)


if __name__ == "__main__":
    os.environ.pop("YT_AUTO_UPLOAD", None)
    os.environ.pop("YT_REFRESH_TOKEN", None)
    today = str(upload.today())
    f, st, msg, out = run("ok")
    check("youtube=https://youtu.be/VID123" in out and st.get("last_short") == "VID123", "normal upload is scheduled")
    check(st.get("last_upload_date") == today and st.get("playlist_short") == "PL_NEW", "state + playlist saved")
    check(getattr(f, "ppd", None) == {"hasPaidProductPlacement": False},
          "declares 'no paid product placement' (YouTube stopped assuming it on 16 Nov 2026)")
    f, st, msg, out = run("pl409")
    check(st.get("playlist_short") == "PL_NEW" and "playlist skipped" not in out,
          "a 409 from the playlist (already there / busy) is checked, not reported as a failure")
    f, st, msg, out = run("ppdfail")
    check("youtube=https://youtu.be/VID123" in out, "a refused declaration never stops the upload")

    f, st, msg, out = run("ok", kind="long", state={"last_short": "S1", "playlist_long": "PL9", "last_long": "L0",
                                                     "last_long_title": "The Previous Story"})
    check("youtube=" in out and any("thumbnails/set" in u for _, u in f.calls), "long video with thumbnail")
    check(st.get("last_long") == "VID123" and st.get("last_long_title") == "Test Title For Upload",
          "the newest long video becomes the next one's 'watch next'")
    check(st["rescue"][-1]["id"] == "VID123" and st["rescue"][-1]["alt_titles"] == ["Backup Title Two"],
          "backup title kept for a second chance")
    body = upload.build_body({"kind": "long", "title": "T", "description": "D"}, "unlisted",
                             {"last_long": "L0", "last_long_title": "The Previous Story"})
    check("Watch next: The Previous Story\nhttps://youtu.be/L0" in body["snippet"]["description"],
          "long description points to the previous full story")

    f, st, msg, out = run("locked")
    check("locked" in msg and f.deleted == ["VID123"] and st.get("locked_until") > today, "locked upload deleted")
    check(st.get("last_upload_date") == "", "locked upload does not count as today's upload")

    f, st, msg, out = run("ok", state={"locked_until": "2999-01-01"})
    check("still locks" in msg and not any("upload/youtube" in u for _, u in f.calls), "waits while locked")

    f, st, msg, out = run("expired")
    check("YouTube connect" in msg, "expired connection explained")

    f, st, msg, out = run("quota")
    check("quota" in msg, "quota reached explained")

    f, st, msg, out = run("netdrop")
    check("youtube=https://youtu.be/VID123" in out, "upload resumes after a network drop")

    f, st, msg, out = run("ok", state={"last_upload_date": today, "last_video": "OLD"})
    check("already uploaded today" in msg and not any("upload/youtube" in u for _, u in f.calls),
          "never two uploads on the same day")

    f, st, msg, out = run("rejected")
    check("rejected" in msg and f.deleted == ["VID123"] and st.get("last_upload_date") == "", "rejected file")

    f, st, msg, out = run("schedfail_once")
    check("youtube=https://youtu.be/VID123" in out, "scheduling retried")

    f, st, msg, out = run("schedfail")
    check("do NOT upload it again" in msg and st.get("last_upload_date") == today, "late failure: no duplicate")

    f, st, msg, out = run("ok")
    check(len(f.statuses) >= 2 and all(s.get("containsSyntheticMedia") is True and s.get("selfDeclaredMadeForKids")
                                       is False for s in f.statuses),
          "AI label ('altered or synthetic: yes') and 'not made for kids' sent on upload AND kept when scheduling")
    f, st, msg, out = run("flaky")
    check("youtube=https://youtu.be/VID123" in out and "goes public" in out, "network hiccup while checking: retried")
    f, st, msg, out = run("netdrop")
    check(getattr(f, "resumed_from", "") .startswith("bytes 5-"), "after a drop the upload continues from byte 5")
    f, st, msg, out = run("lostanswer")
    ups = [c for c in f.calls if c[0] == "POST" and "upload/youtube/v3/videos" in c[1]]
    check(len(ups) == 1 and "youtube=https://youtu.be/VID123" in out, "lost answer: no second copy uploaded")
    f, st, msg, out = run("ok", hold=["fact check weak"])
    sched = [c for c in f.calls if c[0] == "PUT" and c[1].endswith("/videos")]
    check("ON HOLD" in msg and st.get("last_result") == "held" and not any(
        c[0] == "POST" and "playlistItems" in c[1] for c in f.calls), "CEO hold: stays unlisted, no playlist, message explains")
    LOC = {"es": {"title": "El titulo", "description": "Desc es"}, "tr": {"title": "Başlık", "description": ""}}
    f, st, msg, out = run("ok", loc=LOC)
    check(f.loc == LOC and "youtube=" in out, "translated titles sent after scheduling")
    f, st, msg, out = run("locfail", loc=LOC)
    check("youtube=https://youtu.be/VID123" in out and not msg, "failed translations never break the upload")

    f, st, msg, out = run("already")
    check("already has a video from today" in msg and not any("upload/youtube" in c[1] for c in f.calls)
          and st.get("last_video") == "TODAY1", "lost state: a video already on the channel today blocks a second one")
    f, st, msg, out = run("chanfail")
    check("youtube=https://youtu.be/VID123" in out, "a failed channel check never blocks a normal day")

    long_desc = ("Story — “quotes” and dashes. " * 400)
    check(len(upload.clip_bytes(long_desc, 4900).encode("utf-8")) <= 4900, "description cut by bytes, not characters")
    check(upload.clean_title("  <b>Why</b>  Crocs   ") == "bWhy/b Crocs" and upload.clean_title("", "x") == "x",
          "titles cleaned (no < >, single spaces)")
    check(upload.clean_title("Nokia Lost the Crown #business #brandstory #bus...") == "Nokia Lost the Crown", "hashtags never reach a title")
    shelf = {"longs": [{"id": "N1", "title": "How Nintendo Accidentally Created the PlayStation", "name": "Nintendo", "tags": ["Nintendo history", "video games"]},
                       {"id": "F1", "title": "Why Stores Ran Out of Furbies in 1998", "name": "Furby", "tags": ["toys"]}]}
    s = {"kind": "short", "title": "Nintendo Sold Playing Cards First", "name": "Nintendo", "description": "D", "tags": ["Nintendo", "video games"]}
    check(upload.related_long(s, shelf)["id"] == "N1" and "youtu.be/N1" in upload.build_body(s, "unlisted", shelf)["snippet"]["description"]
          and upload.related_long({"title": "Why Japan Eats KFC", "tags": []}, shelf)["id"] == "F1" and upload.related_long(s, {}) is None,
          "a Short leads to the long video about the same thing, else to the newest one")
    with open("yt_state.json", "w", encoding="utf-8") as fh:
        fh.write('{"last_video": "X", ')
    check(upload.load_state() == {} and os.path.exists("yt_state.json.broken"), "a damaged memory file is kept and reported, never silently overwritten")
    os.remove("yt_state.json.broken")
    check(issubclass(upload.NotConnected, upload.Stop), "a lost connection has its own loud error")
    import datetime as _dt
    u = _dt.timezone.utc
    check(upload.publish_time(_dt.datetime(2026, 12, 17, 2, 10, tzinfo=u), "long") == "2026-12-17T19:00:00Z",
          "early run: a long video goes public at 19:00 UTC (2 pm New York, 7 pm London) the same day")
    check(upload.publish_time(_dt.datetime(2026, 12, 18, 2, 10, tzinfo=u), "short") == "2026-12-18T18:00:00Z",
          "a Short goes public at 18:00 UTC (1 pm New York, 6 pm London)")
    check(upload.publish_time(_dt.datetime(2026, 12, 17, 20, 7, 30, tzinfo=u)) == "2026-12-17T20:37:00Z",
          "late GitHub run: public 30 min later the same day, never on top of tomorrow's video")
    check(upload.publish_time(_dt.datetime(2026, 12, 20, 8, 0, tzinfo=u), "long") == "2026-12-20T15:00:00Z"
          and upload.publish_time(_dt.datetime(2026, 12, 20, 8, 0, tzinfo=u), "short") == "2026-12-20T18:00:00Z"
          and upload.publish_time(_dt.datetime(2026, 12, 21, 8, 0, tzinfo=u), "long") == "2026-12-21T19:00:00Z",
          "Sunday long videos go out at the Sunday-morning US peak (15:00 UTC), other days 19:00")

    os.environ["YT_AUTO_UPLOAD"] = "off"
    f, st, msg, out = run("ok")
    os.environ.pop("YT_AUTO_UPLOAD", None)
    check("switched off" in msg and not f.calls, "switch off works")
    print("UPLOAD TEST PASSED")
