"""Legal knowledge typed-source and strategy checks: deterministic local tests, NOT live legal database validation."""
import importlib.util, copy, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
s=importlib.util.spec_from_file_location('jwz_law',ROOT/'scripts/governance_linker.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
CASE={'claim':'控方要求军队医院就副院长组织员工实施行为承担单位责任，并审查刑事、党纪责任',
      'defendant':{'name':'解放军某医院','type':'军队单位'},
      'actors':{'a':{'name':'王某','role':'现役副院长'},'h':{'role':'被告医院','entity_type':'organization'}},
      'events':[{'id':'e1','kind':'role','actor':'a','time':'2024-03-01','description':'副院长任职'},
                {'id':'e2','kind':'institution_act','actor':'a','time':'2024-03-02','description':'以医院名义签署协议'},
                {'id':'e3','kind':'staff_performance','actor':'a','time':'2024-03-03','description':'医院人员参与履行'},
                {'id':'e4','kind':'reliance','actor':'a','time':'2024-03-04','description':'相对人形成合理信赖'},
                {'id':'e5','kind':'denial','actor':'h','time':'2024-03-05','description':'医院否认授权'}],
      'party_side':'控方','forum':'拟向有管辖权法院起诉'}
OFFICIAL='https://www.court.gov.cn/zixun/xiangqing/431662.html'
LAW={'id':'L1','kind':'statute','title':'中华人民共和国民法典','article_or_number':'第一百七十二条',
     'url':'https://flk.npc.gov.cn/detail2.html?source=simulated-test','body':'第一百七十二条 行为人没有代理权，相对人有理由相信行为人有代理权的，代理行为有效。',
     'quote':'相对人有理由相信行为人有代理权的','effective_from':'2021-01-01','linked_questions':['Q2']}
CASEBANK={'id':'C1','kind':'reference_case','title':'示例类案（虚构仅供测试，不得外部引用）','url':OFFICIAL,
          'body':'法院查明与法院认为需结合具体事实分析。','quote':'结合具体事实分析',
          'court_found':'副院长行为与履行','court_reason':'单位职权外观及信赖','court_holding':'应按合同和单位履行判断',
          'court_result':'测试占位','case_factors':['医院名义','实际履行'],'linked_questions':['Q2']}
class KnowledgeTests(unittest.TestCase):
 def run_case(self,**kw):
  c=copy.deepcopy(CASE);c.update(kw);return m.build_parallel_review(c)
 def test_01_questions_derived_not_raw_keyword_only(self):
  a=self.run_case();titles=[x['title'] for x in a['legal_knowledge']['questions']]
  self.assertIn('表见代理及单位责任',titles);self.assertIn('军队纪检政治工作保卫并行',titles)
 def test_02_original_claim_unchanged(self):
  c=copy.deepcopy(CASE);original=c['claim'];m.build_parallel_review(c)
  self.assertEqual(c['claim'],original)
 def test_03_single_integrated_entry(self):
  self.assertIn('legal_knowledge',self.run_case())
 def test_04_empty_sources_not_end_case(self):
  x=self.run_case();self.assertIn('表见代理',x['unclosed_civil_tracks']);self.assertEqual(x['legal_knowledge']['source_ledger'],[])
 def test_05_multisource_retrieval_per_question(self):
  k=self.run_case()['legal_knowledge'];self.assertTrue(all(set(t['kind'] for t in q['retrieval'])=={'statute','case','expert','guide'} for q in k['questions']))
 def test_06_actual_quote_matches_local_source(self):
  k=self.run_case(legal_sources=[LAW])['legal_knowledge'];self.assertEqual(len(k['verified_local_excerpt_links']),1)
 def test_07_fake_quote_rejected(self):
  d=copy.deepcopy(LAW);d['quote']='这句原文并不存在';k=self.run_case(legal_sources=[d])['legal_knowledge']
  self.assertEqual(k['verified_local_excerpt_links'],[]);self.assertIn('quoted_text_not_in_original_body',[x['problem'] for x in k['legal_source_anomalies']])
 def test_08_bad_url_no_clickable_citation(self):
  d=copy.deepcopy(LAW);d['url']='https:/abc';k=self.run_case(legal_sources=[d])['legal_knowledge'];self.assertEqual(k['verified_local_excerpt_links'],[])
 def test_09_court_case_not_statute(self):
  k=self.run_case(legal_sources=[CASEBANK])['legal_knowledge'];self.assertIn('参考案例',k['source_ledger'][0]['argument_role']);self.assertNotIn('直接法源',k['source_ledger'][0]['argument_role'])
 def test_10_expert_no_statute_force(self):
  x={'id':'X1','kind':'expert','title':'某专家研究','url':'https://example.org/paper','body':'专业研究认为只是参考','quote':'只是参考'}
  k=self.run_case(legal_sources=[x])['legal_knowledge'];self.assertIn('不能取代',k['source_ledger'][0]['argument_role']) if '不能取代' in k['source_ledger'][0]['argument_role'] else self.assertIn('参考',k['source_ledger'][0]['argument_role'])
 def test_11_version_effect_not_automatic_validity(self):
  k=self.run_case(legal_sources=[LAW])['legal_knowledge'];self.assertIn('end_unknown',k['source_ledger'][0]['effect_for_earliest_event'])
 def test_12_version_not_effective_at_event(self):
  d=copy.deepcopy(LAW);d['effective_from']='2025-01-01';k=self.run_case(legal_sources=[d])['legal_knowledge'];self.assertEqual(k['source_ledger'][0]['effect_for_earliest_event'],'not_yet_effective_at_event')
 def test_13_multiple_law_versions_not_runtime_conflict(self):
  a=copy.deepcopy(LAW);b=copy.deepcopy(LAW);b['id']='L2';b['effective_from']='2025-01-01';k=self.run_case(legal_sources=[a,b])
  self.assertTrue(any(x['type']=='law_version_variation_not_runtime_conflict' for x in k['legal_knowledge']['legal_source_anomalies']))
  self.assertFalse(k['runtime_conflicts'])
 def test_14_case_factors_not_score_prediction(self):
  k=self.run_case(legal_sources=[CASEBANK],comparison_factors=['医院名义','事后否认'])['legal_knowledge'];v=k['case_fact_comparisons'][0]
  self.assertEqual(v['common_factors'],['医院名义']);self.assertEqual(v['different_or_unreported_factors'],['事后否认']);self.assertNotIn('probability',v)
 def test_15_unsupported_case_has_no_holding_prediction(self):
  d=copy.deepcopy(CASEBANK);d['court_reason']='';k=self.run_case(legal_sources=[d],comparison_factors=['医院名义'])['legal_knowledge'];self.assertFalse(k['case_fact_comparisons'][0]['can_claim_comparable_holding'])
 def test_16_link_to_unreal_question_detected(self):
  d=copy.deepcopy(LAW);d['linked_questions']=['Q999'];k=self.run_case(legal_sources=[d])['legal_knowledge'];self.assertIn('link_to_nonexistent_question',[x['problem'] for x in k['legal_source_anomalies']])
 def test_17_duplicate_source_id_is_anomaly(self):
  k=self.run_case(legal_sources=[LAW,LAW])['legal_knowledge'];self.assertIn('missing_or_duplicate_source_id',[x['problem'] for x in k['legal_source_anomalies']])
 def test_18_verified_flag_not_trusted(self):
  d=copy.deepcopy(LAW);d['verified']=True;k=self.run_case(legal_sources=[d])['legal_knowledge'];self.assertFalse(k['source_ledger'][0]['original_webpage_checked_by_this_engine'])
 def test_19_contract_phrase_only(self):
  k=self.run_case(contract_review_rules=[{'id':'R1','phrase':'授权','clause':'医院否认授权'}])['legal_knowledge'];self.assertTrue(k['contract_rule_comparison'][0]['matched']);self.assertIn('文字规则比对',k['contract_rule_comparison'][0]['status'])
 def test_20_case_strategy_preserves_side_and_forum(self):
  k=self.run_case()['legal_knowledge'];self.assertEqual(k['strategy']['side'],'控方');self.assertIn('法院',k['strategy']['court_or_forum'])
 def test_21_military_routes_survive_knowledge_attachment(self):
  x=self.run_case();self.assertEqual(len(x['military_routes']),3)
 def test_22_local_excerpts_not_live_verification(self):
  k=self.run_case(legal_sources=[LAW])['legal_knowledge'];self.assertFalse(k['real_time_database_calls_executed']);self.assertIn('未在本引擎内联网',k['verified_local_excerpt_links'][0]['verification'])
 def test_23_negative_source_no_block(self):
  x=self.run_case(legal_sources=[{'id':'B','kind':'judgment','title':'未有来源','quote':'法无所依'}]);self.assertIn('职务代理',x['unclosed_civil_tracks'])
 def test_25_legal_homepage_rejected_as_citation(self):
  d=copy.deepcopy(LAW);d['url']='https://flk.npc.gov.cn/'
  k=self.run_case(legal_sources=[d])['legal_knowledge']
  self.assertFalse(k['verified_local_excerpt_links']);self.assertIn('generic_homepage_not_a_document_link',[x['problem'] for x in k['legal_source_anomalies']])
 def test_26_judgment_sections_are_original_offsets(self):
  d=copy.deepcopy(CASEBANK)
  d['body']='本院查明：甲到场。\n本院认为：乙有代理权外观。\n判决如下：丙承担责任。'
  d['quote']='乙有代理权外观'
  k=self.run_case(legal_sources=[d])['legal_knowledge']
  secs=k['source_ledger'][0]['document_sections']
  self.assertEqual(len(secs),3)
  self.assertEqual(secs[1]['text'],d['body'][secs[1]['start']:secs[1]['end']])
 def test_27_legal_normative_not_administrative_statute(self):
  d={'id':'J1','kind':'judicial_normative','title':'人民法院案例库建设运行工作规程','url':OFFICIAL,
   'body':'第二十一条 参考入库案例裁判要旨不能作为裁判依据。','quote':'不能作为裁判依据','effective_from':'2024-05-08'}
  k=self.run_case(legal_sources=[d])['legal_knowledge'];self.assertIn('司法规范性文件',k['source_ledger'][0]['argument_role'])
 def test_28_each_event_version_different(self):
  d=copy.deepcopy(LAW);d['effective_from']='2024-03-03'
  k=self.run_case(legal_sources=[d])['legal_knowledge']
  v=k['source_ledger'][0]['effect_for_each_event_date']
  self.assertEqual(v['2024-03-01'],'not_yet_effective_at_event')
  self.assertIn('possible_at_event',v['2024-03-05'])
 def test_29_same_root_not_independent(self):
  a=copy.deepcopy(LAW);a['source_root']='same_writer'
  b=copy.deepcopy(CASEBANK);b['source_root']='same_writer'
  k=self.run_case(legal_sources=[a,b])['legal_knowledge']
  self.assertEqual(len(k['source_dependency_groups']),1)
  self.assertEqual(k['source_dependency_groups'][0]['independent_corroborations'],1)
 def test_24_distinct_authority_source_links(self):
  k=self.run_case(legal_sources=[LAW,CASEBANK])['legal_knowledge'];self.assertEqual(len(k['source_ledger']),2);self.assertNotEqual(k['source_ledger'][0]['argument_role'],k['source_ledger'][1]['argument_role'])
if __name__=='__main__': unittest.main()
