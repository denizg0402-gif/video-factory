"""Full-screen inserts (cutaway.py): the right moment, the right number, nothing invented, always drawable."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cutaway as c  # noqa: E402


def words(text, start=0.6):
    out, t = [], start
    for w in text.split():
        d = 0.12 + 0.045 * len(w)
        out.append((w, t, t + d))
        t += d + 0.03 + (0.3 if w[-1] in ".!?" else 0)
    return out, t + 0.5


def fresh(**kw):
    return dict(dict(clock=30.0, last=-99.0, year=1984, heroes={}, count=0, recent=[]), **kw)


def plan(text, pops=(), vertical=False, **kw):
    ws, sec = words(text)
    st = kw.pop("state", None) or fresh()
    return c.plan(ws, sec, pops, vertical=vertical, state=st, **kw), ws, sec, st


def item(text, **kw):
    cuts = plan(text, **kw)[0]
    return cuts[0][2] if cuts else None


# the number is the one that is said, with its own words
i = item("And that year the company made $19.9 billion in sales, a record.")
assert (i["show"], c.number_text(i, 1), i["label"]) == ("money", "$19.9 BILLION", "IN SALES"), i
i = item("It was sold for 360,000 dollars to the man who had dreamed.")
assert i["show"] == "money" and c.number_text(i, 1) == "$360,000", i
i = item("Suddenly it owned 43 percent of the American market.")
assert (i["show"], c.number_text(i, 1), i["label"]) == ("share", "43%", "OF THE AMERICAN MARKET"), i
i = item("In the end about 220,000 people did fly to New York.")
assert (i["show"], c.number_text(i, 1), i["label"], i["noun"]) == ("count", "220,000", "PEOPLE", "people"), i
i = item("They had lost $5.5 million before anybody noticed a thing.")
assert i["low"] and i["theme"] == "red" and i["label"] == "", i
i = item("Then it grew to 300 percent of the old size.")
assert i["show"] == "count" and c.number_text(i, 1) == "300%", i          # no ring can show 300 %
# a merged token of the voice service
cuts = c.plan([("The", .6, .7), ("company", .7, 1.2), ("paid", 1.2, 1.6), ("$10 billion", 1.6, 2.6), ("for", 2.6, 2.8), ("it", 2.8, 3.0),
               ("in", 3.0, 3.1), ("cash.", 3.1, 3.6)], 4.2, state=fresh())
assert cuts and c.number_text(cuts[0][2], 1) == "$10 BILLION", cuts
# no numbers that mean nothing alone, no dates as amounts
for dull in ("There were 3 friends in one garage that winter and they waited.", "It happened on August 11, 2008 at the big harbour of the town.",
             "The board opened at 9 am on the first morning of the week."):
    got = item(dull)
    assert got is None or got["show"] not in ("money", "count", "share"), (dull, got)

# years roll from the last year of the story, and only when they open a moment
i = item("The old town slept. In 1998 their two-way pager changed everything about business.")
assert (i["show"], i["value"], i["from"]) == ("year", 1998, 1984), i
cuts, _, _, st = plan("It was the best year since 1998 and everybody at the company knew it well.")
assert not any(x[2]["show"] == "year" for x in cuts) and st["year"] == 1998

# a short sentence fills the screen with exactly its words, at the moments they are spoken
cuts, ws, _, _ = plan("The scientist showed the strange glue to everybody in the building. Nobody wanted it. So he kept it.")
t0, t1, i = next(x for x in cuts if x[2]["show"] == "words")
assert [w for w, _ in i["words"]] in (["Nobody", "wanted", "it."], ["So", "he", "kept", "it."]), i
assert all(abs((t0 + x) - next(w[1] for w in ws if w[0] == tok and abs(w[1] - t0 - x) < .02)) < .02 for tok, x in i["words"])
assert not any(x[2]["show"] == "words" for x in plan("It was a long day for all of them. Tell us below.")[0])

st = fresh()
twice = "The scientist showed the strange glue to everybody in the building. Nobody wanted it. The end of the day came slowly for him."
assert "words" in {x[2]["show"] for x in plan(twice, state=st)[0]}
assert "words" not in {x[2]["show"] for x in plan(twice.replace("The end", "Then the end"), state=st)[0]}   # the same line is shown once

# distance, limits, forbidden zones
long_text = " ".join(["The company sold 9,000 stores in one summer and paid $5 billion for the rest of them."] * 12)
for v in (False, True):
    cuts, ws, sec, st = plan(long_text, vertical=v)
    assert 2 <= len(cuts) and all(b[0] - a[1] >= c.GAP["short" if v else "long"] - .01 for a, b in zip(cuts, cuts[1:])), cuts
    assert all(1.2 <= b - a <= 2.8 for a, b, _ in cuts) and st["last"] == 30.0 + cuts[-1][1] and st["clock"] == 30.0 + sec
    cuts = plan(long_text, vertical=v, start=3.4, end=20.0, avoid=[9.0])[0]
    assert all(a >= 3.4 and b <= 20.0 and not a - .9 < 9.0 < b for a, b, _ in cuts), cuts
first = c.plan(*words(long_text), state=fresh(clock=0.0))
assert first and first[0][0] >= c.FIRST["long"]          # the opening belongs to the character

# the same thing is shown big once; its small pop-up is replaced, not doubled
cuts, _, _, st = plan("And then somebody built a submarine for a soda company in the far north of the country.", pops=[(2.0, "submarine")])
assert cuts[0][2]["show"] == "hero" and cuts[0][2]["pop"] == (2.0, "submarine")
assert not plan("And then somebody built a submarine for a soda company in the far north of it.", pops=[(2.0, "submarine")],
                state=fresh(heroes={"submarine": 1}))[0]

# every kind can be drawn at any moment, in both formats, without the speaker too
import rig  # noqa: E402
shows = ["And that year the company made $19.9 billion in sales, a record.", "It owned about 43 percent of the American market.",
         "By then there were 9,000 stores in every corner.", "All of them fired 5,000 workers in one single day of May.",
         "They waited. In March 2001 the whole thing fell apart for good.", "He told everybody that the plan was ready to go. Nobody wanted it."]
for W, H in ((640, 360), (360, 640)):
    pup = rig.Puppet(rig.clean_look({}, 5), H, 3)
    done = set()
    for text in shows:
        for a, b, it in plan(text, vertical=H > W)[0]:
            done.add(it["show"])
            for q in (0.0, 0.1, 0.5, b - a - 0.01):
                for man in (pup, None):
                    im = c.frame(W, H, dict(it, peek=True), q, b - a, man, "happy", 1, clock=a + q)
                    assert im.size == (W, H) and im.mode == "RGB"
    for way in ("drop", "word", "stage", "parade"):
        for q in (0.0, 0.1, 0.3, 1.5):
            assert c.frame(W, H, {"show": "hero", "name": "camera", "said": "cameras", "way": way, "theme": "teal", "texture": "dots"}, q,
                           1.7).size == (W, H)
    assert done == {"money", "share", "count", "year", "words"}, done
    for q in (-0.9, -0.3, 0.0, 0.3, 0.9):
        c.wipe(im, q, (255, 200, 60))
cuts = [(2.0, 4.0, {"show": "hero", "theme": "teal"}), (8.0, 10.0, {"show": "year", "theme": "cream"})]
assert c.swipe_at(cuts, 2.0, 10.0)[0] == 0 and c.swipe_at(cuts, 4.05, 10.0) and not c.swipe_at(cuts, 9.99, 10.0) and not c.swipe_at(cuts, 6, 10)
assert ("swish" in {k for _, k in c.sounds(cuts, 10.0)}) and c.windows(cuts, "year") == [(8.0, 10.0)]

# the channel's name plate: only where the picture is free, never blocks anything
import badge  # noqa: E402
from PIL import Image  # noqa: E402
assert badge.slot(9.0, [(1.0, 3.0), (3.5, 5.6)]) == 5.75 and badge.slot(5.0, [(1, 3)]) is None and badge.slot(12, []) == 0.4
assert badge.slot(12, [], start=3.4) == 3.4 and badge.slot(12, [], start=3.4, end=6.0) is None
for size in ((640, 360), (360, 640)):
    plain = Image.new("RGB", size, (90, 120, 90))
    assert badge.draw(plain.copy(), -1).tobytes() == plain.tobytes() == badge.draw(plain.copy(), badge.SEC).tobytes()
    for q in (0.0, 0.2, 1.0, badge.CLICK, 1.9, badge.SEC - 0.05):
        im = badge.draw(plain.copy(), q)
        assert im.size == size and im.crop((0, size[1] // 2, *size)).tobytes() == plain.crop((0, size[1] // 2, *size)).tobytes()
print("CUTAWAY TEST OK")
