import hashlib
import struct
import zipfile

import pytest
from app import artifacts, main
from app.config import Settings, env
from app.gguf import template
from fastapi.testclient import TestClient


def test_project_model_never_falls_back_to_private_weights(tmp_path, monkeypatch):
    monkeypatch.setattr(artifacts, "ROOT", tmp_path)
    monkeypatch.setattr(env, "data", tmp_path / "external")
    payload = b"GGUF test fixture"
    sha = hashlib.sha256(payload).hexdigest()
    monkeypatch.setattr(artifacts, "Q4_SHA256", sha)
    monkeypatch.setitem(artifacts.MODEL_HASHES, sha, "Q4_K_M")
    old = env.data / "model" / sha
    old.parent.mkdir(parents=True)
    old.write_bytes(payload)
    local = tmp_path / artifacts.Q4_MODEL
    artifacts.save(
        [
            artifacts.Asset(
                name=local.name,
                source="test",
                kind="model",
                sha256=sha,
                size=len(payload),
                approved=True,
            )
        ]
    )
    assert not artifacts.inventory(True)[0].intact
    local.parent.mkdir()
    local.write_bytes(payload)
    model = artifacts.inventory(True)[0]
    assert model.intact and model.path == local
    assert model.local_path == artifacts.Q4_MODEL.as_posix()
    local.write_bytes(b"GGUF damaged")
    assert not artifacts.inventory(True)[0].intact


def test_embedded_template(tmp_path, monkeypatch):
    monkeypatch.setattr(env, "data", tmp_path)

    def string(s):
        return struct.pack("<Q", len(s)) + s

    text = b"{{ messages }}"
    weights = (
        struct.pack("<4sIQQ", b"GGUF", 3, 0, 2)
        + string(b"tokens")
        + struct.pack("<IIQ", 9, 8, 1)
        + string(b"word")
        + string(b"tokenizer.chat_template")
        + struct.pack("<I", 8)
        + string(text)
    )
    h = hashlib.sha256(weights).hexdigest()
    path = tmp_path / "bundle.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("q4_k_m.gguf", weights)
        z.writestr("system_prompt.txt", "instructions")
    artifacts.ingest(path)
    with pytest.raises(ValueError):
        artifacts.activate(h)
    monkeypatch.setitem(artifacts.MODEL_HASHES, h, "Q4_K_M")
    monkeypatch.setattr(
        artifacts, "PROMPT_HASH", hashlib.sha256(b"instructions").hexdigest()
    )
    artifacts.activate(h)
    files = artifacts.inventory(True)
    assert all(a.approved and a.intact for a in files)
    assert template(files[0].path) == text == files[-1].path.read_bytes()


def test_retention_and_origin(monkeypatch, tmp_path):
    monkeypatch.setattr(env, "data", tmp_path / "data")
    monkeypatch.setattr(env, "state", tmp_path / "logs")
    monkeypatch.setattr(main.rt, "settings", Settings())
    with TestClient(main.app) as c:
        assert (
            c.put(
                "/api/v1/settings",
                json={"retention": 1},
                headers={"sec-fetch-site": "cross-site"},
            ).status_code
            == 403
        )
        assert c.put("/api/v1/settings", json={"retention": 1}).is_success
        for _ in range(2):
            assert (
                c.post(
                    "/api/v1/triage", json={"ticket": "unlogged private text"}
                ).status_code
                == 503
            )
        assert c.get("/api/v1/requests").json()["total"] == 1
        assert (
            b"unlogged private text" not in (env.state / "requests.sqlite").read_bytes()
        )
        assert c.put("/api/v1/settings", json={"executable": "bad"}).status_code == 422
