"""Synthetic only: evidence burden/standard stage selector and legal use gate."""
import unittest
from copy import deepcopy
import choice_chain_core as core
import procedure_evidence_engine as ev
from test_role_first_discovery_v1108 import FakeCore

def case(typ='民事', behavior='证言', **kw):
    action={'record_id':'a','occurred_at':'2026-06-01','actor_id':'A','source_ref':'synthetic:source','source_root':'root:1',
            'event_type':behavior, **kw}
    return {'claim':'依法争取证据审查、救济及并行归责','case_type':typ,
            'case_family':{'cases':[{'case_id':'UNKNOWN_C1','case_type':typ,'actors':{'A':{'role':'原告'}},'participant_actions':[action]}]}}

def calc(c):
    a=core._participant_root(c)
    return ev.audit(c,a,core._cases(c))

class EvidenceProof(unittest.TestCase):
    def test_civil_general_is_high_probability(self):
        row=calc(case())['routes'][0]
        self.assertEqual(row['procedure'],'CIVIL');self.assertEqual(row['standard'],'HIGH_PROBABILITY')
        self.assertEqual(row['burden']['bearer'],'ASSERTING_PARTY_FOR_ITS_OWN_ULTIMATE_FACTS')
    def test_civil_fraud_has_higher_special_threshold(self):
        row=calc(case(behavior='提交转账',fact_to_prove='双方恶意串通欺诈'))['routes'][0]
        self.assertEqual(row['standard_key'],'FRAUD_COLLUSION');self.assertEqual(row['standard'],'EXCLUDE_REASONABLE_DOUBT_FOR_SPECIAL_CIVIL_FACTS')
    def test_civil_procedural_interim_standard_is_separate(self):
        row=calc(case(behavior='证据保全申请'))['routes'][0]
        self.assertEqual(row['standard_key'],'INTERIM_PROCEDURAL')
    def test_criminal_guilt_public_prosecution(self):
        row=calc(case('刑事',behavior='公诉起诉书'))['routes'][0]
        self.assertEqual(row['standard'],'EVIDENCE_RELIABLE_SUFFICIENT_EXCLUDE_REASONABLE_DOUBT')
        self.assertIn('PUBLIC_PROSECUTOR',row['burden']['bearer'])
    def test_criminal_clue_is_not_guilt_standard(self):
        row=calc(case('刑事',behavior='刑事控告线索提交'))['routes'][0]
        self.assertEqual(row['standard'],'CLUE_SUBMISSION_NOT_GUILT_PROOF')
    def test_civil_crime_clue_parallel_without_confusing_standard(self):
        row=calc(case('民事',behavior='提交证据',fact_to_prove='司法人员涉嫌职务犯罪'))['routes'][0]
        self.assertEqual(row['standard'],'HIGH_PROBABILITY')
        self.assertEqual(row['parallel_criminal_lead']['standard'],'CLUE_SUBMISSION_NOT_GUILT_PROOF')
    def test_administrative_burden_is_defendant(self):
        row=calc(case('行政诉讼',behavior='行政处理决定'))['routes'][0]
        self.assertEqual(row['procedure'],'ADMINISTRATIVE');self.assertEqual(row['burden']['bearer'],'DEFENDANT_ADMIN_AGENCY_FOR_CHALLENGED_ACT')
    def test_enforcement_is_issue_specific(self):
        row=calc(case('执行异议',behavior='案外人权利异议之诉'))['routes'][0]
        self.assertEqual(row['standard_key'],'EXECUTION_LAWSUIT');self.assertEqual(row['procedure'],'ENFORCEMENT')
    def test_state_compensation_lawfulness_burden(self):
        row=calc(case('国家赔偿',behavior='赔偿申请'))['routes'][0]
        self.assertIn('OFFICIAL_ACT_LEGALITY',row['burden']['bearer'])
    def test_state_compensation_causation_exception_not_blanket(self):
        row=calc(case('司法赔偿',behavior='羁押死亡因果关系'))['routes'][0]
        self.assertEqual(row['standard_key'],'CAUSATION_EXCEPTION');self.assertTrue(row['burden']['special'])
    def test_supervision_not_guilt_threshold(self):
        row=calc(case('纪检监督',behavior='举报线索'))['routes'][0]
        self.assertEqual(row['procedure'],'SUPERVISION');self.assertEqual(row['standard'],'SOURCE_LINKED_INVESTIGATION_LEAD_NOT_ADJUDICATED_LIABILITY')
    def test_two_case_laws_do_not_cross_import(self):
        c=case('民事');m=deepcopy(c['case_family']['cases'][0]);m['case_id']='K_CRIM';m['case_type']='刑事';c['case_family']['cases'].append(m)
        rows=calc(c)['routes'];self.assertEqual({x['procedure'] for x in rows},{'CIVIL','CRIMINAL'})
    def test_source_reuse_does_not_double_count(self):
        c=case();m=c['case_family']['cases'][0];m['participant_actions'].append({**m['participant_actions'][0], 'record_id':'second'})
        x=calc(c);self.assertEqual(len(x['source_reuse_audit']),1)
        self.assertFalse(x['source_reuse_audit'][0]['independent_corroboration'])
    def test_missing_category_does_not_invent_law(self):
        c=case('');row=calc(c)['routes'][0];self.assertEqual(row['procedure'],'UNCLASSIFIED');self.assertEqual(row['standard'],'PROCEDURE_AND_ISSUE_IDENTIFICATION_PENDING')
    def test_missing_actor_continuity_not_lost(self):
        c=case();c['case_family']['cases'][0]['participant_actions'][0].pop('actor_id');x=calc(c)
        self.assertEqual(len(x['routes']),1);self.assertTrue(x['routes'][0]['actor_id'].startswith('ACTOR_NOT_IDENTIFIED:'))
    def test_integrated_handoff_and_invariants(self):
        x=core.run_unified_case(case(),existing_controller=FakeCore())
        self.assertTrue(x['procedure_evidence_terminal_gate']['passed'])
        self.assertEqual(x['procedure_evidence_route_ledger'],x['procedure_evidence_conduction']['routes'])
        self.assertEqual(len(x['strategy_six_questions']['evidence_burden_proof_actions']),1)
        core.validate(x)
    def test_delete_evidence_request_fails(self):
        x=core.run_unified_case(case(),existing_controller=FakeCore())
        x['strategy_six_questions']['evidence_burden_proof_actions']=[]
        with self.assertRaisesRegex(AssertionError,'evidence burden proof route'):core.validate(x)
    def test_change_standard_fails(self):
        x=core.run_unified_case(case(),existing_controller=FakeCore())
        x['strategy_six_questions']['evidence_burden_proof_actions'][0]['standard']='GUILT'
        with self.assertRaisesRegex(AssertionError,'evidence burden proof standard'):core.validate(x)
    def test_swap_admin_burden_fails(self):
        c=case('行政诉讼');a=core._participant_root(c);x=calc(c)
        x['routes'][0]['burden']['bearer']='PLAINTIFF';
        with self.assertRaisesRegex(AssertionError,'administrative burden'):ev.validate(x,a)
    def test_remove_route_fails(self):
        c=case();a=core._participant_root(c);x=calc(c)
        x['routes'].clear()
        with self.assertRaisesRegex(AssertionError,'human action dropped'):ev.validate(x,a)

if __name__=='__main__':unittest.main()
