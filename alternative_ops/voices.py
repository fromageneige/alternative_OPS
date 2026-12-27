# -*- coding: utf-8 -*-
"""Voix du commentateur, creees par IA (voix neurales de Microsoft, via edge-tts).

Les phrases viennent du fichier de la langue ; chaque voix a son dossier :
    data/voices/<voix>/<cle>.mp3   phrase prete a jouer
    data/voices/<voix>/index.json  empreinte du texte de chaque fichier
    data/voice_cache/              reponses brutes du service, pour ne pas les redemander
La creation tourne en tache de fond ; progress() donne l'avancement et le temps restant.
"""
from __future__ import annotations

import asyncio
import hashlib
import importlib
import json
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from typing import Callable

from .i18n import fill

# (debit, hauteur) de chaque ton. Augmenter les chiffres pour un commentateur plus excite.
TONES = {"info": ("+8%", "+0Hz"), "lively": ("+18%", "+6Hz"), "strong": ("+10%", "+10Hz")}
# traitement "micro de stade" : silences coupes, presence, compression, volume egalise
AUDIO_FILTER = ("silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                "highpass=f=80,bass=g=3:f=160,equalizer=f=2800:t=q:w=1.2:g=3,"
                "acompressor=threshold=-20dB:ratio=4:attack=4:release=90:makeup=4,"
                "apad=pad_dur=0.1,loudnorm=I=-13:TP=-1.5")
WORKERS = 4
MAX_NAMES = 8


def slug(text: str) -> str:
    """Nom de fichier tire d'un prenom : "Zoé" -> "zoe"."""
    text = text.replace("ß", "ss").replace("æ", "ae").replace("œ", "oe").replace("ø", "o")
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def lines_for(speech: dict, names: list) -> dict:
    """Cle -> (texte, ton) de toutes les annonces pour ces prenoms, les plus utiles d'abord."""
    lines = {key: (text, tone) for key, (text, tone) in speech["lines"].items()}
    for i, word in enumerate(speech["numbers"], 1):
        lines[f"name-player-{i}"] = (fill(speech["player"], {"n": word}), "lively")
    people = {}
    for name in names:
        if slug(name):
            people.setdefault(slug(name), name)
    people = dict(list(people.items())[:MAX_NAMES])
    for x, a in people.items():
        lines[f"name-{x}"] = (fill(speech["per_name"]["name"][0], {"a": a}), speech["per_name"]["name"][1])
    for x, a in people.items():
        for key, (text, tone) in speech["per_name"].items():
            if key == "name":
                continue
            base, _, number = key.partition("-")          # fall-1 -> fall-<prenom>-1
            lines[f"{base}-{x}-{number}" if number else f"{base}-{x}"] = (fill(text, {"a": a}), tone)
    for x, a in people.items():
        for y, b in people.items():
            if x != y:
                for k, (text, tone) in speech["duo"].items():
                    lines[f"duo-{x}-{k}-{y}"] = (fill(text, {"a": a, "b": b}), tone)
    return lines


def fingerprint(voice: str, tone: str, text: str) -> str:
    return hashlib.sha1("|".join((voice, *TONES.get(tone, TONES["info"]), text)).encode()).hexdigest()


def available() -> bool:
    try:
        for module in ("edge_tts", "imageio_ffmpeg"):
            importlib.import_module(module)
    except ImportError:
        return False
    return True


