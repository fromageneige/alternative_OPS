# -*- coding: utf-8 -*-
"""Le jeu : joueurs, vies, scores, pause, fin de partie, annonces et reglages.

La page recoit des cles de texte et des variables (jamais de phrases toutes faites) : elle les
affiche dans la langue choisie.
"""
from __future__ import annotations

import asyncio
import dataclasses
import random
import time

from . import ble, media
from .history import History
from .audio import Sounds
from .config import DEFAULT_NAME
from .i18n import I18n
from .voices import VoiceStudio, slug

# duree ajoutee a la manche cote blaster, pour que son chronometre ne tombe pas pendant une pause
PAUSE_MARGIN = 600
FFA = 2
# reglage du joueur -> position dans la trame d'attributs (35 lue, 36 renvoyee), et maximum accepte
ATTRS = {"hp_start": (7, 200), "damage": (3, 20), "respawn": (12, 60), "ammo_max": (2, 99), "reload": (4, 15)}
SETTINGS = ("hp_start", "lives_max", "damage", "respawn", "ammo_max", "reload")
# octet 6 des attributs = type de blaster
MODELS = {0: "AlphaPoint", 1: "DeltaBurst"}
# reglage de la partie -> (minimum, maximum)
LIMITS = {"duration": (10, 3600), "pre_delay": (0, 60), "cd_max": (0, 255), "cd_inc": (0, 60),
          "points_kill": (1, 1000), "goal_points": (0, 100000), "goal_kills": (0, 1000), "siren_at": (0, 300)}


class Player:
    def __init__(self) -> None:
        self.lost_said = 0.0
        self.number = 1        # ordre d'arrivee, pour le nom par defaut "Joueur N"
        self.name = ""         # vide : nom par defaut, traduit
        self.hp_start = 20     # PV au depart ; 0 = valeur d'origine du blaster
        self.lives_max = 3     # 0 = illimite
        self.damage = 1        # PV retires par tir ; 0 = valeur d'origine du blaster
        self.respawn = 0
        self.ammo_max = 0
        self.reload = 0        # numero de reglage (pas des secondes), 0 = d'origine
        self.orig: dict[str, int] = {}   # valeurs memorisees avant la premiere modification
        self.base: dict[str, int] = {}   # derniers attributs d'origine lus sur le blaster
        self.avatar = ""                 # vide : choisi d'apres le numero du blaster
        self.batt_full = 0               # valeur de batterie relevee avec des piles neuves
        self.model = ""                  # AlphaPoint, DeltaBurst, ou vide tant qu'il n'est pas lu
        self.reset()

    def reset(self) -> None:
        self.lost_said = 0.0
        self.hp = None
        self.ammo = None
        self.deaths = 0
        self.kills = 0
        self.points = 0        # points marques pour son equipe
        self.hits_taken = 0
        self.hits_given = 0
        self.shots = 0
        self.triggers = 0
        self.restarted = False
        self.disabled = False
        self.out = False
        self.out_at = 0.0
        self.last_hitter = None
        self.last_target = None
        self.down_at = 0.0


# champs d'un joueur gardes dans data/config.json
SAVED = ("name", *SETTINGS, "orig", "base", "avatar", "batt_full", "model")


SYNC_WAIT = 60          # secondes laissees a un blaster pour revenir avant le palmares
SYNC_REPEAT = 20        # la demande est redite a la voix


MIN_LEFT = 10           # retirer du temps ne descend pas sous ces secondes
LOST_GRACE = 3          # une coupure plus courte n'est pas annoncee
LOST_REPEAT = 30        # pas deux annonces "hors de portee" plus rapprochees pour un joueur


