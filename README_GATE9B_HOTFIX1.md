# REKOA 0.9.1 — G9b hotfix1

Private rehearsal only. G9b user reports: 160/160 ASGI/static tests, 8/8 intercepted browser checks; actual browser screenshots expose SESSION_BUSY and INVALID_INPUT. The initial results are preserved in evidence/upstream. This patch does not authorize public deployment.

## Changes

* Serialize qualification and history requests; check context/revision before proceeding. Preserve the per-session admission lock and reject overlapping writes/reads. No automatic mutation replay.
* Global AI slot remains fail-closed for `/ai/` routes except exact GET review history and POST human review commit, which do not call a model. All existing service auth, revision, ticket and audit checks remain. New unknown AI routes still take the slot.
* Separate session busy, AI busy, gateway busy, session/reset limits and invalid/duplicate identifier messages. Client-side validation mirrors server identifier contract (ASCII letters/digits/underscore/dot/colon/hyphen, 1–128 characters, no whitespace); server remains authoritative. Nonempty report required.
* Add three live HTTP API tests (deliberately hold requests to reproduce contention; no real models), three static/guard contract tests and a browser recipe on actual loopback Uvicorn, not intercepted ASGI. Browser verifies the opened case is really visible, not merely the selected ID, and checks for HTTP errors.

## PowerShell

```powershell
& $Py tools\verify_package.py --manifest manifest.json
& $Py -m unittest tests.unit.test_sessions_g9b tests.unit.test_g9b_hotfix -v
& $Py tools\browser_g9b_http.py --out evidence/local/browser_g9b_http
& $Py tools\verify_gate9b.py --timeout 2400 --out evidence/local/gate9b.json
```

The browser script starts an ephemeral loopback server, so no manual launch or real models required. Expected browser status `PASS_BROWSER_G9B_LIVE_HTTP_FIXTURE`. If the bundled Playwright browser is absent use `--browser-path` with your installed Chromium executable. Full targeted suite: 166 tests; prior 160 pass on initial G9b is not a full rerun of hotfix. Existing intercepted browser script remains available but is not a substitute for the live browser test.

For manual rehearsal launch `tools/release_g9b.py` as before with two or more invitations. Open LAB-01 in Chrome and LAB-02 in a second independent browser; create TEST-001 with a fictitious report; assert it is absent from the second visitor. Try `Test ID`: browser must refuse without posting. Reset one visitor only. Use real model configuration only for further smoke/concurrency tests. Do not share invitations or bearer tokens.

Remaining HOLD: browser TCP recipe on operator workstation, real simultaneous-model behavior, invitation administration and individual revocation, reconnect UX, VPS performance, security/dependency audit and HTTPS configuration. No industrial validation or public deployment approval.
