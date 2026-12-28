# -*- coding: utf-8 -*-
"""Sons servis a la page : effets (assets/fx), voix creees par IA et sirenes."""
from __future__ import annotations

import io
import math
import re
import struct
import wave
from pathlib import Path

from .voices import VoiceStudio, slug

RATE = 16000
# "classic" est un fichier (assets/fx/siren.mp3), les autres sont calculees ici
SIRENS = ("classic", "twotone", "rising", "airraid", "horn", "beeps")
# musique de fond : vos fichiers, rien n'est fourni avec le programme
MUSIC_TYPES = {".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".m4a": "audio/mp4", ".wav": "audio/wav"}


def mp3_frames(data: bytes) -> bytes:
    """Retire les en-tetes d'un MP3 (ID3, Xing/Info) pour pouvoir mettre plusieurs sons bout a bout."""
    if data[:3] == b"ID3" and len(data) > 10:
        size = (data[6] << 21) | (data[7] << 14) | (data[8] << 7) | data[9]
        data = data[10 + size:]
    if len(data) > 4 and data[0] == 0xFF and (b"Xing" in data[:64] or b"Info" in data[:64]):
        nxt = data.find(data[:2], 100)
        if nxt > 0:
            data = data[nxt:]
    return data


class Sounds:
    """Cle "fx-xxx" : effet sonore, remplacable par data/fx/xxx.mp3.
    Autre cle : annonce du commentateur dans la voix choisie."""

    def __init__(self, studio: VoiceStudio, assets: Path, data: Path) -> None:
        self.studio = studio
        self.fx_folders = (data / "fx", assets / "fx")
        self.siren_folder = data / "sirens"      # vos sirenes : n'importe quel MP3
        self.music_folder = data / "music"       # vos musiques de fond
        try:
            self.music_folder.mkdir(parents=True, exist_ok=True)     # pour que le dossier se trouve
        except OSError:
            pass

    def get(self, key: str):
        if not re.fullmatch(r"[a-z0-9-]+", key):
            return None
        if key.startswith("fx-"):
            for folder in self.fx_folders:
                f = folder / f"{key[3:]}.mp3"
                if f.is_file():
                    return f.read_bytes()
            return None
        return self.studio.get(key)

    def has(self, key: str) -> bool:
        return self.studio.has(key)

    def join(self, keys: list) -> bytes:
        """Une annonce complete en un seul fichier : bien plus fluide sur une TV."""
        return b"".join(mp3_frames(self.get(k) or b"") for k in keys[:20])

    def own_sirens(self) -> dict:
        if not self.siren_folder.is_dir():
            return {}
        return {f"user-{slug(f.stem)}": f for f in sorted(self.siren_folder.glob("*.mp3")) if slug(f.stem)}

    def sirens(self) -> list:
        """[identifiant, nom] ; le nom des sirenes fournies est traduit par la page."""
        return [[s, ""] for s in SIRENS] + [[key, f.stem] for key, f in self.own_sirens().items()]

    def own_music(self) -> dict:
        if not self.music_folder.is_dir():
            return {}
        return {slug(f.stem): f for f in sorted(self.music_folder.iterdir())
                if f.suffix.lower() in MUSIC_TYPES and f.is_file() and slug(f.stem)}

    def music_list(self) -> list:
        return [[key, f.stem] for key, f in self.own_music().items()]

    def music_track(self, choice: str) -> str:
        """Le morceau a jouer : celui choisi, sinon le premier du dossier ; "off" = aucun."""
        tracks = self.own_music()
        if choice == "off" or not tracks:
            return ""
        return choice if choice in tracks else next(iter(tracks))

    def music(self, name: str):
        """(contenu, type) du morceau demande, ou None."""
        f = self.own_music().get(name)
        return (f.read_bytes(), MUSIC_TYPES[f.suffix.lower()]) if f else None

    def siren(self, name: str, seconds: int):
        """(contenu, type) de la sirene demandee, ou None."""
        if name in SIRENS and name != "classic":
            return siren_wav(name, seconds), "audio/wav"
        if name == "classic":
            data = self.get("fx-siren")
        else:
            f = self.own_sirens().get(name)
            data = f.read_bytes() if f else None
        return (data, "audio/mpeg") if data else None


def siren_wav(name: str, seconds: int) -> bytes:
    """Un fichier WAV de la duree demandee : la TV le lit d'une traite, sans trou."""
    total = max(1, min(300, seconds)) * RATE
    tone = lambda phase, gain=1.0: int(19000 * gain * math.tanh(3 * math.sin(phase)))
    pack = lambda samples: struct.pack(f"<{len(samples)}h", *samples)
    if name == "beeps":                       # l'ecart entre les bips depend du temps restant
        samples, t = [0] * total, 0.0
        while int(t * RATE) < total:
            start = int(t * RATE)
            for i in range(start, min(total, start + RATE * 7 // 100)):
                samples[i] = tone(2 * math.pi * 1250 * (i - start) / RATE)
            t += max(0.12, min(1.0, (total / RATE - t) / 10))
        data = pack(samples)
    else:
        phase, cycle = 0.0, []
        period = {"twotone": 1.0, "rising": 1.0, "airraid": 4.0, "horn": 0.5}[name]
        for i in range(int(period * RATE)):
            t, gain = i / RATE, 1.0
            if name == "twotone":
                freq = 660 if t < 0.5 else 880
            elif name == "rising":
                freq, gain = 500 + 900 * t, 1.0 if t < 0.8 else 0.0
            elif name == "airraid":           # 650 Hz de moyenne sur 4 s : la boucle se raccorde
                freq = 650 - 250 * math.cos(2 * math.pi * t / period)
            else:
                freq, gain = 415, 1.0 if t < 0.35 else 0.0
            phase += 2 * math.pi * freq / RATE
            cycle.append(tone(phase, gain))
        data = (pack(cycle) * (total // len(cycle) + 1))[:total * 2]
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data)
    return out.getvalue()
