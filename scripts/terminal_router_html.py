"""HTML rewriting for the HolyGravity terminal frontend.

The bundled ttyd-mobile frontend always renders its on-screen keyboard. This
module injects a small style block, a floating toggle button, and a script that
hides the keyboard by default on mouse-driven screens. It is intentionally
dependency-free so it can be unit tested without aiohttp.
"""
from __future__ import annotations

import gzip

KEYBOARD_TOGGLE_MARKER = "hg-kb-toggle"

_STYLE_BLOCK = """<style>
html.hg-kb-hidden .keyboard{display:none!important}
.hg-kb-toggle{position:fixed;top:calc(8px + env(safe-area-inset-top,0px));right:10px;z-index:50;width:34px;height:30px;border:1px solid #555;border-radius:6px;background:rgba(45,45,45,.75);color:#eee;font-size:16px;line-height:1;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent;padding:0}
.hg-kb-toggle:active{background:rgba(90,90,90,.85)}
</style>"""

_CONTROL_BLOCK = """<button type="button" class="hg-kb-toggle" aria-label="Toggle keyboard" aria-pressed="true">⌨</button>
<script>
(function () {
  var KEY = "holygravity.keyboard";
  var root = document.documentElement;
  var stored = null;
  try { stored = localStorage.getItem(KEY); } catch (e) {}
  var fine = !!(window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches);
  var hidden = stored ? stored === "hidden" : fine;
  var button = document.querySelector(".hg-kb-toggle");
  function apply() {
    root.classList.toggle("hg-kb-hidden", hidden);
    button.setAttribute("aria-pressed", String(!hidden));
    button.title = hidden ? "Show keyboard" : "Hide keyboard";
    try { localStorage.setItem(KEY, hidden ? "hidden" : "shown"); } catch (e) {}
    window.dispatchEvent(new Event("resize"));
  }
  button.addEventListener("click", function () { hidden = !hidden; apply(); });
  apply();
})();
</script>"""


def _insert_before(html: str, anchor: str, block: str) -> tuple[bool, str]:
    index = html.lower().find(anchor)
    if index == -1:
        return False, html
    return True, html[:index] + block + html[index:]


def inject_keyboard_toggle(html: str) -> str:
    """Insert the keyboard toggle once; re-injecting is a no-op."""
    if KEYBOARD_TOGGLE_MARKER in html:
        return html
    inserted, html = _insert_before(html, "</head>", _STYLE_BLOCK)
    if not inserted:
        html = _STYLE_BLOCK + html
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
