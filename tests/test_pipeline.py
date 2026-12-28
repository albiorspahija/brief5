import json
import time
from datetime import datetime, timedelta
from email.utils import formatdate
from xml.etree import ElementTree

import pytest

from pipeline import audio, basic, checks, collect, config, publish, write
from pipeline.collect import Article

NOW = datetime(2026, 12, 28, 5, 20, tzinfo=config.TIMEZONE)


def article(n, source="ANSA", lang="it", title=None, text="Il governo ha stanziato 12.500 euro per tre città. " * 40):
    return Article(f"a{n}", source, lang, title or f"Titolo numero {n} su un fatto", "Una descrizione abbastanza lunga del fatto.",
                   f"https://example.com/{n}", NOW.timestamp(), text)


def feed(items):
    body = "".join(f"<item><title>{t}</title><link>{u}</link><description>{d}</description>"
                   f"<pubDate>{formatdate(when)}</pubDate></item>" for t, u, d, when in items)
    return f'<?xml version="1.0"?><rss version="2.0"><channel>{body}</channel></rss>'.encode()


def test_feed_keeps_only_recent_clean_items():
    now = time.time()
    data = feed([("Nuova &amp;amp; vera", "http://example.com/1", "&lt;p&gt;Testo&lt;/p&gt;", now - 3600),
                 ("Vecchia", "https://example.com/2", "x", now - 3 * 86400),
                 ("Pericolosa", "javascript:alert(1)", "x", now)])
    [only] = collect.parse_feed(data, "ANSA", "it", now)
    assert (only.title, only.description, only.url) == ("Nuova & vera", "Testo", "https://example.com/1")


def test_one_broken_source_does_not_stop_the_others(monkeypatch):
    def download(url):
        if "ansa" in url:
            raise OSError("irraggiungibile")
        return feed([("Un titolo", url, "Testo", time.time())])
    monkeypatch.setattr(collect, "download", download)
    assert len(collect.collect()) == len(config.FEEDS) - 1


@pytest.mark.parametrize("text,material,bad", [
    ("12.500 persone", "12,500 people", []),
    ("3,5 miliardi", "3.5 billion", []),
    ("35 miliardi", "3.5 billion", ["35"]),
    ("7 morti", "seven people died", []),
    ("26 minatori e 38 case", "Ventisei minatori, trentotto case", []),
    ("21 people", "twenty-one people", []),
    ("8 morti", "seven people died", ["8"]),
])
def test_numbers_must_come_from_the_sources(text, material, bad):
    assert checks.unsupported_numbers(text, material) == bad


def test_quotes_must_be_literal():
    material = "Il ministro ha detto: “Non cambieremo idea” ieri sera."
    assert checks.missing_quotes(['ha detto: "Non cambieremo idea"'], material) == []
    assert checks.missing_quotes(["Il ministro ha cambiato idea ieri"], material)


class FakeWriter(write.Writer):
    """Risponde al posto di Claude con bozze preparate."""

    def __init__(self, broken=()):
        self.broken, self.requests = set(broken), []

    def ask(self, system, prompt, schema, effort):
        self.requests.append(prompt)
        if schema is write.Selection:
            return write.Selection(picks=[write.Pick(topic=str(n), article_ids=[f"a{n}", "inventato"]) for n in range(1, 9)])
        wrong = any(f"numero {n} " in prompt for n in self.broken)
        return write.Draft(title="Un titolo corretto e chiaro", summary=f"Sono stati stanziati {999 if wrong else 12500} euro.",
                           podcast="Il governo ha stanziato i fondi, scrive ANSA.",
                           quotes=["Il governo ha stanziato 12.500 euro"] * 3)


def test_reserves_replace_stories_that_fail_the_checks(monkeypatch):
    monkeypatch.setattr(write, "fetch_texts", lambda articles: None)
    writer = FakeWriter(broken=[2])
    stories = write.write_stories([article(n) for n in range(1, 9)], writer, ["Notizia di ieri"])
    assert [s.articles[0].id for s in stories] == ["a1", "a3", "a4", "a5", "a6"]
    assert "Notizia di ieri" in writer.requests[0]
    assert any("il numero 999 non compare" in r for r in writer.requests)


def test_basic_edition_uses_italian_sources_and_distinct_events():
    titles = ["Terremoto Giappone Hokkaido", "Elezioni Brasile Lula", "Vertice Bruxelles bilancio", "Alluvione Bangladesh Dacca",
              "Tregua Sudan Khartum", "Sciopero Francia ferrovie"]
    items = [article(n, title=t) for n, t in enumerate(titles, 1)]
    for a in items:
        a.description = f"{a.title} secondo le autorità locali."
    twin = article(20, "AGI", title="Terremoto Giappone, scosse Hokkaido")
    foreign = article(21, "BBC News", "en", title="Hokkaido terremoto Giappone")
    stories = basic.select_basic([*items, twin, foreign])
    assert len(stories) == 5
    assert all(s.articles[0].lang == "it" for s in stories)
    assert sum("Hokkaido" in s.title for s in stories) == 1


def test_basic_edition_merges_word_forms_and_skips_live_pages():
    items = [article(1, title="Raid sulla capitale di Cuba"), article(2, "Il Post", title="I leader cubani colti di sorpresa"),
             article(3, "AGI", title="Diretta: Cuba, le ultime notizie"), article(4, "BBC News", "en", title="Strikes on Cuba explained"),
             article(5, "France 24", "en", title="Cuba breaks ties"), article(6, "AGI", title="Esuli in festa a Miami")]
    items[-1].description = "Immigrati cubani in strada in Florida dopo il raid."
    assert len(basic.select_basic(items)) == 1


def test_long_summaries_end_with_a_whole_sentence():
    a = article(1, "AGI")
    a.description = "AGI - " + "Una frase intera di prova sul fatto del giorno. " * 12
    text = basic.shorten(a)
    assert text.startswith("Una frase") and text.endswith("giorno.") and len(text) <= basic.SUMMARY_CHARS


def test_script_and_speech():
    stories = [write.Story("T", "S", f"Fatto {n}.", [article(n)]) for n in range(5)]
    parts = audio.script(stories, NOW)
    assert "lunedì 28 dicembre 2026" in parts[0] and len(parts) == 7
    assert audio.for_speech("Costa 12.500 € (+3,5%) nel 2025-2026") == "Costa 12500 euro +3,5 per cento nel 2025 a 2026"


def test_publish_prunes_and_builds_feed(tmp_path):
    stories = [write.Story(f"Titolo & {n}", "Sintesi", "Testo", [article(n), article(n + 10, "AGI")]) for n in range(5)]
    for back in range(9, -1, -1):
        day = NOW - timedelta(days=back)
        mp3 = tmp_path / "audio" / f"{day.date()}.mp3"
        mp3.parent.mkdir(exist_ok=True)
        mp3.write_bytes(b"x")
        publish.publish(publish.edition(stories, day, "full", 400.4, 1), tmp_path, "https://example.com/brief5/")
    assert len(list((tmp_path / "audio").iterdir())) == len(list((tmp_path / "days").iterdir())) == config.KEEP_DAYS
    latest = json.loads((tmp_path / "latest.json").read_text())
    assert latest["date"] == "2026-12-28" and len(latest["stories"]) == 5
    items = ElementTree.parse(tmp_path / "feed.xml").findall(".//item")
    assert len(items) == config.KEEP_DAYS
    assert items[0].find("enclosure").get("url") == "https://example.com/brief5/audio/2026-12-28.mp3"
