# -*- coding: utf-8 -*-
"""System scanner - detects tools already installed on the system."""

import os
import re
import subprocess
from pathlib import Path


class SystemScanner:
    """Scans the system for pre-installed development tools."""

    # Tool detection configurations
    # Each entry: (command_args, version_regex_pattern)
    TOOL_DETECTORS = {
        "java": {
            "commands": [["java", "-version"]],
            "pattern": r'(?:java|openjdk) version "([^"]+)"',
            "stderr": True,
        },
        "python": {
            "commands": [["python", "--version"], ["python3", "--version"]],
            "pattern": r"Python (\S+)",
            "stderr": False,
        },
        "node": {
            "commands": [["node", "--version"]],
            "pattern": r"v?(\S+)",
            "stderr": False,
        },
        "npm": {
            "commands": [["npm", "--version"]],
            "pattern": r"(\S+)",
            "stderr": False,
        },
        "go": {
            "commands": [["go", "version"]],
            "pattern": r"go(\d+\.\d+\S*)",
            "stderr": False,
        },
        "rust": {
            "commands": [["rustc", "--version"]],
            "pattern": r"rustc (\S+)",
            "stderr": False,
        },
        "cargo": {
            "commands": [["cargo", "--version"]],
            "pattern": r"cargo (\S+)",
            "stderr": False,
        },
        "git": {
            "commands": [["git", "--version"]],
            "pattern": r"git version (\S+)",
            "stderr": False,
        },
        "docker": {
            "commands": [["docker", "--version"]],
            "pattern": r"Docker version (\S+)",
            "stderr": False,
        },
        "maven": {
            "commands": [["mvn", "--version"]],
            "pattern": r"Apache Maven (\S+)",
            "stderr": False,
        },
        "gradle": {
            "commands": [["gradle", "--version"]],
            "pattern": r"Gradle (\S+)",
            "stderr": False,
        },
    }

    SCAN_TIMEOUT = 5  # seconds per tool

    def __init__(self):
        """Initialize system scanner."""
        pass

    def scan_all(self):
        """Scan system for all known tools.

        Returns:
            dict: {tool_key: {"found": bool, "version": str, "path": str}}
        """
        results = {}
        for tool_key, config in self.TOOL_DETECTORS.items():
            results[tool_key] = self._detect_tool(tool_key, config)
        return results

    def scan_tool(self, tool_key):
        """Scan for a specific tool.

        Args:
            tool_key: Tool identifier to scan for.

        Returns:
            dict: {"found": bool, "version": str, "path": str}
        """
        config = self.TOOL_DETECTORS.get(tool_key)
        if config is None:
            return {"found": False, "version": "", "path": ""}
        return self._detect_tool(tool_key, config)

    def _detect_tool(self, tool_key, config):
        """Detect a single tool by running its version command.

        Args:
            tool_key: Tool identifier.
            config: Detection configuration dict.

        Returns:
            dict: {"found": bool, "version": str, "path": str}
        """
        commands = config.get("commands", [])
        pattern = config.get("pattern", r"(\S+)")
        use_stderr = config.get("stderr", False)

        for cmd_args in commands:
            result = self._run_command(cmd_args, use_stderr)
            if result is None:
                continue

            output, exe_path = result

            # Parse version from output
            match = re.search(pattern, output)
            if match:
                version = match.group(1)
                # Clean trailing commas or punctuation
                version = version.rstrip(",.")
                return {
                    "found": True,
                    "version": version,
                    "path": exe_path,
                }

        return {"found": False, "version": "", "path": ""}

    def _run_command(self, cmd_args, use_stderr=False):
        """Run a command and capture output.

        Args:
            cmd_args: Command and arguments list.
            use_stderr: If True, read version from stderr.

        Returns:
            tuple(str, str) or None: (output_text, executable_path) or None on failure.
        """
        try:
            # Use CREATE_NO_WINDOW on Windows to avoid console popup
            kwargs = {
                "stdout": subprocess.PIPE,
                "stderr": subprocess.PIPE,
                "timeout": self.SCAN_TIMEOUT,
            }

            # Windows-specific: hide subprocess window
            if os.name == "nt":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = 0  # SW_HIDE
                kwargs["startupinfo"] = startupinfo

            proc = subprocess.run(cmd_args, **kwargs)

            if use_stderr:
                output = proc.stderr.decode("utf-8", errors="replace")
            else:
                output = proc.stdout.decode("utf-8", errors="replace")
                if not output.strip():
                    output = proc.stderr.decode("utf-8", errors="replace")

            if not output.strip():
                return None

            # Try to find the executable path
            exe_path = self._find_executable(cmd_args[0])

            return (output.strip(), exe_path)

        except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
            return None

    def _find_executable(self, name):
        """Find the full path of an executable.

        Args:
            name: Executable name.

        Returns:
            str: Full path, or empty string if not found.
        """
        try:
            if os.name == "nt":
                # Use 'where' on Windows
                result = subprocess.run(
                    ["where", name],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=self.SCAN_TIMEOUT,
                )
                output = result.stdout.decode("utf-8", errors="replace").strip()
                if output:
                    # Return first match
                    return output.split("\n")[0].strip()
            else:
                # Use 'which' on Unix
                result = subprocess.run(
                    ["which", name],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=self.SCAN_TIMEOUT,
                )
                output = result.stdout.decode("utf-8", errors="replace").strip()
                if output:
                    return output
        except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
            pass

        return ""
