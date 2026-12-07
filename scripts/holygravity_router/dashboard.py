"""Variant A Dashboard renderer for the HolyGravity terminal router (GET /)."""
from __future__ import annotations

from html import escape

from .chrome import (
    mission_control_css,
    render_i18n_script,
    render_mission_control_bar,
)
from .i18n import DEFAULT_LANG, translate

DASHBOARD_MARKER = "hg-dashboard"
CHECKLIST_COLLAPSE_STORAGE_KEY = "holygravity.checklist.collapsed"


def _dashboard_css() -> str:
    return (
        ":root{"
        "--bg:#0f1117;--surface:#171a23;--surface-2:#1f2432;--border:#2a3042;"
        "--text:#e8ecf5;--muted:#94a0b8;--accent:#6c8cff;--accent-2:#4f6ef7;"
        "--ok:#22c55e;--warn:#f59e0b;--err:#ef4444;--radius:10px;"
        "--font:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Noto Sans Thai',sans-serif;"
        "--mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
        "}"
        "*{box-sizing:border-box}"
        "html,body{margin:0;padding:0;min-height:100%;background:var(--bg);color:var(--text);font-family:var(--font)}"
        "a,button{font:inherit;color:inherit}"
        ".hg-dash-main{"
        "max-width:1120px;width:100%;margin:0 auto;"
        "padding:18px 16px 40px;display:flex;flex-direction:column;gap:16px"
        "}"
        ".hg-card{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);padding:16px}"
        ".hg-card-head{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:12px}"
        ".hg-card-title{margin:0;font-size:15px;font-weight:600;display:flex;align-items:center;gap:8px}"
        ".hg-card-head-right{display:flex;align-items:center;gap:8px;flex-wrap:wrap}"
        ".hg-badge{display:inline-flex;align-items:center;gap:6px;font-size:12px;padding:3px 9px;border-radius:999px;border:1px solid var(--border);background:var(--surface-2);color:var(--muted)}"
        ".hg-badge.ok{border-color:rgba(34,197,94,.45);background:rgba(34,197,94,.14);color:#bbf7d0}"
        ".hg-badge.warn{border-color:rgba(245,158,11,.45);background:rgba(245,158,11,.14);color:#fde68a}"
        ".hg-badge.err{border-color:rgba(239,68,68,.45);background:rgba(239,68,68,.14);color:#fecaca}"
        ".hg-dot{width:8px;height:8px;border-radius:50%;display:inline-block;flex-shrink:0}"
        ".hg-dot.ok{background:var(--ok)}"
        ".hg-dot.warn{background:var(--warn)}"
        ".hg-dot.err{background:var(--err)}"
        ".hg-dot.muted{background:var(--muted)}"
        ".hg-btn{"
        "display:inline-flex;align-items:center;justify-content:center;gap:6px;"
        "padding:8px 14px;border-radius:8px;border:1px solid var(--border);"
        "background:var(--surface-2);color:var(--text);cursor:pointer;"
        "font-size:13px;font-weight:500;text-decoration:none;white-space:nowrap;"
        "touch-action:manipulation;-webkit-tap-highlight-color:transparent"
        "}"
        ".hg-btn:hover{border-color:var(--accent);background:#262c3d}"
        ".hg-btn:disabled{opacity:.6;cursor:wait}"
        ".hg-btn.primary{background:var(--accent-2);border-color:var(--accent);color:#fff;font-weight:600}"
        ".hg-btn.primary:hover{background:#5d7bf9}"
        ".hg-btn.sm{padding:5px 10px;font-size:12px}"
        ".hg-btn.xs{padding:4px 8px;font-size:11.5px;border-radius:6px}"
        ".hg-muted{color:var(--muted)}"
        ".hg-mono{font-family:var(--mono)}"
        ".hg-checklist{border-color:rgba(245,158,11,.45);background:rgba(245,158,11,.06);transition:border-color .15s,background .15s}"
        ".hg-checklist.is-ready{border-color:rgba(34,197,94,.45);background:rgba(34,197,94,.08)}"
        ".hg-checklist.is-collapsed .hg-card-head{margin-bottom:0;cursor:pointer}"
        ".hg-checklist.is-ready.is-collapsed{padding:10px 14px;border-radius:999px}"
        ".hg-checklist.is-ready.is-collapsed:hover{border-color:rgba(34,197,94,.75);background:rgba(34,197,94,.12)}"
        ".hg-checklist-body[hidden]{display:none}"
        ".hg-check-row{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;padding:10px 0;border-top:1px solid rgba(255,255,255,.08);font-size:13px}"
        ".hg-check-row:first-child{border-top:none;padding-top:2px}"
        ".hg-check-copy{min-width:0;flex:1 1 auto}"
        ".hg-check-label{display:flex;align-items:center;flex-wrap:wrap;gap:6px;font-weight:600;margin-bottom:3px}"
        ".hg-tag{font-size:11px;font-weight:500;padding:1px 6px;border-radius:999px;border:1px solid var(--border);background:var(--surface-2);color:var(--muted)}"
        ".hg-check-meta{font-family:var(--mono);font-size:11px;color:#c7d2fe;background:rgba(108,140,255,.12);border:1px solid rgba(108,140,255,.25);padding:1px 6px;border-radius:6px;max-width:100%;overflow:hidden;text-overflow:ellipsis}"
        ".hg-check-hint{font-size:12px;color:var(--muted);line-height:1.45}"
        ".hg-check-warn-note{font-size:12px;color:#fde68a;margin-top:4px;line-height:1.4}"
        ".hg-check-cmd-wrap{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-top:6px}"
        ".hg-check-cmd{font-family:var(--mono);font-size:11px;background:rgba(0,0,0,.35);border:1px solid var(--border);border-radius:6px;padding:4px 8px;color:#dbeafe;word-break:break-all}"
        ".hg-check-actions{display:flex;align-items:center;gap:6px;flex-wrap:wrap;flex-shrink:0}"
        ".hg-hero{"
        "display:flex;flex-wrap:wrap;gap:16px;align-items:center;justify-content:space-between;"
        "background:linear-gradient(135deg,#1a2340,#161b2a);"
        "border:1px solid #304170;border-radius:var(--radius);padding:20px"
        "}"
        ".hg-hero-copy{flex:1 1 320px;min-width:0}"
        ".hg-hero-title{margin:0 0 6px;font-size:20px;line-height:1.25}"
        ".hg-hero-sub{margin:0;font-size:13px;line-height:1.5;color:var(--muted)}"
        ".hg-hero-actions{display:flex;flex-direction:column;gap:8px;align-items:flex-end}"
        ".hg-hero-primary{display:flex;flex-wrap:wrap;gap:8px}"
        ".hg-hero-secondary{display:flex;flex-wrap:wrap;gap:6px}"
        ".hg-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}"
        ".hg-empty{background:var(--surface-2);border:1px dashed var(--border);border-radius:8px;padding:16px;display:flex;flex-direction:column;gap:8px}"
        ".hg-empty-title{font-size:13px;font-weight:600}"
        ".hg-empty-body{font-size:12px;line-height:1.5;color:var(--muted)}"
        ".hg-empty-actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:4px}"
        ".hg-project-list{display:flex;flex-direction:column;gap:10px}"
        ".hg-project-card{background:var(--surface-2);border:1px solid var(--border);border-radius:8px;padding:12px;display:flex;flex-direction:column;gap:9px}"
        ".hg-project-head{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}"
        ".hg-project-name{font-family:var(--mono);font-size:13.5px;font-weight:600;color:#dbeafe;text-decoration:none;display:inline-flex;align-items:center;gap:6px;min-width:0;word-break:break-word}"
        ".hg-project-name:hover{color:#fff;text-decoration:underline}"
        ".hg-project-meta-slot{display:inline-flex;align-items:center;gap:6px;flex-wrap:wrap}"
        ".hg-project-meta-slot:empty{display:none}"
        ".hg-project-actions{display:flex;align-items:center;gap:6px;flex-wrap:wrap}"
        ".hg-project-slot-actions{display:inline-flex;align-items:center;gap:6px;flex-wrap:wrap}"
        ".hg-project-slot-actions:empty{display:none}"
        ".hg-zip-env-toggle{display:inline-flex;align-items:center;gap:5px;padding:3px 7px;border-radius:6px;border:1px solid var(--border);background:rgba(0,0,0,.22);color:var(--muted);font-size:11.5px;cursor:pointer;user-select:none;white-space:nowrap}"
        ".hg-zip-env-toggle:hover{border-color:var(--accent);color:var(--text)}"
        ".hg-zip-env-toggle input{margin:0;accent-color:var(--accent);cursor:pointer}"
        "@media (max-width:760px){"
        ".hg-dash-main{padding:12px 10px 28px;gap:12px}"
        ".hg-grid{grid-template-columns:1fr}"
        ".hg-hero{padding:16px}"
        ".hg-hero-actions{align-items:stretch;width:100%}"
        ".hg-hero-primary .hg-btn{flex:1 1 auto}"
        ".hg-check-row{flex-direction:column;align-items:flex-start}"
        "}"
    )


