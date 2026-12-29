"""3D sahne bilgisi - which places exist in the toy studio, what they stand for in a business story and who may stand in them.

toyplan.py asks: where does this sentence play? The storyboard's answer comes first, then the words of the sentence, then the scene's
description. No place stays for more than a few seconds: after two or three shots the story moves next door (COUSINS), and the place
that was seen least comes first."""
import re

OUTDOOR = {"street", "city", "harbor", "museum", "university", "townhall", "hospital", "schoolyard", "bankfront", "police", "hotel", "mall", "market", "gas", "airport", "station", "construction", "port",
           "powerplant", "windfarm", "quarry", "sawmill", "plant", "lawn", "suburb", "headquarters", "village", "castle", "mountains", "forest", "camp", "beach", "desert", "snow", "moon", "graveyard", "farm",
           "stadium", "fair", "ship"}
INDOOR = {"office", "store", "factory", "tech", "stage", "money", "court", "garage", "restaurant", "home", "lab", "boardroom", "warehouse", "classroom", "library", "kitchen", "tvstudio", "cinema", "showroom",
          "gallery", "bedroom", "prison", "arcade"}
PLACES = OUTDOOR | INDOOR
# words -> places, the best one first. Read from top to bottom: the special before the general
WORDS = [(re.compile(r"\b(" + w + r")\b", re.I), p.split()) for w, p in (
    (r"moon|outer space|in space|nasa|astronauts?|orbit|planet mars", "moon"), (r"cemeter\w+|graveyards?|haunted|halloween", "graveyard"),
    (r"prisons?|jail|behind bars|arrested|inmates?", "prison police"), (r"police|detectives?|robber\w*|thie(?:f|ves)|burglar\w*", "police"),
    (r"submarines?|navy|warships?|cruise|on board|sailors?|captain", "ship port harbor"), (r"harbou?rs?|ports?|docks?|cargo|containers?|ships?|shipping", "port harbor ship"), (r"beach\w*|seaside|surf\w*|islands?|coast\w*", "beach harbor"),
    (r"deserts?|texas|nevada|las vegas|wild west|cowboys?", "desert"), (r"snow\w*|ski\w*|winter|alaska|arctic|iceland|frozen", "snow mountains"), (r"mountains?|alps|switzerland|swiss|hik\w+", "mountains"),
    (r"forests?|woods|jungle|trees?|lumber|timber", "forest sawmill"), (r"camp\w*|tents?|scouts?", "camp forest"), (r"farm\w*|barn|cows?|harvest\w*|fields?|wheat|corn|potato\w*|milk|vineyard", "farm village"),
    (r"castles?|kings?|queens?|royal|empires?|emperor", "castle village"), (r"villages?|medieval|(?:16|17|18)\d\d|eighteenth|nineteenth|century ago|blacksmith", "village castle"),
    (r"airports?|airlines?|airplanes?|planes?|pilots?|flights?|runway", "airport"), (r"train stations?|trains?|railway\w*|railroad\w*|subway", "station"), (r"gas stations?|petrol|fuel|gasoline|oil company|highway|road trip", "gas street"),
    (r"stadiums?|football|soccer|olympic\w*|athletes?|world cup|match|league|championship", "stadium"), (r"amusement|theme parks?|roller ?coaster|carnival|fairground|circus|ferris", "fair"),
    (r"arcades?|video ?games?|consoles?|gamers?|nintendo|atari|playstation|joystick", "arcade tech store"), (r"cinemas?|movies?|films?|hollywood|theat(?:er|re)s?|premiere|streaming|videos?|dvds?", "cinema stage"),
    (r"television|tv|broadcast\w*|news ?rooms?|commercials?|adverts?|advertis\w+|interviews?|journalists?|reporters?", "tvstudio stage"), (r"museums?|exhibition|paintings?|artists?|gallery|auction", "gallery museum"),
    (r"librar(?:y|ies)|archives?|books?|authors?|writers?|publishers?", "library classroom"), (r"universit(?:y|ies)|college|harvard|stanford|professors?|students?|campus", "university classroom library"),
    (r"classrooms?|schools?|teachers?|kindergarten|lessons?|pupils?", "classroom schoolyard"), (r"hospitals?|doctors?|nurses?|patients?|pharmac\w+|medicine", "hospital lab"),
    (r"laborator\w+|labs?|chemists?|scientists?|formula|experiments?|test tubes?|researchers?", "lab university"), (r"courts?|judges?|trials?|lawsuits?|senate|jury|lawyers?|sued|verdict", "court townhall"),
    (r"governments?|city hall|mayor|minister|parliament|congress|president of the", "townhall court"), (r"vaults?|banks?|bankers?|treasury|loans?|gold bars?", "bankfront money"),
    (r"stock exchange|wall street|trading floor|stock market|traders?|shares?|investors?", "headquarters tech money"), (r"construction|builders?|skyscraper being|foundations?|cranes?", "construction"),
    (r"power plants?|power stations?|electricity|nuclear", "powerplant windfarm"), (r"mines|miners?|mining|quarr\w+|gold rush", "quarry"),
    (r"warehouses?|storage|stock room|parcels?|packages?|deliver\w*|boxes|logistics|amazon", "warehouse port"), (r"factor(?:y|ies)|assembly|production|machines?|manufactur\w*|brewer\w*|plants?", "factory plant warehouse"),
    (r"showrooms?|car dealers?|dealership|new model|cars?|automobiles?|ferrari|lamborghini|toyota|ford", "showroom garage factory"), (r"garages?|sheds?|basements?|workshops?|toolbox", "garage"),
    (r"kitchens?|chefs?|cook\w*|recipes?|bak(?:e|ed|er|ers|ery|ing)|oven", "kitchen restaurant"), (r"restaurants?|diners?|cafes?|coffee shops?|burgers?|pizza\w*|fried chicken|fast food|waiters?|pubs?|bars?", "restaurant kitchen"),
    (r"hotels?|motels?|resorts?|guests?|lobby", "hotel"), (r"malls?|shopping cent(?:er|re)s?|department stores?", "mall store"), (r"markets?|stalls?|street vendors?|market traders?", "market street"),
    (r"stores?|shops?|shelf|shelves|supermarkets?|aisles?|toy ?shops?|customers?|retail\w*", "store mall street"), (r"bedrooms?|woke up|at night|dream\w*|slept|sleep\w*|pyjamas?", "bedroom home"),
    (r"living rooms?|famil(?:y|ies)|at home|apartments?|sofas?|homes?|houses?|parents|mother|father|wife|husband|childhood", "home suburb kitchen"), (r"neighbou?r\w*|suburbs?|gardens?|lawns?|children|kids|playground", "suburb lawn schoolyard"),
    (r"conference|keynote|audience|applause|on stage|ceremony|award|announced|presentation|trade show|concert", "stage tvstudio"), (r"computers?|servers?|software|websites?|internet|online|data|apps?|algorithms?|code|programmers?", "tech office"),
    (r"boardrooms?|board of|directors?|executives?|meetings?|negotiat\w+|contracts?|deals?|offers?|merger|ceo", "boardroom office headquarters"), (r"headquarters|corporation|company|companies|business|corporate", "headquarters office boardroom"),
    (r"offices?|desks?|employees?|boss|secretary|manager", "office boardroom"), (r"skyline|rooftops?|new york|tokyo|london|chicago|skyscrapers?|cit(?:y|ies)|worldwide|whole world", "city headquarters street"),
    (r"streets?|towns?|sidewalks?|outside|squares?|queues?|crowds?|people", "street suburb townhall"))]
