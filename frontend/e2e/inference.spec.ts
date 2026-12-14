import { test, expect } from "@playwright/test";
const host = process.env.TRIAGE_HOST || "http://127.0.0.1:8000";
test("real GGUF generation, export and telemetry", async ({
  page,
  request,
}) => {
  test.setTimeout(165000);
  const health = await (await request.get(host + "/health")).json();
  test.skip(!health.ready, "Requires verified active model");
  await page.goto(host + "/playground");
  await page.getByLabel("Example ticket").selectOption({ label: "Payment" });
  const response = page.waitForResponse(
    (r) => r.url().endsWith("/api/v1/triage"),
    { timeout: 125000 },
  );
  await page.getByRole("button", { name: "Run inference" }).click();
  await expect(page.getByText("Processing locally…")).toBeVisible();
  const r = await response;
  expect(r.status()).toEqual(200);
  const result = await r.json();
  expect(result.details.model_id).toEqual(health.model_id);
  expect(result.details.output_tokens).toBeGreaterThan(0);
  expect(result.details.tokens_per_second).toBeGreaterThan(0);
  expect(JSON.parse(result.raw)).toEqual(result.prediction);
  await expect(page.getByText("Schema valid")).toBeVisible();
  for (const v of Object.values(result.prediction))
    await expect(
      page
        .locator(".field strong")
        .filter({ hasText: String(v) })
        .first(),
    ).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByText("Download JSON").click();
  const file = await download;
  expect(file.suggestedFilename()).toBe("triage.json");
  const stream = await file.createReadStream();
  let data = "";
  for await (const part of stream) data += part.toString();
  expect(JSON.parse(data)).toEqual(result.prediction);
  await page.getByRole("button", { name: "Raw response" }).click();
  await expect(page.locator("pre")).toHaveText(result.raw);
  await page.getByRole("button", { name: "JSON", exact: true }).click();
  expect(JSON.parse(await page.locator("pre").innerText())).toEqual(
    result.prediction,
  );
  await page.getByRole("button", { name: "Request details" }).click();
  await expect(page.getByText(result.details.request_id)).toBeVisible();
  await page.getByRole("button", { name: "Clear" }).click();
  await expect(page.getByLabel("Ticket", { exact: true })).toHaveValue("");
  await page.goto(host + "/monitoring");
  await expect(page.getByText(result.details.request_id)).toBeAttached();
  await page.goto(host + "/registry");
  await expect(page.getByText("Matched", { exact: true })).toBeVisible();
  await page.goto(host + "/settings");
  await expect(page.getByRole("spinbutton", { name: "Threads" })).toHaveValue(
    String(
      (await (await request.get(host + "/api/v1/settings")).json()).threads,
    ),
  );
});
test("local benchmark is separate and invalid records inspectable", async ({
  page,
  request,
}) => {
  const local = await (
    await request.get(host + "/api/v1/benchmarks/local")
  ).json();
  test.skip(!local, "Requires completed CPU run");
  expect(local.sample_size).toBe(100);
  await page.goto(host + "/evaluation");
  await expect(page.getByText(/100 records · Page/)).toBeVisible();
  await page.getByLabel("Correctness").selectOption("false");
  await expect(
    page.getByText(
      new RegExp(100 - local.complete_classification + " records · Page"),
    ),
  ).toBeVisible();
  await page.locator("tbody tr[tabindex]").first().click();
  await expect(
    page.getByRole("dialog").getByText("Expected", { exact: true }),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await page.goto(host + "/quantization");
  await expect(page.getByText("Local CPU · Q4_K_M only")).toBeVisible();
  await expect(page.locator(".recharts-bar-rectangle").first()).toBeAttached();
});
