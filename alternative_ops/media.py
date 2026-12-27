# -*- coding: utf-8 -*-
"""Images : avatars des joueurs, fond d'ecran et images personnelles."""
from __future__ import annotations

import zipfile
from pathlib import Path

AVATARS = ("eclair", "comete", "tornade", "pixel", "capitaine", "panthere", "ninja", "turbo", "etoile", "givre")
IMAGE_NAMES = ("logo", "background", "blaster", "blaster2", "blaster3", "blaster4", "blaster5")
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def images(assets: Path, data: Path) -> dict:
    """Nom -> fichier. data/images/ (vos images) remplace ce qui est fourni."""
    found = {}
    for folder in (assets, data / "images"):
        if folder.is_dir():
            for f in folder.iterdir():
                key = f.stem.lower()
                if key in IMAGE_NAMES and f.suffix.lower() in IMAGE_TYPES:
                    found[key] = f
    return found


class Avatars:
    """Personnages detoures, une image par couleur d'equipe : <avatar>-<pose>-<equipe>.webp
    pose = jeu, tete, win ou lose ; equipe = 0 rouge, 1 bleu, 2 violet, 3 blanc (menu de choix).
    Sources : assets/avatars.zip, puis data/avatars*.zip ou data/avatars*/ pour vos personnages."""

    def __init__(self, assets: Path, data: Path) -> None:
        self.pics: dict[str, bytes] = {}
        archives = sorted(assets.glob("avatars*.zip")) + sorted(data.glob("avatars*.zip"),
                                                                key=lambda f: f.stat().st_mtime)
        for archive in archives:
            try:
                with zipfile.ZipFile(archive) as z:
                    for name in z.namelist():
                        if name.lower().endswith(".webp"):
                            self.pics[Path(name).stem.lower()] = z.read(name)
            except (OSError, zipfile.BadZipFile) as exc:
                print(f"{archive.name}: {exc}")
        for folder in data.glob("avatars*"):
            if folder.is_dir():
                for f in folder.rglob("*.webp"):
                    self.pics[f.stem.lower()] = f.read_bytes()
        self.names = [a for a in AVATARS if f"{a}-tete-0" in self.pics]

    def get(self, name: str, pose: str, team: int):
        # sans pose de victoire ou de defaite, celle de jeu sert
        body = self.pics.get(f"{name}-{pose}-{team}")
        if not body and pose in ("win", "lose"):
            body = self.pics.get(f"{name}-jeu-{team}")
        return body