# where the story goes when it has stayed long enough
COUSINS = {"office": "boardroom headquarters tech library", "boardroom": "office headquarters city", "headquarters": "city office boardroom street", "street": "suburb market townhall city", "city": "headquarters street hotel",
           "store": "mall market warehouse street", "mall": "store street market", "market": "street store village", "factory": "plant warehouse construction", "plant": "factory warehouse powerplant", "warehouse": "factory port store",
           "tech": "office tvstudio arcade", "arcade": "tech store home", "stage": "tvstudio cinema stadium", "tvstudio": "stage cinema office", "cinema": "stage tvstudio street", "stadium": "stage lawn street", "money": "bankfront headquarters boardroom",
           "bankfront": "money headquarters street", "court": "townhall boardroom street", "townhall": "court street city", "garage": "factory suburb showroom", "showroom": "garage store street", "restaurant": "kitchen street market",
           "kitchen": "restaurant home market", "home": "suburb kitchen bedroom", "bedroom": "home suburb", "suburb": "home street lawn", "lawn": "suburb street schoolyard", "harbor": "port ship beach", "port": "harbor warehouse ship",
           "ship": "harbor beach port", "beach": "harbor ship hotel", "lab": "university hospital office", "university": "classroom library lab", "classroom": "schoolyard library university", "schoolyard": "classroom lawn suburb",
           "library": "university gallery office", "gallery": "museum library stage", "museum": "gallery street townhall", "hospital": "lab street", "hotel": "city beach street", "airport": "city headquarters hotel", "station": "street city village",
           "gas": "street suburb desert", "construction": "city factory plant", "powerplant": "windfarm plant city", "windfarm": "powerplant farm mountains", "quarry": "mountains construction desert", "sawmill": "forest warehouse village",
           "farm": "village forest market", "village": "farm castle forest", "castle": "village mountains forest", "mountains": "forest snow village", "forest": "camp mountains sawmill", "camp": "forest mountains lawn", "desert": "gas quarry mountains",
           "snow": "mountains village forest", "moon": "tech lab", "graveyard": "village forest", "fair": "street lawn stadium", "prison": "police court", "police": "prison court street"}
