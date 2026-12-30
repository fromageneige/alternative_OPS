# -*- coding: utf-8 -*-
"""Liaison Bluetooth avec les blasters NERF Laser Ops Pro (bleak).

Protocole etabli par l'analyse de l'application officielle et des essais sur de vrais blasters :
  * commandes, messages et etat annonce ("NerfV") ;
  * connexion de plusieurs blasters, preparation, depart et fin de manche ;
  * deblocage d'un blaster reste en manche ;
  * blasters simules (sans Bluetooth) ;
  * journal technique en anglais (*.jsonl).
"""
from __future__ import annotations

import asyncio
import json
import os
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

# --------------------------------------------------------------------------
# Constantes du protocole
# --------------------------------------------------------------------------
SERVICE_UUID = "073e1435-85d1-455c-97cd-0b8262f20eac"
NOTIFY_UUID = "073e1382-85d1-455c-97cd-0b8262f20eac"
WRITE_UUID = "073e1383-85d1-455c-97cd-0b8262f20eac"

MIN_WRITE_GAP = 0.12          # s entre deux ecritures vers un meme blaster
ADV_STATE_INDEX = 11          # octet d'etat dans les donnees constructeur (ManufData[11])
ADV_STATES = {
    0xDD: ("DEFAULT", "free"),
    0xAA: ("BSG_ACTIVE", "base mode: round running"),
    0xEE: ("BSG_EOL", "base mode: EOL (meaning unconfirmed)"),
    0xBB: ("BSG_OVER", "base mode: round over"),
}
FREE_STATES = {0xDD}
OFFICIAL_DISENGAGE_DELAY = 4.0   # l'appli attend 4 s apres la reponse 47 avant d'envoyer 59

TEAMS = {0: "Red", 1: "Blue", 2: "Free for all"}

TX_NAMES = {
    0x20: "REQUEST_MAC_ID", 0x33: "REQUEST_TEAM", 0x34: "REQUEST_BLASTER_TYPE",
    0x35: "REQUEST_BLASTER_ATTRIBUTES", 0x36: "SET_BLASTER_ATTRIBUTES",
    0x37: "POWER_SHOT_ENABLE", 0x38: "REQUEST_HIT_POINTS", 0x39: "SET_HIT_POINTS",
    0x3A: "REQUEST_AMMO_LEVEL", 0x3B: "SET_AMMO_LEVEL", 0x3C: "SET_RESPAWN_TIME",
    0x3D: "SET_TEAM", 0x40: "REQUEST_GAME_UPDATE", 0x41: "START_GAME", 0x42: "END_GAME",
    0x43: "SET_SOUND_PACKAGE", 0x44: "SET_PLAYER_ID", 0x46: "SET_BLASTER_TYPE",
    0x47: "REQUEST_GAME_STATUS", 0x48: "REQUEST_PLAYER_ID", 0x49: "SET_PLAYER_AND_TEAM",
    0x4A: "GAME_SETUP", 0x4B: "REQUEST_FIRMWARE_VER", 0x4C: "SET_DISABLED_COOLDOWN",
    0x4D: "SET_DAMAGE_MODIFIER", 0x4E: "PLAY_SOUND", 0x4F: "TOGGLE_DEVICE_SOUND",
    0x50: "OVERRIDE_LED_COLOR", 0x51: "REQUEST_BATTERY_LEVEL", 0x53: "HEALING_MODE_ENABLE",
    0x54: "REQUEST_STAT_ON_PLAYER", 0x55: "REQUEST_DAMAGE_MODIFIER",
    0x56: "CLEAR_BLASTER_ATTRIBUTE", 0x57: "SAVE_BLASTER_ATTRIBUTE",
    0x58: "ENGAGE_BASE_STATION", 0x59: "DISENGAGE_BASE_STATION", 0x5A: "SIMULATE_HIT",
    0x5B: "SET_VOLUME", 0x5C: "HEALING_MODE_DISABLE",
}
RX_NAMES = {
    0x20: "REPORT_MAC_ID", 0x30: "REPORT_HIT", 0x31: "REPORT_RELOAD",
    0x32: "REPORT_SHOT_FIRED", 0x33: "REPORT_TEAM", 0x34: "REPORT_BLASTER_TYPE",
    0x35: "REPORT_BLASTER_ATTRIBUTES", 0x38: "REPORT_HIT_POINTS",
    0x3A: "REPORT_AMMO_LEVEL", 0x3E: "REPORT_PLAYER_DISABLED",
    0x3F: "REPORT_PLAYER_RESPAWN", 0x40: "REPORT_GAME_UPDATE",
    0x47: "REPORT_GAME_STATUS", 0x48: "REPORT_PLAYER_ID", 0x49: "REPORT_TRIGGER_PULLED",
    0x4B: "REPORT_FIRMWARE_VER", 0x4D: "REPORT_DAMAGE_MODIFIER",
    0x51: "REPORT_BATTERY_LEVEL", 0x52: "REPORT_RELOAD_START", 0x54: "REPORT_STAT_ON_PLAYER",
}
# --------------------------------------------------------------------------
# Trames
# --------------------------------------------------------------------------
def u16(v: int) -> bytes:
    v = max(0, min(0xFFFF, int(v)))
    return bytes([v >> 8, v & 0xFF])


