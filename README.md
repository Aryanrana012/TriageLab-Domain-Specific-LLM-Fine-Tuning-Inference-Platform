# TriageLab

A local workspace for turning technical support tickets into a category, severity, affected component and short summary. It connects a fine-tuned Qwen model to a strict API and makes its strengths and failure cases inspectable. This is Chapter 7 of an AI engineering portfolio and CS50 project.

**Local deployment verified** — The original Q4_K_M export runs on the Windows CPU through a persistent llama.cpp process. The historical reader uses all four original Kaggle backups. See [local CPU measurements](docs/CPU_RESULTS.md) and [verification status](docs/IMPLEMENTATION_STATUS.md).

## Why this project exists

Support teams need a consistent handoff from free-form reports to structured records. Valid JSON alone is insufficient. The held-out LoRA run produced valid JSON in every case, yet matched the expected component only 27% of the time. TriageLab keeps the original response inspectable, rejects invalid records and leaves operational decisions to a reviewer.

## Workspaces

- Overview connects model development, hardware, benchmark quality and service health.
- Inference Playground accepts a ticket and shows structured fields, original output, JSON and metadata. Use copy or download to export a valid result.
- Dataset Explorer filters and exports frozen records. Training Analytics contrasts the intended and observed run.
- Model Evaluation shows comparisons, individual errors, confusion matrices and underestimated severity. Quantization Lab separates file size from process memory.
- Model Registry checks the imported hashes. Live Monitoring shows retained request outcomes and latency.
- API Documentation runs local GET requests. Settings controls model selection, threads, token limits, timeout and metadata retention.

## Quick start on Windows

Use 64-bit Python 3.13, Node 22.23 or compatible, npm and PowerShell. From the project root on a fresh checkout run

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

The setup step installs locked dependencies into the project, builds the frontend and installs a digest-checked llama.cpp Windows x64 CPU release. On the prepared machine only the second command is needed. Visit [the app](http://127.0.0.1:8000), [health](http://127.0.0.1:8000/health) or [Swagger](http://127.0.0.1:8000/docs). Stop the foreground process with Ctrl+C. See [deployment](docs/DEPLOYMENT.md) for development servers, Docker and troubleshooting.

## Recover experiments and enable inference

Only the original four chapter ZIPs are required for this run. Place chapter3_backup.zip through chapter6_backup.zip in Downloads. The following command checks the pinned archives, imports the contents, validates the adapter, frozen inputs, model and chat template, and activates Q4_K_M.

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\chapters.ps1
~~~

Restart the app or choose **Verify integrity & reload**. Windows stores private files in `%LOCALAPPDATA%\TriageLab\chapters` and runtime state under logs. Original archives are read-only. The earlier notebook represents a different run and stays isolated. [Deployment guide](docs/DEPLOYMENT.md)

## Architecture and technologies

React 19, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, Lucide and Recharts run in the browser. FastAPI, Pydantic, Uvicorn and HTTPX handle the API. A persistent llama.cpp process runs one CPU model. SQLite stores bounded metadata and psutil samples memory. No hosted model service, CUDA, PyTorch or training process is required. The historical reader stays independent of the live service. See [architecture](docs/ARCHITECTURE.md).

## Dataset, training and evaluation

The synthetic incident families were assigned to separate splits. Version 0.3 contains 721 training, 30 validation and 33 test records. The expanded v1.0 evaluation has the original 33 and 67 more held-out cases. The notebook used assistant-only supervised LoRA adaptation on a pretrained Qwen2.5-0.5B-Instruct base. The best checkpoint was merged into FP16 before conversion and quantization.

| Held-out measure, 100 synthetic tickets | Base | LoRA |
|---|---:|---:|
| Category accuracy | 19% | 71% |
| Severity accuracy | 39% | 83% |
| Category macro-F1 | 18.96% | 68.63% |
| Severity macro-F1 | 37.41% | 79.66% |
| Component match | 20% | 27% |
| Schema validity | 84% | 98% |
| Critical recall | 1/5 | 4/5 |
| Complete classification | 5% | 20% |
| Median generation time, Tesla T4 | 1.31275 s | 2.3899 s |

These are saved Kaggle outputs. Complete classification excludes the summary. Q4_K_M was 379.38 MiB compared with 948.10 MiB for FP16 GGUF. The [Windows benchmark](docs/CPU_RESULTS.md) separately reports measured quality, latency, generation speed and memory. Independent human validation is pending. See [experiments](docs/EXPERIMENTS.md) for evidence, limitations and regressions.

## Windows CPU results

The Q4_K_M deployment processed 100 held-out tickets with all eight reference categories and all four severity levels. Median HTTP latency was 4.55 seconds and P95 was 7.22 seconds. Generation averaged 14.53 tokens/s. Sampled runtime RSS peaked at 506.33 MiB. JSON validity was 100%, schema validity 98%, category accuracy 70%, severity accuracy 92% and component match 25%. Only 17 tickets matched all three classification fields.

**Failure to watch** — Zero of 12 Application Error tickets were correctly categorized. One of five Critical incidents was downgraded. A valid schema does not guarantee a grounded summary. Require manual review and avoid automatic incident routing. [Error analysis](docs/CPU_RESULTS.md) · [Verified fingerprints](docs/FINGERPRINTS.md)

## API and verification

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/api/v1/triage -Method Post -ContentType application/json -Body '{"ticket":"Checkout times out for every customer."}'
```

A missing model returns 503. [API reference](docs/API.md) describes strict validation and failures.

```powershell
.\.venv\Scripts\python -m pytest backend/tests -q
.\.venv\Scripts\ruff check backend scripts
Push-Location frontend
npm.cmd test
npm.cmd run build
# With the app running and Microsoft Edge installed
.\node_modules\.bin\playwright.cmd test
Pop-Location
# Only when health reports ready
.\.venv\Scripts\python scripts/regression.py
.\.venv\Scripts\python scripts/regression.py --full
```

Keep the lockfiles, archive digests, input fingerprints, exact runtime build and settings with each evaluation. A changed token budget or runtime may change the output. The [model card](MODEL_CARD.md) and [demo outline](docs/CS50_DEMO.md) describe responsible use.

## Development disclosure

OpenAI Codex assisted with the Chapter 7 architecture, implementation, verification of the original archive reports, testing and documentation. The supplied Kaggle experiments predate this application. The development assistant did not retrain the model or independently score generated summaries. Review the code and follow the course's current attribution requirements before submission.
