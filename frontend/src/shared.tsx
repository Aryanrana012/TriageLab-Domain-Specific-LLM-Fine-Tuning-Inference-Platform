import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, useEffect, type ReactNode } from "react";
import { X, Clipboard, Inbox, ChevronLeft, ChevronRight } from "lucide-react";
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
export type Row = Record<string, unknown>;
export type Asset = {
  kind: string;
  name: string;
  source: string;
  size: number;
  variant: string;
  sha256: string;
  intact: boolean;
  approved: boolean;
  recorded: boolean;
};
export type Stats = {
  total: number;
  duplicates: number;
  isolated: boolean | null;
} & Record<
  "category" | "severity" | "family" | "version" | "split",
  { name: string; count: number }[]
>;
export type Overview = {
  health: {
    ready: boolean;
    verified: boolean;
    runtime: boolean;
    artifact: boolean;
    model_id: string;
    message: string;
    ram_gb: number;
    cpu: string;
    backend_mb: number;
    runtime_mb: number | null;
  };
  models: Asset[];
  metrics: Row;
  datasets: Stats;
  warnings: string[];
  benchmarks: Row[];
  local: Row | null;
  quantization: Row[];
  endpoint: string;
  installed: boolean;
};
export type Page<T = Row> = { items: T[]; total: number; page: number };
export type Settings = {
  model_id: string;
  threads: number;
  context: number;
  timeout: number;
  max_tokens: number;
  logging: boolean;
  retention: number;
};
export type ResponseData = {
  prediction?: Record<string, string>;
  raw?: string;
  details?: Row;
  error?: string;
  message?: string;
};
export const base = "/api/v1/";
export async function api<T>(
  path: string,
  body?: unknown,
  method = "POST",
  signal?: AbortSignal,
): Promise<T> {
  const r = await fetch(path.startsWith("/") ? path : base + path, {
    signal,
    ...(body === undefined
      ? {}
      : {
          method,
          body: JSON.stringify(body),
          headers: { "Content-Type": "application/json" },
        }),
  });
  const data = await r.json();
  if (!r.ok)
    throw Object.assign(new Error(data.message || "Service error"), { data });
  return data;
}
export function useData<T>(path: string, interval?: number) {
  return useQuery({
    queryKey: [path],
    queryFn: ({ signal }) => api<T>(path, undefined, "GET", signal),
    refetchInterval: interval,
    retry: false,
  });
}
export function useOverview() {
  return useData<Overview>("overview", 10000);
}
export function useRefresh() {
  const client = useQueryClient();
  return () => client.invalidateQueries();
}
export const label = (k: string) =>
  k.replaceAll("_", " ").replace(/^./, (s) => s.toUpperCase());
export const show = (v: unknown): string =>
  v == null || v === ""
    ? "Not measured"
    : typeof v === "object"
      ? JSON.stringify(v)
      : typeof v === "number"
        ? v.toLocaleString("en-US", { maximumFractionDigits: 6 })
        : String(v);
