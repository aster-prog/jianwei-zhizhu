from unittest.mock import patch
import copy
import json
import os
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import live_engine as live
import docket_intake as docket
import dossier_archive_review as archive

def case_id(code='民初',n=1):
    return f'（2026）甲01{code}{n}号'
def doc(did,cid,title,body,pages=1):
    return {'doc_id':did,'source_root':did,'case_id':cid,'title':title,'body':body,
            'body_complete':True,'page_count':pages,'read_page_count':pages}
def a(d,txt=None):
    txt=txt or d['body'];start=d['body'].index(txt)
    return {'doc_id':d['doc_id'],'start':start,'end':start+len(txt),'exact':txt}
def synthetic(code='民初'):
    cid=case_id(code)
    d1=doc('SYN-D1',cid,'合成受理案件通知','合成法院受理案件，已立案。')
    d2=doc('SYN-D2',cid,'合成证据收据','合成证据收据，收到证据。')
    ac=doc('SYN-AUTH',cid,'合成授权阅卷','准许授权阅卷正卷 SYN-V1。阅卷正卷 SYN-V1 批次 SYN-B1：SYN-D1。阅卷正卷 SYN-V1 批次 SYN-B2：SYN-D2。')
    directory=doc('SYN-DIR',cid,'合成卷内目录','正卷 SYN-V1 卷内目录。正卷 SYN-V1 全部授权范围；共2页。合成受理案件通知 第1页。合成证据收据 第2页。正卷 SYN-V1 已归档，2026-12-25。')
    tr=doc('SYN-TR',cid,'合成程序记录','已立案，2026-12-24。举行庭审，2026-12-24。收到证据，2026-12-24。')
    base={'case_id':cid,'claim':'合成程序材料核查','documents':[d1,d2,ac,directory,tr]}
    base['dossier_acquisition_records']=[dict(record_id='SYN-R'+str(i),case_id=cid,method='COURT_FILE_INSPECTION',document_ids=[d['doc_id']],volume_id='SYN-V1',
        volume_kind='MAIN',batch_id='SYN-B'+str(i),inventory_id='SYN-INV',scope_kind='BATCH',
        source_anchor=a(ac,'阅卷正卷 SYN-V1 批次 SYN-B'+str(i)+'：'+d['doc_id']),authorization_anchor=a(ac,'准许授权阅卷正卷 SYN-V1')) for i,d in enumerate([d1,d2],1)]
    base['dossier_archive_inventories']=[dict(inventory_id='SYN-INV',case_id=cid,volume_id='SYN-V1',volume_kind='MAIN',
        directory_anchor=a(directory,'正卷 SYN-V1 卷内目录'),scope_anchor=a(directory,'正卷 SYN-V1 全部授权范围'),
        numbered_pages_start=1,numbered_pages_end=2,page_extent_anchor=a(directory,'正卷 SYN-V1 全部授权范围；共2页'),
        lifecycle='ARCHIVED',lifecycle_anchor=a(directory,'正卷 SYN-V1 已归档'),archive_date='2026-12-25',archive_date_anchor=a(directory,'正卷 SYN-V1 已归档，2026-12-25'),
        items=[dict(item_id='SYN-I1',document_id=d1['doc_id'],title=d1['title'],item_code='CIVIL_START',start_page=1,end_page=1,row_anchor=a(directory,'合成受理案件通知 第1页')),
               dict(item_id='SYN-I2',document_id=d2['doc_id'],title=d2['title'],item_code='CIVIL_EVIDENCE',start_page=2,end_page=2,row_anchor=a(directory,'合成证据收据 第2页'))])]
    base['dossier_procedure_triggers']=[dict(case_id=cid,trigger=t,status='OCCURRED',source_anchor=a(tr,txt),
        event_date='2026-12-24',event_date_anchor=a(tr,txt+'，2026-12-24')) for t,txt in [('CASE_ACCEPTED','已立案'),('HEARING','举行庭审'),('EVIDENCE_SUBMITTED','收到证据')]]
    base['dossier_material_links']=[dict(case_id=cid,item_code='CIVIL_EVIDENCE',source_anchor=a(d2,'合成证据收据'))]
    return base
