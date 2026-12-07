import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';
import vm from 'node:vm';

const repoRoot = fileURLToPath(new URL('..', import.meta.url));

function runPython(source, input = '') {
  const result = spawnSync('python3', ['-I', '-c', source], {
    cwd: repoRoot,
    input,
    encoding: 'utf8',
  });
  assert.equal(result.status, 0, result.stderr);
  return result.stdout;
}

function getDashboardHtml() {
  const output = runPython(
    [
      'import json, sys',
      'sys.path.insert(0, "scripts")',
      'from holygravity_router.dashboard import render_dashboard_html',
      'json.dump({"html": render_dashboard_html()}, sys.stdout)',
    ].join('\n'),
  );
  return JSON.parse(output).html;
}

function getTerminalHtml(target) {
  const page =
    '<html><head><title>ttyd</title></head><body><div id="terminal-container"></div><script>void 0;</script></body></html>';
  const output = runPython(
    [
      'import base64, json, sys',
      'sys.path.insert(0, "scripts")',
      'import terminal_router_html as helper',
      'req = json.load(sys.stdin)',
      'body, _ = helper.rewrite_response("GET", req["target"], req["html"].encode("utf-8"), "text/html; charset=utf-8", "")',
      'json.dump({"html": body.decode("utf-8")}, sys.stdout)',
    ].join('\n'),
    JSON.stringify({ target, html: page }),
  );
  return JSON.parse(output).html;
}

function extractScripts(html) {
  return [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)]
    .map((match) => match[1])
    .filter((body) => body.trim() !== '');
}

// Minimal DOM tree parser & querySelector shim sufficient to run our real
// router-generated vanilla JS in Node without external browser dependencies.
class MiniClassList {
  constructor(el) {
    this.el = el;
    this.set = new Set((el.attrs.class || '').split(/\s+/).filter(Boolean));
  }
  sync() {
    this.el.attrs.class = [...this.set].join(' ');
  }
  contains(name) {
    return this.set.has(name);
  }
  add(name) {
    this.set.add(name);
    this.sync();
  }
  remove(name) {
    this.set.delete(name);
    this.sync();
  }
  toggle(name, force) {
    const on = force === undefined ? !this.set.has(name) : Boolean(force);
    if (on) this.set.add(name);
    else this.set.delete(name);
    this.sync();
    return on;
  }
}

class MiniElement {
  constructor(tag, attrs = {}) {
    this.tagName = tag.toUpperCase();
    this.attrs = { ...attrs };
    this.children = [];
    this.parentNode = null;
    this._text = '';
    this.hidden = 'hidden' in attrs;
    this.disabled = 'disabled' in attrs;
    this.checked = 'checked' in attrs;
    this.title = attrs.title || '';
    this.lang = attrs.lang || '';
    this.listeners = new Map();
    this.classList = new MiniClassList(this);
  }
  get className() {
    return this.attrs.class || '';
  }
  set className(value) {
    const str = String(value);
    this.attrs.class = str;
    this.classList.set = new Set(str.split(/\s+/).filter(Boolean));
  }
  get textContent() {
    if (this.children.length === 0) return this._text;
    return this.children.map((child) => child.textContent).join('');
  }
  set textContent(value) {
    this.children = [];
    this._text = String(value);
  }
  appendChild(child) {
    if (child.parentNode) {
      child.parentNode.children = child.parentNode.children.filter((c) => c !== child);
    }
    child.parentNode = this;
    this.children.push(child);
    return child;
  }
  getAttribute(name) {
    return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null;
  }
  setAttribute(name, value) {
    const str = String(value);
    this.attrs[name] = str;
    if (name === 'title') this.title = str;
    if (name === 'lang') this.lang = str;
  }
  removeAttribute(name) {
    delete this.attrs[name];
  }
  hasAttribute(name) {
    return Object.prototype.hasOwnProperty.call(this.attrs, name);
  }
  addEventListener(type, fn) {
    if (!this.listeners.has(type)) this.listeners.set(type, []);
    this.listeners.get(type).push(fn);
  }
  dispatch(type, event = {}) {
    let stopped = false;
    const fullEvent = {
      type,
      target: this,
      preventDefault() {},
      stopPropagation() {
        stopped = true;
      },
      ...event,
    };
    let node = this;
    while (node) {
      for (const fn of node.listeners.get(type) || []) {
        fn(fullEvent);
      }
      if (stopped) break;
      node = node.parentNode;
    }
  }
  matches(selector) {
    const s = selector.trim();
    if (s.startsWith('.')) return this.classList.contains(s.slice(1));
    if (s.startsWith('#')) return this.attrs.id === s.slice(1);
    const attrEq = s.match(/^\[([^\]=]+)="([^"]*)"\]$/);
    if (attrEq) return this.getAttribute(attrEq[1]) === attrEq[2];
    const attrOnly = s.match(/^\[([^\]]+)\]$/);
    if (attrOnly) return this.hasAttribute(attrOnly[1]);
    return this.tagName === s.toUpperCase();
  }
  querySelectorAll(selector) {
    const out = [];
    const walk = (node) => {
      for (const child of node.children) {
        if (child.matches(selector)) out.push(child);
        walk(child);
      }
    };
    walk(this);
    return out;
  }
  querySelector(selector) {
    return this.querySelectorAll(selector)[0] || null;
  }
}

