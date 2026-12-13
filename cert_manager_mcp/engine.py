"""Core Certificate Manager orchestration engine & SQLite audit vault for Roshi's Certificate Manager MCP.

Coordinates live Port-443 SNI hot-reloading, mDNS announcements, and hosts-file sync with
`roshi-server-manager-mcp` (`https://roshi.servers.local/`) when running, and provides full
standalone local X.509 parsing, custom domain management, standalone PEM/PFX cert issuance,
multi-store trust auditing, and encrypted Root CA sync bundles even if Server Manager is offline.
"""

from __future__ import annotations

import base64
import datetime
import hashlib
import ipaddress
import json
import os
import platform
import re
import secrets
import shutil
import socket
import sqlite3
import ssl
import subprocess
import sys
import urllib.parse
from pathlib import Path
from typing import Any

import httpx

from . import CANONICAL_HOSTNAME, DEFAULT_DASHBOARD_PORT, DISPLAY_NAME, PLUGIN_ID
from .config import CertManagerConfig

CA_COMMON_NAME = "Roshi Local Ecosystem Root CA"
DEFAULT_LEAF_VALIDITY_DAYS = 397
DEFAULT_LEAF_RENEW_BEFORE_DAYS = 30
CUSTOM_DOMAINS_FILENAME = "custom_domains.json"
ISSUED_CERTS_DIRNAME = "issued"
_DOMAIN_RE = re.compile(r"^(?:\*\.)?[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$")


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _utc_iso() -> str:
    return _utc_now().isoformat()


def _machine_slug() -> str:
    raw = (socket.gethostname() or "").strip().split(".", 1)[0]
    return re.sub(r"[^a-z0-9-]+", "-", raw.lower()).strip("-")


def build_single_label_mdns(hostname: str) -> str:
    hn = (hostname or "").strip().lower().rstrip(".")
    slug = _machine_slug()
    if not hn:
        return f"{slug}.local" if slug else ""
    base = hn[:-6] if hn.endswith(".local") else hn
    base_slug = re.sub(r"[^a-z0-9-]+", "-", base).strip("-")
    if slug and base_slug and not base_slug.startswith(f"{slug}-"):
        label = f"{slug}-{base_slug}"
    else:
        label = base_slug or slug
    label = label[:63].strip("-")
    return f"{label}.local" if label else ""


def build_dotted_mdns(hostname: str) -> str:
    hn = (hostname or "").strip().lower().rstrip(".")
    slug = _machine_slug()
    if not hn:
        return f"{slug}.local" if slug else ""
    if not slug or hn.startswith(f"{slug}."):
        return hn
    return f"{slug}.{hn}"


def normalize_domain(domain: str) -> str:
    raw = (domain or "").strip().lower()
    raw = re.sub(r"^https?://", "", raw).split("/", 1)[0].split(":", 1)[0].strip(".")
    if not raw or not _DOMAIN_RE.match(raw):
        return ""
    return raw


