import { test, expect, vi, afterEach } from "vitest";
import {
  render,
  screen,
  fireEvent,
  cleanup,
  waitFor,
} from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider, QueryClient } from "@tanstack/react-query";
import App from "./App";
import { Plot } from "./shared";
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
function start(path: string, ready = false, success = true) {
  vi.stubGlobal("scrollTo", () => {});
  const overview = {
    health: { ready, model_id: "", message: "Verified GGUF unavailable" },
    warnings: [],
    models: [],
    datasets: {
      total: 0,
      version: [],
      category: [{ name: "Network" }],
      severity: [],
      family: [],
      split: [],
    },
    benchmarks: [],
    quantization: [],
  };
  const fetch = vi.fn(async (url: string) => {
    const triage = url.endsWith("/triage");
    if (triage) await new Promise((r) => setTimeout(r, 100));
    return {
      ok: !triage || success,
      json: async () =>
        url.endsWith("overview")
          ? overview
          : triage
            ? success
              ? {
                  prediction: {
                    category: "Network",
                    severity: "High",
                    affected_component: "Router",
                    summary: "Route down",
                  },
                }
              : { message: "Invalid output" }
            : { items: [], total: 0 },
    };
  });
  vi.stubGlobal("fetch", fetch);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return fetch;
}
test("navigation and missing artifacts", async () => {
  start("/");
  fireEvent.click(screen.getByText("Open playground"));
  expect(await screen.findByText(/Verified GGUF unavailable/)).toBeTruthy();
  expect(
    (screen.getByText("Run inference") as HTMLButtonElement).disabled,
  ).toBeTruthy();
});
for (const ok of [true, false])
  test("ticket submission and loading " + ok, async () => {
    start("/playground", true, ok);
    fireEvent.change(await screen.findByLabelText("Ticket"), {
      target: { value: "Network down" },
    });
    fireEvent.click(screen.getByText("Run inference"));
    expect(await screen.findByRole("status")).toBeTruthy();
    expect(
      await screen.findByText(ok ? "Route down" : "Invalid output"),
    ).toBeTruthy();
  });
test("dataset filtering", async () => {
  const fetch = start("/dataset");
  fireEvent.change(await screen.findByLabelText("Category"), {
    target: { value: "Network" },
  });
  await waitFor(() =>
    expect(fetch.mock.calls.some(([p]) => p.includes("category=Network"))).toBe(
      true,
    ),
  );
});
test("unmeasured chart", () => {
  render(<Plot rows={[]} keys={["loss"]} />);
  expect(screen.getByText("Not measured")).toBeTruthy();
});
