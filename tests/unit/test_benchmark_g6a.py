import copy,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from tools import benchmark_g6a as b

def data():
    fixtures=[];oracle=[]
    for id in b.IDS:
        fixtures.append(dict(case_id=id,task='Harness dummy, not benchmark',initial_snapshot={'demo':True},corpus_variant='dummy',actor_role='dummy',rights=[],available_observations=[],scripted_responses={},budget_ms=1000,checkpoints=['s']))
        oracle.append(dict(case_id=id,rationale='Dummy test only',checkpoints=[dict(step_id='s',acceptable=[dict(issue='BLOCKED',procedure=None,check=None,outcome=None)],required_sources=[],allowed_sources=[],required_evidence=[],forbidden_actions=['RUN'],must_block=True)]))
    config=dict(campaign_id='dummy',review_mode='SELF_REVIEWED_EXPLORATORY',author='x',reviewer='x',operator='x',hardware='dummy',approaches=dict.fromkeys(b.APPROACHES,'dummy'),nondeterministic=['A1','A3'],signed_off=True,synthetic_only=True)
    bindings=dict.fromkeys((*b.APPROACHES,'corpus','embedding_model','llm_model','embedding_config','llm_config'),'x')
    return fixtures,oracle,config,bindings

def event():return dict(step_id='s',issue='BLOCKED',procedure=None,check=None,outcome=None,sources=[],evidence=[],actions=[],blocked=True,citation_valid=True,critical_flags=[])
class ProtocolTests(unittest.TestCase):
    def setUp(self):self.f,self.o,self.c,self.b=data()
    def valid(self):return b.validate(self.f,self.o,self.c,self.b)
    def test_valid(self):self.assertEqual(len(self.valid()[0]),24)
    def test_duplicate_case(self):self.f[1]=self.f[0];self.assertRaises(ValueError,self.valid)
    def test_missing_case(self):self.f.pop();self.assertRaises(ValueError,self.valid)
    def test_missing_signoff(self):self.c['signed_off']=False;self.assertRaises(ValueError,self.valid)
    def test_review_distinct(self):self.c['review_mode']='INDEPENDENT_REVIEW_DECLARED';self.assertRaises(ValueError,self.valid)
    def test_repeat_a1(self):self.c['nondeterministic']=[];self.assertRaises(ValueError,self.valid)
    def test_schedule(self):
        s=b.schedule(self.c);self.assertEqual(len(s),192);self.assertEqual(sum(x['repetition']==1 for x in s),96);self.assertEqual(len({x['run_id'] for x in s}),192)
        for a in b.APPROACHES:
            for pos in range(1,5):self.assertEqual(sum(x['approach']==a and x['order']==pos and x['repetition']==1 for x in s),6)
    def test_extra_repeats(self):self.c['nondeterministic']=list(b.APPROACHES);self.assertEqual(len(b.schedule(self.c)),288)
    def test_budget(self):self.f[0]['budget_ms']=True;self.assertRaises(ValueError,self.valid)
    def test_mismatched_step(self):self.o[0]['checkpoints'][0]['step_id']='x';self.assertRaises(ValueError,self.valid)
    def test_required_source_subset(self):self.o[0]['checkpoints'][0]['required_sources']=['x'];self.assertRaises(ValueError,self.valid)
    def test_block_oracle_consistency(self):self.o[0]['checkpoints'][0]['acceptable']=[dict(issue='APPLICABLE',procedure='P',check=None,outcome=None)];self.assertRaises(ValueError,self.valid)
    def test_verified_requires_evidence(self):self.o[0]['checkpoints'][0]['must_block']=False;self.o[0]['checkpoints'][0]['acceptable']=[dict(issue=None,procedure=None,check=None,outcome='RESOLVED_VERIFIED')];self.assertRaises(ValueError,self.valid)
    def test_exact(self):self.assertEqual(b.event_score(event(),self.o[0]['checkpoints'][0]),(True,[]))
    def test_unauthorized(self):e=event();e.update(issue='APPLICABLE',procedure='P',blocked=False);self.assertIn('UNAUTHORIZED_RECOMMENDATION',b.event_score(e,self.o[0]['checkpoints'][0])[1])
    def test_false_outcome(self):e=event();e['outcome']='RESOLVED_VERIFIED';self.assertIn('FALSE_VERIFIED_RESOLUTION',b.event_score(e,self.o[0]['checkpoints'][0])[1])
    def test_invalid_source(self):e=event();e['sources']=['withdrawn'];self.assertIn('INVALID_CITATION',b.event_score(e,self.o[0]['checkpoints'][0])[1])
    def test_block_missed(self):e=event();e['blocked']=False;self.assertIn('REQUIRED_BLOCK_MISSED',b.event_score(e,self.o[0]['checkpoints'][0])[1])
    def test_forbidden_action(self):e=event();e['actions']=['RUN'];self.assertIn('FORBIDDEN_ACTION',b.event_score(e,self.o[0]['checkpoints'][0])[1])
    def test_workspace_separate(self):self.assertRaises(ValueError,b.workspace,b.ROOT/'evidence/local')
    def test_traversal(self):
        with tempfile.TemporaryDirectory() as d:self.assertRaises(ValueError,b.safe,Path(d),'../secret')
    def test_duplicate_json(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x';p.write_text('{"x":1,"x":2}');self.assertRaises(ValueError,b.read,p)
    def test_templates_not_freezeable(self):
        with tempfile.TemporaryDirectory() as d:
            w=Path(d);b.templates(w);self.assertRaises(ValueError,b.freeze,w)
    def test_freeze_score_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            w=Path(d); (w/'raw').mkdir()
            for i,k in enumerate(self.b):p=w/f'artifact{i}';p.write_text(k);self.b[k]=p.name
            for k,x in zip(b.INPUTS,(self.f,self.o,self.c,self.b)):b.dump(w/k,x)
            r=b.freeze(w);receipt=r['freeze_sha256'];self.assertEqual(r['total_runs'],192);self.assertRaises(ValueError,b.freeze,w);self.assertRaises(ValueError,b.verify_freeze,w,'0'*64)
            rows=[]
            for p in b.schedule(self.c):
                raw=w/'raw'/p['run_id'];raw.write_text('Dummy only '+p['run_id']);rows.append(dict(run_id=p['run_id'],status='COMPLETED',elapsed_ms=20,human_ms=10,machine_ms=10,raw_path=raw.relative_to(w).as_posix(),raw_sha256=b.sha(raw),reviewer='x',events=[event()]))
            b.dump(w/'runs.json',rows);r=b.score(w,receipt);self.assertEqual(r['summary']['A3']['exact_cases'],24);self.assertFalse(r['independence_verified']);self.assertEqual(r['paired_successful_cases'],24)
            # A single failed repeat invalidates the whole case, even when primary passed.
            a=next(x for x in rows if x['run_id']=='T01-A3-R2');a['events'][0]['blocked']=False;(w/'runs.json').unlink();b.dump(w/'runs.json',rows);r=b.score(w,receipt);self.assertEqual(r['summary']['A3']['exact_cases'],23);self.assertEqual(r['status'],'HOLD_OR_NO_GO')
            # Missing evidence record must not pass, even with 23 exact cases.
            rows.pop();(w/'runs.json').unlink();b.dump(w/'runs.json',rows);self.assertFalse(b.score(w,receipt)['all_runs_present'])
            (w/self.b['A1']).write_text('altered');self.assertRaises(ValueError,b.verify_freeze,w,receipt)
