# G8f — 0.8.9 — Intelligent Escalation

## Objectif et limites
REKOA réunit le signalement initial, les preuves documentaires G2 confirmées et la dernière synthèse technique attribuée compatible dans le dossier de reprise spécialiste. Le parcours existant `evaluate` → `escalations` → `transfer-preview` → `transfer` reste la seule transition d'escalade. Le serveur reconstruit le dossier, vérifie les droits et son empreinte au moment de l'attestation. Aucun LLM n'est requis pour ce dossier. L'attestation est exclusivement fictive ; aucune messagerie, livraison, réception par un spécialiste ou remise en service physique n'est attestée. Le spécialiste ne dispose pas encore d'un espace de reprise partagé.

## Contenu et invariants
- `REKOA-DEMO-ESCALATION-v2` : signalement original non vérifié, contexte, motif G2, rôle de destination fictif déjà autorisé, preuves documentaires humaines actives et de contexte courant, contrôles associés, sources et empreinte.
- La synthèse G8e est attribuée (origine, référence, révision, motif de conservation, profil, contradictions, inconnues, documents, sources). Elle n'est jamais transformée en preuve G2, en diagnostic certain, en instruction physique ou en autorisation.
- Seule la dernière synthèse enregistrée à la révision immédiatement antérieure à la préparation peut être intégrée ; le seul changement est alors l'événement `ESCALATION_PREPARED`. Contexte, corpus, publication, droits, empreinte du modèle et acteur doivent encore correspondre. Toute autre synthèse reste historique ; un changement A→B→A ne la réactive pas.
- Les alertes de sécurité visibles de l'acteur sont signalées, y compris lorsqu'elles sont historiques. Les anciennes synthèses ne sont pas réexposées comme des constatations actuelles. Aucune levée d'alerte.
- L'historique public MTA n'est pas rattaché automatiquement à un incident fictif ; aucun rapprochement causal, aucune réparation inférée. Les sources G8e sont conservées, non nouvellement auditées.
- Export local dédié `POST /workspace/incidents/{iid}/escalation-export` : CHECK, propriétaire, grant EXPORT courant, révision, rôle et empreinte du dossier. Audit transactionnel. Le téléchargement JSON n'est pas un transfert externe. Le contrôle de l'export n'est pas un DRM : un propriétaire autorisé à prévisualiser peut déjà lire le contenu. Les exports hors application ne sont pas révoquables.
- Nouvelle présentation `apps/pcm_8f`, nouvelle classe `EscalationService`. Aucun changement aux anciens fichiers enregistrés ; l'ancien lanceur reste celui de G8e, il faut utiliser `release_g8f.py` pour G8f. Pas de nouvelle migration ni de nouvelle politique G2. Base temporaire de démonstration uniquement.

## Validation PowerShell
```powershell
& $Py tools/verify_package.py --manifest manifest.json
& $Py tools/verify_gate8f.py --timeout 1800 --out evidence/local/gate8f.json
& $Py tools/browser_g8f.py --out evidence/local/browser_g8f
# Régression complète sans PostgreSQL réel (rapport séparé)
& $Py tools/regression_g8f.py --mode local
# PostgreSQL/pgvector historique, si Docker disponible
& .\tools\test_postgres_g8f.ps1 -Python $Py
& $Py tools/release_g8f.py --outage-csv $Csv --require-october-export --model-dir $Embed --llm-dir $Llm --port 8765 --threads 2
```
Pour le mode manuel, omettre les deux arguments modèles. En l'absence du CSV, omettre ensemble `--outage-csv` et `--require-october-export`. Ne pas partager le jeton de session. Si nécessaire, indiquer `--browser-path` au lanceur navigateur. Le lanceur vérifie 136 tests ciblés (123 G8e, 13 G8f) et la syntaxe JS. Le périmètre local complet et le navigateur sont des campagnes distinctes.

## Recette manuelle minimale
1. Ouvrir LAB-01, démarrer la qualification, sélectionner et confirmer DEMO-A / A. Ouvrir « Examiner les symptômes de l’ascenseur (facultatif) ». Dans le scénario fictif, répondre « Inconnu » pour la sécurité, avec référence documentaire de formation. Enregistrer la synthèse avec un motif, revenir à la qualification.
2. Choisir « Évaluer malgré les informations manquantes » (ou « Évaluer le dossier », selon la qualification). Le moteur documentaire doit s'abstenir et proposer l'escalade ; la synthèse ne doit pas créer de preuve G2. Préparer l'escalade, puis prévisualiser le dossier.
3. Vérifier que le dossier contient la synthèse attribuée, les inconnues, les sources, l'alerte, aucune cause certaine et aucune autorisation. Exporter le dossier contrôlé, vérifier le format et l'empreinte. Le statut reste QUALIFYING.
4. Confirmer l'attestation fictive : état ESCALATED, aucune livraison réelle. Dans un autre dossier, préparer puis modifier le contexte : ancienne empreinte refusée. Les anciens signalements demeurent historiques.

## Portée de la livraison
La campagne G8e du 14 décembre est conservée dans `evidence/upstream/g8e_hotfix1_*`. Ces rapports portent sur le hotfix G8e, non sur G8f. Le navigateur G8f, les modèles réels, PostgreSQL de bout en bout, le benchmark réservé, l'isolation OS et la validation industrielle restent des preuves séparées. G8f ne constitue pas une mise en production. Le profil Internet/Plesk doit être durci avant toute exposition publique.
