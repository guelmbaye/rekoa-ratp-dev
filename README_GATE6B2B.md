# REKOA G6b2b / v0.7.4 — Atelier de maintenance

Périmètre : trois exercices de maintenance documentaire reconstruits à partir d'un problème documenté dans l'audit NYCT du 1er mai 2017 (source et limites dans `maintenance_lab/scenarios.json`). Aucune procédure RATP Dev, intervention physique, connexion OT, confirmation de panne réelle ou donnée brute externe incorporée. Le moteur G2, le corpus opérationnel fictif et les 308 fichiers de G6b2a restent inchangés. Qwen désactivé pour cet atelier ; MiniLM optionnel pour la bibliothèque opérationnelle existante, pas pour le catalogue informatif.

## Validation Windows

```powershell
$Py = "C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe"
& $Py tools\verify_package.py --manifest manifest.json
& $Py tools\verify_gate6b2b.py --out evidence/local/gate6b2b.json
```

Le vérificateur exécute les suites G6b0, G6b1, G6b2a et G6b2b ainsi que les trois parcours instrumentés en ASGI avec SQLite. Les appels et réponses attendues sont contrôlés, mais les valeurs fournies par l'automate remplacent l'opérateur uniquement pour ces essais. Pas de comparaison de temps humain ni de prétention à un benchmark réservé. Les 12 contrôles de parcours sont également exercés dans la suite ciblée : ne pas les additionner au nombre de tests comme s'ils étaient indépendants.

## Démonstrateur

```powershell
& $Py tools\serve_pcm_6b2b.py --port 8765
```

Connexion locale avec le nouveau jeton AGENT-A ; ne pas partager ce jeton. Ouvrir `http://127.0.0.1:8765`. Base temporaire détruite à l'arrêt. Tableau de bord : LAB-01, LAB-02, LAB-03 et LAB-PAST (dossier antérieur déjà résolu dans la simulation). Le panneau central présente les hypothèses de travail, les conditions documentaires observées et un accès au dossier précédent si pertinent. Le serveur demeure seul responsable des décisions. Le panneau n'est pas un nouveau moteur causal.

- LAB-01 : démarrer qualification, DEMO-A/A, confirmer le contexte. Enregistrer C1 vrai puis confirmer dans le panneau des preuves. Évaluer : CHK-01. Dans la simulation uniquement, déclarer C2 vrai via cette vérification. Réévaluer, accepter le parcours, démarrer, confirmer l'étape symbolique, demander la vérification du résultat. Vérifier et clôturer sans preuve : refus. Confirmer V1 vrai (preuve simulée), puis vérifier et clôturer.
- LAB-02 : obtenir une décision applicable comme ci-dessus, avant de l'accepter changer le contexte vers DEMO-B/B, évaluer, revenir DEMO-A/A, évaluer. Les anciennes preuves ne valent plus pour le nouveau contexte. Reconfirmer de nouvelles observations et vérifier C2 pour obtenir une nouvelle décision. Le test ASGI vérifie également le refus HTTP 409 de l'ancien identifiant.
- LAB-03 : consulter LAB-PAST puis ouvrir LAB-03. Aucune preuve du dossier précédent n'est transférée. Refaire les étapes de qualification et de guidage. À la vérification finale, ne pas confirmer V1 ; constater le refus de clôture vérifiée puis clôturer sans vérification. Le rapprochement est un exercice de récidive possible, pas un lien de récidive métier validé.

## Données brutes externes, optionnel

Transit Lab archive les événements du flux MTA ascenseurs/escalators sous CC BY 4.0 : https://docs.transitlab.nyc/datasets/elevator-outages/. Aucun accès réseau depuis l'application. Exporter séparément un CSV via https://transitlab.nyc/sql avec :

```sql
SELECT row_id, observed_at, event, equipment, outage_start, reason,
       is_upcoming, estimated_return
FROM transitlab.elevator_outages
WHERE observed_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND observed_at < TIMESTAMP '2026-11-01 00:00:00'
ORDER BY observed_at, row_id;
```

Télécharger le CSV via le bouton Download CSV, enregistrer dans `C:\Data\rekoa-mta-octobre.csv`. Puis hors ligne :

```powershell
& $Py tools\outage_history_g6b2b.py --csv C:\Data\rekoa-mta-octobre.csv --out evidence/local/outage_history.json
```

Le fichier brut reste hors archive. Analyse locale (32 MiB maximum), empreinte du fichier, déduplication, regroupement par équipement et chaîne de début déclaré, ambiguïtés, récidives possibles. Les changements de statut ne sont pas des tickets de maintenance ; `removed` signifie « non signalé », jamais une réparation vérifiée. Le script ne remplit pas le référentiel opérationnel et n'authentifie pas l'origine du CSV. Les dates de début ne sont pas normalisées et les épisodes ne sont que des candidats. Testé sur petits CSV synthétiques, pas sur les données MTA réelles (téléchargement brut inaccessible ici).

## Réserves

Pas de comparaison A0–A3 à ce stade, pas d'indépendance des cas, pas de qualification technique complète, pas de diagnostic physique, pas d'importation de procédure générique ni de validation industrielle. L'interface et PostgreSQL doivent encore être vérifiés sur le poste Windows. Les hypothèses de travail sont rédigées pour les exercices ; seuls leurs indicateurs de preuve sont actualisés. Le package ne remplace pas les procédures de l'organisation.
