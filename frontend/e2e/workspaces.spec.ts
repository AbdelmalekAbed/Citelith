import { test, expect, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const root = fileURLToPath(new URL('../..', import.meta.url));
type Account = { email: string; password: string; user_id: string };
const fixture: Account & { secondary: Account } = JSON.parse(readFileSync(`${root}/.cache/p1.2b/browser-identity.json`, 'utf8'));
function control(action: string, workspace?: string) {
  execFileSync(`${root}/.venv/bin/python`, ['scripts/workspace_browser_control.py', action, ...(workspace ? ['--workspace', workspace] : [])], { cwd: root, stdio: 'pipe' });
}
async function login(page: Page, account: Account = fixture, heading = 'Workspaces') {
  await page.goto('/');
  await page.getByLabel('Email address').fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('heading', { name: heading, exact: true })).toBeVisible();
}
async function create(page: Page, name: string) {
  await page.getByRole('button', { name: 'Create workspace', exact: true }).click();
  await page.getByLabel('Workspace name', { exact: true }).fill(name);
  await page.getByRole('button', { name: 'Create and select workspace' }).click();
  await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
}
const selectedID = (page: Page) => page.evaluate(() => new URLSearchParams(location.hash.slice(1)).get('workspace'));
const focus = (page: Page) => page.evaluate(() => window.dispatchEvent(new Event('focus')));
test.beforeEach(() => control('reset'));

