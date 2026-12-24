"""3D sahne bilgisi - which places exist in the toy studio, what belongs there and who may stand in it.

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
RARE = {"moon", "graveyard", "castle", "village", "prison", "police", "snow", "desert", "stadium", "fair", "hospital", "camp", "quarry", "windfarm", "powerplant", "sawmill", "ship"}     # only when the words ask for them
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
         "customer": dict(gender="female", hat="none", hair="ponytail", suit="#2f8f8f", skin="#8d5a3b", hair_color="#1c181a", lips="#aa4646", blouse="#ffe9b0", tie="#f2b134")}
WHO = [(re.compile(r"\b(" + w + r")\b", re.I), r) for w, r in (
    (r"workers?|engineers?|mechanics?|builders?|carpenters?|employees?", "worker"), (r"chefs?|cooks?|bakers?|waiters?", "chef"), (r"police\w*|officers?|detectives?|guards?|soldiers?", "police"),
    (r"scientists?|chemists?|professors?|doctors?|researchers?|inventors?", "scientist"), (r"kings?|emperors?|princes?|sultans?", "king"), (r"cowboys?|farmers?|ranchers?", "cowboy"),
    (r"millionaires?|billionaires?|bankers?|investors?|owners?|landlords?", "rich"), (r"wife|woman|women|mother|daughter|sister|girlfriend|queen|actress|she", "woman"), (r"grandfather|old man|grandpa|father", "oldman"),
    (r"teenagers?|students?|young man|boys?|sons?|kids?", "youngman"), (r"customers?|shoppers?|clients?|buyers?|fans?", "customer"))]


def spoken_place(text):
    """Places the words themselves ask for, the best first; [] when they say nothing about it."""
    return next((p for r, p in WORDS if r.search(str(text or ""))), [])


def person(text):
    """The kind of person a sentence is about, or ''."""
    return next((w for r, w in WHO if r.search(str(text or ""))), "")


class Tour:
    """Keeps the story moving: where was it, how long, what has been seen least."""

    def __init__(self, rnd, home="office"):
        self.rnd, self.seen, self.now, self.run, self.home = rnd, {}, "", 0, home

    def _least(self, places):
        return min(places, key=lambda p: (self.seen.get(p, 0), places.index(p)))

    def step(self, wish=(), most=2, act="", fixed=False):
        """The place of the next shot. wish: places the words ask for (best first); most: shots in one place before it moves on."""
        wish = [p for p in wish if p in PLACES] or ([self.now] if self.now else [self.home])
        place = wish[0] if fixed or wish[0] != self.now or self.run < most else self._least(wish[1:] or [p for p in COUSINS.get(self.now, "street office").split() if p not in RARE] or ["street"])
        if act in ("travel", "run", "launch", "empty") and place not in OUTDOOR:
            out = [p for p in COUSINS.get(place, "").split() + ["street", "suburb", "city"] if p in OUTDOOR and p not in RARE]
            place = self._least(out[:4])
        if act == "desk" and place not in INDOOR:
            place = self._least([p for p in COUSINS.get(place, "").split() + ["office", "home"] if p in INDOOR and p not in RARE])
        self.run = self.run + 1 if place == self.now else 1
        self.now = place
        self.seen[place] = self.seen.get(place, 0) + 1
        return place
