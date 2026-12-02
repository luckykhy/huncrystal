# -*- coding: utf-8 -*-
"""CLI entry point - full command-line interface for HunCrystal."""

import sys
import argparse

from core.i18n import t

# Global flag: when True, suppress all GUI / browser windows
_NO_GUI = False


def _parse_tool_version(target):
    """Parse a 'tool@version' string into (tool_key, version_or_None).

    Args:
        target: Input string like "jdk@21", "jdk", "python@3.12".

    Returns:
        tuple: (tool_key, version) where version may be None.
    """
    if "@" in target:
        parts = target.split("@", 1)
        return parts[0].strip(), parts[1].strip()
    return target.strip(), None


def _init_components():
    """Initialize shared framework components.

    Returns:
        tuple: (registry, state, installer, env_mgr, scanner)
    """
    from core.registry import ToolRegistry
    from core.state import StateManager
    from core.installer import Installer
    from core.env_manager import EnvManager
    from core.system_scanner import SystemScanner

    registry = ToolRegistry()
    state = StateManager()
    installer = Installer(registry, state)
    env_mgr = EnvManager(registry, state)
    scanner = SystemScanner()
    return registry, state, installer, env_mgr, scanner


# ============================================================
# Command: list
# ============================================================

def cmd_list(args, registry, state, **kw):
    """List all available tools in a table."""
    from core.ui import get_color, print_table

    c = get_color()
    all_tools = registry.get_all_tools()

    if not all_tools:
        print(t("cmd.no_tools_yet"))
        return

    headers = [t("col.tool"), t("col.name"), t("col.latest"), t("col.status")]
    rows = []

    for key, data in all_tools.items():
        name = data.get("name", key)
        versions = data.get("versions", {})
        latest = next(iter(versions), "-") if versions else "-"
        latest_full = ""
        if latest != "-":
            ver_data = versions.get(latest, {})
            latest_full = ver_data.get("version", latest)

        # Check installation status
        installed_versions = state.get_installed_versions(key)
        active_version = state.get_active_version(key)

        if active_version:
            status = c.success(t("status.active_badge"))
        elif installed_versions:
            status = c.green(t("status.installed"))
        else:
            status = c.dim(t("status.not_installed"))

        rows.append([key, name, latest_full, status])

    print()
    print("  {} {}".format(c.bold("\u2728"), t("cmd.tools_available", count=len(all_tools))))
    print()
    print_table(headers, rows)
    print()


# ============================================================
# Command: installed
# ============================================================

def cmd_installed(args, registry, state, **kw):
    """Show installed tools with version, activation status, size, path."""
    from core.ui import get_color, print_table

    c = get_color()
    all_installed = state.get_all_installed()

    if not all_installed:
        print()
        print("  " + t("cmd.no_tools_yet"))
        print("  " + t("cmd.run_list_hint", cmd="huncrystal list"))
        print()
        return

    headers = [t("col.tool"), t("col.version"), t("col.active"), t("col.size"), t("col.location")]
    rows = []

    for key, versions in all_installed.items():
        active_ver = state.get_active_version(key)
        for ver in versions:
            info = state.get_install_info(key, ver)
            is_active = (ver == active_ver)
            active_str = c.success(t("status.active_badge")) if is_active else c.dim(t("status.inactive_badge"))
            size_str = info.get("size_human", "-") if info else "-"
            path_str = info.get("path", "-") if info else "-"
            rows.append([key, ver, active_str, size_str, path_str])

    print()
    print("  {} {}".format(c.bold("\u2728"), t("cmd.installed_count", count=len(all_installed))))
    print()
    print_table(headers, rows)
    print()


# ============================================================
# Command: install
# ============================================================

