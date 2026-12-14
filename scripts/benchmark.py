"""Explicit evaluation of the frozen synthetic split. Never pass user input."""

import json
import platform
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx
import psutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.chapters import Q4, TEST
from app.config import env
from app.schemas import reject, unique


def run():
    client = httpx.Client(
        base_url="http://127.0.0.1:8000", timeout=310, trust_env=False
    )

    def get(path):
        return client.get(path).raise_for_status().json()

    h = get("/health")
    if not h["ready"] or h["model_id"] != Q4:
        raise SystemExit(h)
    settings = get("/api/v1/settings")
    rows = get("/api/v1/datasets/records?version=1.0&split=test&size=200")["items"]
    if len(rows) != 100 or any(r["source"] != TEST for r in rows):
        raise SystemExit("Wrong test set")
    pid = next(
        c.pid
        for c in psutil.net_connections(kind="tcp")
        if c.status == "LISTEN" and c.laddr.port == 8000
    )
    backend = psutil.Process(pid)
    child = next(
        p for p in backend.children(recursive=True) if "llama-server" in p.name()
    )
    out = env.state / "benchmarks"
    out.mkdir(parents=True, exist_ok=True)
    path = out / (time.strftime("%Y%m%d-%H%M%S") + ".jsonl")
    info = {
        "model_id": Q4,
        "dataset": TEST,
        "settings": settings,
        "cpu": platform.processor(),
        "os": platform.platform(),
        "runtime_pid": child.pid,
        "version": subprocess.run(
            [child.exe(), "--version"],
            capture_output=True,
            timeout=15,
            text=True,
            check=True,
        ).stderr.strip()
        or "llama.cpp",
    }
    path.with_suffix(".meta").write_text(json.dumps(info))
    print(path, flush=True)
    with path.open("x", encoding="utf8") as f:
        for i, row in enumerate(rows, 1):
            if get("/api/v1/settings") != settings or not child.is_running():
                raise SystemExit("Runtime changed")
            peak = [0, 0]
            done = threading.Event()

            def sample(done=done, peak=peak):
                while not done.is_set():
                    for j, p in enumerate([child, backend]):
                        peak[j] = max(peak[j], p.memory_info().rss)
                    done.wait(0.2)

            sampler = threading.Thread(target=sample, daemon=True)
            sampler.start()
            start = time.perf_counter()
            try:
                response = client.post("/api/v1/triage", json={"ticket": row["ticket"]})
                elapsed = round(1000 * (time.perf_counter() - start), 3)
                result = response.json()
            except (httpx.HTTPError, ValueError) as e:
                elapsed = round(1000 * (time.perf_counter() - start), 3)
                result = {"error": type(e).__name__}
            finally:
                done.set()
                sampler.join()
            details = result.get("details") or {}
            raw = result.get("raw")
            valid = False
            if isinstance(raw, str):
                try:
                    json.loads(raw, object_pairs_hook=unique, parse_constant=reject)
                    valid = True
                except ValueError:
                    pass
            item = {
                "id": row["id"],
                "expected": row["expected"],
                "predicted": result.get("prediction"),
                "status": result.get("error", "success"),
                "json_valid": valid,
                "elapsed_ms": elapsed,
                "details": details,
                "runtime_peak_mib": peak[0] / 2**20,
                "backend_peak_mib": peak[1] / 2**20,
            }
            if item["predicted"] is None:
                item["invalid_raw"] = raw
            f.write(json.dumps(item) + "\n")
            f.flush()
            print(
                i,
                row["id"],
                item["status"],
                elapsed,
                details.get("tokens_per_second"),
                flush=True,
            )
            if result.get("error") in ("unavailable", "protocol", "busy"):
                raise SystemExit("Runtime error")
    path.with_suffix(".complete").write_text("100")


if __name__ == "__main__":
    run()
