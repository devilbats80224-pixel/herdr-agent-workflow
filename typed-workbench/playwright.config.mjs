import {defineConfig} from '@playwright/test';
const port = Number(process.env.TYPED_WEB_PORT || 18777);
if (!Number.isSafeInteger(port) || port < 1024 || port > 65535) throw new Error('Invalid isolated test port');
const baseURL = `http://127.0.0.1:${port}`;
const command = process.env.DEMO_PYTHON || 'python3';
export default defineConfig({
  testDir: './tests',
  workers: 1,
  reporter: [['list'], ['json', {outputFile: 'test-results/report.json'}]],
  use: {
    baseURL,
    browserName:'chromium',
    screenshot: 'only-on-failure',
    trace:'off',
    ...(process.env.CHROME_BIN ? {launchOptions:{executablePath:process.env.CHROME_BIN}} : {})
  },
  webServer:{
    command:`"${command}" -B -m uvicorn api_fastapi:app --host 127.0.0.1 --port ${port}`,
    cwd:new URL('../',import.meta.url).pathname,
    url:`${baseURL}/health`,
    reuseExistingServer:false
  }
});