function parseTagAttrs(attrText) {
  const attrs = {};
  for (const [, k, v1, v2] of attrText.matchAll(/([a-zA-Z0-9_-]+)(?:="([^"]*)"|='([^']*)')?/g)) {
    attrs[k] = v1 ?? v2 ?? '';
  }
  return attrs;
}

const VOID_TAGS = new Set(['meta', 'link', 'br', 'hr', 'img', 'input']);

function applyHtmlToken(stack, match) {
  const [, closing, tag, attrText, text] = match;
  if (text !== undefined) {
    if (text.trim() !== '' && stack.length > 0) {
      const current = stack[stack.length - 1];
      if (current.children.length === 0) current._text += text;
    }
    return;
  }
  const lowerTag = tag.toLowerCase();
  if (closing) {
    if (stack.length > 1) stack.pop();
    return;
  }
  const el = new MiniElement(lowerTag, parseTagAttrs(attrText));
  stack[stack.length - 1].appendChild(el);
  if (!VOID_TAGS.has(lowerTag) && !attrText.trim().endsWith('/')) {
    stack.push(el);
  }
}

function parseMiniDom(html) {
  const withoutHeadScripts = html
    .replace(/<style\b[^>]*>[\s\S]*?<\/style>/gi, '')
    .replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, '');

  const htmlTag = withoutHeadScripts.match(/<html\b([^>]*)>/i);
  const docEl = new MiniElement('html', htmlTag ? parseTagAttrs(htmlTag[1]) : {});
  const body = new MiniElement('body');
  docEl.appendChild(body);

  const bodyMatch = withoutHeadScripts.match(/<body\b[^>]*>([\s\S]*?)<\/body>/i);
  const bodyHtml = bodyMatch ? bodyMatch[1] : withoutHeadScripts;
  const stack = [body];
  for (const match of bodyHtml.matchAll(/<(\/)?([a-zA-Z0-9-]+)([^>]*)>|([^<]+)/g)) {
    applyHtmlToken(stack, match);
  }

  return {
    documentElement: docEl,
    body,
    title: '',
    createElement(tag) {
      return new MiniElement(tag);
    },
    getElementById(id) {
      return docEl.querySelector(`#${id}`);
    },
    querySelector(sel) {
      return docEl.querySelector(sel);
    },
    querySelectorAll(sel) {
      return docEl.querySelectorAll(sel);
    },
  };
}

function createStorage(initial = {}) {
  const store = new Map(Object.entries(initial));
  return {
    _map: store,
    getItem(key) {
      return store.has(key) ? store.get(key) : null;
    },
    setItem(key, value) {
      store.set(key, String(value));
    },
    removeItem(key) {
      store.delete(key);
    },
  };
}

