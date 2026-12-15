# REKOA v0.7.8 — G6b2f: Differentiation of reported maintenance patterns

Training only. No physical action, operational authorization or causal diagnosis. The source-backed general domains are retained; ENTSI authors the report patterns and ordering as unvalidated training rules. A reported absence is not evidence of a safe condition. Profiles can coexist. No conversion to G2 evidence. The original knowledge publication from v0.7.7 is not activated by this launcher. The new human-readable publication INFO-KB-ELEVATOR-DIFF-v1 binds the exact packaged model digest; publication is simulated, not manufacturer approval. Previous launchers remain available. The SQLite demonstration database is disposable.

## Windows
Reuse the Python environment from G5b2. Stop prior server (Ctrl+C). Do not share the generated session token. Extract the new archive into its own directory, not over the previous release.

```powershell
cd C:\Projects\rekoa_gate6b2f_v0.7.8
$Py = 'C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe'
$Csv = 'C:\Data\rekoa-mta-octobre.csv'
& $Py tools\verify_package.py --manifest manifest.json
& $Py tools\verify_gate6b2f.py --outage-csv $Csv --require-october-export --out evidence/local/gate6b2f.json
& $Py tools\browser_g6b2f.py --out evidence/local/browser_g6b2f
& $Py tools\serve_pcm_6b2f.py --outage-csv $Csv --port 8765
```

Browser: open LAB-01, expand Analyse technique — différencier les signalements below the main workflow. In the fictional report exercise only, enter safety absence explicitly reported; door anomaly mentioned; unexpected stop absent; leveling anomaly absent. Enter a door detail (alignment or obstacle) as mentioned, and the other as unknown. Use DOCUMENT_REPORT and a fictional report reference. Inspect the profile summaries and save explicitly. Switch incidents, resume, then begin qualification to make the snapshot historical. Search INFO-KB-ELEVATOR-DIFF-v1 in the informative catalogue. Do not perform physical checks or create false claims about actual equipment. The main qualification and G2 engine remain independent.

## Comparison
`python -m tools.compare_differentiation_g6b2f` compares 12 authored report scripts against a fixed-order, conditionally scoped questionnaire. Both use the same evaluator and stop criteria. Count questions and number before the first supported door report pattern, not measured human time. Safety route equality is checked by terminal kind, not by all uncollected pattern values. This is not the independent reserved benchmark, and cannot establish industrial effectiveness. No data from the MTA feed enters the report patterns automatically. No additional public raw dataset included.

## Remaining gates
Reserved cases and oracle, A0–A3 comparative runs, security and OS isolation, PostgreSQL/browser validation, industrial knowledge approval and causal evaluation. No release/pilot acceptance claimed. Technical memory remains session-persistent in a temporary database. No further scope enlargement before evaluating the candidate.