def b8(v: int) -> int:
    return max(0, min(0xFF, int(v)))


def p_simple(op: int) -> bytes:
    return bytes([op])


def p_player_team(slot: int, team: int) -> bytes:
    return bytes([0x49, b8(slot), b8(team)])


def p_game_setup(duration_s: int = 300, pre_delay_s: int = 10, cd_inc: int = 0,
                 cd_max: int = 10, count_max: int = 0xFF, hd_start_s: int = 0,
                 hd_tick_s: int = 0, hd_value: int = 0) -> bytes:
    """4A, 12 octets. Delai de depart en ms sur 16 bits (max ~65 s)."""
    pre_ms = (int(pre_delay_s) * 1000) & 0xFFFF
    return (bytes([0x4A, b8(cd_inc), b8(cd_max), b8(count_max)]) + u16(duration_s)
            + u16(hd_start_s) + bytes([b8(hd_tick_s), b8(hd_value)]) + u16(pre_ms))


def p_start(delay_s: int) -> bytes:
    return bytes([0x41]) + u16((int(delay_s) * 1000) & 0xFFFF)


def p_volume(v: int) -> bytes:
    return bytes([0x5B, max(0, min(0x1F, int(v)))])


def p_stat_on_player(slot: int) -> bytes:
    return bytes([0x54, b8(slot)])


def hx(d: bytes) -> str:
    return " ".join(f"{x:02X}" for x in d)


def decode_tx(d: bytes) -> str:
    if not d:
        return "vide"
    return TX_NAMES.get(d[0], f"0x{d[0]:02X}?")


def decode_rx(d: bytes) -> str:
    if not d:
        return "vide"
    op = d[0]
    name = RX_NAMES.get(op, f"0x{op:02X}?")
    n = len(d)
    try:
        if op == 0x30 and n >= 5:
            return (f"{name}: shooter team={d[1]} shooter={d[2]} damage={d[3]} "
                    f"HP left={d[4]} (same team as blaster = heal)")
        if op == 0x31 and n >= 2:
            return f"{name}: ammo={d[1]}"
        if op == 0x32 and n >= 3:
            return f"{name}: ammo left={d[2]}"
        if op == 0x40 and n >= 4:
            return f"{name}: deaths={d[1]} ammo={d[2]} HP={d[3]}"
        if op == 0x47 and n >= 3:
            return f"{name}: shots this round={(d[1] << 8) | d[2]}"
        if op == 0x54 and n >= 5:
            return (f"{name}: opponent={d[4]} hits taken={(d[1] << 8) | d[2]} "
                    f"eliminated by them={d[3]}")
        if op == 0x51 and n >= 3:
            return f"{name}: battery={(d[1] << 8) | d[2]}"
        if op == 0x35 and n >= 13:
            return (f"{name}: sound={d[1]} max ammo={d[2]} damage={d[3]} reload={d[4]} "
                    f"rate={d[5]} type={d[6]} HP={d[7]} level={d[8]} names={d[9]}/{d[10]} "
                    f"respawn={d[12]}")
        if op in (0x33, 0x34, 0x38, 0x3A, 0x48, 0x4B) and n >= 2:
            return f"{name}: {d[1]}"
        if op == 0x4D and n >= 3:
            return f"{name}: multiplier={d[1]} subtraction={d[2]}"
    except Exception:
        pass
    return name


