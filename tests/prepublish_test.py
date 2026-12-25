"""The publishing gate: nonsense on covers, broken titles, plates too small to read. Every case here really happened or nearly did."""
import json
import os
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.modules.setdefault("edge_tts", types.ModuleType("edge_tts"))
from PIL import Image  # noqa: E402
import covers  # noqa: E402
import library  # noqa: E402
import prepublish as P  # noqa: E402
import safe  # noqa: E402
import upload  # noqa: E402
import variety  # noqa: E402

FAILS = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -> {str(info)[:900]}"))
    if not cond:
        FAILS.append(name)


bad = ["$12 BILLION MILLION DOLLAR DAY", "$5M MILLION", "$12 BILLION DOLLARS", "5% PERCENT", "HE SAID NO TO", "NO NO NO", "FURBY FURBIES SOLD", "THE MILLION DOLLAR", "$ BILLION", "SOLD FOR"]
good = ["$35 TOY SOLD FOR $300", "LAMBORGHINI MADE TRACTORS", "SOLD FOR $1", "$1 BILLION FOR 1 MILLION USERS", "REJECTED 12 TIMES", "BANNED BY THE NSA", "50 MILLION DOLLARS LOST", "2 MILLION SOLD IN 1 DAY", "THEY SAID NO TO GOOGLE", "A HUNDRED MILLION FANS"]
for t in bad:
    check(f"refused: {t}", P.wording(t))
for t in good:
    check(f"allowed: {t}", not P.wording(t), P.wording(t))
check("a misspelt word is found", P.wording("MONTGOMREY SHIPPNIG LEST", P.vocabulary("Montgomery Ward shipping list")) and not P.wording("MONTGOMERY SHIPPING LIST", P.vocabulary("Montgomery Ward shipping list")))
own = [(os.path.basename(p), c, P.wording(" ".join(c), P.vocabulary(open(p, encoding="utf-8").read()))) for kind in ("short", "long") for p in library.files(kind) for c in library.load(p)["covers"]]
check("every cover of our own library passes", not [x for x in own if x[2]], [x for x in own if x[2]][:4])

check("hashtags leave the title", P.clean_title("The $12\u202fBillion Mystery Behind Spotify\u2019s Rise #business #brandstory #bus...") == "The $12 Billion Mystery Behind Spotify\u2019s Rise")
check("one s is enough", P.clean_title("Inside De Beers's Vaults") == "Inside De Beers' Vaults" and P.clean_title("McDonald's Lost") == "McDonald's Lost" and P.clean_title("Apple's Boss's Plan") == "Apple's Boss' Plan")
check("a number sign that means something stays", P.clean_title("How He Became #1 in Sales") == "How He Became #1 in Sales")
long_ = "How a Tiny Family Bakery in a Village Nobody Knew Became the Biggest Supplier of the Whole Country and Then Lost Everything"
check("a long title ends with a whole word", len(P.clean_title(long_, 95)) <= 95 and P.clean_title(long_, 95).split()[-1] in long_.split() and P.clean_title(long_, 95).split()[-1].upper() not in P.LOOSE, P.clean_title(long_, 95))
check("a broken title is seen", P.title_problems("How Nokia Ruled the World of...") and P.title_problems("Nike #shoes") and not P.title_problems("How BlackBerry Went From 43 Percent of America to Less Than 1"))
check("the uploader never sends a hashtag title", "#" not in upload.clean_title("Nokia Lost the Crown #business #brandstory"))

for name, want in (("The Coca-Cola Company", "COCA-COLA"), ("International Business Machines", ""), ("Montgomery Ward & Co", "MONTGOMERY WARD"), ("KFC", "KFC")):
    check(f"plate of {name}", P.plate(name) == want, P.plate(name))
os.chdir(tempfile.mkdtemp())
os.makedirs("output")
still, tall = Image.effect_noise((1920, 1080), 60).convert("RGB"), Image.effect_noise((1080, 1920), 60).convert("RGB")
for side in ("left", "right"):
    covers.draw_still("output/thumbnail_a.jpg", still, "REJECTED", "12 TIMES", "Harry Potter", covers.PALETTES[0], side=side)
    rep = json.load(open("output/cover_report.json"))["thumbnail_a.jpg"]
    check(f"words on the {side}: big plate, inside the picture", not P.cover_problems(rep) and rep["plate_px"] >= P.MIN_PLATE[False] and rep["name"] == "HARRY POTTER", rep)
covers.draw_still("output/thumbnail_short.jpg", tall, "SOLD FOR", "$1", "The Elf on the Shelf", covers.PALETTES[1])
rep = json.load(open("output/cover_report.json"))["thumbnail_short.jpg"]
check("the upright cover too", not P.cover_problems(rep) and rep["plate_px"] >= P.MIN_PLATE[True], rep)
for n in ("Montgomery Ward", "McDonald's", "Lamborghini", "Tyco", "Blockbuster Video"):
    covers.draw_still("output/x.jpg", still, "NOBODY", "WANTED IT", n, covers.PALETTES[2])
    r = json.load(open("output/cover_report.json"))["x.jpg"]
    check(f"plate {n}: readable or not there", r["name"] == "" or r["plate_px"] >= P.MIN_PLATE[False], r)
