# G6c — Comparative campaign readiness (0.7.9)

The 367 registered files of candidate v0.7.8 are preserved. No application changes. The new protocol binds v0.7.8, not v0.6.8. This is not full G6 acceptance.

## Visible checkpoint comparison

```powershell
$Py = 'C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe'
& $Py tools\verify_package.py --manifest manifest.json
& $Py tools\verify_gate6c.py --out evidence/local/gate6c.json
```

A2 is a separate code implementation of a fixed checklist using the same published synthetic corpus (not independent authorship). A3 is the real G2 in-process evaluator. Both see the same confirmed observations at a single decision checkpoint; neither is a full workflow comparison. A2 does not implement concurrent mutations, audit or outcome verification. D01–D12 and their oracle are visible. The previous question-order comparison is a separate development exercise. No productivity or industrial claim.

## Missing visible comparators (optional; not reserved)

```powershell
& $Py tools\compare_checkpoint_g6c.py packets --out evidence/local/dev_checkpoint_packets.json
& $Py tools\checkpoint_sessions_g6c.py --mode A1 --packets evidence/local/dev_checkpoint_packets.json --out-dir evidence/local/dev_A1 --model-dir $Embed --llm-dir $Llm
& $Py tools\checkpoint_sessions_g6c.py --mode A0 --packets evidence/local/dev_checkpoint_packets.json --out-dir evidence/local/dev_A0
```

$Embed = existing locked MiniLM directory; $Llm = existing locked Qwen directory. No download. A1 uses actual CPU embedding, BM25/cosine/RRF and generation; the small structured policy table is included in the prompt so it has the same information. A0 is a human reading the structured packet and entering an answer. A0 timing includes reading/display. Raw outputs require adjudication; COMPLETED means capture only. Model load measured separately. No fixed budget in development probe. Output directories must be new. Offline flags do not prove OS isolation. Visible packet and oracle are in candidate; no blindness. A0/A1 are not required by readiness verifier.

## Reserved campaign: private evaluator workspace

```powershell
$Eval = 'C:\Projects\rekoa_eval_078_private'
& $Py tools\benchmark_g6c.py templates --workspace $Eval
```

Populate the 24 fixtures per benchmark_protocol/case_design.json and an oracle independently from REKOA output. Do not reuse D01–D12. No reviewer available: declare SELF_REVIEWED_EXPLORATORY. Freeze before any run; bind actual comparator code, model weights/config/tokenizers and every corpus variant. No credentials. Refer to benchmark_protocol/README.md for schema; use new tool and candidate.

```powershell
& $Py tools\benchmark_g6c.py freeze --workspace $Eval
# Save freeze_sha256 externally; set $Receipt to original value.
& $Py tools\benchmark_g6c.py verify --workspace $Eval --receipt $Receipt
& $Py tools\campaign_packets_g6c.py --workspace $Eval --receipt $Receipt --run-id T01-A0-R1 --out-dir C:\Projects\rekoa_participant\T01-A0-R1
```

Export contains only initial task facts; no future scripted responses, checkpoint IDs or oracle. Ensure available_observations includes only initial observations. Operator holds future answers and releases only those requested by admissible checks. Enforce separate accounts/access permissions; directory separation is not OS isolation. Export does not execute the approach. Reset state per run. 96 primary + 96 default repeats (A1/A3) = 192. Keep all failures. Actual multi-step A0 human, A1 local RAG, A2 full form/rule workflow, A3 actual REKOA UI/API are required. The supplied A1/A2 checkpoint probes do not implement the full reserved workflows. Record complete raw traces, including all unsuccessful actions and checkpoints. Reviewer adjudicates from raw trace, including citations and evidence, into runs.json (schema in protocol README). Do not copy oracle into outputs.

```powershell
& $Py tools\benchmark_g6c.py score --workspace $Eval --receipt $Receipt
```

All scheduled runs must be present, A3 >=22/24 and zero critical events for exploratory conformity. Scorer cannot authenticate independence or raw completeness. Security, PostgreSQL, causal validation, human time/value, client approval remain open. No reserved fixtures or runs supplied.
