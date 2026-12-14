"""Render the latest full local regression. Keep detailed mistakes in the private store."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.analytics import Analytics
from app.artifacts import digest, inventory
from app.config import ROOT, env
from app.experiments import FIELDS, LOCAL


def main():
    view = Analytics(inventory(True))
    if view.warnings or not view.local:
        raise SystemExit(view.warnings or "No complete benchmark")
    report = view.local
    folder = env.state / "benchmarks"
    run = report["run"]
    rows = [r for r in view.predictions if r["model"] == LOCAL]
    mistakes = [r for r in rows if not r["correct"]]
    target = folder / (run + "-errors.csv")
    with target.open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "id",
                "status",
                "errors",
                "underestimated",
                *[
                    key + "_" + name
                    for key in FIELDS
                    for name in ("expected", "predicted")
                ],
            ]
        )
        for r in mistakes:
            writer.writerow(
                [
                    r["id"],
                    r["status"],
                    "|".join(r["errors"]),
                    r["underestimated"],
                    *[
                        safe((r[side] or {}).get(key, ""))
                        for key in FIELDS
                        for side in ("expected", "predicted")
                    ],
                ]
            )
    totals = {k: sum(k in r["errors"] for r in rows) for k in FIELDS}
    summary = [
        f"# Local CPU regression · {run}",
        "",
        "One sequential pass over the 100 original held-out v1.0 tickets through FastAPI. The model was already warm. Each row counts once, including invalid output. The desktop was in ordinary use during measurement.",
        "",
        "| Measurement | Observed |",
        "|---|---:|",
    ]
    for key, v in report.items():
        if key in ("settings", "outcomes", "ledger_sha256", "run"):
            continue
        if isinstance(v, float):
            v = f"{v:.3f}"
        summary.append(f"| {key.replace('_', ' ')} | {v} |")
    summary += [
        "",
        "Quality values are percentages. Complete classification uses category, severity and case/space-normalized component. Structured accuracy additionally requires an exact four-field dictionary match including summary wording. It does not measure factuality. Invalid results count against all three classification fields.",
        "",
        "Latency is wall-clock HTTP time in milliseconds. Percentiles use nearest rank. Generation speed averages server-reported decode rates. End-to-end throughput divides all returned output tokens by total HTTP time. Peaks are process RSS sampled every 200 ms. These values exclude other desktop processes.",
        "",
        f"Settings were {report['settings']['threads']} threads, context {report['settings']['context']}, output cap {report['settings']['max_tokens']}, temperature 0, seed 42 and repeat penalty 1.0.",
        "",
        "## Coverage and errors",
        "",
        f"{len(mistakes)} records had one or more classification errors. {report['underestimated']} predictions understated severity among schema-valid records. The counts below include overlapping mistakes.",
        "",
    ]
    for k, count in totals.items():
        summary.append(f"- {k.replace('_', ' ')} errors · {count}")
    for k in FIELDS[:2]:
        summary += [
            "",
            f"### {k.title()}",
            "",
            "| Reference | Cases | Correct | Invalid |",
            "|---|---:|---:|---:|",
        ]
        for label, count in sorted(Counter(r["expected"][k] for r in rows).items()):
            group = [r for r in rows if r["expected"][k] == label]
            summary.append(
                f"| {label} | {count} | {sum(k not in r['errors'] for r in group)} | {sum(not r['valid'] for r in group)} |"
            )
    summary += [
        "",
        "## Traceability",
        "",
        f"Run ledger SHA-256 `{report['ledger_sha256']}`.",
        "",
        f"Error CSV SHA-256 `{digest(target)}`.",
        "",
        f"Private output files are in the configured state directory under benchmarks/{run} with .jsonl, .meta and -errors.csv suffixes. The original data remains unchanged. Use Evaluation to inspect individual predictions and invalid outputs.",
        "",
    ]
    (ROOT / "docs" / "CPU_RESULTS.md").write_text("\n".join(summary), "utf8")
    print(json.dumps(report, indent=2))
    print("classification misses", len(mistakes), totals)
    print("invalid", [(r["id"], r["raw"]) for r in rows if not r["valid"]])
    print(
        "critical outcomes",
        [
            (r["id"], (r["predicted"] or {}).get("severity"))
            for r in rows
            if r["expected"]["severity"] == "Critical"
        ],
    )
    for category in sorted({r["expected"]["category"] for r in rows}):
        r = next(r for r in rows if r["expected"]["category"] == category)
        print(r["id"], category, r["expected"]["severity"], r["predicted"])
    print("error file", target)


def safe(value):
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


if __name__ == "__main__":
    main()
