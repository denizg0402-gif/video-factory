"""Comment desk: reads comments, ignores spam, finds the brands viewers ask for, feeds the scout and the report.
Run: python tests/comments_test.py"""
import datetime
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import comments  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


class R:
    def __init__(self, status, data):
        self.status_code, self._d = status, data

    def json(self):
        return self._d


def item(text, likes=0):
    return {"snippet": {"topLevelComment": {"snippet": {"textDisplay": text, "likeCount": likes}},
                        "totalReplyCount": 0}}


def fake_get(url, params=None, **kw):
    if params["videoId"] == "OFF":
        return R(403, {"error": "commentsDisabled"})
    return R(200, {"items": [item("Please do a video on Nokia next!", 12), item("Nokia story would be great"),
                             item("check my channel for Netflix videos www.spam.example"),
                             item("This was hilarious, the cereal part 😭", 40), item("Netflix one was better", 1)]})


got = comments.fetch("TOK", ["V1", "OFF"], get=fake_get)
check("comments read, video with comments off skipped", len(got) == 5 and all(c["video"] == "V1" for c in got))
req = comments.requests_in(got, names=["Nokia", "Netflix", "Apple"])
check("asked-for brand ranks first", list(req)[0] == "Nokia" and req["Nokia"] > req.get("Netflix", 0))
check("spam never counts", req.get("Netflix", 0) < 2)
check("only named brands", "Apple" not in req)
check("Coca-Cola is not also Cola", comments.requests_in([{"text": "do Coca-Cola", "likes": 0}],
                                                       names=["Coca-Cola", "Cola"]) == {"Coca-Cola": 2.0})

check("everyday word is not a brand", comments.requests_in([{"text": "great target audience", "likes": 0}],
                                                         names=["Target"]) == {})
tmp = os.path.join(tempfile.mkdtemp(), "vr.json")
d = comments.update("TOK", ["V1"], today=datetime.date(2026, 12, 20), path=tmp, get=fake_get)
check("saved with the best comment, no author names", d["best"]["likes"] == 40 and "author" not in json.dumps(d))
d2 = comments.update("TOK", ["V1"], today=datetime.date(2026, 12, 21), path=tmp, get=fake_get)
check("reading the same comments again does not double the count", d2["requests"] == d["requests"])
h = comments.hint([], path=tmp)
check("scout gets the request", "Nokia" in h and "true story" in h)
check("already-made brand is not asked again", "Nokia" not in comments.hint(["Nokia"], path=tmp))
check("weekly report lines", any("Nokia" in x for x in comments.report_lines(path=tmp)))
check("no file = no hint, no crash", comments.hint([], path="/nonexistent/x.json") == ""
      and comments.report_lines(path="/nonexistent/x.json") == [])
print(json.dumps({"failed": FAILS}))
sys.exit(1 if FAILS else 0)
