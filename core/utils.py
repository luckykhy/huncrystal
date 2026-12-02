# -*- coding: utf-8 -*-
"""Utility functions for HunCrystal."""

import sys
import platform
import struct
from datetime import datetime, timezone
from pathlib import Path


def get_root():
    """Return the project root directory (where hun.py lives).

    Handles both normal execution and PyInstaller bundled execution.

    Returns:
        Path: The root directory of HunCrystal.
    """
    if getattr(sys, '_MEIPASS', None):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def get_tools_dir():
    """Return the tools installation directory.

    Returns:
        Path: {root}/tools/
    """
    return get_root() / "tools"


def get_data_dir():
    """Return the data directory for runtime state.

    Returns:
        Path: {root}/data/
    """
    return get_root() / "data"


def get_platform_id():
    """Return a platform identifier string.

    Returns:
        str: e.g. "windows-x64", "linux-x64", "darwin-arm64"
    """
    system = platform.system().lower()
    if system == "windows":
        os_name = "windows"
    elif system == "linux":
        os_name = "linux"
    elif system == "darwin":
        os_name = "darwin"
    else:
        os_name = system

    machine = platform.machine().lower()
    if machine in ("x86_64", "amd64"):
        arch = "x64"
    elif machine in ("aarch64", "arm64"):
        arch = "arm64"
    elif machine in ("i386", "i686", "x86"):
        arch = "x86"
    else:
        # Fallback: detect pointer size
        arch = "x64" if struct.calcsize("P") == 8 else "x86"

    return "{}-{}".format(os_name, arch)


def format_size(size_bytes):
    """Format byte count into human-readable string.

    Args:
        size_bytes: Number of bytes.

    Returns:
        str: e.g. "1.5 MB", "320 KB", "2.1 GB"
    """
    if size_bytes < 1024:
        return "{} B".format(size_bytes)
    elif size_bytes < 1024 * 1024:
        return "{:.1f} KB".format(size_bytes / 1024)
    elif size_bytes < 1024 * 1024 * 1024:
        return "{:.1f} MB".format(size_bytes / (1024 * 1024))
    else:
        return "{:.2f} GB".format(size_bytes / (1024 * 1024 * 1024))


def timestamp_now():
    """Return current UTC time as ISO format string.

    Returns:
        str: e.g. "2024-01-15T10:30:00Z"
    """
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ensure_dir(path):
    """Ensure a directory exists, creating it if necessary.

    Args:
        path: Directory path (str or Path).
    """
    Path(path).mkdir(parents=True, exist_ok=True)
