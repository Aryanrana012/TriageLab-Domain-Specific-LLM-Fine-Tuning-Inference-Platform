# TriageLab · three-minute CS50 demonstration

Before recording, start the local app, confirm all five health flags, and run a single warm-up. Use only synthetic examples. Keep the private archive and user paths off camera.

**0:00–0:20 · Problem**  
Open Overview. Show the small LoRA training share, the verified deployment and the split between saved Kaggle experiments and local CPU results. Explain why a consistent record helps a human triage a support queue.

**0:20–0:55 · Real inference**  
Open Inference Playground. Load Payment, run it live and point out the category, severity, component and summary. Switch to raw output and request details. Compare the summary to the ticket. Explain that strict validation rejects malformed results and cannot establish factual accuracy.

**0:55–1:20 · Data**  
Open Dataset Explorer. Choose version 1.0 and Critical. Show the five cases and open a record. Explain incident-family separation, synthetic data and why the 33 original test tickets are included in the 100.

**1:20–1:45 · Training**  
Show the three validation losses and checkpoint 46 at epoch two. Explain the actual batch of four, accumulation of eight and 69 optimizer steps. The pretrained base remained frozen.

**1:45–2:20 · Evaluation**  
In Model Evaluation, compare the Kaggle base and LoRA scores. Then focus on the separate local regression. Contrast 98 valid schemas with 17 complete classifications. Show the Application Error row in the confusion matrix and an incorrect prediction. Explain why the Critical-to-High mistake on TEST_0024 matters.

**2:20–2:40 · Quantization**  
Compare FP16 at 948.10 MiB with Q4_K_M at 379.38 MiB. Point out that only Q4_K_M was available on the laptop and that sampled resident memory differs from file size.

**2:40–3:00 · Operations**  
Open Monitoring and match the new request ID. Explain that SQLite keeps metadata only. Close with the warm-run median of 4.55 seconds and the need for independent review of labels and summaries before deployment in a real support queue.
