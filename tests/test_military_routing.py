"""Regression: real plugin code invoked with input/outcome assertions; not a factual judicial finding."""
import copy
import importlib.util
import json
import pathlib
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('jwz_current', ROOT/'scripts/governance_linker.py')
plugin=importlib.util.module_from_spec(spec)
spec.loader.exec_module(plugin)

CASE={
  'claim':'要求被告军队医院承担单位民事责任，并依法审查刑事、纪律、军队组织监督路径',
  'defendant':{'type':'军队单位','name':'某军队医院'},
  'institution':{'type':'unknown'},
  'actors':{'vice':{'role':'副院长','party_member':None},
            'employee':{'role':'医院工作人员','party_member':None},
            'hospital':{'role':'医院发言主体','entity_type':'organization','party_member':None},
            'claimant':{'role':'地方相对人','party_member':None}},
  'events':[
     {'id':'R','kind':'role','time':None,'actor':'vice','description':'副院长职务身份','evidence_refs':[]},
     {'id':'U','kind':'institution_act','time':None,'actor':'vice','description':'以医院名义实施行为','evidence_refs':[]},
     {'id':'P','kind':'staff_performance','time':None,'actor':'employee','description':'院内工作人员参与履行','evidence_refs':[]},
     {'id':'T','kind':'reliance','time':None,'actor':'claimant','description':'相对人信赖形成','evidence_refs':[]},
     {'id':'D','kind':'denial','time':None,'actor':'hospital','description':'院方事后否认授权','evidence_refs':[]}],
  'relative_chronology':['R','U','P','T','D']}

