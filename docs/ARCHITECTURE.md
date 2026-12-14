# Architecture and trust boundaries

```text
Browser → FastAPI → Pydantic ticket → one inference lock
                    ↓                        ↓
              SQLite metadata       llama.cpp on loopback
                                             ↓
Browser ← typed result ← strict JSON ← original model text

Private ZIP → bounded staging → SHA-256 store → read-only analytics
```

The backend serves a Vite production build with history fallback. App.tsx owns routing and responsive navigation. Dashboard.tsx covers overview and monitoring. Operations.tsx covers inference, settings, registry and API examples. Research.tsx covers frozen experiments. Shared query and display primitives live in shared.tsx. Local form state and TanStack Query suffice without a global store.

## Model lifecycle

The process manager validates artifact bytes on startup and reload. Only approved model IDs can be selected. It starts one CPU-only child with one slot, disables the web UI and context shifting, binds to 127.0.0.1 and supplies a process-local API key. Health checks verify the child, HTTP status and alias. Shutdown terminates the child and waits, with a kill fallback. An asynchronous lock serializes switching and generation. The original system and user messages go through the server template and tokenizer before chat completion. Oversized input is rejected. The [server interface](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) is separate from the public application contract.

Reported validation used greedy decoding with 256 new tokens and seed 42. The CPU equivalents use temperature zero and repeat penalty 1.0. A 1,024-token runtime context accommodates instructions plus output. This differs from the 512-token training maximum. No cross-runtime equivalence is assumed.

## Storage and isolation

artifacts.py rejects traversal, absolute paths, duplicate names, symlinks and excessive entry counts or sizes. It uses numbered temporary files and content-derived final names, checks common SHA-256 lists and dataset metadata, and preserves existing verified bytes. A local manifest records logical paths and source archives. Hash equality verifies integrity relative to a known reference. It cannot establish authorship of arbitrary imports. Only an operator should write to the store. Use a single importer at a time.

chapters.py checks the four original archives. experiments.py reads training, benchmark, merge and quantization reports and checks classification metrics against the individual records. The local CPU benchmark uses separate state files and a completion marker. Each dataset and prediction group remains associated with its original split. The legacy notebook reader is isolated. Only the dedicated synthetic benchmark persists model responses for analysis.

monitoring.py retains a bounded SQLite history. It records request IDs, UTC timestamps, model hashes, outcomes, elapsed times, optional token counts and speed, plus sampled resident memory. Quantiles use nearest rank over retained API requests, including failures. Throughput is the mean of reported generation speeds. Missing values remain null. Process memory is sampled at request start and is not peak memory. Invalid incoming bodies fail before inference instrumentation.

## Local threat model

This application assumes a trusted single-user workstation. Loopback, restricted browser origins, host validation and cross-site checks reduce exposure. The local API has no user authentication. Other local processes could access private records. Never expose it to a public network. Ticket text is transient, including invalid raw output returned to the caller. Clipboard copies, browser downloads and exports are under the operator's control. The startup scripts disable Uvicorn access logging. SQLite retention limits do not guarantee secure erasure.