def parse_adv(payload: Optional[bytes]) -> dict:
    """Donnees constructeur d'un blaster : [6]=niveau [7][8]=noms [11]=etat."""
    info: dict[str, Any] = {"raw": payload.hex(" ") if payload else "", "state": None}
    if payload and len(payload) >= 9:
        info["level"], info["n1"], info["n2"] = payload[6], payload[7], payload[8]
    if payload and len(payload) > ADV_STATE_INDEX:
        info["state"] = payload[ADV_STATE_INDEX]
    return info


def adv_state_text(state: Optional[int]) -> str:
    if state is None:
        return "?"
    if state in ADV_STATES:
        return f"{ADV_STATES[state][0]} ({ADV_STATES[state][1]})"
    return f"unknown 0x{state:02X}"


# --------------------------------------------------------------------------
# Journal
# --------------------------------------------------------------------------
class Journal:
    def __init__(self, folder: str):
        os.makedirs(folder, exist_ok=True)
        self.path = os.path.join(folder, "alternative_ops_" + time.strftime("%Y%m%d_%H%M%S") + ".jsonl")
        self._f = open(self.path, "a", encoding="utf-8")
        self._lock = threading.Lock()

    def write(self, **rec: Any) -> None:
        rec["t"] = round(time.time(), 3)
        rec["iso"] = time.strftime("%H:%M:%S")
        with self._lock:
            self._f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            self._f.flush()

    def close(self) -> None:
        with self._lock:
            self._f.close()


# --------------------------------------------------------------------------
# Un blaster vu depuis le PC
# --------------------------------------------------------------------------
@dataclass
class Link:
    address: str
    name: str = ""
    device: Any = None
    rssi: Optional[int] = None
    adv_raw: str = ""
    adv_state: Optional[int] = None
    adv_seen: float = 0.0
    level: Optional[int] = None
    slot: int = 2
    team: int = 0
    conn: Any = None
    connected: bool = False
    expected_drop: bool = False
    last_write: float = 0.0
    wlock: asyncio.Lock = field(default_factory=asyncio.Lock)
    cxlock: asyncio.Lock = field(default_factory=asyncio.Lock)
    last_rx: dict = field(default_factory=dict)   # dernier message recu, par code
    waiters: list = field(default_factory=list)   # (predicat, future)
    stats: dict = field(default_factory=dict)

    @property
    def label(self) -> str:
        return f"{self.name or 'blaster'}[{self.address[-5:]}|J{self.slot}]"

    def free(self, max_age: float = 4.0) -> bool:
        return self.adv_state in FREE_STATES and (time.time() - self.adv_seen) < max_age


@dataclass
class Params:
    duration: int = 120
    pre_delay: int = 10
    volume: int = 31
    cd_inc: int = 0
    cd_max: int = 10
    count_max: int = 255
    hd_start: int = 0
    hd_tick: int = 0
    hd_value: int = 0


