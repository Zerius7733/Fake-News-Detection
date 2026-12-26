import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "tests/browser",
  workers: 1,
  timeout: 60000,
  expect: { timeout: 10000 },
  use: { baseURL: "http://127.0.0.1:5174", trace: "off" },
  projects: ["chromium", "firefox", "webkit"].map((name) => ({
    name,
    use: { browserName: name as "chromium" | "firefox" | "webkit" },
  })),
  webServer: [
    {
      command:
        "python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8011 --no-access-log --no-proxy-headers",
      cwd: "..",
      env: { NEWSLENS_CORS_ORIGINS: "http://127.0.0.1:5174" },
      url: "http://127.0.0.1:8011/health",
      reuseExistingServer: false,
      timeout: 120000,
    },
    {
      command: "pnpm dev --host 127.0.0.1 --port 5174",
      env: { VITE_API_BASE_URL: "http://127.0.0.1:8011" },
      url: "http://127.0.0.1:5174",
      reuseExistingServer: false,
      timeout: 90000,
    },
  ],
});
