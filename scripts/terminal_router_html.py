"""HTML rewriting for the HolyGravity terminal frontend.

Injects the shared 40px Mission Control Strip, unified EN/TH language toggle,
on-screen keyboard toggle, and Thai Kedmanee keyboard panel into ttyd-mobile's
/shell/ and /agy/ HTML responses. Intentionally dependency-free (stdlib only)
so it can be unit tested without aiohttp.
"""
from __future__ import annotations

import gzip
from html import escape

from holygravity_router.chrome import (
    MISSION_CONTROL_MARKER,
    mission_control_css,
    render_i18n_script,
    render_mission_control_bar,
)
from holygravity_router.i18n import UI_LANG_STORAGE_KEY

KEYBOARD_TOGGLE_MARKER = "hg-kb-toggle"

THAI_KEYBOARD_MARKER = "hg-th-keyboard"

_KEYBOARD_STYLE_RULES = (
    "html.hg-kb-hidden .keyboard{display:none!important}"
    ".hg-th-keyboard{display:none;gap:4px;padding:4px;padding-bottom:calc(4px + env(safe-area-inset-bottom,0px))}"
    "html.hg-th-active:not(.hg-kb-hidden) .hg-th-keyboard{display:flex}"
    "html.hg-th-active .keyboard:not(.hg-th-keyboard){display:none!important}"
    ".hg-th-keyboard .kb-row{gap:4px}"
    ".hg-th-keyboard .kb-key{font-size:15px}"
)

