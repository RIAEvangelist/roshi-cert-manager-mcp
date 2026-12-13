"""Standalone CLI (`roshi-certs`) for Roshi's Certificate Manager MCP."""

from __future__ import annotations

import argparse
import json

from .config import ensure_daemon_token, load_config, save_hosting_settings
from .daemon import is_daemon_running, run_daemon_forever, start_daemon_background, stop_daemon_background
from .desktop_app import open_dashboard_window
from .engine import CertManagerEngine


def main() -> int:
    parser = argparse.ArgumentParser(prog="roshi-certs", description="Roshi's Certificate Manager CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="Inspect CA, leaf expiry, SAN drift, Port-443 live sync, mDNS, and hosts")
    sub.add_parser("status", help="Show full certificate, SAN coverage matrix, and trust audit JSON")
    sub.add_parser("dashboard", help="Ensure daemon is running and open https://roshi.certs.local/")

    p_sync = sub.add_parser("sync", help="Reconcile all MCP/plugin/custom SANs, hot-reload Port 443, and announce mDNS")
    p_sync.add_argument("--force", action="store_true", help="Force reissue leaf cert even if already in sync")
    p_sync.add_argument("--no-mdns", action="store_true", help="Skip mDNS announcement burst")

    p_dom = sub.add_parser("domains", help="List, add, or remove custom local domains")
    p_dom.add_argument("action", choices=["list", "add", "remove"])
    p_dom.add_argument("domain", nargs="?", default="")

    p_issue = sub.add_parser("issue", help="Issue a standalone PEM/PFX certificate signed by Roshi Local Root CA")
    p_issue.add_argument("common_name", help="Primary hostname (e.g. vite.dev.local)")
    p_issue.add_argument("--san", action="append", default=[], help="Additional DNS SAN (repeatable)")
    p_issue.add_argument("--ip", action="append", default=[], help="Additional IP SAN (repeatable)")
    p_issue.add_argument("--days", type=int, default=397)
    p_issue.add_argument("--pfx", action="store_true", help="Also export PKCS#12 .pfx bundle")
    p_issue.add_argument("--passphrase", default="", help="Optional passphrase for .pfx")
    p_issue.add_argument("--dry-run", action="store_true")

    p_trust = sub.add_parser("trust", help="Audit trust stores or install Roshi Local Root CA into OS store")
    p_trust.add_argument("action", choices=["audit", "install"])
    p_trust.add_argument("--dry-run", action="store_true")

    p_mdns = sub.add_parser("mdns", help="Inspect hostname sync, announce mDNS, or sync OS hosts file")
    p_mdns.add_argument("action", choices=["status", "announce", "sync-hosts"])
    p_mdns.add_argument("--dry-run", action="store_true")

    p_ca = sub.add_parser("ca", help="Manage Root CA lifecycle & encrypted multi-machine sync bundles")
    p_ca.add_argument("action", choices=["status", "rotate-leaf", "rotate-ca", "export-sync", "import-sync"])
    p_ca.add_argument("--passphrase", default="")
    p_ca.add_argument("--bundle", default="")
    p_ca.add_argument("--confirm", action="store_true")
    p_ca.add_argument("--dry-run", action="store_true")

    p_host = sub.add_parser("hosting", help="Control the Certificate Manager Studio web daemon & LAN sharing")
    p_host.add_argument("action", choices=["status", "serve", "start", "stop", "enable-intranet", "disable-intranet", "rotate-token"])
    p_host.add_argument("--port", type=int, default=None)
    p_host.add_argument("--no-auth", action="store_true")

    args = parser.parse_args()
    cfg = load_config()
    eng = CertManagerEngine(cfg)

    if args.cmd == "doctor":
        print(json.dumps(eng.doctor(), indent=2, default=str))
        return 0
    if args.cmd == "status":
        print(json.dumps(eng.get_full_state(), indent=2, default=str))
        return 0
    if args.cmd == "dashboard":
        print(json.dumps(open_dashboard_window(cfg, ensure_daemon_fn=lambda: start_daemon_background(cfg)), indent=2, default=str))
        return 0
    if args.cmd == "sync":
        print(json.dumps(eng.sync_and_reload(reason="cli_sync", force=args.force, announce_mdns=not args.no_mdns), indent=2, default=str))
        return 0
    if args.cmd == "domains":
        print(json.dumps(eng.manage_custom_domain(args.action, args.domain), indent=2, default=str))
        return 0
    if args.cmd == "issue":
        print(
            json.dumps(
                eng.issue_service_cert(
                    common_name=args.common_name,
                    dns_sans=args.san,
                    ip_sans=args.ip,
                    validity_days=args.days,
                    export_pfx=args.pfx,
                    pfx_passphrase=args.passphrase,
                    dry_run=args.dry_run,
                ),
                indent=2,
                default=str,
            )
        )
        return 0
    if args.cmd == "trust":
        if args.action == "install":
            print(json.dumps(eng.install_os_trust(dry_run=args.dry_run), indent=2, default=str))
        else:
            print(json.dumps(eng.audit_trust(), indent=2, default=str))
        return 0
    if args.cmd == "mdns":
        act_map = {"status": "status", "announce": "announce_mdns", "sync-hosts": "sync_hosts"}
        print(json.dumps(eng.sync_mdns_and_hosts(act_map[args.action], dry_run=args.dry_run), indent=2, default=str))
        return 0
    if args.cmd == "ca":
        act_map = {
            "status": "status",
            "rotate-leaf": "rotate_leaf",
            "rotate-ca": "rotate_ca",
            "export-sync": "export_sync_bundle",
            "import-sync": "import_sync_bundle",
        }
        print(
            json.dumps(
                eng.manage_ca(
                    action=act_map[args.action],
                    passphrase=args.passphrase,
                    bundle_path=args.bundle,
                    dry_run=args.dry_run,
                    confirm=args.confirm,
                ),
                indent=2,
                default=str,
            )
        )
        return 0
    if args.cmd == "hosting":
        act = args.action
        if act == "serve":
            return run_daemon_forever(cfg, port=args.port)
        if act == "start":
            print(json.dumps(start_daemon_background(cfg, port=args.port), indent=2, default=str))
        elif act == "stop":
            print(json.dumps(stop_daemon_background(cfg), indent=2, default=str))
        elif act == "enable-intranet":
            if not args.no_auth and not cfg.daemon_token:
                ensure_daemon_token(cfg, rotate=False)
            save_hosting_settings(cfg, hosting_mode="intranet", daemon_host="0.0.0.0", require_auth=not args.no_auth)
            eng.register_self_with_server_manager(port=args.port)
            print(json.dumps({"status": "ok", "config": cfg.to_safe_dict()}, indent=2, default=str))
        elif act == "disable-intranet":
            save_hosting_settings(cfg, hosting_mode="local_only", daemon_host="127.0.0.1", require_auth=False)
            eng.register_self_with_server_manager(port=args.port)
            print(json.dumps({"status": "ok", "config": cfg.to_safe_dict()}, indent=2, default=str))
        elif act == "rotate-token":
            ensure_daemon_token(cfg, rotate=True)
            print(json.dumps({"status": "ok", "rotated": True, "config": cfg.to_safe_dict()}, indent=2, default=str))
        else:
            up, info = is_daemon_running(cfg)
            print(json.dumps({"running": up, "config": cfg.to_safe_dict(), **info}, indent=2, default=str))
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
