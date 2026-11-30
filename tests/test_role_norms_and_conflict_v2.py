import importlib.util
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('jwz_role_duty_v2',ROOT/'scripts/role_duty_engine.py')
duty=importlib.util.module_from_spec(spec)
spec.loader.exec_module(duty)


def c(position='现役军人',when='2025-06-01',behavior='现役军人张某组织搬走群众财物'):
    return {'claim':'追究个人刑事责任、单位民事责任、监督责任并争取返还赔偿',
      'actors':{'a1':{'name':'张某','position':position,'organization':'某解放军单位', 'position_evidence_refs':['military-id']}},
      'events':[{'id':'e1','actor':'a1','time':when,'description':behavior,'kind':'财物占有','evidence_refs':['video1']}],
      'documents':[{'doc_id':'video1'}]}


def liability():
    return {'responsibility_ledger':[{'path_id':f'path:{i}', 'event_id':'e1','domain':d}
       for i,d in enumerate(duty.DOMAINS)]}

class RoleNormDutyV2(unittest.TestCase):
    def test_active_soldier_autohooks_2025_norm_and_punishment(self):
        r=duty.audit(c(),liability())
        self.assertEqual(r['roles'][0]['sector'],'MILITARY')
        row=next(x for x in r['duty_ledger'] if x['operator']=='PROHIBITED_CONDUCT')
        norms=row['matched_normative_authorities']
        self.assertTrue(any(x['article']=='第一百零一条第（四）项' and x['authority_id']=='PLA_DISCIPLINE_2025' for x in norms))
        self.assertIn('返还',row['claimant_action']['request'])
        self.assertIn('赔偿',row['claimant_action']['request'])
        self.assertTrue(all(not x['duty_is_established'] for x in r['duty_ledger']))
        self.assertFalse(any(x['criminal_liability_established'] for x in r['duty_ledger']))
        self.assertEqual(set(row['liability_links']),set(duty.DOMAINS))

    def test_protection_duty_and_leadership_accountability(self):
        r=duty.audit(c(),liability())
        over=next(x for x in r['duty_ledger'] if x['operator']=='OVERSIGHT_DUTY')
        arts={v['article'] for v in over['matched_normative_authorities']}
        self.assertIn('第一百八十三条',arts)
        self.assertIn('第一百八十八条',arts)
        self.assertIn('首长',over['claimant_action']['request'])

    def test_2022_event_uses_2018_norm_not_current_as_if_then_valid(self):
        r=duty.audit(c(when='2022-03-01'),liability())
        norms=[v for x in r['duty_ledger'] for v in x['matched_normative_authorities']]
        self.assertTrue(any(x['authority_id']=='PLA_DISCIPLINE_2018' for x in norms))
        self.assertFalse(any(x['authority_id']=='PLA_DISCIPLINE_2025' for x in norms))

    def test_2025_first_effective_date(self):
        r=duty.audit(c(when='2025-04-01'),liability())
        norms=[v for x in r['duty_ledger'] for v in x['matched_normative_authorities']]
        self.assertTrue(any(x['authority_id']=='PLA_DISCIPLINE_2025' for x in norms))
        self.assertFalse(any(x['authority_id']=='PLA_DISCIPLINE_2018' for x in norms))

    def test_unknown_status_military_employer_cannot_prove_active(self):
        r=duty.audit(c(position='普通职员'),liability())
        self.assertEqual(r['roles'][0]['sector'],'MILITARY_AFFILIATED_UNVERIFIED')
        self.assertFalse(any(x['matched_normative_authorities'] for x in r['duty_ledger']))

    def test_veteran_not_active_serviceman(self):
        r=duty.audit(c(position='退役军人'),liability())
        self.assertNotEqual(r['roles'][0]['sector'],'MILITARY')
        self.assertFalse(any(x['matched_normative_authorities'] for x in r['duty_ledger']))

    def test_actual_active_status_override_non_specific_post(self):
        data=c(position='班长')
        data['actors']['a1']['service_status']='现役军人'
        r=duty.audit(data,liability())
        self.assertEqual(r['roles'][0]['sector'],'MILITARY')
        self.assertTrue(any(x['matched_normative_authorities'] for x in r['duty_ledger']))

    def test_original_text_adjacent_military_identity(self):
        data=c()
        data['actors']['a1'].pop('position')
        r=duty.audit(data,liability())
        self.assertEqual(r['roles'][0]['position'],'现役军人')
        self.assertEqual(r['roles'][0]['sector'],'MILITARY')

    def test_role_conflict_causes_causal_review_not_only_notation(self):
        data=c()
        data['actors']['a1']['recorded_at']='2023-01-01'
        data['role_records']=[{'actor_id':'a1','position':'普通职员',
          'recorded_at':'2025-10-01','evidence_refs':['after1']}]
        r=duty.audit(data,liability())
        item=r['role_conflict_causal_audit'][0]
        self.assertTrue(item['why_change_requires_inquiry'])
        self.assertTrue(any('单位' in t for t in item['interest_direction_hypotheses']))
        self.assertEqual(item['concealment_or_misrepresentation'],'HYPOTHESIS_NOT_PROVED')
        self.assertEqual(item['earlier']['position'],'现役军人')
        self.assertEqual(item['later']['position'],'普通职员')

    def test_different_valid_appointment_dates_are_not_assumed_deceptive(self):
        data=c()
        data['actors']['a1']['position_start']='2020-01-01'
        data['role_records']=[{'actor_id':'a1','position':'副营长',
            'effective_at':'2025-02-01','recorded_at':'2025-02-03'}]
        r=duty.audit(data,liability())
        self.assertEqual(r['role_conflict_causal_audit'][0]['chronology_status'],
            'POSSIBLE_LEGITIMATE_SUCCESSION_NEEDS_APPOINTMENT_DOCUMENTS')

    def test_changed_explanation_of_same_issue_triggers_consequence_audit(self):
        data=c()
        data['events'][0]['issue_id']='property-1'
        data['events'][0]['asserted_fact']='张某组织人员现场占有财物'
        data['behavior_statements']=[{'id':'s2','actor_id':'a1','issue_id':'property-1',
           'statement':'张某没有组织人员，行为与单位无关','recorded_at':'2026-01-01',
           'evidence_refs':['signed-later']}]
        r=duty.audit(data,liability())
        b=r['behavior_explanation_causal_audit'][0]
        self.assertEqual(b['earlier']['issue_id'],'property-1')
        self.assertIn('单位',str(b['benefit_liability_causality']))
        self.assertEqual(b['possible_concealment'],'UNPROVEN_HYPOTHESIS_REQUIRING_EVIDENCE')
        self.assertIn('原始记录',b['claimant_relief_first'])

    def test_no_artificial_behavior_contradiction_across_different_subjects(self):
        data=c()
        data['events'][0]['issue_id']='property-1'
        data['events'][0]['asserted_fact']='占有财物'
        data['behavior_statements']=[{'id':'s2','actor_id':'a1','issue_id':'property-2',
                                     'statement':'未占有财物','recorded_at':'2026-01-01'}]
        self.assertFalse(duty.audit(data,liability())['behavior_explanation_causal_audit'])

    def test_judge_duty_finds_active_rights_duty_not_automatic_offense(self):
        data=c(position='审判员',behavior='未给予当事人质证和辩论机会')
        data['actors']['a1']['organization']='某中级人民法院'
        r=duty.audit(data,liability())
        a=next(x for x in r['duty_ledger'] if x['operator']=='AFFIRMATIVE_DUTY')
        self.assertTrue(any(x['article']=='第十条第（三）项' for x in a['matched_normative_authorities']))
        self.assertFalse(a['criminal_liability_established'])

    def test_public_official_and_doctor_have_distinct_laws(self):
        for position,org,authority in [('公务员','区政府','PRC_PUBLIC_2020'),('执业医师','医院','PRC_PHYSICIAN_2021')]:
            data=c(position=position,behavior='未及时履行法定职责')
            data['actors']['a1']['organization']=org
            r=duty.audit(data,liability())
            norms=[x['authority_id'] for item in r['duty_ledger'] for x in item['matched_normative_authorities']]
            self.assertIn(authority,norms)

    def test_private_citizen_cannot_be_forced_to_prove_public_permission(self):
        data=c(position='现役军人')
        r=duty.audit(data,liability())
        for item in r['duty_ledger']:
            self.assertTrue(item['public_power_permission_audit']['private_citizens_have_no_general_permission_precondition'])

