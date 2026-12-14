import { test, expect } from "@playwright/test";
const host = process.env.TRIAGE_HOST || "http://127.0.0.1:8000";
test("Kaggle evidence, filters and record drawer", async ({
  page,
  request,
}) => {
  const res = await (await request.get(host + "/api/v1/overview")).json();
  test.skip(
    !res.models.some(
      (m: { source: string }) => m.source === "chapter6_backup.zip",
    ),
    "Requires the original archives",
  );
  expect(res.warnings).toEqual([]);
  await page.goto(host + "/dataset");
  await page.getByLabel("Version", { exact: true }).selectOption("1.0");
  await expect(page.getByText(/100 records · Page/)).toBeVisible();
  await page.getByLabel("Severity", { exact: true }).selectOption("Critical");
  await expect(page.getByText(/5 records · Page/)).toBeVisible();
  await page.locator("tbody tr").first().click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.goto(host + "/training");
  await expect(page.getByText("0.756924", { exact: true })).toBeVisible();
  await expect(page.locator(".recharts-line-curve").first()).toBeAttached();
  await page.goto(host + "/evaluation");
  await expect(page.getByText(/^68\.632/).first()).toBeVisible();
  await page.getByLabel("Evaluation split").selectOption("validation");
  await page.getByLabel("Model", { exact: true }).selectOption("LoRA");
  await expect(page.getByText(/30 records · Page/)).toBeVisible();
  await page.goto(host + "/quantization");
  await expect(page.getByText("379.38", { exact: true })).toBeVisible();
});