# --------------------------------------------------------------------------
# Moteur : scan, connexions, manches (independant de l'interface)
# --------------------------------------------------------------------------
class Bench:
    def __init__(self, backend: Any, emit: Callable[[str, Any], None], journal: Journal):
        self.backend = backend
        self.emit = emit
        self.journal = journal
        self.links: dict[str, Link] = {}
        self.show_all = False
        self.scanning = False
        self.round: Optional[dict] = None
        self._tasks: set = set()
        self.write_response = False

    # ---- utilitaires
    def log(self, level: str, text: str, link: Optional[Link] = None, **extra: Any) -> None:
        self.journal.write(level=level, addr=link.address if link else None,
                           blaster=link.label if link else None, text=text, **extra)
        self.emit("log", (level, (link.label + " : " if link else "") + text))

    def spawn(self, coro: Any) -> asyncio.Future:
        task = asyncio.ensure_future(coro)
        self._tasks.add(task)

        def done(t: asyncio.Future) -> None:
            self._tasks.discard(t)
            if not t.cancelled() and t.exception() is not None:
                self.log("ERR", f"Task interrupted: {t.exception()!r}")
        task.add_done_callback(done)
        return task

    # ---- scan
    async def start_scan(self) -> None:
        if self.scanning:
            return
        await self.backend.start_scan(self._on_adv)
        self.scanning = True
        self.log("INFO", "Scan started")

    async def stop_scan(self) -> None:
        if not self.scanning:
            return
        await self.backend.stop_scan()
        self.scanning = False
        self.log("INFO", "Scan stopped")

    def _on_adv(self, address: str, name: str, rssi: Optional[int], payload: Optional[bytes],
                services: list, device: Any) -> None:
        is_nerf = ("nerf" in (name or "").lower()) or (SERVICE_UUID in [s.lower() for s in services])
        link = self.links.get(address)
        if link is None:
            if not (is_nerf or self.show_all):
                return
            link = Link(address=address, name=name or "")
            link.slot = 2 + min(len(self.links), 3)
            self.links[address] = link
            self.log("INFO", f"Blaster found ({address}, name '{name}')", link)
        if name:
            link.name = name
        link.device = device
        link.rssi = rssi
        info = parse_adv(payload)
        old_state = link.adv_state
        link.adv_raw = info["raw"]
        link.adv_state = info["state"]
        link.level = info.get("level")
        link.adv_seen = time.time()
        if info["state"] != old_state:
            self.log("ADV", f"Advertised state: {adv_state_text(info['state'])}  [data: {info['raw']}]", link)

    # ---- connexion
    async def connect(self, address: str, tries: int = 3) -> bool:
        link = self.links[address]
        async with link.cxlock:
            if link.connected:
                return True
            for i in range(1, tries + 1):
                try:
                    self.log("INFO", f"Connecting ({i}/{tries})...", link)
                    link.expected_drop = False
                    conn = await self.backend.connect(
                        link, lambda d, lk=link: self._on_rx(lk, d), lambda lk=link: self._on_drop(lk))
                    link.conn = conn
                    link.connected = True
                    self.log("INFO", "Connected, notifications on", link)
                    return True
                except Exception as exc:  # noqa: BLE001
                    self.log("WARN", f"Connection failed: {exc!r}", link)
                    await asyncio.sleep(1.0)
            return False

    async def disconnect(self, address: str, expected: bool = True) -> None:
        link = self.links[address]
        if link.conn is not None:
            link.expected_drop = expected
            try:
                await link.conn.disconnect()
            except Exception as exc:  # noqa: BLE001
                self.log("WARN", f"Disconnect: {exc!r}", link)
        link.connected = False

    def _on_drop(self, link: Link) -> None:
        was = link.connected
        link.connected = False
        if was:
            self.log("DROP", "Link lost" + (" (expected)" if link.expected_drop else " (NOT requested)"), link)
        for _, fut in link.waiters:
            if not fut.done():
                fut.cancel()
        link.waiters.clear()

    # ---- ecriture / reception
    async def send(self, link: Link, data: bytes, why: str = "") -> None:
        if not link.connected or link.conn is None:
            raise ConnectionError("blaster not connected")
        async with link.wlock:
            gap = time.monotonic() - link.last_write
            if gap < MIN_WRITE_GAP:
                await asyncio.sleep(MIN_WRITE_GAP - gap)
            await link.conn.write(bytes(data), response=self.write_response)
            link.last_write = time.monotonic()
        self.log("TX", f"{hx(data)}  {decode_tx(data)}" + (f"  ({why})" if why else ""), link, hex=hx(data))

    async def request(self, link: Link, data: bytes, pred: Callable[[bytes], bool],
                      timeout: float = 3.0, why: str = "") -> Optional[bytes]:
        fut: asyncio.Future = asyncio.get_running_loop().create_future()
        entry = (pred, fut)
        link.waiters.append(entry)
        try:
            await self.send(link, data, why)
            return await asyncio.wait_for(fut, timeout)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            return None
        finally:
            if entry in link.waiters:
                link.waiters.remove(entry)

    def _on_rx(self, link: Link, d: bytes) -> None:
        d = bytes(d)
        if d:
            link.last_rx[d[0]] = d
        self.log("RX", f"{hx(d)}  {decode_rx(d)}", link, hex=hx(d))
        for pred, fut in list(link.waiters):
            try:
                ok = pred(d)
            except Exception:  # noqa: BLE001
                ok = False
            if ok and not fut.done():
                fut.set_result(d)
                link.waiters.remove((pred, fut))
                break

    # ---- attentes
    async def wait_drop(self, link: Link, timeout: float) -> bool:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if not link.connected:
                return True
            await asyncio.sleep(0.2)
        return not link.connected

    async def wait_free(self, link: Link, timeout: float) -> bool:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if link.free():
                return True
            await asyncio.sleep(0.3)
        return link.free()

    async def ensure_connected(self, link: Link, timeout: float = 25.0) -> bool:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if link.connected:
                return True
            if link.device is not None or self.backend.can_connect_by_address:
                if await self.connect(link.address, tries=1):
                    return True
            await asyncio.sleep(1.5)
        return link.connected

    # ---- preparation d'une manche
    async def setup_link(self, link: Link, p: Params) -> None:
        await self.send(link, p_player_team(link.slot, link.team), "player and team")
        await self.send(link, p_game_setup(p.duration, p.pre_delay, p.cd_inc, p.cd_max, p.count_max,
                                           p.hd_start, p.hd_tick, p.hd_value), "round settings")
        await self.send(link, p_volume(p.volume), "volume")
        reply = await self.request(link, p_simple(0x35), lambda d: d[:1] == b"\x35" and len(d) >= 13,
                                   timeout=4.0, why="attributs")
        if reply is None:
            self.log("WARN", "No reply to 35 (attributes)", link)
        elif reply[8] == 0 and reply[9] == 0 and reply[10] == 0:
            self.log("WARN", "Empty profile (level/names): left untouched as a precaution.", link)

    async def start_round(self, links: list[Link], p: Params) -> None:
        """Prepare les blasters puis les fait tous partir en meme temps (41)."""
        if self.round is not None and self.round.get("running"):
            self.log("WARN", "A round is already running (Stop or Unstick)")
            return
        # 1) connexion de tous ceux qui ne le sont pas encore (les connexions sont serialisees par le pilote)
        missing = [lk for lk in links if not lk.connected]
        if missing:
            self.log("INFO", f"Connecting {len(missing)} blaster(s)...")
            await asyncio.gather(*(self.connect(lk.address) for lk in missing))
        # 2) preparation en PARALLELE (chaque blaster a sa propre file d'ecriture)

        async def prep(link: Link) -> bool:
            if not link.connected:
                self.log("WARN", "Not connected: skipped", link)
                return False
            try:
                await self.setup_link(link, p)
                return True
            except Exception as exc:  # noqa: BLE001
                self.log("ERR", f"Setup failed: {exc!r}", link)
                return False
        flags = await asyncio.gather(*(prep(lk) for lk in links))
        ready = [lk for lk, ok in zip(links, flags) if ok]
        if not ready:
            self.log("ERR", "No blaster ready")
            return
        for link in ready:
            link.stats.clear()
        # 3) depart quasi simultane : toutes les ecritures partent en meme temps
        stamps: dict[str, float] = {}

        async def go(link: Link) -> None:
            try:
                await self.send(link, p_start(p.pre_delay), "start (41)")
                stamps[link.address] = time.monotonic()
            except Exception as exc:  # noqa: BLE001
                self.log("ERR", f"Start failed: {exc!r}", link)
        t0 = time.time()
        await asyncio.gather(*(go(lk) for lk in ready))
        if len(stamps) > 1:
            skew = (max(stamps.values()) - min(stamps.values())) * 1000
            self.log("INFO", f"Start skew between blasters: {skew:.0f} ms ({len(stamps)} blasters)")
        self.round = {"start": t0 + p.pre_delay, "end": t0 + p.pre_delay + p.duration,
                      "links": ready, "params": p, "running": True}
        self.log("INFO", f"Round launched for {len(ready)} blaster(s): starts in {p.pre_delay} s, "
                         f"lasts {p.duration} s")

    # ---- fin de manche : sequence officielle
    async def finish(self, links: list[Link], slots: Optional[list[int]] = None,
                     release: bool = True) -> dict:
        """Appli officielle : 42 + (47 pour soi, 54 pour chaque autre joueur), jusqu'a 3 essais ;
        puis 4 s apres la reponse 47, 59 (DISENGAGE_BASE_STATION). Le blaster se deconnecte
        et repasse en annonce normale (0xDD)."""
        if self.round is not None:
            self.round["running"] = False
        slots = slots or sorted({lk.slot for lk in links})
        result: dict[str, dict] = {}
        for lk in links:
            result[lk.address] = {"stats": False, "released": False, "free": False}
        unreachable: set[str] = set()       # pas la peine d'insister : la partie suivante le reconnectera
        for attempt in (1, 2, 3):
            pending = [lk for lk in links if not result[lk.address]["stats"] and lk.address not in unreachable]
            if not pending:
                break
            self.log("INFO", f"Collecting statistics, attempt {attempt}/3")
            async def collect(lk: Link) -> None:
                if not await self.ensure_connected(lk, timeout=10.0):
                    self.log("WARN", "Cannot (re)connect", lk)
                    unreachable.add(lk.address)
                    return
                try:
                    await self.send(lk, p_simple(0x42), "end of round (42)")
                    r47 = await self.request(lk, p_simple(0x47), lambda d: d[:1] == b"\x47" and len(d) >= 3,
                                             timeout=3.0, why="shots (47)")
                    lk.stats["shots"] = (r47[1] << 8) | r47[2] if r47 else None
                    for s in slots:
                        if s == lk.slot:
                            continue
                        r54 = await self.request(
                            lk, p_stat_on_player(s),
                            lambda d, s=s: d[:1] == b"\x54" and len(d) >= 5 and d[4] == s,
                            timeout=3.0, why=f"stats on player {s} (54)")
                        lk.stats[f"vs_{s}"] = ((r54[1] << 8) | r54[2], r54[3]) if r54 else None
                    if r47 is not None:
                        result[lk.address]["stats"] = True
                except Exception as exc:  # noqa: BLE001
                    self.log("WARN", f"Collect: {exc!r}", lk)
            await asyncio.gather(*(collect(lk) for lk in pending))
        if release:
            self.log("INFO", f"Waiting {OFFICIAL_DISENGAGE_DELAY:.0f} s then 59 (like the official app)")
            await asyncio.sleep(OFFICIAL_DISENGAGE_DELAY)
            async def rel(lk: Link) -> None:
                if lk.connected:
                    try:
                        await self.send(lk, p_simple(0x59), "leave base mode (59)")
                        lk.expected_drop = True
                        result[lk.address]["released"] = True
                    except Exception as exc:  # noqa: BLE001
                        self.log("WARN", f"59 failed: {exc!r}", lk)
                if result[lk.address]["released"]:
                    await self.wait_drop(lk, 8.0)
                result[lk.address]["free"] = await self.wait_free(lk, 10.0)
                self.log("INFO", "Free (normal advertising)" if result[lk.address]["free"]
                         else f"Not free: {adv_state_text(lk.adv_state)}", lk)
            await asyncio.gather(*(rel(lk) for lk in links if lk.address not in unreachable))
        return result

    # ---- deblocage
    async def unstick(self, links: list[Link]) -> dict:
        """Echelle de secours pour un blaster reste bloque apres un arret manuel."""
        if self.round is not None:
            self.round["running"] = False
        slots = sorted({lk.slot for lk in links})
        report: dict[str, str] = {}
        for lk in links:
            self.log("INFO", f"--- Unstick: advertised state = {adv_state_text(lk.adv_state)}", lk)
        # Etape 1 : sequence officielle complete
        res = await self.finish(links, slots, release=True)
        todo = [lk for lk in links if not res[lk.address]["free"]]
        # Etape 2 : essais de secours, un blaster a la fois
        recipes = [
            ("42 then 59", lambda lk: [(p_simple(0x42), "42"), (p_simple(0x59), "59")]),
            ("49 (player) then 59", lambda lk: [(p_player_team(lk.slot, lk.team), "49"), (p_simple(0x59), "59")]),
            ("58 then 59 (resync)", lambda lk: [(p_simple(0x58), "58"), (p_simple(0x59), "59")]),
        ]
        for title, recipe in recipes:
            todo = [lk for lk in todo if not lk.free()]
            if not todo:
                break
            self.log("INFO", f"Rescue attempt: {title}")
            async def rescue(lk: Link, recipe=recipe) -> None:
                if not await self.ensure_connected(lk, timeout=25.0):
                    return
                try:
                    for data, why in recipe(lk):
                        await self.send(lk, data, f"rescue {why}")
                        await asyncio.sleep(1.0)
                    lk.expected_drop = True
                    await self.wait_drop(lk, 8.0)
                    await self.wait_free(lk, 10.0)
                except Exception as exc:  # noqa: BLE001
                    self.log("WARN", f"Rescue: {exc!r}", lk)
            await asyncio.gather(*(rescue(lk) for lk in todo))
        for lk in links:
            if lk.free():
                report[lk.address] = "LIBRE"
                self.log("INFO", "FREE: normal advertising is back", lk)
            else:
                report[lk.address] = "BLOQUE"
                self.log("ERR", "Still stuck: remove the batteries for 10 s, then power on again. "
                                "Note the advertised state and send the log.", lk)
        return report

    # ---- changement d'equipe (couleur) a la volee
    async def set_team(self, links: list[Link], team: int) -> None:
        """3D TT : change la couleur du blaster, meme en pleine manche."""
        for lk in links:
            if not lk.connected:
                self.log("WARN", "Not connected: team unchanged", lk)
                continue
            try:
                await self.send(lk, bytes([0x3D, team]), "team change (3D)")
                lk.team = team
            except Exception as exc:  # noqa: BLE001
                self.log("WARN", f"3D failed: {exc!r}", lk)

