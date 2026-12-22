"""News of the last 24 hours, by section, with articles on the same story grouped."""
import html
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from functools import partial

from recap.http import fetch
from recap.runner import run_all

FEEDS = {
    "macro_markets": {
        "Federal Reserve": "https://www.federalreserve.gov/feeds/press_all.xml",
        "ECB": "https://www.ecb.europa.eu/rss/press.html",
        "CNBC Economy": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258",
        "CNBC Top News": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114",
        "CNBC Finance": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664",
        "FT Markets": "https://www.ft.com/markets?format=rss",
        "WSJ Markets": "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain",
        "MarketWatch": "https://feeds.content.dowjones.io/public/rss/mw_bulletins",
        "BBC Business": "https://feeds.bbci.co.uk/news/business/rss.xml",
    },
    "crypto": {
        "The Block": "https://www.theblock.co/rss.xml",
        "DL News": "https://www.dlnews.com/arc/outboundfeeds/rss/",
        "The Defiant": "https://thedefiant.io/api/feed",
        "Decrypt": "https://decrypt.co/feed",
        "Cointelegraph": "https://cointelegraph.com/rss",
    },
    "deals": {
        "FT M&A": "https://www.ft.com/mergers-acquisitions?format=rss",
        "Crunchbase News": "https://news.crunchbase.com/feed/",
        "TechCrunch Venture": "https://techcrunch.com/category/venture/feed/",
        "Sifted": "https://sifted.eu/feed",
        "EU-Startups": "https://www.eu-startups.com/feed/",
    },
    "tech": {
        "TechCrunch": "https://techcrunch.com/feed/",
        "Ars Technica": "https://feeds.arstechnica.com/arstechnica/index",
        "The Verge": "https://www.theverge.com/rss/index.xml",
    },
    "security": {
        "BleepingComputer": "https://www.bleepingcomputer.com/feed/",
        "The Record": "https://therecord.media/feed",
        "The Hacker News": "https://feeds.feedburner.com/TheHackersNews",
        "Krebs on Security": "https://krebsonsecurity.com/feed/",
    },
}
HACKER_NEWS = "https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=30"
LLAMA_HACKS = "https://api.llama.fi/hacks"
CISA_KEV = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"

DAY = 86_400
MAX_STORIES = 100
STOPWORDS = set(
    "the and for with from that this after over into its has have are was will what why how "
    "new says said amid more than about their his her you your not but out off can could may".split()
)


def plain(text: str | None, limit: int = 200) -> str:
    """Strip HTML and cut long summaries."""
    text = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    text = " ".join(html.unescape(text).split())
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def parse_date(text: str) -> float:
    text = text.strip()
    try:
        when = datetime.fromisoformat(text)  # Atom feeds
    except ValueError:
        when = parsedate_to_datetime(text)  # RSS feeds
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.timestamp()


def parse_feed(text: str, source: str) -> list[dict]:
    """Read RSS and Atom alike by ignoring XML namespaces."""
    articles = []
    for node in ET.fromstring(text.lstrip("\ufeff \r\n\t").encode()).iter():
        if node.tag.split("}")[-1] not in {"item", "entry"}:
            continue
        fields: dict[str, str] = {}
        for child in node:
            name = child.tag.split("}")[-1]
            value = "".join(child.itertext()).strip()
            if name == "link" and not value and child.get("rel", "alternate") == "alternate":
                value = child.get("href", "")
            if value:
                fields.setdefault(name, value)
        date = fields.get("pubDate") or fields.get("published") or fields.get("updated") or fields.get("date")
        if not (date and fields.get("title") and fields.get("link")):
            continue
        articles.append({
            "source": source,
            "title": plain(fields["title"]),
            "summary": plain(fields.get("description") or fields.get("summary")),
            "url": fields["link"],
            "published": parse_date(date),
        })
    if not articles:
        raise ValueError("no dated article in this feed")
    return articles


