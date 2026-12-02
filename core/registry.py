# -*- coding: utf-8 -*-
"""Tool registry - loads and queries tool definitions from tools.json."""

import json
from pathlib import Path

from core.utils import get_root


class ToolRegistry:
    """Manages the tool registry loaded from registry/tools.json."""

    def __init__(self, registry_path=None):
        """Initialize registry by loading tools.json.

        Args:
            registry_path: Optional path to tools.json. Defaults to {root}/registry/tools.json.
        """
        if registry_path is None:
            registry_path = get_root() / "registry" / "tools.json"
        self._path = Path(registry_path)
        self._data = {}
        self._tools = {}
        self._load()

    def _load(self):
        """Load and parse the tools.json file."""
        if not self._path.exists():
            self._data = {}
            self._tools = {}
            return
        with open(self._path, "r", encoding="utf-8") as f:
            self._data = json.load(f)
        self._tools = self._data.get("tools", {})

    def reload(self):
        """Reload the registry from disk."""
        self._load()

    def get_all_tools(self):
        """Return all tools as a dict.

        Returns:
            dict: {tool_key: tool_data}
        """
        return dict(self._tools)

    def get_tool(self, key):
        """Get a single tool's data by key.

        Args:
            key: Tool identifier (e.g. "jdk", "nodejs").

        Returns:
            dict or None: Tool data if found, None otherwise.
        """
        return self._tools.get(key)

    def get_versions(self, key):
        """Get all versions for a tool.

        Args:
            key: Tool identifier.

        Returns:
            dict: {version_key: version_data}, empty dict if tool not found.
        """
        tool = self._tools.get(key)
        if tool is None:
            return {}
        return tool.get("versions", {})

    def get_categories(self):
        """Get all unique categories from tools.

        Returns:
            list: Sorted list of category strings.
        """
        categories = set()
        for tool_data in self._tools.values():
            cat = tool_data.get("category", "")
            if cat:
                categories.add(cat)
        return sorted(categories)

    def search(self, query):
        """Search tools by name or key (case-insensitive fuzzy match).

        Args:
            query: Search string.

        Returns:
            list: List of (key, tool_data) tuples matching the query.
        """
        query_lower = query.lower()
        results = []
        for key, tool_data in self._tools.items():
            name = tool_data.get("name", "")
            description = tool_data.get("description", "")
            if (query_lower in key.lower()
                    or query_lower in name.lower()
                    or query_lower in description.lower()):
                results.append((key, tool_data))
        return results

    def get_tools_by_category(self, category):
        """Get all tools in a specific category.

        Args:
            category: Category name.

        Returns:
            dict: {tool_key: tool_data} for tools in the category.
        """
        return {
            key: data for key, data in self._tools.items()
            if data.get("category", "") == category
        }
