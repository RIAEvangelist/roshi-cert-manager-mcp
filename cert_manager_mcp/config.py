"""Unified OS-native storage & hosting configuration for Roshi's Certificate Manager MCP.

Stores runtime state, SQLite audit vault, exports, and logs strictly outside source repositories
under the canonical TWiN/Roshi-MCP root:
  - Windows: `%LOCALAPPDATA%\\TWiN\\Roshi-MCP\\certs\\`
  - macOS:   `~/Library/Application Support/TWiN/Roshi-MCP/certs/`
  - Linux:   `${XDG_DATA_HOME:-~/.local/share}/TWiN/Roshi-MCP/certs/`
Overridable via `ROSHI_CERTS_HOME` or `TWIN_ROSHI_HOME`.

Coordinates non-destructively with the shared Roshi Local Root CA managed by
`roshi-server-manager-mcp` (`~/.roshi-server-manager-mcp/certs/`) so there is ALWAYS one
unified Root CA across the entire local ecosystem.
"""

from __future__ import annotations

import json
import os
import secrets
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CANONICAL_HOSTNAME, CANONICAL_URL, DEFAULT_DASHBOARD_PORT


def get_twin_roshi_root() -> Path:
    env_override = (os.environ.get("TWIN_ROSHI_HOME") or "").strip()
    if env_override:
        return Path(env_override).expanduser()
    if sys.platform == "win32":
        local_app = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(local_app) / "TWiN" / "Roshi-MCP"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "TWiN" / "Roshi-MCP"
    xdg = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(xdg) / "TWiN" / "Roshi-MCP"


def get_certs_home() -> Path:
    svc_override = (os.environ.get("ROSHI_CERTS_HOME") or "").strip()
    if svc_override:
        return Path(svc_override).expanduser()
    return get_twin_roshi_root() / "certs"


def get_shared_ca_certs_dir() -> Path:
    """Return the shared Roshi Local Root CA directory (Server Manager's canonical certs folder)."""
    env_dir = (os.environ.get("ROSHI_SHARED_CERTS_DIR") or "").strip()
    if env_dir:
        return Path(env_dir).expanduser()
    sm_state = (os.environ.get("ROSHI_SERVER_MANAGER_STATE_DIR") or "").strip()
    if sm_state:
        return Path(sm_state).expanduser() / "certs"
    return Path.home() / ".roshi-server-manager-mcp" / "certs"


def ensure_private_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    if sys.platform != "win32":
        try:
            os.chmod(path, 0o700)
        except OSError:
            pass
    return path


def _restrict_file(path: Path) -> None:
    if sys.platform != "win32":
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass


@dataclass
class CertManagerConfig:
    home_dir: Path = field(default_factory=get_certs_home)
    shared_certs_dir: Path = field(default_factory=get_shared_ca_certs_dir)
    server_manager_url: str = "https://roshi.servers.local"
    hosting_mode: str = "local_only"  # local_only | intranet
    daemon_host: str = "127.0.0.1"
    daemon_port: int = DEFAULT_DASHBOARD_PORT
    require_auth: bool = False
    daemon_token: str = ""
    canonical_hostname: str = CANONICAL_HOSTNAME
    canonical_url: str = CANONICAL_URL

    @property
    def state_dir(self) -> Path:
        return self.home_dir / "state"

    @property
    def vault_dir(self) -> Path:
        return self.home_dir / "vault"

    @property
    def exports_dir(self) -> Path:
        return self.home_dir / "exports"

    @property
    def logs_dir(self) -> Path:
        return self.home_dir / "logs"

    @property
    def db_path(self) -> Path:
        return self.vault_dir / "certs.db"

    @property
    def hosting_path(self) -> Path:
        return self.state_dir / "hosting.json"

    @property
    def daemon_pid_path(self) -> Path:
        return self.state_dir / "daemon.pid"

    @property
    def daemon_port_path(self) -> Path:
        return self.state_dir / "daemon.port"

    @property
    def dashboard_url(self) -> str:
        return f"https://{self.canonical_hostname}/"

    def ensure_dirs(self) -> None:
        ensure_private_dir(self.home_dir)
        ensure_private_dir(self.state_dir)
        ensure_private_dir(self.vault_dir)
        ensure_private_dir(self.exports_dir)
        ensure_private_dir(self.logs_dir)
        self.shared_certs_dir.mkdir(parents=True, exist_ok=True)

    def to_safe_dict(self) -> dict[str, Any]:
        return {
            "home_dir": str(self.home_dir),
            "shared_certs_dir": str(self.shared_certs_dir),
            "server_manager_url": self.server_manager_url,
            "hosting_mode": self.hosting_mode,
            "daemon_host": self.daemon_host,
            "daemon_port": self.daemon_port,
            "require_auth": self.require_auth,
            "token_configured": bool(self.daemon_token),
            "token_preview": (self.daemon_token[:4] + "••••" + self.daemon_token[-4:])
            if len(self.daemon_token) >= 12
            else ("••••" if self.daemon_token else ""),
            "canonical_hostname": self.canonical_hostname,
            "dashboard_url": self.dashboard_url,
        }


def load_config() -> CertManagerConfig:
    cfg = CertManagerConfig()
    cfg.ensure_dirs()
    if cfg.hosting_path.is_file():
        try:
            data = json.loads(cfg.hosting_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                mode = str(data.get("hosting_mode") or "local_only").strip().lower()
                cfg.hosting_mode = "intranet" if mode == "intranet" else "local_only"
                cfg.daemon_host = "0.0.0.0" if cfg.hosting_mode == "intranet" else "127.0.0.1"
                if data.get("daemon_port"):
                    cfg.daemon_port = int(data["daemon_port"])
                cfg.require_auth = bool(data.get("require_auth", cfg.hosting_mode == "intranet"))
                cfg.daemon_token = str(data.get("daemon_token") or "")
        except Exception:
            pass
    env_sm = (os.environ.get("ROSHI_SERVER_MANAGER_URL") or "").strip().rstrip("/")
    if env_sm:
        cfg.server_manager_url = env_sm
    return cfg


def ensure_daemon_token(cfg: CertManagerConfig, *, rotate: bool = False) -> str:
    if rotate or not cfg.daemon_token:
        cfg.daemon_token = secrets.token_urlsafe(32)
    save_hosting_settings(cfg)
    return cfg.daemon_token


def save_hosting_settings(
    cfg: CertManagerConfig,
    *,
    hosting_mode: str | None = None,
    daemon_host: str | None = None,
    daemon_port: int | None = None,
    require_auth: bool | None = None,
    daemon_token: str | None = None,
) -> dict[str, Any]:
    cfg.ensure_dirs()
    if hosting_mode is not None:
        cfg.hosting_mode = "intranet" if hosting_mode == "intranet" else "local_only"
    if daemon_host is not None:
        cfg.daemon_host = daemon_host
    if daemon_port is not None:
        cfg.daemon_port = int(daemon_port)
    if require_auth is not None:
        cfg.require_auth = bool(require_auth)
    if daemon_token is not None:
        cfg.daemon_token = daemon_token

    payload = {
        "hosting_mode": cfg.hosting_mode,
        "daemon_host": cfg.daemon_host,
        "daemon_port": cfg.daemon_port,
        "require_auth": cfg.require_auth,
        "daemon_token": cfg.daemon_token,
    }
    tmp = cfg.hosting_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    _restrict_file(tmp)
    os.replace(str(tmp), str(cfg.hosting_path))
    _restrict_file(cfg.hosting_path)
    return cfg.to_safe_dict()
