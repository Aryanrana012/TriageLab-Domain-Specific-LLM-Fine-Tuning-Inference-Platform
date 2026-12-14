import math
import sqlite3
import statistics
from contextlib import closing

from .config import env
from .schemas import Observation


def records(limit: int, entry: Observation | None = None) -> list[Observation]:
    env.state.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(env.state / "requests.sqlite")) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY, metadata TEXT NOT NULL)"
        )
        if entry:
            db.execute(
                "INSERT INTO requests(metadata) VALUES (?)", (entry.model_dump_json(),)
            )
        db.execute(
            "DELETE FROM requests WHERE id <= (SELECT id FROM requests ORDER BY id DESC LIMIT 1 OFFSET ?)",
            (limit,),
        )
        if entry:
            return []
        return [
            Observation.model_validate_json(x)
            for (x,) in db.execute("SELECT metadata FROM requests ORDER BY id DESC")
        ]


def metrics(rows):
    latency = sorted(r.latency_ms for r in rows)

    def percentile(q):
        return latency[math.ceil(q * len(rows)) - 1] if rows else None

    ok = sum(r.status == "success" for r in rows)
    speeds = [r.tokens_per_second for r in rows if r.tokens_per_second is not None]

    def total(k):
        counts = [getattr(r, k) for r in rows if getattr(r, k) is not None]
        return sum(counts) if counts else None

    return {
        "requests": len(rows),
        "successful": ok,
        "failed": len(rows) - ok,
        "schema_failures": sum(r.status == "invalid_output" for r in rows),
        "average_ms": statistics.mean(latency) if rows else None,
        "p50_ms": percentile(0.5),
        "p95_ms": percentile(0.95),
        "input_tokens": total("input_tokens"),
        "output_tokens": total("output_tokens"),
        "tokens_per_second": statistics.mean(speeds) if speeds else None,
    }
