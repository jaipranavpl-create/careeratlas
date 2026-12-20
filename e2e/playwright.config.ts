import { defineConfig, devices } from "@playwright/test";
import path from "path";

// Python with the backend installed: backend/.venv by default, override with E2E_PYTHON.
const venvPython = process.platform === "win32"
  ? path.join(__dirname, "..", "backend", ".venv", "Scripts", "python.exe")
  : path.join(__dirname, "..", "backend", ".venv", "bin", "python");
const PY = process.env.E2E_PYTHON || venvPython;
const PORT = process.env.E2E_PORT || "8765";

export default defineConfig({
  testDir: "./tests",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: true,
  workers: process.env.CI ? 2 : 4,
  retries: 0, // a flaky test is a failing test: no silent retries in the launch run
  reporter: [["list"], ["html", { open: "never" }], ["json", { outputFile: "test-results/results.json" }]],
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  webServer: {
    command: `"${PY}" server.py`,
    url: `http://127.0.0.1:${PORT}/api/health`,
    reuseExistingServer: false,
    timeout: 120_000,
    env: { E2E_PORT: PORT },
  },
  projects: [
    { name: "chromium-desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1366, height: 900 } } },
    { name: "firefox-desktop", use: { ...devices["Desktop Firefox"], viewport: { width: 1366, height: 900 } } },
    { name: "webkit-desktop", use: { ...devices["Desktop Safari"], viewport: { width: 1366, height: 900 } } },
    { name: "mobile-chrome", use: { ...devices["Pixel 7"] } },                 // Chromium, 412 px, touch
    { name: "mobile-safari", use: { ...devices["iPhone 14"] } },               // WebKit, 390 px, touch
    { name: "small-safari", use: { ...devices["iPhone SE"] } },                // WebKit, 320 px (smallest)
    { name: "tablet-safari", use: { ...devices["iPad Mini"] } },               // WebKit, 768 px
    // Firefox has no mobile emulation (isMobile); this checks its layout at a phone width
    { name: "firefox-narrow", use: { browserName: "firefox", viewport: { width: 375, height: 812 } } },
  ],
});
