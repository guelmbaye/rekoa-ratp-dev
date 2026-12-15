# REKOA G6b2d / v0.7.6 — Industrial Failure Knowledge

Increment additive : le moteur G2 et les 331 fichiers enregistrés G6b2c sont inchangés. Les nouveaux fichiers sont listés dans le manifeste. Ce gate introduit une **analyse technique de formation, non opérationnelle**, limitée à la famille ascenseur. Elle ne remplace pas une procédure constructeur ou une expertise locale.

## Exécution Windows

```powershell
cd C:\Projects\rekoa_gate6b2d_v0.7.6
$Py = "C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe"
$Csv = "C:\Data\rekoa-mta-octobre.csv"
& $Py tools\verify_package.py --manifest manifest.json
& $Py tools\verify_gate6b2d.py --outage-csv $Csv --require-october-export --out evidence/local/gate6b2d.json
& $Py tools\serve_pcm_6b2d.py --outage-csv $Csv --port 8765
```

Le serveur reste sur loopback. Utiliser le nouveau jeton affiché localement et ne pas le partager. Base temporaire. Aucun téléchargement ou LLM requis. Arrêter l'ancien serveur avant le lancement.

## Parcours de démonstration

Ouvrir LAB-01 (ou créer un exercice distinct). Déplier « Analyse technique — ascenseur (brouillon) ». Ouvrir l'analyse. Répondre uniquement à partir de comptes rendus fictifs de formation, avec une origine et une référence explicites. Pour exercer la branche adaptative : dans l'exercice seulement, consigner que le compte rendu indique explicitement l'absence de danger signalé, puis une anomalie de porte rapportée. Le serveur priorise alors la question sur un arrêt inattendu. Un arrêt inattendu rapporté oriente vers la revue spécialiste. Une absence signalée n'est pas une preuve de sûreté. Tester aussi la réponse inconnue à la première question. Ne pas réaliser de gestes ou de vérifications physiques.

Les pistes sont issues de cinq catégories décrites par Otis UK (source, rubrique, synthèse et limites dans `industrial_knowledge/elevator_v1.json`). Le moteur est une règle de rapprochement symptomatique, non un diagnostic causal. Une observation est une déclaration attribuée, pas une preuve authentifiée. Les réponses sont des brouillons locaux au navigateur, renvoyés au serveur pour le calcul, non persistés. La synthèse est exportable séparément et ne fait pas partie de l'export opérationnel. Changement de révision, dossier, contexte, navigation ou déconnexion efface le brouillon. La révision serveur est exigée à chaque calcul. Pour la contradiction, l'API accepte plusieurs rapports distincts ; l'interface permet le retrait et la reprise de réponses, pas encore la saisie simultanée de deux rapports pour la même question.

Le parcours G2 existant reste séparé et exclusivement responsable des autorisations de formation. L'analyse technique ne modifie ni les décisions ni les preuves, ni ne garantit l'absence de danger. Aucun transfert automatique vers G2.

## Historique

Dans le nouveau panneau, « Mentions techniques dans l’historique MTA » compte des épisodes candidats contenant des mots donnés (door, power, investigation etc.). Catégories non exclusives, pas de cause inférée, pas de diagnostic basé sur fréquence. Le CSV est fourni par l'opérateur et n'est pas inclus dans le ZIP. Les mentions restent informatives même si le texte contient une négation. Aucune réparation vérifiée. La recherche exacte G6b2c est toujours disponible.

## État

Les 25 tests ajoutés couvrent les branches, les sources, les frontières, les contrôles d'accès, les révisions et l'absence de modification. Le benchmark réservé, la persistance gouvernée des connaissances techniques et de leurs observations, les modèles de défaillance spécifiques par équipement, les essais navigateur et PostgreSQL G6b2d, l'évaluation industrielle restent ouverts. Les sources publiques ne sont pas des procédures approuvées.
