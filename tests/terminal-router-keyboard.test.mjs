import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';

const repoRoot = fileURLToPath(new URL('..', import.meta.url));

function runPython(source, input) {
  const result = spawnSync('python3', ['-I', '-c', source], {
    cwd: repoRoot,
    input,
    encoding: 'utf8',
  });
  assert.equal(result.status, 0, result.stderr);
  return result.stdout;
}

function inject(html) {
  const output = runPython(
    [
      'import json, sys',
      'sys.path.insert(0, "scripts")',
      'import terminal_router_html as helper',
      'json.dump({"html": helper.inject_keyboard_toggle(sys.stdin.read())}, sys.stdout)',
    ].join('\n'),
    html,
  );
  return JSON.parse(output).html;
}

function rewrite(payloadBase64, contentType, contentEncoding) {
  const source = [
    'import base64, json, sys',
    'sys.path.insert(0, "scripts")',
    'import terminal_router_html as helper',
    'request = json.load(sys.stdin)',
    'body, removed = helper.rewrite_index_html(',
    '    base64.b64decode(request["payload"]), request["type"], request["encoding"])',
    'json.dump({"body": base64.b64encode(body).decode(), "removed": removed}, sys.stdout)',
  ].join('\n');
  const output = runPython(
    source,
    JSON.stringify({
      payload: payloadBase64,
      type: contentType,
      encoding: contentEncoding,
    }),
  );
  const parsed = JSON.parse(output);
  return {
    body: Buffer.from(parsed.body, 'base64'),
    removed: parsed.removed,
  };
}

function rewriteResponse(method, target, payloadBase64, contentType, contentEncoding) {
  const source = [
    'import base64, json, sys',
    'sys.path.insert(0, "scripts")',
    'import terminal_router_html as helper',
    'request = json.load(sys.stdin)',
    'body, removed = helper.rewrite_response(',
    '    request["method"], request["target"], base64.b64decode(request["payload"]),',
    '    request["type"], request["encoding"])',
    'json.dump({"body": base64.b64encode(body).decode(), "removed": removed}, sys.stdout)',
  ].join('\n');
  const output = runPython(
    source,
    JSON.stringify({
      method,
      target,
      payload: payloadBase64,
      type: contentType,
      encoding: contentEncoding,
    }),
  );
  const parsed = JSON.parse(output);
  return {
    body: Buffer.from(parsed.body, 'base64'),
    removed: parsed.removed,
  };
}

const page = '<html><head><title>t</title></head><body><script>x()</script></body></html>';

test('the injected control hides the keyboard on fine pointers and persists the choice', () => {
  const html = inject(page);
  assert.match(html, /\(hover: hover\) and \(pointer: fine\)/);
  assert.match(html, /holygravity\.keyboard/);
  assert.match(html, /hg-kb-hidden/);
  assert.match(html, /hg-kb-toggle/);
  assert.match(html, /dispatchEvent\(new Event\("resize"\)\)/);
  assert.match(html, /try \{ stored = localStorage\.getItem\(KEY\); \} catch \(e\) \{\}/);
  assert.match(html, /try \{ localStorage\.setItem\(KEY, hidden \? "hidden" : "shown"\); \} catch \(e\) \{\}/);
});

test('style lands in head and the control lands before body close', () => {
  const html = inject(page);
  const style = html.indexOf('<style>');
  const head = html.indexOf('</head>');
  const control = html.indexOf('class="hg-kb-toggle"');
  const body = html.indexOf('</body>');
  assert.ok(style >= 0 && style < head, 'style must be inside head');
  assert.ok(control > head && control < body, 'control must be inside body');
  assert.ok(html.includes('<script>x()</script>'), 'original markup preserved');
});

test('injection is idempotent', () => {
  const once = inject(page);
  const twice = inject(once);
  assert.equal(twice, once);
  assert.equal(twice.match(/class="hg-kb-toggle"/g).length, 1);
  assert.equal(twice.match(/class="keyboard hg-th-keyboard"/g).length, 1);
});

test('documents without head or body anchors still get one control', () => {
  const html = inject('<div>only</div>');
  assert.equal(html.match(/class="hg-kb-toggle"/g).length, 1);
  assert.ok(html.startsWith('<style>'));
  assert.ok(html.includes('<div>only</div>'));
});

test('non-html responses pass through untouched', () => {
  const result = rewrite(Buffer.from('{"ok":true}').toString('base64'), 'application/json', '');
  assert.deepEqual(result, { body: Buffer.from('{"ok":true}'), removed: false });
});

test('gzip-encoded html is decoded, injected, and flagged for header removal', () => {
  const gzipped = runPython(
    [
      'import base64, gzip, sys',
      'sys.stdout.write(base64.b64encode(gzip.compress(sys.stdin.buffer.read())).decode())',
    ].join('\n'),
    page,
  );
  const result = rewrite(gzipped, 'text/html; charset=utf-8', 'gzip');
  assert.equal(result.removed, true);
  assert.match(result.body.toString('utf8'), /hg-kb-toggle/);
});

test('unknown content encodings pass through untouched', () => {
  const result = rewrite(Buffer.from(page).toString('base64'), 'text/html', 'br');
  assert.deepEqual(result, { body: Buffer.from(page), removed: false });
});

test('the index response is rewritten for both endpoints and query strings', () => {
  for (const target of ['/shell/', '/agy/', '/shell/?arg=x']) {
    const result = rewriteResponse(
      'GET',
      target,
      Buffer.from(page).toString('base64'),
      'text/html; charset=utf-8',
      '',
    );
    assert.match(result.body.toString('utf8'), /class="hg-kb-toggle"/);
    assert.equal(result.removed, false);
  }
});

