"""Cross-procedure original human acts as evidence, distinct initiation and public-decision gates.
Synthetic records only, no finding of real procedural violation, misconduct or crime.
"""
import unittest
from copy import deepcopy
import choice_chain_core as core
import procedure_evidence_engine as evidence
from test_role_first_discovery_v1108 import FakeCore


def c(procedure='民事',behavior='申请质证',extra=None,role='当事人'):
    row={'record_id':'x1','occurred_at':'2026-07-08','actor_id':'p1',
         'event_type':behavior,'source_root':'doc:A','source_ref':'synthetic:original_A',
         'original_verified':True,'fact_to_prove':'该人在收到另一案材料后仍主动选择该诉讼行为'}
    if extra:row.update(extra)
    return {'claim':'依法启动独立监督、审查程序、保全权利、推动实体责任',
        'case_type':procedure,'case_family':{'cases':[{'case_id':'CASE-CIVIL',
        'case_type':procedure,'actors':{'p1':{'role':role}},'participant_actions':[row]}]}}

def report(obj):return core.run_unified_case(obj,existing_controller=FakeCore())

class DualGates(unittest.TestCase):
    def test_any_act_has_origin_port_even_without_other_case(self):
        x=report(c());self.assertEqual(len(x['cross_procedure_evidence_flow']['ports']),1)
        self.assertEqual(x['cross_procedure_evidence_flow']['transfers'],[])
        self.assertTrue(x['cross_procedure_evidence_flow']['ports'][0]['unspecified_target_not_deleted'])
    def test_no_case_filing_inference_from_right_to_ask(self):
        x=report(c());g=x['dual_threshold_ledger'][0]
        self.assertNotEqual(g['initiation_gate']['purpose'],g['state_disposition_gate']['purpose'])
        self.assertTrue(g['initiation_gate']['filing_not_yet_verified'])
        self.assertTrue(g['state_disposition_gate']['no_automatic_finding'])
    def test_direct_civil_act_can_support_criminal_report_not_conviction(self):
        x=report(c(extra={'receiving_procedures':['CRIMINAL']}))
        t=x['cross_procedure_evidence_flow']['transfers'][0]
        self.assertEqual((t['source_procedure'],t['target_procedure']),('CIVIL','CRIMINAL'))
        self.assertEqual(t['target_proof_standard'],'CLUE_SUBMISSION_NOT_GUILT_PROOF')
        self.assertIn('PUBLIC_SECURITY',str(t['competent_receiving_org_candidates']))
        self.assertFalse(t['actual_transmission_to_government'])
    def test_origin_act_can_prove_active_or_forced_choice_without_presuming_it(self):
        x=report(c(extra={'receiving_procedures':['SUPERVISION'],'choice_voluntariness':'被动应诉','prior_node_ids':['notice1']}))
        t=x['cross_procedure_evidence_flow']['transfers'][0]
        self.assertEqual(t['choice_mode_claimed_in_source'],'被动应诉')
        self.assertTrue(t['action_response_links']);self.assertTrue(t['choice_intent_is_not_proven_by_procedure_result'])
    def test_witness_act_has_candidate_transfer_without_public_power_assumption(self):
        x=report(c(behavior='证人陈述',extra={'receiving_procedures':['SUPERVISION']},role='证人'))
        t=x['cross_procedure_evidence_flow']['transfers'][0]
        self.assertEqual(t['target_procedure'],'SUPERVISION')
        self.assertFalse(any(a['agency']=='SUPERVISORY_COMMISSION' for a in t['competent_receiving_org_candidates']))
    def test_judge_specific_alleged_violation_routes_misconduct(self):
        x=report(c(behavior='倒签质证笔录涉嫌程序违法',role='审判员'))
        ts=x['cross_procedure_evidence_flow']['transfers']
        self.assertEqual({z['target_procedure'] for z in ts},{'CRIMINAL','SUPERVISION'})
        supr=next(z for z in ts if z['target_procedure']=='SUPERVISION')
        self.assertTrue(any(a['agency']=='SUPERVISORY_COMMISSION' for a in supr['competent_receiving_org_candidates']))
        self.assertEqual(supr['status'],'EVIDENCE_USE_CANDIDATE_NOT_ADMITTED_NOT_ADJUDICATED')
    def test_no_crime_from_litigation_loss_or_ordinary_act(self):
        x=report(c(behavior='对方胜诉'))
        self.assertEqual(x['cross_procedure_evidence_flow']['transfers'],[])
    def test_criminal_record_used_in_civil_must_recalculate_civil_standard(self):
        x=report(c('刑事',behavior='侦查笔录',extra={'receiving_procedures':['CIVIL']}))
        t=x['cross_procedure_evidence_flow']['transfers'][0]
        self.assertEqual(t['target_proof_standard'],'HIGH_PROBABILITY')
        self.assertEqual(t['target_burden']['bearer'],'ASSERTING_PARTY_FOR_ITS_OWN_ULTIMATE_FACTS')
    def test_procedural_source_document_used_in_admin_does_not_copy_civil_burden(self):
        x=report(c('民事',extra={'receiving_procedures':['ADMINISTRATIVE']}))
        t=x['cross_procedure_evidence_flow']['transfers'][0]
        self.assertEqual(t['target_burden']['bearer'],'DEFENDANT_ADMIN_AGENCY_FOR_CHALLENGED_ACT')
        self.assertNotEqual(t['target_proof_standard'],'HIGH_PROBABILITY')
    def test_source_root_shared_between_two_procedures_triggers_candidates_not_extra_independent_proof(self):
        obj=c();obj['case_family']['cases'].append({'case_id':'CASE-ADMIN','case_type':'行政诉讼',
            'actors':{'p2':{'role':'原告'}},'participant_actions':[{'record_id':'a2','actor_id':'p2',
            'occurred_at':'2026-07-12','source_ref':'synthetic:copy_of_A','source_root':'doc:A','event_type':'引用同一卷宗材料'}]})
        x=report(obj);flow=x['cross_procedure_evidence_flow']
        self.assertTrue(any(t['link_trigger']=='SHARED_ORIGINAL_SOURCE_ROOT_CASE_SPECIFIC_ADMISSIBILITY_PENDING' for t in flow['transfers']))
        self.assertEqual(x['procedure_evidence_conduction']['source_reuse_audit'][0]['source_root'],'doc:A')
        self.assertFalse(flow['one_source_root_never_counts_as_multiple_independent_evidence'] is False)
    def test_delete_cross_procedure_candidate_from_final_strategy_fails(self):
        x=report(c(extra={'receiving_procedures':['CRIMINAL']}))
        x['strategy_six_questions']['cross_procedure_transfer_actions']=[]
        with self.assertRaisesRegex(AssertionError,'cross-procedure evidence transfer'):core.validate(x)
    def test_changed_target_standard_fails(self):
        x=report(c(extra={'receiving_procedures':['CRIMINAL']}))
        x['strategy_six_questions']['cross_procedure_transfer_actions'][0]['target_proof_standard']='BEYOND_REASONABLE_DOUBT'
        with self.assertRaisesRegex(AssertionError,'target standard altered'):core.validate(x)
    def test_delete_initiation_gate_fails(self):
        x=report(c());x['strategy_six_questions']['initiation_vs_public_disposition_gates']=[]
        with self.assertRaisesRegex(AssertionError,'procedural initiation was conflated'):core.validate(x)
    def test_stages_are_end_to_end_and_no_actual_external_api(self):
        x=report(c(extra={'receiving_procedures':['CRIMINAL','SUPERVISION']}))
        flow=x['cross_procedure_evidence_flow'];expected={t['transfer_id'] for t in flow['transfers']}
        self.assertTrue(all(set(ids)==expected for ids in flow['pipeline'].values()))
        self.assertTrue(flow['government_system_api_transfer_not_claimed'])
        self.assertEqual(x['cross_procedure_terminal_gate']['actual_external_transfer'],'NOT_EXECUTED')
    def test_remove_evidence_port_from_source_fails(self):
        obj=c();a=core._participant_root(obj);members=core._cases(obj);e=evidence.audit(obj,a,members)
        e['cross_procedure_evidence_flow']['ports']=[]
        with self.assertRaisesRegex(AssertionError,'source procedural action'):evidence.validate(e,a)
    def test_change_criminal_proof_gate_to_conviction_fails(self):
        obj=c(extra={'receiving_procedures':['CRIMINAL']});a=core._participant_root(obj);e=evidence.audit(obj,a,core._cases(obj))
        e['cross_procedure_evidence_flow']['transfers'][0]['target_proof_standard']='GUILT_PROVEN'
        with self.assertRaisesRegex(AssertionError,'guilt standard'):evidence.validate(e,a)

if __name__=='__main__':unittest.main()
