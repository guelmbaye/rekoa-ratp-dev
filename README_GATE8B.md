# REKOA G8b — v0.8.5 · Focus Maintenance

## Objectif
Un seul écran actif, une action principale. La file d'incidents est indépendante. Contexte, sources/preuves, analyse/historique et IA locale (si configurée) sont des vues du même dossier. Identification et revue d'un signalement remontent dans l'assistance lorsqu'elles sont requises. Les extraits publiés d'une vérification/étape restent visibles près de l'action ; les autres détails sont consultables à la demande. Les propositions IA sont revues une par une, avec choix explicite et motif, puis envoyées en une seule transaction existante. Un choix négatif/inconnu ne devient jamais une autorisation. Les données MTA sont informatives uniquement. Les preuves courantes actives sont présentées à part des extraits et historiques ; aucun enregistrement supprimé.

Les 431 fichiers enregistrés de G8a2 sont strictement conservés (hors manifeste racine renouvelé). Les nouveaux fichiers sont un adaptateur de présentation, des ressources UI, un lanceur et des tests. Pas de nouveau chemin métier, pas de modification G2, des permissions ou de la politique d'audit. Les SVG de marque existants sont servis sans modification. Les profils techniques restent non autoritatifs ; aucune conversion automatique vers une procédure. La qualification IA reste optionnelle et limitée au vocabulaire d'exercice.

## Lancement Windows (PowerShell)
Utiliser un nouveau dossier, arrêter le serveur précédent via Ctrl+C. Adapter uniquement les chemins à votre installation existante.

```powershell
cd C:\Projects\rekoa_gate8b_v0.8.5
$Py = "C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe"
$Csv = "C:\Data\rekoa-mta-octobre.csv"
& $Py tools\verify_package.py --manifest manifest.json
& $Py tools\verify_gate8b.py --out evidence/local/gate8b.json
& $Py tools\browser_g8b.py --out evidence/local/browser_g8b_fixture
& $Py tools\browser_g8b.py --outage-csv $Csv --require-october-export --model-dir $Embed --llm-dir $Llm --threads 2 --out evidence/local/browser_g8b_real
& $Py tools\release_g8b.py --outage-csv $Csv --require-october-export --model-dir $Embed --llm-dir $Llm --port 8765 --threads 2
```

`$Embed` et `$Llm` doivent contenir les répertoires locaux existants validés par le verrou de modèles. Aucun téléchargement. Omettre les deux paramètres modèles pour le mode manuel/documentaire ; omettre le CSV et son option de contrôle si absent. Les preuves navigateur sont séparées : Playwright Chromium déjà installé, `--browser-path` possible. Le lanceur n'expose que `127.0.0.1` et crée une base SQLite temporaire de démonstration (aucune migration des dossiers de sessions antérieures). Le jeton affiché en console doit rester local.

## Parcours à vérifier
- LAB-AI-01 : démarrer, confirmer DEMO-A/A, utiliser l'IA locale, revoir C1 et C2 séparément, avec motifs. Confirmer C1 seulement si vérifié, rejeter C2 si sa disponibilité actuelle n'est pas établie. Le serveur calcule ensuite la vérification documentaire éventuelle, pas le modèle.
- Si CHK-01 est admissible dans l'exercice, saisir le constat simulé (ne pas inventer un résultat positif), puis suivre le parcours documentaire. Vérifier que la clôture vérifiée est refusée sans preuve de résultat actuelle. Ne pas interpréter une preuve fictive comme une remise en service réelle.
- LAB-02 : qualification manuelle, modification de contexte et invalidation des décisions antérieures. LAB-03 : escalade distincte de la résolution. Bibliothèque et historique consultables sans nouvelle autorisation. Les onglets ne déclenchent pas d'écriture.
- Écran 1366 × 768 : objectif action principale visible en haut du dossier, sans défilement ; test navigateur spécifique fourni. Vérifier aussi 1024 px et 390 px, clavier et zoom, et signaler tout besoin de défilement ou doublon.

## Statuts et limites
`PASS_GATE8B_FOCUS_CONTRACTS` : intégrité, contrats ASGI et syntaxe JS ; ne signifie pas que l'ergonomie ou le navigateur sont validés. `PASS_BROWSER_G8B_FIXTURE` : navigateur avec modèles de test. `PASS_BROWSER_G8B_REAL_MODELS` : exécution navigateur avec modèles locaux, toujours sur données d'exercice. Au moment de la livraison, le navigateur du conteneur a refusé la navigation locale (`ERR_BLOCKED_BY_ADMINISTRATOR`), donc les tests navigateur de cette version restent à exécuter sur le poste. Pas de validation de l'inférence réelle ici. Les vérifications de sécurité OS/réseau, chaîne d'approvisionnement, restauration PostgreSQL, campagne comparative indépendante, référentiel RATP Dev et validation industrielle restent ouvertes. Aucun usage opérationnel réel.
