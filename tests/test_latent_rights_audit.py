import unittest
import importlib.util,sys
from pathlib import Path
src=Path(__file__).resolve().parents[1]/'scripts'/'court_foundation_engine.py'
spec=importlib.util.spec_from_file_location('jwz_v150_rights',src)
mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)

class RightsAuditTests(unittest.TestCase):
    def base(self):
        return {'question':'完整审查一二审裁判合法成立基础，保留实体责任','litigation_type':'民事','case_stage':'二审生效拟再审'}
    def anchor(self,did,body):
        return {'doc_id':did,'start':0,'end':len(body),'exact':body}
    def find(self,c,right):
        r=mod.audit_court_foundation(c)['independent_substantive_rights_audit']
        return [x for x in r['candidates'] if x['right']==right]
    def test_major_evidence_unexamined_is_detected_without_keyword_prompt(self):
        c=self.base();t='主要书证经采信，但原始记录显示没有组织质证。'
        c.update(documents=[{'doc_id':'H','body':t}],evidence_chain=[{'evidence_id':'E1','stage':'一审','major':True,'adopted':True,'cross_examined':False,'anchor':self.anchor('H',t)}])
        a=self.find(c,'cross_exam');self.assertEqual(len(a),1)
        self.assertEqual(a[0]['candidate_civil_retrial_ground'],mod.CIVIL_GROUNDS['evidence_hearing'])
        self.assertEqual(a[0]['record_status'],'original_partially_verified')
    def test_unverified_pretrial_acceptance_does_not_shut_claimant_route(self):
        c=self.base();c['evidence_chain']=[{'evidence_id':'E1','major':True,'adopted':True,'cross_examined':False,'pretrial_accepted':True,'explained_at_hearing':True}]
        self.assertEqual(len(self.find(c,'cross_exam')),1)
    def test_unverified_refusal_never_establishes_valid_waiver(self):
        c=self.base();c['evidence_chain']=[{'evidence_id':'E1','major':True,'adopted':True,'cross_examined':False,'refused_to_comment':True}]
        self.assertEqual(len(self.find(c,'cross_exam')),1)
    def test_original_record_proves_opportunity_and_waiver(self):
        c=self.base();t='已组织双方对该证据质证，当事人明确拒绝发表质证意见。'
        c['documents']=[{'doc_id':'M','body':t,'doc_type':'庭审笔录'}]
        a=self.anchor('M',t)
        c['evidence_chain']=[{'evidence_id':'E1','major':True,'adopted':True,'cross_examined':False,
            'opportunity_to_cross_exam':True,'opportunity_anchor':a,'refused_to_comment':True,'refusal_anchor':a}]
        self.assertEqual(self.find(c,'cross_exam'),[])
    def test_original_record_proves_pretrial_acceptance_and_explanation(self):
        c=self.base();t='当事人审前认可该书证，庭审时法院予以说明。'
        c['documents']=[{'doc_id':'M','body':t,'doc_type':'庭审笔录'}]
        a=self.anchor('M',t)
        c['evidence_chain']=[{'evidence_id':'E1','major':True,'adopted':True,'cross_examined':False,
           'pretrial_accepted':True,'explained_at_hearing':True,
           'pretrial_acceptance_anchor':a,'hearing_explanation_anchor':a}]
        self.assertEqual(self.find(c,'cross_exam'),[])
    def test_refusal_assertion_without_opportunity_not_a_valid_waiver(self):
        c=self.base();c['evidence_chain']=[{'evidence_id':'E1','major':True,'adopted':True,'cross_examined':False,'refused_to_comment':True,'opportunity_to_cross_exam':False}]
        self.assertEqual(len(self.find(c,'cross_exam')),1)
    def test_missing_evidence_reasoning_not_mislabeled_unexamined(self):
        c=self.base();c['evidence_chain']=[{'evidence_id':'E2','adopted':True,'decisive':True,'reasoned_evaluation':False,'material_objection':True,'cross_examined':True}]
        self.assertEqual(len(self.find(c,'evidence_reasoning')),1)
        self.assertEqual(self.find(c,'cross_exam'),[])
        self.assertIsNone(self.find(c,'evidence_reasoning')[0]['candidate_civil_retrial_ground'])
    def test_guiding_case_requires_response_but_not_automatic_retrial(self):
        c=self.base();c['precedent_submissions']=[{'stage':'二审','case_id':'指导案例42号','case_type':'guiding','submitted_as_argument':True,'court_responded':False}]
        a=self.find(c,'guiding_case_response');self.assertEqual(len(a),1);self.assertIsNone(a[0]['candidate_civil_retrial_ground'])
    def test_case_library_distinct_from_guiding_and_other_cases(self):
        c=self.base();c['precedent_submissions']=[{'stage':'二审','case_id':'案甲','case_type':'in_library','submitted_as_argument':True,'court_responded':False},{'stage':'二审','case_id':'案乙','case_type':'other','submitted_as_argument':True,'court_responded':False}]
        self.assertEqual(len(self.find(c,'in_library_case_response')),1)
        self.assertEqual(len(self.find(c,'guiding_case_response')),0)
    def test_default_judgment_unsupported_service_flag(self):
        c=self.base();c['service_chain']=[{'stage':'一审','default_judgment':True,'summons_legally_served':False}]
        a=self.find(c,'service_default');self.assertEqual(len(a),1);self.assertEqual(a[0]['record_status'],'only_assertion_or_incomplete_records')
    def test_unknown_service_is_not_inferred_illegal(self):
        c=self.base();c['service_chain']=[{'stage':'一审','default_judgment':True}]
        self.assertEqual(self.find(c,'service_default'),[])
    def test_denied_debate_right(self):
        c=self.base();c['hearing_rights']=[{'stage':'二审','debate_allowed':False,'hearing_id':'H1'}]
        self.assertEqual(len(self.find(c,'debate')),1)
    def test_silent_contradiction_recorded_judgment_vs_minutes(self):
        c=self.base();a='判决书称主要证据已经经过质证。';b='庭审笔录记录该项书证没有组织质证。'
        c['documents']=[{'doc_id':'J','body':a,'source_root':'court_judgment'},{'doc_id':'M','body':b,'source_root':'court_minutes'}]
        c['procedural_claims']=[{'stage':'一审','check_id':'evidence_hearing','event_id':'E1','record_type':'judgment','completed':True,'anchor':self.anchor('J',a)}, {'stage':'一审','check_id':'evidence_hearing','event_id':'E1','record_type':'hearing_minutes','completed':False,'anchor':self.anchor('M',b)}]
        out=self.find(c,'cross_exam');self.assertEqual(len(out),1);self.assertEqual(len(out[0]['verified_source_roots']),2)
        self.assertIn('显示相反',out[0]['potential_deprivation'])
    def test_fake_anchor_never_marks_proved(self):
        c=self.base();a='庭审笔录显示未质证';c['documents']=[{'doc_id':'D','body':a}]
        c['procedural_claims']=[{'stage':'一审','check_id':'evidence_hearing','event_id':'E','record_type':'judgment','completed':True,'anchor':self.anchor('D',a)}, {'stage':'一审','check_id':'evidence_hearing','event_id':'E','record_type':'hearing_minutes','completed':False,'anchor':{'doc_id':'D','start':0,'end':3,'exact':'假的'}}]
        self.assertEqual(self.find(c,'cross_exam'),[])
    def test_not_cross_import_criminal_grounds(self):
        c=self.base();c['litigation_type']='刑事';c['hearing_rights']=[{'stage':'二审','debate_allowed':False}]
        self.assertIsNone(self.find(c,'debate')[0]['candidate_civil_retrial_ground'])
    def test_no_flag_if_not_submitted_case(self):
        c=self.base();c['precedent_submissions']=[{'case_type':'guiding','court_responded':False,'submitted_as_argument':False}]
        self.assertFalse(self.find(c,'guiding_case_response'))

