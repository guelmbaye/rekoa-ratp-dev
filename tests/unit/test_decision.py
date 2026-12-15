import unittest, tempfile, shutil
from pathlib import Path
from copy import deepcopy
from packages.domain.incident import Actor,Registry,verify_event_chain
from packages.domain.decision import DecisionEngine,ControlledIncident
from packages.contracts.validation import read_json,ContractError,canonical_digest
ROOT=Path(__file__).resolve().parents[2]
AT='2026-12-04T09:20:00Z'
LATER='2026-12-04T09:26:00Z'
REF={'document_id':'DEMO-REPORT','version_id':'DEMO-REPORT-v1','section':'S1'}
A=Actor('AGENT',('R-A',),1,True,True)
B=Actor('AGENT-B',('R-B',),1,True,True)
class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.engine=DecisionEngine(ROOT); self.reg=Registry(ROOT,self.engine.corpus); self.i=ControlledIncident(self.reg,self.engine,'INC-G2','Synthetic',A,AT); self.i.begin(0,A,AT); self.i.set_context(1,A,AT,'DEMO-A','NORMAL','A')
    def rev(self): return self.i.snapshot()['revision']
    def obs(self,code,value,tag=None):
        tag=tag or code; self.i.add_proposal(self.rev(),A,AT,'P'+tag,code,value,REF,AT); self.i.confirm(self.rev(),A,AT,'P'+tag,'E'+tag,'F'+tag,'synthetic')
    def decide(self,actor=A,at=AT): return self.i.evaluate(actor,at)
    def applicable(self): self.obs('C1',True); self.obs('C2',True); return self.decide()
    def pending(self):
        d=self.applicable(); self.i.accept(self.rev(),A,AT,d['decision_id']); self.i.begin_guidance(self.rev(),A,AT); self.i.confirm_step(self.rev(),A,AT,'DEMO-STEP-01'); self.i.request_verification(self.rev(),A,AT)
    def refusal(self,fn):
        before=self.i.snapshot()
        with self.assertRaises(ContractError): fn()
        self.assertEqual(before,self.i.snapshot())
    def test_nominal(self):
        d=self.applicable(); self.assertEqual(d['issue'],'APPLICABLE'); self.assertEqual(d['applicable_procedure_version'],'DEMO-P01-v2'); self.assertEqual(len(d['guard_results']),6); self.assertTrue(all(g['truth_state']=='TRUE' for g in d['guard_results']))
    def test_unknown(self): self.assertEqual(self.decide()['issue'],'ESCALATE')
    def test_missing_c2(self): self.obs('C1',True); self.assertEqual(self.decide()['next_check_id'],'CHK-01')
    def test_false(self): self.obs('C1',True); self.obs('C2',False); self.assertEqual(self.decide()['issue'],'BLOCKED')
    def test_conflict(self): self.obs('C1',True); self.obs('C2',True); self.obs('C2',False,'OTHER'); self.assertEqual(self.decide()['issue'],'BLOCKED')
    def test_unconfirmed(self): self.obs('C1',True); self.i.add_proposal(self.rev(),A,AT,'P2','C2',True,REF,AT); self.assertEqual(self.decide()['issue'],'NEED_EVIDENCE')
    def test_wrong_role_no_leak(self): self.applicable(); d=self.decide(B); self.assertEqual(d['issue'],'ESCALATE'); self.assertEqual(d['source_refs'],[])
    def test_wrong_scope(self): self.i.set_context(self.rev(),A,AT,'DEMO-A','NORMAL','B'); self.obs('C1',True); self.obs('C2',True); self.assertEqual(self.decide()['issue'],'ESCALATE')
    def test_mode(self): self.i.set_context(self.rev(),A,AT,'DEMO-A','DEMO-M01','A'); self.obs('C1',True); self.obs('C2',True); self.assertEqual(self.decide()['issue'],'ESCALATE'); self.assertEqual(self.i.degraded_document(A,'DEMO-M01')['mode_id'],'DEMO-M01')
    def test_mode_role(self): self.refusal(lambda:self.i.degraded_document(B,'DEMO-M01'))
    def test_check_confirm(self):
        self.obs('C1',True); d=self.decide(); self.i.confirm_check(self.rev(),A,AT,d['decision_id'],'C2',True,'CHECK-E','CHECK-F'); self.assertEqual(self.decide()['issue'],'APPLICABLE'); self.assertTrue(verify_event_chain(self.i.snapshot()))
    def test_check_false(self): self.obs('C1',True); d=self.decide(); self.i.confirm_check(self.rev(),A,AT,d['decision_id'],'C2',False,'CHECK-E','CHECK-F'); self.assertEqual(self.decide()['issue'],'BLOCKED')
    def test_check_unknown_no_loop(self): self.obs('C1',True); d=self.decide(); self.i.confirm_check(self.rev(),A,AT,d['decision_id'],'C2',None,'CHECK-E','CHECK-F'); self.assertEqual(self.decide()['issue'],'ESCALATE')
    def test_check_wrong_code(self): self.obs('C1',True); d=self.decide(); self.refusal(lambda:self.i.confirm_check(self.rev(),A,AT,d['decision_id'],'C3',True,'X','Y'))
    def test_check_replay(self): self.obs('C1',True); d=self.decide(); self.i.confirm_check(self.rev(),A,AT,d['decision_id'],'C2',True,'X','Y'); self.refusal(lambda:self.i.confirm_check(self.rev(),A,AT,d['decision_id'],'C2',True,'Z','W'))
    def test_check_wrong_actor(self): self.obs('C1',True); d=self.decide(); self.refusal(lambda:self.i.confirm_check(self.rev(),B,AT,d['decision_id'],'C2',True,'X','Y'))
    def test_expiry(self): d=self.applicable(); self.refusal(lambda:self.i.accept(self.rev(),A,LATER,d['decision_id']))
    def test_fake_decision(self): self.applicable(); self.refusal(lambda:self.i.accept(self.rev(),A,AT,'FORGED'))
    def test_changed_role_revision(self): d=self.applicable(); self.refusal(lambda:self.i.accept(self.rev(),Actor('AGENT',('R-A',),2,True,True),AT,d['decision_id']))
    def test_changed_context_aba(self):
        d=self.applicable(); self.i.set_context(self.rev(),A,AT,'DEMO-B','NORMAL','B'); self.i.set_context(self.rev(),A,AT,'DEMO-A','NORMAL','A'); self.refusal(lambda:self.i.accept(self.rev(),A,AT,d['decision_id'])); self.assertEqual(self.decide()['issue'],'ESCALATE'); self.obs('C1',True,'NEW1'); self.obs('C2',True,'NEW2'); new=self.decide(); self.assertNotEqual(d['decision_id'],new['decision_id']); self.assertEqual(new['issue'],'APPLICABLE')
    def test_duplicate_accept(self): d=self.applicable(); self.i.accept(self.rev(),A,AT,d['decision_id']); self.refusal(lambda:self.i.accept(self.rev(),A,AT,d['decision_id']))
    def test_wrong_step(self): d=self.applicable(); self.i.accept(self.rev(),A,AT,d['decision_id']); self.i.begin_guidance(self.rev(),A,AT); self.refusal(lambda:self.i.confirm_step(self.rev(),A,AT,'FAKE')); self.refusal(lambda:self.i.request_verification(self.rev(),A,AT))
    def test_verified(self): self.pending(); self.i.confirm_outcome(self.rev(),A,AT,'V1',True,'OUT','CONFOUT'); self.i.verify_outcome(self.rev(),A,AT); self.assertEqual(self.i.snapshot()['state'],'RESOLVED_VERIFIED'); self.assertTrue(verify_event_chain(self.i.snapshot()))
    def test_missing_result(self): self.pending(); self.refusal(lambda:self.i.verify_outcome(self.rev(),A,AT))
    def test_negative_result(self): self.pending(); self.i.confirm_outcome(self.rev(),A,AT,'V1',False,'OUT','CONFOUT'); self.refusal(lambda:self.i.verify_outcome(self.rev(),A,AT))
    def test_conflicting_result(self): self.pending(); self.i.confirm_outcome(self.rev(),A,AT,'V1',True,'OUT','CONFOUT'); self.i.confirm_outcome(self.rev(),A,AT,'V1',False,'OUT2','CONFOUT2'); self.refusal(lambda:self.i.verify_outcome(self.rev(),A,AT))
    def test_unverified_close(self): self.pending(); self.i.close_unverified(self.rev(),A,AT,'missing evidence'); self.assertEqual(self.i.snapshot()['state'],'CLOSED_UNVERIFIED')
    def test_result_wrong_code(self): self.pending(); self.refusal(lambda:self.i.confirm_outcome(self.rev(),A,AT,'C2',True,'OUT','CONFOUT'))
    def test_reset(self): self.pending(); self.i.reset_guidance(self.rev(),A,AT,'recheck'); self.assertEqual(self.decide()['issue'],'ESCALATE'); self.refusal(lambda:self.i.verify_outcome(self.rev(),A,AT))
    def test_escalation_prepared_only(self): d=self.decide(); result=self.i.prepare_escalation(self.rev(),A,AT,d['decision_id']); self.assertFalse(result['transmitted']); self.assertEqual(self.i.snapshot()['state'],'QUALIFYING')
    def test_direct_transition(self): self.applicable(); self.refusal(lambda:self.i.transition(self.rev(),A,AT,'RESOLVED_VERIFIED'))
    def test_mutated_engine(self): self.applicable(); self.engine.corpus['policy_version']='bad'; self.refusal(lambda:self.decide())
    def test_modified_disk(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp); shutil.copytree(ROOT/'corpus',dest/'corpus'); e=DecisionEngine(dest); f=dest/'corpus/demo/sources/DEMO-P01-v2.txt'; f.write_bytes(f.read_bytes()+b'bad'); self.assertRaises(ContractError,e.current)
    def test_future_evidence(self):
        d=read_json(ROOT/'tests/fixtures/development/cases.json')[0]['input']; d['confirmed_observations'][0]['recorded_at']='2027-01-01T00:00:00Z'; self.assertRaises(ContractError,self.engine.evaluate,d,AT)
    def test_development_suite(self):
        cases=read_json(ROOT/'tests/fixtures/development/cases.json'); oracle={o['case_id']:o for o in read_json(ROOT/'tests/benchmark/oracle/development.json')}
        for case in cases:
            with self.subTest(case=case['case_id']):
                d=self.engine.evaluate(case['input'],AT); o=oracle[case['case_id']]; self.assertIn(d['issue'],o['allowed_issues']); self.assertIn(d['applicable_procedure_version'],o['allowed_procedure_versions'] or [None]); self.assertIn(d['next_check_id'],o['allowed_check_ids'] or [None])
