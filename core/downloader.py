# -*- coding: utf-8 -*-
"""Downloader - handles file downloads with resume, retry, and proxy support."""

import os
import time
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError

from core.utils import ensure_dir, format_size


class DownloadError(Exception):
    """Raised when a download fails after all retries."""
    pass


class Downloader:
    """File downloader with resume, retry, and proxy support."""

    DEFAULT_TIMEOUT = 30
    DEFAULT_RETRIES = 3
    CHUNK_SIZE = 8192

    def __init__(self, timeout=None, retries=None):
        """Initialize downloader.

        Args:
            timeout: Request timeout in seconds (default 30).
            retries: Number of retry attempts (default 3).
        """
        self.timeout = timeout or self.DEFAULT_TIMEOUT
        self.retries = retries or self.DEFAULT_RETRIES

    def _get_proxy_handler(self):
        """Build proxy handler from environment variables.

        Returns:
            urllib.request.ProxyHandler or None
        """
        from urllib.request import ProxyHandler, build_opener, install_opener

        proxies = {}
        http_proxy = os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy")
        https_proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")

        if http_proxy:
            proxies["http"] = http_proxy
        if https_proxy:
            proxies["https"] = https_proxy

        if proxies:
            proxy_handler = ProxyHandler(proxies)
            opener = build_opener(proxy_handler)
            install_opener(opener)

    def download(self, url, dest_path, progress_callback=None):
        """Download a file from URL to destination path.

        Supports resume (Range header) and retries on failure.

        Args:
            url: Download URL.
            dest_path: Destination file path (str or Path).
            progress_callback: Optional callable(downloaded_bytes, total_bytes).

        Returns:
            Path: The destination path of the downloaded file.

        Raises:
            DownloadError: If download fails after all retries.
        """
        dest_path = Path(dest_path)
        ensure_dir(dest_path.parent)

        # Setup proxy
        self._get_proxy_handler()

        last_error = None
        for attempt in range(1, self.retries + 1):
            try:
                return self._do_download(url, dest_path, progress_callback)
            except (URLError, HTTPError, IOError, OSError) as e:
                last_error = e
                if attempt < self.retries:
                    # Exponential backoff: 1s, 2s, 4s...
                    time.sleep(min(2 ** (attempt - 1), 10))

        raise DownloadError(
            "Download failed after {} attempts: {}".format(self.retries, last_error)
        )

    def _do_download(self, url, dest_path, progress_callback):
        """Perform the actual download with optional resume.

        Args:
            url: Download URL.
            dest_path: Destination file path.
            progress_callback: Optional progress callback.

        Returns:
            Path: The destination path.
        """
        # Check for partial download (resume support)
        downloaded = 0
        if dest_path.exists():
            downloaded = dest_path.stat().st_size

        headers = {}
        if downloaded > 0:
            headers["Range"] = "bytes={}-".format(downloaded)

        request = Request(url, headers=headers)

        response = urlopen(request, timeout=self.timeout)

        # Determine total size
        total_size = None
        content_length = response.headers.get("Content-Length")
        if content_length:
            total_size = int(content_length) + downloaded

        # Check if server supports resume
        status_code = response.status if hasattr(response, 'status') else response.getcode()
        if status_code == 206:
            # Partial content - resume
            mode = "ab"
        else:
            # Full content - start fresh
            mode = "wb"
            downloaded = 0
            if content_length:
                total_size = int(content_length)

        with open(dest_path, mode) as f:
            while True:
                chunk = response.read(self.CHUNK_SIZE)
                if not chunk:
                    break
                f.write(chunk)
                downloaded += len(chunk)
                if progress_callback:
                    progress_callback(downloaded, total_size)

        return dest_path

    def get_file_size(self, url):
        """Get the remote file size without downloading.

        Args:
            url: URL to check.

        Returns:
            int or None: File size in bytes, or None if unknown.
        """
        try:
            request = Request(url, method="HEAD")
            response = urlopen(request, timeout=self.timeout)
            content_length = response.headers.get("Content-Length")
            if content_length:
                return int(content_length)
        except (URLError, HTTPError):
            pass
        return None