# what a place stands for in stories about companies, money and products, and its weight: how naturally it fits such a story without
# being named. 5-10: may appear as a change of scene; 2-4: only when the story touches its subject; 1: only when the sentence or the
# scene itself speaks of it
CONTEXT = {
    "office": (10, "daily work, plans, employees"), "boardroom": (10, "decisions, directors, contracts"), "headquarters": (9, "the company itself, power, stock exchange"), "store": (8, "customers, sales, products on shelves"),
    "factory": (8, "production, machines, costs"), "city": (7, "growth, competition, big business"), "street": (7, "customers, first shops, public opinion"), "warehouse": (7, "stock, deliveries, unsold goods"),
    "money": (7, "vault, profits, savings"), "bankfront": (7, "loans, investors, bankruptcy"), "mall": (6, "retail, mass market, fashion"), "market": (6, "trade, first sales, prices"), "home": (6, "founders at home, families as customers"),
    "garage": (6, "founders, first prototypes, repairs"), "tech": (6, "software, data, internet companies"), "plant": (6, "heavy industry, jobs, expansion"), "suburb": (5, "households, post-war boom, families"),
    "stage": (5, "product launches, awards, speeches"), "lab": (5, "inventions, formulas, patents"), "restaurant": (5, "food brands, franchises"), "showroom": (5, "cars, new models, luxury"), "port": (5, "exports, containers, world trade"),
    "court": (4, "lawsuits, patents, antitrust"), "townhall": (4, "government, laws, taxes"), "tvstudio": (4, "advertising, news, public image"), "kitchen": (4, "recipes, food inventions"), "harbor": (4, "shipping, imports, fishing"),
    "library": (4, "history, archives, publishing"), "university": (4, "research, student founders"), "construction": (4, "expansion, new buildings"), "station": (3, "railways, travelling salesmen"), "airport": (3, "airlines, business trips, global brands"),
    "hotel": (3, "tourism, hotel chains"), "cinema": (3, "film business, streaming"), "gallery": (3, "auctions, collectors, design"), "museum": (3, "company history, famous objects"), "classroom": (3, "lessons, school products"),
    "schoolyard": (3, "children as customers, toys, fads"), "bedroom": (3, "sleepless founders, ideas at night"), "arcade": (3, "video games, eighties boom"), "gas": (3, "oil companies, car culture, roadside business"),
    "lawn": (2, "neighbourhood, leisure products"), "beach": (2, "holidays, summer products"), "farm": (2, "raw materials, food supply"), "forest": (2, "paper, wood, outdoor brands"), "mountains": (2, "outdoor brands, mining, sport"),
    "ship": (1, "sea trade, navy deals"), "moon": (1, "space race, NASA contracts"), "graveyard": (1, "dead brands, only when it is said"), "castle": (1, "kings as customers, old monopolies"),
    "village": (1, "craftsmen before industry"), "prison": (1, "fraud, convictions"), "police": (1, "theft, fraud, investigations"), "snow": (1, "winter sport, ski brands"), "desert": (1, "road business, test drives, casinos"),
    "stadium": (1, "sponsoring, sport brands"), "fair": (1, "world fairs, theme parks"), "hospital": (1, "medicine, health business"), "camp": (1, "outdoor gear"), "quarry": (1, "mining, gold rush"),
    "windfarm": (1, "green energy"), "powerplant": (1, "electricity companies"), "sawmill": (1, "wood and paper industry")}


