# Experimental evidence

## Source ledger

The four chapter ZIPs supersede the separate notebook reconstruction. All common members match across chapters. The archived adapter begins with 88edb7c8 and the GGUF begins with 39fcedf9. The earlier notebook reported f14dd3a8 and 2549108e respectively. Its 199.1096-second training time, validation loss of 0.754057, summary scores and held-out severity results belong to that earlier run. They are excluded from deployed analytics.

The current adapter digest agrees across adapter_integrity, evaluation_config, merge_report, quantization_config and quantization_report. Training duration, step count, best epoch and validation loss align with the final report. The adapter and merged FP16 validation quality agree. Each historical prediction was matched to the corresponding frozen ticket and expected output, then JSON and schema flags, label accuracy, macro-F1 and complete classification were aggregated and checked against the reports. The two historical held-out schema failures are TEST_0031 and TEST_EXT_0090. [Fingerprint ledger](FINGERPRINTS.md)

## Dataset checks

The importer verifies all three formatted split hashes against dataset_metadata.json. The original v0.3 split includes 721 train, 30 validation and 33 test records. The expanded test contains 33 existing and 67 new scenarios. The original file matches the previously reconstructed held-out digest. The deployed store reads the original JSONL files.

The API returned 784 and 100 rows respectively, with no within-version duplicate ticket text after trimming and case folding. Combined counts include 33 shared test tickets. Incident families did not cross splits. This check does not detect semantic paraphrases. Other is absent from validation, the severity phrases repeat and component names may provide shortcuts. The dataset documentation records AI assistance. Independent human verification remains pending.

## Fine-tuning

Qwen2.5-0.5B-Instruct was adapted with assistant-only LoRA SFT on Tesla T4. LoRA used rank 16, alpha 32, dropout 0.05 and q/k/v/o attention projections plus gate/up/down MLP projections. The configured scheduler was cosine with learning rate 0.0002, sequence limit 512 and 3 epochs. There were 494,032,768 frozen parameters plus 8,798,208 trainable parameters, or 1.7497% of the combined model.

Trainer retained a batch size of 4 after a single-GPU correction. Configured batch size was 2. With accumulation 8, effective batch rose from 16 to 32. Planned 138 updates became 69. The run took 284.0591 seconds. The best validation loss was 0.7569242119789124 at epoch 2, checkpoint 46. The archive records seven training loss and learning rate samples including step 1 and the last logging interval, plus validation losses 0.775216, 0.756924 and 0.774195 at steps 23, 46 and 69. Training peak memory was not recorded.

## Quality and limitations

The 30-case validation comparison shows category macro-F1 moving from 15.82% to 60.92% and severity macro-F1 from 43.89% to 72.67%. Four LoRA severity estimates were too low. Critical recall in validation was 1/4. The archive marks summary scoring pending fresh review. Independent human validation is pending.

The explorer uses 30 base, 30 LoRA and 30 merged FP16 validation records and 100 each for base and LoRA held-out evaluation. Component accuracy uses case folding and whitespace normalization. Complete classification requires category, severity and component. Structured accuracy is strict four-field equality including the exact summary. It is separate from factuality. Invalid outputs count as misses and are shown in the matrices.

On 100 synthetic held-out tickets, category accuracy rose from 19% to 71%, severity accuracy from 39% to 83%, and critical recall from 20% to 80% on five cases. JSON validity rose from 84% to 100%, schema validity from 84% to 98%. LoRA component accuracy reached 27% and complete classification 20%. The T4 P95 rose from 1.60054 to 2.902375 seconds. Throughput fell from 33.684 to 16.893 tokens/s. GPU memory may include residual allocations. Local CPU results are in [a separate report](CPU_RESULTS.md).

## Quantization

Merged FP16 validation matched LoRA classification metrics. Structured output agreed in 29/30 cases. The tokenizer configuration needed a compatibility normalization during conversion. The conversion report identifies llama.cpp commit d6affb538d63b02a8d7166b8a0ff3a1add18d522. The deployment runtime is a different build.

| Format | File MiB | Reduction from FP16 |
|---|---:|---:|
| FP16 | 948.10 | Reference |
| Q8_0 | 506.47 | 46.58% |
| Q4_K_M | 379.38 | 59.99% |

Only Q4_K_M is included locally. The archive contains one successful CPU smoke test per variant. The smoke results establish single-input compatibility only. Neither FP16 nor Q8_0 can be benchmarked on this laptop without its file. The merged FP16 GPU validation run is separate from FP16 GGUF.

## Import contracts

Use versioned directories such as dataset_v0.3 and heldout_v1.0. JSONL rows accept ticket and output or chat messages. Include id, split and incident_family. The loader coalesces matching raw and formatted records. Prediction JSONL names contain predic. Use model, split, id, ticket, expected and predicted. Training JSON can supply log_history entries with epoch, step, loss, eval_loss and learning_rate. Benchmark and quantization JSON accept arrays or a results wrapper with model or variant, split, hardware and runtime. Use percentage points for quality, p50_ms and p95_ms for latency, tokens_per_second for throughput and file_size_mib or peak_memory_mib for sizes. Preserve original files when normalizing a new layout. See backend/app/recovery.py for the specific notebook adapter.
