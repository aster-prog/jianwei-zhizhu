"""Synthetic only: cross-file anomaly priority without inventing any criminal guilt.

No private case facts, names, or source excerpts are included in this release.
"""
import copy
import json
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import live_engine
import anomaly_parasitic_conduction as parasite


def fixture():
    records=[
      ('A1','2031-01-02','PERSON_A','CASE-A','F9911温室灌溉设备合作协议订立，投资款对应持股和退出机制'),
      ('A2','2031-02-12','PERSON_A','CASE-A','F9911灌溉设备项目成交，PERSON_A发送成交通知并参加现场交接'),
      ('A3','2031-03-03','PERSON_A','CASE-A','F9911起诉状提出项目未取得、合作目的不能实现，要求退还投资款'),
      ('A4','2031-03-08','PERSON_A','CASE-A','F9911一方要求追加未成年人，理由是设备押金经过其账户'),
      ('A5','2031-03-22','PERSON_B','CASE-A','F9911会谈退款协调、撤诉协调并提议权益承接'),
      ('A6','2031-05-04','COURT_C','CASE-A','F9911法院作出财产保全裁定，冻结一笔设备保证金'),
      ('A7','2031-06-09','COURT_C','CASE-A','F9911作出准许撤诉裁定'),
      ('A8','2031-06-09','COURT_C','CASE-A','F9911另作移送管辖裁定，称无管辖权'),
      ('A9','2031-07-07','CORP_D','CASE-B','F9911撤诉之后解除保全申请，但长期未及时解除'),
      ('A10','2031-08-05','EMP_E','CASE-C','F9911灌溉设备供货合同，供货签收后结算'),
      ('A11','2031-09-11','PARTY_F','CASE-D','F9911后诉以仓管转述为据，提出第三方公司曾确认供货签收'),
      ('A12','2031-09-19','PARTY_F','CASE-D','F9911另次答辩称从未与该供应方直接联系、未见交接单'),
      ('A13','2031-11-01','PARTY_F','CASE-D','F9911撤回对设备租赁方的起诉'),
      ('A14','2032-01-14','WAREHOUSE_G','CASE-E','F9911仓储方发出腾退通知并实施财产接管'),
    ]
    grouped={}
    for rid,day,person,case,desc in records:
        grouped.setdefault(case,[]).append({'record_id':rid,'actor_id':person,
            'occurred_at':day,'source_ref':'SYNTH-'+rid,
            'underlying_asset_id':'SYNTH-ASSET-9911','description':desc})
    grouped['UNRELATED']=[{'record_id':'OTHER','actor_id':'PERSON_X',
       'occurred_at':'2031-02-12','source_ref':'SYNTH-OTHER',
       'underlying_asset_id':'SYNTH-ASSET-UNRELATED',
       'description':'某别案成交通知书和项目未取得以及退还投资款'}]
    return {'claim':'调查已知项目、诉请转换、未成年人连带责任及后续程序矛盾，保留三种法律责任',
       'case_type':'民事与刑事交叉','case_id':'SYNTH-F9911',
       'official_article_fetch_limit':0,'offline_statutory_review':True,
       'case_family':{'cases':[{'case_id':key,'participant_actions':value} for key,value in grouped.items()]}}