def direct(c):
    p,m=live._dossier_prepare(copy.deepcopy(c))
    return m['archive_preflight']
def get(c):
    return next(r for r in direct(c)['by_case'] if r['case_id']==c['case_id'])
def item(g,i):
    return next(r for r in g['current_stage_material_review'] if r['item_code']==i)
def volume(g):
    return g['volume_reviews'][0]

class Acquisition(unittest.TestCase):
    def scoped(self,prefix='',suffix=''):
        c=synthetic();d=c['documents'][2];phrase='授权阅卷正卷 SYN-V1'
        d['body']=prefix+phrase+suffix+'。'+d['body'].split('。',1)[1]
        for r in c['dossier_acquisition_records']:
            r['authorization_anchor']=a(d,phrase)
            r['source_anchor']=a(d,r['source_anchor']['exact'])
        return c
    def test_clipped_authorization_keeps_denial_uncertainty_and_withdrawal(self):
        for left,right in [('未获',''),('未 准许',''),('是否已获','尚待核实'),('','？'),('甲转述乙已获',''),('已获','，但该授权后来被撤销')]:
            with self.subTest(left=left,right=right):
                r=direct(self.scoped(left,right))
                self.assertEqual(len(r['rejected_source_records']),2)
                self.assertFalse(r['by_case'][0]['volume_reviews'])
                self.assertTrue(r['rejected_source_records'][0]['reported_authorization_anchor']['source_span_matched'])
    def test_independent_affirmation_and_verified_metadata(self):
        c=self.scoped('乙未获授权，甲已获','，丙未获授权')
        ref=c['dossier_acquisition_records'][0]['authorization_anchor']
        d=c['documents'][2]
        ctx=archive.document_context(d,ref['start'],ref['end'])
        ref.update(source_root=d['source_root'],sha256=ctx['sha256'],text_sha256=ctx['field_sha256'])
        self.assertEqual(get(c)['viewed_document_ids'],['SYN-D1','SYN-D2'])
        self.assertFalse(volume(get(c))['source_anchors'][1]['source_authenticity_independently_verified'])
    def test_contradictory_reference_holds_only_affected_batch(self):
        for key,value in [('sha256','not-a-hash'),('source_root','unrelated'),('field_sha256','1'*64),('text_sha256','2'*64),('quote','other'),('utf8_byte_end',1),('context_sha256','3'*64)]:
            with self.subTest(key=key):
                c=synthetic();c['dossier_acquisition_records'][0]['authorization_anchor'][key]=value
                self.assertEqual(get(c)['viewed_document_ids'],['SYN-D2'])
    def test_volume_id_prefix_is_not_identity(self):
        self.assertFalse(get(self.scoped('已获','0'))['volume_reviews'])
    def test_clipped_negative_receipt_is_not_delivery(self):
        c=synthetic();d=doc('SYN-REC',c['case_id'],'合成收件记录','未签收 SYN-D1。')
        c['documents'].append(d)
        c['dossier_acquisition_records']=[dict(record_id='REC',case_id=c['case_id'],method='PARTY_SERVICE_RECEIPT',document_ids=['SYN-D1'],source_anchor=a(d,'签收 SYN-D1'))]
        self.assertEqual(get(c)['material_origin_classification'],'ACQUISITION_UNKNOWN')
    def test_partial_scope_outside_exact_excerpt_remains_pending(self):
        c=synthetic();d=c['documents'][3];inv=c['dossier_archive_inventories'][0]
        d['body']=d['body'].replace('正卷 SYN-V1 全部','并非正卷 SYN-V1 全部')
        for obj in [inv]+inv['items']:
            for k,v in list(obj.items()):
                if k.endswith('_anchor'):obj[k]=a(d,v['exact'])
        self.assertIn('COMPLETE_AUTHORIZED_SCOPE_SOURCE_PENDING',volume(get(c))['issues'])
    def test_file_count_and_directory_title_never_complete(self):
        c=synthetic();c.pop('dossier_acquisition_records');c['dossier_inventory']={'listing_complete':True,'document_ids':[d['doc_id'] for d in c['documents']]}
        g=get(c);self.assertEqual(g['material_origin_classification'],'ACQUISITION_UNKNOWN');self.assertFalse(g['volume_reviews']);self.assertFalse(g['current_stage_material_review']);self.assertTrue(g['title_structure_clues'])
    def test_party_receipt_is_not_dossier(self):
        c=synthetic();d=doc('SYN-RCPT',c['case_id'],'合成送达回证','已签收 SYN-D1。')
        c['documents'].append(d);c['dossier_acquisition_records']=[dict(record_id='SYN-PARTY',case_id=c['case_id'],method='PARTY_SERVICE_RECEIPT',document_ids=['SYN-D1'],source_anchor=a(d))]
        g=get(c);self.assertEqual(g['material_origin_classification'],'PARTY_RECEIVED_DOCUMENTS_REPORTED');self.assertFalse(g['current_stage_material_review'])
    def test_mixed_sources_not_merged(self):
        c=synthetic();d=doc('SYN-RCPT',c['case_id'],'合成送达回证','已签收 SYN-TR。')
        c['documents'].append(d);c['dossier_acquisition_records'].append(dict(record_id='SYN-PARTY',case_id=c['case_id'],method='PARTY_SERVICE_RECEIPT',document_ids=['SYN-TR'],source_anchor=a(d)))
        g=get(c);self.assertEqual(g['material_origin_classification'],'MIXED_PARTY_AND_DOSSIER_SOURCES');self.assertNotIn('SYN-TR',g['viewed_document_ids'])
    def test_wrong_case_anchor_not_authorization(self):
        c=synthetic();c['documents'][2]['case_id']=case_id('民初',2);r=direct(c);g=next(x for x in r['by_case'] if x['case_id']==c['case_id'])
        self.assertEqual(g['material_origin_classification'],'ACQUISITION_UNKNOWN');self.assertEqual(len(r['rejected_source_records']),2)
    def test_negative_authorization(self):
        c=synthetic();d=c['documents'][2];d['body']='未授权阅卷正卷 SYN-V1。'+d['body']
        for r in c['dossier_acquisition_records']:
            r['authorization_anchor']=a(d,'未授权阅卷正卷 SYN-V1')
            r['source_anchor']=a(d,r['source_anchor']['exact'])
        self.assertEqual(get(c)['material_origin_classification'],'ACQUISITION_UNKNOWN')
    def test_declared_method_without_exact_anchor(self):
        c=synthetic();c['dossier_acquisition_records'][0]['source_anchor']['end']+=1;c['dossier_acquisition_records'][1]['authorization_anchor']=None
        self.assertFalse(get(c)['volume_reviews'])
    def test_direct_receipt_and_review_body_clue_no_unlinked_promotion(self):
        c=synthetic();c.pop('dossier_acquisition_records')
        g=get(c);self.assertTrue(any(x['status']=='ORIGINAL_BODY_ACQUISITION_CLUE_REQUIRES_SCOPE_LINK' for x in g['title_structure_clues']));self.assertEqual(g['material_origin_classification'],'ACQUISITION_UNKNOWN')

