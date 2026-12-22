import { expect, test, type Page } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../..', import.meta.url));
const { email, password } = JSON.parse(readFileSync(`${root}/.cache/p1.2b/browser-identity.json`, 'utf8')) as {
  email: string;
  password: string;
};
const types = {
  pdf: 'application/pdf',
  docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
} as const;

function sample(format: keyof typeof types, mixed = false): Buffer {
  return execFileSync(`${root}/.venv/bin/python`, [
    '-c',
    'import runpy,sys; f=runpy.run_path("backend/tests/binary_samples.py"); ' +
      'sys.stdout.buffer.write(f["docx"]() if sys.argv[1]=="docx" else ' +
      'f["pdf"]("First physical page", "" if sys.argv[2]=="mixed" else "Second physical page"))',
    format,
    mixed ? 'mixed' : 'complete',
  ], { cwd: root });
}

async function prepare(page: Page) {
  await page.goto('/');
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await page.getByRole('button', { name: 'Create workspace', exact: true }).click();
  await page.getByLabel('Workspace name', { exact: true }).fill('Fictional format review');
  await page.getByRole('button', { name: 'Create and select workspace' }).click();
  await expect(page.getByText('No accessible documents yet.')).toBeVisible();
  return page.evaluate(() => new URLSearchParams(location.hash.substring(1)).get('workspace'));
}

async function upload(page: Page, format: keyof typeof types, mixed = false) {
  const name = `fictional.${format}`;
  await page.getByRole('button', { name: 'Upload document', exact: true }).click();
  await page.getByLabel('Choose a document').setInputFiles({
    name, mimeType: types[format], buffer: sample(format, mixed),
  });
  await page.getByRole('button', { name: 'Upload original', exact: true }).click();
  await expect(page.getByText(name, { exact: true })).toBeVisible();
  await page.getByRole('button', { name: `Inspect text ${name}` }).click();
  await expect(page.getByText('Text has not been extracted.')).toBeVisible();
  await page.getByRole('button', { name: 'Extract text', exact: true }).click();
}

test.beforeEach(() => {
  execFileSync(`${root}/.venv/bin/python`, ['scripts/workspace_browser_control.py', 'reset'], {
    cwd: root, stdio: 'pipe',
  });
});

test('PDF upload shows physical page provenance and deletion denies preview', async ({ page, context }) => {
  const workspace = await prepare(page);
  await upload(page, 'pdf');
  await expect(page.getByText('Physical page 2', { exact: true })).toBeVisible();
  await expect(page.getByText('Second physical page', { exact: true })).toBeVisible();
  const base = `/api/v1/workspaces/${workspace}/documents`;
  const doc = (await (await context.request.get(base)).json()).items[0];
  await page.getByLabel('Actions for fictional.pdf').click();
  await page.getByRole('button', { name: 'Delete fictional.pdf' }).click();
  const deleted = page.waitForResponse(response =>
    response.request().method() === 'DELETE' && response.url().endsWith(`${base}/${doc.id}`));
  await page.getByRole('button', { name: 'Confirm deletion' }).click();
  expect((await deleted).status()).toBe(202);
  await expect(page.getByText('Second physical page', { exact: true })).toHaveCount(0);
  const preview = `${base}/${doc.id}/versions/${doc.version_id}/extraction/preview`;
  expect((await context.request.get(preview)).status()).toBe(404);
});

test('DOCX upload shows headings and ordered table cells as inert text', async ({ page }) => {
  await prepare(page);
  await upload(page, 'docx');
  await expect(page.getByText('Heading 1 · Block 1', { exact: true })).toBeVisible();
  await expect(page.getByText('Table 1 · Row 1 · Cell 1 · Paragraph 1', { exact: true })).toBeVisible();
  await expect(page.getByText('セル 😀', { exact: true })).toBeVisible();
  await expect(page.getByText('Paragraph 2 · Block 3', { exact: true })).toBeVisible();
  await expect(page.getByText(/Physical page/)).toHaveCount(0);
  expect(await page.locator('iframe,embed,object').count()).toBe(0);
  expect(await page.evaluate(() => localStorage.length + sessionStorage.length)).toBe(0);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: `${root}/.cache/p2.2b/docx-preview.png`, fullPage: true });
});

test('PDF with mixed text coverage keeps the original and reports extraction failure', async ({ page }) => {
  await prepare(page);
  await upload(page, 'pdf', true);
  await expect(page.getByText(/The server rejected this extraction request/)).toBeVisible();
  await page.getByRole('button', { name: 'Check extraction' }).click();
  await expect(page.getByText(/At least one PDF page has no supported text/)).toBeVisible();
  await expect(page.getByLabel('Extracted plain text')).toHaveCount(0);
  await page.getByLabel('Actions for fictional.pdf').click();
  await expect(page.getByRole('button', { name: 'Download original fictional.pdf' })).toBeEnabled();
});