class ParasiticConduction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=fixture();cls.out=live_engine.run_unified_case(cls.source)
        cls.derived=cls.out['anomaly_parasitic_conduction']

    def test_all_salient_anomalies_are_linked(self):
        types={x['relation_type'] for x in self.derived['traces']}
        for name in ('KNOWN_PROJECT_VS_NONACQUISITION','INVESTMENT_VS_IMMEDIATE_DEBT',
                     'CLAIM_TO_MINOR_EXPANSION','EXPANSION_TO_PRESERVATION',
                     'PREFREEZE_COORDINATION','TRANSFER_WITHDRAWAL_SAME_DAY',
                     'PRESERVATION_TO_RELEASE','PERFORMANCE_TO_LATER_ATTRIBUTION',
                     'ATTRIBUTION_AND_CONTRARY_RECORD','PERFORMANCE_TO_LATER_CONTROL'):
            self.assertIn(name,types)
        # New hypothesis isn't a factual verdict or a new crime record.
        self.assertTrue(all(x['flags']['proof_state']=='ANOMALY_INQUIRY_NOT_ESTABLISHED_OFFENSE'
            for x in self.derived['traces']))

    def test_undirected_link_cannot_prove_knowledge_or_conspiracy(self):
        row=next(x for x in self.derived['traces']
            if x['relation_type']=='KNOWN_PROJECT_VS_NONACQUISITION' and len(x['original_action_ids'])==2)
        self.assertEqual(row['flags']['actor_knowledge'],'SAME_VERIFIED_ACTOR_CONFLICT_TO_EXAMINE')
        self.assertTrue(row['weight']['not_a_finding_or_legal_proof_probability'])
        self.assertNotEqual(row['weight']['review_score'],100)
        self.assertEqual(row['flags']['chronology'],'BEFORE')

    def test_three_domains_and_five_stage_exact_path_conservation(self):
        for row in self.derived['traces']:
            paths=set().union(*map(set,row['existing_three_responsibility_paths'].values()))
            self.assertEqual(paths,set(row['existing_five_stage_path_ids']['final_output']))
            for stage in ('intake','fact_network','liability','strategy','final_output'):
                self.assertEqual(paths,set(row['existing_five_stage_path_ids'][stage]))
            self.assertTrue(paths.issubset({p['path_id'] for p in self.out['responsibility_ledger']}))
        self.assertEqual(self.derived['original_action_count_unchanged'],15)
        self.assertEqual(self.derived['original_route_count_unchanged'],len(self.out['responsibility_ledger']))

    def test_same_day_not_fabricated_order(self):
        z=[r for r in self.derived['traces'] if r['relation_type']=='TRANSFER_WITHDRAWAL_SAME_DAY']
        self.assertEqual(len(z),1)
        self.assertEqual(z[0]['flags']['chronology'],'SAME_DAY_NO_ORDER')

    def test_single_report_not_repeated_as_independent_two_event_proof(self):
        rows=[r for r in self.derived['traces'] if len(r['original_action_ids'])==1]
        self.assertTrue(rows)
        self.assertTrue(all(r['weight']['review_score']==1 for r in rows))
        self.assertTrue(all(r['flags']['same_source_independence_unproven'] for r in rows))

    def test_unrelated_item_stays_unlinked(self):
        master=self.out['origin_master_action_ledger']
        other=next(a['action_id'] for a in master['actions'] if a.get('record_id')=='OTHER')
        traces=[r for r in self.derived['traces'] if other in r['original_action_ids']]
        self.assertTrue(all(r['original_action_ids']==[other] for r in traces))

    def test_terminal_three_layers_and_tamper_failure(self):
        t=self.out['claimant_terminal_delivery']
        parasite.verify(self.out,t)
        first=next(z for z in t['tier1_exposed_prohibited_conduct_and_liability'] if z['anomaly_parasitic_trace_ids'])
        modified=copy.deepcopy(t);r=next(z for z in modified['tier1_exposed_prohibited_conduct_and_liability'] if z['action_id']==first['action_id']);r['anomaly_parasitic_trace_ids']=[]
        with self.assertRaisesRegex(AssertionError,'PARASITE_TIER1_TRACE_DROPPED'):
            parasite.verify(self.out,modified)
        modified=copy.deepcopy(t);modified['tier3_claimant_relief_and_structural_procedure']['anomaly_review_order']=[]
        with self.assertRaisesRegex(AssertionError,'PARASITE_TIER3_TRACE_DROPPED'):
            parasite.verify(self.out,modified)

    def test_root_and_dispositive_standard_unmodified(self):
        original=copy.deepcopy(self.out['origin_master_action_ledger'])
        t=copy.deepcopy(self.out['claimant_terminal_delivery'])
        parasite.verify(self.out,t)
        self.assertEqual(original,self.out['origin_master_action_ledger'])
        self.assertFalse(any('guilty' in str(r).lower() for r in self.derived['traces']))

    def test_explicit_text_project_anchor_is_lead_only(self):
        sample=fixture();sample['case_family']['cases'][2]['participant_actions'][0].pop('underlying_asset_id')
        out=live_engine.run_unified_case(sample)
        self.assertTrue(any(r['flags']['textual_project_anchor_is_not_proof']
             for r in out['anomaly_parasitic_conduction']['traces']))

if __name__=='__main__':unittest.main()
