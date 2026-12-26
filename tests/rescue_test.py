"""Second chance for slow videos, with a fake YouTube (no network). Run: python tests/rescue_test.py"""
import datetime
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rescue  # noqa: E402
import upload  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


class R:
    def __init__(self, data, code=200):
        self._d, self.status_code = data, code

    def json(self):
        return self._d

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


VIDEOS = {
    "slow": {"privacy": "public", "views": 12, "title": "Old Title"},
    "fine": {"privacy": "public", "views": 900, "title": "Good"},
    "held": {"privacy": "unlisted", "views": 0, "title": "Held"},
}
puts, thumbs = [], []


def fake_call(method, url, **kw):
    if method == "GET":
        v = VIDEOS.get(kw["params"]["id"])
        if not v:
            return R({"items": []})
        return R({"items": [{"snippet": {"title": v["title"], "description": "d", "tags": ["a"], "categoryId": "27",
                                         "defaultLanguage": "en"},
                             "status": {"privacyStatus": v["privacy"]}, "statistics": {"viewCount": str(v["views"])}}]})
    puts.append(kw["json"])
    return R({})


rescue._call = fake_call
COVER = {"says": "ok"}
upload.set_thumbnail = lambda tok, vid, path: thumbs.append((vid, path)) or COVER["says"]
os.chdir(tempfile.mkdtemp())
os.makedirs("rescue")
open("rescue/slow.jpg", "wb").write(b"jpg")
d = lambda n: str(datetime.date(2026, 12, 20) - datetime.timedelta(days=n))  # noqa: E731
st = {"rescue": [
    {"id": "slow", "kind": "long", "date": d(2), "alt_titles": ["Old Title", "Better Title"], "thumb": "rescue/slow.jpg"},
    {"id": "fine", "kind": "long", "date": d(3), "alt_titles": ["X"], "thumb": ""},
    {"id": "held", "kind": "short", "date": d(3), "alt_titles": ["Y"], "thumb": ""},
    {"id": "young", "kind": "short", "date": d(1), "alt_titles": ["Z"], "thumb": ""},
    {"id": "gone", "kind": "short", "date": d(2), "alt_titles": ["Z"], "thumb": ""},
    {"id": "ancient", "kind": "long", "date": d(9), "alt_titles": ["Z"], "thumb": ""},
]}
lines = rescue.rescue("tok", st, datetime.date(2026, 12, 20))
e = {x["id"]: x for x in st["rescue"]}
check("slow video: new title (not the same as the old one) and thumbnail B",
      puts and puts[0]["snippet"]["title"] == "Better Title" and thumbs == [("slow", "rescue/slow.jpg")])
check("the rest of the snippet is sent back unchanged", puts[0]["snippet"]["categoryId"] == "27"
      and puts[0]["snippet"]["description"] == "d")
check("one Turkish line about it", len(lines) == 1 and "Better Title" in lines[0])
check("a video that is doing fine is left alone", e["fine"]["done"].startswith("fine"))
check("held / unlisted and too young videos are not judged", "done" not in e["held"] and "done" not in e["young"])
check("deleted video and old video closed", e["gone"]["done"] == "video gone" and e["ancient"]["done"] == "too old")
check("backup thumbnail deleted after use", not os.path.exists("rescue/slow.jpg") and e["slow"]["thumb"] == "")
puts.clear()
check("never twice", rescue.rescue("tok", st, datetime.date(2026, 12, 21)) == [] and not puts)
# a run that died after the upload left the video unlisted for ever: the daily check makes it public once
now = datetime.datetime(2026, 12, 20, 12, 0, tzinfo=datetime.timezone.utc)
STUCK = {"privacyStatus": "unlisted", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True,
         "uploadStatus": "processed"}


def stuck_call(method, url, **kw):
    if method == "GET":
        return R({"items": [{"snippet": {"publishedAt": "2026-12-20T06:00:00Z"}, "status": dict(STUCK)}]})
    puts.append(kw["json"])
    return R({})