class VoiceStudio:
    def __init__(self, data: Path, speech: Callable[[], dict], voice: Callable[[], str],
                 on_done: Callable[[bool], None], log: Callable[[str], None]) -> None:
        self.root, self.cache = data / "voices", data / "voice_cache"
        self.speech, self.voice = speech, voice            # relus a chaque fois : la langue peut changer
        self.on_done, self.log = on_done, log
        self.names: list[str] = []
        self.task: asyncio.Task | None = None
        self.done = self.total = self.failed = 0
        self.started = 0.0
        self.error = ""                                    # "", "network", "partial"
        self._indexes: dict[str, dict] = {}
        self._wanted: tuple = (None, {})

    # ---- fichiers
    def folder(self, voice: str | None = None) -> Path:
        return self.root / re.sub(r"[^A-Za-z0-9_-]", "", voice or self.voice())

    def index(self, voice: str | None = None) -> dict:
        voice = voice or self.voice()
        if voice not in self._indexes:
            folder = self.folder(voice)
            try:
                index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                index = {}
            self._indexes[voice] = {k: v for k, v in index.items() if (folder / f"{k}.mp3").is_file()}
        return self._indexes[voice]

    def has(self, key: str) -> bool:
        """Vrai si la phrase existe, avec le texte actuel du fichier de langue."""
        wanted = self.wanted()
        stamp = self.index().get(key)
        return stamp is not None and (key not in wanted or wanted[key][2] == stamp)

    def get(self, key: str):
        if key not in self.index():
            return None
        try:
            return (self.folder() / f"{key}.mp3").read_bytes()
        except OSError:
            return None

    # ---- ce qu'il faut
    def wanted(self) -> dict:
        """cle -> (texte, ton, empreinte) pour la voix et les prenoms actuels."""
        voice, speech = self.voice(), self.speech()
        state = (voice, tuple(self.names), id(speech["lines"]), speech["player"])
        if self._wanted[0] != state:
            self._wanted = (state, {k: (text, tone, fingerprint(voice, tone, text))
                                    for k, (text, tone) in lines_for(speech, self.names).items()})
        return self._wanted[1]

    def missing(self) -> list:
        index = self.index()
        return [k for k, (_, _, stamp) in self.wanted().items() if index.get(k) != stamp]

    def set_names(self, names: list) -> None:
        self.names = list(names)

    # ---- creation
    @property
    def running(self) -> bool:
        return bool(self.task and not self.task.done())

    def start(self) -> None:
        """Lance la creation des annonces manquantes (sans effet si elle tourne deja : les
        nouveaux prenoms sont pris au passage)."""
        if self.running or not available() or not self.missing():
            return
        self.done = self.total = self.failed = 0
        self.error = ""
        self.started = time.monotonic()
        self.total = len(self.missing())
        self.task = asyncio.ensure_future(self._run(self.voice()))

    def cancel(self) -> None:
        """Changement de langue ou de voix : on arrete tout."""
        if self.task:
            self.task.cancel()
        self.task = None
        self.done = self.total = self.failed = 0
        self.error = ""

    async def _run(self, voice: str) -> None:
        busy: set[str] = set()
        failed: set[str] = set()

        async def worker() -> None:
            while self.voice() == voice:
                if len(failed) >= 4 and (not self.done or len(failed) > 2 * self.done):
                    return                                 # pas d'Internet : inutile d'insister
                todo = [k for k in self.missing() if k not in busy and k not in failed]
                if not todo:
                    return
                key = todo[0]
                text, tone, stamp = self.wanted()[key]
                self.total = self.done + len(busy) + len(todo) + len(failed)
                busy.add(key)
                try:
                    await asyncio.wait_for(self._make(voice, key, text, tone, stamp), 60)
                    self.done += 1
                except asyncio.CancelledError:
                    raise
                except Exception as exc:  # noqa: BLE001
                    failed.add(key)
                    self.failed = len(failed)
                    if len(failed) <= 3:
                        self.log(f"Voice '{key}' failed: {exc!r}")
                finally:
                    busy.discard(key)

        workers = [asyncio.ensure_future(worker()) for _ in range(WORKERS)]
        try:
            await asyncio.gather(*workers)
        finally:
            for w in workers:
                w.cancel()
        if self.voice() != voice:
            return
        if failed:
            self.error = "partial" if self.done else "network"
        if self.done or failed:
            self.on_done(not failed)

    async def _make(self, voice: str, key: str, text: str, tone: str, stamp: str) -> None:
        import edge_tts
        import imageio_ffmpeg

        self.cache.mkdir(parents=True, exist_ok=True)
        folder = self.folder(voice)
        folder.mkdir(parents=True, exist_ok=True)
        raw = self.cache / f"{stamp}.mp3"
        if not raw.is_file():
            rate, pitch = TONES.get(tone, TONES["info"])
            temp = self.cache / f"{stamp}-{key}.tmp"
            for attempt in range(3):
                try:
                    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(str(temp))
                    temp.replace(raw)
                    break
                except Exception:
                    if attempt == 2:
                        raise
                    await asyncio.sleep(1.5)
        out = folder / f"{key}.new.mp3"
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        await asyncio.to_thread(subprocess.run, [
            imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(raw),
            "-af", AUDIO_FILTER, "-ar", "44100", "-ac", "1", "-b:a", "80k", str(out)],
            check=True, creationflags=flags, stdin=subprocess.DEVNULL)
        out.replace(folder / f"{key}.mp3")
        index = self.index(voice)
        index[key] = stamp
        temp = folder / "index.tmp"
        temp.write_text(json.dumps(index), encoding="utf-8")
        temp.replace(folder / "index.json")

    def progress(self) -> dict:
        """Avancement pour la page : etat, fait / total, secondes restantes."""
        total = len(self.wanted())
        if not available():
            return {"state": "unavailable", "done": 0, "total": 0, "missing": total, "eta": None}
        if self.running:
            eta = None
            if self.done >= 2:
                eta = int((time.monotonic() - self.started) / self.done * max(0, self.total - self.done) + 0.99)
            return {"state": "running", "done": self.done, "total": self.total, "eta": eta, "missing": 0}
        missing = len(self.missing())
        state = self.error if self.error and missing else "missing" if missing else "ready"
        return {"state": state, "done": total - missing, "total": total, "eta": None, "missing": missing}
