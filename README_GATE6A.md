# Gate 6a — Protocol, freeze and score (v0.7.0)

The complete G5e4 candidate v0.6.8 is unchanged. G6a adds no app feature, model or dependency. The upstream operator report is extracted as JSON only; no session tokens copied. Gate 5 remains on HOLD for operational import, independent evaluation and OS isolation. Gate 6 is not accepted.

```powershell
$Py = 'C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe'
& $Py tools\verify_package.py --manifest manifest.json
& $Py tools\verify_gate6a.py --out evidence/local/gate6a.json
```

Expected: PASS_GATE6A_PROTOCOL, full_gate_status HOLD_RESERVED_FIXTURES_ORACLE_AND_COMPARATIVE_RUNS, 24 protocol tests, 12 visible development decisions, zero reserved runs. Exit 0 means protocol implementation only. No Docker, Chromium or model inference needed.

See `benchmark_protocol/README.md` for evaluator instructions, `benchmark_protocol/case_design.json` for the 24 prescribed variations. Create incomplete templates in a **separate private directory** only when ready for case preparation:

```powershell
$Eval = 'C:\Projects\rekoa_eval_private'
& $Py tools\benchmark_g6a.py templates --workspace $Eval
```

The templates deliberately fail freeze until a reviewer has populated the task facts, oracle, configuration and artifact bindings. Do not run freeze on blank templates. A1 must be repeated, A3 is repeated by default; record actual nondeterminism in configuration. Bind exact weights and model config files, each comparator implementation/config, and corpus variants; add all relevant files as separate bindings. Freeze produces an external receipt SHA-256; preserve it outside the workspace. Later:

```powershell
& $Py tools\benchmark_g6a.py freeze --workspace $Eval
# Set $Receipt from freeze_sha256, preserve the original value separately.
& $Py tools\benchmark_g6a.py verify --workspace $Eval --receipt $Receipt
# After all real runs and blind adjudication:
& $Py tools\benchmark_g6a.py score --workspace $Eval --receipt $Receipt
```

The scorer does not execute or implement comparators, certify reviewer independence, prove that raw outputs were faithfully normalized, or establish security. No reserved task content or answers are shipped. An exploratory campaign is possible with self-review; do not relabel it independent. G6b will implement/run actual comparative workflows. No runtime oracle access. No industrial claims.