_KEYBOARD_SCRIPT = (
    "<script>\n"
    "(function () {\n"
    '  var KEY = "holygravity.keyboard";\n'
    '  var LANG_KEY = "holygravity.keyboard.lang";\n'
    '  var UI_LANG_KEY = "' + UI_LANG_STORAGE_KEY + '";\n'
    "  var root = document.documentElement;\n"
    "  var stored = null;\n"
    "  try { stored = localStorage.getItem(KEY); } catch (e) {}\n"
    '  var fine = !!(window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches);\n'
    '  var hidden = stored ? stored === "hidden" : fine;\n'
    "  var storedLang = null;\n"
    "  try { storedLang = localStorage.getItem(LANG_KEY); } catch (e) {}\n"
    "  try {\n"
    "    var uiLang = localStorage.getItem(UI_LANG_KEY);\n"
    '    if (uiLang === "th" || uiLang === "en") storedLang = uiLang;\n'
    "  } catch (e) {}\n"
    '  var lang = storedLang === "th" ? "th" : "en";\n'
    "  var shift = false;\n"
    '  var button = document.querySelector(".hg-kb-toggle");\n'
    '  var langButton = document.querySelector(".hg-kb-lang");\n'
    '  var thai = document.querySelector(".hg-th-keyboard");\n'
    '  var container = document.getElementById("terminal-container");\n'
    "  if (thai && container && thai.parentNode !== container) container.appendChild(thai);\n"
    "\n"
    "  function refit() {\n"
    '    window.dispatchEvent(new Event("resize"));\n'
    '    if (window.term && typeof window.term.fit === "function") window.term.fit();\n'
    "  }\n"
    "  function send(text) {\n"
    "    var term = window.term;\n"
    '    if (!term || typeof term.input !== "function") return;\n'
    "    term.input(text);\n"
    "  }\n"
    "  function i18nText(key, fallback) {\n"
    '    if (window.HolyGravityI18n && typeof window.HolyGravityI18n.t === "function") {\n'
    "      return window.HolyGravityI18n.t(key);\n"
    "    }\n"
    "    return fallback;\n"
    "  }\n"
    "  function updateToggleTitle() {\n"
    "    if (!button) return;\n"
    '    var label = hidden ? i18nText("nav.keyboardShow", "Show keyboard") : i18nText("nav.keyboardHide", "Hide keyboard");\n'
    "    button.title = label;\n"
    '    button.setAttribute("aria-label", label);\n'
    "  }\n"
    "  function renderThai() {\n"
    "    if (!thai) return;\n"
    '    var keys = thai.querySelectorAll("[data-char]");\n'
    "    for (var i = 0; i < keys.length; i++) {\n"
    '      keys[i].textContent = shift ? keys[i].getAttribute("data-shift") : keys[i].getAttribute("data-char");\n'
    "    }\n"
    '    var shiftKey = thai.querySelector(\'[data-key="shift"]\');\n'
    '    if (shiftKey) shiftKey.classList.toggle("active", shift);\n'
    "  }\n"
    "  function applyLang(skipPersist) {\n"
    '    root.classList.toggle("hg-th-active", lang === "th");\n'
    '    if (thai) thai.setAttribute("aria-hidden", lang === "th" ? "false" : "true");\n'
    "    if (langButton) {\n"
    '      var target = lang === "th" ? "en" : "th";\n'
    '      var label = target === "th" ? "ไทย" : "EN";\n'
    '      var description = i18nText(target === "th" ? "nav.langSwitchToTh" : "nav.langSwitchToEn", "Switch keyboard to " + (target === "th" ? "Thai" : "English"));\n'
    "      langButton.textContent = label;\n"
    "      langButton.title = description;\n"
    '      langButton.setAttribute("aria-label", description);\n'
    "    }\n"
    "    if (!skipPersist) {\n"
    "      try { localStorage.setItem(LANG_KEY, lang); } catch (e) {}\n"
    "      try { localStorage.setItem(UI_LANG_KEY, lang); } catch (e) {}\n"
    "    }\n"
    '    if (window.HolyGravityI18n && typeof window.HolyGravityI18n.setLang === "function" && window.HolyGravityI18n.getLang() !== lang) {\n'
    "      window.HolyGravityI18n.setLang(lang, true);\n"
    "    }\n"
    "    updateToggleTitle();\n"
    "    refit();\n"
    "  }\n"
    "  function apply() {\n"
    '    root.classList.toggle("hg-kb-hidden", hidden);\n'
    "    if (button) {\n"
    '      button.setAttribute("aria-pressed", String(!hidden));\n'
    "      updateToggleTitle();\n"
    "    }\n"
    '    try { localStorage.setItem(KEY, hidden ? "hidden" : "shown"); } catch (e) {}\n'
    "    refit();\n"
    "  }\n"
    "  function toggleLang() {\n"
    '    lang = lang === "th" ? "en" : "th";\n'
    "    shift = false;\n"
    "    renderThai();\n"
    "    applyLang(false);\n"
    "  }\n"
    "  function pressKey(key) {\n"
    '    var text = shift ? key.getAttribute("data-shift") : key.getAttribute("data-char");\n'
    "    if (text === null) return;\n"
    "    send(text);\n"
    "    if (shift) { shift = false; renderThai(); }\n"
    "  }\n"
    "  if (thai) {\n"
    '    var keys = thai.querySelectorAll("button");\n'
    "    for (var i = 0; i < keys.length; i++) {\n"
    "      (function (key) {\n"
    '        var action = key.getAttribute("data-key");\n'
    '        if (action === "shift") {\n'
    '          key.addEventListener("pointerdown", function (event) { event.preventDefault(); shift = !shift; renderThai(); });\n'
    '        } else if (action === "backspace") {\n'
    "          var delay, repeat;\n"
    "          function stop() { clearTimeout(delay); clearInterval(repeat); delay = repeat = null; }\n"
    "          function start() {\n"
    "            stop();\n"
    '            send("\\x7f");\n'
    '            delay = setTimeout(function () { repeat = setInterval(function () { send("\\x7f"); }, 75); }, 400);\n'
    "          }\n"
    '          key.addEventListener("pointerdown", function (event) { event.preventDefault(); start(); });\n'
    '          key.addEventListener("pointerup", stop);\n'
    '          key.addEventListener("pointerleave", stop);\n'
    '          key.addEventListener("pointercancel", stop);\n'
    '          window.addEventListener("blur", stop);\n'
    '        } else if (action === "enter") {\n'
    '          key.addEventListener("pointerdown", function (event) { event.preventDefault(); send("\\r"); });\n'
    '        } else if (key.hasAttribute("data-char")) {\n'
    '          key.addEventListener("pointerdown", function (event) { event.preventDefault(); pressKey(key); });\n'
    "        }\n"
    "      })(keys[i]);\n"
    "    }\n"
    "  }\n"
    "  if (langButton) {\n"
    '    langButton.addEventListener("pointerdown", function (event) {\n'
    "      event.preventDefault();\n"
    "      toggleLang();\n"
    "    });\n"
    '    langButton.addEventListener("keydown", function (event) {\n'
    '      if (event.key === "Enter" || event.key === " ") {\n'
    "        event.preventDefault();\n"
    "        toggleLang();\n"
    "      }\n"
    "    });\n"
    "  }\n"
    "  if (button) {\n"
    '    button.addEventListener("click", function () { hidden = !hidden; apply(); });\n'
    "  }\n"
    '  if (window.HolyGravityI18n && typeof window.HolyGravityI18n.subscribe === "function") {\n'
    "    window.HolyGravityI18n.subscribe(function (nextLang) {\n"
    '      var normalized = nextLang === "th" ? "th" : "en";\n'
    "      if (normalized === lang) return;\n"
    "      lang = normalized;\n"
    "      shift = false;\n"
    "      renderThai();\n"
    "      applyLang(true);\n"
    "    });\n"
    "  }\n"
    "  renderThai();\n"
    "  apply();\n"
    "  applyLang(false);\n"
    '  window.addEventListener("load", refit);\n'
    '  if (typeof window.requestAnimationFrame === "function") {\n'
    "    window.requestAnimationFrame(refit);\n"
    "  }\n"
    "})();\n"
    "</script>"
)