test('gzip-encoded index responses drop the encoding header', () => {
  const gzipped = runPython(
    [
      'import base64, gzip, sys',
      'sys.stdout.write(base64.b64encode(gzip.compress(sys.stdin.buffer.read())).decode())',
    ].join('\n'),
    page,
  );
  const result = rewriteResponse(
    'GET',
    '/shell/',
    gzipped,
    'text/html; charset=utf-8',
    'gzip',
  );
  assert.equal(result.removed, true);
  assert.match(result.body.toString('utf8'), /hg-kb-toggle/);
});

test('non-index html (ttyd 404) and HEAD responses pass through untouched', () => {
  const notFound = '<html><body>404 not found</body></html>';
  for (const [method, target] of [
    ['GET', '/shell/nope'],
    ['GET', '/agy/nope'],
    ['HEAD', '/shell/'],
  ]) {
    const result = rewriteResponse(
      method,
      target,
      Buffer.from(notFound).toString('base64'),
      'text/html',
      '',
    );
    assert.deepEqual(result, { body: Buffer.from(notFound), removed: false });
  }
});

const routerSource = readFileSync(
  fileURLToPath(new URL('../scripts/terminal-router.py', import.meta.url)),
  'utf8',
);
const dockerfile = readFileSync(
  fileURLToPath(new URL('../Dockerfile', import.meta.url)),
  'utf8',
);

test('the router imports and calls the HTML rewriter', () => {
  assert.match(
    routerSource,
    /from terminal_router_html import is_terminal_index, rewrite_response/,
  );
  assert.match(routerSource, /rewrite_response\(/);
  assert.match(routerSource, /del response_headers\["Content-Encoding"\]/);
});

test('the router skips aiohttp default headers for the terminal index', () => {
  assert.match(routerSource, /skip_auto_headers=\("Accept-Encoding",\)/);
  assert.match(routerSource, /accept-encoding/i);
});

test('the image ships the helper next to the router', () => {
  assert.match(
    dockerfile,
    /COPY scripts\/terminal_router_html\.py \/usr\/local\/bin\/terminal_router_html\.py/,
  );
});

test('the Thai keyboard ships the full Kedmanee layout', () => {
  const html = inject(page);
  const start = html.indexOf('class="keyboard hg-th-keyboard"');
  assert.ok(start >= 0, 'Thai keyboard container missing');
  const block = html.slice(start, html.indexOf('</script>', start));
  assert.equal((block.match(/<div class="kb-row">/g) || []).length, 5);
  for (const pair of [
    'data-char="ๅ" data-shift="+"',
    'data-char="/" data-shift="๑"',
    'data-char="ๆ" data-shift="๐"',
    'data-char="ไ" data-shift="&quot;"',
    'data-char="ฟ" data-shift="ฤ"',
    'data-char="ผ" data-shift="("',
    'data-char="ฝ" data-shift="ฦ"',
  ]) {
    assert.ok(block.includes(pair), `Kedmanee key missing: ${pair}`);
  }
  for (const control of ['data-key="shift"', 'data-key="backspace"', 'data-key="enter"', 'kb-space']) {
    assert.ok(block.includes(control), `control missing: ${control}`);
  }
});

test('the Thai keyboard is hidden until Thai mode is active', () => {
  const html = inject(page);
  for (const rule of [
    '.hg-th-keyboard{display:none',
    'html.hg-th-active:not(.hg-kb-hidden) .hg-th-keyboard{display:flex}',
    'html.hg-th-active .keyboard:not(.hg-th-keyboard){display:none!important}',
    '.hg-th-keyboard .kb-key{font-size:15px}',
  ]) {
    assert.ok(html.includes(rule), `style missing: ${rule}`);
  }
});

test('the language toggle persists and composes with keyboard visibility', () => {
  const html = inject(page);
  assert.match(html, /class="hg-kb-lang"/);
  assert.ok(html.includes('holygravity.keyboard.lang'));
  assert.ok(html.includes('try { storedLang = localStorage.getItem(LANG_KEY); } catch (e) {}'));
  assert.ok(html.includes('try { localStorage.setItem(LANG_KEY, lang); } catch (e) {}'));
  assert.ok(html.includes('root.classList.toggle("hg-th-active", lang === "th")'));
  assert.ok(html.includes('lang = lang === "th" ? "en" : "th"'));
});

test('Thai keys use the exposed xterm input path and refit', () => {
  const html = inject(page);
  assert.ok(html.includes('var term = window.term;'));
  assert.ok(html.includes('typeof term.input !== "function"'));
  assert.ok(html.includes('term.input(text)'));
  assert.ok(html.includes('if (window.term && typeof window.term.fit === "function") window.term.fit();'));
  assert.ok(html.includes('window.dispatchEvent(new Event("resize"))'));
  assert.ok(html.includes('container.appendChild(thai)'));
});

test('shift, backspace repeat, and language switch reset correctly', () => {
  const html = inject(page);
  assert.ok(html.includes('shift = !shift'));
  assert.ok(html.includes('if (shift) { shift = false; renderThai(); }'));
  assert.ok(html.includes('setInterval(function () { send("\\x7f"); }, 75)'));
  assert.ok(html.includes('addEventListener("pointerup", stop)'));
  assert.ok(html.includes('addEventListener("pointerleave", stop)'));
  assert.ok(html.includes('addEventListener("pointercancel", stop)'));
  assert.ok(html.includes('key.addEventListener("pointerdown"'));
  assert.ok(!html.includes('key.addEventListener("click"'));
  assert.ok(html.includes('shift = false;'));
});
