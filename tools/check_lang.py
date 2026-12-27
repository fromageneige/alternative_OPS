# -*- coding: utf-8 -*-
"""Verifie les fichiers de langue (a lancer apres une correction ou un ajout de langue) :
memes cles que le francais, memes variables {entre accolades}, memes phrases du commentateur."""
import json
import re
import sys
from pathlib import Path

LANG = Path(__file__).resolve().parent.parent / "lang"
VARS = lambda text: sorted(re.findall(r"\{(\w+)\}", text))


def flatten(data) -> dict:
    out = {f"text.{k}": v for k, v in data["text"].items()}
    speech = data["speech"]
    out["speech.player"] = speech["player"]
    for section in ("lines", "per_name", "duo"):
        for key, (text, tone) in speech[section].items():
            assert tone in ("info", "lively", "strong"), f"ton inconnu : {section}.{key} = {tone}"
            out[f"speech.{section}.{key}"] = text
    return out


def main() -> int:
    reference = flatten(json.loads((LANG / "fr.json").read_text(encoding="utf-8")))
    problems = 0
    for f in sorted(LANG.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            texts = flatten(data)
            meta = data["meta"]
            assert meta["voice"] in [v for _, v in meta["voices"]], "meta.voice absente de meta.voices"
            assert len(data["speech"]["numbers"]) == 8, "speech.numbers : 8 nombres attendus"
        except (ValueError, KeyError, AssertionError) as exc:
            print(f"{f.name} : {exc!r}")
            problems += 1
            continue
        issues = [f"manque : {k}" for k in reference if k not in texts]
        issues += [f"en trop : {k}" for k in texts if k not in reference]
        for key, text in texts.items():
            if key in reference and not set(VARS(text)) <= set(VARS(reference[key])) | {"n"}:
                issues.append(f"variables differentes : {key} : {text}")
        for line in issues:
            print(f"{f.name} : {line}")
        problems += len(issues)
        print(f"{f.name} : {len(texts)} textes, {len(issues)} probleme(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
