# REST reference

Base URL `http://127.0.0.1:8000`. See [/docs](http://127.0.0.1:8000/docs) and [/openapi.json](http://127.0.0.1:8000/openapi.json) for generated schemas. Application API paths below start at /api/v1 except /health. Use JSON content type for writes. Responses carry X-Request-ID. Paginated reads accept page from 1 and size from 1 to 200, and return items, total and page.

| Method | Path | Meaning |
|---|---|---|
| GET | /health | API availability, process, model integrity, readiness, hardware |
| GET | /overview | Health, counts, historical reports and import warnings |
| POST | /triage | One nonblank ticket, maximum 4,000 characters plus token budget |
| GET | /models | Imported manifest including non-model files |
| GET | /models/{model_id} | One GGUF by SHA-256 |
| POST | /verify | Send {} to rehash assets and restart the child |
| GET | /metrics | Retained live aggregates |
| GET | /requests | Paginated metadata, newest first |
| GET | /training | Named historical training reports |
| GET | /benchmarks | Recorded results, optional split |
| GET | /benchmarks/local | Latest completed CPU regression or null |
| GET | /benchmarks/predictions | Paginated records by model, split, correct and source (historical by default, local for the laptop run) |
| GET | /datasets | Split counts and quality checks by version |
| GET | /datasets/records | Paginated rows by q, version, split, category, family and severity |
| GET | /quantization | Historical formats, sizes and comparison fields |
| GET, PUT | /settings | Read or replace runtime options. GET first to preserve existing values |

## Illustrative use

```python
import httpx
client = httpx.Client(base_url="http://127.0.0.1:8000", timeout=100)
print(client.get("/health").json())
r = client.post("/api/v1/triage", json={"ticket": "The checkout gateway times out."})
print(r.status_code, r.json())
```

A successful result includes prediction, raw and details. The prediction contains exactly category, severity, affected_component and summary. Category is one of Authentication, Payment, Performance, Network, Database, User Interface, Application Error and Other. Severity is Critical, High, Medium or Low. Empty strings, malformed JSON, duplicate keys, nonfinite constants and extra fields fail validation. A schema pass does not verify facts.

Illustrative failure payload

```json
{"request_id":"<id>","error":"unavailable","message":"Verified GGUF unavailable","raw":null,"details":{"status":"unavailable","latency_ms":null}}
```

Details abbreviated above. Invalid model output returns the original text to the requester only. Failures include 403 cross-site, 404 unknown model, 409 integrity conflict, 415 wrong content type, 422 invalid request or context overflow, 429 busy, 502 invalid output or protocol, 503 unavailable and 504 timeout.

Allowed settings are model_id, threads (1–8), context (512–4096), max_tokens (32–384), timeout in seconds (5–300), retention in rows (1–10000) and logging (boolean). Changing retention prunes history immediately. No HTTP endpoint accepts a filesystem path or shell command.
