# REKOA G5c2 v0.6.4 — Human review
Synthetic only. The preview remains read-only; opaque server tickets are valid 5 minutes after inference, bound to the session and current dossier, corpus and entitlements. Every proposal requires explicit review and reason. Corrections are new human observations; rejected model outputs are retained. All writes are transactional, including provenance and audit. Owner-only history, last 20 reviews. No new dependency or schema. Tickets disappear on restart. The real model still reloads per preview. No OS sandbox, generic ingestion, free-text extraction beyond explicit codes, or independent quality evaluation yet.

Windows, from extracted folder, reuse previous venv and local Qwen:
```
$Py = 'C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe'
$Llm = 'C:\Models\rekoa-qwen25-05b'
$Model = 'C:\Models\rekoa-minilm-l12'
$Image = docker image inspect pgvector/pgvector:pg16 --format '{{.Id}}'
& $Py tools/verify_package.py --manifest manifest.json
& $Py -m pip check
Unblock-File -LiteralPath .\tools\test_postgres_g5c2.ps1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\tools\test_postgres_g5c2.ps1 -LlmDir $Llm -Image $Image -Python $Py
Get-Content evidence/local/gate5c2.json -Raw
```
Full gate requires 338 local tests, 28 new PostgreSQL tests, 8 HTTP fixture + 8 real HTTP + 9 browser checks per backend. Previous PostgreSQL/browser tests are upstream reported, not rerun. Manual UI: `& $Py tools/serve_pcm_5c2.py --llm-dir $Llm --model-dir $Model --port 8765`. Use new AGENT-A temporary token, do not share tokens. Demo uses ephemeral SQLite. Begin qualification, confirm DEMO-A/A, analyze original report, explicitly review proposals, re-evaluate. No real intervention.
