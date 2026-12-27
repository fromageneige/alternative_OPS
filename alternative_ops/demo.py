# -*- coding: utf-8 -*-
"""Demonstration : faux blasters qui echangent des tirs au hasard (sans Bluetooth)."""
from __future__ import annotations

import random

from . import ble


class DemoBlaster(ble.SimBlaster):
    arena: list = []

    def __init__(self, address: str):
        super().__init__(address)
        self.maxhp = self.hp = 10
        self.deaths, self.ammo, self.game = 0, 30, 0
        self.dmg, self.wait, self.mag, self.reload = 2, 4, 30, 5
        self.count, self.deaf, self.lose = 0, 0, False

    def handle(self, d: bytes) -> None:
        self.received.append(d)
        op, n = d[0], self.notify
        if op == 0x39:
            self.hp = d[1]
        elif op == 0x35 and n:
            n(bytes([0x35, 1, self.mag, self.dmg, self.reload, 3, int(self.address.endswith("3")),
                     self.maxhp, 1, 3, 4, 0, self.wait]))
        elif op == 0x36:
            self.mag, self.dmg, self.reload, self.maxhp, self.wait = d[2], d[3], d[4], d[7], d[12]
            self.hp = self.maxhp
        elif op == 0x51 and n:
            level = 560 + 20 * int(self.address[-1])
            n(bytes([0x51, level >> 8, level & 0xFF]))
        elif op == 0x3B:
            self.ammo = d[1]
        elif op == 0x40 and n:
            n(bytes([0x40, self.deaths, self.ammo, self.hp]))
        elif op == 0x47 and n:
            n(bytes([0x47, self.count >> 8, self.count & 0xFF]))
        elif op == 0x41 and self.deaf:
            self.deaf -= 1
        elif op == 0x41:
            self.count = 0
            self.hp = self.maxhp
            self.deaths, self.ammo, self.game = 0, self.mag, self.game + 1
            self._later(((d[1] << 8) | d[2]) / 1000 + 1.5, lambda g=self.game: self.fire(g))
        elif op == 0x42:
            self.game += 1
            self.hp = 0          # manche finie : plus de tirs ni de touches
        elif op == 0x59:
            self._later(0.3, self.drop)
        else:
            self.received.pop()
            super().handle(d)

    def say(self, data: bytes) -> None:
        if self.connected:
            self.notify(data)

    def fire(self, game: int) -> None:
        if game != self.game:
            return
        if self.lose:
            self.lose = False
            self.drop()
        if self.hp > 0 and not self.ammo:
            self.ammo = self.mag            # recharge : pas de tir cette fois
            self.say(bytes([0x31, self.ammo]))
        elif self.hp > 0:
            self.ammo -= 1
            self.count += 1
            self.say(bytes([0x32, 0, self.ammo]))
            targets = [b for b in self.arena if b is not self and b.connected and b.hp > 0]
            if targets and random.random() < 0.6:
                targets[random.randrange(len(targets))].hit(self)
        self._later(random.uniform(0.5, 1.5), lambda: self.fire(game))

    def hit(self, by) -> None:
        self.hp = max(0, self.hp - by.dmg)
        self.say(bytes([0x30, by.team, by.slot, by.dmg, self.hp]))
        if not self.hp:
            self.deaths += 1
            self.say(b"\x3e")
            self._later(self.wait, lambda g=self.game: self.respawn(g))

    def respawn(self, game: int) -> None:
        if game != self.game:
            return
        self.hp = self.maxhp
        self.say(b"\x3f")


def demo_backend(count: int = 4) -> ble.SimBackend:
    DemoBlaster.arena = [DemoBlaster(f"DE:MO:00:00:00:0{i}") for i in range(1, count + 1)]
    return ble.SimBackend(DemoBlaster.arena)