function mountPage(
  html,
  { pathname = '/', storage = createStorage(), finePointer = true, fetchImpl = null } = {},
) {
  const document = parseMiniDom(html);
  const windowListeners = new Map();
  let fitCount = 0;
  let resizeCount = 0;
  const termInputs = [];
  const copiedTexts = [];

  const termMock = {
    input(text) {
      termInputs.push(text);
    },
  };
  termMock['fit'] = () => {
    fitCount += 1;
  };

  const windowObj = {
    document,
    localStorage: storage,
    location: { pathname },
    term: termMock,
    navigator: {
      clipboard: {
        writeText(text) {
          copiedTexts.push(text);
          return Promise.resolve();
        },
      },
    },
    matchMedia(query) {
      return {
        matches: query.includes('pointer: fine') ? finePointer : false,
      };
    },
    Event: class MiniEvent {
      constructor(type) {
        this.type = type;
      }
    },
    CustomEvent: class MiniCustomEvent {
      constructor(type, init = {}) {
        this.type = type;
        this.detail = init.detail;
      }
    },
    addEventListener(type, fn) {
      if (!windowListeners.has(type)) windowListeners.set(type, []);
      windowListeners.get(type).push(fn);
    },
    dispatchEvent(ev) {
      if (ev && ev.type === 'resize') resizeCount += 1;
      for (const fn of windowListeners.get(ev.type) || []) {
        fn(ev);
      }
    },
    requestAnimationFrame(fn) {
      fn();
    },
    setTimeout,
    clearTimeout,
    setInterval,
    clearInterval,
  };
  if (fetchImpl) {
    windowObj.fetch = fetchImpl;
  }
  windowObj.window = windowObj;

  const context = vm.createContext(windowObj);
  for (const script of extractScripts(html)) {
    vm.runInContext(script, context);
  }

  return {
    window: windowObj,
    document,
    storage,
    copiedTexts,
    get fitCount() {
      return fitCount;
    },
    get resizeCount() {
      return resizeCount;
    },
    termInputs,
  };
}

test('every script block on /, /agy/, and /shell/ parses as valid JavaScript', () => {
  for (const [label, html] of [
    ['/', getDashboardHtml()],
    ['/agy/', getTerminalHtml('/agy/')],
    ['/shell/', getTerminalHtml('/shell/')],
  ]) {
    const scripts = extractScripts(html);
    assert.ok(scripts.length >= 2, `${label} should contain injected scripts`);
    for (const body of scripts) {
      assert.doesNotThrow(() => new Function(body), `${label} script has a syntax error`);
    }
  }
});

test('Dashboard EN/TH toggle switches all chrome & Dashboard copy and persists across reloads', () => {
  const dashboardHtml = getDashboardHtml();
  const storage = createStorage();

  const first = mountPage(dashboardHtml, { pathname: '/', storage });
  assert.equal(first.document.documentElement.lang, 'en');
  assert.equal(first.document.querySelector('[data-i18n="hero.title"]').textContent, 'Ready to vibe code?');
  assert.equal(first.document.querySelector('[data-i18n="nav.home"]').textContent, 'Home');
  assert.equal(first.document.querySelector('[data-i18n="nav.database"]').textContent, 'Database');
  const langBtn = first.document.querySelector('[data-hg-lang-toggle]');
  assert.equal(langBtn.textContent, 'ไทย');

  // Switch EN -> TH
  langBtn.dispatch('click');
  assert.equal(first.document.documentElement.lang, 'th');
  assert.equal(storage.getItem('holygravity.lang'), 'th');
  assert.equal(storage.getItem('holygravity.keyboard.lang'), 'th');
  assert.equal(langBtn.textContent, 'EN');
  assert.equal(
    first.document.querySelector('[data-i18n="hero.title"]').textContent,
    'พร้อมเริ่ม Vibe Code แล้วหรือยัง?',
  );
  assert.equal(first.document.querySelector('[data-i18n="nav.home"]').textContent, 'หน้าหลัก');
  assert.equal(first.document.querySelector('[data-i18n="nav.agent"]').textContent, 'เอเจนต์');
  assert.equal(first.document.querySelector('[data-i18n="nav.database"]').textContent, 'ฐานข้อมูล');
  assert.equal(
    first.document.querySelector('[data-i18n="apps.title"]').textContent,
    'แอปที่กำลังรันอยู่',
  );
  assert.equal(
    first.document.querySelector('[data-i18n="projects.title"]').textContent,
    'โปรเจกต์ & ย้อนเวลา (Time Machine)',
  );

  // Reload Dashboard with persisted storage -> remains Thai
  const reloaded = mountPage(dashboardHtml, { pathname: '/', storage });
  assert.equal(reloaded.document.documentElement.lang, 'th');
  assert.equal(reloaded.document.querySelector('[data-i18n="nav.home"]').textContent, 'หน้าหลัก');
  assert.equal(reloaded.document.querySelector('[data-hg-lang-toggle]').textContent, 'EN');

  // Switch TH -> EN and confirm persistence
  reloaded.document.querySelector('[data-hg-lang-toggle]').dispatch('click');
  assert.equal(reloaded.document.documentElement.lang, 'en');
  assert.equal(storage.getItem('holygravity.lang'), 'en');
  assert.equal(storage.getItem('holygravity.keyboard.lang'), 'en');
  assert.equal(reloaded.document.querySelector('[data-i18n="nav.home"]').textContent, 'Home');
});

