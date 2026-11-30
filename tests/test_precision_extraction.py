"""v0.7.0 judicial text extraction: concrete bindings, not a claimed legal-model benchmark."""
import unittest, importlib.util, copy
from pathlib import Path
P=Path(__file__).resolve().parents[1]/'scripts/governance_linker.py'
s=importlib.util.spec_from_file_location('jwz',P);j=importlib.util.module_from_spec(s);s.loader.exec_module(j)

def case(text,**kwargs):
 d={'claim':'要求被告医院承担单位责任', 'actors':{'a':{'name':'张三','role':'现役副院长'},'b':{'name':'李四','role':'医院工作人员'}, 'h':{'name':'某军队医院','role':'被告医院','entity_type':'organization'}},
 'defendant':{'name':'某军队医院','type':'军队单位'},'institution':{'type':'unknown'},'documents':[{'doc_id':'D1','source_root':'v1','body':text}]}
 d.update(kwargs);return d

class PrecisionExtraction(unittest.TestCase):
 def test_01_one_person_per_action(self):
  o=j.extract_precise_elements(case('张三组织李四签署合同。'))
  self.assertEqual([(e['actor_id'],e['action']) for e in o['events']],[('a','组织'),('b','签署')])
 def test_02_money_two_actors_not_swapped(self):
  o=j.extract_precise_elements(case('张三收取10万元，李四收取20万元。'))
  self.assertEqual([(e['actor_id'],e['amounts'][0]['value_yuan']) for e in o['events']],[('a','100000'),('b','200000')])
 def test_03_dates_forward_from_same_sentence(self):
  o=j.extract_precise_elements(case('2024年3月1日，张三组织李四签署合同。'))
  self.assertEqual({e['date'] for e in o['events']},{'2024-03-01'})
 def test_04_no_date_leak_to_later_sentence(self):
  o=j.extract_precise_elements(case('2024年3月1日张三签署合同。李四收货。'))
  self.assertEqual([e['date'] for e in o['events']],['2024-03-01',None])
 def test_05_organization_not_human(self):
  o=j.extract_precise_elements(case('医院否认授权。'))
  self.assertEqual(o['events'][0]['actor_id'],'h')
  self.assertEqual(o['ambiguous_or_exceptional'],[])
 def test_06_identity_collision_not_silently_merged(self):
  x=case('张三签署合同。')
  x['actors']['a2']={'name':'张三','role':'其他工作人员'}
  o=j.extract_precise_elements(x)
  self.assertIsNone(o['events'][0]['actor_id'])
  self.assertEqual(o['ambiguous_or_exceptional'][0]['type'],'ambiguous_identity')
 def test_07_user_correction_works_only_within_document(self):
  x=case('张三签署合同。')
  x['actors']['a2']={'name':'张三','role':'其他工作人员'}
  x['documents'].append({'doc_id':'D2','source_root':'v2','body':'张三收取5万元。'})
  x['element_corrections']=[{'doc_id':'D1','alias':'张三','actor_id':'a2'}]
  o=j.extract_precise_elements(x)
  self.assertEqual(o['events'][0]['actor_id'],'a2')
  self.assertIsNone(o['events'][1]['actor_id'])
 def test_08_conflicting_corrections_rejected(self):
  x=case('张三签署合同。');x['element_corrections']=[{'doc_id':'D1','alias':'张三','actor_id':'a'},{'doc_id':'D1','alias':'张三','actor_id':'b'}]
  with self.assertRaises(j.ReviewInputError):j.extract_precise_elements(x)
 def test_09_same_name_two_documents_needs_roster(self):
  x={'documents':[{'doc_id':'D1','body':'副院长王恩鑫组织交付。','source_root':'v1'},
                  {'doc_id':'D2','body':'副院长王恩鑫签署合同。','source_root':'v2'}]}
  o=j.extract_precise_elements(x)
  ids=[e['actor_id'] for e in o['events']]
  self.assertEqual(len(ids),3);self.assertEqual(ids[0],ids[1]);self.assertNotEqual(ids[0],ids[2])
 def test_10_exact_offsets_not_summary(self):
  x=case('张三组织李四签署合同。')
  o=j.extract_precise_elements(x)
  for e in o['events']:
   s=e['source'];self.assertEqual(x['documents'][0]['body'][s['start']:s['end']],s['quote'])
 def test_11_false_model_span_not_accepted(self):
  x=case('张三签署合同。');x['model_suggested_events']=[{'doc_id':'D1','start':0,'end':2,'quote':'李四','actor_id':'a','action':'签署'}]
  o=j.extract_precise_elements(x)
  self.assertEqual(len(o['events']),1);self.assertEqual(o['model_annotation_rejections'][0]['reason'],'original_span_mismatch')
 def test_12_model_suggestion_no_actor_grounding_rejected(self):
  x=case('李四签署合同。')
  x['model_suggested_events']=[{'doc_id':'D1','start':0,'end':6,'quote':'李四签署合同','actor_id':'a','action':'签署'}]
  o=j.extract_precise_elements(x)
  self.assertIn('actor_not_grounded_in_quote',str(o['model_annotation_rejections']))
 def test_13_model_suggestion_can_recover_missing_action(self):
  x=case('张三签署合同。')
  x['model_suggested_events']=[{'doc_id':'D1','start':0,'end':6,'quote':'张三签署合同','actor_id':'a','action':'签署'}]
  o=j.extract_precise_elements(x)
  self.assertEqual(len(o['events']),1)
  self.assertEqual(o['model_annotation_rejections'],[])
 def test_14_integration_military_and_civil(self):
  o=j.build_parallel_review(case('2024年3月1日张三组织李四签署合同。医院否认授权。'))
  self.assertEqual(len(o['military_routes']),3)
  self.assertIn('表见代理',o['unclosed_civil_tracks'])
  self.assertIn('element_extraction',o['compact_case_view'])
  self.assertEqual(o['actor_working_assumptions']['a']['party_working_assumption'],'default_party_for_analysis')
 def test_15_same_source_not_independent(self):
  x=case('张三签署合同。');x['documents'].append({'doc_id':'D2','body':'李四收货。','source_root':'v1'})
  o=j.extract_precise_elements(x)
  self.assertEqual({d['root'] for d in o['original_documents']},{'v1'})
 def test_16_unknown_action_no_made_up_guilt(self):
  o=j.extract_precise_elements(case('张三涉嫌诈骗100万元。'))
  self.assertEqual(o['events'],[])
  self.assertTrue(o['no_unverified_criminal_verdict'])
 def test_17_invalid_document_duplicate_refused(self):
  x=case('张三签署合同。');x['documents'].append(copy.deepcopy(x['documents'][0]))
  with self.assertRaises(j.ReviewInputError):j.extract_precise_elements(x)
 def test_18_missing_documents_do_not_break_existing_flow(self):
  x=case('张三签署合同。');x.pop('documents');o=j.build_parallel_review(x)
  self.assertNotIn('precision_elements',o)
 def test_19_identity_alias_no_unfounded_auto_merge(self):
  x=case('张三签署合同。');x['actors']['a']['aliases']=['张师长']
  o=j.extract_precise_elements(x);self.assertEqual(o['events'][0]['actor_id'],'a')
 def test_20_explicit_nonparty_inherited_from_base(self):
  x=case('张三组织李四。');x['actors']['a']['party_member']=False
  o=j.build_parallel_review(x)
  self.assertFalse(o['actor_working_assumptions']['a']['party_review_trigger'])
 def test_21_original_input_unchanged(self):
  x=case('张三签署合同。'); original=copy.deepcopy(x)
  j.build_parallel_review(x)
  self.assertEqual(x,original)
 def test_22_model_conflict_not_override_existing_actor(self):
  x=case('张三组织李四签署合同。')
  text=x['documents'][0]['body']
  x['model_suggested_events']=[{'doc_id':'D1','start':0,'end':len(text)-1,'quote':text[:-1],
      'actor_id':'a','action':'签署'}]
  o=j.extract_precise_elements(x)
  self.assertEqual(next(e['actor_id'] for e in o['events'] if e['action']=='签署'),'b')
  self.assertIn('actor_conflicts_with_source_binding',str(o['model_annotation_rejections']))
 def test_23_no_military_type_leak_across_calls(self):
  x=case('张三签署合同。')
  y=copy.deepcopy(x);y['defendant']={'name':'某公立医院'};y['actors']['h']['name']='某公立医院'
  first=j.build_parallel_review(x);second=j.build_parallel_review(y)
  self.assertEqual(len(first['military_routes']),3)
  self.assertEqual(len(second['military_routes']),0)
  self.assertEqual(y['institution']['type'],'unknown')

if __name__=='__main__':unittest.main()
