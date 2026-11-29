import { defineConfig } from "@playwright/test";

// E2E runs against the real FastAPI server serving frontend/dist. Start it first:
//   cd frontend && npm run build && cd .. && uvicorn backend.app.main:app --port 8020
// Point the tests elsewhere with E2E_BASE_URL.
export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  expect: { timeout: 10_000 },
  fullyParallel: true,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:8020",
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { browserName: "chromium" } }],
});
