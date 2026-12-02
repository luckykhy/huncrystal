# -*- coding: utf-8 -*-
"""Desktop GUI launcher using pywebview."""

import threading
import time
import socket
from http.server import HTTPServer

from core.web_server import HunCrystalHandler


def _find_free_port(start=9527, attempts=10):
    """Find a free port starting from the given port number."""
    for port in range(start, start + attempts):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.bind(("127.0.0.1", port))
            s.close()
            return port
        except OSError:
            continue
    raise RuntimeError(f"No free port found in range {start}-{start + attempts}")


def launch_gui(port=None, title="魂晶 - 便携开发环境管理器", width=1200, height=800):
    """Launch the GUI in a pywebview desktop window.

    Args:
        port: HTTP server port. Auto-detected if None.
        title: Window title.
        width: Window width in pixels.
        height: Window height in pixels.
    """
    import webview

    if port is None:
        port = _find_free_port()

    # Start HTTP server in background daemon thread
    server = HTTPServer(("127.0.0.1", port), HunCrystalHandler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    time.sleep(0.3)  # Wait for server to be ready

    # Create and start pywebview window
    url = f"http://127.0.0.1:{port}"
    webview.create_window(
        title=title,
        url=url,
        width=width,
        height=height,
        min_size=(900, 600),
    )
    webview.start()

    # Shutdown server after window closes
    server.shutdown()