def _dashboard_script() -> str:
    return (
        "<script>\n"
        "(function () {\n"
        '  var COLLAPSE_KEY = "' + CHECKLIST_COLLAPSE_STORAGE_KEY + '";\n'
        '  var section = document.getElementById("hg-checklist-slot");\n'
        '  var head = document.getElementById("hg-checklist-head");\n'
        '  var body = document.getElementById("hg-checklist-body");\n'
        '  var toggle = document.getElementById("hg-checklist-toggle");\n'
        '  var recheck = document.getElementById("hg-checklist-recheck");\n'
        '  var summary = document.getElementById("hg-checklist-summary");\n'
        '  var pillDot = document.getElementById("hg-checklist-pill-dot");\n'
        "  if (!section || !body || !toggle) return;\n"
        "  var collapsed = false;\n"
        "  var userToggled = false;\n"
        "  var lastPayload = null;\n"
        "  var loadFailed = false;\n"
        "  var loading = false;\n"
        '  try { collapsed = localStorage.getItem(COLLAPSE_KEY) === "1"; } catch (e) {}\n'
        "  function t(key) {\n"
        '    if (window.HolyGravityI18n && typeof window.HolyGravityI18n.t === "function") {\n'
        "      return window.HolyGravityI18n.t(key);\n"
        "    }\n"
        "    return key;\n"
        "  }\n"
        "  function copyText(text, btn) {\n"
        "    function markCopied() {\n"
        '      btn.textContent = t("checklist.copied");\n'
        '      btn.setAttribute("data-hg-copied", "1");\n'
        "      if (btn._hgCopyTimer) clearTimeout(btn._hgCopyTimer);\n"
        "      btn._hgCopyTimer = setTimeout(function () {\n"
        "        btn._hgCopyTimer = null;\n"
        '        btn.removeAttribute("data-hg-copied");\n'
        '        btn.textContent = t("checklist.copy");\n'
        "      }, 1800);\n"
        "    }\n"
        "    function fallbackCopy() {\n"
        '      if (!document.body || typeof document.execCommand !== "function") return;\n'
        '      var ta = document.createElement("textarea");\n'
        "      ta.value = text;\n"
        '      ta.setAttribute("readonly", "");\n'
        '      if (ta.style) { ta.style.position = "fixed"; ta.style.opacity = "0"; }\n'
        "      document.body.appendChild(ta);\n"
        '      if (typeof ta.select === "function") ta.select();\n'
        "      var ok = false;\n"
        '      try { ok = Boolean(document.execCommand("copy")); } catch (e) {}\n'
        '      if (ta.parentNode && typeof ta.parentNode.removeChild === "function") ta.parentNode.removeChild(ta);\n'
        "      if (ok) markCopied();\n"
        "    }\n"
        "    if (window.navigator && window.navigator.clipboard && typeof window.navigator.clipboard.writeText === \"function\") {\n"
        "      Promise.resolve(window.navigator.clipboard.writeText(text)).then(markCopied, fallbackCopy);\n"
        "      return;\n"
        "    }\n"
        "    fallbackCopy();\n"
        "  }\n"
        "  function renderCollapse() {\n"
        "    body.hidden = collapsed;\n"
        '    section.classList.toggle("is-collapsed", collapsed);\n'
        '    toggle.setAttribute("aria-expanded", String(!collapsed));\n'
        '    var key = collapsed ? "checklist.show" : "checklist.hide";\n'
        '    toggle.setAttribute("data-i18n", key);\n'
        "    toggle.textContent = t(key);\n"
        "  }\n"
        "  function renderSummary() {\n"
        "    if (recheck) {\n"
        "      recheck.disabled = loading;\n"
        '      var rKey = loading ? "checklist.rechecking" : "checklist.recheck";\n'
        '      recheck.setAttribute("data-i18n", rKey);\n'
        "      recheck.textContent = t(rKey);\n"
        "    }\n"
        "    if (!summary) return;\n"
        "    if (loading && !lastPayload) {\n"
        '      summary.className = "hg-badge";\n'
        '      summary.setAttribute("data-i18n", "checklist.summaryChecking");\n'
        '      summary.textContent = t("checklist.summaryChecking");\n'
        "      return;\n"
        "    }\n"
        "    if (loadFailed) {\n"
        '      section.classList.remove("is-ready");\n'
        '      section.setAttribute("data-hg-ready", "0");\n'
        '      if (pillDot) pillDot.className = "hg-dot err";\n'
        '      summary.className = "hg-badge err";\n'
        '      summary.setAttribute("data-i18n", "checklist.summaryError");\n'
        '      summary.textContent = t("checklist.summaryError");\n'
        "      return;\n"
        "    }\n"
        "    if (!lastPayload) {\n"
        '      summary.className = "hg-badge";\n'
        '      summary.setAttribute("data-i18n", "checklist.summaryDefault");\n'
        '      summary.textContent = t("checklist.summaryDefault");\n'
        "      return;\n"
        "    }\n"
        "    var ready = isRequiredReady(lastPayload);\n"
        '    section.classList.toggle("is-ready", ready);\n'
        '    section.setAttribute("data-hg-ready", ready ? "1" : "0");\n'
        '    if (pillDot) pillDot.className = "hg-dot " + (ready ? "ok" : "warn");\n'
        '    summary.className = "hg-badge " + (ready ? "ok" : "warn");\n'
        '    var sKey = ready ? "checklist.summaryReady" : "checklist.summaryNeedsSetup";\n'
        '    summary.setAttribute("data-i18n", sKey);\n'
        "    summary.textContent = t(sKey);\n"
        "  }\n"
        "  function isRequiredReady(payload) {\n"
        "    if (!payload) return false;\n"
        '    if (typeof payload.required_ready === "boolean") return payload.required_ready;\n'
        "    var checks = payload.checks || {};\n"
        '    return Boolean(checks.agy && checks.agy.status === "ok" && checks.postgres && checks.postgres.status === "ok");\n'
        "  }\n"
        "  function buildAction(href, labelKey, opts) {\n"
        '    var link = document.createElement("a");\n'
        '    link.className = opts && opts.primary ? "hg-btn primary sm" : "hg-btn sm";\n'
        '    link.setAttribute("href", href);\n'
        "    if (opts && opts.external) {\n"
        '      link.setAttribute("target", "_blank");\n'
        '      link.setAttribute("rel", "noopener noreferrer");\n'
        "    }\n"
        '    var span = document.createElement("span");\n'
        '    span.setAttribute("data-i18n", labelKey);\n'
        "    span.textContent = t(labelKey);\n"
        "    link.appendChild(span);\n"
        "    if (opts && opts.external) {\n"
        '      var ext = document.createElement("span");\n'
        '      ext.setAttribute("aria-hidden", "true");\n'
        '      ext.textContent = " ↗";\n'
        "      link.appendChild(ext);\n"
        "    }\n"
        "    return link;\n"
        "  }\n"
        "  function buildCommandBox(cmd) {\n"
        '    var wrap = document.createElement("div");\n'
        '    wrap.className = "hg-check-cmd-wrap";\n'
        '    var code = document.createElement("code");\n'
        '    code.className = "hg-check-cmd";\n'
        "    code.textContent = cmd;\n"
        '    var copyBtn = document.createElement("button");\n'
        '    copyBtn.setAttribute("type", "button");\n'
        '    copyBtn.className = "hg-btn sm hg-copy-btn";\n'
        '    copyBtn.setAttribute("data-hg-copy-cmd", cmd);\n'
        '    copyBtn.textContent = t("checklist.copy");\n'
        '    copyBtn.addEventListener("click", function (ev) {\n'
        '      if (ev && typeof ev.stopPropagation === "function") ev.stopPropagation();\n'
        "      copyText(cmd, copyBtn);\n"
        "    });\n"
        "    wrap.appendChild(code);\n"
        "    wrap.appendChild(copyBtn);\n"
        "    return wrap;\n"
        "  }\n"
        "  function describeCheck(id, item) {\n"
        "    var st = (item && item.status) || \"error\";\n"
        "    var dc = (item && item.detail_code) || \"\";\n"
        '    var info = { id: id, status: st, required: false, dot: "warn", titleKey: "checklist.item." + id + ".name", hintKey: "checklist.item.genericError", meta: "", warnKey: "", cmd: "", actions: [] };\n'
        '    if (id === "agy") {\n'
        "      info.required = true;\n"
        '      if (st === "ok") {\n'
        '        info.dot = "ok";\n'
        '        if (item.mode === "gemini_api_key") info.hintKey = "checklist.item.agy.okApiKey";\n'
        '        else if (item.mode === "adc") info.hintKey = "checklist.item.agy.okAdc";\n'
        '        else info.hintKey = "checklist.item.agy.okOauth";\n'
        '        if (item.mode) info.meta = item.mode;\n'
        '        if (item.permissions_warning === "permissions_too_open") {\n'
        '          info.warnKey = "checklist.item.agy.permWarn";\n'
        '          info.cmd = "chmod 600 ~/.gemini/antigravity-cli/antigravity-oauth-token";\n'
        '        } else if (item.warning_code === "gemini_api_key_ignored_without_provider") {\n'
        '          info.warnKey = "checklist.item.agy.mismatchWarn";\n'
        "        }\n"
        '        info.actions.push({ href: "/agy", labelKey: "checklist.agyAction", primary: false });\n'
        '      } else if (st === "corrupted") {\n'
        '        info.dot = "err";\n'
        '        info.hintKey = dc === "token_null_race" ? "checklist.item.agy.corruptedRace" : "checklist.item.agy.corrupted";\n'
        '        info.cmd = "rm -f ~/.gemini/antigravity-cli/antigravity-oauth-token";\n'
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction", primary: false });\n'
        '        info.actions.push({ href: "/agy", labelKey: "checklist.agyAction", primary: true });\n'
        '      } else if (st === "misconfigured") {\n'
        '        info.dot = "err";\n'
        '        if (dc === "missing_gemini_api_key") info.hintKey = "checklist.item.agy.missingGeminiKey";\n'
        '        else if (dc === "gemini_api_key_ignored_without_provider") info.hintKey = "checklist.item.agy.ignoredGeminiKey";\n'
        '        else if (dc === "adc_credentials_missing_or_invalid") info.hintKey = "checklist.item.agy.adcMissing";\n'
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction", primary: false });\n'
        '        info.actions.push({ href: "/agy", labelKey: "checklist.agyAction", primary: true });\n'
        '      } else if (st === "expired") {\n'
        '        info.dot = "warn";\n'
        '        info.hintKey = "checklist.item.agy.expired";\n'
        '        info.actions.push({ href: "/agy", labelKey: "checklist.agyAction", primary: true });\n'
        '      } else if (st === "unconfigured") {\n'
        '        info.dot = "warn";\n'
        '        info.hintKey = "checklist.item.agy.missing";\n'
        '        info.actions.push({ href: "/agy", labelKey: "checklist.agyAction", primary: true });\n'
        "      } else {\n"
        '        info.dot = "err";\n'
        '        info.hintKey = "checklist.item.genericError";\n'
        '        info.actions.push({ href: "/agy", labelKey: "checklist.agyAction", primary: true });\n'
        "      }\n"
        '      if (!info.warnKey && item && item.warning_code === "gemini_api_key_ignored_without_provider" && dc !== "gemini_api_key_ignored_without_provider") {\n'
        '        info.warnKey = "checklist.item.agy.mismatchWarn";\n'
        "      }\n"
        '    } else if (id === "postgres") {\n'
        "      info.required = true;\n"
        "      if (item && item.host) {\n"
        '        info.meta = item.host + (item.port ? ":" + item.port : "") + (item.database ? "/" + item.database : "");\n'
        "      }\n"
        '      if (st === "ok") {\n'
        '        info.dot = "ok";\n'
        '        info.hintKey = "checklist.item.postgres.ok";\n'
        '        info.actions.push({ href: "/database", labelKey: "checklist.dbAction", external: true });\n'
        '      } else if (st === "unconfigured") {\n'
        '        info.dot = "warn";\n'
        '        info.hintKey = "checklist.item.postgres.unconfigured";\n'
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction" });\n'
        '      } else if (st === "starting") {\n'
        '        info.dot = "warn";\n'
        '        info.hintKey = "checklist.item.postgres.starting";\n'
        '        info.actions.push({ href: "/database", labelKey: "checklist.dbAction", external: true });\n'
        '      } else if (st === "timeout") {\n'
        '        info.dot = "err";\n'
        '        info.hintKey = "checklist.item.postgres.timeout";\n'
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction" });\n'
        '      } else if (st === "misconfigured") {\n'
        '        info.dot = "err";\n'
        '        info.hintKey = "checklist.item.postgres.misconfigured";\n'
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction" });\n'
        '      } else if (st === "unreachable") {\n'
        '        info.dot = "err";\n'
        '        info.hintKey = "checklist.item.postgres.unreachable";\n'
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction" });\n'
        '        info.actions.push({ href: "/database", labelKey: "checklist.dbAction", external: true });\n'
        "      } else {\n"
        '        info.dot = "err";\n'
        '        info.hintKey = "checklist.item.genericError";\n'
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction" });\n'
        "      }\n"
        '    } else if (id === "gh") {\n'
        "      var hostList = item && Array.isArray(item.hosts) ? item.hosts : [];\n"
        "      if (hostList.length > 0) {\n"
        '        info.meta = hostList[0] + (item.user ? " (@" + item.user + ")" : "");\n'
        "      }\n"
        '      if (st === "ok") {\n'
        '        info.dot = "ok";\n'
        '        info.hintKey = item.source === "env" ? "checklist.item.gh.okEnv" : "checklist.item.gh.okHosts";\n'
        '      } else if (st === "warning") {\n'
        '        info.dot = "warn";\n'
        '        info.hintKey = "checklist.item.gh.keyring";\n'
        '        info.cmd = "gh auth login";\n'
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction" });\n'
        '      } else if (st === "corrupted") {\n'
        '        info.dot = "err";\n'
        '        info.hintKey = "checklist.item.gh.corrupted";\n'
        '        info.cmd = "gh auth login";\n'
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction" });\n'
        '      } else if (st === "unconfigured") {\n'
        '        info.dot = "muted";\n'
        '        info.hintKey = "checklist.item.gh.missing";\n'
        '        info.cmd = "gh auth login";\n'
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction" });\n'
        "      } else {\n"
        '        info.dot = "err";\n'
        '        info.hintKey = "checklist.item.genericError";\n'
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction" });\n'
        "      }\n"
        '    } else if (id === "git") {\n'
        "      if (item && (item.name || item.email)) {\n"
        '        info.meta = (item.name || "") + (item.email ? " <" + item.email + ">" : "");\n'
        "      }\n"
        '      var persistCmd = \'mkdir -p ~/.config/git && git config --file ~/.config/git/config user.name "Your Name" && git config --file ~/.config/git/config user.email "you@example.com"\';\n'
        '      if (st === "ok" && item && item.persisted === true) {\n'
        '        info.dot = "ok";\n'
        '        info.hintKey = "checklist.item.git.ok";\n'
        '      } else if (st === "ok") {\n'
        '        info.dot = "warn";\n'
        '        info.hintKey = "checklist.item.git.ephemeral";\n'
        "        info.cmd = persistCmd;\n"
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction" });\n'
        '      } else if (st === "placeholder") {\n'
        '        info.dot = "warn";\n'
        '        info.hintKey = "checklist.item.git.placeholder";\n'
        "        info.cmd = persistCmd;\n"
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction" });\n'
        '      } else if (st === "unconfigured") {\n'
        '        info.dot = "warn";\n'
        '        info.hintKey = "checklist.item.git.missing";\n'
        "        info.cmd = persistCmd;\n"
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction" });\n'
        "      } else {\n"
        '        info.dot = "err";\n'
        '        info.hintKey = "checklist.item.git.error";\n'
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction" });\n'
        "      }\n"
        '    } else if (id === "docker") {\n'
        '      if (item && item.api_version) info.meta = "API " + item.api_version;\n'
        '      if (st === "ok") {\n'
        '        info.dot = "ok";\n'
        '        info.hintKey = "checklist.item.docker.ok";\n'
        '      } else if (st === "unmounted") {\n'
        '        info.dot = "muted";\n'
        '        info.hintKey = "checklist.item.docker.unmounted";\n'
        '      } else if (st === "permission_denied") {\n'
        '        info.dot = "warn";\n'
        '        info.hintKey = "checklist.item.docker.permDenied";\n'
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction" });\n'
        '      } else if (st === "external_host") {\n'
        '        info.dot = "muted";\n'
        '        info.hintKey = "checklist.item.docker.external";\n'
        "      } else {\n"
        '        info.dot = "warn";\n'
        '        info.hintKey = "checklist.item.docker.unreachable";\n'
        '        info.actions.push({ href: "/shell", labelKey: "checklist.gitAction" });\n'
        "      }\n"
        "    }\n"
        "    return info;\n"
        "  }\n"
        "  function renderChecks(payload) {\n"
        '    body.textContent = "";\n'
        "    if (!payload || !payload.checks) {\n"
        '      var errRow = document.createElement("div");\n'
        '      errRow.className = "hg-check-row";\n'
        '      var errCopy = document.createElement("div");\n'
        '      errCopy.className = "hg-check-hint";\n'
        '      errCopy.textContent = t("checklist.loadError");\n'
        "      errRow.appendChild(errCopy);\n"
        "      body.appendChild(errRow);\n"
        "      return;\n"
        "    }\n"
        '    var order = ["agy", "postgres", "gh", "git", "docker"];\n'
        "    for (var i = 0; i < order.length; i++) {\n"
        "      var id = order[i];\n"
        "      var desc = describeCheck(id, payload.checks[id]);\n"
        '      var row = document.createElement("div");\n'
        '      row.className = "hg-check-row";\n'
        '      row.setAttribute("data-hg-check", id);\n'
        '      row.setAttribute("data-hg-status", desc.status);\n'
        '      var copy = document.createElement("div");\n'
        '      copy.className = "hg-check-copy";\n'
        '      var label = document.createElement("div");\n'
        '      label.className = "hg-check-label";\n'
        '      var dot = document.createElement("span");\n'
        '      dot.className = "hg-dot " + desc.dot;\n'
        '      dot.setAttribute("aria-hidden", "true");\n'
        '      var nameEl = document.createElement("span");\n'
        '      nameEl.setAttribute("data-i18n", desc.titleKey);\n'
        "      nameEl.textContent = t(desc.titleKey);\n"
        '      var tag = document.createElement("span");\n'
        '      tag.className = "hg-tag";\n'
        '      var tagKey = desc.required ? "checklist.requiredTag" : "checklist.optionalTag";\n'
        '      tag.setAttribute("data-i18n", tagKey);\n'
        "      tag.textContent = t(tagKey);\n"
        "      label.appendChild(dot);\n"
        "      label.appendChild(nameEl);\n"
        "      label.appendChild(tag);\n"
        "      if (desc.meta) {\n"
        '        var metaEl = document.createElement("span");\n'
        '        metaEl.className = "hg-check-meta";\n'
        "        metaEl.textContent = desc.meta;\n"
        "        label.appendChild(metaEl);\n"
        "      }\n"
        "      copy.appendChild(label);\n"
        '      var hint = document.createElement("div");\n'
        '      hint.className = "hg-check-hint";\n'
        '      hint.setAttribute("data-i18n", desc.hintKey);\n'
        "      hint.textContent = t(desc.hintKey);\n"
        "      copy.appendChild(hint);\n"
        "      if (desc.warnKey) {\n"
        '        var warnEl = document.createElement("div");\n'
        '        warnEl.className = "hg-check-warn-note";\n'
        '        warnEl.setAttribute("data-i18n", desc.warnKey);\n'
        "        warnEl.textContent = t(desc.warnKey);\n"
        "        copy.appendChild(warnEl);\n"
        "      }\n"
        "      if (desc.cmd) {\n"
        "        copy.appendChild(buildCommandBox(desc.cmd));\n"
        "      }\n"
        "      row.appendChild(copy);\n"
        "      if (desc.actions.length > 0) {\n"
        '        var actWrap = document.createElement("div");\n'
        '        actWrap.className = "hg-check-actions";\n'
        "        for (var j = 0; j < desc.actions.length; j++) {\n"
        "          var a = desc.actions[j];\n"
        "          actWrap.appendChild(buildAction(a.href, a.labelKey, a));\n"
        "        }\n"
        "        row.appendChild(actWrap);\n"
        "      }\n"
        "      body.appendChild(row);\n"
        "    }\n"
        "  }\n"
        "  function loadStatus(forceRefresh) {\n"
        '    if (typeof window.fetch !== "function" || loading) return;\n'
        "    loading = true;\n"
        "    loadFailed = false;\n"
        "    renderSummary();\n"
        '    var url = forceRefresh ? "/api/status?refresh=1" : "/api/status";\n'
        '    window.fetch(url, { credentials: "same-origin", cache: "no-store" })\n'
        "      .then(function (resp) {\n"
        '        if (!resp || !resp.ok) throw new Error("status_http_error");\n'
        "        return resp.json();\n"
        "      })\n"
        "      .then(function (payload) {\n"
        "        loading = false;\n"
        "        loadFailed = false;\n"
        "        lastPayload = payload;\n"
        "        if (!userToggled) {\n"
        "          collapsed = isRequiredReady(payload);\n"
        "        }\n"
        "        renderSummary();\n"
        "        renderChecks(payload);\n"
        "        renderCollapse();\n"
        "      })\n"
        "      .catch(function () {\n"
        "        loading = false;\n"
        "        loadFailed = true;\n"
        "        if (!userToggled) collapsed = false;\n"
        "        renderSummary();\n"
        "        renderChecks(null);\n"
        "        renderCollapse();\n"
        "      });\n"
        "  }\n"
        '  toggle.addEventListener("click", function (ev) {\n'
        '    if (ev && typeof ev.stopPropagation === "function") ev.stopPropagation();\n'
        "    userToggled = true;\n"
        "    collapsed = !collapsed;\n"
        '    try { localStorage.setItem(COLLAPSE_KEY, collapsed ? "1" : "0"); } catch (e) {}\n'
        "    renderCollapse();\n"
        "  });\n"
        "  if (head) {\n"
        '    head.addEventListener("click", function () {\n'
        "      if (!collapsed) return;\n"
        "      userToggled = true;\n"
        "      collapsed = false;\n"
        '      try { localStorage.setItem(COLLAPSE_KEY, "0"); } catch (e) {}\n'
        "      renderCollapse();\n"
        "    });\n"
        "  }\n"
        "  if (recheck) {\n"
        '    recheck.addEventListener("click", function (ev) {\n'
        '      if (ev && typeof ev.stopPropagation === "function") ev.stopPropagation();\n'
        "      loadStatus(true);\n"
        "    });\n"
        "  }\n"
        '  if (window.HolyGravityI18n && typeof window.HolyGravityI18n.subscribe === "function") {\n'
        "    window.HolyGravityI18n.subscribe(function () {\n"
        "      renderSummary();\n"
        "      if (loadFailed) renderChecks(null);\n"
        "      else if (lastPayload) renderChecks(lastPayload);\n"
        "      renderCollapse();\n"
        "    });\n"
        "  }\n"
        "  renderSummary();\n"
        "  renderCollapse();\n"
        "  loadStatus(false);\n"
        "})();\n"
        "(function () {\n"
        '  var projectsSection = document.getElementById("hg-projects-slot");\n'
        '  var projectsListEl = document.getElementById("hg-projects-list");\n'
        '  var projectsBadge = projectsSection ? projectsSection.querySelector("[data-hg-slot=\\"projects-badge\\"]") : null;\n'
        '  var projectsRefresh = document.getElementById("hg-projects-refresh");\n'
        "  if (!projectsSection || !projectsListEl) return;\n"
        "  var projectsData = null;\n"
        "  var projectsFailed = false;\n"
        "  var projectsLoading = false;\n"
        "  var includeEnvByPath = {};\n"
        "  function t(key) {\n"
        '    if (window.HolyGravityI18n && typeof window.HolyGravityI18n.t === "function") {\n'
        "      return window.HolyGravityI18n.t(key);\n"
        "    }\n"
        "    return key;\n"
        "  }\n"
        "  function zipUrlFor(projectPath, includeEnv) {\n"
        '    return "/api/files/zip?path=" + encodeURIComponent(projectPath || "") + "&include_env=" + (includeEnv ? "1" : "0");\n'
        "  }\n"
        "  function filesUrlFor(projectPath) {\n"
        '    return "/files?path=" + encodeURIComponent(projectPath || "");\n'
        "  }\n"
        "  function filterProjects(payload) {\n"
        "    if (!payload || !Array.isArray(payload.entries)) return [];\n"
        "    var out = [];\n"
        "    for (var i = 0; i < payload.entries.length; i++) {\n"
        "      var entry = payload.entries[i];\n"
        '      if (!entry || entry.type !== "dir") continue;\n'
        '      if (entry.is_hidden || typeof entry.name !== "string" || !entry.name || entry.name.charAt(0) === ".") continue;\n'
        "      out.push(entry);\n"
        "    }\n"
        "    return out;\n"
        "  }\n"
        "  function renderProjectsBadge() {\n"
        "    if (!projectsBadge) return;\n"
        "    if (projectsData && projectsData.length > 0) {\n"
        '      projectsBadge.removeAttribute("data-i18n");\n'
        '      projectsBadge.textContent = "/workspace (" + projectsData.length + ")";\n'
        "    } else {\n"
        '      projectsBadge.setAttribute("data-i18n", "projects.badgeReady");\n'
        '      projectsBadge.textContent = t("projects.badgeReady");\n'
        "    }\n"
        "  }\n"
        "  function renderProjects() {\n"
        "    renderProjectsBadge();\n"
        '    projectsListEl.textContent = "";\n'
        "    if (projectsFailed) {\n"
        '      var errBox = document.createElement("div");\n'
        '      errBox.className = "hg-empty";\n'
        '      var errTitle = document.createElement("div");\n'
        '      errTitle.className = "hg-empty-title";\n'
        '      errTitle.textContent = t("projects.loadError");\n'
        '      var errActions = document.createElement("div");\n'
        '      errActions.className = "hg-empty-actions";\n'
        '      var retryBtn = document.createElement("button");\n'
        '      retryBtn.setAttribute("type", "button");\n'
        '      retryBtn.className = "hg-btn sm";\n'
        '      retryBtn.setAttribute("data-hg-action", "retry-projects");\n'
        '      retryBtn.textContent = t("projects.retry");\n'
        '      retryBtn.addEventListener("click", loadProjects);\n'
        "      errActions.appendChild(retryBtn);\n"
        "      errBox.appendChild(errTitle);\n"
        "      errBox.appendChild(errActions);\n"
        "      projectsListEl.appendChild(errBox);\n"
        "      return;\n"
        "    }\n"
        "    if (!projectsData || projectsData.length === 0) {\n"
        '      var emptyBox = document.createElement("div");\n'
        '      emptyBox.className = "hg-empty";\n'
        '      var emptyTitle = document.createElement("div");\n'
        '      emptyTitle.className = "hg-empty-title";\n'
        '      emptyTitle.setAttribute("data-i18n", "projects.emptyTitle");\n'
        '      emptyTitle.textContent = t("projects.emptyTitle");\n'
        '      var emptyBody = document.createElement("div");\n'
        '      emptyBody.className = "hg-empty-body";\n'
        '      emptyBody.setAttribute("data-i18n", "projects.emptyBody");\n'
        '      emptyBody.textContent = t("projects.emptyBody");\n'
        '      var emptyActions = document.createElement("div");\n'
        '      emptyActions.className = "hg-empty-actions";\n'
        '      var browseLink = document.createElement("a");\n'
        '      browseLink.className = "hg-btn sm";\n'
        '      browseLink.setAttribute("href", "/files");\n'
        '      var browseIcon = document.createElement("span");\n'
        '      browseIcon.setAttribute("aria-hidden", "true");\n'
        '      browseIcon.textContent = "📁 ";\n'
        '      var browseSpan = document.createElement("span");\n'
        '      browseSpan.setAttribute("data-i18n", "projects.browseFiles");\n'
        '      browseSpan.textContent = t("projects.browseFiles");\n'
        "      browseLink.appendChild(browseIcon);\n"
        "      browseLink.appendChild(browseSpan);\n"
        "      emptyActions.appendChild(browseLink);\n"
        "      emptyBox.appendChild(emptyTitle);\n"
        "      emptyBox.appendChild(emptyBody);\n"
        "      emptyBox.appendChild(emptyActions);\n"
        "      projectsListEl.appendChild(emptyBox);\n"
        "      return;\n"
        "    }\n"
        '    var listWrap = document.createElement("div");\n'
        '    listWrap.className = "hg-project-list";\n'
        "    for (var i = 0; i < projectsData.length; i++) {\n"
        "      (function (project) {\n"
        "        var projectPath = project.path || project.name;\n"
        "        var includeEnv = Boolean(includeEnvByPath[projectPath]);\n"
        '        var card = document.createElement("article");\n'
        '        card.className = "hg-project-card";\n'
        '        card.setAttribute("data-hg-project", project.name);\n'
        '        card.setAttribute("data-hg-project-path", projectPath);\n'
        "\n"
        '        var head = document.createElement("div");\n'
        '        head.className = "hg-project-head";\n'
        '        var nameLink = document.createElement("a");\n'
        '        nameLink.className = "hg-project-name";\n'
        '        nameLink.setAttribute("href", filesUrlFor(projectPath));\n'
        '        var folderIcon = document.createElement("span");\n'
        '        folderIcon.setAttribute("aria-hidden", "true");\n'
        '        folderIcon.textContent = "📁";\n'
        '        var nameText = document.createElement("span");\n'
        "        nameText.textContent = project.name;\n"
        "        nameLink.appendChild(folderIcon);\n"
        "        nameLink.appendChild(nameText);\n"
        '        var metaSlot = document.createElement("span");\n'
        '        metaSlot.className = "hg-project-meta-slot";\n'
        '        metaSlot.setAttribute("data-hg-slot", "project-checkpoint-status");\n'
        "        head.appendChild(nameLink);\n"
        "        head.appendChild(metaSlot);\n"
        "\n"
        '        var actions = document.createElement("div");\n'
        '        actions.className = "hg-project-actions";\n'
        '        var checkpointSlot = document.createElement("span");\n'
        '        checkpointSlot.className = "hg-project-slot-actions";\n'
        '        checkpointSlot.setAttribute("data-hg-slot", "project-checkpoint-actions");\n'
        "        actions.appendChild(checkpointSlot);\n"
        "\n"
        '        var filesLink = document.createElement("a");\n'
        '        filesLink.className = "hg-btn xs";\n'
        '        filesLink.setAttribute("href", filesUrlFor(projectPath));\n'
        '        filesLink.setAttribute("data-hg-action", "open-project-files");\n'
        '        var filesIcon = document.createElement("span");\n'
        '        filesIcon.setAttribute("aria-hidden", "true");\n'
        '        filesIcon.textContent = "📁 ";\n'
        '        var filesLabel = document.createElement("span");\n'
        '        filesLabel.setAttribute("data-i18n", "projects.openFiles");\n'
        '        filesLabel.textContent = t("projects.openFiles");\n'
        "        filesLink.appendChild(filesIcon);\n"
        "        filesLink.appendChild(filesLabel);\n"
        "        actions.appendChild(filesLink);\n"
        "\n"
        '        var zipLink = document.createElement("a");\n'
        '        zipLink.className = "hg-btn primary xs";\n'
        '        zipLink.setAttribute("href", zipUrlFor(projectPath, includeEnv));\n'
        '        zipLink.setAttribute("data-hg-action", "download-zip");\n'
        '        zipLink.setAttribute("data-hg-zip-path", projectPath);\n'
        '        zipLink.setAttribute("title", t("projects.downloadZipTitle"));\n'
        '        var zipIcon = document.createElement("span");\n'
        '        zipIcon.setAttribute("aria-hidden", "true");\n'
        '        zipIcon.textContent = "📦 ";\n'
        '        var zipLabel = document.createElement("span");\n'
        '        zipLabel.setAttribute("data-i18n", "projects.downloadZip");\n'
        '        zipLabel.textContent = t("projects.downloadZip");\n'
        "        zipLink.appendChild(zipIcon);\n"
        "        zipLink.appendChild(zipLabel);\n"
        "        actions.appendChild(zipLink);\n"
        "\n"
        '        var envToggle = document.createElement("label");\n'
        '        envToggle.className = "hg-zip-env-toggle";\n'
        '        envToggle.setAttribute("title", t("projects.includeEnvTitle"));\n'
        '        var envCheck = document.createElement("input");\n'
        '        envCheck.setAttribute("type", "checkbox");\n'
        '        envCheck.className = "hg-zip-env-checkbox";\n'
        '        envCheck.setAttribute("data-hg-action", "toggle-zip-include-env");\n'
        '        envCheck.setAttribute("data-hg-project", project.name);\n'
        "        envCheck.checked = includeEnv;\n"
        '        envCheck.addEventListener("change", function () {\n'
        "          includeEnvByPath[projectPath] = Boolean(envCheck.checked);\n"
        '          zipLink.setAttribute("href", zipUrlFor(projectPath, includeEnvByPath[projectPath]));\n'
        "        });\n"
        '        var envText = document.createElement("span");\n'
        '        envText.setAttribute("data-i18n", "projects.includeEnv");\n'
        '        envText.textContent = t("projects.includeEnv");\n'
        "        envToggle.appendChild(envCheck);\n"
        "        envToggle.appendChild(envText);\n"
        "        actions.appendChild(envToggle);\n"
        "\n"
        "        card.appendChild(head);\n"
        "        card.appendChild(actions);\n"
        "        listWrap.appendChild(card);\n"
        "      })(projectsData[i]);\n"
        "    }\n"
        "    projectsListEl.appendChild(listWrap);\n"
        "  }\n"
        "  function loadProjects() {\n"
        '    if (typeof window.fetch !== "function" || projectsLoading) return;\n'
        "    projectsLoading = true;\n"
        "    if (projectsRefresh) projectsRefresh.disabled = true;\n"
        '    window.fetch("/api/files/list?path=", { credentials: "same-origin", cache: "no-store" })\n'
        "      .then(function (resp) {\n"
        '        if (!resp || !resp.ok) throw new Error("projects_http_error");\n'
        "        return resp.json();\n"
        "      })\n"
        "      .then(function (payload) {\n"
        "        projectsLoading = false;\n"
        "        if (projectsRefresh) projectsRefresh.disabled = false;\n"
        "        if (payload && payload.ok === false) {\n"
        "          projectsFailed = true;\n"
        "          renderProjects();\n"
        "          return;\n"
        "        }\n"
        "        projectsFailed = false;\n"
        "        projectsData = filterProjects(payload);\n"
        "        renderProjects();\n"
        "      })\n"
        "      .catch(function () {\n"
        "        projectsLoading = false;\n"
        "        if (projectsRefresh) projectsRefresh.disabled = false;\n"
        "        projectsFailed = true;\n"
        "        renderProjects();\n"
        "      });\n"
        "  }\n"
        "  if (projectsRefresh) {\n"
        '    projectsRefresh.addEventListener("click", loadProjects);\n'
        "  }\n"
        '  if (window.HolyGravityI18n && typeof window.HolyGravityI18n.subscribe === "function") {\n'
        "    window.HolyGravityI18n.subscribe(function () {\n"
        "      if (projectsFailed || projectsData !== null) renderProjects();\n"
        "    });\n"
        "  }\n"
        "  loadProjects();\n"
        "})();\n"
        "</script>"
    )


