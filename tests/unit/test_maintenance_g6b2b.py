import unittest,csv,io
from tools.maintenance_g6b2b import run,design,seed
from tools.outage_history_g6b2b import analyze
from tools.demo_g4b import demo
from apps.api.pcm_6b2b import create_pcm_app
from fastapi.testclient import TestClient
from packages.contracts.validation import canonical_digest
class MaintenancePaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.result=run()
    def test_nominal(self):self.assertIn('verified_training_outcome',self.result['cases'][0]['checks'])
    def test_aba(self):self.assertIn('aba_rejects_old_decision',self.result['cases'][1]['checks'])
    def test_prior_not_reused(self):self.assertIn('closed_unverified',self.result['cases'][2]['checks'])
    def test_report_boundary(self):self.assertEqual(self.result['reserved_runs'],0);self.assertFalse(self.result['real_industrial_resolution']);self.assertTrue(self.result['training_only'])
    def test_source_attribution(self):self.assertEqual(design()['source']['date'],'2017-05-01');self.assertEqual(len(design()['cases']),3);self.assertTrue(all(x['report'].startswith('EXERCICE FICTIF') for x in design()['cases']))
    def test_workspace(self):
        with demo() as (s,tokens):
            app=create_pcm_app(s)
            with s.db.transaction() as c:before=canonical_digest(s.knowledge.manifest(c))
            t=seed(s,app,tokens)
            with s.db.transaction() as c:self.assertEqual(before,canonical_digest(s.knowledge.manifest(c)))
            with TestClient(app) as c:
                h={'Authorization':'Bearer '+t};self.assertIn('G6b2b / v0.7.4',c.get('/').text);self.assertIn('labBrief',c.get('/pcm.js').text);self.assertIn('default-src',c.get('/').headers['content-security-policy'])
                self.assertEqual(c.get('/information/documents/INFO-AUDIT-MAINT-v1',headers=h).status_code,200);self.assertEqual(c.get('/ai/retrieval?q=INFO-AUDIT-MAINT-v1',headers=h).json()['hits'],[])
                self.assertEqual(c.get('/pcm/session',headers={'Authorization':'Bearer '+tokens['AUTHOR-A']}).status_code,401)
                self.assertEqual(c.get('/workspace/incidents/LAB-03/evidence',headers=h).json()['evidence'],[])
                self.assertEqual(c.get('/incidents/LAB-PAST',headers=h).json()['state'],'RESOLVED_VERIFIED')
class CsvBoundary(unittest.TestCase):
    cols=['row_id','observed_at','event','equipment','outage_start','reason','is_upcoming','estimated_return']
    def raw(self,*rows):
        b=io.StringIO();w=csv.writer(b);w.writerow(self.cols);w.writerows(rows);return b.getvalue().encode()
    def row(self,id='1',at='2026-10-01T12:00:00',event='added',start='2026-10-01',up='false'):return [id,at,event,'FAKE-EL',start,'fixture',up,'unknown']
    def test_removed_not_repaired(self):
        r=analyze(self.raw(self.row(),self.row('2','2026-10-01T13:00:00','removed')));self.assertEqual(r['candidate_episodes'][0]['last_feed_status'],'NO_LONGER_REPORTED');self.assertEqual(r['verified_repairs'],0)
    def test_return_estimate_not_proof(self):self.assertFalse(analyze(self.raw(self.row()))['candidate_episodes'][0]['resolution_verified'])
    def test_recurrence_candidate_only(self):r=analyze(self.raw(self.row(),self.row('2',start='2026-10-02')));self.assertFalse(r['possible_recurrence'][0]['confirmed_recurrence'])
    def test_planned_excluded(self):self.assertEqual(analyze(self.raw(self.row(up='true')))['candidate_episodes'],[])
    def test_missing_start(self):self.assertEqual(analyze(self.raw(self.row(start='')))['missing_start_excluded'],1)
    def test_duplicates(self):self.assertEqual(analyze(self.raw(self.row(),self.row()))['unique_rows'],1)
    def test_conflicting_duplicate(self):
        with self.assertRaises(ValueError):analyze(self.raw(self.row(),self.row(event='changed')))
    def test_tie_ambiguous(self):self.assertEqual(analyze(self.raw(self.row(),self.row('2',event='removed')))['candidate_episodes'][0]['last_feed_status'],'AMBIGUOUS_AT_LAST_TIMESTAMP')
    def test_invalid_event(self):
        with self.assertRaises(ValueError):analyze(self.raw(self.row(event='repaired')))
    def test_invalid_columns(self):
        with self.assertRaises(ValueError):analyze(b'x,y\n1,2\n')
    def test_empty(self):
        with self.assertRaises(ValueError):analyze(self.raw())
if __name__=='__main__':unittest.main()
