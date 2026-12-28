"""Podcast: compone il copione, lo legge con una voce italiana e salva l'MP3."""

import os
import re
import subprocess
import tarfile
import urllib.request
from datetime import datetime
from pathlib import Path

import numpy as np

from . import config
from .write import Story

MONTHS = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()
DAYS = "lunedì martedì mercoledì giovedì venerdì sabato domenica".split()
BRIDGES = ["Cominciamo.", "Seconda notizia.", "Terza notizia.", "Quarta notizia.", "E chiudiamo con la quinta notizia."]


def spoken_date(day: datetime) -> str:
    number = "primo" if day.day == 1 else str(day.day)
    return f"{DAYS[day.weekday()]} {number} {MONTHS[day.month - 1]} {day.year}"


def script(stories: list[Story], day: datetime) -> list[str]:
    opening = (f"Buongiorno, è {spoken_date(day)}. Questo è Brief5: cinque notizie dal mondo, "
               "raccontate a partire dalle fonti.")
    parts = [opening]
    for bridge, story in zip(BRIDGES, stories):
        parts.append(f"{bridge} {story.podcast}")
    parts.append("È tutto per oggi. I collegamenti agli articoli originali sono nell'app. A domani.")
    return parts


def for_speech(text: str) -> str:
    """Scioglie i segni che la voce leggerebbe male."""
    text = re.sub(r"(?<=\d)\.(?=\d{3}(?!\d))", "", text)
    text = re.sub(r"\s*%", " per cento", text)
    text = re.sub(r"[€]\s*(\d[\d.,]*)|(\d[\d.,]*)\s*€", lambda m: f"{m[1] or m[2]} euro", text)
    text = re.sub(r"[$]\s*(\d[\d.,]*)|(\d[\d.,]*)\s*[$]", lambda m: f"{m[1] or m[2]} dollari", text)
    text = re.sub(r"(?<=\d)[–-](?=\d)", " a ", text)
    text = re.sub(r"\s[–—-]\s", ", ", text)
    return re.sub(r"[«»“”\"*_#()\[\]]", "", text)


def voice_dir(root: Path) -> Path:
    folder = root / config.VOICE
    if not (folder / "model.onnx").exists():
        root.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(config.VOICE_URL, timeout=120) as response:
            with tarfile.open(fileobj=response, mode="r|bz2") as archive:
                archive.extractall(root, filter="data")
    return folder


def synthesize(parts: list[str], voices: Path, target: Path) -> float:
    """Restituisce la durata in secondi."""
    import sherpa_onnx

    folder = voice_dir(voices)
    tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(
            kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                model=str(folder / "model.onnx"),
                voices=str(folder / "voices.bin"),
                tokens=str(folder / "tokens.txt"),
                data_dir=str(folder / "espeak-ng-data"),
                lang="it"),
            num_threads=os.cpu_count() or 2),
        max_num_sentences=1))
    chunks, rate = [], 0
    for part in parts:
        audio = tts.generate(for_speech(part), sid=config.VOICE_ID, speed=config.VOICE_SPEED)
        if not audio.samples:
            raise RuntimeError("la voce non ha prodotto audio")
        rate = audio.sample_rate
        chunks += [np.asarray(audio.samples, dtype=np.float32), np.zeros(int(rate * 0.8), dtype=np.float32)]
    samples = np.concatenate(chunks)
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "-",
         "-af", "loudnorm=I=-16:TP=-1.5", "-ar", "44100", "-b:a", "64k",
         "-metadata", f"title=Brief5 {target.stem}", str(target)],
        input=samples.tobytes(), check=True)
    return len(samples) / rate
