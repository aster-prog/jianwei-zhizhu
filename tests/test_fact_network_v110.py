"""Real execution tests: shared fact root, authority-preserving answers, source delta, and adverse precedent."""
import unittest,importlib.util,sys,copy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('jwz110',ROOT/'scripts/context_engine.py')
e=importlib.util.module_from_spec(spec);sys.modules[spec.name]=e;spec.loader.exec_module(e)
CASE={
 'claim':'控方要求军队医院就副院长以医院名义组织人员占用申请人财物承担单位民事责任，并追究个人刑责和组织纪律责任',
 'actors':{'A':{'name':'甲','role':'现役副院长'},'B':{'name':'乙','role':'医院工作人员'},'H':{'name':'医院','entity_type':'organization'}},
 'defendant':{'name':'解放军某医院','type':'军队单位'}, 'institution':{'type':'military'},
 'events':[
 {'id':'t1','time':'2024-01-02','kind':'role','actor':'A','description':'甲任医院副院长','evidence_refs':['D1']},
 {'id':'t2','time':'2024-02-02','kind':'institution_act','actor':'A','description':'甲以医院名义组织实施','evidence_refs':['D1']},
 {'id':'t3','time':'2024-02-03','kind':'staff_performance','actor':'B','description':'乙按甲安排实施占有','evidence_refs':['D2']},
 {'id':'t4','time':'2024-02-04','kind':'reliance','actor':'B','description':'相对人基于医院参与行为形成信赖','evidence_refs':['D2']},
 {'id':'t5','time':'2024-03-01','kind':'denial','actor':'H','description':'医院事后否认授权','evidence_refs':['D3']}],
 'joint_query':{'factors':['副院长','单位参与','信赖'],'issues':['单位民事责任'],'reasoning_edges':['权利外观→信赖']},
 'comparison_cases':[{'id':'C1','factors':['副院长','单位参与','合理信赖'], 'decisive_factors':['合理信赖'],
  'issues':['单位民事责任'], 'reasoning_edges':['权利外观→信赖'],'outcome':'单位承担责任','source_original_verified':False},
  {'id':'C2','factors':['副院长'],'decisive_factors':['授权审查记录'], 'issues':['单位民事责任'],
   'reasoning_edges':['无授权→否认责任'],'outcome':'单位未承担责任','source_original_verified':False}]
}
DOCUMENTS=[e.Document('D1','甲是副院长。\n甲以医院名义组织实施。','院内原件'),
           e.Document('D2','乙按甲安排实施占有。\n相对人基于医院参与行为形成信赖。','现场独立视频'),
           e.Document('D3','医院事后否认授权，但承认乙参与。','院方书面答复')]
class SourceAnchoredGraph(unittest.TestCase):
 def test01_question_full_sentence_not_token(self):
  qs=e.generate_element_questions(CASE,DOCUMENTS)
  a=[x for q in qs for x in q['answer_candidates']]
  self.assertTrue(any('组织实施' in x['exact'] for x in a))
  self.assertTrue(all(any(d.doc_id==x['doc_id'] and d.body[x['start']:x['end']]==x['exact'] for d in DOCUMENTS) for x in a))
 def test02_dynamic_only_needed_questions(self):
  qs=e.generate_element_questions({'claim':'乙办理普通民事签署手续','actors':{}},[])
  self.assertNotIn('criminal',[q['field'] for q in qs]);self.assertNotIn('organizational',[q['field'] for q in qs])
 def test03_negative_modifier_retained(self):
  d=e.Document('D','医院从未授权，后有人员参与履行。','r')
  q=e.generate_element_questions({'claim':'医院权限','events':[]},[d])
  self.assertTrue(any('从未授权' in x['exact'] for z in q for x in z['answer_candidates']))
 def test04_doc_to_event_links_have_source_roots(self):
  g=e.build_fact_time_graph(CASE,DOCUMENTS)
  a=[x for x in g['edges'] if x['kind']=='cited_for_event']
  self.assertEqual(a[0]['source_root'],'院内原件');self.assertTrue(a[0]['original_document_loaded'])
 def test05_multiple_events_same_original_source_is_not_independent(self):
  idx=e.build_event_evidence_index(CASE,DOCUMENTS)
  self.assertEqual(idx['event_assessments']['t1']['independent_source_root_groups'],['院内原件'])
  self.assertEqual(idx['event_assessments']['t2']['independent_source_root_groups'],['院内原件'])
 def test06_source_ref_missing_not_invented(self):
  x=copy.deepcopy(CASE);x['events'][0]['evidence_refs']=['FAKE']
  z=e.build_fact_time_graph(x,DOCUMENTS)
  self.assertIn('evidence_reference_not_loaded',[a['type'] for a in z['exceptions']])
 def test07_each_event_keeps_three_domains(self):
  g=e.build_fact_time_graph(CASE,DOCUMENTS)
  self.assertTrue(e.audit_responsibility_coverage(CASE,g)['same_event_cross_domain_edges_complete'])
  self.assertEqual(len([x for x in g['edges'] if x['kind']=='opens_review']),15)
 def test08_a_b_actors_not_cross_assigned(self):
  g=e.build_fact_time_graph(CASE,DOCUMENTS)
  acts=[x for x in g['edges'] if x['kind']=='acted_in']
  self.assertIn(('actor:B','event:t3'),{(v['from'],v['to']) for v in acts})
  self.assertNotIn(('actor:A','event:t3'),{(v['from'],v['to']) for v in acts})
 def test09_time_before_after_denial(self):
  g=e.build_fact_time_graph(CASE,DOCUMENTS)
  self.assertEqual(g['chronological_event_ids'],['t1','t2','t3','t4','t5'])
 def test10_loss_of_one_branch_is_detected(self):
  g=e.build_fact_time_graph(CASE,DOCUMENTS)
  g['edges']=[x for x in g['edges'] if not(x['kind']=='opens_review' and x['to']=='domain:unit_civil')]
  out=e.audit_responsibility_coverage(CASE,g)
  self.assertFalse(out['same_event_cross_domain_edges_complete']);self.assertEqual(len(out['lost_edges']),5)
