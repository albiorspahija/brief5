"""Impostazioni di Brief5. Per cambiare fonti, voce o durata basta questo file."""

import os
from zoneinfo import ZoneInfo

TIMEZONE = ZoneInfo("Europe/Rome")
STORY_COUNT = 5
LOOKBACK_HOURS = 26
MAX_ITEMS_PER_FEED = 25
KEEP_DAYS = 7

# Il modello si cambia dalla variabile BRIEF5_MODEL del repository, senza toccare il codice.
MODEL = os.environ.get("BRIEF5_MODEL") or "claude-opus-5-6"

# (nome mostrato, indirizzo del feed, lingua). Le fonti italiane hanno la precedenza nei link.
FEEDS = [
    ("ANSA", "https://www.ansa.it/sito/notizie/mondo/mondo_rss.xml", "it"),
    ("Rai News", "https://www.rainews.it/rss/esteri", "it"),
    ("AGI", "https://www.agi.it/estero/rss", "it"),
    ("Il Post", "https://www.ilpost.it/mondo/feed/", "it"),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml", "en"),
    ("The Guardian", "https://www.theguardian.com/world/rss", "en"),
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml", "en"),
    ("Deutsche Welle", "https://rss.dw.com/rdf/rss-en-world", "en"),
    ("France 24", "https://www.france24.com/en/rss", "en"),
]

# Kokoro contiene più voci. In italiano: 35 è Sara, 36 è Nicola.
VOICE = "kokoro-multi-lang-v1_0"
VOICE_ID = 36
VOICE_URL = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/{VOICE}.tar.bz2"
VOICE_SPEED = 1.0

# A questa velocità la voce legge circa 145 parole al minuto.
PODCAST_WORDS = (900, 1250)
PODCAST_SECONDS = (300, 600)
