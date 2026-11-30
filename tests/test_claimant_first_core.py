"""Prevent excuse-first drift and conflation of rights/remedies/results."""
import importlib.util,sys,unittest
from pathlib import Path
ENGINE=Path(__file__).resolve().parents[1]/'scripts'/'court_foundation_engine.py'
sp=importlib.util.spec_from_file_location('jwz_claimant_v16',ENGINE);eng=importlib.util.module_from_spec(sp);sys.modules[sp.name]=eng;sp.loader.exec_module(eng)
class ClaimantFirstTests(unittest.TestCase):
    def base(self):return {'question':'我们申请再审，要审计一二审裁判成立基础','case_stage':'二审判决生效拟申请再审','litigation_type':'民事'}
    def test_remedy_for_cross_exam_cannot_be_blocked_by_unverified_refusal(self):
        c=self.base();c['evidence_chain']=[{'stage':'一审','evidence_id':'E1','major':True,'adopted':True,'cross_examined':False,'refused_to_comment':True}]
        r=eng.audit_court_foundation(c);p=r['claimant_relief_first']['positive_routes_first']
        self.assertEqual(len(p),1);self.assertIn('裁定再审',p[0]['claimant_request'])
        self.assertIn('211条第4项',p[0]['legal_basis_or_verification_needed'])
        self.assertIn('严禁',r['claimant_relief_first']['priority_rule'])
    def test_no_procedural_basis_no_invented_illegality(self):
        r=eng.audit_court_foundation(self.base());self.assertEqual(r['claimant_relief_first']['candidate_count'],0)
    def test_no_reasoning_is_not_automatic_retrial(self):
        c=self.base();c['evidence_chain']=[{'evidence_id':'E1','decisive':True,'adopted':True,'cross_examined':True,'reasoned_evaluation':False,'material_objection':True}]
        p=eng.audit_court_foundation(c)['claimant_relief_first']['positive_routes_first']
        self.assertEqual(len(p),1);self.assertIn('不直接等于',p[0]['legal_basis_or_verification_needed'])
        self.assertIn('另行依法请求再审',p[0]['claimant_request'])
    def test_guiding_case_no_automatic_211(self):
        c=self.base();c['precedent_submissions']=[{'stage':'二审','case_id':'指42','case_type':'guiding','submitted_as_argument':True,'court_responded':False}]
        p=eng.audit_court_foundation(c)['claimant_relief_first']['positive_routes_first'];self.assertEqual(len(p),1)
        self.assertEqual(p[0]['issue'],'applicable_law');self.assertIn('不直接等于',p[0]['legal_basis_or_verification_needed'])
    def test_non_civil_no_wrong_civil_statute(self):
        c=self.base();c['litigation_type']='刑事';c['hearing_rights']=[{'stage':'二审','debate_allowed':False}]
        p=eng.audit_court_foundation(c)['claimant_relief_first']['positive_routes_first'];self.assertEqual(len(p),1)
        self.assertIn('禁止直接套用',p[0]['legal_basis_or_verification_needed'])
    def test_provenance_and_unknown_preserved(self):
        c=self.base();t='卷宗该书证未被提交质证';a={'doc_id':'E','start':0,'end':len(t),'exact':t}
        c.update(documents=[{'doc_id':'E','body':t,'source_root':'A'}],evidence_chain=[{'evidence_id':'e','major':True,'adopted':True,'cross_examined':False,'anchor':a}])
        p=eng.audit_court_foundation(c)['claimant_relief_first']['positive_routes_first']
        self.assertEqual(len(p),1);self.assertTrue(p[0]['original_records'][0]['verified'])
    def test_pending_second_instance_cure_not_exculpation(self):
        c=self.base();c['hearing_rights']=[{'stage':'一审','debate_allowed':False}]
        c['second_instance_corrections']=[{'check_id':'debate_right','description':'二审自称已补正'}]
        r=eng.audit_court_foundation(c);self.assertEqual(r['claimant_relief_first']['candidate_count'],1)
        self.assertFalse(r['second_instance_correction_records'][0]['verified_original']['verified'])
    def test_sample_missing_does_not_invent_effect_rate(self):
        out=eng.procedural_outcome_rates(self.base());self.assertEqual(out['status'],'no_verified_same_cohort_data');self.assertFalse(out['cohorts'])
    def test_unverified_outcome_excluded(self):
        c=self.base();c['outcome_cases']=[{'case_id':'1','original_source_id':'judg1','source_verified':False,'eligible_ground':'evidence_hearing','retrial_accepted':True}]
        self.assertEqual(eng.procedural_outcome_rates(c)['total_verified_inputs'],0)
    def test_outcome_stage_denominator_dedup_and_no_causal_claim(self):
        c=self.base();row={'case_id':'1','original_source_id':'doc1','source_verified':True,'legal_system':'civil','case_stage':'retrial_petition','eligible_ground':'evidence_hearing','retrial_accepted':True,'judgment_vacated':False}
        c['outcome_cases']=[row,row.copy(),{'case_id':'2','original_source_id':'doc2','source_verified':True,'legal_system':'civil','case_stage':'retrial_petition','eligible_ground':'evidence_hearing','retrial_accepted':False}]
        stats=eng.procedural_outcome_rates(c);self.assertEqual(stats['total_verified_inputs'],2)
        m=stats['cohorts'][0]['metrics'];self.assertEqual(m['retrial_accepted']['denominator_verified_with_outcome'],2)
        self.assertEqual(m['retrial_accepted']['observed_rate'],0.5)
        self.assertEqual(m['judgment_vacated']['denominator_verified_with_outcome'],1)
        self.assertTrue(m['retrial_accepted']['comparable_sample_too_small'])
    def test_current_problem_dag_remedy_precedes_defenses(self):
        p=eng.reconstruct_problem(self.base());dag=p['task_dag'];ids={x['id']:i for i,x in enumerate(dag)}
        self.assertLess(ids['P3'],ids['P6']);self.assertIn('己方主张',dag[3]['name'])
    def test_parallel_three_liabilities_remain_in_wrapper(self):
        src=ENGINE.read_text();self.assertIn('single_fact_network_liabilities',src)
        self.assertIn('existing = module.run_unified_case(working)',src)
        self.assertIn("'closed_by_procedural_issue': None if terminal['blocking_errors'] else False",src)
if __name__=='__main__':unittest.main()
