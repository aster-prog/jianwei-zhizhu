"""Synthetic-only zero-root registration and five-level scope classification."""
import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import live_engine as live
from test_dynamic_full_scope_v11337 import two_scope, record, FIRST,SECOND,OTHER

class LosslessIntake(unittest.TestCase):
 def test_one_judgment_document_level(self):
  c={'documents':[record('j',FIRST,'民事判决书','裁判全文（仅演示）')]}
  x,m=live._dossier_prepare(c);s=m['original_material_scope_classification']
  self.assertEqual(s['highest_detected_level'],'DOCUMENT_LEVEL')
  self.assertEqual(s['all_user_provided_material_ids_in_intake_order'],['j'])
  self.assertEqual(len(x['documents']),1)
  self.assertFalse(s['declared_dossier_or_court_universe_complete'])
 def test_procedural_level_without_judgment(self):
  x,m=live._dossier_prepare({'attachments':[{'doc_id':'hearing','title':'庭审笔录','text':'当事人提出异议。'}]})
  s=m['original_material_scope_classification']
  self.assertEqual(s['highest_detected_level'],'PROCEDURAL_LEVEL')
  self.assertEqual(s['source_input_paths'][0]['intake_path'],'root.attachments[0]')
  self.assertEqual(x['documents'][0]['body'],'当事人提出异议。')
 def test_cross_instance_is_not_misclassified_as_structural_family(self):
  _,m=live._dossier_prepare(two_scope());s=m['original_material_scope_classification']
  self.assertEqual(s['highest_detected_level'],'CROSS_INSTANCE_LEVEL')
  self.assertIn('WHOLE_CASE_LEVEL',s['detected_levels'])
  self.assertNotIn('STRUCTURAL_FULL_LEVEL',s['detected_levels'])
 def test_one_verified_case_roll_is_case_level(self):
  c=two_scope();c['documents']=c['documents'][:2];c['input_source_scope']='COMPLETE_MAIN_VOLUME'
  c['dossier_inventory']['document_ids']=['f1','f2']
  c['dossier_inventory']['case_document_ids']={FIRST:['f1','f2']}
  c['dossier_inventory']['listing_complete_by_case']={FIRST:True}
  _,m=live._dossier_prepare(c)
  self.assertEqual(m['original_material_scope_classification']['highest_detected_level'],'WHOLE_CASE_LEVEL')
 def test_structural_scope_same_origin_independent_docket(self):
  c=two_scope();extra=record('o1',OTHER,'庭审笔录',f'记载：{FIRST}与{OTHER}同一合同引起的两件诉讼。')
  c['documents'].append(extra);c['input_source_scope']='COMPLETE_SAME_ORIGIN_CASE_FAMILY'
  c['dossier_inventory']['document_ids'].append('o1')
  c['dossier_inventory']['case_document_ids'][OTHER]=['o1']
  c['dossier_inventory']['listing_complete_by_case'][OTHER]=True
  c['dossier_inventory'].update(case_listing_complete=True,expected_case_ids=[FIRST,SECOND,OTHER],
      case_relations=[{'from_case_id':FIRST,'to_case_id':OTHER,
                       'relation_type':'SAME_ORIGIN_DISTINCT_PROCEEDING',
                       'origin_document_id':'o1',
                       'original_quote':f'{FIRST}与{OTHER}同一合同引起的两件诉讼'}])
  _,m=live._dossier_prepare(c)
  s=m['original_material_scope_classification']
  self.assertEqual(s['highest_detected_level'],'STRUCTURAL_FULL_LEVEL')
  self.assertTrue(s['structural_level_verified'])
  self.assertEqual(len(s['all_user_provided_material_ids_in_intake_order']),5)
 def test_material_groups_all_included_in_supplied_order(self):
  c={'documents':[{'doc_id':'d1','title':'民事判决书','body':'文书'}],
    'materials':[{'material_id':'m1','title':'合同','body':'合同全文'}],
    'attachments':[{'attachment_id':'a1','title':'照片','mime_type':'image/png','file_uri':'opaque:img'}],
    'uploaded_files':[{'doc_id':'u1','title':'电子邮件','text':'邮件正文'}],
    'source_files':['/vol/picture.pdf'],
    'evidence_files':[{'doc_id':'e1','title':'银行凭证','extracted_text':'文字层'}],
    'evidence_materials':[{'doc_id':'e2','title':'证言','transcript':'证言原文'}]}
  original=copy.deepcopy(c)
  x,m=live._dossier_prepare(c)
  s=m['original_material_scope_classification']
  self.assertEqual(s['all_user_provided_materials_count'],7)
  self.assertEqual(m['source_count'],7)
  self.assertEqual(m['read_count'],5)
  self.assertEqual(s['unread_ids'],['a1','INPUT:root:source_files:0'])
  self.assertEqual(s['source_input_paths'][3]['intake_path'],'root.uploaded_files[0]')
  self.assertEqual(c,original)
  self.assertEqual(len(x['documents']),7)
  self.assertNotIn('电子邮件',m['unmapped_source_ids'])
 def test_each_nested_case_material_preserved(self):
  c={'documents':[{'doc_id':'root','title':'文件','body':'主文'}],
     'case_family':{'cases':[{'case_id':FIRST,'documents':[{'doc_id':'nested','title':'庭审笔录','body':'法庭记录'}],
       'attachments':[{'doc_id':'p1','title':'截图','mime_type':'image/png'}]}]}}
  x,m=live._dossier_prepare(c);s=m['original_material_scope_classification']
  self.assertEqual(s['all_user_provided_material_ids_in_intake_order'],['root','nested','p1'])
  self.assertEqual(x['documents'][1]['case_id'],FIRST)
  self.assertTrue(s['source_input_paths'][-1]['intake_path'].startswith('case_family.cases[0].attachments'))
  self.assertIn('p1',m['unread_document_ids'])
 def test_unread_file_is_not_claimed_read(self):
  c={'attachments':[{'doc_id':'pic','mime_type':'image/jpeg','file_uri':'opaque'}]}
  _,m=live._dossier_prepare(c)
  self.assertFalse(m['original_material_scope_classification']['all_supplied_text_read'])
  self.assertEqual(m['source_documents'][0]['doc_id'],'pic')
  self.assertEqual(m['source_documents'][0]['read_all_text'],False)
 def test_strict_unread_asset_fails_named_not_erased(self):
  with self.assertRaisesRegex(ValueError,'FULL_DOSSIER_UNREAD_DOCUMENTS.*pic'):
   live._dossier_prepare({'full_dossier_strict':True,'attachments':[{'doc_id':'pic','mime_type':'image/jpeg'}]})
 def test_duplicate_ids_cannot_silently_merge(self):
  c={'documents':[{'doc_id':'A','body':'甲'}],
     'attachments':[{'doc_id':'A','body':'乙'}]}
  _,m=live._dossier_prepare(c)
  ids=m['original_material_scope_classification']['all_user_provided_material_ids_in_intake_order']
  self.assertEqual(ids,['A','A::INPUT_OCCURRENCE_2'])
  self.assertEqual(m['source_count'],2)
  self.assertTrue(m['source_documents'][1]['repeated_identifier_text_conflict'])
  self.assertNotEqual(m['source_documents'][0]['source_root'],m['source_documents'][1]['source_root'])
 def test_duplicate_same_original_twice_no_double_independent_source(self):
  c={'documents':[{'doc_id':'A','title':'民事判决书','body':'甲'}],
     'case_family':{'cases':[{'case_id':FIRST,'documents':[{'doc_id':'A','title':'民事判决书','body':'甲'}]}]}}
  _,m=live._dossier_prepare(c)
  self.assertEqual([r['source_root'] for r in m['source_documents']],['A','A'])
  self.assertEqual(len(m['source_documents']),2)
  self.assertFalse(m['source_documents'][1]['repeated_identifier_text_conflict'])
 def test_duplicate_file_in_full_volume_does_not_invent_missing_original(self):
  c=two_scope()
  c['attachments']=[copy.deepcopy(c['documents'][0])]
  _,m=live._dossier_prepare(c)
  self.assertEqual(m['source_count'],5)
  self.assertEqual(m['original_material_scope_classification']['all_user_provided_materials_count'],5)
  self.assertTrue(m['source_scope']['linked_two_instance_complete'])
 def test_invalid_material_collection_fails_not_discarded(self):
  with self.assertRaises(TypeError):live._dossier_prepare({'attachments':{'doc_id':'a'}})
 def test_additional_material_expands_exact_scope(self):
  c={'documents':[{'doc_id':'A','body':'始'}]}
  _,a=live._dossier_prepare(c);c['attachments']=[{'doc_id':'B','text':'再补'}]
  _,b=live._dossier_prepare(c)
  self.assertEqual(a['source_count'],1);self.assertEqual(b['source_count'],2)
  self.assertEqual(b['original_material_scope_classification']['all_user_provided_material_ids_in_intake_order'],['A','B'])
 def test_reverse_gate_rejects_dropped_source_manifest(self):
  source,manifest=live._dossier_prepare({'documents':[{'doc_id':'A','body':'甲'}, {'doc_id':'B','body':'乙'}]})
  manifest['source_documents'].pop()
  result={'documentary_origin_scope':copy.deepcopy(manifest['source_scope']),
          'original_material_scope_classification':copy.deepcopy(manifest['original_material_scope_classification']),
          'origin_master_action_ledger':{'actions':[]},'strategy_six_questions':{}}
  with self.assertRaisesRegex(AssertionError,'CORE0_SUPPLIED_SOURCE_DROPPED'):
   live._dossier_reverse_gate(source,manifest,result)
 def test_reverse_gate_rejects_modified_source_bytes(self):
  source,manifest=live._dossier_prepare({'documents':[{'doc_id':'A','body':'甲'}]})
  manifest['source_documents'][0]['content_sha256']='0'*64
  result={'documentary_origin_scope':copy.deepcopy(manifest['source_scope']),
          'original_material_scope_classification':copy.deepcopy(manifest['original_material_scope_classification']),
          'origin_master_action_ledger':{'actions':[]},'strategy_six_questions':{}}
  with self.assertRaisesRegex(AssertionError,'CORE0_SUPPLIED_SOURCE_BYTES_CHANGED'):
   live._dossier_reverse_gate(source,manifest,result)
 def test_classifier_not_equal_claim_of_entire_court_dossier(self):
  c={'documents':[{'doc_id':'A','body':'甲'}, {'doc_id':'B','body':'乙'}]}
  _,m=live._dossier_prepare(c);s=m['original_material_scope_classification']
  self.assertTrue(s['supplied_materials_all_registered'])
  self.assertFalse(s['declared_dossier_or_court_universe_complete'])
  self.assertFalse(s['all_supplied_text_read'] is False)
if __name__=='__main__':unittest.main()
