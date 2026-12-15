# REKOA G3b2 — v0.4.2 (DEMO ONLY)

Read this file first. Prior READMEs and entrypoints are retained byte-for-byte as regression fixtures. Supported API: `apps.api.workspace:from_env` (factory). Do not deploy in real PCM operations. No external or industrial connections. This release adds migration 003 and does not change any registered G3b1 file.

## Validate (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe tools\verify_package.py --manifest manifest.json
.\.venv\Scripts\python.exe -m pip install -r requirements-g3.txt
.\.venv\Scripts\python.exe -m pip check
# Inspect tools/test_postgres_g3b2.ps1, verify integrity, then unblock only this script if trusted.
Unblock-File -LiteralPath .\tools\test_postgres_g3b2.ps1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\tools\test_postgres_g3b2.ps1
Write-Host "Exit code: $LASTEXITCODE"
Get-Content evidence/local/gate3b2.json -Raw
```

Local test without PostgreSQL: `python tools/verify_gate3b2.py` (exit 2 on successful local tests; not a full gate pass). The full test script uses the previously validated PostgreSQL image, a disposable container and a random loopback port. Do not use a production database as REKOA_TEST_POSTGRES_DSN. Expected 114 domain + 94 SQLite + 94 PostgreSQL test executions = 302. PASS_GATE3B2 / PASS_GATE3 requires all suites on the target PostgreSQL backend and upstream evidence integrity.

## Service setup (only a dedicated synthetic database)

Set REKOA_DATABASE_URL to the disposable development DB. Run `python tools/manage_workspace.py migrate` (001–003); provision local accounts using `python tools/manage_g3.py provision --actor AGENT-A --roles R-A --grants READ CHECK GUIDE`. Tokens are secrets. Run `python -m uvicorn apps.api.workspace:from_env --factory --host 127.0.0.1 --port 8765`. Prior `apps.api.main` and `apps.api.governed` factories omit G3b2 routes; do not use them for the current workspace.

Local admin only: `python tools/manage_workspace.py grant --incident INC-1 --actor AGENT-B --permission SUMMARY`; revoke with `revoke`. Grant EXPORT only to owner. Grants bound to current entitlement revision. Sharing gives access to minimal metadata only; no raw report, evidence, historical decision, write or export. Owner retains G3a/G3b1 APIs. No real multi-agent assignment or ownership transfer yet.

## New routes (Bearer, JSON, no-store)

- GET /workspace/incidents — stable first 100 authorized summaries (no cursor yet).
- GET /workspace/incidents/{iid} — owner or explicit summary grant.
- GET /workspace/incidents/{iid}/evidence — owner only. Historical projection; current authorized source versions only, DEMO boolean observations, confirmation status/time; restricted rows counted, not returned. No reusable decision IDs, raw report, free text, actor identifiers or file attachments. No claim of a complete forensic export.
- POST /workspace/incidents/{iid}/export — owner + explicit EXPORT grant. Body `{ "expected_revision": 2 }`. Returns `data`, `sha256` (canonical JSON digest) and `audit_digest`; export is local JSON, not an authorization; no transport. Each successful request is audited independently.
- GET /workspace/directory — fictitious role-scoped entries with source hashes; `reachable:false`, no validated routing or real contacts.
- POST /incidents/{iid}/escalations — existing G2 prepare command, never sends. POST /workspace/incidents/{iid}/transfer-preview with `expected_revision`, `target_role` — exact digest of current prepared dossier. POST /workspace/incidents/{iid}/transfer with those fields plus `dossier_digest`, `attested:true`, and Idempotency-Key header. Only CHECK owner, matching preparation, current revision, same actor/entitlement and corpus, unexpired, allowed target. Successful synthetic attestation yields ESCALATED and `delivery_verified:false`. No automatic transmission, no real delivery verification.

Workspace audit events and incident mutations are atomic under the shared transaction lock. Hash chains detect tested changes, not administrator rewriting or truncation without independent anchoring. The grants are trusted local-admin configuration, not a production IAM solution. PostgreSQL test execution is required on operator machine; local environment uses SQLite. No production approval, independent benchmark, real corpus import, full audit anchoring, TLS or isolated release validated. Remaining G4–G7 are unchanged.