def render_dashboard_html(lang: str = DEFAULT_LANG) -> str:
    """Render the responsive Variant A Dashboard HTML document."""
    t = lambda key: escape(translate(key, lang))
    bar = render_mission_control_bar(active_tab="home", include_terminal_controls=False, lang=lang)
    css = mission_control_css(terminal_mode=False) + _dashboard_css()

    return (
        f'<!doctype html>\n<html lang="{escape(lang, quote=True)}" data-i18n-page-title="page.dashboardTitle">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
        f"<title>{t('page.dashboardTitle')}</title>\n"
        f"<style>{css}</style>\n"
        "</head>\n"
        "<body>\n"
        f"{bar}\n"
        f'<main class="{DASHBOARD_MARKER} hg-dash-main">\n'
        '  <section id="hg-checklist-slot" class="hg-card hg-checklist" data-hg-slot="checklist" aria-labelledby="hg-checklist-heading">\n'
        '    <div class="hg-card-head" id="hg-checklist-head">\n'
        f'      <h2 id="hg-checklist-heading" class="hg-card-title"><span class="hg-dot warn" id="hg-checklist-pill-dot" aria-hidden="true"></span> <span data-i18n="checklist.title">{t("checklist.title")}</span></h2>\n'
        '      <div class="hg-card-head-right">\n'
        f'        <span class="hg-badge" id="hg-checklist-summary" data-hg-slot="checklist-summary" data-i18n="checklist.summaryDefault">{t("checklist.summaryDefault")}</span>\n'
        f'        <button type="button" class="hg-btn sm hg-checklist-recheck" id="hg-checklist-recheck" data-hg-action="recheck" data-i18n="checklist.recheck">{t("checklist.recheck")}</button>\n'
        f'        <button type="button" class="hg-btn sm hg-checklist-toggle" id="hg-checklist-toggle" aria-expanded="true" aria-controls="hg-checklist-body" data-i18n="checklist.hide">{t("checklist.hide")}</button>\n'
        "      </div>\n"
        "    </div>\n"
        '    <div id="hg-checklist-body" class="hg-checklist-body" data-hg-slot="checklist-items">\n'
        '      <div class="hg-check-row">\n'
        '        <div class="hg-check-copy">\n'
        f'          <div class="hg-check-label"><span class="hg-dot warn" aria-hidden="true"></span> <span data-i18n="checklist.agyTitle">{t("checklist.agyTitle")}</span></div>\n'
        f'          <div class="hg-check-hint" data-i18n="checklist.agyHint">{t("checklist.agyHint")}</div>\n'
        "        </div>\n"
        f'        <a class="hg-btn primary sm" href="/agy" data-i18n="checklist.agyAction">{t("checklist.agyAction")}</a>\n'
        "      </div>\n"
        '      <div class="hg-check-row">\n'
        '        <div class="hg-check-copy">\n'
        f'          <div class="hg-check-label"><span class="hg-dot ok" aria-hidden="true"></span> <span data-i18n="checklist.gitTitle">{t("checklist.gitTitle")}</span></div>\n'
        f'          <div class="hg-check-hint" data-i18n="checklist.gitHint">{t("checklist.gitHint")}</div>\n'
        "        </div>\n"
        f'        <a class="hg-btn sm" href="/shell" data-i18n="checklist.gitAction">{t("checklist.gitAction")}</a>\n'
        "      </div>\n"
        '      <div class="hg-check-row">\n'
        '        <div class="hg-check-copy">\n'
        f'          <div class="hg-check-label"><span class="hg-dot ok" aria-hidden="true"></span> <span data-i18n="checklist.dbTitle">{t("checklist.dbTitle")}</span></div>\n'
        f'          <div class="hg-check-hint" data-i18n="checklist.dbHint">{t("checklist.dbHint")}</div>\n'
        "        </div>\n"
        f'        <a class="hg-btn sm" href="/database" target="_blank" rel="noopener noreferrer"><span data-i18n="checklist.dbAction">{t("checklist.dbAction")}</span> <span aria-hidden="true">↗</span></a>\n'
        "      </div>\n"
        "    </div>\n"
        "  </section>\n"
        '  <section class="hg-hero" data-hg-slot="hero">\n'
        '    <div class="hg-hero-copy">\n'
        f'      <h1 class="hg-hero-title" data-i18n="hero.title">{t("hero.title")}</h1>\n'
        f'      <p class="hg-hero-sub" data-i18n="hero.subtitle">{t("hero.subtitle")}</p>\n'
        "    </div>\n"
        '    <div class="hg-hero-actions">\n'
        '      <div class="hg-hero-primary">\n'
        f'        <a class="hg-btn primary" href="/agy"><span aria-hidden="true">🤖</span> <span data-i18n="hero.startCoding">{t("hero.startCoding")}</span></a>\n'
        f'        <a class="hg-btn" href="/studio"><span aria-hidden="true">◫</span> <span data-i18n="hero.openStudio">{t("hero.openStudio")}</span></a>\n'
        "      </div>\n"
        '      <div class="hg-hero-secondary">\n'
        f'        <a class="hg-btn sm" href="/files"><span aria-hidden="true">📁</span> <span data-i18n="hero.openFiles">{t("hero.openFiles")}</span></a>\n'
        f'        <a class="hg-btn sm" href="/shell"><span aria-hidden="true">$_</span> <span data-i18n="hero.openShell">{t("hero.openShell")}</span></a>\n'
        f'        <a class="hg-btn sm" href="/database" target="_blank" rel="noopener noreferrer"><span aria-hidden="true">🗄</span> <span data-i18n="hero.openDatabase">{t("hero.openDatabase")}</span> <span aria-hidden="true">↗</span></a>\n'
        "      </div>\n"
        "    </div>\n"
        "  </section>\n"
        '  <div class="hg-grid">\n'
        '    <section id="hg-apps-slot" class="hg-card" data-hg-slot="running-apps" aria-labelledby="hg-apps-heading">\n'
        '      <div class="hg-card-head">\n'
        f'        <h2 id="hg-apps-heading" class="hg-card-title"><span aria-hidden="true">🚀</span> <span data-i18n="apps.title">{t("apps.title")}</span></h2>\n'
        f'        <span class="hg-badge" data-hg-slot="apps-count" data-i18n="apps.badgeReady">{t("apps.badgeReady")}</span>\n'
        "      </div>\n"
        '      <div class="hg-slot-body" data-hg-slot="running-apps-list">\n'
        '        <div class="hg-empty">\n'
        f'          <div class="hg-empty-title" data-i18n="apps.emptyTitle">{t("apps.emptyTitle")}</div>\n'
        f'          <div class="hg-empty-body" data-i18n="apps.emptyBody">{t("apps.emptyBody")}</div>\n'
        '          <div class="hg-empty-actions">\n'
        f'            <a class="hg-btn sm" href="/studio"><span aria-hidden="true">◫</span> <span data-i18n="apps.emptyAction">{t("apps.emptyAction")}</span></a>\n'
        "          </div>\n"
        "        </div>\n"
        "      </div>\n"
        "    </section>\n"
        '    <section id="hg-projects-slot" class="hg-card" data-hg-slot="workspace-projects" aria-labelledby="hg-projects-heading">\n'
        '      <div class="hg-card-head">\n'
        f'        <h2 id="hg-projects-heading" class="hg-card-title"><span aria-hidden="true">⏱</span> <span data-i18n="projects.title">{t("projects.title")}</span></h2>\n'
        '        <div class="hg-card-head-right">\n'
        f'          <span class="hg-badge hg-mono" data-hg-slot="projects-badge" data-i18n="projects.badgeReady">{t("projects.badgeReady")}</span>\n'
        f'          <button type="button" class="hg-btn sm" id="hg-projects-refresh" data-hg-action="refresh-projects" data-i18n="projects.refresh">{t("projects.refresh")}</button>\n'
        "        </div>\n"
        "      </div>\n"
        '      <div id="hg-projects-list" class="hg-slot-body" data-hg-slot="workspace-projects-list">\n'
        '        <div class="hg-empty">\n'
        f'          <div class="hg-empty-title" data-i18n="projects.emptyTitle">{t("projects.emptyTitle")}</div>\n'
        f'          <div class="hg-empty-body" data-i18n="projects.emptyBody">{t("projects.emptyBody")}</div>\n'
        '          <div class="hg-empty-actions">\n'
        f'            <a class="hg-btn sm" href="/files"><span aria-hidden="true">📁</span> <span data-i18n="projects.browseFiles">{t("projects.browseFiles")}</span></a>\n'
        "          </div>\n"
        "        </div>\n"
        "      </div>\n"
        "    </section>\n"
        "  </div>\n"
        "</main>\n"
        f"{render_i18n_script()}\n"
        f"{_dashboard_script()}\n"
        "</body>\n"
        "</html>\n"
    )
