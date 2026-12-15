# REKOA v0.9.0 — G9a Demonstration Release Candidate

G8g conservé. Trois statuts indépendants dans le dossier et le tableau de bord : progression documentaire, alerte enregistrée visible, état opérationnel non attesté. Le nouveau GET /workspace/demo-status réutilise les contrôles existants ; les résumés partagés ne contiennent pas d'information technique privée. La projection n'est pas atomique entre dossiers ; une révision obsolète est signalée comme non consultable. Aucun statut n'autorise une intervention.

## Windows / validation
- `python tools/verify_package.py --manifest manifest.json`
- `python -m unittest tests.unit.test_demo_g9a -v` (6 tests)
- `python tools/browser_g9a.py --out evidence/local/browser_g9a` (fixture ASGI, pas HTTPS)
- `python tools/verify_gate9a.py --timeout 1800 --out evidence/local/gate9a.json` (151 tests ciblés)
- `python tools/probe_g9a_models.py --model-dir C:\Models\rekoa-minilm-l12 --llm-dir C:\Models\rekoa-qwen25-05b --threads 2` (modèles réels nécessaires, aucun téléchargement ; preuve limitée à un scénario)
- `python tools/release_g9a.py --outage-csv <CSV> --require-october-export --model-dir <EMBED> --llm-dir <LLM> --port 8765 --threads 2`

Les scénarios LAB-01, LAB-AI-01 et LAB-ESC-01 restent accessibles depuis les acteurs autorisés. Réinitialisation locale par arrêt/redémarrage du processus uniquement : tous les dossiers de simulation sont recréés. Pas de reset web partagé. Les tests PostgreSQL restent séparés (`tools/regression_g9a.py --mode postgres` avec DSN de test dédié). Ne pas soumettre de jetons dans les rapports.

## Déploiement
Voir `deploy/plesk/README_G9A.md`. Répétition privée seulement ; HOLD_PUBLIC_DEMO. Pas de session indépendante par visiteur ni de qualification industrielle. Ne pas exposer sur Internet avant G9b. La version antérieure et les preuves opérateur sont préservées dans evidence/upstream.