class SourceDelta(unittest.TestCase):
 def test11_input_not_modified(self):
  q=copy.deepcopy(CASE);d=copy.deepcopy(DOCUMENTS)
  e.build_event_evidence_index(q,d);self.assertEqual(q,CASE);self.assertEqual(d,DOCUMENTS)
 def test12_unchanged_cache_reused(self):
  a=e.build_event_evidence_index(CASE,DOCUMENTS)
  b=e.update_evidence_index(a,CASE,DOCUMENTS)
  self.assertEqual(len(b['reused_event_ids']),5);self.assertEqual(b['dependent_outputs_to_refresh'],[])
 def test13_one_changed_event_only_one_recomputed(self):
  a=e.build_event_evidence_index(CASE,DOCUMENTS)
  q=copy.deepcopy(CASE);q['events'][3]['description']='相对人当时基于医院参与行为形成信赖'
  z=e.update_evidence_index(a,q,DOCUMENTS)
  self.assertEqual(z['recomputed_event_ids'],['t4']);self.assertEqual(len(z['reused_event_ids']),4)
 def test14_changed_document_invalidates_only_dependent_events(self):
  a=e.build_event_evidence_index(CASE,DOCUMENTS)
  d=copy.deepcopy(DOCUMENTS);d[2]=e.Document('D3','医院出具新的否认函。','院方书面答复')
  z=e.update_evidence_index(a,CASE,d);self.assertEqual(z['recomputed_event_ids'],['t5'])
 def test15_source_root_changes_invalidate_independence(self):
  a=e.build_event_evidence_index(CASE,DOCUMENTS)
  d=copy.deepcopy(DOCUMENTS);d[0]=e.Document('D1',d[0].body,'新证据根源')
  z=e.update_evidence_index(a,CASE,d);self.assertEqual(z['recomputed_event_ids'],['t1','t2'])
 def test16_actor_role_change_invalidate_identity_assessment(self):
  a=e.build_event_evidence_index(CASE,DOCUMENTS)
  q=copy.deepcopy(CASE);q['actors']['A']['role']='医院副院长（已退役）'
  z=e.update_evidence_index(a,q,DOCUMENTS);self.assertEqual(z['recomputed_event_ids'],['t1','t2'])
 def test17_dropped_event_not_silently_retained(self):
  a=e.build_event_evidence_index(CASE,DOCUMENTS)
  q=copy.deepcopy(CASE);q['events']=q['events'][:-1]
  z=e.update_evidence_index(a,q,DOCUMENTS);self.assertEqual(z['removed_event_ids'],['t5'])
class CausalContrast(unittest.TestCase):
 def test18_decisive_difference_surfaced(self):
  z=e.rank_causal_consistent_cases(CASE['joint_query'],CASE['comparison_cases'])
  self.assertEqual(z[0]['id'],'C1');self.assertIn('合理信赖',z[0]['decisive_facts_in_case_not_yet_shown_in_target'])
 def test19_adverse_case_retained(self):
  z=e.rank_causal_consistent_cases({**CASE['joint_query'],'desired_outcome':'单位承担责任'},CASE['comparison_cases'])
  self.assertTrue(any(x['opposing_outcome_retained'] for x in z))
 def test20_bad_reasoning_link_not_rank_first(self):
  cs=copy.deepcopy(CASE['comparison_cases']);cs[0]['fact_ids']=['f1'];cs[0]['reasoning_links']=[{'fact_id':'not-recorded','outcome_id':'o1'}]
  cs[1]['fact_ids']=['f1'];cs[1]['reasoning_links']=[{'fact_id':'f1','outcome_id':'o2'}]
  z=e.rank_causal_consistent_cases(CASE['joint_query'],cs)
  self.assertEqual(z[-1]['id'],'C1');self.assertIn('reasoning_fact_unanchored',z[-1]['causal_logic_flags'])
 def test21_real_case_not_claimed_verified_without_web(self):
  z=e.rank_causal_consistent_cases(CASE['joint_query'],CASE['comparison_cases'])
  self.assertTrue(all(r['url'] is None for r in z))
class EndToEnd(unittest.TestCase):
 def test22_unified_same_three_paths_and_original_claim(self):
  x=copy.deepcopy(CASE);x['documents']=[{'doc_id':d.doc_id,'body':d.body,'source_root':d.source_root} for d in DOCUMENTS]
  r=e.run_unified_case(x)
  self.assertEqual(r['protected_goal'],CASE['claim']);self.assertEqual(len(r['path_separation']),3)
  self.assertTrue(r['research']['responsibility_consistency']['same_event_cross_domain_edges_complete'])
 def test23_text_only_tiny_case_no_unnecessary_specialty_issues(self):
  q={'claim':'个人民事买卖合同价款争议','actors':{},'events':[]}
  s=e.analyze_research_packet(q,[])
  self.assertNotIn('criminal',[z['field'] for z in s['dynamic_element_questions']]);self.assertEqual(s['fact_time_graph']['chronological_event_ids'],[])
 def test24_output_coverage_not_evidence_of_guilt(self):
  c=e.audit_responsibility_coverage(CASE,e.build_fact_time_graph(CASE,DOCUMENTS),'')
  self.assertTrue(c['same_event_cross_domain_edges_complete']);self.assertIsNone(c['draft_domain_mentions'])

if __name__=='__main__':unittest.main()
