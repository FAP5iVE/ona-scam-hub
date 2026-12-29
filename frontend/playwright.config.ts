import { defineConfig } from "@playwright/test";

const baseURL = "http://127.0.0.1:3446";
const mock = "http://127.0.0.1:53446";

export default defineConfig({
  testDir: "./e2e",
  use: { baseURL, browserName: "chromium" },
  webServer: [
    {
      command: "node ../tools/mock-api/server.ts 53446",
      url: mock + "/api/v1/health",
    },
    {
      command: "npm run start -- --hostname 127.0.0.1 --port 3446",
      url: baseURL,
      env: {
        APP_ENV: "test",
        API_BASE_URL: mock,
        NEXT_PUBLIC_SITE_URL: baseURL,
      },
    },
  ],
});
