"""Avvio: python -m pipeline --public out --base-url https://utente.github.io/brief5"""

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

import anthropic

from . import audio, config
from .basic import select_basic
from .collect import collect
from .publish import edition, publish
from .write import Writer, write_stories

log = logging.getLogger("brief5")


def read_latest(public: Path) -> dict:
    try:
        return json.loads((public / "latest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def choose(articles, previous):
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            stories = write_stories(articles, Writer(), previous)
            if len(stories) == config.STORY_COUNT:
                return stories, "full"
            log.warning("solo %d notizie hanno superato i controlli", len(stories))
        except (anthropic.APIError, RuntimeError, ValueError) as error:
            log.warning("Claude non disponibile: %s", error)
    else:
        log.warning("ANTHROPIC_API_KEY non impostata")
    return select_basic(articles), "basic"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--public", type=Path, default=Path("out"))
    parser.add_argument("--voices", type=Path, default=Path("voices"))
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--force", action="store_true", help="rigenera anche se l'edizione di oggi c'è già")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    now = datetime.now(config.TIMEZONE)
    today = now.date().isoformat()
    latest = read_latest(args.public)
    # Un'edizione ridotta si ritenta: magari Claude ora risponde.
    if not args.force and latest.get("date") == today and latest.get("mode") == "full":
        log.info("l'edizione di oggi è già pronta")
        return 0

    articles = collect()
    previous = [s["title"] for s in latest.get("stories", [])] if latest.get("date") != today else []
    stories, mode = choose(articles, previous)
    if len(stories) < config.STORY_COUNT:
        log.error("trovate solo %d notizie: resta online l'edizione precedente", len(stories))
        return 1

    target = args.public / "audio" / f"{today}.mp3"
    seconds = audio.synthesize(audio.script(stories, now), args.voices, target)
    low, high = config.PODCAST_SECONDS
    if mode == "full" and not low <= seconds <= high:
        log.warning("podcast di %d secondi, fuori dall'intervallo previsto", seconds)
    publish(edition(stories, now, mode, seconds, target.stat().st_size), args.public, args.base_url)
    log.info("edizione %s (%s), podcast di %.1f minuti", today, mode, seconds / 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
