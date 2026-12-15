# REKOA v0.9.3 — One-Click Demo Experience

Candidate for private rehearsal; **not approved for public Internet exposure**. G9b2 operator browser, real-model and full contract reports were not provided at build time. This extension preserves the earlier code and uses the same maintenance/decision engine.

## Launch

PowerShell, from the extracted project, using the existing Python environment:

```powershell
$Py = "C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe"
& $Py tools\verify_package.py --manifest manifest.json
& $Py tools\release_g9b3.py --access open --local-print-invites
```

No models: manual documentary mode. For real-model rehearsal, add `--model-dir $Embed --llm-dir $Llm --threads 2 --outage-csv $Csv --require-october-export` with the existing paths. Open http://127.0.0.1:8765. In open mode, initial invitation count defaults to zero; terminal output still contains a confidential admin secret. Do not share it. For private invitation mode, use `--access invitation --invitations 3 --local-print-invites`. Default mode is invitation; environment variable `REKOA_DEMO_ACCESS` can select the mode when no CLI override is given. In open mode invitation redemption remains available through the protected API for explicitly issued invitations, but the landing page only shows the one-click entrypoints.

## Direct entrypoints

- Maintenance assistée → LAB-01 (elevator, AGENT-A).
- Qualification intelligente → LAB-AI-01 (elevator, AGENT-A); explicitly start qualification and use the local AI tab. No automatic confirmation or mutation is performed by the entrypoint.
- Escalade intelligente → LAB-ESC-01 (escalator, AGENT-B).

Fresh isolated SQLite per visitor; cookie HttpOnly, SameSite Strict, Secure when configured with HTTPS. Reload restores the session and dashboard, not unsaved form data. Reset rotates the cookie, retains the original expiry and quotas. Session changes expire on server restart. Existing admin CLI `tools/admin_g9b2.py` remains compatible.

## Limits and deployment boundary

At most eight sessions/pending allocations/reserved invitations combined. Open activation attempts: 4 per direct network peer per rolling minute, 12 globally per rolling minute; invalid requests reaching activation count too. The bounded rolling log ignores arbitrary forwarded headers. Under a proxy with no trusted forwarding, all visitors share the proxy peer's limit. G9c must explicitly implement trusted ingress and rate limiting, deny all public `/admin/` paths, enable HTTPS and verify cookies/CSRF through the real proxy. Do not expose the private launcher. An open demo can be deliberately exhausted; quotas are not full DoS protection. Maximum 20 admitted LLM preview requests and 60 admitted AI-slot requests per session, including failed model calls, one AI-slot request at a time. Manual mode stays available subject to the existing session/request limits. No industrial data or authority.

## Acceptance

```powershell
& $Py -m unittest tests.unit.test_open_g9b3 -v
& $Py tools\browser_g9b3_http.py --out evidence/local/browser_g9b3_http
& $Py tools\probe_g9b3_models.py --model-dir $Embed --llm-dir $Llm --threads 2 --out evidence/local/g9b3_models.json
& $Py tools\verify_gate9b3.py --timeout 3600 --out evidence/local/gate9b3.json
```

Expected: 9 specific tests; browser 9 checks over actual loopback HTTP; concurrency smoke with real locked models; targeted suite 183 tests. Browser attempt in build environment blocked before first check. Real models unavailable there; no industrial validation, security audit, public proxy or load test claimed. Original G9b2 reports remain outstanding. Admin and invitation mode are regression tested separately.
