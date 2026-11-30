"""Synthetic root-to-terminal invariant tests, never user case facts."""
import copy
import json
from pathlib import Path
import sys
import unittest
from jsonschema import validate
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from test_anomaly_parasitic_conduction_v11355 import fixture
sys.path.insert(0,str(ROOT/'scripts'))
import live_engine
import procedural_genesis_conduction as genesis


class ProceduralGenesisConservation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=fixture()
        cls.result=live_engine.run_unified_case(cls.source)
        cls.terminal=cls.result['claimant_terminal_delivery']
        cls.found=cls.result['procedural_genesis_and_fee_conduction']

    def test_all_case_origins_reach_prerequisite_and_fee_ledger(self):
        names={x['issue_id'] for x in self.found['nodes']}
        for key in ('RIGHT_CLAIM_FORMATION','FILING_JURISDICTION','FEE_DUE_PREPAYMENT',
                    'PARTY_ADDITION_CAPACITY','PRESERVATION_FEE_SECURITY',
                    'WITHDRAW_TRANSFER_DISPOSAL','FEE_ALLOCATION_REFUND','CROSS_CASE_PROCEDURAL_EFFECT'):
            self.assertIn(key,names)
        self.assertEqual(self.found['zero_root_action_count'],len(self.result['origin_master_action_ledger']['actions']))
        validate(self.terminal,json.loads((ROOT/'contracts/claimant-substantive-delivery.schema.json').read_text(encoding='utf8')))

    def test_cost_and_formation_not_confused_with_invalidity(self):
        fees=[x for x in self.found['nodes'] if 'FEE' in x['issue_id']]
        self.assertTrue(fees)
        self.assertTrue(all(x['fee_payment_or_refund']=='UNVERIFIED_NOT_NONPAYMENT' for x in fees))
        self.assertTrue(all(x['procedural_validity']=='NOT_ESTABLISHED_NOR_REJECTED'
            for x in self.found['nodes']))
        self.assertTrue(self.found['dependency_weight_is_review_order_only'])
        self.assertIn('case_fee',self.found['nonnegotiable_separation'])
        self.assertIn('preservation_fee',self.found['nonnegotiable_separation'])

    def test_each_question_keeps_original_actor_action_time_and_three_routes(self):
        roots={a['action_id']:a for a in self.result['origin_master_action_ledger']['actions']}
        for node in self.found['nodes']:
            self.assertEqual(set(node['root_action_ids']),set(node['origin_by_action']))
            for aid, provenance in node['origin_by_action'].items():
                self.assertEqual(provenance['source_record_digest'],roots[aid]['source_record_digest'])
                self.assertEqual(provenance['actor_ids'],roots[aid]['actor_ids'])
                self.assertEqual(provenance['occurred_at'],roots[aid]['occurred_at'])
            paths=set().union(*map(set,node['exact_path_ids_by_domain'].values()))
            for s in ('intake','fact_network','liability','strategy','final_output'):
                self.assertEqual(paths,set(node['five_stage_exact_path_ids'][s]))

    def test_contradiction_derivative_preserves_procedural_ancestors(self):
        for trace in self.result['anomaly_parasitic_conduction']['traces']:
            needed=sorted({node for aid in trace['original_action_ids'] for node in
                self.found['by_original_action'][aid]})
            self.assertEqual(sorted(trace['root_procedural_genesis_node_ids']),needed)
            self.assertTrue(trace['weight']['procedure_dependency_is_not_fact_or_anomaly_precondition'])

    def test_real_actions_and_anomalies_before_independent_procedural_review(self):
        import anomaly_parasitic_conduction as parasite
        seq=self.terminal['tier3_claimant_relief_and_structural_procedure']['root_to_anomaly_execution_sequence']
        root=[x['action_id'] for x in seq if x['phase']=='ORIGINAL_HUMAN_ACTION']
        self.assertEqual(root,[a['action_id'] for a in self.result['origin_master_action_ledger']['actions']])
        phases=[x['phase'] for x in seq]
        anomaly_indices=[i for i,p in enumerate(phases) if p=='FACT_DERIVED_ANOMALY']
        procedures=[i for i,p in enumerate(phases) if p=='INDEPENDENT_PROCEDURE_REVIEW']
        self.assertTrue(anomaly_indices and procedures)
        self.assertLess(max(anomaly_indices),min(procedures))
        self.assertFalse(self.terminal['tier3_claimant_relief_and_structural_procedure']['root_dependency_before_anomaly_score'])
        changed=copy.deepcopy(self.terminal)
        changed['tier3_claimant_relief_and_structural_procedure']['root_to_anomaly_execution_sequence']=list(reversed(seq))
        with self.assertRaisesRegex(AssertionError,'PARASITE_REAL_ACTION_OR_ANOMALY_EXECUTION_DRIFT'):
            parasite.verify(self.result,changed)

    def test_no_unmatched_procedure_can_take_ownership_of_entire_case(self):
        # Unrelated original facts must never be substituted as evidence that
        # filing, court fees, withdrawal or service has actually happened.
        orig={a['action_id']:a for a in self.result['origin_master_action_ledger']['actions']}
        for node in self.found['nodes']:
            if not node['matched_cue_action_ids']:
                self.assertEqual(node['root_action_ids'],[])
                self.assertEqual(node['exact_path_ids_by_domain'],
                                 {d:[] for d in ('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL')})
                self.assertNotIn(node['node_id'],self.found['review_order'])
        other=next(a['action_id'] for a in orig.values() if a.get('record_id')=='OTHER')
        self.assertNotIn('UNRELATED:FEE_DUE_PREPAYMENT',self.found['by_original_action'][other])
        # A pre-filing negotiation about withdrawing cannot become a judicial withdrawal.
        negotiation=next(a['action_id'] for a in orig.values() if a.get('record_id')=='A5')
        self.assertNotIn('CASE-A:WITHDRAW_TRANSFER_DISPOSAL',self.found['by_original_action'][negotiation])

    def test_terminal_facts_do_not_shift_after_any_derived_module(self):
        root=live_engine._snapshot_real_world_root(self.result)
        self.assertTrue(live_engine._verify_execution_drift(self.result,root,'CONTROL',self.terminal))
        changed=copy.deepcopy(self.result)
        changed['origin_master_action_ledger']['actions'][0]['occurred_at']='2099-01-01'
        with self.assertRaisesRegex(AssertionError,'CORE0|REAL_WORLD_ORIGINAL_FACT_DRIFT'):
            live_engine._verify_execution_drift(changed,root,'TAMPER',changed['claimant_terminal_delivery'])
        changed=copy.deepcopy(self.result)
        changed['claimant_terminal_delivery']['tier1_exposed_prohibited_conduct_and_liability'][0]['occurred_at']='2099-01-01'
        with self.assertRaisesRegex(AssertionError,'REAL_WORLD_TERMINAL_FACT_FIELD_DRIFT'):
            live_engine._verify_execution_drift(changed,root,'TAMPER',changed['claimant_terminal_delivery'])
        changed=copy.deepcopy(self.result)
        changed['claimant_terminal_delivery']['tier3_claimant_relief_and_structural_procedure']['root_to_anomaly_execution_sequence'][0]['action_id']='FABRICATED'
        with self.assertRaisesRegex(AssertionError,'REAL_WORLD_ACTIONS_REPLACED_BY_PROCEDURE'):
            live_engine._verify_execution_drift(changed,root,'TAMPER',changed['claimant_terminal_delivery'])

    def test_break_any_terminal_port_fails_recomputation(self):
        genesis.verify(self.result,self.terminal)
        tampered=copy.deepcopy(self.terminal)
        next(x for x in tampered['tier1_exposed_prohibited_conduct_and_liability'] if x['procedural_genesis_node_ids'])['procedural_genesis_node_ids']=[]
        with self.assertRaisesRegex(AssertionError,'PROCEDURAL_TIER1_ORIGINAL_ACTION_LINK_BROKEN'):
            genesis.verify(self.result,tampered)
        tampered=copy.deepcopy(self.terminal)
        tampered['tier3_claimant_relief_and_structural_procedure']['procedural_genesis_review_order']=[]
        with self.assertRaisesRegex(AssertionError,'PROCEDURAL_TIER3_PRECONDITION_LOST'):
            genesis.verify(self.result,tampered)

    def test_recorded_fee_cue_opens_review_not_a_payment_verdict(self):
        inp=fixture()
        inp['case_family']['cases'][0]['participant_actions'].append({
          'record_id':'FEE_NOTE','actor_id':'PERSON_A','occurred_at':'2022-07-09',
          'source_ref':'SYNTH-FEE','underlying_asset_id':'SYNTH-ASSET-9911',
          'description':'诉讼费缴费通知载明等待核对受理费计算，是否缴费及退费尚无原件'})
        result=live_engine.run_unified_case(inp)
        nodes=[x for x in result['procedural_genesis_and_fee_conduction']['nodes']
                if x['case_id']=='CASE-A' and x['issue_id']=='FEE_DUE_PREPAYMENT']
        self.assertEqual(len(nodes),1)
        self.assertEqual(nodes[0]['review_state'],'SOURCE_CUE_RECORDED_ORIGINAL_TO_VERIFY')
        self.assertEqual(nodes[0]['fee_payment_or_refund'],'UNVERIFIED_NOT_NONPAYMENT')
        self.assertEqual(nodes[0]['procedural_validity'],'NOT_ESTABLISHED_NOR_REJECTED')

if __name__=='__main__':unittest.main()
