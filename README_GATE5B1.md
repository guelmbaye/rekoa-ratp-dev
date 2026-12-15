# REKOA Gate 5b1 — Local CPU embeddings / hybrid retrieval

Synthetic demonstrator only. G5a is preserved byte-for-byte. The model is not bundled. This increment implements the MiniLM CPU adapter, not an LLM, and does not certify retrieval accuracy or operational safety. FTS/pgvector, bounded isolated worker, generic corpus ingestion, real client data, manual UX and independent evaluation remain deferred. The ranker uses exact cosine on authorized passages, with RRF fusion and exploratory threshold 0.35; a search result never authorizes a procedure. Exact references (including unknown ones) stay lexical. Arabic input is accepted by the semantic path; no language-quality claim. On inference failure the server revalidates the snapshot and returns only lexical hits. If configured weights cannot load, the server refuses startup; omit --model-dir to start in manual documentary mode.

## Windows (Python 3.12)

1. Extract into C:\Projects\rekoa_gate5b1_v0.6.1. Create a venv, verify integrity, install the previous G3/G4 dependencies.
2. Online provisioning, before offline runtime (allow disk for CPU torch and ~471 MB model):

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.9.1 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-g5b.txt
.\.venv\Scripts\python.exe -m pip check
$Model = 'C:\Models\rekoa-minilm-l12'
.\.venv\Scripts\python.exe tools\prepare_embedding_model.py --model-dir $Model
```

The downloader pins HF commit `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`; validates the official weight SHA256 `eaa086f0ffee582aeb45b36e34cdd1fe2d6de2bef61f8a559a1bbc9bd955917b`; freezes hashes of the exact five local files. The other four hashes are locally recorded, not an independently signed release. Protect this model directory from modification. No cloud inference. Dependencies transitively unlocked until G7. Model repo: https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 (Apache-2.0). Model card specifies mean pooling; this adapter normalizes vectors, rejects overlong text rather than silently truncating.

3. Offline runtime (network may be disconnected; Docker loopback remains required). Use the already installed Playwright Chromium. After reviewing the script and verifying the manifest:

```powershell
Unblock-File -LiteralPath .\tools\test_postgres_g5b1.ps1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\tools\test_postgres_g5b1.ps1 -ModelDir $Model
Write-Host "Exit code: $LASTEXITCODE"
Get-Content evidence/local/gate5b1.json -Raw
```

Expected PASS_GATE5B1 only after real model smoke and real HTTP/browser retrieval both SQLite/Postgres. 21 new tests per backend, 10 HTTP and 27 browser checks per backend; tests use explicitly labeled fixture vectors, separate real inference. Run `tools\verify_gate5b1.py --http-only` without model to test fallback only (exit 2 HOLD if successful, not PASS). Real model verifier records runtime versions, load and inference timings. If model probe fails run `python tools\verify_gate5b1.py --model-dir $Model --http-only` and inspect report; no claim of semantic quality from this narrow test. Python flags local_files_only, trust_remote_code=False, safetensors; OS-level egress restrictions not validated. Do not expose server beyond loopback. No GPU required.

4. Demo: `.\.venv\Scripts\python.exe tools\serve_pcm_5b1.py --model-dir $Model --port 8765`; open http://127.0.0.1:8765. Log in using temporary AGENT-A token. Library: exact `CHK-01`, natural-language `no physical action`, `confirmation documentaire`, `CHK-999`. Mode and channels per passage are shown. No session tokens in shared reports. Stop demo with Ctrl+C.
