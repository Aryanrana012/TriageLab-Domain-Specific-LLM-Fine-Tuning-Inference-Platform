"""Recover the known Kaggle export offline. No notebook execution or HTML rendering."""

import argparse
import ast
import hashlib
import json
import re
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from .artifacts import digest, ingest
from .config import env

NOTEBOOK = "e6e4137123afc4972a8ba43822d997797fc996fbcf812b43aaf958026d04e674"
DATASET = "c96b210526a6d9518401760f41f6d9ac7546d14d18a93a7d13d1d0620393c122"
QUALITY = [
    "json_validity",
    "schema_validity",
    "category_accuracy",
    "category_macro_f1",
    "severity_accuracy",
    "severity_macro_f1",
    "component_exact_match",
    "complete_classification",
]


def check(condition):
    if not condition:
        raise ValueError("Recovery evidence mismatch")


def recover(dataset: Path, notebook: Path):
    check(digest(notebook) == NOTEBOOK and digest(dataset) == DATASET)
    cells = json.loads(notebook.read_bytes())["cells"]

    def output(i):
        return "".join(
            "".join(o.get("text", o.get("data", {}).get("text/plain", [])))
            for o in cells[i]["outputs"]
        )

    def report(i):
        text = output(i)
        return json.JSONDecoder().raw_decode(text[text.index("{") :])[0]

    with zipfile.ZipFile(dataset) as z:

        def member(name):
            return z.read("dataset_v0.3/" + name)

        meta = json.loads(member("dataset_metadata.json"))
        prompt = member("system_prompt.txt").decode()
        for split, count in meta["split_sizes"].items():
            raw = [json.loads(x) for x in member(split + "_raw.jsonl").splitlines()]
            formatted = member(split + ".jsonl")
            check(hashlib.sha256(formatted).hexdigest() == meta["fingerprints"][split])
            check(len(raw) == count)
            for row, line in zip(raw, formatted.splitlines(), strict=True):
                obj = json.loads(line)
                check(
                    row["id"] == obj["id"]
                    and row["incident_family"] == obj["incident_family"]
                )
                system, user, assistant = obj["messages"]
                check(
                    system["content"] == prompt
                    and user["content"] == row["ticket"]
                    and json.loads(assistant["content"]) == row["output"]
                )
        validation = [
            json.loads(x) for x in member("validation_raw.jsonl").splitlines()
        ]
        original = [json.loads(x) for x in member("test_raw.jsonl").splitlines()]
    check(report(112)["dataset_fingerprint"] == meta["fingerprints"]["validation"])
    # Recreate the byte stream from the literal data and require the original SHA-256.
    families = {r["incident_family"]: r["output"] for r in original}
    extra = ast.literal_eval(ast.parse("".join(cells[143]["source"])).body[0].value)
    held = original.copy()
    for family, examples in extra.items():
        for severity, ticket, summary in examples:
            result = {**families[family], "severity": severity, "summary": summary}
            held.append(
                {
                    "id": f"TEST_EXT_{len(held) + 1:04d}",
                    "incident_family": family,
                    "ticket": ticket,
                    "output": result,
                    "source": "ai_authored_heldout_synthetic",
                    "split": "test",
                }
            )
    body = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in held).encode()
    check(
        hashlib.sha256(body).hexdigest()
        == report(147)["sha256"]
        == report(164)["test_fingerprint"]
    )
    html = "".join(
        "".join(o.get("data", {}).get("text/html", [])) for o in cells[105]["outputs"]
    )
    history = [
        {"epoch": int(e), "loss": float(t), "eval_loss": float(v)}
        for e, t, v in re.findall(
            r"<td>(\d+)</td>\s*<td>([\d.]+)</td>\s*<td>([\d.]+)</td>", html
        )
    ]
    check(len(history) == 3)
    plan = report(102)
    adapter = report(96)
    quant = report(191)
    train = {
        **report(109),
        **adapter["configuration"],
        **plan["hyperparameters"],
        "hardware": plan["hardware"],
        "max_seq_length": plan["max_sequence_length"],
        "adapter_sha256": quant["adapter_sha256"],
        "log_history": history,
        "evidence": NOTEBOOK,
        "evaluation_config": report(112),
    }
    check(train["adapter_sha256"] == report(112)["adapter_sha256"])
    rows = []
    for i, split, n in [
        (127, "validation", 30),
        (154, "held-out", 100),
        (175, "validation", 30),
    ]:
        table = re.findall(
            r"(?m)^\d+\s+(.+?)\s+([\d.]+)\s+([\d.]+)\s+-?[\d.]+\s*$", output(i)
        )
        check(len(table) == (8 if i == 175 else 17))
        for col, model in (
            [(2, "Merged FP16")] if i == 175 else [(1, "Base"), (2, "LoRA")]
        ):
            row = {
                "model": model,
                "split": split,
                "sample_size": n,
                "hardware": report(112)["gpu_name"],
                "runtime": "Transformers CUDA",
                "source_cell": i,
            }
            row.update(
                {k: float(v[col]) for k, v in zip(QUALITY, table[:8], strict=True)}
            )
            if i != 175:
                perf = {v[0]: float(v[col]) for v in table[8:]}
                row.update(
                    p50_ms=round(perf["p50_latency_seconds"] * 1000, 2),
                    p95_ms=round(perf["p95_latency_seconds"] * 1000, 2),
                    tokens_per_second=perf["aggregate_tokens_per_second"],
                    peak_memory_mib=perf["max_peak_memory_mib"],
                )
            if i == 154:
                row["critical_recall"] = float(
                    re.findall(r"(?m)^[01]\s+(\d+\.\d+)\s*$", output(155))[col - 1]
                )
            if i == 127:
                summary = report(137)[["base", "fine_tuned"][col - 1]]
                row.update(
                    summary_factuality=round(summary["summary_factuality"] * 100, 2),
                    review_method="AI-assisted · "
                    + str(summary["reviewable_summaries"])
                    + " reviewable",
                )
                analysis = report(77 if col == 1 else 133)
                row["error_counts"] = analysis["error_counts"]
                if col == 2:
                    row["underestimated"] = analysis["severity_error_distribution"][
                        "Underestimated"
                    ]
                    row["critical_recall"] = (
                        100
                        * analysis["correct_critical_predictions"]
                        / analysis["critical_incident_count"]
                    )
            rows.append(row)
    # Printed validation tables contain labels, not complete generative responses.
    labels = []
    base = output(74).split("predicted_severity")[0]
    severity = dict(re.findall(r"(?m)^(\d+)\s+(\w+)\s+\[", output(74)))
    fine = output(129).split("predicted_severity")[1].split("expected_component")[0]
    components = output(129).split("predicted_component")[1].split("errors")[0]
    for model, table in [("Base", base), ("LoRA", fine)]:
        for line in table.splitlines():
            if not re.match(r"^\d+\s", line):
                continue
            fields = re.split(r"\s{2,}", line.strip())
            index = fields[0]
            v = validation[int(index)]
            exp = v["output"]
            if model == "Base":
                check(fields[1] == v["id"])
                fields.pop(1)
                fields.append(severity[index])
            check(fields[1] == exp["category"] and fields[3] == exp["severity"])
            pred = {"category": fields[2], "severity": fields[4]}
            if model == "LoRA":
                comp = next(
                    l for l in components.splitlines() if l.startswith(index + " ")
                )
                component = re.split(r"\s{2,}", comp.strip())
                check(component[1] == exp["affected_component"])
                pred["affected_component"] = component[2]
            labels.append(
                {
                    "model": model,
                    "split": "validation",
                    "id": v["id"],
                    "ticket": v["ticket"],
                    "expected": exp,
                    "observed_labels": pred,
                }
            )
    check(len(labels) == 51)
    formats = []
    for a in quant["artifacts"]:
        q = next(
            (
                x
                for x in quant["quantization_results"]
                if x["path"].endswith(a["filename"])
            ),
            {},
        )
        formats.append(
            {
                "model": q.get("format", "FP16"),
                "file_size_mib": a["size_mib"],
                "compression_pct": q.get("size_reduction_percent", 0),
                "sha256": a["sha256"],
                "filename": a["filename"],
                "source_cell": 191,
            }
        )
    env.data.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=env.data) as temp:
        path = Path(temp) / "notebook-evidence.zip"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("heldout_v1.0/test_raw.jsonl", body)
            z.writestr(
                "validation_labels.jsonl", "\n".join(json.dumps(x) for x in labels)
            )
            z.writestr("training_report.json", json.dumps(train))
            z.writestr("benchmarks.json", json.dumps(rows))
            z.writestr("quantization.json", json.dumps(formats))
            z.writestr(
                "checksums.json", json.dumps({"test_raw.jsonl": report(147)["sha256"]})
            )
        ingest(dataset)
        ingest(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("notebook", type=Path)
    args = parser.parse_args()
    env.data = env.data.parent / "notebook-legacy"
    recover(args.dataset, args.notebook)
