# -*- mode: python ; coding: utf-8 -*-

import sys
import os
from pathlib import Path

# Project root - use os.getcwd() since we run from project directory
root = Path(os.getcwd())

a = Analysis(
    [str(root / "hun.py")],
    pathex=[str(root)],
    binaries=[],
    datas=[
        (str(root / "web"), "web"),
        (str(root / "registry"), "registry"),
        (str(root / "data"), "data"),
    ],
    hiddenimports=[
        # core modules
        "core",
        "core.registry",
        "core.state",
        "core.installer",
        "core.env_manager",
        "core.system_scanner",
        "core.version_resolver",
        "core.web_server",
        "core.ui",
        "core.cli",
        "core.utils",
        "core.downloader",
        "core.i18n",
        "core.gui_launcher",
        "core.portabilifier",
        "core.custom_registry",
        # Desktop GUI
        "webview",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "matplotlib",
        "numpy",
        "pandas",
        "PIL",
        "PIL.Image",
        "tkinter",
        "test",
        "unittest",
        "pydoc",
        "pdb",
        "profile",
        "cProfile",
        "sphinx",
        "docutils",
        "setuptools",
        "pip",
        "wheel",
        "cryptography",
        "OpenSSL",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=None,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=None)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="huncrystal",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    onefile=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="huncrystal",
)
