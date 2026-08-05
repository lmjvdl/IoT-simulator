# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the IoT Simulator desktop backend."""

from __future__ import annotations

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).resolve()
BACKEND = ROOT

hiddenimports = collect_submodules("django") + collect_submodules("sender") + [
    "config",
    "config.settings",
    "config.urls",
    "config.wsgi",
    "whitenoise",
    "whitenoise.middleware",
    "PIL",
]

datas = [
    (str(BACKEND / "templates"), "templates"),
    (str(BACKEND / "static"), "static"),
    (str(BACKEND / "sender" / "migrations"), "sender/migrations"),
]

a = Analysis(
    [str(BACKEND / "desktop_server.py")],
    pathex=[str(BACKEND)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="iot-simulator-backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False if sys.platform == "win32" else True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
