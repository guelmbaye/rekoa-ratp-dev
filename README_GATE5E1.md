# REKOA — G5e1 / v0.6.5

Synthetic training scenario only; not RATP Dev Casablanca equipment, instructions or approved operational knowledge.

## Changes
- C1: reference of the fictional equipment is readable; C2: fictional tracking sheet is available; C3: fictional alternative tracking dossier is available. These labels are a deliberately narrow training lexicon layered onto the existing abstract demo corpus, not newly approved client documentation. The deterministic engine and its policies remain unchanged.
- Candidate matching supports explicit legacy codes and unique, anchored French subjects in the training lexicon. Qwen predicts TRUE/FALSE/UNKNOWN/ABSTAIN; the server validates exact spans and requires human review. No broad natural-language claim. The nominal real-model smoke uses examples provided to the model; no independent quality evidence.
- Historical reported parents of extracted evidence cannot be independently confirmed or rejected by generic commands; an agent must create a new attributed report for a new observation. Existing derived records remain intact. UI and evidence projection mark these provenance anchors.
- G5c2 changes are limited to six listed files in evidence/upstream/gate5c2_provenance.json. Earlier verifier manifests describe old releases, not this release; use verify_gate5e1.py.
- No new dependencies. Reuse existing Qwen and MiniLM directories; model reload per request remains; no new real-model or PostgreSQL result assumed.

## Windows
From extracted root, PowerShell:
```powershell
$Py = "C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe"
$Llm = "C:\Models\rekoa-qwen25-05b"
$Model = "C:\Models\rekoa-minilm-l12"
$Image = docker image inspect pgvector/pgvector:pg16 --format '{{.Id}}'
& $Py tools\verify_package.py --manifest manifest.json
& $Py -m pip check
# inspect script first; only unblock the verified trusted script
Unblock-File -LiteralPath .\tools\test_postgres_g5e1.ps1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\tools\test_postgres_g5e1.ps1 -LlmDir $Llm -Image $Image -Python $Py
Write-Host "Exit code: $LASTEXITCODE"
Get-Content evidence/local/gate5e1.json -Raw
```
Expected only after execution: PASS_GATE5E1 with 18 G5e1 tests per store, nine HTTP checks per fixture/real mode per store, ten real browser checks per store. No exit 0 on missing real model, PostgreSQL or browser. Upstream old PostgreSQL and browser suites reported, not rerun here.

For manual demo, stop previous server, then:
```powershell
& $Py tools\serve_pcm_5e1.py --llm-dir $Llm --model-dir $Model --port 8765
```
Open http://127.0.0.1:8765, use new AGENT-A session token (do not transmit). New incident or seed:
> La référence de l'équipement est lisible. La fiche de suivi est indisponible.

Start qualification, confirm DEMO-A/scope A, analyze. Confirm reference readable only if human established it. Reject second proposal as not established; G2 should return NEED_EVIDENCE/CHK-01. For the alternative scenario confirm both reported propositions if truly established: C2 FALSE blocks the route. Source references are still the artificial DEMO corpus. The history is non-actionable for extraction parents. For changed observations create a new report and explicitly confirm.

## Not done
Broader natural speech, persistent worker, process/OS isolation, generic signed ingestion, independent benchmark, Gate 4 manual UX review, offline release. Do not deploy to operational systems.
