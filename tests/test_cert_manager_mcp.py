"""Tests for Roshi's Certificate Manager MCP engine, vault, HTTP daemon, and coverage matrix."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

import httpx

from cert_manager_mcp.config import CertManagerConfig
from cert_manager_mcp.daemon import build_cert_http_server
from cert_manager_mcp.engine import (
    CertAuditVault,
    CertManagerEngine,
    build_single_label_mdns,
    discover_installed_plugins,
    normalize_domain,
)


def _make_cfg(tmp_path: Path) -> CertManagerConfig:
    cfg = CertManagerConfig(
        home_dir=tmp_path / "certs_home",
        shared_certs_dir=tmp_path / "shared_certs",
        server_manager_url="http://127.0.0.1:1",  # offline by default in unit tests unless mocked
        daemon_port=0,
    )
    cfg.ensure_dirs()
    return cfg


def test_normalize_domain_and_single_label_mdns() -> None:
    assert normalize_domain("https://MyApp.Local:8443/foo") == "myapp.local"
    assert normalize_domain("not a domain!") == ""
    mdns = build_single_label_mdns("roshi.certs.local")
    assert mdns.endswith("-roshi-certs.local") or mdns == "roshi-certs.local"
    assert mdns.count(".") == 1


def test_audit_vault_and_plugin_discovery(tmp_path: Path) -> None:
    vault = CertAuditVault(tmp_path / "certs.db")
    vault.log_event("cert_sync_reloaded", "Reloaded 120 SANs", payload={"count": 120})
    evs = vault.list_events(limit=10)
    assert len(evs) == 1
    assert evs[0]["event_type"] == "cert_sync_reloaded"
    assert evs[0]["payload"]["count"] == 120

    plug = tmp_path / "plugins" / "roshi-sample-mcp"
    plug.mkdir(parents=True)
    (plug / "plugin.json").write_text(
        json.dumps(
            {
                "name": "roshi-sample-mcp",
                "displayName": "Roshi's Sample MCP",
                "version": "0.1.0",
                "daemon": {"port": 8855, "hostname": "roshi.sample.local"},
            }
        ),
        encoding="utf-8",
    )
    found = discover_installed_plugins(tmp_path / "plugins")
    assert len(found) == 1
    assert found[0]["hostname"] == "roshi.sample.local"
    assert found[0]["port"] == 8855


def test_coverage_matrix_and_http_daemon_with_mocked_server_manager(tmp_path: Path, monkeypatch: Any) -> None:
    cfg = _make_cfg(tmp_path)
    eng = CertManagerEngine(cfg)

    def _fake_sm(method: str, path: str, *, payload: dict[str, Any] | None = None, timeout: float = 8.0) -> tuple[bool, dict[str, Any]]:
        if path == "/api/v1/certs/status":
            return (
                True,
                {
                    "trusted": True,
                    "port_443_active": True,
                    "ca_common_name": "Roshi Local Ecosystem Root CA",
                    "ca": {"is_valid": True, "days_remaining": 3640, "fingerprint_sha256": "AA:BB:CC"},
                    "leaf": {
                        "is_valid": True,
                        "days_remaining": 395,
                        "serial_hex": "deadbeef",
                        "dns_sans": ["roshi.servers.local", "roshi.certs.local", build_single_label_mdns("roshi.certs.local")],
                        "ip_sans": ["127.0.0.1", "10.0.0.5"],
                    },
                    "live": {"live_hot_reload_enabled": True, "live_matches_disk": True, "reload_count": 2},
                    "custom_domains": ["studio.home.local"],
                    "issued_service_certs": [],
                    "san_audit": {
                        "in_sync": True,
                        "active_dns_count": 3,
                        "desired_dns_count": 3,
                        "active_ip_count": 2,
                        "missing_dns_sans": [],
                        "missing_ip_sans": [],
                    },
                },
            )
        if path == "/api/v1/hostnames":
            return (
                True,
                {
                    "synced": True,
                    "mdns_active": True,
                    "missing_hostnames": [],
                    "routes": [
                        {"server_id": "roshi-server-manager-mcp", "name": "Roshi's Server Manager", "hostname": "roshi.servers.local", "port": 8790, "expected_exposure": "local_only", "builtin": True},
                        {"server_id": "roshi-cert-manager-mcp", "name": "Roshi's Certificate Manager", "hostname": "roshi.certs.local", "port": 8804, "expected_exposure": "local_only"},
                    ],
                },
            )
        if path == "/api/v1/certs/trust-audit":
            return (True, {"stores": {"os_root": {"trusted": True}}, "env_snippets": {"powershell": ""}})
        if path == "/api/v1/servers":
            return (True, {"servers": []})
        if path == "/api/v1/certs/reconcile":
            return (True, {"status": "regenerated", "hot_reloaded": True, "dns_sans": ["roshi.certs.local"], "mdns_announced_packets": 2})
        return (True, {"status": "ok"})

    monkeypatch.setattr(eng, "_sm_request", _fake_sm)

    doc = eng.doctor()
    assert doc["status"] == "healthy"
    assert doc["live_hot_reload_enabled"] is True

    srv, port = build_cert_http_server(eng, host="127.0.0.1", port=0)
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
    t.start()
    try:
        with httpx.Client(timeout=5.0, trust_env=False) as client:
            assert client.get(f"http://127.0.0.1:{port}/api/v1/health").status_code == 200
            html = client.get(f"http://127.0.0.1:{port}/").text
            assert "Roshi's Certificate Manager" in html
            assert "mokugyo.png" in html

            st = client.get(f"http://127.0.0.1:{port}/api/v1/state").json()
            assert st["server_manager_connected"] is True
            assert any(r["hostname"] == "roshi.certs.local" and r["in_cert_canonical"] for r in st["coverage_matrix"])

            sync_r = client.post(f"http://127.0.0.1:{port}/api/v1/sync", json={"force": False}).json()
            assert sync_r["hot_reloaded"] is True
    finally:
        srv.shutdown()
        srv.server_close()
        t.join(timeout=2)
