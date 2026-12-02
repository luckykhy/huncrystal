# -*- coding: utf-8 -*-
"""State manager - manages installed.json and active.json persistence."""

import json
from pathlib import Path

from core.utils import get_data_dir, ensure_dir


class StateManager:
    """Manages tool installation and activation state."""

    def __init__(self, data_dir=None):
        """Initialize state manager.

        Args:
            data_dir: Optional path to data directory. Defaults to {root}/data/.
        """
        if data_dir is None:
            data_dir = get_data_dir()
        self._data_dir = Path(data_dir)
        ensure_dir(self._data_dir)
        self._installed_path = self._data_dir / "installed.json"
        self._active_path = self._data_dir / "active.json"

    def _load_json(self, path):
        """Load a JSON file, returning empty dict if not found or invalid.

        Args:
            path: Path to JSON file.

        Returns:
            dict: Parsed JSON data or empty dict.
        """
        if not path.exists():
            return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {}

    def _save_json(self, path, data):
        """Save data to a JSON file.

        Args:
            path: Path to JSON file.
            data: Data to serialize.
        """
        ensure_dir(path.parent)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def get_all_installed(self):
        """Get all installed tools.

        Returns:
            dict: {tool_key: [version_list]}
        """
        data = self._load_json(self._installed_path)
        result = {}
        for key, versions in data.items():
            if isinstance(versions, list):
                result[key] = versions
            elif isinstance(versions, dict):
                result[key] = list(versions.keys())
        return result

    def get_installed_versions(self, key):
        """Get installed versions for a specific tool.

        Args:
            key: Tool identifier.

        Returns:
            list: List of installed version strings.
        """
        data = self._load_json(self._installed_path)
        tool_data = data.get(key, {})
        if isinstance(tool_data, list):
            return list(tool_data)
        elif isinstance(tool_data, dict):
            return list(tool_data.keys())
        return []

    def get_active_version(self, key):
        """Get the currently active version of a tool.

        Args:
            key: Tool identifier.

        Returns:
            str or None: Active version string, or None if not activated.
        """
        data = self._load_json(self._active_path)
        return data.get(key)

    def get_active_env(self):
        """Get all active tool versions.

        Returns:
            dict: {tool_key: version} for all activated tools.
        """
        return self._load_json(self._active_path)

    def get_install_info(self, key, version):
        """Get installation details for a specific tool version.

        Args:
            key: Tool identifier.
            version: Version string.

        Returns:
            dict or None: Installation info dict, or None if not found.
        """
        data = self._load_json(self._installed_path)
        tool_data = data.get(key, {})
        if isinstance(tool_data, dict):
            return tool_data.get(version)
        return None

    def add_installed(self, key, version, info):
        """Record a tool installation.

        Args:
            key: Tool identifier.
            version: Version string.
            info: Installation details dict (path, timestamp, size, etc.).
        """
        data = self._load_json(self._installed_path)
        if key not in data:
            data[key] = {}
        if isinstance(data[key], list):
            # Migrate from list format to dict format
            data[key] = {v: {} for v in data[key]}
        data[key][version] = info
        self._save_json(self._installed_path, data)

    def remove_installed(self, key, version):
        """Remove an installation record.

        Args:
            key: Tool identifier.
            version: Version string.
        """
        data = self._load_json(self._installed_path)
        if key in data and isinstance(data[key], dict):
            data[key].pop(version, None)
            if not data[key]:
                del data[key]
        elif key in data and isinstance(data[key], list):
            if version in data[key]:
                data[key].remove(version)
            if not data[key]:
                del data[key]
        self._save_json(self._installed_path, data)

    def set_active(self, key, version):
        """Set the active version for a tool.

        Args:
            key: Tool identifier.
            version: Version string to activate.
        """
        data = self._load_json(self._active_path)
        data[key] = version
        self._save_json(self._active_path, data)

    def clear_active(self, key):
        """Clear the active version for a tool.

        Args:
            key: Tool identifier.
        """
        data = self._load_json(self._active_path)
        data.pop(key, None)
        self._save_json(self._active_path, data)