test('EN/TH preference stays coordinated across Dashboard, /agy/, and /shell/ while keyboard visibility stays independent', () => {
  const dashboardHtml = getDashboardHtml();
  const agyHtml = getTerminalHtml('/agy/');
  const shellHtml = getTerminalHtml('/shell/');
  const storage = createStorage();

  // Start on Dashboard and switch to Thai
  const dash = mountPage(dashboardHtml, { pathname: '/', storage });
  dash.document.querySelector('[data-hg-lang-toggle]').dispatch('click');
  assert.equal(storage.getItem('holygravity.lang'), 'th');

  // Open /agy/ on desktop (fine pointer): Thai mode active, tabs in Thai, keyboard still hidden by default
  const agy = mountPage(agyHtml, { pathname: '/agy', storage, finePointer: true });
  assert.equal(agy.document.documentElement.classList.contains('hg-th-active'), true);
  assert.equal(agy.document.documentElement.classList.contains('hg-kb-hidden'), true);
  assert.equal(agy.document.querySelector('[data-i18n="nav.agent"]').textContent, 'เอเจนต์');
  assert.equal(agy.document.querySelector('.hg-kb-lang').textContent, 'EN');
  assert.ok(agy.fitCount > 0, 'terminal should refit on init');

  // Show keyboard independently without changing language
  agy.document.querySelector('.hg-kb-toggle').dispatch('click');
  assert.equal(agy.document.documentElement.classList.contains('hg-kb-hidden'), false);
  assert.equal(agy.document.documentElement.classList.contains('hg-th-active'), true);
  assert.equal(storage.getItem('holygravity.keyboard'), 'shown');

  // Toggle language back to EN inside /agy/ via pointerdown (mobile touch path)
  agy.document.querySelector('.hg-kb-lang').dispatch('pointerdown');
  assert.equal(agy.document.documentElement.classList.contains('hg-th-active'), false);
  assert.equal(agy.document.documentElement.classList.contains('hg-kb-hidden'), false);
  assert.equal(agy.document.querySelector('[data-i18n="nav.agent"]').textContent, 'Agent');
  assert.equal(agy.document.querySelector('.hg-kb-lang').textContent, 'ไทย');
  assert.equal(storage.getItem('holygravity.lang'), 'en');
  assert.equal(storage.getItem('holygravity.keyboard.lang'), 'en');

  // Navigating to /shell/ reflects EN language AND persisted shown keyboard
  const shell = mountPage(shellHtml, { pathname: '/shell', storage, finePointer: true });
  assert.equal(shell.document.documentElement.classList.contains('hg-th-active'), false);
  assert.equal(shell.document.documentElement.classList.contains('hg-kb-hidden'), false);
  assert.equal(shell.document.querySelector('[data-i18n="nav.shell"]').textContent, 'Shell');
});

test('legacy holygravity.keyboard.lang preference upgrades seamlessly to shared EN/TH chrome', () => {
  const storage = createStorage({ 'holygravity.keyboard.lang': 'th' });
  const dash = mountPage(getDashboardHtml(), { pathname: '/', storage });
  assert.equal(dash.document.documentElement.lang, 'th');
  assert.equal(dash.document.querySelector('[data-i18n="nav.home"]').textContent, 'หน้าหลัก');
});

