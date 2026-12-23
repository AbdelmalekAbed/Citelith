import { test, expect, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const root = fileURLToPath(new URL('../..', import.meta.url));
const fixture: { email: string; password: string; user_id: string } = JSON.parse(readFileSync(`${root}/.cache/p1.2b/browser-identity.json`, 'utf8'));
const shell = (page: Page) => page.getByRole('button', { name: 'Account' });
async function login(page: Page) {
  await page.getByLabel('Email address').fill(fixture.email);
  await page.getByLabel('Password', { exact: true }).fill(fixture.password);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(shell(page)).toBeVisible();
}

test('real login, invalid credentials, refresh, two-tab rotation/logout/login and cookie policy', async ({ page, context }) => {
  const consoleErrors: string[] = [];
  page.on('pageerror', error => consoleErrors.push(error.name));
  page.on('console', message => {
    if (message.type() === 'error' && !/Failed to load resource: the server responded with a status of (401|403)/.test(message.text())) {
      const location = message.location().url;
      consoleErrors.push(JSON.stringify({
        category: 'unexpected console error', status: message.text().match(/status of (\d+)/)?.[1],
        source: URL.canParse(location) ? new URL(location).pathname : 'unavailable',
      }));
    }
  });
  page.on('response', response => {
    if (response.status() >= 500) consoleErrors.push('unexpected server error');
  });
  expect((await context.request.get('/api/v1/health/live')).status()).toBe(200);
  expect((await context.request.get('/api/v1/health/ready')).status()).toBe(200);
  await page.goto('/');
  await expect(page.getByText('Service available', { exact: true })).toBeVisible();
  await expect(page.getByLabel('Email address')).toBeVisible();
  await expect(page).toHaveTitle('Citelith');
  await expect(page.getByText('Sign in to continue to Citelith.')).toBeVisible();
  await page.screenshot({ path: `${root}/.cache/p4.2/login-desktop.png` });
  await page.getByLabel('Email address').fill(fixture.email);
  await page.getByLabel('Password', { exact: true }).fill('deliberately-invalid-browser-input');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('alert')).toHaveText('Unable to sign in. Check your email and password.');
  await login(page);
  await page.reload(); await expect(shell(page)).toBeVisible();
  await expect(page.getByRole('link', { name: 'Citelith' })).toBeVisible();
  const cookies = await context.cookies();
  const session = cookies.find(cookie => cookie.name === 'evidoc_session_local');
  expect(Boolean(session && session.httpOnly && !session.secure && session.sameSite === 'Lax' && session.path === '/')).toBe(true);
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0]);
  expect(await page.evaluate(() => document.cookie.includes('evidoc_session'))).toBe(false);
  expect(await page.evaluate(() => Boolean(navigator.locks && BroadcastChannel))).toBe(true);
  await page.screenshot({ path: `${root}/.cache/p1.2b/authenticated.png`, fullPage: true });
  const second = await context.newPage(); await second.goto('/'); await expect(shell(second)).toBeVisible();
  let logoutPosts = 0;
  await second.route('**/api/v1/auth/logout', async route => {
    ++logoutPosts;
    if (logoutPosts === 1) await context.request.get('/api/v1/auth/csrf', { headers: { Origin: 'http://127.0.0.1:15173' } });
    await route.continue();
  });
  await second.getByRole('button', { name: 'Account' }).click();
  await second.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(second.getByText('You have signed out.')).toBeVisible();
  expect(logoutPosts).toBe(2); // actual first PostgreSQL-bound request rejected stale CSRF
  await expect(page.getByLabel('Email address')).toBeVisible();
  await expect(shell(page)).not.toBeVisible();
  expect((await context.request.get('/api/v1/auth/me')).status()).toBe(401);
  await login(second); await expect(shell(page)).toBeVisible();
  await second.getByRole('button', { name: 'Account' }).click();
  await second.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page.getByLabel('Email address')).toBeVisible();
  expect(consoleErrors).toEqual([]);
});

