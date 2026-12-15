# G5c1 — Local LLM & Structured Extraction (v0.6.3)

Read-only extraction preview on the existing server-side incident, not yet a human-confirmation interface. Existing 197 registered files are unchanged. Only explicit C1/C2/C3 clauses in the current published, role- and context-compatible synthetic procedure are eligible. V1, commands, procedures, asset identity and free-form recommendations are not outputs. `UNKNOWN` means a null candidate, `ABSTAIN` means no candidate. Exact report quotes/character positions, original report digest, context/corpus/entitlement revisions accompany the result. Multiple disagreeing candidates are flagged, not reconciled; unknown is not itself a contradiction. No persistence or authority. Even a correct preview cannot change G2. This narrow approach may miss real observations, and exact quotes are not semantic proof. Do not use for actual maintenance.

Model: Qwen/Qwen2.5-0.5B-Instruct, pinned commit a338b55dd21219a5f4da42bc11a9313d1a27d4cc, official weights SHA256 fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe. https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/tree/a338b55dd21219a5f4da42bc11a9313d1a27d4cc . Ancillary files hashed after downloading pinned revision, not independently signed. CPU FP32, approximately 2 GB raw parameter memory plus runtime overhead. Each preview uses a short-lived child process with constrained JSON label generation, bounded inputs and timeout. Environment allowlist excludes explicit DB and HF credentials. Not a sandbox, no OS network isolation assertion. Model loaded per request; not a latency-optimized production worker.

## Windows

Extract into C:\Projects\rekoa_gate5c1_v0.6.3. Reuse the tested v0.6.2 virtualenv if desired, with an absolute interpreter path. No new dependencies beyond requirements-g3.txt, requirements-g4.txt, requirements-g5b.txt and torch 2.9.1 CPU. Stop previous demo to revoke its temporary sessions. No need to download MiniLM again.

```powershell
$Py = 'C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe'
& $Py tools\verify_package.py --manifest manifest.json
& $Py -m pip check
$Llm = 'C:\Models\rekoa-qwen25-05b'
& $Py tools\prepare_llm_model.py --model-dir $Llm
& $Py tools\verify_gate5c1.py --llm-dir $Llm --out evidence/local/gate5c1_sqlite.json
```

SQLite-only success intentionally returns 2 (HOLD). Actual model must classify the three explicit positive, negative and unknown clauses correctly; mismatch, timeout or abstention fails the real model check. A successful smoke does not imply general extraction accuracy.

```powershell
$Image = docker image inspect pgvector/pgvector:pg16 --format '{{.Id}}'
Unblock-File -LiteralPath .\tools\test_postgres_g5c1.ps1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\tools\test_postgres_g5c1.ps1 -LlmDir $Llm -Image $Image -Python $Py
Get-Content evidence/local/gate5c1.json -Raw
```

The launcher uses a disposable loopback DB and cleans its own container. Report must show PASS_GATE5C1, real model checks on both stores, 32 new tests each, no errors. No browser is rerun because the UI has not changed. Previous G5b2 evidence is retained with operator provenance. New endpoint POST `/ai/incidents/{iid}/extraction-preview`, bearer token, body `{"expected_revision":2}`; owner CHECK and current QUALIFYING context required. No caller report/role/code injection. Response `persisted:false` and `not_authorization:true`. Subsequent G5c2/G5d must bind human review and transactionally persist evidence; no direct conversion of previews in G5c1.
