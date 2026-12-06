import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';

function read(relativePath) {
  return readFileSync(
    fileURLToPath(new URL(`../${relativePath}`, import.meta.url)),
    'utf8',
  );
}

const readme = read('README.md');
const configuration = read('docs/configuration.md');
const docs = `${readme}\n${configuration}`;

const quickCompose = read('docker-compose.yaml');
const fullCompose = read('docker-compose.full.yaml');
const envExample = read('.env.example');
const dockerfile = read('Dockerfile');

// Extract one top-level Compose section (`ports:` or `volumes:`) from the
// service block. Sections are indented four spaces; the next four-space key
// ends the section.
function composeSection(text, key) {
  const lines = text.split('\n');
  const start = lines.findIndex((line) => line === `    ${key}:`);
  assert.notEqual(start, -1, `compose file has no '    ${key}:' section`);
  const body = [];
  for (let index = start + 1; index < lines.length; index += 1) {
    const line = lines[index];
    if (/^ {4}[A-Za-z_][A-Za-z0-9_]*:/.test(line)) {
      break;
    }
    body.push(line);
  }
  return body.join('\n');
}

// Active and commented list entries in a Compose ports section.
function composePorts(text) {
  const ports = new Set();
  for (const line of composeSection(text, 'ports').split('\n')) {
    const match = line.match(/^\s*#?\s*-\s*"([^"]+)"/);
    if (match) {
      ports.add(match[1]);
    }
  }
  return [...ports].sort();
}

// Bind-mount entries as `${HOST_SUBSTITUTION}:/container/target`.
function composeVolumes(text) {
  const volumes = new Set();
  for (const line of composeSection(text, 'volumes').split('\n')) {
    const match = line.match(/^\s*-\s*(\$\{[^}]+\}):(\/[^\s:]+)/);
    if (match) {
      volumes.add({ host: match[1], target: match[2] });
    }
  }
  return [...volumes];
}

