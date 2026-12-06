"""HTML rewriting for the HolyGravity terminal frontend.

The bundled ttyd-mobile frontend always renders its on-screen keyboard. This
module injects a small style block, a floating toggle button, and a script that
hides the keyboard by default on mouse-driven screens. It is intentionally
dependency-free so it can be unit tested without aiohttp.
"""
from __future__ import annotations

import gzip
from html import escape

KEYBOARD_TOGGLE_MARKER = "hg-kb-toggle"

THAI_KEYBOARD_MARKER = "hg-th-keyboard"

_STYLE_BLOCK = """<style>
html.hg-kb-hidden .keyboard{display:none!important}
.hg-kb-lang{position:fixed;top:calc(8px + env(safe-area-inset-top,0px));right:50px;z-index:50;height:30px;min-width:38px;padding:0 6px;border:1px solid #555;border-radius:6px;background:rgba(45,45,45,.75);color:#eee;font-size:14px;line-height:1;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent}
.hg-kb-lang:active{background:rgba(90,90,90,.85)}
.hg-kb-toggle{position:fixed;top:calc(8px + env(safe-area-inset-top,0px));right:10px;z-index:50;width:34px;height:30px;border:1px solid #555;border-radius:6px;background:rgba(45,45,45,.75);color:#eee;font-size:16px;line-height:1;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent;padding:0}
.hg-kb-toggle:active{background:rgba(90,90,90,.85)}
.hg-th-keyboard{display:none;gap:4px;padding:4px;padding-bottom:calc(4px + env(safe-area-inset-bottom,0px))}
html.hg-th-active:not(.hg-kb-hidden) .hg-th-keyboard{display:flex}
html.hg-th-active .keyboard:not(.hg-th-keyboard){display:none!important}
.hg-th-keyboard .kb-row{gap:4px}
.hg-th-keyboard .kb-key{font-size:15px}
</style>"""

