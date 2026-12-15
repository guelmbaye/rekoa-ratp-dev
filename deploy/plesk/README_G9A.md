# G9a — répétition privée sur VPS ENTSI / Plesk

HOLD_PUBLIC_DEMO. Ce document et l'unité exemple préparent une répétition privée, pas un déploiement Internet autorisé. L'application reste en boucle locale, en base SQLite temporaire, un processus et deux acteurs de simulation. Les jetons ne sont pas individuels par visiteur. Aucun accès anonyme, aucun lien OT. Les jetons de la session ne doivent pas être partagés ni stockés dans Git, les journaux ou les rapports.

## Préparer (administrateur VPS)
- Créer un compte système `rekoa` sans privilèges et un répertoire de code en lecture seule `/opt/rekoa/releases/0.9.0` ; vérifier le ZIP et son manifeste. Créer `evidence/local` en écriture pour `rekoa`, hors publication HTTP. Ne pas placer le dépôt sous `httpdocs`.
- Installer Python 3.12/3.13 dans `/opt/rekoa/venv`, les dépendances listées dans `requirements-g3.txt`, `requirements-g5b.txt`, Torch CPU et modèles verrouillés (procédure des README G5). Les dépendances transitives ne sont pas entièrement verrouillées : vérifier versions, vulnérabilités et établir un lock avant exposition. Copier les modèles locaux hors dépôt. Ne pas réutiliser un venv Windows.
- Tester l'intégrité, les contrats, le probe réel et le lancement en boucle locale. L'exemple systemd doit être adapté à l'OS et aux chemins réels. `systemd-analyze verify` puis contrôles des permissions, des limites de ressources, de l'egress et des journaux ; aucune de ces protections n'est certifiée par ce package.
- Une fois les chemins et permissions vérifiés, copier l'unité exemple dans `/etc/systemd/system/rekoa-rehearsal.service`, recharger systemd et lancer uniquement pour la répétition privée. Le fichier de jetons est en `/run/rekoa-rehearsal/session.json`, mode 0600, accessible seulement à l'administrateur et à l'utilisateur de service. Ne pas en copier le contenu dans des logs ou dans ChatGPT. Arrêt/restart du processus = nouvelle base de simulation et nouveaux jetons. Retirer le fichier de session périmé avant un nouveau démarrage si le gestionnaire ne l'a pas supprimé.
- Accéder en tunnel SSH depuis un poste autorisé : `ssh -N -L 8765:127.0.0.1:8765 utilisateur@vps` puis `http://127.0.0.1:8765`. Ne pas ouvrir 8765 au pare-feu ni créer de proxy public.

## Conditions de passage au profil Demo HTTPS (lot G9b)
1. Isolation réelle par visiteur (aucun jeton partagé, base/état et mémoire isolés), expiration et révocation côté serveur, reset authentifié et borné à sa propre session.
2. Tester limites de requêtes, concurrence, CPU/mémoire, injection, accès croisé, gestion des erreurs et protection des secrets ; revue des dépendances, configuration de l'hôte, journaux et vérification de l'absence d'egress.
3. Recette navigateur desktop/mobile sur HTTPS réel, tests de modèles sur VPS, campagne sécurité et PostgreSQL de référence (si profil PostgreSQL utilisé), aucune donnée confidentielle.
4. Ensuite seulement configurer le sous-domaine `rekoa.e-ntsi.com` dans Plesk, certificat HTTPS, accès jury individuel contrôlé, reverse proxy vers loopback, refus des routes d'administration et documentation de l'arrêt d'urgence. Vérifier l'origine et les en-têtes transmis, les tailles/délais et l'absence de mise en cache des réponses privées. Aucun proxy prêt à publier n'est fourni dans G9a.

Le mode industriel on-premise est distinct et nécessite les procédures, habilitations et validations de l'exploitant. Aucun résultat de ce démonstrateur n'atteste une réparation réelle.
