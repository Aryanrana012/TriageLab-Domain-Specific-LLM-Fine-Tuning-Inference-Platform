import asyncio
import logging
import time
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .analytics import Analytics, Page, dataset, paginate
from .artifacts import Asset
from .config import ROOT, Settings, env
from .experiments import LOCAL
from .inference import Runtime
from .monitoring import metrics, records
from .schemas import Failure, Health, Observation, Result, Ticket

rt = Runtime()
history = Analytics([])


def reload():
    global history
    rt.start()
    history = Analytics(rt.assets)


@asynccontextmanager
async def lifespan(app):
    reload()
    try:
        yield
    finally:
        rt.stop()


app = FastAPI(title="TriageLab", version="1.0", lifespan=lifespan)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Content-Type"],
)
api = APIRouter(prefix="/api/v1")
Number = Annotated[int, Query(ge=1)]
Size = Annotated[int, Query(ge=1, le=200)]


@app.middleware("http")
async def identify(request: Request, call_next):
    request.state.id = uuid.uuid4().hex
    if (
        request.method in {"POST", "PUT"}
        and request.headers.get("content-type", "").split(";")[0] != "application/json"
    ):
        return error(request, Failure(415, "content_type", "Send application/json"))
    if request.headers.get("sec-fetch-site") == "cross-site":
        return error(request, Failure(403, "origin", "Local access only"))
    try:
        response = await call_next(request)
    except Exception:  # noqa: BLE001 - sanitize failures at the HTTP boundary
        logging.getLogger(__name__).error("Internal error %s", request.state.id)
        response = error(request, Failure(500, "internal", "Internal service error"))
    response.headers["X-Request-ID"] = request.state.id
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(Failure)
def error(request, e):
    return JSONResponse(
        {
            "request_id": request.state.id,
            "error": e.code,
            "message": e.message,
            "raw": e.raw,
            "details": getattr(request.state, "details", None),
        },
        status_code=e.status,
    )


@app.exception_handler(RequestValidationError)
async def invalid(request, e):
    return error(
        request,
        Failure(
            422, "validation", "Check required fields, data types and allowed lengths."
        ),
    )


@app.exception_handler(HTTPException)
async def missing(request, e):
    return error(request, Failure(e.status_code, "http", str(e.detail)))


@app.get("/health")
async def health() -> Health:
    return await rt.health()


@api.post(
    "/triage", summary="Validate a support ticket and run the selected local model"
)
async def triage(body: Ticket, request: Request) -> Result:
    start = time.perf_counter()
    status = "internal"
    usage = {}
    h = await rt.health()
    s = rt.settings
    try:
        if not h.ready or h.model_id != s.model_id:
            raise Failure(503, "unavailable", h.message)
        if rt.lock.locked():
            raise Failure(429, "busy", "Runtime busy")
        async with rt.lock:
            pred, raw, usage = await rt.predict(body.ticket)
        status = "success"
    except Failure as e:
        status = e.code
        usage = getattr(e, "usage", {})
        raise
    finally:
        entry = Observation(
            request_id=request.state.id,
            timestamp=datetime.now(UTC).isoformat(),
            model_id=s.model_id,
            status=status,
            latency_ms=round((time.perf_counter() - start) * 1000, 2),
            backend_mb=h.backend_mb,
            runtime_mb=h.runtime_mb,
            **usage,
        )
        request.state.details = entry.model_dump()
        if s.logging:
            await asyncio.to_thread(records, s.retention, entry)
    return Result(prediction=pred, raw=raw, details=entry)


@api.get("/models")
def models() -> list[Asset]:
    return rt.assets


@api.get("/models/{model_id}")
def model(model_id: str) -> Asset:
    for a in rt.assets:
        if a.sha256 == model_id and a.kind == "model":
            return a
    raise Failure(404, "missing", "Model unavailable")


