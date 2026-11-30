"""Cross-node actor continuity, opposing procedural choices and path delivery.
Synthetic inputs prove software controls, not actual procedural violations.
"""
from pathlib import Path
import importlib.util
from unittest.mock import patch
import types
import unittest
from copy import deepcopy
from test_neural_conduction import provider

ROOT=Path(__file__).resolve().parents[1]

def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/(name+'.py'))
    out=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(out)
    return out

audit=load('procedural_foundation_audit')
core=load('litigation_core')

def row(id,actor='person1',issue='issue1',time='2025-01-01',**values):
    x={'record_id':id,'actor_id':actor,'issue_id':issue,'instance':'FIRST','occurred_at':time,
       'source_ref':'原始卷:'+id,'source_root':'root:'+id,'original_verified':True,
       'formally_regular':True,'event_type':'PROCEDURAL_ACT'}
    x.update(values)
    return x

def chain():
    return {
      'claim':'主张程序权利受损并追查具体行为人与单位责任',
      'procedural_identity':'原告','claimant_actor_id':'claimant',
      'case_type':'民事','case_stage':'生效',
      'events':[{'id':'ev1','time':'2025-01-01'},{'id':'ev2','time':'2025-01-02'},
                {'id':'ev3','time':'2025-01-03'}],
      'actors':{'claimant':{'side':'CLAIMANT','role':'原告'},'adverse':{'side':'OPPONENT','role':'被告'},
                'judge':{'side':'COURT','role':'法官'}},
      'party_procedural_choices':[
        row('choice-1','claimant',time='2025-01-01',event_id='ev1',
            procedural_choice='REQUEST_EXAMINATION',party_side='CLAIMANT',
            available_choices=['REQUEST','WITHDRAW'],rights_target='EXAMINATION'),
        row('choice-2','adverse',time='2025-01-02',event_id='ev2',
            procedural_choice='OPPOSE_EXAMINATION',party_side='OPPONENT',
            responds_to_record_id='choice-1',rights_target='EXAMINATION')],
      'original_procedure_records':[
        row('decision-3','judge',time='2025-01-03',event_id='ev3',
            procedural_choice='REJECT_EXAMINATION',party_side='COURT',
            responds_to_record_id='choice-2',rights_target='EXAMINATION',
            procedure_effect='DENY',opportunity=False)]
    }

