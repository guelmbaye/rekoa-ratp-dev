# G8g — v0.8.10 — Extension documentaire escalator

Démonstration exclusivement fictive. Le corpus G2 est inchangé. DEMO-B / B / R-B est associé à l'escalator uniquement dans LAB-ESC-01 ; aucun changement de famille demandé par le client ne peut outrepasser cette liaison. AGENT-B est propriétaire du dossier et distinct d'AGENT-A. Aucun nouvel accès industriel ni diagnostic causal.

## Lancement et validation

Depuis la racine du package avec l'environnement Python REKOA existant :

```
python tools/verify_package.py --manifest manifest.json
python -m unittest tests.unit.test_equipment_g8g -v
python tools/browser_g8g.py --out evidence/local/browser_g8g
python tools/verify_gate8g.py --timeout 1800 --out evidence/local/gate8g.json
python tools/release_g8g.py --port 8765 --threads 2
```

Le lanceur accepte les mêmes paramètres CSV et modèles que G8f. Deux jetons temporaires distincts sont affichés localement, à ne pas partager. Ouvrir la session AGENT-B, LAB-ESC-01, démarrer la qualification, sélectionner DEMO-B / B et confirmer. Examiner les symptômes de l'escalator. Consigner uniquement une mention fictive (par exemple sécurité inconnue), enregistrer la synthèse, revenir à la qualification, évaluer, préparer l'escalade si le serveur le permet, prévisualiser vers R-B, exporter puis attester fictivement. Pour l'ascenseur, utiliser AGENT-A et LAB-01. La base est temporaire et le serveur reste en loopback.

## Sources et limites

Le modèle `industrial_knowledge/escalator_report_v1.json` utilise des catégories documentaires issues des pages publiques TSSA (Ontario) et CIBSE (Royaume-Uni), consultées le 14 décembre 2026. Les questions, règles de tri et profils sont une synthèse ENTSI de formation, non des procédures reprises de ces organismes. Les sources n'établissent aucune applicabilité au Maroc, aucun seuil opérationnel, aucun diagnostic ni aucune habilitation RATP Dev. Les questions portent sur des comptes rendus existants, non des gestes de maintenance. Les profils ne sont pas exclusifs. Les mentions de danger et anomalies connues sont prioritaires. L'absence de mention ou un résultat documentaire ne prouve jamais la sécurité physique. L'historique MTA n'est pas automatiquement associé aux exercices.

## Validation

Les 9 tests G8g ont réussi sur SQLite/ASGI, dont le parcours escalade et l'isolation des deux sessions. La syntaxe JS est vérifiée. Les rapports G8f fournis par l'opérateur sont conservés sous evidence/upstream. La campagne combinée G8f/G8g a été interrompue par le délai d'exécution ; aucune réussite complète revendiquée. Playwright est bloqué par la politique de navigation locale du générateur (ERR_BLOCKED_BY_ADMINISTRATOR). Restent à réaliser la campagne de 145 tests ciblés, la recette navigateur G8g, PostgreSQL, inférence réelle, sécurité avant exposition publique, benchmark réservé et validation industrielle. Ne pas exposer ce lanceur de démonstration directement sur Internet.
