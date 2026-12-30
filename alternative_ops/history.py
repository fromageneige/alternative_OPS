# -*- coding: utf-8 -*-
"""Classement d'une session a l'autre : les parties des joueurs qui ont un prenom (data/history.json)."""
from __future__ import annotations

import json
import time
from pathlib import Path

DAY_SHIFT = 6 * 3600        # une session qui depasse minuit reste la meme session


def day_of(stamp: float) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(stamp - DAY_SHIFT))


class History:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.version = 0                    # change a chaque modification : la page recharge le tableau
        self.matches: list[dict] = []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.matches = [m for m in data if isinstance(m, dict) and "rows" in m and "id" in m]
        except OSError:
            pass
        except (ValueError, TypeError):
            path.replace(path.with_suffix(".broken.json"))      # illisible : mis de cote, jamais ecrase

    def _save(self) -> None:
        self.version += 1
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(self.matches, ensure_ascii=False, indent=1), encoding="utf-8")
        temp.replace(self.path)

    def add(self, stamp: float, draw: bool, rows: list) -> None:
        """rows : name, kills, deaths, given, shots, win. Les joueurs sans prenom sont ignores."""
        rows = [{**r, "win": bool(r["win"]) and not draw} for r in rows if r["name"]]
        if rows:
            self.matches.append({"id": int(stamp * 1000), "day": day_of(stamp), "rows": rows})
            self._save()

    def remove_last(self) -> None:
        if self.matches:
            self.matches.pop()
            self._save()

    def forget(self, name: str) -> None:
        """Retire un prenom du classement (faute de frappe, invite de passage)."""
        key = name.casefold()
        for match in self.matches:
            match["rows"] = [r for r in match["rows"] if r["name"].casefold() != key]
        self.matches = [m for m in self.matches if m["rows"]]
        self._save()

    def names(self) -> list:
        """Prenoms deja vus, les plus recents d'abord."""
        seen: dict[str, str] = {}
        for match in reversed(self.matches):
            for row in match["rows"]:
                seen.setdefault(row["name"].casefold(), row["name"])
        return list(seen.values())

    def table(self, day: str | None = None) -> list:
        totals: dict[str, dict] = {}
        for match in self.matches:
            if day and match["day"] != day:
                continue
            counted = set()
            for row in match["rows"]:
                key = row["name"].casefold()
                t = totals.setdefault(key, {"name": "", "matches": 0, "wins": 0, "kills": 0,
                                            "deaths": 0, "given": 0, "shots": 0})
                t["name"] = row["name"]             # derniere orthographe utilisee
                if key not in counted:
                    counted.add(key)
                    t["matches"] += 1
                    t["wins"] += bool(row["win"])
                for stat in ("kills", "deaths", "given", "shots"):
                    t[stat] += row[stat]
        for t in totals.values():
            t["precision"] = min(100, round(100 * t["given"] / t["shots"])) if t["shots"] else None
        return sorted(totals.values(), key=lambda t: (-t["wins"], -t["kills"], t["deaths"], t["name"].casefold()))

    def summary(self) -> dict:
        today = day_of(time.time())
        return {"all": self.table(), "tonight": self.table(today), "matches": len(self.matches),
                "tonight_matches": sum(m["day"] == today for m in self.matches)}
