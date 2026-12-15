import os,unittest,tempfile,json,subprocess
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from tools.demo_g4b import demo
from apps.api.pcm_5c1 import create_pcm_app
from packages.extraction.contract import candidates,proposals,parse_label
from packages.extraction.model_lock import inventory,FILES
from packages.extraction.local_llm import LocalLLM
from packages.extraction.service import extract

def raw(v):return json.dumps({'value':v})
class Fixture:
    def __init__(self,values=('TRUE','FALSE'),callback=None):self.values=values;self.callback=callback;self.calls=0;self.clauses=[]
    def infer(self,clauses):
        self.calls+=1;self.clauses=clauses
        if self.callback:self.callback()
        return {'outputs':[raw(v) for v in self.values],'identity':{'fixture':True},'load_ms':0,'inference_ms':0,'device':'fixture'}
class ContractTests(unittest.TestCase):
    def test_json(self):self.assertEqual(parse_label(raw('TRUE')),'TRUE')
    def test_extra(self):
        with self.assertRaises(ValueError):parse_label('{"value":"TRUE","authorize":true}')
    def test_duplicate(self):
        with self.assertRaises(ValueError):parse_label('{"value":"TRUE","value":"FALSE"}')
    def test_wrong_type(self):
        with self.assertRaises(ValueError):parse_label('{"value":true}')
    def test_markdown(self):
        with self.assertRaises(ValueError):parse_label('```json\n{"value":"TRUE"}\n```')
    def test_invalid_label(self):
        with self.assertRaises(ValueError):parse_label(raw('APPLICABLE'))
    def test_exact_spans(self):
        t='  C1 est vrai.\n C2 est faux.';c=candidates(t,{'C1','C2'});p=proposals(t,c,[raw('TRUE'),raw('FALSE')]);self.assertEqual([x['value'] for x in p],[True,False]);self.assertTrue(all(t[x['start']:x['end']]==x['quote'] for x in p))
    def test_unknown(self):self.assertIsNone(proposals('C1 est inconnu.',candidates('C1 est inconnu.',['C1']),[raw('UNKNOWN')])[0]['value'])
    def test_unknown_not_contradiction(self):
        t='C1 est vrai. C1 est inconnu.';p=proposals(t,candidates(t,['C1']),[raw('TRUE'),raw('UNKNOWN')]);self.assertTrue(all(x['divergent_candidates'] and not x['contradictory_candidates'] for x in p))
    def test_abstain(self):self.assertEqual(proposals('C1 ?',[],[]),[])
    def test_excludes_codes(self):self.assertEqual(candidates('C3 est vrai. V1 est vrai. C1 et C2 vrais. C1 ?', ['C1','C2']),[])
    def test_polarity(self):
        with self.assertRaisesRegex(ValueError,'POLARITY'):proposals('C1 est faux.',candidates('C1 est faux.',['C1']),[raw('TRUE')])
    def test_conflict(self):
        t='C1 est vrai. C1 est faux.';self.assertTrue(all(p['contradictory_candidates'] for p in proposals(t,candidates(t,['C1']),[raw('TRUE'),raw('FALSE')])))
    def test_count(self):
        with self.assertRaises(ValueError):proposals('C1 est vrai.',candidates('C1 est vrai.',['C1']),[])
    def test_cap(self):
        with self.assertRaises(ValueError):candidates('C1 est vrai. '*9,['C1'])
    def test_weight_lock(self):
        with tempfile.TemporaryDirectory() as d:
            for n in FILES:(Path(d)/n).write_bytes(b'x')
            with self.assertRaisesRegex(ValueError,'WEIGHT_HASH'):inventory(d)
    def test_worker_timeout_releases_lock(self):
        with tempfile.TemporaryDirectory() as d,patch('packages.extraction.local_llm.verify',return_value={}),patch('packages.extraction.local_llm.subprocess.run',side_effect=subprocess.TimeoutExpired('worker',1)) as run,patch.dict(os.environ,{'REKOA_TEST_POSTGRES_DSN':'secret','HF_TOKEN':'secret'}):
            llm=LocalLLM(d,timeout=1)
            for _ in range(2):
                with self.assertRaises(subprocess.TimeoutExpired):llm.infer([{'code':'C1','quote':'C1 est vrai.'}])
            self.assertNotIn('REKOA_TEST_POSTGRES_DSN',run.call_args.kwargs['env']);self.assertNotIn('HF_TOKEN',run.call_args.kwargs['env']);self.assertEqual(run.call_count,2)
