import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import {
  chmodSync,
  lstatSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  readlinkSync,
  rmSync,
  statSync,
  symlinkSync,
  writeFileSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';

const repoRoot = fileURLToPath(new URL('..', import.meta.url));
const dockerfilePath = join(repoRoot, 'Dockerfile');
const entrypointScript = join(repoRoot, 'scripts', 'entrypoint.sh');
const ruleScript = join(repoRoot, 'scripts', 'seed-agy-database-rule.sh');
const ruleName = 'holygravity-postgresql.md';
const marker = '<!-- managed-by: holygravity -->';

function makeTempDir(prefix = 'holygravity-db-rule-test-') {
  return mkdtempSync(join(tmpdir(), prefix));
}

function cleanEnv(overrides = {}) {
  const env = {};
  for (const [key, value] of Object.entries(process.env)) {
    if (/^PG[A-Z]+$/.test(key) || key === 'DATABASE_URL') {
      continue;
    }
    env[key] = value;
  }
  return { ...env, ...overrides };
}

function runRule(args, env = cleanEnv()) {
  const result = spawnSync('bash', [ruleScript, ...args], { encoding: 'utf8', env });
  return {
    status: result.status,
    stdout: result.stdout ?? '',
    stderr: result.stderr ?? '',
  };
}

test('writes a managed rule with literal connection details and no secrets', () => {
  const root = makeTempDir();
  try {
    const destDir = join(root, 'rules');
    const databaseUrl = 'postgresql://holygravity:s3cr3t-pa$$@postgres:5432/holygravity';
    const res = runRule(
      ['--dest-dir', destDir],
      cleanEnv({
        PGHOST: 'postgres',
        PGPORT: '5432',
        PGUSER: 'holygravity',
        PGDATABASE: 'holygravity',
        PGPASSWORD: 's3cr3t-pa$$',
        DATABASE_URL: databaseUrl,
      }),
    );

    assert.equal(res.status, 0, res.stderr);
    const target = join(destDir, ruleName);
    const content = readFileSync(target, 'utf8');

    assert.equal(content.split('\n')[0], marker);
    assert.ok(content.includes('| Host | postgres |'), 'host value should be literal');
    assert.ok(content.includes('| Port | 5432 |'), 'port value should be literal');
    assert.ok(content.includes('| Database | holygravity |'), 'database value should be literal');
    assert.ok(content.includes('| User | holygravity |'), 'user value should be literal');
    assert.ok(content.includes('$PGPASSWORD'), 'rule should name the PGPASSWORD variable');
    assert.ok(content.includes('$DATABASE_URL'), 'rule should name the DATABASE_URL variable');
    assert.ok(!content.includes('s3cr3t-pa$$'), 'rule must not contain the password value');
    assert.ok(!content.includes(databaseUrl), 'rule must not contain the DATABASE_URL value');
    assert.equal(statSync(target).mode & 0o777, 0o644);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('honors overridden connection values', () => {
  const root = makeTempDir();
  try {
    const destDir = join(root, 'rules');
    const res = runRule(
      ['--dest-dir', destDir],
      cleanEnv({
        PGHOST: 'db.internal',
        PGPORT: '6543',
        PGUSER: 'appuser',
        PGDATABASE: 'appdb',
      }),
    );

    assert.equal(res.status, 0, res.stderr);
    const content = readFileSync(join(destDir, ruleName), 'utf8');
    assert.ok(content.includes('| Host | db.internal |'));
    assert.ok(content.includes('| Port | 6543 |'));
    assert.ok(content.includes('| User | appuser |'));
    assert.ok(content.includes('| Database | appdb |'));
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('defaults PGHOST to postgres when only DATABASE_URL is set', () => {
  const root = makeTempDir();
  try {
    const destDir = join(root, 'rules');
    const res = runRule(
      ['--dest-dir', destDir],
      cleanEnv({
        DATABASE_URL: 'postgresql://holygravity@postgres:5432/holygravity',
        PGPORT: '5432',
        PGUSER: 'holygravity',
        PGDATABASE: 'holygravity',
      }),
    );

    assert.equal(res.status, 0, res.stderr);
    const content = readFileSync(join(destDir, ruleName), 'utf8');
    assert.ok(content.includes('| Host | postgres |'), 'PGHOST should default to postgres');
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('renders connection values containing an ampersand literally', () => {
  const root = makeTempDir();
  try {
    const destDir = join(root, 'rules');
    const res = runRule(
      ['--dest-dir', destDir],
      cleanEnv({
        PGHOST: 'a&b',
        PGPORT: '5432',
        PGUSER: 'holygravity',
        PGDATABASE: 'holygravity',
      }),
    );

    assert.equal(res.status, 0, res.stderr);
    const content = readFileSync(join(destDir, ruleName), 'utf8');
    assert.ok(content.includes('| Host | a&b |'), 'ampersand must not be treated as a replacement token');
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('preserves a directory at the target path', () => {
  const root = makeTempDir();
  try {
    const destDir = join(root, 'rules');
    const target = join(destDir, ruleName);
    mkdirSync(target, { recursive: true });

    const res = runRule(
      ['--dest-dir', destDir],
      cleanEnv({ PGHOST: 'postgres', PGPORT: '5432', PGUSER: 'holygravity', PGDATABASE: 'holygravity' }),
    );

    assert.equal(res.status, 0, res.stderr);
    assert.match(res.stderr, /WARNING:.*preserv.*directory/i);
    assert.ok(statSync(target).isDirectory(), 'target should still be a directory');
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('is idempotent and reports unchanged on the second run', () => {
  const root = makeTempDir();
  try {
    const destDir = join(root, 'rules');
    const env = cleanEnv({
      PGHOST: 'postgres',
      PGPORT: '5432',
      PGUSER: 'holygravity',
      PGDATABASE: 'holygravity',
    });

    const first = runRule(['--dest-dir', destDir], env);
    assert.equal(first.status, 0, first.stderr);
    const afterFirst = readFileSync(join(destDir, ruleName));

    const second = runRule(['--dest-dir', destDir], env);
    assert.equal(second.status, 0, second.stderr);
    assert.match(second.stdout, /unchanged/);

    const afterSecond = readFileSync(join(destDir, ruleName));
    assert.deepEqual(afterSecond, afterFirst);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('preserves a user-authored file without the managed marker', () => {
  const root = makeTempDir();
  try {
    const destDir = join(root, 'rules');
    mkdirSync(destDir, { recursive: true });
    const target = join(destDir, ruleName);
    writeFileSync(target, '# my own postgres rule\n', 'utf8');

    const res = runRule(
      ['--dest-dir', destDir],
      cleanEnv({ PGHOST: 'postgres', PGPORT: '5432', PGUSER: 'holygravity', PGDATABASE: 'holygravity' }),
    );

    assert.equal(res.status, 0, res.stderr);
    assert.match(res.stderr, /WARNING:.*preserv/i);
    assert.equal(readFileSync(target, 'utf8'), '# my own postgres rule\n');
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('preserves a symlink at the target path', () => {
  const root = makeTempDir();
  try {
    const destDir = join(root, 'rules');
    mkdirSync(destDir, { recursive: true });
    const external = join(root, 'external-rule.md');
    writeFileSync(external, '# external rule\n', 'utf8');
    const target = join(destDir, ruleName);
    symlinkSync(external, target);

    const res = runRule(
      ['--dest-dir', destDir],
      cleanEnv({ PGHOST: 'postgres', PGPORT: '5432', PGUSER: 'holygravity', PGDATABASE: 'holygravity' }),
    );

    assert.equal(res.status, 0, res.stderr);
    assert.ok(lstatSync(target).isSymbolicLink(), 'target should still be a symlink');
    assert.equal(readlinkSync(target), external);
    assert.equal(readFileSync(external, 'utf8'), '# external rule\n');
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('skips when no companion database is configured', () => {
  const root = makeTempDir();
  try {
    const destDir = join(root, 'rules');
    const res = runRule(['--dest-dir', destDir], cleanEnv());

    assert.equal(res.status, 0, res.stderr);
    assert.match(res.stderr, /no companion PostgreSQL configured/);
    assert.throws(() => lstatSync(join(destDir, ruleName)));
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('warns and exits 0 when the destination is a regular file', () => {
  const root = makeTempDir();
  try {
    const destFile = join(root, 'dest-file');
    writeFileSync(destFile, 'not a dir\n', 'utf8');

    const res = runRule(
      ['--dest-dir', destFile],
      cleanEnv({ PGHOST: 'postgres', PGPORT: '5432', PGUSER: 'holygravity', PGDATABASE: 'holygravity' }),
    );

    assert.equal(res.status, 0, res.stderr);
    assert.match(res.stderr, /not a directory/);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('rejects connection values containing a newline without writing', () => {
  const root = makeTempDir();
  try {
    const destDir = join(root, 'rules');
    mkdirSync(destDir, { recursive: true });

    const res = runRule(
      ['--dest-dir', destDir],
      cleanEnv({
        PGHOST: 'postgres\n# injected',
        PGPORT: '5432',
        PGUSER: 'holygravity',
        PGDATABASE: 'holygravity',
      }),
    );

    assert.equal(res.status, 0, res.stderr);
    assert.match(res.stderr, /invalid|newline/);
    assert.throws(() => lstatSync(join(destDir, ruleName)));
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('warns and exits 0 when the destination directory is unwritable', () => {
  if (process.getuid && process.getuid() === 0) {
    return;
  }

  const root = makeTempDir();
  try {
    const destDir = join(root, 'rules');
    mkdirSync(destDir, { recursive: true });
    chmodSync(destDir, 0o555);

    try {
      const res = runRule(
        ['--dest-dir', destDir],
        cleanEnv({ PGHOST: 'postgres', PGPORT: '5432', PGUSER: 'holygravity', PGDATABASE: 'holygravity' }),
      );

      assert.equal(res.status, 0, res.stderr);
      assert.match(res.stderr, /not writable/);
      assert.throws(() => lstatSync(join(destDir, ruleName)));
    } finally {
      chmodSync(destDir, 0o755);
    }
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('exits 2 on an unknown argument', () => {
  const res = runRule(['--bogus']);
  assert.equal(res.status, 2);
});

test('Dockerfile installs and makes the rule seeder executable', () => {
  const dockerfile = readFileSync(dockerfilePath, 'utf8');

  assert.match(
    dockerfile,
    /COPY scripts\/seed-agy-database-rule\.sh \/usr\/local\/bin\/seed-agy-database-rule\.sh/,
    'Dockerfile must copy the rule seeder into /usr/local/bin',
  );

  const chmodBlock = dockerfile.match(
    /chmod 0755 \/usr\/local\/bin\/seed-agy-skills\.sh[\s\S]*?&& bash \/tmp\/install-agy-skills\.sh/,
  );
  assert.ok(chmodBlock, 'Dockerfile chmod block for the pinned skills should exist');
  assert.ok(
    chmodBlock[0].includes('/usr/local/bin/seed-agy-database-rule.sh'),
    'chmod 0755 block must include the rule seeder',
  );
});

test('entrypoint prepares the rules dir and invokes the seeder', () => {
  for (const script of [entrypointScript, ruleScript]) {
    const syntax = spawnSync('bash', ['-n', script], { encoding: 'utf8' });
    assert.equal(syntax.status, 0, `bash -n failed for ${script}: ${syntax.stderr}`);
  }

  const entrypoint = readFileSync(entrypointScript, 'utf8');
  for (const expected of [
    'AGENT_RULES_DIR="$AGENT_CONFIG_DIR/rules"',
    'SEED_DB_RULE_SCRIPT="/usr/local/bin/seed-agy-database-rule.sh"',
    'prepare_dir "$AGENT_RULES_DIR"',
    '--dest-dir "$AGENT_RULES_DIR"',
    '--log-prefix "entrypoint"',
    '"$SEED_DB_RULE_SCRIPT"',
  ]) {
    assert.ok(entrypoint.includes(expected), `entrypoint.sh missing: ${expected}`);
  }

  assert.match(
    entrypoint,
    /for state_dir in [^\n]*"\$AGENT_RULES_DIR"/,
    'entrypoint.sh chmod loop must include $AGENT_RULES_DIR',
  );
});
