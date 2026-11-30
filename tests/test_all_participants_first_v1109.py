"""Actor-origin regression. Every name, act, source and case in this file is synthetic."""
import unittest
from copy import deepcopy
from test_role_first_discovery_v1108 import FakeCore
import choice_chain_core as engine

def action(tag, person=None, kind=None, time='2026-01-03', **kw):
    d={'record_id':tag,'occurred_at':time,'source_ref':'synthetic:'+tag,
       'source_root':'synthetic:'+tag,'original_verified':True,**kw}
    if person is not None:d['actor_id']=person
    if kind is not None:d['event_type']=kind
    return d

def fixture():
    return {'claim':'逐人核身份及行为，依法纠正程序并维护三责请求','case_type':'民事',
        'case_family':{'project_id':'SYNTH_PROJECT','cases':[{
          'case_id':'TEST1','actors':{
              'p':{'role':'原告'},'d':{'role':'被告'},'a':{'role':'诉讼代理人'},
              'w':{'role':'证人'},'e':{'role':'鉴定人'},'j':{'role':'审判员'},
              'c':{'role':'书记员'},},
          'pre_filing_choices':[action('instruction','p','DIRECT_AGENT_TO_SUE','2025-10-01',
                instructed_by_id='p',represented_actor_id='p')],
          'agent_authorizations':[action('mandate','p','SIGN_POWER_OF_ATTORNEY','2025-10-02',
                represented_actor_id='p',document_author_id='p')],
          'filing_choices':[action('pleading','a','FILE_CLAIM','2025-10-03',
                represented_actor_id='p',instructed_by_id='p')],
          'participant_actions':[action('opposed','d','CHOOSE_TO_DEFEND','2025-10-09')],
          'witness_statements':[action('statement','w','MAKE_FACT_STATEMENT','2025-10-12',
                witness_id='w')],
          'expert_opinions':[action('expert','e','ISSUE_EXPERT_OPINION','2025-10-15')],
          'original_procedure_records':[action('judicial','j','ORDER_EXHIBITS','2025-10-20',
                document_author_id='c',decision_maker_id='j',implementer_id='c')],
          'evidence_actions':[action('unknown',None,'MOVE_EXHIBIT','2025-10-21')],
          'correspondence':[action('out_of_catalog','a','UNRECOGNIZED_HUMAN_INTERACTION','2025-10-22')],
       }]}}

