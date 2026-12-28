"""Scrive i file che app, widget e lettore podcast leggono."""

import json
import re
from datetime import datetime, timedelta
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from . import config
from .write import Story

EDITION = re.compile(r"\d{4}-\d{2}-\d{2}\.json")


def edition(stories: list[Story], now: datetime, mode: str, seconds: float, size: int) -> dict:
    date = now.date().isoformat()
    return {
        "version": 1,
        "date": date,
        "generated_at": now.isoformat(timespec="seconds"),
        "mode": mode,
        "stories": [{
            "title": s.title,
            "summary": s.summary,
            "url": s.articles[0].url,
            "source": s.articles[0].source,
            "published_at": datetime.fromtimestamp(s.articles[0].published, config.TIMEZONE).isoformat(),
            "other_sources": [{"source": a.source, "url": a.url} for a in s.articles[1:]],
        } for s in stories],
        "podcast": {"url": f"audio/{date}.mp3", "seconds": round(seconds), "bytes": size},
    }


def publish(data: dict, public: Path, base_url: str) -> None:
    days = public / "days"
    days.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=1)
    (days / f"{data['date']}.json").write_text(text, encoding="utf-8")
    prune(public, data["date"])
    editions = [json.loads(p.read_text(encoding="utf-8"))
                for p in sorted(days.iterdir(), reverse=True) if EDITION.fullmatch(p.name)]
    (public / "feed.xml").write_text(podcast_feed(editions, base_url), encoding="utf-8")
    # latest.json per ultimo: chi lo legge trova già tutto il resto al suo posto.
    (public / "latest.json").write_text(text, encoding="utf-8")


def prune(public: Path, today: str) -> None:
    oldest = (datetime.fromisoformat(today) - timedelta(days=config.KEEP_DAYS - 1)).date().isoformat()
    for folder, suffix in (("days", ".json"), ("audio", ".mp3")):
        for path in (public / folder).glob(f"????-??-??{suffix}"):
            if path.stem < oldest:
                path.unlink()


def podcast_feed(editions: list[dict], base_url: str) -> str:
    base = base_url.rstrip("/")
    items = []
    for e in editions:
        audio = f"{base}/{e['podcast']['url']}"
        notes = "\n".join(f"{s['title']} ({s['source']}): {s['url']}" for s in e["stories"])
        items.append(f"""<item><title>{escape('Brief5 del ' + '/'.join(reversed(e['date'].split('-'))))}</title>
<description>{escape(notes)}</description>
<pubDate>{format_datetime(datetime.fromisoformat(e['generated_at']))}</pubDate>
<guid isPermaLink="false">brief5-{e['date']}</guid>
<itunes:duration>{e['podcast']['seconds']}</itunes:duration>
<enclosure url={quoteattr(audio)} length="{e['podcast']['bytes']}" type="audio/mpeg"/></item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"><channel>
<title>Brief5</title><link>{escape(base)}/</link><language>it</language>
<description>Cinque notizie dal mondo, ogni mattina.</description>
<itunes:image href={quoteattr(base + '/icon-512.png')}/><itunes:explicit>false</itunes:explicit>
<itunes:category text="News"/><itunes:block>Yes</itunes:block>
{chr(10).join(items)}
</channel></rss>
"""
