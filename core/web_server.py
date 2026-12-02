# -*- coding: utf-8 -*-
"""Web server - HTTP API and static file server for HunCrystal Web UI."""

import json
import sys
import os
import shutil
import time
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from core.registry import ToolRegistry
from core.state import StateManager
from core.installer import Installer, InstallError
from core.env_manager import EnvManager
from core.system_scanner import SystemScanner
from core.portabilifier import Portabilifier, PortabilizeError, infer_tool_root
from core.custom_registry import CustomRegistry
from core.utils import get_root

# System scan cache (TTL in seconds)
_DETECT_TTL = 300
_detect_cache = {"data": None, "ts": 0}


def _get_web_dir():
    """Get the web static files directory.

    Handles both normal execution and PyInstaller bundled execution.

    Returns:
        Path: Path to the web/ directory.
    """
    if getattr(sys, '_MEIPASS', None):
        return Path(sys._MEIPASS) / "web"
    return Path(__file__).resolve().parent.parent / "web"


class HunCrystalHandler(BaseHTTPRequestHandler):
    """HTTP request handler for HunCrystal Web UI."""

    # Shared instances (class-level)
    _registry = None
    _state = None
    _installer = None
    _env_mgr = None
    _scanner = None
    _portabilifier = None
    _custom_registry = None

    CONTENT_TYPES = {
        ".html": "text/html; charset=utf-8",
        ".js": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".png": "image/png",
        ".ico": "image/x-icon",
        ".svg": "image/svg+xml",
    }

    @classmethod
    def _get_shared_state(cls):
        """Lazily initialize shared instances."""
        if cls._registry is None:
            cls._registry = ToolRegistry()
            cls._state = StateManager()
            cls._installer = Installer(cls._registry, cls._state)
            cls._env_mgr = EnvManager(cls._registry, cls._state)
            cls._scanner = SystemScanner()
            cls._portabilifier = Portabilifier(cls._state)
            cls._custom_registry = CustomRegistry()

    def log_message(self, format, *args):
        """Suppress default request logging for cleaner output."""
        pass

    def _send_json(self, data, status=200):
        """Send a JSON response.

        Args:
            data: Data to serialize as JSON.
            status: HTTP status code.
        """
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, message, status=400):
        """Send an error JSON response.

        Args:
            message: Error message string.
            status: HTTP status code.
        """
        self._send_json({"ok": False, "error": message}, status)

    def _read_body(self):
        """Read and parse JSON request body.

        Returns:
            dict: Parsed JSON body, or empty dict on failure.
        """
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length == 0:
                return {}
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))
        except (ValueError, json.JSONDecodeError):
            return {}

    def do_OPTIONS(self):
        """Handle CORS preflight requests."""
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        """Handle GET requests - API endpoints and static files."""
        self._get_shared_state()

        if self.path.startswith("/api/"):
            self._handle_api_get()
        else:
            self._serve_static()

    def do_POST(self):
        """Handle POST requests - API endpoints."""
        self._get_shared_state()

        if self.path.startswith("/api/"):
            self._handle_api_post()
        else:
            self._send_error_json("Not found", 404)

    def _handle_api_get(self):
        """Route GET API requests."""
        path = self.path.split("?")[0]

        if path == "/api/tools":
            self._api_tools()
        elif path == "/api/installed":
            self._api_installed()
        elif path == "/api/detect":
            self._api_detect()
        elif path == "/api/updates":
            self._api_updates()
        elif path == "/api/custom/list":
            self._api_custom_list()
        else:
            self._send_error_json("Unknown endpoint", 404)

    def _handle_api_post(self):
        """Route POST API requests."""
        path = self.path.split("?")[0]
        body = self._read_body()

        if path == "/api/install":
            self._api_install(body)
        elif path == "/api/activate":
            self._api_activate(body)
        elif path == "/api/uninstall":
            self._api_uninstall(body)
        elif path == "/api/portabilize":
            self._api_portabilize(body)
        elif path == "/api/custom/add":
            self._api_custom_add(body)
        elif path == "/api/custom/update":
            self._api_custom_update(body)
        elif path == "/api/custom/delete":
            self._api_custom_delete(body)
        elif path == "/api/system/delete":
            self._api_system_delete(body)
        else:
            self._send_error_json("Unknown endpoint", 404)

    def _api_tools(self):
        """GET /api/tools - Return all tools with installation status."""
        tools = self._registry.get_all_tools()
        installed = self._state.get_all_installed()
        active = self._state.get_active_env()

        result = []
        for key, data in tools.items():
            tool_info = {
                "key": key,
                "name": data.get("name", key),
                "description": data.get("description", ""),
                "category": data.get("category", ""),
                "versions": list(data.get("versions", {}).keys()),
                "installed_versions": installed.get(key, []),
                "active_version": active.get(key),
            }
            result.append(tool_info)

        self._send_json({"ok": True, "tools": result})

    def _api_installed(self):
        """GET /api/installed - Return installed tools with details."""
        installed = self._state.get_all_installed()
        active = self._state.get_active_env()

        result = []
        for key, versions in installed.items():
            tool_data = self._registry.get_tool(key)
            for ver in versions:
                info = self._state.get_install_info(key, ver) or {}
                result.append({
                    "key": key,
                    "name": tool_data.get("name", key) if tool_data else key,
                    "version": ver,
                    "active": active.get(key) == ver,
                    "installed_at": info.get("installed_at", ""),
                    "size_human": info.get("size_human", ""),
                    "path": info.get("path", ""),
                })

        self._send_json({"ok": True, "installed": result})

    def _api_detect(self):
        """GET /api/detect - System tool detection results (cached, TTL 300s).

        Query param refresh=1 forces a rescan and refreshes the cache.
        """
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        force_refresh = query.get("refresh", [""])[0] == "1"

        now = time.time()
        cache_fresh = (
            _detect_cache["data"] is not None
            and (now - _detect_cache["ts"]) < _DETECT_TTL
        )

        if cache_fresh and not force_refresh:
            self._send_json({
                "ok": True,
                "detected": _detect_cache["data"],
                "cached": True,
                "scanned_at": _detect_cache["ts"],
            })
            return

        results = self._scanner.scan_all()
        _detect_cache["data"] = results
        _detect_cache["ts"] = time.time()
        self._send_json({
            "ok": True,
            "detected": results,
            "cached": False,
            "scanned_at": _detect_cache["ts"],
        })

    def _api_updates(self):
        """GET /api/updates - Check for updates to installed tools."""
        installed = self._state.get_all_installed()
        updates = []

        for key, versions in installed.items():
            tool_data = self._registry.get_tool(key)
            if not tool_data:
                continue
            available = list(tool_data.get("versions", {}).keys())
            for ver in versions:
                newer = [v for v in available if v not in versions]
                if newer:
                    updates.append({
                        "key": key,
                        "name": tool_data.get("name", key),
                        "current": ver,
                        "available": newer,
                    })

        self._send_json({"ok": True, "updates": updates})

    def _api_install(self, body):
        """POST /api/install - Install a tool version."""
        tool = body.get("tool", "")
        version = body.get("version")

        if not tool:
            self._send_error_json("Missing 'tool' parameter")
            return

        try:
            info = self._installer.install(tool, version)
            self._send_json({"ok": True, "info": info})
        except InstallError as e:
            self._send_error_json(str(e))

    def _api_activate(self, body):
        """POST /api/activate - Activate a tool version."""
        tool = body.get("tool", "")
        version = body.get("version", "")

        if not tool or not version:
            self._send_error_json("Missing 'tool' or 'version' parameter")
            return

        try:
            self._env_mgr.activate(tool, version)
            self._send_json({"ok": True, "message": "Activated {}@{}".format(tool, version)})
        except ValueError as e:
            self._send_error_json(str(e))

    def _api_uninstall(self, body):
        """POST /api/uninstall - Uninstall a tool version."""
        tool = body.get("tool", "")
        version = body.get("version", "")

        if not tool or not version:
            self._send_error_json("Missing 'tool' or 'version' parameter")
            return

        try:
            self._installer.uninstall(tool, version)
            self._send_json({"ok": True, "message": "Uninstalled {}@{}".format(tool, version)})
        except InstallError as e:
            self._send_error_json(str(e))

    def _api_portabilize(self, body):
        """POST /api/portabilize - Portabilize a system tool."""
        tool = body.get("tool", "")
        version = body.get("version", "")
        source_path = body.get("source_path", "")

        if not all([tool, version, source_path]):
            self._send_json({"ok": False, "error": "缺少必要参数"})
            return

        try:
            info = self._portabilifier.portabilize(tool, source_path, version)
            self._send_json({"ok": True, "info": info})
        except PortabilizeError as e:
            self._send_json({"ok": False, "error": str(e)})
        except Exception as e:
            self._send_json({"ok": False, "error": f"便携化失败: {e}"})

    def _api_custom_list(self):
        """GET /api/custom/list - List user-registered custom tools."""
        try:
            tools = self._custom_registry.list_tools()
            self._send_json({"ok": True, "tools": tools})
        except Exception as e:
            self._send_json({"ok": False, "error": str(e)})

    def _api_custom_add(self, body):
        """POST /api/custom/add - Register a custom tool."""
        name = body.get("name", "")
        path = body.get("path", "")

        if not name or not path:
            self._send_json({"ok": False, "error": "缺少必填字段"})
            return

        try:
            tool_id = self._custom_registry.add(
                name, path,
                version=body.get("version", ""),
                note=body.get("note", ""),
            )
            self._send_json({"ok": True, "id": tool_id})
        except ValueError as e:
            self._send_json({"ok": False, "error": str(e)})
        except Exception as e:
            self._send_json({"ok": False, "error": f"添加失败: {e}"})

    def _api_custom_update(self, body):
        """POST /api/custom/update - Update a custom tool's fields."""
        tool_id = body.get("id", "")

        if not tool_id:
            self._send_json({"ok": False, "error": "缺少必填字段"})
            return

        fields = {k: body[k] for k in ("name", "path", "version", "note") if k in body}
        try:
            self._custom_registry.update(tool_id, **fields)
            self._send_json({"ok": True})
        except ValueError as e:
            self._send_json({"ok": False, "error": str(e)})
        except Exception as e:
            self._send_json({"ok": False, "error": f"更新失败: {e}"})

    def _api_custom_delete(self, body):
        """POST /api/custom/delete - Remove a custom tool."""
        tool_id = body.get("id", "")

        if not tool_id:
            self._send_json({"ok": False, "error": "缺少必填字段"})
            return

        try:
            self._custom_registry.remove(tool_id)
            self._send_json({"ok": True})
        except ValueError as e:
            self._send_json({"ok": False, "error": str(e)})
        except Exception as e:
            self._send_json({"ok": False, "error": f"删除失败: {e}"})

    def _api_system_delete(self, body):
        """POST /api/system/delete - Delete a system tool's install directory."""
        tool = body.get("tool", "")
        exe_path = body.get("path", "")

        if not tool or not exe_path:
            self._send_json({"ok": False, "error": "缺少必填字段"})
            return

        # 复用 portabilifier 的根目录推断逻辑
        root = infer_tool_root(tool, exe_path)

        try:
            root = root.resolve()
        except (OSError, ValueError) as e:
            self._send_json({"ok": False, "error": f"路径解析失败: {e}"})
            return

        if not root.exists() or not root.is_dir():
            self._send_json({"ok": False, "error": f"推断的根目录不存在或不是目录: {root}"})
            return

        # 安全护栏：拒绝删除危险路径（删除不可逆）
        guard_error = self._check_delete_guard(root)
        if guard_error:
            self._send_json({"ok": False, "error": guard_error})
            return

        try:
            shutil.rmtree(str(root))
        except (PermissionError, OSError) as e:
            self._send_json({"ok": False, "error": f"删除失败（文件可能被占用）: {e}"})
            return

        # 使系统扫描缓存失效，下次 detect 重新扫描
        _detect_cache["data"] = None
        _detect_cache["ts"] = 0

        self._send_json({"ok": True, "deleted_path": str(root)})

    @staticmethod
    def _check_delete_guard(root):
        """Check if a directory is safe to delete. Returns error message or None."""
        root_str = str(root)

        # 盘符根目录（如 C:\、D:\）
        if root.parent == root:
            return f"出于安全考虑，拒绝删除该路径: {root_str}（盘符根目录）"

        # C:\Windows 及其子路径
        windir = Path(os.environ.get("SystemRoot", r"C:\Windows")).resolve()
        if root == windir or windir in root.parents:
            return f"出于安全考虑，拒绝删除该路径: {root_str}（系统目录）"

        # 用户主目录本身
        if root == Path.home().resolve():
            return f"出于安全考虑，拒绝删除该路径: {root_str}（用户主目录）"

        # 魂晶项目自身目录
        project_root = get_root().resolve()
        if root == project_root or root in project_root.parents:
            return f"出于安全考虑，拒绝删除该路径: {root_str}（魂晶项目目录）"

        return None

    def _serve_static(self):
        """Serve static files from web/ directory."""
        web_dir = _get_web_dir()
        path = self.path.split("?")[0]

        # Default to index.html
        if path == "/" or path == "":
            path = "/index.html"

        # Remove leading slash
        rel_path = path.lstrip("/")
        file_path = web_dir / rel_path

        # Security: prevent path traversal
        try:
            file_path = file_path.resolve()
            web_dir_resolved = web_dir.resolve()
            if not str(file_path).startswith(str(web_dir_resolved)):
                self._send_error_json("Forbidden", 403)
                return
        except (OSError, ValueError):
            self._send_error_json("Forbidden", 403)
            return

        if not file_path.exists() or not file_path.is_file():
            # SPA fallback: serve index.html for unmatched routes
            file_path = web_dir / "index.html"
            if not file_path.exists():
                self._send_error_json("Not found", 404)
                return

        # Determine content type
        suffix = file_path.suffix.lower()
        content_type = self.CONTENT_TYPES.get(suffix, "application/octet-stream")

        try:
            with open(file_path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Access-Control-Allow-Origin", "*")
            # 防止浏览器/WebView2 缓存旧静态资源（exe 升级后需立即加载新 UI）
            self.send_header("Cache-Control", "no-cache, must-revalidate")
            self.end_headers()
            self.wfile.write(content)
        except IOError:
            self._send_error_json("Read error", 500)


def start_server(port=9527, open_browser=True):
    """Start the web server.

    Args:
        port: Port to listen on (default 9527).
        open_browser: Whether to open a browser automatically.
    """
    server = HTTPServer(("127.0.0.1", port), HunCrystalHandler)
    if open_browser:
        import webbrowser
        webbrowser.open("http://127.0.0.1:{}".format(port))
    print("Server running at http://127.0.0.1:{}".format(port))
    print("Press Ctrl+C to stop")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()