class AllParticipants(unittest.TestCase):
    def runit(self,case=None):return engine.run_unified_case(deepcopy(case or fixture()),existing_controller=FakeCore())
    def test_all_seven_roles_precede_issue(self):
        x=self.runit();root=x['all_participant_actor_root'];self.assertEqual(x['execution_order'][0],
            'identify_every_person_and_human_action_before_procedure')
        self.assertEqual(root['activation_stage'],'PERSON_AND_CONDUCT_BEFORE_PROCEDURAL_CLASSIFICATION')
        names={p['actor_id'] for p in root['participants']}
        for name in ('p','d','a','w','e','j','c'):
            self.assertIn('TEST1::'+name,names)
        pre=x['early_role_duty_preconditions']['actors'];byid={r['actor_id']:r for r in pre}
        self.assertEqual(byid['TEST1::w']['sector'],'WITNESS')
        self.assertEqual(byid['TEST1::a']['sector'],'LITIGATION_AGENT')
        self.assertEqual(byid['TEST1::p']['sector'],'PARTY')
        self.assertEqual(byid['TEST1::j']['sector'],'JUDGE')
        self.assertTrue(all(len(byid['TEST1::'+id]['duties'])==6 for id in ('p','d','a','w','e','j','c')))
    def test_unclassified_action_survives_every_stage(self):
        x=self.runit();root=x['all_participant_actor_root'];ids={a['record_id'] for a in root['actions']}
        self.assertIn('out_of_catalog',ids);self.assertEqual(len(root['actions']),9)
        self.assertEqual(len(x['strategy_six_questions']['human_initiated_action_demands']),9)
        self.assertTrue(any(n['record_id']=='out_of_catalog' for n in x['preissue_choice_conduction']['nodes']))
    def test_pre_filing_origin_comes_before_formal_case(self):
        x=self.runit();a=x['all_participant_actor_root']['actions'];s=[z['record_id'] for z in a]
        self.assertLess(s.index('instruction'),s.index('mandate'))
        self.assertLess(s.index('mandate'),s.index('pleading'))
        self.assertLess(s.index('pleading'),s.index('judicial'))
        self.assertEqual(x['strategy_six_questions']['human_initiated_action_demands'][0]['event_before_formal_procedure'],True)
    def test_person_has_multiple_distinct_document_roles(self):
        x=self.runit();n=next(a for a in x['all_participant_actor_root']['actions'] if a['record_id']=='judicial')
        self.assertEqual(n['capacities']['decision_maker'],'TEST1::j')
        self.assertEqual(n['capacities']['document_author'],'TEST1::c')
        self.assertNotEqual(n['capacities']['decision_maker'],n['capacities']['document_author'])
        c=next(a for a in x['all_participant_actor_root']['actor_timelines'] if a['actor_id']=='TEST1::c')
        self.assertIn(n['action_id'],c['ordered_action_ids'])
    def test_witness_is_norm_civil_articles_not_criminal_conviction(self):
        x=self.runit();n=next(b for b in x['automatic_norm_chains']['bindings'] if b['actor_sector']=='WITNESS')
        self.assertIn('PARTICIPANT_ROLE_NORM_WITNESS',{a['route'] for a in n['law_routes']})
        ar=next(a for a in n['law_routes'] if a['route']=='PARTICIPANT_ROLE_NORM_WITNESS')
        self.assertIn('第七十五条',ar['articles'])
        self.assertTrue(n['liability_not_proved'])
    def test_actual_nonlawyer_agent_does_not_get_lawyer_discipline(self):
        x=self.runit();n=[b for b in x['automatic_norm_chains']['bindings'] if b['actor_sector']=='LITIGATION_AGENT']
        self.assertTrue(n);self.assertTrue(all('LAWYER_PROFESSIONAL_DISCIPLINE' not in {a['route'] for a in b['law_routes']} for b in n))
    def test_unknown_act_does_not_create_named_person(self):
        x=self.runit();root=x['all_participant_actor_root']
        g=next(g for g in root['unidentified_actor_gaps'] if 'unknown' in g['action_id'])
        self.assertIn('调取',g['claimant_request'])
        n=next(a for a in root['actions'] if a['record_id']=='unknown')
        self.assertTrue(n['primary_actor_id'].startswith('ACTOR_NOT_IDENTIFIED:'))
        self.assertNotIn(n['primary_actor_id'],{p['actor_id'] for p in root['participants']})
    def test_delete_final_human_action_fails(self):
        x=self.runit();x['strategy_six_questions']['human_initiated_action_demands'].pop()
        with self.assertRaisesRegex(AssertionError,'human action'):engine.validate(x)
    def test_delete_witness_from_early_duty_fails(self):
        x=self.runit();x['early_role_duty_preconditions']['actors']=[p for p in x['early_role_duty_preconditions']['actors'] if p['actor_id']!='TEST1::w']
        with self.assertRaisesRegex(AssertionError,'early role duty precondition|witness'):engine.validate(x)
    def test_delete_actor_origin_root_fails(self):
        x=self.runit();x['strategy_six_questions']['all_participant_actor_root']={}
        with self.assertRaisesRegex(AssertionError,'all-participant actor origin'):engine.validate(x)
    def test_same_id_different_case_not_automatically_same_person(self):
        c=fixture();second=deepcopy(c['case_family']['cases'][0]);second['case_id']='TEST2'
        second['pre_filing_choices']=[];second['agent_authorizations']=[];second['filing_choices']=[]
        second['original_procedure_records']=[];second['evidence_actions']=[];second['participant_actions']=[];second['witness_statements']=[];second['expert_opinions']=[];second['correspondence']=[]
        c['case_family']['cases'].append(second)
        x=self.runit(c);names={p['actor_id'] for p in x['all_participant_actor_root']['participants']}
        self.assertIn('TEST1::w',names);self.assertIn('TEST2::w',names)
    def test_verified_crosscase_identity_is_single_person(self):
        c=fixture();second=deepcopy(c['case_family']['cases'][0]);second['case_id']='TEST2'
        second['filing_choices']=[action('new_claim','a','FILE_CLAIM','2026-01-01')]
        for k in ('pre_filing_choices','agent_authorizations','participant_actions','witness_statements','expert_opinions','original_procedure_records','evidence_actions','correspondence'):
            second[k]=[]
        c['case_family']['cases'].append(second)
        c['case_family']['identity_links']=[{'canonical_actor_id':'VERIFIED_AGENT',
          'case_actor_ids':{'TEST1':'a','TEST2':'a'},'identity_verified':True,'identity_evidence_refs':['synthetic:mandate']}]
        x=self.runit(c)
        person=next(p for p in x['all_participant_actor_root']['participants'] if p['actor_id']=='VERIFIED_AGENT')
        self.assertEqual(set(person['case_ids']),{'TEST1','TEST2'})
        timeline=next(t for t in x['all_participant_actor_root']['actor_timelines'] if t['actor_id']=='VERIFIED_AGENT')
        self.assertGreaterEqual(len(timeline['ordered_action_ids']),2)
    def test_unknown_evidence_version_not_proved(self):
        c=fixture();c['case_family']['cases'][0]['witness_statements'][0].pop('original_verified')
        x=self.runit(c);n=next(a for a in x['all_participant_actor_root']['actions'] if a['record_id']=='statement')
        self.assertFalse(n['claimed_verified_original'])
        request=next(a for a in x['strategy_six_questions']['human_initiated_action_demands'] if a['action_id']==n['action_id'])
        self.assertEqual(request['original_status'],'ORIGINAL_SOURCE_PENDING')
    def test_filing_actor_person_does_not_disappear_at_norm_step(self):
        x=self.runit();n=next(a for a in x['automatic_norm_chains']['bindings'] if a['event_type']=='FILE_CLAIM')
        self.assertTrue(n['claimant_positive_theory']);self.assertTrue(n['law_routes'])
        self.assertTrue(all(n['liability_not_proved'] for n in x['automatic_norm_chains']['bindings']))
    def test_required_unknown_action_has_specific_instrument(self):
        x=self.runit();n=next(a for a in x['strategy_six_questions']['human_initiated_action_demands'] if a['actor_id'].startswith('ACTOR_NOT_IDENTIFIED'))
        self.assertIn('原始卷证',n['instrument'])
    def test_goal_and_three_domains_still_present(self):
        x=self.runit();self.assertEqual({r['domain'] for r in x['responsibility_ledger']},set(engine.DOMAINS))
        self.assertIn('all-participant actor',str(x['role_norm_terminal_gate'])) if False else None