# the hat that belongs to a place: the same person, dressed for it
HATS = {"factory": ("hardhat", "#f2c430"), "plant": ("hardhat", "#f2c430"), "construction": ("hardhat", "#f2c430"), "quarry": ("hardhat", "#ff8c3a"), "powerplant": ("hardhat", "#ffffff"), "warehouse": ("cap", "#ef7d32"),
        "kitchen": ("chef", "#ffffff"), "farm": ("cowboy", "#c98a4b"), "desert": ("cowboy", "#b5763c"), "snow": ("beanie", "#d64045"), "sawmill": ("hardhat", "#f2c430"), "camp": ("cap", "#3f7f5b"), "gas": ("cap", "#d64045")}
# other people of a story: look words of rig.clean_look
ROLES = {"worker": dict(gender="male", hat="hardhat", hat_color="#f2c430", hair="short", suit="#e07a2f", tie="#33405a", skin="#e2b088", hair_color="#34261e"),
         "chef": dict(gender="male", hat="chef", hair="short", mustache=True, suit="#f4f1ea", lapel="#d8d2c6", tie="#d64045", skin="#f0c49c", hair_color="#5a3520", trousers="#3a3f4c"),
         "police": dict(gender="male", hat="police", hat_color="#27408b", hair="short", suit="#27408b", tie="#1d1f2b", skin="#c98f66", hair_color="#1c181a"),
         "scientist": dict(gender="female", hat="none", hair="bun", glasses=True, suit="#f1f5f8", lapel="#d5dde4", skin="#f0c9a8", hair_color="#8a8f9c", lips="#b9605f", blouse="#7fb8d8"),
         "king": dict(gender="male", hat="crown", hair="long", beard=True, suit="#7a3fa0", lapel="#f0c04a", tie="#f0c04a", skin="#f3cfae", hair_color="#c49650"),
         "cowboy": dict(gender="male", hat="cowboy", hat_color="#a8683a", hair="short", mustache=True, suit="#8c5a34", tie="#d64045", skin="#e0a878", hair_color="#5a3520"),
         "rich": dict(gender="male", hat="top", hat_color="#2b2b33", hair="short", mustache=True, suit="#23304f", tie="#e9b44c", skin="#ffe0c8", hair_color="#c9ccd2"),
         "woman": dict(gender="female", hat="none", hair="long", suit="#b5304a", skin="#e9b591", hair_color="#4a2c1c", lips="#c43c50", blouse="#faf4ec", skirt=True),
         "oldman": dict(gender="male", hat="none", hair="none", beard=True, glasses=True, suit="#6d5a48", tie="#a63a3a", skin="#f3cfae", hair_color="#e6e6ea"),
         "youngman": dict(gender="male", hat="cap", hat_color="#3f8efc", hair="spiky", suit="#2f9e78", tie="#ffffff", skin="#8a5a3c", hair_color="#1c181a"),
         "soldier": dict(gender="male", hat="hardhat", hat_color="#5c6b3c", hair="short", suit="#66774a", lapel="#55643c", tie="#4a5634", skin="#e2b088", hair_color="#34261e", trousers="#55643c"),
         "customer": dict(gender="female", hat="none", hair="ponytail", suit="#2f8f8f", skin="#8d5a3b", hair_color="#1c181a", lips="#aa4646", blouse="#ffe9b0", tie="#f2b134")}
