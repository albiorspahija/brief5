"""Edizione ridotta: riporta titoli e sommari delle testate italiane, senza riscriverli.

Si usa quando manca la chiave di Claude o quando il servizio non risponde, così al mattino
le notizie ci sono comunque."""

import re
from collections import defaultdict

from . import config
from .collect import Article
from .write import Story

STOPWORDS = set("the and for with from that this after over into about dalla dalle dello della delle degli nella nelle "
                "sulla sulle contro dopo sono stato stata anche oltre come says said will have has are was were "
                "attacco attacchi attack attacks guerra morti presidente president presidenziali presidential "
                "prima nuovo governo leader ministro minister".split())
LIVE = re.compile(r"\b(diretta|live|replay)\b|/maratona/", re.IGNORECASE)
SUMMARY_CHARS = 350
HOT_SOURCES = 4


def keywords(text: str) -> set[str]:
    words = re.findall(r"[^\W\d_]{4,}", text.lower())
    # Le prime quattro lettere avvicinano le forme dello stesso nome (Cuba e cubani, Finlandia e Finland).
    return {w[:4] for w in words if w not in STOPWORDS}


def select_basic(articles: list[Article]) -> list[Story]:
    words = {a.id: keywords(a.title) for a in articles}
    sources = defaultdict(set)
    for a in articles:
        for word in words[a.id]:
            sources[word].add(a.source)
    # Un nome nei titoli di molte testate segna il fatto del giorno: basta quello per riconoscerlo.
    hot = {word for word, names in sources.items() if len(names) >= HOT_SOURCES}
    # Un titolo può dire "raid sull'Avana" senza nominare Cuba: per i nomi del giorno conta anche il sommario.
    hot_words = {a.id: keywords(f"{a.title} {a.description}") & hot for a in articles}

    def same_event(a: Article, b: Article) -> bool:
        return len(words[a.id] & words[b.id]) >= 2 or bool(hot_words[a.id] & hot_words[b.id])

    def coverage(article: Article) -> int:
        return len({a.source for a in articles if same_event(a, article)})

    candidates = [a for a in articles if a.lang == "it" and len(a.description) >= 40
                  and not LIVE.search(f"{a.title} {a.url}")]
    candidates.sort(key=lambda a: (coverage(a), len(a.description) >= 150, a.published), reverse=True)
    chosen: list[Article] = []
    for article in candidates:
        if not any(same_event(article, c) for c in chosen):
            chosen.append(article)
        if len(chosen) == config.STORY_COUNT:
            break
    return [Story(a.title, shorten(a), f"{sentence(a.title)} {sentence(shorten(a))} Lo riporta {a.source}.", [a])
            for a in chosen]


def shorten(article: Article) -> str:
    """Tiene solo frasi intere del sommario, senza la sigla iniziale della testata."""
    text = re.sub(rf"^{re.escape(article.source)}\s*-\s*", "", article.description)
    if len(text) <= SUMMARY_CHARS:
        return text
    head = text[:SUMMARY_CHARS]
    end = max(head.rfind(mark) for mark in (". ", "! ", "? "))
    return head[:end + 1] if end > 80 else head.rsplit(" ", 1)[0] + "…"


def sentence(text: str) -> str:
    text = text.strip()
    return text if text.endswith((".", "!", "?", "…")) else text + "."
