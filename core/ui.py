# -*- coding: utf-8 -*-
"""Terminal UI utilities - colors, tables, progress bars, and interactive menus."""

import sys
import os
import time
import threading

# Windows UTF-8 handling
if sys.platform == "win32":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from core.i18n import t
from core import __version__


# ============================================================
# Color system
# ============================================================

def _supports_color():
    """Detect whether the terminal supports ANSI color codes."""
    # Respect NO_COLOR convention
    if os.environ.get("NO_COLOR"):
        return False
    # Check if stdout is a TTY
    if not hasattr(sys.stdout, "isatty") or not sys.stdout.isatty():
        return False
    # Windows: enable VT processing if possible
    if sys.platform == "win32":
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            # STD_OUTPUT_HANDLE = -11
            handle = kernel32.GetStdHandle(-11)
            # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
            mode = ctypes.c_ulong()
            kernel32.GetConsoleMode(handle, ctypes.byref(mode))
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
            return True
        except Exception:
            # Fallback: check TERM or WT_SESSION (Windows Terminal)
            if os.environ.get("WT_SESSION") or os.environ.get("TERM"):
                return True
            return False
    return True


_COLOR_ENABLED = _supports_color()


class ColorHelper:
    """ANSI color helper with graceful degradation."""

    def _wrap(self, text, code):
        if _COLOR_ENABLED:
            return "\033[{}m{}\033[0m".format(code, text)
        return text

    def green(self, text):
        return self._wrap(text, "32")

    def red(self, text):
        return self._wrap(text, "31")

    def yellow(self, text):
        return self._wrap(text, "33")

    def cyan(self, text):
        return self._wrap(text, "36")

    def magenta(self, text):
        return self._wrap(text, "35")

    def blue(self, text):
        return self._wrap(text, "34")

    def bold(self, text):
        return self._wrap(text, "1")

    def dim(self, text):
        return self._wrap(text, "2")

    def gray(self, text):
        return self._wrap(text, "90")

    def error(self, text):
        return self._wrap(text, "1;31")

    def warning(self, text):
        return self._wrap(text, "1;33")

    def success(self, text):
        return self._wrap(text, "1;32")


_color = ColorHelper()


def get_color():
    """Get the global ColorHelper instance.

    Returns:
        ColorHelper: Singleton color helper.
    """
    return _color


# ============================================================
# ANSI width helper
# ============================================================

def _strip_ansi(text):
    """Remove ANSI escape sequences from text for width calculation."""
    import re
    return re.sub(r"\033\[[0-9;]*m", "", text)


def _visible_width(text):
    """Calculate visible width of text (accounting for ANSI codes and wide chars)."""
    stripped = _strip_ansi(text)
    width = 0
    for ch in stripped:
        code = ord(ch)
        # CJK Unified Ideographs and common fullwidth ranges
        if (0x4E00 <= code <= 0x9FFF or
                0x3000 <= code <= 0x303F or
                0xFF00 <= code <= 0xFFEF or
                0xAC00 <= code <= 0xD7AF or
                0x2E80 <= code <= 0x2FDF):
            width += 2
        else:
            width += 1
    return width


# ============================================================
# Table printing
# ============================================================

