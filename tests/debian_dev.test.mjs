import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';

import {
  DEFAULT_DEBIAN_BASE,
  DEFAULT_IMAGE,
  DEFAULT_TMUX_VERSION,
  parseArgs,
  parseDebianVersion,
  shouldBuild,
  tagForVersion,
} from '../scripts/publish-debian-dev.mjs';

test('parseDebianVersion keeps the Debian major.minor', () => {
  assert.equal(parseDebianVersion('12.15\n'), '12.15');
  assert.equal(parseDebianVersion('13.0'), '13.0');
});

test('parseDebianVersion rejects anything that is not major.minor', () => {
  for (const raw of ['', '   ', '12', '12.15.1', 'bookworm', 'bookworm/sid', 'v12.15']) {
    assert.throws(() => parseDebianVersion(raw), /Debian version/);
  }
});

test('tagForVersion is the Debian major.minor itself', () => {
  assert.equal(tagForVersion('12.15'), '12.15');
  assert.equal(tagForVersion('12.15\n'), '12.15');
  assert.throws(() => tagForVersion('latest'), /Debian version/);
});

test('shouldBuild skips an existing tag unless forced', () => {
  assert.equal(shouldBuild({ force: false, exists: true }), false);
  assert.equal(shouldBuild({ force: true, exists: true }), true);
  assert.equal(shouldBuild({ force: false, exists: false }), true);
  assert.equal(shouldBuild({ force: true, exists: false }), true);
});

test('parseArgs applies defaults', () => {
  assert.deepEqual(parseArgs([]), {
    force: false,
    dryRun: false,
    noPush: false,
    debianBase: DEFAULT_DEBIAN_BASE,
    image: DEFAULT_IMAGE,
    help: false,
  });
});

test('parseArgs parses booleans and valued flags', () => {
  assert.deepEqual(
    parseArgs([
      '--force',
      '--dry-run',
      '--no-push',
      '--debian-base',
      'debian:13',
      '--image',
      'example/dev:1',
    ]),
    {
      force: true,
      dryRun: true,
      noPush: true,
      debianBase: 'debian:13',
      image: 'example/dev:1',
      help: false,
    },
  );
});

test('parseArgs accepts --help and rejects unknown or valueless flags', () => {
  assert.equal(parseArgs(['--help']).help, true);
  assert.equal(parseArgs(['-h']).help, true);
  assert.throws(() => parseArgs(['--bogus']), /unknown argument/);
  assert.throws(() => parseArgs(['--debian-base']), /missing value/);
});

test('defaults match the base Dockerfile', () => {
  const dockerfile = readFileSync(
    fileURLToPath(new URL('../Dockerfile.debian-dev', import.meta.url)),
    'utf8',
  );
  const base = dockerfile.match(/^ARG DEBIAN_BASE=(\S+)$/m);
  const tmux = dockerfile.match(/^ARG TMUX_VERSION=(\S+)$/m);
  assert.equal(base?.[1], DEFAULT_DEBIAN_BASE);
  assert.equal(tmux?.[1], DEFAULT_TMUX_VERSION);
});
