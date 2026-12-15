# REKOA G4b / 0.5.1 — Product Experience

Synthetic, non-operational demo. The 120 registered G4a HF1 files are preserved;
new isolated entrypoint `apps.api.pcm_b` serves `apps/pcm_b` with the existing G3 API.
No simulated diagnostic rules in the frontend; the server remains authoritative.

Windows, new directory: `py -3.12 -m venv .venv`; install `requirements-g3.txt` and
`requirements-g4.txt`, then verify `tools/verify_package.py --manifest manifest.json`.
Playwright Chromium already installed for G4a is reusable. Run
`tools/verify_gate4b.py --out evidence/local/gate4b.json` for SQLite only (HOLD_POSTGRES_BROWSER on success).
For complete G4b run inspect `tools/test_postgres_g4b.ps1`, unblock this file only,
then execute with RemoteSigned. It runs both SQLite and PostgreSQL HTTP/browser
scenarios in disposable stores and cleans up its own container. Expect 20 browser
checks per backend, 7 HTTP checks per backend, and 208 SQLite/contract regression tests.
A passing G4b does not close G4: Next.js architecture and complete UX acceptance remain open.
No real procedure/asset/contact data, no production credentials, no OT integration.

Start visual demo: `python tools/serve_pcm_b.py --port 8765` (SQLite disposable),
then open http://127.0.0.1:8765, paste AGENT-A token from terminal. No external requests.
Condition labels C1–C3 remain generic documentary conditions because the corpus does not
specify real equipment observations. Technical details remain available via disclosure.
