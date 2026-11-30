"""Synthetic invariants, not factual or legal merits verification."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('jwz_maintenance_test', ROOT/'scripts/responsibility_contract.py')
core=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=core
spec.loader.exec_module(core)
RULES=json.loads((ROOT/'rules/core_rules.json').read_text(encoding='utf-8'))
BASE={'claim':'对个人刑事与单位民事及组织责任分别提出主张',
      'events':[{'id':'E2','time':'2024-03-02','evidence_refs':['D2']},
                {'id':'E1','time':'2024-02-01','evidence_refs':['D1']}],
      'documents':[{'doc_id':'D1','source_root':'S1'}, {'doc_id':'D2','source_root':'S2'}]}
EXISTING={'original_case_engine':{'research':{'responsibility_consistency':{'lost_edges':['previously_lost_edge']}}}}

class Maintenance191(unittest.TestCase):
    def test_chronology_parallel_and_conserved(self):
        out=core.build_contract(BASE,EXISTING,RULES)
        core.validate_contract(out)
        self.assertEqual([e['event_id'] for e in out['event_chronology']],['E1','E2'])
        ids={p['path_id'] for p in out['responsibility_ledger']}
        self.assertEqual(len(ids),2*sum(map(len,RULES['domains'].values())))
        for stage, rows in out['responsibility_pipeline'].items():
            self.assertEqual(set(rows),ids,stage)
        self.assertEqual(len(out['path_integrity']['upstream_losses_are_visible_not_silent']),1)
    def test_unstructured_case_never_drops_domain(self):
        out=core.build_contract({'claim':'要求追究责任'}, {},RULES)
        self.assertEqual({x['domain'] for x in out['responsibility_ledger']},set(RULES['domains']))
    def test_unlawful_shutdown_rejected(self):
        case=copy.deepcopy(BASE)
        case['liability_decisions']=[{'event_id':'E1','domain':'UNIT_CIVIL','route':'apparent_agency','state':'CLOSED_LEGAL','legal_reason':'unauthorized'}]
        with self.assertRaisesRegex(ValueError,'illegal route closure'):
            core.build_contract(case,EXISTING,RULES)
    def test_verified_closure_survives_in_all_stages(self):
        case=copy.deepcopy(BASE)
        case['liability_decisions']=[{'event_id':'E1','domain':'UNIT_CIVIL','route':'apparent_agency',
             'state':'CLOSED_LEGAL','legal_reason':'verified legal exclusion','authority_source':'official',
             'authority_version':'2024','reason_evidence_refs':['D1'],'authority_verified':True}]
        out=core.build_contract(case,EXISTING,RULES)
        chosen=[x for x in out['responsibility_ledger'] if x['state']=='CLOSED_LEGAL']
        self.assertEqual(len(chosen),1)
        self.assertTrue(chosen[0]['path_id'] in out['responsibility_pipeline']['intake'])
    def test_missing_result_verification_rejected(self):
        case=copy.deepcopy(BASE)
        case['liability_decisions']=[{'event_id':'E1','domain':'PERSONAL_CRIMINAL','route':'individual_offense_elements',
                                      'state':'RESOLVED','verified_result':'completed','source_ref':'D1'}]
        with self.assertRaises(ValueError):
            core.build_contract(case,EXISTING,RULES)
    def test_deleted_path_from_output_detected(self):
        out=core.build_contract(BASE,EXISTING,RULES)
        out['responsibility_pipeline']['strategy'].pop(next(iter(out['responsibility_pipeline']['strategy'])))
        with self.assertRaises(AssertionError):
            core.validate_contract(out)
    def test_foreign_placeholder_only_and_conditional(self):
        self.assertFalse(core._foreign(BASE)['activated'])
        case=copy.deepcopy(BASE)
        case['actors']={'a':{'nationality':'CN'},'b':{'nationality':'JP'}}
        out=core._foreign(case)
        self.assertEqual(out['implementation_state'],'PLACEHOLDER_ONLY')
        self.assertTrue(out['activated'])
        self.assertEqual(out['legal_conclusions'],[])
        self.assertIn('criminal_jurisdiction',[x['key'] for x in out['review_questions']])
    def test_single_provider_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'scripts').mkdir()
            (root/'scripts/procedure_rules.py').write_text("calls=0\ndef run_case(case):\n global calls\n calls+=1\n return {'original_case_engine': {'research': {}}}\n",encoding='utf-8')
            old=core.ROOT
            core.ROOT=root
            try:
                out=core.run_unified_case(BASE)
                self.assertTrue(out['path_integrity']['passed'])
                self.assertEqual(sys.modules['jwz_procedure_v170'].calls,1)
            finally:
                core.ROOT=old

if __name__=='__main__': unittest.main()
