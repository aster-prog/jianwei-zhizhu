"""Real failure reproductions. All case identifiers and acts are synthetic."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import choice_chain_core as c
class FakeCore:
 def run_unified_case(self,case):
  return {'neural_conduction':{'passed':True},'responsibility_ledger':[{'domain':d,'path_id':f'PATH:{d}'} for d in c.DOMAINS],'strategy_six_questions':{}}
def sample():
 return {'claim':'审计同源案件原始全部行为','case_type':'民事','case_family':{'project_id':'X','cases':[{'case_id':'A','contract_id':'K','events':[{'record_id':'a1','actor_id':'party','source_ref':'A','event_type':'FILE_CLAIM'}]}]},'case_corpus':[{'case_id':'B','contract_id':'K','actors':{'witness':{'role':'证人'}},'events':[{'record_id':'w1','actor_id':'witness','source_ref':'B','event_type':'WITNESS_STATEMENT'}]}]}
class Test(unittest.TestCase):
 def test_related_case_real_events_reach_sequence(self):
  x=c.run_unified_case(sample(),existing_controller=FakeCore()); self.assertIn('B',x['dynamic_actor_case_discovery']['attached_case_ids']);self.assertIn('w1',[v['record_id'] for v in x['preissue_choice_conduction']['nodes']]);self.assertTrue(x['preissue_choice_conduction']['actor_to_procedure_conduction']['passed'])
 def test_case_docket_metadata_cannot_replace_original(self):
  a=sample();p=c._duty_preconditions(a,c._law(),c._participant_root(a));d,r=c._discover_connected_cases(a,p);z=d['case_family']['cases'][-1];self.assertEqual(z['events'][0]['record_id'],'w1');self.assertEqual(z['actors']['witness']['role'],'证人')
 def test_same_record_id_distinct_carriers_preserved(self):
  a={'claim':'同号不同原件','case_type':'民事','case_family':{'cases':[{'case_id':'C','party_procedural_choices':[{'record_id':'ONE','actor_id':'lawyer','event_type':'FILE_CLAIM','source_ref':'statement'}],'original_procedure_records':[{'record_id':'ONE','actor_id':'judge','event_type':'PROCEDURAL_DECISION','source_ref':'minutes'}]}]}}
  x=c.run_unified_case(a,existing_controller=FakeCore());nodes=[n for n in x['preissue_choice_conduction']['nodes'] if n['record_id']=='ONE'];self.assertEqual(len(nodes),2);self.assertEqual(len({n['source_field'] for n in nodes}),2)
 def test_agent_authorization_carrier_not_discarded_from_discovered_case(self):
  a=sample(); a['case_corpus'][0].pop('events');a['case_corpus'][0].pop('actors');a['case_corpus'][0]['agent_authorizations']=[{'record_id':'AUTH-1','actor_id':'agent','source_ref':'power-letter','kind':'ISSUE_POWER_OF_ATTORNEY'}]
  x=c.run_unified_case(a,existing_controller=FakeCore());self.assertIn('AUTH-1',[n['record_id'] for n in x['preissue_choice_conduction']['nodes']]);self.assertTrue(x['preissue_choice_conduction']['actor_to_procedure_conduction']['passed'])
 def test_deleted_observation_stopped(self):
  x=c.run_unified_case(sample(),existing_controller=FakeCore());x['preissue_choice_conduction']['actor_to_procedure_conduction']['observed_action_triples'].pop();
  with self.assertRaisesRegex(AssertionError,'actor to procedure'):c.validate(x)
 def test_court_decision_maker_not_rewritten_as_unknown_actor(self):
  a={'claim':'逐人追查司法行为','case_family':{'cases':[{'case_id':'C',
    'original_procedure_records':[{'record_id':'J1','decision_maker_id':'JUDGE_1','professional_role':'审判员','event_type':'PROCEDURAL_DECISION','source_ref':'court-log','occurred_at':'2026-06-01'}]}]}}
  x=c.run_unified_case(a,existing_controller=FakeCore()); seq=x['preissue_choice_conduction']['actor_sequences'];self.assertTrue(any(t['actor_id']=='C::JUDGE_1' and t['judicial_decision_node_ids'] for t in seq))
  self.assertTrue(any(t['actor_id']=='C::JUDGE_1' for t in x['preissue_choice_conduction']['professional_intent_first']))
 def test_distinct_decider_author_and_implementer_all_reach_person_chain(self):
  a={'claim':'核查制作与决定区别','case_family':{'cases':[{'case_id':'C',
   'original_procedure_records':[{'record_id':'J2','decision_maker_id':'J','document_author_id':'CLERK','implementer_id':'SERVICE','event_type':'PROCEDURAL_DECISION','source_ref':'court-log'}]}]}}
  x=c.run_unified_case(a,existing_controller=FakeCore()); ids={z['actor_id'] for z in x['preissue_choice_conduction']['actor_sequences']};self.assertEqual(ids,{'C::J','C::CLERK','C::SERVICE'})
 def test_removed_person_link_fails_even_if_event_remains(self):
  x=c.run_unified_case(sample(),existing_controller=FakeCore());link=x['preissue_choice_conduction']['actor_to_procedure_conduction'];link['observed_person_capacity_links'].clear()
  with self.assertRaisesRegex(AssertionError,'individual human decision maker'):c.validate(x)
 def test_hidden_gate_from_final_strategy_rejected(self):
  x=c.run_unified_case(sample(),existing_controller=FakeCore());x['strategy_six_questions'].pop('person_to_procedure_neural_integrity')
  with self.assertRaisesRegex(AssertionError,'final claimant strategy'):c.validate(x)
 def test_unrelated_candidate_not_falsely_joined(self):
  a=sample();a['case_corpus'].append({'case_id':'UNRELATED','contract_id':'Z','events':[{'record_id':'other','actor_id':'judge','event_type':'JUDGMENT','source_ref':'other'}]})
  x=c.run_unified_case(a,existing_controller=FakeCore());self.assertNotIn('UNRELATED',x['dynamic_actor_case_discovery']['attached_case_ids']);self.assertNotIn('other',[v['record_id'] for v in x['preissue_choice_conduction']['nodes']])
if __name__=='__main__':unittest.main()
