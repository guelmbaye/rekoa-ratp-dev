# G5e4 — Integrated Knowledge Workspace (0.6.8)

Démonstrateur exclusivement synthétique. Le catalogue informatif ne modifie pas les procédures, les preuves ni les autorisations. Les 265 fichiers G5e3 HF1 restent identiques. Le rapport G5e3 est une preuve opérateur, non une exécution locale. G5e4 teste les composants affectés, pas une nouvelle exécution de Qwen ou des 419 tests historiques.

## Windows
Réutiliser Python du G5b2. Vérifier `tools/verify_package.py --manifest manifest.json`. Puis `tools/verify_gate5e4.py --api-only` (code 2 si seul SQLite est vérifié), ou `tools/test_postgres_g5e4.ps1 -Image $Image -Python $Py` après inspection et Unblock-File. Le PASS exige les deux bases et les navigateurs; aucun modèle nécessaire. Le rapport se trouve dans `evidence/local/gate5e4.json`. Les nouveaux tests ciblés exécutent 38 + 11 + 8 + 13 = 70 contrôles par base, soit 140 si tout passe. Les rapports antérieurs ne sont pas additionnés aux nouvelles exécutions.

## Démonstration
`tools/serve_pcm_5e4.py --model-dir C:\Models\rekoa-minilm-l12 --llm-dir C:\Models\rekoa-qwen25-05b --port 8765`.
Les modèles sont optionnels; aucun réseau externe requis au runtime pour ce chemin. Base jetable, dossiers supprimés à l'arrêt. Ne pas transmettre les jetons affichés. Le catalogue INFO-REPERE-PCM-v1 est prépublié par trois rôles distincts (simulation seulement).

1. AGENT-A : créer un dossier ou reprendre INC-DEMO-01, démarrer la qualification et confirmer DEMO-A / A. Signalement fictif : « La référence de l'équipement est lisible. La fiche de suivi est indisponible. »
2. Dans la bibliothèque, choisir Catalogue informatif, rechercher INFO-REPERE-PCM-v1. Le registre indique la référence FORM-SUIVI-A, **pas** la disponibilité de la fiche. Vérifier l'extrait et la provenance; même requête en Référentiel opérationnel : abstention.
3. Revenir au dossier. Dans la zone centrale, analyser si Qwen est disponible, ou saisir les observations humaines. Examiner chaque extrait, ne confirmer que les observations effectivement établies dans la simulation. Si C2 est confirmée fausse, ne pas la remplacer artificiellement par vraie pour obtenir une résolution. Pour le parcours NEED_EVIDENCE, utiliser un dossier distinct où C2 est réellement inconnue. C1 confirmée vraie et C2 inconnue : CHK-01. Le résultat de la vérification documentaire fictive doit être saisi explicitement. La résolution est conditionnée par une preuve de résultat et sa confirmation humaine. Le parcours de blocage/escalade reste distinct. Aucun geste sur équipement réel.
4. Gouvernance : se connecter successivement en AUTHOR-A, APPROVER-A, PUBLISHER-A. Importer le JSON `examples/information/fiche_suivi_v1.json` via le formulaire; soumettre, approuver puis publier avec motif. Vérifier visibilité agent et retrait. Le catalogue reste séparé de G2 et du LLM.

## Limites
Pas de PDF/OCR, pas d'import générique de procédure opérationnelle, pas de signature numérique, pas de mesure d'impact réelle, pas de validation UX manuelle complète. Qwen reste une option non supérieure au comparateur sur le jeu de développement. L'interface conserve le même moteur de revue. La sécurité réseau/OS et le benchmark indépendant restent ouverts; aucun PASS global G5 ni pilote industriel autorisé.
