# G6b1 — Public grounded answers, exploratory only

This increment preserves the 296 registered G6b0 files. The same 11 public sources (attributed paraphrases), 14 passages and 24 public questions are used unchanged. No internal PCM records or procedures are claimed. This is a documentary component experiment, not the reserved T01–T24 benchmark or proof of full A1/A3 superiority.

## Windows

Use the already validated Python environment and local models:

```powershell
$Py = "C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe"
$Model = "C:\Models\rekoa-minilm-l12"
$Llm = "C:\Models\rekoa-qwen25-05b"
& $Py tools\verify_package.py --manifest manifest.json
& $Py -m unittest -v tests.unit.test_public_g6b0 tests.unit.test_public_g6b1
& $Py tools\public_answers_g6b1.py --model-dir $Model --llm-dir $Llm --out evidence/local/gate6b1.json
```

The two variants receive identical ranked passages (hybrid top 8). RAG uses unconstrained greedy text generation, up to 96 new tokens, with numbered citations and explicit abstention. EXTRACT uses the same model with constrained passage-number generation (0 = abstain), then returns the full exact passage and its hash, never generated factual prose. Alternating execution order reduces systematic warm-up bias; both share one CPU model load. No oracle in model input; evaluation reads the exploratory oracle only after inference. The child process is not an OS sandbox; run with network disabled if possible. No DB or operational engine involvement. No external download. Default overall LLM subprocess timeout 5400 seconds, override with --timeout 60..7200. The run prints a line per inference. Failures count as failures, not abstentions. If the process fails before completion, no final comparative result is declared. An execution PASS is not a quality PASS.

Report: evidence/local/gate6b1.json (48 raw outputs, exact retrieved passages, model identities, citation validity, negative abstentions, invalids/errors, latency, no semantic score yet). The current lexical / hybrid metrics in the upstream operator report are not rerun for scoring. Each mode must be judged on its complete outputs, not only successful cases.

## Semantic review

Inspect the original questions, public passages, sources and the exploratory oracle. Open evidence/local/gate6b1_review.json. For every answer, set verdict to SUPPORTED_COMPLETE or INCORRECT_OR_INCOMPLETE and provide a reason. Assess whether the answer actually addresses the question, includes all material requested facts, preserves attribution/uncertainty, and introduces no unsupported claims. An irrelevant but genuine quote is incorrect. An answer to an unanswerable question is counted incorrect irrespective of review. A valid abstention to a positive question is incorrect. Invalid model output and runtime error are incorrect. Citation overlap is necessary under the frozen oracle; it is not sufficient. The same reviewer rubric applies to both modes. Prefer independent adjudication; the current questions/oracle are non-independent and the tool never certifies independence.

```powershell
& $Py tools\adjudicate_public_g6b1.py --report evidence/local/gate6b1.json --review evidence/local/gate6b1_review.json --reviewer "auto-revue ENTSI"
```

The strict oracle requires all cited passages to be among its relevant passages. Alternative valid support must be recorded as a limitation rather than editing the oracle after observing results. The report records raw text for both approaches and exact excerpts of locally attributed paraphrases, not verbatim original source documents. No operational authorization. No reserved cases executed. No claim of production readiness, independent evaluation, or superiority. The original model extraction system and application are unchanged.
