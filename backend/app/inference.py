import asyncio
import logging
import os
import platform
import secrets
import subprocess
import threading
from contextlib import suppress

import httpx
import psutil

from .artifacts import inventory
from .config import env, read_settings
from .schemas import Failure, Health, parse


def rss(pid):
    with suppress(psutil.Error):
        return round(psutil.Process(pid).memory_info().rss / 1048576, 1)


class Runtime:
    def __init__(self):
        self.settings = read_settings()
        self.assets = []
        self.process = None
        self.lock = asyncio.Lock()
        self.url = f"http://127.0.0.1:{env.port}"
        self.reason = "No verified model"
        self.prompt = ""
        self.key = secrets.token_hex(32)
        self.changing = threading.Event()

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.process = None

    def start(self):
        self.changing.set()
        try:
            self._start()
        finally:
            self.changing.clear()

    def _start(self):
        self.stop()
        self.assets = inventory(True)
        s = self.settings
        available = [
            a for a in self.assets if a.kind == "model" and a.intact and a.approved
        ]
        if not s.model_id and available:
            s.model_id = min(available, key=lambda a: a.variant != "Q4_K_M").sha256
        chosen = next((a for a in available if a.sha256 == s.model_id), None)
        if not chosen:
            self.reason = "Verified GGUF unavailable"
            return
        files = {a.kind: a.path for a in self.assets if a.approved and a.intact}
        if not {"prompt", "template"} <= files.keys():
            self.reason = "Frozen instructions unavailable"
            return
        self.prompt = files["prompt"].read_bytes().decode()
        if not env.executable.is_file():
            self.reason = "llama-server unavailable"
            return
        cmd = [
            str(env.executable.resolve()),
            "-m",
            str(chosen.path.resolve()),
            "--alias",
            s.model_id,
            "--host",
            "127.0.0.1",
            "--port",
            str(env.port),
            "-ngl",
            "0",
            "-t",
            str(s.threads),
            "-c",
            str(s.context),
            "-np",
            "1",
            "--jinja",
            "--chat-template-file",
            str(files["template"].resolve()),
            "-tb",
            str(s.threads),
            "-b",
            "256",
            "-ub",
            "128",
            "--no-webui",
            "--no-context-shift",
            "--no-warmup",
        ]
        try:
            self.process = subprocess.Popen(
                cmd,
                env={**os.environ, "LLAMA_API_KEY": self.key},
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            self.reason = "Waiting for llama.cpp"
        except OSError:
            self.reason = "Could not launch llama-server"

    async def health(self):
        ready = running = False
        s = self.settings
        model = next(
            (a for a in self.assets if a.kind == "model" and a.sha256 == s.model_id),
            None,
        )
        proc = self.process
        alive = proc and proc.poll() is None
        reason = self.reason
        if alive:
            try:
                async with httpx.AsyncClient(
                    base_url=self.url,
                    headers={"Authorization": "Bearer " + self.key},
                    timeout=1,
                    trust_env=False,
                ) as c:
                    running = (await c.get("/health")).is_success
                    models = (await c.get("/v1/models")).json()["data"]
                    ready = running and any(m["id"] == s.model_id for m in models)
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                pass
        elif self.process:
            reason = "llama-server exited"
        exists = bool(model and model.path.is_file())
        verified = bool(exists and model.intact and model.approved)
        ready = bool(
            ready and verified and not self.changing.is_set() and self.process is proc
        )
        return Health(
            runtime=running,
            artifact=any(a.kind == "model" and a.path.is_file() for a in self.assets),
            verified=verified,
            ready=ready,
            message="Ready" if ready else reason,
            model_id=s.model_id,
            backend_mb=rss(os.getpid()),
            runtime_mb=rss(proc.pid) if alive else None,
            cpu=platform.machine() + f" · {psutil.cpu_count()} logical cores",
            ram_gb=round(psutil.virtual_memory().total / 2**30, 1),
        )

    async def predict(self, ticket):
        s = self.settings
        messages = [
            {"role": "system", "content": self.prompt},
            {"role": "user", "content": ticket},
        ]
        try:
            async with (
                asyncio.timeout(s.timeout),
                httpx.AsyncClient(
                    base_url=self.url,
                    headers={"Authorization": "Bearer " + self.key},
                    timeout=s.timeout,
                    trust_env=False,
                ) as c,
            ):

                async def post(path, **data):
                    return (await c.post(path, json=data)).raise_for_status().json()

                prompt = (await post("/apply-template", messages=messages))["prompt"]
                tokens = (
                    await post(
                        "/tokenize",
                        content=prompt,
                        add_special=False,
                        parse_special=True,
                    )
                )["tokens"]
                if len(tokens) + s.max_tokens > s.context:
                    raise Failure(
                        422,
                        "budget",
                        "Ticket exceeds the context budget. Shorten it or increase context.",
                    )
                response = await post(
                    "/v1/chat/completions",
                    messages=messages,
                    model=s.model_id,
                    max_tokens=s.max_tokens,
                    temperature=0,
                    seed=42,
                    repeat_penalty=1.0,
                    stream=False,
                )
                raw = response["choices"][0]["message"]["content"]
                if not isinstance(raw, str):
                    raise TypeError()
                usage = response.get("usage", {})
                timings = response.get("timings") or {}
                measured = {
                    "input_tokens": usage.get("prompt_tokens"),
                    "output_tokens": usage.get("completion_tokens"),
                    "tokens_per_second": timings.get("predicted_per_second"),
                }
                try:
                    prediction = parse(raw)
                except (ValueError, RecursionError):
                    failure = Failure(
                        502,
                        "invalid_output",
                        "Model output failed strict validation",
                        raw,
                    )
                    failure.usage = measured
                    raise failure
                return prediction, raw, measured
        except (httpx.TimeoutException, TimeoutError):
            raise Failure(504, "timeout", "Inference timed out")
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            logging.getLogger(__name__).warning("Runtime protocol error")
            raise Failure(502, "protocol", "Invalid runtime response")