WHO = [(re.compile(r"\b(" + w + r")\b", re.I), r) for w, r in (
    (r"workers?|engineers?|mechanics?|builders?|carpenters?|employees?", "worker"), (r"chefs?|cooks?|bakers?|waiters?", "chef"), (r"soldiers?|troops|the army|marines?|sailors?|generals?", "soldier"), (r"police\w*|officers?|detectives?|guards?", "police"),
    (r"scientists?|chemists?|professors?|doctors?|researchers?|inventors?", "scientist"), (r"kings?|emperors?|princes?|sultans?", "king"), (r"cowboys?|farmers?|ranchers?", "cowboy"),
    (r"millionaires?|billionaires?|bankers?|investors?|owners?|landlords?", "rich"), (r"wife|woman|women|mother|daughter|sister|girlfriend|queen|actress", "woman"), (r"grandfather|old man|grandpa|father", "oldman"),
    (r"teenagers?|students?|young man|boys?|sons?|kids?|child(?:ren)?|pupils?", "youngman"), (r"customers?|shoppers?|clients?|buyers?|fans?", "customer"), (r"she", "woman"))]


def _twin(look):
    """The same person as a man or as a woman: same work, same clothes. A lonely stranger always is of the narrator's kind, so nobody hears a
    man's voice while only a woman is seen, or the other way round (owner, 30 Dec 2026)."""
    x = dict(look)
    if look["gender"] == "male":
        x.update(gender="female", hair="bun" if look.get("hair") == "none" or look.get("beard") else "ponytail", lips="#c43c50", mustache=False, beard=False, blouse="#faf4ec")
        if x.get("hat") == "top":
            x["hat"] = "none"
    else:
        x.update(gender="male", hair="short", tie="#33405a", mustache=look.get("hair") == "bun", skirt=False)
        for k in ("lips", "blouse"):
            x.pop(k, None)
    return x


TWINS = {f"{k}_{'f' if v['gender'] == 'male' else 'm'}": _twin(v) for k, v in ROLES.items()}
PEOPLE = {**ROLES, **TWINS}


def like(who, gender):
    """The role, played by a man or a woman."""
    if who not in ROLES or gender not in ("male", "female") or ROLES[who]["gender"] == gender:
        return who
    return "youngman" if (who, gender) == ("woman", "male") else "woman" if (who, gender) == ("oldman", "female") else f"{who}_{'f' if gender == 'female' else 'm'}"


# who stands opposite the main person when the words name nobody: somebody who belongs there (30 Dec 2026: a cook signed a contract in an
# office, a builder with a helmet quarrelled in a living room, and a teacher gave her clay to a millionaire instead of to children)
PARTNERS = (({"factory", "plant", "warehouse", "construction", "garage", "sawmill", "quarry", "port", "powerplant", "windfarm"}, ("worker", "rich", "worker_f")),
            ({"lab", "university", "hospital"}, ("scientist", "scientist_m", "youngman")), ({"restaurant", "kitchen"}, ("chef", "customer")),
            ({"store", "market", "mall", "showroom", "arcade", "gas"}, ("customer", "woman", "youngman")), ({"classroom", "schoolyard", "library"}, ("youngman", "customer")),
            ({"home", "bedroom", "suburb", "lawn", "garden", "beach", "village"}, ("woman", "oldman", "youngman")), ({"farm", "desert"}, ("cowboy", "oldman")))


def partner(place, how, rnd, last=""):
    pool = next((who for places, who in PARTNERS if place in places), None) if how != "deal" else None
    pool = [w for w in pool or ("rich", "oldman", "woman", "rich_f") if w != last]
    return rnd.choice(pool)


FOOD = re.compile(r"\b(cook\w*|chefs?|kitchens?|recipes?|bak(?:e|ed|ery|ers?|ing)|restaurants?|food|chicken|burgers?|pizzas?|cand(?:y|ies)|chocolates?|sauces?|soups?|cakes?|cookies?|bread|sandwich\w*|puddings?|fries|cream|noodles?|sugar)\b", re.I)


def hat_for(place, words):
    """The hat of a place, when the story gives a reason to wear it: nobody turns into a cook because she stands in her own kitchen."""
    if place == "kitchen" and not FOOD.search(re.sub(r"(?i)\bkitchens?\b", "", str(words or ""))):
        return None
    return HATS.get(place)