def cmd_install(args, registry, state, installer, **kw):
    """Install a tool, showing download progress."""
    from core.ui import get_color, print_install_summary, print_suggestions
    from core.ui import DownloadProgressHook, print_error
    from core.installer import InstallError

    c = get_color()
    tool_key, version = _parse_tool_version(args.target)

    # Validate tool exists
    tool_data = registry.get_tool(tool_key)
    if tool_data is None:
        print_error(t("error.unknown_tool", tool=tool_key))
        print("  " + t("error.unknown_tool_hint", cmd="huncrystal list"))
        return

    # Resolve version for display
    from core.version_resolver import VersionResolver
    resolver = VersionResolver()
    try:
        ver_key = resolver.resolve_version_key(tool_key, version, tool_data)
    except ValueError:
        print_error(t("error.version_not_found", version=version or "latest"))
        return

    # Check if already installed
    installed = state.get_installed_versions(tool_key)
    if ver_key in installed:
        print()
        print("  " + t("cmd.already_installed", tool=tool_key, version=ver_key))
        return

    # Install with progress
    print()
    print("  " + t("cmd.install_start", tool=tool_key, version=ver_key))
    print()

    hook = DownloadProgressHook(desc=tool_key)
    try:
        info = installer.install(tool_key, version, progress_callback=hook)
        hook.finish()
    except InstallError as e:
        hook.finish()
        print_error(t("cmd.install_failed", reason=str(e)))
        return

    # Show summary
    size_str = info.get("size_human", "-")
    path_str = info.get("path", "-")
    print_install_summary(tool_key, ver_key, size_str, path_str)

    # Suggest activation
    print_suggestions([
        "huncrystal use {}@{}".format(tool_key, ver_key),
    ])


# ============================================================
# Command: uninstall
# ============================================================

def cmd_uninstall(args, registry, state, installer, **kw):
    """Uninstall a tool version after confirmation."""
    from core.ui import get_color, print_uninstall_summary, print_error, confirm
    from core.installer import InstallError

    c = get_color()
    tool_key, version = _parse_tool_version(args.target)

    if version is None:
        print_error(t("cmd.usage", usage="huncrystal uninstall <tool>@<version>"))
        return

    # Confirm
    if not confirm(t("cmd.uninstall_confirm", tool=tool_key, version=version)):
        print("  " + t("cmd.uninstall_cancelled"))
        return

    try:
        installer.uninstall(tool_key, version)
    except InstallError as e:
        print_error(t("cmd.install_failed", reason=str(e)))
        return

    print_uninstall_summary(tool_key, version)


# ============================================================
# Command: use (activate)
# ============================================================

def cmd_use(args, registry, state, env_mgr, **kw):
    """Activate/switch a tool version."""
    from core.ui import get_color, print_error, print_suggestions

    c = get_color()
    tool_key, version = _parse_tool_version(args.target)

    if version is None:
        # If no version, show installed versions and ask
        installed = state.get_installed_versions(tool_key)
        if not installed:
            print_error(t("error.unknown_tool", tool=tool_key))
            return
        if len(installed) == 1:
            version = installed[0]
        else:
            print_error(t("cmd.usage", usage="huncrystal use <tool>@<version>"))
            return

    try:
        env_mgr.activate(tool_key, version)
    except ValueError as e:
        print_error(str(e))
        return

    print()
    print("  {} {}".format(c.success("\u2714"), t("cmd.activate_success", tool=tool_key, version=version)))
    print()
    print_suggestions([
        "huncrystal env cmd",
        "huncrystal installed",
    ])


# ============================================================
# Command: versions
# ============================================================

def cmd_versions(args, registry, state, **kw):
    """List available versions for a tool."""
    from core.ui import get_color, print_table, print_error

    c = get_color()
    tool_key = args.tool

    tool_data = registry.get_tool(tool_key)
    if tool_data is None:
        print_error(t("error.unknown_tool", tool=tool_key))
        print("  " + t("error.unknown_tool_hint", cmd="huncrystal list"))
        return

    versions = tool_data.get("versions", {})
    if not versions:
        print_error(t("error.no_versions", tool=tool_key))
        return

    installed = state.get_installed_versions(tool_key)
    active_ver = state.get_active_version(tool_key)

    name = tool_data.get("name", tool_key)
    print()
    header_msg = t("cmd.versions_header")
    # Format manually to avoid 'key' kwarg conflict with t() signature
    header_msg = header_msg.format(
        name=name, key=tool_key,
        total=len(versions), installed=len(installed)
    )
    print("  " + header_msg)
    print()

    headers = [t("col.version"), t("col.status")]
    rows = []
    for ver_key, ver_data in versions.items():
        full_ver = ver_data.get("version", ver_key)
        if ver_key == active_ver:
            status = c.success(t("status.active_badge"))
        elif ver_key in installed:
            status = c.green(t("status.installed"))
        else:
            status = c.dim(t("status.available"))
        rows.append([full_ver, status])

    print_table(headers, rows)
    print()


