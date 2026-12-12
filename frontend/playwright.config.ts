import { defineConfig } from '@playwright/test';
import { fileURLToPath } from 'node:url';
const suite = process.env.EVIDOC_BROWSER_SUITE ?? 'manual';
const root = fileURLToPath(new URL('..', import.meta.url));
export default defineConfig({
  testDir: './e2e', fullyParallel: false, workers: 1, retries: 0, forbidOnly: true,
  timeout: 30000, outputDir: '../.cache/p1.2b/browser-artifacts',
  reporter: [['list'], ['json', { outputFile: `../.cache/p2.3b.1/${suite}-browser-results.json` }]],
  use: { baseURL: 'http://127.0.0.1:15173', channel: 'chrome', headless: true,
    trace: 'off', video: 'off', screenshot: 'off', actionTimeout: 5000,
    launchOptions: { chromiumSandbox: true },
  },
  webServer: [
    { command: '.venv/bin/python scripts/run_browser_backend.py', cwd: root,
      url: 'http://127.0.0.1:18000/api/v1/health/ready', reuseExistingServer: false },
    { command: 'npm run dev -- --port 15173', env: { EVIDOC_BROWSER_FIXTURE: '1' }, cwd: fileURLToPath(new URL('.', import.meta.url)),
      url: 'http://127.0.0.1:15173', reuseExistingServer: false },
  ],
});
