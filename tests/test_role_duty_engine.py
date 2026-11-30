import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest

ROOT = Path(__file__).resolve().parents[1]
path = ROOT/'scripts'/'role_duty_engine.py'
spec=importlib.util.spec_from_file_location('jwz_duty', path)
duty=importlib.util.module_from_spec(spec)
spec.loader.exec_module(duty)


def case(position='副院长', org='某医学院附属医院'):
    return {'claim':'依法追究具体行为人及单位的相应责任',
        'actors':{'a1':{'name':'王某','position':position,'organization':org,'identity_evidence_refs':['h1']}},
        'events':[{'id':'e1','actor':'a1','time':'2022-02-01','kind':'组织行为',
            'description':'单位人员组织实施占有争议财产行为','evidence_refs':['video1']}],
        'documents':[{'doc_id':'video1'}]}


def mock_liability():
    domains=['PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL']
    return {'responsibility_ledger':[{'path_id':f'p{i}', 'event_id':'e1', 'domain':d} for i,d in enumerate(domains)]}


class RoleDutyTest(unittest.TestCase):
    def test_position_automatically_opens_six_duty_operators(self):
        result=duty.audit(case(),mock_liability())
        self.assertEqual(result['status'],'ACTIVATED')
        self.assertEqual(len(result['duty_ledger']),6)
        self.assertEqual(result['roles'][0]['sector'],'MEDICAL')
        self.assertTrue(all(row['claimant_action']['request'] for row in result['duty_ledger']))
        self.assertTrue(all(row['event_ids'] if 'event_ids' in row else row['actual_event_ids'] for row in result['duty_ledger']))

    def test_title_alone_does_not_prove_guilt_or_statutory_breach(self):
        result=duty.audit(case(),mock_liability())
        self.assertTrue(all(not x['duty_is_established'] for x in result['duty_ledger']))
        self.assertTrue(all(not x['criminal_liability_established'] for x in result['duty_ledger']))
        self.assertFalse(any('刑法第三百九十九条' in ' '.join(x['applicable_law_candidates']) for x in result['duty_ledger']))

    def test_corporate_management_activates_active_statutory_obligations(self):
        r=duty.audit(case('总经理','某科技公司'),mock_liability())
        self.assertTrue(any('公司法第一百八十条' in ' '.join(x['applicable_law_candidates']) for x in r['duty_ledger']))
        self.assertFalse(any(x['duty_is_established'] for x in r['duty_ledger']))

    def test_court_role_invokes_correct_personal_statute_candidate(self):
        result=duty.audit(case('法官','某市中级人民法院'),mock_liability())
        self.assertEqual(result['roles'][0]['sector'],'JUDICIAL')
        self.assertTrue(any('刑法第三百九十九条' in ' '.join(x['applicable_law_candidates']) for x in result['duty_ledger']))
        self.assertFalse(any(x['criminal_liability_established'] for x in result['duty_ledger']))

    def test_ambiguous_vice_president_remains_pending(self):
        c=case(org='')
        self.assertIn(duty.audit(c,mock_liability())['roles'][0]['sector'], ('UNCERTAIN_INSTITUTION','MEDICAL'))
        self.assertEqual(duty.audit(c,mock_liability())['roles'][0]['sector'],'UNCERTAIN_INSTITUTION')

    def test_three_parallel_liabilities_all_receive_event_links(self):
        result=duty.audit(case(),mock_liability())
        for x in result['duty_ledger']:
            self.assertEqual(set(x['liability_links']),set(duty.DOMAINS))
            self.assertTrue(all(len(ids)==1 for ids in x['liability_links'].values()))

    def test_no_event_association_not_fabricated(self):
        c=case()
        c['events'][0]['actor']='another_employee'
        result=duty.audit(c,mock_liability())
        self.assertTrue(all(x['event_link_status']=='ACTOR_EVENT_ASSOCIATION_PENDING' for x in result['duty_ledger']))
        self.assertTrue(all(not ids for x in result['duty_ledger'] for ids in x['liability_links'].values()))

    def test_procedural_role_does_not_create_occupational_role(self):
        c=case()
        c['actors']={'a1': {'name':'某某','role':'被告'}}
        self.assertFalse(duty.audit(c,mock_liability())['duty_ledger'])

    def test_candidate_professional_knowledge_is_not_direct_mens_rea(self):
        result=duty.audit(case('医生','医院'),mock_liability())
        x=next(x for x in result['duty_ledger'] if x['operator']=='PROFESSIONAL_KNOWLEDGE')
        self.assertEqual(x['professional_knowledge_inference']['status'],'SUPPORTING_PROPOSITION_NOT_GUILT_FINDING')
        self.assertTrue(x['professional_knowledge_inference']['does_not_require_actor_confession'])

    def test_identifies_original_text_position_without_structured_title(self):
        c=case()
        c['actors']['a1'].pop('position')
        c['events'][0]['description']='被告单位副院长王某组织人员实施相关行为'
        d=duty.audit(c,mock_liability())
        self.assertEqual(d['roles'][0]['position'],'副院长')
        self.assertEqual(d['roles'][0]['position_status'],'NARRATIVE_TITLE_PENDING_CONFIRMATION')
        self.assertEqual(d['roles'][0]['event_ids'],['e1'])

    def test_position_only_in_second_actor_source_is_merged_not_lost(self):
        c=case()
        c['actors']={'a1':{'name':'王某'}}
        c['defendant']={'id':'a1','name':'王某','position':'副院长','organization':'医院'}
        result=duty.audit(c,mock_liability())
        self.assertEqual(len(result['roles']),1)
        self.assertEqual(result['roles'][0]['position'],'副院长')

    def test_conflicting_position_provenance_remains_visible(self):
        c=case()
        c['defendant']={'id':'a1','name':'王某','position':'经理'}
        result=duty.audit(c,mock_liability())
        self.assertIn('position',result['roles'][0]['identity_source_conflicts'])
        self.assertEqual(result['roles'][0]['position_status'],'CONFLICTING_POSITION_SOURCES_PENDING')

    def test_unrelated_title_not_attributed_to_another_person(self):
        c=case()
        c['actors']['a1'].pop('position')
        c['events'][0]['description']='单位副院长李某指挥，王某在场'
        self.assertFalse(duty.audit(c,mock_liability())['duty_ledger'])

    def test_adapter_delivers_action_ledger_to_strategy_in_all_domestic_cases(self):
        with TemporaryDirectory() as tmp:
            td=Path(tmp)
            (td/'scripts').mkdir()
            for name in ['foreign_litigation.py','role_duty_engine.py','role_normative_rules.py']:
                shutil.copy2(ROOT/'scripts'/name,td/'scripts'/name)
            (td/'rules').mkdir()
            shutil.copy2(ROOT/'rules'/'role_norm_registry.json',td/'rules'/'role_norm_registry.json')
            (td/'schemas').mkdir()
            shutil.copy2(ROOT/'schemas'/'role_duty.schema.json',td/'schemas'/'role_duty.schema.json')
            (td/'scripts'/'responsibility_contract.py').write_text('''CALLS=0\ndef run_unified_case(case):\n global CALLS\n CALLS+=1\n return {"responsibility_ledger":[{"path_id":"p1","event_id":"e1","domain":"PERSONAL_CRIMINAL"},{"path_id":"p2","event_id":"e1","domain":"UNIT_CIVIL"},{"path_id":"p3","event_id":"e1","domain":"ORGANIZATIONAL"}],"strategy_six_questions":{"action_owner_target_document_deadline_status":[]},"foreign_litigation":{"claimant_procedural_rights_first":[]}}\ndef validate_contract(out):\n assert out["role_duty_obligation_audit"]["duty_to_event_to_liability_trace_complete"]\n''',encoding='utf8')
            ps=importlib.util.spec_from_file_location('test_foreign_adapter',td/'scripts'/'foreign_litigation.py')
            mod=importlib.util.module_from_spec(ps);ps.loader.exec_module(mod)
            x=mod.run_unified_case(case())
            self.assertEqual(x['interregional_handoff_audit']['core_invocations'],1)
            self.assertEqual(x['interregional_handoff_audit']['occupation_duty_actions_delivered'],6)
            self.assertEqual(len(x['strategy_six_questions']['role_duty_claimant_rights_first']),6)
            self.assertEqual(len(x['strategy_six_questions']['action_owner_target_document_deadline_status']),6)
            self.assertTrue(x['role_duty_handoff_audit']['all_exact_event_links_transmitted'])
            for row in x['responsibility_ledger']:
                self.assertEqual(len(row['role_duty_operator_refs']),6)
                self.assertEqual(row['trace']['final_output']['role_duty_operator_ids'],row['role_duty_operator_refs'])

if __name__=='__main__': unittest.main()
