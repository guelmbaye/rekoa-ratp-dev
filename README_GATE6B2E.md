# G6b2e — Governed Technical Memory (0.7.7)

Formation uniquement. La synthèse structurée ELEVATOR-KNOWLEDGE-1 (G6b2d) est publiée dans le catalogue informatif via auteur, approbateur et publicateur distincts. Il s'agit d'une revue simulée, pas d'une validation constructeur ou RATP Dev. Le modèle exécutable doit correspondre exactement à la version publiée ; toute modification libre est refusée par le moteur technique. Aucune compilation automatique en procédure. Les autres fichiers de G6b2d sont conservés.

La synthèse enregistrée est un compte rendu attribué, non une preuve G2. L'enregistrement est explicite (motif obligatoire) et append-only au niveau applicatif. Le serveur recalcule la synthèse et exige la liaison de prévisualisation et la tête de chaîne attendue. Les révisions incident, contexte, acteur, habilitation, corpus, publication et empreinte du modèle sont liées. L'ancienne synthèse reste historique après changement, retrait, remplacement, clôture ou nouvelle synthèse. Aucune réutilisation automatique d'observations. Les droits restent owner-only ; pas de partage des rapports techniques par le résumé partagé. Un changement d'habilitation restreint la lecture des anciens contenus. Limite 100 synthèses par dossier. Le chaînage détecte les modifications accidentelles, pas la falsification par un administrateur DB privilégié ni la suppression de la fin de chaîne.

Le lanceur reste temporaire SQLite, comme G6b2d. Conservation entre rechargements de page et navigation dans une même session serveur, mais pas après arrêt du serveur. L'export JSON technique reste distinct de l'export opérationnel. Pas de persistance de production, pas de validation causale ou industrielle, pas de commande OT. Les tests ciblés sont sur SQLite/ASGI. Le CSV MTA reste informatif, chargé hors ligne sur demande.

```powershell
$Py = "C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe"
$Csv = "C:\Data\rekoa-mta-octobre.csv"
& $Py tools\verify_package.py --manifest manifest.json
& $Py tools\verify_gate6b2e.py --outage-csv $Csv --require-october-export --out evidence/local/gate6b2e.json
& $Py tools\browser_g6b2e.py --out evidence/local/browser_g6b2e
& $Py tools\serve_pcm_6b2e.py --outage-csv $Csv --port 8765
```

Sur LAB-01, ouvrir Analyse technique, puis Ouvrir l'analyse ascenseur. Saisir une observation de formation attribuée, avec une référence ; renseigner le motif puis enregistrer. Ouvrir un autre dossier et revenir : la synthèse courante peut être reprise. Démarrer la qualification ou changer le contexte : la synthèse précédente est désormais historique, non reprenable directement. Les parcours G2 existants restent distincts et nécessitent des preuves propres. Le navigateur de test emploie un CSV de fixture, jamais une preuve industrielle. Ne pas diffuser le jeton de session.

La suite ne clôt pas G6 : benchmark comparatif A0–A3, sécurité système, PostgreSQL, validation causale et pilote restent à réaliser.
