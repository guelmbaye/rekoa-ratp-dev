# REKOA G4c — v0.5.2

Démonstrateur synthétique. 133 fichiers G4b préservés. Le frontend natif est conservé pour le démonstrateur : pas de réécriture Next.js nécessaire pour démontrer le parcours; ce choix n'est pas une validation industrielle. Les deux frontends antérieurs restent intacts.

- `tools/serve_pcm_c.py --port 8765`: session de démonstration SQLite temporaire, jetons locaux.
- `tools/verify_gate4c.py --http-only`: contrôles Python et HTTP; résultat HOLD navigateur attendu.
- `tools/test_postgres_g4c.ps1`: SQLite et PostgreSQL temporaires, 25 contrôles navigateur et 8 HTTP par moteur. Ne pas utiliser une base de production.
- `PASS_GATE4C` ne signifie pas homologation. Revue manuelle requise pour UX-T08 : Chrome Ctrl+0 puis Ctrl+ + jusqu'à 200 %, 1366×768 et petit écran, clavier complet, focus visible, lecture des sources et des blocages, contraste. Le test de reflow à 683px ne simule pas le zoom réel du navigateur. UX-T02 extraction IA et UX-T07 panne LLM/embeddings reportés à G5 (non activés). UX-T05 concurrence et retrait déjà couverts par les tests backend; revue E2E complémentaire en G6. Pas de données RATP réelles.
- Preuves de G4b : rapport intégral transmis par l'opérateur le 4 décembre, non réexécuté comme tel ici. La suite G4c réexécute les tests G0–G3 SQLite et les scénarios HTTP/navigateur.
