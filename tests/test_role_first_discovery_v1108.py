"""Role-first / open-ended related-case discovery / source-to-action neural regression.
All persons, projects, dates and claims below are SYNTHETIC test data.
"""
import sys,unittest
from pathlib import Path
from copy import deepcopy
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import choice_chain_core as core

class FakeCore:
    def __init__(self):self.invocations=0;self.case=None
    def run_unified_case(self,case):
        self.invocations+=1;self.case=case
        return {'neural_conduction':{'passed':True},'responsibility_ledger':[
            {'domain':d,'path_id':f'PATH:{d}'} for d in core.DOMAINS],
            'strategy_six_questions':{}}

def step(id,when,actor,kind,caseid):
    return {'record_id':id,'occurred_at':when,'actor_id':actor,'event_type':kind,'case_id':caseid,
            'original_verified':True,'source_ref':'synthetic:'+id,'source_root':'synthetic:'+id}

def sample():
    return {'claim':'先察原审职权、知悉另诉、复合违法及诉讼救济',
      'case_type':'民事','claimant_actor_id':'claimant','actors':{
         'judge':{'role':'审判员','position':'法官','source_ref':'synthetic:appointment'},
         'lawyer':{'role':'律师','source_ref':'synthetic:bar'},
         'claimant':{'role':'诉讼当事人'},
      },
      'case_family':{'project_id':'P123','origin_evidence_refs':['synthetic:contract'],
          'cases':[{'case_id':'TEST-C1','transaction_id':'T-007','actors':{
              'judge':{'role':'审判员'},'lawyer':{'role':'律师'}},
              'filing_choices':[step('l1','2025-09-01','lawyer','FILE_CLAIM','TEST-C1'),
                                step('k1','2025-09-03','lawyer','PRIOR_CASE_SERVICED','TEST-C1')],
              'original_procedure_records':[step('judgment','2025-11-01','judge','JUDGMENT','TEST-C1')]}]},
      'litigation_index':[
       {'case_id':'TEST-C2','transaction_id':'T-007','source_ref':'synthetic:register2',
         'actors':{'lawyer':{'role':'律师'}}},
       {'case_id':'UNRELATED-1','actors':{'lawyer':{'role':'律师'}},'source_ref':'synthetic:unrelated'},
       {'case_id':'UNRELATED-2','transaction_id':'DIFFERENT','source_ref':'synthetic:other'},
      ]}

