"""Code-only scope inheritance: synthetic dockets and independent source manifests."""
import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import live_engine as live

FIRST='（2025）乙01民初101号'
SECOND='（2026）乙01民终202号'
OTHER='（2025）乙01民初909号'


def record(doc_id,case_id,title,body):
    return {'doc_id':doc_id,'case_id':case_id,'title':title,'body':body,
            'page_count':2,'read_page_count':2,'body_complete':True}


def two_scope():
    docs=[record('f1',FIRST,'民事判决书','一审判决书全文。'),
          record('f2',FIRST,'庭审笔录','一审庭审全文。'),
          record('a1',SECOND,'民事判决书',f'本院审理上诉人不服{FIRST}一审判决，依法提起上诉。'),
          record('a2',SECOND,'庭审笔录','二审庭审全文。')]
    inventory={'source':'两审完整正卷目录','document_ids':['f1','f2','a1','a2'],
               'listing_complete':True,
               'case_document_ids':{FIRST:['f1','f2'],SECOND:['a1','a2']},
               'listing_complete_by_case':{FIRST:True,SECOND:True}}
    return {'full_dossier_strict':True,'input_source_scope':'COMPLETE_TWO_INSTANCE_DOSSIER',
            'dossier_inventory':inventory,'documents':docs}


class SourceScopeRoot(unittest.TestCase):
    def test_judgment_only_remains_single_document(self):
        c=two_scope();c={'full_dossier_strict':True,'documents':[c['documents'][0]]}
        _,out=live._dossier_prepare(c);s=out['source_scope']
        self.assertEqual(s['input_scope_mode'],'ADJUDICATION_DOCUMENTS')
        self.assertEqual(s['verified_source_scope_level'],'ADJUDICATION_DOCUMENTS_ONLY')
        self.assertFalse(s['linked_two_instance_complete'])
    def test_first_main_roll_not_second(self):
        c=two_scope();c['input_source_scope']='COMPLETE_MAIN_VOLUME'
        c['documents']=c['documents'][:2]
        c['dossier_inventory']['document_ids']=['f1','f2']
        c['dossier_inventory']['case_document_ids']={FIRST:['f1','f2']}
        c['dossier_inventory']['listing_complete_by_case']={FIRST:True}
        _,out=live._dossier_prepare(c);s=out['source_scope']
        self.assertFalse(s['linked_two_instance_complete'])
        self.assertEqual(s['verified_complete_first_instance_case_ids'],[FIRST])
        self.assertEqual(s['verified_complete_second_instance_case_ids'],[])
    def test_full_second_instance_not_two_instances(self):
        c=two_scope();c['input_source_scope']='COMPLETE_STAGE_DOSSIER'
        c['documents']=c['documents'][2:]
        c['dossier_inventory']['document_ids']=['a1','a2']
        c['dossier_inventory']['case_document_ids']={SECOND:['a1','a2']}
        c['dossier_inventory']['listing_complete_by_case']={SECOND:True}
        _,out=live._dossier_prepare(c)
        self.assertEqual(out['source_scope']['verified_source_scope_level'],'SINGLE_INSTANCE_COMPLETE_SOURCE')
        self.assertTrue(out['complete'])
        self.assertFalse(out['source_scope']['linked_two_instance_complete'])
    def test_two_instance_all_verified_links_original(self):
        case,manifest=live._dossier_prepare(two_scope())
        s=manifest['source_scope'];self.assertTrue(manifest['complete']);self.assertTrue(s['linked_two_instance_complete'])
        self.assertEqual(s['verified_source_scope_level'],'LINKED_TWO_INSTANCE_COMPLETE_SOURCE')
        self.assertEqual(s['verified_cross_instance_documentary_links'][0]['origin_document_id'],'a1')
        self.assertEqual(len(s['per_case']),2)
        self.assertEqual(case['documentary_origin_scope'],s)
    def test_all_two_instance_must_have_every_original_body_and_page(self):
        for mutation in ('missing_stage','no_pages','missing_text','missing_doc'):
            with self.subTest(mutation=mutation):
                c=two_scope()
                if mutation=='missing_stage':
                    c['documents']=c['documents'][2:]; c['dossier_inventory']['document_ids']=['a1','a2']
                    c['dossier_inventory']['case_document_ids']={SECOND:['a1','a2']}
                    c['dossier_inventory']['listing_complete_by_case']={SECOND:True}
                if mutation=='no_pages': c['documents'][0]['read_page_count']=1;c['documents'][0]['body_complete']=False
                if mutation=='missing_text':c['documents'][1]['body']=''
                if mutation=='missing_doc':c['documents'].pop()
                with self.assertRaisesRegex(ValueError,'(TWO_INSTANCE|UNREAD|INVENTORY)'):
                    live._dossier_prepare(c)
    def test_unrelated_cases_not_joined(self):
        c=two_scope();c['documents'][0]['case_id']=OTHER;c['documents'][1]['case_id']=OTHER
        c['dossier_inventory']['case_document_ids']={OTHER:['f1','f2'],SECOND:['a1','a2']}
        c['dossier_inventory']['listing_complete_by_case']={OTHER:True,SECOND:True}
        with self.assertRaisesRegex(ValueError,'TWO_INSTANCE'):
            live._dossier_prepare(c)
    def test_no_appeal_original_no_two_stage_certification(self):
        c=two_scope();c['documents'][2]['body']='二审裁判主文，无关于原判的记载'
        with self.assertRaisesRegex(ValueError,'TWO_INSTANCE'):
            live._dossier_prepare(c)
    def test_auto_promotion_from_two_verified_main_volumes(self):
        c=two_scope();c['input_source_scope']='COMPLETE_MAIN_VOLUME'
        _,out=live._dossier_prepare(c)
        self.assertEqual(out['source_scope']['input_scope_mode'],'COMPLETE_TWO_INSTANCE_DOSSIER')
        self.assertTrue(out['complete_original_main_volume'])
    def test_one_stage_not_promoted_from_only_two_judgments(self):
        c=two_scope();c.pop('dossier_inventory');c.pop('input_source_scope');c['documents']=[c['documents'][0],c['documents'][2]]
        _,out=live._dossier_prepare(c)
        self.assertFalse(out['source_scope']['linked_two_instance_complete'])
        self.assertEqual(out['source_scope']['verified_complete_first_instance_case_ids'],[])
    def test_mutation_terminal_scope_cannot_claim_other_coverage(self):
        c=two_scope();original,manifest=live._dossier_prepare(c)
        mock={'documentary_origin_scope':copy.deepcopy(manifest['source_scope']),
              'origin_master_action_ledger':{'actions':[]},
              'strategy_six_questions':{'procedural_instance_and_related_case_inheritance':[]}}
        mock['documentary_origin_scope']['linked_two_instance_complete']=False
        with self.assertRaisesRegex(AssertionError,'FULL_DOSSIER_ROOT_SCOPE_CHANGED_AFTER_FACT_NETWORK'):
            live._dossier_reverse_gate(original,manifest,mock)