if __name__=='__main__':unittest.main()

# Append new tests to the class before its main guard is unavailable here;
# use a second discovered test class to exercise dual-role relationships.
class MultiRoleRegressions(unittest.TestCase):
    def test_military_hospital_civilian_doctor_only_physician_statute(self):
        data=c(position='执业医师')
        data['actors']['a1']['organization']='某解放军总医院'
        r=duty.audit(data,liability())
        self.assertEqual(r['roles'][0]['sector'],'MEDICAL')
        ids=[x['authority_id'] for row in r['duty_ledger'] for x in row['matched_normative_authorities']]
        self.assertIn('PRC_PHYSICIAN_2021',ids)
        self.assertNotIn('PLA_DISCIPLINE_2025',ids)

    def test_active_military_clinician_preserves_both_norms(self):
        data=c(position='执业医师')
        data['actors']['a1']['organization']='某解放军总医院'
        data['actors']['a1']['service_status']='现役军人'
        r=duty.audit(data,liability())
        self.assertEqual(r['roles'][0]['sector'],'MILITARY')
        ids=[x['authority_id'] for row in r['duty_ledger'] for x in row['matched_normative_authorities']]
        self.assertIn('PRC_PHYSICIAN_2021',ids)
        self.assertIn('PLA_DISCIPLINE_2025',ids)

