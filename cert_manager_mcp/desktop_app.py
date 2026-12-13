"""Native chromeless desktop app launcher, PWA manifest/SW, and local app installer for Roshi's Certificate Manager MCP."""

from __future__ import annotations

import datetime as dt
import json
import shutil
import socket
import ssl
import subprocess
import sys
from pathlib import Path
from typing import Any

import httpx

from . import CANONICAL_HOSTNAME, CANONICAL_URL, DEFAULT_DASHBOARD_PORT, DISPLAY_NAME
from .config import CertManagerConfig, ensure_private_dir

APP_NAME = DISPLAY_NAME
APP_SHORT_NAME = "Roshi Certs"
APP_DESCRIPTION = "Local Root CA, Live Port-443 SNI Hot-Reload, mDNS & Multi-Store Trust Studio."

SERVICE_WORKER_JS = """/* Roshi's Certificate Manager MCP — Local PWA Service Worker */
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()));
self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  event.respondWith(fetch(event.request));
});
"""


def build_web_manifest() -> dict[str, Any]:
    return {
        "name": APP_NAME,
        "short_name": APP_SHORT_NAME,
        "description": APP_DESCRIPTION,
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#08101c",
        "theme_color": "#08101c",
        "icons": [
            {"src": "/assets/logo.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
        ],
    }


def _install_state_path(state_dir: Path) -> Path:
    return ensure_private_dir(state_dir) / "app_install.json"


def get_app_install_status(state_dir: Path) -> dict[str, Any]:
    p = _install_state_path(state_dir)
    if p.is_file():
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return raw
        except Exception:
            pass
    return {"installed": False, "dismissed": False, "canonical_url": f"{CANONICAL_URL}/"}


def mark_app_install_state(
    state_dir: Path,
    *,
    installed: bool | None = None,
    dismissed: bool | None = None,
) -> dict[str, Any]:
    cur = get_app_install_status(state_dir)
    if installed is not None:
        cur["installed"] = bool(installed)
    if dismissed is not None:
        cur["dismissed"] = bool(dismissed)
    cur["canonical_url"] = f"{CANONICAL_URL}/"
    cur["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    _install_state_path(state_dir).write_text(json.dumps(cur, indent=2) + "\n", encoding="utf-8")
    return cur


def find_app_mode_browser() -> tuple[str | None, str | None]:
    candidates: list[tuple[str, str]] = []
    if sys.platform == "win32":
        for root in (
            Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
            Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
            Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"),
        ):
            if root.is_file():
                candidates.append((str(root), root.stem))
    elif sys.platform == "darwin":
        for app_path, label in (
            ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "Chrome"),
            ("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "Edge"),
            ("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser", "Brave"),
        ):
            if Path(app_path).is_file():
                candidates.append((app_path, label))
    else:
        for exe_name, label in (
            ("google-chrome", "Chrome"),
            ("chromium", "Chromium"),
            ("microsoft-edge", "Edge"),
            ("brave-browser", "Brave"),
        ):
            found = shutil.which(exe_name)
            if found:
                candidates.append((found, label))
    return candidates[0] if candidates else (None, None)


def check_canonical_https_viable(cfg: CertManagerConfig) -> dict[str, Any]:
    """Verify `https://roshi.certs.local/api/v1/health` resolves and responds HTTP 200 over trusted TLS."""
    dns_ok = False
    resolved_ip = ""
    try:
        resolved_ip = socket.gethostbyname(cfg.canonical_hostname)
        dns_ok = bool(resolved_ip)
    except OSError as exc:
        return {"viable": False, "dns_ok": False, "error": f"DNS resolution failed: {exc}"}

    ca_crt = cfg.shared_certs_dir / "roshi-local-ca.crt"
    verify: ssl.SSLContext | bool = True
    if ca_crt.is_file():
        try:
            ctx = ssl.create_default_context()
            ctx.load_verify_locations(cafile=str(ca_crt))
            verify = ctx
        except Exception:
            verify = True

    try:
        r = httpx.get(f"https://{cfg.canonical_hostname}/api/v1/health", verify=verify, trust_env=False, timeout=3.5)
        return {
            "viable": r.status_code == 200,
            "dns_ok": dns_ok,
            "resolved_ip": resolved_ip,
            "http_status": r.status_code,
        }
    except Exception as exc:
        return {
            "viable": False,
            "dns_ok": dns_ok,
            "resolved_ip": resolved_ip,
            "error": str(exc),
        }


def open_dashboard_window(
    cfg: CertManagerConfig,
    *,
    ensure_daemon_fn: Any = None,
    url_path: str = "/",
) -> dict[str, Any]:
    if ensure_daemon_fn is not None:
        try:
            ensure_daemon_fn()
        except Exception:
            pass
    viability = check_canonical_https_viable(cfg)
    if not viability.get("viable"):
        return {
            "status": "hostname_not_viable",
            "canonical_url": f"{CANONICAL_URL}/",
            "diagnostics": viability,
            "message": (
                f"Canonical HTTPS hostname https://{CANONICAL_HOSTNAME}/ is not resolving or responding yet. "
                "Ensure roshi-server-manager-mcp is running on port 443 and has synced hostnames & certificates."
            ),
        }

    target_url = f"{CANONICAL_URL}/{url_path.lstrip('/')}" if url_path != "/" else f"{CANONICAL_URL}/"
    exe, bname = find_app_mode_browser()
    if not exe:
        return {"status": "no_browser", "canonical_url": target_url, "error": "No Chromium app-mode browser found."}

    kwargs: dict[str, Any] = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL}
    if sys.platform == "win32":
        kwargs["creationflags"] = (
            getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
        )
    else:
        kwargs["start_new_session"] = True

    subprocess.Popen([exe, f"--app={target_url}", "--window-size=1220,860"], **kwargs)
    return {
        "status": "opened",
        "canonical_url": target_url,
        "browser": bname,
    }
