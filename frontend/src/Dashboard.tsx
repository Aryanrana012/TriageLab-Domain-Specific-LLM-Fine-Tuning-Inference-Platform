import { Link } from "react-router-dom";
import {
  Activity,
  ArrowUpRight,
  Box,
  Check,
  Database,
  FlaskConical,
  Layers,
  Network,
  Server,
  SlidersHorizontal,
  Workflow,
} from "lucide-react";
import { useState } from "react";
import {
  Panel,
  Plot,
  Table,
  Empty,
  Facts,
  Pager,
  useData,
  Status,
  type Overview,
  type Page,
} from "./shared";
export type Props = { d: Overview };
export function Parameters() {
  return (
    <div className="params">
      <div className="ring">
        <div>
          <b>1.75%</b>
          <small>Trainable</small>
        </div>
      </div>
      <div className="grow">
        <div className="row">
          <span>
            <i /> Frozen base
          </span>
          <b>494.03M</b>
        </div>
        <div className="row">
          <span>
            <i /> LoRA adapter
          </span>
          <b>8.80M</b>
        </div>
      </div>
    </div>
  );
}
function Health({ d }: { d: Overview }) {
  const h = d.health;
  return (
    <Panel
      title="Runtime health"
      action={
        <Link to="/monitoring">
          View details <ArrowUpRight />
        </Link>
      }
    >
      {[
        ["FastAPI backend", true, "Online"],
        [
          "llama.cpp server",
          h.runtime,
          h.runtime ? "Online" : d.installed ? "Stopped" : "Not installed",
        ],
        [
          "Model integrity",
          h.verified,
          h.verified ? "Verified" : h.artifact ? "Unverified" : "Missing GGUF",
        ],
      ].map(([name, ok, value]) => (
        <div className="row service" key={String(name)}>
          <span>{name}</span>
          <span className={ok ? "ok" : "warn"}>
            <i />
            {value}
          </span>
        </div>
      ))}
      <div className="hardware">
        <Server />
        {h.cpu} · {h.ram_gb} GB RAM
      </div>
    </Panel>
  );
}
const steps = [
  "Model setup",
  "Dataset",
  "Baseline",
  "Fine-tuning",
  "Evaluation",
  "Quantization",
  "Deployment",
];
const cards = [
  {
    icon: Network,
    title: "Base parameters",
    value: "494.03M",
    sub: "Qwen2.5-0.5B",
  },
  {
    icon: SlidersHorizontal,
    title: "Trainable parameters",
    value: "8.80M",
    sub: "LoRA · Rank 16",
  },
  {
    icon: Database,
    title: "Training records",
    value: "721",
    sub: "Synthetic · v0.3",
  },
  {
    icon: FlaskConical,
    title: "Held-out records",
    value: "100",
    sub: "Expanded test · v1.0",
  },
];
export function Dashboard({ d }: Props) {
  const recent = useData<Page>("requests?size=10", 10000);
  return (
    <>
      <div className="cards">
        {cards.map(({ title, value, sub, icon: Icon }) => (
          <section key={title} className="panel stat">
            <div className="row">
              <span>{title}</span>
              <Icon />
            </div>
            <b>{value}</b>
            <small>{sub}</small>
          </section>
        ))}
      </div>
      <Panel
        title="Model lifecycle"
        action={
          <span className="muted">
            Chapter {d.health.ready ? "7 of 7" : "7 of 7"} ·{" "}
            {d.health.ready ? "Online" : "Deployment in progress"}
          </span>
        }
      >
        <div className="steps">
          {steps.map((s, i) => (
            <div
              className={i === 6 && !d.health.ready ? "pending" : ""}
              key={s}
            >
              <span>
                {i === 6 && !d.health.ready ? <Workflow /> : <Check />}
              </span>
              {s}
            </div>
          ))}
        </div>
        <div className="note">
          <Box /> Qwen2.5-0.5B-Instruct <em>·</em> LoRA SFT <em>·</em> GGUF{" "}
          <em>·</em> Q4_K_M preferred <span className="grow" />{" "}
          <Link to="/registry">
            Model registry <ArrowUpRight />
          </Link>
        </div>
      </Panel>
      <div className="grid2">
        <Panel
          title="Parameter distribution"
          action={<span className="tag">LoRA</span>}
        >
          <Parameters />
        </Panel>
        <Health d={d} />
      </div>
      <p className="caption">
        {d.models.some((a) => a.source === "chapter6_backup.zip" && a.intact)
          ? "Historical measurements come from the original Kaggle archives. The local CPU run uses the same frozen held-out tickets."
          : "Project figures and training stages are reported in the project brief. Verification requires the original artifacts."}
      </p>
      {d.local && (
        <Panel
          title="Local Q4_K_M · held-out regression"
          action={
            <Link to="/evaluation">
              Inspect predictions <ArrowUpRight />
            </Link>
          }
        >
          <div className="metrics">
            <Facts
              data={{
                tickets: d.local.sample_size,
                schema_validity_pct: d.local.schema_validity,
                category_accuracy_pct: d.local.category_accuracy,
                severity_accuracy_pct: d.local.severity_accuracy,
                p50_ms: d.local.p50_ms,
                p95_ms: d.local.p95_ms,
              }}
            />
          </div>
        </Panel>
      )}
      <Panel
        title="Recent inference"
        action={
          <Link to="/monitoring">
            Monitoring <ArrowUpRight />
          </Link>
        }
      >
        <Status loading={recent.isLoading} error={recent.error} />
        {recent.data?.items.length ? (
          <Table
            rows={recent.data.items}
            cols={["timestamp", "status", "latency_ms", "output_tokens"]}
          />
        ) : (
          <Empty text="No local inference requests yet" />
        )}
      </Panel>
      <div className="grid2">
        {[
          [
            "Categories · all dataset versions",
            d.datasets.category,
            ["count"],
            "name",
          ],
          [
            "Kaggle held-out quality (%)",
            d.benchmarks.filter((r) => r.split === "held-out"),
            ["category_macro_f1", "severity_macro_f1"],
            "model",
          ],
          ["Compression (%)", d.quantization, ["compression_pct"], "model"],
          [
            "Request latency (ms)",
            recent.data?.items.slice().reverse() || [],
            ["latency_ms"],
            "timestamp",
          ],
        ].map(([t, r, k, x]) => (
          <Panel title={String(t)} key={String(t)}>
            <Plot
              rows={r as Record<string, unknown>[]}
              keys={k as string[]}
              x={String(x)}
              line={x === "timestamp"}
            />
          </Panel>
        ))}
      </div>
    </>
  );
}
export function Monitoring({ d }: Props) {
  const [page, set] = useState(1),
    recent = useData<Page>("requests?size=50&page=" + page, 5000);
  const rows = (recent.data?.items || [])
    .slice()
    .reverse()
    .map((r) => ({
      ...r,
      time: new Date(String(r.timestamp)).toLocaleTimeString(),
    }));
  const volume: Record<string, number> = {};
  for (const row of recent.data?.items || []) {
    const minute = String(row.timestamp).slice(0, 16);
    volume[minute] = (volume[minute] || 0) + 1;
  }
  return (
    <>
      <div className="grid2">
        <Health d={d} />
        <Panel title="Live resources">
          <Facts
            data={{
              model: d.health.model_id || "Unavailable",
              backend_MiB: d.health.backend_mb,
              runtime_MiB: d.health.runtime_mb,
              observations: "Request start · RSS",
            }}
          />
        </Panel>
      </div>
      <Panel title="Retained requests">
        <p>
          Includes benchmark calls, playground requests and service failures.
          Latency covers the API handler. The Evaluation page isolates the timed
          CPU run.
        </p>
        <div className="metrics">
          <Facts data={d.metrics} />
        </div>
      </Panel>
      <div className="grid2">
        <Panel title="Requests per minute · UTC">
          <Plot
            rows={Object.entries(volume).map(([name, count]) => ({
              name,
              count,
            }))}
            keys={["count"]}
          />
        </Panel>
        <Panel title="Request latency (ms)">
          <Plot rows={rows} x="time" keys={["latency_ms"]} line />
        </Panel>
        <Panel title="Outcomes · retained">
          <Plot rows={[d.metrics]} keys={["successful", "failed"]} />
        </Panel>
        <Panel title="Process memory (MiB)">
          <Plot rows={rows} x="time" keys={["runtime_mb", "backend_mb"]} line />
        </Panel>
      </div>
      <Panel title="Requests · charts follow this page">
        <Status loading={recent.isLoading} error={recent.error} />
        <Table
          rows={recent.data?.items || []}
          detail={(r) => <Facts data={r} />}
        />
        <Pager
          page={page}
          size={50}
          total={recent.data?.total || 0}
          set={set}
        />
      </Panel>
    </>
  );
}
