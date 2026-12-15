# G9a — v0.9.0-hotfix1 (validation only)

No application code, model configuration, G2 rules, or API changes. Internal application version stays 0.9.0.

- Browser assertion now selects the LAB-ESC-01 card and requires the full displayed safety message, including the distinction between absence of visible alerts and unestablished safety. No check removed. Reports are written explicitly as UTF-8 (including on Windows).
- Contract verifier labels its new reports hotfix1.
- Upstream evidence: the original manifest and three operator reports from 14 Dec 2026. The browser failure report is transcoded from Windows CP1252 to UTF-8; the contents are otherwise unchanged. These reports apply to the original v0.9.0, not a fresh hotfix run. No combined full-gate PASS is claimed.

## Validate from the extracted release root

```powershell
$Py = "C:\Projects\rekoa_gate5b2_v0.6.2\.venv\Scripts\python.exe"
& $Py tools\verify_package.py --manifest manifest.json
& $Py tools\browser_g9a.py --out evidence/local/browser_g9a
```

Expected browser status: PASS_BROWSER_G9A_ASGI_FIXTURE, 13 checks. If another check fails, keep the report and screenshots. The prior real-model smoke and 151 contract tests remain evidence for the unchanged application files, not for newly executed hotfix tests. Optional fresh contracts: `& $Py tools\verify_gate9a.py --timeout 1800 --out evidence/local/gate9a.json`.

G9b remains a separate implementation milestone. Keep the public deployment on HOLD. No industrial authorization, no physical return-to-service proof, no verified OS isolation or public visitor isolation.
