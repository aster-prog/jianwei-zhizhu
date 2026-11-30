"""Judge segmentation, ranking, norm timeline and scope-stable rules: synthetic cases only."""
import unittest,sys,importlib.util
from pathlib import Path
S=Path(__file__).resolve().parents[1]/'scripts/context_engine.py'
s=importlib.util.spec_from_file_location('jwzctx',S);m=importlib.util.module_from_spec(s);sys.modules[s.name]=m;s.loader.exec_module(m)
BODY='审理经过：2024年2月1日立案。\n诉讼请求：医院承担责任。\n争议焦点：医院实际履行与合理信赖。\n本院查明：副院长甲以医院名义签订合同，工作人员乙实际履行。\n本院认为：相对人合理信赖，有权利外观。\n判决如下：医院承担责任。'
DOC=m.Document('CASE1',BODY,'court-source','判决书')
class JudgmentTests(unittest.TestCase):
 def test_segments_preserve_offsets(self):
  parts=m.segment_judgment(DOC);self.assertEqual(len(parts),6)
  self.assertTrue(all(BODY[p['start']:p['end']]==p['text'] for p in parts))
 def test_fields_and_reverse_analysis(self):
  trace=m.reverse_holding_trace(DOC,{'合理信赖':3})
  self.assertEqual([x['section'] for x in trace['trace']],['result','reasoning','facts','issues'])
  self.assertFalse(trace['missing_sections'])
 def test_custom_weights_change_rank(self):
  a=m.search_judgment(DOC,{'实际履行':1,'合理信赖':1},section_weights={'facts':4,'reasoning':1,'issues':1})
  b=m.search_judgment(DOC,{'实际履行':1,'合理信赖':6},section_weights={'facts':1,'reasoning':6,'issues':1})
  self.assertEqual(a['ranked_sections'][0]['section'],'facts');self.assertEqual(b['ranked_sections'][0]['section'],'reasoning')
 def test_keyword_offsets_highlight_and_plot(self):
  x=m.search_judgment(DOC,{'合理信赖':4}); self.assertEqual(x['term_frequency']['合理信赖'],2)
  self.assertEqual(x['keyword_position_bars'][0]['occurrences'],2)
  for hit in x['keyword_map']:self.assertEqual(BODY[hit['start']:hit['end']],hit['term'])
 def test_timeline_no_made_up_dates(self):
  a=m.judgment_timeline(DOC);self.assertEqual([z['date'] for z in a],['2024-02-01'])
 def test_sections_unchanged_on_empty(self):
  self.assertEqual(m.segment_judgment(m.Document('x','hello','src'))[0]['text'],'hello')
 def test_case_ranking_factors_and_court_separate(self):
  c=[{'id':'guiding','source_tier':'guiding_case','court_tier':'basic','factors':['合理信赖']},
     {'id':'higher','source_tier':'ordinary_judgment','court_tier':'high','court_id':'H1','factors':['实际履行','合理信赖']}]
  r=m.rank_comparable_cases(c,['实际履行','合理信赖'],target_court_ancestors=['H1'])
  self.assertEqual(r[0]['id'],'higher');self.assertEqual(r[1]['case_status'],'guiding_case_requires_reference')
  self.assertTrue(all('fact_score' in x and 'source_score' in x and 'court_score' in x for x in r))
 def test_court_not_automatically_precedent(self):
  x=m.rank_comparable_cases([{'id':'h','court_id':'H1','court_tier':'high','factors':['代理']}],['代理'],target_court_ancestors=['H1'])
  self.assertEqual(x[0]['case_status'],'persuasive_only_no_automatic_binding')
 def test_version_event_alignment(self):
  norms=[{'id':'L1','kind':'statute','effective_from':'2025-01-01','effective_to':None}]
  graph=m.law_relationship_graph(norms,[],[{'id':'e1','time':'2024-03-01'},{'id':'e2','time':'2025-03-01'}])
  self.assertEqual(graph['event_norm_alignment'][0]['norms'][0]['status'],'not_effective_yet')
  self.assertEqual(graph['event_norm_alignment'][1]['norms'][0]['status'],'in_supplied_interval_official_verification_required')
 def test_invalid_norm_link_identified(self):
  g=m.law_relationship_graph([{'id':'X'}],[{'from':'X','to':'Y','type':'quotes'}],[])
  self.assertEqual(len(g['invalid_edges']),1)
 def test_multiple_responsibility_tracks_survive(self):
  facts=[{'id':'f1','actor_id':'leader','tags':['领导职务','医院名义']},{'id':'f2','actor_id':'leader','tags':['实际履行']},
         {'id':'f3','actor_id':'employee','tags':['合同诈骗疑点']}]
  rules=[{'id':'civil','issue':'表见代理','required_fact_tags':['领导职务','医院名义'],'norm_ids':['L170']},
         {'id':'criminal','issue':'个人涉刑','required_fact_tags':['合同诈骗疑点'],'norm_ids':['K1']}]
  y=m.apply_review_rules(facts,rules)
  self.assertTrue(any(z['triggered'] and z['rule_id']=='civil' for z in y['evaluations']))
  self.assertTrue(any(z['triggered'] and z['rule_id']=='criminal' for z in y['evaluations']))
 def test_cross_actor_fact_contamination_blocked(self):
  facts=[{'id':'1','actor_id':'A','tags':['名义']},{'id':'2','actor_id':'B','tags':['履行']}]
  rule=[{'id':'r','issue':'代理','required_fact_tags':['名义','履行']}]
  o=m.apply_review_rules(facts,rule);self.assertFalse(any(z['triggered'] for z in o['evaluations']))
 def test_document_revision_does_not_apply(self):
  r={'evaluations':[{'rule_id':'r','triggered':True,'preferred_position':'建议补强授权外观','alternative_position':'备位侵权'}]}
  ops=m.locate_document_revision('被告承担责任。',r,[{'rule_id':'r','start':0,'end':2}])
  self.assertEqual(ops[0]['exact_original'],'被告');self.assertFalse(ops[0]['applied'])
 def test_no_fabricated_links(self):
  x=m.rank_comparable_cases([{'id':'c','title':'示例','factors':['代理'],'url':None}],['代理'])
  self.assertFalse(x[0]['usable_as_authority'])
 def test_original_query_kept(self):
  q=m.query_plan('这个还有表见代理','让单位承担责任',prior_subject='军队医院');self.assertEqual(q.locked_goal,'让单位承担责任')
 def test_context_exact(self):
  q=m.restore_context('实际履行',[DOC]);self.assertTrue(all(m.verify_exact(z,[DOC]) for z in q))
if __name__=='__main__':unittest.main()