rescue._call = stuck_call
puts.clear()
s1 = {"last_video": "V1", "last_long": "OLD", "last_short": "OLD2", "last_result": "uploaded"}
msg = rescue.heal_stuck("tok", s1, now)
check("a video stuck as unlisted after a broken run goes public (AI label kept)",
      msg and puts and puts[-1]["status"]["privacyStatus"] == "public"
      and puts[-1]["status"]["containsSyntheticMedia"] is True and "uploadStatus" not in puts[-1]["status"])
puts.clear()
check("never twice", rescue.heal_stuck("tok", s1, now) is None and not puts)
check("a finished or held video is never touched",
      rescue.heal_stuck("tok", {"last_video": "V2", "last_short": "V2"}, now) is None
      and rescue.heal_stuck("tok", {"last_video": "V3", "last_result": "held"}, now) is None and not puts)
check("not while its own run may still be finishing", rescue.heal_stuck(
    "tok", {"last_video": "V4"}, datetime.datetime(2026, 12, 20, 7, 0, tzinfo=datetime.timezone.utc)) is None)

# the channel's own name in front of a title (22 Dec 2026)
def title_call(method, url, **kw):
    if method == "GET":
        return R({"items": [{"snippet": {"title": TITLES[kw["params"]["id"]], "description": "d", "tags": ["a"],
                                         "categoryId": "27", "publishedAt": "x"},
                             "localizations": {"de": {"title": TITLES[kw["params"]["id"]], "description": "x"}}}]})
    puts.append(kw["json"])
    return R({})


TITLES = {"A": "Boardroom Tales Why Netflix Chased the Elf in 2020", "B": "Why Nokia Fell"}
rescue._call = title_call
puts.clear()
got = rescue.heal_titles("tok", {"last_video": "A", "rescue": [{"id": "B"}, {"id": "A"}]})
check("channel name removed from the title and the translations, other videos untouched",
      len(got) == 1 and len(puts) == 1 and puts[0]["snippet"]["title"] == "Why Netflix Chased the Elf in 2020"
      and puts[0]["localizations"]["de"]["title"] == "Why Netflix Chased the Elf in 2020"
      and puts[0]["snippet"]["tags"] == ["a"] and "publishedAt" not in puts[0]["snippet"])

with open("fx.json", "w") as fh:
    json.dump({"B": {"title": "New Title", "localizations": {"de": {"title": "Neu", "description": "n"}}}}, fh)
puts.clear()
sf = {}
got = rescue.apply_fixes("tok", sf, "fx.json")
check("a hand-written correction is applied once", len(got) == 1 and puts[0]["snippet"]["title"] == "New Title"
      and puts[0]["localizations"]["de"]["title"] == "Neu" and rescue.apply_fixes("tok", sf, "fx.json") == [])

rescue.take_back = lambda tok, vid: "private, date: none"
_o, _s = [], {"rescue": [{"id": "B"}]}
rescue._fix_one("t", _s, "B", {"take_back": True}, _o)
check("a video can be taken back before its hour, nothing is deleted", _o == ["geri alındı (B): private, date: none"] and _s["rescue"][0]["done"] == "taken back", _o)

# a cover YouTube refuses today is kept and tried again (once it is taken, the copy is gone)
os.makedirs("rescue", exist_ok=True)
open("cov.jpg", "wb").write(b"jpg")
s, COVER["says"] = {}, "failed 503"
said = upload.put_cover("t", s, "vidX", "cov.jpg")
check("a refused cover is kept for later", said != "ok" and s["cover_todo"] == {"vidX": 1} and os.path.exists("rescue/again_vidX.jpg"))
check("it stays on the list while YouTube refuses", rescue.heal_covers("t", s) == [] and s["cover_todo"] == {"vidX": 2})
COVER["says"] = "ok"
check("it is put on at the next check", len(rescue.heal_covers("t", s)) == 1 and s["cover_todo"] == {} and not os.path.exists("rescue/again_vidX.jpg"))
s, COVER["says"] = {"cover_todo": {"vidY": 9}}, "failed 400"
open("rescue/again_vidY.jpg", "wb").write(b"jpg")
check("it is not tried for ever", rescue.heal_covers("t", s) == [] and s["cover_todo"] == {})
COVER["says"] = "ok"

sys.exit(1 if FAILS else 0)
