"""Alpha-method independent implementation acceptance. Synthetic facts, not production-model claims."""
import unittest,importlib.util,sys,copy
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
s=importlib.util.spec_from_file_location('jwzalpha',BASE/'scripts/context_engine.py')
m=importlib.util.module_from_spec(s);sys.modules[s.name]=m;s.loader.exec_module(m)
D=m.Document('d1','2024年3月1日副院长甲组织医院工作人员乙履行。\n2024年3月2日医院否认授权。','hospital_original')
C={'claim':'争取医院承担表见代理及侵权责任，同时追究行为人涉嫌犯罪责任','actors':{'a':{'name':'甲','role':'副院长'},'b':{'name':'乙','role':'工作人员'},'h':{'name':'医院','entity_type':'organization'}},'events':[
 {'id':'e1','actor':'a','kind':'staff_performance','description':'甲组织乙履行','time':'2024-03-01','evidence_refs':['d1'],'tags':['单位名义']},
 {'id':'e2','actor':'h','kind':'denial','description':'医院否认授权','time':'2024-03-02','evidence_refs':['d1']}],
 'comparison_cases':[{'id':'good','factors':['职务身份','实际履行'],'issues':['表见代理'],'relations':[{'type':'组织履行'}],'reasoning_edges':['外观→信赖'],
                     'norm_ids':['172'],'fact_ids':['f1'],'reasoning_links':[{'fact_id':'f1','outcome_id':'o1'}],
                     'event_dates':['2024-02-01','2024-03-03'],'source_root':'s1','outcome':'单位担责'},
                    {'id':'bad','factors':['职务身份','实际履行'],'issues':['表见代理'],'relations':[{'type':'组织履行'}],'reasoning_edges':['外观→信赖'],
                     'norm_ids':['172'],'fact_ids':['f1'],'reasoning_links':[{'fact_id':'x','outcome_id':'o1'}],
                     'event_dates':['2024-03-02','2024-02-01'],'source_root':'s2','outcome':'单位不担责'}],
 'joint_query':{'factors':['职务身份','实际履行'],'issues':['表见代理'],'relations':[{'type':'组织履行'}], 'reasoning_edges':['外观→信赖'],'norm_ids':['172']}}
class Core(unittest.TestCase):
 def test_01_goal_not_changed(self):
  x=copy.deepcopy(C);m.analyze_research_packet(x,[D]);self.assertEqual(x,C)
 def test_02_dynamic_questions_source(self):
  x=m.generate_element_questions(C,[D]);self.assertTrue(any(q['field']=='authority' for q in x));self.assertTrue(any(q['original_anchors'] for q in x))
 def test_03_no_silent_fake_anchor(self):
  z=m.generate_element_questions({'claim':'认定某不存在的人已签约'},[D]);self.assertFalse(any(a['exact']=='某不存在的人' for q in z for a in q['original_anchors']))
 def test_04_graph_three_domains(self):
  x=m.build_fact_time_graph(C,[D]);self.assertEqual(len(x['responsibility_domains']),3)
 def test_05_graph_order(self):
  x=m.build_fact_time_graph(C,[D]);self.assertEqual(x['chronological_event_ids'],['e1','e2']);self.assertTrue(any(e['kind']=='occurred_before' for e in x['edges']))
 def test_06_no_invented_actor(self):
  x=copy.deepcopy(C);x['events'][0]['actor']='unknown';r=m.build_fact_time_graph(x,[D]);self.assertIn('unknown_actor',[z['type'] for z in r['exceptions']])
 def test_07_no_unverified_gnn_claim(self):
  x=m.build_fact_time_graph(C,[D]);self.assertIn('not_trained_TGNN',x['temporal_model'])
 def test_08_consistent_case_ranks_first(self):
  r=m.rank_causal_consistent_cases(C['joint_query'],C['comparison_cases']);self.assertEqual(r[0]['id'],'good');self.assertFalse(r[0]['causal_logic_flags'])
 def test_09_adverse_case_preserved(self):
  r=m.rank_causal_consistent_cases(C['joint_query'],C['comparison_cases']);self.assertEqual(len(r),2);self.assertTrue(r[1]['causal_logic_flags'])
 def test_10_no_fake_clickable_source(self):
  r=m.rank_causal_consistent_cases(C['joint_query'],C['comparison_cases']);self.assertTrue(all(x['url'] is None for x in r))
 def test_11_no_pseudo_winrate(self):
  r=m.mine_case_associations(C['comparison_cases'],['职务身份'],'单位担责');self.assertNotIn('winning_probability',r);self.assertEqual(r['sample_size'],2)
 def test_12_duplicate_root_compressed(self):
  same=copy.deepcopy(C['comparison_cases']);same[1]['source_root']='s1';r=m.mine_case_associations(same,['职务身份'],'单位担责');self.assertEqual(r['sample_size'],1)
 def test_13_draft_unknown_relation_never_autodeleted(self):
  doc='医院指挥实施。'; graph=m.build_fact_time_graph(C,[D]);r=m.audit_generated_document(doc,[{'text':doc,'relation':{'from':'h','to':'e1','kind':'指挥'}}],[D],[],graph);self.assertEqual(r[0]['problem'],'unmapped_relation_not_disproved');self.assertFalse(r[0]['applied'])
 def test_14_invalid_law_version(self):
  law=[{'id':'L','kind':'statute','effective_from':'2025-01-01'}];body='依据L支持。';r=m.audit_generated_document(body,[{'text':body,'norm_ids':['L'],'event_date':'2024-03-01'}],[D],law,{'edges':[]});self.assertEqual(r[0]['problem'],'norm_not_effective_at_event')
 def test_15_draft_quote_bad(self):
  body='甲组织乙。';cl=[{'text':body,'source_anchors':[{'doc_id':'d1','start':0,'end':3,'exact':'不存在'}]}];r=m.audit_generated_document(body,cl,[D],[],{'edges':[]});self.assertEqual(r[0]['problem'],'source_quote_mismatch')
 def test_16_pipeline_retains_old_fields(self):
  x=m.analyze_research_packet(C,[D]);self.assertIn('ranked_cases',x);self.assertIn('joint_case_ranking',x);self.assertIn('review_rules',x);self.assertEqual(len(x['responsibility_paths_preserved']),3)
 def test_17_missed_norm_not_close_path(self):
  y=copy.deepcopy(C);y['draft_body']='法源待查';y['draft_claims']=[{'text':'法源待查','norm_ids':['UNKNOWN']}];r=m.analyze_research_packet(y,[D]);self.assertEqual(len(r['responsibility_paths_preserved']),3);self.assertEqual(r['draft_consistency_review'][0]['problem'],'norm_id_unlinked')
 def test_18_no_forced_dates_for_empty(self):
  y=copy.deepcopy(C);y['events'][0]['time']=None;z=m.build_fact_time_graph(y,[D]);self.assertEqual(z['chronological_event_ids'],['e2'])
