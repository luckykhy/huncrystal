# -*- coding: utf-8 -*-
"""Installer - handles tool installation and uninstallation."""

import shutil
import zipfile
import tarfile
from pathlib import Path

from core.utils import get_tools_dir, ensure_dir, timestamp_now, format_size
from core.downloader import Downloader, DownloadError
from core.version_resolver import VersionResolver


class InstallError(Exception):
    """Raised when tool installation fails."""
    pass


class Installer:
    """Handles downloading, extracting, and managing tool installations."""

    def __init__(self, registry, state):
        """Initialize installer.

        Args:
            registry: ToolRegistry instance.
            state: StateManager instance.
        """
        self.registry = registry
        self.state = state
        self.downloader = Downloader()
        self.resolver = VersionResolver()

    def install(self, tool_key, version=None, progress_callback=None):
        """Install a tool version.

        Downloads the archive, extracts it, and records the installation.

        Args:
            tool_key: Tool identifier (e.g. "jdk").
            version: Version hint (e.g. "21", "latest", None).
            progress_callback: Optional callable(downloaded, total).

        Returns:
            dict: Installation info.

        Raises:
            InstallError: If installation fails.
        """
        # Resolve tool data
        tool_data = self.registry.get_tool(tool_key)
        if tool_data is None:
            raise InstallError("Unknown tool: '{}'".format(tool_key))

        # Resolve version
        try:
            ver_key = self.resolver.resolve_version_key(tool_key, version, tool_data)
        except ValueError as e:
            raise InstallError(str(e))

        # Check if already installed
        installed = self.state.get_installed_versions(tool_key)
        if ver_key in installed:
            return self.state.get_install_info(tool_key, ver_key)

        # Get version data and download URL
        versions = tool_data.get("versions", {})
        version_data = versions.get(ver_key, {})

        try:
            url = self.resolver.get_download_url(tool_key, ver_key, version_data)
        except ValueError as e:
            raise InstallError(str(e))

        # Prepare paths
        tools_dir = get_tools_dir()
        install_dir = tools_dir / "{}-{}".format(tool_key, ver_key)
        downloads_dir = get_tools_dir().parent / "data" / "downloads"
        ensure_dir(downloads_dir)

        # Determine filename from URL
        filename = url.split("/")[-1].split("?")[0]
        if not filename:
            filename = "{}-{}.zip".format(tool_key, ver_key)
        download_path = downloads_dir / filename

        # Download
        try:
            self.downloader.download(url, download_path, progress_callback)
        except DownloadError as e:
            raise InstallError("Download failed: {}".format(e))

        # Extract
        try:
            self._extract(download_path, install_dir)
        except Exception as e:
            # Cleanup on failure
            if install_dir.exists():
                shutil.rmtree(install_dir, ignore_errors=True)
            raise InstallError("Extraction failed: {}".format(e))

        # Record installation
        info = {
            "version": ver_key,
            "version_full": version_data.get("version", ver_key),
            "path": str(install_dir),
            "installed_at": timestamp_now(),
            "url": url,
        }

        # Calculate installed size
        total_size = sum(
            f.stat().st_size for f in install_dir.rglob("*") if f.is_file()
        )
        info["size"] = total_size
        info["size_human"] = format_size(total_size)

        self.state.add_installed(tool_key, ver_key, info)

        # Cleanup download file
        try:
            download_path.unlink()
        except OSError:
            pass

        return info

    def uninstall(self, tool_key, version):
        """Uninstall a tool version.

        Removes the tool directory and updates state.

        Args:
            tool_key: Tool identifier.
            version: Version string to uninstall.

        Raises:
            InstallError: If uninstallation fails.
        """
        # Check if installed
        info = self.state.get_install_info(tool_key, version)
        if info is None:
            raise InstallError(
                "'{}@{}' is not installed".format(tool_key, version)
            )

        # Remove directory
        install_path = Path(info.get("path", ""))
        if not install_path.exists():
            # Also try default path
            install_path = get_tools_dir() / "{}-{}".format(tool_key, version)

        if install_path.exists():
            try:
                shutil.rmtree(install_path)
            except OSError as e:
                raise InstallError(
                    "Failed to remove directory: {}".format(e)
                )

        # Clear active if this version was active
        active_version = self.state.get_active_version(tool_key)
        if active_version == version:
            self.state.clear_active(tool_key)

        # Remove state record
        self.state.remove_installed(tool_key, version)

    def _extract(self, archive_path, dest_dir):
        """Extract an archive to destination directory.

        Supports .zip and .tar.gz/.tgz files.

        Args:
            archive_path: Path to archive file.
            dest_dir: Extraction destination directory.

        Raises:
            InstallError: If archive format is unsupported.
        """
        ensure_dir(dest_dir)
        archive_str = str(archive_path).lower()

        if archive_str.endswith(".zip"):
            with zipfile.ZipFile(archive_path, "r") as zf:
                zf.extractall(dest_dir)
        elif archive_str.endswith((".tar.gz", ".tgz")):
            with tarfile.open(archive_path, "r:gz") as tf:
                tf.extractall(dest_dir)
        elif archive_str.endswith(".tar.bz2"):
            with tarfile.open(archive_path, "r:bz2") as tf:
                tf.extractall(dest_dir)
        elif archive_str.endswith(".tar.xz"):
            with tarfile.open(archive_path, "r:xz") as tf:
                tf.extractall(dest_dir)
        else:
            raise InstallError(
                "Unsupported archive format: {}".format(archive_path.name)
            )

        # Flatten single top-level directory
        self._flatten_single_dir(dest_dir)

    def _flatten_single_dir(self, dest_dir):
        """If extraction created a single top-level directory, move contents up.

        Args:
            dest_dir: The extraction destination directory.
        """
        contents = list(dest_dir.iterdir())
        if len(contents) == 1 and contents[0].is_dir():
            single_dir = contents[0]
            # Move all contents up
            for item in single_dir.iterdir():
                target = dest_dir / item.name
                if target.exists():
                    if target.is_dir():
                        shutil.rmtree(target)
                    else:
                        target.unlink()
                shutil.move(str(item), str(dest_dir))
            # Remove now-empty directory
            single_dir.rmdir()