class GateTests(unittest.TestCase):
    def test_role_duty_before_issue_even_without_events(self):
        case={'claim':'身份和职责审计','actors':{'judge':{'role':'审判员'}}}
        x=core.run_unified_case(case,existing_controller=FakeCore())
        p=x['early_role_duty_preconditions'];self.assertEqual(p['activation_stage'],'FIRST_BEFORE_EVENT_CLASSIFICATION')
        self.assertEqual(len(next(a for a in p['actors'] if a['actor_id']=='judge')['duties']),6)
        self.assertEqual(x['execution_order'][:2],['identify_every_person_and_human_action_before_procedure', 'role_duty_precondition_before_all_issues'])
    def test_known_actor_search_dynamic_more_than_four_cases(self):
        c=sample();c['litigation_index'] += [{'case_id':'TEST-C'+str(i),'transaction_id':'T-007',
             'source_ref':'synthetic:register:'+str(i)} for i in range(3,11)]
        x=core.run_unified_case(c,existing_controller=FakeCore())
        r=x['dynamic_actor_case_discovery'];self.assertEqual(len(r['attached_case_ids']),9)
        self.assertEqual(len(x['preissue_choice_conduction']['case_order_records']),10)
    def test_same_agent_only_is_not_proof_of_same_source(self):
        k=FakeCore();x=core.run_unified_case(sample(),existing_controller=k)
        found=x['dynamic_actor_case_discovery']
        self.assertIn('TEST-C2',found['attached_case_ids']);self.assertNotIn('UNRELATED-1',found['attached_case_ids'])
        candidate=next(r for r in found['candidates'] if r['case_id']=='UNRELATED-1')
        self.assertEqual(candidate['relation_status'],'ACTOR_ASSOCIATED_CHECK_COMMON_SOURCE')
        self.assertEqual(k.invocations,1)
    def test_anomaly_hits_both_criminal_and_supervision(self):
        c=sample()
        c['case_family']['cases'][0]['original_procedure_records'].append({
          **step('bad_decision','2025-11-02','judge','PROCEDURAL_DECISION','TEST-C1'),
          'abnormality':'未核实证据即限制质证','duty_notice_source':'synthetic:objection'})
        x=core.run_unified_case(c,existing_controller=FakeCore())
        hits=[a for a in x['automatic_norm_chains']['bindings'] if a['event_type']=='PROCEDURAL_DECISION' and a['actor_sector']=='JUDGE']
        self.assertEqual(len(hits),1)
        routes={a['route'] for a in hits[0]['law_routes']}
        self.assertTrue({'CRIMINAL_399_2','PUBLIC_SUPERVISION','PUBLIC_DISCIPLINE','COURT_ORGANIZATION'}<=routes)
        self.assertEqual(len(hits[0]['role_precondition_operator_ids']),6)
        self.assertFalse(hits[0]['liability_not_proved'] is False)
        final=next(a for a in x['strategy_six_questions']['norm_to_claimant_actions'] if a['binding_id']==hits[0]['binding_id'])
        self.assertTrue(final['claimant_action']);self.assertEqual(set(final['liability_path_ids_by_domain']),set(core.DOMAINS))
    def test_law_and_discpline_late_loss_fails(self):
        x=core.run_unified_case(sample(),existing_controller=FakeCore())
        f=next(a for a in x['strategy_six_questions']['norm_to_claimant_actions'] if a['law_routes'])
        f['law_routes']=[]
        with self.assertRaisesRegex(AssertionError,'law/evidence'):core.validate(x)
    def test_deleted_actor_operator_is_blocked(self):
        x=core.run_unified_case(sample(),existing_controller=FakeCore())
        x['early_role_duty_preconditions']['operator_ids'].pop()
        with self.assertRaisesRegex(AssertionError,'role duty precondition|operator'):core.validate(x)
    def test_deleted_final_action_is_blocked(self):
        x=core.run_unified_case(sample(),existing_controller=FakeCore())
        x['strategy_six_questions']['norm_to_claimant_actions'].pop()
        with self.assertRaisesRegex(AssertionError,'not transmitted'):core.validate(x)
    def test_news_never_becomes_norm_authority(self):
        c=sample();c['case_corpus']=[{'case_id':'PUBLIC-CASE','transaction_id':'T-007',
                 'source_ref':'https://www.people.com.cn/example'}]
        x=core.run_unified_case(c,existing_controller=FakeCore())
        for a in x['automatic_norm_chains']['bindings']:
            self.assertFalse(any('people.com.cn' in l['official_source'] or 'xinhuanet' in l['official_source'] for l in a['law_routes']))
    def test_original_role_but_no_criminal_presumption(self):
        x=core.run_unified_case(sample(),existing_controller=FakeCore())
        self.assertTrue(all(a['liability_not_proved'] for a in x['automatic_norm_chains']['bindings']))
        self.assertTrue(x['automatic_norm_chains']['no_automatic_criminal_or_disciplinary_finding'])
    def test_no_source_root_not_verified_by_case_index(self):
        c=sample();c['litigation_index']=[{'case_id':'OTHER-NO-SOURCE','transaction_id':'T-007'}]
        x=core.run_unified_case(c,existing_controller=FakeCore())
        cc=next(v for v in x['dynamic_actor_case_discovery']['candidates'] if v['case_id']=='OTHER-NO-SOURCE')
        self.assertTrue(cc['original_filing_record_required']);self.assertFalse(cc['discovery_evidence_refs'])
        self.assertNotIn('PROVEN',cc['relation_status'])
    def test_missing_legal_original_does_not_fake_charge(self):
        c=sample();c['case_family']['cases'][0]['actors']['judge']={'role':'审判员'}
        x=core.run_unified_case(c,existing_controller=FakeCore())
        self.assertTrue(all(a.get('legal_status')=='POSITION_AND_PERIOD_NEED_ORIGINALS' for a in x['early_role_duty_preconditions']['actors']))
    def test_five_and_more_identity_specific_corpus_safety(self):
        c=sample();c['litigation_index']=[{'case_id':f'NEWS-{i}','actors':{'lawyer':{'role':'律师'}}}
                                   for i in range(9)]
        x=core.run_unified_case(c,existing_controller=FakeCore())
        self.assertEqual(len(x['dynamic_actor_case_discovery']['attached_case_ids']),0)
        self.assertEqual(len(x['dynamic_actor_case_discovery']['candidates']),9)
    def test_source_record_role_activates_without_actor_registry(self):
        c={'claim':'核实法官责任与程序权利','case_family':{'cases':[{'case_id':'CASE-Y',
          'original_procedure_records':[{**step('a','2026-07-10','the_adjudicator','PROCEDURAL_DECISION','CASE-Y'),
          'professional_role':'审判员','abnormality':'质证机会不明'}]}]}}
        x=core.run_unified_case(c,existing_controller=FakeCore())
        a=next(x for x in x['early_role_duty_preconditions']['actors'] if x['actor_id']=='CASE-Y::the_adjudicator')
        self.assertEqual(a['sector'],'JUDGE')
        hit=next(x for x in x['automatic_norm_chains']['bindings'] if x['actor_id']==a['actor_id'])
        self.assertIn('CRIMINAL_399_2',hit['available_criminal_routes'])
    def test_specific_nonjudicial_public_role_links_governing_norms(self):
        c={'claim':'核职权与监督渠道','actors':{'prosecutor':{'role':'检察官'}},
           'case_family':{'cases':[{'case_id':'CASE-Z','actors':{'prosecutor':{'role':'检察官'}},
             'original_procedure_records':[{**step('x','2026-07-01','prosecutor','PROCEDURAL_DECISION','CASE-Z'),
                                         'abnormality':'原举报被无理由终止'}]}]}}
        x=core.run_unified_case(c,existing_controller=FakeCore())
        node=next(a for a in x['automatic_norm_chains']['bindings'] if a['actor_sector']=='PROCURATOR')
        routes={a['route'] for a in node['law_routes']}
        self.assertTrue({'PROCURATORATE_STATUTORY_COMPETENCE','PUBLIC_SUPERVISION','PUBLIC_DISCIPLINE'}<=routes)
    def test_crime_not_inferred_from_normal_official_event(self):
        c={'claim':'核合规开庭','actors':{'judge':{'role':'审判员'}},
           'case_family':{'cases':[{'case_id':'CASE-Z','actors':{'judge':{'role':'审判员'}},
             'original_procedure_records':[step('normal','2026-07-01','judge','COURT_ACCEPTANCE','CASE-Z')]}]}}
        x=core.run_unified_case(c,existing_controller=FakeCore())
        self.assertTrue(all(a['liability_not_proved'] for a in x['automatic_norm_chains']['bindings']))
        self.assertEqual(x['role_norm_terminal_gate']['scope_of_pass'],'TRANSMISSION_ONLY_NOT_FINDINGS')
    def test_professional_accountability_regulation_version_check_not_historically_assumed(self):
        c={'claim':'审查历史程序职权','actors':{'judge':{'role':'审判员'}},
           'case_family':{'cases':[{'case_id':'CASE-Z','actors':{'judge':{'role':'审判员'}},
             'original_procedure_records':[step('normal','2025-07-01','judge','PROCEDURAL_DECISION','CASE-Z')]}]}}
        x=core.run_unified_case(c,existing_controller=FakeCore())
        f=next(a for a in x['automatic_norm_chains']['bindings'] if a['actor_sector']=='JUDGE')
        ans=next(a for a in f['law_routes'] if a['route']=='COURT_OFFICIAL_DUTY_INQUIRY')
        self.assertIn('历史行为适用需核实',ans['version_required'])
if __name__=='__main__':unittest.main()
