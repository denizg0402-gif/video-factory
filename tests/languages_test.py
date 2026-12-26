"""Titles in the languages of Europe: which ones, in which order, and how older videos get the missing ones."""
import json
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.modules.setdefault("edge_tts", types.ModuleType("edge_tts"))
import agents  # noqa: E402
import languages  # noqa: E402

FAILS = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -> {str(info)[:400]}"))
    if not cond:
        FAILS.append(name)


check("the biggest countries of Europe come first", list(agents.LANGS)[:5] == ["de", "fr", "it", "es", "pl"] and "nl" in agents.LANGS and "en" not in agents.LANGS)
known = agents._numbers("In 1903 he sold 50,000 books for $5.1 billion and 85% of 2.4 million fans, 15.50 dollars")
for text in ("50.000 Bücher für 5,1 Milliarden", "50 000 livres, 5,1 milliards, 2,4 millions", "50.000 libri, 5,1 miliardi, 2,4 milioni", "2,4 millones",
             "50 000 książek za 5,1 miliarda, 2,4 miliona, 50 tys. książek", "50 000 книжок за 5,1 мільярда, 2,4 млн, 50 тисяч", "50.000 de cărți, 5,1 miliarde, 2,4 milioane, 50 mii", "50.000 boeken, 5,1 miljard, 2,4 miljoen",
             "50 mil livros, 2,4 milhões", "50mila libri", "1903", "85%"):
    check("numbers as they are written there: " + text[:40], agents._nums_ok(agents.delocalize_numbers(text), known), agents.delocalize_numbers(text))
for text in ("60.000 libri", "7,1 milioni", "3,4 miliona", "50 млн", "9 miljard", "1904"):
    check("a wrong number is still caught: " + text, not agents._nums_ok(agents.delocalize_numbers(text), known), agents.delocalize_numbers(text))

asked = []


def ask(prompt, ok):
    asked.append(prompt)
    if "native proofreaders" in prompt:
        tr = json.loads(prompt.split("TRANSLATIONS: ")[1].split("\nReturn ONLY")[0])
        return {k: dict(v, ok=True) for k, v in tr.items()}
    want = [k for k in agents.LANGS if f"{k} = " in prompt]
    d = {k: {"title": f"Titel {k} De Beers", "description": f"Text {k}"} for k in want if k != "uk"}
    assert ok(d)
    return d


got = agents.translate_meta(ask, "How De Beers Sold Rings", "A true story.", keep=("De Beers",))
check("nine languages in two groups", len(got) == 8 and len(asked) == 4 and all(len([k for k in agents.LANGS if f"{k} = " in p]) <= 5 for p in asked), (len(got), len(asked)))
sent = []


class R:
    def __init__(self, d):
        self.d = d

    def raise_for_status(self):
        pass

    def json(self):
        return self.d


def video(vid, have):
    return {"id": vid, "snippet": {"title": "How De Beers Sold Rings", "description": "A true story.\n\nSources: Wikipedia"}, "localizations": {k: {"title": "alt " + k, "description": "x"} for k in have}}


VIDS = [video("a", agents.LANGS), video("b", ("de", "fr", "es", "pt")), video("c", ("de",)), video("d", ())]
languages._call = lambda how, url, **kw: sent.append(kw["json"]) or R({}) if how == "PUT" else R({"items": VIDS})
languages.learn.load = lambda *a: [{"brand": "De Beers"}, {"brand": "Nokia"}]
st = {}
lines = languages.run("t", st, ask, ["a", "b", "c", "d"], most=2)
b = sent[0]["localizations"]
check("complete videos are left alone, two a day are completed", [x["id"] for x in sent] == ["b", "c"] and len(lines) == 2, lines)
check("what was translated before stays, the new ones are added", b["de"]["title"] == "alt de" and b["it"]["title"] == "Titel it De Beers" and set(b) == set(agents.LANGS) - {"uk"}, b)
check("sources stay below the translated text", b["it"]["description"] == "Text it\n\nSources: Wikipedia", b["it"])
check("a language that fails is counted", st["languages"]["b"] == {"uk": 1}, st)
VIDS = [video("b", set(agents.LANGS) - {"uk"})]
for _ in range(4):
    languages.run("t", st, ask, ["b"])
check("and given up after three times", st["languages"]["b"] == {"uk": 3} and languages.run("t", st, ask, ["b"]) == [], st)
print("\nlanguages:", "ALL OK" if not FAILS else f"{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