class Volume(unittest.TestCase):
    def test_two_bounded_batches_with_matching_source(self):
        g=get(synthetic());v=volume(g)
        self.assertEqual(v['scope_status'],'DOCUMENTED_COMPLETE_AUTHORIZED_SCOPE_CANDIDATE')
        self.assertEqual(v['batch_ids'],['SYN-B1','SYN-B2']);self.assertFalse(v['confirmed_entire_archive']);self.assertFalse(g['national_statutory_directory_complete_verified'])
    def test_one_batch_does_not_cover_listed_other_batch(self):
        c=synthetic();c['dossier_acquisition_records'].pop();v=volume(get(c))
        self.assertIn('LISTED_NOT_PROVIDED_IN_AUTHORIZED_SCOPE',v['issues'])
        g=get(c);self.assertIn('SYN-D2',g['unclassified_document_ids']);self.assertEqual(item(g,'CIVIL_EVIDENCE')['material_status'],'LISTED_NOT_PROVIDED_IN_AUTHORIZED_SCOPE')
    def test_unread_page_count(self):
        c=synthetic();c['documents'][1]['read_page_count']=0;r=live.run_unified_case(c)
        scope=r['machine_calculation_scope']
        self.assertFalse(scope['full_machine_context_intake']['search_open'])
        self.assertEqual(scope['original_supplied_input_preserved'],c)
        self.assertTrue(any('READ_PAGE_COUNT_MISMATCH' in x['issues'] for x in scope['full_machine_context_intake']['blocked_source_details']))
        self.assertNotIn(c['documents'][1]['doc_id'],r['machine_context_intake']['source_occurrence_ids'])
    def test_no_scope_or_extent(self):
        c=synthetic();v=c['dossier_archive_inventories'][0];v.pop('scope_anchor');v.pop('page_extent_anchor')
        out=volume(get(c));self.assertIn('NUMBERED_PAGE_EXTENT_PENDING',out['issues']);self.assertIn('COMPLETE_AUTHORIZED_SCOPE_SOURCE_PENDING',out['issues'])
    def test_numbered_gap_and_overlap(self):
        c=synthetic();v=c['dossier_archive_inventories'][0];v['items'].pop(0);self.assertEqual(volume(get(c))['missing_numbered_page_ranges'],[[1,1]])
        c=synthetic();v=c['dossier_archive_inventories'][0];v['items'].append(copy.deepcopy(v['items'][0]));self.assertIn('OVERLAPPING_NUMBERED_PAGE_RANGES',volume(get(c))['issues'])
    def test_duplicate_batch_membership_detected(self):
        c=synthetic();d=c['documents'][2];d['body']+='。阅卷正卷 SYN-V1 批次 SYN-B1：SYN-D2。';r=c['dossier_acquisition_records'][1];r['batch_id']='SYN-B1';r['source_anchor']=a(d,'阅卷正卷 SYN-V1 批次 SYN-B1：SYN-D2')
        self.assertIn('CONFLICTING_BATCH_MEMBERSHIP',volume(get(c))['issues'])
    def test_page_restart_under_different_volume(self):
        c=synthetic();cid=c['case_id'];other=doc('SYN-D3',cid,'合成诉讼材料','合成另一册材料。');ac=doc('SYN-A2',cid,'合成另册授权','准许授权阅卷正卷 SYN-V2。阅卷正卷 SYN-V2 批次 SYN-B3：SYN-D3。')
        di=doc('SYN-DIR2',cid,'合成另册目录','正卷 SYN-V2 卷内目录。正卷 SYN-V2 全部授权范围；共1页。合成诉讼材料 第1页。')
        c['documents'] += [other,ac,di]
        c['dossier_acquisition_records'].append(dict(record_id='SYN-R3',case_id=cid,method='COURT_FILE_INSPECTION',document_ids=['SYN-D3'],volume_id='SYN-V2',volume_kind='MAIN',batch_id='SYN-B3',inventory_id='SYN-INV2',scope_kind='COMPLETE_AUTHORIZED_VOLUME',source_anchor=a(ac,'阅卷正卷 SYN-V2 批次 SYN-B3：SYN-D3'),authorization_anchor=a(ac,'准许授权阅卷正卷 SYN-V2')))
        c['dossier_archive_inventories'].append(dict(inventory_id='SYN-INV2',case_id=cid,volume_id='SYN-V2',volume_kind='MAIN',directory_anchor=a(di,'正卷 SYN-V2 卷内目录'),scope_anchor=a(di,'正卷 SYN-V2 全部授权范围'),numbered_pages_start=1,numbered_pages_end=1,page_extent_anchor=a(di,'正卷 SYN-V2 全部授权范围；共1页'),items=[dict(item_id='SYN-I3',document_id='SYN-D3',title=other['title'],start_page=1,end_page=1,row_anchor=a(di,'合成诉讼材料 第1页'))]))
        v=get(c)['volume_reviews'];self.assertEqual(len(v),2);self.assertTrue(all(x['scope_status']=='DOCUMENTED_COMPLETE_AUTHORIZED_SCOPE_CANDIDATE' for x in v))
    def test_archive_date_must_be_separate_anchor(self):
        c=synthetic();c['dossier_archive_inventories'][0]['archive_date']='2026-12-23'
        self.assertIsNone(volume(get(c))['archive_date'])

