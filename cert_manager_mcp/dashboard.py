"""Roshi's Certificate Manager Studio — Dark-Gold Local HTTPS, mDNS & CA Lifecycle Dashboard.

Follows Roshi Ecosystem visual identity (#08101c midnight navy, #d4a853 metallic gold, #38bdf8 sky cyan),
Zen Mokugyo & Mallet loader for loading states, strict origin guard on PWA install UI, and offline QR
LAN sharing + /trust mobile device onboarding.
"""

from __future__ import annotations

from . import CANONICAL_HOSTNAME, DISPLAY_NAME, __version__


def render_dashboard_html() -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{DISPLAY_NAME} — Local HTTPS &amp; mDNS Studio</title>
<link rel="manifest" href="/manifest.webmanifest" />
<link rel="icon" type="image/png" href="/assets/logo.png" />
<style>
  :root {{
    --bg: #08101c;
    --bg-card: #0e1829;
    --bg-elev: #132138;
    --border: rgba(212, 168, 83, 0.24);
    --border-soft: rgba(148, 163, 184, 0.16);
    --text: #e6eef8;
    --muted: #93a4bc;
    --gold: #d4a853;
    --gold-bright: #f3d285;
    --cyan: #38bdf8;
    --ok: #34d399;
    --warn: #fbbf24;
    --err: #f87171;
    color-scheme: dark;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{ max-width: 100%; overflow-x: clip; }}
  body {{
    margin: 0; min-height: 100vh;
    background: radial-gradient(circle at 18% 0%, #122139 0%, #08101c 58%);
    color: var(--text);
    font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }}
  .sr-only {{
    position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px;
    overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0;
  }}
  .skip-link {{
    position: fixed; top: -120px; left: 16px; z-index: 120;
    background: #f3d285; color: #08101c; padding: 10px 14px; border-radius: 8px;
    font-weight: 800; font-size: 13px; border: 2px solid #ffffff; text-decoration: none;
  }}
  .skip-link:focus, .skip-link:focus-visible {{ top: 12px; outline: 2px solid var(--cyan); outline-offset: 2px; }}
  :focus-visible {{ outline: 2px solid var(--cyan); outline-offset: 2px; }}
  a {{ color: var(--cyan); text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
  header {{
    position: sticky; top: 0; z-index: 20;
    backdrop-filter: blur(12px);
    background: rgba(8, 16, 28, 0.88);
    border-bottom: 1px solid var(--border);
    padding: 12px 20px;
    display: flex; align-items: center; justify-content: space-between; gap: 14px; flex-wrap: wrap;
  }}
  .brand {{ display: flex; align-items: center; gap: 12px; }}
  .brand img {{ width: 38px; height: 38px; object-fit: contain; }}
  .brand h1 {{ margin: 0; font-size: 17px; letter-spacing: 0.2px; color: #f8fafc; }}
  .brand small {{ display: block; font-size: 11.5px; color: var(--muted); }}
  .hdr-actions {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
  .pill {{
    display: inline-flex; align-items: center; gap: 6px;
    padding: 4px 10px; border-radius: 999px; font-size: 11.5px; font-weight: 700;
    border: 1px solid var(--border-soft); background: rgba(19, 33, 56, 0.85); color: var(--text);
  }}
  .pill.ok {{ color: var(--ok); border-color: rgba(52, 211, 153, 0.35); background: rgba(52, 211, 153, 0.12); }}
  .pill.warn {{ color: var(--warn); border-color: rgba(251, 191, 36, 0.38); background: rgba(251, 191, 36, 0.12); }}
  .pill.err {{ color: var(--err); border-color: rgba(248, 113, 113, 0.38); background: rgba(248, 113, 113, 0.12); }}
  .pill.cyan {{ color: var(--cyan); border-color: rgba(56, 189, 248, 0.36); background: rgba(56, 189, 248, 0.12); }}
  button, .btn {{
    cursor: pointer; border-radius: 9px; padding: 8px 13px; font-size: 12.5px; font-weight: 600;
    border: 1px solid var(--border-soft); background: var(--bg-elev); color: var(--text);
    transition: transform 0.1s ease, border-color 0.15s ease, background 0.15s ease;
  }}
  button:hover, .btn:hover {{ border-color: var(--gold); text-decoration: none; }}
  button.gold, .btn.gold {{
    background: linear-gradient(135deg, #d4a853, #e8c67c); color: #08101c; border-color: transparent; font-weight: 700;
  }}
  button.cyan {{ background: rgba(56, 189, 248, 0.16); border-color: rgba(56, 189, 248, 0.45); color: #7dd3fc; }}
  button.danger {{ background: rgba(248, 113, 113, 0.14); border-color: rgba(248, 113, 113, 0.4); color: #fca5a5; }}
  button.sm {{ padding: 5px 10px; font-size: 11.5px; }}
  nav.tabs {{
    display: flex; gap: 6px; padding: 12px 20px 0; border-bottom: 1px solid var(--border-soft);
    overflow-x: auto;
  }}
  nav.tabs button {{
    background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 8px 8px 0 0;
    padding: 9px 14px; color: var(--muted); font-weight: 600; white-space: nowrap;
  }}
  nav.tabs button.active {{ color: var(--gold-bright); border-bottom-color: var(--gold); background: rgba(212, 168, 83, 0.08); }}
  main {{ max-width: 1320px; margin: 0 auto; padding: 18px 20px 44px; min-width: 0; }}
  @media (max-width: 720px) {{
    header {{ padding: 10px 12px; }}
    nav.tabs {{ padding: 10px 12px 0; }}
    main {{ padding: 14px 12px 36px; }}
    .grid, .form-row {{ grid-template-columns: minmax(0, 1fr); }}
    .card {{ padding: 14px; min-width: 0; max-inline-size: 100%; overflow-wrap: break-word; }}
    .kv {{ grid-template-columns: minmax(0, 1fr); }}
  }}
  .tab-panel {{ display: none; }}
  .tab-panel.active {{ display: block; }}
  .grid {{ display: grid; gap: 14px; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); }}
  .card {{
    background: linear-gradient(180deg, rgba(16, 28, 48, 0.94), rgba(11, 20, 35, 0.96));
    border: 1px solid var(--border-soft); border-radius: 14px; padding: 16px 18px;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.32);
  }}
  .card.gold-edge {{ border-color: var(--border); }}
  .card-head {{ display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 12px; flex-wrap: wrap; }}
  .card-head h2 {{ margin: 0; font-size: 14.5px; color: #f8fafc; }}
  .kv {{ display: grid; grid-template-columns: 135px 1fr; gap: 6px 10px; font-size: 12.5px; align-items: start; }}
  .kv .k {{ color: var(--muted); }}
  .kv .v {{ color: var(--text); word-break: break-word; }}
  .bar {{ height: 7px; border-radius: 999px; background: #0a1424; overflow: hidden; margin: 10px 0 4px; border: 1px solid rgba(255,255,255,0.06); }}
  .bar > span {{ display: block; height: 100%; background: linear-gradient(90deg, var(--gold), var(--cyan)); border-radius: 999px; }}
  .table-wrap {{ overflow-x: auto; border: 1px solid var(--border-soft); border-radius: 10px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
  th, td {{ text-align: left; padding: 9px 11px; border-bottom: 1px solid rgba(148, 163, 184, 0.1); }}
  th {{ background: rgba(8, 16, 28, 0.72); color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: 0.45px; }}
  tr:hover td {{ background: rgba(56, 189, 248, 0.04); }}
  input, select, textarea {{
    width: 100%; padding: 8px 10px; border-radius: 8px;
    border: 1px solid var(--border-soft); background: #08101c; color: var(--text); font-size: 13px;
  }}
  input:focus {{ outline: none; border-color: var(--gold); }}
  .form-row {{ display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); margin-bottom: 10px; }}
  label {{ display: block; font-size: 11.5px; color: var(--muted); margin-bottom: 4px; }}
  pre.code {{
    margin: 8px 0 0; padding: 10px 12px; border-radius: 9px; background: #060c16;
    border: 1px solid var(--border-soft); overflow-x: auto; font-size: 11.5px; color: #cbd5e1;
  }}
  .qr-box {{
    display: inline-flex; flex-direction: column; align-items: center; gap: 8px;
    padding: 14px; border-radius: 12px; background: #ffffff; color: #08101c;
  }}
  .qr-box svg {{ width: 176px; height: 176px; display: block; }}
  .toast {{
    position: fixed; right: 18px; bottom: 18px; z-index: 90; max-width: 440px;
    padding: 12px 15px; border-radius: 11px; background: #0f1c31; border: 1px solid var(--gold);
    color: var(--text); font-size: 12.5px; box-shadow: 0 18px 40px rgba(0,0,0,0.55);
    display: none;
  }}
  /* Zen Mokugyo & Mallet Loader */
  #mokugyo-overlay {{
    position: fixed; inset: 0; z-index: 80; display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 12px;
    background: rgba(8, 16, 28, 0.84); backdrop-filter: blur(6px);
  }}
  .moku-stage {{ position: relative; width: 116px; height: 96px; display: flex; align-items: center; justify-content: center; }}
  .moku-bell {{ width: 78px; height: auto; filter: drop-shadow(0 8px 18px rgba(212,168,83,0.3)); animation: mokuPulse 1.15s ease-in-out infinite; }}
  .moku-mallet {{ position: absolute; width: 64px; right: 2px; top: 0; transform-origin: 82% 80%; animation: malletTap 1.15s ease-in-out infinite; }}
  .moku-ring {{ position: absolute; width: 72px; height: 72px; border-radius: 50%; border: 2px solid rgba(56,189,248,0.55); opacity: 0; animation: mokuRipple 1.15s ease-out infinite; }}
  @keyframes malletTap {{ 0%,100%{{transform:rotate(14deg)}} 42%{{transform:rotate(-16deg)}} 58%{{transform:rotate(8deg)}} }}
  @keyframes mokuPulse {{ 0%,40%,100%{{transform:scale(1)}} 46%{{transform:scale(1.04,0.96)}} }}
  @keyframes mokuRipple {{ 0%,40%{{transform:scale(0.65);opacity:0}} 48%{{opacity:0.75}} 100%{{transform:scale(1.65);opacity:0}} }}
</style>
</head>
<body>
<a class="skip-link" href="#main-content">Skip to main content</a>
<div id="mokugyo-overlay">
  <div class="moku-stage">
    <div class="moku-ring"></div>
    <img class="moku-bell" src="/assets/mokugyo.png" alt="Zen Mokugyo" />
    <img class="moku-mallet" src="/assets/mokugyo-mallet.png" alt="Mallet" />
  </div>
  <div id="mokugyo-msg" style="font-size:13px;color:#f3d285;font-weight:600;">Inspecting Roshi Local CA, Port-443 SNI &amp; mDNS...</div>
</div>

<header>
  <div class="brand">
    <img src="/assets/logo.png" alt="Roshi Certs Logo" onerror="this.style.display='none'" />
    <div>
      <h1>{DISPLAY_NAME}</h1>
      <small>v{__version__} &bull; <span class="mono">https://{CANONICAL_HOSTNAME}/</span> &bull; Local Root CA, Live SNI &amp; mDNS</small>
    </div>
  </div>
  <div class="hdr-actions">
    <span id="pill-sni" class="pill cyan">SNI Hot-Reload: ...</span>
    <span id="pill-trust" class="pill">CA Trust: ...</span>
    <span id="pill-hosting" class="pill">LOCAL ONLY</span>
    <button id="btn-sync-now" class="gold">Reconcile &amp; Hot-Reload Now</button>
    <button id="btn-refresh" class="sm">Refresh</button>
    <button id="btn-install-pwa" class="sm" style="display:none;">Install App</button>
  </div>
</header>

<nav class="tabs" role="tablist" aria-label="Certificate Manager sections">
  <button id="tabbtn-overview" class="active" role="tab" aria-selected="true" aria-controls="tab-overview" tabindex="0" data-tab="overview">Overview &amp; Health</button>
  <button id="tabbtn-matrix" role="tab" aria-selected="false" aria-controls="tab-matrix" tabindex="-1" data-tab="matrix">MCP &amp; mDNS SAN Matrix</button>
  <button id="tabbtn-trust" role="tab" aria-selected="false" aria-controls="tab-trust" tabindex="-1" data-tab="trust">Trust Stores &amp; LAN Devices</button>
  <button id="tabbtn-domains" role="tab" aria-selected="false" aria-controls="tab-domains" tabindex="-1" data-tab="domains">Custom Domains &amp; Issued Certs</button>
  <button id="tabbtn-lifecycle" role="tab" aria-selected="false" aria-controls="tab-lifecycle" tabindex="-1" data-tab="lifecycle">CA Sync, Rotation &amp; Audit</button>
</nav>

<main id="main-content" tabindex="-1">
  <!-- TAB 1: OVERVIEW -->
  <section id="tab-overview" class="tab-panel active" role="tabpanel" aria-labelledby="tabbtn-overview">
    <div class="grid" style="margin-bottom:14px;">
      <div class="card gold-edge">
        <div class="card-head">
          <h2>Roshi Local Root CA</h2>
          <span id="ca-badge" class="pill">...</span>
        </div>
        <div class="kv" id="ca-kv"></div>
        <div class="bar"><span id="ca-bar" style="width:100%;"></span></div>
        <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap;">
          <button id="btn-trust-os" class="gold sm">Trust Root CA on This OS</button>
          <a class="btn sm" href="https://roshi.servers.local/api/v1/tls/ca.crt" download="roshi-local-ca.crt">Download CA .crt</a>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <h2>Active Port-443 Multi-SAN Leaf</h2>
          <span id="leaf-badge" class="pill">...</span>
        </div>
        <div class="kv" id="leaf-kv"></div>
        <div class="bar"><span id="leaf-bar" style="width:100%;"></span></div>
        <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap;">
          <button id="btn-force-leaf" class="cyan sm">Force Rotate &amp; Hot-Reload Leaf</button>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <h2>mDNS (UDP 5353) &amp; Hosts Sync</h2>
          <span id="mdns-badge" class="pill">...</span>
        </div>
        <div class="kv" id="mdns-kv"></div>
        <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap;">
          <button id="btn-mdns-announce" class="cyan sm">Broadcast mDNS Now</button>
          <button id="btn-hosts-sync" class="sm">Sync OS Hosts File</button>
        </div>
      </div>
    </div>

    <div class="card" id="drift-card" style="display:none;border-color:rgba(251,191,36,0.45);">
      <div class="card-head">
        <h2 style="color:var(--warn);">SAN / IP Drift Detected</h2>
        <button id="btn-fix-drift" class="gold sm">Fix Drift &amp; Hot-Reload Port 443</button>
      </div>
      <div id="drift-details" class="mono" style="font-size:12px;color:#fde68a;"></div>
    </div>
  </section>

  <!-- TAB 2: MCP & MDNS MATRIX -->
  <section id="tab-matrix" class="tab-panel" role="tabpanel" aria-labelledby="tabbtn-matrix">
    <div class="card">
      <div class="card-head">
        <h2>MCP, Server &amp; mDNS Coverage Matrix</h2>
        <div style="display:flex;gap:8px;align-items:center;">
          <input id="matrix-filter" placeholder="Filter hostname, MCP, mDNS..." style="width:240px;" />
          <button id="btn-matrix-sync" class="gold sm">Sync All SANs</button>
        </div>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Service / Source</th>
              <th>Canonical HTTPS</th>
              <th>Single-Label mDNS (LAN)</th>
              <th>Port</th>
              <th>Exposure</th>
              <th>Cert SAN</th>
              <th>mDNS SAN</th>
              <th>Hosts</th>
            </tr>
          </thead>
          <tbody id="matrix-tbody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- TAB 3: TRUST & LAN -->
  <section id="tab-trust" class="tab-panel" role="tabpanel" aria-labelledby="tabbtn-trust">
    <div class="grid">
      <div class="card gold-edge">
        <div class="card-head">
          <h2>Multi-Store Trust Audit (This Machine)</h2>
          <button id="btn-trust-os-2" class="gold sm">Install OS Root CA</button>
        </div>
        <div id="trust-stores-list" style="display:flex;flex-direction:column;gap:8px;"></div>
        <h3 style="font-size:12.5px;color:var(--gold-bright);margin:14px 0 4px;">Developer CLI Environment Snippets</h3>
        <pre id="trust-env-code" class="code mono"></pre>
      </div>

      <div class="card">
        <div class="card-head">
          <h2>Phones, Tablets &amp; Other LAN Devices</h2>
          <span class="pill cyan">1-Time Public CA</span>
        </div>
        <p style="margin:0 0 12px;font-size:12.5px;color:var(--muted);line-height:1.5;">
          Scan this QR code from any phone, iPad, or laptop on your Wi-Fi to open Server Manager's LAN-only
          <span class="mono">/trust</span> page for 1-tap <span class="mono">.mobileconfig</span> (iOS/macOS) or <span class="mono">.crt</span> (Android/Windows/Linux) trust.
        </p>
        <div style="display:flex;gap:16px;align-items:center;flex-wrap:wrap;">
          <div class="qr-box" id="trust-qr-wrap"></div>
          <div style="flex:1;min-width:210px;font-size:12.5px;">
            <div style="color:var(--muted);margin-bottom:4px;">LAN Trust URL:</div>
            <div id="trust-url-text" class="mono" style="color:var(--gold-bright);margin-bottom:10px;word-break:break-all;"></div>
            <div style="color:var(--muted);margin-bottom:4px;">Verify SHA-256 CA Fingerprint:</div>
            <div id="trust-fp-text" class="mono" style="font-size:11px;color:#cbd5e1;word-break:break-all;"></div>
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- TAB 4: CUSTOM DOMAINS & ISSUED CERTS -->
  <section id="tab-domains" class="tab-panel" role="tabpanel" aria-labelledby="tabbtn-domains">
    <div class="grid">
      <div class="card">
        <div class="card-head"><h2>Custom Local Domains (Auto-Synced to Port 443 &amp; mDNS)</h2></div>
        <form id="custom-domain-form" style="display:flex;gap:8px;margin-bottom:12px;">
          <input id="inp-custom-domain" placeholder="e.g. studio.home.local or api.dev.local" required />
          <button type="submit" class="gold">Add &amp; Hot-Reload</button>
        </form>
        <div id="custom-domains-list" style="display:flex;flex-wrap:wrap;gap:8px;"></div>
      </div>

      <div class="card">
        <div class="card-head"><h2>Issue Standalone Service Certificate (PEM / Fullchain / PFX)</h2></div>
        <form id="issue-cert-form">
          <div class="form-row">
            <div><label>Common Name *</label><input id="iss-cn" placeholder="e.g. vite.dev.local" required /></div>
            <div><label>Extra DNS SANs (comma-sep)</label><input id="iss-dns" placeholder="api.dev.local, web.dev.local" /></div>
          </div>
          <div class="form-row">
            <div><label>IP SANs (comma-sep)</label><input id="iss-ips" placeholder="127.0.0.1, 10.0.0.50" /></div>
            <div><label>Validity Days (max 397)</label><input id="iss-days" type="number" min="1" max="397" value="397" /></div>
          </div>
          <div class="form-row">
            <div style="display:flex;align-items:center;gap:8px;padding-top:16px;">
              <input id="iss-pfx" type="checkbox" style="width:auto;" />
              <label for="iss-pfx" style="margin:0;color:var(--text);">Also export PKCS#12 (.pfx)</label>
            </div>
            <div><label>Optional .pfx Passphrase</label><input id="iss-pass" type="password" placeholder="(optional)" /></div>
          </div>
          <button type="submit" class="gold">Mint Signed Certificate</button>
        </form>
      </div>
    </div>

    <div class="card" style="margin-top:14px;">
      <div class="card-head"><h2>Issued Standalone Certificates</h2></div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Common Name</th><th>DNS / IP SANs</th><th>Expires</th><th>Files</th></tr></thead>
          <tbody id="issued-tbody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- TAB 5: CA LIFECYCLE & AUDIT -->
  <section id="tab-lifecycle" class="tab-panel" role="tabpanel" aria-labelledby="tabbtn-lifecycle">
    <div class="grid" style="margin-bottom:14px;">
      <div class="card">
        <div class="card-head"><h2>Multi-Machine Root CA Sync (Encrypted)</h2></div>
        <p style="margin:0 0 10px;font-size:12.5px;color:var(--muted);">
          Share one Roshi Local Root CA across all your Windows/macOS/Linux machines using an AES-256-GCM + PBKDF2 passphrase-protected <span class="mono">.roshica</span> bundle.
        </p>
        <div class="form-row">
          <div><label>Bundle Passphrase (8+ chars)</label><input id="sync-pass" type="password" placeholder="Strong passphrase..." /></div>
          <div><label>Import Bundle Path (for Import only)</label><input id="sync-path" placeholder="Path to .roshica bundle" /></div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button id="btn-export-ca" class="gold sm">Export Encrypted CA Bundle</button>
          <button id="btn-import-ca" class="cyan sm">Import Encrypted CA Bundle</button>
        </div>
      </div>

      <div class="card" style="border-color:rgba(248,113,113,0.3);">
        <div class="card-head"><h2>Rotate Roshi Local Root CA</h2></div>
        <p style="margin:0 0 12px;font-size:12.5px;color:var(--muted);">
          Backs up the current CA, mints a fresh 10-year ECDSA P-256 Root CA, reissues the multi-SAN leaf, and hot-reloads Port 443. You will need to re-trust the new CA on this host &amp; LAN devices.
        </p>
        <button id="btn-rotate-ca" class="danger sm">Rotate Root CA (Confirm Required)</button>
      </div>
    </div>

    <div class="card">
      <div class="card-head"><h2>Certificate Manager Audit Log</h2></div>
      <div id="audit-log" class="mono" style="max-height:320px;overflow:auto;font-size:12px;"></div>
    </div>
  </section>
</main>

<div id="toast" class="toast" role="status" aria-live="polite"></div>

<script>
function syncCertDashboardLocale() {{
  const supported = ['en', 'es', 'zh-Hans', 'hi', 'ar', 'pt', 'fr', 'ja', 'ko', 'de'];
  let chosen = null;
  try {{
    const q = new URLSearchParams(window.location.search || '').get('lang');
    if (q) chosen = q.trim();
  }} catch (_) {{}}
  if (!chosen) {{
    try {{ chosen = window.localStorage.getItem('roshi_cert_manager_site_lang'); }} catch (_) {{}}
  }}
  if (!chosen && typeof navigator !== 'undefined') {{
    const langs = Array.isArray(navigator.languages) && navigator.languages.length ? navigator.languages : (navigator.language ? [navigator.language] : []);
    for (const raw of langs) {{
      const lower = String(raw || '').toLowerCase();
      const exact = supported.find(c => c.toLowerCase() === lower);
      if (exact) {{ chosen = exact; break; }}
      try {{
        if (typeof Intl !== 'undefined' && typeof Intl.Locale === 'function') {{
          const loc = new Intl.Locale(raw).maximize();
          if (loc.language === 'zh') {{ chosen = 'zh-Hans'; break; }}
          if (supported.includes(loc.language)) {{ chosen = loc.language; break; }}
        }}
      }} catch (_) {{}}
      const base = lower.split('-')[0];
      if (base === 'zh') {{ chosen = 'zh-Hans'; break; }}
      if (supported.includes(base)) {{ chosen = base; break; }}
    }}
  }}
  const locale = supported.includes(chosen) ? chosen : 'en';
  document.documentElement.lang = locale;
  document.documentElement.dir = locale === 'ar' ? 'rtl' : 'ltr';
}}
syncCertDashboardLocale();

const $ = (id) => document.getElementById(id);
let STATE = null;
let deferredPrompt = null;

function showLoader(msg) {{
  $('mokugyo-msg').textContent = msg || 'Working...';
  $('mokugyo-overlay').style.display = 'flex';
}}
function hideLoader() {{ $('mokugyo-overlay').style.display = 'none'; }}
function toast(msg) {{
  const el = $('toast');
  el.textContent = msg;
  el.style.display = 'block';
  clearTimeout(window._tTimer);
  window._tTimer = setTimeout(() => {{ el.style.display = 'none'; }}, 4800);
}}

async function api(url, opts = {{}}) {{
  const res = await fetch(url, {{
    headers: {{ 'Content-Type': 'application/json', ...(opts.headers || {{}}) }},
    ...opts,
  }});
  const data = await res.json().catch(() => ({{}}));
  if (!res.ok) throw new Error(data.error || `HTTP ${{res.status}}`);
  return data;
}}

function esc(s) {{
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
}}

function activateTabBtn(btn) {{
  document.querySelectorAll('nav.tabs button').forEach((b) => {{
    const active = b === btn;
    b.classList.toggle('active', active);
    b.setAttribute('aria-selected', active ? 'true' : 'false');
    b.setAttribute('tabindex', active ? '0' : '-1');
  }});
  document.querySelectorAll('.tab-panel').forEach((p) => p.classList.remove('active'));
  const panel = $('tab-' + btn.dataset.tab);
  if (panel) panel.classList.add('active');
}}
document.querySelectorAll('nav.tabs button').forEach((btn) => {{
  btn.addEventListener('click', () => activateTabBtn(btn));
}});
(function wireCertTabKeyboard() {{
  const tablist = document.querySelector('nav.tabs[role="tablist"]');
  if (!tablist) return;
  tablist.addEventListener('keydown', (ev) => {{
    const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
    const idx = tabs.indexOf(document.activeElement);
    if (idx < 0 || !tabs.length) return;
    const rtl = (document.documentElement.dir || '').toLowerCase() === 'rtl';
    let next = -1;
    if (ev.key === 'ArrowRight') next = rtl ? (idx - 1 + tabs.length) % tabs.length : (idx + 1) % tabs.length;
    else if (ev.key === 'ArrowLeft') next = rtl ? (idx + 1) % tabs.length : (idx - 1 + tabs.length) % tabs.length;
    else if (ev.key === 'Home') next = 0;
    else if (ev.key === 'End') next = tabs.length - 1;
    if (next >= 0) {{
      ev.preventDefault();
      activateTabBtn(tabs[next]);
      tabs[next].focus();
    }}
  }});
}})();

function renderState(st) {{
  STATE = st;
  const certs = st.certs || {{}};
  const ca = certs.ca || {{}};
  const leaf = certs.leaf || {{}};
  const live = certs.live || {{}};
  const audit = certs.san_audit || {{}};
  const hosts = st.hostnames || {{}};
  const cfg = st.config || {{}};

  // Header pills
  const sniEl = $('pill-sni');
  if (live.live_hot_reload_enabled && live.live_matches_disk) {{
    sniEl.className = 'pill ok';
    sniEl.textContent = `Port 443 SNI: LIVE (${{live.reload_count || 0}} reloads)`;
  }} else if (certs.port_443_active) {{
    sniEl.className = 'pill warn';
    sniEl.textContent = 'Port 443: Reload Needed';
  }} else {{
    sniEl.className = 'pill err';
    sniEl.textContent = 'Port 443: Offline';
  }}

  const trustEl = $('pill-trust');
  trustEl.className = certs.trusted ? 'pill ok' : 'pill warn';
  trustEl.textContent = certs.trusted ? 'Root CA: TRUSTED' : 'Root CA: Not Trusted';

  const hostEl = $('pill-hosting');
  hostEl.className = cfg.hosting_mode === 'intranet' ? 'pill cyan' : 'pill';
  hostEl.textContent = cfg.hosting_mode === 'intranet' ? 'INTRANET (LAN)' : 'LOCAL ONLY';

  // CA card
  const caDays = Math.round(ca.days_remaining || 0);
  $('ca-badge').className = ca.is_valid ? 'pill ok' : 'pill err';
  $('ca-badge').textContent = ca.is_valid ? `${{caDays}} days left` : 'Missing / Expired';
  $('ca-bar').style.width = `${{Math.max(2, Math.min(100, (caDays / 3650) * 100))}}%`;
  $('ca-kv').innerHTML = `
    <div class="k">Common Name</div><div class="v">${{esc(ca.subject_cn || certs.ca_common_name)}}</div>
    <div class="k">Key Algorithm</div><div class="v mono">${{esc(ca.key_algorithm || 'ECDSA P-256')}}</div>
    <div class="k">Serial</div><div class="v mono">${{esc((ca.serial_hex || '').slice(0, 24))}}</div>
    <div class="k">SHA-256</div><div class="v mono" style="font-size:11px;">${{esc(ca.fingerprint_sha256 || '')}}</div>
    <div class="k">Expires</div><div class="v mono">${{esc((ca.not_after || '').slice(0, 10))}}</div>
  `;

  // Leaf card
  const leafDays = Math.round(leaf.days_remaining || 0);
  $('leaf-badge').className = (leaf.is_valid && audit.in_sync) ? 'pill ok' : 'pill warn';
  $('leaf-badge').textContent = audit.in_sync ? `IN SYNC · ${{leafDays}}d` : `DRIFT · ${{leafDays}}d`;
  $('leaf-bar').style.width = `${{Math.max(2, Math.min(100, (leafDays / 397) * 100))}}%`;
  $('leaf-kv').innerHTML = `
    <div class="k">DNS SANs</div><div class="v"><strong>${{audit.active_dns_count || 0}}</strong> active / ${{audit.desired_dns_count || 0}} desired</div>
    <div class="k">IP SANs</div><div class="v mono">${{esc((leaf.ip_sans || []).join(', '))}}</div>
    <div class="k">Live Serial</div><div class="v mono">${{esc((live.live_serial_hex || leaf.serial_hex || '').slice(0, 24))}}</div>
    <div class="k">Last Reload</div><div class="v mono">${{esc(live.last_reload_reason || 'startup')}} (${{esc((live.last_reloaded_at || '').slice(0, 19).replace('T',' '))}})</div>
    <div class="k">On-Demand SNI</div><div class="v">${{live.sni_dynamic_reloads || 0}} dynamic handshake reloads</div>
  `;

  // mDNS card
  $('mdns-badge').className = hosts.mdns_active ? 'pill ok' : 'pill warn';
  $('mdns-badge').textContent = hosts.mdns_active ? 'mDNS ACTIVE' : 'mDNS Inactive';
  $('mdns-kv').innerHTML = `
    <div class="k">Machine Slug</div><div class="v mono">${{esc(st.machine_slug || 'unknown')}}.local</div>
    <div class="k">LAN IPv4s</div><div class="v mono">${{esc((st.lan_ips || []).join(', ') || 'none')}}</div>
    <div class="k">OS Hosts File</div><div class="v">${{hosts.synced ? '<span style="color:var(--ok)">Synced ✅</span>' : `<span style="color:var(--warn)">${{(hosts.missing_hostnames||[]).length}} pending</span>`}}</div>
    <div class="k">Plugins Found</div><div class="v">${{(st.discovered_plugins || []).length}} installed Roshi MCP plugins</div>
  `;

  // Drift banner
  const missDns = audit.missing_dns_sans || [];
  const missIp = audit.missing_ip_sans || [];
  if (!audit.in_sync || missDns.length || missIp.length) {{
    $('drift-card').style.display = 'block';
    $('drift-details').textContent = `Reason: ${{audit.reissue_reason || 'drift'}} | Missing DNS: ${{missDns.join(', ') || 'none'}} | Missing IPs: ${{missIp.join(', ') || 'none'}}`;
  }} else {{
    $('drift-card').style.display = 'none';
  }}

  renderMatrix();

  // Trust stores
  const stores = (st.trust_audit || {{}}).stores || {{}};
  $('trust-stores-list').innerHTML = Object.entries(stores).map(([k, v]) => `
    <div style="display:flex;justify-content:space-between;align-items:center;padding:9px 11px;border-radius:9px;background:#08101c;border:1px solid var(--border-soft);">
      <div>
        <strong style="text-transform:uppercase;font-size:12px;">${{esc(k.replace('_',' '))}}</strong>
        <div style="font-size:11.5px;color:var(--muted);">${{esc(v.detail || v.note || v.current_value || v.recommended_value || '')}}</div>
      </div>
      <span class="pill ${{v.trusted ? 'ok' : 'warn'}}">${{v.trusted ? 'TRUSTED' : 'OPTIONAL / PENDING'}}</span>
    </div>
  `).join('') || '<div class="muted">Connect Server Manager to inspect OS trust stores.</div>';

  const snips = (st.trust_audit || {{}}).env_snippets || {{}};
  $('trust-env-code').textContent = [snips.powershell || snips.shell || '', snips.git || ''].filter(Boolean).join('\\n\\n');

  $('trust-qr-wrap').innerHTML = st.trust_qr_svg || '<div style="padding:18px;font-size:12px;">No LAN IP</div>';
  $('trust-url-text').textContent = st.lan_trust_url || st.lan_trust_ip_url || 'Unavailable';
  $('trust-fp-text').textContent = ca.fingerprint_sha256 || '';

  // Custom domains
  const doms = certs.custom_domains || [];
  $('custom-domains-list').innerHTML = doms.length
    ? doms.map((d) => `<span class="pill cyan mono">${{esc(d)}} <button class="sm" style="padding:1px 6px;margin-left:6px;" onclick="removeDomain('${{esc(d)}}')">✕</button></span>`).join('')
    : '<span style="font-size:12.5px;color:var(--muted);">No custom non-Roshi domains added yet.</span>';

  // Issued certs
  const issued = certs.issued_service_certs || [];
  $('issued-tbody').innerHTML = issued.length
    ? issued.map((c) => `
      <tr>
        <td class="mono"><strong>${{esc(c.common_name)}}</strong></td>
        <td class="mono" style="font-size:11.5px;">${{esc([...(c.cert?.dns_sans||[]), ...(c.cert?.ip_sans||[])].join(', '))}}</td>
        <td class="mono">${{esc((c.cert?.not_after || '').slice(0, 10))}}</td>
        <td class="mono" style="font-size:11px;">${{esc(c.cert_path)}}${{c.pfx_path ? '<br/>PFX: ' + esc(c.pfx_path) : ''}}</td>
      </tr>
    `).join('')
    : '<tr><td colspan="4" style="color:var(--muted);">No standalone external service certs issued yet.</td></tr>';

  // Audit log
  const evs = st.audit_events || [];
  $('audit-log').innerHTML = evs.length
    ? evs.map((e) => `<div style="padding:5px 0;border-bottom:1px solid rgba(255,255,255,0.05);"><span style="color:var(--muted);">[${{esc((e.created_at||'').slice(0,19).replace('T',' '))}}]</span> <span style="color:var(--gold);">${{esc(e.event_type)}}</span> — ${{esc(e.summary)}}</div>`).join('')
    : '<div style="color:var(--muted);">No certificate manager audit events recorded yet.</div>';
}}

function renderMatrix() {{
  if (!STATE) return;
  const q = ($('matrix-filter').value || '').trim().toLowerCase();
  const rows = (STATE.coverage_matrix || []).filter((r) => !q || JSON.stringify(r).toLowerCase().includes(q));
  $('matrix-tbody').innerHTML = rows.map((r) => `
    <tr>
      <td><strong>${{esc(r.name)}}</strong><div class="mono" style="font-size:11px;color:var(--muted);">${{esc(r.server_id)}} · ${{esc(r.source)}}</div></td>
      <td class="mono"><a href="${{esc(r.https_url)}}" target="_blank" rel="noopener">${{esc(r.hostname)}}</a></td>
      <td class="mono" style="font-size:11.5px;color:#cbd5e1;">${{esc(r.mdns_single_label || '—')}}</td>
      <td class="mono">${{esc(r.port || '—')}}</td>
      <td><span class="pill ${{r.exposure === 'intranet' ? 'cyan' : ''}}">${{esc(r.exposure)}}</span></td>
      <td><span class="pill ${{r.in_cert_canonical ? 'ok' : 'err'}}">${{r.in_cert_canonical ? 'COVERED' : 'MISSING'}}</span></td>
      <td><span class="pill ${{r.in_cert_mdns ? 'ok' : 'warn'}}">${{r.in_cert_mdns ? 'COVERED' : 'N/A'}}</span></td>
      <td><span class="pill ${{r.in_hosts_file ? 'ok' : 'warn'}}">${{r.in_hosts_file ? 'SYNCED' : 'PENDING'}}</span></td>
    </tr>
  `).join('');
}}

async function refreshState(silent = false) {{
  if (!silent) showLoader('Inspecting Roshi Local CA, Port-443 SNI & mDNS...');
  try {{
    const st = await api('/api/v1/state');
    renderState(st);
  }} catch (e) {{
    toast('Error loading state: ' + e.message);
  }} finally {{
    hideLoader();
  }}
}}

async function doSync(force = false) {{
  showLoader(force ? 'Force-rotating leaf cert & hot-reloading Port 443...' : 'Reconciling all MCP SANs, hot-reloading Port 443 & announcing mDNS...');
  try {{
    const res = await api('/api/v1/sync', {{ method: 'POST', body: JSON.stringify({{ force, announce_mdns: true }}) }});
    toast(`Synced (${{res.status || 'ok'}}): ${{(res.dns_sans || []).length}} DNS SANs, hot-reloaded=${{!!res.hot_reloaded}}, mDNS=${{res.mdns_announced_packets || 0}} pkts`);
    await refreshState(true);
  }} catch (e) {{
    toast('Sync failed: ' + e.message);
  }} finally {{
    hideLoader();
  }}
}}

window.removeDomain = async (dom) => {{
  showLoader('Removing custom domain & hot-reloading Port 443...');
  try {{
    await api('/api/v1/custom-domains/' + encodeURIComponent(dom), {{ method: 'DELETE' }});
    toast(`Removed ${{dom}} and hot-reloaded Port 443.`);
    await refreshState(true);
  }} catch (e) {{
    toast(e.message);
  }} finally {{
    hideLoader();
  }}
}};

$('btn-sync-now').addEventListener('click', () => doSync(false));
$('btn-matrix-sync').addEventListener('click', () => doSync(false));
$('btn-fix-drift').addEventListener('click', () => doSync(false));
$('btn-force-leaf').addEventListener('click', () => doSync(true));
$('btn-refresh').addEventListener('click', () => refreshState(false));
$('matrix-filter').addEventListener('input', renderMatrix);

async function trustOS() {{
  showLoader('Installing Roshi Local Root CA into OS Root Store...');
  try {{
    const res = await api('/api/v1/trust/install', {{ method: 'POST', body: JSON.stringify({{ dry_run: false }}) }});
    toast(`OS Trust: ${{res.status || 'done'}}`);
    await refreshState(true);
  }} catch (e) {{ toast(e.message); }}
  finally {{ hideLoader(); }}
}}
$('btn-trust-os').addEventListener('click', trustOS);
$('btn-trust-os-2').addEventListener('click', trustOS);

$('btn-mdns-announce').addEventListener('click', async () => {{
  showLoader('Broadcasting RFC 6762 mDNS announcements...');
  try {{
    const res = await api('/api/v1/mdns/announce', {{ method: 'POST', body: '{{}}' }});
    toast(`mDNS: ${{res.packets_sent || 0}} packets announced across ${{(res.hostnames || []).length}} hostnames.`);
    await refreshState(true);
  }} catch (e) {{ toast(e.message); }}
  finally {{ hideLoader(); }}
}});

$('btn-hosts-sync').addEventListener('click', async () => {{
  showLoader('Syncing OS hosts file...');
  try {{
    const res = await api('/api/v1/hosts/sync', {{ method: 'POST', body: JSON.stringify({{ dry_run: false }}) }});
    toast(`Hosts sync: ${{res.status || 'done'}}`);
    await refreshState(true);
  }} catch (e) {{ toast(e.message); }}
  finally {{ hideLoader(); }}
}});

$('custom-domain-form').addEventListener('submit', async (e) => {{
  e.preventDefault();
  const dom = $('inp-custom-domain').value.trim();
  if (!dom) return;
  showLoader(`Adding ${{dom}} & hot-reloading Port 443...`);
  try {{
    await api('/api/v1/custom-domains', {{ method: 'POST', body: JSON.stringify({{ domain: dom }}) }});
    $('inp-custom-domain').value = '';
    toast(`Added ${{dom}} and hot-reloaded Port 443!`);
    await refreshState(true);
  }} catch (err) {{ toast(err.message); }}
  finally {{ hideLoader(); }}
}});

$('issue-cert-form').addEventListener('submit', async (e) => {{
  e.preventDefault();
  const cn = $('iss-cn').value.trim();
  const dns = $('iss-dns').value.split(',').map((s) => s.trim()).filter(Boolean);
  const ips = $('iss-ips').value.split(',').map((s) => s.trim()).filter(Boolean);
  showLoader(`Minting signed certificate for ${{cn}}...`);
  try {{
    const res = await api('/api/v1/issue', {{
      method: 'POST',
      body: JSON.stringify({{
        common_name: cn,
        dns_sans: dns,
        ip_sans: ips,
        validity_days: parseInt($('iss-days').value || '397', 10),
        export_pfx: $('iss-pfx').checked,
        pfx_passphrase: $('iss-pass').value,
        dry_run: false,
      }}),
    }});
    toast(`Issued cert for ${{res.common_name}} -> ${{res.cert_path}}`);
    await refreshState(true);
  }} catch (err) {{ toast(err.message); }}
  finally {{ hideLoader(); }}
}});

$('btn-export-ca').addEventListener('click', async () => {{
  const pass = $('sync-pass').value;
  if (pass.length < 8) return toast('Enter a passphrase of at least 8 characters.');
  showLoader('Encrypting Root CA sync bundle...');
  try {{
    const res = await api('/api/v1/ca/manage', {{ method: 'POST', body: JSON.stringify({{ action: 'export_sync_bundle', passphrase: pass, dry_run: false }}) }});
    toast(`Exported encrypted CA bundle to: ${{res.bundle_path}}`);
    await refreshState(true);
  }} catch (err) {{ toast(err.message); }}
  finally {{ hideLoader(); }}
}});

$('btn-import-ca').addEventListener('click', async () => {{
  const pass = $('sync-pass').value;
  const bp = $('sync-path').value.trim();
  if (!bp || pass.length < 8) return toast('Provide both bundle path and passphrase.');
  if (!confirm('Import this Root CA bundle? Your current CA will be backed up and Port 443 will hot-reload.')) return;
  showLoader('Importing Root CA sync bundle & hot-reloading...');
  try {{
    const res = await api('/api/v1/ca/manage', {{ method: 'POST', body: JSON.stringify({{ action: 'import_sync_bundle', bundle_path: bp, passphrase: pass, dry_run: false }}) }});
    toast(`Imported Root CA! Old CA backed up to: ${{res.backup_dir || 'n/a'}}`);
    await refreshState(true);
  }} catch (err) {{ toast(err.message); }}
  finally {{ hideLoader(); }}
}});

$('btn-rotate-ca').addEventListener('click', async () => {{
  if (!confirm('Rotate the Roshi Local Root CA? Existing browsers & phones will need to re-trust the new CA.')) return;
  showLoader('Rotating Root CA & hot-reloading Port 443...');
  try {{
    await api('/api/v1/ca/manage', {{ method: 'POST', body: JSON.stringify({{ action: 'rotate_ca', dry_run: false, confirm: true }}) }});
    toast('Root CA rotated and Port 443 hot-reloaded. Click "Trust Root CA on This OS" now.');
    await refreshState(true);
  }} catch (err) {{ toast(err.message); }}
  finally {{ hideLoader(); }}
}});

// PWA install guard: canonical HTTPS origin ONLY
const isCanonicalOrigin = window.location.protocol === 'https:' && window.location.hostname.toLowerCase() === '{CANONICAL_HOSTNAME}';
if (isCanonicalOrigin && 'serviceWorker' in navigator) {{
  navigator.serviceWorker.register('/sw.js').catch(() => {{}});
  window.addEventListener('beforeinstallprompt', (e) => {{
    e.preventDefault();
    deferredPrompt = e;
    $('btn-install-pwa').style.display = 'inline-flex';
  }});
  $('btn-install-pwa').addEventListener('click', async () => {{
    if (!deferredPrompt) return;
    deferredPrompt.prompt();
    const ch = await deferredPrompt.userChoice;
    if (ch && ch.outcome === 'accepted') {{
      await api('/api/v1/app/install', {{ method: 'POST', body: '{{}}' }}).catch(() => {{}});
      $('btn-install-pwa').style.display = 'none';
    }}
    deferredPrompt = null;
  }});
}}

refreshState(false);
</script>
</body>
</html>"""
