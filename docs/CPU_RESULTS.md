# Local CPU regression · 20261213-233130

One sequential pass over the 100 original held-out v1.0 tickets through FastAPI. The model was already warm. Each row counts once, including invalid output. The desktop was in ordinary use during measurement.

| Measurement | Observed |
|---|---:|
| model | Q4_K_M · local CPU |
| split | held-out |
| hardware | Intel64 Family 6 Model 61 Stepping 4, GenuineIntel |
| runtime | llama.cpp b13171 |
| average ms | 5001.513 |
| p50 ms | 4545.390 |
| p95 ms | 7218.277 |
| tokens per second | 14.526 |
| throughput samples | 100 |
| output tokens | 4335 |
| end to end tps | 8.667 |
| peak memory mib | 506.328 |
| backend peak mib | 78.465 |
| sample size | 100 |
| json validity | 100.000 |
| schema validity | 98.000 |
| complete classification | 17.000 |
| structured accuracy | 0.000 |
| underestimated | 4 |
| category accuracy | 70.000 |
| category macro f1 | 67.931 |
| severity accuracy | 92.000 |
| severity macro f1 | 91.913 |
| critical recall | 80.000 |
| component exact match | 25.000 |

Quality values are percentages. Complete classification uses category, severity and case/space-normalized component. Structured accuracy additionally requires an exact four-field dictionary match including summary wording. It does not measure factuality. Invalid results count against all three classification fields.

Latency is wall-clock HTTP time in milliseconds. Percentiles use nearest rank. Generation speed averages server-reported decode rates. End-to-end throughput divides all returned output tokens by total HTTP time. Peaks are process RSS sampled every 200 ms. These values exclude other desktop processes.

Settings were 2 threads, context 1024, output cap 256, temperature 0, seed 42 and repeat penalty 1.0.

## Coverage and errors

83 records had one or more classification errors. 4 predictions understated severity among schema-valid records. The counts below include overlapping mistakes.

- category errors · 30
- severity errors · 8
- affected component errors · 75

### Category

| Reference | Cases | Correct | Invalid |
|---|---:|---:|---:|
| Application Error | 12 | 0 | 2 |
| Authentication | 13 | 12 | 0 |
| Database | 12 | 9 | 0 |
| Network | 13 | 8 | 0 |
| Other | 12 | 7 | 0 |
| Payment | 13 | 13 | 0 |
| Performance | 13 | 12 | 0 |
| User Interface | 12 | 9 | 0 |

### Severity

| Reference | Cases | Correct | Invalid |
|---|---:|---:|---:|
| Critical | 5 | 4 | 0 |
| High | 39 | 37 | 0 |
| Low | 6 | 6 | 0 |
| Medium | 50 | 45 | 2 |

## Traceability

Run ledger SHA-256 `1225a75683c2cd88ce5e017f510ec65d1ed6192de30e10f75b02c63dae3991fb`.

Error CSV SHA-256 `e847c1917fdf76e9abc462be240bf320d67160c69daec2349517309e3729671c`.

Private output files are in the configured state directory under benchmarks/20261213-233130 with .jsonl, .meta and -errors.csv suffixes. The original data remains unchanged. Use Evaluation to inspect individual predictions and invalid outputs.