export function Panel({
  title,
  children,
  action,
  className = "",
}: {
  title: string;
  children: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <section className={"panel " + className}>
      <div className="row heading">
        <h2>{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}
export function Empty({
  text = "No verified data available",
}: {
  text?: string;
}) {
  return (
    <div className="empty">
      <Inbox size={22} />
      {text}
    </div>
  );
}
export function Status({
  loading,
  error,
}: {
  loading: boolean;
  error: unknown;
}) {
  return loading ? (
    <div role="status" className="skeleton">
      Loading…
    </div>
  ) : error ? (
    <p role="alert">Unable to load data. Check the local API.</p>
  ) : null;
}
export function Facts({ data }: { data: Row }) {
  return (
    <dl>
      {Object.entries(data).map(([k, v]) => (
        <div key={k}>
          <dt>{label(k)}</dt>
          <dd>{show(v)}</dd>
        </div>
      ))}
    </dl>
  );
}
export const notify = (text: string) =>
  window.dispatchEvent(new CustomEvent("toast", { detail: text }));
export function Toast() {
  const [msg, set] = useState("");
  useEffect(() => {
    let id: number;
    const fn = (e: Event) => {
      set((e as CustomEvent).detail);
      clearTimeout(id);
      id = window.setTimeout(() => set(""), 3200);
    };
    window.addEventListener("toast", fn);
    return () => {
      clearTimeout(id);
      window.removeEventListener("toast", fn);
    };
  }, []);
  return msg ? (
    <div className="toast" role="status">
      {msg}
    </div>
  ) : null;
}
export function Copy({ value }: { value: string }) {
  return (
    <button
      onClick={() =>
        navigator.clipboard
          .writeText(value)
          .then(() => notify("Copied to clipboard"))
          .catch(() => notify("Clipboard unavailable"))
      }
    >
      <Clipboard /> Copy
    </button>
  );
}
export function Code({ value }: { value: unknown }) {
  const text =
    typeof value === "string" ? value : JSON.stringify(value, null, 2);
  return (
    <div className="code">
      <Copy value={text} />
      <pre>{text}</pre>
    </div>
  );
}
export function save(name: string, text: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([text], { type: "text/plain;charset=utf-8" }),
  );
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
export function Table({
  rows,
  cols,
  detail,
}: {
  rows: Row[];
  cols?: string[];
  detail?: (r: Row) => ReactNode;
}) {
  const [selected, set] = useState<Row>();
  const keys = cols || Object.keys(rows[0] || {});
  return rows.length ? (
    <>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {keys.map((k) => (
                <th key={k}>{label(k)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr
                key={i}
                tabIndex={detail ? 0 : undefined}
                onClick={() => detail && set(r)}
                onKeyDown={(e) => e.key === "Enter" && detail && set(r)}
              >
                {keys.map((k) => (
                  <td key={k} title={show(r[k])}>
                    {show(r[k])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {selected && detail && (
        <dialog
          ref={(n) => {
            if (n && !n.open) n.showModal();
          }}
          onClose={() => set(undefined)}
        >
          <div className="row">
            <h2>Record details</h2>
            <button aria-label="Close" onClick={() => set(undefined)}>
              <X />
            </button>
          </div>
          {detail(selected)}
        </dialog>
      )}
    </>
  ) : (
    <Empty />
  );
}
export function Pager({
  page,
  total,
  size,
  set,
}: {
  page: number;
  total: number;
  size: number;
  set: (i: number) => void;
}) {
  return (
    <div className="row foot">
      <span>
        {total} records · Page {page} of {Math.max(1, Math.ceil(total / size))}
      </span>
      <div className="flex gap-2">
        <button
          aria-label="Previous page"
          disabled={page === 1}
          onClick={() => set(page - 1)}
        >
          <ChevronLeft />
        </button>
        <button
          aria-label="Next page"
          disabled={page * size >= total}
          onClick={() => set(page + 1)}
        >
          <ChevronRight />
        </button>
      </div>
    </div>
  );
}
export const colors = ["#4f8cff", "#36c98f", "#ac92ff", "#e8b45c", "#ef6262"];
export function Plot({
  rows,
  keys,
  x = "name",
  line = false,
}: {
  rows: Row[];
  keys: string[];
  x?: string;
  line?: boolean;
}) {
  if (!rows.some((r) => keys.some((k) => typeof r[k] === "number")))
    return <Empty text="Not measured" />;
  const Chart = line ? LineChart : BarChart;
  return (
    <div className="plot">
      <ResponsiveContainer width="100%" height="100%">
        <Chart data={rows}>
          <CartesianGrid vertical={false} stroke="#303641" />
          <XAxis dataKey={x} tickLine={false} tick={{ fontSize: 10 }} />
          <YAxis width={50} tick={{ fontSize: 10 }} />
          <Tooltip
            contentStyle={{ background: "#191d24", borderColor: "#353b44" }}
            cursor={{ fill: "#ffffff08" }}
          />
          {keys.length > 1 && <Legend />}
          {keys.map((k, i) =>
            line ? (
              <Line
                connectNulls
                key={k}
                dataKey={k}
                strokeWidth={2}
                dot={rows.length < 20}
                stroke={colors[i % 5]}
              />
            ) : (
              <Bar
                key={k}
                dataKey={k}
                maxBarSize={42}
                fill={colors[i % 5]}
                radius={[4, 4, 0, 0]}
              />
            ),
          )}
        </Chart>
      </ResponsiveContainer>
    </div>
  );
}
