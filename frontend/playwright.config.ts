import { defineConfig } from "@playwright/test";

// E2E runs against the real FastAPI server serving frontend/dist (start it first, see README).
export default defineConfig({
  testDir: "./e2e",
  use: { baseURL: process.env.E2E_BASE_URL ?? "http://localhost:8000" },
  projects: [{ name: "chromium", use: { browserName: "chromium" } }],
});