// Every variable named in .env.example, including commented-out optional ones.
function envExampleVariables(text) {
  const names = new Set();
  for (const line of text.split('\n')) {
    const match = line.match(/^\s*#?\s*([A-Z][A-Z0-9_]*)=/);
    if (match) {
      names.add(match[1]);
    }
  }
  return [...names].sort();
}

// Dockerfile ARG values by name.
function dockerfileArgs(text) {
  const args = new Map();
  for (const line of text.split('\n')) {
    const match = line.match(/^ARG ([A-Z0-9_]+)=(.+)$/);
    if (match) {
      args.set(match[1], match[2].trim());
    }
  }
  return args;
}

const pinnedArgNames = [
  'NODE_VERSION',
  'PYTHON_VERSION',
  'GO_VERSION',
  'RUST_VERSION',
  'DOTNET_SDK_VERSION',
  'FLUTTER_VERSION',
  'UV_VERSION',
  'TYPESCRIPT_VERSION',
  'GITHUB_CLI_VERSION',
  'GLAB_VERSION',
  'BRIGHTDATA_CLI_VERSION',
  'CHROMIUM_DEBIAN_VERSION',
  'NPM_VERSION',
  'PNPM_VERSION',
  'PLAYWRIGHT_VERSION',
  'TTYD_MOBILE_VERSION',
  'TMUX_VERSION',
  'DOCKER_CLI_VERSION',
  'DOCKER_COMPOSE_VERSION',
  'DOCKER_BUILDX_VERSION',
];

test('every .env.example variable is documented', () => {
  const variables = envExampleVariables(envExample);
  assert.ok(variables.length >= 10, 'expected .env.example to define variables');
  const missing = variables.filter((name) => !docs.includes(name));
  assert.deepEqual(missing, [], `undocumented variables: ${missing.join(', ')}`);
});

test('every compose volume (host substitution and target) is documented in both files', () => {
  for (const [label, compose, expectedCount] of [
    ['docker-compose.yaml', quickCompose, 7],
    ['docker-compose.full.yaml', fullCompose, 8],
  ]) {
    const volumes = composeVolumes(compose);
    assert.equal(volumes.length, expectedCount, `${label} should declare ${expectedCount} bind mounts`);
    for (const { host, target } of volumes) {
      assert.ok(docs.includes(host), `${label}: host ${host} is undocumented`);
      assert.ok(docs.includes(target), `${label}: target ${target} is undocumented`);
      assert.ok(
        docs.includes(`${host}:${target}`),
        `${label}: mapping ${host}:${target} is undocumented`,
      );
    }
  }
});

test('every active and templated compose port is documented in both files', () => {
  for (const [label, compose] of [
    ['docker-compose.yaml', quickCompose],
    ['docker-compose.full.yaml', fullCompose],
  ]) {
    const ports = composePorts(compose);
    assert.ok(ports.length >= 7, `${label}: expected the full port template`);
    for (const port of ports) {
      assert.ok(docs.includes(port), `${label}: port mapping ${port} is undocumented`);
    }
  }
});

test('every pinned Dockerfile tool version appears in the README toolstack', () => {
  const args = dockerfileArgs(dockerfile);
  for (const name of pinnedArgNames) {
    const value = args.get(name);
    assert.ok(value, `Dockerfile has no ${name}= ARG`);
    assert.ok(
      readme.includes(value),
      `README toolstack is missing ${name} (${value})`,
    );
  }
  // The CLI version called out explicitly by the spec, and the build-time
  // latest-version behavior for agy.
  assert.ok(readme.includes('1.7.9'), 'README must state ttyd-mobile 1.7.9');
  assert.match(
    readme,
    /agy.*latest at build/i,
    'README must state that agy is fetched latest at build time',
  );
});

test('the platform matrix states the honest limits', () => {
  for (const pattern of [
    /Rosetta/i,
    /emulat/i,
    /WSL2/i,
    /Windows on Arm/i,
    /Docker Desktop licensing/i,
  ]) {
    assert.match(readme, pattern, `platform matrix is missing ${pattern}`);
  }
});

test('troubleshooting covers OAuth, CRLF, permissions, and rendering', () => {
  for (const pattern of [
    /OAuth/i,
    /CRLF/i,
    /PUID\/PGID|permissions/i,
    /render/i,
  ]) {
    assert.match(readme, pattern, `troubleshooting is missing ${pattern}`);
  }
});

test('the docs never claim the excluded tools are included', () => {
  const excludedTools = [
    'pandoc',
    'ffmpeg',
    'libvips',
    'CloudCLI',
    'Claude Code',
    'antigravity-claude-proxy',
  ];
  const exclusionMarker =
    /(exclud|not included|intentionally|out of scope|absent|omitted|not shipped|unsupported|never|without|no\b|not part of|not supported)/i;
  const exclusionHeading =
    /(out of scope|not included|excluded|intentionally|unsupported)/i;

  // Track the current heading so bullets under an explicit "Out of scope" /
  // "Intentionally not included" section count as exclusion context.
  const mentionsByTool = new Map(excludedTools.map((tool) => [tool, []]));
  let heading = '';
  for (const line of docs.split('\n')) {
    const headingMatch = line.match(/^#{1,6}\s+(.*)$/);
    if (headingMatch) {
      heading = headingMatch[1];
      continue;
    }
    for (const tool of excludedTools) {
      if (line.toLowerCase().includes(tool.toLowerCase())) {
        mentionsByTool.get(tool).push({ line, inExclusionSection: exclusionHeading.test(heading) });
      }
    }
  }

  for (const tool of excludedTools) {
    const mentions = mentionsByTool.get(tool);
    assert.ok(
      mentions.length > 0,
      `the documentation should state that ${tool} is excluded`,
    );
    for (const { line, inExclusionSection } of mentions) {
      assert.ok(
        inExclusionSection || exclusionMarker.test(line),
        `excluded tool '${tool}' appears without an exclusion marker: ${line}`,
      );
    }
  }
});