class Requirements(unittest.TestCase):
    def test_gap_and_both_parties_and_no_liability(self):
        r=item(get(synthetic()),'CIVIL_HEARING_RECORD')
        self.assertEqual(r['material_status'],'NOT_SEEN_IN_SUPPLIED_AUTHORIZED_SCOPE')
        self.assertEqual(r['law_version_state'],'CHECKED_PUBLIC_VERSION_CANDIDATE_FOR_ANCHORED_DATE')
        self.assertTrue(r['claimant_effect_to_test'] and r['counterparty_effect_to_test'] and r['counter_evidence_or_exception'])
        self.assertFalse(r['archive_absence_proven']);self.assertFalse(r['violation_or_liability_proven'])
    def test_partial_scope_not_authorized_complete(self):
        c=synthetic();c['dossier_acquisition_records'].pop()
        self.assertEqual(item(get(c),'CIVIL_HEARING_RECORD')['material_status'],'AUTHORIZED_SCOPE_NOT_FULLY_PROVIDED')
    def test_not_applicable_not_inferred_from_no_document(self):
        c=synthetic();self.assertEqual(item(get(c),'CIVIL_ANSWER')['material_status'],'APPLICABILITY_PENDING')
        d=doc('SYN-NO',c['case_id'],'合成情况说明','未提交答辩。');c['documents'].append(d)
        c['dossier_procedure_triggers'].append(dict(case_id=c['case_id'],trigger='ANSWER_SUBMITTED',status='NOT_APPLICABLE',source_anchor=a(d)))
        self.assertEqual(item(get(c),'CIVIL_ANSWER')['material_status'],'NOT_APPLICABLE_REPORTED')
    def test_official_no_file_report_is_not_legal_finding(self):
        c=synthetic();d=doc('SYN-REPLY',c['case_id'],'合成法院回复','庭审笔录不存在。');c['documents'].append(d)
        c['dossier_archive_confirmations']=[dict(case_id=c['case_id'],item_code='CIVIL_HEARING_RECORD',status='OFFICIAL_REPORTED_NONEXISTENCE',source_anchor=a(d))]
        r=item(get(c),'CIVIL_HEARING_RECORD');self.assertEqual(r['material_status'],'SOURCE_REPORTED_NONEXISTENCE_NOT_ARCHIVE_ABSENCE_PROVED');self.assertFalse(r['violation_or_liability_proven'])
    def test_separate_material_source_presence(self):
        r=item(get(synthetic()),'CIVIL_EVIDENCE');self.assertEqual(r['material_status'],'PRESENT_SOURCE_ANCHORED_MATERIAL_CANDIDATE');self.assertIn('SYN-D2',r['evidence_refs'])
    def test_earlier_law_version_date(self):
        c=synthetic();d=doc('SYN-OLD',c['case_id'],'合成旧程序记录','举行庭审，2023-01-01。');c['documents'].append(d)
        c['dossier_procedure_triggers']=[dict(case_id=c['case_id'],trigger='HEARING',status='OCCURRED',source_anchor=a(d),event_date='2023-01-01',event_date_anchor=a(d))]
        self.assertEqual(item(get(c),'CIVIL_HEARING_RECORD')['law_version_state'],'EARLIER_VERSION_OR_TRANSITION_REVIEW_REQUIRED')
    def test_compensation_conditional_paths_and_no_hearing_presumption(self):
        c=synthetic('法赔');g=get(c)
        self.assertTrue(any(r['item_code']=='COMP_APPLICATION' for r in g['current_stage_material_review']))
        self.assertNotIn('CIVIL_HEARING_RECORD',[r['item_code'] for r in g['current_stage_material_review']])
        self.assertTrue(any(r['target']=='委赔' and r['not_current_volume_missing_items'] for r in g['conditional_related_stage_review']))
        c=synthetic('委赔监');g=get(c)
        self.assertNotIn('COMP_CROSS',[r['item_code'] for r in g['current_stage_material_review']])
        self.assertTrue({'委赔提','委赔再'}.issubset({r['target'] for r in g['conditional_related_stage_review']}))
    def test_national_pending_and_local_reference_not_mixed(self):
        r=direct(synthetic());self.assertIn('PENDING',r['national_directory_status']);loc=r['local_reference_not_national_checklist'];self.assertEqual((len(loc['main_volume_groups']),len(loc['supplement_volume_groups'])),(25,8));self.assertNotIn('guangzhou',{x['source_id'] for x in r['by_case'][0]['current_stage_material_review']})
    def test_comp_production_no_adverse_inference_from_gap(self):
        r=item(get(synthetic('委赔')),'COMP_PRODUCTION')
        self.assertEqual(r['material_status'],'APPLICABILITY_PENDING');self.assertIn('持有',r['counter_evidence_or_exception']);self.assertFalse(r['legal_effect_established'])
    def test_source_conflict(self):
        c=synthetic();d=doc('SYN-REPLY',c['case_id'],'合成说明','未开庭审理。');c['documents'].append(d)
        c['dossier_procedure_triggers'].append(dict(case_id=c['case_id'],trigger='HEARING',status='NOT_APPLICABLE',source_anchor=a(d)))
        self.assertEqual(item(get(c),'CIVIL_HEARING_RECORD')['material_status'],'CONFLICTING_SOURCE_REPORTS')