class ServiceTests(unittest.TestCase):
    def setUp(self):
        cm=demo(os.getenv('REKOA_TEST_POSTGRES_DSN'));self.s,self.t=cm.__enter__();self.addCleanup(cm.__exit__,None,None,None);self.tok=self.t['AGENT-A'];self.iid='INC-AI';self.llm=Fixture();self.c=TestClient(create_pcm_app(self.s,llm=self.llm));self.addCleanup(self.c.close);self.seed()
    def seed(self,report='C1 est vrai. C2 est faux.',iid=None):
        iid=iid or self.iid;self.s.create(self.tok,'create-'+iid,{'incident_id':iid,'report':report});self.s.command(self.tok,iid,'begin','begin-'+iid,{'expected_revision':0});self.s.command(self.tok,iid,'context','context-'+iid,{'expected_revision':1,'asset_id':'DEMO-A','mode':'NORMAL','scope':'A'})
    def req(self,who='AGENT-A',revision=2,iid=None,body=None):
        return self.c.post('/ai/incidents/'+(iid or self.iid)+'/extraction-preview',json=body if body is not None else {'expected_revision':revision},headers={'Authorization':'Bearer '+self.t[who]} if who else {})
    def test_preview_read_only(self):
        before=self.s.read(self.tok,self.iid);r=self.req();self.assertEqual(r.status_code,200,r.text);d=r.json();self.assertEqual(d['status'],'PROPOSALS');self.assertEqual(d['model_status'],'FIXTURE_ONLY');self.assertFalse(d['persisted']);self.assertTrue(d['not_authorization']);self.assertEqual(before,self.s.read(self.tok,self.iid));self.assertEqual(self.s.evaluate(self.tok,self.iid,{'expected_revision':2})['issue'],'ESCALATE')
    def test_anonymous(self):self.assertEqual(self.req(None).status_code,401);self.assertEqual(self.llm.calls,0)
    def test_reader(self):self.assertEqual(self.req('LECTEUR-A').status_code,403);self.assertEqual(self.llm.calls,0)
    def test_other_owner(self):
        self.t['OTHER']=self.s.provision('OTHER',['R-A'],['READ','CHECK']);self.assertEqual(self.req('OTHER').status_code,404);self.assertEqual(self.llm.calls,0)
    def test_stale(self):self.assertEqual(self.req(revision=1).status_code,409);self.assertEqual(self.llm.calls,0)
    def test_injected_payload(self):self.assertEqual(self.req(body={'expected_revision':2,'report':'injected','actor_id':'AGENT-A'}).status_code,422);self.assertEqual(self.llm.calls,0)
    def test_context_changes(self):
        self.llm.callback=lambda:self.s.command(self.tok,self.iid,'context','switch',{'expected_revision':2,'asset_id':'DEMO-B','mode':'NORMAL','scope':'B'});self.assertEqual(self.req().status_code,409)
    def test_revocation(self):self.llm.callback=lambda:self.s.revoke('AGENT-A');self.assertEqual(self.req().status_code,401)
    def test_publication(self):
        def update():
            for who,action,rev in [('AUTHOR-A','submit',0),('APPROVER-A','approve',1),('PUBLISHER-A','publish',2)]:self.s.knowledge.action(self.t[who],'DEMO-P01-v3',action,{'expected_revision':rev,'reason':'Synthetic'})
        self.llm.callback=update;self.assertEqual(self.req().status_code,409)
    def test_invalid_output_fallback(self):
        self.llm.values=('APPLICABLE','FALSE');d=self.req().json();self.assertEqual(d['status'],'ABSTAIN');self.assertEqual(d['model_status'],'FAILED');self.assertEqual(d['proposals'],[])
    def test_unavailable(self):
        with patch.object(self.llm,'infer',side_effect=RuntimeError('secret DSN')):
            d=self.req().json();self.assertEqual(d['reason'],'MODEL_OR_OUTPUT_UNAVAILABLE');self.assertNotIn('secret',str(d));self.assertTrue(d['manual_fallback'])
    def test_no_model(self):self.assertEqual(extract(self.s,self.tok,self.iid,2)['reason'],'MODEL_NOT_CONFIGURED')
    def test_no_candidates(self):
        self.seed('V1 est vrai. C3 est faux. C1 et C2 vrais.','OTHER-I');d=self.req(iid='OTHER-I').json();self.assertEqual(d['reason'],'NO_EXPLICIT_CANDIDATES');self.assertEqual(self.llm.calls,0)
    def test_open_context(self):
        self.s.create(self.tok,'open',{'incident_id':'OPEN-I','report':'C1 est vrai.'});self.assertEqual(self.req(iid='OPEN-I',revision=0).status_code,409)
    def test_no_outcome(self):
        self.seed('V1 est vrai. C1 est vrai.','NEW-I');self.llm.values=('TRUE',);d=self.req(iid='NEW-I').json();self.assertEqual([p['code'] for p in d['proposals']],['C1']);self.assertTrue(all(p['requires_human_confirmation'] for p in d['proposals']))
