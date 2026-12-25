<!-- mcp-name: io.github.RIAEvangelist/roshi-cert-manager-mcp -->

<p align="center">
  <a href="https://riaevangelist.github.io/roshi-cert-manager-mcp/">
    <img src="assets/roshi-cert-manager-mcp-header.png" alt="Roshi's Certificate Manager MCP — 100% Local Root CA, Port-443 SNI Hot-Reload &amp; Multi-Store Trust Studio" width="100%" />
  </a>
</p>

<div align="center">

<h1>Roshi's Certificate Manager MCP</h1>
<p><strong>100% Local Root CA, Zero-Restart Port-443 SNI Hot-Reload, mDNS &amp; MCP SAN Auto-Sync, Multi-Store Trust Audit, and Encrypted Multi-Machine CA Sync.</strong></p>

<p>
  <a href="https://riaevangelist.github.io/roshi-cert-manager-mcp/">Documentation Site</a> &middot;
  <a href="https://riaevangelist.github.io/roshi-cert-manager-mcp/trust.html">Trust &amp; LAN Onboarding</a> &middot;
  <a href="https://riaevangelist.github.io/roshi-cert-manager-mcp/cli.html">CLI &amp; Issuance</a> &middot;
  <a href="https://github.com/RIAEvangelist/roshi-cert-manager-mcp">GitHub Repository</a>
</p>

<p>
  <img src="https://img.shields.io/badge/version-0.1.1-d4a853" alt="Version" />
  <img src="https://img.shields.io/badge/python-%3E%3D3.10-38bdf8" alt="Python >= 3.10" />
  <img src="https://img.shields.io/badge/MCP-stdio%20%2B%20CLI%20%2B%20Studio-0ea5e9" alt="MCP" />
  <img src="https://img.shields.io/badge/AI%20Hosts-Hermes%20%7C%20Antigravity%20%7C%20Claude%20%7C%20Codex%20%7C%20VS%20Code-d4a853" alt="AI Hosts" />
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-334155" alt="Platforms" />
  <img src="https://img.shields.io/badge/license-MIT-34d399" alt="MIT License" />
</p>

<p align="center">
  <strong>Available On:</strong>
  <a href="https://pypi.org/project/roshi-cert-manager-mcp/">PyPI</a> &middot;
  <a href="https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.RIAEvangelist/roshi-cert-manager-mcp">Official MCP Registry</a> &middot;
  <a href="https://glama.ai/mcp/servers/@RIAEvangelist/roshi-cert-manager-mcp"><strong>Glama Directory</strong></a>
</p>

<p align="center">
  <a href="https://glama.ai/mcp/servers/@RIAEvangelist/roshi-cert-manager-mcp">
    <img width="380" height="200" src="https://glama.ai/mcp/servers/@RIAEvangelist/roshi-cert-manager-mcp/badge" alt="Roshi's Certificate Manager MCP on Glama" />
  </a>
</p>

> **100% Local-First**: Runs entirely on your own machine, device, or private LAN — never a cloud SaaS. Your private Root CA keys, issued certificates, and audit vault stay strictly on hardware you control.

</div>

## What It Solves

