"""FastMCP server for Roshi's Certificate Manager MCP."""

from __future__ import annotations

import json
from typing import Any

try:
    from mcp.server.mcpserver import MCPServer
except ImportError:  # pragma: no cover
    from mcp.server.fastmcp import FastMCP as MCPServer  # type: ignore[assignment]

from . import DISPLAY_NAME, PLUGIN_ID
from .config import ensure_daemon_token, load_config, save_hosting_settings
from .daemon import is_daemon_running, start_daemon_background, stop_daemon_background
from .desktop_app import open_dashboard_window
from .engine import CertManagerEngine
from .process_identity import apply_current_process_identity

mcp = MCPServer(
    PLUGIN_ID,
    instructions=(
        "Roshi's Certificate Manager MCP manages the shared Roshi Local Root CA, zero-restart live "
        "Port-443 SNI hot-reloading, mDNS & MCP SAN auto-sync, custom local domains, standalone "
        "PEM/PFX service certificate issuance, multi-store trust auditing, and encrypted multi-machine "
        "CA sync bundles. Always default to dry_run=True for destructive or key-writing actions "
        "(issue_service_cert, install_os_ca, rotate_ca, export/import CA sync bundles) unless the user "
        "explicitly authorized the action."
    ),
)


def _engine() -> CertManagerEngine:
    return CertManagerEngine(load_config())


def _fmt(data: Any) -> str:
    return json.dumps(data, indent=2, default=str)


@mcp.tool()
def cert_manager_doctor() -> str:
    """Run a full diagnostic across the Roshi Local Root CA, active Port-443 leaf cert, SAN drift, expiry, mDNS, hosts file, and Server Manager connectivity."""
    return _fmt(_engine().doctor())


@mcp.tool()
def inspect_certificates() -> str:
    """Inspect parsed X.509 CA & leaf metadata, expiry countdowns, live-vs-disk Port-443 sync status, and the full MCP/mDNS SAN coverage matrix."""
    return _fmt(_engine().get_full_state())


@mcp.tool()
def sync_and_reload_certs(
    reason: str = "mcp_sync",
    force: bool = False,
    announce_mdns: bool = True,
    extra_hostnames: list[str] | None = None,
) -> str:
    """Discover all installed Roshi plugins, registered servers, custom domains, and active LAN IPs; update the multi-SAN leaf cert if needed; trigger zero-restart Port-443 hot-reload; and broadcast mDNS announcements."""
    return _fmt(
        _engine().sync_and_reload(
            reason=reason,
            force=force,
            announce_mdns=announce_mdns,
            extra_hostnames=extra_hostnames,
        )
    )


@mcp.tool()
def manage_custom_domains(action: str = "list", domain: str = "") -> str:
    """List, add, or remove custom local domains (e.g. 'myapp.local') with instant SAN update, mDNS coverage, and zero-restart Port-443 hot-reload.

    Actions: list, add, remove.
    """
    return _fmt(_engine().manage_custom_domain(action=action, domain=domain))


@mcp.tool()
def issue_service_cert(
    common_name: str,
    dns_sans: list[str] | None = None,
    ip_sans: list[str] | None = None,
    validity_days: int = 397,
    export_pfx: bool = False,
    pfx_passphrase: str = "",
    dry_run: bool = True,
) -> str:
    """Mint a standalone PEM (+ fullchain + optional PKCS#12 .pfx) leaf certificate signed by the Roshi Local Root CA for external local services (Docker, Nginx, Vite, Postgres). Defaults to dry_run=True."""
    return _fmt(
        _engine().issue_service_cert(
            common_name=common_name,
            dns_sans=dns_sans,
            ip_sans=ip_sans,
            validity_days=validity_days,
            export_pfx=export_pfx,
            pfx_passphrase=pfx_passphrase,
            dry_run=dry_run,
        )
    )


@mcp.tool()
def audit_and_install_trust(action: str = "audit", dry_run: bool = True) -> str:
    """Audit Root CA trust across OS Root, Node.js, Python, Git, and Firefox, or install the Roshi Local Root CA into the OS trust store.

    Actions: audit, install_os_ca.
    """
    eng = _engine()
    act = (action or "audit").strip().lower().replace("-", "_")
    if act in ("install_os_ca", "install", "trust"):
        return _fmt(eng.install_os_trust(dry_run=dry_run))
    return _fmt(eng.audit_trust())


@mcp.tool()
def sync_mdns_and_hosts(action: str = "status", dry_run: bool = True) -> str:
    """Inspect hostname sync, broadcast unsolicited RFC 6762 mDNS announcements on LAN, or sync canonical `roshi.*.local` entries to the OS hosts file.

    Actions: status, announce_mdns, sync_hosts.
    """
    return _fmt(_engine().sync_mdns_and_hosts(action=action, dry_run=dry_run))


@mcp.tool()
def manage_ca_lifecycle(
    action: str = "status",
    passphrase: str = "",
    bundle_path: str = "",
    dry_run: bool = True,
    confirm: bool = False,
) -> str:
    """Manage Root CA and leaf lifecycle: inspect status, force leaf rotation, rotate Root CA (dry_run=True by default), or export/import passphrase-encrypted Root CA sync bundles for multi-machine LAN trust.

    Actions: status, rotate_leaf, rotate_ca, export_sync_bundle, import_sync_bundle.
    """
    return _fmt(
        _engine().manage_ca(
            action=action,
            passphrase=passphrase,
            bundle_path=bundle_path,
            dry_run=dry_run,
            confirm=confirm,
        )
    )


@mcp.tool()
def manage_hosting(action: str = "status", require_auth: bool = True) -> str:
    """Manage Roshi's Certificate Manager Studio dashboard daemon and Local-Only / Intranet (LAN) hosting.

    Actions: status, start, stop, enable_intranet, disable_intranet, rotate_token.
    """
    cfg = load_config()
    act = (action or "status").strip().lower().replace("-", "_")
    if act == "start":
        return _fmt(start_daemon_background(cfg))
    if act == "stop":
        return _fmt(stop_daemon_background(cfg))
    if act == "enable_intranet":
        if require_auth and not cfg.daemon_token:
            ensure_daemon_token(cfg, rotate=False)
        save_hosting_settings(cfg, hosting_mode="intranet", daemon_host="0.0.0.0", require_auth=require_auth)
        _engine().register_self_with_server_manager()
        return _fmt({"status": "ok", "config": cfg.to_safe_dict()})
    if act == "disable_intranet":
        save_hosting_settings(cfg, hosting_mode="local_only", daemon_host="127.0.0.1", require_auth=False)
        _engine().register_self_with_server_manager()
        return _fmt({"status": "ok", "config": cfg.to_safe_dict()})
    if act == "rotate_token":
        ensure_daemon_token(cfg, rotate=True)
        return _fmt({"status": "ok", "rotated": True, "config": cfg.to_safe_dict()})
    up, info = is_daemon_running(cfg)
    return _fmt({"running": up, "config": cfg.to_safe_dict(), **info})


@mcp.tool()
def open_dashboard(start_path: str = "/") -> str:
    """Start the Certificate Manager Studio daemon if needed and open `https://roshi.certs.local/` in a chromeless desktop app window."""
    cfg = load_config()
    return _fmt(
        open_dashboard_window(
            cfg,
            ensure_daemon_fn=lambda: start_daemon_background(cfg),
            url_path=start_path or "/",
        )
    )


def main() -> None:
    apply_current_process_identity(plugin_id=PLUGIN_ID, display_name=DISPLAY_NAME)
    mcp.run()


if __name__ == "__main__":
    main()
