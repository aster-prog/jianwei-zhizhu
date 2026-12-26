"""Focused new tests for the original-action source bridge and court trigger."""
import copy
import hashlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import xiantian_conductor as conductor
import court_foundation_engine as court
import machine_context_corpus as machine


class ExactOriginalScopeBridge(unittest.TestCase):
    def setUp(self):
        self.a={'action_id':'act-a','case_id':'case-a','actor_ids':['actor-a'],
                'occurred_at':'2025-01-02','source_root':'source-a',
                'source_record_digest':'a'*64,'evidence_refs':['doc-a'],
                'responsibility_exact_path_ids_by_domain':{'ORGANIZATIONAL':['path-a']}}
        self.model={'adapter':'EVIDENCE_FEEDBACK','model_id':'m-a',
                    'scope':{'action_id':'act-a','case_id':'case-a','source_root':'source-a',
                             'source_action_date':'2025-01-02'},
                    'original_action_ids':['act-a'],'original_path_ids':['path-a'],'original_record_digest':'a'*64,
                    'evidence_refs':['doc-a'],'declared_actor_ref':'actor-a'}
        self.branch={'branch_id':'b-a','family':'ALL_CRIMINAL_OFFENSE_ELEMENTS',
            'original_actions':[{k:v for k,v in self.a.items() if k!='responsibility_exact_path_ids_by_domain'}],
            'source_reference':{'origin':'result','path':['a'],'source_record_sha256':'b'*64},
            'original_paths_by_exact_action':{'act-a':{'ORGANIZATIONAL':['path-a']}}}
    def inv(self,branch=None,root=None,model=None):
        return conductor._inventory([branch or self.branch],[model or self.model],root or {'act-a':self.a})[0]
    def test_exact_action_scope_metadata_not_attribution(self):
        row=self.inv()
        self.assertEqual(row['case_scope'],'case-a')
        self.assertEqual(row['case_scope_origin'],'EXACT_ORIGINAL_ACTION_SOURCE_BOUND')
        self.assertIsNone(row['explicit_source_subject_id_not_assignment'])
        self.assertEqual(row['exact_original_action_source_scope_records'][0]['actor_ids'],['actor-a'])
        self.assertTrue(row['dynamic_dependency_bindings'][0]['original_action_report_not_proven_fact'])
        self.assertEqual(row['dynamic_dependency_bindings'][0]['exact_path_ids'],['path-a'])
    def test_same_case_actor_document_different_original_action_does_not_bind(self):
        a=copy.deepcopy(self.a);a['action_id']='act-other';a['responsibility_exact_path_ids_by_domain']={'ORGANIZATIONAL':['path-other']}
        b=copy.deepcopy(self.branch);b['original_actions']=[{k:v for k,v in a.items() if k!='responsibility_exact_path_ids_by_domain'}]
        b['original_paths_by_exact_action']={'act-other':{'ORGANIZATIONAL':['path-other']}}
        self.assertEqual(self.inv(b,{'act-other':a})['dynamic_dependency_bindings'],[])
    def test_conflicting_explicit_branch_scope_never_connects(self):
        b=copy.deepcopy(self.branch);b['source_context']={'case_id':'other-case'}
        row=self.inv(b);self.assertTrue(row['explicit_scope_conflict_with_original_action'])
        self.assertIsNone(row['case_scope']);self.assertEqual(row['explicit_case_scope_not_verified'],'other-case')
        self.assertEqual(row['dynamic_dependency_bindings'],[])
        b['source_context']={'actor_id':'other-person'};self.assertEqual(self.inv(b)['dynamic_dependency_bindings'],[])
    def test_changed_source_digest_or_path_rejected(self):
        b=copy.deepcopy(self.branch);b['original_actions'][0]['source_record_digest']='c'*64
        with self.assertRaisesRegex(AssertionError,'ORIGINAL_ACTION_SCOPE_DRIFT'):self.inv(b)
        b=copy.deepcopy(self.branch);b['original_paths_by_exact_action']['act-a']['ORGANIZATIONAL']=['forged-path']
        with self.assertRaisesRegex(AssertionError,'ORIGINAL_ACTION_PATH_DRIFT'):self.inv(b)
    def test_production_model_scope_rejects_source_or_actor_path_drift(self):
        conductor._check_evidence_feedback_scope(self.model,{'act-a':self.a})
        for key,bad in [('declared_actor_ref','other-actor'),('original_path_ids',['other-path']),
                        ('evidence_refs',['other-source']),('original_record_digest','b'*64)]:
            m=copy.deepcopy(self.model);m[key]=bad
            with self.assertRaisesRegex(AssertionError,'XIANTIAN_EVIDENCE_MODEL_ORIGINAL_'):
                conductor._check_evidence_feedback_scope(m,{'act-a':self.a})
    def test_wrong_model_source_root_or_date_does_not_bind(self):
        for key,value in [('source_root','other-root'),('source_action_date','2025-01-03')]:
            m=copy.deepcopy(self.model);m['scope'][key]=value
            self.assertEqual(self.inv(model=m)['dynamic_dependency_bindings'],[])


