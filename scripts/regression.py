"""Run a real localhost smoke test or held-out evaluation without persisting text."""

import argparse
from collections import Counter

import httpx

parser = argparse.ArgumentParser()
parser.add_argument("--full", action="store_true", help="Run every held-out record")
args = parser.parse_args()
with httpx.Client(base_url="http://127.0.0.1:8000", timeout=310, trust_env=False) as c:
    h = c.get("/health").raise_for_status().json()
    if not h["ready"]:
        raise SystemExit(h["message"])
    rows = (
        c.get("/api/v1/datasets/records?version=1.0&split=test&size=200")
        .raise_for_status()
        .json()["items"]
    )
    if len(rows) != 100:
        raise SystemExit("Expected 100 frozen held-out tickets")
    stats = Counter()
    for row in rows if args.full else rows[:1]:
        r = c.post("/api/v1/triage", json={"ticket": row["ticket"]})
        stats["requests"] += 1
        if not r.is_success:
            stats["failures"] += 1
            print(row["id"], r.status_code, r.json()["error"])
            continue
        body = r.json()
        if body["details"]["model_id"] != h["model_id"]:
            raise SystemExit("Model changed during evaluation")
        for key in ("category", "severity", "affected_component"):
            stats[key] += int(body["prediction"][key] == row["expected"][key])
    print(h["model_id"], dict(stats))
    if stats["failures"]:
        raise SystemExit(1)
