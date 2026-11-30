"""Deterministic integration tests: Shanghai evidence workflow, legal-graph auditor, and DISC syllogisms."""
import importlib.util,sys,copy,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('jwz_new',ROOT/'scripts/context_engine.py')
m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
DOCUMENTS=[{'doc_id':'D1','source_root':'单位原件','body':'副院长甲以医院名义组织交易。\n医院人员乙实际参与履行。'},
 {'doc_id':'D2','source_root':'相对人材料','body':'相对人因院方履行形成信赖。'},
 {'doc_id':'D3','source_root':'医院答复','body':'医院后来否认授权。'}]
BASE={
 'claim':'控方要求军队医院承担单位民事责任，并调查副院长个人涉嫌犯罪及组织纪律责任',
 'actors':{'a':{'name':'甲','role':'现役副院长'},'b':{'name':'乙','role':'军队医院工作人员'},'h':{'name':'医院','entity_type':'organization'}},
 'defendant':{'name':'某军队医院','type':'军队单位'},'institution':{'type':'military'},
 'events':[{'id':'e1','kind':'institution_act','actor':'a','time':'2023-03-01','description':'甲以医院名义组织交易','evidence_refs':['D1']},
           {'id':'e2','kind':'staff_performance','actor':'b','time':'2023-03-02','description':'乙实际参与','evidence_refs':['D1']},
           {'id':'e3','kind':'reliance','actor':'b','time':'2023-03-03','description':'相对人形成信赖','evidence_refs':['D2']},
           {'id':'e4','kind':'denial','actor':'h','time':'2023-04-01','description':'医院否认授权','evidence_refs':['D3']}],
 'documents':DOCUMENTS,'legal_issues':['表见代理'],
 'legal_sources':[{'id':'L1','kind':'statute','title':'测试用法条','body':'条款内容需要适用条件','quote':'适用条件',
                   'source_root':'法规来源','linked_events':['e1'],'linked_questions':['表见代理']},
                  {'id':'X1','kind':'expert','title':'专家意见','body':'专家认为应注意身份','quote':'应注意身份',
                   'source_root':'法规来源','linked_events':['e2']}],
 'fact_assertions':[{'id':'f1','event_id':'e1','status':'supported'},
                    {'id':'f2','event_id':'e2','status':'supported'}],
 'legal_rule_checks':[{'id':'R1','norm_source_id':'L1','domain':'unit_civil','required_fact_ids':['f1','f2'],
                       'effect':'在法定条件成立时单位承担责任'}]
}
class MultiSource(unittest.TestCase):
 def make(self,**changes):
  d=copy.deepcopy(BASE);d.update(changes);return d
 def review_case(self,**changes):return m.run_unified_case(self.make(**changes))
 def test01_three_paths_same_graph(self):
  r=self.review_case();self.assertTrue(r['research']['responsibility_consistency']['same_event_cross_domain_edges_complete']);self.assertEqual(len(r['path_separation']),3)
 def test02_original_claim_input_unchanged(self):
  d=self.make();before=copy.deepcopy(d);m.run_unified_case(d);self.assertEqual(before,d)
 def test03_local_quote_verified_not_online(self):
  r=self.review_case()['research']['research_audit_adjudication'];self.assertEqual(r['locally_verified_count'],2);self.assertFalse(r['external_calls_executed']);self.assertTrue(all(not s['webpage_opened'] for s in r['researcher_candidates']))
 def test04_expert_not_statute(self):
  r=self.review_case()['research']['research_audit_adjudication'];x=next(v for v in r['researcher_candidates'] if v['source_id']=='X1');self.assertEqual(x['type'],'commentary')
 def test05_source_root_not_duplicate_independence(self):
  r=self.review_case()['research']['research_audit_adjudication'];self.assertEqual(len(r['source_root_groups']['法规来源']),2)
 def test06_no_false_online_citation(self):
  r=self.review_case()['research']['research_audit_adjudication'];self.assertIsNone(r['researcher_candidates'][0]['url'])
 def test07_fake_quote_not_accepted(self):
  l=copy.deepcopy(BASE['legal_sources']);l[0]['quote']='原文里不存在的文字';r=self.review_case(legal_sources=l)['research']['research_audit_adjudication'];self.assertEqual(r['locally_verified_count'],1);self.assertIn('quote_not_in_supplied_original',[z['issue'] for z in r['anomalies']])
 def test08_nonexistent_event_flag(self):
  l=copy.deepcopy(BASE['legal_sources']);l[0]['linked_events']=['E_NOT_EXISTS'];r=self.review_case(legal_sources=l)['research']['research_audit_adjudication'];self.assertIn('linked_event_not_found',[a['issue'] for a in r['anomalies']])
 def test09_syllogism_not_guilt(self):
  r=self.review_case()['research']['legal_syllogisms'][0];self.assertEqual(r['minor_premise_supported_ids'],['f1','f2']);self.assertEqual(r['conclusion_status'],'conditional_issue_for_legal_review')
 def test10_missing_condition_not_forced_true(self):
  rule=copy.deepcopy(BASE['legal_rule_checks']);rule[0]['required_fact_ids'].append('f3');r=self.review_case(legal_rule_checks=rule)['research']['legal_syllogisms'][0];self.assertEqual(r['missing_conditions'],['f3'])
 def test11_expert_cannot_be_norm_major(self):
  rule=copy.deepcopy(BASE['legal_rule_checks']);rule[0]['norm_source_id']='X1';r=self.review_case(legal_rule_checks=rule)['research']['legal_syllogisms'][0];self.assertFalse(r['norm_local_excerpt_verified'])
 def test12_no_unsupported_source_closes_unit_civil(self):
  r=self.review_case(legal_sources=[]) ;self.assertIn('表见代理',r['core']['unclosed_civil_tracks'])
 def test13_same_fact_opposite_flag(self):
  body=DOCUMENTS[0]['body'];t='副院长甲以医院名义组织交易。';st=body.index(t)
  assertions=[{'issue_id':'授权','actor_id':'a','event_id':'e1','fact_time':'2023-03-01','doc_id':'D1','start':st,'end':st+len(t),'exact':t,'polarity':'supports'},
              {'issue_id':'授权','actor_id':'a','event_id':'e1','fact_time':'2023-03-01','doc_id':'D1','start':st,'end':st+len(t),'exact':t,'polarity':'opposes'}]
  flags=self.review_case(evidence_assertions=assertions)['research']['evidence_fact_exceptions'];self.assertTrue(any(f['type']=='same_fact_opposing_evidence' for f in flags))
 def test14_different_actor_not_misread_conflict(self):
  t='副院长甲以医院名义组织交易。';st=DOCUMENTS[0]['body'].index(t)
  assertions=[{'issue_id':'授权','actor_id':a,'event_id':'e1','fact_time':'2023-03-01','doc_id':'D1','start':st,'end':st+len(t),'exact':t,'polarity':p}
              for a,p in [('a','supports'),('b','opposes')]]
  self.assertEqual(self.review_case(evidence_assertions=assertions)['research']['evidence_fact_exceptions'],[])
 def test15_quote_wrong_offset_flag(self):
  a={'issue_id':'授权','actor_id':'a','event_id':'e1','doc_id':'D1','start':0,'end':2,'exact':'此处不存在','polarity':'supports'}
  self.assertEqual(self.review_case(evidence_assertions=[a])['research']['evidence_fact_exceptions'][0]['type'],'evidence_quote_unverified')
 def test16_stage_difference_is_not_plugin_fault(self):
  records=[{'stage':'侦查','event_id':'e1','field':'授权','position':'未经授权'},
           {'stage':'起诉','event_id':'e1','field':'授权','position':'是否授权待核'}]
  r=self.review_case(procedure_records=records);self.assertEqual(len(r['research']['procedure_stage_differences']),1);self.assertEqual(r['core']['runtime_conflicts'],[])
 def test17_same_stage_position_no_exception(self):
  records=[{'stage':'侦查','event_id':'e1','position':'已扣押'}, {'stage':'起诉','event_id':'e1','position':'已扣押'}]
  self.assertEqual(self.review_case(procedure_records=records)['research']['procedure_stage_differences'],[])
 def test18_no_extra_user_document_required(self):
  r=self.review_case(legal_sources=[],evidence_assertions=[]);self.assertTrue(r['research']['responsibility_consistency']['same_event_cross_domain_edges_complete'])
 def test19_no_extra_model_believed_deployed(self):
  r=self.review_case();self.assertEqual(r['research']['research_audit_adjudication']['external_calls_executed'],False)
 def test20_local_anchor_exact(self):
  r=self.review_case()['research']['research_audit_adjudication'];s=next(a for a in r['researcher_candidates'] if a['source_id']=='L1');
  self.assertEqual(BASE['legal_sources'][0]['body'][slice(*s['body_span'])],s['exact_quote'])
