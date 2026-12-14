import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Parameters, type Props } from "./Dashboard";
import {
  Panel,
  Table,
  Facts,
  useData,
  api,
  Status,
  Pager,
  label,
  save,
  Code,
  Plot,
  Empty,
  notify,
  type Stats,
  type Page,
  type Row,
} from "./shared";
const fields = ["version", "split", "category", "severity", "family"] as const;
const cols = [
  "id",
  "version",
  "split",
  "family",
  "category",
  "severity",
  "affected_component",
  "ticket",
];
async function all(path: string) {
  const rows: Row[] = [];
  for (let page = 1; ; page++) {
    const r = await api<Page>(path + "&size=200&page=" + page);
    rows.push(...r.items);
    if (rows.length >= r.total || !r.items.length) return rows;
  }
}
function csv(v: unknown) {
  const s = String(v ?? "");
  return '"' + (/^[\s=+@-]/.test(s) ? "'" : "") + s.replaceAll('"', '""') + '"';
}
export function Dataset({ d }: Props) {
  const [page, set] = useState(1),
    [filter, update] = useState<Record<string, string>>({});
  function change(k: string, v: string) {
    update({ ...filter, [k]: v });
    set(1);
  }
  const path = "datasets/records?" + new URLSearchParams(filter);
  const records = useData<Page>(path + "&size=15&page=" + page),
    stats = useData<Stats>(
      "datasets?version=" + encodeURIComponent(filter.version || ""),
    ),
    ds = filter.version && stats.data ? stats.data : d.datasets;
  const exportData = useMutation({
    mutationFn: async (format: string) => {
      const rows = await all(path);
      save(
        "tickets." + format,
        format === "json"
          ? JSON.stringify(rows, null, 2)
          : [
              cols.join(","),
              ...rows.map((r) => cols.map((k) => csv(r[k])).join(",")),
            ].join("\r\n"),
      );
    },
    onError: () => notify("Export failed"),
  });
  return (
    <>
      <Panel
        title="Frozen datasets"
        action={<span className="tag">Read only</span>}
      >
        <p>
          Project v0.3 · 721 train / 30 validation / 33 test. Expanded v1.0 ·
          100 held out, including all 33 original test tickets. Counts combine
          versions unless filtered. Synthetic data may underrepresent production
          incidents. Independent human validation is pending.
        </p>
        {ds.total ? (
          <Facts
            data={{
              imported: ds.total,
              versions: ds.version
                .map((v) => v.name + " (" + v.count + ")")
                .join(", "),
              splits: ds.split
                .map((v) => v.name + " (" + v.count + ")")
                .join(", "),
              duplicate_tickets: ds.duplicates,
              family_isolation: ds.isolated,
            }}
          />
        ) : (
          <Empty text="Frozen datasets unavailable" />
        )}
        {d.models
          .filter((a) => a.kind === "dataset")
          .map((a) => (
            <details key={a.sha256}>
              <summary>{a.name}</summary>
              <code>{a.sha256}</code>
            </details>
          ))}
      </Panel>
      {ds.total > 0 && (
        <div className="grid3">
          {(["category", "severity", "family"] as const).map((k) => (
            <Panel title={label(k)} key={k}>
              <Plot rows={ds[k]} keys={["count"]} />
            </Panel>
          ))}
        </div>
      )}
      <Panel
        title="Tickets"
        action={
          <div className="flex gap-2">
            {["json", "csv"].map((f) => (
              <button
                disabled={exportData.isPending || !records.data?.total}
                key={f}
                onClick={() => exportData.mutate(f)}
              >
                Export {f.toUpperCase()}
              </button>
            ))}
          </div>
        }
      >
        <div className="filters">
          <input
            aria-label="Search tickets"
            placeholder="Search tickets or ID"
            value={filter.q || ""}
            onChange={(e) => change("q", e.target.value)}
          />
          {fields.map((k) => (
            <select
              aria-label={label(k)}
              key={k}
              value={filter[k] || ""}
              onChange={(e) => change(k, e.target.value)}
            >
              <option value="">{label(k)} · All</option>
              {d.datasets[k].map((v) => (
                <option key={v.name}>{v.name}</option>
              ))}
            </select>
          ))}
        </div>
        <Status loading={records.isLoading} error={records.error} />
        <Table
          cols={cols}
          rows={records.data?.items || []}
          detail={(r) => (
            <>
              <p>{String(r.ticket)}</p>
              <h2>Expected output</h2>
              <Code value={r.expected} />
              <h2>Source record</h2>
              <Code value={r.metadata} />
            </>
          )}
        />
        <Pager
          page={page}
          total={records.data?.total || 0}
          size={15}
          set={set}
        />
      </Panel>
    </>
  );
}
export function Training({ d }: Props) {
  const reports = useData<{ name: string; data: Row | Row[] }[]>("training");
  const history = (reports.data || []).flatMap((r) =>
    Array.isArray(r.data)
      ? r.data
      : ((r.data.log_history || r.data.history || []) as Row[]),
  );
  const config = Object.assign(
    {} as Row,
    ...(reports.data || []).map((r) => (Array.isArray(r.data) ? {} : r.data)),
  ) as Row;
  const actual = [
    "training_runtime_seconds",
    "planned_optimizer_steps",
    "actual_optimizer_steps",
    "planned_batch_size",
    "planned_effective_batch_size",
    "actual_effective_batch_size",
    "actual_batch_size",
    "gradient_accumulation_steps",
    "learning_rate",
    "r",
    "lora_alpha",
    "lora_dropout",
    "target_modules",
    "max_seq_length",
    "best_checkpoint",
    "best_epoch",
    "overall_training_loss",
    "adapter_sha256",
    "best_validation_loss",
  ];
  return (
    <>
      <div className="grid2">
        <Panel title="Training configuration">
          <Facts
            data={{
              base: "Qwen2.5-0.5B-Instruct",
              method: "LoRA SFT · Tesla T4",
              epochs: 3,
              learning_rate: 0.0002,
              rank: 16,
              alpha: 32,
              dropout: 0.05,
              max_sequence: 512,
              planned_batch_size: config.planned_batch_size,
              base_parameters: 494032768,
              adapter_parameters: 8798208,
            }}
          />
        </Panel>
        <Panel title="Parameter allocation">
          <Parameters />
          <Facts
            data={{
              local_adapter_sha256: d.models.find((a) => a.kind === "adapter")
                ?.sha256,
            }}
          />
        </Panel>
      </div>
      <Panel title="Recorded configuration and execution">
        <Status loading={reports.isLoading} error={reports.error} />
        <Facts data={Object.fromEntries(actual.map((k) => [k, config[k]]))} />
        {reports.data?.map((r) => (
          <details key={r.name}>
            <summary>{r.name}</summary>
            <Code value={r.data} />
          </details>
        ))}
      </Panel>
      <div className="grid2">
        {["loss", "eval_loss", "learning_rate", "epoch"].map((k) => (
          <Panel key={k} title={k === "epoch" ? "Loss by epoch" : label(k)}>
            <Plot
              line
              rows={history.filter((r) =>
                k === "epoch"
                  ? r.loss != null || r.eval_loss != null
                  : r[k] != null,
              )}
              x={k === "epoch" || history[0]?.step == null ? "epoch" : "step"}
              keys={k === "epoch" ? ["loss", "eval_loss"] : [k]}
            />
          </Panel>
        ))}
      </div>
    </>
  );
}
const quality = [
  "category_accuracy",
  "category_macro_f1",
  "severity_accuracy",
  "severity_macro_f1",
  "component_exact_match",
  "json_validity",
  "schema_validity",
  "critical_recall",
  "complete_classification",
  "structured_accuracy",
  "summary_factuality",
];
const speed = ["p50_ms", "p95_ms", "tokens_per_second", "peak_memory_mib"];
function Comparison({ rows, metrics }: { rows: Row[]; metrics: string[] }) {
  return rows.length ? (
    <Table
      rows={metrics.map((k) =>
        Object.fromEntries([
          [
            "metric",
            k === "component_exact_match"
              ? "Component match (normalized)"
              : label(k),
          ],
          ...rows.map((r, i) => [i + 1 + " · " + r.model, r[k]]),
        ]),
      )}
    />
  ) : (
    <Empty text="No historical report available" />
  );
}
function Matrix({ rows, k }: { rows: Row[]; k: string }) {
  const value = (r: Row, f: string) =>
    f === "predicted" && !r.valid ? "Invalid" : String((r[f] as Row)[k]);
  const names = Array.from(
    new Set(rows.flatMap((r) => [value(r, "expected"), value(r, "predicted")])),
  );
  return (
    <Panel title={label(k) + " · expected × predicted"}>
      <Table
        rows={names.map((n) => ({
          expected: n,
          ...Object.fromEntries(
            names.map((m) => [
              m,
              rows.filter(
                (r) =>
                  value(r, "expected") === n && value(r, "predicted") === m,
              ).length,
            ]),
          ),
        }))}
      />
    </Panel>
  );
}
export function Evaluation({ d }: Props) {
  const [split, choose] = useState("held-out"),
    [correct, filter] = useState(""),
    [model, pick] = useState(String(d.local?.model || "LoRA")),
    [page, set] = useState(1);
  const path =
    "benchmarks/predictions?" +
    new URLSearchParams({
      split,
      model,
      source: model === d.local?.model ? "local" : "historical",
      ...(correct ? { correct } : {}),
    });
  const query = useData<Page>(path + "&size=200");
  const full = useMutation({ mutationFn: all });
  const rows =
    full.variables === path && full.data ? full.data : query.data?.items || [];
  const reports = d.benchmarks.filter((r) => !split || r.split === split);
  const models = Array.from(
    new Set(
      [...reports, ...(d.local && split !== "validation" ? [d.local] : [])].map(
        (r) => String(r.model),
      ),
    ),
  );
  return (
    <>
      <div className="filters">
        <select
          aria-label="Evaluation split"
          value={split}
          onChange={(e) => {
            choose(e.target.value);
            pick("LoRA");
            set(1);
          }}
        >
          {Array.from(
            new Set([
              "validation",
              "held-out",
              ...d.benchmarks.map((r) => String(r.split || "")).filter(Boolean),
            ]),
          ).map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
      </div>
      {d.local && split === "held-out" && (
        <Panel title="Local CPU · Q4_K_M held-out regression">
          <p>
            Quality in percent. Latency includes HTTP and validation. Throughput
            is mean generation speed in tokens/s. Memory is sampled RSS in MiB.
          </p>
          <div className="metrics">
            <Facts
              data={Object.fromEntries(
                [
                  "sample_size",
                  ...quality,
                  ...speed,
                  "underestimated",
                  "backend_peak_mib",
                  "end_to_end_tps",
                  "outcomes",
                ].map((k) => [k, d.local?.[k]]),
              )}
            />
          </div>
          <details>
            <summary>Measured configuration</summary>
            <Code value={d.local} />
          </details>
        </Panel>
      )}
      <Panel title="Kaggle GPU comparison · quality in %">
        <Comparison
          rows={reports}
          metrics={[
            "split",
            "sample_size",
            "hardware",
            "runtime",
            ...quality,
            ...speed,
            "review_method",
            "underestimated",
          ]}
        />
        <p>
          Complete classification covers category, severity and normalized
          component. Four-field accuracy includes summary text and is shown
          separately when measured. Compare latency only within a hardware and
          runtime configuration. Summary review is pending for the original run.
        </p>
      </Panel>
      <Panel title="Category and severity quality (%)">
        <Plot
          rows={[
            ...reports,
            ...(d.local && split === "held-out" ? [d.local] : []),
          ].map((r) => ({
            ...r,
            model: r.model + " · " + r.split,
          }))}
          x="model"
          keys={quality.slice(0, 4)}
        />
      </Panel>
      <Panel title="Prediction inspection">
        <div className="filters">
          <select
            aria-label="Model"
            value={model}
            onChange={(e) => {
              pick(e.target.value);
              set(1);
            }}
          >
            {models.map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
          <select
            aria-label="Correctness"
            value={correct}
            onChange={(e) => {
              filter(e.target.value);
              set(1);
            }}
          >
            <option value="">All predictions</option>
            <option value="true">Correct</option>
            <option value="false">Incorrect</option>
          </select>
        </div>
        <Status
          loading={query.isLoading || full.isPending}
          error={query.error || full.error}
        />
        {(query.data?.total || 0) > rows.length && (
          <button onClick={() => full.mutate(path)}>
            Load all {query.data?.total} for analysis
          </button>
        )}
        <p>
          Correct means category, severity and normalized component all match.
          Invalid outputs fail all three. Summaries require separate review.
          Matrices reflect the current filters. {rows.length} rows ·{" "}
          {rows.filter((r) => r.underestimated).length} observed underestimates.
        </p>
        <Table
          rows={rows.slice((page - 1) * 15, page * 15)}
          cols={[
            "model",
            "id",
            "split",
            "ticket",
            "correct",
            "errors",
            "underestimated",
          ]}
          detail={(r) => (
            <>
              <p>{String(r.ticket)}</p>
              <h2>Expected</h2>
              <Code value={r.expected} />
              <h2>Predicted</h2>
              <Code value={r.predicted ?? r.raw ?? r.status} />
              <Facts
                data={{
                  status: r.status,
                  json_valid: r.json_valid,
                  schema_valid: r.valid,
                  errors: r.errors,
                }}
              />
              <Code value={r.details || {}} />
            </>
          )}
        />
        <Pager page={page} size={15} set={set} total={rows.length} />
      </Panel>
      <div className="grid2">
        <Matrix rows={rows} k="category" />
        <Matrix rows={rows} k="severity" />
      </div>
      <Panel title="Field errors">
        <Plot
          rows={
            rows.length
              ? ["category", "severity", "affected_component"]
                  .filter((k) =>
                    rows.some(
                      (r) =>
                        r.scope === "Full record" ||
                        Object.hasOwn((r.predicted || {}) as Row, k),
                    ),
                  )
                  .map((name) => ({
                    name,
                    count: rows.filter((r) =>
                      (r.errors as string[]).includes(name),
                    ).length,
                  }))
              : []
          }
          keys={["count"]}
        />
      </Panel>
    </>
  );
}
export function Quantization({ d }: Props) {
  const rows = d.quantization;
  return (
    <>
      {d.local && (
        <Panel title="Local CPU · Q4_K_M only">
          <p>
            Only Q4_K_M was available locally. No speed or quality comparison
            with other local GGUF variants is possible.
          </p>
          <div className="metrics">
            <Facts
              data={{
                sample_size: d.local.sample_size,
                category_macro_f1_pct: d.local.category_macro_f1,
                severity_macro_f1_pct: d.local.severity_macro_f1,
                schema_validity_pct: d.local.schema_validity,
                p50_ms: d.local.p50_ms,
                p95_ms: d.local.p95_ms,
                tokens_per_second: d.local.tokens_per_second,
                peak_RSS_MiB: d.local.peak_memory_mib,
              }}
            />
          </div>
        </Panel>
      )}
      <Panel title="Local GGUF availability">
        <Facts
          data={Object.fromEntries(
            ["FP16", "Q8_0", "Q4_K_M"].map((k) => {
              const f = d.models.find(
                (a) =>
                  a.kind === "model" &&
                  a.intact &&
                  (a.variant === k || (k === "FP16" && a.variant === "F16")),
              );
              return [
                k,
                f
                  ? (f.size / 1048576).toFixed(2) +
                    " MiB" +
                    (f.sha256 === d.health.model_id ? " · selected" : "")
                  : "Unavailable",
              ];
            }),
          )}
        />
        <p>
          Q4_K_M is the project preference for a limited memory budget. File
          size excludes runtime buffers and the context cache. Measured
          trade-offs require matching reports.
        </p>
      </Panel>
      <Panel title="Kaggle CPU · single-ticket smoke tests">
        <p>
          Each archived variant was tested on one ticket. Single-request timings
          cannot establish P50, P95 or held-out quality. File size is in MiB.
        </p>
        <Comparison
          rows={rows}
          metrics={[
            "hardware",
            "runtime",
            "file_size_mib",
            "compression_pct",
            "smoke_latency_ms",
            "smoke_tokens_per_second",
            "smoke_schema_valid",
            "compatible",

            "sha256",
          ]}
        />
      </Panel>
      <div className="grid2">
        {[
          "file_size_mib",
          "compression_pct",
          "smoke_latency_ms",
          "smoke_tokens_per_second",
        ].map((k) => (
          <Panel
            key={k}
            title={k === "compression_pct" ? "Storage reduction (%)" : label(k)}
          >
            <Plot rows={rows} x="model" keys={[k]} />
          </Panel>
        ))}
      </div>
    </>
  );
}
