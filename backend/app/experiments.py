"""Build verified historical and local views without combining measurement populations."""

import hashlib
import json
import math
import statistics
from collections import Counter
from pathlib import Path

from .chapters import ADAPTER, Q4, TEST, require
from .config import env

LEVELS = ["Low", "Medium", "High", "Critical"]
FIELDS = ["category", "severity", "affected_component"]
SOURCES = [
    ("Base", "validation", "baseline/baseline", "base"),
    ("LoRA", "validation", "fine_tuned/fine_tuned", "fine_tuned"),
    ("Merged FP16", "validation", "test/merged_fp16_validation", "merged"),
    ("Base", "held-out", "test/base", "base"),
    ("LoRA", "held-out", "test/fine_tuned", "fine_tuned"),
]
LOCAL = "Q4_K_M · local CPU"


def normalized(s):
    return " ".join(s.casefold().split())


def compare(record, expected, model, split):
    p = record.get("predicted_output", record.get("predicted")) or {}
    target = expected["expected"]
    errors = [
        k for k in FIELDS if k not in p or normalized(p[k]) != normalized(target[k])
    ]
    severity = p.get("severity")
    return {
        "id": expected["id"],
        "ticket": expected["ticket"],
        "model": model,
        "split": split,
        "expected": target,
        "predicted": p or None,
        "raw": record.get("raw_response", record.get("invalid_raw")),
        "valid": bool(p),
        "json_valid": record["json_valid"],
        "correct": not errors,
        "errors": errors,
        "underestimated": severity in LEVELS
        and LEVELS.index(severity) < LEVELS.index(target["severity"]),
        "status": record.get("error_type") or record.get("status", "success"),
        "details": record.get("performance", record.get("details")),
    }


def quality(rows):
    n = len(rows)

    def pct(count):
        return 100 * count / n

    result = {
        "sample_size": n,
        "json_validity": pct(sum(r["json_valid"] for r in rows)),
        "schema_validity": pct(sum(r["valid"] for r in rows)),
        "complete_classification": pct(sum(r["correct"] for r in rows)),
        "structured_accuracy": pct(sum(r["predicted"] == r["expected"] for r in rows)),
        "underestimated": sum(r["underestimated"] for r in rows),
    }
    for key in FIELDS:
        result[
            "component_exact_match"
            if key == "affected_component"
            else key + "_accuracy"
        ] = pct(sum(key not in r["errors"] for r in rows))
        if key != "affected_component":
            actual = Counter(r["expected"][key] for r in rows)
            predicted = Counter((r["predicted"] or {}).get(key) for r in rows)
            tp = Counter(r["expected"][key] for r in rows if key not in r["errors"])
            result[key + "_macro_f1"] = 100 * statistics.mean(
                2 * tp[k] / (actual[k] + predicted[k]) for k in actual
            )
            if key == "severity" and actual["Critical"]:
                result["critical_recall"] = 100 * tp["Critical"] / actual["Critical"]
    return result


def local_results(folder: Path, held):
    for marker in sorted(folder.glob("*.complete"), reverse=True):
        info = json.loads(marker.with_suffix(".meta").read_bytes())
        if info["dataset"] != TEST or info["model_id"] != Q4:
            continue
        data = [
            json.loads(l)
            for l in marker.with_suffix(".jsonl").read_bytes().splitlines()
        ]
        require(len(data), 100, "local sample size")
        require(len({r["id"] for r in data}), 100, "unique local IDs")
        rows = []
        for r in data:
            e = held[r["id"]]
            if r["expected"] != e["expected"]:
                raise ValueError("Frozen reference mismatch " + r["id"])
            if r["details"]:
                require(r["details"]["model_id"], Q4, "model version")
            rows.append(compare(r, e, LOCAL, "held-out"))
        latency = sorted(r["elapsed_ms"] for r in data)
        speed = [
            r["details"]["tokens_per_second"]
            for r in data
            if r["details"].get("tokens_per_second") is not None
        ]
        output = sum(r["details"].get("output_tokens") or 0 for r in data)
        report = dict(
            model=LOCAL,
            split="held-out",
            hardware=info["cpu"],
            runtime=info.get("version", "llama.cpp b13171"),
            run=marker.stem,
            settings=info["settings"],
            average_ms=statistics.mean(latency),
            p50_ms=latency[49],
            p95_ms=latency[94],
            tokens_per_second=statistics.mean(speed) if speed else None,
            throughput_samples=len(speed),
            output_tokens=output,
            end_to_end_tps=output * 1000 / sum(latency),
            peak_memory_mib=max(r["runtime_peak_mib"] for r in data),
            backend_peak_mib=max(r["backend_peak_mib"] for r in data),
            outcomes=dict(Counter(r["status"] for r in data)),
            **quality(rows),
        )
        report["ledger_sha256"] = hashlib.sha256(
            marker.with_suffix(".jsonl").read_bytes()
        ).hexdigest()
        return report, rows
    return None, []


