# REKOA v0.9.2 — G9b2 (private rehearsal)

New isolated cookie gateway; previous G9b files retained. Local HTTP only on 127.0.0.1. No Internet deployment authorization. The G9c target moves to v0.9.3.

## Validate

```
python tools/verify_package.py --manifest manifest.json
python -m unittest tests.unit.test_admin_g9b2 -v
python tools/browser_g9b2_http.py --out evidence/local/browser_g9b2_http
python tools/verify_gate9b2.py --timeout 2400 --out evidence/local/gate9b2.json
python tools/probe_g9b2_models.py --model-dir <external-embedding-dir> --llm-dir <external-llm-dir> --threads 2 --out evidence/local/g9b2_models.json
```

The model probe exercises two independent HTTP clients with real models, checks a manual operation during inference and a second inference refusal. If timing does not allow overlap, the report is inconclusive, not a PASS. One smoke is not a load test.

## Run locally (same CSV and models as G9a)

```
python tools/release_g9b2.py --port 8765 --invitations 3 --ttl 3600 --local-print-invites
```

Append model and CSV arguments as appropriate. Use `http://127.0.0.1:8765`, not localhost. The output contains a private admin secret and one-use invitation codes. Never share terminal logs containing these. On POSIX use `--session-file /private/owned-dir/invites.json` instead, with parent 0700 and an absent destination. The launcher will create a 0600 file; keep outside release and webroot. Remove stale files when server stops. In a separate terminal, `python tools/admin_g9b2.py status` then provide the admin secret via hidden prompt. Use `issue --ttl 3600`, `revoke-invitation ID` or `revoke-session ID`. POSIX operators can use `--session-file` before the command. An invitation ID follows the session through reset; it is not a credential. Codes are only shown once. Eight total outstanding invitations plus active/pending sessions. In-flight work may complete after revocation; all new requests are denied, and reset cannot resurrect a revoked session. Process restart invalidates all sessions and invitations. Refresh restores the session and dashboard, not unsaved form edits. No token in JSON/localStorage; HttpOnly SameSite=Strict cookie, Secure flag when configured for HTTPS. Origin and custom request header checks for state-changing requests; no CORS.

## Pending before Internet exposure

Full targeted regression, live-browser cookie tests, real model overlap smoke, independent security/dependency review, actual VPS performance, HTTPS/proxy checks, rate limiting, access/log review. G9c must deny /admin/* at the reverse proxy, preserve the exact public Host and validate HTTPS cookie behavior; never expose Uvicorn directly. This release launcher deliberately has no public origin option. Admin CLI is local only and credentials are distinct from visitor access. Model and database fixtures are not industrial validation. No real physical safety conclusions or operational authorization. No external sources added.