def spoken_place(text):
    """Places the words themselves ask for, the best first; [] when they say nothing about it."""
    return next((p for r, p in WORDS if r.search(str(text or ""))), [])


def person(text):
    """The kind of person a sentence is about, or ''."""
    return next((w for r, w in WHO if r.search(str(text or ""))), "")


MEN = re.compile(r"\b(he|his|him|brothers?|men|man|father|sons?|husband|grandfather|gentlem[ea]n|king|businessm[ea]n|salesm[ea]n)\b", re.I)
WOMEN = re.compile(r"\b(she|her|hers|wom[ea]n|wife|mother|sisters?|daughters?|girls?|girlfriend|grandmother|queen|actress|lad(?:y|ies)|businesswom[ea]n)\b", re.I)


OTHER_WOMAN = re.compile(r"\b(women|wife|mother|sisters?|daughters?|girls?|girlfriend|grandmother|queen|actress|ladies(?!['\u2019]? ?(?:rest|bath|wash)?(?:room|toilet))|another woman|a woman)\b", re.I)


def fits(who, text):
    """The same person, or one who does not contradict the sentence: 'the Michelin brothers' is not a picture of a woman."""
    text = str(text or "")
    men, women = bool(MEN.search(text)), bool(WOMEN.search(text))
    if who not in ROLES or men == women:
        return who
    if men and ROLES[who]["gender"] == "female":
        return "oldman" if who == "scientist" else who if person(text) == who else ""
    if women and ROLES[who]["gender"] == "male" and person(text) != who:
        return "woman"
    return who


def relevance(text):
    """How often a story touches the subject of every place: {place: points}."""
    out = {}
    for r, places in WORDS:
        n = len(r.findall(str(text or "")))
        if n:
            for k, p in enumerate(places):
                out[p] = out.get(p, 0) + min(n, 4) * (1.0 if k == 0 else 0.4)
    return out


def belongs(place, near="", story=None):
    """May this place appear here? near: the sentence and the description of its scene; story: relevance() of the whole script."""
    if place not in CONTEXT:
        return False
    weight = CONTEXT[place][0]
    if weight >= 5:
        return True
    if any(place in p for r, p in WORDS if r.search(str(near or ""))):
        return True
    return weight >= 2 and (story or {}).get(place, 0) > 0


class Tour:
    """Keeps the story moving: where was it, how long, what has been seen least, and what has to do with the story at all."""

    def __init__(self, rnd, home="office", story=None):
        self.rnd, self.seen, self.now, self.run, self.home, self.story = rnd, {}, "", 0, home, story or {}

    def _best(self, places):
        """The place with the most to do with the story that has been seen least; the order of the list breaks ties."""
        good = [p for p in places if belongs(p, "", self.story)] or [p for p in ("street", "headquarters", "store", "office") if p != self.now]
        return max(good, key=lambda p: (0.08 * CONTEXT[p][0] + 0.25 * min(4.0, self.story.get(p, 0)) - 0.75 * self.seen.get(p, 0), -good.index(p)))

    def step(self, wish=(), most=2, act="", fixed=False):
        """The place of the next shot. wish: places the words ask for (best first); most: shots in one place before it moves on."""
        wish = [p for p in wish if p in PLACES] or ([self.now] if self.now else [self.home])
        worn = self.seen.get(wish[0], 0) >= max(3, 0.16 * sum(self.seen.values()))          # (shown often enough: a neighbour of it that fits the story)
        stay = wish[0] != self.now or self.run < most
        place = wish[0] if fixed or (stay and not worn) else self._best([p for p in dict.fromkeys(wish[1:] + COUSINS.get(wish[0], "").split() + COUSINS.get(self.now, "").split()) if p != wish[0]])
        if act in ("travel", "run", "launch", "empty") and place not in OUTDOOR:
            place = self._best([p for p in COUSINS.get(place, "").split() + ["street", "suburb", "city"] if p in OUTDOOR])
        if act == "desk" and place not in INDOOR:
            place = self._best([p for p in COUSINS.get(place, "").split() + ["office", "home"] if p in INDOOR])
        self.run = self.run + 1 if place == self.now else 1
        self.now = place
        self.seen[place] = self.seen.get(place, 0) + 1
        return place
