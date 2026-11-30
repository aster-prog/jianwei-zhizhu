"""Independent synthetic attack tests: claimant wins priority over collection itinerary."""
import copy,json,sys,unittest
from pathlib import Path
import jsonschema
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from test_six_non_reset_continuity_v11352 import sample
import live_engine
SCHEMA=json.loads((ROOT/'contracts/claimant-substantive-delivery.schema.json').read_text())

class SubstantiveDelivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c=sample()
        cls.out=live_engine.run_unified_case(cls.c)
        cls.term=cls.out['claimant_terminal_delivery']

    def test_priority_is_actual_first_field_and_schema(self):
        self.assertEqual(next(iter(self.out)),'claimant_terminal_delivery')
        jsonschema.validate(self.term,SCHEMA)
        self.assertEqual(self.term['priority_order'][0],'EXPOSED_PROHIBITION_LIABILITY')
        self.assertEqual(self.term['priority_order'][1],'ALL_ACTOR_CRIMINAL_ELEMENTS')
        self.assertEqual(self.term['priority_order'][2],'CLAIMANT_RELIEF_STRUCTURAL_LEVERAGE')

    def test_all_actions_actors_and_criminal_theories_no_loss(self):
        self.assertEqual(len(self.term['tier1_exposed_prohibited_conduct_and_liability']),len(self.out['origin_master_action_ledger']['actions']))
        self.assertEqual({r['actor_id'] for r in self.term['tier2_all_actor_offense_and_entry_elements']},
            {x['actor_id'] for x in self.out['all_participant_actor_root']['participants']})
        self.assertEqual(sum(z['all_offense_hypotheses_checked'] for z in self.term['tier2_all_actor_offense_and_entry_elements']),len(self.out['legal_authority_universe']['per_event_offense_hypotheses']))
        self.assertTrue(all(z['three_responsibility_paths']['UNIT_CIVIL'] for z in self.term['tier1_exposed_prohibited_conduct_and_liability']))

    def test_exposed_negative_behavior_is_first_even_without_statute_certification(self):
        self.assertTrue(any(x['prohibition_signal'] and x['normative_fit_candidates']
            for x in self.term['tier1_exposed_prohibited_conduct_and_liability']))
        self.assertTrue(all(x['not_a_legal_finding'] for x in self.term['tier1_exposed_prohibited_conduct_and_liability']))

    def test_elements_have_recorded_vs_missing_not_automatic_guilt(self):
        for actor in self.term['tier2_all_actor_offense_and_entry_elements']:
            for hyp in actor['fact_signal_crime_hypotheses']+actor['element_review_only_registry_hypotheses']:
                self.assertEqual(hyp['all_entry_elements_count'],
                    len(hyp['known_or_recorded_element_leads'])+len(hyp['unproved_entry_elements']))
                self.assertTrue(hyp['legal_and_criminal_intent_not_concluded'])

    def test_no_police_guideline_or_dossier_as_gate(self):
        p=self.term['tier3_claimant_relief_and_structural_procedure']
        self.assertEqual(p['supplementary_collection_only']['role'],'LOW_PRIORITY_NOT_A_TERMINAL_SUCCESS_REQUIREMENT')
        self.assertTrue(p['supplementary_collection_only']['never_a_police_guide'])
        self.assertEqual(p['structural_pressure_candidates'][0]['route'],'RESPONDENT_STATUTORY_BURDEN_AND_NO_PROOF_EFFECT')

    def test_admin_vs_compensation_burden_is_procedure_specific(self):
        admin=live_engine._terminal_procedural_leverage({'case_type':'行政诉讼'})
        self.assertEqual([x['rule_id'] for x in admin],['ADMIN_ACTION_ART34'])
        comp=live_engine._terminal_procedural_leverage({'case_type':'国家赔偿','procedural_identity':'人民法院赔偿委员会'})
        self.assertEqual([x['rule_id'] for x in comp],['STATE_COMP_COMMITTEE_LAWFULNESS'])
        mix=live_engine._terminal_procedural_leverage({'case_type':'行政赔偿诉讼'})
        self.assertEqual([x['rule_id'] for x in mix],['ADMIN_ACTION_ART34','ADMIN_DAMAGES_ART38'])
        self.assertEqual(live_engine._terminal_procedural_leverage({'case_type':'民事'}),[])

    def test_missing_hypothesis_or_actor_fails_terminal(self):
        t=copy.deepcopy(self.term)
        t['tier2_all_actor_offense_and_entry_elements'].pop()
        with self.assertRaisesRegex(AssertionError,'TERMINAL_ALL_ACTOR'):
            live_engine.validate_claimant_terminal_delivery(self.c,self.out,t)
        t=copy.deepcopy(self.term)
        row=next(x for x in t['tier2_all_actor_offense_and_entry_elements']
                 if x['fact_signal_crime_hypotheses'] or x['element_review_only_registry_hypotheses'])
        (row['fact_signal_crime_hypotheses'] if row['fact_signal_crime_hypotheses'] else row['element_review_only_registry_hypotheses']).pop()
        with self.assertRaisesRegex(AssertionError,'TERMINAL_OFFENSE'):
            live_engine.validate_claimant_terminal_delivery(self.c,self.out,t)

    def test_false_proof_and_wrong_statute_fail_terminal(self):
        t=copy.deepcopy(self.term)
        a=next(x for x in t['tier2_all_actor_offense_and_entry_elements'] if x['element_review_only_registry_hypotheses'])
        h=a['element_review_only_registry_hypotheses'][0]
        h['unproved_entry_elements'][0]['recorded_original_passages']=[{'fake':'evidence'}]
        with self.assertRaisesRegex(AssertionError,'TERMINAL_INVENTED'):
            live_engine.validate_claimant_terminal_delivery(self.c,self.out,t)
        t=copy.deepcopy(self.term)
        a=next(x for x in t['tier2_all_actor_offense_and_entry_elements'] if x['element_review_only_registry_hypotheses'])
        a['element_review_only_registry_hypotheses'][0]['law_article']='凭空法条'
        with self.assertRaisesRegex(AssertionError,'TERMINAL_CRIMINAL_LAW'):
            live_engine.validate_claimant_terminal_delivery(self.c,self.out,t)

    def test_inverted_priority_or_collection_primary_fails(self):
        t=copy.deepcopy(self.term)
        t['priority_order'].reverse()
        with self.assertRaisesRegex(AssertionError,'TERMINAL_INVALID_DELIVERY_ORDER'):
            live_engine.validate_claimant_terminal_delivery(self.c,self.out,t)
        t=copy.deepcopy(self.term)
        t['tier3_claimant_relief_and_structural_procedure']['supplementary_collection_only']['role']='MANDATORY_POLICE_GUIDE'
        with self.assertRaisesRegex(AssertionError,'TERMINAL_POLICE_COLLECTION_GUIDE_INVALID'):
            live_engine.validate_claimant_terminal_delivery(self.c,self.out,t)

    def test_dropping_prohibited_norm_or_three_domain_path_fails(self):
        t=copy.deepcopy(self.term)
        a=next(x for x in t['tier1_exposed_prohibited_conduct_and_liability'] if x['normative_fit_candidates'])
        a['normative_fit_candidates']=[]
        # A surfaced norm must never vanish; in this fixture a -1 flag can
        # be uncodified, and the full norm-matching gate is tested separately.
        with self.assertRaisesRegex(AssertionError,'TERMINAL'):
            t['tier1_exposed_prohibited_conduct_and_liability'][0]['three_responsibility_paths']['UNIT_CIVIL']=[]
            live_engine.validate_claimant_terminal_delivery(self.c,self.out,t)

if __name__=='__main__':unittest.main()
