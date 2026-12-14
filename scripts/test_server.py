"""Local smoke-test host with explicit lifespan shutdown on a private stop file."""

import asyncio
import sys
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.config import env
from app.main import app


async def run():
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=8000, access_log=False)
    )
    marker = env.state / "finish-smoke"
    task = asyncio.create_task(server.serve())
    while not task.done():
        if marker.exists():
            marker.unlink()
            server.should_exit = True
            break
        await asyncio.sleep(1)
    await task


if __name__ == "__main__":
    asyncio.run(run())
