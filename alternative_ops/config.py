# -*- coding: utf-8 -*-
"""Reglages de la partie et des joueurs, dans data/config.json."""
from __future__ import annotations

import json
import re
from pathlib import Path

DEFAULTS = {
    "duration": 300, "pre_delay": 10, "volume": 15, "cut_out": True, "cd_max": 10, "cd_inc": 0,
    "remote": False, "points_kill": 10, "goal_points": 0, "goal_kills": 0,
    "siren": "classic", "siren_at": 10, "siren_loop": True, "music": "",
    "lang": "", "voices": {}, "voice_auto": True,
}
# ancien fichier de reglages (versions precedentes, a un seul script)
OLD_NAME = "laserops_web_config.json"
OLD_SIRENS = {"classique": "classic", "police": "twotone", "alerte": "rising",
              "raid": "airraid", "klaxon": "horn", "bombe": "beeps"}
DEFAULT_NAME = re.compile(r"(Joueur|Player|Jugador|Spieler|Giocatore) \d+")


class Config:
    def __init__(self, folder: Path, home: Path) -> None:
        self.file = folder / "config.json"
        self.settings = json.loads(json.dumps(DEFAULTS))      # copie independante
        self.players: dict[str, dict] = {}
        data = self._read(self.file)
        if data is None:
            data = self._import(self._read(home / OLD_NAME) or self._read(folder / OLD_NAME))
        for key, value in data.get("settings", {}).items():
            if key in DEFAULTS and isinstance(value, type(DEFAULTS[key])):
                self.settings[key] = value
        self.players = data.get("players", {})

    @staticmethod
    def _read(path: Path):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    @staticmethod
    def _import(old) -> dict:
        """Reprend les joueurs et les reglages de l'ancienne version."""
        if not old:
            return {}
        settings = {k[1:]: v for k, v in old.items() if k.startswith("_")}
        if "siren" in settings:
            settings["siren"] = OLD_SIRENS.get(settings["siren"], settings["siren"])
        players = {}
        for address, cfg in old.items():
            if not address.startswith("_") and isinstance(cfg, dict):
                if DEFAULT_NAME.fullmatch(cfg.get("name", "")):
                    cfg = {**cfg, "name": ""}
                players[address] = cfg
        return {"settings": settings, "players": players}

    def save(self) -> None:
        self.file.parent.mkdir(parents=True, exist_ok=True)
        temp = self.file.with_suffix(".tmp")
        temp.write_text(json.dumps({"settings": self.settings, "players": self.players},
                                   ensure_ascii=False, indent=1), encoding="utf-8")
        temp.replace(self.file)
