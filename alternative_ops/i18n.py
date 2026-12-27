# -*- coding: utf-8 -*-
"""Langues : un fichier JSON par langue dans lang/ (et, pour vos ajouts, dans data/lang/).

Chaque fichier contient :
  meta    nom de la langue, voix proposees, ordinaux
  text    les textes de l'interface, avec des variables entre accolades : "Victoire de {name}"
  speech  les phrases du commentateur
Un texte absent d'une langue est pris en anglais, puis en francais.
"""
from __future__ import annotations

import json
import locale
import re
from pathlib import Path

ORDER = ("fr", "en", "es", "de", "it")


def fill(text: str, values: dict) -> str:
    """Remplace {nom} par sa valeur ; une variable inconnue reste telle quelle."""
    return re.sub(r"\{(\w+)\}", lambda m: str(values.get(m[1], m[0])), text)


def system_language() -> str:
    """Langue du systeme, pour le premier lancement."""
    try:
        name = (locale.getlocale()[0] or "").lower()
    except ValueError:
        return "en"
    for code, starts in (("fr", ("fr",)), ("es", ("es", "spanish")), ("de", ("de", "german")),
                         ("it", ("it",)), ("en", ("en",))):
        if name.startswith(starts):
            return code
    return "en"


class I18n:
    def __init__(self, *folders: Path) -> None:
        self.packs: dict[str, dict] = {}
        for folder in folders:
            for f in sorted(folder.glob("*.json")):
                try:
                    data = json.loads(f.read_text(encoding="utf-8-sig"))
                except (OSError, ValueError) as exc:
                    print(f"Language file ignored: {f.name}: {exc}")
                    continue
                pack = self.packs.setdefault(f.stem.lower(), {})
                for section, content in data.items():
                    pack.setdefault(section, {}).update(content)
        if not self.packs:
            raise RuntimeError(f"No language file found in {folders}")
        self._merged: dict[str, dict] = {}
        self.lang = "en" if "en" in self.packs else next(iter(self.packs))

    def languages(self) -> list:
        codes = [c for c in ORDER if c in self.packs] + sorted(set(self.packs) - set(ORDER))
        return [[c, self.packs[c].get("meta", {}).get("name", c)] for c in codes]

    def set(self, code: str) -> str:
        if code in self.packs:
            self.lang = code
        return self.lang

    def pack(self, code: str | None = None) -> dict:
        """Langue complete : les trous sont combles avec l'anglais puis le francais."""
        code = code if code in self.packs else self.lang
        if code in self._merged:
            return self._merged[code]
        out: dict[str, dict] = {"meta": {}, "text": {}, "speech": {}}
        for source in ("fr", "en", code):
            for section, content in self.packs.get(source, {}).items():
                out.setdefault(section, {}).update(content)
        out["meta"]["code"] = code
        self._merged[code] = out
        return out

    def t(self, key: str, **values) -> str:
        for code in (self.lang, "en", "fr"):
            text = self.packs.get(code, {}).get("text", {}).get(key)
            if text is not None:
                return fill(text, values)
        return key