_CONTROL_BLOCK = r"""<button type="button" class="hg-kb-toggle" aria-label="Toggle keyboard" aria-pressed="true">⌨</button>
<button type="button" class="hg-kb-lang" aria-label="Switch keyboard to Thai">ไทย</button>
<script>
(function () {
  var KEY = "holygravity.keyboard";
  var LANG_KEY = "holygravity.keyboard.lang";
  var root = document.documentElement;
  var stored = null;
  try { stored = localStorage.getItem(KEY); } catch (e) {}
  var fine = !!(window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches);
  var hidden = stored ? stored === "hidden" : fine;
  var storedLang = null;
  try { storedLang = localStorage.getItem(LANG_KEY); } catch (e) {}
  var lang = storedLang === "th" ? "th" : "en";
  var shift = false;
  var button = document.querySelector(".hg-kb-toggle");
  var langButton = document.querySelector(".hg-kb-lang");
  var thai = document.querySelector(".hg-th-keyboard");
  var container = document.getElementById("terminal-container");
  if (thai && container && thai.parentNode !== container) container.appendChild(thai);

  function refit() {
    window.dispatchEvent(new Event("resize"));
    if (window.term && typeof window.term.fit === "function") window.term.fit();
  }
  function send(text) {
    var term = window.term;
    if (!term || typeof term.input !== "function") return;
    term.input(text);
  }
  function renderThai() {
    if (!thai) return;
    var keys = thai.querySelectorAll("[data-char]");
    for (var i = 0; i < keys.length; i++) {
      keys[i].textContent = shift ? keys[i].getAttribute("data-shift") : keys[i].getAttribute("data-char");
    }
    var shiftKey = thai.querySelector('[data-key="shift"]');
    if (shiftKey) shiftKey.classList.toggle("active", shift);
  }
  function applyLang() {
    root.classList.toggle("hg-th-active", lang === "th");
    if (thai) thai.setAttribute("aria-hidden", lang === "th" ? "false" : "true");
    if (langButton) {
      var target = lang === "th" ? "en" : "th";
      var label = target === "th" ? "ไทย" : "EN";
      var description = "Switch keyboard to " + (target === "th" ? "Thai" : "English");
      langButton.textContent = label;
      langButton.title = description;
      langButton.setAttribute("aria-label", description);
    }
    try { localStorage.setItem(LANG_KEY, lang); } catch (e) {}
    refit();
  }
  function apply() {
    root.classList.toggle("hg-kb-hidden", hidden);
    button.setAttribute("aria-pressed", String(!hidden));
    button.title = hidden ? "Show keyboard" : "Hide keyboard";
    try { localStorage.setItem(KEY, hidden ? "hidden" : "shown"); } catch (e) {}
    refit();
  }
  function pressKey(key) {
    var text = shift ? key.getAttribute("data-shift") : key.getAttribute("data-char");
    if (text === null) return;
    send(text);
    if (shift) { shift = false; renderThai(); }
  }
  if (thai) {
    var keys = thai.querySelectorAll("button");
    for (var i = 0; i < keys.length; i++) {
      (function (key) {
        var action = key.getAttribute("data-key");
        if (action === "shift") {
          key.addEventListener("pointerdown", function (event) { event.preventDefault(); shift = !shift; renderThai(); });
        } else if (action === "backspace") {
          var delay, repeat;
          function stop() { clearTimeout(delay); clearInterval(repeat); delay = repeat = null; }
          function start() {
            stop();
            send("\x7f");
            delay = setTimeout(function () { repeat = setInterval(function () { send("\x7f"); }, 75); }, 400);
          }
          key.addEventListener("pointerdown", function (event) { event.preventDefault(); start(); });
          key.addEventListener("pointerup", stop);
          key.addEventListener("pointerleave", stop);
          key.addEventListener("pointercancel", stop);
          window.addEventListener("blur", stop);
        } else if (action === "enter") {
          key.addEventListener("pointerdown", function (event) { event.preventDefault(); send("\r"); });
        } else if (key.hasAttribute("data-char")) {
          key.addEventListener("pointerdown", function (event) { event.preventDefault(); pressKey(key); });
        }
      })(keys[i]);
    }
  }
  if (langButton) {
    langButton.addEventListener("pointerdown", function (event) {
      event.preventDefault();
      lang = lang === "th" ? "en" : "th";
      shift = false;
      renderThai();
      applyLang();
    });
  }
  button.addEventListener("click", function () { hidden = !hidden; apply(); });
  renderThai();
  apply();
  applyLang();
})();
</script>"""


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


def _insert_before(html: str, anchor: str, block: str) -> tuple[bool, str]:
    index = html.lower().find(anchor)
    if index == -1:
        return False, html
    return True, html[:index] + block + html[index:]


def inject_keyboard_toggle(html: str) -> str:
    """Insert the keyboard toggle once; re-injecting is a no-op."""
    if KEYBOARD_TOGGLE_MARKER in html or THAI_KEYBOARD_MARKER in html:
        return html
    inserted, html = _insert_before(html, "</head>", _STYLE_BLOCK)
    if not inserted:
        html = _STYLE_BLOCK + html
    panel = thai_keyboard_html()
    inserted, html = _insert_before(html, "</body>", panel)
    if not inserted:
        html = html + panel
    inserted, html = _insert_before(html, "</body>", _CONTROL_BLOCK)
    if not inserted:
        html = html + _CONTROL_BLOCK
    return html


def rewrite_index_html(
    payload: bytes, content_type: str, content_encoding: str
) -> tuple[bytes, bool]:
    """Rewrite an HTML response body, reporting whether its encoding header is stale."""
    if not content_type.lower().startswith("text/html"):
        return payload, False
    encoding = content_encoding.strip().lower()
    if encoding in ("", "identity"):
        try:
            return inject_keyboard_toggle(payload.decode("utf-8")).encode("utf-8"), False
        except UnicodeDecodeError:
            return payload, False
    if encoding == "gzip":
        try:
            decoded = gzip.decompress(payload).decode("utf-8")
        except (OSError, UnicodeDecodeError):
            return payload, False
        return inject_keyboard_toggle(decoded).encode("utf-8"), True
    return payload, False


INDEX_PATHS = frozenset({"/shell/", "/agy/"})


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
    return rewrite_index_html(payload, content_type, content_encoding)
