# -*- coding: utf-8 -*-
"""Custom registry - manages user-registered custom tools (state/custom.json)."""

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from core.utils import get_root, ensure_dir


class CustomRegistry:
    """Manages user-registered custom tools persisted in state/custom.json."""

    def __init__(self, data_path=None):
        """Initialize custom registry.

        Args:
            data_path: Optional path to the JSON data file.
                       Defaults to {root}/state/custom.json.
        """
        if data_path is None:
            data_path = get_root() / "state" / "custom.json"
        self._path = Path(data_path)

    def _load(self):
        """Load the data file, returning empty structure if missing/invalid.

        Returns:
            dict: {"tools": {id: {...}}}
        """
        if not self._path.exists():
            return {"tools": {}}
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, IOError):
            return {"tools": {}}
        if not isinstance(data, dict) or not isinstance(data.get("tools"), dict):
            return {"tools": {}}
        return data

    def _save(self, data):
        """Atomically save data via temp file + os.replace.

        Args:
            data: Data to serialize.
        """
        ensure_dir(self._path.parent)
        tmp_path = str(self._path) + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, str(self._path))

    def list_tools(self):
        """List all custom tools with real-time path existence check.

        Returns:
            list: [{id, name, path, version, note, added_at, exists}]
        """
        data = self._load()
        result = []
        for tool_id, info in data["tools"].items():
            path = info.get("path", "")
            result.append({
                "id": tool_id,
                "name": info.get("name", ""),
                "path": path,
                "version": info.get("version", ""),
                "note": info.get("note", ""),
                "added_at": info.get("added_at", ""),
                "exists": os.path.exists(path),
            })
        return result

    def add(self, name, path, version="", note=""):
        """Register a custom tool.

        Args:
            name: Tool display name.
            path: Tool path (must exist).
            version: Optional version string.
            note: Optional note.

        Returns:
            str: The new tool id.

        Raises:
            ValueError: If the path does not exist.
        """
        if not os.path.exists(path):
            raise ValueError("路径不存在: {}".format(path))

        data = self._load()
        tool_id = uuid.uuid4().hex[:8]
        data["tools"][tool_id] = {
            "name": name,
            "path": path,
            "version": version,
            "note": note,
            "added_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        self._save(data)
        return tool_id

    def update(self, tool_id, **fields):
        """Update fields of a registered custom tool.

        Only name/path/version/note fields provided in ``fields`` are updated.

        Args:
            tool_id: Tool id.
            **fields: Fields to update.

        Raises:
            ValueError: If the id does not exist, or an updated path does not exist.
        """
        data = self._load()
        if tool_id not in data["tools"]:
            raise ValueError("工具不存在: {}".format(tool_id))

        allowed = ("name", "path", "version", "note")
        for key in allowed:
            if key in fields and fields[key] is not None:
                if key == "path" and not os.path.exists(fields[key]):
                    raise ValueError("路径不存在: {}".format(fields[key]))
                data["tools"][tool_id][key] = fields[key]
        self._save(data)

    def remove(self, tool_id):
        """Remove a registered custom tool.

        Args:
            tool_id: Tool id.

        Raises:
            ValueError: If the id does not exist.
        """
        data = self._load()
        if tool_id not in data["tools"]:
            raise ValueError("工具不存在: {}".format(tool_id))
        del data["tools"][tool_id]
        self._save(data)