test('Dashboard First-Run Status Checklist collapses, updates localized button text, and persists across reloads', () => {
  const dashboardHtml = getDashboardHtml();
  const storage = createStorage();

  const page = mountPage(dashboardHtml, { pathname: '/', storage });
  const body = page.document.getElementById('hg-checklist-body');
  const toggle = page.document.getElementById('hg-checklist-toggle');

  assert.equal(body.hidden, false);
  assert.equal(toggle.getAttribute('aria-expanded'), 'true');
  assert.equal(toggle.textContent, 'Hide');

  toggle.dispatch('click');
  assert.equal(body.hidden, true);
  assert.equal(toggle.getAttribute('aria-expanded'), 'false');
  assert.equal(toggle.textContent, 'Show');
  assert.equal(storage.getItem('holygravity.checklist.collapsed'), '1');

  // Switching to Thai while collapsed updates toggle label to แสดง
  page.document.querySelector('[data-hg-lang-toggle]').dispatch('click');
  assert.equal(toggle.textContent, 'แสดง');

  // Reloading keeps collapsed state and Thai label
  const reloaded = mountPage(dashboardHtml, { pathname: '/', storage });
  assert.equal(reloaded.document.getElementById('hg-checklist-body').hidden, true);
  assert.equal(reloaded.document.getElementById('hg-checklist-toggle').textContent, 'แสดง');
});

async function flushMicrotasks() {
  for (let i = 0; i < 6; i += 1) {
    await Promise.resolve();
  }
}

test('Dashboard checklist stays expanded when required checks fail, renders EN/TH guidance & copyable commands, and switches to green pill on Recheck', async () => {
  const dashboardHtml = getDashboardHtml();
  const storage = createStorage();
  const fetchUrls = [];

  const needsSetupPayload = {
    checked_at: '2026-12-07T06:00:00Z',
    required_ready: false,
    checks: {
      agy: { status: 'corrupted', mode: 'oauth', detail_code: 'token_null_race' },
      postgres: {
        status: 'ok',
        host: 'postgres',
        port: 5432,
        database: 'holygravity',
        detail_code: 'pg_accepting',
      },
      gh: {
        status: 'warning',
        source: 'hosts.yml',
        hosts: ['github.com'],
        user: 'octocat',
        detail_code: 'keyring_token_unavailable',
      },
      git: {
        status: 'placeholder',
        name: '<img src=x> HolyGravity User',
        email: 'mdmt@scigrad.com',
        persisted: true,
        detail_code: 'git_identity_placeholder',
      },
      docker: {
        status: 'unmounted',
        api_version: null,
        detail_code: 'socket_not_mounted',
      },
    },
  };

  const allReadyPayload = {
    checked_at: '2026-12-07T06:05:00Z',
    required_ready: true,
    checks: {
      agy: { status: 'ok', mode: 'oauth', detail_code: 'oauth_configured', permissions_ok: true },
      postgres: {
        status: 'ok',
        host: 'postgres',
        port: 5432,
        database: 'holygravity',
        detail_code: 'pg_accepting',
      },
      gh: {
        status: 'ok',
        source: 'hosts.yml',
        hosts: ['github.com'],
        user: 'octocat',
        detail_code: 'hosts_yml_configured',
      },
      git: {
        status: 'ok',
        name: 'Ada Lovelace',
        email: 'ada@example.com',
        persisted: true,
        detail_code: 'git_identity_ok',
      },
      docker: {
        status: 'ok',
        api_version: '1.56',
        os_type: 'linux',
        detail_code: 'docker_ok',
      },
    },
  };

  let currentPayload = needsSetupPayload;
  const fetchImpl = (url) => {
    fetchUrls.push(url);
    if (url.startsWith('/api/files/list')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ ok: true, path: '', entries: [] }),
      });
    }
    return Promise.resolve({
      ok: true,
      json: () => Promise.resolve(currentPayload),
    });
  };

  const page = mountPage(dashboardHtml, { pathname: '/', storage, fetchImpl });
  await flushMicrotasks();

  const section = page.document.getElementById('hg-checklist-slot');
  const head = page.document.getElementById('hg-checklist-head');
  const body = page.document.getElementById('hg-checklist-body');
  const summary = page.document.getElementById('hg-checklist-summary');
  const recheck = page.document.getElementById('hg-checklist-recheck');

  // Initial load calls /api/status (without refresh=1) and stays expanded
  assert.deepEqual(
    fetchUrls.filter((u) => u.startsWith('/api/status')),
    ['/api/status'],
  );
  assert.equal(body.hidden, false);
  assert.equal(section.classList.contains('is-ready'), false);
  assert.equal(summary.textContent, 'Setup needed');

  // All 5 rows render in order with expected guidance, actions, and XSS-safe metadata
  const rows = body.querySelectorAll('[data-hg-check]');
  assert.deepEqual(
    rows.map((r) => r.getAttribute('data-hg-check')),
    ['agy', 'postgres', 'gh', 'git', 'docker'],
  );
  const agyRow = body.querySelector('[data-hg-check="agy"]');
  assert.ok(agyRow.textContent.includes('{"token": null}'));
  assert.ok(agyRow.querySelector('[href="/agy"]'));
  assert.ok(agyRow.querySelector('[href="/shell"]'));

  // Copy button works for recovery command
  const agyCopyBtn = agyRow.querySelector('[data-hg-copy-cmd]');
  assert.equal(
    agyCopyBtn.getAttribute('data-hg-copy-cmd'),
    'rm -f ~/.gemini/antigravity-cli/antigravity-oauth-token',
  );
  agyCopyBtn.dispatch('click');
  await flushMicrotasks();
  assert.deepEqual(page.copiedTexts, [
    'rm -f ~/.gemini/antigravity-cli/antigravity-oauth-token',
  ]);
  assert.equal(agyCopyBtn.textContent, 'Copied!');

  // Git metadata is rendered as plain text (no injected <img> element)
  const gitRow = body.querySelector('[data-hg-check="git"]');
  assert.equal(gitRow.querySelector('img'), null);
  assert.ok(gitRow.textContent.includes('<img src=x> HolyGravity User'));

  // Docker unmounted renders cleanly without breaking other checks
  const dockerRow = body.querySelector('[data-hg-check="docker"]');
  assert.equal(dockerRow.getAttribute('data-hg-status'), 'unmounted');
  assert.ok(dockerRow.textContent.includes('not mounted'));

  // Switch EN -> TH updates all dynamic checklist text immediately
  page.document.querySelector('[data-hg-lang-toggle]').dispatch('click');
  assert.equal(summary.textContent, 'ต้องตั้งค่าก่อนเริ่ม');
  assert.equal(recheck.textContent, 'ตรวจสอบอีกครั้ง');
  assert.ok(body.querySelector('[data-hg-check="agy"]').textContent.includes('โทเคน OAuth เสียหาย'));

  // Now simulate both required services becoming healthy and click Recheck
  currentPayload = allReadyPayload;
  recheck.dispatch('click');
  await flushMicrotasks();

  assert.deepEqual(
    fetchUrls.filter((u) => u.startsWith('/api/status')),
    ['/api/status', '/api/status?refresh=1'],
  );
  assert.equal(section.classList.contains('is-ready'), true);
  assert.equal(section.classList.contains('is-collapsed'), true);
  assert.equal(body.hidden, true);
  assert.equal(summary.textContent, 'บริการหลักพร้อมใช้งานแล้ว');

  // Click-to-expand on the green summary pill header expands the checklist
  head.dispatch('click');
  assert.equal(body.hidden, false);
  assert.equal(section.classList.contains('is-collapsed'), false);

  // Clicking Recheck while expanded stays expanded and calls ?refresh=1 again
  recheck.dispatch('click');
  await flushMicrotasks();
  assert.deepEqual(
    fetchUrls.filter((u) => u.startsWith('/api/status')),
    [
      '/api/status',
      '/api/status?refresh=1',
      '/api/status?refresh=1',
    ],
  );
  assert.equal(body.hidden, false);
});