# --------------------------------------------------------------------------
# Backends : Bluetooth reel (bleak) et simulation
# --------------------------------------------------------------------------
class RealConn:
    def __init__(self, client: Any):
        self.client = client

    async def write(self, data: bytes, response: bool = False) -> None:
        try:
            await self.client.write_gatt_char(WRITE_UUID, data, response=response)
        except Exception:
            # certains pilotes n'acceptent qu'un seul mode d'ecriture : on tente l'autre
            await self.client.write_gatt_char(WRITE_UUID, data, response=not response)

    async def disconnect(self) -> None:
        try:
            await self.client.stop_notify(NOTIFY_UUID)
        except Exception:  # noqa: BLE001
            pass
        await self.client.disconnect()


class RealBackend:
    can_connect_by_address = True

    def __init__(self) -> None:
        self.scanner: Any = None
        self._cb: Optional[Callable] = None
        self._cx_lock = asyncio.Lock()      # une seule connexion a la fois (scan en pause)

    async def start_scan(self, cb: Callable) -> None:
        from bleak import BleakScanner
        self._cb = cb

        def detection(device: Any, adv: Any) -> None:
            payload = None
            if adv.manufacturer_data:
                payload = bytes(next(iter(adv.manufacturer_data.values())))
            cb(device.address, adv.local_name or device.name or "", adv.rssi, payload,
               list(adv.service_uuids or []), device)
        self.scanner = BleakScanner(detection_callback=detection)
        await self.scanner.start()

    async def stop_scan(self) -> None:
        if self.scanner is not None:
            await self.scanner.stop()

    async def connect(self, link: Link, on_notify: Callable, on_drop: Callable) -> RealConn:
        from bleak import BleakClient
        async with self._cx_lock:
            was_scanning = self.scanner is not None
            if was_scanning:
                await self.stop_scan()      # evite les conflits scan/connexion sous Linux et Windows
            try:
                client = BleakClient(link.device or link.address,
                                     disconnected_callback=lambda _c: on_drop(), timeout=15.0)
                await client.connect()
                await client.start_notify(NOTIFY_UUID, lambda _s, d: on_notify(bytes(d)))
                return RealConn(client)
            finally:
                if was_scanning and self._cb is not None:
                    await self.start_scan(self._cb)


