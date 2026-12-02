# -*- coding: utf-8 -*-
"""Version resolver - resolves user version hints to actual version keys and URLs."""

from core.utils import get_platform_id


class VersionResolver:
    """Resolves version hints and builds download URLs."""

    def resolve_version_key(self, tool_key, version_hint, tool_data):
        """Resolve a user-provided version hint to an actual version key.

        Handles cases like:
        - "latest" or None -> first version key (highest)
        - "21" -> exact match "21"
        - "3.12" -> exact match "3.12"

        Args:
            tool_key: Tool identifier.
            version_hint: User input (e.g. "latest", "21", None).
            tool_data: Tool data dict from registry.

        Returns:
            str: Resolved version key.

        Raises:
            ValueError: If version cannot be resolved.
        """
        versions = tool_data.get("versions", {})
        if not versions:
            raise ValueError("No versions available for '{}'".format(tool_key))

        # None or "latest" -> first key (assumed ordered by newest first)
        if version_hint is None or version_hint.lower() == "latest":
            return next(iter(versions))

        # Exact match
        if version_hint in versions:
            return version_hint

        # Try partial match (e.g., "21" matches "21.0.2")
        for ver_key in versions:
            if ver_key.startswith(version_hint):
                return ver_key

        raise ValueError(
            "Version '{}' not found for '{}'. Available: {}".format(
                version_hint, tool_key, ", ".join(versions.keys())
            )
        )

    def resolve_version_number(self, tool_key, ver_key, version_data):
        """Get the actual version number string from version data.

        Args:
            tool_key: Tool identifier.
            ver_key: Version key (e.g. "21").
            version_data: Version data dict from registry.

        Returns:
            str: Actual version number (e.g. "21.0.2"), or ver_key if not specified.
        """
        return version_data.get("version", ver_key)

    def get_download_url(self, tool_key, ver_key, version_data):
        """Build the download URL for a specific tool version.

        Substitutes placeholders in the URL template:
        - {platform}: OS name (windows, linux, darwin)
        - {arch}: Architecture (x64, arm64)
        - {ext}: File extension (zip, tar.gz)
        - {version}: Version key or full version
        - {version_full}: Full version number if available

        Args:
            tool_key: Tool identifier.
            ver_key: Version key.
            version_data: Version data dict from registry.

        Returns:
            str: Fully resolved download URL.

        Raises:
            ValueError: If URL template is missing.
        """
        url_template = version_data.get("url_template", "")
        if not url_template:
            raise ValueError(
                "No download URL template for '{}@{}'".format(tool_key, ver_key)
            )

        platform_id = get_platform_id()
        os_name, arch = platform_id.split("-", 1)

        # Determine file extension
        ext_map = version_data.get("ext", {})
        if isinstance(ext_map, dict):
            ext = ext_map.get(os_name, "zip" if os_name == "windows" else "tar.gz")
        else:
            ext = str(ext_map)

        version_full = version_data.get("version", ver_key)

        url = url_template.format(
            platform=os_name,
            arch=arch,
            ext=ext,
            version=ver_key,
            version_full=version_full,
        )
        return url
