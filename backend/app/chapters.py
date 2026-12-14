"""Import the original four archives and validate their common lineage."""

import argparse
import json
import zipfile
from pathlib import Path

from .artifacts import (
    MODEL_HASHES,
    PROMPT_HASH,
    approve,
    digest,
    ingest,
    inventory,
    members,
    save,
)
from .config import env
from .gguf import template

ARCHIVES = [
    "38a75923bb0bcf667a6c4842ac2fa660833a2a8272b128f4c0f714fd6cc6f54e",
    "1bbadf10a006b3e395e86fe9babc472205443e17d9e2f571e825f8599a13eb48",
    "8776ce940a6a484dbd7110af5be80f8d54b14668b54849b0966f61bdf7dd79be",
    "745091d5f1377e9ffb3093cdb2f2b1602e6e5bd95a3016ad04cffa5360f45834",
]
Q4 = next(h for h, v in MODEL_HASHES.items() if v == "Q4_K_M")
ADAPTER = "88edb7c8aae889cdaa5fac25c9ca819a84f81368d5b80f23becc43da46cf1067"
CHAT = "cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f"
TEST = "6b376f2263d1773d3783a82c8da6288b06f17179ecb4f1f92c73070774ee04ac"


def require(actual, expected, what):
    if actual != expected:
        raise ValueError(f"{what}: expected {expected!r}, got {actual!r}")


def install(root):
    paths = [root / f"chapter{i}_backup.zip" for i in range(3, 7)]
    names = set()
    for path, h in zip(paths, ARCHIVES, strict=True):
        require(digest(path), h, path.name)
        with zipfile.ZipFile(path) as z:
            names.update(n for _, n in members(z))
    for path in paths:
        ingest(path)
    rows = inventory(True)
    files = {a.name: a for a in rows if a.intact}
    require(names - set(files), set(), "Missing assets")

    def report(name):
        return json.loads(files[name + ".json"].path.read_bytes())

    def match(name, h):
        require(files[name].sha256, h, name)
        files[name].recorded = True

    meta = report("dataset_v0.3/dataset_metadata")
    for split, h in meta["fingerprints"].items():
        match("dataset_v0.3/" + split + ".jsonl", h)
    match("heldout_test_v1/test_raw.jsonl", TEST)
    require(report("heldout_test_v1/test_metadata")["sha256"], TEST, "held-out")
    match("dataset_v0.3/system_prompt.txt", PROMPT_HASH)
    match("training/trained_adapter/adapter_model.safetensors", ADAPTER)
    match("training/trained_adapter/chat_template.jinja", CHAT)
    require(report("training/adapter_integrity")["sha256"], ADAPTER, "adapter")
    for name in [
        "quantization/merge_report",
        "quantization/quantization_config",
        "quantization/quantization_report",
        "benchmarks/fine_tuned/evaluation_config",
    ]:
        require(report(name)["adapter_sha256"], ADAPTER, name)
    for name in [
        "benchmarks/baseline/baseline_config",
        "benchmarks/fine_tuned/evaluation_config",
    ]:
        require(
            report(name)["dataset_fingerprint"],
            meta["fingerprints"]["validation"],
            name,
        )
    final = report("evaluation_report/final_evaluation_report")
    require(final["dataset"]["test_fingerprint"], TEST, "test")
    require(
        report("quantization/quantization_config")["test_fingerprint"],
        TEST,
        "quantization",
    )
    train = report("training/training_results")
    for key in ["best_validation_loss", "best_epoch"]:
        require(train[key], final["training"][key], key)
    require(
        train["actual_optimizer_steps"], final["training"]["optimizer_steps"], "steps"
    )
    require(
        report("quantization/merge_verification_report")["adapter_quality"],
        final["validation_evaluation"]["fine_tuned_quality"],
        "merge quality",
    )
    q = report("quantization/quantization_report")
    require({a["sha256"] for a in q["artifacts"]}, set(MODEL_HASHES), "GGUF report")
    model = "quantization/gguf/qwen-triage-q4_k_m.gguf"
    match(model, Q4)
    if (
        template(files[model].path)
        != files["training/trained_adapter/chat_template.jinja"].path.read_bytes()
    ):
        raise ValueError("Embedded template mismatch")
    save(rows)
    approve([Q4, PROMPT_HASH, CHAT])
    print("Verified and activated", Q4, len(files), "files", env.data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path, nargs="?", default=Path.home() / "Downloads")
    install(parser.parse_args().root)
