"""Public synthetic case, no private case facts. Dates order events, legal relations connect them."""
import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import choice_chain_core as core
import fact_temporal_context as temporal


def synth():
    return {'claim':'核对同一机构跨案委托及持续义务，不推定犯罪',
      'case_id':'PUBLIC_SYNTHETIC', 'case_type':'民事', 'offline_statutory_review':True,
      'official_article_fetch_limit':0,
      'case_family':{'cases':[
        {'case_id':'FILE-A','participant_actions':[
          {'record_id':'A','actor_id':'LAWYER_1','occurred_at':'2024-08-01',
           'event_type':'ACCEPT_ENGAGEMENT','law_firm_id':'FIRM-ONE',
           'engagement_id':'RET-A','underlying_asset_id':'ASSET-S','represented_party_id':'CLIENT-X',
           'engagement_start_at':'2024-08-01','engagement_end_at':'2025-01-01',
           'continuing_duties':[{'duty_id':'NONDISCLOSURE','duty_name':'保密义务',
              'duty_holder_id':'FIRM-ONE','survives_engagement_end':True,
              'source_refs':['PUBLIC:MANDATE-RULE']}],
           'source_ref':'PUBLIC:A','description':'律师事务所接受甲方委托'}]},
        {'case_id':'FILE-B','participant_actions':[
          {'record_id':'B','actor_id':'LAWYER_2','occurred_at':'2025-04-18',
           'event_type':'ACCEPT_ENGAGEMENT','law_firm_id':'FIRM-ONE',
           'engagement_id':'RET-B','underlying_asset_id':'ASSET-S','represented_party_id':'CLIENT-Y',
           'source_ref':'PUBLIC:B','description':'同所另一律师后续代理争议财产相对方'}]},
        {'case_id':'FILE-C','participant_actions':[
          {'record_id':'C','actor_id':'LAWYER_3','occurred_at':'2025-08-06',
           'event_type':'PLEADING','law_firm_id':'FIRM-ONE','contract_id':'CONTRACT-2',
           'underlying_asset_id':'ASSET-S','represented_party_id':'CLIENT-X',
           'source_ref':'PUBLIC:C','description':'再后同所人员参加关联诉讼'}]},
        {'case_id':'UNRELATED','participant_actions':[
          {'record_id':'D','actor_id':'LAWYER_4','occurred_at':'2025-04-18',
           'law_firm_id':'FIRM-ONE','underlying_asset_id':'ASSET-T',
           'source_ref':'PUBLIC:D','description':'与争议无关另一事务'}]},
      ]}}

class ContinuityTests(unittest.TestCase):
    def test_same_asset_different_contracts_retainer_different_case_links(self):
        root=core._participant_root(synth());g=root['real_world_fact_context_network']
        ids={a['record_id']:a['action_id'] for a in root['actions']}
        for x in ('A','B','C'):
            self.assertTrue(g['by_action_edge_ids'][ids[x]])
        edges=g['fact_context_edges']
        self.assertTrue(any(e['relation_type']=='SAME_IDENTIFIED_TRANSACTION_CONTEXT' and ids['B'] in (e['from_action_id'],e['to_action_id']) for e in edges))
        self.assertTrue(any(e['relation_type']=='SAME_ORGANIZATION_SAME_MATTER_CROSS_CASE' for e in edges))
        for e in edges:
            self.assertNotIn(ids['D'],(e['from_action_id'],e['to_action_id']))
        a=next(r for r in g['fact_context_rows'] if r['action_id']==ids['C'])
        self.assertIn(['underlying_asset_id','ASSET-S'],a['relation_keys'])
        self.assertIn(['contract_id','CONTRACT-2'],a['relation_keys'])
        self.assertGreater(len(g['cross_case_professional_conflict_inquiries']),0)
        self.assertIn('CLIENT-Y',g['cross_case_professional_conflict_inquiries'][0]['client_ids'])

    def test_duty_survives_engagement_end_but_no_assumed_personal_knowledge(self):
        root=core._participant_root(synth());g=root['real_world_fact_context_network']
        ids={a['record_id']:a['action_id'] for a in root['actions']}
        duty=g['continuing_professional_duty_inquiries']
        self.assertEqual({x['later_action_id'] for x in duty},{ids['B'],ids['C']})
        self.assertTrue(all(x['professional_duty_may_outlast_retainer_without_auto_perpetuity'] for x in duty))
        self.assertTrue(all(x['duty_holder_and_access_to_information_not_presumed'] for x in duty))
        self.assertFalse(g['cross_case_professional_conflict_inquiries'][0]['same_firm_not_personal_knowledge_or_joint_offense'] is False)
        self.assertFalse(g['prior_agreement_knowledge_inquiries'])

    def test_duty_without_survival_basis_does_not_extend_after_termination(self):
        c=synth();c['case_family']['cases'][0]['participant_actions'][0]['continuing_duties'][0]['survives_engagement_end']=False
        g=core._participant_root(c)['real_world_fact_context_network']
        self.assertFalse(g['continuing_professional_duty_inquiries'])
        self.assertTrue(g['cross_case_professional_conflict_inquiries'])

    def test_temporal_precision_and_tampering(self):
        self.assertEqual(temporal.relative('2025-04','2025-04-18'),'SAME_OR_PRECISION_OVERLAP_NO_PROVEN_ORDER')
        root=core._participant_root(synth());g=copy.deepcopy(root['real_world_fact_context_network'])
        g['continuing_professional_duty_inquiries'][0]['duty']['survives_engagement_end_claimed']=False
        with self.assertRaises(AssertionError):temporal.verify(root,g)

    def test_criminal_hypothesis_inherits_related_acts_not_separate_case_dates(self):
        c=synth()
        # Specific allegation invites hypothesis inquiry, never automatic finding.
        c['case_family']['cases'][1]['participant_actions'][0]['prohibited_conduct_alleged']=True
        out=core.run_unified_case(c)
        signed=out['legal_authority_universe']['signed_origin_derivation']
        ids={a['record_id']:a['action_id'] for a in out['origin_master_action_ledger']['actions']}
        joint=next(f for f in signed['same_fact_families'] if ids['B'] in f['original_action_ids'])
        self.assertEqual(set(joint['original_action_ids']),{ids['A'],ids['B'],ids['C']})
        self.assertTrue(joint['criminal_inquiry_open'])
        self.assertTrue(joint['hypotheses_by_statute'])
        self.assertNotIn(ids['D'],joint['original_action_ids'])
        self.assertTrue(joint['cross_person_joint_guilt_not_presumed'])

    def test_flow_into_responsibility_and_law_branches(self):
        import authority_universe as law
        out=core.run_unified_case(synth())
        if 'legal_authority_universe' not in out:law.attach(synth(),out)
        law.verify(out)
        graph=out['real_world_fact_context_network']
        root=out['origin_master_action_ledger']
        self.assertEqual(root['real_world_fact_context_network'],graph)
        source={a['action_id']:a for a in root['actions']}
        for row in out['responsibility_ledger']:
            self.assertEqual(row['origin_fact_context_edges'],graph['by_action_edge_ids'][row['event_id']])
            self.assertIn(row['event_id'],source)
        self.assertTrue(graph['continuing_professional_duty_inquiries'])

if __name__=='__main__':unittest.main()
