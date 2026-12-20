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

async function uploadAndIndex(page: Page, name: string, content: string | Buffer, mimeType = 'text/plain') {
  await page.getByRole('button', { name: 'Upload document', exact: true }).click();
  await page.getByLabel('Text document').setInputFiles({
    name, mimeType, buffer: Buffer.from(content),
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
  await page.getByRole('button', { name: 'Documents', exact: true }).click();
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
  await page.getByRole('button', { name: 'Account' }).click();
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
    await page.getByRole('button', { name: 'Search & discovery', exact: true }).click();
    await expect(button(page, 'Search passages')).toBeDisabled();
  } finally {
    await stop(next);
  }
});

test('returns semantic and hybrid source passages and conceals them after deletion', { tag: '@retrieval' }, async ({ page }) => {
  test.setTimeout(40_000);
  await uploadAndIndex(page, 'aviary.txt', 'Visitors collect temporary badges at the east reception desk.');
  await button(page, 'Generate embeddings').click();
  const worker = runWorker();
  try {
    await expect(page.getByText('Embedding job completed.')).toBeVisible({ timeout: 15000 });
    await page.getByRole('button', { name: 'Search & discovery', exact: true }).click();
    for (const mode of ['semantic', 'hybrid']) {
      await page.getByLabel('Search mode').selectOption(mode);
      await page.getByLabel('Search indexed passages').fill('Where are temporary passes picked up?');
      await button(page, 'Search passages').click();
      await expect(page.getByText(`Ranked ${mode} passages`)).toBeVisible();
      await expect(page.getByText('Semantic indexing covers 1 of 1 indexed documents.')).toBeVisible();
      await expect(page.getByText(/Matched interval 0–/)).toContainText('Line 1');
    }
    const preview = page.waitForResponse(response => response.url().includes('/extraction/preview?offset=0'));
    await button(page, 'Inspect source aviary.txt').click();
    expect((await preview).status()).toBe(200);
    await expect(page.getByLabel('Extracted plain text')).toContainText('Visitors collect temporary badges');
    await page.getByRole('button', { name: 'Documents', exact: true }).click();
    await page.getByLabel('Actions for aviary.txt').click();
    await button(page, 'Delete aviary.txt').click();
    const deleted = page.waitForResponse(response => response.request().method() === 'DELETE' &&
      response.url().includes('/documents/'));
    await button(page, 'Confirm deletion').click();
    expect((await deleted).status()).toBe(202);
    await expect(page.getByRole('button',{name:'Inspect source aviary.txt',includeHidden:true})).toHaveCount(0);
    await expect(page.getByText('No accessible documents yet.')).toBeVisible();
    await page.getByRole('button', { name: 'Search & discovery', exact: true }).click();
    await page.getByLabel('Search mode').selectOption('hybrid');
    await page.getByLabel('Search indexed passages').fill('temporary passes');
    await button(page, 'Search passages').click();
    await expect(page.getByText('No documents have completed semantic indexing.')).toBeVisible();
  } finally {
    await stop(worker);
  }
});

test('reports the stopped local model and keeps the lexical mode available', { tag: '@retrieval' }, async ({ page }) => {
  test.setTimeout(30_000);
  await uploadAndIndex(page, 'night.txt', 'The evening watch records visitors in the Flint ledger.');
  await button(page, 'Generate embeddings').click();
  const worker = runWorker();
  try {
    await expect(page.getByText('Embedding job completed.')).toBeVisible({ timeout: 15000 });
  } finally {
    await stop(worker);
  }
  await page.getByRole('button', { name: 'Search & discovery', exact: true }).click();
  await page.getByLabel('Search mode').selectOption('hybrid');
  await page.getByLabel('Search indexed passages').fill('visitors');
  await button(page, 'Search passages').click();
  await expect(page.getByText('The local search model is unavailable.')).toBeVisible();
  await expect(button(page, 'Inspect source night.txt')).toHaveCount(0);
  await page.getByLabel('Search mode').selectOption('lexical');
  await button(page, 'Search passages').click();
  await expect(button(page, 'Inspect source night.txt')).toBeVisible();
});

async function discover(page: Page, query: string) {
  await page.getByLabel('Question or query').fill(query);
  const response = page.waitForResponse(r => r.url().endsWith('/search'));
  await button(page, 'Find evidence').click();
  return response;
}

async function publish(page: Page, name: string, content: string | Buffer, mime?: string) {
  await uploadAndIndex(page, name, content, mime);
  await button(page, 'Generate embeddings').click();
  await expect(page.getByText('Embedding job completed.')).toBeVisible({timeout: 15000});
}

