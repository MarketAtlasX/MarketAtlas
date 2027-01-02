"""Deterministic headline extraction. Never infer a market move from a mention."""
import json
import re
from pathlib import Path

POINTS = json.loads(Path(__file__).with_name("country_points.json").read_text())["countries"]
POINTS.update({"SS": ["South Sudan", 7.86, 29.69], "TR": ["Türkiye", 38.96, 35.24]})
ALIASES = {row[0].casefold(): code for code, row in POINTS.items()}
for code, names in {
    "US": ["USA", "U.S.", "American", "Federal Reserve", "United States of America"],
    "GB": ["UK", "British", "Britain"], "AE": ["UAE", "Emirati"],
    "TD": ["Chadian", "N’Djamena", "N'Djamena"], "SD": ["Sudanese"],
    "IL": ["Israeli", "Israelis"], "IR": ["Iranian", "Tehran"],
    "PS": ["Palestine", "Gaza", "West Bank", "Palestinian", "Palestinians"],
    "UA": ["Ukrainian", "Kyiv"], "RU": ["Russian", "Moscow"],
    "CN": ["Chinese", "Beijing"], "TW": ["Taiwanese"], "JP": ["Japanese"],
    "KR": ["South Korean"], "KP": ["North Korean"], "IN": ["Indian"],
    "TR": ["Turkey", "Turkish"], "DE": ["German"], "FR": ["French"],
    "SA": ["Saudi"], "LB": ["Lebanese", "Beirut"], "CD": ["DR Congo", "DRC"],
    "VN": ["Vietnam"], "CZ": ["Czechia"], "VE": ["Venezuelan"],
    "CO": ["Colombian"], "PK": ["Pakistani"], "BD": ["Bangladeshi"],
}.items():
    if code in POINTS:
        ALIASES.update({name.casefold(): code for name in names})
_pattern = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(ALIASES, key=len, reverse=True))) + r")(?!\w)", re.I)


def country_for(query):
    return ALIASES.get((query or "").strip().casefold())


def countries(text):
    found = [(m.start(), ALIASES[m.group().casefold()]) for m in _pattern.finditer(text)]
    found.extend((m.start(), "US") for m in re.finditer(r"\bUS\b", text))
    return list(dict.fromkeys(code for _, code in sorted(found)))


# Each rule names the observed subject and a conditional channel for further research.
CHANNELS = [
    (r"energy bills|electricity prices|gas prices", "Household energy costs", "Higher bills may reduce disposable income for other purchases"),
    (r"oil|crude|opec|hormuz|refiner(?:y|ies)|petroleum", "Oil supply", "Crude availability may change refiners’ input costs"),
    (r"shipping|freight|red sea|suez|port closures?", "Shipping routes", "Diversions may raise transit times and freight costs"),
    (r"tariffs?|import duties|export bans?|sanctions?|embargo", "Trade restrictions", "Import costs or access to suppliers may change"),
    (r"semiconductors?|chips?|tsmc|nvidia|asml", "Chip supply chain", "Changes in chip availability can affect electronics production"),
    (r"inflation|interest rates?|rate cuts?|federal reserve|central bank|fomc", "Monetary policy", "Changing rate expectations may affect bond yields and financing costs"),
    (r"missiles?|airstrikes?|strikes? on|bombs?|drone strikes?|ceasefire|war|military|bombing|armed conflict|attacks?|strikes on", "Regional security", "A change in conflict risk may alter insurance costs for trade routes"),
    (r"floods?|storms?|hurricanes?|earthquakes?|wildfires?|drought", "Physical disruption", "Damage to infrastructure may delay production and deliveries"),
]
COMPANIES = {"Nvidia": "NVDA", "Tesla": "TSLA", "Microsoft": "MSFT", "TSMC": "TSM",
             "Apple Inc": "AAPL", "ASML": "ASML", "ExxonMobil": "XOM", "Alphabet Inc": "GOOGL"}


def analyze(title, source, url, published, extra_codes=(), related=()):
    codes = list(dict.fromkeys(countries(title) + list(extra_codes)))
    symbols = [symbol for name, symbol in COMPANIES.items()
               if re.search(r"\b" + re.escape(name) + r"\b", title, re.I)]
    channels = []
    for pattern, subject, mechanism in CHANNELS:
        match = re.search(r"\b(?:" + pattern + r")\b", title, re.I)
        if match:
            channels.append({"trigger": match.group(), "subject": subject, "mechanism": mechanism})
    checks = {"publisher": bool(source), "source link": url.startswith("https://"),
              "publication date": bool(published), "country": bool(codes),
              "company or topic": bool(symbols or channels), "similar independent headline": bool(related)}
    return {
        "country_codes": codes, "companies": symbols, "channels": channels[:2],
        "checks": [k for k, v in checks.items() if v],
        "coverage": round(sum(checks.values()) / len(checks), 3), "related": list(related),
    }


def related_reports(article, batch):
    """Require shared geography and distinctive title terms across publishers."""
    from urllib.parse import urlsplit
    from datetime import datetime

    def tokens(item):
        return set(re.findall(r"[a-z]{4,}", item["title"].lower())) - {
            "after", "over", "from", "with", "that", "this", "says", "what", "news",
            "live", "into", "amid", "more", "will", "have", "than", "their", "about",
        }

    def domain(item):
        return urlsplit(item["url"]).hostname

    terms = tokens(article)
    places = set(countries(article["title"]))
    related = {}
    for other in batch:
        if domain(article) == domain(other) or not places.intersection(countries(other["title"])):
            continue
        delta = datetime.fromisoformat(article["seendate"]) - datetime.fromisoformat(other["seendate"])
        if abs(delta.total_seconds()) > 86400:
            continue
        other_terms = tokens(other)
        shared = len(terms & other_terms)
        if shared >= 3 and shared / len(terms | other_terms) >= 0.35:
            related[domain(other)] = {key: other[key] for key in ("url", "title", "domain", "seendate")}
    return list(related.values())[:3]


def reported_link(title, source, url):
    """Extract an explicit publisher claim. Chronology alone never makes an edge."""
    if not url.startswith("https://") or "?" in title:
        return None
    match = re.search(r"\b(in response to|due to|because of|caused by|leads? to|causes|triggers|kills? \d+|leaves? \d+)\b", title, re.I)
    if not match:
        return None
    before, after = title[:match.start()].strip(), title[match.end():].strip()
    verb = match.group()
    if len(before) < 4 or re.search(r"\b(no|not|might|could|would|may|if|denies|deny)\b", before, re.I):
        return None
    if verb.lower() in {"in response to", "due to", "because of", "caused by"}:
        cause, effect = after, before
    else:
        cause, effect = before, title[match.start():]
    if len(cause) < 4 or len(effect) < 4:
        return None
    return {"kind": "reported", "source": cause, "source_type": "event",
            "target": effect, "target_type": "event", "source_url": url,
            "evidence_ref": f"{source} · “{verb}”"}