@api.post("/verify", summary="Rehash imported artifacts and restart the runtime")
async def verify() -> list[Asset]:
    async with rt.lock:
        await asyncio.to_thread(reload)
    return rt.assets


@api.get("/settings")
def settings() -> Settings:
    return rt.settings


@api.put("/settings")
async def update(body: Settings) -> Settings:
    async with rt.lock:
        if body.model_id:
            a = model(body.model_id)
            if not (a.approved and a.intact):
                raise Failure(409, "integrity", "Unverified model")
        env.state.mkdir(parents=True, exist_ok=True)
        path = env.state / "settings.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(body.model_dump_json())
        tmp.replace(path)
        rt.settings = body
        await asyncio.to_thread(records, body.retention)
        await asyncio.to_thread(reload)
    return rt.settings


@api.get("/metrics")
def stats() -> dict[str, int | float | None]:
    return metrics(records(rt.settings.retention))


@api.get("/requests", summary="List retained request metadata, newest first")
def recent(page: Number = 1, size: Size = 30) -> Page:
    return paginate(
        [r.model_dump() for r in records(rt.settings.retention)], page, size
    )


@api.get("/training")
def training() -> list[dict]:
    return history.training


@api.get("/benchmarks", summary="Compare historical benchmark measurements by split")
def benchmarks(split: str = "") -> list[dict]:
    return [r for r in history.evaluation if not split or r.get("split") == split]


@api.get("/benchmarks/predictions")
def predictions(
    page: Number = 1,
    size: Size = 25,
    split: str = "",
    model: str = "",
    correct: bool | None = None,
    source: Literal["historical", "local"] = "historical",
) -> Page:
    return paginate(
        [
            r
            for r in history.predictions
            if (r["model"] == LOCAL) == (source == "local")
            and (not split or r["split"] == split)
            and (not model or r["model"] == model)
            and (correct is None or r["correct"] == correct)
        ],
        page,
        size,
    )


@api.get("/benchmarks/local", summary="Latest complete local CPU held-out evaluation")
def local() -> dict | None:
    return history.local


@api.get("/quantization")
def quantization() -> list[dict]:
    return history.quantization


@api.get("/datasets")
def datasets(version: str = "") -> dict:
    return dataset([r for r in history.rows if not version or r["version"] == version])


@api.get(
    "/datasets/records", summary="Search read-only tickets with exact label filters"
)
def data(
    page: Number = 1,
    size: Size = 25,
    q: str = "",
    split: str = "",
    version: str = "",
    category: str = "",
    severity: str = "",
    family: str = "",
) -> Page:
    filters = {
        "split": split,
        "version": version,
        "category": category,
        "severity": severity,
        "family": family,
    }
    return paginate(
        [
            r
            for r in history.rows
            if q.casefold() in (r["id"] + " " + r["ticket"]).casefold()
            and all(not v or r[k] == v for k, v in filters.items())
        ],
        page,
        size,
    )


class Overview(BaseModel):
    health: Health
    metrics: dict[str, int | float | None]
    datasets: dict
    warnings: list[str]
    endpoint: str
    installed: bool
    models: list[Asset]
    benchmarks: list[dict]
    quantization: list[dict]
    local: dict | None


@api.get("/overview", response_model=Overview)
async def overview() -> dict:
    return {
        "health": await health(),
        "metrics": await asyncio.to_thread(stats),
        "datasets": datasets(),
        "warnings": history.warnings,
        "endpoint": rt.url,
        "installed": env.executable.is_file(),
        "models": rt.assets,
        "benchmarks": benchmarks(),
        "quantization": quantization(),
        "local": history.local,
    }


app.include_router(api)
dist = ROOT / "frontend" / "dist"
if dist.is_dir():
    app.mount("/assets", StaticFiles(directory=dist / "assets"))

    @app.get("/{route:path}", include_in_schema=False)
    def spa(route: str):
        if route.startswith("api/"):
            raise HTTPException(404)
        return FileResponse(dist / "index.html")