if __name__=='__main__': unittest.main()

class OriginalRecordScanTests(unittest.TestCase):
    def test_scan_primary_records_without_precomputed_user_tags(self):
        docs={'J':{'body':'一审判决书：该书证均经质证。','doc_type':'一审判决书','stage':'一审','event_id':'E1','source_root':'J'},
              'M':{'body':'庭审笔录：对该书证未组织质证。','doc_type':'庭审笔录','stage':'一审','event_id':'E1','source_root':'M'}}
        s=mod.scan_raw_procedure_records(docs)
        self.assertTrue(s['paired_conflicts'])
        self.assertEqual(s['paired_conflicts'][0]['event_id'],'E1')
    def test_different_event_does_not_fake_same_issue(self):
        docs={'J':{'body':'均经质证','doc_type':'一审判决书','stage':'一审','event_id':'X'},
              'M':{'body':'未组织质证','doc_type':'庭审笔录','stage':'一审','event_id':'Y'}}
        self.assertFalse(mod.scan_raw_procedure_records(docs)['paired_conflicts'])
    def test_complaint_text_never_becomes_primary_record_conflict(self):
        docs={'J':{'body':'均经质证','doc_type':'一审判决书','stage':'一审','event_id':'X'},
              'M':{'body':'未组织质证','doc_type':'申请书','stage':'一审','event_id':'X'}}
        scan=mod.scan_raw_procedure_records(docs)
        self.assertFalse(scan['paired_conflicts'])
        self.assertEqual(scan['signals'][1]['status'],'textual_clue_not_finding')