class MachineCourtSourceTrigger(unittest.TestCase):
    def case(self,body,doc_case='case-a',**doc_fields):
        doc={'doc_id':'proof','case_id':doc_case,'body':body,'body_complete':True,**doc_fields}
        case={'claim':'核查权利','case_id':'case-a','documents':[doc]}
        case['_machine_context_corpus']=machine.build([doc])
        return case
    def test_outer_court_roles_active_without_doc_type(self):
        case=self.case('原告诉称：请求核查。\n本院查明：原记录。\n本院认为：须独立核查。\n裁定如下：待证。')
        plan=court.reconstruct_problem(case)
        self.assertTrue(plan['audit_required'])
        refs=plan['court_audit_structural_source_refs']
        self.assertEqual(refs[0]['status'],'REPORTED_COURT_STRUCTURE_REVIEW_CANDIDATE_NOT_AUTHENTICATED')
        self.assertEqual({r['section'] for r in refs[0]['outer_section_anchors']},{'facts','reasoning','result'})
        body=case['documents'][0]['body']
        self.assertTrue(all(hashlib.sha256(body[r['start']:r['end']].encode()).hexdigest()==r['sha256']
                            for r in refs[0]['outer_section_anchors']))
        audit=court.audit_court_foundation(case,plan)
        self.assertTrue(audit['activated'])
    def test_party_quote_not_outer_ruling(self):
        case=self.case('原告诉称：引述旧文书“本院查明：旧内容。\n本院认为：旧内容。\n裁定如下：旧裁定。”\n被告辩称：不同意。')
        self.assertFalse(court.reconstruct_problem(case)['audit_required'])
    def test_different_case_or_unverified_gate_not_activate(self):
        txt='本院认为：独立核查。\n裁定如下：待证。'
        self.assertFalse(court.reconstruct_problem(self.case(txt,'other-case'))['audit_required'])
        case=self.case(txt);case['_machine_context_corpus']['search_open']=False
        self.assertFalse(court.reconstruct_problem(case)['audit_required'])
    def test_forged_structure_or_changed_original_not_activate(self):
        case=self.case('原告诉称：请求核查。\n本院认为：须独立核查。\n裁定如下：待证。')
        case['documents'][0]['body']+='改变'
        self.assertFalse(court.reconstruct_problem(case)['audit_required'])
        case=self.case('原告诉称：请求核查。\n被告辩称：不同意。')
        sec=case['_machine_context_corpus']['sources'][0]['machine_fields'][0]['structure']['sections']
        sec[0]['section']='reasoning';sec[1]['section']='result'
        self.assertFalse(court.reconstruct_problem(case)['audit_required'])

if __name__=='__main__':unittest.main()
