"""Trend scout: which famous brands are people reading about right now?

Wikipedia publishes, for free, the 1,000 most-read English articles of every day. A brand in that list is in the
news, so a story about it gets search and recommendation traffic. We match the last 3 days against a list of
well-known brands (only famous brands, so a random trending article never becomes a video), and keep only
the ones whose views really jumped compared with the month before (Google is always popular, not news).
"""
import datetime
import requests

UA = {"User-Agent": "BoardroomTalesBot/1.0 (https://denizg0402-gif.github.io/boardroom-tales/)"}
TOP = "https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia/all-access/{y}/{m:02d}/{d:02d}"

# Wikipedia article title -> brand name. Famous with an English-speaking audience, with real business stories.
BRANDS = {
    "Apple Inc.": "Apple", "Microsoft": "Microsoft", "Google": "Google", "Alphabet Inc.": "Google",
    "Amazon (company)": "Amazon", "Meta Platforms": "Meta", "Facebook": "Facebook", "Instagram": "Instagram",
    "WhatsApp": "WhatsApp", "Netflix": "Netflix", "Tesla, Inc.": "Tesla", "SpaceX": "SpaceX", "Twitter": "Twitter",
    "X (social network)": "X / Twitter", "Nvidia": "Nvidia", "Intel": "Intel", "AMD": "AMD", "IBM": "IBM",
    "Samsung": "Samsung", "Samsung Electronics": "Samsung", "Sony": "Sony", "Nintendo": "Nintendo",
    "PlayStation": "PlayStation", "Xbox": "Xbox", "Nokia": "Nokia", "BlackBerry Limited": "BlackBerry",
    "Motorola": "Motorola", "Kodak": "Kodak", "Polaroid Corporation": "Polaroid", "Xerox": "Xerox",
    "Blockbuster LLC": "Blockbuster", "Toys \"R\" Us": "Toys R Us", "Sears": "Sears", "Kmart": "Kmart",
    "Walmart": "Walmart", "Target Corporation": "Target", "Costco": "Costco", "IKEA": "IKEA", "Lego": "LEGO",
    "The Lego Group": "LEGO", "Mattel": "Mattel", "Hasbro": "Hasbro", "Barbie": "Barbie",
    "The Walt Disney Company": "Disney", "Pixar": "Pixar", "Marvel Entertainment": "Marvel",
    "Warner Bros.": "Warner Bros", "Paramount Global": "Paramount", "Universal Pictures": "Universal",
    "Coca-Cola": "Coca-Cola", "The Coca-Cola Company": "Coca-Cola", "Pepsi": "Pepsi", "PepsiCo": "PepsiCo",
    "Red Bull": "Red Bull", "Starbucks": "Starbucks", "McDonald's": "McDonald's", "Burger King": "Burger King",
    "KFC": "KFC", "Subway (restaurant)": "Subway", "Taco Bell": "Taco Bell", "Wendy's": "Wendy's",
    "Domino's": "Domino's", "Pizza Hut": "Pizza Hut", "Chipotle Mexican Grill": "Chipotle", "Dunkin'": "Dunkin'",
    "Krispy Kreme": "Krispy Kreme", "Nestlé": "Nestlé", "Kellogg's": "Kellogg's", "Heinz": "Heinz",
    "Hershey Company": "Hershey", "Mars Inc.": "Mars", "Cadbury": "Cadbury", "Oreo": "Oreo",
    "Nike, Inc.": "Nike", "Adidas": "Adidas", "Puma (brand)": "Puma", "Reebok": "Reebok", "Under Armour": "Under Armour",
    "Levi Strauss & Co.": "Levi's", "Gap Inc.": "Gap", "Zara (retailer)": "Zara", "H&M": "H&M",
    "Shein": "Shein", "Temu": "Temu", "Louis Vuitton": "Louis Vuitton", "Gucci": "Gucci", "Chanel": "Chanel",
    "Hermès": "Hermès", "Rolex": "Rolex", "Ferrari": "Ferrari", "Lamborghini": "Lamborghini", "Porsche": "Porsche",
    "Ford Motor Company": "Ford", "General Motors": "General Motors", "Toyota": "Toyota", "Honda": "Honda",
    "Volkswagen": "Volkswagen", "BMW": "BMW", "Mercedes-Benz": "Mercedes-Benz", "Nissan": "Nissan",
    "Chrysler": "Chrysler", "Harley-Davidson": "Harley-Davidson", "Boeing": "Boeing", "Airbus": "Airbus",
    "Uber": "Uber", "Lyft": "Lyft", "Airbnb": "Airbnb", "WeWork": "WeWork", "Theranos": "Theranos", "FTX": "FTX",
    "Enron": "Enron", "Lehman Brothers": "Lehman Brothers", "Goldman Sachs": "Goldman Sachs",
    "JPMorgan Chase": "JPMorgan", "Berkshire Hathaway": "Berkshire Hathaway", "Visa Inc.": "Visa",
    "Mastercard": "Mastercard", "PayPal": "PayPal", "eBay": "eBay", "Alibaba Group": "Alibaba", "Spotify": "Spotify",
    "TikTok": "TikTok", "ByteDance": "ByteDance", "Snap Inc.": "Snapchat", "Snapchat": "Snapchat",
    "Reddit": "Reddit", "Pinterest": "Pinterest", "LinkedIn": "LinkedIn", "YouTube": "YouTube", "Zoom Video Communications": "Zoom",
    "Slack Technologies": "Slack", "OpenAI": "OpenAI", "ChatGPT": "ChatGPT", "Anthropic": "Anthropic",
    "Yahoo": "Yahoo", "AOL": "AOL", "MySpace": "Myspace", "Netscape": "Netscape", "Atari": "Atari", "Sega": "Sega",
    "Electronic Arts": "EA", "Activision Blizzard": "Activision", "Ubisoft": "Ubisoft", "Valve Corporation": "Valve",
    "Epic Games": "Epic Games", "Roblox": "Roblox", "Fortnite": "Fortnite", "Minecraft": "Minecraft",
    "GameStop": "GameStop", "AMC Theatres": "AMC", "Peloton Interactive": "Peloton", "GoPro": "GoPro",
    "Fitbit": "Fitbit", "Dyson (company)": "Dyson", "Tupperware Brands": "Tupperware", "Crocs": "Crocs",
    "Converse (shoe company)": "Converse", "Vans": "Vans", "Patagonia, Inc.": "Patagonia", "Supreme (brand)": "Supreme",
    "Victoria's Secret": "Victoria's Secret", "Abercrombie & Fitch": "Abercrombie & Fitch", "Bed Bath & Beyond": "Bed Bath & Beyond",
    "Johnson & Johnson": "Johnson & Johnson", "Pfizer": "Pfizer", "Procter & Gamble": "Procter & Gamble",
    "Unilever": "Unilever", "Gillette": "Gillette", "Colgate-Palmolive": "Colgate", "3M": "3M",
    "General Electric": "General Electric", "Siemens": "Siemens", "Philips": "Philips", "Panasonic": "Panasonic",
    "Huawei": "Huawei", "Xiaomi": "Xiaomi", "TSMC": "TSMC", "ASML Holding": "ASML", "Qualcomm": "Qualcomm",
    "Oracle Corporation": "Oracle", "Salesforce": "Salesforce", "Adobe Inc.": "Adobe", "Dell": "Dell",
    "HP Inc.": "HP", "Hewlett-Packard": "HP", "Lenovo": "Lenovo", "Canon Inc.": "Canon", "Nikon": "Nikon",
    "FedEx": "FedEx", "United Parcel Service": "UPS", "DHL": "DHL", "Delta Air Lines": "Delta",
    "American Airlines": "American Airlines", "United Airlines": "United Airlines", "Southwest Airlines": "Southwest",
    "Pan Am": "Pan Am", "Concorde": "Concorde", "Hilton Hotels & Resorts": "Hilton", "Marriott International": "Marriott",
    "Rolls-Royce Motor Cars": "Rolls-Royce", "Aston Martin": "Aston Martin", "Jaguar Cars": "Jaguar",
    "Budweiser": "Budweiser", "Heineken": "Heineken", "Guinness": "Guinness", "Jack Daniel's": "Jack Daniel's",
    "Marlboro": "Marlboro", "Monster Beverage": "Monster Energy", "Gatorade": "Gatorade", "Dr Pepper": "Dr Pepper",
    "Sprite (drink)": "Sprite", "Fanta": "Fanta", "Lay's": "Lay's", "Pringles": "Pringles", "Doritos": "Doritos",
    "Ben & Jerry's": "Ben & Jerry's", "Häagen-Dazs": "Häagen-Dazs", "Tiffany & Co.": "Tiffany",
    "De Beers": "De Beers", "Kodak Brownie": "Kodak", "Sony Walkman": "Walkman", "IPhone": "iPhone", "IPod": "iPod",
    "Macintosh": "Mac", "Windows": "Windows", "Android (operating system)": "Android", "Wikipedia": "Wikipedia",
    "Vine (service)": "Vine", "Quibi": "Quibi", "Juicero": "Juicero", "Segway": "Segway", "Zune": "Zune",
}


