# REKOA G5b2 — PostgreSQL FTS / pgvector (0.6.2)

Synthetic, non-operational demo. No OT connectivity, no authorization from search. G5b1 files preserved; new entrypoint `apps.api.pcm_5b2:create_pcm_app`.

## Design
- Snapshot through G5a rights and source-integrity checks, then inference outside the business transaction; revalidate snapshot before returning.
- Exact identifiers still use G5b1 lexical reference path. SQLite still uses the G5b1 Python reference. Natural language on PostgreSQL: normalized terms with `to_tsvector('simple', ...)` and `to_tsquery`, OR semantics, `ts_rank_cd`; exact cosine distance with pgvector `public.vector(384)`, RRF. No persistent index, no ANN, no GIN performance claim. Request-local temp table `ON COMMIT DROP`, connection closed. Model failure: FTS; SQL failure: explicit Python lexical fallback. Full validation rejects fallback when SQL is expected. This is a small-corpus integration, not a scale benchmark or calibrated multilingual FTS. Non-Latin terms rely on embeddings.
- No schema migration for durable business tables. Extension must already be provisioned by admin in public. Test script creates a disposable PostgreSQL 16 database only. Source: https://github.com/pgvector/pgvector .

## Windows
Extract to a new directory. Verify manifest, install requirements-g3.txt, requirements-g4.txt, torch CPU 2.9.1 from https://download.pytorch.org/whl/cpu and requirements-g5b.txt (or reuse the previous venv executable for this version; the root is derived from script path). Reuse `C:\Models\rekoa-minilm-l12`. Do not copy session tokens into logs.

```
docker pull pgvector/pgvector:pg16
$Image = docker image inspect pgvector/pgvector:pg16 --format '{{.Id}}'
$Model = 'C:\Models\rekoa-minilm-l12'
Unblock-File -LiteralPath .\tools\test_postgres_g5b2.ps1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\tools\test_postgres_g5b2.ps1 -ModelDir $Model -Image $Image
```

Image is resolved locally and run by immutable image ID, not the mutable tag. This is an operator-selected image, not an independently approved industrial image. No automatic pull. Script checks running ID and records it in report. Uses loopback port and isolated disposable container; no existing DB modifications. Full report: `evidence/local/gate5b2.json`. Expected PASS_GATE5B2 requires real model, extension probe, 13 real SQL tests (fixture vectors), and real-model HTTP + browser checks on both backends. Local-only: `python tools/verify_gate5b2.py --http-only` (exit 2 HOLD, no model); 278 tests + 11 HTTP checks. Full suite: 345 Python executions + 22 HTTP + 56 browser (423 total). Prior 94 PostgreSQL tests from G3 remain operator-reported, not rerun here.

To open live demo with same disposable container, append `-Serve` to PowerShell command. Stop with Ctrl+C. No production data. To use reference SQLite: `python tools/serve_pcm_5b2.py --model-dir C:\Models\rekoa-minilm-l12`.

Deferred: persistent index and performance calibration, generic ingestion, isolated local LLM, OS egress proof, independent evaluation and manual G4 UX.
