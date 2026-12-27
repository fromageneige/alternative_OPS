# -*- coding: utf-8 -*-
"""Emplacements des fichiers, depuis les sources comme depuis le programme compile (PyInstaller)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))

# RESOURCES : fichiers livres avec le programme (page web, langues, sons, avatars)
RESOURCES = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parent.parent
# HOME : le dossier que voit l'utilisateur (celui de l'executable, ou celui des sources)
HOME = Path(sys.executable).resolve().parent if FROZEN else RESOURCES
# DATA : tout ce que le programme ecrit (reglages, journaux, voix) et vos fichiers personnels
DATA = Path(os.environ.get("ALTERNATIVE_OPS_DATA") or HOME / "data")

WEB = RESOURCES / "web"
LANG = RESOURCES / "lang"
ASSETS = RESOURCES / "assets"