class TerminalAuthorityHandoff(unittest.TestCase):
    def test_official_military_norm_and_revision_reach_final_strategy(self):
        from tempfile import TemporaryDirectory
        from shutil import copy2
        with TemporaryDirectory() as folder:
            td=Path(folder)
            (td/'scripts').mkdir()
            (td/'schemas').mkdir()
            (td/'rules').mkdir()
            for name in ('foreign_litigation.py','role_duty_engine.py','role_normative_rules.py'):
                copy2(ROOT/'scripts'/name,td/'scripts'/name)
            copy2(ROOT/'schemas'/'role_duty.schema.json',td/'schemas'/'role_duty.schema.json')
            copy2(ROOT/'rules'/'role_norm_registry.json',td/'rules'/'role_norm_registry.json')
            (td/'scripts'/'responsibility_contract.py').write_text('''
def run_unified_case(case):
  return {'responsibility_ledger':[{'path_id':f'p{i}','event_id':'e1','domain':d} for i,d in enumerate(('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'))],
     'strategy_six_questions':{'action_owner_target_document_deadline_status':[]},
     'foreign_litigation':{'claimant_procedural_rights_first':[]}}
def validate_contract(data):
 assert data['role_duty_handoff_audit']['all_exact_event_links_transmitted']
''',encoding='utf8')
            spec=importlib.util.spec_from_file_location('jwz_foreign_v2',td/'scripts'/'foreign_litigation.py')
            mod=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            data=c()
            data['actors']['a1']['recorded_at']='2024-01-01'
            data['role_records']=[{'actor_id':'a1','position':'普通职员','recorded_at':'2026-01-01'}]
            data['events'][0].update({'issue_id':'taking-property','asserted_fact':'我组织拿走财物'})
            data['behavior_statements']=[{'actor_id':'a1','issue_id':'taking-property','statement':'我与此事无关','recorded_at':'2026-01-02'}]
            out=mod.run_unified_case(data)
            r=out['strategy_six_questions']
            self.assertTrue(any(any(x['article']=='第一百零一条第（四）项' for x in item['matched_normative_authorities']) for item in r['role_duty_claimant_rights_first']))
            self.assertEqual(len(r['role_behavior_revision_claimant_attacks']),2)
            self.assertTrue(all(item['concealment_not_presumed'] for item in r['role_behavior_revision_claimant_attacks']))
            self.assertTrue(all(item.get('role_duty_operator_refs') for item in out['responsibility_ledger']))
