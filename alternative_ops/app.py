# -*- coding: utf-8 -*-
"""Demarrage du programme."""
from __future__ import annotations

import argparse
import asyncio
import errno
import socket
import sys
import threading
import traceback
import webbrowser

from . import __version__, ble, paths
from .config import Config
from .demo import demo_backend
from .game import GameBench
from .i18n import I18n, system_language
from .server import make_server

PORT = 8000


def lan_address(port: int) -> str:
    """Adresse a taper sur la TV ou le telephone."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.168.255.255", 1))           # rien n'est envoye
            return f"http://{s.getsockname()[0]}:{port}/tv"
    except OSError:
        return ""


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="alternative_OPS", description=f"alternative_OPS {__version__}")
    parser.add_argument("--sim", action="store_true", help="demo with 4 fake blasters (no Bluetooth)")
    parser.add_argument("--local", action="store_true", help="page visible on this computer only")
    parser.add_argument("--lan", action="store_true", help="(default) page also visible from TV and phones")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--lang", help="fr, en, es, de, it")
    parser.add_argument("--no-browser", action="store_true", help="do not open the web page")
    parser.add_argument("--version", action="version", version=__version__)
    return parser.parse_args(argv)


async def serve(args: argparse.Namespace, i18n: I18n) -> None:
    paths.DATA.mkdir(parents=True, exist_ok=True)
    config = Config(paths.DATA, paths.HOME)
    config.settings["lang"] = i18n.set(args.lang or config.settings["lang"] or system_language())
    if args.sim:
        backend = demo_backend()
        print(i18n.t("console.demo"))
    else:
        backend = ble.RealBackend()
    bench = GameBench(backend, ble.Journal(str(paths.DATA / "logs")), config, i18n, paths.ASSETS, paths.DATA)
    url = f"http://127.0.0.1:{args.port}"
    try:
        server = make_server(bench, asyncio.get_running_loop(), "127.0.0.1" if args.local else "0.0.0.0", args.port)
    except OSError as exc:
        if exc.errno in (errno.EADDRINUSE, getattr(errno, "WSAEADDRINUSE", None)):
            raise SystemExit(i18n.t("console.port_busy", port=args.port)) from exc
        raise
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"alternative_OPS {__version__}")
    print(i18n.t("console.page", url=url))
    if not args.local:
        bench.address = lan_address(args.port)
        if bench.address:
            print(i18n.t("console.remote", url=bench.address))
    if not args.no_browser:
        webbrowser.open(url)
    try:
        await bench.start_scan()
    except Exception as exc:  # noqa: BLE001 - sans Bluetooth, la page reste utilisable
        bench.log("ERR", f"Bluetooth: {exc!r}")
        bench.tell("msg.error", error=f"Bluetooth: {exc}")
    bench.request_voices()
    await asyncio.Event().wait()


def main(argv=None) -> None:
    args = parse_args(argv)
    i18n = I18n(paths.LANG, paths.DATA / "lang")
    try:
        asyncio.run(serve(args, i18n))
    except KeyboardInterrupt:
        pass
    except BaseException as exc:
        # programme lance par double-clic : la fenetre ne doit pas se fermer sur l'erreur
        if not paths.FROZEN or (isinstance(exc, SystemExit) and not exc.code):
            raise
        if isinstance(exc, SystemExit):
            print(exc.code)
        else:
            traceback.print_exc()
        i18n.set(args.lang or system_language())
        input(i18n.t("console.press_enter"))
        sys.exit(1)
