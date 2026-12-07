"""Shared 40px Mission Control Strip chrome and bilingual client runtime.

Reused across the Dashboard (/), terminal pages (/agy/, /shell/), and upcoming
router-owned routes (/files, /studio) so every surface shares one navigation
bar and one persisted EN/TH language switch.
"""
from __future__ import annotations

from dataclasses import dataclass
from html import escape

from .i18n import (
    DEFAULT_LANG,
    KEYBOARD_LANG_STORAGE_KEY,
    UI_LANG_STORAGE_KEY,
    translate,
    ui_strings_json,
)

MISSION_CONTROL_MARKER = "hg-mc-bar"
MISSION_CONTROL_HEIGHT_PX = 40


@dataclass(frozen=True)
class NavItem:
    key: str
    href: str
    icon: str
    i18n_key: str
    external: bool = False
    title_i18n_key: str = ""


NAV_ITEMS: tuple[NavItem, ...] = (
    NavItem("home", "/", "⚡", "nav.home"),
    NavItem("agy", "/agy", "🤖", "nav.agent"),
    NavItem("studio", "/studio", "◫", "nav.studio"),
    NavItem("files", "/files", "📁", "nav.files"),
    NavItem("shell", "/shell", "$_", "nav.shell"),
    NavItem(
        "database",
        "/database",
        "🗄",
        "nav.database",
        external=True,
        title_i18n_key="nav.databaseTitle",
    ),
)


def mission_control_css(*, terminal_mode: bool = False) -> str:
    """Return CSS for the 40px Mission Control Strip (without <style> tags)."""
    base = (
        ".hg-mc-bar,.hg-mc-bar *{box-sizing:border-box}"
        ".hg-mc-bar{"
        "height:calc(40px + env(safe-area-inset-top,0px));"
        "min-height:40px;"
        "padding:env(safe-area-inset-top,0px) 10px 0 10px;"
        "background:#131722;"
        "border-bottom:1px solid #2a3042;"
        "color:#e8ecf5;"
        "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Noto Sans Thai',sans-serif;"
        "display:flex;align-items:center;justify-content:space-between;gap:8px;"
        "user-select:none;-webkit-user-select:none"
        "}"
        ".hg-mc-tabs{"
        "display:flex;align-items:center;gap:4px;"
        "overflow-x:auto;overflow-y:hidden;min-width:0;flex:1 1 auto;"
        "scrollbar-width:none;-webkit-overflow-scrolling:touch"
        "}"
        ".hg-mc-tabs::-webkit-scrollbar{display:none}"
        ".hg-mc-tab{"
        "display:inline-flex;align-items:center;gap:5px;flex-shrink:0;"
        "height:28px;padding:0 10px;border-radius:6px;"
        "border:1px solid transparent;background:transparent;"
        "color:#cfd8ea;font-size:13px;line-height:1;text-decoration:none;"
        "white-space:nowrap;cursor:pointer;"
        "touch-action:manipulation;-webkit-tap-highlight-color:transparent"
        "}"
        ".hg-mc-tab:hover{background:#1b2030;color:#fff}"
        ".hg-mc-tab.active{background:#1f2432;border-color:#6c8cff;color:#fff;font-weight:600}"
        ".hg-mc-ext{font-size:11px;opacity:.75}"
        ".hg-embed-title{display:none;align-items:center;gap:6px;font-size:13px;font-weight:600;color:#e8ecf5;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}"
        ".hg-mc-right{display:flex;align-items:center;gap:6px;flex-shrink:0}"
        ".hg-mc-slot-actions{display:inline-flex;align-items:center;gap:6px}"
        ".hg-mc-slot-actions:empty{display:none}"
        ".hg-mc-tool,.hg-kb-toggle,.hg-kb-lang{"
        "position:static;display:inline-flex;align-items:center;justify-content:center;gap:4px;"
        "height:28px;min-width:34px;padding:0 8px;border-radius:6px;"
        "border:1px solid #454d66;background:#22283a;color:#e8ecf5;"
        "font:inherit;font-size:12px;font-weight:600;line-height:1;"
        "cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent"
        "}"
        ".hg-kb-toggle{width:34px;padding:0;font-size:15px;font-weight:400}"
        ".hg-kb-lang{min-width:38px;font-size:13px}"
        ".hg-mc-tool:hover,.hg-kb-toggle:hover,.hg-kb-lang:hover{border-color:#6c8cff;background:#2a3147}"
        ".hg-mc-tool:active,.hg-kb-toggle:active,.hg-kb-lang:active{background:#343d57}"
        "@media (max-width:600px){"
        ".hg-mc-bar{padding:env(safe-area-inset-top,0px) 6px 0 6px;gap:6px}"
        ".hg-mc-tab{padding:0 8px;font-size:12px}"
        "}"
    )
    if terminal_mode:
        base += (
            ".hg-mc-bar{position:fixed;top:0;left:0;right:0;z-index:60}"
            "#terminal-container{"
            "position:fixed!important;"
            "top:calc(40px + env(safe-area-inset-top,0px))!important;"
            "left:0!important;right:0!important;bottom:0!important;"
            "width:100%!important;"
            "height:calc(100% - 40px - env(safe-area-inset-top,0px))!important;"
            "box-sizing:border-box!important"
            "}"
            "html.hg-embed-mode .hg-mc-bar{padding-top:0;height:40px;min-height:40px;background:#161a24}"
            "html.hg-embed-mode .hg-mc-tabs{display:none}"
            "html.hg-embed-mode .hg-embed-title{display:inline-flex}"
            "html.hg-embed-mode #terminal-container{"
            "top:40px!important;height:calc(100% - 40px)!important"
            "}"
        )
    else:
        base += ".hg-mc-bar{position:sticky;top:0;z-index:60}"
    return base