def keywords(title: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", title.lower())
    return {w for w in words if len(w) > 2 and w not in STOPWORDS}


def same_story(a: set[str], b: set[str]) -> bool:
    shared = len(a & b)
    return shared >= 3 and shared / min(len(a), len(b)) >= 0.5


def group_stories(articles: list[dict]) -> list[dict]:
    """Put articles with close titles together: many sources usually means a bigger story."""
    groups: list[list[dict]] = []
    for article in sorted(articles, key=lambda a: a["published"], reverse=True):
        words = keywords(article["title"])
        for group in groups:
            # Compare with the first article only, so that groups cannot drift.
            if article["url"] == group[0]["url"] or same_story(words, keywords(group[0]["title"])):
                group.append(article)
                break
        else:
            groups.append([article])
    groups.sort(key=lambda g: len({a["source"] for a in g}), reverse=True)
    return [
        {
            "title": group[0]["title"],
            "summary": group[0]["summary"],
            "published": datetime.fromtimestamp(group[0]["published"], timezone.utc).isoformat(),
            "links": {a["source"]: a["url"] for a in reversed(group)},
        }
        for group in groups[:MAX_STORIES]
    ]


def read_feed(source: str, url: str) -> list[dict]:
    articles = parse_feed(fetch(url), source)
    # A dead feed still answers with old articles, so it would fail silently.
    if max(a["published"] for a in articles) < time.time() - 30 * DAY:
        raise ValueError("no article for 30 days, this feed looks dead")
    return articles


def hacker_news() -> list[dict]:
    hits = json.loads(fetch(HACKER_NEWS))["hits"]
    return [
        {
            "title": hit["title"],
            "points": hit["points"],
            "url": hit.get("url") or f"https://news.ycombinator.com/item?id={hit['objectID']}",
        }
        for hit in sorted(hits, key=lambda h: h["points"], reverse=True)[:15]
    ]


def crypto_hacks(now: float | None = None) -> list[dict]:
    # Dated by day and often added late, so look back three days.
    limit = (now or time.time()) - 3 * DAY
    return [
        {
            "name": hack["name"],
            "date": datetime.fromtimestamp(hack["date"], timezone.utc).date().isoformat(),
            "amount_usd": hack["amount"],
            "chains": hack["chain"],
            "technique": hack["technique"],
            "description": plain(hack.get("description"), 500),
            "url": hack["source"],
        }
        for hack in json.loads(fetch(LLAMA_HACKS))
        if hack["date"] >= limit
    ]


def exploited_vulnerabilities(now: float | None = None) -> list[dict]:
    limit = datetime.fromtimestamp((now or time.time()) - 2 * DAY, timezone.utc).date().isoformat()
    return [
        {
            "cve": v["cveID"],
            "product": f"{v['vendorProject']} {v['product']}",
            "description": plain(v["shortDescription"]),
            "added": v["dateAdded"],
        }
        for v in json.loads(fetch(CISA_KEV))["vulnerabilities"]
        if v["dateAdded"] >= limit
    ]


def collect() -> dict:
    now = time.time()
    feeds = {
        (section, source): partial(read_feed, source, url)
        for section, sources in FEEDS.items()
        for source, url in sources.items()
    }
    results = run_all(feeds, workers=8)
    news: dict = {"stories": {}, "failed_sources": {}}
    for section in FEEDS:
        recent = []
        for (its_section, source), result in results.items():
            if its_section != section:
                continue
            if result["ok"]:
                recent += [a for a in result["data"] if now - DAY <= a["published"] <= now + 3600]
            else:
                news["failed_sources"][source] = result["error"]
        news["stories"][section] = group_stories(recent)
    return news | run_all({
        "hacker_news": hacker_news,
        "crypto_hacks": crypto_hacks,
        "exploited_vulnerabilities": exploited_vulnerabilities,
    })


if __name__ == "__main__":
    print(json.dumps(collect(), indent=2, ensure_ascii=False))