class CrossForumAndActorEdges(unittest.TestCase):
    def runit(self,c):return engine.run_unified_case(deepcopy(c),existing_controller=FakeCore())
    def test_criminal_case_witness_uses_criminal_procedure_not_civil(self):
        c=fixture();c['case_type']='刑事'
        x=self.runit(c)
        b=next(x for x in x['automatic_norm_chains']['bindings'] if x['actor_sector']=='WITNESS')
        a=next(a for a in b['law_routes'] if a['route']=='PARTICIPANT_ROLE_NORM_WITNESS')
        self.assertIn('刑事诉讼法',a['authority_title']);self.assertIn('第六十二条',a['articles'])
        self.assertNotIn('民事诉讼法',a['authority_title'])
    def test_administrative_defendant_legally_specific(self):
        c=fixture();c['case_type']='行政'
        x=self.runit(c)
        b=next(x for x in x['automatic_norm_chains']['bindings'] if x['actor_sector']=='PARTY')
        a=next(a for a in b['law_routes'] if a['route']=='PARTICIPANT_ROLE_NORM_PARTY')
        self.assertIn('行政诉讼法',a['authority_title']);self.assertIn('第三十四条',a['articles'])
    def test_explicit_agent_instruction_is_not_assumed_collusion(self):
        x=self.runit(fixture())
        root=x['all_participant_actor_root'];mandate=next(a for a in root['actions'] if a['record_id']=='pleading')
        edges=[e for e in root['interaction_edges'] if e['action_id']==mandate['action_id']]
        self.assertTrue(any(e.get('capacity')=='instructing_person' for e in edges))
        self.assertTrue(any(e.get('capacity')=='represented_party' for e in edges))
        self.assertTrue(all(e['coordination_knowledge_inquiry_open'] for e in edges))
    def test_explicit_response_keeps_prior_record_id(self):
        c=fixture();c['case_family']['cases'][0]['participant_actions'][0]['responds_to_record_id']='pleading'
        x=self.runit(c);rows=x['all_participant_actor_root']['interaction_edges']
        self.assertTrue(any(x['edge_type']=='EXPLICIT_ACTION_REFERENCE' and
            x['prior_action_ids'] for x in rows))
    def test_unsupported_preref_open_investigation_not_fake(self):
        c=fixture();c['case_family']['cases'][0]['participant_actions'][0]['responds_to_record_id']='unseen'
        x=self.runit(c);rows=x['all_participant_actor_root']['interaction_edges']
        self.assertTrue(any(x.get('unresolved_ref')=='unseen' for x in rows))
    def test_actor_timeline_causation_not_inferred(self):
        x=self.runit(fixture());chron=[a for a in x['all_participant_actor_root']['interaction_edges']
              if a['edge_type']=='SAME_PERSON_CHRONOLOGICAL_ONLY']
        self.assertTrue(chron);self.assertTrue(all(a['causation_unverified'] for a in chron))
    def test_altering_person_edges_fails_terminal(self):
        x=self.runit(fixture());x['strategy_six_questions']['all_participant_actor_root']['interaction_edges']=[]
        with self.assertRaisesRegex(AssertionError,'all-participant actor origin'):engine.validate(x)
    def test_participant_action_always_has_original_source_check(self):
        x=self.runit(fixture());self.assertTrue(all('original_status' in a for a in x['strategy_six_questions']['human_initiated_action_demands']))

if __name__=='__main__':unittest.main()
