"""Public synthetic anti-context-loss regression: chronology is not a reset gate."""
from __future__ import annotations
import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import choice_chain_core as core
import fact_temporal_context as context


def sample():
    return {'claim':'联合审查历次法律关系，不以程序、身份变更先行免除调查',
      'case_id':'SYNTHETIC_6_RESET','case_type':'民事',
      'offline_statutory_review':True,'official_article_fetch_limit':0,
      'case_family':{
        'identity_links':[{'canonical_actor_id':'VERIFIED_PERSON_Q',
            'identity_verified':True,'identity_evidence_refs':['PUBLIC:IDENTITY-Q'],
            'case_actor_ids':{'CASE-1':'Q-OLD','CASE-3':'Q-NEW'}}],
        'cases':[
          {'case_id':'CASE-1','participant_actions':[{
            'record_id':'EARLY','actor_id':'Q-OLD','occurred_at':'2022-01-05',
            'law_firm_id':'BRANCH-NORTH','organization_root_id':'ORG-ROOT',
            'engagement_id':'RET-OLD','underlying_asset_id':'PROPERTY-7',
            'represented_party_id':'CLIENT-P','engagement_end_at':'2022-08-15',
            'continuing_duties':[{'duty_name':'保密','duty_id':'DUTY-7',
                'survives_engagement_end':True,'source_refs':['PUBLIC:CONTRACT-1']}],
            'source_ref':'PUBLIC:ACT1','description':'旧代理人接受委托、阅知争议材料'}]},
          {'case_id':'CASE-2','participant_actions':[{
            'record_id':'NEW','actor_id':'OTHER','occurred_at':'2023-03-16',
            'law_firm_id':'BRANCH-SOUTH','organization_root_id':'ORG-ROOT',
            'underlying_asset_id':'PROPERTY-7','represented_party_id':'CLIENT-R',
            'source_ref':'PUBLIC:ACT2','description':'另一分所对方委托，提出相反诉请'}]},
          {'case_id':'CASE-3','participant_actions':[{
            'record_id':'LATER','actor_id':'Q-NEW','occurred_at':'2024-10-11',
            'law_firm_id':'FIRM-OTHER','underlying_asset_id':'PROPERTY-7',
            'prior_case_id':'CASE-1','prior_node_ids':['CASE-1::EARLY'],
            'source_ref':'PUBLIC:ACT3','description':'同人换单位后参与关联诉讼',
            'prohibited_conduct_alleged':True}]},
          {'case_id':'CASE-4','participant_actions':[{
            'record_id':'AFTER','actor_id':'COURT','occurred_at':'2025-02-15',
            'prior_case_id':'CASE-3','prior_node_ids':['CASE-3::LATER'],
            'underlying_asset_id':'PROPERTY-7','source_ref':'PUBLIC:ACT4',
            'description':'后续程序使用前案裁判材料'}]},
          {'case_id':'UNRELATED','participant_actions':[{
            'record_id':'OTHER','actor_id':'Q-OLD','occurred_at':'2023-03-16',
            'law_firm_id':'BRANCH-NORTH','organization_root_id':'ORG-ROOT',
            'underlying_asset_id':'PROPERTY-OTHER','source_ref':'PUBLIC:OTHER',
            'description':'不同实体事务、同名同编号但身份未经跨案核实'}]},
        ]}}


def unpack(value):
    root=core._participant_root(value)
    return root,root['real_world_fact_context_network'],{a['record_id']:a['action_id'] for a in root['actions']}

