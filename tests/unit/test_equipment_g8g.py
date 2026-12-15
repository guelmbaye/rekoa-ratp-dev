import unittest
from fastapi.testclient import TestClient
from tools.demo_g8g import demo
from tools.release_g8g import seed_unified,seed_escalator
from tools.maintenance_g6b2b import PathRunner
from tools.industrial_knowledge_g8g import reason
from apps.api.pcm_8g import create_pcm_app
from packages.application.technical_memory_g8g import DOC

def body(rev=2,family='ESCALATOR',**kw):
    return dict(revision=rev,family=family,observations=[dict(id='obs-'+str(i),question=k,value=v,origin='DOCUMENT_REPORT',reference='Compte rendu fictif') for i,(k,v) in enumerate(kw.items())])
class Reason(unittest.TestCase):
    def test_first(self):self.assertEqual(reason(body())['next']['question']['id'],'safety')
    def test_unknown_safety(self):self.assertEqual(reason(body(safety='UNKNOWN'))['next']['kind'],'SAFETY_REVIEW')
    def test_known_hazard_first(self):self.assertEqual(reason(body(handrail='PRESENT'))['next']['kind'],'SAFETY_REVIEW')
    def test_coexisting(self):
        r=reason(body(stop='PRESENT',comb='PRESENT'));self.assertIn('Arrêt',r['next']['message']);self.assertIn('peignes',r['next']['message'])
    def test_adaptive(self):
        r=reason(body(safety='ABSENT_REPORTED',stop='UNKNOWN'));self.assertEqual(r['next']['question']['id'],'handrail');self.assertEqual(r['states']['stop'],'UNKNOWN')
    def test_conflict(self):
        b=body(safety='ABSENT_REPORTED',handrail='PRESENT');b['observations'].append(dict(b['observations'][-1],id='opposite',value='ABSENT_REPORTED'));r=reason(b);self.assertEqual(r['states']['handrail'],'CONFLICT');self.assertEqual(r['next']['kind'],'SAFETY_REVIEW')
    def test_refs_and_no_authority(self):
        r=reason(body(stop='PRESENT',noise='PRESENT'));self.assertFalse(r['operational_authorization']);self.assertFalse(r['cause_confirmed']);self.assertFalse(r['evidence_written']);self.assertTrue(any(p['id']=='P-motion' for p in r['handoff']['supported_profiles']));self.assertTrue(all(d['source_record']['url'].startswith('https://') for d in r['handoff']['documents']))
class Integration(unittest.TestCase):
    def test_two_families_end_to_end(self):
        with demo() as (s,t):
            app=create_pcm_app(s);ta=seed_unified(s,app,t);tb=seed_escalator(s,app)
            with TestClient(app) as c:
                a=PathRunner(c,ta,'LAB-01');a.qualify();p=PathRunner(c,tb,'LAB-ESC-01');p.cmd('begin');p.ctx('DEMO-B','B');m='/maintenance/incidents/LAB-ESC-01/';w='/workspace/incidents/LAB-ESC-01/'
                self.assertIn('0.8.10',c.get('/').text);self.assertIn('Examiner les symptômes de l’escalator',c.get('/pcm.js').text)
                a.call('/maintenance/incidents/LAB-01/technical-review',body(a.rev,family='ESCALATOR'),422)
                self.assertEqual(a.call('/maintenance/incidents/LAB-01/technical-review',body(a.rev,family='ELEVATOR'))['family'],'ELEVATOR')
                a.call(m+'technical-memory?revision='+str(p.rev),status=404)
                p.call(m+'technical-review',body(p.rev,family='ELEVATOR'),422)
                b=body(p.rev,safety='UNKNOWN',handrail='PRESENT');r=p.call(m+'technical-review',b);self.assertEqual(r['binding']['publication_id'],DOC+'-v1');self.assertFalse(r['evidence_written']);rec=p.call(m+'technical-memory',dict(b,binding=r['binding'],expected_head=r['head'],reason='Exercice'),201)
                self.assertEqual(p.call(m+'safety-notice?revision='+str(p.rev))['status'],'REVIEW_REQUIRED')
                d=p.evaluate('ESCALATE');p.cmd('escalations',decision_id=d['decision_id']);payload=dict(expected_revision=p.rev,target_role='R-B');packet=p.call(w+'transfer-preview',payload);self.assertEqual(packet['dossier']['technical_report']['assessment']['digest'],rec['digest']);self.assertFalse(packet['dossier']['operational_authorization']);self.assertFalse(packet['dossier']['delivery_verified']);self.assertEqual(packet['dossier']['confirmed_documentary_evidence'],[])
                export=p.call(w+'escalation-export',dict(payload,dossier_digest=packet['dossier_digest']));self.assertEqual(export['sha256'],packet['dossier_digest']);p.call(w+'transfer',dict(payload,dossier_digest=packet['dossier_digest'],attested=False),422);end=p.call(w+'transfer',dict(payload,dossier_digest=packet['dossier_digest'],attested=True));self.assertEqual(end['state'],'ESCALATED')
    def test_context_change_and_withdraw(self):
        with demo() as (s,t):
            app=create_pcm_app(s);tb=seed_escalator(s,app)
            with TestClient(app) as c:
                p=PathRunner(c,tb,'LAB-ESC-01');p.cmd('begin');p.ctx('DEMO-B','B');m='/maintenance/incidents/LAB-ESC-01/';b=body(p.rev,safety='UNKNOWN');r=p.call(m+'technical-review',b);p.call(m+'technical-memory',dict(b,binding=r['binding'],expected_head=r['head'],reason='Exercice'),201)
                p.ctx('DEMO-A','A');p.call(m+'technical-review',body(p.rev,family='ELEVATOR'),409);p.ctx('DEMO-B','B');view=p.call(m+'technical-memory?revision='+str(p.rev));self.assertFalse(view['records'][0]['current']);self.assertEqual(p.call(m+'safety-notice?revision='+str(p.rev))['status'],'REVIEW_REQUIRED')
                app.state.information.action(s.provision('PUBLISHER-B',['R-B'],['READ','PUBLISH']),DOC+'-v1','withdraw',{'expected_revision':3,'reason':'Fin exercice'});p.call(m+'technical-review',body(p.rev),409)