test('Dashboard renders Workspace Project cards with bilingual EN/TH Smart ZIP actions, per-card Include .env toggles, XSS safety, and Issue #48 slots', async () => {
  const dashboardHtml = getDashboardHtml();
  const storage = createStorage();
  const fetchUrls = [];
  let failList = false;

  const fetchImpl = (url) => {
    fetchUrls.push(url);
    if (url.startsWith('/api/status')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ required_ready: true, checks: {} }),
      });
    }
    if (url.startsWith('/api/files/list')) {
      if (failList) {
        return Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({ ok: false }) });
      }
      return Promise.resolve({
        ok: true,
        json: () =>
          Promise.resolve({
            ok: true,
            path: '',
            entries: [
              { name: '.uploads', path: '.uploads', type: 'dir', is_hidden: true },
              { name: '.hidden_proj', path: '.hidden_proj', type: 'dir', is_hidden: true },
              { name: 'alpha-app', path: 'alpha-app', type: 'dir', is_hidden: false },
              { name: '<img src=x>beta', path: '<img src=x>beta', type: 'dir', is_hidden: false },
              { name: 'README.md', path: 'README.md', type: 'file', is_hidden: false },
              { name: '.env', path: '.env', type: 'file', is_hidden: true },
            ],
          }),
      });
    }
    return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ ok: false }) });
  };

  const page = mountPage(dashboardHtml, { pathname: '/', storage, fetchImpl });
  await flushMicrotasks();

  assert.ok(fetchUrls.includes('/api/files/list?path='));
  const projectsList = page.document.getElementById('hg-projects-list');
  const cards = projectsList.querySelectorAll('.hg-project-card');
  assert.equal(cards.length, 2, 'only top-level non-hidden directories should render as projects');
  assert.equal(cards[0].getAttribute('data-hg-project'), 'alpha-app');
  assert.equal(cards[1].getAttribute('data-hg-project'), '<img src=x>beta');

  // XSS-safe: no injected <img> elements
  assert.equal(projectsList.querySelector('img'), null);
  assert.ok(cards[1].textContent.includes('<img src=x>beta'));

  // Extensibility slots for Issue #48 Time Machine controls exist on each project card
  assert.ok(cards[0].querySelector('[data-hg-slot="project-checkpoint-status"]'));
  assert.ok(cards[0].querySelector('[data-hg-slot="project-checkpoint-actions"]'));

  // Links to /files?path=<project> and /api/files/zip?path=<project>&include_env=0
  const alphaFiles = cards[0].querySelector('[data-hg-action="open-project-files"]');
  const alphaZip = cards[0].querySelector('[data-hg-action="download-zip"]');
  const alphaCheck = cards[0].querySelector('[data-hg-action="toggle-zip-include-env"]');
  const betaZip = cards[1].querySelector('[data-hg-action="download-zip"]');
  const betaCheck = cards[1].querySelector('[data-hg-action="toggle-zip-include-env"]');

  assert.equal(alphaFiles.getAttribute('href'), '/files?path=alpha-app');
  assert.equal(alphaZip.getAttribute('href'), '/api/files/zip?path=alpha-app&include_env=0');
  assert.equal(alphaCheck.checked, false);
  assert.equal(
    betaZip.getAttribute('href'),
    '/api/files/zip?path=%3Cimg%20src%3Dx%3Ebeta&include_env=0',
  );
  assert.equal(betaCheck.checked, false);

  // Toggling Include .env on alpha-app affects ONLY alpha-app
  alphaCheck.checked = true;
  alphaCheck.dispatch('change');
  assert.equal(alphaZip.getAttribute('href'), '/api/files/zip?path=alpha-app&include_env=1');
  assert.equal(
    betaZip.getAttribute('href'),
    '/api/files/zip?path=%3Cimg%20src%3Dx%3Ebeta&include_env=0',
  );

  // Switching EN -> TH translates card actions while preserving alpha-app's checked state
  page.document.querySelector('[data-hg-lang-toggle]').dispatch('click');
  const thCards = projectsList.querySelectorAll('.hg-project-card');
  assert.equal(
    thCards[0].querySelector('[data-i18n="projects.downloadZip"]').textContent,
    'ดาวน์โหลด ZIP',
  );
  assert.equal(
    thCards[0].querySelector('[data-i18n="projects.includeEnv"]').textContent,
    'รวมไฟล์ .env',
  );
  assert.equal(
    thCards[0].querySelector('[data-i18n="projects.openFiles"]').textContent,
    'ไฟล์',
  );
  assert.equal(
    thCards[0].querySelector('[data-hg-action="toggle-zip-include-env"]').checked,
    true,
  );
  assert.equal(
    thCards[0].querySelector('[data-hg-action="download-zip"]').getAttribute('href'),
    '/api/files/zip?path=alpha-app&include_env=1',
  );
  assert.equal(
    thCards[1].querySelector('[data-hg-action="toggle-zip-include-env"]').checked,
    false,
  );

  // Error + Retry flow
  failList = true;
  page.document.getElementById('hg-projects-refresh').dispatch('click');
  await flushMicrotasks();
  const retryBtn = projectsList.querySelector('[data-hg-action="retry-projects"]');
  assert.ok(retryBtn, 'expected retry button on project load error');

  failList = false;
  retryBtn.dispatch('click');
  await flushMicrotasks();
  assert.equal(projectsList.querySelectorAll('.hg-project-card').length, 2);
});
