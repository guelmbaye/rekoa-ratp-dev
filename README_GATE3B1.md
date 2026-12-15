# REKOA G3b1 v0.4.1 — Governed active corpus (synthetic only)

G3a was operator-validated on Windows/PostgreSQL 16.16; the supplied report is retained in evidence/upstream. G3b1 is an incremental slice, not full Gate 3. Original G3a factory and runner are regression fixtures; the supported `apps.api.main:from_env` now delegates to the governed API. `tools/manage_g3.py migrate` applies migration 001 plus 002; never run legacy commands against a real database. No data from RATP Dev, no OT connection.

## Windows verification

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe tools\verify_package.py --manifest manifest.json
.\.venv\Scripts\python.exe -m pip install -r requirements-g3.txt
.\.venv\Scripts\python.exe -m pip check
# Inspect the supplied script and verify the manifest before unblocking just this file if needed.
Unblock-File -LiteralPath .\tools\test_postgres_g3b1.ps1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\tools\test_postgres_g3b1.ps1
Write-Host "Exit code: $LASTEXITCODE"
Get-Content evidence/local/gate3b1.json -Raw
```

Script uses the G0 pinned image, random disposable container/password and loopback-only ephemeral port; no existing containers stopped. Local-only `python tools/verify_gate3b1.py` returns exit code 2 when all SQLite/regression tests pass, PostgreSQL still pending. Full G3b1 success requires both adapters; it returns HOLD_GATE3B2 for the larger gate. Use dedicated test data only.

## API and governance

Use dedicated PostgreSQL schema and local provisioning via `tools/manage_g3.py` as documented in G3a. Migrate before starting `python -m uvicorn apps.api.main:from_env --factory --host 127.0.0.1 --port 8765`. Provision distinct accounts with R-A and READ plus exactly one of AUTHOR, APPROVE, PUBLISH. Operators retain READ/CHECK/GUIDE. GET /knowledge and /knowledge/{version} show scoped review content only to those governance accounts. POST /knowledge/{version}/{submit|approve|publish|withdraw} takes expected_revision and reason. Author, approver, publisher must be distinct identities, even after reprovisioning. Candidate DEMO-P01-v3 is a prepackaged fictitious draft pinned by SHA-256. Publish supersedes v2 atomically. Withdraw is terminal; no republishing of retired versions. Every governance event increments the manifest revision (including submit and approve, conservatively invalidating decisions). No arbitrary upload, signature workflow or generic authoring UI in this increment. GET /documents?q=... and /documents/{version} only expose current published procedure/degraded-mode documents authorized for the actor's role. Literal lexical token matching; not PostgreSQL FTS yet. No dossier membership changes or raw audit export.

All active manifest checks and operational API calls run under the same DB transaction mutex. Old decisions and guidance cannot authorize a new command after a manifest change; retired check evidence is omitted from decision input, retained historically. New v3 includes the specific symbolic step DEMO-STEP-03 and CHK-03. No physical actions. Stored state can remain in a historic guided status until reset; GET exposes guidance_status separately (CURRENT, STALE_OR_NOT_AUTHORIZED, NOT_ACTIVE), and the command boundary refuses stale guidance. Explicit reset invalidates context. Existing closed outcomes remain historical, not silently recomputed. Hash chains detect inconsistencies, not a trusted DB administrator rewriting everything. TestClient ASGI, not real TCP; no production authorization identity integration, TLS, or offline package validation yet. Governance commands use optimistic revisions, not idempotency receipts; retry via review GET if response lost. The bootstrap catalog has previously synthetic published versions, not real approvals. G3b2 must complete incident evidence views, controlled sharing/export, directory and manual transfer acknowledgement; signed generic import and stronger policy checks remain deferred.
