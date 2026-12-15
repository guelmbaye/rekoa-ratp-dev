# REKOA Gate 5a — Governed retrieval & evidence packs (v0.6.0)

G4c is preserved byte-for-byte (146 manifest files). Windows operator report is stored as upstream evidence, not independently rerun. G4 manual UX remains HOLD. No real procedures, equipment, or production use. Stop old local server (Ctrl+C), then launch new demo.

## Implemented
- Section-level retrieval on the existing governed synthetic catalog; exact UTF-8 source hash, section list, exact character span and excerpt hash.
- Authorization/active version/validity filtering before ranking; optional incident-bound retrieval checks owner, revision, known equipment and scope. Revalidate rights, corpus and context before returning. No writes to incident or decision state.
- BM25 lexical ranking (accent-insensitive tokens, exact reference constraint) and RRF reference fusion. Cosine and RRF validated on hand-authored vectors ONLY. No semantic model, PostgreSQL FTS or pgvector deployed yet. Scores are relevance indicators, not safety scores.
- Library shows exact passages and source details; empty query retains original document listing. Library search is not incident-bound; incident-bound API available via iid/revision. No LLM or automatic evidence confirmation.
- Degraded-mode documents remain informational. Only existing published synthetic sources are ingested; no arbitrary file import.

## Windows
```
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe tools\verify_package.py --manifest manifest.json
.\.venv\Scripts\python.exe -m pip install -r requirements-g3.txt -r requirements-g4.txt
.\.venv\Scripts\python.exe -m pip check
Unblock-File -LiteralPath .\tools\test_postgres_g5a.ps1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\tools\test_postgres_g5a.ps1
Get-Content evidence/local/gate5a.json -Raw
```
Use existing Playwright Chromium installation. Inspect script before executing. Only a temporary loopback database container is created and removed. `--http-only` permits local checks but returns HOLD, never PASS_GATE5A. `PASS_GATE5A` requires both real browser runs and test suites. Run the new demo:
```
.\.venv\Scripts\python.exe tools\serve_pcm_5a.py --port 8765
```
Open http://127.0.0.1:8765, sign in with temporary AGENT-A token. Library → search CHK-01 (exact section S2), CHK-999 (abstention), M1 (information only). No network/model downloads. Stop demo to discard data; don't share session tokens.

## Next
Real local embedding model and FTS/pgvector benchmark, ingestion governance, isolated local LLM and extraction/confirmation. Real semantic quality and AI resilience not demonstrated by fixture vectors. Gate 5 remains HOLD even after G5a passes; G4 manual UX still outstanding.
