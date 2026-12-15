# REKOA G7a / 0.8.1 — Poste PCM

Présentation uniquement. Le moteur et la candidate 0.7.8 restent gelés. L'adaptateur G7a remplace seulement les trois ressources statiques (`/`, `/pcm.js`, `/pcm.css`) ; le contrat OpenAPI et les routes métier restent identiques. Les fichiers G6d sont conservés.

## Nouveautés
- Accueil sur le tableau de bord, sept indicateurs calculés à partir des dossiers réellement accessibles (pas de KPI industriels ni de criticité inventés).
- File de travail classée par état ; accès au dossier en un clic.
- Trois colonnes : file/contexte, assistance et décision, preuves/sources. File à hauteur bornée, création repliable. Les questions documentaires et l'action serveur précèdent le diagnostic technique détaillé.
- Comptage visuel des profils soutenus, contradictoires, à établir et non concordants. Les références et les preuves sont conservées. Ces profils restent des signalements et non des causes validées.
- Responsive prévu à 1366, 1024 et 390 px ; toutes les ressources sont locales. La validation navigateur reste distincte du test statique.

## Windows (PowerShell)
```powershell
cd C:\Projects\rekoa_gate7a_v0.8.1
$Py = 'C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe'
$Csv = 'C:\Data\rekoa-mta-octobre.csv'
& $Py tools\verify_package.py --manifest manifest.json
& $Py tools\verify_gate7a.py --out evidence/local/gate7a.json
& $Py tools\browser_g7a.py --out evidence/local/browser_g7a
& $Py tools\serve_pcm_7a.py --outage-csv $Csv --port 8765
```
Option `--consolidated` pour 225 tests SQLite prévus. Le navigateur peut être spécifié avec `--browser-path` si nécessaire. Le script navigateur utilise un CSV de test et un serveur HTTP loopback ; il vérifie les profils, la mémoire, les révisions, la clôture avec preuve, la navigation et le reflow. En cas d'échec, conserver le rapport et la trace. La commande de lancement est un atelier temporaire. Le jeton de session doit rester local ; arrêter le serveur après usage. Aucun équipement réel n'est contrôlé. Ne pas exposer ce lanceur sur Internet.

## Limites
Tests G6d 214 SQLite et 16 PostgreSQL rapportés par l'opérateur le 7 décembre 2026 ; non réexécutés ici. G7a ne valide pas l'ergonomie visuelle en l'absence de navigateur fonctionnel. Pas de campagne comparative réservée, pas de validation causale, pas de certification de sécurité, pas de restauration PostgreSQL ni de test d'isolation OS. Pas de stockage durable de la base du démonstrateur. Le module technique reste distinct de l'autorité G2. Les titres et informations de démonstration sont explicites. Aucune mesure de gain UX ou de productivité n'est revendiquée.