class ActorContinuity(unittest.TestCase):
    def unified(self,c):
        real=core._load
        def stub(name,path):
            return types.SimpleNamespace(run_unified_case=provider) if name=='jwz_interregional_provider' else real(name,path)
        with patch.object(core,'_load',side_effect=stub):return core.run_unified_case(c)

    def test_competing_choice_legal_chain_visible_and_actor_grounded(self):
        out=audit.audit(chain())
        g=out['actor_procedure_network']
        self.assertEqual([n['node_id'] for n in g['nodes']],['choice-1','choice-2','decision-3'])
        self.assertEqual(len(g['linked_adversarial_chains']),1)
        mx=g['competing_choice_matrix'][0]['competing_side_choices']
        self.assertEqual(mx['CLAIMANT'][0]['selected_choice'],'REQUEST_EXAMINATION')
        self.assertEqual(mx['OPPONENT'][0]['selected_choice'],'OPPOSE_EXAMINATION')
        self.assertEqual(mx['COURT'][0]['selected_choice'],'REJECT_EXAMINATION')
        self.assertTrue(any(f['finding_type']=='ACTOR_LINKED_ADVERSARIAL_PROCEDURE_CHAIN' for f in out['findings']))
        self.assertEqual(len(g['linked_adversarial_chains'][0]['actor_ids']),3)

    def test_same_person_across_two_issue_labels_is_preserved(self):
        c=chain()
        c['party_procedural_choices']=[]
        c['original_procedure_records']=[
          row('a','judge',issue='notice',time='2025-01-01',rights_target='PROCEDURAL_PARTICIPATION'),
          row('b','judge',issue='hearing',time='2025-02-04',rights_target='PROCEDURAL_PARTICIPATION',
              procedure_effect='RESTRICT',opportunity=False,instance='SECOND')]
        out=audit.audit(c)
        self.assertTrue(any(f['finding_type']=='PERSON_CROSS_ISSUE_PROCEDURAL_CONTINUITY' for f in out['findings']))
        self.assertEqual(out['actor_procedure_network']['cross_issue_person_patterns'][0]['actor_id'],'judge')
        self.assertEqual(out['actor_procedure_network']['cross_issue_person_patterns'][0]['instances'],['FIRST','SECOND'])

    def test_same_person_unrelated_events_not_falsely_linked(self):
        c={'original_procedure_records':[
             row('a','judge',issue='building',rights_target='FEE',procedure_effect='RESTRICT'),
             row('b','judge',issue='appeal',rights_target='NOTICE',procedure_effect='ALLOW')]}
        x=audit.audit(c)
        self.assertFalse(x['actor_procedure_network']['cross_issue_person_patterns'])
        self.assertFalse(any(f['finding_type']=='PERSON_CROSS_ISSUE_PROCEDURAL_CONTINUITY' for f in x['findings']))

    def test_unverified_party_choice_does_not_prove_effect(self):
        c=chain()
        c['party_procedural_choices'][1]['original_verified']=False
        x=audit.audit(c)
        self.assertFalse(x['actor_procedure_network']['linked_adversarial_chains'])
        self.assertTrue(any(n['evidentiary_status']=='UNVERIFIED_CHOICE_NOT_FACT' for n in x['actor_procedure_network']['nodes']))

    def test_missing_actor_is_inquiry_not_guilt(self):
        c={'original_procedure_records':[row('a',None,procedure_effect='DENY')]}
        x=audit.audit(c)
        self.assertIn('RESTRICTIVE_PROCEDURE_ACTOR_UNIDENTIFIED',{f['finding_type'] for f in x['findings']})
        self.assertEqual(x['actor_procedure_network']['nodes'][0]['actor_id'],'UNRESOLVED_ACTOR:a')
        self.assertTrue(x['no_automatic_sentencing_aggravation'])

    def test_record_author_not_same_as_decision_actor(self):
        c={'original_procedure_records':[row('d','court_unit',decision_actor_id='judge',
                  implementing_actor_id='clerk',record_author_actor_id='writer')]}
        x=audit.audit(c)
        g=x['actor_procedure_network'];ids={n['actor_id'] for n in g['actor_timelines']}
        self.assertIn('judge',ids);self.assertIn('clerk',ids)
        self.assertNotIn('writer',ids)
        self.assertTrue(g['nodes'][0]['record_author_not_presumed_perpetrator'])

    def test_posthoc_document_not_procedure_act(self):
        c=chain();c['original_procedure_records'][0].update({'is_posthoc_document':True})
        x=audit.audit(c)
        self.assertFalse(x['actor_procedure_network']['linked_adversarial_chains'])
        self.assertTrue(any(n['posthoc_document_not_act'] for n in x['actor_procedure_network']['nodes']))

    def test_explicit_unmatched_links_remain_visible(self):
        c=chain();c['party_procedural_choices'][1]['responds_to_record_id']='missing' 
        x=audit.audit(c)
        self.assertIn('missing',{e['missing_link_id'] for e in x['actor_procedure_network']['unresolved_reference_edges']})

    def test_full_rights_to_three_responsibility_tracks(self):
        c=chain()
        out=self.unified(c)
        x=out['actor_procedural_conduction'];strat=out['strategy_six_questions']
        self.assertEqual(len(x['node_ids']),3)
        self.assertTrue(x['every_original_node_to_final_strategy'])
        self.assertEqual(len(strat['actor_continuity_offense_defense']),1)
        attack=strat['actor_continuity_offense_defense'][0]
        self.assertEqual(len(attack['linked_responsibility_path_ids']),9)
        self.assertEqual(len(attack['claimant_requests']),1)
        self.assertIn('申请',attack['claimant_requests'][0]['request'])
        self.assertEqual(len([f for f in out['independent_procedural_audit']['findings'] if f['finding_type']=='ACTOR_LINKED_ADVERSARIAL_PROCEDURE_CHAIN']),1)

    def test_node_deleted_from_strategy_fails(self):
        out=self.unified(chain())
        out['strategy_six_questions']['actor_procedure_event_ledger'].pop()
        # Gate checks should recompute set equality, not trust stale calculated booleans.
        with self.assertRaisesRegex(AssertionError,'actor'):
            core._validate(out)

    def test_court_actor_end_user_same_id_distinction(self):
        x=audit.audit(chain())
        self.assertTrue(all(n['actor_id'] not in ('court','unit') for n in x['actor_procedure_network']['nodes']))
        self.assertFalse(x['actor_procedure_network']['linked_adversarial_chains'][0]['causal_interpretation']=='CRIMINAL_INTENT_PROVED')