def original(view, assets):
    from .analytics import load, record

    files = {a.name: a for a in assets if a.intact}

    def read(path):
        return load(files[path])

    for path in [
        "dataset_v0.3/train.jsonl",
        "dataset_v0.3/validation.jsonl",
        "dataset_v0.3/test.jsonl",
        "heldout_test_v1/test_raw.jsonl",
    ]:
        view.rows.extend(record(files[path], r, i) for i, r in enumerate(read(path), 1))

    def index(v, s):
        return {r["id"]: r for r in view.rows if r["version"] == v and r["split"] == s}

    held = index("1.0", "test")
    validation = index("0.3", "validation")
    plan = read("training/training_config.json")
    train = read("training/training_results.json")
    history = read("training/training_history.json")
    require(
        min(r["eval_loss"] for r in history if "eval_loss" in r),
        train["best_validation_loss"],
        "best loss",
    )
    cfg = {
        **train,
        **plan["hyperparameters"],
        **read("training/lora_report.json")["configuration"],
        "adapter_sha256": ADAPTER,
        "hardware": plan["hardware"],
        "max_seq_length": plan["max_sequence_length"],
    }
    view.training = [
        {"name": "Training configuration and results", "data": cfg},
        {"name": "Training history", "data": history},
    ]
    final = read("evaluation_report/final_evaluation_report.json")
    merge = read("quantization/merge_verification_report.json")
    for model, split, path, prefix in SOURCES:
        refs = held if split == "held-out" else validation
        source = (
            merge
            if prefix == "merged"
            else final[
                "validation_evaluation"
                if split == "validation"
                else "heldout_evaluation"
            ]
        )
        q = source[prefix + "_quality"]
        perf = source[prefix + "_performance"]
        source_rows = read("benchmarks/" + path + "_predictions.jsonl")
        require(len(source_rows), len(refs), path)
        require(len({r["id"] for r in source_rows}), len(refs), path + " IDs")
        predictions = []
        for r in source_rows:
            ref = refs[r["id"]]
            if r["expected_output"] != ref["expected"] or r["ticket"] != ref["ticket"]:
                raise ValueError("Prediction reference mismatch " + r["id"])
            predictions.append(compare(r, ref, model, split))
        calculated = quality(predictions)
        recorded = dict(
            json_validity=q["json_validity"],
            schema_validity=q["schema_validity"],
            component_exact_match=q["component_accuracy"],
            complete_classification=q["complete_accuracy"],
            **{
                k + "_" + m: q[k][m]
                for k in ("category", "severity")
                for m in ("accuracy", "macro_f1")
            },
        )
        for key, v in recorded.items():
            if not math.isclose(100 * v, calculated[key], abs_tol=1e-6):
                raise ValueError(
                    f"{path} {key} report {100 * v} vs rows {calculated[key]}"
                )
        view.predictions.extend(predictions)
        view.evaluation.append(
            dict(
                model=model,
                split=split,
                hardware=plan["hardware"],
                runtime="Transformers CUDA",
                review_method="Pending",
                p50_ms=1000 * perf["p50_latency_seconds"],
                p95_ms=1000 * perf["p95_latency_seconds"],
                tokens_per_second=perf["aggregate_tokens_per_second"],
                peak_memory_mib=perf["max_peak_memory_mib"],
                **calculated,
            )
        )
    quant = read("quantization/quantization_report.json")
    smokes = read("quantization/inference/smoke_results.json")
    for a in quant["artifacts"]:
        q = next(
            (
                x
                for x in quant["quantization_results"]
                if x["path"].endswith(a["filename"])
            ),
            {},
        )
        variant = q.get("format", "FP16")
        smoke = smokes[variant]
        view.quantization.append(
            {
                "model": variant,
                "filename": a["filename"],
                "file_size_mib": a["size_mib"],
                "compression_pct": q.get("size_reduction_percent", 0),
                "sha256": a["sha256"],
                "hardware": "Kaggle CPU",
                "runtime": "llama.cpp " + quant["llama_cpp_commit"][:8],
                "smoke_latency_ms": 1000 * smoke["request_latency_seconds"],
                "smoke_tokens_per_second": smoke["runtime_timings"][
                    "predicted_per_second"
                ],
                "smoke_schema_valid": smoke["schema_valid"],
                "compatible": smoke["stop_type"] == "eos",
            }
        )
    if any(a.kind == "model" and a.intact and a.sha256 == Q4 for a in assets):
        try:
            report, rows = local_results(env.state / "benchmarks", held)
        except (OSError, ValueError, KeyError, TypeError) as e:
            view.warnings.append("Invalid local benchmark: " + str(e)[:120])
        else:
            if report:
                view.local = report
                view.predictions.extend(rows)
