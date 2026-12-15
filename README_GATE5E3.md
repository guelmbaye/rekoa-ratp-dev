# G5e3 — 0.6.7 — Controlled informational ingestion
This additive synthetic increment is information-only: structured UTF-8 text/JSON, not operational procedure import. It cannot change the decision corpus or the extraction pipeline. New API endpoints are `/information/import`, `/information/governance/{vid}/{action}`, `/information/governance/{vid}/history`, `/information/search?q=...`, `/information/documents/{vid}`. They use existing bearer sessions. Import the example JSON with AUTHOR-A; submit with AUTHOR-A, approve with APPROVER-A, publish with PUBLISHER-A. Each lifecycle POST requires `expected_revision` (0 for submit, 1 approve, 2 publish, 3 withdraw) and `reason`. Search with AGENT-A. The initial draft and withdrawn versions must not appear. All operations are local and synthetic. Never share session tokens. The optional server `tools/serve_pcm_5e3.py` uses the prior interface; new endpoints are API-only. Its demo database is disposable.

## Validation
Use the previous Python environment. Inspect scripts and verify integrity first.
```powershell
$Py = 'C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe'
$Image = docker image inspect pgvector/pgvector:pg16 --format '{{.Id}}'
& $Py tools\verify_package.py --manifest manifest.json
Unblock-File -LiteralPath .\tools\test_postgres_g5e3.ps1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\tools\test_postgres_g5e3.ps1 -Image $Image -Python $Py
Write-Host "Exit code: $LASTEXITCODE"
Get-Content evidence/local/gate5e3.json -Raw
```
419 local tests, 38 G5e3 PostgreSQL tests, and 11 real HTTP checks per store (Hotfix 1). Previous inference/browser evidence is operator-reported, not rerun. Local-only verifier returns 2 (HOLD). Full Gate 5 remains HOLD for operational ingestion, independent evaluation and OS isolation.

Import requires INFO- namespace, synthetic flag, UTF-8 text with [S1] etc. markers, known author role scope, 12k characters / 16k bytes maximum (also subject to existing JSON body contract), max 8 sections and 64 versions. Replacement requires next sequential version and three distinct accounts. No automatic publication. Role changes for later versions are not supported. Source and passage digests and character offsets are returned. Audit hashes detect accidental corruption, not privileged administrator tampering. Global lock and full history checks are small-corpus only. No PDF/OCR, URLs, signed bundles or operational procedure import. No claim of OS isolation.

## G5e2 quality decision
The 24-case development comparison yielded identical 15/24 exact and recall for Qwen and baseline, but 6 versus 2 false positives. Do not claim Qwen superiority. This increment preserves the tested optional worker, existing extraction routing, dataset and oracle; no model selection is changed. Any future default change requires a held-out comparison. MiniLM retrieval is separate.

## Hotfix 1 — namespace boundary
Operational `/ai/retrieval` abstains for INFO- references, including mixed queries, after session, context and corpus integrity validation. No FTS or embedding is used for these references. Use `/information/search` for informational documents. Other queries retain the original G5b2 path. Both the unchanged operational manifest digest and the absence of cross-namespace matches remain mandatory. PostgreSQL validation is still required.
