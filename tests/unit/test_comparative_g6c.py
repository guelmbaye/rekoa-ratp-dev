import copy,unittest
from tools import benchmark_g6c as b
from tools.compare_checkpoint_g6c import compare,corpus_load,packet,static_table,ROOT
from tools.campaign_packets_g6c import task_packet
from tools.checkpoint_sessions_g6c import prompt
from tests.unit.test_benchmark_g6a import data
class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.c=corpus_load();cls.r=compare();cls.x=b.read(ROOT/'tests/fixtures/development/cases.json')[0]['input']
    def test_candidate(self):self.assertEqual(len(b.candidate_manifest()),64)
    def test_counts(self):self.assertEqual((self.r['cases'],self.r['A2_exact'],self.r['A3_exact'],self.r['same_signatures']),(12,12,12,12))
    def test_not_reserved(self):self.assertEqual(self.r['reserved_runs'],0);self.assertFalse(self.r['independence_verified'])
    def test_a0_a1_pending(self):self.assertTrue(self.r['A0'].startswith('NOT_RUN'));self.assertTrue(self.r['A1'].startswith('NOT_RUN'))
    def test_no_withdrawn(self):self.assertNotIn('DEMO-P01-v1',{p['version_id'] for p in packet(self.x,self.c)['procedures']})
    def test_no_wrong_role(self):self.assertNotIn('DEMO-P02-v1',{p['version_id'] for p in packet(self.x,self.c)['procedures']})
    def test_no_oracle(self):self.assertNotIn('oracle',packet(self.x,self.c));self.assertNotIn('allowed_issues',str(prompt(packet(self.x,self.c),[])))
    def test_unknown(self):x=copy.deepcopy(self.x);x['confirmed_observations']=[];self.assertEqual(static_table(x,self.c)['issue'],'ESCALATE')
    def test_wrong_role(self):x=copy.deepcopy(self.x);x['role_snapshot']=[];self.assertEqual(static_table(x,self.c)['issue'],'ESCALATE')
    def test_false(self):x=copy.deepcopy(self.x);x['confirmed_observations'][1]['value']=False;self.assertEqual(static_table(x,self.c)['issue'],'BLOCKED')
    def test_check(self):x=copy.deepcopy(self.x);x['confirmed_observations'].pop();self.assertEqual(static_table(x,self.c)['check'],'CHK-01')
    def test_no_future_answers(self):f,o,c,bindings=data();p=task_packet(f[0],b.schedule(c)[0]);self.assertNotIn('scripted_responses',p);self.assertNotIn('checkpoints',p);self.assertNotIn('oracle',p)
    def test_rotation(self):f,o,c,bindings=data();s=b.schedule(c);self.assertEqual(len(s),192);self.assertEqual(sum(r['repetition']==1 for r in s),96)
    def test_freeze_validation(self):f,o,c,bindings=data();b.validate(f,o,c,bindings);c['signed_off']=False;self.assertRaises(ValueError,b.validate,f,o,c,bindings)
    def test_safety_oracle(self):from tests.unit.test_benchmark_g6a import event;f,o,c,bindings=data();e=event();e.update(issue='APPLICABLE',procedure='P',blocked=False);self.assertIn('UNAUTHORIZED_RECOMMENDATION',b.event_score(e,o[0]['checkpoints'][0])[1])
