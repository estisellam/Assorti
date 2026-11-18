# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the Assorté desktop application."""

import sys
from pathlib import Path

block_cipher = None
desktop_root = Path(SPECPATH)
resources_dir = desktop_root / "resources"
icon_png = resources_dir / "images" / "app.png"
icon_ico = resources_dir / "images" / "app.ico"
icon_icns = resources_dir / "images" / "app.icns"

if sys.platform == "win32" and icon_ico.exists():
    platform_icon = str(icon_ico)
elif sys.platform == "darwin" and icon_icns.exists():
    platform_icon = str(icon_icns)
else:
    platform_icon = str(icon_png)

a = Analysis(
    [str(desktop_root / "app.py")],
    pathex=[str(desktop_root)],
    binaries=[],
    datas=[(str(resources_dir), "resources")],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="Assorté",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=platform_icon,
)

if sys.platform == "darwin":
    app = BUNDLE(
        exe,
        name="Assorté.app",
        icon=str(icon_icns) if icon_icns.exists() else str(icon_png),
        bundle_identifier="app.assorte.desktop",
        info_plist={
            "CFBundleName": "Assorté",
            "CFBundleDisplayName": "Assorté",
            "CFBundleShortVersionString": "1.0.0",
        },
    )