os.remove("output/x.jpg")
os.remove("output/thumbnail_short.jpg")


def meta(**kw):
    d = {"kind": "long", "title": "How Spotify Pays Artists", "covers": [["$12 BILLION", "MILLION DOLLAR DAY"], ["PAID", "PER SONG"]], "name": "Spotify", "description": "Spotify pays less than a cent for a song. This is why.\n\n#a #b #c #d", "alt_titles": [],
         "thumbnail": "thumbnail_a.jpg", "video": "long.mp4", "localizations": {"de": {"title": "Wie Spotify zahlt #biz", "description": "x"}}}
    d.update(kw)
    json.dump(d, open("output/meta.json", "w"))


painted = []


def repaint(file, words):
    painted.append(words)
    covers.draw_still("output/" + file, still, words[0], words[1], "Spotify", covers.PALETTES[0])
    return json.load(open("output/cover_report.json"))[file]


meta(title="The $12 Billion Mystery #business #bus...")
covers.draw_still("output/thumbnail_a.jpg", still, "$12 BILLION", "MILLION DOLLAR DAY", "Spotify", covers.PALETTES[0])
did, stop = P.gate("long", repaint=repaint)
m = json.load(open("output/meta.json"))
check("the nonsense cover is painted again with other words, the title is cleaned", not stop and painted == [("PAID", "PER SONG")] and m["title"] == "The $12 Billion Mystery" and "#" not in m["localizations"]["de"]["title"] and m["description"].count("#") == 3
      and not m.get("hold"), (did, stop, painted))
did, stop = P.gate("long", repaint=repaint)
check("a clean video passes without repairs", not stop and not did, (did, stop))
painted.clear()
meta(covers=[["$12 BILLION", "MILLION DOLLAR DAY"]])
covers.draw_still("output/thumbnail_a.jpg", still, "$12 BILLION", "MILLION DOLLAR DAY", "Spotify", covers.PALETTES[0])
did, stop = P.gate("long", repaint=repaint)
check("without other words the honest ones stand there", not stop and painted == [("SPOTIFY", "THE TRUE STORY")], (did, stop, painted))
covers.draw_still("output/thumbnail_a.jpg", still, "$12 BILLION", "MILLION DOLLAR DAY", "Spotify", covers.PALETTES[0])
did, stop = P.gate("long", repaint=lambda f, w: None)
check("a cover nobody can repair blocks the video", stop and any("yayın kapısı" in h for h in json.load(open("output/meta.json"))["hold"]), (did, stop))
meta(title="Why Nokia Lost the...", alt_titles=["How Nokia Lost the Crown"])
covers.draw_still("output/thumbnail_a.jpg", still, "PAID", "PER SONG", "Spotify", covers.PALETTES[0])
did, stop = P.gate("long", repaint=repaint)
check("a broken title is replaced by a checked one", not stop and json.load(open("output/meta.json"))["title"] == "How Nokia Lost the Crown", (did, stop))

meta(title="Why Nokia Lost the...", name="Nokia", description="Nokia made $5 billion million dollars. It lost.\nMore.")
did, stop = P.gate("long", repaint=repaint)
m = json.load(open("output/meta.json"))
check("without a good title a plain true one stands there, the video is not held", not stop and m["title"] == "The True Story of Nokia" and m["description"] == "It lost.\nMore." and not m.get("hold"), (did, stop, m["description"]))

items = [{"kind": "long", "style": {"cover": [c], "face": f}} for c, f in (("face", "shocked"), ("giant", "amazed"), ("duel", "angry"))]
check("the cover that rested longest comes next", variety.pick(["face", "giant", "duel"], "cover", "long", items=items) == "face" and variety.pick(["face", "giant", "duel", "hold"], "cover", "long", items=items) == "hold")
same = {"cover": ["x"], "face": "shocked", "opening": "loop", "place": "office", "palette": "#111111"}
check("a copy of an earlier video is noticed", variety.report(same, "long", [{"kind": "long", "style": dict(same)}, {"kind": "long", "style": dict(same)}]) and not variety.report(dict(same, face="sad", place="store"), "long", [{"kind": "long", "style": dict(same)}, {}]))

os.environ["TEST_API_KEY"] = "abcdefgh12345678"
check("secrets leave a text", safe.scrub("https://x.y/z?key=abcdefgh12345678&a=1 Bearer aaaaaaaaaaaaaaaaaaaaaaaa ntfy.sh/my-topic-1") == "https://x.y/z?key=***&a=1 Bearer *** ntfy.sh/***", safe.scrub("https://x.y/z?key=abcdefgh12345678&a=1 Bearer aaaaaaaaaaaaaaaaaaaaaaaa ntfy.sh/my-topic-1"))
print(json.dumps({"failed": FAILS}))
sys.exit(1 if FAILS else 0)