if __name__=='__main__':unittest.main()

RETRIAL='（2026）乙01民再303号'
OTHER_APPEAL='（2026）乙01民终919号'

def extend(case, doc):
    case['documents'].append(doc)
    inv=case['dossier_inventory']; did=doc['doc_id'];cid=doc['case_id']
    inv['document_ids'].append(did)
    inv['case_document_ids'].setdefault(cid,[]).append(did)
    inv['listing_complete_by_case'][cid]=True
    return case

class CrossCaseScopeAxes(unittest.TestCase):
    def test_retrial_is_new_scope_not_duplicate_appeal(self):
        c=extend(two_scope(),record('r1',RETRIAL,'民事再审判决书',
           f'本院再审审查原审{SECOND}判决。依法再审。'))
        c['input_source_scope']='COMPLETE_SAME_PROCEEDING_RETRIAL_CHAIN'
        c['dossier_inventory'].update(case_listing_complete=True,expected_case_ids=[FIRST,SECOND,RETRIAL])
        _,out=live._dossier_prepare(c);s=out['source_scope']
        self.assertTrue(s['scope_complete'])
        self.assertEqual(s['verified_source_scope_level'],'LINKED_FIRST_APPEAL_RETRIAL_COMPLETE_SOURCE')
        self.assertEqual(s['verified_complete_retrial_case_ids'],[RETRIAL])
        self.assertEqual(len(s['case_volume_instance_family_axes']['original_narrated_proceeding_links']),2)
    def test_review_request_not_equivalent_to_retrial(self):
        review='（2026）乙01民申303号'
        c=extend(two_scope(),record('r1',review,'民事裁定书',f'申请再审，不服原审{SECOND}。'))
        c['input_source_scope']='COMPLETE_SAME_PROCEEDING_RETRIAL_CHAIN'
        c['dossier_inventory'].update(case_listing_complete=True,expected_case_ids=[FIRST,SECOND,review])
        with self.assertRaisesRegex(ValueError,'MULTICASE_ORIGINAL_SCOPE'):
            live._dossier_prepare(c)
    def test_same_origin_distinct_litigation_anchored(self):
        c=extend(two_scope(),record('o1',OTHER,'庭审笔录',
             f'记录：{FIRST}与{OTHER}同一合同引起的两件诉讼，各自独立审理。'))
        c['input_source_scope']='COMPLETE_SAME_ORIGIN_CASE_FAMILY'
        c['dossier_inventory'].update(case_listing_complete=True,expected_case_ids=[FIRST,SECOND,OTHER],
           case_relations=[{'from_case_id':FIRST,'to_case_id':OTHER,
                 'relation_type':'SAME_ORIGIN_DISTINCT_PROCEEDING',
                 'origin_document_id':'o1',
                 'original_quote':f'{FIRST}与{OTHER}同一合同引起的两件诉讼'}])
        _,out=live._dossier_prepare(c);g=out['source_scope']['case_volume_instance_family_axes']
        self.assertTrue(g['same_origin_distinct_proceedings_complete'])
        self.assertFalse(g['related_independent_proceedings_complete'])
        self.assertEqual(g['cross_case_assertions_and_evidence'][0]['source_status'],
                         'ORIGINAL_TEXT_ANCHORED_PENDING_AUTHENTICITY')
        self.assertTrue(g['no_case_facts_actor_identity_or_responsibility_merged_by_scope_labels'])
    def test_related_separate_two_appeals_preserves_two_litigation_trees(self):
        c=two_scope()
        extend(c,record('o1',OTHER,'民事判决书',
                    f'{FIRST}与{OTHER}关联诉讼，共同涉及账户，但不属于同一诉讼。'))
        extend(c,record('o2',OTHER_APPEAL,'民事判决书',
                    f'上诉人不服{OTHER}一审判决，依法提起上诉。'))
        c['input_source_scope']='COMPLETE_RELATED_CASE_FAMILY'
        c['dossier_inventory'].update(case_listing_complete=True,
            expected_case_ids=[FIRST,SECOND,OTHER,OTHER_APPEAL],
            case_relations=[{'from_case_id':FIRST,'to_case_id':OTHER,
              'relation_type':'RELATED_INDEPENDENT_PROCEEDING','origin_document_id':'o1',
              'original_quote':f'{FIRST}与{OTHER}关联诉讼'}])
        _,out=live._dossier_prepare(c);s=out['source_scope'];g=s['case_volume_instance_family_axes']
        self.assertTrue(g['related_independent_proceedings_complete'])
        self.assertEqual(s['verified_source_scope_level'],'RELATED_CASE_FAMILY_COMPLETE_SOURCE')
        self.assertFalse(s['linked_two_instance_complete'])
        self.assertEqual(len(g['original_narrated_proceeding_links']),2)
    def test_unanchored_same_actor_cannot_certify_related_family(self):
        c=extend(two_scope(),record('o1',OTHER,'庭审笔录','两个诉讼均有同一个律师。'))
        c['input_source_scope']='COMPLETE_RELATED_CASE_FAMILY'
        c['dossier_inventory'].update(case_listing_complete=True,
           expected_case_ids=[FIRST,SECOND,OTHER],
           case_relations=[{'from_case_id':FIRST,'to_case_id':OTHER,
             'relation_type':'RELATED_INDEPENDENT_PROCEEDING','origin_document_id':'o1',
             'original_quote':f'{FIRST}与{OTHER}关联诉讼'}])
        with self.assertRaisesRegex(ValueError,'MULTICASE_ORIGINAL_SCOPE'):
             live._dossier_prepare(c)
        c['full_dossier_strict']=False
        _,out=live._dossier_prepare(c)
        g=out['source_scope']['case_volume_instance_family_axes']
        self.assertFalse(out['complete'])
        self.assertEqual(g['unverified_relations_still_open_for_inquiry'],1)
    def test_missing_expected_related_case_investigate_not_exonerate(self):
        c=two_scope();c['input_source_scope']='COMPLETE_RELATED_CASE_FAMILY'
        c['full_dossier_strict']=False
        c['dossier_inventory'].update(case_listing_complete=True,
                expected_case_ids=[FIRST,SECOND,OTHER])
        _,out=live._dossier_prepare(c);g=out['source_scope']['case_volume_instance_family_axes']
        self.assertFalse(out['complete'])
        self.assertEqual(g['missing_case_ids'],[OTHER])
        self.assertTrue(g['absence_of_other_case_record_never_a_merits_or_exculpatory_finding'])
    def test_case_family_scope_mutation_rejected(self):
        c=two_scope();working,manifest=live._dossier_prepare(c)
        mock={'documentary_origin_scope':copy.deepcopy(manifest['source_scope']),
              'origin_master_action_ledger':{'actions':[]},
              'strategy_six_questions':{'procedural_instance_and_related_case_inheritance':[]}}
        mock['documentary_origin_scope']['case_volume_instance_family_axes']['expected_case_ids']=['fake']
        with self.assertRaisesRegex(AssertionError,'FULL_DOSSIER_ROOT_SCOPE_CHANGED'):
            live._dossier_reverse_gate(working,manifest,mock)
