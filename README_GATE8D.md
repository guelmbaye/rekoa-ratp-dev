# G8d — 0.8.7 : cohérence sécurité / résultat documentaire
Préparation du moteur de connaissances : correctif de présentation prioritaire issu de la recette LAB-01 du 11 décembre 2026. Aucun enrichissement causal dans cet incrément.

- Tous les fichiers enregistrés de G8c restent inchangés. Nouveau lanceur et UI versionnée.
- Projection serveur en lecture seule des synthèses accessibles à l'acteur courant, via les contrôles de mémoire existants. Les alertes enregistrées restent visibles après changement de révision, de contexte et clôture documentaire ; elles restent historiques si le contexte change.
- Pas de mécanisme de levée d'alerte, pas de preuve G2, pas d'autorisation, pas de diagnostic causal. Un brouillon non sauvegardé n'est pas couvert. Les rapports d'autres acteurs non accessibles ne sont pas couverts. Aucun indicateur d'absence de danger. Le moteur G2 et le scénario fictif sont inchangés.
- La clôture documentaire reste possible en simulation ; elle ne prouve ni réparation ni remise en service. Pour un pilote, un circuit de sécurité métier gouverné et validé par l'exploitant reste nécessaire.

PowerShell :
```
& $Py tools/verify_package.py --manifest manifest.json
& $Py tools/verify_gate8d.py --out evidence/local/gate8d.json
& $Py tools/browser_g8d.py --out evidence/local/browser_g8d
& $Py tools/release_g8d.py --outage-csv $Csv --model-dir $Embed --llm-dir $Llm --port 8765 --threads 2
```
Omettre les deux arguments modèles ensemble pour un parcours manuel et le CSV si indisponible. Vérifier les variables PowerShell avant lancement. Base temporaire. Aucun résultat industriel.

Recette de référence : navigateur Chromium de l’environnement de génération bloqué par politique administrateur (ERR_BLOCKED_BY_ADMINISTRATOR). Exécution Playwright locale requise. Aucun contournement de cette politique.
