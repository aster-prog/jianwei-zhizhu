"""Isolated user-case-free test: full documentary source does not become a keyword-only case."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import live_engine as live
import role_duty_engine as duties

class FullDossierRootTest(unittest.TestCase):
    def case(self):
        return {'full_dossier_strict':True,
                'dossier_inventory':{'source':'DOCUMENTED_TEST_INVENTORY','listing_complete':True,
                                     'document_ids':['first','second','appeal','misc']},
                'documents':[
            {'doc_id':'first','title':'（2025）甲01民初100号合并审理申请书',
             'case_id':'（2025）甲01民初100号','date':'2025-11-21',
             'received_at':'2026-05-25',
             'body':'合并审理申请书\n委托诉讼代理人：张三，甲乙律师事务所律师\n申请合并（2025）甲01民初100号和（2025）甲01民初200号，两案基于同一装修工程。'},
            {'doc_id':'second','title':'（2025）甲01民初200号民事判决书',
             'body':'民事判决书\n委托诉讼代理人：张三，甲乙律师事务所律师\n本院于2025年12月2日立案受理后，依法适用普通程序进行审理。\n审判长李某\n二〇二六年五月十四日\n书记员王某'},
            {'doc_id':'appeal','title':'（2026）甲01民终300号民事裁定书',
             'body':'民事裁定书\n不服（2025）甲01民初200号民事判决，向本院提起上诉。\n委托诉讼代理人：张三，甲乙律师事务所律\n师\n审判长李某\n二〇二六年九月十七日\n书记员王某'},
            {'doc_id':'misc','title':'工地设备照.jpg','body':'装饰面层有现场照片，申请法院依法审查。'}]}
    def test_full_document_content_coverage_and_no_aliasing(self):
        src,a=live._dossier_prepare(self.case())
        self.assertEqual(a['source_count'],4)
        self.assertEqual(a['read_count'],4)
        self.assertEqual(len(a['source_documents']),4)
        self.assertEqual(a['unmapped_source_ids'],['misc'])
        self.assertEqual(len({x['content_sha256'] for x in a['source_documents']}),4)
        self.assertTrue(a['complete'])
        self.assertEqual(len(a['lawyer_appearances']),3)
        self.assertEqual(len({r['case_id'] for r in a['lawyer_appearances']}),3)
        self.assertEqual(len(duties._rows(src)),3)
    def test_court_narrative_date_and_original_appeal_link(self):
        src,a=live._dossier_prepare(self.case())
        byid={r['case_id']:r for r in src['case_family']['cases']}
        self.assertEqual(byid['（2026）甲01民终300号']['parent_case_id'],'（2025）甲01民初200号')
        self.assertTrue(src['case_family']['asserted_same_transaction'])
        self.assertEqual(src['case_family']['origin_evidence_refs'],['first'])
        d=live._stage_and_duration_review(src,a,{})
        m={r['case_id']:r for r in d['case_stage_chronology']}
        self.assertEqual(m['（2025）甲01民初200号']['observed_elapsed_calendar_days'],163)
        self.assertEqual(m['（2025）甲01民初200号']['nominal_term_review']['nominal_deadline'],'2026-06-02')
        self.assertFalse(m['（2025）甲01民初200号']['nominal_term_review']['observed_end_after_nominal'])
        self.assertEqual(m['（2025）甲01民初200号']['decision_origins'][0]['status'],'SIGNATURE_DATE_NOT_LEGAL_EFFECTIVE_DATE')
        self.assertEqual(len(m['（2026）甲01民终300号']['upstream_downstream_stage_records']),1)
    def test_cannot_fake_full_dossier_when_body_missing(self):
        c=self.case();c['documents'][0]['body']=''
        with self.assertRaisesRegex(ValueError,'FULL_DOSSIER_UNREAD_DOCUMENTS'):
            live._dossier_prepare(c)
    def test_strict_inventory_missing_or_partial_blocks(self):
        c=self.case();c.pop('dossier_inventory')
        _,partial=live._dossier_prepare(c)
        self.assertEqual(partial['source_scope']['input_scope_mode'],'RECEIVED_DOCUMENTS')
        self.assertTrue(partial['complete'])  # supplied text, NOT the court roll
        self.assertFalse(partial['complete_original_main_volume'])
        c=self.case();c['documents'].pop()
        with self.assertRaisesRegex(ValueError,'FULL_DOSSIER_INVENTORY_UNVERIFIED_OR_INCOMPLETE'):
            live._dossier_prepare(c)
        with self.assertRaisesRegex(ValueError,'FULL_DOSSIER_NO_DOCUMENTS_SUPPLIED'):
            live._dossier_prepare({'full_dossier_strict':True,'documents':[]})

    def test_unread_doc_non_strict_still_exposed(self):
        c=self.case();c['full_dossier_strict']=False;c['documents'][1]['body']=''
        _,a=live._dossier_prepare(c)
        self.assertEqual(a['unread_document_ids'],['second'])
        self.assertFalse(a['complete'])
    def test_source_title_not_an_action_by_person(self):
        src,a=live._dossier_prepare(self.case())
        j=next(x for x in src['case_family']['cases'] if x['case_id']=='（2025）甲01民初200号')
        r=j['original_procedure_records'][0]
        self.assertFalse('actor_id' in r)
        self.assertTrue(r['documentary_event_only_not_verified_filing_or_truth'])
        self.assertEqual(r['source_ref'],'second')
    def test_return_no_documents_is_not_false_full_case(self):
        _,a=live._dossier_prepare({'goal':'某争议'})
        self.assertFalse(a['complete'])
        self.assertEqual(a['mode'],'NO_FULL_DOCUMENTS_SUPPLIED')
    def test_letter_firm_appears_as_candidate(self):
        r={'documents':[{'doc_id':'f','case_id':'（2025）甲01民初001号','title':'律师事务所函',
          'body':'甲乙律师事务所 函\n现本所接受委托，指派 张三 律师为其代理人。'}]}
        s,a=live._dossier_prepare(r)
        self.assertEqual(a['lawyer_appearances'][0]['firm'],'甲乙律师事务所')
        self.assertEqual(duties._rows(s)[0]['name'],'张三')
    def test_organization_id_resolves_without_inventing_staff(self):
        c={'organizations':{'firm01':{'name':'甲乙律师事务所','sector':'LEGAL'}}}
        actor={'name':'张三','position':'律师','organization_id':'firm01'}
        result=duties._lawyer_firm_candidates(actor,'律师',c)
        self.assertEqual(result['candidates'][0]['name'],'甲乙律师事务所')
        self.assertTrue(result['actual_registration_and_branch_obligations_pending'])
    def test_same_name_two_firms_kept_distinct(self):
        c=self.case();c['documents'][2]['body']=c['documents'][2]['body'].replace('甲乙律师事务所','另一律师事务所')
        src,a=live._dossier_prepare(c)
        self.assertEqual(len({h['firm'] for h in a['lawyer_appearances']}),2)
        self.assertEqual(len(duties._rows(src)),3)
    def test_reverse_root_gate_rejects_drop_even_after_preflight(self):
        case,manifest=live._dossier_prepare(self.case())
        r={'origin_master_action_ledger':{'actions':[]},'role_duty_obligation_audit':{'roles':[]},
           'strategy_six_questions':{'procedural_instance_and_related_case_inheritance':[]}}
        with self.assertRaisesRegex(AssertionError,'FULL_DOSSIER_REVERSE_COVERAGE_GAP'):
            live._dossier_reverse_gate(case,manifest,r)
        case['full_dossier_strict']=False
        review=live._dossier_reverse_gate(case,manifest,r)
        self.assertEqual(review['status'],'INCOMPLETE_DO_NOT_CLAIM_FULL_DOSSIER')
        self.assertTrue(review['unmapped_sources_cannot_be_described_as_no_anomalies'])
    def test_reverse_root_gate_validates_source_roles_and_stage(self):
        case,manifest=live._dossier_prepare(self.case())
        acts=[{'record_id':r['record_id'],'case_id':r['case_id'],'source_field':'original_procedure_records'}
              for r in manifest['mapped_record_ids']]
        roles=[{'actor_id':r['case_id']+'::'+r['actor_local_id'],'institution':r['firm']}
               for r in manifest['lawyer_appearances']]
        stages=[{'from_case_id':'（2025）甲01民初200号','to_case_id':'（2026）甲01民终300号'}]
        result={'origin_master_action_ledger':{'actions':acts},
          'role_duty_obligation_audit':{'roles':roles},
          'strategy_six_questions':{'procedural_instance_and_related_case_inheritance':stages}}
        self.assertEqual(live._dossier_reverse_gate(case,manifest,result)['status'],
                         'SOURCE_ACTION_AND_ROLE_STAGE_COVERAGE_PASSED')
        result['role_duty_obligation_audit']['roles'].pop()
        with self.assertRaisesRegex(AssertionError,'FULL_DOSSIER_REVERSE_COVERAGE_GAP'):
            live._dossier_reverse_gate(case,manifest,result)

    def test_same_lawyer_cross_case_triggers_both_positive_and_prohibition_duties(self):
        case,manifest=live._dossier_prepare(self.case())
        duty=live._continuing_attorney_source_review(manifest)
        self.assertEqual(duty['candidate_count'],1)
        row=duty['review_candidates'][0]
        self.assertEqual(len(row['case_ids']),3)
        self.assertIn('利益冲突审查',row['firm_management_duty_activation'])
        self.assertIn('同一案件双方代理及其他法定利益冲突',row['prohibition_review'])
        self.assertFalse(row['possible_adverse_side_conflict_requires_client_roles'])
        self.assertTrue(row['criminal_or_firm_fault_not_inferred_from_continuity'])
        self.assertTrue(row['original_event_liability_paths_not_borrowed'])

    def test_no_case_overwrite_of_original_source(self):
        c=self.case();c['case_family']={'cases':[{'case_id':'（2025）甲01民初200号','parent_case_id':None,'claim_ids':['c1']} ]}
        src,a=live._dossier_prepare(c)
        self.assertEqual(next(x for x in src['case_family']['cases'] if x['case_id']=='（2025）甲01民初200号')['claim_ids'],['c1'])
        self.assertEqual(len(c['case_family']['cases']),1)

if __name__=='__main__':unittest.main()

class DynamicCourtRecordScopeTest(unittest.TestCase):
    def judgment(self, did='j', cid='（2025）甲01民初101号'):
        return {'doc_id':did,'case_id':cid,'title':cid+'民事判决书',
                'body':'民事判决书\n本院于2025年11月1日立案受理。\n原告请求付款，反诉请求返还。\n本院认为应分别审查请求与抗辩。\n判决如下：驳回反诉。\n审判长某某\n二〇二六年五月十四日\n书记员某某'}
    def test_judgment_only_is_full_within_available_judgment_without_roll_inventory(self):
        obj={'full_dossier_strict':True,'documents':[self.judgment()]}
        src,m=live._dossier_prepare(obj)
        self.assertEqual(m['source_scope']['input_scope_mode'],'ADJUDICATION_DOCUMENTS')
        self.assertTrue(m['complete'])
        self.assertFalse(m['complete_original_main_volume'])
        self.assertEqual(m['source_scope']['per_case'][0]['documentary_scope'],
                         'SUPPLIED_ADJUDICATION_DOCUMENTS_FULL_TEXT')
        self.assertEqual(src['case_family']['cases'][0]['original_procedure_records'][0]['description'],obj['documents'][0]['body'])
    def test_complete_roll_requires_verified_manifest_even_with_judgment(self):
        obj={'full_dossier_strict':True,'input_source_scope':'COMPLETE_MAIN_VOLUME',
             'documents':[self.judgment()]}
        with self.assertRaisesRegex(ValueError,'INVENTORY'):
            live._dossier_prepare(obj)
    def test_main_volume_has_higher_scope_if_original_roll_inventory_complete(self):
        obj={'full_dossier_strict':True,'input_source_scope':'COMPLETE_MAIN_VOLUME',
             'dossier_inventory':{'source':'甲案正卷','document_ids':['j','r'],
                 'listing_complete':True},'documents':[self.judgment(),
                 {'doc_id':'r','case_id':'（2025）甲01民初101号','title':'庭审笔录',
                  'body':'庭审笔录\n双方质证。'}]}
        _,m=live._dossier_prepare(obj)
        self.assertTrue(m['complete_original_main_volume'])
        self.assertTrue(m['source_scope']['court_main_volume_completeness_verified'])
        self.assertEqual(m['source_scope']['per_case'][0]['documentary_scope'],
                         'MAIN_VOLUME_ONLY_IF_CASE_INVENTORY_COVERS_EACH_VOLUME')
    def test_missing_roll_document_must_not_be_hidden_by_judgment_only_inference(self):
        obj={'full_dossier_strict':True,'dossier_inventory':{'source':'甲案正卷',
            'document_ids':['j','r'],'listing_complete':True},'documents':[self.judgment()]}
        with self.assertRaisesRegex(ValueError,'INVENTORY'):
            live._dossier_prepare(obj)
    def test_two_judgment_only_cases_keep_separate_scope_and_do_not_imply_complete_stage(self):
        obj={'full_dossier_strict':True,'documents':[self.judgment(),
            self.judgment('a','（2026）甲01民终222号')]}
        _,m=live._dossier_prepare(obj)
        self.assertEqual(len(m['source_scope']['per_case']),2)
        self.assertTrue(all(not x['complete_original_court_main_volume_established'] for x in m['source_scope']['per_case']))
    def test_short_excerpt_is_not_complete_judgment(self):
        doc=self.judgment();doc['body_complete']=False
        with self.assertRaisesRegex(ValueError,'UNREAD_DOCUMENTS'):
            live._dossier_prepare({'full_dossier_strict':True,'documents':[doc]})

class IndependentDocketCompletenessTest(unittest.TestCase):
    def test_full_volume_two_cases_without_per_case_volume_inventories_is_not_verified(self):
        a='（2025）甲01民初101号';b='（2026）甲01民终202号'
        c={'full_dossier_strict':True,'input_source_scope':'COMPLETE_MAIN_VOLUME',
           'dossier_inventory':{'document_ids':['a','b'],'listing_complete':True,'source':'二案正卷汇总'},
           'documents':[{'doc_id':'a','case_id':a,'title':a+'民事判决书','body':'民事判决书判决如下'},
                        {'doc_id':'b','case_id':b,'title':b+'民事裁定书','body':'民事裁定书裁定如下'}]}
        with self.assertRaisesRegex(ValueError,'CASE_LOCAL_INVENTORY_UNVERIFIED'):
            live._dossier_prepare(c)
        c['dossier_inventory']['case_document_ids']={a:['a'],b:['b']}
        c['dossier_inventory']['listing_complete_by_case']={a:True,b:True}
        _,m=live._dossier_prepare(c)
        self.assertTrue(m['complete_original_main_volume'])
        self.assertEqual(len(m['source_scope']['per_case']),2)
    def test_no_false_merger_gate_from_unrelated_judgments(self):
        c={'full_dossier_strict':True,'documents':[
           {'doc_id':'a','title':'（2025）甲01民初101号民事判决书','body':'民事判决书，借款争议'},
           {'doc_id':'b','title':'（2025）甲01民初202号民事判决书','body':'民事判决书，侵权争议'}]}
        src,scope=live._dossier_prepare(c)
        import continuity_conductor as conductor
        result={'case_continuity_conduction':{},'origin_master_action_ledger':{'actions':[]},
                'strategy_six_questions':{},'case_family_network':{}}
        conductor._same_origin_procedure_lifecycle(src,result)
        self.assertEqual(result['case_continuity_conduction']['same_transaction_procedural_rights'],[])
        self.assertEqual(result['case_continuity_conduction']['unmapped_cross_case_procedure_sources'][0]['reason'],
                         'CROSS_CASE_ORIGIN_RELATION_UNRESOLVED')
