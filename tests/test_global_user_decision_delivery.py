"""Global terminal must preserve all options; no supplied case selects a legal conclusion."""
import copy
import unittest

from test_dossier_responsibility_review import build,chain,observation,run,case_review,branch,assert_user_branches
from test_dossier_archive_review_main_controller import live

class GlobalDecision(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case=chain(build())
        chain(cls.case,'CIVIL_HEARING_NOTICE','SYN-HN','SYN-B2','2026-12-21')
        observation(cls.case,'SYSTEM_EXPORT','2026-12-20','系统导出失败')
        observation(cls.case,'LAWFUL_RESTRICTION','2026-12-19','依法限制另卷保存')
        observation(cls.case,'MANAGEMENT_ERROR','2026-12-25','发现后补齐')
        cls.result=run(cls.case);cls.term=cls.result['claimant_terminal_delivery'];cls.out=cls.term['user_decision_delivery']

    def test_actual_entry_all_three_responsibility_domains_all_ids(self):
        rows=[b for b in self.out['branches'] if b['family']=='EXACT_THREE_DOMAIN_PATH']
        self.assertEqual({b['source_record_identifiers']['path_id'] for b in rows},{r['path_id'] for r in self.result['responsibility_ledger']})
        self.assertEqual({b['domain'] for b in rows},{'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'})
        for b in rows:
            r=next(r for r in self.result['responsibility_ledger'] if r['path_id']==b['source_record_identifiers']['path_id'])
            self.assertEqual(b['original_actions'][0]['action_id'],r['event_id'])
            self.assertEqual(b['possible_effects_if_conditions_satisfied']['legal_effect'],r['legal_effect'])

    def test_all_law_routes_even_not_activated_and_every_offense(self):
        law=self.result['legal_authority_universe']
        actual=[b for b in self.out['branches'] if b['family']=='LAW_ROUTE_ALL_COVERAGE']
        self.assertEqual(len(actual),len(law['per_event_route_coverage']))
        self.assertTrue(any('NOT_ACTIVATED' in b['conditions_and_statutory_gates'].get('status','') for b in actual))
        all_offenses=[b for b in self.out['branches'] if b['family']=='ALL_CRIMINAL_OFFENSE_ELEMENTS']
        self.assertEqual({b['source_record_identifiers']['hypothesis_id'] for b in all_offenses},{h['hypothesis_id'] for h in law['per_event_offense_hypotheses']})
        self.assertEqual(set(self.out['registered_element_inquiry_ids']),{e['inquiry_id'] for e in law['per_event_element_proof_matrix']})
        self.assertTrue(all('offense_element_reviews' in b['conditions_and_statutory_gates'] for b in all_offenses))

    def test_every_conditional_program_and_procedural_graph_edge(self):
        six=[b for b in self.out['branches'] if b['family']=='SIX_CONDITIONAL_PROGRAMS']
        self.assertEqual({b['source_record_identifiers']['request_id'] for b in six},{x['request_id'] for x in self.result['zero_origin_legal_and_six_route_conduction']['six_route_programs']})
        edges=[b for b in self.out['branches'] if b['family']=='DOCKET_CONDITIONAL_PROCEDURAL_EDGE']
        self.assertEqual(len(edges),sum(len(d['procedure_map']['edges']) for d in self.result['docket_procedure_intake']['dockets']))
        self.assertTrue(all('condition' in b['conditions_and_statutory_gates'] for b in edges))
        self.assertTrue(all('conditional_transition' in b['possible_effects_if_conditions_satisfied'] for b in edges))
        self.assertTrue(any(b['family']=='DYNAMIC_RIGHT_OPPORTUNITY' for b in self.out['branches']))
        self.assertTrue(any(b['family']=='ACTOR_DOMAIN_PURPOSE_HYPOTHESIS' for b in self.out['branches']))

    def test_nested_court_and_procedural_envelopes_each_actual_branch_preserved(self):
        s=self.result['strategy_six_questions']
        for family,source in (
            ('COURT_ORGANIZATION_AND_AUTHORITY_NODE',s['court_organization_and_authority_first']['nodes']),
            ('PARTY_PROCEDURAL_REVIEW_OPTION',s['preissue_litigation_attack']['claimant_first_attacks'])):
            rs=[b for b in self.out['branches'] if b['family']==family]
            self.assertEqual(len(rs),len(source))
            self.assertTrue(all(r['possible_path_or_choice'] for r in rs))
        hs=[b for b in self.out['branches'] if b['family']=='HISTORICAL_ACTOR_CHOICE_RECORD']
        self.assertEqual(len(hs),sum(len(v) for i in s['actor_procedure_choice_matrix'] for v in i['competing_side_choices'].values()))
        self.assertTrue(all(b['source_context']['not_a_new_user_choice'] and b['user_decision']['selected_branch_id'] is None for b in hs))

    def test_dossier_alternative_counterevidence_does_not_remove_direction_or_pattern(self):
        c=case_review(self.result);h=next(h for h in c['actor_purpose_hypotheses'] if h['batch_id']=='SYN-B1')
        assert_user_branches(self,h)
        pos=branch(h,'SELECTIVE_OMISSION_FAVORS_COUNTERPARTY')
        self.assertTrue({'SYSTEM_EXPORT','LAWFUL_RESTRICTION','MANAGEMENT_ERROR'}.issubset({x['kind'] for x in pos['counterevidence_or_conflicting_observations']}))
        self.assertTrue(c['continuous_directional_patterns'])
        for b in h['purpose_branch_map']['branches']:
            self.assertTrue(b['possible_rights_effects_if_premises_hold'])
            self.assertEqual(set(b['possible_responsibility_if_separate_elements_proved']),{'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'})
            self.assertTrue(b['possible_user_procedural_paths_not_executed'])
            self.assertTrue(b['behavior_time_authority_candidates'])

    def test_counterevidence_changes_branch_basis_not_set_or_decision(self):
        c=chain(build());first=case_review(run(c))['actor_purpose_hypotheses'][0]
        observation(c,'SYSTEM_EXPORT','2026-12-20','系统导出失败')
        second=case_review(run(c))['actor_purpose_hypotheses'][0]
        self.assertEqual([b['branch_id'] for b in first['purpose_branch_map']['branches']],[b['branch_id'] for b in second['purpose_branch_map']['branches']])
        self.assertEqual(first['purpose_branch_map']['decision'],second['purpose_branch_map']['decision'])
        a=branch(first,'SYSTEM_EXPORT_OR_RENUMBER');b=branch(second,'SYSTEM_EXPORT_OR_RENUMBER')
        self.assertNotEqual(a['supporting_or_relevant_observations'],b['supporting_or_relevant_observations'])
        self.assertEqual(a['decision'],b['decision'])

    def test_missing_actor_or_duty_never_drops_branch_or_allocates_path(self):
        r=run(build());c=case_review(r);self.assertFalse(c['actor_purpose_hypotheses'])
        self.assertTrue(c['unattributed_purpose_hypotheses'])
        u=c['unattributed_purpose_hypotheses'][0];assert_user_branches(self,u)
        self.assertIsNone(u['actor_id']);self.assertIsNone(u['selection_action'])
        for b in u['purpose_branch_map']['branches']:
            self.assertTrue(all(not k['existing_path_ids'] for k in b['possible_responsibility_if_separate_elements_proved'].values()))

    def test_both_effect_directions_present_without_preference(self):
        c=chain(build());observation(c,'DIRECTIONAL_EFFECT','2026-12-25','相对方无法核对本项',side='COUNTERPARTY')
        h=case_review(run(c))['actor_purpose_hypotheses'][0];assert_user_branches(self,h)
        for s in ('FAVORS_CLAIMANT','FAVORS_COUNTERPARTY'):
            b=branch(h,'SELECTIVE_OMISSION_'+s)
            self.assertTrue(any(x['direction']==s for x in b['supporting_or_relevant_observations']))
            self.assertTrue(any(x['direction']!=s and x['direction'] for x in b['counterevidence_or_conflicting_observations']))

    def test_no_model_decision_and_complete_source_digest(self):
        self.assertEqual(self.out['policy']['decision_owner'],'USER')
        self.assertFalse(self.result['pdf_structural_public_gate']['final_strategic_conclusion_authorized'])
        self.assertTrue(all(b['user_decision']==self.out['policy'] for b in self.out['branches']))
        self.assertFalse(any('priority' in b for b in self.term['tier3_claimant_relief_and_structural_procedure']['structural_pressure_candidates']))
        self.assertTrue(live._USER_DECISION.validate(self.case,self.result,self.term))

    def test_terminal_gate_rejects_selection_and_dropped_or_changed_branch(self):
        for mode in ('selected','deleted','modified','role_policy','missing_contract'):
            bad=dict(self.term);u=dict(self.out);bad['user_decision_delivery']=u
            if mode=='missing_contract':bad.pop('user_decision_delivery')
            elif mode=='role_policy':u['policy']={**u['policy'],'decision_owner':'MODEL'}
            else:
                bs=list(u['branches']);u['branches']=bs
                if mode=='deleted':bs.pop()
                elif mode=='selected':bs[0]={**bs[0],'user_decision':{**bs[0]['user_decision'],'selected_branch_id':bs[0]['branch_id']}}
                else:bs[0]={**bs[0],'possible_effects_if_conditions_satisfied':{'invented':'已经确认'} }
            with self.assertRaises(AssertionError):live.validate_claimant_terminal_delivery(self.case,self.result,bad)

    def test_terminal_gate_rejects_selected_dossier_subbranch_and_removed_local_map(self):
        for mode in ('choose','drop'):
            bad=dict(self.term);nav=copy.deepcopy(self.term['dossier_responsibility_navigation']);bad['dossier_responsibility_navigation']=nav
            p=nav['by_case'][0]['actor_purpose_hypotheses'][0]['purpose_branch_map']
            if mode=='choose':p['branches'][0]['decision']['selected_branch_id']=p['branches'][0]['branch_id']
            else:p['branches'].pop()
            with self.assertRaises(AssertionError):live.validate_claimant_terminal_delivery(self.case,self.result,bad)

    def test_terminal_gate_rejects_prior_navigation_or_procedural_option_tampering(self):
        bad=dict(self.term);d=copy.deepcopy(self.term['docket_navigation']);bad['docket_navigation']=d;d['dockets'].pop()
        with self.assertRaisesRegex(AssertionError,'GLOBAL_DECISION_PRIOR_NAVIGATION'):
            live.validate_claimant_terminal_delivery(self.case,self.result,bad)
        bad=dict(self.term);s=copy.deepcopy(self.term['tier3_claimant_relief_and_structural_procedure']);bad['tier3_claimant_relief_and_structural_procedure']=s
        s['structural_pressure_candidates'][0]['priority']='BEST'
        with self.assertRaisesRegex(AssertionError,'TERMINAL_STRUCTURAL_PATH'):
            live.validate_claimant_terminal_delivery(self.case,self.result,bad)

    def test_user_input_preferences_not_authority_or_selection(self):
        c=build();c['preferred_routes']=['UNIT_CIVIL']
        r=run(c);d=r['claimant_terminal_delivery']['user_decision_delivery']
        self.assertEqual(d['user_stated_preferences_as_input_only'],['UNIT_CIVIL'])
        self.assertIsNone(d['policy']['selected_branch_id'])
        self.assertEqual({b['domain'] for b in d['branches'] if b['family']=='EXACT_THREE_DOMAIN_PATH'},{'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'})

if __name__=='__main__':unittest.main()