THAI_NUMBER_ROW = (
    ("ๅ", "+"), ("/", "๑"), ("-", "๒"), ("ภ", "๓"), ("ถ", "๔"), ("ุ", "ู"),
    ("ึ", "฿"), ("ค", "๕"), ("ต", "๖"), ("จ", "๗"), ("ข", "๘"), ("ช", "๙"),
)
THAI_TOP_ROW = (
    ("ๆ", "๐"), ("ไ", '"'), ("ำ", "ฎ"), ("พ", "ฑ"), ("ะ", "ฐ"), ("ั", "ํ"),
    ("ี", "๊"), ("ร", "ณ"), ("น", "ฯ"), ("ย", "ญ"), ("บ", "ธ"), ("ล", ","),
)
THAI_HOME_ROW = (
    ("ฟ", "ฤ"), ("ห", "ฆ"), ("ก", "ฏ"), ("ด", "โ"), ("เ", "ฌ"), ("้", "็"),
    ("่", "๋"), ("า", "ษ"), ("ส", "ศ"), ("ว", "ซ"), ("ง", "."),
)
THAI_BOTTOM_ROW = (
    ("ผ", "("), ("ป", ")"), ("แ", "ฉ"), ("อ", "ฮ"), ("ิ", "ฺ"), ("ื", "์"),
    ("ท", "?"), ("ม", "ฒ"), ("ใ", "ฬ"), ("ฝ", "ฦ"),
)

_THAI_CONTROL_ROW = """<div class="kb-row">
  <button type="button" class="kb-key kb-wide" data-key="shift">Shift</button>
  <button type="button" class="kb-key kb-wide" data-key="backspace">Bksp</button>
  <button type="button" class="kb-key kb-space" data-char=" " data-shift=" "> </button>
  <button type="button" class="kb-key kb-enter" data-key="enter">Enter</button>
</div>"""


def _thai_key(unshifted: str, shifted: str) -> str:
    char = escape(unshifted)
    return (
        f'<button type="button" class="kb-key" '
        f'data-char="{char}" data-shift="{escape(shifted)}">{char}</button>'
    )


