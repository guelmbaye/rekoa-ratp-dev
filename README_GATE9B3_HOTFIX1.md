# G9b3 v0.9.3 — hotfix1 (diagnostic de concurrence)

Le rapport local original prouve une recherche MiniLM réelle (648 ms), puis un AssertionError après détection du verrou IA. La cause exacte de ce rapport n'est pas établie. Une course intermittente SESSION_BUSY a toutefois été reproduite sur HTTP : la réponse précédait la libération de la session. La passerelle G9b3 diffère uniquement par une barrière de fin de réponse après libération des verrous et nettoyage. Aucun changement des modèles, de l'UI ou des règles métier. Le rapport d'origine est conservé, sans requalification en PASS.

Le nouveau probe journalise les étapes et uniquement méthode, route fixe, statut attendu/obtenu, code d'erreur allowlisté et durée. Il récupère le résultat A même si B échoue. Aucun retry automatique, aucune désactivation de contrôle. Le refus de la seconde IA est demandé tôt pendant le chevauchement. Un succès hors chevauchement n'est pas un PASS. Une réponse inattendue pendant le chevauchement est un FAIL. Les fixtures ne comptent jamais comme inférence réelle. Les tests HTTP ajoutent un délai déterministe après l’envoi de la réponse pour reproduire la course sur le code initial et contrôler la correction.

PowerShell depuis la racine du nouveau package, serveur précédent arrêté :

```
$Py = "C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe"
$Embed = "C:\Models\rekoa-minilm-l12"
$Llm = "C:\Models\rekoa-qwen25-05b"
& $Py tools\verify_package.py --manifest manifest.json
& $Py -m unittest tests.unit.test_g9b3_model_probe -v
& $Py tools\probe_g9b3_models.py --model-dir $Embed --llm-dir $Llm --threads 2 --out evidence/local/g9b3_models.json
```

Transmettre le nouveau rapport même en cas d'échec. Ne pas transmettre de jetons ni journaux non filtrés. Suite de non-régression (186 tests) : `& $Py tools\verify_gate9b3.py --timeout 3600 --out evidence/local/gate9b3.json`. Aucun test industriel ni audit de sécurité réalisé ici. G9c reste conditionné à la preuve de concurrence et à l'audit pré-exposition.