if __name__=='__main__':unittest.main()

class ExtendedActorCases(unittest.TestCase):
    def test_restrictive_effect_may_be_hidden_in_right_outcome(self):
        c=chain()
        decision=c['original_procedure_records'][0]
        decision.pop('procedure_effect')
        decision.pop('opportunity')
        decision['rights_outcome']='NOT_HEARD'
        x=audit.audit(c)
        self.assertIn('ACTOR_LINKED_ADVERSARIAL_PROCEDURE_CHAIN',
                      {f['finding_type'] for f in x['findings']})
        self.assertTrue(all(n['formally_regular'] is True for n in x['actor_procedure_network']['nodes']))

    def test_actor_case_event_kept_with_explicit_source(self):
        c={'case_type':'民事','case_stage':'生效','events':[
            {'id':'case1','actor_id':'judge','time':'2025-01-01', 'kind':'程序安排',
             'original_verified':True,'evidence_refs':['full_original'],
             'rights_target':'PARTICIPATION', 'issue_id':'notice'}],
           'original_procedure_records':[row('n1','judge',issue='hearing', time='2025-01-03',
                            rights_target='PARTICIPATION',opportunity=False)]}
        x=audit.audit(c)
        g=x['actor_procedure_network']
        self.assertEqual(g['actor_timelines'][0]['ordered_record_ids'],['CASE_EVENT:case1','n1'])
        self.assertIn('PERSON_CROSS_ISSUE_PROCEDURAL_CONTINUITY',{r['finding_type'] for r in x['findings']})

    def test_actor_case_event_without_original_remains_pending(self):
        c={'events':[{'id':'e','actor':'judge','time':'2025-01-01','kind':'安排'}]}
        x=audit.audit(c)
        self.assertFalse(x['actor_procedure_network']['cross_issue_person_patterns'])
        self.assertEqual(x['actor_procedure_network']['nodes'][0]['evidentiary_status'],'UNVERIFIED_CHOICE_NOT_FACT')

    def test_attacks_removed_after_generation_rejected(self):
        tests=ActorContinuity()
        out=tests.unified(chain())
        out['strategy_six_questions']['actor_continuity_offense_defense'].clear()
        with self.assertRaisesRegex(AssertionError,'actor'):
            core._validate(out)

    def test_parties_inferred_from_explicit_procedural_roles(self):
        c={'procedural_identity':'原告','actors':{
             'p':{'role':'原告'},'d':{'role':'被告'},'j':{'role':'审判员'}},
            'party_procedural_choices':[
              row('p1','p',event_type='申请质证'),row('d1','d',event_type='不同意质证')],
            'original_procedure_records':[row('j1','j',event_type='决定不质证',opportunity=False)]}
        a=audit.audit(c)['actor_procedure_network']['nodes']
        self.assertEqual({n['actor_id']:n['party_side'] for n in a},{'p':'CLAIMANT','d':'OPPONENT','j':'COURT'})