- **Zero-Restart Port-443 Hot-Reload & Dynamic SNI**: Pairs with `roshi-server-manager-mcp`'s `DynamicSNIManager` so newly registered MCPs, discovered plugins (`plugin.json`), toggled Intranet services, custom local domains, and DHCP LAN IP changes update TLS SANs and hot-swap live on Port 443 without dropping connections or restarting daemons.
- **Full MCP & mDNS SAN Coverage Matrix**: Tracks canonical `roshi.<svc>.local`, `.localhost`, single-label LAN mDNS (`<machine>-roshi-<svc>.local`), and dotted mDNS coverage against the real X.509 certificate, OS hosts file, and UDP 5353 mDNS responder.
- **Multi-Store Trust Audit & Mobile LAN QR Onboarding**: Audits Windows/macOS/Linux Root stores, Node.js (`NODE_EXTRA_CA_CERTS`), Python (`SSL_CERT_FILE`), Git, and Firefox, and renders an offline QR code pointing phones/tablets at `/trust` for 1-tap `.mobileconfig` (iOS/macOS) and `.crt` (Android/Windows/Linux) trust.
- **Custom Domains & Standalone PEM/PFX Issuance**: Add custom `.local` domains to Port 443 in one click, or mint standalone `.crt` / `fullchain.pem` / `.key` / `.pfx` certificates signed by the Roshi Local Root CA for Docker, Nginx, Vite, or Postgres.
- **Encrypted Multi-Machine Root CA Sync**: Export and import AES-256-GCM + PBKDF2-HMAC-SHA256 `.roshica` bundles so all machines on your LAN share one single trusted Root CA.

---

## Zero-Restart Port-443 TLS & Multi-Device Trust

<p align="center">
  <img src="assets/roshi-tls-vault-sanctuary.png" alt="Roshi in a lantern-lit shoji sanctuary levitating a crystalline Local Root CA keyhole-shield prism projecting golden-cyan HTTPS trust onto a laptop, tablet, and smartphone" width="100%" />
</p>

## Quick Start (Hermes, Antigravity, Codex, Claude Code, VS Code & CLI)

```bash
# Run standalone CLI diagnostics
python run_cli.py doctor
python run_cli.py sync
python run_cli.py dashboard

# Launch MCP stdio server (zero-config venv bootstrap)
python bootstrap_mcp.py
```

Canonical local dashboard URL: `https://roshi.certs.local/` (managed on-demand via `roshi-server-manager-mcp` at port `8804`).

---

## Accessibility & Internationalization (WAI-ARIA 1.2 + 10 Locales)

The documentation site and local status/intranet UI ([`site/app.js`](site/app.js), [`cert_manager_mcp/dashboard.py`](cert_manager_mcp/dashboard.py), [`cert_manager_mcp/lan_share.py`](cert_manager_mcp/lan_share.py)) provide accessible, localized interfaces:

- **WAI-ARIA 1.2 & Keyboard Ergonomics:** Semantic landmarks, skip-to-content navigation, accessible labels/status announcements, responsive mobile layouts, and keyboard focus management.
- **10 Languages with RTL Support (`Intl.Locale`):** Browser auto-detection and switcher support for `en`, `es`, `zh-Hans`, `hi`, `ar` (RTL `dir="rtl"`), `pt`, `fr`, `ja`, `ko`, `de`.

---

## The Wizard Nexus & Roshi Ecosystem

**Roshi's Certificate Manager MCP** (`v0.1.1`) is built by **RIAEvangelist (Roshi)** as part of **The Wizard Nexus (TWiN)** local-first HTTPS Root CA, SNI hot-reload, and security ecosystem:

- **The Wizard Nexus:** [https://thewizardnexus.com/](https://thewizardnexus.com/) | **Technology & Architecture:** [https://thewizardnexus.com/technology.html](https://thewizardnexus.com/technology.html)
- **Roshi MCP Environment & Storefront:** [https://roshi.thewizardnexus.com/](https://roshi.thewizardnexus.com/)
- **Companion TWiN Platforms:** **Redress** ([https://redress.thewizardnexus.com/](https://redress.thewizardnexus.com/)) | **Sentinel** ([https://sentinel.thewizardnexus.com/](https://sentinel.thewizardnexus.com/)) | **PreCrisis** ([https://precrisis.ai/](https://precrisis.ai/))
- **Documentation Site:** [https://riaevangelist.github.io/roshi-cert-manager-mcp/](https://riaevangelist.github.io/roshi-cert-manager-mcp/)

## License

MIT License. See [LICENSE](LICENSE). Commercial storefront and ecosystem information: [https://roshi.thewizardnexus.com/](https://roshi.thewizardnexus.com/).
