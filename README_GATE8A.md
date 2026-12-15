# REKOA 0.8.3 — G8a : identité et simplicité
Les 397 fichiers de 0.8.2 restent inchangés. Deux adaptateurs de présentation harmonisés, bases distinctes. Aucune nouvelle autorité, route de commande, procédure ou donnée industrielle. Logos dans assets/brand.

## Windows (environnement déjà installé)
```powershell
$Py = "C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe"
$Csv = "C:\Data\rekoa-mta-octobre.csv"
& $Py tools\verify_package.py --manifest manifest.json
& $Py tools\verify_gate8a.py --out evidence/local/gate8a.json
& $Py tools\rehearse_g8a.py --outage-csv $Csv --require-october-export --out evidence/local/gate8a_rehearsal.json
& $Py tools\browser_g8a_pcm.py --out evidence/local/browser_g8a_pcm
& $Py tools\browser_g8a_ai.py --out evidence/local/browser_g8a_ai
& $Py tools\release_g8a.py --outage-csv $Csv --require-october-export --port 8765
```
En deuxième fenêtre :
```powershell
$Py = "C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe"
$Embed = "C:\Models\rekoa-minilm-l12"
$Llm = "C:\Models\rekoa-qwen25-05b"
& $Py tools\release_g8a.py --mode ai --model-dir $Embed --llm-dir $Llm --port 8766 --threads 2 --out evidence/local/ai_preflight_8a.json
```
Mode IA : ouvrir INC-DEMO-01 depuis le tableau de bord, commencer la qualification, confirmer DEMO-A/A, analyser le signalement, revoir les propositions. Préflight != inférence. Le test navigateur AI utilise le mode documentaire sans modèle. PCM : ouvrir LAB-01, lire le signalement central, suivre la qualification, compléter le contexte à droite, consulter source et preuves. Diagnostic technique et historique repliables. Résolution documentaire uniquement sur preuve fictive. Escalade non résolue. Bases temporaires, aucune preuve d'isolation OS.

Limites : pas de fusion des deux ateliers, pas de validation industrielle, pas de mesure de gain UX ; campagne réservée et obligations G6d restent ouvertes. Les tests HTTP ne remplacent pas la recette navigateur. Ne pas publier les jetons de session.
