import { defineConfig } from "@playwright/test";

// Browser tests of the complete program: npm run build, then npm run test:browser
// They start their own server with a new, empty demo database (e2e/api.mjs). Ports 8000 and 3100 must be free,
// so the tests can never touch the data of a program that is already running.
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [["list"]],
  forbidOnly: Boolean(process.env.CI),
  use: {
    baseURL: "http://localhost:3100",
    viewport: { width: 1280, height: 860 },
    trace: "retain-on-failure",
    launchOptions: { executablePath: process.env.BROWSER_PATH || undefined },
  },
  webServer: [
    { command: "node e2e/api.mjs", url: "http://localhost:8000/api/v1/ready", timeout: 90_000, reuseExistingServer: false },
    { command: "npm run start -- --hostname 127.0.0.1", url: "http://localhost:3100/login", timeout: 60_000, reuseExistingServer: false },
  ],
});