if __name__=='__main__':unittest.main()

class HybridAndCitationTests(unittest.TestCase):
 def sample(self):
  d=copy.deepcopy(BASE);return d
 def test21_hybrid_terms_are_only_supplied(self):
  d=self.sample();d['retrieval_expansions']=['善意信赖'];d['legal_sources'][0]['search_terms']=['善意信赖']
  r=m.run_unified_case(d)['research']['research_audit_adjudication']
  self.assertEqual(next(x for x in r['researcher_candidates'] if x['source_id']=='L1')['retrieval_channels']['verified_query_expansions'],1)
 def test22_linked_source_must_exist(self):
  d=self.sample();d['legal_sources'][0]['related_source_ids']=['BAD']
  r=m.run_unified_case(d)['research']['research_audit_adjudication']
  self.assertIn('linked_legal_source_not_found',[x['issue'] for x in r['anomalies']])
 def test23_declared_source_link_does_not_claim_norm_hierarchy(self):
  d=self.sample();d['legal_sources'][0]['related_source_ids']=['X1']
  r=m.run_unified_case(d)['research']['research_audit_adjudication']
  self.assertIn('declared_source_relation_not_legal_precedence',[x['relationship'] for x in r['edges']])
 def test24_syllogism_minor_premise_not_evidence_without_anchor(self):
  r=m.run_unified_case(self.sample())['research']['legal_syllogisms'][0]
  self.assertEqual(r['unanchored_premises'],['f1','f2'])

class AnchorForgery(unittest.TestCase):
 def test25_boolean_claim_of_verified_anchors_is_not_evidence(self):
  d=copy.deepcopy(BASE);d['fact_assertions'][0]['verified_original_anchors']=True
  r=m.run_unified_case(d)['research']['legal_syllogisms'][0]
  self.assertIn('f1',r['unanchored_premises'])
 def test26_exact_original_span_is_accepted(self):
  d=copy.deepcopy(BASE);txt='副院长甲以医院名义组织交易。';st=d['documents'][0]['body'].find(txt)
  d['fact_assertions'][0]['verified_original_anchors']=[{'doc_id':'D1','start':st,'end':st+len(txt),'exact':txt}]
  r=m.run_unified_case(d)['research']['legal_syllogisms'][0]
  self.assertNotIn('f1',r['unanchored_premises']);self.assertIn('f2',r['unanchored_premises'])
 def test27_fabricated_span_is_not_accepted(self):
  d=copy.deepcopy(BASE);d['fact_assertions'][0]['verified_original_anchors']=[{'doc_id':'D1','start':0,'end':4,'exact':'不存在的四字'}]
  self.assertIn('f1',m.run_unified_case(d)['research']['legal_syllogisms'][0]['unanchored_premises'])
