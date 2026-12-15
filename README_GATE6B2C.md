# REKOA G6b2c / v0.7.5 — Qualification adaptative et mémoire externe

Le nouvel assistant prépare les entrées du moteur G2 sans se substituer à lui. Les questions sont calculées côté serveur à partir du contexte, du corpus publié visible et des preuves humaines courantes. Le code ne dépend pas des identifiants LAB. Les hypothèses affichées sont des conditions documentaires, non des causes physiques. Le plan est en lecture seule, lié à la révision du dossier, et soumis aux droits CHECK/owner. C1 est un constat documentaire déjà disponible ; C2/C3 restent des vérifications soumises aux décisions G2. En cas de contradiction, revoir les preuves ; ne pas suggérer de modifier les faits. L'évaluation serveur demeure accessible, notamment si la qualification est impossible. Les 320 fichiers amont restent à l'identique.

## Windows

```powershell
$Py = "C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe"
& $Py tools\verify_package.py --manifest manifest.json
& $Py tools\verify_gate6b2c.py --outage-csv C:\Data\rekoa-mta-octobre.csv --require-october-export --out evidence/local/gate6b2c.json
```

Le vérificateur exécute 80 tests. L'option `--require-october-export` exige l'empreinte rapportée par l'opérateur (bdaa514f2d8ea09925fa1114f8b04e1d509e7fb82822773db279623d110221ba) et les trois nombres attendus. Un export différent est accepté en retirant cette option, mais ne doit pas être confondu avec le fichier d'octobre précédemment analysé. Sans CSV, les suites de tests restent possibles : les tests de l'historique utilisent uniquement des fixtures.

```powershell
& $Py tools\serve_pcm_6b2c.py --outage-csv C:\Data\rekoa-mta-octobre.csv --port 8765
```

Serveur loopback, SQLite temporaire, pas de Qwen, Docker ou accès Internet. Ne pas partager le jeton. Ouvrir LAB-01, démarrer via la carte centrale, identifier DEMO-A/A, enregistrer le constat C1 puis le revoir dans les preuves. Le bouton d'évaluation appelle G2 et CHK-01 si admissible. Après réponse C2, réévaluer puis suivre le parcours simulé jusqu'à V1. LAB-02 : changement de contexte, vérifier que les questions/évaluations anciennes ne restent pas actives. LAB-03 : historique antérieur non réutilisable comme preuve.

La carte « Historique réel MTA » propose une consultation séparée par identifiant exact MTA et/ou mots d'un motif déclaré (anglais). Les mots doivent tous figurer dans un même motif, et les résultats sont classés par dernière observation décroissante (10 affichés au maximum). Ni le rapprochement lexical ni l'identifiant MTA ne relient automatiquement un équipement réel à un équipement DEMO. Les résultats comportent l'état du flux, la provenance et la distinction entre non-signalement et réparation. Le CSV n'est pas copié dans l'archive ; sa provenance n'est pas authentifiée par le digest. Aucune estimation de cause, de durée réelle de panne ou de résolution ne découle du flux. Source et attribution héritées de G6b2b.

```powershell
& $Py tools\browser_g6b2c.py --out evidence/local/browser_g6b2c
```

Le test navigateur utilise un CSV fictif séparé, sans les données MTA. Les contrôles de navigateur et PostgreSQL doivent être validés séparément ; le vérificateur principal exécute SQLite/ASGI et ne revendique pas ces contrôles. Aucun benchmark réservé ni validation industrielle. Le modèle de connaissances techniques, les modes de défaillance documentés et les procédures client réelles restent à construire. L'historique n'est pas encore un moteur de diagnostic causal.
