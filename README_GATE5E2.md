# REKOA v0.6.6 — Persistent Local Inference Worker
Synthetic, non-operational. Same G5e1 UI, G2, sources and human-review logic.
Only previous registered file changed: packages/extraction/local_llm.py (optional persistent mode; default cold preserved).

## Run
Reuse G5b2 Python environment and existing locked Qwen and MiniLM. Verify package first.
`python tools/verify_gate5e2.py` runs local suites and fixture HTTP; exit 2 means HOLD.
`python tools/verify_gate5e2.py --llm-dir C:\Models\rekoa-qwen25-05b` also runs real worker and development evaluation plus SQLite browser.
Run `tools/test_postgres_g5e2.ps1 -LlmDir ... -Image ... -Python ...` for full test (disposable database).
`python tools/serve_pcm_5e2.py --llm-dir ... --model-dir ... --port 8765` serves the unchanged G5e1 UI with persistent Qwen.
Stop old demo; do not share session tokens.

## Worker
A child loads locked weights once. One request at a time, bounded JSON pipe frames, request IDs, exact identity validation, explicit CPU, no DB credentials in child environment. On failure or timeout the child is terminated, the request fails closed and manual path remains available; a subsequent explicit request starts a fresh process. The probe verifies same PID and consecutive counters across three requests, then kills the child and tests restart. A normal server exit closes the child. This is NOT an OS security sandbox; hard isolation and egress controls are deferred.

## Evaluation
24 authored development cases in tests/fixtures/evaluation/g5e2_development.json, frozen by manifest before real execution; not an independent holdout. Identical candidate gate for rule baseline and LLM; misses at candidate stage count as false negatives, even if no model invocation. Compare case exact match, micro precision/recall, false positives and negatives, runtime errors and latency. No accuracy PASS or claim of superiority; report results before any tuning. G6 independent oracle remains reserved. No operational claims or actual RATP Dev corpus.
The actual interface uses the G5e1 regression test on both stores; report retains its original check names. Full G5 remains HOLD pending ingestion, independent evaluation and OS isolation. Manual UX review remains open.

## Hotfix 1
The Windows report failed at the real worker probe with only ValueError. Root cause is not established. The child now reserves a dedicated binary stdout stream for JSON frames, redirects other stdout to stderr, and reports bounded, sanitized stage/type/code failures. The parent distinguishes EOF, invalid frame and malformed JSON. Run `python tools/probe_g5e2_worker.py --llm-dir ...` before the full verifier. No dataset, model weights, decision rules or acceptance criteria changed. 20 worker tests instead of 16. A successful isolated probe is not full Gate 5e2 acceptance.


## Hotfix 2 — Windows venv PID binding
Direct CPython base interpreter launch with the explicit venv launcher variable, preserving environment allowlist and strict model/PID checks. First run `tools/probe_g5e2_worker.py --runtime-only`, then `--llm-dir` with the existing model. 25 worker tests; Windows and real Qwen remain operator validations. The development evaluation dataset is unchanged.
