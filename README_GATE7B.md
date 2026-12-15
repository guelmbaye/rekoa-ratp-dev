# REKOA — Release candidate 0.8.2 (G7b)

**Démonstrateur local, non homologué.** Aucun raccordement OT, aucune commande industrielle, aucune procédure RATP Dev approuvée. G7b est une livraison de préparation de démonstration et non un déploiement industriel. Les 390 fichiers enregistrés de G7a restent inchangés. L'interface PCM conserve donc le pied de page G7a / 0.8.1. Le manifeste G7b identifie l'enveloppe de distribution.

## 1. Installation sur le poste déjà préparé
Extraire dans `C:\Projects\rekoa_gate7b_v0.8.2`. Réutiliser le venv déjà installé. Pas de pip, npm, Docker ni téléchargement requis pour le mode PCM. Le CSV MTA est fourni séparément par l'opérateur; il n'est pas inclus dans cette archive.

```powershell
cd C:\Projects\rekoa_gate7b_v0.8.2
$Py = 'C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe'
$Csv = 'C:\Data\rekoa-mta-octobre.csv'
& $Py tools\verify_package.py --manifest manifest.json
& $Py tools\release_g7b.py --check-only --outage-csv $Csv --require-october-export
& $Py tools\rehearse_g7b.py --outage-csv $Csv --require-october-export --out evidence/local/gate7b.json
& $Py tools\browser_g7a.py --out evidence/local/browser_g7a_rc
& $Py tools\release_g7b.py --outage-csv $Csv --require-october-export
```
Ouvrir http://127.0.0.1:8765 et copier le jeton AGENT-A de la console dans le formulaire. Ne pas filmer, publier ni partager le jeton. Arrêter avec Ctrl+C ; la base est temporaire, un nouveau lancement recrée les quatre dossiers de formation. Exporter les dossiers utiles avant arrêt. Le mode PCM sans CSV est également possible en omettant les deux options CSV; il affiche explicitement NOT_LOADED. Le CSV ne constitue pas des tickets de maintenance ni une preuve de réparation.

## 2. Atelier IA local séparé (optionnel)
Le poste PCM G7a ne charge pas de LLM. Pour montrer la recherche sémantique et l'extraction assistée, un second lanceur reprend le module G5e4 déjà existant et les modèles verrouillés. Il ne partage pas la base PCM. Ne pas présenter cette séquence comme une inférence réalisée dans l'interface G7a. Ne pas choisir une réponse de modèle à l'avance. En cas d'échec, montrer le fallback documentaire et déclarer la limite.

```powershell
$Embed = 'C:\Models\rekoa-minilm-l12'
$Llm = 'C:\Models\rekoa-qwen25-05b'
& $Py tools\release_g7b.py --mode ai --model-dir $Embed --llm-dir $Llm --check-only --out evidence/local/ai_preflight.json
& $Py tools\release_g7b.py --mode ai --model-dir $Embed --llm-dir $Llm --port 8766 --threads 2 --out evidence/local/ai_preflight.json
```
Ouvrir http://127.0.0.1:8766. Le jeton est distinct. Le préflight vérifie les inventaires et poids, pas la qualité d'inférence. Le mode IA nécessite les dépendances et modèles déjà installés hors du package. Ne pas enregistrer le jeton. Arrêter les deux serveurs à la fin.

## 3. Preuves et périmètre
La répétition vérifie les services applicatifs avec TestClient (HTTP ASGI, pas Chromium ni OS). LAB-01 résolution documentaire vérifiée; LAB-02 contexte A/B/A et nouvelle décision; LAB-03 escalade fictive non assimilée à une résolution. Les états sont fabriqués par les vraies commandes, et non par modification de base ou capture statique. Cette répétition ne modifie pas l'atelier interactif.

Les tests G6d 214 SQLite + 16 PostgreSQL sont des résultats communiqués par l'opérateur le 7 décembre. Les tests G6b2f 156 + 13 navigateur sont des résultats communiqués le 6 décembre. Aucune campagne réservée ni validation causale. Les captures du 10 décembre attestent du tableau de bord et de l'escalade manuels, pas d'une recette navigateur complète.

Voir `docs/DEMO_JURY_G7B.md` pour le déroulé, et `docs/RELEASE_LIMITS_G7B.md` pour les affirmations autorisées. Le manifeste protège l'intégrité relative à une référence fournie, pas l'authenticité cryptographique de l'éditeur. Le préflight ne teste pas l'isolation réseau de l'OS ni toutes les vulnérabilités. Aucun mode de production.