# ============================================================
# Command: search
# ============================================================

def cmd_search(args, registry, state, **kw):
    """Search for tools matching a query."""
    from core.ui import get_color, print_table

    c = get_color()
    query = args.query
    results = registry.search(query)

    if not results:
        print()
        print("  " + t("cmd.search_no_result", query=query))
        print()
        return

    print()
    print("  " + t("cmd.search_results", query=query, count=len(results)))
    print()

    headers = [t("col.tool"), t("col.name"), t("col.latest"), t("col.status")]
    rows = []
    for key, data in results:
        name = data.get("name", key)
        versions = data.get("versions", {})
        latest = next(iter(versions), "-") if versions else "-"
        latest_full = ""
        if latest != "-":
            ver_data = versions.get(latest, {})
            latest_full = ver_data.get("version", latest)

        installed_versions = state.get_installed_versions(key)
        active_version = state.get_active_version(key)

        if active_version:
            status = c.success(t("status.active_badge"))
        elif installed_versions:
            status = c.green(t("status.installed"))
        else:
            status = c.dim(t("status.not_installed"))

        rows.append([key, name, latest_full, status])

    print_table(headers, rows)
    print()


# ============================================================
# Command: detect
# ============================================================

def cmd_detect(args, registry, state, scanner, **kw):
    """Scan system for pre-installed tools."""
    from core.ui import get_color, print_detection_result, Spinner

    c = get_color()
    print()

    with Spinner(t("cmd.detect_title")):
        results = scanner.scan_all()

    print_detection_result(results)


# ============================================================
# Command: doctor
# ============================================================

def cmd_doctor(args, registry, state, env_mgr, **kw):
    """Run environment diagnostics."""
    from core.ui import get_color, print_error, print_warning
    import os

    c = get_color()
    print()
    print("  {} {}".format(c.bold("\u2695"), t("cmd.doctor_title")))
    print()

    issues = []

    # Check 1: Are there activated tools without installed directories?
    active_env = state.get_active_env()
    for tool_key, version in active_env.items():
        info = state.get_install_info(tool_key, version)
        if info:
            from pathlib import Path
            p = Path(info.get("path", ""))
            if not p.exists():
                issues.append("{}@{}: 安装目录不存在 ({})".format(
                    tool_key, version, info.get("path", "?")
                ))

    # Check 2: PATH conflicts - check if system has same tools
    from core.system_scanner import SystemScanner
    scanner = SystemScanner()
    for tool_key in active_env:
        # Map tool keys to scanner keys
        scan_key = tool_key
        if tool_key == "jdk":
            scan_key = "java"
        elif tool_key == "nodejs":
            scan_key = "node"
        result = scanner.scan_tool(scan_key)
        if result["found"] and result["path"]:
            # Check if the system tool is NOT from our tools directory
            from core.utils import get_tools_dir
            tools_dir_str = str(get_tools_dir()).lower()
            if tools_dir_str not in result["path"].lower():
                issues.append("{}：系统PATH中存在 {} ({}), 可能与魂晶管理版本冲突".format(
                    tool_key, scan_key, result["path"]
                ))

    # Check 3: installed.json references non-existent directories
    all_installed = state.get_all_installed()
    for tool_key, versions in all_installed.items():
        for ver in versions:
            info = state.get_install_info(tool_key, ver)
            if info:
                from pathlib import Path
                p = Path(info.get("path", ""))
                if info.get("path") and not p.exists():
                    issues.append("{}@{}: 记录存在但目录缺失".format(tool_key, ver))

    if not issues:
        print("  {} {}".format(c.success("\u2714"), t("cmd.doctor_ok")))
    else:
        print("  " + t("cmd.doctor_issues", count=len(issues)))
        print()
        for issue in issues:
            print_warning("  " + issue)
    print()


# ============================================================
# Command: update
# ============================================================

