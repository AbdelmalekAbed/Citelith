import { defineConfig } from '@playwright/test';
import { fileURLToPath } from 'node:url';
const { EVIDOC_BROWSER_DIR: directory, EVIDOC_BROWSER_REPORT: report,
  EVIDOC_BROWSER_PYTHON: python, EVIDOC_BROWSER_OUTPUT: output } = process.env;
if (!directory || !report || !python || !output) throw new Error('Use npm run test:browser');
const root = fileURLToPath(new URL('..', import.meta.url));
export default defineConfig({
  testDir: directory, fullyParallel: false, workers: 1, retries: 0, forbidOnly: true,
  timeout: 30000, outputDir: output + '/artifacts',
  reporter: [['list'], ['json', { outputFile: report }]],
  use: { baseURL: 'http://127.0.0.1:15173', channel: 'chrome', headless: true,
    trace: 'off', video: 'off', screenshot: 'off', actionTimeout: 5000,
    launchOptions: { chromiumSandbox: true },
  },
  webServer: [
    { command: '"$EVIDOC_BROWSER_PYTHON" scripts/run_browser_backend.py', cwd: root,
      url: 'http://127.0.0.1:18000/api/v1/health/ready', reuseExistingServer: false },
    { command: 'npm run dev -- --port 15173 --strictPort', env: { EVIDOC_BROWSER_FIXTURE: '1' }, cwd: fileURLToPath(new URL('.', import.meta.url)),
      url: 'http://127.0.0.1:15173/api/v1/health/ready', reuseExistingServer: false },
  ],
});