class SixNonResetTests(unittest.TestCase):
    def test_time_determines_sequence_not_extinguishment(self):
        root,net,ids=unpack(sample())
        self.assertEqual(root['actions'][0]['record_id'],'EARLY')
        self.assertEqual(context.relative('2022-01-05','2024-10-11'),'BEFORE')
        self.assertTrue(net['fact_context_rows'][0]['time_never_a_grouping_key'])
        self.assertIn('TIME',net['six_non_reset_gates'])

    def test_personal_memory_across_new_employer_with_verified_identity(self):
        root,net,ids=unpack(sample());q=net['personal_role_change_knowledge_inquiries']
        self.assertTrue(any(r['earlier_action_id']==ids['EARLY'] and r['later_action_id']==ids['LATER'] and
            r['canonical_actor_id']=='VERIFIED_PERSON_Q' for r in q))
        self.assertTrue(all(x['prior_knowledge_not_automatic_intent_or_later_involvement'] for x in q))
        self.assertFalse(any(ids['OTHER'] in (e['from_action_id'],e['to_action_id']) for e in net['fact_context_edges']))

    def test_parent_org_two_branches_conflict_raised_not_proven(self):
        root,net,ids=unpack(sample());z=net['organization_branch_continuity_inquiries']
        self.assertTrue(any({x['earlier_action_id'],x['later_action_id']}=={ids['EARLY'],ids['NEW']} for x in z))
        self.assertTrue(all(x['common_parent_not_proof_of_individual_information_transfer'] for x in z))
        self.assertTrue(any(e['relation_type']=='SAME_PARENT_ORGANIZATION_SAME_MATTER' for e in net['fact_context_edges']))

    def test_cross_procedure_explicit_source_survives_case_number_change(self):
        root,net,ids=unpack(sample());z=net['cross_procedure_fact_continuity_inquiries']
        self.assertTrue(any(x['prior_action_id']==ids['EARLY'] and x['subsequent_action_id']==ids['LATER'] for x in z))
        self.assertTrue(any(x['prior_action_id']==ids['LATER'] and x['subsequent_action_id']==ids['AFTER'] for x in z))
        self.assertTrue(all(x['case_link_not_proof_of_misconduct_or_personal_knowledge'] for x in z))

    def test_duty_end_not_equal_to_confidentiality_end(self):
        root,net,ids=unpack(sample());z=net['continuing_professional_duty_inquiries']
        self.assertTrue(any(x['origin_action_id']==ids['EARLY'] and x['later_action_id']==ids['NEW'] for x in z))
        self.assertFalse(any(x['later_action_id']==ids['LATER'] for x in z))  # new firm, not same retainer
        self.assertTrue(all(x['continuity_is_not_criminal_intent'] for x in z))

    def test_six_paths_conduct_into_signed_crime_scope_and_three_domain_routes(self):
        import authority_universe as law
        out=core.run_unified_case(sample());law.verify(out)
        root=out['origin_master_action_ledger'];ids={a['record_id']:a['action_id'] for a in root['actions']}
        families=out['legal_authority_universe']['signed_origin_derivation']['same_fact_families']
        ours=next(x for x in families if ids['EARLY'] in x['original_action_ids'])
        self.assertEqual(set(ours['original_action_ids']),{ids['EARLY'],ids['NEW'],ids['LATER'],ids['AFTER']})
        self.assertTrue(ours['criminal_inquiry_open'])
        self.assertTrue(ours['cross_person_joint_guilt_not_presumed'])
        self.assertNotIn(ids['OTHER'],ours['original_action_ids'])
        graph=root['real_world_fact_context_network'];edges=graph['by_action_edge_ids']
        for path in out['responsibility_ledger']:
            self.assertEqual(path['origin_fact_context_edges'],edges[path['event_id']])
            for stage in ('intake','fact_network','liability','strategy','final_output'):
                self.assertEqual(path['trace'][stage]['origin_fact_context_edges'],edges[path['event_id']])
        second=out['legal_authority_universe']['second_layer_derivation']['second_layer_rows']
        for row in second:self.assertEqual(row['inherited_fact_context_edge_ids'],edges[row['source_action_id']])

    def test_unverified_identity_and_org_lineage_cannot_create_history(self):
        c=sample();c['case_family']['identity_links'][0]['identity_verified']=False
        c['case_family']['cases'][1]['participant_actions'][0]['organization_root_id']='DIFFERENT'
        _,net,ids=unpack(c)
        self.assertFalse(any(x['later_action_id']==ids['LATER'] for x in net['personal_role_change_knowledge_inquiries']))
        self.assertFalse(net['organization_branch_continuity_inquiries'])
        self.assertTrue(net['cross_procedure_fact_continuity_inquiries'])

    def test_unresolved_source_reference_stays_as_lead(self):
        c=sample();item=c['case_family']['cases'][3]['participant_actions'][0]
        item['prior_node_ids']=['CASE-88::MISSING']
        _,net,ids=unpack(c)
        self.assertTrue(any(x['later_action_id']==ids['AFTER'] for x in net['ambiguous_cross_procedure_source_inquiries']))

    def test_recompute_detects_cross_procedure_and_personal_edge_tampering(self):
        root,net,ids=unpack(sample());copy_net=copy.deepcopy(net)
        copy_net['personal_role_change_knowledge_inquiries'].clear()
        with self.assertRaisesRegex(AssertionError,'0-root real-world'):
            context.verify(root,copy_net)
        tampered=copy.deepcopy(net);tampered['fact_context_edges']=[e for e in tampered['fact_context_edges'] if e['relation_type']!='EXPLICIT_CROSS_PROCEDURE_SOURCE_REFERENCE']
        with self.assertRaisesRegex(AssertionError,'0-root real-world'):
            context.verify(root,tampered)

