# REKOA G3a v0.4.0 — Transactional application core

Synthetic documentary prototype only. G0–G2 remain intact; the original README and pyproject describe G2, not this increment. This is not a production server. G3a uses a database-backed aggregate with revision history, separate audit rows, decision persistence, owner-only incident access, opaque revocable bearer sessions and independent READ/CHECK/GUIDE grants. PostgreSQL 16 is the target; SQLite is exclusively a test adapter. The global transaction mutex intentionally serializes all operations for this small prototype. It is not a scalability claim. The database is trusted: hashes detect inconsistency, not a privileged attacker rewriting the database. No arbitrary caller-provided actor, decision payload, timestamp, or OT action is accepted.

## Windows validation (PowerShell)

Extract in `C:\Projects\rekoa_gate3a_v0.4.0`. Use a new venv. Installing development dependencies needs Internet unless wheels are already cached. The four top-level requirements are pinned, not a complete hashed dependency lock. No runtime network beyond database access is required. Do not use production credentials or expose this prototype to the Internet.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe tools\verify_package.py --manifest manifest.json
.\.venv\Scripts\python.exe -m pip install -r requirements-g3.txt
.\.venv\Scripts\python.exe -m pip check
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\tools\test_postgres.ps1
Write-Host "Exit code: $LASTEXITCODE"
Get-Content evidence/local/gate3a.json -Raw
```

The PowerShell test creates a randomly named disposable container using the previously validated digest, a random password, and an ephemeral loopback-only port. It creates and drops uniquely named test schemas in that container, then stops only that container. Do not point the tests at a database with business data. If script execution is restricted, inspect the script first and use the permitted local execution mechanism; do not weaken machine-wide policy. The local-only command `python tools/verify_gate3a.py` runs SQLite and returns exit code 2 (HOLD PostgreSQL) when successful. The Postgres test runs identical 29 cases on PostgreSQL in addition to 143 local tests. A G3a pass still does not close G3b.

## API development

For a separate dedicated local database, set REKOA_DATABASE_URL and optionally REKOA_DB_SCHEMA (default public); create the chosen schema first. Run `python tools/manage_g3.py migrate` then `python tools/manage_g3.py provision --actor DEMO-AGENT --roles R-A --grants READ CHECK GUIDE`; keep the returned random bearer token private. `python -m uvicorn apps.api.main:from_env --factory --host 127.0.0.1 --port 8765` starts the loopback prototype. `GET /health/ready` verifies the schema and corpus. The API uses Authorization: Bearer and Idempotency-Key for mutation; a replay returns a historical receipt, never renewed authorization. `GET /incidents/{id}` returns a reduced incident status. POST /incidents creates; /incidents/{id}/begin, /context, /evidence, /confirmations, /evaluate, /checks/{check_id}/confirm, /accept, /guidance-start, /steps/{step_id}/confirm, /verification-request, /outcome-confirm, /outcomes and /escalations expose the controlled workflow. See tests/unit/test_transactional.py for exact example requests. No API grants or user provisioning; administration is a trusted local CLI. `revoke --actor` invalidates sessions. SQL migration is idempotent for new schema; migration evolution not implemented yet.

## Scope left for G3b and beyond

Version publication/withdrawal, independent approval, active corpus manifest in the database, document-specific READ and role scope, full evidence views, FTS, annuaire, transfer confirmation, controlled exports remain incomplete. G2 corpus is fixed and validated on each decision/action; changes fail closed instead of activating a new version. Audit persistence is atomic with the aggregate and idempotency key; historical snapshots are stored, not an independent tamper-proof ledger. No real OT actions, RATP Dev data or production authentication integration. ASGI tests exercise FastAPI in-process, not a real TCP deployment. G3b must address these gaps before full G3 acceptance. G6/G7 validate adversarial behavior, offline deployment and release controls.
