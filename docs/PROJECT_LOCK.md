# REKOA Product Baseline v1.0 — Gate 0

Source normative interne : dossier maître annexé, chapitres 00–17 (en particulier 03, 05–07, 10, 13, 16). E01–E07, FR-01–15 et NFR-01–08 définissent le P0 à G7, et non le périmètre de G0. FR-16/17 et voix/multimodalité avancée restent ultérieurs. Le PCM est le premier cas visé ; aucun accord ou corpus client n'est acquis.

Invariants : aucun lien industriel, aucune dépendance Internet à l'exécution, aucune autorité pour le LLM, séparation fait/extraction/hypothèse, six gardes obligatoires, filtre avant classement, invalidation par révision, preuve de résultat et confirmation humaine. Les exemples de décisions sont fabriqués pour tester leur forme ; ils ne constituent pas une preuve du fonctionnement de ces invariants. Les droits READ/CHECK/GUIDE et leur vérification serveur arrivent aux G2–G3.

B00.1 : Python de référence 3.13.5, compatible prévu 3.12–3.13 ; bibliothèque standard uniquement ; Node 22.16.0 et TypeScript 5.8.3 candidats verrouillés par version. Le verrou npm avec intégrité n'a pas pu être obtenu hors réseau. Compose de développement livré comme squelette non testé ; image non verrouillée par digest. La validation complète de l'environnement reste HOLD.
B00.2 : corpus fictif, 2 équipements, 3 versions de procédures, 2 checks, modes, annuaire fictif, critères et sources hashées. Schémas versionnés et validations de cohérence.
B00.3 : 12 cas de développement et leurs attentes séparées ; 24 identifiants réservés et protocole, pas d'oracle indépendant ni de benchmark exécuté. 32 tests de contrats et de cohérence. Les tests ne valident pas un moteur de diagnostic.

Arbitrages de G0 : validation locale via un sous-ensemble explicite de JSON Schema (pas de dépendance à un validateur externe) ; Pydantic sera introduit avec l'API ; TypeScript limité aux types partagés. Développement industriel interdit sur ces fixtures fictives. Les identifiants de statut et champs additionnels sont des conventions techniques révisables sous contrôle de version.

## Amendement v0.1.1 — validation de l'environnement
B00.1 : Node 22.16.0 ou 24.22.1 accepté ; TypeScript 5.8.3 conservé. Le verrou npm original est importé avec l'empreinte SHA-256 rapportée sur Windows ; seul engines est adapté dans une copie locale, puis npm ci hors ligne et compilation sont exécutés. L'image PostgreSQL 16 est verrouillée par RepoDigest local, démarrée sur un réseau interne temporaire et contrôlée par SQL. Les résultats ne seront acquis qu'après exécution. Le statut HOLD historique est remplacé dynamiquement par PASS_GATE0 uniquement si tous les contrôles passent. Aucun changement de contrat métier.