if __name__=='__main__':unittest.main()

class CoordinationWithoutFourAnomalies(unittest.TestCase):
    def test_specific_coordination_lead_launches_hypothesis_without_four(self):
        import authority_universe as law
        data={'claim':'核查来源明确的协同线索，不要求先证明共同犯罪','case_id':'PUBLIC_JOINT_LEAD','case_type':'民事','offline_statutory_review':True,
          'official_article_fetch_limit':0,'participant_actions':[
            {'record_id':'SINGLE','actor_id':'A','occurred_at':'2025-02-01',
             'underlying_asset_id':'ASSET-ONE','coordination_indicator':'记录了相互传递信息的具体线索',
             'source_ref':'PUBLIC:SPECIFIC','description':'形成并提交一份材料'}]}
        out=core.run_unified_case(data);law.verify(out)
        families=out['legal_authority_universe']['signed_origin_derivation']['same_fact_families']
        self.assertEqual(len(families),1);f=families[0]
        self.assertEqual(f['independent_related_anomaly_count'],1)
        self.assertFalse(f['fourth_anomaly_joint_crime_audit_trigger'])
        self.assertFalse(f['direct_negative_action_ids'])
        self.assertTrue(f['reported_coordination_review_trigger'])
        self.assertTrue(f['criminal_inquiry_open'])
        self.assertTrue(f['hypotheses_by_statute'])
        self.assertTrue(f['cross_person_joint_guilt_not_presumed'])
        second=out['legal_authority_universe']['second_layer_derivation']['second_layer_rows'][0]
        self.assertTrue(second['reported_coordination_review_trigger'])
        self.assertEqual(second['second_layer_state'],'POSITIVE_TWO_ESCALATED_OFFENSE_AUDIT')
        for path in out['responsibility_ledger']:
            self.assertTrue(path['signed_second_layer_coordination_review_trigger'])
            for stage in ('intake','fact_network','liability','strategy','final_output'):
                self.assertTrue(path['trace'][stage]['signed_second_layer_coordination_review_trigger'])
        bad=copy.deepcopy(out)
        bad['origin_master_action_ledger']['actions'][0]['signed_origin_derivation']['reported_coordination_lead']=False
        with self.assertRaises(AssertionError):law.verify(bad)

    def test_unverified_identity_claim_still_has_investigation_lead(self):
        data=sample();data['case_family']['identity_links'][0]['identity_verified']=False
        root,net,_=unpack(data)
        self.assertTrue(net['unverified_cross_case_identity_inquiries'])
        inquiry=net['unverified_cross_case_identity_inquiries'][0]
        self.assertEqual(inquiry['claimed_canonical_actor_id'],'VERIFIED_PERSON_Q')
        self.assertTrue(inquiry['prior_knowledge_and_role_history_cannot_be_excluded_until_resolved'])
        self.assertTrue(inquiry['not_permitted_to_transfer_personal_guilt_or_canonical_id'])
        self.assertFalse(net['personal_role_change_knowledge_inquiries'])
