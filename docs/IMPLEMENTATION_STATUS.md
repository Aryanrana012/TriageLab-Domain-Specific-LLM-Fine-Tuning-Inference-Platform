# Chapter 7 implementation and verification

**13 December 2026 · Windows CPU deployment verified**

The local application serves the original fine-tuned Q4_K_M model. This checkpoint supersedes the earlier notebook recovery. The Windows application, historical results, local held-out evaluation, telemetry and production browser path have been exercised. Docker remains untested because Docker is unavailable on the machine.

## Recovery and discrepancies

All four original ZIPs in Downloads were hashed before and after import. Common members agreed. The importer registered 66 distinct files in %LOCALAPPDATA%\TriageLab\chapters, separate from the earlier notebook store. It checked path safety, SHA-256 values, reference splits, training and evaluation correspondence, adapter identity through merge and quantization, and the embedded GGUF template against the original Jinja bytes. The sources were not modified. See the [digest ledger](FINGERPRINTS.md).

The old notebook described a different adapter and GGUF. Its adapter hash was f14dd3a8c860bd8f2ee873cbffe61bc74297e16640c3dc0e6a8da047efe9e309 and its Q4 hash was 2549108e1a47e5b4c83142492310604e31b067815168104c6a0759d085c13b84. The original archives agree on the new adapter 88edb7c8…46cf1067 and GGUF 39fcedf9…24644f2a. The dataset and prompt matched. The actual training duration was 284.0591 seconds and best loss 0.756924 at step 46. The earlier 86% severity accuracy, 26% component match and 19% complete classification are superseded by 83%, 27% and 20% in the original LoRA GPU report. Fresh summary review is pending.

All 290 historical prediction rows were checked against their references. The application independently reproduced the reported classification scores and validity rates from these rows. The full prediction files replace the partial notebook tables. There are 784 v0.3 records and 100 v1.0 records. The 33 original test cases overlap by design.

## Real deployment

The production server and runtime were verified listening on 127.0.0.1 ports 8000 and 8091 respectively. The runtime uses the original template, prompt, temperature 0, seed 42, repeat penalty 1, output limit 256 and context 1024. Two physical cores, one inference slot, batch 256 and microbatch 128 fit the 7.9 GiB reference machine. The system is configured conservatively. No optimality claim is made.

A warm sequential pass processed all 100 held-out cases through FastAPI. All 100 distinct request IDs matched the SQLite metadata, with no raw input or output columns. The separate explicit benchmark stores synthetic predictions in the private logs/benchmarks directory. Metrics and the error CSV digest are in [CPU results](CPU_RESULTS.md). The 83 erroneous classification rows are available there as 20261213-233130-errors.csv and via the local Evaluation filters. Ordinary support requests store metadata only.

The original two schema failures recurred locally. TEST_0031 used Image Format Conversion as a category. TEST_EXT_0090 used File Upload and omitted summary. Both were valid JSON and rejected. All 12 Application Error references missed their category. Seven were labeled Other, two Authentication, one Performance and two invalid. TEST_0024 was downgraded from Critical to High. Summary correctness remains a separate risk even when classification is correct. The live dashboard includes the earlier unavailable-service check and separate playground calls, so its aggregate numbers differ from the 100-ticket report.

## Changes and verification

- backend/app/chapters.py and artifacts.py validate and activate the received archive set. experiments.py and analytics.py verify and separate the report sources. config.py, inference.py and main.py configure CPU execution, preserve token measurements on invalid outputs, and expose the local report separately.
- frontend/src updates cover all ten pages with the existing design. The playground selects the actual verified model. The historical training reader uses the complete logging history. Evaluation filters by model and split and exposes the actual invalid output. Quantization distinguishes single-case Kaggle CPU checks from the Windows regression. Monitoring shows the retained request window.
- scripts/chapters.ps1 imports originals. scripts/benchmark.py measures latency, speed and sampled RSS. scripts/report.py exports the error table and aggregate report. scripts/test_server.py provides a temporary test host with graceful Uvicorn shutdown.
- Backend Pytest passed 31 tests with one Starlette TestClient HTTPX deprecation warning. Ruff passed. Vitest passed five tests. TypeScript and Vite production compilation passed. All five Playwright tests passed in Edge. Tests verified the real API response, structured view, raw JSON, download, request ID, monitoring, registry, settings, dataset filters, charts, prediction drawer and navigation at 1440 and 390 pixels.
- The temporary Uvicorn host completed its shutdown lifecycle, reaped its model process and released both ports. The Windows production startup script then restored full readiness. The child shutdown uses process termination with a bounded wait. Docker and a fresh-machine install remain untested. FP16 and Q8_0 GGUF files were absent. Their archived single-case measurements do not support cross-variant local performance claims.
- No training, weight modifications, external model services, private source uploads or fabricated results were used. Deployment remains experimental and single-user.

## Commands

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\chapters.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
# In another terminal
.\.venv\Scripts\python scripts/benchmark.py
.\.venv\Scripts\python scripts/report.py
.\.venv\Scripts\python -m pytest backend/tests -q
.\.venv\Scripts\ruff check backend scripts
Push-Location frontend
npm.cmd test
npm.cmd run build
.\node_modules\.bin\playwright.cmd test --reporter=list
Pop-Location
~~~

The prepared installation only needs start.ps1 when stopped. For a new installation see [deployment](DEPLOYMENT.md). For the demo see [CS50](CS50_DEMO.md).
