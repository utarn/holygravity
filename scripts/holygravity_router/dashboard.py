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
        ".hg-dot{width:8px;height:8px;border-radius:50%;display:inline-block;flex-shrink:0}"
        ".hg-dot.ok{background:var(--ok)}"
        ".hg-dot.warn{background:var(--warn)}"
        ".hg-dot.err{background:var(--err)}"
        ".hg-btn{"
        "display:inline-flex;align-items:center;justify-content:center;gap:6px;"
        "padding:8px 14px;border-radius:8px;border:1px solid var(--border);"
        "background:var(--surface-2);color:var(--text);cursor:pointer;"
        "font-size:13px;font-weight:500;text-decoration:none;white-space:nowrap;"
        "touch-action:manipulation;-webkit-tap-highlight-color:transparent"
        "}"
        ".hg-btn:hover{border-color:var(--accent);background:#262c3d}"
        ".hg-btn.primary{background:var(--accent-2);border-color:var(--accent);color:#fff;font-weight:600}"
        ".hg-btn.primary:hover{background:#5d7bf9}"
        ".hg-btn.sm{padding:5px 10px;font-size:12px}"
        ".hg-muted{color:var(--muted)}"
        ".hg-mono{font-family:var(--mono)}"
        ".hg-checklist{border-color:rgba(245,158,11,.45);background:rgba(245,158,11,.06)}"
        ".hg-checklist.is-collapsed .hg-card-head{margin-bottom:0}"
        ".hg-checklist-body[hidden]{display:none}"
        ".hg-check-row{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 0;border-top:1px solid rgba(255,255,255,.08);font-size:13px}"
        ".hg-check-row:first-child{border-top:none;padding-top:2px}"
        ".hg-check-copy{min-width:0;flex:1 1 auto}"
        ".hg-check-label{display:flex;align-items:center;gap:8px;font-weight:600;margin-bottom:2px}"
        ".hg-check-hint{font-size:12px;color:var(--muted);line-height:1.45}"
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
        '  var body = document.getElementById("hg-checklist-body");\n'
        '  var toggle = document.getElementById("hg-checklist-toggle");\n'
        "  if (!section || !body || !toggle) return;\n"
        "  var collapsed = false;\n"
        "  try { collapsed = localStorage.getItem(COLLAPSE_KEY) === \"1\"; } catch (e) {}\n"
        "  function renderCollapse() {\n"
        "    body.hidden = collapsed;\n"
        '    section.classList.toggle("is-collapsed", collapsed);\n'
        '    toggle.setAttribute("aria-expanded", String(!collapsed));\n'
        '    var key = collapsed ? "checklist.show" : "checklist.hide";\n'
        '    toggle.setAttribute("data-i18n", key);\n'
        "    if (window.HolyGravityI18n && typeof window.HolyGravityI18n.t === \"function\") {\n"
        "      toggle.textContent = window.HolyGravityI18n.t(key);\n"
        "    } else {\n"
        '      toggle.textContent = collapsed ? "Show" : "Hide";\n'
        "    }\n"
        "  }\n"
        '  toggle.addEventListener("click", function () {\n'
        "    collapsed = !collapsed;\n"
        '    try { localStorage.setItem(COLLAPSE_KEY, collapsed ? "1" : "0"); } catch (e) {}\n'
        "    renderCollapse();\n"
        "  });\n"
        "  if (window.HolyGravityI18n && typeof window.HolyGravityI18n.subscribe === \"function\") {\n"
        "    window.HolyGravityI18n.subscribe(function () { renderCollapse(); });\n"
        "  }\n"
        "  renderCollapse();\n"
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
        '    <div class="hg-card-head">\n'
        f'      <h2 id="hg-checklist-heading" class="hg-card-title"><span aria-hidden="true">🧭</span> <span data-i18n="checklist.title">{t("checklist.title")}</span></h2>\n'
        '      <div class="hg-card-head-right">\n'
        f'        <span class="hg-badge" data-hg-slot="checklist-summary" data-i18n="checklist.summaryDefault">{t("checklist.summaryDefault")}</span>\n'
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
        f'        <span class="hg-badge hg-mono" data-hg-slot="projects-badge" data-i18n="projects.badgeReady">{t("projects.badgeReady")}</span>\n'
        "      </div>\n"
        '      <div class="hg-slot-body" data-hg-slot="workspace-projects-list">\n'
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
