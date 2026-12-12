import { expect, test, type Page } from '@playwright/test';
import { execFileSync, spawn, type ChildProcess } from 'node:child_process';
import { once } from 'node:events';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../..', import.meta.url));
const account = JSON.parse(readFileSync(`${root}/.cache/p1.2b/browser-identity.json`, 'utf8'));
const database = JSON.parse(readFileSync(`${root}/.cache/p1.2a/test-database.json`, 'utf8')).database;
if (database !== account.database || !/^evidoc_test_[0-9a-f]{12}$/.test(database)) {
  throw new Error('Recorded browser database is required');
}

function runWorker(): ChildProcess {
  return spawn(`${root}/.venv/bin/python`, [
    '-m', 'evidoc.embeddings.worker', '--python',
    process.env.EVIDOC_MODEL_PYTHON ?? '.cache/p2.3b/runtime/bin/python',
    '--model-dir', process.env.EVIDOC_MODEL_DIR ?? '.cache/p2.3b/models/e5-small',
  ], {
    cwd: root, stdio: 'ignore',
    env: { ...process.env, EVIDOC_ENVIRONMENT: 'test', EVIDOC_DB_NAME: database },
  });
}

async function stop(worker: ChildProcess, sig: NodeJS.Signals = 'SIGTERM') {
  if (worker.exitCode !== null || worker.signalCode !== null) return;
  const exited = once(worker, 'exit');
  worker.kill(sig);
  const deadline = setTimeout(() => worker.kill('SIGKILL'), 6000);
  try { await exited; } finally { clearTimeout(deadline); }
}

function button(page: Page, name: string) {
  return page.getByRole('button', { name, exact: true });
}

async function uploadAndIndex(page: Page, name: string, content: string) {
  await page.getByLabel('Text document').setInputFiles({
    name, mimeType: 'text/plain', buffer: Buffer.from(content),
  });
  await button(page, 'Upload original').click();
  await button(page, 'Inspect text ' + name).click();
  await button(page, 'Extract text').click();
  await button(page, 'Index document').click();
  await expect(button(page, 'Generate embeddings')).toBeEnabled();
}

test.beforeEach(async ({ page }) => {
  execFileSync(`${root}/.venv/bin/python`, ['scripts/workspace_browser_control.py', 'reset'],
    { cwd: root, stdio: 'pipe' });
  await page.goto('/');
  await page.getByLabel('Email address').fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await button(page, 'Sign in').click();
  await button(page, 'Create workspace').click();
  await page.getByLabel('Workspace name', { exact: true }).fill('Fictional embedding workspace');
  await button(page, 'Create and select workspace').click();
  await expect(page.getByText('No accessible documents yet.')).toBeVisible();
});

test('queues with worker offline, restores status, completes and cancels a second job', async ({ page }) => {
  test.setTimeout(45_000);
  await uploadAndIndex(page, 'policy.txt', 'Fictional policy for temporary visitor badges.');
  const response = page.waitForResponse(r => r.url().endsWith('/embeddings') &&
    r.request().method() === 'POST');
  await button(page, 'Generate embeddings').click();
  expect((await response).status()).toBe(202);
  await expect(page.getByText('Embedding job queued.')).toBeVisible();
  await page.reload();
  await button(page, 'Inspect text policy.txt').click();
  await expect(page.getByText('Embedding job queued.')).toBeVisible();
  const worker = runWorker();
  try {
    await expect(page.getByText('Embedding job completed.')).toBeVisible({ timeout: 15_000 });
  } finally {
    await stop(worker);
  }
  await uploadAndIndex(page, 'safety.txt', 'Fictional multilingual safety checklist.');
  await button(page, 'Generate embeddings').click();
  await button(page, 'Cancel embedding job').click();
  await expect(page.getByText('Embedding job cancelled.')).toBeVisible();
  await button(page, 'Sign out').click();
  await expect(page.getByRole('region', { name: 'Document embeddings' })).toHaveCount(0);
});

test('restarts a killed worker and finishes the durable job after lease expiry', async ({ page }) => {
  test.setTimeout(105_000);
  const body = ('Record A!b?C:d#E;f/G.h!J?k:M#n;P/q.r!S?t:U#v;W/x.y!Z?\n').repeat(1250);
  await uploadAndIndex(page, 'register.txt', body);
  await button(page, 'Generate embeddings').click();
  const first = runWorker();
  try {
    await expect(page.getByText(/Embedding job running\. [1-9][0-9]* of/)).toBeVisible({
      timeout: 15_000,
    });
  } finally {
    await stop(first, 'SIGKILL');
  }
  const next = runWorker();
  try {
    await expect(page.getByText('Embedding job completed.')).toBeVisible({ timeout: 75_000 });
    await expect(button(page, 'Search passages')).toBeDisabled();
  } finally {
    await stop(next);
  }
});
