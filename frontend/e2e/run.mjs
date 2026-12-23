// Separate fresh backend lifetimes keep the unchanged production throttles intact.
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { basename, isAbsolute, join } from 'node:path';
const root = fileURLToPath(new URL('../..', import.meta.url));
const environment = process.env.UV_PROJECT_ENVIRONMENT;
if (!environment || !isAbsolute(environment)) throw new Error('Select the verified project environment');
const python = join(environment, 'bin/python');
execFileSync(python, ['-IB', 'scripts/check_parser_runtime.py'], { cwd: root, stdio: 'inherit' });
const database = JSON.parse(readFileSync(join(root, '.cache/p1.2a/test-database.json'), 'utf8')).database;
if (!/^evidoc_test_[0-9a-f]{12}$/.test(database) ||
    process.env.EVIDOC_DB_NAME !== database || process.env.EVIDOC_ENVIRONMENT !== 'test') {
  throw new Error('Explicit recorded browser database required');
}
const frontend = fileURLToPath(new URL('..', import.meta.url));
const cli = fileURLToPath(new URL('../node_modules/@playwright/test/cli.js', import.meta.url));
const suites = [
  ['auth', 'authentication.spec.ts', 6],
  ['workspaces', 'workspaces.spec.ts', 4],
  ['documents', 'documents.spec.ts', 4],
  ['extraction', 'extraction.spec.ts', 3],
  ['binary', 'binary.spec.ts', 3],
  ['search', 'search.spec.ts', 3],
  ['embedding', 'embedding.spec.ts', 2, ['--grep-invert', '@retrieval|@evidence']],
  ['retrieval', 'embedding.spec.ts', 2, ['--grep', '@retrieval']],
  ['evidence', 'embedding.spec.ts', 1, ['--grep', '@evidence-text']],
  ['evidence-binary', 'embedding.spec.ts', 1, ['--grep', '@evidence-binary']],
  ['accessibility', 'accessibility.spec.ts', 3],
];

// Keep the original specs immutable. Their root paths depend on being two levels deep.
const directory = mkdtempSync(join(frontend, 'release-e2e-'));
const output = mkdtempSync(join(root, '.cache/release-output-'));
try {
  for (const file of new Set(suites.map(([, name]) => name))) {
    const source = readFileSync(join(frontend, 'e2e', file), 'utf8')
      .replaceAll('`${root}/.venv/bin/python`', () => JSON.stringify(python))
      .replace(/root\s*\+\s*['"]\/\.venv\/bin\/python['"]/g, () => JSON.stringify(python))
      .replaceAll('/.cache/p31e/', '/.cache/' + basename(output) + '/');
    if (source.includes('.venv/bin/python')) throw new Error('Unknown interpreter reference in ' + file);
    writeFileSync(join(directory, file), source);
  }
  const seen = new Set();
  for (const [suite, file, expected, selectors = []] of suites) {
    const report = join(output, suite + '.json');
    const result = spawnSync(process.execPath, [cli, 'test', file, ...selectors], {
      cwd: frontend, stdio: 'inherit',
      env: { ...process.env, EVIDOC_BROWSER_PYTHON: python, EVIDOC_BROWSER_DIR: directory,
        EVIDOC_BROWSER_REPORT: report, EVIDOC_BROWSER_OUTPUT: output },
    });
    if (result.status !== 0) throw new Error(suite + ' failed, exit ' + result.status);
    const { stats, suites: groups } = JSON.parse(readFileSync(report, 'utf8'));
    const before = seen.size;
    function record(group) {
      for (const spec of group.specs) seen.add(file + ':' + spec.title);
      for (const child of group.suites ?? []) record(child);
    }
    groups.forEach(record);
    if (seen.size - before !== expected || stats.expected !== expected ||
        stats.unexpected || stats.skipped || stats.flaky) {
      throw new Error('Missing, duplicate, skipped, flaky or failed cases in ' + suite);
    }
    console.log('PASS', suite, expected, 'exit 0');
  }
  console.log('PASS Chrome', seen.size, 'unique cases');
} finally {
  rmSync(output, { recursive: true, force: true });
  rmSync(directory, { recursive: true, force: true });
}
