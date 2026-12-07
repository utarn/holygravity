# How `agy` Consumes Local File Paths and How `ttyd-mobile` Handles Programmatic Input

**Ticket**: [#31](https://github.com/utarn/holygravity/issues/31) (Part of Wayfinder map [#29](https://github.com/utarn/holygravity/issues/29))  
**Date**: 2026-12-07  
**Pinned runtime stack verified**:
- `agy` (Antigravity CLI) `1.5.25` (fetched from upstream manifest at build time, `Dockerfile:55-108`; empirically tested locally on `1.5.25`)
- `revoconner/ttyd-mobile` tag `1.7.9` (commit `da9d60eb61094cbfab0849cea8bb68a3606bf18d`, SHA-256 `8b2281a8c6c266ca29feee9b1d514fee1887b334d99efefff57f597a0318fb85`, `Dockerfile:63-65, 120-145`)
- `@xterm/xterm` `5.5.0` (bundled inside `ttyd-mobile` `1.7.9`, `html/package-lock.json` and `src/html.h`)
- `tmux` `3.8` with `config/tmux.conf` (`Dockerfile:201, 406`)
- `aiohttp` `3.14.5` (`scripts/install-developer-tools.sh:286`, `scripts/terminal-router.py`)

---

## Executive Summary

1. **`agy` has two distinct, complementary prompt-box ingestion paths for local files** (verified empirically on `agy 1.5.25` inside `tmux 3.8` with `config/tmux.conf`):
   - **Images & videos (native multimodal attachment)**: Sending an **absolute** path (no `@` prefix, no unescaped spaces) via **bracketed paste** (`window.term.paste('/workspace/.uploads/<file>')`, which wraps in `ESC[200~...ESC[201~`) causes `agy` to read the file from disk immediately and attach it as an inline multimodal media pill (`▸ 📎 1 media attached (file, ..., image/png)`) without disturbing text already typed in the prompt box. Raw `window.term.input(...)` does **not** trigger media attachment and instead opens the `/` slash-command menu if the prompt is empty.
   - **PDFs, CSVs, Office docs, audio, code, and other non-media files**: `agy` does **not** auto-attach these on bracketed paste. Sending a bare `/workspace/.uploads/report.pdf` into an empty prompt opens the `/` slash-command dropdown (`No matches`), and sending `@/workspace/.uploads/report.pdf` *without* a trailing space leaves the `@`-mention dropdown open (hijacking `Enter`). Sending **`@/workspace/.uploads/<sanitized-name> `** (leading `@` **and** trailing space) via `window.term.paste(...)` avoids both dropdown traps cleanly and lets the agent read the file directly from disk via its `read_file` tool (which supports text, image, PDF, video, and audio) or HolyGravity's installed CLI/Python document tools (`pdftotext`, `pypdf`, `xlsx2csv`, `docx2txt`, `openpyxl`, etc.).
   - **Mixed multi-file drops must be sent per-file**: A single bracketed paste containing one image and one PDF (`img.png report.pdf`) causes `agy` to fall back to plain text for **both** files. Paste each image/video individually via `window.term.paste(absPath)` and insert each non-media file as `@<absPath> `. Always sanitize uploaded filenames to eliminate spaces/shell metacharacters.
2. **`ttyd-mobile` `1.7.9` exposes `window.term` (`@xterm/xterm` `5.5.0`) with `paste()` and `input()`, and requires capture-phase `paste` interception**:
   - `@xterm/xterm` `5.5.0` binds `handlePasteEvent` on `.xterm-helper-textarea` and `.terminal.xterm` and calls `ev.stopPropagation()` (`src/browser/Clipboard.ts:43`). A bubbling `paste` listener on `document` or `#terminal-container` will **never fire** when the terminal has focus. Injected JS **must** use `document.addEventListener('paste', handler, true)` (**capture phase**) and intercept *only* when `clipboardData` contains files/images.
   - `ttyd-mobile` `1.7.9` binds **no** `dragover`/`drop` listeners when `enableTrzsz` is `false` (its default and HolyGravity's runtime config in `s6-overlay/s6-rc.d/terminal-agy/run:34-44`). External file `dragenter`/`dragover`/`dragleave`/`drop` listeners guarded by `dataTransfer.types.includes('Files')` do not conflict with desktop xterm selection (`mousedown`/`mousemove`), mobile touch selection (`setSelectionMode` capture-phase `pointer*` events), the EN/TH on-screen keyboards (`mousedown`/`pointerdown`), or `tmux 3.8` (`mouse on`).
   - Mobile file picker must use `<label for="...">` or a synchronous `click` handler (not `pointerdown` with `preventDefault()`) to satisfy iOS Safari user-activation rules, and handle brief WebSocket reconnects triggered by `visibilitychange` when returning from the OS picker.
3. **Terminal router `client_max_size`, UID ownership, and Basic Auth `fetch()`**:
   - The **terminal router** already runs as `dev` (`s6-overlay/s6-rc.d/terminal-router/run:19`), so files written to `/workspace/.uploads/` automatically inherit the mapped `PUID:PGID` ownership shared with `agy`.
   - `scripts/terminal-router.py:373` currently sets `client_max_size = 16 * 1024 * 1024` (16 MiB) — smaller than `agy`'s 20 MB media attachment limit (and multipart boundaries reduce the effective raw file cap to ~15.9 MiB if buffered via `request.post()` or `part.read()`). In `aiohttp 3.14.5`, `request.multipart()` + `part.read_chunk()` streams without buffering in RAM and allows enforcing an explicit per-file/per-request byte limit independent of `proxy_http`'s `request.read()` limit.
   - Same-origin `fetch()` from `/agy/` automatically reuses cached HTTP Basic Auth credentials (`credentials: 'same-origin'`), **but** under RFC 9110 §11.6.2 (HTTP Basic protection-space path scoping), posting to a path *under* `/agy/` (e.g., `/agy/upload`, intercepted before `route()` proxies to `AGY_BACKEND`) guarantees preemptive `Authorization` on the first request even when a user navigated directly to `/agy/`, avoiding a 401-after-upload retry on a multi-MB `POST` body.

---

## 1. How `agy` Consumes Local File Paths

### 1.1 Official Documentation Findings

- **Media attachments in the TUI prompt box** (`https://antigravity.google/docs/cli/prompting.md`, section *Attaching media*):
  - Supported prompt-box media formats:
    - **Images**: PNG, JPEG, GIF, WebP, BMP, TIFF, SVG
    - **Videos**: MP4, MOV, WebM, AVI
  - Native `Ctrl+V` / `Alt+V` reads the OS clipboard (`wl-paste` on Wayland, `xclip` on X11; `https://antigravity.google/docs/changelog.md` — CLI entries on Wayland/X11 clipboard and local tmux image pasting; `https://antigravity.google/docs/cli/troubleshooting.md` — *Enable emulator clipboard forwarding*). Inside HolyGravity's headless Docker container served over browser `ttyd-mobile`, there is no graphical X11/Wayland clipboard session, so `agy`'s `Ctrl+V` cannot read screenshots from the user's browser/desktop clipboard.
  - Per `https://antigravity.google/docs/changelog.md`, Antigravity's multimodal inline attachment size cap is **20 MB** for images/videos; larger non-media files are referenced by path for the agent to read from disk.
- **`@`-mentions in `agy`** (`https://antigravity.google/docs/at-mentions.md`, section *Antigravity CLI*):
  - Typing `@` opens a fuzzy file/directory suggestion dropdown (`↑`/`↓` navigate, `Enter` inserts path + space, `Tab` completes, `Esc` closes).
  - *"When you pick a path from the list, it stays in your prompt as text, such as `@src/routes/bookmarks.js`, and the agent also receives the item's full path when you send the prompt. A path that you type or edit yourself is sent as plain text."*
  - *"Mentioning a file or folder doesn't paste its contents into your prompt... The agent receives its full path. The agent reads it when it needs to."*
  - Starting an `@`-query with `/` references absolute paths (`@/workspace/.uploads/...`). Note from `https://antigravity.google/docs/changelog.md`: `@` triggers typeahead suggestions unconditionally, even without preceding whitespace (e.g., after `(`).
- **Agent tool capabilities for files on disk**:
  - `agy`'s built-in `read_file` tool natively reads text, image, PDF, video, and audio files from local paths (and HolyGravity's image additionally ships `pdftotext`, `pdfinfo`, `pdfimages`, `qpdf`, `mutool`, `catdoc`, `xls2csv`, `docx2txt`, `xlsx2csv`, `odt2txt`, `pypdf`, `pdfminer`, `openpyxl`, `python-docx`, `xlrd`, `xlsxwriter`, `odfpy` — `Dockerfile:298-314`).
  - `/workspace/.uploads/` is inside `WORKDIR /workspace` (`Dockerfile:424`, `s6-overlay/s6-rc.d/terminal-agy/run:27, 40`), so it is inside `agy`'s workspace root, and `/agy` launches `agy --dangerously-skip-permissions` (`s6-overlay/s6-rc.d/terminal-agy/run:44`), avoiding out-of-workspace read prompts.

### 1.2 Empirical Verification on `agy 1.5.25` + `tmux 3.8` (`config/tmux.conf`)

A direct PTY probe of `agy 1.5.25` and an outer-PTY probe of `tmux -f config/tmux.conf new -A -s agy agy --dangerously-skip-permissions` confirmed:
- `agy 1.5.25` emits `ESC[?2004h` (bracketed paste mode), `ESC[>4;2m` / `ESC[>5u` (extended/kitty keys), and `ESC[?1049h` on startup.
- `tmux 3.8` with HolyGravity's `config/tmux.conf` propagates **`ESC[?2004h`** (bracketed paste) and **`ESC[?1000h` / `ESC[?1002h` / `ESC[?1006h`** (SGR mouse tracking from `set -g mouse on`) to the outer xterm.js client.

Testing isolated prompt-box inputs via `tmux paste-buffer -p` (bracketed paste, matching `window.term.paste()`) vs `tmux send-keys -l` (raw bytes, matching `window.term.input()`) produced the following exact behavior matrix:

| # | Input method | Payload sent to `agy 1.5.25` | Observed TUI result | Assessment |
|---|---|---|---|---|
| 1 | Bracketed paste | `/tmp/.../screenshot.png` (empty prompt) | `▸ 📎 1 media attached (file, 70 B, image/png)`; prompt box stays empty | **Ideal for images** |
| 2 | Bracketed paste | `/tmp/.../screenshot.png` (after typing `Fix the layout in `) | `▸ 📎 1 media attached (file, 70 B, image/png)`; prompt preserves `Fix the layout in ` | **Safe mid-prompt** |
| 3 | Bracketed paste (×2 sequential) | `screenshot.png`, then `anim.gif` | `▸ 📎 2 media attached` (with notice: GIF converted to PNG first frame) | **Ideal multi-media** |
| 4 | Bracketed paste (single, space-sep) | `screenshot.png anim.gif` | `▸ 📎 2 media attached` | Works for media-only |
| 5 | Bracketed paste (single, mixed) | `screenshot.png real.pdf` | **0 attached**; inserts literal text `/tmp/.../screenshot.png /tmp/.../real.pdf` | **Pitfall: do not mix in one paste** |
| 6 | Bracketed paste (video) | `/tmp/.../clip.mp4` | `▸ 📎 1 media attached (file, 24 B, video/mp4)` | **Ideal for video** |
| 7 | Bracketed paste (spaces, unquoted) | `/tmp/.../my screenshot.png` | **0 attached**; inserts literal text | **Pitfall: spaces break detection** |
| 8 | Bracketed paste (spaces, escaped/quoted) | `/tmp/.../my\ screenshot.png`, `'...'`, or `"..."` | `▸ 📎 1 media attached (file, 70 B, image/png)` | Works (still sanitize filenames!) |
| 9 | Bracketed paste (relative path) | `./screenshot.png` | **0 attached**; inserts literal `./screenshot.png` | **Must be absolute path** |
| 10 | Raw input (`send-keys -l`) | `/tmp/.../screenshot.png` (empty prompt) | **0 attached**; opens `/` slash-command menu (`No matches`, `enter Select`) | **Broken — never use raw input for `/` paths** |
| 11 | Bracketed paste (PDF / CSV / WAV) | `/tmp/.../real.pdf` or `clip.wav` (empty prompt) | **0 attached**; inserts `/tmp/.../real.pdf` AND opens `/` slash-command menu (`No matches`) | **Pitfall: leading `/` triggers slash menu** |
| 12 | Bracketed paste (`@` without space) | `@/tmp/.../report.pdf` (empty prompt) | Inserts text AND opens `@` file-mention dropdown (`enter Select`) | **Pitfall: hijacks `Enter`** |
| 13 | Raw input (`@` without space) | `@/tmp/.../screenshot.png` | Inserts text AND opens `@` file-mention dropdown (`enter Select`) | **Pitfall: hijacks `Enter`** |
| 14 | Bracketed paste (`@` + trailing space) | `@/tmp/.../report.pdf ` (empty prompt) | Clean prompt `> @/tmp/.../report.pdf `, **no dropdown open** | **Ideal for PDFs/CSVs/non-media** |
| 15 | Bracketed paste (`@` on PNG + space) | `@/tmp/.../screenshot.png ` | Clean prompt `> @/tmp/.../screenshot.png `, **0 media attached** (agent reads via tool) | Valid fallback, inferior to #1 for images |

### 1.3 Recommended Injection Contract for `/agy` Uploads

1. **Sanitize uploaded filenames on the server** when writing to `/workspace/.uploads/` (e.g., lowercase/strip whitespace and shell metacharacters, preserve original extension, prepend timestamp or short unique prefix to avoid collisions: `/workspace/.uploads/20261207-080000-my-screenshot.png`). This prevents space-splitting and quoting issues completely.
2. **Dispatch per uploaded file** (never auto-send `\r` / `Enter` so the user stays in control and cannot accidentally submit mid-edit or inside a TUI overlay):
   - **Image/video MIME or extension supported by `agy`** (`.png`, `.jpg`, `.jpeg`, `.gif`, `.webp`, `.bmp`, `.tif`, `.tiff`, `.svg`, `.mp4`, `.mov`, `.webm`, `.avi`): call **`window.term.paste(absPath)`** once per file (with a short tick between multiple files if needed) so `agy` attaches each file as native multimodal media (`📎 N media attached`).
   - **All other files** (`.pdf`, `.csv`, `.tsv`, `.json`, `.xlsx`, `.docx`, `.txt`, `.md`, `.wav`, `.mp3`, `.zip`, code, etc.): call **`window.term.paste('@' + absPath + ' ')`** so the prompt starts with `@` (never triggering `/` slash-commands) and ends with a space (immediately closing the `@`-mention dropdown).
   - **Fallback when `window.term.modes.bracketedPasteMode === false`** (for instance, if the user exited `agy` to a shell or is on a non-bracketed prompt): fall back to `window.term.input('@' + absPath + ' ')` (or shell-safe path) and display a toast showing the saved `/workspace/.uploads/<name>` path with a copy button.

---

## 2. Client-Side Hooks and Constraints in Pinned `ttyd-mobile` `1.7.9`

All line references below are from `revoconner/ttyd-mobile` tag `1.7.9` (commit `da9d60eb61094cbfab0849cea8bb68a3606bf18d`) and `@xterm/xterm` `5.5.0`, cross-checked against the precompiled `src/html.h` bundle built into HolyGravity's image (`Dockerfile:61-65, 136-144`).

### 2.1 Public Surface: `window.term`, `input()`, `paste()`, and Lifecycle Timing

- **Global reference** (`html/src/components/terminal/xterm/index.ts:16-24, 336-342`):
  - `ttyd-mobile` assigns the live `@xterm/xterm` `5.5.0` `Terminal` instance to `window.term` and adds one custom method `window.term.fit()`.
  - `window.term` exposes the full `@xterm/xterm` `5.5.0` API (`typings/xterm.d.ts:993, 1233, 1877`), including:
    - `window.term.input(data: string, wasUserInput?: boolean)` (`CoreTerminal.ts:171-173`) — fires `coreService.triggerDataEvent(data, wasUserInput)` verbatim without bracketed-paste framing.
    - `window.term.paste(data: string)` (`Terminal.ts:890-892`, `Clipboard.ts:13-54`) — normalizes `\r?\n` to `\r`, wraps in `\x1b[200~...\x1b[201~` whenever `coreService.decPrivateModes.bracketedPasteMode && !ignoreBracketedPasteMode`, clears `textarea.value`, and fires `coreService.triggerDataEvent(text, true)`.
    - `window.term.modes.bracketedPasteMode` (`typings/xterm.d.ts:1877`) — readonly boolean reflecting whether `CSI ?2004h` is currently active.
    - `window.term.focus()` — returns focus to `.xterm-helper-textarea`.
- **Wire transport** (`xterm/index.ts:377, 425-440`; `src/protocol.c:312-319`):
  - Both `window.term.input(...)` and `window.term.paste(...)` flow through `terminal.onData(data => sendData(this.applyModifiers(data)))`, which prefixes UTF-8 bytes with `Command.INPUT` (`'0'`, `0x30`), sends a binary WebSocket frame, and `ttyd`'s C backend writes the payload directly to the PTY via `pty_write()`.
  - **Modifier gotcha** (`xterm/index.ts:294-309`): `applyModifiers(data)` checks armed on-screen modifiers on every `onData` call. While `shift` and `ctrl` only apply when `data.length === 1`, `alt` is applied unconditionally (`if (modifiers.has('alt')) data = '\x1b' + data;` at line 307). If a user armed `Alt` on the on-screen keyboard and then pasted/dropped a file, `\x1b` would be prepended to the pasted string (consuming the armed `Alt`). This is rare, and harmless to document (cannot be cleared externally since `pendingModifiers` is private to `Xterm`).
- **Async initialization and reconnect timing** (`html/src/components/terminal/index.tsx:30-33`; `xterm/index.ts:356-364, 454-496`):
  - `Terminal.componentDidMount()` awaits `this.xterm.refreshToken()` (`fetch('/agy/token')`) *before* calling `this.xterm.open()` (which creates `window.term`) and `this.xterm.connect()`.
  - `terminal.onData` is registered inside `onSocketOpen()` (`xterm/index.ts:469`) and disposed on `onSocketClose()` (`xterm/index.ts:478`). Calling `window.term.paste()` or `window.term.input()` while the socket is closed/reconnecting silently drops the data (`if (socket?.readyState !== WebSocket.OPEN) return;`, line 427).
  - On mobile, opening the OS file/photo picker backgrounds the browser tab. When returning, `ttyd-mobile`'s `visibilitychange` handler (`xterm/index.ts:356-364`) immediately reconnects if the WebSocket dropped. Therefore, injected upload JS should:
    1. Never assume `window.term` exists synchronously at script parse time (guard `window.term && typeof window.term.paste === 'function'`).
    2. Always surface the uploaded path in a non-blocking status toast (with a copy/re-insert action) so the user never loses an upload if the socket was mid-reconnect or if `tmux` was in copy-mode.

### 2.2 Intercepting `paste` Without Breaking xterm Text Paste

- **Critical `@xterm/xterm` `5.5.0` constraint** (`src/browser/Terminal.ts:342-344`; `src/browser/Clipboard.ts:42-48`):
  ```ts
  // Terminal.ts:342-344
  const pasteHandlerWrapper = (event: ClipboardEvent): void =>
    handlePasteEvent(event, this.textarea!, this.coreService, this.optionsService);
  this.register(addDisposableDomListener(this.textarea!, 'paste', pasteHandlerWrapper));
  this.register(addDisposableDomListener(this.element!, 'paste', pasteHandlerWrapper));

  // Clipboard.ts:42-48
  export function handlePasteEvent(ev, textarea, coreService, optionsService) {
    ev.stopPropagation();
    if (ev.clipboardData) {
      const text = ev.clipboardData.getData('text/plain');
      paste(text, textarea, coreService, optionsService);
    }
  }
  ```
  - Because xterm calls **`ev.stopPropagation()`** on `.xterm-helper-textarea` in the bubble phase, a normal bubbling `paste` listener on `document`, `window`, or `#terminal-container` will **never receive** paste events when the terminal is focused.
  - **Required pattern**: Attach the paste listener in the **capture phase**: `document.addEventListener('paste', onPaste, true)`.
  - Inside `onPaste(event)`:
    1. Extract files from `event.clipboardData?.items` (`item.kind === 'file'` → `item.getAsFile()`) with fallback to `event.clipboardData?.files`.
    2. If **zero files** are present (ordinary text paste): return immediately without calling `preventDefault()` or `stopPropagation()`. The event continues down to xterm's `handlePasteEvent` with zero overhead or behavioral change.
    3. If **one or more files** are present (e.g., clipboard screenshot or Finder/Explorer copied file): call `event.preventDefault()` and `event.stopPropagation()` (stopping xterm from pasting an empty string or stale filename text), upload the file(s), and inject the returned path(s) via `window.term.paste(...)`.
- **On-screen `Paste` key** (`html/src/components/keyboard/index.tsx:186`; `xterm/index.ts:202-208`):
  - `ttyd-mobile`'s built-in `Paste` button calls `navigator.clipboard.readText()` directly rather than dispatching a DOM `paste` event. It remains 100% untouched.

### 2.3 Intercepting `dragover`/`drop` Without Breaking Selection, Keyboards, or `tmux`

- **No conflicting `dragover`/`drop` handlers in `ttyd-mobile` `1.7.9`**:
  - `ZmodemAddon.trzszInit()` (`html/src/components/terminal/xterm/addons/zmodem.ts:81-89`) only registers `dragover`/`drop` when `clientOptions.enableTrzsz` is `true`.
  - In `app.tsx:16-17`, `enableTrzsz` defaults to `false`, and `s6-overlay/s6-rc.d/terminal-agy/run:34-44` does not enable trzsz. Confirmed in `src/html.h` and `Terminal.ts`: neither `ttyd-mobile` nor `@xterm/xterm` `5.5.0` registers any active `dragover`/`drop` listener.
  - Without `preventDefault()` on `dragover`/`drop`, dropping a file onto `/agy/` causes the browser to navigate away to the dropped file (triggering `ttyd-mobile`'s `beforeunload` confirmation at `xterm/index.ts:325-333`).
- **Safe interception rules**:
  - Guard all drag handlers (`dragenter`, `dragover`, `dragleave`, `drop`) with `hasFiles(event)` (`Array.prototype.indexOf.call(event.dataTransfer?.types || [], 'Files') !== -1`). Ignore non-file drags (such as selected text drags).
  - Bind `dragenter`/`dragover`/`dragleave`/`drop` on `window` (or `document`) so drops anywhere in the viewport — including over the keyboard edge or padding — are caught cleanly rather than navigating the page.
  - Track nested child transitions with a `dragDepth` counter (`+1` on `dragenter`, `-1` on `dragleave`, reset to `0` on `drop` or `dragDepth <= 0`) to toggle a drop-zone visual overlay styled with `pointer-events: none` (so the overlay can never swallow clicks, mouse drags, or touch gestures).
- **Non-interference verification across every interactive surface**:
  - **Desktop xterm text selection** (`Terminal.ts:544, 689-794`): Driven purely by `mousedown`/`mousemove`/`mouseup`. Never fires HTML5 `drag*` with `types.includes('Files')`.
  - **Mobile touch selection (`Sel` mode)** (`xterm/index.ts:216-265`, `style/index.scss:2-9`): Uses capture-phase `pointerdown`/`pointermove`/`pointerup` on `terminal.element` and `touch-action: none`. Completely orthogonal to `paste` and file `drag*`/`drop`.
  - **EN on-screen keyboard** (`keyboard/index.tsx:88-117`) and **TH Kedmanee keyboard** (`scripts/terminal_router_html.py:96-123`): Use `mousedown` and `pointerdown` with `event.preventDefault()`. Completely orthogonal to `paste` and file `drag*`/`drop`.
  - **`tmux 3.8` (`config/tmux.conf`)**: `mouse on` enables SGR mouse reporting (`?1000h`, `?1002h`, `?1006h`) inside `.xterm-screen`, which processes pointer/wheel events, not OS file drops or capture-phase `paste`. Bracketed paste (`?2004h`) passes through `tmux 3.8` transparently to `agy`. *Caveat*: if the user is actively scrolled up in `tmux` copy-mode (`[n/total]`), any programmatic terminal input is consumed by `tmux` copy-mode rather than `agy`; the toast showing `/workspace/.uploads/<file>` mitigates this cleanly.

### 2.4 Mobile File Picker & DOM Layout Constraints

- **`inputmode="none"`** (`xterm/index.ts:351`): `ttyd-mobile` suppresses the OS soft keyboard on `terminal.textarea`. Using a hidden `<input type="file" multiple>` does **not** open the OS text keyboard or interfere with `visualViewport` height/transform adjustments (`terminal/index.tsx:96-109`).
- **iOS Safari activation**: Trigger the hidden `<input type="file" multiple>` via a native `<label for="...">` or inside a synchronous `click` event handler — **not** `pointerdown` with `event.preventDefault()` — because iOS Safari requires a click activation to open the photo/file picker. Reset `input.value = ''` after reading `input.files` so picking the same filename twice still fires `change`.
- **Existing injected chrome coordinates** (`scripts/terminal_router_html.py:19-22`):
  - `.hg-kb-toggle`: `position: fixed; top: calc(8px + env(safe-area-inset-top, 0px)); right: 10px; z-index: 50; width: 34px; height: 30px;`
  - `.hg-kb-lang`: `position: fixed; top: calc(8px + env(safe-area-inset-top, 0px)); right: 50px; z-index: 50; height: 30px; min-width: 38px;`
  - Note also that `terminal_router_html.py:240-258` currently injects the same keyboard script into both `/shell/` and `/agy/` (`INDEX_PATHS = frozenset({"/shell/", "/agy/"})`). If `/agy/` gets an upload/attach button or top bar, coordinate its position/z-index with `.hg-kb-lang` and `.hg-kb-toggle` (and respect `env(safe-area-inset-top, 0px)`), and decide whether file-upload injection is `/agy/`-only or also helpful on `/shell/`.

---

## 3. Terminal Router `client_max_size`, Routing, Ownership, and Basic Auth `fetch()`

### 3.1 Routing & Filesystem Ownership

- **Current catch-all proxy** (`scripts/terminal-router.py:119-122, 342-358, 374`):
  - `create_app()` registers one catch-all route `app.router.add_route("*", "/{tail:.*}", handle)`.
  - `handle()` verifies `is_authenticated(request)` first (returning `401` + `WWW-Authenticate: Basic realm="holygravity"`), then delegates to `route(request.raw_path)`.
  - Today, `route()` maps **every** `/agy/...` path to `AGY_BACKEND` (`http://127.0.0.1:7683`, `ttyd`). A router-owned upload handler (e.g., `POST /agy/upload` or `POST /api/uploads`) must be matched *after* `is_authenticated(request)` and *before* `route()` proxies to `AGY_BACKEND`.
- **Process UID/GID** (`s6-overlay/s6-rc.d/terminal-router/run:17-19`):
  - The terminal router executes under `/command/s6-setuidgid dev` with working directory `/workspace`.
  - Files written by `terminal-router.py` into `/workspace/.uploads/` automatically have the exact mapped `dev` (`PUID:PGID`) ownership as `agy` and `shell` — no `chown` step is needed.

### 3.2 `client_max_size` (16 MiB) in `aiohttp 3.14.5`

- `scripts/terminal-router.py:373` initializes `web.Application(client_max_size=16 * 1024 * 1024)` (16 MiB).
- Verified directly in `aiohttp` tag `v3.14.5` (`aiohttp/web_request.py:712-879` and `aiohttp/multipart.py:284-367, 709-858`):
  - **`request.read()`** (`web_request.py:742-763`, used by `proxy_http` at `terminal-router.py:208`): buffers the full request body in RAM and raises `HTTPRequestEntityTooLarge` (413) if `len(body) > client_max_size`.
  - **`request.post()`** (`web_request.py:787-879`): parses `multipart/form-data`, spools files > 1 MiB to `SpooledTemporaryFile`, and enforces `payload.total_bytes <= client_max_size` (raising 413). Note that `payload.total_bytes` includes multipart boundaries and headers, so a 16.0 MiB file uploaded via `FormData` exceeds 16 MiB and triggers 413.
  - **`request.multipart()`** (`web_request.py:776-785`, `multipart.py:336-357, 359+`): passes `client_max_size` into `MultipartReader` / `BodyPartReader`. Calling `part.read()` enforces `len(data) <= client_max_size` per part in memory, whereas **streaming via `while chunk := await part.read_chunk(65536):` does NOT buffer in RAM and does NOT enforce `client_max_size` automatically**.
- **Design recommendation**:
  - Stream uploaded multipart file parts using `reader = await request.multipart()` + `part.read_chunk(65536)` directly to a temporary file in `/workspace/.uploads/` (with atomic `os.replace()` on success and cleanup on error/abort) while enforcing an **explicit byte counter** (plus an upfront `Content-Length` fast-reject returning JSON 413).
  - Choose an explicit upload limit of at least **20–25 MiB per file** (to cover `agy`'s 20 MB media attachment ceiling cleanly without hitting a 16 MiB cliff) — or higher (e.g., 50 MiB) if large PDFs/CSVs are expected — while keeping `client_max_size = 16 MiB` intact for buffered non-streaming routes and `proxy_http`.

### 3.3 HTTP Basic Auth + `fetch()` POST Uploads from `/agy/`

- **Same-origin credential attachment** (WHATWG Fetch Standard §5.4; `scripts/terminal-router.py:92-104, 343-348`):
  - `fetch()` defaults to `credentials: 'same-origin'`, which automatically includes the browser's cached HTTP Basic `Authorization` header for authenticated same-origin requests. (`ttyd-mobile` itself relies on this for `fetch('/agy/token')` at `xterm/index.ts:314`.)
  - **Explicitly pass `credentials: 'same-origin'`** in every injected `fetch()` call: `ttyd-mobile` imports `whatwg-fetch` (`html/src/index.tsx:4`), and while modern browsers use native `window.fetch`, explicit `credentials: 'same-origin'` eliminates any ambiguity.
  - Do **not** manually set the `Content-Type` header when sending `body: formData`; let the browser generate `multipart/form-data; boundary=...`.
- **RFC 9110 §11.6.2 Basic Auth protection-space path prefix trap**:
  - Under RFC 9110 §11.6.2 (HTTP Authentication protection space, inherited from RFC 7617 / RFC 7235 §2.2), a browser scopes preemptive `Authorization: Basic` reuse to the **origin + authenticated path prefix**.
  - If a user navigates directly to `/agy/` (without first loading `/`), the browser preemptively attaches `Authorization` to `/agy/...` (e.g., `/agy/token`, `/agy/ws`, `/agy/upload`), **but may omit `Authorization` on the first `POST` to a sibling path such as `/api/uploads`**, expecting a `401` challenge with `realm="holygravity"` before retrying.
  - Receiving `401 Unauthorized` on a large `POST` upload (especially if the server responds 401 before draining the request body) causes double transmission at best and a dropped connection (`ERR_CONNECTION_RESET` / `TypeError: Failed to fetch`) on some browsers/proxies.
  - **Mitigation**: Either mount the `/agy` upload endpoint **under `/agy/`** (e.g., `POST /agy/upload`, intercepted by `terminal-router.py` before proxying to `AGY_BACKEND`), or if a shared endpoint like `/api/uploads` is chosen, ensure either the user already authenticated at `/` (the Home Dashboard covers all paths on the origin) or warm the credential cache with a tiny `HEAD`/`GET` before streaming a multi-MB `POST` (or handle a 401 retry cleanly).
- **CSRF note** (relevant to map #29's security hardening item):
  - Because browsers auto-attach cached HTTP Basic credentials to same-origin requests, adding a custom header on `fetch()` uploads (e.g., `X-Requested-With: holygravity`) and validating it alongside `Origin` / `Sec-Fetch-Site` on mutating endpoints blocks cross-site HTML `<form>` CSRF cleanly without adding extra round trips.

---

## Primary Sources Cited

1. HolyGravity repository:
   - `Dockerfile` (lines 55–145, 201, 298–314, 406, 424)
   - `scripts/terminal-router.py` (lines 38–138, 204–257, 342–377)
   - `scripts/terminal_router_html.py` (lines 17–138, 240–258)
   - `scripts/install-developer-tools.sh` (line 286: `aiohttp==3.14.5`)
   - `s6-overlay/s6-rc.d/terminal-agy/run` (lines 22–44)
   - `s6-overlay/s6-rc.d/terminal-router/run` (lines 17–19)
   - `config/tmux.conf` (lines 1–16)
2. Antigravity CLI official documentation & runtime binary (`agy 1.5.25`):
   - `https://antigravity.google/docs/cli/prompting.md` (*The prompt box*, *Attaching media*)
   - `https://antigravity.google/docs/at-mentions.md` (*Antigravity CLI — Mention files and directories*, *What the agent receives*)
   - `https://antigravity.google/docs/cli/reference.md` (*Default keybindings*, *Configuration keys*)
   - `https://antigravity.google/docs/cli/troubleshooting.md` (*Enable emulator clipboard forwarding*)
   - `https://antigravity.google/docs/changelog.md` (CLI entries: Wayland/X11 clipboard, local tmux image pasting, 20 MB attachment limit, `@` completion)
   - Live empirical PTY & `tmux 3.8` (`config/tmux.conf`) tests against `agy 1.5.25`
3. Pinned `revoconner/ttyd-mobile` `1.7.9` (commit `da9d60eb61094cbfab0849cea8bb68a3606bf18d`, SHA-256 `8b2281a8c6c266ca29feee9b1d514fee1887b334d99efefff57f597a0318fb85`):
   - `html/src/components/terminal/xterm/index.ts` (lines 16–24, 202–265, 294–399, 425–496, 561–575)
   - `html/src/components/terminal/index.tsx` (lines 30–122)
   - `html/src/components/terminal/xterm/addons/zmodem.ts` (lines 65–91)
   - `html/src/components/keyboard/index.tsx` (lines 88–117, 186)
   - `html/src/components/app.tsx` (lines 8–22)
   - `html/src/index.tsx` (line 4: `import 'whatwg-fetch'`)
   - `html/src/style/index.scss` (lines 1–42)
   - `src/protocol.c` (lines 311–320) and `src/html.h` (verified compiled output)
4. Pinned `@xterm/xterm` `5.5.0` (`https://github.com/xtermjs/xterm.js/tree/5.5.0`):
   - `src/common/CoreTerminal.ts` (lines 171–173: `input()`)
   - `src/browser/Terminal.ts` (lines 342–344, 544, 689–794, 890–892: `paste()`)
   - `src/browser/Clipboard.ts` (lines 13–54: `handlePasteEvent()` with `ev.stopPropagation()`, `paste()`)
   - `typings/xterm.d.ts` (lines 993, 1233, 1877: `input`, `paste`, `modes.bracketedPasteMode`)
5. Pinned `aiohttp` `3.14.5` (`https://github.com/aio-libs/aiohttp/tree/v3.14.5`) & Web/HTTP standards:
   - `aiohttp/web_request.py` (lines 712–879: `content`, `read`, `multipart`, `post`)
   - `aiohttp/multipart.py` (lines 284–367, 709–858: `BodyPartReader.read` vs `read_chunk`, `MultipartReader`)
   - WHATWG Fetch Standard (`https://fetch.spec.whatwg.org/`, `Request` default `credentials: "same-origin"`)
   - RFC 9110 §11.6.2 & RFC 7617 (HTTP Basic Authentication protection-space path scoping)