test('lost logout response never claims revocation and does not replay the POST', async ({ page }) => {
  await page.goto('/'); await login(page);
  let posts = 0;
  await page.route('**/api/v1/auth/logout', async route => {
    ++posts;
    const response = await route.fetch(); // real server commits revocation; response is lost
    expect(response.status()).toBe(204);
    await route.abort('failed');
  });
  await page.getByRole('button', { name: 'Account' }).click();
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('Your session may still be active');
  await expect(page.getByText('You have signed out.')).not.toBeVisible();
  await expect(shell(page)).not.toBeVisible();
  await page.getByRole('button', { name: 'Check session' }).click();
  await expect(page.getByLabel('Email address')).toBeVisible(); expect(posts).toBe(1);
});

test('server-side expiry clears HttpOnly cookie and permits a fresh sign-in', async ({ page }) => {
  await page.goto('/'); await login(page);
  execFileSync(`${root}/.venv/bin/python`, ['scripts/browser_fixture_control.py', 'expire'], { cwd: root, stdio: 'pipe' });
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect(page.getByText('Your session has ended. Sign in to continue.')).toBeVisible();
  await expect(shell(page)).not.toBeVisible();
  await login(page);
  await page.getByRole('button', { name: 'Account' }).click();
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page.getByText('You have signed out.')).toBeVisible();
});

test('keyboard/mobile validation, temporary failure and explicit recovery', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 }); await page.goto('/');
  const email = page.getByLabel('Email address'); await expect(email).toBeVisible();
  await page.screenshot({ path: `${root}/.cache/p1.2b/login-mobile.png`, fullPage: true });
  await email.focus(); await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Show password' })).toBeFocused();
  await page.keyboard.press('Tab'); await expect(page.getByLabel('Password', { exact: true })).toBeFocused();
  let posts = 0;
  page.on('request', request => { if (request.method() === 'POST') ++posts; });
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  expect(await email.evaluate(node => (node as HTMLInputElement).validity.valueMissing)).toBe(true);
  expect(posts).toBe(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.route('**/api/v1/auth/me', route => route.abort('failed'));
  await page.route('**/api/v1/health/ready', route => route.fulfill({ status: 503, json: { status: 'not_ready' } }));
  await page.reload(); await expect(page.getByRole('alert')).toContainText('could not check your session');
  await expect(page.getByText('Service not ready', { exact: true })).toBeVisible();
  await page.unroute('**/api/v1/auth/me'); await page.unroute('**/api/v1/health/ready');
  await page.getByRole('button', { name: 'Check session' }).click(); await expect(email).toBeVisible();
  await page.getByRole('button', { name: 'Check again' }).click();
  await expect(page.getByText('Service available', { exact: true })).toBeVisible();
});

test('login transport failure is not replayed; an explicit check precedes a fresh attempt', async ({ page }) => {
  await page.goto('/');
  let posts = 0;
  await page.route('**/api/v1/auth/login', async route => { ++posts; await route.abort('failed'); });
  await page.getByLabel('Email address').fill(fixture.email);
  await page.getByLabel('Password', { exact: true }).fill(fixture.password);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('Sign-in could not be confirmed');
  await expect(shell(page)).not.toBeVisible(); expect(posts).toBe(1);
  await page.getByRole('button', { name: 'Check session' }).click();
  await expect(page.getByLabel('Email address')).toBeVisible(); expect(posts).toBe(1);
  await page.unroute('**/api/v1/auth/login'); await login(page);
  await page.getByRole('button', { name: 'Account' }).click();
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page.getByText('You have signed out.')).toBeVisible();
});

test('focus revalidation recovers another tab logout when BroadcastChannel is unavailable', async ({ page, context }) => {
  await context.addInitScript(() => { Object.defineProperty(window, 'BroadcastChannel', { value: undefined }); });
  await page.goto('/'); await login(page);
  const second = await context.newPage(); await second.goto('/'); await expect(shell(second)).toBeVisible();
  await second.getByRole('button', { name: 'Account' }).click();
  await second.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(second.getByText('You have signed out.')).toBeVisible();
  await page.bringToFront(); await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect(page.getByLabel('Email address')).toBeVisible(); await expect(shell(page)).not.toBeVisible();
});