def _render_nav_link(item: NavItem, active_tab: str, lang: str) -> str:
    is_active = bool(active_tab) and item.key == active_tab
    classes = "hg-mc-tab active" if is_active else "hg-mc-tab"
    attrs = [
        f'class="{classes}"',
        f'href="{escape(item.href, quote=True)}"',
        f'data-hg-nav="{escape(item.key, quote=True)}"',
    ]
    if is_active:
        attrs.append('aria-current="page"')
    if item.external:
        attrs.append('target="_blank"')
        attrs.append('rel="noopener noreferrer"')
    if item.title_i18n_key:
        title_text = escape(translate(item.title_i18n_key, lang), quote=True)
        attrs.append(f'title="{title_text}"')
        attrs.append(f'data-i18n-title="{escape(item.title_i18n_key, quote=True)}"')
    label = escape(translate(item.i18n_key, lang))
    ext = ' <span class="hg-mc-ext" aria-hidden="true">↗</span>' if item.external else ""
    return (
        f'<a {" ".join(attrs)}>'
        f'<span aria-hidden="true">{escape(item.icon)}</span>'
        f'<span data-i18n="{escape(item.i18n_key, quote=True)}">{label}</span>'
        f"{ext}</a>"
    )


def render_mission_control_bar(
    active_tab: str = "",
    *,
    include_terminal_controls: bool = False,
    extra_right_html: str = "",
    lang: str = DEFAULT_LANG,
) -> str:
    """Render the shared 40px Mission Control Strip header HTML."""
    nav_links = "".join(_render_nav_link(item, active_tab, lang) for item in NAV_ITEMS)
    nav_aria = escape(translate("nav.ariaLabel", lang), quote=True)
    lang_aria = escape(translate("nav.langSwitchToTh", lang), quote=True)
    kb_aria = escape(translate("nav.keyboardHide", lang), quote=True)

    embed_title = ""
    if include_terminal_controls:
        embed_icon = "$_" if active_tab == "shell" else "🤖"
        embed_key = "nav.shell" if active_tab == "shell" else "nav.agent"
        embed_label = escape(translate(embed_key, lang))
        embed_title = (
            f'<div class="hg-embed-title">'
            f'<span aria-hidden="true">{escape(embed_icon)}</span>'
            f'<span data-i18n="{embed_key}">{embed_label}</span>'
            f"</div>"
        )
        right_controls = (
            f'<span class="hg-mc-slot-actions" data-hg-slot="bar-actions">{extra_right_html}</span>'
            f'<button type="button" class="hg-kb-toggle" aria-label="{kb_aria}" aria-pressed="true">⌨</button>'
            f'<button type="button" class="hg-kb-lang" data-hg-lang-toggle="1" '
            f'data-hg-lang-managed="terminal" aria-label="{lang_aria}">ไทย</button>'
        )
    else:
        right_controls = (
            f'<span class="hg-mc-slot-actions" data-hg-slot="bar-actions">{extra_right_html}</span>'
            f'<button type="button" class="hg-mc-tool hg-lang-toggle" data-hg-lang-toggle="1" '
            f'aria-label="{lang_aria}">ไทย</button>'
        )

    return (
        f'<header class="{MISSION_CONTROL_MARKER}" data-hg-active="{escape(active_tab, quote=True)}" role="banner">'
        f"{embed_title}"
        f'<nav class="hg-mc-tabs" aria-label="{nav_aria}" data-i18n-aria-label="nav.ariaLabel">'
        f"{nav_links}"
        f"</nav>"
        f'<div class="hg-mc-right">{right_controls}</div>'
        f"</header>"
    )


