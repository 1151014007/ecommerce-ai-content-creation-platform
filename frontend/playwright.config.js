import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './e2e', workers: 1, timeout: 60000, retries: 0,
  use: { baseURL: 'http://127.0.0.1:18093', headless: true, viewport: { width: 1440, height: 1000 },
    channel: process.env.PLAYWRIGHT_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined), trace: 'retain-on-failure' },
  webServer: [
    { command: process.platform === 'win32' ? '".venv\\Scripts\\python.exe" -m scripts.e2e_server' : 'uv run python -m scripts.e2e_server', cwd: '..', url: 'http://127.0.0.1:18013/health/ready', reuseExistingServer: false, timeout: 120000 },
    { command: 'npm run dev -- --port 18093', url: 'http://127.0.0.1:18093', env: { API_ORIGIN: 'http://127.0.0.1:18013' }, reuseExistingServer: false },
  ],
})
