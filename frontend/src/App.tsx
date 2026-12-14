import { useState, useEffect } from "react";
import {
  Link,
  NavLink,
  Routes,
  Route,
  useLocation,
  Navigate,
} from "react-router-dom";
import {
  Activity,
  Boxes,
  ChartNoAxesCombined,
  ChevronRight,
  Database,
  Layers,
  LayoutDashboard,
  PanelLeft,
  ScanLine,
  Settings2,
  SquareCode,
  SquareTerminal,
  Server,
  Network,
  Play,
  Box,
} from "lucide-react";
import { useOverview, Status, Toast } from "./shared";
import { Dashboard, Monitoring } from "./Dashboard";
import { Playground, Registry, Configuration, Docs } from "./Operations";
import { Dataset, Training, Evaluation, Quantization } from "./Research";
const routes = [
  {
    path: "/",
    name: "Overview",
    icon: LayoutDashboard,
    page: Dashboard,
    group: "Workspace",
    sub: "A snapshot of your model, development pipeline and local runtime.",
  },
  {
    path: "/playground",
    name: "Inference Playground",
    icon: SquareTerminal,
    page: Playground,
    group: "Workspace",
    sub: "Convert a support ticket into a validated triage record.",
  },
  {
    path: "/dataset",
    name: "Dataset Explorer",
    icon: Database,
    page: Dataset,
    group: "Model development",
    sub: "Inspect synthetic tickets, labels and incident-family splits.",
  },
  {
    path: "/training",
    name: "Training Analytics",
    icon: ChartNoAxesCombined,
    page: Training,
    group: "Model development",
    sub: "Review the LoRA experiment recorded on Kaggle.",
  },
  {
    path: "/evaluation",
    name: "Model Evaluation",
    icon: ScanLine,
    page: Evaluation,
    group: "Model development",
    sub: "Compare historical results and inspect prediction errors.",
  },
  {
    path: "/quantization",
    name: "Quantization Lab",
    icon: Layers,
    page: Quantization,
    group: "Model development",
    sub: "Explore quality, storage and runtime trade-offs across GGUF variants.",
  },
  {
    path: "/registry",
    name: "Model Registry",
    icon: Boxes,
    page: Registry,
    group: "Deployment",
    sub: "Inspect local files, training provenance and SHA-256 fingerprints.",
  },
  {
    path: "/monitoring",
    name: "Live Monitoring",
    icon: Activity,
    page: Monitoring,
    group: "Deployment",
    sub: "Local API observations within the retained request window.",
  },
  {
    path: "/api",
    name: "API Documentation",
    icon: SquareCode,
    page: Docs,
    group: "Deployment",
    sub: "Explore the local REST interface and run read-only requests.",
  },
  {
    path: "/settings",
    name: "Settings",
    icon: Settings2,
    page: Configuration,
    group: "System",
    sub: "Configure the CPU runtime and local telemetry.",
  },
];
export default function App() {
  const [compact, set] = useState(false),
    [open, mobile] = useState(false);
  const { pathname } = useLocation(),
    page = routes.find((r) => r.path === pathname) || routes[0];
  const { data, isLoading, error, refetch } = useOverview(),
    h = data?.health;
  useEffect(() => {
    mobile(false);
    document.title = page.name + " · TriageLab";
    window.scrollTo(0, 0);
  }, [pathname]);
  return (
    <div
      className={"shell " + (compact ? "compact " : "") + (open ? "open" : "")}
      onKeyDown={(e) => e.key === "Escape" && mobile(false)}
    >
      {open && (
        <button
          className="shade"
          aria-label="Close navigation"
          onClick={() => mobile(false)}
        />
      )}
      <aside>
        <Link className="brand" to="/">
          <span>
            <Layers />
          </span>
          <b>TriageLab</b>
        </Link>
        <nav>
          {routes.map(({ path, name, group, icon: Icon }, i) => (
            <div key={path}>
              {routes[i - 1]?.group !== group && <h3>{group}</h3>}
              <NavLink title={name} aria-label={name} to={path}>
                <Icon />
                <span>{name}</span>
              </NavLink>
            </div>
          ))}
        </nav>
        <div className="local">
          <Server />
          <div>
            Local workspace<small>CPU · llama.cpp</small>
          </div>
        </div>
      </aside>
      <div className="body">
        <header>
          <button
            className="plain"
            aria-label="Toggle navigation"
            onClick={() => (innerWidth <= 800 ? mobile(!open) : set(!compact))}
          >
            <PanelLeft />
          </button>
          <span className="crumb">{page.group}</span>
          <ChevronRight className="crumb" />
          <strong>{page.name}</strong>
          <div className="grow" />
          <Link title="Model registry" className="model" to="/registry">
            <Box /> Qwen2.5-0.5B{" "}
            <code>{h?.model_id.slice(0, 7) || "Instruct"}</code>
          </Link>
          <Link
            to="/monitoring"
            className={"pill " + (h?.ready ? "ok" : "warn")}
          >
            <i />
            {h?.ready
              ? "Runtime ready"
              : h
                ? "Runtime offline"
                : error
                  ? "Disconnected"
                  : "Checking"}
          </Link>
        </header>
        <main>
          <div className="row intro">
            <div>
              <h1>{page.name}</h1>
              <p>{page.sub}</p>
            </div>
            {pathname === "/" && (
              <Link className="primary button" to="/playground">
                <Play /> Open playground
              </Link>
            )}
          </div>
          <Status loading={isLoading} error={error} />
          {error && <button onClick={() => refetch()}>Retry connection</button>}
          {data && (
            <>
              {!!data.warnings.length && (
                <p role="alert">
                  Unsupported or damaged files · {data.warnings.join(", ")}
                </p>
              )}
              <Routes>
                {routes.map((r) => (
                  <Route
                    key={r.path}
                    path={r.path}
                    element={<r.page d={data} />}
                  />
                ))}
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </>
          )}
        </main>
      </div>
      <Toast />
    </div>
  );
}
