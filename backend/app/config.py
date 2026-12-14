import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]
Q4_MODEL = Path("models/qwen-triage-q4_k_m.gguf")
Q4_SHA256 = "39fcedf95c2764d0d87a76f0a7cb121993bb3f8909c7b2c306303ca524644f2a"


PRIVATE = Path(os.environ["LOCALAPPDATA"]) / "TriageLab" if os.name == "nt" else ROOT


class Environment(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env", env_prefix="TRIAGE_", extra="ignore"
    )
    data: Path = PRIVATE / "chapters" if os.name == "nt" else PRIVATE / "artifacts"
    state: Path = PRIVATE / "logs"
    executable: Path = ROOT / "runtime" / "llama-server.exe"
    port: int = Field(8091, ge=1024, le=65535)


env = Environment()


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    model_id: str = Field("", pattern="^([a-f0-9]{64})?$")
    threads: int = Field(2, ge=1, le=8)
    context: int = Field(1024, ge=512, le=4096)
    max_tokens: int = Field(256, ge=32, le=384)
    timeout: int = Field(90, ge=5, le=300)
    retention: int = Field(1000, ge=1, le=10000)
    logging: bool = True


def read_settings():
    path = env.state / "settings.json"
    return (
        Settings.model_validate_json(path.read_bytes()) if path.exists() else Settings()
    )
