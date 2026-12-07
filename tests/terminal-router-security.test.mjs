import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';

const repoRoot = fileURLToPath(new URL('..', import.meta.url));
const dockerfile = readFileSync(
  fileURLToPath(new URL('../Dockerfile', import.meta.url)),
  'utf8',
);

test('Dockerfile installs holygravity_router alongside terminal-router.py and verifies non-root import', () => {
  assert.match(
    dockerfile,
    /COPY scripts\/holygravity_router\/ \/usr\/local\/bin\/holygravity_router\//,
    'Dockerfile must copy scripts/holygravity_router/ into /usr/local/bin/holygravity_router/',
  );
  assert.match(
    dockerfile,
    /find \/usr\/local\/bin\/holygravity_router -type d -exec chmod 0755/,
    'Dockerfile must make holygravity_router package directories traversable by non-root dev',
  );
  assert.match(
    dockerfile,
    /find \/usr\/local\/bin\/holygravity_router -type f -exec chmod 0644/,
    'Dockerfile must make holygravity_router module files readable by non-root dev',
  );
  assert.match(
    dockerfile,
    /runuser -u dev -- .*import holygravity_router, holygravity_router\.security/,
    'Dockerfile must verify non-root dev can import holygravity_router at build time',
  );
});

test('terminal-router.py entrypoint authenticates and preserves /, /shell, /agy, and /database routes', () => {
  const source = `
import base64
import importlib.util
import json
import os
import sys
import types

os.environ["TTYD_PASSWORD"] = "test-secret"

aiohttp = types.ModuleType("aiohttp")
class Dummy:
    pass
aiohttp.ClientSession = Dummy
aiohttp.ClientTimeout = Dummy
aiohttp.WSMsgType = Dummy
aiohttp.web = types.SimpleNamespace(
    Request=Dummy,
    Application=Dummy,
    StreamResponse=Dummy,
    Response=Dummy,
    WebSocketResponse=Dummy,
    run_app=lambda *args, **kwargs: None,
)
sys.modules["aiohttp"] = aiohttp

multi = types.ModuleType("multidict")
multi.CIMultiDict = dict
sys.modules["multidict"] = multi

html = types.ModuleType("terminal_router_html")
html.is_terminal_index = lambda method, target: False
html.rewrite_response = lambda *args: (args[2], False)
sys.modules["terminal_router_html"] = html

spec = importlib.util.spec_from_file_location("router", "scripts/terminal-router.py")
router = importlib.util.module_from_spec(spec)
spec.loader.exec_module(router)

token = base64.b64encode(b":test-secret").decode("ascii")
ok_req = types.SimpleNamespace(headers={"Authorization": f"Basic {token}"})
bad_req = types.SimpleNamespace(headers={"Authorization": "Basic d3Jvbmc="})

print(json.dumps({
    "auth_ok": router.is_authenticated(ok_req),
    "auth_bad": router.is_authenticated(bad_req),
    "root": router.route("/"),
    "ws": router.route("/ws"),
    "token": router.route("/token"),
    "shell": router.route("/shell"),
    "agy": router.route("/agy"),
    "database": router.route("/database"),
    "unknown": router.route("/does-not-exist"),
}))
`;
  const result = spawnSync('python3', ['-I', '-c', source], {
    cwd: repoRoot,
    encoding: 'utf8',
  });
  assert.equal(result.status, 0, result.stderr);
  const parsed = JSON.parse(result.stdout);
  assert.equal(parsed.auth_ok, true);
  assert.equal(parsed.auth_bad, false);
  assert.deepEqual(parsed.root, ['http://127.0.0.1:7682', '/shell/']);
  assert.deepEqual(parsed.ws, ['http://127.0.0.1:7682', '/shell/ws']);
  assert.deepEqual(parsed.token, ['http://127.0.0.1:7682', '/shell/token']);
  assert.deepEqual(parsed.shell, ['http://127.0.0.1:7682', '/shell/']);
  assert.deepEqual(parsed.agy, ['http://127.0.0.1:7683', '/agy/']);
  assert.deepEqual(parsed.database, ['http://pgadmin:80', '/database/']);
  assert.equal(parsed.unknown, null);
});

test('Python security contract and package test suite passes', () => {
  const result = spawnSync(
    'python3',
    ['-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_terminal_router_security.py', '-v'],
    {
      cwd: repoRoot,
      encoding: 'utf8',
    },
  );
  assert.equal(result.status, 0, `${result.stdout}\n${result.stderr}`);
});
