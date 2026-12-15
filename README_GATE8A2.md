# REKOA G8a2 — 0.8.4, poste unifié

Les 421 fichiers enregistrés de la version 0.8.3 sont conservés à l'identique ; le manifeste racine est renouvelé. Un nouveau serveur assemble les fonctions existantes sur le même WorkspaceService, le même référentiel, la même session et la même base temporaire. Les routes de revue et le moteur G2 sont conservés. Les deux routes de lecture IA (recherche et extraction) reçoivent les modèles optionnels. Aucun partage de jetons inter-serveurs, proxy, copie de dossier ou nouveau chemin d'autorisation. L'ancienne version reste disponible dans les fichiers amont, mais ne doit pas être lancée en parallèle pour cette démonstration.

## PowerShell (Python 3.12/3.13, dépendances déjà installées)

```powershell
$Py = "C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe"
$Csv = "C:\Data\rekoa-mta-octobre.csv"
$Embed = "C:\Models\rekoa-minilm-l12"
$Llm = "C:\Models\rekoa-qwen25-05b"
& $Py tools\verify_package.py --manifest manifest.json
& $Py tools\verify_gate8a2.py --out evidence/local/gate8a2.json
& $Py tools\browser_g8a2.py --out evidence/local/browser_g8a2_fixture
& $Py tools\browser_g8a2.py --outage-csv $Csv --require-october-export --model-dir $Embed --llm-dir $Llm --out evidence/local/browser_g8a2_real
& $Py tools\release_g8a2.py --outage-csv $Csv --require-october-export --model-dir $Embed --llm-dir $Llm --port 8765 --threads 2
```

Use actual existing model directories if different. Omit both model arguments for documentary fallback. Omit CSV and `--require-october-export` if no CSV is available. Browser uses Playwright Chromium already installed, optional `--browser-path`. Launcher only binds loopback. No installation or automatic model downloads. Data in the demo DB is disposable, not migrated from existing sessions. Stop with Ctrl+C.

## Demonstration

Five fictitious dossiers including LAB-AI-01 with the natural-language report already used in G5e1. Open it, begin qualification, select DEMO-A / A and explicitly confirm the context. Open “Analyser le signalement avec l’IA locale”. The model proposes observations only; review each explicitly. In the guided simulation confirm C1 only if its content is actually established, reject C2 if its current availability is not established. Evaluate via G2. If G2 permits CHK-01, the simulated human check provides current C2; do not override a conflicting confirmed observation. After the symbolic step, supply a simulated result, then request verified closure. The real MTA history is informational only; technical profiles and memory remain non-authoritative. Search lexical or semantic in the same session. The separate information catalog retains its boundary. Existing LAB-01/02/03 scenarios remain unchanged.

## UX changes

Same brand; compact header; one visible evaluate action in the ordinary adaptive stage; qualification collapsed once a decision exists or the server workflow takes over; technical memory stays accessible. Repeated clicks on document display no longer append multiple document panels. Equivalent outcome records are grouped visually, never deleted; positive visible current result evidence brings the verify action forward, and additional observations remain available in a disclosure. G2 still determines whether closure is valid. No real equipment is repaired.

## Validation boundary

ASGI integration tests use model fixtures; local browser and actual model runs must be separately evidenced. SQLite demo database only for the launcher. Independent comparative campaign, complete OS/network isolation, supply chain, recovery, PostgreSQL unified deployment, real industrial corpus and causal validation remain open. The extraction vocabulary is deliberately narrow and training-only (C1/C2/C3), not a general industrial diagnostic LLM. No claim of authorization, industrial performance, or readiness for real interventions.