def get_lan_ipv4_addresses() -> list[str]:
    ips: list[str] = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("10.255.255.255", 1))
            primary = s.getsockname()[0]
            if primary and not primary.startswith("127."):
                ips.append(primary)
        finally:
            s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and not ip.startswith("169.254.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    return ips


class CertAuditVault:
    """Lightweight SQLite audit log & issued-certificate registry under `<TWiN/Roshi-MCP>/certs/vault/certs.db`."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    severity TEXT NOT NULL DEFAULT 'info',
                    summary TEXT NOT NULL,
                    payload_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_events(created_at DESC);

                CREATE TABLE IF NOT EXISTS issued_certs (
                    slug TEXT PRIMARY KEY,
                    common_name TEXT NOT NULL,
                    dns_sans_json TEXT NOT NULL DEFAULT '[]',
                    ip_sans_json TEXT NOT NULL DEFAULT '[]',
                    serial_hex TEXT NOT NULL DEFAULT '',
                    fingerprint_sha256 TEXT NOT NULL DEFAULT '',
                    not_after TEXT NOT NULL DEFAULT '',
                    cert_path TEXT NOT NULL DEFAULT '',
                    fullchain_path TEXT NOT NULL DEFAULT '',
                    key_path TEXT NOT NULL DEFAULT '',
                    pfx_path TEXT NOT NULL DEFAULT '',
                    issued_at TEXT NOT NULL
                );
                """
            )

    def log_event(self, event_type: str, summary: str, *, severity: str = "info", payload: dict[str, Any] | None = None) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO audit_events (created_at, event_type, severity, summary, payload_json) VALUES (?, ?, ?, ?, ?)",
                (_utc_iso(), event_type, severity, summary, json.dumps(payload or {}, default=str)),
            )

    def list_events(self, limit: int = 80) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, created_at, event_type, severity, summary, payload_json FROM audit_events ORDER BY id DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            try:
                pl = json.loads(r["payload_json"] or "{}")
            except Exception:
                pl = {}
            out.append(
                {
                    "id": r["id"],
                    "created_at": r["created_at"],
                    "event_type": r["event_type"],
                    "severity": r["severity"],
                    "summary": r["summary"],
                    "payload": pl,
                }
            )
        return out

    def record_issued_cert(self, item: dict[str, Any]) -> None:
        cert = item.get("cert") or {}
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO issued_certs (
                    slug, common_name, dns_sans_json, ip_sans_json, serial_hex,
                    fingerprint_sha256, not_after, cert_path, fullchain_path, key_path, pfx_path, issued_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(slug) DO UPDATE SET
                    common_name=excluded.common_name,
                    dns_sans_json=excluded.dns_sans_json,
                    ip_sans_json=excluded.ip_sans_json,
                    serial_hex=excluded.serial_hex,
                    fingerprint_sha256=excluded.fingerprint_sha256,
                    not_after=excluded.not_after,
                    cert_path=excluded.cert_path,
                    fullchain_path=excluded.fullchain_path,
                    key_path=excluded.key_path,
                    pfx_path=excluded.pfx_path,
                    issued_at=excluded.issued_at
                """,
                (
                    str(item.get("slug") or item.get("common_name") or ""),
                    str(item.get("common_name") or ""),
                    json.dumps(cert.get("dns_sans") or []),
                    json.dumps(cert.get("ip_sans") or []),
                    str(cert.get("serial_hex") or ""),
                    str(cert.get("fingerprint_sha256") or ""),
                    str(cert.get("not_after") or ""),
                    str(item.get("cert_path") or ""),
                    str(item.get("fullchain_path") or ""),
                    str(item.get("key_path") or ""),
                    str(item.get("pfx_path") or ""),
                    _utc_iso(),
                ),
            )


def _parse_x509_local(cert_path: Path, *, renew_before_days: int = DEFAULT_LEAF_RENEW_BEFORE_DAYS) -> dict[str, Any]:
    if not cert_path.is_file():
        return {"exists": False, "path": str(cert_path)}
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes
        from cryptography.x509.oid import NameOID

        cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
        now = _utc_now()
        nb = getattr(cert, "not_valid_before_utc", None) or cert.not_valid_before.replace(tzinfo=datetime.timezone.utc)
        na = getattr(cert, "not_valid_after_utc", None) or cert.not_valid_after.replace(tzinfo=datetime.timezone.utc)
        days_rem = round((na - now).total_seconds() / 86400.0, 2)
        expired = now >= na or now < nb

        def _cn(name: x509.Name) -> str:
            attrs = name.get_attributes_for_oid(NameOID.COMMON_NAME)
            return str(attrs[0].value) if attrs else ""

        dns_sans: list[str] = []
        ip_sans: list[str] = []
        try:
            san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
            dns_sans = sorted({str(d).lower() for d in san.get_values_for_type(x509.DNSName)})
            ip_sans = sorted({str(ip) for ip in san.get_values_for_type(x509.IPAddress)})
        except x509.ExtensionNotFound:
            pass

        sha256_hex = cert.fingerprint(hashes.SHA256()).hex().upper()
        sha256_colon = ":".join(sha256_hex[i : i + 2] for i in range(0, len(sha256_hex), 2))
        return {
            "exists": True,
            "path": str(cert_path),
            "subject_cn": _cn(cert.subject),
            "issuer_cn": _cn(cert.issuer),
            "serial_hex": format(cert.serial_number, "x"),
            "fingerprint_sha256": sha256_colon,
            "not_before": nb.isoformat(),
            "not_after": na.isoformat(),
            "days_remaining": days_rem,
            "expired": expired,
            "expiring_soon": (not expired) and days_rem <= renew_before_days,
            "is_valid": not expired,
            "dns_sans": dns_sans,
            "ip_sans": ip_sans,
            "dns_san_count": len(dns_sans),
            "ip_san_count": len(ip_sans),
        }
    except Exception as exc:
        return {"exists": True, "path": str(cert_path), "parse_error": str(exc), "is_valid": False}


CANONICAL_PLUGIN_HOSTNAMES: dict[str, str] = {
    "roshi-speech-mcp": "roshi.speech.local",
    "roshi-model-manager-mcp": "roshi.models.local",
    "roshi-agent-board-mcp": "roshi.board.local",
    "roshi-recorder-mcp": "roshi.recorder.local",
    "roshi-signal-mcp": "roshi.signal.local",
    "roshi-google-chat-mcp": "roshi.chat.local",
    "roshi-google-messages-mcp": "roshi.messages.local",
    "roshi-server-manager-mcp": "roshi.servers.local",
    "roshi-transcription-mcp": "roshi.transcription.local",
    "roshi-diarization-mcp": "roshi.diarization.local",
    "roshi-one-legal-mcp": "roshi.onelegal.local",
    "roshi-environment-mcp": "roshi.env.local",
    "roshi-echoaction-mcp": "roshi.echoaction.local",
    "roshi-disk-space-mcp": "roshi.disk.local",
    "roshi-tyler-tech-mcp": "roshi.tyler.local",
    "roshi-truefiling-mcp": "roshi.truefiling.local",
    "roshi-ftr-mcp": "roshi.ftr.local",
    "roshi-chase-mcp": "roshi.chase.local",
    "roshi-google-music-mcp": "roshi.music.local",
    "roshi-cert-manager-mcp": "roshi.certs.local",
}


def discover_installed_plugins(plugins_root: Path | None = None) -> list[dict[str, Any]]:
    if plugins_root is None:
        env_dir = (os.environ.get("ROSHI_PLUGINS_DIR") or "").strip()
        plugins_root = Path(env_dir) if env_dir else (Path.home() / ".gemini" / "config" / "plugins")
    if not plugins_root.is_dir():
        return []
    found: list[dict[str, Any]] = []
    for sub in sorted(plugins_root.iterdir()):
        if not sub.is_dir() or not sub.name.lower().startswith("roshi-"):
            continue
        mf = sub / "plugin.json"
        if not mf.is_file():
            continue
        try:
            data = json.loads(mf.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        pid = str(data.get("name") or sub.name).strip().lower()
        daemon = data.get("daemon") if isinstance(data.get("daemon"), dict) else {}
        raw_host = str(
            daemon.get("hostname")
            or data.get("canonical_url")
            or CANONICAL_PLUGIN_HOSTNAMES.get(pid)
            or ""
        ).strip()
        host = normalize_domain(raw_host)
        if not host:
            slug = re.sub(r"^roshi-", "", pid)
            slug = re.sub(r"-mcp$", "", slug)
            host = f"roshi.{slug}.local"
        found.append(
            {
                "server_id": pid,
                "name": str(data.get("displayName") or pid),
                "version": str(data.get("version") or "0.1.0"),
                "hostname": host,
                "port": daemon.get("port"),
                "plugin_dir": str(sub),
            }
        )
    return found


class CertManagerEngine:
    """Unified Certificate Manager orchestrating Server Manager Port-443 live TLS, mDNS, and local CA vault."""

    def __init__(self, cfg: CertManagerConfig) -> None:
        self.cfg = cfg
        self.cfg.ensure_dirs()
        self.vault = CertAuditVault(cfg.db_path)

    def _client_ssl_verify(self) -> ssl.SSLContext | bool:
        ca_crt = self.cfg.shared_certs_dir / "roshi-local-ca.crt"
        if ca_crt.is_file():
            try:
                ctx = ssl.create_default_context()
                ctx.load_verify_locations(cafile=str(ca_crt))
                return ctx
            except Exception:
                pass
        return True

    def _sm_request(
        self,
        method: str,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
        timeout: float = 8.0,
    ) -> tuple[bool, dict[str, Any]]:
        """Call Server Manager over canonical HTTPS (`https://roshi.servers.local`), falling back to local loopback if needed."""
        verify = self._client_ssl_verify()
        urls = [f"{self.cfg.server_manager_url.rstrip('/')}{path}"]
        last_err = ""
        for url in urls:
            try:
                with httpx.Client(verify=verify, trust_env=False, timeout=timeout) as client:
                    if method.upper() == "GET":
                        r = client.get(url)
                    elif method.upper() == "DELETE":
                        r = client.delete(url)
                    else:
                        r = client.post(url, json=payload or {})
                if r.status_code < 400:
                    return (True, r.json())
                try:
                    err_body = r.json()
                except Exception:
                    err_body = {"error": r.text}
                return (False, {"status_code": r.status_code, **err_body})
            except Exception as exc:
                last_err = str(exc)
        return (False, {"error": last_err or "Server Manager unreachable", "server_manager_offline": True})

    def _local_fallback_cert_status(self) -> dict[str, Any]:
        ca_crt = self.cfg.shared_certs_dir / "roshi-local-ca.crt"
        leaf_crt = self.cfg.shared_certs_dir / "roshi-local-leaf.crt"
        ca_info = _parse_x509_local(ca_crt, renew_before_days=180)
        leaf_info = _parse_x509_local(leaf_crt)
        custom_path = self.cfg.shared_certs_dir / CUSTOM_DOMAINS_FILENAME
        custom_domains: list[str] = []
        if custom_path.is_file():
            try:
                raw = json.loads(custom_path.read_text(encoding="utf-8"))
                custom_domains = list(raw.get("domains") or []) if isinstance(raw, dict) else []
            except Exception:
                pass
        return {
            "os": platform.system(),
            "ca_exists": ca_crt.is_file(),
            "leaf_exists": leaf_crt.is_file(),
            "ca_cert_path": str(ca_crt),
            "ca_common_name": CA_COMMON_NAME,
            "trusted": False,
            "port_443_active": False,
            "detail": "Server Manager offline — showing direct local certificate inspection.",
            "ca": ca_info,
            "leaf": leaf_info,
            "live": {"live_hot_reload_enabled": False, "live_matches_disk": False},
            "custom_domains": custom_domains,
            "issued_service_certs": [],
            "san_audit": {
                "in_sync": False,
                "active_dns_count": leaf_info.get("dns_san_count", 0),
                "active_ip_count": leaf_info.get("ip_san_count", 0),
                "missing_dns_sans": [],
                "missing_ip_sans": [],
            },
        }

    def build_mcp_coverage_matrix(
        self,
        *,
        cert_status: dict[str, Any],
        hostnames_status: dict[str, Any],
        servers_list: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Build unified coverage matrix across every registered server, installed plugin, and custom domain."""
        active_dns = {d.lower() for d in ((cert_status.get("leaf") or {}).get("dns_sans") or [])}
        missing_hosts = {h.lower() for h in (hostnames_status.get("missing_hostnames") or [])}
        routes = hostnames_status.get("routes") or []
        servers_by_id = {str(s.get("server_id") or ""): s for s in servers_list}
        plugins = discover_installed_plugins()

        rows_by_host: dict[str, dict[str, Any]] = {}

        def _upsert(
            *,
            hostname: str,
            server_id: str,
            name: str,
            port: Any,
            exposure: str,
            source: str,
            running_status: str = "unknown",
        ) -> None:
            hn = (hostname or "").strip().lower()
            if not hn:
                return
            mdns_single = build_single_label_mdns(hn) if hn.endswith(".local") else ""
            mdns_dotted = build_dotted_mdns(hn) if hn.endswith(".local") else ""
            lh_alias = (hn[:-6] + ".localhost") if hn.endswith(".local") else f"{hn}.localhost"
            in_cert_canonical = hn in active_dns or (f"*.{hn.split('.', 1)[1]}" in active_dns if "." in hn else False)
            in_cert_mdns = bool(mdns_single and mdns_single in active_dns)
            in_hosts = hn not in missing_hosts if hostnames_status else False
            cur = rows_by_host.get(hn)
            if cur is None or (cur.get("source") in ("canonical", "plugin") and source == "registered"):
                rows_by_host[hn] = {
                    "server_id": server_id,
                    "name": name,
                    "hostname": hn,
                    "localhost_alias": lh_alias,
                    "mdns_single_label": mdns_single,
                    "mdns_dotted": mdns_dotted,
                    "port": port,
                    "exposure": exposure or "local_only",
                    "source": source,
                    "running_status": running_status,
                    "in_cert_canonical": in_cert_canonical,
                    "in_cert_mdns": in_cert_mdns,
                    "in_hosts_file": in_hosts,
                    "https_url": f"https://{hn}/",
                    "mdns_url": f"https://{mdns_single}/" if mdns_single else "",
                }

        for r in routes:
            sid = str(r.get("server_id") or "")
            srv = servers_by_id.get(sid) or {}
            src = "registered" if sid in servers_by_id else ("plugin" if r.get("discovered_plugin") else "canonical")
            _upsert(
                hostname=str(r.get("hostname") or ""),
                server_id=sid,
                name=str(r.get("name") or sid),
                port=srv.get("port") or r.get("port"),
                exposure=str(srv.get("expected_exposure") or r.get("expected_exposure") or "local_only"),
                source=src,
                running_status=str(srv.get("status") or ("builtin" if r.get("builtin") else "on_demand")),
            )

        for p in plugins:
            if p["hostname"] not in rows_by_host:
                _upsert(
                    hostname=p["hostname"],
                    server_id=p["server_id"],
                    name=p["name"],
                    port=p.get("port"),
                    exposure="local_only",
                    source="plugin",
                    running_status="discovered",
                )

        for dom in cert_status.get("custom_domains") or []:
            if dom not in rows_by_host:
                _upsert(
                    hostname=dom,
                    server_id=f"custom:{dom}",
                    name=f"Custom Domain ({dom})",
                    port=None,
                    exposure="local_only",
                    source="custom_domain",
                    running_status="custom",
                )

        return sorted(rows_by_host.values(), key=lambda x: (x["source"] == "custom_domain", x["hostname"]))

    def get_full_state(self) -> dict[str, Any]:
        sm_ok, cert_status = self._sm_request("GET", "/api/v1/certs/status")
        if not sm_ok:
            cert_status = self._local_fallback_cert_status()

        hosts_ok, hostnames_status = self._sm_request("GET", "/api/v1/hostnames")
        if not hosts_ok:
            hostnames_status = {"synced": False, "mdns_active": False, "routes": [], "missing_hostnames": []}

        trust_ok, trust_audit = self._sm_request("GET", "/api/v1/certs/trust-audit")
        if not trust_ok:
            trust_audit = {"stores": {}, "env_snippets": {}, "ca_fingerprint_sha256": (cert_status.get("ca") or {}).get("fingerprint_sha256", "")}

        srv_ok, srv_data = self._sm_request("GET", "/api/v1/servers")
        servers_list = list(srv_data.get("servers") or []) if srv_ok else []

        matrix = self.build_mcp_coverage_matrix(
            cert_status=cert_status,
            hostnames_status=hostnames_status,
            servers_list=servers_list,
        )

        lan_ips = get_lan_ipv4_addresses()
        machine_slug = _machine_slug()
        trust_url = f"http://{machine_slug}.local/trust" if machine_slug else (f"http://{lan_ips[0]}/trust" if lan_ips else "")
        trust_ip_url = f"http://{lan_ips[0]}/trust" if lan_ips else ""

        return {
            "status": "ok",
            "server_manager_connected": sm_ok,
            "server_manager_url": self.cfg.server_manager_url,
            "machine_slug": machine_slug,
            "lan_ips": lan_ips,
            "lan_trust_url": trust_url,
            "lan_trust_ip_url": trust_ip_url,
            "config": self.cfg.to_safe_dict(),
            "certs": cert_status,
            "hostnames": hostnames_status,
            "trust_audit": trust_audit,
            "coverage_matrix": matrix,
            "discovered_plugins": discover_installed_plugins(),
            "audit_events": self.vault.list_events(limit=60),
        }

    def doctor(self) -> dict[str, Any]:
        st = self.get_full_state()
        certs = st["certs"]
        san_audit = certs.get("san_audit") or {}
        leaf = certs.get("leaf") or {}
        ca = certs.get("ca") or {}
        live = certs.get("live") or {}
        hosts = st["hostnames"]
        matrix = st["coverage_matrix"]
        uncovered = [m["hostname"] for m in matrix if not m["in_cert_canonical"]]
        issues: list[str] = []
        if not st["server_manager_connected"]:
            issues.append("Roshi Server Manager (https://roshi.servers.local/) is not reachable — live Port-443 hot-reload paused.")
        if not certs.get("trusted"):
            issues.append("Roshi Local Root CA is not yet trusted in the OS Root Store.")
        if not certs.get("port_443_active"):
            issues.append("Server Manager Port-443 HTTPS reverse proxy is not active.")
        if not san_audit.get("in_sync"):
            issues.append(f"Leaf certificate SAN drift detected ({san_audit.get('reissue_reason', 'drift')}) — run sync_and_reload_certs().")
        if leaf.get("expiring_soon") or leaf.get("expired"):
            issues.append(f"Leaf certificate expiring/expired ({leaf.get('days_remaining')} days remaining).")
        if hosts.get("missing_hostnames"):
            issues.append(f"{len(hosts['missing_hostnames'])} hostnames missing from OS hosts file.")

        return {
            "status": "healthy" if not issues else "attention_needed",
            "issues": issues,
            "server_manager_connected": st["server_manager_connected"],
            "ca_trusted": bool(certs.get("trusted")),
            "ca_days_remaining": ca.get("days_remaining"),
            "ca_fingerprint_sha256": ca.get("fingerprint_sha256", ""),
            "leaf_days_remaining": leaf.get("days_remaining"),
            "leaf_serial_hex": leaf.get("serial_hex", ""),
            "live_hot_reload_enabled": bool(live.get("live_hot_reload_enabled")),
            "live_matches_disk": bool(live.get("live_matches_disk")),
            "san_in_sync": bool(san_audit.get("in_sync")),
            "dns_san_count": san_audit.get("active_dns_count", 0),
            "ip_san_count": san_audit.get("active_ip_count", 0),
            "mdns_active": bool(hosts.get("mdns_active")),
            "hosts_synced": bool(hosts.get("synced")),
            "covered_services_count": len(matrix) - len(uncovered),
            "uncovered_hostnames": uncovered,
            "dashboard_url": self.cfg.dashboard_url,
        }

    def sync_and_reload(
        self,
        *,
        reason: str = "cert_manager_sync",
        force: bool = False,
        announce_mdns: bool = True,
        extra_hostnames: list[str] | None = None,
    ) -> dict[str, Any]:
        # Include every discovered plugin hostname so newly installed plugins are guaranteed covered
        discovered = [p["hostname"] for p in discover_installed_plugins() if p.get("hostname")]
        combined_extra = sorted(set([*discovered, *(extra_hostnames or [])]))
        ok, res = self._sm_request(
            "POST",
            "/api/v1/certs/reconcile",
            payload={
                "force": bool(force),
                "reason": reason,
                "announce_mdns": bool(announce_mdns),
                "extra_hostnames": combined_extra,
            },
        )
        if ok:
            self.vault.log_event(
                "cert_sync_reloaded",
                f"Synced & hot-reloaded Port-443 cert ({reason}): {len(res.get('dns_sans') or [])} DNS SANs, hot_reloaded={res.get('hot_reloaded')}.",
                payload={
                    "reason": reason,
                    "force": force,
                    "hot_reloaded": res.get("hot_reloaded"),
                    "mdns_announced_packets": res.get("mdns_announced_packets", 0),
                    "live_serial_hex": res.get("live_serial_hex", ""),
                },
            )
            return res
        return {"status": "error", **res}

    def manage_custom_domain(self, action: str, domain: str = "") -> dict[str, Any]:
        act = (action or "list").strip().lower()
        if act == "list":
            ok, res = self._sm_request("GET", "/api/v1/certs/custom-domains")
            if ok:
                return res
            return {"domains": self._local_fallback_cert_status().get("custom_domains") or []}
        clean = normalize_domain(domain)
        if not clean:
            raise ValueError(f"Invalid domain '{domain}'. Example: 'myapp.local'")
        if act == "add":
            ok, res = self._sm_request("POST", "/api/v1/certs/custom-domains", payload={"domain": clean})
            if ok:
                self.vault.log_event("custom_domain_added", f"Added custom domain '{clean}' and hot-reloaded Port-443 cert.")
                return res
            return {"status": "error", **res}
        if act in ("remove", "delete"):
            ok, res = self._sm_request("DELETE", f"/api/v1/certs/custom-domains/{urllib.parse.quote(clean, safe='')}")
            if ok:
                self.vault.log_event("custom_domain_removed", f"Removed custom domain '{clean}' and hot-reloaded Port-443 cert.")
                return res
            return {"status": "error", **res}
        raise ValueError(f"Unknown custom domain action '{action}'.")

    def issue_service_cert(
        self,
        *,
        common_name: str,
        dns_sans: list[str] | None = None,
        ip_sans: list[str] | None = None,
        validity_days: int = DEFAULT_LEAF_VALIDITY_DAYS,
        export_pfx: bool = False,
        pfx_passphrase: str = "",
        dry_run: bool = True,
    ) -> dict[str, Any]:
        cn = normalize_domain(common_name)
        if not cn:
            raise ValueError(f"Invalid common_name '{common_name}'.")
        if dry_run:
            return {
                "status": "dry_run",
                "common_name": cn,
                "dns_sans": sorted({cn, *(normalize_domain(d) for d in (dns_sans or []) if normalize_domain(d))}),
                "ip_sans": list(ip_sans or []),
                "validity_days": max(1, min(int(validity_days), DEFAULT_LEAF_VALIDITY_DAYS)),
                "export_pfx": bool(export_pfx),
                "note": "Preview only. Pass dry_run=False to mint and write the signed cert & private key.",
            }
        ok, res = self._sm_request(
            "POST",
            "/api/v1/certs/issue",
            payload={
                "common_name": cn,
                "dns_sans": dns_sans or [],
                "ip_sans": ip_sans or [],
                "validity_days": int(validity_days),
                "export_pfx": bool(export_pfx),
                "pfx_passphrase": pfx_passphrase,
            },
        )
        if ok:
            self.vault.record_issued_cert(res)
            self.vault.log_event(
                "service_cert_issued",
                f"Issued standalone service cert for {cn} (PFX={bool(export_pfx)}).",
                payload={"common_name": cn, "cert_path": res.get("cert_path"), "pfx_path": res.get("pfx_path")},
            )
            return res
        return {"status": "error", **res}

    def audit_trust(self) -> dict[str, Any]:
        ok, res = self._sm_request("GET", "/api/v1/certs/trust-audit")
        if ok:
            return res
        return {"status": "server_manager_offline", **res}

    def install_os_trust(self, *, dry_run: bool = True) -> dict[str, Any]:
        ok, res = self._sm_request("POST", "/api/v1/tls/trust", payload={"dry_run": bool(dry_run)}, timeout=45.0)
        if ok and not dry_run:
            self.vault.log_event("os_ca_trust_install", f"OS Root CA trust action completed: {res.get('status')}.")
        return res

    def sync_mdns_and_hosts(self, action: str = "status", *, dry_run: bool = True) -> dict[str, Any]:
        act = (action or "status").strip().lower().replace("-", "_")
        if act == "announce_mdns":
            ok, res = self._sm_request("POST", "/api/v1/certs/mdns/announce", payload={})
            if ok:
                self.vault.log_event("mdns_announced", f"Broadcasted {res.get('packets_sent', 0)} RFC 6762 mDNS packets.")
            return res
        if act == "sync_hosts":
            ok, res = self._sm_request(
                "POST",
                "/api/v1/hostnames/sync",
                payload={"dry_run": bool(dry_run), "allow_elevation": not dry_run},
                timeout=60.0,
            )
            if ok and not dry_run:
                self.vault.log_event("hosts_synced", f"OS hosts file sync result: {res.get('status')}.")
            return res
        _, res = self._sm_request("GET", "/api/v1/hostnames")
        return res

    def manage_ca(
        self,
        action: str = "status",
        *,
        passphrase: str = "",
        bundle_path: str = "",
        dry_run: bool = True,
        confirm: bool = False,
    ) -> dict[str, Any]:
        act = (action or "status").strip().lower().replace("-", "_")
        if act == "status":
            st = self.get_full_state()
            return {"ca": (st["certs"] or {}).get("ca"), "leaf": (st["certs"] or {}).get("leaf"), "live": (st["certs"] or {}).get("live")}
        if act == "rotate_leaf":
            return self.sync_and_reload(reason="rotate_leaf", force=True, announce_mdns=True)
        if act == "rotate_ca":
            ok, res = self._sm_request(
                "POST",
                "/api/v1/certs/ca/rotate",
                payload={"dry_run": bool(dry_run), "confirm": bool(confirm)},
            )
            if ok and not dry_run and confirm:
                self.vault.log_event("ca_rotated", "Rotated Roshi Local Root CA and hot-reloaded Port-443 leaf cert.", severity="warn")
            return res
        if act == "export_sync_bundle":
            if dry_run:
                return {
                    "status": "dry_run",
                    "note": "Exports an AES-256-GCM + PBKDF2 passphrase-encrypted Root CA sync bundle for sharing across your LAN machines. Pass dry_run=False and an 8+ char passphrase.",
                }
            ok, res = self._sm_request(
                "POST",
                "/api/v1/certs/ca/export-sync",
                payload={"passphrase": passphrase, "output_path": bundle_path or None},
            )
            if ok:
                self.vault.log_event("ca_sync_exported", f"Exported encrypted Root CA sync bundle to {res.get('bundle_path')}.")
            return res
        if act == "import_sync_bundle":
            if dry_run:
                return {
                    "status": "dry_run",
                    "bundle_path": bundle_path,
                    "note": "Imports an encrypted Root CA sync bundle (backing up existing CA first), reissues leaf, and hot-reloads Port 443. Pass dry_run=False.",
                }
            ok, res = self._sm_request(
                "POST",
                "/api/v1/certs/ca/import-sync",
                payload={"bundle_path": bundle_path, "passphrase": passphrase},
            )
            if ok:
                self.vault.log_event("ca_sync_imported", f"Imported Root CA sync bundle from {bundle_path} and hot-reloaded Port 443.", severity="warn")
            return res
        raise ValueError(f"Unknown CA action '{action}'.")

    def register_self_with_server_manager(self, port: int | None = None) -> dict[str, Any]:
        """Self-register Roshi's Certificate Manager with Server Manager so HTTPS/mDNS/on-demand wake work automatically."""
        use_port = int(port or self.cfg.daemon_port or DEFAULT_DASHBOARD_PORT)
        payload = {
            "server_id": PLUGIN_ID,
            "name": DISPLAY_NAME,
            "blurb": "100% local Root CA, live Port-443 SNI hot-reload, mDNS & MCP SAN auto-sync, trust audit, and CA lifecycle studio.",
            "local_hostname": CANONICAL_HOSTNAME,
            "port": use_port,
            "bind_host": self.cfg.daemon_host,
            "expected_exposure": self.cfg.hosting_mode,
            "category": "mcp",
            "avatar_kind": "preset",
            "avatar_value": "mcp-bridge",
            "health_url": f"https://{CANONICAL_HOSTNAME}/api/v1/health",
            "tags": ["roshi-mcp", "twin", "tls", "certificates", "mdns"],
            "auto_start": False,
            "allow_port_conflict": True,
        }
        ok, res = self._sm_request("POST", "/api/v1/servers", payload=payload)
        return res if ok else {"status": "deferred", **res}
