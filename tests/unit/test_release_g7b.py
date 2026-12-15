import unittest,tempfile,csv
from pathlib import Path
from tools.release_g7b import preflight,ROOT
from tools.adaptive_g6b2c import History
from tools.rehearse_g7b import run

class Release(unittest.TestCase):
    def test_no_csv(self):
        r,h=preflight();self.assertEqual(r['status'],'PASS_RELEASE_PREFLIGHT');self.assertEqual(h.summary()['status'],'NOT_LOADED');self.assertFalse(r['os_isolation_verified']);self.assertEqual(r['host'],'127.0.0.1')
    def test_require_real_csv(self):
        with self.assertRaisesRegex(ValueError,'OCTOBER_CSV_DIGEST_MISMATCH'):preflight(require_october=True)
    def test_no_silent_model_fallback(self):
        with self.assertRaisesRegex(ValueError,'AI_MODE_REQUIRES'):preflight(mode='ai')
    def test_pcm_model_rejected(self):
        with self.assertRaisesRegex(ValueError,'MODELS_REQUIRE'):preflight(model_dir='dummy')
    def test_port_rejected(self):
        with self.assertRaisesRegex(ValueError,'INVALID_LAUNCH'):preflight(port=0)
    def test_upstream(self):
        import json
        old=json.loads((ROOT/'evidence/upstream/gate7a_manifest.json').read_text(encoding='utf-8'));cur={x['path']:x for x in json.loads((ROOT/'manifest.json').read_text(encoding='utf-8'))['files']};self.assertEqual(len(old['files']),390);self.assertTrue(all(cur.get(x['path'])==x for x in old['files']))
    def test_rehearsal_without_csv(self):
        r=run(History());self.assertEqual(r['checks_passed'],16);self.assertFalse(r['industrial_validation']);self.assertEqual(r['reserved_primary_runs_executed'],0)
    def test_rehearsal_fixture_csv(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fixture.csv'
            with p.open('w',newline='',encoding='utf-8') as f:
                w=csv.writer(f);w.writerow(['row_id','observed_at','event','equipment','outage_start','reason','is_upcoming','estimated_return']);w.writerow(['1','2026-10-01T12:00:00','added','FIXTURE-EL','2026-10-01','Door problem','false',''])
            pre,h=preflight(csv=p);self.assertFalse(pre['matches_october_export']);self.assertEqual(run(h)['checks_passed'],16)
