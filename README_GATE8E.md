# G8e — 0.8.8 — Industrial Knowledge Engine : profils de signalement et dossier spécialiste

## Périmètre
Extension informative, locale et versionnée du diagnostic ascenseur pour DEMO-A / A. Tous les fichiers enregistrés de G8d sont conservés à l'identique. G2 inchangé ; l'interface Focus Maintenance est conservée. Base temporaire de démonstration. Aucun geste physique, aucune connexion OT, aucune autorisation industrielle, aucune cause certaine, aucune attestation de remise en service. Le dossier spécialiste est une projection de la synthèse attribuée, non un transfert effectif, non une preuve G2. Il est inclus dans le brouillon exportable et dans les synthèses enregistrées consultables. L'export contrôlé G2 n'est pas modifié.

## Connaissances et provenance
`industrial_knowledge/elevator_report_v2.json` : 12 questions, 9 profils non exclusifs, 6 domaines et 5 références (3 héritées, 2 nouvelles). Les deux nouvelles sources publiques ont été consultées le 11 décembre 2026 :
- KONE, Smart elevators keep hospitals in motion 24/7, 5 mai 2020, sections How are my doors doing? et An eye always on site. https://www.kone.com/global/en/newsroom/stories/smart-elevators-keep-hospitals-in-motion.html — le récit décrit une durée d'ouverture inhabituelle et une alerte de surchauffe de l'entraînement. Source constructeur, récit promotionnel, pas des données de tickets ou un manuel applicable. Aucun seuil ni geste repris.
- KONE E-Link, sections 3. Record et 4. Review. https://www.kone.com/en-us/advanced-people-flow-solutions/kone-e-link.html — décrit l'historique événementiel et les rapports de défauts. Aucun raccordement à E-Link et aucune interprétation de code constructeur. Les critères de disponibilité des documents sont une adaptation ENTSI.
Les textes embarqués sont des paraphrases et des références, non des copies intégrales. Les trois sources héritées conservent leur provenance G6b2f ; elles ne sont pas nouvellement auditées. Les critères, questions et priorités sont des règles de tri ENTSI non validées par un spécialiste RATP Dev. Les scénarios sont fictifs. L'historique MTA optionnel reste indépendant, sans association automatique ni cause confirmée.

## Gouvernance
La publication simulée INFO-KB-ELEVATOR-DIFF-v2 remplace v1 via le cycle existant (auteur, approbateur, éditeur séparés). L'exécution exige publication exacte, empreinte du modèle, rôle, contexte et révision actuels. Les anciennes synthèses ne sont pas réinterprétées, restent historiques ; les alertes visibles enregistrées persistent. Pas de migration de base utilisateur ni de données industrielles : les tests utilisent une base de démonstration. La mémoire demeure limitée à l'acteur et son habilitation ; pas de gestion partagée des alertes ni levée d'alerte. Les règles ne sont pas homologuées. L'inférence réelle, PostgreSQL pour cette version, isolation OS, benchmark réservé et validation industrielle restent hors preuve de ce gate.

## PowerShell
```powershell
& $Py tools/verify_package.py --manifest manifest.json
& $Py tools/verify_gate8e.py --out evidence/local/gate8e.json
& $Py tools/browser_g8e.py --out evidence/local/browser_g8e
& $Py tools/release_g8e.py --outage-csv $Csv --require-october-export --model-dir $Embed --llm-dir $Llm --port 8765 --threads 2
```
Omettre ensemble les deux arguments modèles pour le mode manuel. Omettre CSV et `--require-october-export` si CSV absent. Arrêter le serveur de la version précédente avant lancement. Ne pas partager le jeton de session.

## Recette manuelle complémentaire
Dans LAB-01 : ouvrir, commencer qualification, sélectionner et confirmer DEMO-A / A, ouvrir « Examiner les symptômes de l’ascenseur (facultatif) ». Utiliser uniquement les données de l'exercice fictif :
1. Danger explicitement absent dans un compte rendu fictif ; porte mentionnée ; arrêt inattendu et écart de niveau explicitement absents. Obstacle et défaut d'alignement explicitement absents. Durée d'ouverture inhabituelle mentionnée. Alimentation, bruit, échauffement explicitement absents. Journal identifié, rapport antérieur non établi. Chaque réponse doit avoir une origine et une référence de test.
2. Attendu : profil de durée inhabituelle soutenu, dossier spécialiste avec journal signalé disponible et rapport antérieur non établi, cause non confirmée. Enregistrer la synthèse avec motif, la consulter. Vérifier que les preuves G2 sont inchangées.
3. Nouveau brouillon : danger non établi => alerte de sécurité. Enregistrer. Retour à qualification puis changement de contexte ; la synthèse devient historique, l'alerte reste visible. Ne pas assimiler clôture documentaire à une remise en service.

## Résultats de référence
Le rapport de vérification local est généré par le lanceur. 123 tests sélectionnés (92 hérités, 31 nouveaux) et contrôle syntaxique JS ; le navigateur a son propre rapport. La campagne réservée n'est pas exécutée.