def integrated_case():
    c={**json.loads((ROOT/'examples/synthetic-case.json').read_text()),**synthetic()}
    c['events'][0]['case_id']=c['case_id'];c['events'][1]['case_id']=c['case_id']
    c['events'][0]['source_ref']='SYN-D2';c['events'][0]['evidence_refs']=['SYN-D2']
    c['events'][1]['source_ref']='SYN-TR';c['events'][1]['evidence_refs']=['SYN-TR']
    return c

class Integration(unittest.TestCase):
    def test_public_entry_preserves_one_root_and_terminal_binding(self):
        c=integrated_case()
        with patch.dict(os.environ,{'JWZ_OFFICIAL_FETCH_MODE':'OFFLINE_EXPLICIT'}):
            x=live.run_unified_case(c)
        full=x['dossier_archive_review'];self.assertEqual(x['claimant_terminal_delivery']['dossier_archive_navigation'],x['strategy_six_questions']['dossier_archive_navigation'])
        acts={a['action_id']:a for a in x['origin_master_action_ledger']['actions']}
        count=0
        for row in full['by_case'][0]['current_stage_material_review']:
            for a in row['existing_canonical_action_bindings']:
                act=acts[a['action_id']];self.assertEqual(a['exact_path_ids_by_domain'],act['responsibility_exact_path_ids_by_domain']);self.assertTrue(set(a['evidence_refs']).intersection(act['evidence_refs']));count+=1
        self.assertGreater(count,0)
        self.assertTrue(full['no_new_actions_or_liability_findings'])

if __name__=='__main__':
    unittest.main()
