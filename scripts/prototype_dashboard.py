#!/usr/bin/env python3
"""THROWAWAY UI PROTOTYPE for Wayfinder ticket #33.

Plan: Three structurally different variants of HolyGravity's Home Dashboard (/),
shared navigation switcher, and EN/TH chrome, switchable via ?variant=A|B|C
and a floating bottom bar, with a live /agy terminal-bar coexistence preview
and Desktop/Phone viewport toggle.

Run:
    python3 scripts/prototype_dashboard.py

NOT PRODUCTION CODE — discard from main once a variant is chosen (capture on a
throwaway prototype/* branch per the prototype skill).
"""
from __future__ import annotations

import http.server
import os
import socketserver
import sys

PORT = int(os.environ.get("PROTOTYPE_PORT", "7699"))
HOST = os.environ.get("PROTOTYPE_HOST", "127.0.0.1")

HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>HolyGravity — Dashboard &amp; Navigation Prototype (#33)</title>
<style>
  :root {
    --bg: #0f1117;
    --surface: #171a23;
    --surface-2: #1f2432;
    --border: #2a3042;
    --text: #e8ecf5;
    --muted: #94a0b8;
    --accent: #6c8cff;
    --accent-2: #4f6ef7;
    --ok: #22c55e;
    --warn: #f59e0b;
    --err: #ef4444;
    --radius: 10px;
    --font: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Noto Sans Thai", sans-serif;
    --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; background: var(--bg); color: var(--text); font-family: var(--font); height: 100%; }
  button, a { font: inherit; color: inherit; }

  /* Prototype meta toolbar (NOT part of the evaluated design) */
  .proto-banner {
    background: #231942;
    border-bottom: 1px solid #5e548e;
    color: #e0d7ff;
    padding: 6px 12px;
    font-size: 12px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
    justify-content: space-between;
  }
  .proto-banner .group { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .proto-chip {
    background: rgba(255,255,255,.1);
    border: 1px solid rgba(255,255,255,.22);
    border-radius: 999px;
    padding: 3px 10px;
    cursor: pointer;
    font-size: 12px;
  }
  .proto-chip.active { background: #9f86c0; color: #120b24; font-weight: 600; border-color: #cdb4db; }

  /* Viewport simulator frame */
  .stage {
    padding: 0;
    min-height: calc(100vh - 38px);
    display: flex;
    justify-content: center;
    background: #090b10;
  }
  .viewport {
    width: 100%;
    min-height: calc(100vh - 38px);
    background: var(--bg);
    position: relative;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }
  .viewport.phone {
    width: 390px;
    min-height: 780px;
    max-height: 820px;
    margin: 18px auto 80px;
    border: 3px solid #39425c;
    border-radius: 26px;
    box-shadow: 0 20px 60px rgba(0,0,0,.6);
    overflow-y: auto;
  }

  /* Shared micro styles */
  .badge { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; padding: 2px 8px; border-radius: 999px; border: 1px solid var(--border); background: var(--surface-2); }
  .dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .dot.ok { background: var(--ok); }
  .dot.warn { background: var(--warn); }
  .dot.err { background: var(--err); }
  .btn {
    display: inline-flex; align-items: center; gap: 6px;
    padding: 7px 12px; border-radius: 8px; border: 1px solid var(--border);
    background: var(--surface-2); color: var(--text); cursor: pointer; font-size: 13px; text-decoration: none;
  }
  .btn:hover { border-color: var(--accent); }
  .btn.primary { background: var(--accent-2); border-color: var(--accent); font-weight: 600; }
  .btn.sm { padding: 4px 8px; font-size: 12px; }
  .btn.warn { border-color: rgba(245,158,11,.5); color: #fcd34d; }
  .muted { color: var(--muted); }
  .mono { font-family: var(--mono); }
  .card { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 14px; }
  .card h3 { margin: 0 0 10px; font-size: 14px; display: flex; align-items: center; justify-content: space-between; }

  /* Simulated /agy terminal body */
  .fake-term {
    flex: 1;
    background: #0b0d12;
    font-family: var(--mono);
    font-size: 13px;
    padding: 14px;
    line-height: 1.5;
    color: #cfd8ea;
    position: relative;
    min-height: 520px;
  }
  .fake-term .prompt { color: #6ee7b7; }
  .fake-term .media-pill { display: inline-block; background: #1e293b; border: 1px solid #334155; padding: 2px 8px; border-radius: 6px; color: #93c5fd; margin: 6px 0; }
  .fake-kb {
    background: #1a1d24; border-top: 1px solid #333; padding: 6px; display: flex; gap: 4px; flex-wrap: wrap; justify-content: center;
    font-size: 12px;
  }
  .fake-kb span { background: #2c313d; padding: 5px 8px; border-radius: 4px; }

  /* ================= VARIANT A: Mission Control Strip ================= */
  .va-bar {
    height: 40px; min-height: 40px;
    background: #131722; border-bottom: 1px solid var(--border);
    display: flex; align-items: center; justify-content: space-between;
    padding: 0 10px; gap: 8px;
  }
  .va-tabs { display: flex; align-items: center; gap: 4px; overflow-x: auto; }
  .va-tab {
    padding: 5px 10px; border-radius: 6px; font-size: 13px; cursor: pointer;
    border: 1px solid transparent; background: transparent; white-space: nowrap;
  }
  .va-tab.active { background: var(--surface-2); border-color: var(--accent); color: #fff; font-weight: 600; }
  .va-right { display: flex; align-items: center; gap: 6px; flex-shrink: 0; }
  .va-tool { height: 28px; padding: 0 8px; border-radius: 6px; border: 1px solid #454d66; background: #22283a; font-size: 12px; cursor: pointer; }
  .va-main { padding: 18px; max-width: 1120px; width: 100%; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; padding-bottom: 84px; }
  .va-hero { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between; background: linear-gradient(135deg, #1a2340, #161b2a); border: 1px solid #304170; border-radius: var(--radius); padding: 16px; }
  .va-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  .viewport.phone .va-grid { grid-template-columns: 1fr; }
  .va-checklist { border-color: rgba(245,158,11,.45); background: rgba(245,158,11,.06); }
  .va-check-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 8px 0; border-top: 1px solid rgba(255,255,255,.07); font-size: 13px; }
  .va-check-row:first-of-type { border-top: none; }
  .va-item { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 10px; border-radius: 8px; background: var(--surface-2); margin-bottom: 8px; flex-wrap: wrap; }

  /* ================= VARIANT B: Persistent App Rail ================= */
  .vb-shell { display: flex; flex: 1; min-height: 600px; }
  .vb-rail {
    width: 215px; background: #12151f; border-right: 1px solid var(--border);
    display: flex; flex-direction: column; justify-content: space-between; padding: 12px 10px; flex-shrink: 0;
  }
  .vb-brand { font-weight: 700; font-size: 15px; padding: 6px 10px 14px; display: flex; align-items: center; gap: 8px; }
  .vb-nav { display: flex; flex-direction: column; gap: 4px; }
  .vb-nav button {
    text-align: left; padding: 9px 10px; border-radius: 8px; border: 1px solid transparent;
    background: transparent; cursor: pointer; font-size: 13px; display: flex; align-items: center; justify-content: space-between;
  }
  .vb-nav button.active { background: var(--surface-2); border-color: var(--accent); font-weight: 600; }
  .vb-content { flex: 1; padding: 18px; overflow-y: auto; padding-bottom: 84px; display: flex; flex-direction: column; gap: 16px; }
  .vb-tiles { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
  .vb-tile { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 14px; cursor: pointer; text-align: left; }
  .vb-tile:hover { border-color: var(--accent); }
  .vb-table { width: 100%; border-collapse: collapse; font-size: 13px; }
  .vb-table th, .vb-table td { text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--border); }
  .vb-stepper { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }
  .vb-step { background: var(--surface-2); border: 1px solid var(--border); border-radius: 8px; padding: 10px; font-size: 12px; }
  .vb-step.todo { border-color: var(--warn); }
  .viewport.phone .vb-shell { flex-direction: column-reverse; }
  .viewport.phone .vb-rail { width: 100%; border-right: none; border-top: 1px solid var(--border); padding: 6px; flex-direction: row; align-items: center; }
  .viewport.phone .vb-brand, .viewport.phone .vb-rail-foot { display: none; }
  .viewport.phone .vb-nav { flex-direction: row; width: 100%; justify-content: space-around; }
  .viewport.phone .vb-nav button { padding: 6px 8px; font-size: 11px; }
  .viewport.phone .vb-tiles, .viewport.phone .vb-stepper { grid-template-columns: 1fr 1fr; }
  .vb-floating-term-tools { position: absolute; top: 8px; right: 10px; display: flex; gap: 6px; z-index: 20; }

  /* ================= VARIANT C: Spotlight + Floating Dock ================= */
  .vc-wrap { max-width: 760px; width: 100%; margin: 22px auto 90px; padding: 0 16px; display: flex; flex-direction: column; gap: 18px; }
  .vc-top { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; }
  .vc-pills { display: flex; gap: 6px; flex-wrap: wrap; }
  .vc-pill {
    display: inline-flex; align-items: center; gap: 6px; padding: 5px 10px; border-radius: 999px;
    background: var(--surface); border: 1px solid var(--border); font-size: 12px; cursor: pointer;
  }
  .vc-pill.warn { border-color: var(--warn); color: #fcd34d; }
  .vc-spotlight {
    background: radial-gradient(circle at top left, #25335c, #151926 70%);
    border: 1px solid #3c4f87; border-radius: 16px; padding: 24px; text-align: center;
  }
  .vc-spotlight h2 { margin: 0 0 8px; font-size: 20px; }
  .vc-spotlight .actions { display: flex; gap: 10px; justify-content: center; flex-wrap: wrap; margin-top: 14px; }
  .vc-shelf { display: flex; gap: 10px; overflow-x: auto; padding-bottom: 4px; }
  .vc-mini { min-width: 210px; background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 12px; flex-shrink: 0; }
  .vc-drawer { background: #1d2233; border: 1px solid var(--warn); border-radius: 12px; padding: 14px; font-size: 13px; }
  .vc-dock-pill {
    position: absolute; top: 8px; left: 10px; z-index: 30;
    background: rgba(30,36,54,.92); border: 1px solid var(--accent); border-radius: 999px;
    padding: 4px 10px; font-size: 12px; cursor: pointer; font-weight: 600;
  }
  .vc-dock-menu {
    position: absolute; top: 42px; left: 10px; z-index: 30;
    background: #171c2b; border: 1px solid var(--border); border-radius: 10px; padding: 6px;
    display: flex; flex-direction: column; gap: 4px; min-width: 170px; box-shadow: 0 12px 30px rgba(0,0,0,.5);
  }
  .vc-dock-menu button { text-align: left; padding: 7px 10px; background: transparent; border: none; border-radius: 6px; cursor: pointer; font-size: 13px; }
  .vc-dock-menu button:hover { background: var(--surface-2); }

  /* Floating bottom prototype switcher (per prototype/UI.md) */
  .proto-switcher {
    position: fixed;
    bottom: 14px;
    left: 50%;
    transform: translateX(-50%);
    z-index: 9999;
    background: #11131b;
    color: #fff;
    border: 2px solid #a78bfa;
    border-radius: 999px;
    padding: 6px 10px;
    display: flex;
    align-items: center;
    gap: 10px;
    box-shadow: 0 10px 30px rgba(0,0,0,.65);
    font-size: 13px;
  }
  .proto-switcher button {
    width: 28px; height: 28px; border-radius: 50%; border: 1px solid #6d28d9;
    background: #2e1065; color: #ede9fe; cursor: pointer; font-weight: 700;
  }
  .proto-switcher button:hover { background: #5b21b6; }
  .proto-switcher .label { min-width: 210px; text-align: center; font-weight: 600; }
</style>
</head>
<body>
  <div class="proto-banner">
    <div class="group">
      <strong>PROTOTYPE #33</strong>
      <span class="muted">Inspect both Dashboard (/) and Terminal (/agy) chrome:</span>
      <button class="proto-chip active" id="btn-view-dash">Home (/)</button>
      <button class="proto-chip" id="btn-view-agy">Terminal (/agy) Bar Test</button>
    </div>
    <div class="group">
      <button class="proto-chip active" id="btn-vp-desktop">Desktop</button>
      <button class="proto-chip" id="btn-vp-phone">Phone (390px)</button>
      <button class="proto-chip" id="btn-toggle-kb">Mock KB: Hidden</button>
      <span id="state-readout" class="mono muted"></span>
    </div>
  </div>

  <div class="stage">
    <div class="viewport" id="viewport"></div>
  </div>

  <!-- Prototype Switcher Bar (UI.md standard) -->
  <div class="proto-switcher" role="region" aria-label="Prototype variant switcher">
    <button type="button" id="prev-var" aria-label="Previous variant">←</button>
    <span class="label" id="var-label"></span>
    <button type="button" id="next-var" aria-label="Next variant">→</button>
  </div>

<script>
(function () {
  var VARIANTS = [
    { key: "A", name: "Mission Control Strip (Recommended)" },
    { key: "B", name: "Persistent App Rail" },
    { key: "C", name: "Spotlight + Floating Dock" }
  ];

  var STRINGS = {
    en: {
      agent: "Agent", studio: "Studio", shell: "Shell", files: "Files", db: "Database", home: "Home",
      upload: "Upload",
      heroTitle: "Ready to vibe code?",
      heroSub: "Describe your app to agy, preview it live, and undo mistakes in one click.",
      openAgy: "Start Coding (/agy)",
      openStudio: "Open Split Studio (/studio)",
      setupTitle: "First-Run Setup (2 of 4 ready)",
      setupAgy: "Antigravity (agy) — Not signed in yet",
      setupAgyHint: "Open /agy -> choose 1. Google OAuth -> open link -> paste code.",
      setupGit: "Git Identity — Using default placeholder (HolyGravity User)",
      setupGitHint: "Optional: set your name & email in /shell so commits show your name.",
      setupPg: "PostgreSQL 19 — Connected & healthy",
      setupGh: "GitHub CLI (gh) — Signed in (@utarn)",
      appsTitle: "Running Apps (2 active)",
      projectsTitle: "Workspace Projects & Time Machine",
      preview: "Preview", direct: "Open", save: "Save", undo: "Undo", zip: "ZIP", env: ".env",
      dirty: "Unsaved changes", saved: "3 checkpoints",
      drawerHint: "Click any amber pill above to see plain-language setup steps."
    },
    th: {
      agent: "เอเจนต์", studio: "สตูดิโอ", shell: "เทอร์มินัล", files: "ไฟล์", db: "ฐานข้อมูล", home: "หน้าหลัก",
      upload: "แนบไฟล์",
      heroTitle: "พร้อมเริ่ม Vibe Code แล้วหรือยัง?",
      heroSub: "พิมพ์บอก agy ให้สร้างแอป ดูตัวอย่างสด และกดย้อนกลับได้ในคลิกเดียว",
      openAgy: "เริ่มคุยกับ AI (/agy)",
      openStudio: "เปิดหน้าจอคู่ (/studio)",
      setupTitle: "เช็กลิสต์เริ่มต้น (พร้อมแล้ว 2 จาก 4)",
      setupAgy: "Antigravity (agy) — ยังไม่ได้ล็อกอิน",
      setupAgyHint: "เปิด /agy -> เลือก 1. Google OAuth -> เปิดลิงก์แล้ววางโค้ดกลับมา",
      setupGit: "ชื่อผู้ใช้ Git — ใช้ค่าเริ่มต้น (HolyGravity User)",
      setupGitHint: "ตั้งชื่อและอีเมลใน /shell เพื่อให้ประวัติการบันทึกเป็นชื่อของคุณ",
      setupPg: "PostgreSQL 19 — เชื่อมต่อพร้อมใช้งาน",
      setupGh: "GitHub CLI (gh) — ล็อกอินแล้ว (@utarn)",
      appsTitle: "แอปที่กำลังรันอยู่ (2 แอป)",
      projectsTitle: "โปรเจกต์ & ย้อนเวลา (Time Machine)",
      preview: "ดูตัวอย่าง", direct: "เปิดตรง", save: "บันทึกจุดเซฟ", undo: "ย้อนกลับ", zip: "โหลด ZIP", env: "แก้ .env",
      dirty: "มีการแก้ไขที่ยังไม่บันทึก", saved: "3 จุดเซฟ",
      drawerHint: "คลิกป้ายสีเหลืองด้านบนเพื่อดูวิธีตั้งค่าแบบเข้าใจง่าย"
    }
  };

  var MOCK_APPS = [
    { name: "my-shop", kind: "Vite (in-container)", port: 5173, project: "my-shop" },
    { name: "invoice-api", kind: "Docker Compose (sibling)", port: 3001, project: "invoice-api" }
  ];
  var MOCK_PROJECTS = [
    { name: "my-shop", checkpoints: 3, dirty: true, port: 5173, hasEnv: true },
    { name: "invoice-api", checkpoints: 5, dirty: false, port: 3001, hasEnv: true },
    { name: "landing-demo", checkpoints: 1, dirty: false, port: null, hasEnv: false }
  ];

  var params = new URLSearchParams(window.location.search);
  var initial = (params.get("variant") || "A").toUpperCase();
  var idx = Math.max(0, VARIANTS.findIndex(function (v) { return v.key === initial; }));
  var state = {
    view: "dash",      // "dash" | "agy"
    phone: false,
    lang: "en",        // "en" | "th"
    kbShown: false,
    drawerOpen: true,  // for Variant C amber pill detail
    dockOpen: false    // for Variant C floating dock
  };

  function t(k) { return STRINGS[state.lang][k] || k; }
  function currentVariant() { return VARIANTS[idx]; }

  function updateUrl() {
    var u = new URL(window.location.href);
    u.searchParams.set("variant", currentVariant().key);
    window.history.replaceState(null, "", u.toString());
  }

  function renderFakeTermBody() {
    return (
      '<div class="fake-term">' +
        '<div><span class="prompt">agy</span> /workspace/my-shop (main)</div>' +
        '<div class="muted">────────────────────────────────────────</div>' +
        '<div>&gt; Fix the checkout button alignment on mobile</div>' +
        '<div class="media-pill">▸ 📎 1 media attached (/workspace/.uploads/20261207-screenshot.png)</div>' +
        '<div>✓ Updated src/components/CheckoutBar.tsx</div>' +
        '<div>✓ Saved checkpoint: "fix mobile checkout button"</div>' +
        '<div>&gt; <span style="background:#6c8cff;color:#000">&nbsp;</span></div>' +
      '</div>' +
      (state.kbShown
        ? '<div class="fake-kb">' +
            (state.lang === "th"
              ? '<span>ฟ</span><span>ห</span><span>ก</span><span>ด</span><span>เ</span><span>้</span><span>่</span><span>า</span><span>ส</span><span>ว</span><span>Enter</span>'
              : '<span>Esc</span><span>Tab</span><span>Ctrl</span><span>↑</span><span>↓</span><span>←</span><span>→</span><span>Paste</span><span>Enter</span>') +
          '</div>'
        : '')
    );
  }

  function renderVariantA() {
    var langNext = state.lang === "en" ? "ไทย" : "EN";
    var bar =
      '<div class="va-bar">' +
        '<div class="va-tabs">' +
          '<button class="va-tab ' + (state.view === "dash" ? "active" : "") + '" data-nav="dash">⚡ ' + t("home") + '</button>' +
          '<button class="va-tab ' + (state.view === "agy" ? "active" : "") + '" data-nav="agy">🤖 ' + t("agent") + '</button>' +
          '<button class="va-tab" data-nav="studio">◫ ' + t("studio") + '</button>' +
          '<button class="va-tab" data-nav="files">📁 ' + t("files") + '</button>' +
          '<button class="va-tab" data-nav="shell">$_ ' + t("shell") + '</button>' +
          '<button class="va-tab" data-nav="db">🗄 ' + t("db") + ' ↗</button>' +
        '</div>' +
        '<div class="va-right">' +
          (state.view === "agy" ? '<button class="va-tool" title="Attach image/file">📎 ' + (state.phone ? "" : t("upload")) + '</button>' : '') +
          (state.view === "agy" ? '<button class="va-tool" data-action="kb">⌨</button>' : '') +
          '<button class="va-tool" data-action="lang">' + langNext + '</button>' +
        '</div>' +
      '</div>';

    if (state.view === "agy") {
      return bar + renderFakeTermBody();
    }

    var checklist =
      '<div class="card va-checklist">' +
        '<h3><span>🧭 ' + t("setupTitle") + '</span><span class="badge"><span class="dot ok"></span> PG &amp; gh</span></h3>' +
        '<div class="va-check-row"><div><span class="dot warn"></span> <strong>' + t("setupAgy") + '</strong><div class="muted">' + t("setupAgyHint") + '</div></div><button class="btn primary sm" data-nav="agy">' + t("openAgy") + '</button></div>' +
        '<div class="va-check-row"><div><span class="dot warn"></span> <strong>' + t("setupGit") + '</strong><div class="muted">' + t("setupGitHint") + '</div></div><button class="btn sm">' + t("shell") + '</button></div>' +
      '</div>';

    var appsHtml = MOCK_APPS.map(function (a) {
      return '<div class="va-item"><div><strong>' + a.name + '</strong> <span class="badge mono">:' + a.port + '</span><div class="muted" style="font-size:12px">' + a.kind + '</div></div>' +
        '<div style="display:flex;gap:6px"><button class="btn primary sm">' + t("studio") + '</button><button class="btn sm">' + t("preview") + '</button><button class="btn sm">' + t("direct") + ' ↗</button></div></div>';
    }).join("");

    var projsHtml = MOCK_PROJECTS.map(function (p) {
      return '<div class="va-item"><div><strong>📁 ' + p.name + '</strong> ' +
        (p.dirty ? '<span class="badge"><span class="dot warn"></span> ' + t("dirty") + '</span>' : '<span class="badge"><span class="dot ok"></span> ' + t("saved") + '</span>') +
        '</div><div style="display:flex;gap:6px;flex-wrap:wrap">' +
        '<button class="btn sm">' + t("save") + '</button>' +
        '<button class="btn sm warn">↩ ' + t("undo") + '</button>' +
        '<button class="btn sm">' + t("env") + '</button>' +
        '<button class="btn sm">⬇ ' + t("zip") + '</button>' +
        '</div></div>';
    }).join("");

    return bar +
      '<div class="va-main">' +
        checklist +
        '<div class="va-hero">' +
          '<div><h2 style="margin:0 0 4px;font-size:18px">' + t("heroTitle") + '</h2><div class="muted" style="font-size:13px">' + t("heroSub") + '</div></div>' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn primary" data-nav="agy">🤖 ' + t("openAgy") + '</button><button class="btn">◫ ' + t("openStudio") + '</button></div>' +
        '</div>' +
        '<div class="va-grid">' +
          '<div class="card"><h3><span>🚀 ' + t("appsTitle") + '</span></h3>' + appsHtml + '</div>' +
          '<div class="card"><h3><span>⏱ ' + t("projectsTitle") + '</span></h3>' + projsHtml + '</div>' +
        '</div>' +
      '</div>';
  }

  function renderVariantB() {
    var langNext = state.lang === "en" ? "ไทย" : "EN";
    var rail =
      '<aside class="vb-rail">' +
        '<div>' +
          '<div class="vb-brand">⚡ HolyGravity</div>' +
          '<div class="vb-nav">' +
            '<button class="' + (state.view === "dash" ? "active" : "") + '" data-nav="dash"><span>🏠 ' + t("home") + '</span></button>' +
            '<button class="' + (state.view === "agy" ? "active" : "") + '" data-nav="agy"><span>🤖 ' + t("agent") + '</span><span class="dot warn"></span></button>' +
            '<button><span>◫ ' + t("studio") + '</span><span class="badge">2</span></button>' +
            '<button><span>📁 ' + t("files") + '</span></button>' +
            '<button><span>$_ ' + t("shell") + '</span></button>' +
            '<button><span>🗄 ' + t("db") + '</span><span>↗</span></button>' +
          '</div>' +
        '</div>' +
        '<div class="vb-rail-foot" style="display:flex;flex-direction:column;gap:8px">' +
          '<button class="btn sm" data-action="lang">🌐 ' + (state.lang === "en" ? "English → ไทย" : "ภาษาไทย → EN") + '</button>' +
          '<div class="muted" style="font-size:11px">PG 19: OK • Docker: OK</div>' +
        '</div>' +
      '</aside>';

    var main;
    if (state.view === "agy") {
      main =
        '<div style="flex:1;position:relative;display:flex;flex-direction:column">' +
          '<div class="vb-floating-term-tools">' +
            '<button class="va-tool">📎</button>' +
            '<button class="va-tool" data-action="lang">' + langNext + '</button>' +
            '<button class="va-tool" data-action="kb">⌨</button>' +
          '</div>' +
          renderFakeTermBody() +
        '</div>';
    } else {
      var rows = MOCK_PROJECTS.map(function (p) {
        return '<tr>' +
          '<td><strong>' + p.name + '</strong></td>' +
          '<td>' + (p.port ? '<span class="badge mono"><span class="dot ok"></span>:' + p.port + '</span>' : '<span class="muted">—</span>') + '</td>' +
          '<td>' + (p.dirty ? '<span class="badge"><span class="dot warn"></span>' + t("dirty") + '</span>' : '<span class="muted">' + t("saved") + '</span>') + '</td>' +
          '<td><div style="display:flex;gap:5px;flex-wrap:wrap">' +
            (p.port ? '<button class="btn primary sm">' + t("preview") + '</button>' : '') +
            '<button class="btn sm warn">↩ ' + t("undo") + '</button>' +
            '<button class="btn sm">⬇ ' + t("zip") + '</button>' +
          '</div></td></tr>';
      }).join("");

      main =
        '<main class="vb-content">' +
          '<div class="vb-tiles">' +
            '<button class="vb-tile" data-nav="agy"><strong>🤖 ' + t("agent") + '</strong><div class="muted" style="font-size:12px">/agy</div></button>' +
            '<button class="vb-tile"><strong>◫ ' + t("studio") + '</strong><div class="muted" style="font-size:12px">Split preview</div></button>' +
            '<button class="vb-tile"><strong>📁 ' + t("files") + '</strong><div class="muted" style="font-size:12px">/workspace</div></button>' +
            '<button class="vb-tile"><strong>🗄 ' + t("db") + ' ↗</strong><div class="muted" style="font-size:12px">pgAdmin 4</div></button>' +
          '</div>' +
          '<div class="card">' +
            '<h3><span>' + t("setupTitle") + '</span></h3>' +
            '<div class="vb-stepper">' +
              '<div class="vb-step todo"><span class="dot warn"></span> <strong>1. agy</strong><div class="muted">' + t("setupAgyHint") + '</div></div>' +
              '<div class="vb-step todo"><span class="dot warn"></span> <strong>2. Git</strong><div class="muted">HolyGravity User</div></div>' +
              '<div class="vb-step"><span class="dot ok"></span> <strong>3. Postgres</strong><div class="muted">postgres:5432</div></div>' +
              '<div class="vb-step"><span class="dot ok"></span> <strong>4. GitHub</strong><div class="muted">@utarn</div></div>' +
            '</div>' +
          '</div>' +
          '<div class="card">' +
            '<h3><span>' + t("projectsTitle") + '</span></h3>' +
            '<table class="vb-table"><thead><tr><th>Project</th><th>App</th><th>Time Machine</th><th>Actions</th></tr></thead><tbody>' + rows + '</tbody></table>' +
          '</div>' +
        '</main>';
    }
    return '<div class="vb-shell">' + rail + main + '</div>';
  }

  function renderVariantC() {
    var langNext = state.lang === "en" ? "ไทย" : "EN";
    if (state.view === "agy") {
      var menu = state.dockOpen
        ? '<div class="vc-dock-menu">' +
            '<button data-nav="dash">🏠 ' + t("home") + '</button>' +
            '<button>◫ ' + t("studio") + ' (2)</button>' +
            '<button>📁 ' + t("files") + '</button>' +
            '<button>$_ ' + t("shell") + '</button>' +
            '<button>🗄 ' + t("db") + ' ↗</button>' +
            '<button data-action="lang">🌐 ' + langNext + '</button>' +
          '</div>'
        : '';
      return (
        '<div style="flex:1;position:relative;display:flex;flex-direction:column">' +
          '<button class="vc-dock-pill" data-action="dock">⚡ HG ▾</button>' +
          menu +
          '<div class="vb-floating-term-tools">' +
            '<button class="va-tool">📎</button>' +
            '<button class="va-tool" data-action="lang">' + langNext + '</button>' +
            '<button class="va-tool" data-action="kb">⌨</button>' +
          '</div>' +
          renderFakeTermBody() +
        '</div>'
      );
    }

    var appsShelf = MOCK_APPS.map(function (a) {
      return '<div class="vc-mini"><div><strong>🚀 ' + a.name + '</strong> <span class="mono muted">:' + a.port + '</span></div>' +
        '<div class="muted" style="font-size:12px;margin:4px 0 10px">' + a.kind + '</div>' +
        '<div style="display:flex;gap:6px"><button class="btn primary sm">' + t("studio") + '</button><button class="btn sm">' + t("preview") + '</button></div></div>';
    }).join("");

    var projShelf = MOCK_PROJECTS.map(function (p) {
      return '<div class="vc-mini"><div><strong>📁 ' + p.name + '</strong></div>' +
        '<div class="muted" style="font-size:12px;margin:4px 0 10px">' + (p.dirty ? t("dirty") : t("saved")) + '</div>' +
        '<div style="display:flex;gap:6px"><button class="btn sm warn">↩ ' + t("undo") + '</button><button class="btn sm">⬇ ' + t("zip") + '</button></div></div>';
    }).join("");

    return (
      '<div class="vc-wrap">' +
        '<div class="vc-top">' +
          '<div class="vc-pills">' +
            '<button class="vc-pill warn" data-action="drawer"><span class="dot warn"></span> agy</button>' +
            '<button class="vc-pill warn" data-action="drawer"><span class="dot warn"></span> Git</button>' +
            '<span class="vc-pill"><span class="dot ok"></span> PG 19</span>' +
            '<span class="vc-pill"><span class="dot ok"></span> gh</span>' +
          '</div>' +
          '<button class="btn sm" data-action="lang">🌐 ' + langNext + '</button>' +
        '</div>' +
        (state.drawerOpen
          ? '<div class="vc-drawer"><strong>' + t("setupAgy") + '</strong><div class="muted" style="margin:4px 0 8px">' + t("setupAgyHint") + '</div><button class="btn primary sm" data-nav="agy">' + t("openAgy") + '</button></div>'
          : '<div class="muted" style="font-size:12px">' + t("drawerHint") + '</div>') +
        '<div class="vc-spotlight">' +
          '<h2>⚡ ' + t("heroTitle") + '</h2>' +
          '<div class="muted">' + t("heroSub") + '</div>' +
          '<div class="actions">' +
            '<button class="btn primary" data-nav="agy">🤖 ' + t("openAgy") + '</button>' +
            '<button class="btn">◫ ' + t("openStudio") + '</button>' +
            '<button class="btn">📁 ' + t("files") + '</button>' +
            '<button class="btn">$_ ' + t("shell") + '</button>' +
            '<button class="btn">🗄 ' + t("db") + ' ↗</button>' +
          '</div>' +
        '</div>' +
        '<div><div class="muted" style="font-size:12px;margin-bottom:8px;text-transform:uppercase;letter-spacing:.05em">' + t("appsTitle") + '</div><div class="vc-shelf">' + appsShelf + '</div></div>' +
        '<div><div class="muted" style="font-size:12px;margin-bottom:8px;text-transform:uppercase;letter-spacing:.05em">' + t("projectsTitle") + '</div><div class="vc-shelf">' + projShelf + '</div></div>' +
      '</div>'
    );
  }

  function render() {
    var v = currentVariant();
    var vp = document.getElementById("viewport");
    vp.className = "viewport" + (state.phone ? " phone" : "");
    if (v.key === "A") vp.innerHTML = renderVariantA();
    else if (v.key === "B") vp.innerHTML = renderVariantB();
    else vp.innerHTML = renderVariantC();

    document.getElementById("var-label").textContent = v.key + " (" + v.name + ")";
    document.getElementById("state-readout").textContent =
      "variant=" + v.key + " view=" + state.view + " lang=" + state.lang + " phone=" + state.phone;
    document.getElementById("btn-view-dash").classList.toggle("active", state.view === "dash");
    document.getElementById("btn-view-agy").classList.toggle("active", state.view === "agy");
    document.getElementById("btn-vp-desktop").classList.toggle("active", !state.phone);
    document.getElementById("btn-vp-phone").classList.toggle("active", state.phone);
    document.getElementById("btn-toggle-kb").textContent = "Mock KB: " + (state.kbShown ? "Shown" : "Hidden");
    updateUrl();
  }

  document.getElementById("viewport").addEventListener("click", function (ev) {
    var nav = ev.target.closest("[data-nav]");
    if (nav) {
      var target = nav.getAttribute("data-nav");
      if (target === "dash" || target === "agy") {
        state.view = target;
        state.dockOpen = false;
        render();
      }
      return;
    }
    var act = ev.target.closest("[data-action]");
    if (act) {
      var name = act.getAttribute("data-action");
      if (name === "lang") state.lang = state.lang === "en" ? "th" : "en";
      else if (name === "kb") state.kbShown = !state.kbShown;
      else if (name === "drawer") state.drawerOpen = !state.drawerOpen;
      else if (name === "dock") state.dockOpen = !state.dockOpen;
      render();
    }
  });

  document.getElementById("btn-view-dash").addEventListener("click", function () { state.view = "dash"; render(); });
  document.getElementById("btn-view-agy").addEventListener("click", function () { state.view = "agy"; render(); });
  document.getElementById("btn-vp-desktop").addEventListener("click", function () { state.phone = false; render(); });
  document.getElementById("btn-vp-phone").addEventListener("click", function () { state.phone = true; render(); });
  document.getElementById("btn-toggle-kb").addEventListener("click", function () { state.kbShown = !state.kbShown; render(); });

  function step(delta) {
    idx = (idx + delta + VARIANTS.length) % VARIANTS.length;
    render();
  }
  document.getElementById("prev-var").addEventListener("click", function () { step(-1); });
  document.getElementById("next-var").addEventListener("click", function () { step(1); });
  document.addEventListener("keydown", function (ev) {
    var tag = (ev.target && ev.target.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea" || (ev.target && ev.target.isContentEditable)) return;
    if (ev.key === "ArrowLeft") step(-1);
    else if (ev.key === "ArrowRight") step(1);
  });

  render();
})();
</script>
</body>
</html>
"""


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        body = HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return


def main() -> None:
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer((HOST, PORT), Handler) as httpd:
        print(f"Prototype #33 running at http://{HOST}:{PORT}/?variant=A", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
