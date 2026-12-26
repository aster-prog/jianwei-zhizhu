"""Independent synthetic source representations; no case record or private original."""
import copy
import hashlib
import unittest
from unittest.mock import patch
from test_dossier_archive_review_main_controller import live, doc, a, synthetic
from test_dossier_responsibility_review import build, chain, run, case_review
import machine_context_corpus as m
import dossier_archive_review as ar
import context_engine as ce

class MachineContext(unittest.TestCase):
    def prepared(self,c):
        source,report=live._dossier_prepare(c)
        return source,report,m.session_for_case(source)
    def test_identical_phrase_distinct_evidentiary_functions_full_context(self):
        text='原告诉称：甲已知悉\n原告另称尚未核实\n被告辩称：甲已知悉\n证据材料：甲已知悉\n本院查明：甲已知悉\n本院认为：甲已知悉\n但另有相反材料\n判决如下：甲已知悉\n附件：甲已知悉'
        _,r,s=self.prepared({'documents':[{'doc_id':'D','body':text}]})
        hits=[c for _,c in s.search(['甲已知悉'])]
        self.assertEqual([c['section'] for c in hits],['claims','defense','evidence','facts','reasoning','result','attachment'])
        self.assertEqual(len({x['evidence_function'] for x in hits}),7)
        for c in hits:
            self.assertEqual(text[c['start']:c['end']],c['exact_hit'])
            self.assertEqual(text.encode()[c['utf8_byte_start']:c['utf8_byte_end']].decode(),c['exact_hit'])
            self.assertTrue(s.verify_capsule(c))
        whole=hits[4]['full_context_ref']['section_refs'][0]
        self.assertIn('但另有相反材料',text[whole['start']:whole['end']])
    def test_multiline_quote_cannot_open_new_court_section(self):
        text='原告诉称：引用旧文书“\n本院查明：甲已知悉\n”但原件未见。\n本院查明：事实尚待核。'
        _,_,s=self.prepared({'documents':[{'doc_id':'Q','body':text}]})
        h=next(c for _,c in s.search(['甲已知悉']))
        self.assertEqual((h['section'],h['parent_section']),('quoted','claims'))
        self.assertEqual(len([r for r in s.sources['Q']['machine_fields'][0]['structure']['sections'] if r['section']=='facts']),1)
    def test_native_supplied_page_table_attachment_and_batch_provenance(self):
        cid='（2026）甲01民初9号';p1='原告诉称：付款';p2='本院查明：付款'
        d={'doc_id':'P','case_id':cid,'mime_type':'application/pdf','page_count':2,'read_page_count':2,
           'pages':[{'page_number':1,'text':p1},{'page_number':2,'text':p2}],
           'version_id':'v2','has_tables':True,'table_count':1,'tables':[{'row_count':2,'column_count':2,'rows':[['项目','金额'],['付款',5]]}],
           'attachment_count':1,'attachment_ids':['A'],'attachments':[{'doc_id':'A','body':'附件：付款'}]}
        c={'documents':[d],'dossier_acquisition_records':[{'case_id':cid,'document_ids':['P'],'batch_id':'B2','volume_id':'V1'}]}
        src,r,s=self.prepared(c)
        self.assertEqual(s.manifest['source_occurrence_ids'],['P','A'])
        self.assertEqual(s.sources['A']['intake_parent_doc_id'],'P')
        root_hits=[c for _,c in s.search(['付款']) if c['doc_id']=='P' and c['source_field']=='body']
        self.assertEqual([c['original_page_numbers'] for c in root_hits],[[1],[2]])
        self.assertEqual([c['section'] for c in root_hits],['claims','facts'])
        self.assertEqual(root_hits[0]['reported_version'],'v2');self.assertEqual(root_hits[0]['reported_batch_links'][0]['batch_id'],'B2')
        cell=next(c for _,c in s.search(['付款']) if c['section']=='table_cell')
        self.assertEqual((cell['cell_coordinate']['row_index'],cell['cell_coordinate']['column_index']),(1,0))
    def test_all_independent_text_fields_and_irrelevant_source_registered(self):
        _,_,session=self.prepared({'documents':[{'doc_id':'D','body':'甲','original_text':'乙','transcript':'丙'},{'doc_id':'X','body':'毫不相干'}]})
        self.assertEqual(session.manifest['source_occurrence_ids'],['D','X'])
        self.assertEqual({c['source_field'] for _,c in session.search(['甲','乙','丙'])},{'body','original_text','transcript'})
        self.assertEqual(session.sources['X']['machine_fields'][0]['exact_supplied_text'],'毫不相干')
    def test_keywords_never_run_prior_to_failed_complete_intake(self):
        c={'claim':'甲','documents':[{'doc_id':'R','body':'本院查明：甲'},{'doc_id':'S','mime_type':'image/png','file_uri':'opaque://scan'}]}
        r=run(c);t=r['claimant_terminal_delivery'];scope=r['machine_calculation_scope']
        self.assertFalse(scope['full_machine_context_intake']['search_open'])
        self.assertEqual(scope['original_supplied_input_preserved'],c)
        self.assertEqual(scope['full_machine_context_intake']['source_occurrence_ids'],['R','S'])
        self.assertEqual(r['machine_context_intake']['source_occurrence_ids'],['R'])
        self.assertEqual(r['origin_master_action_ledger']['actions'],[])
        self.assertEqual(r['responsibility_ledger'],[]);self.assertIsNone(t['selected_branch_id'])
        live.validate_claimant_terminal_delivery(c,r,t)
        bad=copy.deepcopy(r);bad['claimant_terminal_delivery']['machine_calculation_scope']['original_supplied_input_preserved']['documents'].pop()
        with self.assertRaises(AssertionError):live.validate_claimant_terminal_delivery(c,bad,bad['claimant_terminal_delivery'])
        only={'claim':'甲','documents':[c['documents'][1]]}
        with patch.object(live._DOCKET_INTAKE,'preflight',side_effect=AssertionError('early docket')) as d,patch.object(live._ARCHIVE_INTAKE,'review',side_effect=AssertionError('early archive')) as a0:
            blocked=run(only);d.assert_not_called();a0.assert_not_called()
        self.assertTrue(live.validate_machine_context_blocked(only,blocked))
    def test_missing_page_malformed_page_unread_attachment_table_each_close_gate(self):
        bad=[{'page_count':2,'read_page_count':1,'body':'页一'},
           {'body':'页一页二','page_count':2,'pages':[{'page_number':1,'start':0,'end':2,'text':'页一'}]},
           {'body':'有附件','attachment_count':1},
           {'body':'附件','attachments':[{'doc_id':'A','mime_type':'application/pdf'}]},
           {'body':'有表格','table_count':1},
           {'body':'有表格','tables':[{'column_count':2,'rows':[['一']]}]},
           {'body':'半截','body_complete':False},
           {'body':'OCR节录','mime_type':'image/jpeg'}]
        for x in bad:
            with self.subTest(x=x):
                c={'documents':[{'doc_id':'D',**x}]};r=run(c)
                scope=r.get('machine_calculation_scope')
                full=scope['full_machine_context_intake'] if scope else r['machine_context_intake']
                self.assertFalse(full['search_open'])
                self.assertEqual((scope or r['claimant_terminal_delivery'])['original_supplied_input_preserved'],c)
                if scope:self.assertNotIn('A',r['machine_context_intake']['source_occurrence_ids'])
    def test_tampered_manifest_false_open_source_structure_or_omitted_paragraph(self):
        src,r,s=self.prepared({'documents':[{'doc_id':'D','body':'本院查明：甲\n另有乙'}]})
        for key in ('source_root','intake_path','source_title'):
            bad=copy.deepcopy(s.manifest);bad['sources'][0][key]='篡改'
            with self.assertRaisesRegex(AssertionError,'MACHINE_CONTEXT_CORPUS'):m.Session(bad,src['documents'],src['_machine_context_input_registry'])
        bad=copy.deepcopy(s.manifest);bad['sources'][0]['machine_fields'][0]['structure']['paragraphs'].pop()
        with self.assertRaises(AssertionError):m.Session(bad,src['documents'],src['_machine_context_input_registry'])
        unread=[{'doc_id':'X','body':''}];fake=m.build(unread);fake['search_open']=True
        with self.assertRaises(AssertionError):m.Session(fake,unread)
    def test_capsule_tamper_section_source_offset_context_ref(self):
        _,_,s=self.prepared({'documents':[{'doc_id':'D','body':'原告诉称：甲\n后续限定语'}]})
        h=next(c for _,c in s.search(['甲']))
        for key,value in [('section','facts'),('source_root','other'),('start',0),('exact_hit','乙'),('full_context_ref',{}),('containing_paragraph_refs',[])]:
            bad={**h,key:value};self.assertFalse(s.verify_capsule(bad))
    def test_source_quote_cannot_authorize_file_inspection(self):
        c=synthetic();auth=c['documents'][2];old=auth['body'];auth['body']='原告诉称：'+old
        for r in c['dossier_acquisition_records']:
            for k in ('source_anchor','authorization_anchor'):
                if k in r and r[k]['doc_id']==auth['doc_id']:
                    r[k]=a(auth,r[k]['exact'])
        x,g=live._dossier_prepare(c)
        record=g['archive_preflight']['by_case'][0]
        self.assertFalse(record['volume_reviews'])
    def test_terminal_machine_sources_bind_branch_and_no_choice_inference(self):
        c=chain(build());c['documents'].append(doc('ROLE-SYN',c['case_id'],'合成裁判文书','原告诉称：甲提交证据\n被告辩称：甲提交证据\n本院查明：甲提交证据'))
        r=run(c);t=r['claimant_terminal_delivery'];self.assertEqual(t['machine_context_intake'],r['machine_context_intake'])
        branches=t['user_decision_delivery']['branches']
        role_hits=[hit for b in branches for hit in b['machine_context_evidence_refs']['exact_context_hits'] if hit['doc_id']=='ROLE-SYN' and hit['exact_hit']=='提交']
        self.assertTrue({'claims','defense','facts'}<={h['section'] for h in role_hits})
        self.assertTrue(all(b['user_decision']['selected_branch_id'] is None for b in branches))
        self.assertEqual({r['domain'] for r in r['responsibility_ledger']},{'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'})
        h=case_review(r)['actor_purpose_hypotheses'][0]
        self.assertEqual(len(h['purpose_branch_map']['branches']),9)
        bad=dict(t);bad['machine_context_intake']=copy.deepcopy(t['machine_context_intake']);bad['machine_context_intake']['sources'].pop()
        with self.assertRaisesRegex(AssertionError,'MACHINE_CONTEXT_TERMINAL'):live.validate_claimant_terminal_delivery(c,r,bad)
    def test_search_provider_recovers_full_section_not_hit_only(self):
        d=ce.Document('D','原告诉称：提交。\n但不承认材料真实。\n本院查明：另提交。','D','判决书','')
        result=ce.search_judgment(d,{'提交':1})
        seen=[v for v in result.get('keyword_map',[]) if v.get('context_source')]
        self.assertTrue(seen)
        self.assertEqual({x['context_source']['section'] for x in seen},{'claims','facts'})
if __name__=='__main__':unittest.main()
