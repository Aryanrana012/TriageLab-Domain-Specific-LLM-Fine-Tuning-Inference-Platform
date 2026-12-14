# TriageLab model card

## Identity and provenance

TriageLab adapts [Qwen/Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) to synthetic support-ticket triage. It started with pretrained instruction weights. The frozen base has 494,032,768 parameters. LoRA added 8,798,208 trainable parameters. The project identifies exports by their SHA-256 digests. The adapter hash recorded in Kaggle is `88edb7c8aae889cdaa5fac25c9ca819a84f81368d5b80f23becc43da46cf1067`. The local Q4_K_M hash is `39fcedf95c2764d0d87a76f0a7cb121993bb3f8909c7b2c306303ca524644f2a`. The GGUF chat template matches the original adapter template byte for byte.

## Intended use

Draft category, severity, affected component and a concise summary for human support staff. Review each output against the ticket. Use Unknown for unsupported component identification. Never rely on a JSON pass as evidence of correctness. Automated incident closure, paging, security determinations and decisions affecting customer access are out of scope.

## Training and evidence

Version 0.3 uses synthetic tickets split by incident family, with 721 training and 30 validation examples. Supervised assistant-token loss, rank 16, alpha 32, dropout 0.05, maximum sequence 512, configured learning rate 0.0002 and three epochs were recorded on Tesla T4. Best validation loss was 0.756924 at checkpoint 46. See [experimental notes](docs/EXPERIMENTS.md).

On 100 expanded held-out tickets, LoRA achieved 71% category accuracy, 83% severity accuracy, 98% schema validity and 20% complete classification. Critical recall was 4 of 5. Summary factuality remains unmeasured for this run. There is no calibrated confidence score or independent human evaluation.

## Windows Q4_K_M evaluation

Across 100 v1.0 tickets, category macro-F1 was 67.93% and severity macro-F1 was 91.91%. JSON validity was 100%, schema validity 98%, critical recall 4/5 and normalized component match 25%. Complete classification was 17% compared with 20% for the archived LoRA run. Exact four-field equality was 0%, which is sensitive to summary wording. Summary factuality has not been formally measured. One observed summary described blocking behavior where the expected record stated no functional impact. All 12 Application Error cases missed their expected category. These limitations rule out unattended triage.

## Deployment and risk

FP16, Q8_0 and Q4_K_M GGUF exports have historical size records. Q4_K_M is preferred for limited storage. See [measured Q4_K_M results](docs/CPU_RESULTS.md) for the held-out evaluation. Other quantized variants have only single-ticket archived smoke checks. Use x64 CPU-compatible llama.cpp, a single model and conservative context limits. The target machine has roughly 8 GB RAM. The benchmark samples resident memory at 200 ms intervals. Shorter spikes may be missed.

Repeated templates, limited categories and component-name shortcuts can exaggerate generalization. Urgency can be understated, particularly on unfamiliar incidents. Avoid sensitive data. Staff should review critical events independently and check for unsupported claims. Do not publish private logs or data exports.

## Attribution

The [Qwen base license](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/blob/main/LICENSE) is Apache-2.0. [llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE) uses MIT. Preserve the relevant notices when redistributing. No separate permission to redistribute the private dataset, adapter or derived binaries has been established.