class SimBlaster:
    """Blaster simule pour essayer l'application sans Bluetooth : reproduit l'essentiel du
    comportement, pas un vrai blaster (58 -> lien coupe, annonce 0xAA ; 59 -> retour en 0xDD)."""

    def __init__(self, address: str, name: str = "NerfV", live_hits: bool = False,
                 drops_after_58: bool = True, scale: float = 1.0):
        self.address, self.name = address, name
        self.state = 0xDD
        self.connected = False
        self.slot, self.team = 2, 0
        self.duration, self.pre = 5, 1
        self.live_hits = live_hits
        self.drops_after_58 = drops_after_58
        self.scale = scale
        self.notify: Optional[Callable] = None
        self.dropcb: Optional[Callable] = None
        self.shots = 7
        self.received: list[bytes] = []

    def adv(self) -> bytes:
        b = bytearray(12)
        b[6], b[7], b[8], b[11] = 1, 3, 4, self.state
        return bytes(b)

    def _later(self, delay: float, fn: Callable) -> None:
        asyncio.get_running_loop().call_later(delay * self.scale, fn)

    def drop(self) -> None:
        if self.connected:
            self.connected = False
            if self.dropcb:
                self.dropcb()

    def handle(self, d: bytes) -> None:
        self.received.append(d)
        op = d[0]
        n = self.notify
        if op == 0x49:
            self.slot, self.team = d[1], d[2]
        elif op == 0x4A:
            self.duration = (d[4] << 8) | d[5]
            self.pre = ((d[10] << 8) | d[11]) / 1000.0
        elif op == 0x35 and n:
            n(bytes([0x35, 1, 30, 10, 5, 3, 1, 100, 1, 3, 4, 0, 5]))
        elif op == 0x58:
            self.state = 0xAA
            if self.drops_after_58:
                self._later(0.4, self.drop)
            self._later(self.pre + self.duration, self._over)
        elif op == 0x41:
            if self.live_hits and n:
                for k in range(3):
                    self._later(self.pre + 0.5 + k * 0.3, lambda k=k: n(bytes([0x30, 1, 3, 10, 90 - 10 * k])))
        elif op == 0x42:
            if self.state == 0xAA:
                self.state = 0xBB
        elif op == 0x47 and n:
            n(bytes([0x47, self.shots >> 8, self.shots & 0xFF]))
        elif op == 0x54 and n:
            n(bytes([0x54, 0, 2, 1, d[1]]))
        elif op == 0x40 and n:
            n(bytes([0x40, 0, 20, 100]))
        elif op == 0x59:
            if self.state in (0xAA, 0xBB, 0xEE):
                self.state = 0xDD
                self._later(0.3, self.drop)

    def _over(self) -> None:
        if self.state == 0xAA:
            self.state = 0xBB


class SimConn:
    def __init__(self, blaster: SimBlaster):
        self.b = blaster

    async def write(self, data: bytes, response: bool = False) -> None:
        asyncio.get_running_loop().call_soon(self.b.handle, bytes(data))

    async def disconnect(self) -> None:
        self.b.drop()


class SimBackend:
    can_connect_by_address = False

    def __init__(self, blasters: list[SimBlaster]):
        self.blasters = blasters
        self._task: Optional[asyncio.Future] = None

    async def start_scan(self, cb: Callable) -> None:
        async def loop() -> None:
            while True:
                for b in self.blasters:
                    if not b.connected:
                        cb(b.address, b.name, -50, b.adv(), [], b.address)
                await asyncio.sleep(0.2)
        self._task = asyncio.ensure_future(loop())

    async def stop_scan(self) -> None:
        if self._task:
            self._task.cancel()

    async def connect(self, link: Link, on_notify: Callable, on_drop: Callable) -> SimConn:
        b = next(x for x in self.blasters if x.address == link.address)
        if b.connected:
            raise ConnectionError("already connected")
        b.connected, b.notify, b.dropcb = True, on_notify, on_drop
        return SimConn(b)
