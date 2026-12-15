# REKOA Gate 2 — v0.3.0

Synthetic documentary authorization core, not a safety-certified system. No real RATP Dev procedures, OT links, external network, LLM, or operational commands.

## Windows PowerShell

```powershell
cd C:\Projects\rekoa_gate2_v0.3.0
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe tools\verify_package.py --manifest manifest.json
.\.venv\Scripts\python.exe tools\verify_gate.py --gate 2 --root . --out evidence/local/gate2.json
Write-Host "Exit code: $LASTEXITCODE"
Get-Content evidence/local/gate2.json -Raw
Get-Content evidence/local/decision_trace.json -Raw
```

Python 3.12–3.13; no external dependencies. No Docker/npm operations for G2. Existing G0 and G1 operator reports are carried as reported evidence, not independently re-executed environment checks; their 79 unit tests are rerun. Manifest hashes are frozen.

## Design

- `packages/domain/decision.py`: `DecisionEngine` filters current published documents by asset, scope, mode and roles; evaluates mandatory predicates using confirmed evidence, ranks only allowed useful checks; blocks contradictions; checks corpus bytes and versions. Decision TTL is five minutes (proposed synthetic policy).
- `ControlledIncident` extends the unchanged G1 aggregate. It issues decisions from its own state; accepts only a decision ID issued by that instance, checks revision, actor, roles, entitlement, time, and current corpus before mutation. Check confirmations produce new confirmed evidence linked to their decision. A check is attempted once per context (conservative anti-loop policy).
- Guided review and outcome evidence are separate; `RESOLVED_VERIFIED` requires V1 explicitly confirmed and no conflicting outcome evidence. P01's only approved demonstration step is symbolic. P02 has no documented step. No real action can be inferred. `close_unverified` does not count as resolution.
- Escalation preparation only, not transmission; degraded-mode information is read-only for allowed roles. Normal guidance is blocked outside NORMAL mode. No real escalation route is assumed.
- `tools/decision_smoke.py`: runs D01–D12 against the development oracle, then A/B/A, stale decision refusal, fresh check, guided review, missing result refusal and verified synthetic result. Reserved T01–T24 remain untouched. Development oracle is NOT independent and is not a competitive benchmark.

## Limits and next gate

Pure evaluator is internal and accepts trusted snapshots; it is not an authorization API. In-memory actor grants are synthetic, not authenticated. Distinct READ/CHECK/GUIDE grants, durable decisions/audit, database transactions, concurrent access, full publication workflow and escalation receipt belong to later gates. No policy change can be made via this package at runtime; a changed corpus requires reloading/revalidation. No industrial validation. The ranking uses unknown predicates covered, effort rank, and stable ID; discrimination between multiple hypotheses is not calibrated or exercised with the single-check-per-procedure corpus. TTL, anti-loop and mode policy are provisional; guided reset requires reconfirmation. Audit chain is not tamper-proof storage.
