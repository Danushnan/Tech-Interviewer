import { defineConfig } from "@playwright/test";
import { existsSync } from "node:fs";
import { resolve } from "node:path";

const root = resolve(process.cwd(), "..");
const venv = resolve(root, process.platform === "win32" ? ".venv/Scripts/python.exe" : ".venv/bin/python");
const python = process.env.PREPWISE_PYTHON || (existsSync(venv) ? venv : "python");

export default defineConfig({
  testDir: "./e2e",
  outputDir: "test-results",
  timeout: 75_000,
  expect: { timeout: 9_000 },
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:5180",
    viewport: { width: 1440, height: 1050 },
    actionTimeout: 12_000,
    channel: process.env.PREPWISE_BROWSER_CHANNEL || undefined,
    launchOptions: { args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] },
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: `"${python}" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8010`,
      cwd: root,
      url: "http://127.0.0.1:8010/api/health",
      env: {
        DATABASE_URL: "sqlite:///./prepwise-e2e.sqlite3", LLM_PROVIDER: "demo", ENABLE_WHISPER: "true",
        LLM_CREDENTIALS_SECRET: "prepwise-test-only-workspace-secret",
      },
      reuseExistingServer: false,
      timeout: 45_000,
    },
    {
      command: "npm run dev -- --strictPort --port 5180",
      url: "http://127.0.0.1:5180",
      env: { PREPWISE_API_URL: "http://127.0.0.1:8010" },
      reuseExistingServer: false,
      timeout: 45_000,
    },
  ],
});