def cmd_update(args, registry, state, **kw):
    """Check for updates to installed tools."""
    from core.ui import get_color, Spinner

    c = get_color()
    all_installed = state.get_all_installed()

    if not all_installed:
        print()
        print("  " + t("cmd.no_tools_yet"))
        return

    print()
    print("  " + t("cmd.update_checking"))
    print()

    has_updates = False
    for tool_key, versions in all_installed.items():
        tool_data = registry.get_tool(tool_key)
        if tool_data is None:
            continue
        available = tool_data.get("versions", {})
        if not available:
            continue
        # Get latest available version key
        latest_key = next(iter(available))
        latest_full = available[latest_key].get("version", latest_key)

        # Check if user has the latest installed
        if latest_key not in versions:
            # User doesn't have the latest
            current = versions[0] if versions else "?"
            print("  " + c.yellow(t("cmd.update_available",
                                     tool=tool_key, current=current, latest=latest_full)))
            has_updates = True

    if not has_updates:
        print("  {} {}".format(c.success("\u2714"), t("cmd.update_up_to_date")))
    print()


# ============================================================
# Command: env
# ============================================================

def cmd_env(args, registry, state, env_mgr, **kw):
    """Generate environment activation script."""
    from core.ui import get_color, print_error

    c = get_color()
    shell = getattr(args, "shell", "cmd") or "cmd"

    script = env_mgr.generate_activation_script(shell)
    if not script:
        print()
        print("  " + t("cmd.env_no_active"))
        return

    print()
    print("  {} {}".format(c.success("\u2714"), t("cmd.env_activated")))
    print()
    print(c.dim("  --- script ({}) ---".format(shell)))
    for line in script.split("\n"):
        print("  " + line)
    print(c.dim("  --- end ---"))
    print()


# ============================================================
# Command: gui
# ============================================================

def cmd_gui(args, **kw):
    """Launch the web management interface."""
    from core.ui import get_color

    c = get_color()

    if _NO_GUI:
        print()
        print("  " + c.dim("--no-gui 模式：GUI 窗口已禁用"))
        print()
        return

    print()
    print("  " + t("cmd.gui_starting"))

    try:
        from core.gui_launcher import launch_gui
        print("  " + t("cmd.gui_stop_hint"))
        print()
        launch_gui()
    except ImportError:
        # pywebview not available, fallback to browser mode
        if _NO_GUI:
            print("  " + c.dim("--no-gui 模式：浏览器模式已禁用"))
            return
        print("  " + c.dim(t("cmd.gui_browser_fallback")))
        print()
        from core.web_server import start_server
        start_server(port=9527, open_browser=True)


# ============================================================
# Interactive mode
# ============================================================

def interactive_mode():
    """Run interactive menu-driven mode when no arguments are given."""
    from core.ui import (
        print_banner, print_welcome, show_main_menu,
        get_color, print_error
    )
    from core.registry import ToolRegistry
    from core.state import StateManager
    from core.installer import Installer
    from core.env_manager import EnvManager

    registry = ToolRegistry()
    state = StateManager()
    installer = Installer(registry, state)
    env_mgr = EnvManager(registry, state)

    print_banner()
    print_welcome()

    while True:
        try:
            choice = show_main_menu(registry, state, env_mgr, installer)
        except KeyboardInterrupt:
            print()
            break

        if choice is False:
            break

        # Create a minimal args namespace for commands that need it
        class Args:
            pass

        args = Args()

        if choice == "list":
            cmd_list(args, registry, state)
        elif choice == "installed":
            cmd_installed(args, registry, state)
        elif choice == "detect":
            from core.system_scanner import SystemScanner
            scanner = SystemScanner()
            cmd_detect(args, registry, state, scanner=scanner)
        elif choice == "update":
            cmd_update(args, registry, state)
        elif choice == "doctor":
            cmd_doctor(args, registry, state, env_mgr=env_mgr)
        elif choice == "install":
            c = get_color()
            try:
                target = input("  {} > ".format(c.bold("tool[@version]"))).strip()
            except (EOFError, KeyboardInterrupt):
                print()
                continue
            if target:
                args.target = target
                cmd_install(args, registry, state, installer=installer)
        elif choice == "use":
            c = get_color()
            try:
                target = input("  {} > ".format(c.bold("tool@version"))).strip()
            except (EOFError, KeyboardInterrupt):
                print()
                continue
            if target:
                args.target = target
                cmd_use(args, registry, state, env_mgr=env_mgr)
        elif choice == "uninstall":
            c = get_color()
            try:
                target = input("  {} > ".format(c.bold("tool@version"))).strip()
            except (EOFError, KeyboardInterrupt):
                print()
                continue
            if target:
                args.target = target
                cmd_uninstall(args, registry, state, installer=installer)
        else:
            print_error(t("cmd.unknown_command", cmd=choice))

        print()


