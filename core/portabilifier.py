# -*- coding: utf-8 -*-
"""Tool portabilization - copy system tools to portable directory."""

import shutil
import os
from pathlib import Path
from datetime import datetime, timezone

from core.utils import get_root, get_tools_dir, format_size, timestamp_now


# 已知工具的目录结构模式：从可执行文件路径推断工具根目录
TOOL_ROOT_PATTERNS = {
    "python": {"up_levels": 1},      # python.exe在根/python.exe 或 根/bin/python
    "node": {"up_levels": 1},         # node在 根/node.exe 或 根/bin/node
    "java": {"up_levels": 2},         # java在 根/bin/java.exe
    "go": {"up_levels": 2},           # go在 根/bin/go.exe
    "git": {"up_levels": 2},          # git在 根/bin/git.exe 或 根/cmd/git.exe
    "maven": {"up_levels": 2},        # mvn在 根/bin/mvn
    "gradle": {"up_levels": 2},       # gradle在 根/bin/gradle
    "rust": {"up_levels": 2},         # rustc在 根/bin/rustc
    "cargo": {"up_levels": 2},        # cargo在 根/bin/cargo
}


def infer_tool_root(tool_key, exe_path):
    """Infer a tool's install root directory from its executable path.

    Args:
        tool_key: Tool identifier (e.g., 'python', 'node')
        exe_path: Path to the tool's executable

    Returns:
        Path: Inferred root directory of the tool.
    """
    pattern = TOOL_ROOT_PATTERNS.get(tool_key, {"up_levels": 1})
    up_levels = pattern["up_levels"]

    root = Path(exe_path)
    for _ in range(up_levels):
        root = root.parent
    return root


class Portabilifier:
    """Handles portabilizing system-installed tools into the managed tools/ directory."""

    # 保持向后兼容的类级引用
    TOOL_ROOT_PATTERNS = TOOL_ROOT_PATTERNS

    def __init__(self, state):
        self.state = state

    def portabilize(self, tool_key, system_path, version):
        """Copy a system tool to the portable tools/ directory.

        Args:
            tool_key: Tool identifier (e.g., 'python', 'node')
            system_path: Path to the tool's executable on the system
            version: Detected version string

        Returns:
            dict: Installation info record

        Raises:
            PortabilizeError: If portabilization fails
        """
        source_exe = Path(system_path)
        if not source_exe.exists():
            raise PortabilizeError(f"源路径不存在: {system_path}")

        # Determine the tool root directory
        source_root = self._find_tool_root(tool_key, source_exe)
        if not source_root.is_dir():
            raise PortabilizeError(f"无法确定工具根目录: {source_root}")

        # Check disk space
        tools_dir = get_tools_dir()
        tools_dir.mkdir(parents=True, exist_ok=True)

        source_size = self._get_dir_size(source_root)
        free_space = shutil.disk_usage(str(tools_dir)).free
        if source_size > free_space * 0.9:  # Leave 10% margin
            raise PortabilizeError(
                f"磁盘空间不足: 需要 {format_size(source_size)}, "
                f"可用 {format_size(free_space)}"
            )

        # Target directory
        install_dir = tools_dir / f"{tool_key}-{version}"
        if install_dir.exists():
            raise PortabilizeError(
                f"{tool_key}@{version} 已存在于便携目录中"
            )

        # Copy
        try:
            shutil.copytree(str(source_root), str(install_dir))
        except PermissionError:
            # Clean up partial copy
            if install_dir.exists():
                shutil.rmtree(str(install_dir), ignore_errors=True)
            raise PortabilizeError("权限不足，请关闭相关程序后重试")
        except OSError as e:
            if install_dir.exists():
                shutil.rmtree(str(install_dir), ignore_errors=True)
            raise PortabilizeError(f"复制失败: {e}")

        # Calculate actual size
        total_size = self._get_dir_size(install_dir)

        # Record in state
        info = {
            "version": version,
            "path": str(install_dir),
            "installed_at": timestamp_now(),
            "size": total_size,
            "size_human": format_size(total_size),
            "source": "portabilized",
            "original_path": str(source_root),
        }
        self.state.add_installed(tool_key, version, info)
        return info

    def _find_tool_root(self, tool_key, exe_path):
        """Find the root directory of a tool from its executable path."""
        return infer_tool_root(tool_key, exe_path)

    def _get_dir_size(self, path):
        """Calculate total size of a directory in bytes."""
        total = 0
        for f in Path(path).rglob("*"):
            if f.is_file():
                try:
                    total += f.stat().st_size
                except OSError:
                    pass
        return total


class PortabilizeError(Exception):
    """Error during portabilization."""
    pass
