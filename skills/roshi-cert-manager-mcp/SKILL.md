---
name: roshi-cert-manager-mcp
description: 100% local Root CA, live Port-443 SNI hot-reload, mDNS & MCP SAN auto-sync, multi-store trust auditing, custom local domains, standalone PEM/PFX certificate issuance, and encrypted multi-machine CA sync (`https://roshi.certs.local/`). Use when checking local HTTPS certificate health/expiry, syncing new MCPs or mDNS hostnames without restarting Server Manager, adding custom `.local` domains, issuing local service certs, or onboarding phones/LAN devices to trust Roshi HTTPS.
---

# Roshi's Certificate Manager MCP

100% local, cross-platform (Windows, macOS, Linux) Certificate Authority & TLS lifecycle studio for the Roshi / TWiN local ecosystem (`https://roshi.certs.local/`).

## 1. Diagnostics & Inspection
- Call `cert_manager_doctor()` to check Root CA validity & OS trust, Port-443 live SNI hot-reload match, leaf expiry countdown, SAN drift, mDNS UDP 5353 status, and OS hosts sync.
- Call `inspect_certificates()` for parsed X.509 CA + leaf details, live-vs-disk serial verification, and the full MCP & mDNS SAN Coverage Matrix.

## 2. Zero-Restart SAN Sync, mDNS & Auto-Discovery
- Call `sync_and_reload_certs(reason="...", force=False, announce_mdns=True)` to discover all installed Roshi plugins, registered servers, custom domains, and active LAN IPv4 addresses, update the multi-SAN leaf cert if needed, hot-reload Server Manager's live Port-443 `SSLContext` with zero downtime, and broadcast RFC 6762 mDNS announcements.
- Call `sync_mdns_and_hosts(action="status"|"announce_mdns"|"sync_hosts", dry_run=True)` to broadcast mDNS A-records or sync canonical `roshi.*.local` entries into the OS hosts file.

## 3. Custom Local Domains & Standalone Service Certs
- Call `manage_custom_domains(action="list"|"add"|"remove", domain="myapp.local")` to add/remove custom local domains (immediately included in Port-443 SANs & mDNS).
- Call `issue_service_cert(common_name, dns_sans=..., ip_sans=..., validity_days=397, export_pfx=False, dry_run=True)` to mint standalone PEM (`*.crt`, `*-fullchain.pem`, `*.key`) and optional PKCS#12 (`*.pfx`) certificates signed by the Roshi Local Root CA for Docker, Nginx, Vite, Postgres, or other local services.

## 4. Trust Stores, Mobile LAN Onboarding & Multi-Machine CA Sync
- Call `audit_and_install_trust(action="audit"|"install_os_ca", dry_run=True)` to audit OS Root, Node.js (`NODE_EXTRA_CA_CERTS`), Python (`SSL_CERT_FILE`), Git, and Firefox trust or install the OS Root CA.
- Call `manage_ca_lifecycle(action="status"|"rotate_leaf"|"rotate_ca"|"export_sync_bundle"|"import_sync_bundle", passphrase=..., bundle_path=..., dry_run=True, confirm=False)` to rotate certs or share one Root CA across multiple LAN machines using an AES-256-GCM + PBKDF2 encrypted `.roshica` bundle.

## 5. Studio Dashboard & Intranet Sharing
- Call `open_dashboard()` to open `https://roshi.certs.local/` in a chromeless desktop app window.
- Call `manage_hosting(action="status"|"start"|"stop"|"enable_intranet"|"disable_intranet"|"rotate_token")` to control local-only vs. authenticated LAN access.