class MilitaryRoutingTests(unittest.TestCase):
 def test_01_military_from_defendant_not_only_institution_field(self):
  x=plugin.build_parallel_review(CASE)
  self.assertTrue(x['military_defendant_trigger']['enabled'])
  self.assertIn('defendant.type',x['military_defendant_trigger']['source_fields'])
  self.assertEqual(len(x['military_routes']),3)
  self.assertEqual(set(x['military_routes']),{'discipline_supervision','political_work','military_security'})

 def test_02_party_default_inquiry_not_proven(self):
  x=plugin.build_parallel_review(CASE)
  a=x['actor_working_assumptions']['vice']
  self.assertTrue(a['party_review_trigger'])
  self.assertEqual(a['party_working_assumption'],'default_party_for_analysis')
  self.assertEqual(a['party_fact'],'analysis_default_not_independently_proven')
  self.assertTrue(a['active_service_review_trigger'])
  self.assertEqual(a['service_fact'],'unverified')

 def test_03_nonparty_explicit_preserves_other_routes(self):
  y=copy.deepcopy(CASE); y['actors']['vice']['party_member']=False
  x=plugin.build_parallel_review(y)
  self.assertEqual(x['actor_working_assumptions']['vice']['party_working_assumption'],'explicit_nonmember')
  self.assertFalse(x['actor_working_assumptions']['vice']['party_review_trigger'])
  self.assertEqual(len(x['military_routes']),3)

 def test_04_nonactive_military_staff_identity_competition(self):
  y=copy.deepcopy(CASE);y['actors']['employee']['service_status']='文职'
  x=plugin.build_parallel_review(y)
  self.assertFalse(x['actor_working_assumptions']['employee']['active_service_review_trigger'])
  self.assertEqual(len(x['military_routes']),3)
  self.assertIn('表见代理',x['unclosed_civil_tracks'])

 def test_05_defendant_nonmilitary_false_positive(self):
  y=copy.deepcopy(CASE);y['defendant']={'name':'被告不是军队单位'}
  x=plugin.build_parallel_review(y)
  self.assertFalse(x['military_defendant_trigger']['enabled'])
  self.assertEqual(x['military_routes'],{})

 def test_06_branch_conflict_detected_and_actioned(self):
  y=copy.deepcopy(CASE)
  y['route_decisions']=[{'module':'criminal_selector','domain':'civil','action':'close','reason':'个人涉刑且医院否认授权','event_id':'D'}]
  x=plugin.build_parallel_review(y)
  c=x['runtime_conflicts'][0]
  self.assertEqual(c['type'],'branch_closure_conflict')
  self.assertEqual(c['location'],'criminal_selector')
  self.assertIn('表见代理',c['executed_fix']['after'])
  self.assertIn('职务代理',x['unclosed_civil_tracks'])
  self.assertIn('执行工作任务侵权',x['unclosed_civil_tracks'])

 def test_07_blocked_military_subroute_reopened(self):
  y=copy.deepcopy(CASE);y['disabled_tracks']=['military_security']
  x=plugin.build_parallel_review(y)
  self.assertIn('military_security',x['military_routes'])
  self.assertEqual(x['runtime_conflicts'][0]['type'],'disabled_military_route_conflict')

 def test_08_original_claim_not_rewritten(self):
  y=copy.deepcopy(CASE);y['allow_user_claim_rewrite']=True
  x=plugin.build_parallel_review(y)
  self.assertEqual(x['raw_claim_preserved'],CASE['claim'])
  self.assertEqual(x['runtime_conflicts'][0]['type'],'claim_rewrite_conflict')

 def test_09_relative_chronology_labeled_not_dates_guessed(self):
  y=copy.deepcopy(CASE);y['events'].reverse()
  x=plugin.build_parallel_review(y)
  self.assertEqual([z['event_id'] for z in x['chronological_rows']], CASE['relative_chronology'])
  self.assertTrue(all(z['time'] is None for z in x['chronological_rows']))
  self.assertIn('相对先后',x['chronological_rows'][0]['time_status'])

 def test_10_dated_events_override_conflicting_order(self):
  y=copy.deepcopy(CASE);y['events'][0]['time']='2025-05-02';y['events'][1]['time']='2025-04-01'
  x=plugin.build_parallel_review(y)
  self.assertEqual([z['event_id'] for z in x['chronological_rows']][:2],['U','R'])
  self.assertTrue(any(c.get('type')=='chronology_disagreement' for c in x.get('fact_audit_flags',[])))

 def test_11_image_risk_not_fabricated_press(self):
  x=plugin.build_parallel_review(CASE)
  self.assertEqual(x['military_impact_nodes']['actual_political_violation'],'unknown_requires_norm_and_evidence')
  self.assertIn('no_claim_of_actual_publicity',x['military_impact_nodes']['publicity_evidence'])
  self.assertTrue(all(r['military_routes_count']==3 for r in [x['runtime_status']]))

 def test_12_six_previous_governance_tracks_preserved(self):
  x=plugin.build_parallel_review(CASE)
  self.assertTrue(x['diagnostics']['all_events_have_six_parallel_tracks'])
  self.assertEqual(len(x['chronological_rows']),5)
  self.assertEqual(len(x['chronological_rows'][0]['military_parallel_triggers']),3)
  self.assertTrue(x['runtime_status']['no_claim_that_remote_mcp_executed'])
  self.assertGreaterEqual(len(x['unclosed_civil_tracks']),4)

 def test_13_civil_case_not_military_route(self):
  y=copy.deepcopy(CASE);y['defendant']={'name':'某公立医院'}
  x=plugin.build_parallel_review(y)
  self.assertFalse(x['military_defendant_trigger']['enabled'])
  self.assertEqual(x['military_routes'],{})
  self.assertTrue(x['actor_working_assumptions']['vice']['party_review_trigger'])

 def test_14_source_refs_not_fabricated(self):
  x=plugin.build_parallel_review(CASE)
  self.assertTrue(all(not z['evidence_refs'] for z in x['chronological_rows']))
  self.assertTrue(all(z['evidence_status']=='未提供来源待查' for z in x['chronological_rows']))

 def test_15_does_not_confuse_army_organization_with_person(self):
  x=plugin.build_parallel_review(CASE)
  self.assertFalse(x['actor_working_assumptions']['hospital']['party_review_trigger'])
  self.assertFalse(x['actor_working_assumptions']['hospital']['active_service_review_trigger'])
  self.assertFalse(x['actor_working_assumptions']['claimant']['active_service_review_trigger'])

 def test_16_detect_no_progress_retry_loop(self):
  y=copy.deepcopy(CASE)
  y['execution_trace']=[{'module':'military_selector','task':'find_receiving_office','state':'retry','evidence_version':'v1'}]*4
  x=plugin.build_parallel_review(y)
  c=next(c for c in x['runtime_conflicts'] if c['type']=='no_progress_loop')
  self.assertEqual(c['location'],'military_selector')
  self.assertEqual(c['observed_repetitions'],4)
  self.assertFalse(c['executed_fix']['host_executor_interrupted'])
  self.assertIn('表见代理',x['unclosed_civil_tracks'])

 def test_17_detect_cycle_in_dependency_tasks(self):
  y=copy.deepcopy(CASE);y['dependency_graph']={'civil_review':['criminal_review'],'criminal_review':['military_review'],'military_review':['civil_review']}
  x=plugin.build_parallel_review(y)
  c=next(c for c in x['runtime_conflicts'] if c['type']=='circular_dependency')
  self.assertIn('civil_review',c['cycles'][0])
  self.assertEqual(len(x['military_routes']),3)

 def test_18_mixed_known_unknown_preserves_declared_relative_order(self):
  y=copy.deepcopy(CASE);y['events'][2]['time']='2025-01-01'
  x=plugin.build_parallel_review(y)
  self.assertEqual([z['event_id'] for z in x['chronological_rows']],CASE['relative_chronology'])
  self.assertIsNone(x['chronological_rows'][0]['time'])
  self.assertEqual(x['chronological_rows'][2]['time'],'2025-01-01')

if __name__=='__main__':unittest.main(verbosity=2)
