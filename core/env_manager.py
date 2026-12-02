# -*- coding: utf-8 -*-
"""Environment manager - handles tool activation and PATH generation."""

from pathlib import Path

from core.utils import get_tools_dir


class EnvManager:
    """Manages tool activation and environment script generation."""

    # Default bin subdirectory names per tool type
    BIN_PATHS = {
        "jdk": ["bin"],
        "python": ["", "Scripts"],
        "nodejs": [""],
        "go": ["bin"],
        "maven": ["bin"],
        "gradle": ["bin"],
        "git": ["cmd", "bin"],
    }

    def __init__(self, registry, state):
        """Initialize environment manager.

        Args:
            registry: ToolRegistry instance.
            state: StateManager instance.
        """
        self.registry = registry
        self.state = state

    def activate(self, tool_key, version):
        """Activate a specific tool version.

        Args:
            tool_key: Tool identifier.
            version: Version string to activate.

        Raises:
            ValueError: If the version is not installed.
        """
        installed = self.state.get_installed_versions(tool_key)
        if version not in installed:
            raise ValueError(
                "'{}@{}' is not installed. Install it first.".format(tool_key, version)
            )
        self.state.set_active(tool_key, version)

    def deactivate(self, tool_key):
        """Deactivate a tool (remove from active environment).

        Args:
            tool_key: Tool identifier.
        """
        self.state.clear_active(tool_key)

    def get_env_paths(self):
        """Get PATH entries for all activated tools.

        Returns:
            list: List of Path objects representing bin directories.
        """
        active_env = self.state.get_active_env()
        paths = []

        for tool_key, version in active_env.items():
            tool_dir = self._get_tool_dir(tool_key, version)
            if not tool_dir or not tool_dir.exists():
                continue

            # Get bin subdirectories for this tool
            bin_subdirs = self.BIN_PATHS.get(tool_key, ["bin", ""])
            for subdir in bin_subdirs:
                if subdir:
                    bin_path = tool_dir / subdir
                else:
                    bin_path = tool_dir
                if bin_path.exists():
                    paths.append(bin_path)

        return paths

    def _get_tool_dir(self, tool_key, version):
        """Get the installation directory for a tool version.

        Args:
            tool_key: Tool identifier.
            version: Version string.

        Returns:
            Path or None: Tool installation directory.
        """
        # Try from state info first
        info = self.state.get_install_info(tool_key, version)
        if info and "path" in info:
            p = Path(info["path"])
            if p.exists():
                return p

        # Fallback to default location
        default_path = get_tools_dir() / "{}-{}".format(tool_key, version)
        if default_path.exists():
            return default_path

        return None

    def generate_activation_script(self, shell="cmd"):
        """Generate a shell script to activate the environment.

        Args:
            shell: Shell type - "cmd", "ps1" (PowerShell), or "bash".

        Returns:
            str: Shell script content for PATH activation.
        """
        paths = self.get_env_paths()
        if not paths:
            return ""

        path_strings = [str(p) for p in paths]

        if shell == "cmd":
            return self._gen_cmd_script(path_strings)
        elif shell in ("ps1", "powershell"):
            return self._gen_ps1_script(path_strings)
        elif shell in ("bash", "sh", "zsh"):
            return self._gen_bash_script(path_strings)
        else:
            return self._gen_cmd_script(path_strings)

    def _gen_cmd_script(self, paths):
        """Generate CMD activation script.

        Args:
            paths: List of path strings.

        Returns:
            str: CMD script content.
        """
        lines = ["@echo off", "REM HunCrystal Environment Activation"]
        path_str = ";".join(paths)
        lines.append('set "PATH={};%PATH%"'.format(path_str))
        lines.append("echo [HunCrystal] Environment activated.")
        return "\r\n".join(lines)

    def _gen_ps1_script(self, paths):
        """Generate PowerShell activation script.

        Args:
            paths: List of path strings.

        Returns:
            str: PowerShell script content.
        """
        lines = ["# HunCrystal Environment Activation"]
        path_str = ";".join(paths)
        lines.append('$env:PATH = "{};$env:PATH"'.format(path_str))
        lines.append('Write-Host "[HunCrystal] Environment activated."')
        return "\n".join(lines)

    def _gen_bash_script(self, paths):
        """Generate Bash activation script.

        Args:
            paths: List of path strings.

        Returns:
            str: Bash script content.
        """
        lines = ["#!/bin/bash", "# HunCrystal Environment Activation"]
        # Convert Windows paths to Unix-style for bash
        unix_paths = [p.replace("\\", "/") for p in paths]
        path_str = ":".join(unix_paths)
        lines.append('export PATH="{}:$PATH"'.format(path_str))
        lines.append('echo "[HunCrystal] Environment activated."')
        return "\n".join(lines)
