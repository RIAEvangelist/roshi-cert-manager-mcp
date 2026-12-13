"""Local HTTP dashboard & REST API daemon for Roshi's Certificate Manager MCP.

- Defaults strictly to `local_only` (`127.0.0.1:8804`) and supports opt-in `intranet` (`0.0.0.0:8804`)
  with mandatory Bearer token + offline QR / HttpOnly session cookie pairing (`lan_share.py`).
- Uses `bind_http_server_with_fallback` so busy ports auto-bind a free port and register with
  `roshi-server-manager-mcp` (`https://roshi.certs.local/`).
"""

from __future__ import annotations

import hmac
import json
import os
import subprocess
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import httpx

from . import CANONICAL_HOSTNAME, DEFAULT_DASHBOARD_PORT, DISPLAY_NAME, PLUGIN_ID, __version__
from .config import (
    CertManagerConfig,
    ensure_daemon_token,
    load_config,
    save_hosting_settings,
)
from .dashboard import render_dashboard_html
from .desktop_app import (
    SERVICE_WORKER_JS,
    build_web_manifest,
    get_app_install_status,
    mark_app_install_state,
    open_dashboard_window,
)
from .engine import CertManagerEngine, get_lan_ipv4_addresses
from .lan_share import (
    bind_http_server_with_fallback,
    build_clear_session_cookie_header,
    build_lan_share_payload,
    build_session_set_cookie_header,
    render_lan_signin_gate_html,
    render_qr_svg,
    verify_bearer_or_cookie,
)
from .process_identity import apply_current_process_identity, ensure_branded_launcher

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def _is_loopback_ip(ip: str | None) -> bool:
    s = (ip or "").strip().lower()
    return s in ("127.0.0.1", "::1", "::ffff:127.0.0.1", "localhost")


def _active_daemon_port(cfg: CertManagerConfig) -> int:
    if cfg.daemon_port_path.is_file():
        try:
            p = int(cfg.daemon_port_path.read_text(encoding="utf-8").strip())
            if p > 0:
                return p
        except Exception:
            pass
    return int(cfg.daemon_port or DEFAULT_DASHBOARD_PORT)


def is_daemon_running(cfg: CertManagerConfig) -> tuple[bool, dict[str, Any]]:
    port = _active_daemon_port(cfg)
    try:
        r = httpx.get(f"http://127.0.0.1:{port}/api/v1/health", trust_env=False, timeout=1.5)
        if r.status_code == 200:
            return (True, r.json())
    except Exception:
        pass
    return (False, {"running": False, "port": port, "dashboard_url": cfg.dashboard_url})