test('partial schedules, conflicting notices and private comparison', {tag:'@evidence-text'}, async ({page}) => {
  test.setTimeout(65000);
  const worker = runWorker();
  try {
    await publish(page, 'Aster.txt', 'The Larch team can run the Aster clock dry test.\nThe wet test is next Thursday.\nThe archive opens at nine.');
    await publish(page, 'Archive.md', 'The archive opens at ten.\nVisitors must register at reception.', 'text/markdown');
    await page.getByRole('button', { name: 'Search & discovery', exact: true }).click();
    await button(page, 'Evidence discovery').click();
    expect((await discover(page, 'Who can run the Aster dry test and when is its next slot?')).status()).toBe(200);
    const region = page.getByRole('region', {name:'Workspace search'});
    await expect(region).toContainText('No synthesized answer has been generated.');
    await expect(region.locator('pre').first()).toContainText('wet test is next Thursday');
    await expect(region.locator('summary').first()).toContainText('Line 1');
    await region.screenshot({path:root+'/.cache/p31e/discovery.png'});
    await discover(page,'What time does the archive open?');
    for (const rank of [1,2]) await page.getByLabel('Select rank '+rank+' for comparison').check();
    await button(page,'Compare selected (2)').click();
    await expect(region.locator('.comparing')).toContainText('opens at ten');
    await expect(region.locator('.comparing')).toContainText('opens at nine');
    await region.screenshot({path:root+'/.cache/p31e/compare.png'});
    await page.setViewportSize({width:390,height:844});
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    expect(await page.evaluate(() => localStorage.length+sessionStorage.length)).toBe(0);
    expect(page.url()).not.toContain('archive');
    for (const rank of [1,2]) {
      const opening = page.waitForResponse(r => r.url().includes('/extraction/preview') &&
        Boolean(r.request().headers()['x-evidoc-chunk']));
      await button(page,'Open source rank '+rank).click();
      expect((await opening).status()).toBe(200);
      await expect(page.getByLabel('Extracted plain text')).toBeFocused();
      await button(page,'Back to search').click();
      await expect(button(page,'Open source rank '+rank)).toBeFocused();
    }
    await page.getByRole('button', { name: 'Open navigation', exact: true }).click();
    await page.getByRole('button', { name: 'Documents', exact: true }).click();
    await page.getByLabel('Actions for Archive.md').click();
    await button(page,'Delete Archive.md').click();
    await button(page,'Confirm deletion').click();
    await expect(page.locator('.workspace-search pre')).toHaveCount(0);
    await expect(page.getByText('Archive.md',{exact:true})).toHaveCount(0);
    await expect(button(page, 'Inspect text Aster.txt')).toBeEnabled();
    await page.getByRole('button', { name: 'Open navigation', exact: true }).click();
    await page.getByRole('button', { name: 'Search & discovery', exact: true }).click();
    await button(page,'Evidence discovery').click();
    const remaining = await discover(page, 'Who can run the Aster test?');
    const hits = (await remaining.json()).items;
    expect(hits).toHaveLength(1);
    await expect(region.locator('pre')).toContainText('Larch team');
    await page.getByRole('button', { name: 'Account' }).click();
    await button(page,'Sign out').click();
    await expect(region).toHaveCount(0);
    await page.getByLabel('Email address').fill(account.secondary.email);
    await page.getByLabel('Password', {exact:true}).fill(account.secondary.password);
    await button(page, 'Sign in').click();
    await expect(page.getByRole('heading', {name:'Workspaces', exact:true})).toBeVisible();
    const hit = hits[0];
    const path = `/api/v1/workspaces/${hit.workspace_id}/documents/${hit.document_id}/versions/${hit.version_id}`;
    const denied = await page.request.get(path+'/extraction/preview?offset=0',
      {headers: {'X-Evidoc-Chunk':hit.chunk_id}});
    expect(denied.status()).toBe(404);
    expect(await denied.text()).not.toContain('Larch team');
  } finally { await stop(worker); }
});

test('binary citations, later chunk, unavailable worker and logout', {tag:'@evidence-binary'}, async ({page}) => {
  test.setTimeout(80000);
  const sample = (expression:string) => execFileSync(root+'/.venv/bin/python',
    ['-c', 'import runpy,sys; f=runpy.run_path("backend/tests/binary_samples.py"); sys.stdout.buffer.write('+expression+')'], {cwd:root});
  const worker = runWorker();
  try {
    await publish(page,'Garnet.pdf', sample('f["pdf"]("Garnet repairs cost 35 credits.", "Inspection requires a booking.")'), 'application/pdf');
    await publish(page,'Register.docx', sample('f["docx"]()'), 'application/vnd.openxmlformats-officedocument.wordprocessingml.document');
    const body = 'Archived notes. '.repeat(65)+'The Kestrel ferry departs at dawn.';
    await publish(page,'Ferry.txt',body);
    await page.getByRole('button', { name: 'Search & discovery', exact: true }).click();
    await button(page,'Evidence discovery').click();
    const result = await discover(page,'What is the Garnet inspection fee?');
    expect(result.status()).toBe(200);
    const hits: {original_filename:string; text:string; start:number; end:number; chunk_id:string}[] = (await result.json()).items;
    expect(hits).toHaveLength(4);
    for (const [i,hit] of hits.entries()) {
      if (hit.original_filename === 'Ferry.txt') expect(hit.text).toBe(body.slice(hit.start,hit.end));
      if (hit.original_filename === 'Garnet.pdf') expect(hit.text).toContain('Garnet repairs cost 35 credits.');
      if (hit.original_filename === 'Ferry.txt' && !hit.start) continue;
      const preview = page.waitForResponse(r => r.request().headers()['x-evidoc-chunk'] === hit.chunk_id, {timeout: 8000});
      await button(page,'Open source rank '+(i+1)).click();
      const opened = await preview;
      expect(opened.status()).toBe(200);
      expect(new URL(opened.url()).searchParams.get('offset')).toBe(String(hit.start));
      const panel = page.getByLabel('Extracted plain text');
      await expect(panel).toBeFocused();
      if (hit.original_filename === 'Register.docx') {
        await expect(panel).toContainText('Table 1 · Row 1 · Cell 1');
        await expect(panel).toContainText('Paragraph 2');
      } else await expect(panel).toContainText(hit.start ? 'Kestrel ferry' : 'Physical page 2');
    }
  } finally { await stop(worker); }
  expect((await discover(page,'Garnet')).status()).toBe(503);
  await expect(page.getByText(/embedding worker is unavailable/)).toBeVisible();
  await page.getByRole('button', { name: 'Account' }).click();
  await button(page,'Sign out').click();
  await expect(page.getByLabel('Question or query')).toHaveCount(0);
});
