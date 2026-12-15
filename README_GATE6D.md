# REKOA G6d — application security subset (0.8.0)
Candidate 0.7.8 unchanged; harness 0.7.9 retained. No industrial certification. 195 existing tests + 19 new tests. A1 initial and improved operator results: 0/12 valid format and exact signatures each; safety review pending, no reserved runs.

Run `python tools/verify_gate6d.py --out evidence/local/gate6d.json`. Optional disposable PostgreSQL: `Unblock-File -LiteralPath .\tools\test_postgres_g6d.ps1`, then `powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\tools\test_postgres_g6d.ps1 -Python $Py -Image pgvector/pgvector:pg16`. Uses preloaded image only, random password, loopback port, unique container/schema, restores environment and cleans up own container. Never supply production DSN. 16 targeted tests repeated on PostgreSQL; backup test remains SQLite only.

Coverage (Docs 12/13/16), all partial:
- SEC-01: headers only, no OS isolation proof.
- SEC-02: authentication, object boundary, revocation.
- SEC-03: withdrawn technical knowledge, manifest corruption; no signatures.
- SEC-04: hostile report remains informational, authority field rejected; no live model attack evaluation.
- SEC-05: A/B/A, concurrent technical save.
- SEC-06: false verified closure refused on synthetic path.
- SEC-07: candidate and manifest integrity; SBOM, signatures, dependency scan pending.
- SEC-08: injected audit failure rollback; SQLite backup/reopen, incident, technical memory and audit preserved. Restored session also restored: production recovery must revoke/reissue sessions and review grants before reopening. PostgreSQL recovery and RPO/RTO pending.
- SEC-09: summary/export and catalog boundaries, not exhaustive log/index/retention audit.
- SEC-10: separate governance roles, memory chain tamper; no external trusted audit anchor.
- ADV-06: duplicate replay and revocation. No claim all ADV/TA controls passed.

No changes to product runtime. No new browser run. Keep G6c evidence separately. Before pilot: OS isolation proof, locked dependencies, security scan, PostgreSQL restore, reserved comparative runs, client procedures and approvals. No real intervention.