def _thai_row(pairs: tuple[tuple[str, str], ...]) -> str:
    return '<div class="kb-row">' + "".join(
        _thai_key(unshifted, shifted) for unshifted, shifted in pairs
    ) + "</div>"


def thai_keyboard_html() -> str:
    """Render the hidden Kedmanee keyboard panel."""
    rows = [
        _thai_row(THAI_NUMBER_ROW),
        _thai_row(THAI_TOP_ROW),
        _thai_row(THAI_HOME_ROW),
        _thai_row(THAI_BOTTOM_ROW),
        _THAI_CONTROL_ROW,
    ]
    return (
        '<div class="keyboard hg-th-keyboard" aria-label="Thai keyboard" '
        'aria-hidden="true">' + "".join(rows) + "</div>"
    )


def _terminal_style_block() -> str:
    return (
        "<style>\n"
        + mission_control_css(terminal_mode=True)
        + "\n"
        + _KEYBOARD_STYLE_RULES
        + "\n</style>"
    )


def _terminal_chrome_block(active_tab: str = "") -> str:
    bar = render_mission_control_bar(
        active_tab=active_tab,
        include_terminal_controls=True,
    )
    return bar + "\n" + render_i18n_script() + "\n" + _KEYBOARD_SCRIPT


def _insert_before(html: str, anchor: str, block: str) -> tuple[bool, str]:
    index = html.lower().find(anchor)
    if index == -1:
        return False, html
    return True, html[:index] + block + html[index:]


def inject_keyboard_toggle(html: str, active_tab: str = "") -> str:
    """Insert the Mission Control Strip and keyboard toggle once; re-injecting is a no-op."""
    if (
        KEYBOARD_TOGGLE_MARKER in html
        or THAI_KEYBOARD_MARKER in html
        or MISSION_CONTROL_MARKER in html
    ):
        return html
    style_block = _terminal_style_block()
    inserted, html = _insert_before(html, "</head>", style_block)
    if not inserted:
        html = style_block + html
    panel = thai_keyboard_html()
    inserted, html = _insert_before(html, "</body>", panel)
    if not inserted:
        html = html + panel
    chrome_block = _terminal_chrome_block(active_tab=active_tab)
    inserted, html = _insert_before(html, "</body>", chrome_block)
    if not inserted:
        html = html + chrome_block
    return html


def rewrite_index_html(
    payload: bytes,
    content_type: str,
    content_encoding: str,
    *,
    active_tab: str = "",
) -> tuple[bytes, bool]:
    """Rewrite an HTML response body, reporting whether its encoding header is stale."""
    if not content_type.lower().startswith("text/html"):
        return payload, False
    encoding = content_encoding.strip().lower()
    if encoding in ("", "identity"):
        try:
            return (
                inject_keyboard_toggle(
                    payload.decode("utf-8"), active_tab=active_tab
                ).encode("utf-8"),
                False,
            )
        except UnicodeDecodeError:
            return payload, False
    if encoding == "gzip":
        try:
            decoded = gzip.decompress(payload).decode("utf-8")
        except (OSError, UnicodeDecodeError):
            return payload, False
        return (
            inject_keyboard_toggle(decoded, active_tab=active_tab).encode("utf-8"),
            True,
        )
    return payload, False


INDEX_PATH_TABS: dict[str, str] = {
    "/shell/": "shell",
    "/agy/": "agy",
}

INDEX_PATHS = frozenset(INDEX_PATH_TABS)


def is_terminal_index(method: str, target: str) -> bool:
    """True for the GET that returns the terminal frontend HTML."""
    return method.upper() == "GET" and target.partition("?")[0] in INDEX_PATHS


def rewrite_response(
    method: str,
    target: str,
    payload: bytes,
    content_type: str,
    content_encoding: str,
) -> tuple[bytes, bool]:
    """Rewrite only the terminal index response; pass every other response through."""
    if not is_terminal_index(method, target):
        return payload, False
    active_tab = INDEX_PATH_TABS.get(target.partition("?")[0], "")
    return rewrite_index_html(
        payload, content_type, content_encoding, active_tab=active_tab
    )
