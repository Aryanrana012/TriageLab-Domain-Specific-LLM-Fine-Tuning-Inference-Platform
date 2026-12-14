"""Read-only views of supported experiment exports."""

import csv
import json
import math
import re
from collections import Counter
from io import StringIO
from pathlib import Path

from pydantic import BaseModel

from .artifacts import Asset
from .schemas import Prediction, parse, reject


class Page(BaseModel):
    items: list[dict]
    total: int
    page: int


def paginate(rows, page, size):
    return Page(items=rows[(page - 1) * size : page * size], total=len(rows), page=page)


def load(a):
    if a.size > 32 * 1024**2:
        raise ValueError("Oversized report")
    s = a.path.read_text("utf-8-sig")
    ext = Path(a.name).suffix.lower()
    if ext == ".csv":
        return list(csv.DictReader(StringIO(s)))
    if ext == ".jsonl":
        return [
            json.loads(line, parse_constant=reject)
            for line in s.splitlines()
            if line.strip()
        ]
    return json.loads(s, parse_constant=reject)


def decode(x):
    return (
        parse(x).model_dump()
        if isinstance(x, str)
        else Prediction.model_validate(x).model_dump()
    )


def record(a, row, i):
    msgs = row.get("messages", [])

    def content(role):
        return next((m["content"] for m in msgs if m["role"] == role), None)

    expected = decode(
        row.get("expected")
        or row.get("output")
        or content("assistant")
        or {k: row.get(k) for k in Prediction.model_fields}
    )
    ticket = row.get("ticket") or row.get("input") or content("user")
    if not isinstance(ticket, str) or not ticket.strip():
        raise ValueError()
    split = next(
        (
            k
            for k in ("validation", "train", "test", "val")
            if k in Path(a.name).stem.lower()
        ),
        "Unknown",
    )
    return dict(
        id=str(row.get("id", row.get("record_id", i))),
        version=str(
            row.get(
                "version",
                row.get(
                    "dataset_version",
                    "1.0"
                    if a.name.startswith("heldout_test_v1/")
                    else next(iter(re.findall(r"v(\d+\.\d+)", a.name)), "Unknown"),
                ),
            )
        ),
        split=str(row.get("split", split)),
        family=str(row.get("incident_family") or row.get("family") or "Unknown"),
        ticket=ticket,
        **expected,
        expected=expected,
        messages=msgs,
        metadata=row,
        source=a.sha256,
    )


def prediction(row):
    expected = decode(
        row.get("expected", row.get("expected_output", row.get("ground_truth")))
    )
    partial = row.get("observed_labels")
    actual = row.get("predicted", row.get("predicted_output", row.get("prediction")))
    try:
        pred = decode(actual)
    except ValueError:
        pred = None
    if partial:
        if (
            not isinstance(partial, dict)
            or not {"category", "severity"} <= partial.keys()
        ):
            raise ValueError("Malformed labels")
        pred = partial
    levels = ["Low", "Medium", "High", "Critical"]
    errors = [k for k in (partial or expected) if not pred or pred[k] != expected[k]]
    return dict(
        **{k: row.get(k) for k in ("model", "split", "ticket", "id")},
        expected=expected,
        predicted=pred or actual,
        scope="Printed labels" if partial else "Full record",
        valid=bool(pred and pred.get("severity") in levels),
        correct=not errors,
        errors=errors,
        underestimated=bool(
            pred
            and pred["severity"] in levels
            and levels.index(expected["severity"]) > levels.index(pred["severity"])
        ),
    )


def distribution(rows, key):
    return [{"name": k, "count": v} for k, v in Counter(r[key] for r in rows).items()]


def dataset(rows):
    families = {}
    for r in rows:
        families.setdefault(r["family"], set()).add(r["split"])
    complete = rows and all("Unknown" not in (r["family"], r["split"]) for r in rows)
    return dict(
        total=len(rows),
        duplicates=len(rows) - len({r["ticket"].strip().casefold() for r in rows}),
        isolated=all(len(s) == 1 for s in families.values()) if complete else None,
        **{
            k: distribution(rows, k)
            for k in ["split", "family", "severity", "category", "version"]
        },
    )


def reports(obj):
    if isinstance(obj, dict):
        obj = obj.get("results", obj.get("benchmarks", [obj]))
    if not isinstance(obj, list):
        raise TypeError()
    out = []
    for row in obj:
        flat = {**row, **row.get("metrics", {})}
        if not (flat.get("model") or flat.get("variant")):
            raise ValueError()
        flat["model"] = flat.get("model") or flat["variant"]
        for k, v in flat.items():
            if isinstance(v, str) and k not in (
                "model",
                "split",
                "hardware",
                "runtime",
            ):
                try:
                    if math.isfinite(float(v)):
                        flat[k] = float(v)
                except ValueError:
                    pass
        out.append(flat)
    return out


class Analytics:
    def __init__(self, assets: list[Asset]):
        self.rows = []
        self.predictions = []
        self.training = []
        self.evaluation = []
        self.quantization = []
        self.warnings = []
        self.local = None
        if any(
            a.source == "chapter6_backup.zip"
            and a.name == "quantization/quantization_report.json"
            for a in assets
        ):
            from .experiments import original

            try:
                original(self, assets)
            except (KeyError, ValueError, OSError, TypeError) as exc:
                self.warnings.append("Chapter verification failed: " + str(exc)[:150])
            return
        for a in assets:
            if a.kind not in ("dataset", "training", "evaluation", "quantization"):
                continue
            try:
                if not a.intact:
                    raise ValueError()
                if a.name.startswith("training/trained_adapter/") or a.name.endswith(
                    (".png", ".log")
                ):
                    continue
                obj = load(a)
                if a.kind == "dataset":
                    items = [record(a, r, i) for i, r in enumerate(obj, 1)]
                    self.rows.extend(items)
                elif a.kind == "training":
                    self.training.append({"name": a.name, "data": obj})
                elif "predic" in a.name.lower() or a.name.endswith(
                    "validation_labels.jsonl"
                ):
                    self.predictions.extend([prediction(r) for r in obj])
                else:
                    getattr(self, a.kind).extend(reports(obj))
            except (
                OSError,
                ValueError,
                TypeError,
                KeyError,
                AttributeError,
                RecursionError,
                csv.Error,
            ):
                self.warnings.append(a.name)
        # Combine raw & instruction records only if their IDs and contents agree.
        merged = {}
        for r in self.rows:
            key = (
                r["version"],
                r["split"],
                r["id"],
                r["ticket"],
                tuple(r["expected"].values()),
            )
            if key not in merged or r["messages"]:
                merged[key] = r
        self.rows = list(merged.values())
