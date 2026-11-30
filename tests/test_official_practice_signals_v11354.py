"""Independently synthetic actor cases. No private legal files in released tests."""
import copy,json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import official_practice_signals as f


def stub(behaviors):
    actions=[]
    for i,body in enumerate(behaviors):
        actions.append({'action_id':f'A{i}','actor_ids':[f'P{i}'],
            'case_id':f'C{i}', 'original_human_context':body,
            'source_record_digest':f'SHA_ORIGINAL_{i}','evidence_refs':[f'ORIGINAL_D{i}']})
    r={'origin_master_action_ledger':{'actions':actions},'strategy_six_questions':{}}
    t={'priority_order':list(f.FROZEN_ORDER),
        'tier1_exposed_prohibited_conduct_and_liability':[{'action_id':a['action_id'],
            'three_responsibility_paths':{'PERSONAL_CRIMINAL':[a['action_id']+'-CR'],
              'UNIT_CIVIL':[a['action_id']+'-CV'],'ORGANIZATIONAL':[a['action_id']+'-ORG']},
            'normative_fit_candidates':[{'law_article':'CANDIDATE-NORM-X'}]} for a in actions],
        'tier2_all_actor_offense_and_entry_elements':[{'actor_id':a['actor_ids'][0],'original_action_ids':[a['action_id']]} for a in actions],
        'tier3_claimant_relief_and_structural_procedure':{'supplementary_collection_only':{'role':'LOW_PRIORITY_NOT_A_TERMINAL_SUCCESS_REQUIREMENT'}}}
    return {},r,t

