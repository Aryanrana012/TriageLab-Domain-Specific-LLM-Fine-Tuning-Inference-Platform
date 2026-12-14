import { test, expect } from "@playwright/test";
const host = process.env.TRIAGE_HOST || "http://127.0.0.1:8000";
for (const width of [1440, 390])
  test("production workspace " + width, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.setViewportSize({ width, height: 940 });
    await page.goto(host);
    await expect(page.getByText("494.03M").first()).toBeVisible();
    await page.screenshot({ path: "test-results/overview-" + width + ".png" });
    for (const name of [
      "Inference Playground",
      "Dataset Explorer",
      "Training Analytics",
      "Model Evaluation",
      "Quantization Lab",
      "Model Registry",
      "Live Monitoring",
      "API Documentation",
      "Settings",
      "Overview",
    ]) {
      if (width < 800) await page.getByLabel("Toggle navigation").click();
      await page.locator("nav").getByText(name, { exact: true }).click();
      await expect(
        page.getByRole("heading", { level: 1, name, exact: true }),
      ).toBeVisible();
      if (name === "Inference Playground") {
        await page
          .getByLabel("Example ticket")
          .selectOption({ label: "Payment" });
        await expect(page.getByLabel("Ticket", { exact: true })).toHaveValue(
          /Payment/,
        );
      }
      if (name === "Live Monitoring")
        await expect(page.locator(".recharts-surface").first()).toBeVisible();
      if (name === "API Documentation") {
        await page.getByText("Send GET").click();
        await expect(page.locator("pre").first()).toContainText("backend");
      }
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(width);
    }
    expect(errors).toEqual([]);
  });
