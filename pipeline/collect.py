"""Raccolta: legge i feed delle fonti e scarica il testo degli articoli scelti."""

import calendar
import html
import logging
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import urlsplit

import feedparser
import trafilatura

from . import config

log = logging.getLogger("brief5")
USER_AGENT = "Mozilla/5.0 (compatible; Brief5/1.0; personal daily news digest)"
MAX_BYTES = 5_000_000


@dataclass
class Article:
    id: str
    source: str
    lang: str
    title: str
    description: str
    url: str
    published: float
    text: str = ""

    @property
    def material(self) -> str:
        """Tutto ciò che la fonte dice: è l'unica base ammessa per i testi."""
        return "\n".join(p for p in (self.title, self.description, self.text) if p)


def download(url: str) -> bytes:
    if urlsplit(url).scheme != "https":
        raise ValueError(f"indirizzo non https: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read(MAX_BYTES)


def clean(value: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", value or ""))).strip()


def parse_feed(data: bytes, source: str, lang: str, now: float) -> list[Article]:
    oldest = now - config.LOOKBACK_HOURS * 3600
    articles = []
    for entry in feedparser.parse(data).entries:
        stamp = entry.get("published_parsed") or entry.get("updated_parsed")
        url, title = entry.get("link", ""), clean(entry.get("title", ""))
        if not stamp or not title or not url.startswith(("https://", "http://")):
            continue
        published = calendar.timegm(stamp)
        # Un'ora di tolleranza per gli orologi delle fonti.
        if not oldest <= published <= now + 3600:
            continue
        articles.append(Article("", source, lang, title, clean(entry.get("summary", ""))[:600],
                                url.replace("http://", "https://", 1), published))
    articles.sort(key=lambda a: a.published, reverse=True)
    return articles[:config.MAX_ITEMS_PER_FEED]


def collect(now: float | None = None) -> list[Article]:
    now = now or time.time()

    def read(feed):
        source, url, lang = feed
        try:
            found = parse_feed(download(url), source, lang, now)
        except Exception as error:  # una fonte irraggiungibile non deve fermare le altre
            log.warning("%s non disponibile: %s", source, error)
            return []
        log.info("%s: %d articoli recenti", source, len(found))
        return found

    with ThreadPoolExecutor(8) as pool:
        batches = list(pool.map(read, config.FEEDS))
    articles, seen = [], set()
    for article in (a for batch in batches for a in batch):
        # ANSA pubblica più volte lo stesso lancio con indirizzi diversi.
        keys = {article.url, (article.source, article.title)}
        if not keys & seen:
            seen |= keys
            article.id = f"a{len(articles) + 1}"
            articles.append(article)
    return articles


def fetch_texts(articles: list[Article]) -> None:
    def read(article):
        try:
            article.text = trafilatura.extract(download(article.url), include_comments=False) or ""
        except Exception as error:
            log.warning("testo non disponibile per %s: %s", article.url, error)

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(read, articles))
