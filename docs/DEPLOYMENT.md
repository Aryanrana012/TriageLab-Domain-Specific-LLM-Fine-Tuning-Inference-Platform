# Local deployment

## Windows

The reference machine has Python 3.13.2, Node 22.23.2, npm 10.9.8, AMD64 with AVX2 and four logical cores, and 7.9 GiB of physical RAM. The official [llama.cpp b13171 build](https://github.com/ggml-org/llama.cpp/releases/tag/b13171) reported commit 88405c1af. The installed Windows CPU archive digest is `5d91f747a77f5418ba825ec7f6b7a51c31fdbada720a51ad6ba3c3982525fbef`. The setup script checks the GitHub release digest and refuses to replace a runtime directory.

Run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1` once from the root. Run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start.ps1` thereafter. The execution policy flag only affects that process. For development run scripts/backend.ps1 and scripts/frontend.ps1 in separate shells. Vite proxies API traffic from 127.0.0.1:5173 to port 8000. The built site needs only FastAPI.

Copy .env.example to .env to change the storage roots, runtime executable or loopback port. Keep all DLLs with llama-server.exe. Avoid network drives and synced folders for private files. Use a single server worker. If the CPU build cannot start, verify architecture and run `.\runtime\llama-server.exe --version` before selecting a compatible trusted build. The registry only launches a configured executable. Never set it to an archive member.

## Original chapter recovery

The [private backup](https://www.kaggle.com/datasets/aryanrana01/llm-triage-model-backup) contains four chapter archives. Keep their original names. Run this once from the repository root.

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/chapters.ps1 -Folder "$HOME\Downloads"
~~~

The source hashes are pinned in backend/app/chapters.py. A mismatch aborts the import. Keep other runs in separate stores. The Windows default is %LOCALAPPDATA%\TriageLab\chapters. The legacy notebook reader now uses a separate notebook-legacy store. The importer will not launch new weights based on filename alone. It validates the model, adapter, held-out data, frozen instructions and reported hashes before approval. The generic scripts/import.ps1 --inspect command is available for new layouts. Avoid running parallel imports.

Start scripts/start.ps1. Verify /health reports backend, runtime, artifact, verified and ready. If loading fails, check the CPU build and companion DLLs, the private manifest, process memory, and availability of ports 8000 and 8091. The first request can be slower as the OS loads model pages. The host limits work to one slot, two CPU threads, prompt batch 256, microbatch 128 and 1,024 context tokens. Do not increase concurrency on an 8 GB laptop.

## Reproduce the regression

In another PowerShell, with the API idle and the original model active, run

~~~powershell
.\.venv\Scripts\python scripts/regression.py
.\.venv\Scripts\python scripts/benchmark.py
.\.venv\Scripts\python scripts/report.py
~~~

The first command is a smoke request. The benchmark runs all 100 tickets serially and stores only synthetic evaluation data in the private state directory under benchmarks. It records outputs and failure details explicitly for this experiment. User requests are excluded from these files. Do not switch models or reload during a run. Only a completed run with matching model and dataset IDs is eligible. The report command refreshes docs/CPU_RESULTS.md and writes a private error CSV. Restart the app or reload through Registry to refresh historical analytics. For a quick count without a prediction file use scripts/regression.py --full. Its nonzero exit flags invalid responses.

## Docker CPU

Use a Linux llama-server binary and matching shared libraries built for Debian Bookworm x86_64 under runtime-linux. Make the binary executable and readable by UID 10001. Windows DLLs cannot be used in Linux. The Docker build context is allowlisted. The model store is a read-only volume. On Windows with Docker Desktop run

```powershell
$env:TRIAGE_DATA = "$env:LOCALAPPDATA\TriageLab\chapters"
docker compose up --build
```

The container publishes only 127.0.0.1:8000. Keep the default private Compose network and avoid external proxies. Port 8091 is internal loopback. The named state volume persists settings and metadata. Stop with docker compose down. The container health check covers API availability, independently of inference readiness. Docker was unavailable for verification here.