# ============================================================
# Main entry point
# ============================================================

def main():
    """Main CLI entry point."""
    global _NO_GUI

    # Extract --no-gui flag from anywhere in argv
    if "--no-gui" in sys.argv:
        _NO_GUI = True
        sys.argv = [a for a in sys.argv if a != "--no-gui"]

    # No arguments -> launch GUI desktop window (default for double-click exe)
    if len(sys.argv) == 1:
        if _NO_GUI:
            # --no-gui alone: enter interactive mode, no GUI
            interactive_mode()
            return
        try:
            from core.gui_launcher import launch_gui
            print(t("cmd.gui_starting"))
            launch_gui()
            return
        except ImportError:
            # pywebview not available, fall back to interactive CLI
            interactive_mode()
            return

    # --cli / interactive -> enter interactive menu mode
    if sys.argv[1] in ("--cli", "interactive"):
        interactive_mode()
        return

    # Build argument parser
    parser = argparse.ArgumentParser(
        prog="huncrystal",
        description=t("help.description"),
    )
    parser.add_argument(
        "--no-gui", action="store_true", default=False,
        help="禁止启动任何GUI窗口或浏览器窗口，纯命令行模式",
    )
    subparsers = parser.add_subparsers(dest="command")

    # list
    subparsers.add_parser("list", help=t("help.cmd_list"))

    # installed
    subparsers.add_parser("installed", help=t("help.cmd_installed"))

    # install
    p_install = subparsers.add_parser("install", help=t("help.cmd_install"))
    p_install.add_argument("target", help="tool[@version], e.g. jdk@21")

    # uninstall
    p_uninstall = subparsers.add_parser("uninstall", help=t("help.cmd_uninstall"))
    p_uninstall.add_argument("target", help="tool@version")

    # use
    p_use = subparsers.add_parser("use", help=t("help.cmd_use"))
    p_use.add_argument("target", help="tool@version")

    # versions
    p_versions = subparsers.add_parser("versions", help=t("help.cmd_versions"))
    p_versions.add_argument("tool", help="tool key, e.g. jdk")

    # search
    p_search = subparsers.add_parser("search", help=t("help.cmd_search"))
    p_search.add_argument("query", help="search query")

    # detect
    subparsers.add_parser("detect", help=t("help.cmd_detect"))

    # doctor
    subparsers.add_parser("doctor", help=t("help.cmd_doctor"))

    # update
    subparsers.add_parser("update", help=t("help.cmd_update"))

    # env
    p_env = subparsers.add_parser("env", help=t("help.cmd_env"))
    p_env.add_argument("shell", nargs="?", default="cmd", help="cmd|ps1|bash")

    # gui
    subparsers.add_parser("gui", help=t("help.cmd_gui"))

    # interactive (alias for --cli, enter interactive menu mode)
    subparsers.add_parser("interactive", help="进入CLI交互模式")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    # Initialize components
    registry, state, installer, env_mgr, scanner = _init_components()

    # Dispatch to command handler
    dispatch = {
        "list": cmd_list,
        "installed": cmd_installed,
        "install": cmd_install,
        "uninstall": cmd_uninstall,
        "use": cmd_use,
        "versions": cmd_versions,
        "search": cmd_search,
        "detect": cmd_detect,
        "doctor": cmd_doctor,
        "update": cmd_update,
        "env": cmd_env,
        "gui": cmd_gui,
        "interactive": lambda args, **kw: interactive_mode(),
    }

    handler = dispatch.get(args.command)
    if handler:
        handler(
            args,
            registry=registry,
            state=state,
            installer=installer,
            env_mgr=env_mgr,
            scanner=scanner,
        )
    else:
        from core.ui import print_error
        print_error(t("cmd.unknown_command", cmd=args.command))
