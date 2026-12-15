import unittest, copy
from pathlib import Path
from packages.contracts.validation import read_json, ContractError, canonical_digest, validate
from packages.domain.incident import Actor, Registry, Incident, State, verify_event_chain
R=Path(__file__).resolve().parents[2]
AT='2026-12-04T09:00:00Z'
REF={'document_id':'DEMO-REPORT','version_id':'DEMO-REPORT-v1','section':'S1'}
HUMAN=Actor('DEMO-AGENT',('R-A',),1,True,True)
AI=Actor('DEMO-MODEL',(),1,False,False)
READ=Actor('DEMO-READER',('R-B',),1,True,False)
class IncidentTests(unittest.TestCase):
    def setUp(self):
        self.registry=Registry(R,read_json(R/'corpus/demo/corpus.json'))
        self.i=Incident(self.registry,'INC-G1','Affichage fictif indisponible',HUMAN,AT)
    @property
    def rev(self): return self.i.snapshot()['revision']
    def qualify(self):
        self.i.begin(self.rev,HUMAN,AT); self.i.set_context(self.rev,HUMAN,AT,'DEMO-A','NORMAL','A')
    def propose(self,eid='P1',value=True,code='C1',actor=HUMAN,**kw):
        self.i.add_proposal(self.rev,actor,AT,eid,code,value,REF,AT,**kw)
    def confirm(self,p='P1',e='E1',event='CONF1',**kw): self.i.confirm(self.rev,HUMAN,AT,p,e,event,'Revue humaine',**kw)
    def expect_atomic(self,fn,*args,**kwargs):
        before=self.i.snapshot()
        with self.assertRaises(ContractError): fn(*args,**kwargs)
        self.assertEqual(before,self.i.snapshot())
    def test_open_report(self):
        s=self.i.snapshot(); self.assertEqual(s['state'],'OPEN'); self.assertEqual(s['revision'],0); self.assertEqual(s['asset_id'],'UNKNOWN'); self.assertEqual(s['report']['text'],'Affichage fictif indisponible'); self.assertTrue(verify_event_chain(s))
    def test_open_to_qualifying(self):
        self.i.begin(0,HUMAN,AT); self.assertEqual(self.i.snapshot()['state'],'QUALIFYING'); self.assertEqual(self.rev,1)
    def test_no_proposal_while_open(self): self.expect_atomic(self.propose)
    def test_duplicate_begin(self):
        self.qualify(); self.expect_atomic(self.i.begin,self.rev,HUMAN,AT)
    def test_protected_transitions(self):
        self.qualify()
        for state in State:
            if state!=State.QUALIFYING: self.expect_atomic(self.i.transition,self.rev,HUMAN,AT,state.value)
    def test_ambiguous_alias(self):
        self.assertEqual(self.registry.candidates('DEMO'),['DEMO-A','DEMO-B']); self.assertEqual(self.i.snapshot()['asset_id'],'UNKNOWN')
    def test_case_insensitive_alias(self): self.assertEqual(self.registry.candidates(' aff-a '),['DEMO-A'])
    def test_unknown_alias(self): self.assertEqual(self.registry.candidates('other'),[])
    def test_alias_not_exact_id(self):
        self.qualify(); self.expect_atomic(self.i.set_context,self.rev,HUMAN,AT,'DEMO','NORMAL','A')
    def test_confirm_asset(self):
        self.qualify(); self.assertEqual(self.i.snapshot()['asset_revision'],1); self.assertEqual(self.i.snapshot()['asset_id'],'DEMO-A')
    def test_proposal_is_not_evidence_for_guard(self):
        self.qualify(); self.propose(); self.assertEqual(self.i.truth('C1')['truth_state'],'UNKNOWN'); self.assertEqual(self.i.diagnostic_input(HUMAN)['confirmed_observations'],[])
    def test_extract_lineage(self):
        self.qualify(); self.propose(); self.propose('P2',actor=AI,assertion_type='EXTRACTED',parent_id='P1',model_ref='DEMO-model-v1'); self.assertEqual(self.i.snapshot()['provenance']['P2']['parent_id'],'P1'); self.assertEqual(self.i.truth('C1')['truth_state'],'UNKNOWN'); self.confirm('P2'); self.assertEqual(self.i.truth('C1')['truth_state'],'TRUE')
    def test_extract_requires_parent(self):
        self.qualify(); self.expect_atomic(self.propose,'P2',actor=AI,assertion_type='EXTRACTED',parent_id='missing',model_ref='demo')
    def test_extract_requires_model(self):
        self.qualify(); self.propose(); self.expect_atomic(self.propose,'P2',actor=AI,assertion_type='EXTRACTED',parent_id='P1')
    def test_no_ai_report(self):
        self.qualify(); self.expect_atomic(self.propose,actor=AI)
    def test_direct_confirmation_rejected(self):
        self.qualify(); self.expect_atomic(self.propose,assertion_type='CONFIRMED')
    def test_direct_outcome_evidence_rejected(self):
        self.qualify(); self.expect_atomic(self.propose,assertion_type='OUTCOME_EVIDENCE')
    def test_ai_cannot_confirm(self):
        self.qualify(); self.propose(); self.expect_atomic(self.i.confirm,self.rev,AI,AT,'P1','E1','C1','invalid')
    def test_reader_cannot_confirm(self):
        self.qualify(); self.propose(); self.expect_atomic(self.i.confirm,self.rev,READ,AT,'P1','E1','C1','invalid')
    def test_bad_role_rejected(self):
        self.expect_atomic(self.i.begin,self.rev,Actor('bad',('NOT-A-ROLE',),1,True,True),AT)
    def test_confirmed_provenance_and_contract(self):
        self.qualify(); self.propose(); self.confirm(); s=self.i.snapshot(); self.assertEqual(s['evidence'][0]['assertion_type'],'REPORTED'); self.assertEqual(s['evidence'][1]['assertion_type'],'CONFIRMED'); self.assertEqual(s['provenance']['E1']['parent_id'],'P1'); self.assertEqual(len(s['provenance']['E1']['source_sha256']),64); validate('ConfirmationEvent',s['confirmations'][0]); self.assertEqual(self.i.truth('C1')['truth_state'],'TRUE')
    def test_false_not_unknown(self):
        self.qualify(); self.propose(value=False); self.confirm(); self.assertEqual(self.i.truth('C1')['truth_state'],'FALSE')
    def test_null_unknown(self):
        self.qualify(); self.propose(value=None); self.confirm(); self.assertEqual(self.i.truth('C1')['truth_state'],'UNKNOWN')
    def test_non_boolean_unknown(self):
        self.qualify(); self.propose(value=1); self.confirm(); self.assertEqual(self.i.truth('C1')['truth_state'],'UNKNOWN')
    def test_contradiction(self):
        self.qualify(); self.propose(); self.confirm(); self.propose('P2',False); self.confirm('P2','E2','CONF2'); self.assertEqual(self.i.truth('C1'),{'truth_state':'CONFLICT','evidence_ids':['E1','E2']})
    def test_correction_preserves_old(self):
        self.qualify(); self.propose(); self.confirm(); self.propose('P2',False); self.confirm('P2','E2','CONF2',supersedes_id='E1'); s=self.i.snapshot(); self.assertEqual(s['evidence'][1]['status'],'SUPERSEDED'); self.assertEqual(s['evidence'][-1]['supersedes_id'],'E1'); self.assertEqual(self.i.truth('C1')['truth_state'],'FALSE')
    def test_invalid_correction_atomic(self):
        self.qualify(); self.propose(); self.confirm(); self.propose('P2',False,'C2'); self.expect_atomic(self.confirm,'P2','E2','CONF2',supersedes_id='E1')
    def test_withdraw_confirmation(self):
        self.qualify(); self.propose(); self.confirm(); self.i.withdraw_confirmation(self.rev,HUMAN,AT,'E1','mistake'); self.assertEqual(self.i.truth('C1')['truth_state'],'UNKNOWN')
    def test_reject_proposal(self):
        self.qualify(); self.propose(); self.i.reject_proposal(self.rev,HUMAN,AT,'P1','mistake'); self.expect_atomic(self.confirm)
    def test_reject_parent_of_active_extraction(self):
        self.qualify(); self.propose(); self.propose('P2',actor=AI,assertion_type='EXTRACTED',parent_id='P1',model_ref='demo'); self.expect_atomic(self.i.reject_proposal,self.rev,HUMAN,AT,'P1','mistake')
    def test_duplicate_evidence(self):
        self.qualify(); self.propose(); self.expect_atomic(self.propose)
    def test_duplicate_confirmation_event(self):
        self.qualify(); self.propose(); self.confirm(); self.propose('P2'); self.expect_atomic(self.confirm,'P2','E2','CONF1')
    def test_reconfirm_proposal(self):
        self.qualify(); self.propose(); self.confirm(); self.expect_atomic(self.confirm,'P1','E2','CONF2')
    def test_stale_revision(self):
        self.qualify(); self.propose(); self.expect_atomic(self.i.confirm,self.rev-1,HUMAN,AT,'P1','E1','C1','stale')
    def test_context_aba(self):
        self.qualify(); self.propose(); self.confirm(); a=self.i.diagnostic_input(HUMAN); self.i.set_context(self.rev,HUMAN,AT,'DEMO-B','NORMAL','B'); self.assertEqual(self.i.truth('C1')['truth_state'],'UNKNOWN'); self.i.set_context(self.rev,HUMAN,AT,'DEMO-A','NORMAL','A'); b=self.i.diagnostic_input(HUMAN); self.assertNotEqual(a['context']['context_ref'],b['context']['context_ref']); self.assertNotEqual(canonical_digest(a),canonical_digest(b)); self.assertEqual(b['confirmed_observations'],[]); self.assertEqual(len(self.i.snapshot()['evidence']),2)
    def test_old_proposal_cannot_confirm(self):
        self.qualify(); self.propose(); self.i.set_context(self.rev,HUMAN,AT,'DEMO-B','NORMAL','B'); self.expect_atomic(self.confirm)
    def test_entitlement_snapshot_changes_digest(self):
        self.qualify(); a=self.i.diagnostic_input(HUMAN); b=self.i.diagnostic_input(Actor('DEMO-AGENT',('R-A',),2,True,True)); self.assertNotEqual(canonical_digest(a),canonical_digest(b))
    def test_source_missing(self):
        self.qualify(); bad=copy.deepcopy(REF); bad['section']='missing'; self.expect_atomic(self.i.add_proposal,self.rev,HUMAN,AT,'P1','C1',True,bad,AT)
    def test_future_observation(self):
        self.qualify(); self.expect_atomic(self.i.add_proposal,self.rev,HUMAN,AT,'P1','C1',True,REF,'2026-12-05T00:00:00Z')
    def test_time_goes_back(self):
        self.expect_atomic(self.i.begin,self.rev,HUMAN,'2026-12-03T00:00:00Z')
    def test_invalid_timestamp(self): self.expect_atomic(self.i.begin,self.rev,HUMAN,'2026-12-04T09:00:00')
    def test_snapshot_isolation(self):
        self.qualify(); self.propose(); s=self.i.snapshot(); s['evidence'][0]['value']=False; s['report']['text']='changed'; self.assertEqual(self.i.snapshot()['evidence'][0]['value'],True); self.assertNotEqual(self.i.snapshot()['report']['text'],'changed')
    def test_chain_detects_mutation(self):
        self.qualify(); self.propose(); self.confirm(); s=self.i.snapshot(); self.assertTrue(verify_event_chain(s)); s['events'][1]['payload']['fake']=True; self.assertFalse(verify_event_chain(s))
    def test_chain_detects_truncation(self):
        self.qualify(); s=self.i.snapshot(); s['events'].pop(); self.assertFalse(verify_event_chain(s))
    def test_hypothesis_not_authority(self):
        self.qualify(); self.propose(); self.confirm(); h={'hypothesis_id':'H-A','status':'COMPATIBLE','evidence_ids':['E1'],'rule_refs':[REF],'missing_codes':['C2'],'exclusion_reasons':[]}; self.i.record_hypothesis(self.rev,AI,AT,h); self.assertEqual(self.i.truth('C2')['truth_state'],'UNKNOWN'); self.assertEqual(self.i.snapshot()['state'],'QUALIFYING')
    def test_hypothesis_unconfirmed_ref(self):
        self.qualify(); self.propose(); h={'hypothesis_id':'H-A','status':'COMPATIBLE','evidence_ids':['P1'],'rule_refs':[REF],'missing_codes':[],'exclusion_reasons':[]}; self.expect_atomic(self.i.record_hypothesis,self.rev,AI,AT,h)
    def test_input_contract(self):
        self.qualify(); self.propose(); self.confirm(); x=self.i.diagnostic_input(HUMAN); validate('DiagnosticInput',x); self.assertEqual(x['revision'],self.rev); self.assertEqual(len(x['confirmed_observations']),1)
if __name__=='__main__': unittest.main()
