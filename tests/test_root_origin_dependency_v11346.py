"""0-root dependency regression. All events are synthetic; case-shape tests are not original case proof.

Tests must fail when an unchanged action ID conceals changed human fact,
source provenance, decision, actor or the signed +1/-1/second-layer chain.
"""
from __future__ import annotations
import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import test_guiding_complex_cross_liability as public_fixture
import continuity_conductor
from test_complete_derivation_conservation_v11344 import synthetic
import live_engine as engine
import authority_universe as law

class ZeroOriginDependency(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.valid=continuity_conductor.run_unified_case(public_fixture.published_case('91'))
        cls.valid['case_continuity_conduction']={
            'events':[{'action_id':a['action_id']} for a in
                      cls.valid['origin_master_action_ledger']['actions']]}
        cls.valid['preissue_choice_conduction'].setdefault('multinational_fact_gate',
            {'interregional_procedure_is_separate_from_multinational_citizenship':True})
        assert engine.verify_core_zero(cls.valid)['verified']

    def test_0_root_source_fact_signature_survives_all_original_fields(self):
        # Previously every mutation here passed because only action ID sets were compared.
        for field,value in [('case_id','OTHER_CASE'),('record_id','ANOTHER_RECORD'),
                            ('occurred_at','2027-01-01'),('source_root','FORGED:SOURCE'),
                            ('source_record_digest','FORGED:DIGEST'),('evidence_refs',['forged']),
                            ('original_human_context','伪造的当事人意思表示'),
                            ('investigation_seed',{'reported_abnormality':'false'})]:
            with self.subTest(field=field):
                altered=copy.deepcopy(self.valid)
                altered['origin_master_action_ledger']['actions'][0][field]=value
                with self.assertRaisesRegex(AssertionError,'CORE0 original fact/provenance altered'):
                    engine.verify_core_zero(altered)

    def test_1_actor_power_and_decision_must_reach_root_unchanged(self):
        for field,value,error in [('actor_ids',['STRANGER'],'CORE0 original actor detached'),
                                  ('capacity_relations',{},'CORE0 actor capacity altered'),
                                  ('choice_made','FORGED_CHOICE','CORE0 original human choice altered')]:
            with self.subTest(field=field):
                altered=copy.deepcopy(self.valid)
                altered['origin_master_action_ledger']['actions'][0][field]=value
                with self.assertRaisesRegex(AssertionError,error):engine.verify_core_zero(altered)

    def test_2_behavior_edge_must_not_masquerade_as_other_evidence(self):
        for field in ('source_evidence_refs','human_choices'):
            altered=copy.deepcopy(self.valid)
            edge=altered['origin_master_action_ledger']['connected_human_choice_network']['edges'][0]
            one=edge['from_action_id']
            edge[field][one]=['FORGED'] if field=='source_evidence_refs' else 'FORGED'
            with self.subTest(field=field),self.assertRaisesRegex(AssertionError,'CORE0 (evidence|choice) edge detached'):
                engine.verify_core_zero(altered)

    def test_3_first_layer_cannot_rewrite_original_digest_time_or_behavior(self):
        _,base=synthetic(breach=True,prohibition_candidate=True)
        for field,value in [('source_record_digest','FORGED_SHA'),('occurred_at','2027-01-01'),
                            ('original_behavior_excerpt','改写行为'),('reported_abnormality','新增异常')]:
            with self.subTest(field=field):
                altered=copy.deepcopy(base)
                first=altered['legal_authority_universe']['signed_origin_derivation']['branch_rows'][0]
                first[field]=value
                # Simulate downstream accepting forged output, including last-step projection.
                altered['strategy_six_questions']['signed_origin_derivation']['branch_rows'][0][field]=value
                altered['origin_master_action_ledger']['actions'][0]['signed_origin_derivation'][field]=value
                if field=='source_record_digest':
                    altered['legal_authority_universe']['second_layer_derivation']['second_layer_rows'][0]['inherited_source_record_digest']=value
                    altered['strategy_six_questions']['second_layer_derivation']['second_layer_rows'][0]['inherited_source_record_digest']=value
                with self.assertRaisesRegex(AssertionError,'signed branch borrowed'):
                    law.verify(altered)

    def test_4_all_three_domains_and_five_stages_return_original_source(self):
        _,out=synthetic(breach=True,prohibition_candidate=True)
        original=out['origin_master_action_ledger']['actions'][0]
        for route in out['responsibility_ledger']:
            for stage in [route]+[route['trace'][s] for s in law.STAGES]:
                self.assertEqual(stage['signed_origin_actor_ids'],original['actor_ids'])
                self.assertEqual(stage['signed_origin_occurred_at'],original['occurred_at'])
                self.assertEqual(stage['signed_origin_source_root'],original['source_root'])
                self.assertEqual(stage['signed_origin_source_record_digest'],original['source_record_digest'])
                self.assertEqual(stage['signed_second_layer_inherited_digest'],original['source_record_digest'])
                self.assertEqual(stage['signed_second_layer_evidence_refs'],original['evidence_refs'])

    def test_5_mutating_any_stage_cannot_change_event_actor_time_or_source(self):
        _,out=synthetic(breach=True,prohibition_candidate=True)
        for field,value,err in [
            ('signed_origin_actor_ids',['OUTSIDER'],'signed branch lost'),
            ('signed_origin_occurred_at','2027-01-01','signed branch lost'),
            ('signed_origin_source_root','FRAUD_SOURCE','signed branch lost'),
            ('signed_origin_source_record_digest','FRAUD_HASH','signed branch lost'),
            ('signed_second_layer_inherited_digest','FRAUD_HASH','second-layer disappeared'),
            ('signed_second_layer_evidence_refs',['FRAUD_DOC'],'second-layer disappeared')]:
            with self.subTest(field=field):
                changed=copy.deepcopy(out)
                changed['responsibility_ledger'][0]['trace']['final_output'][field]=value
                with self.assertRaisesRegex(AssertionError,err):law.verify(changed)

    def test_7_official_closed_case_multi_capacity_has_no_implementer_loss(self):
        import test_guiding_complex_cross_liability as published_guide
        import continuity_conductor
        result=continuity_conductor.run_unified_case(published_guide.get())
        master={a['record_id']:a for a in result['origin_master_action_ledger']['actions']}
        origin={a['record_id']:a for a in result['all_participant_actor_root']['actions']}
        self.assertIn('implementer',origin['09']['capacities'])
        self.assertEqual(master['09']['capacity_relations'],origin['09']['capacities'])
        self.assertEqual(set(master['09']['actor_ids']),set(origin['09']['capacities'].values()))
        self.assertTrue(engine.verify_core_zero(result)['verified'])

    def test_8_unknown_legal_candidate_does_not_equal_proved_crime(self):
        _,result=synthetic(prohibition_candidate=True)
        family=result['legal_authority_universe']['signed_origin_derivation']['same_fact_families'][0]
        self.assertFalse(family['criminal_inquiry_open'])
        row=result['legal_authority_universe']['signed_origin_derivation']['branch_rows'][0]
        self.assertEqual(row['signed_branch'],'POSITIVE_PLUS_ONE_OPEN')
        self.assertTrue(row['event_prohibition_norm_candidates'])
        self.assertTrue(row['norm_candidates_are_not_breach_proof'])
        self.assertEqual({r['domain'] for r in result['responsibility_ledger']},set(law.DOMAINS))

if __name__=='__main__':unittest.main()