test('empty list, create/select A, refresh, switch B, mobile keyboard and no sensitive storage', async ({ page }) => {
  await login(page);
  await expect(page.getByText('Your first workspace starts here.')).toBeVisible();
  await page.screenshot({ path: `${root}/.cache/p1.3b/empty.png`, fullPage: true });
  await create(page, 'Workspace A'); const a = await selectedID(page); expect(Boolean(a)).toBe(true);
  await page.reload(); await expect(page.getByRole('heading', { name: 'Workspace A', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Choose workspace', exact: true }).click();
  await create(page, 'Workspace B'); const b = await selectedID(page); expect(b === a).toBe(false);
  await page.reload(); await expect(page.getByRole('heading', { name: 'Workspace B', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Choose workspace', exact: true }).click();
  await page.getByRole('button', { name: 'Switch workspace' }).click();
  await expect(page.getByRole('group', { name: 'Available workspaces' })).toBeFocused();
  await page.getByRole('button', { name: 'Select workspace Workspace A' }).click();
  await expect(page.getByRole('heading', { name: 'Workspace A', exact: true })).toBeVisible();
  await expect(page.getByText('Your role: owner')).toBeVisible();
  await page.screenshot({ path: `${root}/.cache/p1.3b/selected.png`, fullPage: true });
  const button = (name: string) => page.getByRole('button', { name, exact: true });
  await page.getByRole('button', { name: 'Search & discovery', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Workspace search' })).toBeVisible();
  await page.screenshot({ path: `${root}/.cache/p4.2/workspace-desktop.png` });
  await button('Collapse sidebar').click();
  await expect(button('Expand sidebar')).toHaveAttribute('aria-expanded', 'false');
  await button('Documents').click();
  await expect(page.getByRole('heading', { name: 'Documents', exact: true })).toBeFocused();
  await button('Search & discovery').click();
  await expect(page.getByRole('region', { name: 'Workspace search' })).toBeFocused();
  await button('Expand sidebar').click();
  await button('Workspaces').click();
  await button('Account').click();
  await page.keyboard.press('Escape');
  await expect(button('Account')).toBeFocused();
  await expect(button('Sign out')).toBeHidden();
  await button('Choose workspace').click();
  await expect(page.getByRole('group', { name: 'Available workspaces' })).toBeFocused();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: `${root}/.cache/p4.2/workspace-mobile.png` });
  await button('Open navigation').click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.screenshot({ path: `${root}/.cache/p4.2/drawer-mobile.png` });
  await page.keyboard.press('Escape');
  await expect(button('Open navigation')).toBeFocused();
  await button('Open navigation').click();
  await button('Documents').click();
  await expect(page.getByRole('dialog')).toBeHidden();
  await page.getByRole('button', { name: 'Choose workspace', exact: true }).click();
  await page.getByRole('button', { name: 'Create workspace', exact: true }).click();
  await page.getByLabel('Workspace name', { exact: true }).focus(); await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Create and select workspace' })).toBeFocused();
  await page.getByRole('button', { name: 'Create and select workspace' }).click();
  expect(await page.getByLabel('Workspace name', { exact: true }).evaluate(node => (node as HTMLInputElement).validity.valueMissing)).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0,0]);
  expect((await page.url()).includes('Workspace')).toBe(false);
  await page.getByRole('button', { name: 'Account' }).click();
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page.getByText('Workspace A', { exact: true })).toHaveCount(0);
});

test('User B denied A, fixture membership grant/revoke enforced, cross-tab logout and identity change', async ({ page, browser }) => {
  await login(page); await create(page, 'Private Workspace A'); const a = await selectedID(page); expect(Boolean(a)).toBe(true);
  const context = await browser.newContext(); const b = await context.newPage();
  try {
    await login(b, fixture.secondary);
    expect((await context.request.get('http://127.0.0.1:15173/api/v1/workspaces/' + a)).status()).toBe(404);
    await b.goto(`/#account=${fixture.secondary.user_id}&workspace=${a}`);
    await expect(b.getByText(/no longer available/)).toBeVisible();
    await expect(b.getByText('Private Workspace A', { exact: true })).toHaveCount(0);
    control('grant-secondary', a!); await focus(b);
    await expect(b.getByRole('heading', { name: 'Private Workspace A', exact: true })).toBeVisible();
    await expect(b.getByText('Your role: member')).toBeVisible();
    const second = await context.newPage(); await second.goto('/');
    await expect(second.getByRole('heading', { name: 'Private Workspace A', exact: true })).toBeVisible();
    control('revoke-secondary', a!); await focus(b);
    await expect(b.getByText(/no longer available/)).toBeVisible();
    await expect(b.getByText('Private Workspace A', { exact: true })).toHaveCount(0);
    expect((await context.request.get('http://127.0.0.1:15173/api/v1/workspaces/' + a)).status()).toBe(404);
    await b.getByRole('button', { name: 'Account' }).click();
    await b.getByRole('button', { name: 'Sign out', exact: true }).click();
    await expect(second.getByText('Private Workspace A', { exact: true })).toHaveCount(0);
    await expect(second.getByLabel('Email address')).toBeVisible();
    await login(b, fixture, 'Private Workspace A'); await expect(second.getByRole('heading', { name: 'Private Workspace A', exact: true })).toBeVisible();
    await expect(second.getByText('Your role: owner')).toBeVisible();
    await b.getByRole('button', { name: 'Account' }).click();
    await b.getByRole('button', { name: 'Sign out', exact: true }).click();
  } finally { await context.close(); }
});

test('archived workspace disappears after fresh backend authorization', async ({ page, context }) => {
  await login(page); await create(page, 'Archive Workspace'); const id = await selectedID(page);
  control('archive', id!); await focus(page);
  await expect(page.getByText(/no longer available/)).toBeVisible();
  await expect(page.getByText('Archive Workspace', { exact: true })).toHaveCount(0);
  expect((await context.request.get('/api/v1/workspaces/' + id)).status()).toBe(404);
  await expect(page.getByText('Your first workspace starts here.')).toBeVisible();
  await page.getByRole('button', { name: 'Account' }).click();
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
});

test('lost committed creation response preserves key through refresh and explicit retry without duplicates', async ({ page, context }) => {
  await login(page);
  const keys: string[] = []; let release: () => void = () => {}; let committed = false;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route('**/api/v1/workspaces', async route => {
    if (route.request().method() !== 'POST') { await route.continue(); return; }
    keys.push(route.request().headers()['idempotency-key']);
    if (keys.length === 1) {
      const result = await route.fetch(); expect(result.status()).toBe(201); committed = true;
      await gate; await route.abort('failed');
    } else await route.continue();
  });
  await page.getByRole('button', { name: 'Create workspace', exact: true }).click();
  await page.getByLabel('Workspace name', { exact: true }).fill('Recover Workspace');
  await page.getByRole('button', { name: 'Create and select workspace' }).click();
  await expect.poll(() => committed).toBe(true);
  await expect(page.getByRole('button', { name: 'Checking creation…' })).toBeDisabled();
  expect(keys.length).toBe(1); release();
  await expect(page.getByRole('alert')).toContainText('Creation could not be confirmed');
  await page.screenshot({ path: `${root}/.cache/p1.3b/uncertain.png`, fullPage: true });
  await page.reload(); await expect(page.getByLabel('Original workspace name')).toBeVisible();
  expect(keys.length).toBe(1);
  await page.getByLabel('Original workspace name').fill('Recover Workspace');
  await page.getByRole('button', { name: 'Retry original creation' }).click();
  await expect(page.getByRole('heading', { name: 'Recover Workspace', exact: true })).toBeVisible();
  expect(keys.length).toBe(2); expect(keys[0] === keys[1]).toBe(true);
  const items = (await (await context.request.get('/api/v1/workspaces')).json()).items as { name: string }[];
  expect(items.filter(item => item.name === 'Recover Workspace').length).toBe(1);
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0,0]);
  await page.getByRole('button', { name: 'Account' }).click();
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
});
