import json
import zipfile

import httpx
import pytest
from app import main
from app.artifacts import ingest, inventory
from app.config import Settings, env
from app.schemas import parse
from fastapi.testclient import TestClient

output = {
    "category": "Payment",
    "severity": "High",
    "affected_component": "Gateway",
    "summary": "Checkout fails.",
}
ticket = {"ticket": "Checkout fails"}
url = "/api/v1/triage"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(env, "data", tmp_path / "assets")
    monkeypatch.setattr(env, "state", tmp_path / "state")
    monkeypatch.setattr(main.rt, "settings", Settings())
    with TestClient(main.app) as client:
        yield client


@pytest.mark.parametrize(
    "raw",
    ["", "{", "{}", '{"category":"A","category":"B"}', "NaN", "Infinity", "[]"]
    + [
        json.dumps(output | delta)
        for delta in [
            {"extra": True},
            {"category": "Card"},
            {"severity": "Serious"},
            {"summary": " "},
            {"summary": 4},
        ]
    ],
)
def test_invalid(raw):
    with pytest.raises(ValueError):
        parse(raw)


@pytest.mark.parametrize(
    "body", [{}, {"ticket": " "}, {"ticket": "x" * 4001}, {"ticket": 5}]
)
def test_ticket(client, body):
    assert client.post(url, json=body).status_code == 422


def test_unavailable(client):
    assert not client.get("/health").json()["ready"]
    assert client.post(url, json=ticket).status_code == 503
    assert client.get("/api/v1/metrics").json()["failed"] == 1
    assert "Checkout" not in client.get("/api/v1/requests").text
    assert client.get("/api/v1/models/foo").status_code == 404
    assert client.put("/api/v1/settings", json={"context": 10}).status_code == 422
    assert client.get("/openapi.json").status_code == 200


@pytest.mark.parametrize(
    "mode,status", [("good", 200), ("timeout", 504), ("invalid", 502), ("budget", 422)]
)
def test_runtime(client, monkeypatch, mode, status):
    h = client.get("/health").json()

    async def health():
        return main.Health(**(h | {"ready": True}))

    async def post(self, path, **kwargs):
        if mode == "timeout":
            raise httpx.ReadTimeout("timeout")
        data = {
            "prompt": "p",
            "tokens": [1] * (900 if mode == "budget" else 1),
            "choices": [
                {
                    "message": {
                        "content": "bad" if mode == "invalid" else json.dumps(output)
                    }
                }
            ],
        }
        return httpx.Response(
            200, json=data, request=httpx.Request("POST", "http://test")
        )

    monkeypatch.setattr(main.rt, "health", health)
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    r = client.post(url, json=ticket)
    assert r.status_code == status, r.text
    if status == 200:
        assert r.json()["prediction"] == output
    if status == 502:
        assert client.get("/api/v1/metrics").json()["schema_failures"] == 1


def test_import(client, tmp_path):
    path = tmp_path / "a.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "train.jsonl",
            "\n".join(
                json.dumps({"ticket": "T" + str(i), "expected": output})
                for i in range(4)
            ),
        )
        z.writestr(
            "benchmark.json",
            json.dumps({"model": "base", "metrics": {"category_accuracy": 0.5}}),
        )
        z.writestr(
            "predictions.jsonl",
            json.dumps({"expected": output, "predicted": output | {"severity": "Low"}}),
        )
    ingest(path)
    client.post("/api/v1/verify", json={})
    assert (
        client.get("/api/v1/datasets/records?size=2&page=2&category=Payment").json()[
            "items"
        ][0]["ticket"]
        == "T2"
    )
    assert client.get("/api/v1/benchmarks").json()[0]["category_accuracy"] == 0.5
    assert client.get("/api/v1/benchmarks/predictions?correct=false").json()["items"][
        0
    ]["underestimated"]
    inventory()[0].path.write_bytes(b"changed")
    assert not inventory(True)[0].intact
    with pytest.raises(ValueError):
        ingest(path)


@pytest.mark.parametrize(
    "name", ["../out", "a\\..\\file", "C:/bad", "/absolute", "model.gguf"]
)
def test_archive(client, tmp_path, name):
    path = tmp_path / "a.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(name, "bad")
        z.writestr("sha256.txt", "0" * 64 + "  model.gguf")
    with pytest.raises(ValueError):
        ingest(path)
