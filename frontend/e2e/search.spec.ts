import { expect, test, type Page } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../..', import.meta.url));
type Account = { email: string; password: string; user_id: string };
const account: Account & { secondary: Account } = JSON.parse(readFileSync(`${root}/.cache/p1.2b/browser-identity.json`, 'utf8'));
const origin = 'http://127.0.0.1:15173';
function control(action: string, workspace?: string) {
  execFileSync(`${root}/.venv/bin/python`, ['scripts/workspace_browser_control.py', action,
    ...(workspace ? ['--workspace', workspace] : [])], { cwd: root, stdio: 'pipe' });
}
async function login(page: Page, identity: Account = account) {
  await page.goto('/');
  await page.getByLabel('Email address').fill(identity.email);
  await page.getByLabel('Password', { exact: true }).fill(identity.password);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Workspaces', exact: true })).toBeVisible();
}
async function source(page: Page) {
  await login(page);
  await page.getByRole('button', { name: 'Create workspace', exact: true }).click();
  await page.getByLabel('Workspace name', { exact: true }).fill('Fictional lexical workspace');
  await page.getByRole('button', { name: 'Create and select workspace' }).click();
  await expect(page.getByText('No accessible documents yet.')).toBeVisible();
  await page.getByRole('button', { name: 'Upload document', exact: true }).click();
  await page.getByLabel('Choose a document').setInputFiles({ name: 'harbor.txt', mimeType: 'text/plain',
    buffer: Buffer.from('\ufeffHarbor pump inspection policy.\r\n<script>window.lexicalCanary=1</script>\n') });
  await page.getByRole('button', { name: 'Upload original', exact: true }).click();
  await expect(page.getByText('harbor.txt', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Inspect text harbor.txt' }).click();
  await expect(page.getByRole('button', { name: 'Extract text', exact: true })).toBeEnabled();
  await page.getByRole('button', { name: 'Extract text', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Index document', exact: true })).toBeEnabled();
  return page.evaluate(() => new URLSearchParams(location.hash.slice(1)).get('workspace'));
}
async function index(page: Page) {
  await page.getByRole('button', { name: 'Index document', exact: true }).click();
  await expect(page.getByText('Document available for lexical search.', { exact: true })).toBeVisible();
}
async function search(page: Page) {
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await page.getByLabel('Search indexed passages').fill('Harbor pump');
  await page.getByRole('button', { name: 'Search passages', exact: true }).click();
  await expect(page.getByText('Ranked lexical passages', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Open source harbor.txt' })).toBeVisible();
}
test.beforeEach(() => control('reset'));

test('upload extract index search resolves inert source lines and deletion removes results', async ({ page }) => {
  await source(page); await index(page); await search(page);
  await page.getByText('Source locations', { exact: true }).click();
  await expect(page.getByText('Line 1', { exact: true })).toBeVisible();
  expect(await page.evaluate(() => 'lexicalCanary' in window)).toBe(false);
  expect(await page.evaluate(() => localStorage.length + sessionStorage.length)).toBe(0);
  expect(page.url()).not.toContain('Harbor');
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: `${root}/.cache/p2.3a/search.png`, fullPage: true });
  await page.getByRole('button', { name: 'Open source harbor.txt' }).click();
  await expect(page.getByLabel('Extracted plain text')).toContainText('Harbor pump');
  await page.getByRole('button', { name: 'Open navigation', exact: true }).click();
  await page.getByRole('button', { name: 'Documents', exact: true }).click();
  await page.getByLabel('Actions for harbor.txt').click();
  await page.getByRole('button', { name: 'Delete harbor.txt' }).click();
  const deleted = page.waitForResponse(response => response.request().method() === 'DELETE' && response.url().includes('/documents/'));
  await page.getByRole('button', { name: 'Confirm deletion' }).click();
  await expect(page.getByRole('button', { name: 'Open source harbor.txt', includeHidden:true })).toHaveCount(0);
  expect((await deleted).status()).toBe(202);
  await page.getByRole('button', { name: 'Open navigation', exact: true }).click();
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await page.getByLabel('Search indexed passages').fill('Harbor pump');
  await page.getByRole('button', { name: 'Search passages', exact: true }).click();
  await expect(page.getByText('No matching passages.', { exact: true })).toBeVisible();
});

test('foreign search denied, Member can search but cannot index, revocation and logout conceal results', async ({ page, context, browser }) => {
  const workspace = await source(page); await index(page); await search(page);
  const docs = (await (await context.request.get(`/api/v1/workspaces/${workspace}/documents`)).json()).items;
  const other = await browser.newContext({ baseURL: origin }); const b = await other.newPage();
  try {
    await login(b, account.secondary);
    const csrf = (await (await other.request.get(origin + '/api/v1/auth/csrf')).json()).csrf_token;
    expect((await other.request.post(`${origin}/api/v1/workspaces/${workspace}/search`, {
      headers: { Origin: origin, 'X-CSRF-Token': csrf }, data: { query: 'Harbor pump', limit: 5 },
    })).status()).toBe(404);
    await b.goto(`/#account=${account.secondary.user_id}&workspace=${workspace}`);
    await expect(b.getByText(/no longer available/)).toBeVisible();
    control('grant-secondary', workspace!); await b.evaluate(() => window.dispatchEvent(new Event('focus')));
    await expect(b.getByText('harbor.txt', { exact: true })).toBeVisible();
    await search(b);
    await b.getByRole('button', { name: 'Open source harbor.txt' }).click();
    await expect(b.getByLabel('Extracted plain text')).toContainText('Harbor pump');
    await expect(b.getByLabel('Document preparation')).toHaveCount(0);
    expect(await b.getByRole('button', { name: 'Index document', exact: true }).count()).toBe(0);
    const token = (await (await other.request.get(origin + '/api/v1/auth/csrf')).json()).csrf_token;
    const url = `${origin}/api/v1/workspaces/${workspace}/documents/${docs[0].id}/versions/${docs[0].version_id}/index`;
    expect((await other.request.post(url, { headers: { Origin: origin, 'X-CSRF-Token': token,
      'Idempotency-Key': '90000000-0000-4000-8000-000000000001' } })).status()).toBe(403);
    control('revoke-secondary', workspace!);
    await b.evaluate(() => window.dispatchEvent(new Event('focus')));
    await expect(b.getByLabel('Extracted plain text')).toHaveCount(0);
    await expect(b.getByRole('button', { name: 'Open source harbor.txt' })).toHaveCount(0);
    await page.getByRole('button', { name: 'Account' }).click();
    await page.getByRole('button', { name: 'Sign out', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Open source harbor.txt' })).toHaveCount(0);
  } finally { await other.close(); }
});

test('lost committed indexing response retains the key across refresh and explicit retry', async ({ page, context }) => {
  const workspace = await source(page); const keys: string[] = [];
  await page.route('**/index', async route => {
    if (route.request().method() !== 'POST') { await route.continue(); return; }
    keys.push(route.request().headers()['idempotency-key']);
    if (keys.length === 1) {
      const committed = await route.fetch(); expect(committed.status()).toBe(201); await route.abort('failed');
    } else await route.continue();
  });
  await page.getByRole('button', { name: 'Index document', exact: true }).click();
  await expect(page.getByText(/Indexing could not be confirmed/)).toBeVisible();
  const doc = (await (await context.request.get(`/api/v1/workspaces/${workspace}/documents`)).json()).items[0];
  const url = `/api/v1/workspaces/${workspace}/documents/${doc.id}/versions/${doc.version_id}/index`;
  const first = await (await context.request.get(url)).json();
  await page.reload(); await expect(page.getByRole('button', { name: 'Retry same indexing' })).toBeEnabled();
  expect(keys.length).toBe(1);
  await page.getByRole('button', { name: 'Retry same indexing' }).click();
  await expect(page.getByRole('button', { name: 'Retry same indexing' })).toHaveCount(0);
  const second = await (await context.request.get(url)).json();
  expect(second.id).toBe(first.id); expect(second.attempt).toBe(1);
  expect(second.chunk_count).toBe(first.chunk_count); expect(keys).toHaveLength(2); expect(keys[0]).toBe(keys[1]);
  await search(page);
});
