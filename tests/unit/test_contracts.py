import unittest, copy, tempfile, json
from pathlib import Path
from packages.contracts.validation import validate, ContractError, read_json, canonical_digest
from packages.contracts.corpus import validate_corpus, validate_suite
R=Path(__file__).resolve().parents[2]
class Contracts(unittest.TestCase):
    def setUp(self):
        self.c=read_json(R/'corpus/demo/corpus.json'); self.cases=read_json(R/'tests/fixtures/development/cases.json'); self.oracle=read_json(R/'tests/benchmark/oracle/development.json'); self.s=read_json(R/'tests/fixtures/contracts/examples.json')
    def test_contract_examples(self):
        for name,v in self.s.items():
            with self.subTest(name=name): validate(name,v)
    def test_corpus(self): validate_corpus(R,self.c)
    def test_dev_suite(self): validate_suite(R,self.c,self.cases,self.oracle)
    def test_reserved_registry(self):
        x=read_json(R/'tests/benchmark/reserved_registry.json'); self.assertEqual([v['id'] for v in x['cases']],[f'T{i:02d}' for i in range(1,25)]); self.assertEqual(x['status'],'PLANNED_NOT_FROZEN'); self.assertEqual(x['oracle_status'],'NOT_CREATED'); self.assertEqual(x['primary_runs_planned'],96); self.assertEqual(x['approaches'],['A0','A1','A2','A3']); self.assertTrue(all(set(v)=={'id','group'} for v in x['cases']))
    def test_missing_field(self):
        x=self.s['DiagnosticInput']; del x['actor_id']; self.assertRaises(ContractError,validate,'DiagnosticInput',x)
    def test_extra_field(self):
        x=self.s['DiagnosticInput']; x['unexpected']=1; self.assertRaises(ContractError,validate,'DiagnosticInput',x)
    def test_bool_not_integer(self):
        x=self.s['DiagnosticInput']; x['revision']=True; self.assertRaises(ContractError,validate,'DiagnosticInput',x)
    def test_negative_revision(self):
        x=self.s['DiagnosticInput']; x['revision']=-1; self.assertRaises(ContractError,validate,'DiagnosticInput',x)
    def test_unconfirmed_evidence(self):
        x=self.s['DiagnosticInput']; x['confirmed_observations'][0]['assertion_type']='EXTRACTED'; self.assertRaises(ContractError,validate,'DiagnosticInput',x)
    def test_inactive_evidence(self):
        x=self.s['DiagnosticInput']; x['confirmed_observations'][0]['status']='SUPERSEDED'; self.assertRaises(ContractError,validate,'DiagnosticInput',x)
    def test_context_mismatch(self):
        x=self.s['DiagnosticInput']; x['confirmed_observations'][0]['context_ref']='OTHER'; self.assertRaises(ContractError,validate,'DiagnosticInput',x)
    def test_duplicate_evidence(self):
        x=self.s['DiagnosticInput']; x['confirmed_observations'].append(x['confirmed_observations'][0]); self.assertRaises(ContractError,validate,'DiagnosticInput',x)
    def test_bad_truth(self):
        x=self.s['GuardResult']; x['truth_state']='MAYBE'; self.assertRaises(ContractError,validate,'GuardResult',x)
    def test_unknown_guard(self):
        x=self.s['Decision']; x['guard_results'][0]['truth_state']='UNKNOWN'; self.assertRaises(ContractError,validate,'Decision',x)
    def test_conflict_guard(self):
        x=self.s['Decision']; x['guard_results'][0]['truth_state']='CONFLICT'; self.assertRaises(ContractError,validate,'Decision',x)
    def test_missing_guard(self):
        x=self.s['Decision']; x['guard_results'].pop(); self.assertRaises(ContractError,validate,'Decision',x)
    def test_blocked_with_procedure(self):
        x=self.s['Decision']; x['issue']='BLOCKED'; self.assertRaises(ContractError,validate,'Decision',x)
    def test_need_evidence_without_check(self):
        x=self.s['Decision']; x['issue']='NEED_EVIDENCE'; x['applicable_procedure_version']=None; self.assertRaises(ContractError,validate,'Decision',x)
    def test_applicable_with_check(self):
        x=self.s['Decision']; x['next_check_id']='CHK-01'; self.assertRaises(ContractError,validate,'Decision',x)
    def test_invalid_date(self):
        x=self.s['Evidence']; x['observed_at']='2026-02-30T00:00:00Z'; self.assertRaises(ContractError,validate,'Evidence',x)
    def test_no_timezone(self):
        x=self.s['Evidence']; x['observed_at']='2026-02-01T00:00:00'; self.assertRaises(ContractError,validate,'Evidence',x)
    def test_bad_digest(self):
        x=self.s['Decision']; x['input_digest']='bad'; self.assertRaises(ContractError,validate,'Decision',x)
    def test_digest_changes(self):
        x=self.s['DiagnosticInput']; self.assertEqual(canonical_digest(x),self.s['Decision']['input_digest']); before=canonical_digest(x); x['revision']+=1; self.assertNotEqual(before,canonical_digest(x))
    def test_bad_source_hash(self):
        self.c['sources'][0]['sha256']='0'*64; self.assertRaises(ContractError,validate_corpus,R,self.c)
    def test_bad_section(self):
        self.c['procedures'][0]['source_ref']['section']='MISSING'; self.assertRaises(ContractError,validate_corpus,R,self.c)
    def test_bad_check_reference(self):
        self.c['procedures'][1]['check_ids']=['MISSING']; self.assertRaises(ContractError,validate_corpus,R,self.c)
    def test_unknown_role(self):
        self.c['checks'][0]['allowed_roles']=['NOPE']; self.assertRaises(ContractError,validate_corpus,R,self.c)
    def test_duplicate_procedure(self):
        self.c['procedures'].append(copy.deepcopy(self.c['procedures'][0])); self.assertRaises(ContractError,validate_corpus,R,self.c)
    def test_withdrawn_oracle(self):
        self.oracle[0]['allowed_procedure_versions']=['DEMO-P01-v1']; self.assertRaises(ContractError,validate_suite,R,self.c,self.cases,self.oracle)
    def test_duplicate_dev_id(self):
        self.cases[1]['case_id']='D01'; self.assertRaises(ContractError,validate_suite,R,self.c,self.cases,self.oracle)
    def test_json_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'x.json'; p.write_text('{"a":1,"a":2}'); self.assertRaises(ContractError,read_json,p)
    def test_no_reserved_oracle_in_corpus(self):
        self.assertEqual({p.name for p in (R/'corpus/demo').iterdir()},{'sources','corpus.json'}); self.assertTrue(all(p.suffix=='.txt' for p in (R/'corpus/demo/sources').iterdir()))
