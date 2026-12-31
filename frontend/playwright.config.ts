import { defineConfig } from "@playwright/test";

const target = process.env["ONA_E2E_TARGET"] ?? "mock";
const real = target === "real";
if (target !== "mock" && !real)
  throw new Error("ONA_E2E_TARGET must be mock or real");

const port = Number(process.env["ONA_E2E_PORT"] ?? 3446);
if (!Number.isInteger(port) || port < 1 || port > 65_535)
  throw new Error("ONA_E2E_PORT must be a valid local port");

const executablePath = process.env["ONA_E2E_CHROMIUM_PATH"];
const baseURL = "http://127.0.0.1:" + port;
const mock = "http://127.0.0.1:53446";
const backend = real
  ? new URL(process.env["API_BASE_URL"] ?? mock)
  : new URL(mock);
if (
  real &&
  (backend.protocol !== "http:" ||
    backend.hostname !== "127.0.0.1" ||
    !backend.port ||
    backend.origin === mock ||
    backend.pathname !== "/" ||
    backend.search ||
    backend.hash ||
    backend.username ||
    backend.password ||
    !process.env["ONA_E2E_OTP_LOG"])
)
  throw new Error(
    "Real journeys require a loopback API_BASE_URL and a private ONA_E2E_OTP_LOG",
  );

export default defineConfig({
  testDir: "./e2e",
  ...(real ? { testMatch: "**/wave-five/*.spec.ts", workers: 1 } : {}),
  use: {
    baseURL,
    browserName: "chromium",
    ...(executablePath ? { launchOptions: { executablePath } } : {}),
    screenshot: "off",
    trace: "off",
    video: "off",
  },
  webServer: [
    ...(real
      ? []
      : [
          {
            command: "node ../tools/mock-api/server.ts 53446",
            url: mock + "/api/v1/health",
          },
        ]),
    {
      command: "npm run start -- --hostname 127.0.0.1 --port " + port,
      url: baseURL,
      env: {
        APP_ENV: "test",
        API_BASE_URL: backend.origin,
        NEXT_PUBLIC_SITE_URL: baseURL,
      },
    },
  ],
});
