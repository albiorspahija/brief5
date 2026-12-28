"""Controlli automatici di fedeltà: numeri e citazioni devono trovarsi nelle fonti."""

import re
import unicodedata

NUMBER = re.compile(r"\d+(?:[.,]\d+)*")

IT_UNITS = ("zero uno due tre quattro cinque sei sette otto nove dieci undici dodici tredici quattordici quindici sedici "
            "diciassette diciotto diciannove").split()
IT_TENS = "venti trenta quaranta cinquanta sessanta settanta ottanta novanta".split()
EN_UNITS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
            "seventeen eighteen nineteen").split()
EN_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()


def number_words() -> dict[str, str]:
    """Le fonti scrivono spesso i numeri in lettere: "ventisei minatori" sostiene "26 minatori"."""
    words = {"un": "1", "una": "1", "cento": "100", "hundred": "100",
             "mille": "1000", "thousand": "1000"}
    for units in (IT_UNITS, EN_UNITS):
        words |= {word: str(n) for n, word in enumerate(units)}
    for ten in range(2, 10):
        italian, english = IT_TENS[ten - 2], EN_TENS[ten - 2]
        words |= {italian: str(ten * 10), english: str(ten * 10)}
        for unit in range(1, 10):
            stem = italian[:-1] if unit in (1, 8) else italian
            words[stem + ("tré" if unit == 3 else IT_UNITS[unit])] = str(ten * 10 + unit)
            words[f"{english}-{EN_UNITS[unit]}"] = str(ten * 10 + unit)
    return words


NUMBER_WORDS = number_words()


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"[‘’`´]", "'", text)
    text = re.sub(r"[“”«»]", '"', text)
    return re.sub(r"\s+", " ", text).strip()


def canonical(number: str) -> str:
    """Rende uguali 12.500 e 12,500, oppure 3,5 e 3.5, ma non 3,5 e 35."""
    parts = re.split(r"[.,]", number)
    if len(parts) > 1 and all(len(p) == 3 for p in parts[1:]):
        parts = ["".join(parts)]
    whole, *rest = parts
    return ".".join([whole.lstrip("0") or "0", *rest])


def unsupported_numbers(text: str, material: str) -> list[str]:
    known = {canonical(n) for n in NUMBER.findall(material)}
    known |= {NUMBER_WORDS[w] for w in re.findall(r"[a-zà-ù]+(?:-[a-z]+)?", material.lower()) if w in NUMBER_WORDS}
    return [n for n in NUMBER.findall(text) if canonical(n) not in known]


def missing_quotes(quotes: list[str], material: str) -> list[str]:
    haystack = normalize(material)
    return [q for q in quotes if len(normalize(q)) < 15 or normalize(q) not in haystack]


def word_count(text: str) -> int:
    return len(text.split())
