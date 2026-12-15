# REKOA G9b 0.9.1 — invitation sessions, private rehearsal candidate

Scope: synthetic demonstration only; not production, not industrial validation, not approved for public ingress. All G9a assets and APIs are preserved. `tools/release_g9b.py` is the new entrypoint. Never expose the legacy loopback launchers.

* Single process, one worker. 1–8 startup invitations, cryptographically random, single-use, expiry configured at launch. No browser storage; external bearer is held in page memory. Refresh/reload loses the bearer; obtain a new invitation. No URL tokens. Logout deletes that visitor's temporary database. Reset creates fresh database and bearer, invalidates the old bearer, does not extend lifetime, allows 5 resets. Selection of elevator (AGENT-A) or escalator (AGENT-B) is simulated role, not actual identity or industrial habilitation.
* Each visitor has a freshly seeded temporary SQLite database, private internal app and actor token. Shared immutable release and history, shared optional model instances, no shared incident state. One concurrent /ai/ request globally; busy returns 429. Other active workspaces may continue their documentary work. Request body max 64 KiB, 10s receive deadline; global active requests capped at 8, 2000 authenticated requests/session. Expired idle databases removed every 15s or on requests. In-flight requests admitted before expiry can finish; no subsequent access. Restart invalidates all credentials. No individual administrative revocation API yet; logout/expiry/reset/restart only. No reconnect or durable identity. No guaranteed secure erasure from disk after crash; temp directory cleanup is best effort. Do not enter real or personal data.
* `--local-print-invites` is explicit private terminal mode; do not share terminal output. POSIX `--session-file` must be an unused absolute path in a private directory outside the release (0600 file, private parent). Do not commit invitations, runtime databases, reports with credentials or models.

## Validate locally (PowerShell)

```powershell
& $Py tools\verify_package.py --manifest manifest.json
& $Py -m unittest tests.unit.test_sessions_g9b -v
& $Py tools\browser_g9b.py --out evidence/local/browser_g9b
& $Py tools\verify_gate9b.py --timeout 1800 --out evidence/local/gate9b.json
& $Py tools\release_g9b.py --local-print-invites --invitations 3 --port 8765
```

For real model mode add `--model-dir $Embed --llm-dir $Llm --threads 2` and optionally `--outage-csv $Csv --require-october-export`. Both models or neither; local model locks still checked. G9a model smoke is upstream evidence only, rerun through G9b before release.

## Deployment HOLD

Before exposing HTTPS: actual multi-browser test, live HTTP boundary and concurrent real model requests, resource/latency measurements, real per-visitor revocation and invitation renewal, edge request/rate/timeout limits, audit including dependency review, threat model and proxy configuration, secure file and process permissions, OS egress isolation as applicable. Reserved benchmark, PostgreSQL, physical and industrial validation are separate. A private SSH tunnel is acceptable for rehearsal after local checks; do not activate Plesk reverse proxy yet. Single process memory is intentional and not horizontally scalable. No automatic email or delivery.
