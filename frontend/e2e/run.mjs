// Separate fresh backend lifetimes keep the unchanged production throttles intact.
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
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
];
for (const [suite, file, expected, selectors = []] of suites) {
  const result = spawnSync(process.execPath, [cli, 'test', file, ...selectors], {
    cwd: frontend, env: { ...process.env, EVIDOC_BROWSER_SUITE: suite }, stdio: 'inherit',
  });
  if (result.status !== 0) process.exit(result.status ?? 1);
  const report = JSON.parse(readFileSync(new URL(`../../.cache/p2.3b.2/${suite}-browser-results.json`, import.meta.url), 'utf8'));
  const { stats } = report;
  if (stats.expected !== expected || stats.unexpected || stats.skipped || stats.flaky) {
    process.stderr.write('FAIL: missing, skipped, flaky or failed browser cases\n'); process.exit(1);
  }
}
