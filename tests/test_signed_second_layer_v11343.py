"""Synthetic criminal hypotheses; no client dossier or real adjudication."""
import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import authority_universe as law

D=law.DOMAINS
S=law.STAGES


def invented(n, *, negative=False, duplicate_carrier=False, unrelated_remedy=False, same_actor_remedy=False):
    case={'case_id':'FAKE','documents':[],'official_article_fetch_limit':0,
          'offline_statutory_review':True,
          'case_family':{'project_id':'SYNTHETIC_CONTRACT','asserted_same_transaction':True}}
    acts=[];paths=[]
    def add(i,body,actor='ALPHA',abnormal=None,date=None,source=None):
        aid=f'FAKE:A{i}'
        ref=source or f'SOURCE:{i}'
        domain_paths={d:[f'P:{aid}:{d}'] for d in D}
        acts.append({'action_id':aid,'case_id':'FAKE','actor_ids':[actor],
            'record_id':f'R{i}','occurred_at':date or f'2026-02-{i+1:02d}',
            'source_root':ref,'evidence_refs':[ref], 'original_human_context':body,
            'investigation_seed':{'reported_abnormality':abnormal},
            'responsibility_exact_path_ids_by_domain':copy.deepcopy(domain_paths)})
        for domain in D:
            paths.append({'path_id':domain_paths[domain][0],'event_id':aid,'domain':domain,
                          'trace':{stage:{} for stage in S}})
    if negative:add(0,'负责人伪造证据并提交。')
    for i in range(1,n+1):
        add(i,f'工作人员实施第{i}项异常程序选择。','ALPHA','程序异常待核',
            date='2026-02-10' if duplicate_carrier else None,
            source='SAME_SOURCE' if duplicate_carrier else None)
    if unrelated_remedy:add(20,'事后其他人返还款项并作出补救。','BETA',date='2026-04-01')
    if same_actor_remedy:add(21,'原行为人事后返还款项并作出补救。','ALPHA',date='2026-04-02')
    result={'origin_master_action_ledger':{'actions':acts,'connected_human_choice_network':{'edges':[]}},
            'responsibility_ledger':paths,'strategy_six_questions':{},
            'role_duty_obligation_audit':{'roles':[],'duty_ledger':[]},
            'role_sanction_feedback':{'actions':[]}}
    law.attach(case,result)
    law.verify(result)
    return result


class SignedSecondLayerConduction(unittest.TestCase):
    def test_plus_three_keeps_open_but_not_criminal_candidate(self):
        out=invented(3)
        self.assertEqual(len(out['legal_authority_universe']['per_event_candidates']),0)
        self.assertEqual(out['legal_authority_universe']['second_layer_derivation']['second_layer_rows'][0]['second_layer_state'],
                         'POSITIVE_TWO_OPEN_ACT_AND_ANOMALY_RELATIONS')

    def test_fourth_anomaly_generates_own_specific_crime_candidates(self):
        out=invented(4)
        net=out['legal_authority_universe']
        self.assertEqual(len(net['per_event_candidates']),4*12)
        self.assertTrue(all(c['derived_without_lexical_match'] for c in net['per_event_candidates']))
        for row in net['second_layer_derivation']['second_layer_rows']:
            self.assertEqual(row['second_layer_state'],'POSITIVE_TWO_ESCALATED_OFFENSE_AUDIT')
            self.assertEqual(len(row['legal_review_ids']),12)
            self.assertGreater(len(row['statutory_element_inquiry_ids']),12)
            self.assertEqual(len(row['exact_three_domain_paths']),3)

    def test_negative_enters_specific_criminal_review_without_four_signals(self):
        out=invented(0,negative=True)
        net=out['legal_authority_universe']
        row=net['second_layer_derivation']['second_layer_rows'][0]
        self.assertEqual(row['second_layer_state'],'NEGATIVE_TWO_CRIME_PROOF')
        self.assertTrue(any(r['origin_signed_branch']=='NEGATIVE_MINUS_ONE_SUSPECTED_BREACH'
                            for r in net['per_event_candidates']))

    def test_same_carrier_same_actor_same_time_different_words_not_four_independent_events(self):
        out=invented(4,duplicate_carrier=True)
        family=out['legal_authority_universe']['signed_origin_derivation']['same_fact_families'][0]
        self.assertEqual(family['independent_related_anomaly_count'],1)
        self.assertFalse(family['criminal_inquiry_open'])

    def test_different_actor_remedy_not_borrowed(self):
        out=invented(0,negative=True,unrelated_remedy=True)
        family=out['legal_authority_universe']['signed_origin_derivation']['same_fact_families'][0]
        self.assertEqual(len(family['remedial_and_concealment_subitems']),1)
        self.assertIsNone(family['remedial_and_concealment_subitems'][0]['parent_negative_action_id'])
        self.assertIn('UNLINKED',family['remedial_and_concealment_subitems'][0]['parent_link_state'])

    def test_same_actor_remedy_inherits_into_original_offense_and_five_stages(self):
        out=invented(0,negative=True,same_actor_remedy=True)
        root=out['legal_authority_universe']['second_layer_derivation']['second_layer_rows'][0]
        self.assertEqual([x['subitem_action_id'] for x in root['original_offense_related_subitems']],['FAKE:A21'])
        for route in out['responsibility_ledger']:
            if route['event_id']!='FAKE:A0':continue
            self.assertEqual(route['signed_second_layer_related_subitem_action_ids'],['FAKE:A21'])
            self.assertEqual(route['trace']['final_output']['signed_second_layer_related_subitem_action_ids'],['FAKE:A21'])
        tampered=copy.deepcopy(out)
        tampered['responsibility_ledger'][0]['trace']['final_output']['signed_second_layer_related_subitem_action_ids']=[]
        with self.assertRaisesRegex(AssertionError,'second-layer disappeared'):
            law.verify(tampered)

    def test_missing_second_layer_review_in_final_stage_fails(self):
        out=invented(4)
        target=out['responsibility_ledger'][0]['trace']['final_output']
        target['signed_second_layer_review_ids']=[]
        with self.assertRaisesRegex(AssertionError,'second-layer disappeared'):
            law.verify(out)

    def test_forged_second_layer_actor_or_elements_fails(self):
        out=invented(4)
        out['legal_authority_universe']['second_layer_derivation']['second_layer_rows'][0]['original_actor_ids']=['OTHER']
        out['strategy_six_questions']['second_layer_derivation']['second_layer_rows'][0]['original_actor_ids']=['OTHER']
        with self.assertRaisesRegex(AssertionError,'second-layer severed'):
            law.verify(out)

if __name__=='__main__':unittest.main()