PER = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
       "{title}/daily/{a}/{b}")
SPIKE = 1.6  # recent daily views at least 1.6x the month before = really in the news, not just always popular


def _daily(title, start, end, get):
    r = get(PER.format(title=requests.utils.quote(title.replace(" ", "_"), safe=""), a=start.strftime("%Y%m%d"),
                       b=end.strftime("%Y%m%d")), headers=UA, timeout=20)
    if r.status_code != 200:
        return []
    return [int(i.get("views") or 0) for i in r.json().get("items", [])]


def trending_brands(days=3, today=None, get=requests.get, max_check=10):
    """[(brand, ratio)] famous brands among Wikipedia's most-read articles of the last `days` days whose views
    jumped compared with the month before (always-popular pages like Google are left out)."""
    today = today or datetime.date.today()
    views, titles = {}, {}
    for k in range(1, days + 1):
        day = today - datetime.timedelta(days=k)
        try:
            r = get(TOP.format(y=day.year, m=day.month, d=day.day), headers=UA, timeout=20)
            if r.status_code != 200:
                continue
            arts = r.json()["items"][0]["articles"]
        except (requests.RequestException, ValueError, KeyError, IndexError):
            continue
        for a in arts:
            title = str(a.get("article", "")).replace("_", " ")
            if title in BRANDS:
                b = BRANDS[title]
                views[b] = views.get(b, 0) + int(a.get("views") or 0)
                titles.setdefault(b, title)
    out = []
    for b, _ in sorted(views.items(), key=lambda x: -x[1])[:max_check]:
        try:
            month = _daily(titles[b], today - datetime.timedelta(days=days + 31), today - datetime.timedelta(
                days=days + 1), get)
            recent = _daily(titles[b], today - datetime.timedelta(days=days), today - datetime.timedelta(days=1), get)
        except (requests.RequestException, ValueError, KeyError):
            continue
        if len(month) < 10 or not recent:
            continue
        base = sum(month) / len(month)
        ratio = (sum(recent) / len(recent)) / max(1.0, base)
        if ratio >= SPIKE:
            out.append((b, round(ratio, 1)))
    return sorted(out, key=lambda x: -x[1])[:3]