def print_table(headers, rows):
    """Print a formatted table with auto-calculated column widths.

    Args:
        headers: List of header strings.
        rows: List of lists, each inner list is a row.
    """
    c = get_color()

    if not rows:
        return

    # Calculate column widths
    col_widths = [_visible_width(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            if i < len(col_widths):
                w = _visible_width(str(cell))
                if w > col_widths[i]:
                    col_widths[i] = w

    # Add padding
    col_widths = [w + 2 for w in col_widths]

    # Print header
    header_line = ""
    for i, h in enumerate(headers):
        pad = col_widths[i] - _visible_width(h)
        header_line += c.bold(c.cyan(h)) + " " * pad
    print(header_line)

    # Print separator
    sep = ""
    for w in col_widths:
        sep += "-" * (w - 1) + " "
    print(c.dim(sep))

    # Print rows
    for row in rows:
        line = ""
        for i, cell in enumerate(row):
            cell_str = str(cell)
            if i < len(col_widths):
                pad = col_widths[i] - _visible_width(cell_str)
                line += cell_str + " " * max(pad, 1)
            else:
                line += cell_str + "  "
        print(line)


# ============================================================
# Progress bar
# ============================================================

class ProgressBar:
    """Terminal progress bar with percentage and size display."""

    def __init__(self, total, desc=""):
        """Initialize progress bar.

        Args:
            total: Total value (e.g. total bytes).
            desc: Description text shown alongside the bar.
        """
        self.total = total or 0
        self.desc = desc
        self.current = 0
        self._last_update = 0

    def update(self, n):
        """Update progress by n units.

        Args:
            n: Increment value.
        """
        self.current += n
        now = time.time()
        # Throttle updates to avoid flickering
        if now - self._last_update < 0.1 and self.current < self.total:
            return
        self._last_update = now
        self._render()

    def set(self, value):
        """Set progress to absolute value.

        Args:
            value: Absolute progress value.
        """
        self.current = value
        now = time.time()
        if now - self._last_update < 0.1 and self.current < self.total:
            return
        self._last_update = now
        self._render()

    def _render(self):
        """Render the progress bar to terminal."""
        if self.total <= 0:
            return

        from core.utils import format_size

        ratio = min(self.current / self.total, 1.0)
        pct = int(ratio * 100)
        bar_width = 30
        filled = int(bar_width * ratio)
        bar = "\u2588" * filled + "\u2591" * (bar_width - filled)

        current_str = format_size(self.current)
        total_str = format_size(self.total)

        desc_part = " {} ".format(self.desc) if self.desc else " "
        line = "\r[{}] {:3d}%{}{}/{}".format(
            bar, pct, desc_part, current_str, total_str
        )

        sys.stdout.write(line)
        sys.stdout.flush()

    def finish(self):
        """Complete the progress bar."""
        self.current = self.total
        self._render()
        sys.stdout.write("\n")
        sys.stdout.flush()


# ============================================================
# Spinner
# ============================================================

class Spinner:
    """Loading spinner animation (context manager)."""

    FRAMES = ["\u280b", "\u2819", "\u2839", "\u2838", "\u283c", "\u2834", "\u2826", "\u2827", "\u2807", "\u280f"]

    def __init__(self, text=""):
        """Initialize spinner.

        Args:
            text: Text to display next to spinner.
        """
        self.text = text
        self._running = False
        self._thread = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *args):
        self.stop()

    def start(self):
        """Start the spinner animation."""
        if not (hasattr(sys.stdout, "isatty") and sys.stdout.isatty()):
            # Not a TTY - just print the text once
            sys.stdout.write("{} ...\n".format(self.text))
            sys.stdout.flush()
            return
        self._running = True
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()

    def stop(self):
        """Stop the spinner animation."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=1)
            sys.stdout.write("\r" + " " * (_visible_width(self.text) + 4) + "\r")
            sys.stdout.flush()

    def _spin(self):
        """Spinner animation loop (runs in background thread)."""
        idx = 0
        while self._running:
            frame = self.FRAMES[idx % len(self.FRAMES)]
            sys.stdout.write("\r{} {}".format(frame, self.text))
            sys.stdout.flush()
            idx += 1
            time.sleep(0.1)


# ============================================================
# Interactive helpers
# ============================================================

def confirm(message):
    """Ask user for Y/N confirmation.

    Args:
        message: Prompt message.

    Returns:
        bool: True if user confirmed, False otherwise.
    """
    c = get_color()
    try:
        answer = input("{} [Y/n] ".format(c.yellow(message))).strip().lower()
        return answer in ("", "y", "yes")
    except (EOFError, KeyboardInterrupt):
        print()
        return False


def select(options, prompt=None):
    """Show numbered options and let user select one.

    Args:
        options: List of option strings.
        prompt: Optional prompt text.

    Returns:
        int: Selected index (0-based), or -1 if cancelled.
    """
    c = get_color()
    for i, opt in enumerate(options, 1):
        print("  {} {}".format(c.cyan("[{}]".format(i)), opt))
    print()

    prompt_text = prompt or t("ui.menu_select")
    try:
        answer = input("{}: ".format(c.bold(prompt_text))).strip()
        if not answer:
            return -1
        idx = int(answer) - 1
        if 0 <= idx < len(options):
            return idx
        return -1
    except (ValueError, EOFError, KeyboardInterrupt):
        print()
        return -1


# ============================================================
# Banner and menu
# ============================================================

_BANNER = r"""
  _   _               ____                _        _
 | | | |_   _ _ __   / ___|_ __ _   _ ___| |_ __ _| |
 | |_| | | | | '_ \ | |   | '__| | | / __| __/ _` | |
 |  _  | |_| | | | || |___| |  | |_| \__ \ || (_| | |
 |_| |_|\__,_|_| |_| \____|_|   \__, |___/\__\__,_|_|
                                 |___/
"""


def print_banner():
    """Print the HunCrystal ASCII art banner."""
    c = get_color()
    print(c.cyan(_BANNER))
    print("  {} v{}".format(
        c.bold(t("ui.banner_subtitle")),
        __version__
    ))
    print()


def print_welcome():
    """Print welcome message with status overview."""
    c = get_color()
    print(c.bold(t("ui.welcome")))
    print(c.dim(t("ui.welcome_desc")))
    print()


def _get_status_summary(registry, state):
    """Get status summary counts.

    Args:
        registry: ToolRegistry instance.
        state: StateManager instance.

    Returns:
        tuple: (total_tools, installed_count, active_count)
    """
    all_tools = registry.get_all_tools()
    installed = state.get_all_installed()
    active = state.get_active_env()
    return len(all_tools), len(installed), len(active)


def show_main_menu(registry, state, env_mgr, installer):
    """Display interactive main menu and return the user's choice.

    Args:
        registry: ToolRegistry instance.
        state: StateManager instance.
        env_mgr: EnvManager instance.
        installer: Installer instance.

    Returns:
        str: Command string (e.g. "install", "list"), or False if exit.
    """
    c = get_color()

    # Status overview
    total, installed_count, active_count = _get_status_summary(registry, state)
    print("  {} {}  |  {} {}  |  {} {}".format(
        c.dim(t("ui.huncrystal_label")), c.bold("v" + __version__),
        c.dim(t("ui.tools_installed", count=installed_count)), "",
        c.dim(t("ui.tools_active", count=active_count)), ""
    ))
    print()

    # Menu options
    menu_items = [
        ("install", t("ui.menu_install")),
        ("list", t("ui.menu_list")),
        ("installed", t("ui.menu_installed")),
        ("detect", t("ui.menu_detect")),
        ("update", t("ui.menu_updates")),
        ("use", t("ui.menu_activate")),
        ("doctor", t("ui.menu_doctor")),
        ("uninstall", t("ui.menu_uninstall")),
    ]

    for i, (cmd, label) in enumerate(menu_items, 1):
        print("  {} {}".format(c.cyan("[{}]".format(i)), label))
    print()
    print("  {} {}".format(c.dim("0"), t("ui.menu_exit")))
    print()

    try:
        answer = input("  {} > ".format(c.bold(t("ui.menu_select")))).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return False

    if not answer or answer == "0":
        return False

    # Try numeric selection
    try:
        idx = int(answer) - 1
        if 0 <= idx < len(menu_items):
            return menu_items[idx][0]
    except ValueError:
        pass

    # Try as command text
    return answer if answer else False


# ============================================================
# Result display helpers
# ============================================================

def print_suggestions(suggestions, title=None):
    """Print a list of suggested next actions.

    Args:
        suggestions: List of suggestion strings.
        title: Optional title (defaults to i18n key).
    """
    c = get_color()
    heading = title or t("ui.next_steps")
    print()
    print("  {} {}".format(c.bold("\u2192"), c.bold(heading)))
    for s in suggestions:
        print("    {} {}".format(c.dim("\u2022"), s))
    print()


def print_install_summary(tool, version, size, path):
    """Print installation success summary.

    Args:
        tool: Tool key.
        version: Installed version.
        size: Human-readable size string.
        path: Installation path.
    """
    c = get_color()
    print()
    print("  {} {}".format(c.success("\u2714"), t("cmd.install_success")))
    print("    {}: {}@{}".format(t("col.tool"), tool, version))
    print("    {}: {}".format(t("col.size"), size))
    print("    {}: {}".format(t("col.location"), path))
    print()


def print_uninstall_summary(tool, version):
    """Print uninstallation success summary.

    Args:
        tool: Tool key.
        version: Uninstalled version.
    """
    c = get_color()
    print()
    print("  {} {}".format(c.success("\u2714"), t("cmd.uninstall_success")))
    print("    {}: {}@{}".format(t("col.tool"), tool, version))
    print()


def print_detection_result(results):
    """Print system detection results as a table.

    Args:
        results: Dict from SystemScanner.scan_all().
    """
    c = get_color()
    print()
    print("  {} {}".format(c.bold("\u2728"), t("cmd.detect_title")))
    print()

    headers = [t("col.tool"), t("col.status"), t("col.version"), t("col.location")]
    rows = []
    for tool_key, info in results.items():
        if info["found"]:
            status = c.success(t("cmd.detect_found"))
            version = info["version"]
            path = info["path"]
        else:
            status = c.dim(t("cmd.detect_not_found"))
            version = "-"
            path = "-"
        rows.append([tool_key, status, version, path])

    print_table(headers, rows)
    print()


def print_error(msg):
    """Print a formatted error message.

    Args:
        msg: Error message text.
    """
    c = get_color()
    print("{} {}".format(c.error("\u2718"), msg))


def print_warning(msg):
    """Print a formatted warning message.

    Args:
        msg: Warning message text.
    """
    c = get_color()
    print("{} {}".format(c.warning("\u26a0"), msg))


# ============================================================
# Download progress hook
# ============================================================

class DownloadProgressHook:
    """Progress callback adapter for use with Downloader.

    Usage:
        hook = DownloadProgressHook(desc="Downloading jdk")
        installer.install("jdk", "21", progress_callback=hook)
    """

    def __init__(self, desc=""):
        """Initialize download progress hook.

        Args:
            desc: Description for the progress bar.
        """
        self.desc = desc
        self._bar = None
        self._start_time = None

    def __call__(self, downloaded, total):
        """Progress callback (called by Downloader).

        Args:
            downloaded: Bytes downloaded so far.
            total: Total bytes (may be None).
        """
        if self._start_time is None:
            self._start_time = time.time()

        if total and self._bar is None:
            self._bar = ProgressBar(total, desc=self.desc)

        if self._bar:
            self._bar.set(downloaded)
        else:
            # Unknown total size - just print downloaded amount
            from core.utils import format_size
            elapsed = time.time() - self._start_time
            speed = downloaded / elapsed if elapsed > 0 else 0
            sys.stdout.write("\r  {} ({}/s)".format(
                format_size(downloaded), format_size(int(speed))
            ))
            sys.stdout.flush()

    def finish(self):
        """Finalize the progress display."""
        if self._bar:
            self._bar.finish()
        else:
            sys.stdout.write("\n")
            sys.stdout.flush()
