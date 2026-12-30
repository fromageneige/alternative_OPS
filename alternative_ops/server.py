# -*- coding: utf-8 -*-
"""Serveur web local : la page, son etat (/state), les commandes (/cmd) et les sons."""
from __future__ import annotations

import asyncio
import json
import re
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import media, paths
from .game import GameBench

# commandes permises a la TV et aux telephones quand la telecommande est autorisee
REMOTE_ACTIONS = ("scan", "connect", "start", "pause", "resume", "stop", "time", "skip_sync", "unstick", "volume", "objective")
PAGES = {"/": ("index.html", "text/html"), "/tv": ("index.html", "text/html"),
         "/style.css": ("style.css", "text/css"),
         **{f"/{n}.js": (f"{n}.js", "text/javascript")
            for n in ("i18n", "common", "results", "sound", "scenery", "zoom", "ranking", "app")}}


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # sous Windows, "reuse address" laisserait deux programmes ecouter le meme port en silence
    allow_reuse_address = sys.platform != "win32"


def make_server(bench: GameBench, loop: asyncio.AbstractEventLoop, host: str, port: int) -> Server:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a) -> None:
            pass

        def reply(self, body: bytes, kind: str, code: int = 200, cache: str = "no-store") -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind + ("; charset=utf-8" if kind.startswith(("text", "application")) else ""))
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.end_headers()
            try:
                self.wfile.write(body)
            except (ConnectionError, TimeoutError):
                pass

        def send_json(self, data) -> None:
            self.reply(json.dumps(data, ensure_ascii=False).encode(), "application/json")

        def not_found(self) -> None:
            self.reply(b"not found", "text/plain", 404)

        def send_sound(self, data: bytes, kind: str) -> None:
            """Envoi avec gestion des plages (Range), exigee par certains lecteurs audio."""
            size = len(data)
            start, end, code = 0, size - 1, 200
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
            if m and any(m.groups()):
                a, b = m.groups()
                if a:
                    start, end = int(a), min(int(b), size - 1) if b else size - 1
                else:
                    start = max(0, size - int(b))
                code = 206
            if start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end - start + 1))
            if code == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            try:
                self.wfile.write(data[start:end + 1])
            except (ConnectionError, TimeoutError):
                pass        # le lecteur coupe souvent la connexion, c'est normal

        def do_GET(self) -> None:
            url = urllib.parse.urlsplit(self.path)
            path, query = url.path, dict(urllib.parse.parse_qsl(url.query))
            if path in PAGES:
                name, kind = PAGES[path]
                self.reply((paths.WEB / name).read_bytes(), kind)
            elif path == "/state":
                snap = asyncio.run_coroutine_threadsafe(bench.snapshot(), loop).result(5)
                local = self.client_address[0] == "127.0.0.1"
                snap["can"] = local or bench.opts["remote"]
                if not local:
                    snap["log"] = []
                self.send_json(snap)
            elif path == "/ranking":
                self.send_json(bench.history.summary())
            elif path == "/i18n":
                pack = bench.i18n.pack(query.get("lang"))
                self.send_json({"meta": pack["meta"], "text": pack["text"]})
            elif path.startswith("/img/"):
                f = media.images(paths.ASSETS, paths.DATA).get(path[5:])
                if f:
                    self.reply(f.read_bytes(), media.IMAGE_TYPES[f.suffix.lower()], cache="max-age=60")
                else:
                    self.not_found()
            elif m := re.fullmatch(r"/avatar/([a-z]+)-(jeu|win|lose|tete)-([0-3])\.webp", path):
                body = bench.avatars.get(m[1], m[2], int(m[3]))
                if body:
                    self.reply(body, "image/webp", cache="max-age=3600")
                else:
                    self.not_found()
            elif path == "/say":
                data = bench.sounds.join(query.get("f", "").split(","))
                if data:
                    self.send_sound(data, "audio/mpeg")
                else:
                    self.not_found()
            elif path == "/siren":
                seconds = query.get("s", "")
                sound = bench.sounds.siren(query.get("n", ""), int(seconds) if seconds.isdigit() else 4)
                if sound:
                    self.send_sound(*sound)
                else:
                    self.not_found()
            elif path == "/music":
                sound = bench.sounds.music(query.get("n", ""))
                if sound:
                    self.send_sound(*sound)
                else:
                    self.not_found()
            else:
                self.not_found()

        def do_POST(self) -> None:
            # le PC peut tout faire ; TV et telephones : commandes de base, si autorisees sur le PC
            local = self.client_address[0] == "127.0.0.1"
            name = (self.headers.get("Host") or "").split(":")[0]
            # un nom de domaine est refuse : seule l'adresse IP (ou localhost) est acceptee
            host_ok = name == "localhost" or name.replace(".", "").isdigit()
            if self.path != "/cmd" or not host_ok or self.headers.get("X-Alternative-Ops") != "1":
                self.reply(b"refused", "text/plain", 403)
                return
            try:
                cmd = json.loads(self.rfile.read(min(4096, int(self.headers.get("Content-Length", 0)))))
            except ValueError:
                cmd = None
            if not isinstance(cmd, dict):
                self.reply(b"invalid", "text/plain", 400)
                return
            if not local and not (bench.opts["remote"] and cmd.get("action") in REMOTE_ACTIONS):
                self.reply(b"refused", "text/plain", 403)
                return

            async def run() -> None:
                try:
                    await bench.command(cmd)
                except Exception as exc:  # noqa: BLE001
                    bench.tell("msg.error", error=str(exc))
                    bench.log("ERR", repr(exc))
            asyncio.run_coroutine_threadsafe(run(), loop)
            self.reply(b"ok", "text/plain")

    return Server((host, port), Handler)