def studio_hint():
    """What YouTube Studio's Trends tab showed for our audience (typed in by hand in story_seeds)."""
    import story_seeds
    if not story_seeds.trending_now():
        return ""
    return ("PEOPLE ARE SEARCHING YOUTUBE FOR: " + "; ".join(story_seeds.TRENDING_SEARCHES) + ". Prefer a "
            "true, famous story that answers one of these searches, when one fits today's angle.\n")


def hint(used_brands=()):
    """One line for the story scout, or '' when nothing famous is trending."""
    return _wiki_hint(used_brands) + studio_hint()


def _wiki_hint(used_brands=()):
    try:
        tr = [(b, v) for b, v in trending_brands() if b.lower() not in {u.lower() for u in used_brands}]
    except Exception as e:  # noqa: BLE001  (trends are a bonus, never a reason to fail)
        print("trend scout skipped:", str(e)[:80])
        return ""
    if not tr:
        return ""
    print("Trending brands on Wikipedia:", ", ".join(f"{b} (x{v} views)" for b, v in tr))
    return ("IN THE NEWS THIS WEEK: " + ", ".join(b for b, _ in tr) + ". At most ONE of your candidates may be "
            "about one of these brands, and only with a famous, well-documented true story (people searching "
            "for the brand will find it). Never invent or stretch a story to fit.\n")