if __name__=='__main__':unittest.main()

class Unified(unittest.TestCase):
 def test_19_one_case_three_branches(self):
  case=copy.deepcopy(C);case['documents']=[{'doc_id':'d1','source_root':'hospital_original','body':D.body}]
  a=m.run_unified_case(case)
  self.assertTrue(a['same_fact_network']);self.assertEqual(len(a['path_separation']),3)
  self.assertIn('unclosed_civil_tracks',a['core']);self.assertIn('dynamic_element_questions',a['research'])
 def test_20_preserve_input_through_unified(self):
  case=copy.deepcopy(C);m.run_unified_case(case);self.assertEqual(case,C)
 def test_21_no_cross_subject_claim(self):
  x=copy.deepcopy(C);x['events'].append({'id':'e3','actor':'b','kind':'impact','time':None,'tags':['犯罪主观故意']})
  graph=m.build_fact_time_graph(x,[D]);self.assertNotIn('犯罪主观故意', next(n['tags'] for n in graph['nodes'] if n['id']=='event:e1'))

class Vector(unittest.TestCase):
 def test_22_joint_sparse_vector(self):
  r=m.joint_sparse_vector({'factors':['医院实际履行'],'issues':['表见代理'],'relations':[{'type':'参与履行'}]});self.assertEqual(len(r),3)
 def test_23_joint_cosine_identical(self):
  x=m.joint_sparse_vector(C['joint_query']);self.assertAlmostEqual(m.cosine_joint_vector(x,x),1.0)
 def test_24_optin_numeric_embedding(self):
  c=copy.deepcopy(C['comparison_cases']);c[0]['embedding']=[1.0,0.0];c[1]['embedding']=[0.0,1.0]
  q=copy.deepcopy(C['joint_query']);q['embedding']=[1.,0.]
  x=m.rank_causal_consistent_cases(q,c);self.assertAlmostEqual(x[0]['provided_dense_embedding_cosine'],1.0)
 def test_25_invalid_numeric_embedding_raises(self):
  with self.assertRaises(ValueError):m.cosine_dense_vector([1,2],[1])

class CommandLine(unittest.TestCase):
 def test_26_full_cli_produces_same_fact_three_tracks(self):
  import tempfile, subprocess,json,sys
  from pathlib import Path
  with tempfile.TemporaryDirectory() as d:
   ip=Path(d)/'input.json';op=Path(d)/'output.json'
   ip.write_text(json.dumps(C,ensure_ascii=False),encoding='utf-8')
   subprocess.run([sys.executable,str(BASE/'scripts/context_engine.py'),'--input',str(ip),'--output',str(op)],check=True,timeout=10,capture_output=True,text=True)
   result=json.loads(op.read_text(encoding='utf-8'))
   self.assertEqual(result['protected_goal'],C['claim'])
   self.assertEqual(len(result['alpha']['parallel_domains']),3)
   self.assertTrue(result['case_core']['civil_paths'])