def render_i18n_script() -> str:
    """Render the shared client-side EN/TH i18n and active-tab helper script."""
    strings_literal = ui_strings_json()
    return (
        "<script>\n"
        "(function () {\n"
        '  var UI_KEY = "' + UI_LANG_STORAGE_KEY + '";\n'
        '  var KB_KEY = "' + KEYBOARD_LANG_STORAGE_KEY + '";\n'
        "  var STRINGS = " + strings_literal + ";\n"
        "  var listeners = [];\n"
        "  function normalize(value) {\n"
        '    return value === "th" ? "th" : "en";\n'
        "  }\n"
        "  function readStored() {\n"
        "    var v = null;\n"
        "    try { v = localStorage.getItem(UI_KEY); } catch (e) {}\n"
        '    if (v === "th" || v === "en") return v;\n'
        "    try { v = localStorage.getItem(KB_KEY); } catch (e) {}\n"
        '    if (v === "th" || v === "en") return v;\n'
        '    return "en";\n'
        "  }\n"
        "  var current = readStored();\n"
        "  function t(key) {\n"
        '    var dict = STRINGS[current] || STRINGS.en;\n'
        "    if (dict && Object.prototype.hasOwnProperty.call(dict, key)) return dict[key];\n"
        "    if (STRINGS.en && Object.prototype.hasOwnProperty.call(STRINGS.en, key)) return STRINGS.en[key];\n"
        "    return key;\n"
        "  }\n"
        "  function syncActiveTab() {\n"
        '    var bar = document.querySelector(".hg-mc-bar");\n'
        "    if (!bar) return;\n"
        '    var active = bar.getAttribute("data-hg-active");\n'
        "    if (!active && window.location && window.location.pathname) {\n"
        "      var p = window.location.pathname;\n"
        '      if (p === "/") active = "home";\n'
        '      else if (/^\\/agy(\\/|$)/.test(p)) active = "agy";\n'
        '      else if (/^\\/studio(\\/|$)/.test(p)) active = "studio";\n'
        '      else if (/^\\/files(\\/|$)/.test(p)) active = "files";\n'
        '      else if (/^\\/shell(\\/|$)/.test(p)) active = "shell";\n'
        '      else if (/^\\/database(\\/|$)/.test(p)) active = "database";\n'
        "    }\n"
        "    if (!active) return;\n"
        '    var links = bar.querySelectorAll("[data-hg-nav]");\n'
        "    for (var i = 0; i < links.length; i++) {\n"
        '      var match = links[i].getAttribute("data-hg-nav") === active;\n'
        '      links[i].classList.toggle("active", match);\n'
        '      if (match) links[i].setAttribute("aria-current", "page");\n'
        '      else links[i].removeAttribute("aria-current");\n'
        "    }\n"
        "  }\n"
        "  function apply(rootNode) {\n"
        "    var scope = rootNode || document;\n"
        "    if (document.documentElement) {\n"
        "      document.documentElement.lang = current;\n"
        '      document.documentElement.setAttribute("data-hg-lang", current);\n'
        '      var titleKey = document.documentElement.getAttribute("data-i18n-page-title");\n'
        "      if (titleKey) document.title = t(titleKey);\n"
        "    }\n"
        '    var textNodes = scope.querySelectorAll("[data-i18n]");\n'
        "    for (var i = 0; i < textNodes.length; i++) {\n"
        '      textNodes[i].textContent = t(textNodes[i].getAttribute("data-i18n"));\n'
        "    }\n"
        '    var titleNodes = scope.querySelectorAll("[data-i18n-title]");\n'
        "    for (var j = 0; j < titleNodes.length; j++) {\n"
        '      titleNodes[j].title = t(titleNodes[j].getAttribute("data-i18n-title"));\n'
        "    }\n"
        '    var ariaNodes = scope.querySelectorAll("[data-i18n-aria-label]");\n'
        "    for (var k = 0; k < ariaNodes.length; k++) {\n"
        '      ariaNodes[k].setAttribute("aria-label", t(ariaNodes[k].getAttribute("data-i18n-aria-label")));\n'
        "    }\n"
        '    var placeholderNodes = scope.querySelectorAll("[data-i18n-placeholder]");\n'
        "    for (var p = 0; p < placeholderNodes.length; p++) {\n"
        '      placeholderNodes[p].setAttribute("placeholder", t(placeholderNodes[p].getAttribute("data-i18n-placeholder")));\n'
        "    }\n"
        '    var toggles = scope.querySelectorAll("[data-hg-lang-toggle]");\n'
        '    var nextLabel = current === "th" ? "EN" : "ไทย";\n'
        '    var nextDesc = t(current === "th" ? "nav.langSwitchToEn" : "nav.langSwitchToTh");\n'
        "    for (var m = 0; m < toggles.length; m++) {\n"
        "      toggles[m].textContent = nextLabel;\n"
        "      toggles[m].title = nextDesc;\n"
        '      toggles[m].setAttribute("aria-label", nextDesc);\n'
        "    }\n"
        "  }\n"
        "  function notify() {\n"
        "    for (var i = 0; i < listeners.length; i++) {\n"
        "      try { listeners[i](current); } catch (e) {}\n"
        "    }\n"
        '    if (typeof window.CustomEvent === "function") {\n'
        '      try { window.dispatchEvent(new CustomEvent("hg:langchange", { detail: { lang: current } })); } catch (e) {}\n'
        "    }\n"
        "  }\n"
        "  function setLang(nextLang, skipPersist) {\n"
        "    current = normalize(nextLang);\n"
        "    if (!skipPersist) {\n"
        "      try { localStorage.setItem(UI_KEY, current); } catch (e) {}\n"
        "      try { localStorage.setItem(KB_KEY, current); } catch (e) {}\n"
        "    }\n"
        "    apply(document);\n"
        "    notify();\n"
        "    return current;\n"
        "  }\n"
        "  function toggleLang() {\n"
        '    return setLang(current === "th" ? "en" : "th", false);\n'
        "  }\n"
        "  function subscribe(fn) {\n"
        '    if (typeof fn === "function") listeners.push(fn);\n'
        "  }\n"
        "  window.HolyGravityI18n = {\n"
        "    getLang: function () { return current; },\n"
        "    setLang: setLang,\n"
        "    toggleLang: toggleLang,\n"
        "    t: t,\n"
        "    apply: apply,\n"
        "    subscribe: subscribe,\n"
        "    STRINGS: STRINGS\n"
        "  };\n"
        '  var buttons = document.querySelectorAll("[data-hg-lang-toggle]");\n'
        "  for (var b = 0; b < buttons.length; b++) {\n"
        '    if (buttons[b].getAttribute("data-hg-lang-managed") === "terminal") continue;\n'
        '    buttons[b].addEventListener("click", function () { toggleLang(); });\n'
        "  }\n"
        '  window.addEventListener("storage", function (ev) {\n'
        "    if (!ev || (ev.key !== UI_KEY && ev.key !== KB_KEY)) return;\n"
        "    var updated = normalize(ev.newValue);\n"
        "    if (updated !== current) setLang(updated, true);\n"
        "  });\n"
        "  syncActiveTab();\n"
        "  apply(document);\n"
        "})();\n"
        "</script>"
    )