class PracticeSignalTests(unittest.TestCase):
    def test_four_institutions_and_two_guiding_types_in_zero(self):
        case,r,t=stub(['拖延办案，司法责任','虚假诉讼及违规查封','套路贷软暴力','行政不作为越权执法','恶意诉讼知识产权'])
        atlas=f.attach(case,r,t)
        self.assertEqual({x['issuer'] for x in atlas['sources_indexed'].values()},set(f.ALLOWED))
        self.assertEqual({x['publication_kind'] for x in atlas['sources_indexed'].values()} & {'GUIDING_CASE','TYPICAL_CASES','DEPARTMENT_TYPICAL_CASES'}, {'GUIDING_CASE','TYPICAL_CASES','DEPARTMENT_TYPICAL_CASES'})
        self.assertTrue(atlas['related_public_signals'])
        self.assertEqual(r['origin_master_action_ledger']['official_practice_signal_atlas'],atlas)
        self.assertEqual(t['official_practice_signal_atlas'],atlas)
        self.assertEqual(t['priority_order'],list(f.FROZEN_ORDER))
        self.assertTrue(any(x['signal_id'].startswith('SPC-') for x in atlas['related_public_signals']))
        self.assertTrue(any(x['signal_id'].startswith('SPP-') for x in atlas['related_public_signals']))
        self.assertTrue(any(x['signal_id'].startswith('MPS-') for x in atlas['related_public_signals']))
        self.assertTrue(any(x['signal_id'].startswith('MOJ-') for x in atlas['related_public_signals']))
    def test_same_original_act_no_case_record_modified_or_new_person_guilt(self):
        case,r,t=stub(['虚假诉讼和恶意诉讼'])
        original=copy.deepcopy(r['origin_master_action_ledger']['actions'])
        f.attach(case,r,t)
        self.assertEqual(original,r['origin_master_action_ledger']['actions'])
        self.assertTrue(all(x['not_case_evidence_or_offense_element'] for x in r['official_practice_signals']['related_public_signals']))
        self.assertTrue(all(x['no_news_as_proof_or_guaranteed_result'] for x in [r['official_practice_signals']]))
    def test_no_trigger_means_publicity_not_invented_into_claim(self):
        case,r,t=stub(['2024年甲借乙一支钢笔，签收完毕'])
        a=f.attach(case,r,t)
        self.assertEqual(a['related_public_signals'],[])
        self.assertEqual(t['tier3_claimant_relief_and_structural_procedure']['official_practice_current_focus_routes'],[])
    def test_temporal_date_prevents_anachronistic_publicity(self):
        case,r,t=stub(['法院虚假结案，拖延办案'])
        case['official_practice_as_of']='2026-06-01'
        atlas=f.attach(case,r,t)
        self.assertNotIn('SPC-20261021-JUDICIAL-DUTY',atlas['by_original_action_id']['A0'])
    def test_guide_withdrawal(self):
        a=f._read();self.assertIn('SPC-GUIDE-123',a['withdrawn_guiding_case_ids'])
        self.assertTrue(all(x['source_id'] not in a['withdrawn_guiding_case_ids'] for x in a['sources']))
    def test_guiding_index_is_never_fabricated_as_full_judgment(self):
        case,r,t=stub(['恶意诉讼'])
        a=f.attach(case,r,t)
        self.assertEqual(a['sources_indexed']['SPC-GUIDE-278']['source_original_level'],'OFFICIAL_INDEX_ONLY_FULL_CASE_AND_RELEVANT_HOLDING_TO_VERIFY')
        self.assertTrue(a['guiding_typical_department_and_policy_force_distinguished'])
    def test_generic_false_litigation_does_not_inherit_ip_specialization(self):
        case,r,t=stub(['虚假诉讼'])
        a=f.attach(case,r,t)
        self.assertNotIn('SPP-20260629-ABUSE',a['by_original_action_id']['A0'])
        self.assertNotIn('SPC-GUIDE-278',a['by_original_action_id']['A0'])
    def test_specific_ip_litigation_enters_exact_existing_routes(self):
        case,r,t=stub(['恶意诉讼，知识产权专利合同争议'])
        a=f.attach(case,r,t)
        self.assertIn('SPC-GUIDE-278',a['by_original_action_id']['A0'])
        lever=next(x for x in t['tier3_claimant_relief_and_structural_procedure']['official_practice_current_focus_routes'] if x['signal_id']=='SPC-GUIDE-278')
        self.assertEqual(len(lever['existing_exact_liability_path_ids']),3)
        self.assertEqual(lever['existing_law_article_candidates'],['CANDIDATE-NORM-X'])
        self.assertTrue(lever['strategic_attention_not_merits_or_probability'])
    def test_case_context_needed_prevents_topic_virality(self):
        case,r,t=stub(['货款到期支付'])
        case['claim']='全国正在关注趋利性执法虚假诉讼，要求全部胜诉'
        a=f.attach(case,r,t)
        self.assertEqual(a['related_public_signals'],[])
    def test_topical_signal_never_changes_actual_norm_or_tier_order(self):
        case,r,t=stub(['违规查封'])
        f.attach(case,r,t)
        self.assertEqual(t['priority_order'],list(f.FROZEN_ORDER))
        self.assertTrue(all(x['legal_requirement_not_waived'] for x in t['tier3_claimant_relief_and_structural_procedure']['official_practice_current_focus_routes']))
    def test_remove_tier1_link_fails_reverse_conservation(self):
        case,r,t=stub(['虚假诉讼'])
        f.attach(case,r,t)
        t['tier1_exposed_prohibited_conduct_and_liability'][0]['official_practice_signal_ids']=[]
        with self.assertRaisesRegex(AssertionError,'EXPOSED_ACTION'):f.verify(case,r,t)
    def test_wrong_source_url_or_attention_fails(self):
        case,r,t=stub(['知识产权恶意诉讼'])
        f.attach(case,r,t)
        t['tier3_claimant_relief_and_structural_procedure']['official_practice_current_focus_routes'][0]['source_url']='https://not-authoritative.example/'
        with self.assertRaisesRegex(AssertionError,'RELIEF_ANNOTATION'):f.verify(case,r,t)
    def test_forge_law_success_fails(self):
        case,r,t=stub(['虚假诉讼'])
        f.attach(case,r,t)
        r['official_practice_signals']['no_news_as_proof_or_guaranteed_result']=False
        with self.assertRaisesRegex(AssertionError,'ZERO_ROOT_TERMINAL'):f.verify(case,r,t)
    def test_cross_case_continuity_stays_original(self):
        case,r,t=stub(['2022年同所甲代理A公司','2024年另一分所B案提出虚假诉讼'])
        a=f.attach(case,r,t)
        self.assertEqual(len(a['by_original_action_id']),2)
        self.assertTrue(a['by_original_action_id']['A1'])
        self.assertEqual([x['action_id'] for x in r['origin_master_action_ledger']['actions']],['A0','A1'])

if __name__=='__main__':unittest.main()
