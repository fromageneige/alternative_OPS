# -*- mode: python -*-
# Compilation : pyinstaller alternative_OPS.spec  ->  dist/alternative_OPS/alternative_OPS(.exe)
import sys

from PyInstaller.utils.hooks import collect_all, collect_submodules

datas = [("web", "web"), ("lang", "lang"), ("assets", "assets")]
binaries, hidden = [], []
# modules charges a la demande, que PyInstaller ne voit pas toujours seul
for package in ("bleak", "edge_tts", "imageio_ffmpeg"):
    d, b, h = collect_all(package)
    datas += d
    binaries += b
    hidden += h
if sys.platform == "win32":
    hidden += collect_submodules("winrt")          # Bluetooth de Windows

a = Analysis(["run.py"], datas=datas, binaries=binaries, hiddenimports=hidden,
             excludes=["tkinter", "PIL", "numpy"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="alternative_OPS", console=True, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="alternative_OPS", upx=False)
