import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "e2e",
  workers: 1,
  use: { channel: process.env.BROWSER_CHANNEL || "msedge", headless: true },
});