class GameBench(ble.Bench):
    """Ajoute au moteur Bluetooth le suivi de la partie (blasters connectes toute la manche)."""

    def __init__(self, backend, journal, config, i18n: I18n, assets, data) -> None:
        self.config, self.i18n = config, i18n
        self.opts = config.settings
        self.players: dict[str, Player] = {}
        self.feed: list[dict] = []
        self.event_id = 0
        self.address = ""
        self.message = None              # {"key":..., "vars":...} affiche sous le menu
        self.lines: list[str] = []
        self.ending = False
        self.sync = None          # releve final en attente d'un blaster
        self.history = History(data / ("history-demo.json" if isinstance(backend, ble.SimBackend)
                                       else "history.json"))
        self.starting = False
        self.end_lock = asyncio.Lock()
        self.assets, self.data = assets, data
        self.avatars = media.Avatars(assets, data)
        self.studio = VoiceStudio(data, lambda: i18n.pack()["speech"], self.voice, self._voices_done,
                                  lambda text: self.log("WARN", text))
        self.sounds = Sounds(self.studio, assets, data)
        self.cues: list[dict] = []
        self.cue_id = int(time.time() * 1000)
        self.resyncing: set[str] = set()
        self.to_rearm: set[str] = set()      # injoignables a la reprise
        super().__init__(backend, lambda kind, val: None, journal)

    # ---- langue et voix
    def voice(self) -> str:
        """Voix choisie pour la langue en cours."""
        meta = self.i18n.pack()["meta"]
        chosen = self.opts["voices"].get(self.i18n.lang)
        return chosen if chosen in [v for _, v in meta["voices"]] else meta["voice"]

    def refresh_names(self) -> None:
        self.studio.set_names([self.player(lk).name for lk in self.blasters() if self.player(lk).name])

    def request_voices(self, force: bool = False) -> None:
        """Cree en tache de fond les annonces manquantes ; le jeu n'attend pas."""
        self.refresh_names()
        if force or self.opts["voice_auto"]:
            self.studio.start()

    def _voices_done(self, complete: bool) -> None:
        self.event("event.voices_ready" if complete else "event.voices_failed")

    # ---- outils
    def log(self, level, text, link=None, **extra) -> None:
        super().log(level, text, link, **extra)
        if level in ("INFO", "WARN", "ERR", "DROP"):
            line = f"{time.strftime('%H:%M:%S')} {level} {link.label + ': ' if link else ''}{text}"
            print(line, flush=True)
            self.lines.insert(0, line)
            del self.lines[150:]

    def event(self, key: str, kind: str = "", **values) -> None:
        """Ligne du fil des evenements. kind "down" ou "out" : affichee aussi en bandeau."""
        self.event_id += 1
        self.feed.insert(0, {"id": self.event_id, "time": time.strftime("%H:%M:%S"), "key": key,
                             "vars": values, "kind": kind})
        del self.feed[40:]

    def tell(self, key: str, **values) -> None:
        self.message = {"key": key, "vars": values}

    def player(self, link) -> Player:
        p = self.players.get(link.address)
        if p is None:
            p = self.players[link.address] = Player()
            p.number = len(self.players)
            cfg = self.config.players.get(link.address, {})
            for field in SAVED:
                if field in cfg:
                    setattr(p, field, cfg[field])
            if DEFAULT_NAME.fullmatch(p.name):
                p.name = ""
            link.team = cfg.get("team", FFA)
        return p

    def name(self, p: Player) -> str:
        return p.name or self.i18n.t("player.default", n=p.number)

    def save(self) -> None:
        for address, p in self.players.items():
            self.config.players[address] = {**{f: getattr(p, f) for f in SAVED}, "team": self.links[address].team}
        self.config.save()

    def blasters(self) -> list:
        found = [lk for lk in self.links.values()
                 if "nerf" in (lk.name or "").lower() or lk.adv_state in ble.ADV_STATES or lk.connected]
        for lk in found:
            self.player(lk)
        return found

    def running(self) -> bool:
        return bool(self.round and self.round.get("running") and time.time() < self.round["end"])

    def effective(self, link, key: str):
        """Valeur qu'aura le joueur : son reglage, sinon celle d'origine de son blaster."""
        p = self.player(link)
        value = getattr(p, key) or p.orig.get(key) or p.base.get(key)
        if value:
            return value
        attrs = link.last_rx.get(0x35)
        return attrs[ATTRS[key][0]] if attrs and len(attrs) >= 13 else None

    def hp_max(self, link):
        return self.effective(link, "hp_start")

    def mag(self, link):
        return self.effective(link, "ammo_max")

    # ---- reglages envoyes aux blasters
    async def read_attrs(self, link):
        return await self.request(link, b"\x35", lambda d: d[:1] == b"\x35" and len(d) >= 13,
                                  timeout=4.0, why="attributes")

    async def apply_attrs(self, link) -> None:
        """Relit les attributs (35) et les renvoie (36) en ne changeant que les reglages du joueur.
        La sauvegarde (57) n'est JAMAIS envoyee."""
        p = self.player(link)
        if not link.connected:
            return
        cur = await self.read_attrs(link)
        if not cur:
            self.log("WARN", "Settings not applied: no reply to 35", link)
            return
        model = MODELS.get(cur[6], "")
        if model != p.model:
            p.model = model
            self.log("INFO", f"Model: {model or 'unknown'} (type {cur[6]}, magazine {cur[2]}, damage {cur[3]})", link)
            self.save()
        base = {key: p.orig.get(key, cur[pos]) for key, (pos, _) in ATTRS.items()}
        if base != p.base:
            p.base = base
            self.save()
        frame = bytearray(cur[:13])
        frame[0], frame[11] = 0x36, 0
        changes = []
        for key, (pos, _) in ATTRS.items():
            wanted = getattr(p, key) or p.orig.get(key)
            if wanted and cur[pos] != wanted:
                p.orig.setdefault(key, cur[pos])
                frame[pos] = wanted
                changes.append((key, pos, wanted))
        if not changes:
            return
        self.save()
        await self.send(link, bytes(frame), "player settings (36)")
        check = await self.read_attrs(link)
        bad = [k for k, pos, v in changes if not check or check[pos] != v]
        self.log("WARN" if bad else "INFO",
                 f"Settings not confirmed: {bad}" if bad else "Player settings applied", link)

    async def push_settings(self, links) -> None:
        """Hors partie : envoie tout de suite les reglages aux blasters connectes."""
        if self.running() or self.starting or self.ending:
            return
        for lk in links:
            if lk.connected:
                try:
                    await self.apply_attrs(lk)
                except Exception as exc:  # noqa: BLE001
                    self.log("WARN", f"Settings: {exc!r}", lk)

    async def apply_hp(self, link) -> None:
        p = self.player(link)
        if p.hp_start and link.connected and not p.out:
            await self.send(link, bytes([0x39, p.hp_start]), "starting HP (39)")
            p.hp = p.hp_start

    async def set_volume(self, value: int) -> None:
        """Volume applique tout de suite aux blasters connectes (5B), partie en cours ou non."""
        self.opts["volume"] = max(0, min(31, value))
        self.config.save()
        for lk in self.blasters():
            if lk.connected:
                try:
                    await self.send(lk, ble.p_volume(self.opts["volume"]), "volume")
                except Exception as exc:  # noqa: BLE001
                    self.log("WARN", f"Volume: {exc!r}", lk)

    def battery(self, link):
        """(valeur brute, pourcentage estime) d'apres la derniere reponse 51. Le pourcentage
        demande un etalonnage : l'unite renvoyee par le blaster n'est pas documentee."""
        d = link.last_rx.get(0x51)
        if not d or len(d) < 3:
            return None, None
        raw, full = (d[1] << 8) | d[2], self.player(link).batt_full
        if not full:
            return raw, None
        empty = 0.7 * full          # pile alcaline vide : environ 1,1 V au lieu de 1,6 V
        return raw, round(100 * max(0.0, min(1.0, (raw - empty) / (full - empty))))

    async def ask_battery(self, links) -> None:
        for lk in links:
            if lk.connected:
                try:
                    await self.send(lk, b"\x51", "battery")
                except Exception as exc:  # noqa: BLE001
                    self.log("WARN", f"Battery: {exc!r}", lk)

    # ---- liaison perdue
    def in_round(self, link, rnd) -> bool:
        return bool(rnd and rnd is self.round and rnd.get("running")
                    and time.time() < rnd["end"] and link in rnd["links"])

    def _on_drop(self, link) -> None:
        super()._on_drop(link)
        if not link.expected_drop and self.in_round(link, self.round) and link.address not in self.resyncing:
            self.resyncing.add(link.address)
            self.spawn(self.resync(link, self.round))

    async def resync(self, link, rnd: dict) -> None:
        """Liaison perdue en pleine partie : on se reconnecte puis on relit l'etat reel du blaster,
        et on recommence tant que ce n'est pas fait (la liaison peut retomber aussitot)."""
        p = self.player(link)
        self.event("event.signal_lost", name=self.name(p))
        self.spawn(self.warn_lost(link, rnd))
        tried, failures = 0.0, 0
        try:
            while self.in_round(link, rnd):
                if not link.connected:
                    # des qu'on l'entend a nouveau ; sinon un essai de temps en temps, le scan
                    # restant libre entre deux pour l'entendre revenir
                    if time.time() - link.adv_seen < 4 or time.time() - tried > 10:
                        if not await self.connect(link.address, tries=1):
                            await asyncio.sleep(1.0)
                        tried = time.time()
                    else:
                        await asyncio.sleep(0.5)
                    continue
                try:
                    if rnd.get("paused"):
                        await self.send(link, b"\x3b\x00", "pause: empty magazine (3B)")
                    elif link.address in self.to_rearm:
                        await self.rearm(link)
                        self.to_rearm.discard(link.address)
                    await self.send(link, b"\x40", "resync")
                    await self.send(link, b"\x47", "resync")
                    self.event("event.signal_back", name=self.name(p))
                    return
                except Exception as exc:  # noqa: BLE001
                    self.log("WARN", f"Resync: {exc!r}", link)
                    failures += 1
                    if failures % 3 == 0:          # liaison fantome : on la coupe pour repartir de zero
                        await self.disconnect(link.address, expected=False)
                    await asyncio.sleep(1.0)
        finally:
            self.resyncing.discard(link.address)

    async def warn_lost(self, link, rnd: dict) -> None:
        await asyncio.sleep(LOST_GRACE)
        p = self.player(link)
        if link.connected or not self.in_round(link, rnd) or time.time() - p.lost_said < LOST_REPEAT:
            return
        p.lost_said = time.time()
        self.cue(["fx-beep", *self.sentence(f"lost-{slug(p.name)}", [self.voice_name(link), "lost"])])

    # ---- ce que disent les blasters pendant la partie
    def _on_rx(self, link, d: bytes) -> None:
        super()._on_rx(link, d)
        d = bytes(d)
        if not d or not self.running() or time.time() < self.round["start"] or link not in self.round["links"]:
            return
        if self.round.get("paused"):
            self.paused_rx(link, d)
            return
        p, op = self.player(link), d[0]
        if op == 0x30 and len(d) >= 4:
            team, slot, dmg = d[1], d[2], d[3]
            shooter = next((lk for lk in self.round["links"] if lk.slot == slot and lk is not link), None)
            heal = team == link.team and link.team != FFA
            if len(d) >= 5:
                p.hp = d[4]
            elif p.hp is not None:
                p.hp = max(0, p.hp + (dmg if heal else -dmg))
            if not heal:
                p.hits_taken += 1
                p.last_hitter = shooter.address if shooter else None
                if shooter:
                    q = self.player(shooter)
                    q.hits_given += 1
                    q.last_target = link.address
                    self.event("event.hit", shooter=self.name(q), victim=self.name(p), damage=dmg)
        elif op == 0x49 and len(d) == 1:
            p.triggers += 1
        elif op == 0x32:
            # DeltaBurst : rafale de 3 coups. Si un seul rapport couvre la rafale, le chargeur baisse
            # de 2 ou 3 d'un coup : on compte les coups partis (a confirmer sur un vrai blaster).
            left = p.ammo if p.ammo is not None else self.mag(link)
            used = left - d[2] if left and len(d) >= 3 else 1
            p.shots += used if p.model == "DeltaBurst" and 1 < used <= 3 else 1
            if len(d) >= 3:
                p.ammo = d[2]
        elif op == 0x3E and not p.disabled:
            self.eliminated(link, p.deaths + 1)
        elif op == 0x3F:
            p.disabled, p.hp = False, self.hp_max(link)
            self.event("event.respawn", name=self.name(p))
            self.comment_respawn(link)
            self.spawn(self.apply_hp(link))
        elif op == 0x40 and len(d) >= 4:
            if d[1] > p.deaths:
                self.eliminated(link, d[1])
            elif d[3] > 0 and p.disabled:
                p.disabled = False      # reapparition manquee
                self.comment_respawn(link)
            p.ammo, p.hp = d[2], d[3]
        elif op == 0x31 and len(d) >= 2:
            p.ammo = d[1]
        elif op == 0x47 and len(d) >= 3:
            p.shots = max(p.shots, (d[1] << 8) | d[2])

    def paused_rx(self, link, d: bytes) -> None:
        """En pause, rien ne compte : on revide le chargeur et on rend les PV."""
        p, op = self.player(link), d[0]
        if p.out:
            return
        empty = (b"\x3b\x00", "pause: empty magazine (3B)")
        if (op == 0x31 and len(d) >= 2 and d[1] > 0) or (op == 0x32 and len(d) >= 3 and d[2] > 0):
            self.spawn(self.send(link, *empty))         # recharge ou tir pendant la pause
        elif op == 0x30 and p.hp:
            self.spawn(self.send(link, bytes([0x39, p.hp]), "pause: keep HP (39)"))
        elif op == 0x3F:
            p.disabled, p.hp = False, self.hp_max(link)
            self.spawn(self.apply_hp(link))
            self.spawn(self.send(link, *empty))

    # ---- pause
    async def pause(self) -> None:
        rnd = self.round
        if not self.running() or rnd.get("paused") or rnd.get("over") or time.time() < rnd["start"]:
            return
        now = time.time()
        rnd["paused"] = {"left": rnd["end"] - now, "at": now, "back": 0}
        rnd["end"] = now + 86400            # le chronometre repart a la reprise
        self.event("event.paused")
        for lk in rnd["links"]:
            if lk.connected and not self.player(lk).out:
                try:
                    await self.send(lk, b"\x3b\x00", "pause: empty magazine (3B)")
                except Exception as exc:  # noqa: BLE001
                    self.log("WARN", f"Pause: {exc!r}", lk)

    async def rearm(self, link) -> None:
        """Rend au blaster les PV et les munitions qu'il avait avant la pause."""
        p = self.player(link)
        p.triggers = 0
        if not p.disabled and p.hp:
            await self.send(link, bytes([0x39, p.hp]), "resume: HP (39)")
        ammo = self.mag(link) if p.disabled or p.ammo is None else p.ammo
        if ammo is not None:
            await self.send(link, bytes([0x3B, ammo]), "resume: ammo (3B)")

    async def resume(self) -> None:
        rnd = self.round
        hold = rnd.get("paused") if self.running() else None
        if not hold or hold["back"]:
            return
        hold["back"] = time.time() + 3          # 3 secondes pour se remettre en place
        await asyncio.sleep(3)
        if self.round is not rnd or rnd.get("paused") is not hold or not rnd.get("running"):
            return
        now = time.time()
        rnd["paused"] = None
        rnd["end"] = now + hold["left"]
        for lk in rnd["links"]:
            p = self.player(lk)
            if p.down_at:
                p.down_at += now - hold["at"]
            if p.out:
                continue
            if not lk.connected:
                self.to_rearm.add(lk.address)
                continue
            try:
                await self.rearm(lk)
            except Exception as exc:  # noqa: BLE001
                self.log("WARN", f"Resume: {exc!r}", lk)
        self.event("event.resumed")

    # ---- annonces du commentateur
    def voice_name(self, link) -> str:
        """Fichier qui prononce le nom du joueur ; a defaut, "joueur N"."""
        p = self.player(link)
        key = "name-" + slug(p.name)
        return key if p.name and self.sounds.has(key) else f"name-player-{p.number}"

    def sentence(self, key: str, pieces: list) -> list:
        """La phrase entiere si elle existe, sinon des morceaux."""
        return [key] if self.sounds.has(key) else pieces

    def cue(self, files: list, important: bool = True) -> None:
        self.cue_id += 1
        self.cues.append({"id": self.cue_id, "files": files, "important": important})
        del self.cues[:-20]

    def comment_elimination(self, link, killer_address) -> None:
        p, victim = self.player(link), self.voice_name(link)
        v = slug(p.name)
        files = ["fx-elim"]
        if self.round and not self.round.get("first_blood"):
            self.round["first_blood"] = True
            files.append("first-blood")
        killer = next((lk for lk in self.blasters() if lk.address == killer_address), None)
        k = random.randint(1, 3)
        if killer:
            files += self.sentence(f"duo-{slug(self.player(killer).name)}-{k}-{v}",
                                   [self.voice_name(killer), f"kills-{k}", victim])
        else:
            files += self.sentence(f"fall-{v}-{k}", [victim, f"down-{k}"])
        if p.lives_max and p.deaths >= p.lives_max:
            h = random.randint(1, 2)
            files += ["fx-out", *self.sentence(f"gone-{v}-{h}", [victim, f"out-{h}"])]
        elif p.lives_max and p.lives_max - p.deaths == 1:
            files += self.sentence(f"life-{v}", [victim, "last-life"])
        self.cue(files)

    def comment_respawn(self, link) -> None:
        p = self.player(link)
        if not p.out:
            k = random.randint(1, 3)
            back = self.sentence(f"respawn-{slug(p.name)}-{k}", [self.voice_name(link), f"back-{k}"])
            self.cue(["fx-respawn", *back], important=False)

    # ---- eliminations et score
    def credit_kill(self, link) -> None:
        """Attribue l'elimination au dernier tireur connu, avec les points d'equipe."""
        p = self.player(link)
        killer = self.players.get(p.last_hitter)
        if not killer or (self.round and self.round.get("goal_hit")):   # plus rien ne compte apres le score atteint
            return
        killer.kills += 1
        if (self.round and self.round.get("teams")                           # pas de points sur un coequipier
                and self.side(self.links[p.last_hitter]) != self.side(link)):
            killer.points += self.round["points_kill"]
            self.add_points(self.side(self.links[p.last_hitter]), self.round["points_kill"])
        self.check_goal()

    def eliminated(self, link, deaths: int) -> None:
        p = self.player(link)
        if p.out:          # deja hors jeu : ne compte plus et ne rapporte rien
            p.disabled, p.hp = True, 0
            return
        p.deaths, p.disabled, p.hp = deaths, True, 0
        p.down_at = time.time()
        killer = self.players.get(p.last_hitter)
        self.credit_kill(link)
        if killer:
            self.event("event.eliminated_by", "down", name=self.name(p), killer=self.name(killer))
        else:
            self.event("event.eliminated", "down", name=self.name(p))
        self.comment_elimination(link, p.last_hitter)
        if p.lives_max and p.deaths >= p.lives_max and not p.out:
            p.out, p.out_at = True, time.time()
            self.event("event.no_lives", "out", name=self.name(p))
            if self.opts["cut_out"] and link.connected:
                self.spawn(self.send(link, b"\x42", "no lives left: end (42)"))
            self.check_last_standing()

    def side(self, link):
        """Camp d'un blaster : son equipe, ou lui-meme en tous contre tous."""
        return link.team if link.team != FFA else link.address

    def add_points(self, side, points: int) -> None:
        score = self.round["score"]
        score[side] = score.get(side, 0) + points

    def score_table(self, rnd) -> list:
        """Points par camp, le meilleur en tete ; vide en chacun pour soi."""
        if not rnd or not rnd.get("teams"):
            return []
        table = []
        for side, points in rnd["score"].items():
            solo = not isinstance(side, int)      # joueur sans equipe dans un match par equipes
            name = self.name(self.player(self.links[side])) if solo else ""
            table.append({"side": side, "name": name, "team": FFA if solo else side, "points": points})
        return sorted(table, key=lambda r: -r["points"])

    def objective(self, team: int, points: int) -> None:
        """Points d'un objectif (future borne) : match par equipes en cours uniquement."""
        rnd = self.round
        if not self.running() or rnd.get("paused") or time.time() < rnd["start"] or team not in rnd.get("score", {}):
            return
        if not rnd.get("teams") or not 1 <= points <= 1000 or rnd.get("goal_hit"):
            return
        self.add_points(team, points)
        self.event(("event.objective_red", "event.objective_blue")[team], points=points)
        self.check_goal()

    def check_goal(self) -> None:
        """Fin avant le chrono des qu'une equipe (ou un joueur, en chacun pour soi) atteint le score."""
        rnd = self.round
        if not rnd or not rnd.get("running") or rnd.get("over") or not rnd.get("goal"):
            return
        if rnd["teams"]:
            best = max(rnd["score"].values(), default=0)
        else:
            best = max((self.player(lk).kills for lk in rnd["links"]), default=0)
        if best >= rnd["goal"]:
            rnd["over"] = rnd["goal_hit"] = True
            self.spawn(self.end_early(rnd, "event.goal_reached"))

    def check_last_standing(self) -> None:
        rnd = self.round
        if not rnd or not rnd.get("running") or rnd.get("over"):
            return
        sides = {self.side(lk) for lk in rnd["links"]}
        alive = {self.side(lk) for lk in rnd["links"] if not self.player(lk).out}
        if len(sides) >= 2 and len(alive) <= 1:
            rnd["over"] = True
            self.spawn(self.end_early(rnd, "event.last_side"))

    # ---- temps ajoute ou retire en pleine partie
    def add_time(self, seconds: int) -> None:
        rnd = self.round
        if not self.running() or rnd.get("over") or time.time() < rnd["start"]:
            return
        now, hold = time.time(), rnd.get("paused")
        left = hold["left"] if hold else rnd["end"] - now
        if seconds > 0:
            # le blaster a recu la duree + PAUSE_MARGIN : au-dela, il s'arreterait tout seul
            room = rnd["start"] + rnd["params"].duration + PAUSE_MARGIN - 30 - now
            new = max(left, min(left + seconds, room))
        else:
            new = max(min(left, MIN_LEFT), left + seconds)
        change = round(new - left)
        if not change:
            if seconds > 0:
                self.tell("msg.time_limit")
            return
        if hold:
            hold["left"] = new
        else:
            rnd["end"] = now + new
        self.event("event.time_added" if change > 0 else "event.time_removed", "down", s=abs(change))
        if change > 0:
            self.cue(["fx-beep", "bonus"])

    # ---- retrait d'un joueur en pleine partie
    async def remove_player(self, link) -> None:
        """Sort un joueur de la manche : son blaster est arrete et il n'apparait pas au palmares.
        Les points deja marques par son equipe restent. Il rejoue a la partie suivante."""
        rnd = self.round
        if not self.running() or time.time() < rnd["start"] or link not in rnd["links"]:
            return
        rnd["links"].remove(link)          # sur place : la surveillance de la manche suit la meme liste
        rnd.setdefault("removed", set()).add(link.address)
        rnd["score"].pop(link.address, None)
        self.to_rearm.discard(link.address)
        for lk in rnd["links"]:
            if self.player(lk).last_hitter == link.address:
                self.player(lk).last_hitter = None
        self.event("event.removed", name=self.name(self.player(link)))
        self.spawn(self.release_removed(link, rnd))
        if self.alone(rnd["links"]):
            rnd["over"] = True
            await self.end_early(rnd, "event.last_side")
        else:
            self.check_last_standing()

    async def release_removed(self, link, rnd: dict) -> None:
        """Fin de manche pour ce seul blaster : 42, 47 puis 59."""
        try:
            await self.send(link, b"\x42", "player removed: end (42)")
            await self.request(link, b"\x47", lambda d: d[:1] == b"\x47" and len(d) >= 3,
                               timeout=3.0, why="shots (47)")
            await asyncio.sleep(ble.OFFICIAL_DISENGAGE_DELAY)
            if self.round is rnd:          # pas si une nouvelle partie a deja commence
                await self.send(link, ble.p_simple(0x59), "leave base mode (59)")
                link.expected_drop = True
        except Exception as exc:  # noqa: BLE001
            self.log("WARN", f"Remove: {exc!r}", link)   # hors de portee : rien de plus a faire

    # ---- releve final : avant le palmares, chaque blaster doit avoir rendu son etat
    async def final_state(self, link, rnd: dict, state: dict) -> bool:
        """Lit l'etat (40), arrete le blaster (42) et relit ses tirs (47) ; faux s'il ne repond pas."""
        try:
            if not link.connected and not await self.connect(link.address, tries=1):
                return False
            if state["over"]:       # releve abandonne entre-temps : surtout ne plus rien envoyer
                return False
            now = await self.request(link, b"\x40", lambda d: d[:1] == b"\x40" and len(d) >= 4,
                                     timeout=2.0, why="final state (40)")
            await self.send(link, b"\x42", "end of round (42)")
            shots = await self.request(link, b"\x47", lambda d: d[:1] == b"\x47" and len(d) >= 3,
                                       timeout=3.0, why="final shots (47)")
        except Exception as exc:  # noqa: BLE001
            self.log("WARN", f"Sync: {exc!r}", link)
            return False
        if shots is None or state["over"] or self.round is not rnd:
            return False
        p = self.player(link)
        p.shots = max(p.shots, (shots[1] << 8) | shots[2])
        if now and now[1] > p.deaths and not p.out:     # elimine pendant qu'il etait hors de portee
            p.deaths = now[1]
            p.out = bool(p.lives_max and p.deaths >= p.lives_max)
            self.credit_kill(link)
        return True

    def ask_sync(self, links) -> None:
        files = ["fx-beep"]
        for lk in links:
            files += self.sentence(f"sync-{slug(self.player(lk).name)}", [self.voice_name(lk), "sync"])
        self.cue(files)

    async def sync_round(self, rnd: dict) -> None:
        """Releve tous les blasters de la manche. S'il en manque, on le demande a l'ecran et a la voix
        jusqu'a son retour, au bouton « sans attendre » ou pendant SYNC_WAIT secondes."""
        rnd["running"] = False              # plus de tirs comptes ni de resynchro en parallele
        state = {"missing": [], "over": False, "skip": asyncio.Event(), "until": 0.0}
        links = rnd["links"]
        present = [lk for lk in links if lk.connected]
        answers = await asyncio.gather(*(self.final_state(lk, rnd, state) for lk in present))
        answered = [lk for lk, ok in zip(present, answers) if ok]
        missing = [lk for lk in links if lk not in answered]
        if not missing:
            return
        state["missing"], state["until"] = missing, time.time() + SYNC_WAIT
        self.sync = state
        for lk in missing:
            self.event("event.sync_wait", name=self.name(self.player(lk)))
        tasks: dict = {}
        skip = asyncio.ensure_future(state["skip"].wait())
        spoken = 0.0
        try:
            await self.start_scan()
            while missing and not skip.done() and time.time() < state["until"]:
                if time.time() - spoken >= SYNC_REPEAT:
                    spoken = time.time()
                    self.ask_sync(missing)
                for lk in missing:
                    if lk.address not in tasks:
                        tasks[lk.address] = asyncio.ensure_future(self.final_state(lk, rnd, state))
                await asyncio.wait([*tasks.values(), skip], timeout=1.0, return_when=asyncio.FIRST_COMPLETED)
                for lk in list(missing):
                    task = tasks.get(lk.address)
                    if task and task.done():
                        del tasks[lk.address]
                        if task.result():
                            missing.remove(lk)
                            self.event("event.signal_back", name=self.name(self.player(lk)))
                        else:
                            await asyncio.sleep(0.5)
        finally:
            # une connexion encore en cours se termine seule, sans rien envoyer
            state["over"] = True
            skip.cancel()
            self.sync = None
        for lk in missing:
            self.event("event.sync_skipped", name=self.name(self.player(lk)))

    # ---- fin de partie
    async def end_early(self, rnd: dict, reason: str) -> None:
        self.event(reason)
        await asyncio.sleep(1.5)     # laisse arriver les dernieres trames
        if self.round is not rnd or not rnd.get("running"):
            return
        for lk in rnd["links"]:
            if lk.connected:
                try:
                    await self.send(lk, b"\x47", "final shot count")
                except Exception:  # noqa: BLE001
                    pass
        await asyncio.sleep(0.5)
        if self.round is rnd and rnd.get("running"):
            rnd["end"] = min(rnd["end"], time.time())
            await self.finish(rnd["links"])

    async def finish(self, links, slots=None, release=True) -> dict:
        """Une seule cloture a la fois ; on ne relance pas tant qu'elle n'est pas terminee."""
        async with self.end_lock:
            self.ending = True
            try:
                rnd = self.round
                # "running" : premiere cloture de cette manche (pas un deblocage lance ensuite)
                if rnd and rnd.get("running") and time.time() >= rnd["start"]:
                    slots = slots or sorted({lk.slot for lk in links})
                    await self.sync_round(rnd)
                    links = [lk for lk in links if lk.connected]
                await self.ask_battery(links)        # avant que les blasters ne se deconnectent
                await asyncio.sleep(0.4)
                if self.round:
                    self.make_result(self.round)     # sans attendre un blaster hors de portee
                return await super().finish(links, slots, release)
            finally:
                if self.round:
                    self.make_result(self.round)
                self.ending = False

    def make_result(self, rnd: dict) -> None:
        """Fige le classement final de la manche."""
        if rnd.get("result") or rnd.get("aborted") or time.time() < rnd["start"]:
            return
        players = [(lk, self.player(lk)) for lk in rnd["links"]]
        if not players:
            return
        ordered = sorted(players, key=lambda i: (-i[1].kills, i[1].deaths, -i[1].hits_given, i[1].hits_taken))
        table = self.score_table(rnd)
        winner = None                                   # joueur vainqueur, s'il y en a un seul
        if table:                                       # par equipes : le plus de points
            sides = {r["side"] for r in table if r["points"] == table[0]["points"]}
            winners = [lk for lk, _ in players if self.side(lk) in sides]
            if len(sides) > 1:
                title, cry = {"key": "result.draw"}, "draw"
            elif table[0]["team"] == FFA:
                winner = self.links[table[0]["side"]]
            else:
                red = table[0]["team"] == 0
                title, cry = {"key": "result.win_red" if red else "result.win_blue"}, "win-red" if red else "win-blue"
        else:                                           # chacun pour soi : eliminations, puis morts
            top = ordered[0][1]
            winners = [lk for lk, p in ordered if (p.kills, p.deaths) == (top.kills, top.deaths)]
            if top.kills and len(winners) == 1:
                winner = winners[0]
            else:
                title, cry = {"key": "result.draw"}, "draw"

        voice = ["fx-fanfare"]
        if winner:
            p = self.player(winner)
            title = {"key": "result.win_player", "vars": {"name": self.name(p)}}
            voice += self.sentence(f"winner-{slug(p.name)}", ["win-of", self.voice_name(winner)])
        else:
            voice.append(cry)
        best = max(players, key=lambda i: (i[1].kills, i[1].hits_given, -i[1].deaths))
        if best[1].kills or best[1].hits_given:
            voice += self.sentence(f"mvp-{slug(best[1].name)}", ["best", self.voice_name(best[0])])
        sharp = [(min(100, round(100 * p.hits_given / p.shots)), lk) for lk, p in players if p.shots >= 5]
        if sharp and max(x for x, _ in sharp) > 0:
            lk = max(sharp, key=lambda i: i[0])[1]
            voice += self.sentence(f"sharp-{slug(self.player(lk).name)}", ["sharpest", self.voice_name(lk)])

        rows = []
        for lk, p in ordered:
            batt, pct = self.battery(lk)
            rows.append({"name": self.name(p), "team": lk.team, "slot": lk.slot, "kills": p.kills,
                         "deaths": p.deaths, "given": p.hits_given, "taken": p.hits_taken, "shots": p.shots,
                         "out": p.out, "points": p.points, "win": lk in winners, "avatar": self.avatar_of(lk),
                         "batt": batt, "batt_pct": pct,
                         "precision": min(100, round(100 * p.hits_given / p.shots)) if p.shots else None})
        rnd["result"] = {"id": int(rnd["start"] * 1000), "title": title, "rows": rows, "voice": voice,
                         "score": table}
        if any(p.shots or p.hits_given for _, p in ordered):     # une manche sans un tir ne compte pas
            try:
                self.history.add(rnd["start"], title["key"] == "result.draw",
                                 [{"name": p.name, "kills": p.kills, "deaths": p.deaths, "given": p.hits_given,
                                   "shots": p.shots, "win": lk in winners} for lk, p in ordered])
            except OSError as exc:
                self.log("WARN", f"History: {exc!r}")

    # ---- depart
    async def setup_link(self, link, p) -> None:
        # le maximum d'attente de la manche ne doit pas rogner le temps choisi pour ce joueur
        own = self.player(link).respawn
        await super().setup_link(link, dataclasses.replace(
            p, cd_max=max(p.cd_max, own), duration=min(65535, p.duration + PAUSE_MARGIN)))

    async def restart_blaster(self, link, rnd: dict) -> None:
        """Un blaster a ignore le depart : on lui renvoie ses reglages puis 41."""
        p = self.player(link)
        p.restarted = True
        self.log("WARN", "Start ignored: sending again", link)
        self.event("event.restarted", name=self.name(p))
        await self.setup_link(link, dataclasses.replace(rnd["params"], pre_delay=1))
        await self.send(link, ble.p_start(1), "new start (41)")
        await asyncio.sleep(1.5)
        p.triggers, p.hp = 0, self.hp_max(link)
        await self.apply_hp(link)

    async def check_started(self, link, rnd: dict) -> None:
        """Le depart remet le compteur de tirs (47) a zero. S'il reste plus grand que les tirs
        vus depuis le depart, le blaster n'a pas demarre."""
        reply = await self.request(link, b"\x47", lambda d: d[:1] == b"\x47" and len(d) >= 3,
                                   timeout=3.0, why="start check (47)")
        if reply and ((reply[1] << 8) | reply[2]) > self.player(link).shots and self.running():
            await self.restart_blaster(link, rnd)

    async def watch_round(self, rnd: dict) -> None:
        await asyncio.sleep(max(0, rnd["start"] - time.time()) + 0.7)
        links = rnd["links"]
        for lk in links:
            self.player(lk).hp = self.hp_max(lk)
        await asyncio.gather(*(self.apply_hp(lk) for lk in links), return_exceptions=True)
        await asyncio.gather(*(self.check_started(lk, rnd) for lk in links if lk.connected),
                             return_exceptions=True)
        ticks = 0
        while rnd["running"] and time.time() < rnd["end"]:
            if rnd.get("paused"):
                await asyncio.sleep(0.5)
                continue
            ticks += 1
            if ticks % 30 == 1:
                await self.ask_battery(links)
            for lk in links:
                if lk.connected and not self.player(lk).out:
                    try:
                        await self.send(lk, b"\x40", "poll")
                        if ticks % 5 == 0:
                            await self.send(lk, b"\x47", "shot poll")
                        p = self.player(lk)
                        # gachettes sans aucun tir alors que le chargeur est plein : pas demarre
                        if p.triggers >= 4 and not p.shots and p.ammo and not p.disabled and not p.restarted:
                            await self.restart_blaster(lk, rnd)
                    except Exception:  # noqa: BLE001
                        pass
            await asyncio.sleep(1.0)
        # fin du temps : cloture, sauf si quelqu'un l'a deja faite (Arreter ou nouvelle partie)
        await asyncio.sleep(2.0)
        if self.round is rnd and rnd["running"]:
            await self.finish(links)

    def alone(self, links) -> bool:
        """Vrai s'il n'y a pas au moins deux camps : un seul joueur, ou tous dans la meme equipe."""
        return len({self.side(lk) for lk in links}) < 2

    async def start_game(self) -> None:
        if self.ending:
            self.log("INFO", "Waiting for the previous round to close")
        async with self.end_lock:
            pass
        if self.round and self.round.get("running"):
            await self.finish(self.blasters())
        links = self.blasters()
        if not links:
            self.tell("msg.no_blaster")
            return
        if self.alone(links):
            self.tell("msg.no_opponent")
            return
        used: set[int] = set()
        for lk in links:
            if lk.slot in used:
                lk.slot = next(s for s in range(2, 64) if s not in used)
            used.add(lk.slot)
            self.player(lk).reset()
        self.feed.clear()
        self.to_rearm.clear()
        self.save()
        o = self.opts
        await self.start_scan()
        # apres une fin de manche le blaster se deconnecte : on attend qu'il se re-annonce
        limit = time.time() + 8
        while time.time() < limit and any(not lk.connected and time.time() - lk.adv_seen > 3 for lk in links):
            await asyncio.sleep(0.3)
        # un blaster qui ne s'annonce plus (eteint, hors de portee) n'a droit qu'a un essai
        await asyncio.gather(*(self.connect(lk.address, tries=3 if time.time() - lk.adv_seen < 5 else 1)
                               for lk in links), return_exceptions=True)
        present = [lk for lk in links if lk.connected]
        for lk in present:
            try:
                await self.apply_attrs(lk)
            except Exception as exc:  # noqa: BLE001
                self.log("WARN", f"Settings: {exc!r}", lk)
        if self.alone(present):
            self.tell("msg.no_opponent")
            return
        previous = self.round
        await self.start_round(present, ble.Params(duration=o["duration"], pre_delay=o["pre_delay"],
                                                 volume=o["volume"], cd_max=o["cd_max"], cd_inc=o["cd_inc"]))
        if self.round is previous:
            self.tell("msg.launch_failed")
            return
        if self.alone(self.round["links"]):      # un blaster n'a pas pris le depart
            self.round["aborted"] = True
            self.round["end"] = min(self.round["end"], time.time())
            self.tell("msg.no_opponent")
            await self.finish(self.blasters())
            return
        rnd = self.round
        rnd["teams"] = any(lk.team != FFA for lk in rnd["links"])
        rnd["points_kill"] = o["points_kill"]
        rnd["score"] = {self.side(lk): 0 for lk in rnd["links"]}
        rnd["goal"] = o["goal_points"] if rnd["teams"] else o["goal_kills"]
        self.request_voices()
        self.event("event.started")
        missing = [self.name(self.player(lk)) for lk in links if lk not in rnd["links"]]
        if missing:
            self.tell("msg.started_without", names=", ".join(missing))
        self.spawn(self.watch_round(rnd))

    # ---- commandes venant de la page
    def set_options(self, c: dict) -> None:
        for key, (low, high) in LIMITS.items():
            if key in c:
                self.opts[key] = max(low, min(high, int(c[key] or 0)))
        for key in ("remote", "cut_out", "siren_loop", "voice_auto"):
            if key in c:
                self.opts[key] = bool(c[key])
        if c.get("siren") in dict(self.sounds.sirens()):
            self.opts["siren"] = c["siren"]
        if "music" in c and (c["music"] in ("", "off") or c["music"] in self.sounds.own_music()):
            self.opts["music"] = c["music"]
        if c.get("lang") in dict(self.i18n.languages()) and c["lang"] != self.i18n.lang:
            self.opts["lang"] = self.i18n.set(c["lang"])
            self.message = None
            self.studio.cancel()
            self.request_voices()
        if c.get("voice") in [v for _, v in self.i18n.pack()["meta"]["voices"]] and c["voice"] != self.voice():
            self.opts["voices"][self.i18n.lang] = c["voice"]
            self.studio.cancel()
            self.request_voices()
        if "voice_auto" in c:
            if self.opts["voice_auto"]:
                self.request_voices()
        self.config.save()

    async def command(self, c: dict) -> None:
        action = c.get("action")
        self.message = None
        # changer un joueur en pleine manche fausserait les scores et les reglages deja envoyes
        closing = self.ending and not (self.round and self.round.get("result"))
        if action in ("player", "copy") and (self.running() or self.starting or closing):
            self.tell("setup.locked")
            return
        if action == "scan":
            await self.start_scan()
        elif action == "connect":
            await asyncio.gather(*(self.connect(lk.address) for lk in self.blasters()))
            await self.push_settings(self.blasters())
            await self.ask_battery(self.blasters())
            self.request_voices()
        elif action == "start" and not self.running() and not self.starting:
            self.starting = True
            try:
                await self.start_game()
            finally:
                self.starting = False
        elif action == "stop" and not self.ending and self.round and self.round.get("running"):
            self.event("event.stopped")
            self.round["end"] = min(self.round["end"], time.time())
            self.round["paused"] = None
            await self.finish(self.blasters())
        elif action == "forget_match":
            self.history.remove_last()
        elif action == "forget_player":
            self.history.forget(str(c.get("name", "")))
        elif action == "time":
            self.add_time(max(-600, min(600, int(c.get("seconds", 0)))))
        elif action == "remove" and c.get("address") in self.links:
            await self.remove_player(self.links[c["address"]])
        elif action == "skip_sync":
            if self.sync:
                self.sync["skip"].set()
        elif action == "pause":
            await self.pause()
        elif action == "resume":
            await self.resume()
        elif action == "objective":
            self.objective(int(c.get("team", -1)), int(c.get("points", 0)))
        elif action == "volume":
            await self.set_volume(self.opts["volume"] + max(-31, min(31, int(c.get("delta", 0)))))
        elif action == "unstick":
            await self.unstick(self.blasters())
        elif action == "voices":
            self.request_voices(force=True)
        elif action == "options":
            if "volume" in c:
                await self.set_volume(int(c["volume"] or 0))
            self.set_options(c)
        elif action == "copy" and c.get("address") in self.links:
            source = self.player(self.links[c["address"]])
            for lk in self.blasters():
                for key in SETTINGS:
                    setattr(self.player(lk), key, getattr(source, key))
            self.save()
            await self.push_settings(self.blasters())
        elif action == "player" and c.get("address") in self.links:
            await self.edit_player(self.links[c["address"]], c)

    async def edit_player(self, lk, c: dict) -> None:
        p = self.player(lk)
        if "name" in c:
            p.name = str(c["name"]).strip()[:20]
        for key in SETTINGS:
            if key in c:
                high = ATTRS[key][1] if key in ATTRS else 99
                setattr(p, key, max(0, min(high, int(c[key] or 0))))
        if "avatar" in c:
            p.avatar = c["avatar"] if c["avatar"] in media.AVATARS else ""
        if c.get("batt_full"):
            p.batt_full = self.battery(lk)[0] or p.batt_full
        if "team" in c and int(c["team"]) in (0, 1, 2):
            if lk.connected:
                await self.set_team([lk], int(c["team"]))
            else:
                lk.team = int(c["team"])
        self.save()
        if "name" in c:
            self.request_voices()
        await self.push_settings([lk])

    # ---- etat envoye a la page
    def avatar_of(self, link) -> str:
        own, names = self.player(link).avatar, self.avatars.names
        if own in names or not names:
            return own
        return names[(link.slot - 2) % len(names)]

    def player_state(self, lk, now: float) -> dict:
        p = self.player(lk)
        batt, pct = self.battery(lk)
        return {
            "address": lk.address, "slot": lk.slot, "number": p.number, "team": lk.team, "connected": lk.connected,
            "name": self.name(p), "custom_name": p.name,
            "hp_start": p.hp_start, "lives_max": p.lives_max, "hp": p.hp, "damage": p.damage,
            "respawn": p.respawn, "ammo_max": p.ammo_max, "reload": p.reload,
            "eff_reload": self.effective(lk, "reload"), "hp_max": self.hp_max(lk),
            "eff_damage": self.effective(lk, "damage"), "eff_respawn": self.effective(lk, "respawn"),
            "ammo": p.ammo, "mag": self.mag(lk), "deaths": p.deaths, "kills": p.kills,
            "hits_taken": p.hits_taken, "hits_given": p.hits_given, "shots": p.shots, "points": p.points,
            "disabled": p.disabled, "out": p.out, "avatar": self.avatar_of(lk),
            "in_match": bool(self.round and lk in self.round["links"]),
            "removed": bool(self.round and lk.address in self.round.get("removed", ())),
            "hit_by": p.last_hitter, "last_target": p.last_target,
            "down_for": round(now - p.down_at, 1) if p.disabled and p.down_at else 0,
            "batt": batt, "batt_pct": pct, "model": p.model, "rssi": lk.rssi}

    def phase(self, now: float):
        """(phase, secondes restantes)"""
        rnd, phase, left = self.round, "idle", self.opts["duration"]
        if rnd:
            if rnd.get("running") and now < rnd["start"]:
                phase, left = "countdown", rnd["start"] - now
            elif self.running():
                phase, left = "play", rnd["end"] - now
                hold = rnd.get("paused")
                if hold:
                    phase, left = "resume" if hold["back"] else "pause", hold["left"]
            else:
                phase, left = "over", 0
        if self.starting:
            phase = "setup"
        elif self.sync:
            phase, left = "sync", 0
        elif self.ending and not (rnd and rnd.get("result")):
            phase = "closing"
        return phase, int(left + 0.99)

    async def snapshot(self) -> dict:
        now = time.time()
        rnd = self.round
        phase, left = self.phase(now)
        playing = phase in ("play", "pause", "resume", "closing", "sync")
        goal = {"value": rnd.get("goal", 0) if rnd and playing else 0, "hit": bool(rnd and rnd.get("goal_hit"))}
        meta = self.i18n.pack()["meta"]
        return {
            "phase": phase, "left": left, "opts": self.opts, "lang": self.i18n.lang,
            "languages": self.i18n.languages(), "voice": self.voice(), "voices": meta["voices"],
            "voicegen": self.studio.progress(),
            "players": [self.player_state(lk, now) for lk in sorted(self.blasters(), key=lambda x: x.slot)],
            "feed": self.feed, "message": self.message, "address": self.address,
            "history": self.history.version, "names": self.history.names(),
            "sync": {"left": max(0, int(self.sync["until"] - now + 0.99)),
                     "players": [{"name": self.name(self.player(lk)), "team": lk.team}
                                 for lk in self.sync["missing"]]} if self.sync else None,
            "result": rnd.get("result") if rnd and phase == "over" else None,
            "score": self.score_table(rnd) if playing or phase == "over" else [], "goal": goal,
            "resume_in": max(0, int(rnd["paused"]["back"] - now + 0.99)) if phase == "resume" else 0,
            "sirens": self.sounds.sirens(), "avatars": self.avatars.names,
            "music": self.sounds.music_list(), "music_track": self.sounds.music_track(self.opts["music"]),
            "images": sorted(media.images(self.assets, self.data)), "cues": self.cues,
            "log": self.lines, "scanning": self.scanning}