def start_daemon_background(cfg: CertManagerConfig | None = None, *, port: int | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    cfg.ensure_dirs()
    up, info = is_daemon_running(cfg)
    if up:
        return {"status": "already_running", "dashboard_url": cfg.dashboard_url, **info}

    use_port = int(port or cfg.daemon_port or DEFAULT_DASHBOARD_PORT)
    repo_root = Path(__file__).resolve().parent.parent
    py_exe = Path(sys.executable)
    env = dict(os.environ)
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(repo_root) + (os.pathsep + existing_pp if existing_pp else "")
    try:
        logo_png = ASSETS_DIR / "logo.png"
        branded, extra_env = ensure_branded_launcher(
            plugin_id=PLUGIN_ID,
            display_name=DISPLAY_NAME,
            venv_dir=py_exe.parent.parent,
            logo_png_path=logo_png if logo_png.is_file() else None,
            version=__version__,
        )
        if branded.exists():
            py_exe = branded
            env.update(extra_env)
    except Exception:
        pass

    log_path = cfg.logs_dir / "daemon.log"
    log_f = open(log_path, "ab")
    cmd = [str(py_exe), "-m", "cert_manager_mcp.cli", "hosting", "serve", "--port", str(use_port)]
    kwargs: dict[str, Any] = {
        "cwd": str(repo_root),
        "env": env,
        "stdout": log_f,
        "stderr": log_f,
        "stdin": subprocess.DEVNULL,
    }
    if sys.platform == "win32":
        kwargs["creationflags"] = (
            getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        )
    else:
        kwargs["start_new_session"] = True

    proc = subprocess.Popen(cmd, **kwargs)
    log_f.close()

    deadline = time.monotonic() + 8.0
    while time.monotonic() < deadline:
        ok, hinfo = is_daemon_running(cfg)
        if ok:
            return {"status": "started", "pid": proc.pid, "dashboard_url": cfg.dashboard_url, **hinfo}
        time.sleep(0.15)
    return {
        "status": "starting",
        "pid": proc.pid,
        "dashboard_url": cfg.dashboard_url,
        "log_path": str(log_path),
    }


def stop_daemon_background(cfg: CertManagerConfig | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    port = _active_daemon_port(cfg)
    try:
        r = httpx.post(f"http://127.0.0.1:{port}/api/v1/daemon/shutdown", json={}, trust_env=False, timeout=2.0)
        if r.status_code < 400:
            time.sleep(0.3)
            return {"status": "stopped"}
    except Exception:
        pass
    return {"status": "not_running"}


def build_cert_http_server(
    engine: CertManagerEngine,
    *,
    host: str | None = None,
    port: int | None = None,
) -> tuple[Any, int]:
    cfg = engine.cfg
    bind_host = host or ("0.0.0.0" if cfg.hosting_mode == "intranet" else "127.0.0.1")
    bind_port = int(cfg.daemon_port if port is None else port)
    stop_event = threading.Event()

    class CertHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _client_ip(self) -> str:
            xff = (self.headers.get("X-Forwarded-For") or "").strip()
            if xff and _is_loopback_ip(self.client_address[0]):
                return xff.split(",")[0].strip()
            return str(self.client_address[0] if self.client_address else "")

        def _is_loopback(self) -> bool:
            return _is_loopback_ip(self._client_ip())

        def _send_bytes(
            self,
            data: bytes,
            content_type: str,
            *,
            status: int = 200,
            extra_headers: dict[str, str] | None = None,
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra_headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def _send_json(self, obj: Any, *, status: int = 200, extra_headers: dict[str, str] | None = None) -> None:
            raw = json.dumps(obj, default=str).encode("utf-8")
            self._send_bytes(raw, "application/json; charset=utf-8", status=status, extra_headers=extra_headers)

        def _read_json(self) -> dict[str, Any]:
            try:
                length = int(self.headers.get("Content-Length") or "0")
            except ValueError:
                length = 0
            if length <= 0:
                return {}
            raw = self.rfile.read(min(length, 2_000_000))
            try:
                val = json.loads(raw.decode("utf-8"))
                return val if isinstance(val, dict) else {}
            except Exception:
                return {}

        def _check_lan_policy_and_auth(self, *, is_browser_page: bool = False) -> bool:
            if self._is_loopback():
                return True
            if cfg.hosting_mode != "intranet":
                self._send_json(
                    {"error": "Roshi's Certificate Manager is in LOCAL ONLY mode. Enable Intranet sharing to access over LAN."},
                    status=403,
                )
                return False
            if not cfg.require_auth:
                return True
            token = (cfg.daemon_token or "").strip()
            if token and verify_bearer_or_cookie(self.headers, token):
                return True
            if is_browser_page:
                gate = render_lan_signin_gate_html(DISPLAY_NAME, canonical_hostname=CANONICAL_HOSTNAME)
                self._send_bytes(gate, "text/html; charset=utf-8", status=401)
                return False
            self._send_json({"error": "Unauthorized. Provide Bearer token or pair via LAN QR code."}, status=401)
            return False

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path

            if path == "/api/v1/health":
                self._send_json(
                    {
                        "status": "ok",
                        "service": PLUGIN_ID,
                        "version": __version__,
                        "pid": os.getpid(),
                        "hosting_mode": cfg.hosting_mode,
                        "dashboard_url": cfg.dashboard_url,
                    }
                )
                return

            if path == "/manifest.webmanifest":
                self._send_bytes(json.dumps(build_web_manifest()).encode("utf-8"), "application/manifest+json")
                return

            if path == "/sw.js":
                self._send_bytes(SERVICE_WORKER_JS.encode("utf-8"), "application/javascript; charset=utf-8")
                return

            if path.startswith("/assets/"):
                fname = Path(path[len("/assets/") :]).name
                fpath = ASSETS_DIR / fname
                if fpath.is_file():
                    ctype = "image/png" if fpath.suffix.lower() == ".png" else "application/octet-stream"
                    self._send_bytes(fpath.read_bytes(), ctype)
                    return
                self._send_json({"error": "Asset not found"}, status=404)
                return

            if path in ("/", "/index.html"):
                if not self._check_lan_policy_and_auth(is_browser_page=True):
                    return
                self._send_bytes(render_dashboard_html().encode("utf-8"), "text/html; charset=utf-8")
                return

            if path == "/api/v1/hosting/share":
                if not self._is_loopback():
                    self._send_json({"error": "Share QR payload is loopback-only."}, status=403)
                    return
                active_token = cfg.daemon_token or ensure_daemon_token(cfg, rotate=False)
                self._send_json(
                    build_lan_share_payload(
                        service_name=DISPLAY_NAME,
                        local_hostname=CANONICAL_HOSTNAME,
                        port=actual_port,
                        lan_ips=get_lan_ipv4_addresses(),
                        bearer_token=active_token,
                        intranet_enabled=(cfg.hosting_mode == "intranet"),
                    )
                )
                return

            if not self._check_lan_policy_and_auth():
                return

            if path == "/api/v1/state":
                st = engine.get_full_state()
                trust_url = st.get("lan_trust_url") or st.get("lan_trust_ip_url") or ""
                st["trust_qr_svg"] = render_qr_svg(trust_url) if trust_url else ""
                st["app_install"] = get_app_install_status(cfg.state_dir)
                self._send_json(st)
                return

            if path == "/api/v1/doctor":
                self._send_json(engine.doctor())
                return

            if path == "/api/v1/hosting":
                self._send_json(
                    {
                        "status": "ok",
                        "hosting_mode": cfg.hosting_mode,
                        "intranet_enabled": cfg.hosting_mode == "intranet",
                        "require_auth": cfg.require_auth,
                        "lan_ips": get_lan_ipv4_addresses(),
                        "dashboard_url": cfg.dashboard_url,
                        "port": actual_port,
                    }
                )
                return

            if path == "/api/v1/app/status":
                self._send_json(get_app_install_status(cfg.state_dir))
                return

            if path == "/api/v1/trust/audit":
                self._send_json(engine.audit_trust())
                return

            if path == "/api/v1/events":
                self._send_json({"events": engine.vault.list_events(limit=80)})
                return

            self._send_json({"error": f"Unknown endpoint: {path}"}, status=404)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            body = self._read_json()

            if path == "/api/v1/hosting/session":
                if not self._is_loopback() and cfg.hosting_mode != "intranet":
                    self._send_json({"error": "Intranet hosting disabled."}, status=403)
                    return
                provided = str(body.get("token") or "").strip()
                auth_hdr = self.headers.get("Authorization", "")
                if not provided and auth_hdr.lower().startswith("bearer "):
                    provided = auth_hdr[7:].strip()
                expected = (cfg.daemon_token or "").strip()
                if not expected or not provided or not hmac.compare_digest(provided, expected):
                    self._send_json({"error": "Invalid Intranet token."}, status=401)
                    return
                is_https = (self.headers.get("X-Forwarded-Proto") or "").strip().lower() == "https"
                self._send_json(
                    {"status": "ok", "paired": True},
                    extra_headers={"Set-Cookie": build_session_set_cookie_header(expected, secure=is_https)},
                )
                return

            if not self._check_lan_policy_and_auth():
                return

            try:
                if path == "/api/v1/sync":
                    res = engine.sync_and_reload(
                        reason=str(body.get("reason") or "studio_sync"),
                        force=bool(body.get("force", False)),
                        announce_mdns=bool(body.get("announce_mdns", True)),
                    )
                    self._send_json(res)
                    return

                if path == "/api/v1/custom-domains":
                    res = engine.manage_custom_domain("add", str(body.get("domain") or ""))
                    self._send_json(res)
                    return

                if path == "/api/v1/issue":
                    if not self._is_loopback():
                        self._send_json({"error": "Issuing standalone certs is loopback-only."}, status=403)
                        return
                    res = engine.issue_service_cert(
                        common_name=str(body.get("common_name") or ""),
                        dns_sans=body.get("dns_sans") if isinstance(body.get("dns_sans"), list) else None,
                        ip_sans=body.get("ip_sans") if isinstance(body.get("ip_sans"), list) else None,
                        validity_days=int(body.get("validity_days") or 397),
                        export_pfx=bool(body.get("export_pfx", False)),
                        pfx_passphrase=str(body.get("pfx_passphrase") or ""),
                        dry_run=bool(body.get("dry_run", False)),
                    )
                    self._send_json(res)
                    return

                if path == "/api/v1/trust/install":
                    if not self._is_loopback():
                        self._send_json({"error": "OS CA installation is loopback-only."}, status=403)
                        return
                    self._send_json(engine.install_os_trust(dry_run=bool(body.get("dry_run", False))))
                    return

                if path == "/api/v1/mdns/announce":
                    self._send_json(engine.sync_mdns_and_hosts("announce_mdns", dry_run=False))
                    return

                if path == "/api/v1/hosts/sync":
                    if not self._is_loopback():
                        self._send_json({"error": "OS hosts sync is loopback-only."}, status=403)
                        return
                    self._send_json(engine.sync_mdns_and_hosts("sync_hosts", dry_run=bool(body.get("dry_run", False))))
                    return

                if path == "/api/v1/ca/manage":
                    if not self._is_loopback():
                        self._send_json({"error": "CA lifecycle mutations are loopback-only."}, status=403)
                        return
                    res = engine.manage_ca(
                        action=str(body.get("action") or "status"),
                        passphrase=str(body.get("passphrase") or ""),
                        bundle_path=str(body.get("bundle_path") or ""),
                        dry_run=bool(body.get("dry_run", True)),
                        confirm=bool(body.get("confirm", False)),
                    )
                    self._send_json(res)
                    return

                if path == "/api/v1/hosting":
                    if not self._is_loopback():
                        self._send_json({"error": "Changing hosting mode is loopback-only."}, status=403)
                        return
                    mode = str(body.get("mode") or body.get("hosting_mode") or "").strip().lower()
                    rotate = bool(body.get("rotate_token", False))
                    if rotate:
                        ensure_daemon_token(cfg, rotate=True)
                    if mode == "intranet":
                        if not cfg.daemon_token:
                            ensure_daemon_token(cfg, rotate=False)
                        save_hosting_settings(cfg, hosting_mode="intranet", daemon_host="0.0.0.0", require_auth=bool(body.get("require_auth", True)))
                    elif mode == "local_only":
                        save_hosting_settings(cfg, hosting_mode="local_only", daemon_host="127.0.0.1", require_auth=False)
                    engine.register_self_with_server_manager(port=actual_port)
                    self._send_json({"status": "ok", "config": cfg.to_safe_dict()})
                    return

                if path == "/api/v1/app/install":
                    self._send_json(mark_app_install_state(cfg.state_dir, installed=True, dismissed=False))
                    return

                if path == "/api/v1/app/dismiss-install":
                    self._send_json(mark_app_install_state(cfg.state_dir, dismissed=True))
                    return

                if path == "/api/v1/app/open":
                    if not self._is_loopback():
                        self._send_json({"error": "Loopback only"}, status=403)
                        return
                    self._send_json(open_dashboard_window(cfg))
                    return

                if path == "/api/v1/daemon/shutdown":
                    if not self._is_loopback():
                        self._send_json({"error": "Loopback only"}, status=403)
                        return
                    self._send_json({"status": "shutting_down"})
                    stop_event.set()
                    threading.Thread(target=lambda: (time.sleep(0.15), srv.shutdown()), daemon=True).start()
                    return

                self._send_json({"error": f"Unknown endpoint: {path}"}, status=404)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=500)

        def do_DELETE(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            if path == "/api/v1/hosting/session":
                self._send_json(
                    {"status": "signed_out"},
                    extra_headers={"Set-Cookie": build_clear_session_cookie_header()},
                )
                return
            if not self._check_lan_policy_and_auth():
                return
            if path.startswith("/api/v1/custom-domains/"):
                dom = urllib.parse.unquote(path[len("/api/v1/custom-domains/") :])
                try:
                    self._send_json(engine.manage_custom_domain("remove", dom))
                except ValueError as exc:
                    self._send_json({"error": str(exc)}, status=400)
                return
            self._send_json({"error": f"Unknown endpoint: {path}"}, status=404)

    srv, actual_port, _fell_back = bind_http_server_with_fallback(
        ThreadingHTTPServer,
        bind_host,
        bind_port,
        CertHandler,
    )
    return (srv, actual_port)


def run_daemon_forever(cfg: CertManagerConfig | None = None, *, port: int | None = None) -> int:
    cfg = cfg or load_config()
    cfg.ensure_dirs()
    apply_current_process_identity(plugin_id=PLUGIN_ID, display_name=DISPLAY_NAME)
    engine = CertManagerEngine(cfg)
    srv, actual_port = build_cert_http_server(engine, port=port)
    cfg.daemon_pid_path.write_text(str(os.getpid()), encoding="utf-8")
    cfg.daemon_port_path.write_text(str(actual_port), encoding="utf-8")
    try:
        engine.register_self_with_server_manager(port=actual_port)
    except Exception:
        pass
    try:
        srv.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        cfg.daemon_pid_path.unlink(missing_ok=True)
    return 0
