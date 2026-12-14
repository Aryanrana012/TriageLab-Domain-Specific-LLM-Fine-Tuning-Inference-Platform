import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    @field_validator("*")
    @classmethod
    def nonempty(cls, v):
        if isinstance(v, str):
            v.encode()
            if not v.strip():
                raise ValueError("Empty text")
        return v


class Ticket(Strict):
    ticket: str = Field(max_length=4000)


class Prediction(Strict):
    category: Literal[
        "Authentication",
        "Payment",
        "Performance",
        "Network",
        "Database",
        "User Interface",
        "Application Error",
        "Other",
    ]
    severity: Literal["Critical", "High", "Medium", "Low"]
    affected_component: str
    summary: str


def unique(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError("Duplicate key")
    return d


def reject(value):
    raise ValueError("Invalid number")


def parse(raw: str):
    return Prediction.model_validate(
        json.loads(raw, object_pairs_hook=unique, parse_constant=reject)
    )


class Observation(BaseModel):
    request_id: str
    timestamp: str
    model_id: str
    status: str
    latency_ms: float
    input_tokens: int | None = None
    output_tokens: int | None = None
    tokens_per_second: float | None = None
    backend_mb: float
    runtime_mb: float | None


class Result(BaseModel):
    prediction: Prediction
    raw: str
    details: Observation


class Health(BaseModel):
    backend: bool = True
    runtime: bool
    artifact: bool
    verified: bool
    ready: bool
    message: str
    model_id: str
    backend_mb: float
    runtime_mb: float | None
    cpu: str
    ram_gb: float


class Failure(Exception):
    def __init__(self, status: int, code: str, message: str, raw=None):
        self.status, self.code, self.message, self.raw = status, code, message, raw
