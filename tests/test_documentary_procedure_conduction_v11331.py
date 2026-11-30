"""Regression based on artificial dockets only; no real-case expected outcomes."""
import sys,json,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import live_engine as live
import continuity_conductor as conductor
D=conductor.DOMAINS
S=conductor.STAGES

class ProcedureDossierTest(unittest.TestCase):
    def root(self):
        raw={'full_dossier_strict':True,
             'dossier_inventory':{'source':'DOCUMENTED_TEST_INVENTORY','listing_complete':True,
                                  'document_ids':['m','j1','j2','a']},
             'documents':[
          {'doc_id':'m','title':'（2025）甲01民初100号合并审理申请书','date':'2025-11-21',
           'body':'合并审理申请书。申请将（2025）甲01民初100号与（2025）甲01民初200号合并审理，两案系同一装修工程。'},
          {'doc_id':'j1','title':'（2025）甲01民初100号民事判决书','date':'2026-06-01',
           'body':'民事判决书，原告申请退还价款。\n审判长某甲\n二〇二六年六月一日\n书记员某乙'},
          {'doc_id':'j2','title':'（2025）甲01民初200号民事判决书','date':'2026-05-14',
           'body':'民事判决书。本院于2025年12月2日立案受理后，被告提出反诉，本院合并审理。判令支付。\n审判长某甲\n二〇二六年五月十四日\n书记员某乙'},
          {'doc_id':'a','title':'（2026）甲01民终300号民事裁定书','date':'2026-09-17',
           'body':'民事裁定书。上诉人不服（2025）甲01民初200号民事判决，向本院提起上诉。按自动撤回上诉处理。\n审判长某丙\n二〇二六年九月十七日\n书记员某丁'}]}
        source,_=live._dossier_prepare(raw)
        acts=[];routes=[]
        for c in source['case_family']['cases']:
            for original in c['original_procedure_records']:
                cid=c['case_id'];rid=original['record_id'];aid=json.dumps([cid,rid,'original_procedure_records'],ensure_ascii=False)
                a={'action_id':aid,'case_id':cid,'occurred_at':original['occurred_at'],
                   'documented_procedure_event_type':original['event_type'],
                   'documented_procedure_source_refs':[original['source_ref']],
                   'original_human_context':original['description'],
                   'actor_ids':[], 'source_root':original['source_root']}
                acts.append(a)
                for d in D:
                    path={'path_id':aid+':'+d,'event_id':aid,'domain':d,
                          'trace':{stage:{} for stage in S}}
                    routes.append(path)
        result={'origin_master_action_ledger':{'actions':acts},'responsibility_ledger':routes,
                'case_continuity_conduction':{},'strategy_six_questions':{},
                'role_duty_obligation_audit':{'law_firm_organization_duty_ledger':[]}}
        return source,result
    def test_prior_judgment_and_appeal_produce_programs(self):
        source,result=self.root()
        conductor._same_origin_procedure_lifecycle(source,result)
        programs=result['case_continuity_conduction']['same_transaction_procedural_rights']
        codes={x['type'] for x in programs}
        self.assertIn('SEPARATE_CLAIM_VS_COUNTERCLAIM_AND_MERGER',codes)
        self.assertIn('MERGER_APPLICATION_ACCEPTANCE_TIME_CONFLICT',codes)
        self.assertIn('COUNTERCLAIM_NOT_ERASED_BY_SEPARATE_PAYMENT_SUIT',codes)
        self.assertIn('APPEAL_TERMINATION_WITHOUT_MERITS_REVIEW',codes)
        self.assertIn('SAME_TRANSACTION_OPPOSITE_CLAIMS_AND_JUDGMENT_EFFECT',codes)
        item=next(x for x in programs if x['type']=='MERGER_APPLICATION_ACCEPTANCE_TIME_CONFLICT')
        self.assertEqual(item['observed_application_document_date'],'2025-11-21')
        self.assertEqual(item['reported_later_case_acceptance_date'],'2025-12-02')
        self.assertTrue(item['date_difference_is_investigation_lead_not_filing_fraud'])
        self.assertTrue(all(x['hypothesis_test_before_terminal_disposition'] for x in programs))
        for x in programs:
            self.assertTrue(all(x['exact_event_liability_path_ids_by_domain'][d] for d in D))
        self.assertEqual(result['strategy_six_questions']['same_transaction_procedural_rights_first'],programs)
        conductor._verify_same_origin_procedure(result)
    def test_incomplete_source_strict_is_not_silent_empty(self):
        source,result=self.root()
        for x in result['origin_master_action_ledger']['actions']:
            x['documented_procedure_event_type']=None
        with self.assertRaisesRegex(AssertionError,'FULL_DOSSIER_SOURCE_PROGRAM_COVERAGE_GAP'):
            conductor._same_origin_procedure_lifecycle(source,result)
        self.assertTrue(result['case_continuity_conduction']['unmapped_cross_case_procedure_sources'])
    def test_incomplete_source_non_strict_is_delivered(self):
        source,result=self.root();source['full_dossier_strict']=False
        result['origin_master_action_ledger']['actions']=[]
        conductor._same_origin_procedure_lifecycle(source,result)
        self.assertTrue(result['strategy_six_questions']['unmapped_cross_case_procedure_sources'])

if __name__=='__main__':unittest.main()
