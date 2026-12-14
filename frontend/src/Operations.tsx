import { useState } from "react";
import { Link } from "react-router-dom";
import { Download, Play, ShieldCheck, ExternalLink } from "lucide-react";
import { useMutation } from "@tanstack/react-query";
import {
  api,
  useData,
  useRefresh,
  notify,
  save,
  Panel,
  Facts,
  Table,
  Code,
  Status,
  Empty,
  Copy,
  label,
  type Settings,
  type ResponseData,
  type Row,
} from "./shared";
import type { Props } from "./Dashboard";
const samples = [
  [
    "Payment",
    "The Payment Gateway times out during checkout. Customers cannot complete purchases and no workaround is available.",
  ],
  [
    "Authentication",
    "Users cannot sign in through SSO, but password login still works.",
  ],
  ["Interface", "The dashboard title overlaps the logo on phones."],
];
function ModelSelect({ d }: Props) {
  const s = useData<Settings>("settings"),
    refresh = useRefresh();
  const change = useMutation({
    mutationFn: (id: string) =>
      api("settings", { ...s.data, model_id: id }, "PUT"),
    onSuccess: () => {
      refresh();
      notify("Runtime configuration saved");
    },
    onError: () => notify("Cannot switch model"),
  });
  const files = d.models.filter(
    (a) =>
      a.kind === "model" &&
      a.approved &&
      a.intact &&
      d.installed &&
      ["prompt", "template"].every((k) =>
        d.models.some((f) => f.kind === k && f.approved && f.intact),
      ),
  );
  return (
    <select
      aria-label="Selected model"
      value={d.health.model_id}
      disabled={!files.length || !s.data || change.isPending}
      onChange={(e) => change.mutate(e.target.value)}
    >
      {!files.some((a) => a.sha256 === d.health.model_id) && (
        <option value="">No eligible model</option>
      )}
      {files.map((a) => (
        <option key={a.sha256} value={a.sha256}>
          {a.variant || a.name} · {a.sha256.slice(0, 8)}
        </option>
      ))}
    </select>
  );
}
export function Playground({ d }: Props) {
  const [ticket, set] = useState(""),
    [tab, select] = useState("Structured");
  const refresh = useRefresh();
  const run = useMutation({
    mutationFn: () =>
      api<ResponseData>(
        "triage",
        { ticket },
        "POST",
        AbortSignal.timeout(310000),
      ),
    onSettled: () => refresh(),
  });
  const result =
      run.data || (run.error as { data?: ResponseData } | null)?.data,
    p = result?.prediction;
  const json = JSON.stringify(p, null, 2);
  function edit(value: string) {
    set(value);
    run.reset();
    select("Structured");
  }
  return (
    <>
      {!d.health.ready && (
        <div className="notice">
          {d.health.message} · <Link to="/registry">Check model registry</Link>
        </div>
      )}
      <div className="grid2">
        <Panel title="Support ticket" action={<ModelSelect d={d} />}>
          <div className="row">
            <select
              aria-label="Example ticket"
              disabled={run.isPending}
              value=""
              onChange={(e) => edit(e.target.value)}
            >
              <option value="" disabled>
                Load example
              </option>
              {samples.map(([k, v]) => (
                <option key={k} value={v}>
                  {k}
                </option>
              ))}
            </select>
            <button
              disabled={!ticket || run.isPending}
              onClick={() => edit("")}
            >
              Clear
            </button>
          </div>
          <textarea
            aria-label="Ticket"
            placeholder="Describe what happened, who is affected and any workaround…"
            value={ticket}
            onChange={(e) => edit(e.target.value)}
            disabled={run.isPending}
          />
          <div className="row">
            <code className={ticket.length > 4000 ? "Critical" : ""}>
              {ticket.length} / 4000
            </code>
            <button
              className="primary"
              disabled={
                !d.health.ready ||
                !ticket.trim() ||
                ticket.length > 4000 ||
                run.isPending
              }
              onClick={() => {
                select("Structured");
                run.mutate();
              }}
            >
              <Play />
              {run.isPending ? "Running…" : "Run inference"}
            </button>
          </div>
        </Panel>
        <Panel
          title="Model output"
          action={p ? <span className="ok">Schema valid</span> : null}
        >
          <div className="tabs">
            {["Structured", "Raw response", "JSON", "Request details"].map(
              (t) => (
                <button
                  key={t}
                  aria-pressed={tab === t}
                  onClick={() => select(t)}
                >
                  {t}
                </button>
              ),
            )}
          </div>
          {run.isPending ? (
            <div role="status" className="skeleton">
              Processing locally…
            </div>
          ) : (
            <>
              {run.error && (
                <p role="alert">{result?.message || run.error.message}</p>
              )}
              {tab === "Structured" && p ? (
                <div>
                  {Object.entries(p).map(([k, v]) => (
                    <div key={k} className="field">
                      <small>{label(k)}</small>
                      <strong className={k === "severity" ? v : ""}>{v}</strong>
                    </div>
                  ))}
                  <div className="flex gap-2">
                    <Copy value={json} />
                    <button onClick={() => save("triage.json", json)}>
                      <Download /> Download JSON
                    </button>
                  </div>
                </div>
              ) : tab === "Raw response" && result?.raw != null ? (
                <Code value={result.raw} />
              ) : tab === "JSON" && p ? (
                <Code value={p} />
              ) : tab === "Request details" && result?.details ? (
                <Facts data={result.details} />
              ) : (
                <Empty
                  text={
                    run.error
                      ? "No validated record"
                      : "Run inference to inspect a result"
                  }
                />
              )}
            </>
          )}
        </Panel>
      </div>
      <p>
        Tickets and raw responses are excluded from request history. Review
        generated summaries against the source ticket.
      </p>
    </>
  );
}
export function Registry({ d }: Props) {
  const refresh = useRefresh(),
    verify = useMutation({
      mutationFn: () => api("verify", {}),
      onSuccess: () => {
        refresh();
        notify("Manifest checked. Inspect integrity below.");
      },
      onError: () => notify("Verification failed"),
    });
  return (
    <>
      <Panel
        title="Deployment"
        action={
          <button disabled={verify.isPending} onClick={() => verify.mutate()}>
            <ShieldCheck />
            {verify.isPending ? "Checking…" : "Verify integrity & reload"}
          </button>
        }
      >
        <ModelSelect d={d} />
        <Facts
          data={{
            base_model: "Qwen/Qwen2.5-0.5B-Instruct",
            method: "LoRA SFT · Kaggle T4",
            dataset: "0.3 · held-out 1.0",
            adapter: d.models.find((a) => a.kind === "adapter" && a.intact)
              ?.sha256,
            template: d.models.find((a) => a.kind === "template" && a.approved)
              ?.sha256,
            system_prompt: d.models.find(
              (a) => a.kind === "prompt" && a.approved,
            )?.sha256,
            base_license: "Apache-2.0 · adapter license unverified",
            model_version: d.health.model_id || "Unavailable",
            runtime: d.health.message,
          }}
        />
      </Panel>
      <Panel title="Recorded model fingerprints">
        <Table
          rows={d.quantization
            .filter((r) => r.sha256)
            .map((r) => ({
              ...r,
              local_file: d.models.some(
                (a) => a.kind === "model" && a.sha256 === r.sha256 && a.intact,
              )
                ? "Matched"
                : "Unavailable",
            }))}
          cols={["model", "filename", "file_size_mib", "local_file", "sha256"]}
          detail={(r) => <Facts data={r} />}
        />
      </Panel>
      <Panel title="GGUF models">
        <Table
          rows={d.models
            .filter((a) => a.kind === "model")
            .map((a) => ({
              ...a,
              path: a.kind + "/" + a.sha256,
              deployed: d.health.ready && a.sha256 === d.health.model_id,
            }))}
          cols={[
            "name",
            "variant",
            "size",
            "intact",
            "approved",
            "deployed",
            "sha256",
          ]}
          detail={(r) => <Facts data={r} />}
        />
      </Panel>
      <Panel title="Artifact manifest">
        {d.models.length ? (
          <Code value={d.models} />
        ) : (
          <Empty text="No artifacts imported" />
        )}
        <p>
          Inspect the private archives with scripts/import.ps1. Compare the
          model, prompt and template hashes with trusted training records before
          approval. Verification reloads the runtime.
        </p>
      </Panel>
    </>
  );
}
const limits = {
  threads: [1, 8],
  context: [512, 4096],
  max_tokens: [32, 384],
  timeout: [5, 300],
  retention: [1, 10000],
};
export function Configuration({ d }: Props) {
  const s = useData<Settings>("settings"),
    refresh = useRefresh();
  const update = useMutation({
    mutationFn: (data: Settings) => api("settings", data, "PUT"),
    onSuccess: () => {
      refresh();
      notify("Settings saved");
    },
    onError: () => notify("Check runtime settings"),
  });
  return (
    <div className="grid2">
      <Panel title="Runtime settings">
        <Status loading={s.isLoading} error={s.error} />
        {s.data && (
          <form
            key={JSON.stringify(s.data)}
            onSubmit={(e) => {
              e.preventDefault();
              const fields = new FormData(e.currentTarget);
              update.mutate({
                ...s.data!,
                ...Object.fromEntries(
                  Object.keys(limits).map((k) => [k, Number(fields.get(k))]),
                ),
                logging: fields.has("logging"),
              });
            }}
          >
            {Object.entries(limits).map(([k, [min, max]]) => (
              <label key={k}>
                {label(k)}{" "}
                {k === "timeout"
                  ? "(s)"
                  : k === "retention"
                    ? "(requests)"
                    : ""}
                <input
                  name={k}
                  type="number"
                  min={min}
                  max={max}
                  required
                  defaultValue={Number(s.data![k as keyof Settings])}
                />
              </label>
            ))}
            <label>
              Store request metadata
              <input
                type="checkbox"
                name="logging"
                defaultChecked={s.data.logging}
              />
            </label>
            <p>
              The original Kaggle CPU smoke tests used four threads. This laptop
              defaults to two physical cores. Saving restarts the runtime. Lower
              retention permanently removes older metadata. Changing decoding or
              context can invalidate historical comparisons.
            </p>
            <button disabled={update.isPending} className="primary">
              Save settings
            </button>
          </form>
        )}
      </Panel>
      <Panel title="Deployment configuration">
        <ModelSelect d={d} />
        <Facts
          data={{
            endpoint: d.endpoint,
            runtime_installed: d.installed,
            artifacts: d.models.length,
            status: d.health.message,
            seed: 42,
            temperature: 0,
            repeat_penalty: 1,
            parallel_requests: 1,
            cpu: d.health.cpu,
            verified_files: d.models.filter((a) => a.intact).length,
          }}
        />
      </Panel>
    </div>
  );
}
type Spec = {
  paths: Record<string, Record<string, { summary: string }>>;
  components: { schemas: Row };
};
export function Docs() {
  const spec = useData<Spec>("/openapi.json"),
    [path, set] = useState("/health");
  const test = useMutation({ mutationFn: () => api<unknown>(path) });
  const url = location.origin + "/api/v1/triage";
  return (
    <>
      <Panel
        title="Endpoint explorer"
        action={
          <a href="/docs" target="_blank" rel="noreferrer">
            Swagger UI <ExternalLink />
          </a>
        }
      >
        <Status loading={spec.isLoading} error={spec.error} />
        <div className="row">
          <select
            aria-label="GET endpoint"
            value={path}
            onChange={(e) => {
              set(e.target.value);
              test.reset();
            }}
          >
            {Object.entries(spec.data?.paths || {})
              .filter(([p, m]) => m.get && !p.includes("{"))
              .map(([p]) => (
                <option key={p} value={p}>
                  GET {p}
                </option>
              ))}
          </select>
          <button
            className="primary"
            disabled={test.isPending}
            onClick={() => test.mutate()}
          >
            Send GET
          </button>
        </div>
        <Status loading={test.isPending} error={test.error} />
        {test.isSuccess && <Code value={test.data} />}
        {Object.entries(spec.data?.paths || {}).map(([path, methods]) =>
          Object.entries(methods).map(([m, v]) => (
            <details key={path + m}>
              <summary>
                <code>
                  {m.toUpperCase()} {path}
                </code>{" "}
                · {v.summary}
              </summary>
              <Code value={v} />
            </details>
          )),
        )}
        <details>
          <summary>Request and response schemas</summary>
          <Code value={spec.data?.components.schemas || {}} />
        </details>
      </Panel>
      <Panel title="Illustrative examples">
        <Code
          value={
            "curl -X POST " +
            url +
            " -H 'Content-Type: application/json' -d '" +
            JSON.stringify({ ticket: samples[0][1] }) +
            "'"
          }
        />
        <Code
          value={
            'import httpx\nprint(httpx.post("' +
            url +
            '", json={"ticket": "' +
            samples[0][1] +
            '"}, timeout=100).json())'
          }
        />
        <Code
          value={{
            error: "unavailable",
            message: "Verified GGUF unavailable",
            request_id: "<id>",
            details: null,
            raw: null,
          }}
        />
        <p>
          422 invalid input or budget · 429 busy · 502 invalid output or
          protocol · 503 unavailable · 504 timeout
        </p>
      </Panel>
    </>
  );
}
