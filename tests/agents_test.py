"""Fast checks of the agents' safety rules with a fake AI (no network). Run: python tests/agents_test.py"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agents  # noqa: E402

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


def sc(lines):
    return [{"narration": x} for x in lines]


TIMELINE = ["1923: a speck of a studio; 1928: Steamboat Willie splashes into fame.",
            "Walt dies 1966 and the studio shrinks to 125 animators.",
            "1970: The Aristocats debuts with a small crew.",
            "2005: Bob Iger arrives and Hong Kong Disneyland costs $3.5B.",
            "In 2006 Pirates of the Caribbean makes $1B.",
            "So next time you watch a Disney film, remember the tiny studio."]
STORY = ["Imagine a studio where a mouse named Mortimer was about to debut in 1928.",
         "Walt's wife thought Mortimer sounded pompous and said: call him Mickey.",
         "She was right: Steamboat Willie became an instant hit.",
         "But the real money came from merchandise, not films.",
         "A Mickey watch even saved a clock company from bankruptcy.",
         "So next time you see a mouse, thank a wife with an ear for names."]

# 1. timeline detection
check("timeline detected", agents.is_timeline(sc(TIMELINE)))
check("story not flagged", not agents.is_timeline(sc(STORY)))
ZOOM = ["As of April 2020, Zoom saw over 300 million daily meeting participants.",
        "Zoom began as a 15-person beta in August 2012.", "Version 1.0 in January 2013 lifted the limit to 25.",
        "By the end of 2013 the user base topped one million.", "Then February 2020 added 2.22 million users.",
        "March 2020 saw 2.13 million app downloads.", "Zoom became the 5th most downloaded app of 2020.",
        "So the next time you join a call, remember the beta.", "What number will your startup hit next?"]
check("year-in-every-line list detected", agents.is_timeline(sc(ZOOM)))
check("a documentary chapter may name years", not agents.is_timeline(sc(ZOOM), documentary=True))
check("short scripts ignored", not agents.is_timeline(sc(TIMELINE[:3])))

# 2. story editor rewrites, but never lets a new number in
calls = []


def fake_story(prompt, check_fn):
    calls.append(prompt)
    d = {"scenes": [{"i": i, "narration": STORY[i]} for i in range(6)]}
    d["scenes"][2]["narration"] = "She was right: it earned $480 million overnight."  # invented number
    assert check_fn(d)
    return d


s = sc(TIMELINE)
n = agents.story_shape(fake_story, s, "", "Short")
check("story editor called once", len(calls) == 1)
check("story editor rewrote the 4 clean scenes", n == 4)
check("invented number kept out", "$480" not in " ".join(x["narration"] for x in s))
calls.clear()
check("story editor skips good stories", agents.story_shape(fake_story, sc(STORY), "", "Short") == 0 and not calls)

# 3. standards editor: drops false titles, keeps true ones, flags screen text
SHEET = "VERIFIED FACT SHEET:\n- In 2005 Hong Kong Disneyland launched for $3.5B.\n"


def fake_standards(prompt, check_fn):
    d = {"checks": [{"i": 0, "claim": "company worth $3.5B", "proof": "NONE", "true": False},
                    {"i": 1, "claim": "park cost $3.5B", "proof": "Hong Kong Disneyland launched for $3.5B",
                     "true": True}],
         "false_titles": [], "false_screen_texts": ["$3.5B EMPIRE"], "description_ok": False,
         "fixed_description": "Hong Kong Disneyland cost $3.5B. Here is how Disney got there.",
         "safe_title": "Disney's $3.5B Park Gamble", "why": "number used with another meaning"}
    assert check_fn(d)
    return d


good, desc, bad, safe = agents.claim_check(fake_standards, ["Disney: The $3.5B Empire", "Disney's $3.5B Park Bet"],
                                           "Disney became a $3.5B empire.", ["$3.5B EMPIRE"], SHEET, " ".join(STORY))
check("false title removed (proof NONE)", good == ["Disney's $3.5B Park Bet"])
check("description fixed", desc.startswith("Hong Kong Disneyland"))
check("screen text flagged", bad == ["$3.5B EMPIRE"])
check("safe title kept", safe == "Disney's $3.5B Park Gamble")


def fake_bad_safe(prompt, check_fn):
    return {"false_titles": [0], "safe_title": "Disney's $7 Trillion Secret", "description_ok": False,
            "fixed_description": "Disney is worth $7 trillion now and forever, trust us."}


good, desc, bad, safe = agents.claim_check(fake_bad_safe, ["A", "Disney's Park Bet"], "Old description.", [],
                                           SHEET, " ".join(STORY))
check("unverified safe title refused", safe == "")
check("unverified fixed description refused", desc == "Old description.")


def fake_broken(prompt, check_fn):
    raise RuntimeError("all providers down")


good, desc, bad, safe = agents.claim_check(fake_broken, ["T1", "T2"], "D", [], SHEET, "x")
check("standards editor fails safe", good == ["T1", "T2"] and desc == "D")

# 4. producer: forgotten rewrites are asked for separately; too-long rewrites ignored
asked = []


def fake_producer(prompt, check_fn):
    asked.append(prompt[:40])
    if "Then ALWAYS rewrite" in prompt:
        d = {"scores": {"hook": 6, "story": 6, "humor": 5, "clarity": 8, "pacing": 7, "packaging": 6}, "fixes": []}
    else:
        d = {"fixes": [{"i": 0, "narration": "A mouse almost got the most pompous name in cartoon history."},
                       {"i": 3, "narration": "x " * 200}]}
    assert check_fn(d)
    return d


s = sc(STORY)
scores, better = agents.producer_review(fake_producer, s, "T", "H", "Short", "", max_fix=3, max_ratio=1.4)
check("producer asked twice when rewrites were missing", len(asked) == 2)
check("producer applied the good rewrite", s[0]["narration"].startswith("A mouse almost"))
check("producer ignored the overlong rewrite", s[3]["narration"] == STORY[3])
check("producer overall score", scores.get("overall") == 6.3)

# 5. translator: wrong numbers and broken entries dropped, the video never waits for it
def fake_tr(prompt, check_fn):
    if "native proofreaders" in prompt:
        tr = json.loads(prompt.split("TRANSLATIONS: ")[1].split("\nReturn ONLY")[0])
        return {k: dict(v, ok=(k != "xx")) for k, v in tr.items()}
    d = {"es": {"title": "Disney y su apuesta de $3.5B", "description": "Un parque de $3.5B."},
         "pt": {"title": "A aposta de $9B da Disney", "description": "x"},
         "fr": {"title": "x"},
         "de": {"title": "Disneys $3.5B Park-Wette", "description": "Der Park kostete $3.5B und brachte $7B."}}
    assert check_fn(d) is False or True
    return d


loc = agents.translate_meta(fake_tr, "Disney's $3.5B Park Bet", "Hong Kong Disneyland cost $3.5B.")
check("translator keeps good titles", set(loc) == {"es", "de"})
def moose(prompt, check_fn):  # 22 Dec 2026: 'Elf' became 'Elch' (moose)
    if "native proofreaders" in prompt:
        return {"de": {"ok": True, "title": "Wie The Elf on the Shelf entstand", "description": "Ein Weihnachtself."},
                "es": {"ok": False, "title": "x"}, "pt": {"ok": True, "title": "O elfo da prateleira", "description": ""}}
    return {k: {"title": "Der Elch im Schrank " + k, "description": "Ein Elch."} for k in ("de", "es", "pt")}


m_ = agents.translate_meta(moose, "How The Elf on the Shelf Began", "An elf.", keep=("The Elf on the Shelf",))
check("the proofreader repairs a wrong word; unconfirmed languages and lost names are left out",
      set(m_) == {"de"} and "Elf on the Shelf" in m_["de"]["title"] and "Elch" not in m_["de"]["description"])
check("translator drops a description with a new number", loc["de"]["description"] == "")
check("no low-paying audience languages", not {"hi", "tr", "id"} & set(agents.LANGS))
check("translator fails safe", agents.translate_meta(fake_broken, "T title", "D") == {})

# 6. comedy writer: jokes in, new numbers out, chunks, fails safe
def fake_comedy(prompt, check_fn):
    d = {"fixes": [{"i": 1, "narration": "Walt's wife thought Mortimer sounded pompous. Walt, for once, listened."},
                   {"i": 2, "narration": "She was right: Steamboat Willie made $50 million by Tuesday."}]}
    assert check_fn(d)
    return d


s = sc(STORY)
check("comedy writer adds a joke", agents.punch_up(fake_comedy, s) == 1 and "for once" in s[1]["narration"])
check("comedy writer cannot add numbers", "$50" not in s[2]["narration"])
check("comedy writer fails safe", agents.punch_up(fake_broken, sc(STORY)) == 0)

# 7. length editor: only when short, more words, no new numbers
def fake_len(prompt, check_fn):
    d = {"scenes": [{"i": i, "narration": x + " Because toys were cheap and the plan was simple, it worked."}
                    for i, x in enumerate(STORY)]}
    d["scenes"][0]["narration"] += " It earned $70 million."
    assert check_fn(d)
    return d


s = sc(STORY)
check("length editor lengthens a short chapter", agents.expand(fake_len, s, 200) == 5)
check("length editor cannot add numbers", "$70" not in s[0]["narration"])
check("length editor leaves long chapters alone", agents.expand(fake_len, sc(STORY), 40) == 0)

# 8. hype phrases removed from titles, real claims kept
check("hype tail removed after '?'", agents._dehype("Why Did Samsung Let 35 Phones Fail? The Shocking Truth")
      == "Why Did Samsung Let 35 Phones Fail?")
check("hype word removed", agents._dehype("The Shocking Mistake That Sank Nokia") == "The Mistake That Sank Nokia")
check("real verbs kept", agents._dehype("Coca-Cola's $1.5 Million Secret That Shocked Pepsi")
      == "Coca-Cola's $1.5 Million Secret That Shocked Pepsi")
check("plain words beat office words in a title", agents.title_score(
    "Montgomery Ward's Free Booklet That Created Rudolph", "Montgomery Ward") > agents.title_score(
    "How Montgomery Ward's Cost-Cut Became the Rudolph Phenomenon", "Montgomery Ward"))
check("baity tails removed", agents._dehype("How Kodak Lost Everything (You Won't Believe What Happened)")
      == "How Kodak Lost Everything" and agents._dehype("The Untold Truth About Nokia You Won't Believe")
      == "The Untold Truth About Nokia")
check("too short after cleaning -> unchanged", agents._dehype("Note 7: The Untold Story") == "Note 7: The Untold Story")

# 9. tags people search for
tg = agents.smart_tags("Nokia", "How Nokia Lost the Smartphone War", "THE COLLAPSE: how a giant fell",
                       ["nokia", "phones", "#smartphones", "a" * 60])
check("brand tags first", tg[:3] == ["Nokia", "Nokia history", "Nokia story"])
check("no duplicates / junk", "nokia" not in tg and not any(len(x) > 40 for x in tg) and "smartphones" in tg)
import learn  # noqa: E402
check("every story angle has search tags", all(a.split(":")[0] in agents.ANGLE_TAGS for a in learn.ANGLES))
check("angle + channel tags", "business failure" in tg and "Boardroom Tales" in tg and len(tg) <= 15)

# 10. hook doctor: replaces a slow opening, keeps a good one, never adds numbers
def fake_hook(prompt, check_fn):
    if "strict FACT CHECKER" in prompt:  # the opening's own check: the wife story is true
        return {"supported": "wife" in prompt.split("SENTENCE:")[1].split("\n")[0]}
    d = {"current_score": 4, "options": [{"text": "In 1928 a mouse was born.", "score": 9},
                                         {"text": "Mickey almost earned $9 million in a week.", "score": 9.5},
                                         {"text": "Walt's destiny ignites as the ink dries on Mickey.", "score": 9.8},
                                         {"text": "Walt's wife saved Mickey Mouse from a terrible name.", "score": 8}]}
    assert check_fn(d)
    return d


s = sc(["In 1928, Walt Disney sat down with a new character idea and a pen."] + STORY[1:])
new = agents.hook_doctor(fake_hook, s)
check("hook doctor replaces a slow opening", new.startswith("Walt's wife saved") and s[0]["narration"].startswith(new))
check("hook doctor refuses date openings, new numbers and melodrama", "$9" not in s[0]["narration"]
      and "In 1928 a mouse" not in s[0]["narration"] and "destiny" not in s[0]["narration"])


def fake_hook_meh(prompt, check_fn):
    return {"current_score": 8, "options": [{"text": "A secret name nearly ruined Mickey.", "score": 8.5}]}


s = sc(STORY)
check("hook doctor keeps a good opening", agents.hook_doctor(fake_hook_meh, s) == "" and s[0]["narration"] == STORY[0])
check("hook doctor fails safe", agents.hook_doctor(fake_broken, sc(STORY)) == "")


def fake_hook_false(prompt, check_fn):
    if "strict FACT CHECKER" in prompt:
        sent = prompt.split("SENTENCE:")[1].split("\n")[0]
        return {"supported": "survive" not in sent, "why": "a valuation is not money needed to survive"}
    return {"current_score": 4, "options": [
        {"text": "Airbnb needed exactly 31 billion dollars to survive the crisis.", "score": 9.5},
        {"text": "Two founders sold cereal boxes to keep Airbnb alive.", "score": 8}]}


s = sc(["Airbnb started in 2008 and grew over the years."] + STORY[1:])
check("an opening that changes what a number means is rejected, the next true one used",
      agents.hook_doctor(fake_hook_false, s, topic="Airbnb cereal").startswith("Two founders"))

# 11. staying on the video's story
T = "Airbnb: Airbnb's $30,000 Cereal Fund"
check("side-fact opening is off topic", not agents.on_topic("How did a startup shut down extremist bookings?", T))
check("story opening is on topic", agents.on_topic("Two broke founders sold cereal to save their startup.", T))


def fake_offtopic(prompt, check_fn):
    if "strict FACT CHECKER" in prompt:
        return {"supported": True}
    return {"current_score": 3, "options": [{"text": "A startup once banned a whole rally from its homes.", "score": 10},
                                            {"text": "Two founders sold cereal boxes to keep Airbnb alive.", "score": 8}]}


s = sc(["Airbnb started in 2008 and grew over the years."] + STORY[1:])
check("hook doctor keeps to the story", agents.hook_doctor(fake_offtopic, s, topic=T).startswith("Two founders sold cereal"))

# 12. headline writer
NEWS = ["Samsung launched the Note 7 in August 2016.", "Fans loved it.", "x", "y", "z", "w",
        "On September 2, 2016 Samsung recalled 2.5 million phones.", "a", "b", "c", "d", "e",
        "In October 2016 Samsung shut down Note 7 production for good."]


def fake_news(prompt, check_fn):
    d = {"headlines": [{"i": 6, "text": "Samsung recalls 2.5 million Note 7 phones", "date": "September 2, 2016"},
                       {"i": 12, "text": "Samsung kills the Note 7 after 9 million fires", "date": "October 2016"},
                       {"i": 0, "text": "Not allowed: the hook scene", "date": ""}]}
    assert check_fn(d)
    return d


s = sc(NEWS)
n = agents.headlines(fake_news, s, "", n=2, gap=6)
check("headline on a real news moment", s[6].get("headline", {}).get("text") == "Samsung recalls 2.5 million Note 7 phones"
      and s[6]["headline"]["date"] == "September 2, 2016")
check("headline with an invented number refused", "headline" not in s[12])
check("the hook scene never gets a headline", "headline" not in s[0] and n == 1)
check("headline writer fails safe", agents.headlines(fake_broken, sc(NEWS)) == 0)
check("no news moment, no call", agents.headlines(fake_broken, sc(STORY[:3]), skip=(0, 1, 2)) == 0)

# 13. the same chart never twice
cs = [{"narration": "a", "chart": {"type": "counter", "title": "Valuation", "points": [["Valuation", 31.0]]}},
      {"narration": "b", "chart": {"type": "bar", "title": "Funding", "points": [["2009", 0.6], ["2011", 112]]}},
      {"narration": "c", "chart": {"type": "counter", "title": "$31B valuation", "points": [["Value", 31]]}}]
check("repeated chart dropped, others kept", agents.drop_repeated_charts(cs) == 1 and cs[2]["chart"] is None
      and cs[1]["chart"] is not None)

# 13a. translations: European number formats are not 'new numbers'
kt = agents._numbers("Why Crocs Gave Away 100,000 Free Shoes at $0.79 and $1.4 billion")
check("100.000 / 100 000 / 0,79 / 1,4 Mrd. accepted", all(agents._nums_ok(agents.delocalize_numbers(x), kt) for x in
      ("Crocs regaló 100.000 zapatos", "Crocs a offert 100 000 chaussures", "Aktie bei 0,79 $", "1,4 Mrd. Dollar")))
check("a really new number is still caught", not agents._nums_ok(agents.delocalize_numbers("Crocs regaló 250.000"), kt))

# 13a2. Gemini: a used-up model is skipped, the next one answers (quotas are per model)
import requests as _rq  # noqa: E402


class _GR:
    def __init__(self, status, data, text=""):
        self.status_code, self._d, self.text, self.ok = status, data, text, status == 200

    def json(self):
        return self._d

    def raise_for_status(self):
        if not self.ok:
            raise _rq.HTTPError(str(self.status_code))


_post, _gm = _rq.post, agents.gemini_models
os.environ.setdefault("GEMINI_API_KEY", "x")
agents.gemini_models = lambda key, pref=(): ["gemini-2.5-flash", "gemini-2.0-flash"]
agents.GEMINI_STATE.update(dead=False, models=set())
_rq.post = lambda url, **kw: (_GR(503, {}, "busy") if "2.5" in url else
                              _GR(200, {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]}))
agents.GROUND_STATE["off"] = False
txt_, _src, mdl = agents.grounded("q")
check("a busy Gemini model is skipped, the next model answers", txt_ == "ok" and mdl == "gemini-2.0-flash"
      and not agents.GEMINI_STATE["dead"])
# 17 Dec 2026: free keys get no Google Search on Gemini 3 (429). That once marked the models 'used up' and
# switched off plain Gemini (the backup writer) for the whole run, though plain calls still worked.
calls = []
_rq.post = lambda url, **kw: (calls.append(url), _GR(429, {}, "RESOURCE_EXHAUSTED exceeded your current quota"))[1]
txt_, _src, mdl = agents.grounded("q")
again = agents.grounded("q2")
check("a refused search tool switches off grounding only, never Gemini itself",
      txt_ is None and again[0] is None and len(calls) == 1 and not agents.GEMINI_STATE["dead"]
      and not agents.GEMINI_STATE["models"])
_rq.post, agents.gemini_models = _post, _gm
agents.GEMINI_STATE.update(dead=False, models=set())
agents.GROUND_STATE["off"] = False
check("retired Gemini 2.x names are never tried", not any(
    m.startswith(("gemini-2", "gemini-1")) for m in (agents._GEMINI_CACHE.update(list=["gemini-3.8-flash",
    "gemini-2.5-flash"]) or agents.gemini_models("k", []))))
agents._GEMINI_CACHE.pop("list", None)

# 13a3. a Gemini that only times out (150 s a call) is dropped after 3 timeouts, not tried all run long
import llm as _llm  # noqa: E402
_p2, _gm2 = _llm.requests.post, agents.gemini_models
agents.gemini_models = lambda key, pref=(): ["gemini-3.8-flash", "gemini-3.6-flash"]
agents.GEMINI_STATE.update(dead=False, models=set(), slow=0)
_n = []
def _slow(*a, **k):  # noqa: E302
    _n.append(1)
    raise _rq.Timeout("read timed out")
_llm.requests.post = _slow
for _ in range(3):
    try:
        _llm.call_gemini("x")
    except RuntimeError:
        pass
check("a Gemini that keeps timing out is skipped after 3 timeouts", agents.GEMINI_STATE["dead"] and len(_n) == 3)
_llm.requests.post, agents.gemini_models = _p2, _gm2
agents.GEMINI_STATE.update(dead=False, models=set(), slow=0)

# 13b. researcher: a generic 'rise of X' replacement is never used; the next real candidate wins
import story_seeds  # noqa: E402
_sc, _rs, _sd = agents.scout_candidates, agents.research_story, story_seeds.candidates
story_seeds.candidates = lambda *a, **k: []
agents.scout_candidates = lambda *a, **k: [{"topic": "LEGO debt myth", "brand": "LEGO"},
                                           {"topic": "Nintendo's Switch comeback", "brand": "Nintendo"}]
agents.research_story = lambda topic, brand, kind, ask: (
    {"real": False, "better": "Lego's Rise from Wooden Toys to Global Giant"} if brand == "LEGO" else
    {"real": True, "facts": ["f"], "funny": [], "sources": [], "story": "s"})
pk = agents.choose_story(None, [], "THE COMEBACK: x", "Short")
check("generic history replacement skipped, next real story chosen", pk and pk["brand"] == "Nintendo")
agents.scout_candidates, agents.research_story, story_seeds.candidates = _sc, _rs, _sd

# 13b2. a seed story (famous, with its own Wikipedia article) comes before the AI scout
agents.scout_candidates = lambda *a, **k: [{"topic": "made-up anecdote", "brand": "X"}]
agents.research_story = lambda topic, brand, kind, ask: {"real": topic in agents.WIKI_HINT,
                                                         "facts": ["f"], "funny": [], "sources": [], "story": "s"}
pk = agents.choose_story(None, [], "THE BIG MISTAKE: x", "Short")
check("seed story chosen first", pk and pk["brand"] != "X" and pk["verified"])
agents.scout_candidates, agents.research_story = _sc, _rs

# 13d. the hook doctor never opens with what the next line says anyway
def fake_dup(prompt, check_fn):
    if "strict FACT CHECKER" in prompt:
        return {"supported": True}
    return {"current_score": 4, "options": [{"text": "Crocs stock plunged 30% to $0.79 after the earnings cut.",
                                             "score": 9}]}


sd = sc(["Crocs had a rough 2008.", "Shares sank 30% after the earnings cut, sliding to $0.79.",
         "Then came a comeback.", "Hospitals got free pairs.", "Sales rose.", "The end."])
check("hook doctor skips an opening that repeats the next line", agents.hook_doctor(fake_dup, sd) == ""
      and sd[0]["narration"] == "Crocs had a rough 2008.")

# 13c0. a busy Wikipedia answer is tried again
_get, _sl = _rq.get, agents.time.sleep
calls = []


def _busy_then_ok(url, **kw):
    calls.append(1)
    return _GR(503, {}) if len(calls) == 1 else _GR(200, {"query": {"search": []}})


_rq.get, agents.time.sleep = _busy_then_ok, (lambda s: None)
check("Wikipedia hiccup retried", agents._wiki({"action": "query"}) == {"query": {"search": []}} and len(calls) == 2)
_rq.get, agents.time.sleep = _get, _sl

# 13c. research reads the story's own Wikipedia article first, not three company pages
_w = agents._wiki
QUERIES = []


def fake_wiki(params):
    if params.get("list") == "search":
        q = params["srsearch"]
        QUERIES.append(q)
        if "Note" in q:
            return {"query": {"search": [{"title": "Samsung Galaxy Note 7", "snippet": "Samsung phone recall"}]}}
        return {"query": {"search": [{"title": n, "snippet": "Samsung"} for n in
                                     ("Samsung", "Samsung Electronics", "Samsung Galaxy", "Samsung Galaxy S series")]}}
    if "prop" not in params:  # exact title lookup
        asked = params["titles"].split("|")
        return {"query": {"pages": [{"title": x} if x == "Samsung Galaxy Note 7" else {"title": x, "missing": True}
                                    for x in asked]}}
    return {"query": {"pages": [{"title": params["titles"], "extract": ("Intro about " + params["titles"] + ". ") * 40
                                 + "\n== History ==\n" + "Battery fires led to a recall in 2016. " * 20}]}}


agents._wiki = fake_wiki
txt, src = agents.wiki_text("Samsung's Galaxy Note 7 Disaster and the Epic Recovery", "Samsung")
agents._wiki = _w
check("story's own article first", src and src[0]["title"] == "Wikipedia: Samsung Galaxy Note 7"
      and txt.startswith("### Wikipedia: Samsung Galaxy Note 7") and "Disaster" not in QUERIES[0])

# 13e. a quoted name in the topic is looked up as a Wikipedia title even without the brand in it
_w2 = agents._wiki
agents._wiki = lambda params: {"query": {"pages": [{"title": "New Coke"}] + [
    {"title": x, "missing": True} for x in params["titles"].split("|") if x != "New Coke"]}}
check("quoted name found ('New Coke')", agents.exact_titles("The ‘New Coke’ Flop of 1985", ["coca", "cola"])
      == ["New Coke"])
agents._wiki = _w2

# 13f. invented quotes removed, real quotes kept
qs = sc(['Investors scoffed. The board answered "We were just looking for a new lease." Then came Icahn.',
         'Jobs called it "a thousand songs in your pocket" on stage.'])
nq = agents.drop_invented_quotes(qs, "Apple's slogan: 1,000 songs in your pocket... Jobs said a thousand songs in "
                                     "your pocket")
check("invented quote removed, documented quote kept", nq == 1 and "new lease" not in qs[0]["narration"]
      and "Then came Icahn." in qs[0]["narration"] and "thousand songs" in qs[1]["narration"])
qn = sc(['Samsung released the "Blue Coral" and "Black Pearl" colors that week.'])
check("a quoted product name is not an invented quote", agents.drop_invented_quotes(qn, "Galaxy S7 colours") == 0)
check("a short date opening is a weak opening", bool(agents._BAD_OPENING.match("On December 27, 1996, Marvel filed.")))

# 14. description sentences with a number nobody checked are dropped (a worked-out 'every 0.88 seconds')
kn = agents._numbers("36 billion bricks a year, about 1,140 per second. Patent filed in 1958.")
dd = agents.verified_text("A brick every 0.88 seconds? The 1958 patent made 36 billion bricks a year possible. #lego", kn)
check("unchecked decimal sentence dropped, true one kept", "0.88" not in dd and "1958 patent" in dd and "#lego" in dd)
check("small whole counts are not claims", agents._nums_ok("3 founders and 2 cereals", kn))

# 15. number checks used by every agent
check("_nums_ok allows known number", agents._nums_ok("It cost $3.5B", agents._numbers(SHEET)))
check("_nums_ok blocks new number", not agents._nums_ok("It cost $4.2B", agents._numbers(SHEET)))

print(json.dumps({"failed": FAILS}))
# the name viewers know (22 Dec 2026: covers and first lines said 'CCA and B' and 'Tiger Electronics')
fam = lambda b, w, t: agents.famous_name({"brand": b, "wiki": w, "topic": t})  # noqa: E731
check("an unknown company gives way to the famous product", fam("CCA and B", "The Elf on the Shelf",
      "The Elf on the Shelf: A Self-Published Book Turned Empire") == "The Elf on the Shelf"
      and fam("Tiger Electronics", "Furby", "The Furby Craze That Sold Millions") == "Furby"
      and fam("Tyco", "Tickle Me Elmo", "The Tickle Me Elmo Christmas Panic") == "Tickle Me Elmo")
check("a famous company keeps its own name", fam("Coca-Cola", "Haddon Sundblom", "How Coca-Cola Ads Shaped Santa")
      == "Coca-Cola" and fam("Blockbuster", "Blockbuster LLC", "Why Blockbuster Laughed") == "Blockbuster"
      and fam("Hoover", "Hoover free flights promotion", "The Hoover Free Flights Promotion") == "Hoover")
check("'self-published' is not 'elf'", not agents.names_it("a self-published book on a shelf", "The Elf on the Shelf")
      and agents.names_it("Why the Elf on the Shelf was rejected", "The Elf on the Shelf")
      and agents.names_it("Furbies sold out. A Furby cost $35.", "Furby"))
check("the channel's own name never opens a title", agents.plain_titles(
    ["Boardroom Tales Why Netflix Said No", "Boardroom Tales: Why Netflix Said No"]) == ["Why Netflix Said No"]
    and agents.title_score("Boardroom Tales Why Netflix Said No", "Netflix") < 0)
check("a hand-written seed headline is a title candidate, a label is not",
      agents.seed_title({"topic": "Yahoo Said No to Buying Google for $1 Million", "brand": "Yahoo"}, "Yahoo")
      and not agents.seed_title({"topic": "Quibi: $1.75 Billion Gone in Six Months", "brand": "Quibi"}, "Quibi"))
cs = [{"narration": "The secret is a ritual.", "chart": {"type": "counter", "title": "USATODAY #1", "points": [["", 1]]}},
      {"narration": "They sold 27 million toys.", "chart": {"type": "counter", "title": "Sold", "suffix": "M",
                                                            "points": [["toys", 27]]}},
      {"narration": "They sold a lot.", "chart": {"type": "counter", "title": "Sold", "suffix": "M",
                                                  "points": [["toys", 14]]}}]
check("a counter must be big and spoken in its own scene", agents.check_counters(cs) == 2 and cs[1]["chart"]
      and not cs[0]["chart"] and not cs[2]["chart"])

s = [{"narration": "Six publishers said no, so Potter printed it herself."}, {"narration": "Potter sold out. Disney asked."}]
agents.introduce_people(s, "Beatrix Potter wrote. Beatrix Potter printed. Walt Disney asked. Walt Disney called.", "Peter Rabbit")
check("a person is introduced by full name once, a famous company name is left alone",
      s[0]["narration"] == "Six publishers said no, so Beatrix Potter printed it herself."
      and s[1]["narration"] == "Potter sold out. Disney asked.")
ch = [{"key_points": ["The ad made a 12 % spike in mentions.", "In 1975 the test began."]}, {"key_points": ["Sales rose 77 %."]}]
n = agents.clean_key_points(ch, {"facts": ["1975, 1985, 2015, 30.8 percent, 42.7 percent, 98.4 percent, 2008"]})
check("invented numbers never enter the plan", n == 2 and ch[0]["key_points"] == ["In 1975 the test began."]
      and "77" not in ch[1]["key_points"][0])

# ---- 22 Dec 2026: the archivist reads the whole article; nothing that is not in it gets through
import random as _r  # noqa: E402
_rnd = _r.Random(1)
_W = ("harbor captain lemon bridge winter letter engine violin market tunnel garden copper island ladder pirate soldier candle "
      "river kitchen museum ticket cousin thunder blanket orchard factory widow lawyer painter horse").split()


def _sent(i):
    a = _rnd.sample(_W, 7)
    return f"In {1900 + i}, the {a[0]} {a[1]} sold the {a[2]} {a[3]} to a {a[4]} from the {a[5]} {a[6]} for {i} dollars."


_ART = ("The company Acme has a long story in the small town of Springfield, and everybody there knows it.\n== Origins ==\n"
        + "\n".join(_sent(i) for i in range(1, 99)) + "\n== References ==\nJunk reference line that must never appear in the research text.")
_old_wiki = agents._wiki
agents._wiki = lambda p, tries=3: {"query": {"pages": [{"title": "Acme", "extract": _ART}]}}


def _dig(prompt, check_fn):
    ls = [x for x in prompt.split("TEXT:\n")[1].split("\n") if x.startswith("In 19")][:9]
    d = {"facts": ls + ["In 2099 the company Acme opened a shop on Mars and sold 5 rockets to Joe.",
                        "Elvis Presley once loved the purple dinosaur of the king in the opera house of Vienna."]}
    assert check_fn(d)
    return d


_p = {"wiki": "Acme", "topic": "How Acme refused bread", "brand": "Acme", "facts": ["Acme began with bread."], "source_text": "x"}
_n = agents.deepen(_dig, _p)
check("the archivist adds facts from the whole article and invents nothing",
      _n >= 15 and not any("Mars" in f or "Elvis" in f for f in _p["facts"]) and "Junk" not in _p["source_text"])
agents._wiki = _old_wiki

sys.exit(1 if FAILS else 0)
