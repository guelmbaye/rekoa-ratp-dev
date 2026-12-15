# G8e — v0.8.8-hotfix1 — Validation corrective

Version applicative inchangée (0.8.8). Révision de validation hotfix1. Aucun changement moteur, UI, API, connaissance ou test métier. Le manifeste original est conservé sous evidence/upstream/gate8e_manifest.json. Les scripts de validation G8e corrigent trois blocages : délai trop court, sélection du summary externe, séparation de la suite locale et des 13 tests PostgreSQL/pgvector réels. Le test live d'origine reste strict et inchangé.

## PowerShell (Python existant)

```powershell
$Py = 'C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe'
& $Py tools/verify_package.py
& $Py tools/verify_gate8e.py --timeout 1800 --out evidence/local/gate8e.json
& $Py tools/browser_g8e.py --out evidence/local/browser_g8e
& $Py tools/regression_g8e.py --mode local
```

Attendus : PASS_PACKAGE, PASS_GATE8E_INDUSTRIAL_KNOWLEDGE_CONTRACTS (123), PASS_BROWSER_G8E_ASGI_FIXTURE, PASS_LOCAL_REGRESSION (735). Le rapport local indique 13 tests hors périmètre, PostgreSQL NOT_RUN. Le timeout produit un rapport FAIL_GATE8E et un code non nul. Node est requis pour la syntaxe JS. Les fixtures n'attestent ni l'inférence réelle ni l'aptitude industrielle.

## PostgreSQL réel (base jetable exclusivement)

Docker opérationnel et image pgvector/pgvector:pg16 présente localement ; si nécessaire, charger ou télécharger l'image au préalable. Le script utilise un conteneur dédié, un port loopback aléatoire et supprime le conteneur à la fin. Ne jamais utiliser une base de production.

```powershell
& .\tools\test_postgres_g8e.ps1 -Python $Py
```

Attendu : PASS_POSTGRES_LIVE_REGRESSION (13). Ce contrôle ne certifie pas l'intégration de toutes les nouvelles routes G8e sur PostgreSQL ; il exécute les 13 tests historiques de classement réel. Les autres gates et l'inférence réelle sont indépendants. Le rapport de préflight modèle ne prouve pas une inférence. Ne pas diffuser de jeton de session. En cas de blocage, conserver les rapports et le journal sans secrets.

Les rapports de référence antérieurs ne sont pas distribués dans evidence/local. Les nouveaux rapports sont générés localement et ne font pas partie du manifeste.
