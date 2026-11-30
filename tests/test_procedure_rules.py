import unittest
import importlib.util
from pathlib import Path
import tempfile
import json
import sys
import shutil

SRC=Path(__file__).resolve().parents[1]/'scripts'/'procedure_rules.py'
spec=importlib.util.spec_from_file_location('jwz_procedural_rule_compiler',SRC)
m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)

class ProceduralNeuralTest(unittest.TestCase):
    def base(self):
        s='2026年7月8日二审开庭，主要证据A未经质证。'
        return {'litigation_type':'民事','case_stage':'生效判决','protected_goal':'争取撤销原判并继续追究个人刑责与医院单位责任',
                'documents':[{'doc_id':'trial','body':s,'doc_type':'庭审笔录','source_root':'HearingOriginal','url':'https://fixtures.example/verified-hearing'}]}
    def anchor(self,case,text):
        s=case['documents'][0]['body'];p=s.index(text)
        return {'doc_id':'trial','start':p,'end':p+len(text),'exact':text}
    def test01_civil_fourth_major_unexamined(self):
        c=self.base();c['evidence_chain']=[{'evidence_id':'A','stage':'二审','major':True,'adopted':True,'cross_examined':False,'anchor':self.anchor(c,'未经质证')}]
        r=m.compile_procedural_fits(c);self.assertTrue(any(a['law'].endswith('第4项') for a in r['claimant_requests_first']))
    def test02_no_minor_evidence_elevation(self):
        c=self.base();c['evidence_chain']=[{'evidence_id':'A','major':False,'adopted':True,'cross_examined':False}]
        self.assertFalse(m.compile_procedural_fits(c)['claimant_requests_first'])
    def test03_no_automatic_court_cure(self):
        c=self.base();c['evidence_chain']=[{'major':True,'adopted':True,'cross_examined':False,'waived_after_opportunity':True,'waiver_anchor':{'doc_id':'unavailable','start':1,'end':4,'exact':'waive'}}]
        self.assertTrue(m.compile_procedural_fits(c)['claimant_requests_first'])
    def test04_verified_waiver_works(self):
        c=self.base();c['evidence_chain']=[{'major':True,'adopted':True,'cross_examined':False,'waived_after_opportunity':True,'waiver_anchor':self.anchor(c,'主要证据A'),'opportunity_anchor':self.anchor(c,'未经质证')}]
        self.assertFalse(m.compile_procedural_fits(c)['claimant_requests_first'])
    def test05_unsupported_source_detected(self):
        c=self.base();c['evidence_chain']=[{'major':True,'adopted':True,'cross_examined':False,'anchor':{'doc_id':'trial','start':0,'end':3,'exact':'伪造'}}]
        x=m.compile_procedural_fits(c)['cases'][0]['matched'][0]['original_refs'][0]
        self.assertFalse(x['verified']);self.assertEqual(x['reason'],'quotation_mismatch')
    def test06_type_cannot_cross_to_criminal(self):
        c=self.base();c['litigation_type']='刑事';c['evidence_chain']=[{'major':True,'adopted':True,'cross_examined':False}]
        self.assertIn('不可直接套用',m.compile_procedural_fits(c)['claimant_requests_first'][0]['law'])
    def test07_court_statement_is_not_hearing(self):
        c=self.base();c['evidence_chain']=[{'major':True,'adopted':True,'cross_examined':False,'court_says_cross_examined':True}]
        self.assertTrue(m.compile_procedural_fits(c)['claimant_requests_first'])
    def test08_no_claimant_scope_changes(self):
        c=self.base();before=json.dumps(c,ensure_ascii=False,sort_keys=True)
        r=m.compile_procedural_fits(c)
        self.assertEqual(json.dumps(c,ensure_ascii=False,sort_keys=True),before);self.assertEqual(r['protected_goal'],c['protected_goal'])
    def test09_default_judgment_without_summons(self):
        c=self.base();c['service_chain']=[{'default_judgment':True,'summons_legally_served':False,'served_party':False}]
        self.assertTrue(any(a['law'].endswith('第10项') for a in m.compile_procedural_fits(c)['claimant_requests_first']))
    def test10_no_illegal_default_without_default_judgment(self):
        c=self.base();c['service_chain']=[{'default_judgment':False,'summons_legally_served':False}]
        self.assertFalse(m.compile_procedural_fits(c)['claimant_requests_first'])
    def test11_after_hearing_is_question_not_automatic_violation(self):
        c=self.base();c['service_chain']=[{'default_judgment':True,'service_date':'2026-07-10','hearing_date':'2026-07-08'}]
        r=m.compile_procedural_fits(c);x=next(v for v in r['cases'] if v['rule_id']=='summons_default')['matched']
        self.assertEqual(x[0]['attention_nodes'],['service_after_hearing_requires_context_review']);self.assertFalse(r['claimant_requests_first'])
    def test12_debate_right_ninth(self):
        c=self.base();c['hearing_rights']=[{'stage':'二审','debate_allowed':False}]
        self.assertTrue(any('第9项' in x['law'] for x in m.compile_procedural_fits(c)['claimant_requests_first']))
    def test13_panel_seventh(self):
        c=self.base();c['procedural_rule_facts']=[{'rule_id':'trial_panel','panel_legal':False}]
        self.assertTrue(any('第7项' in x['law'] for x in m.compile_procedural_fits(c)['claimant_requests_first']))
    def test14_necessary_participant_eighth(self):
        c=self.base();c['procedural_rule_facts']=[{'rule_id':'necessary_party','necessary_party_absent':True,'absence_attributable_to_party':False}]
        self.assertTrue(any('第8项' in x['law'] for x in m.compile_procedural_fits(c)['claimant_requests_first']))
    def test15_written_request_fifth(self):
        c=self.base();c['procedural_rule_facts']=[{'rule_id':'investigation_request','evidence_major':True,'objective_inability':True,'written_request':True,'court_did_not_collect':True}]
        self.assertTrue(any('第5项' in x['law'] for x in m.compile_procedural_fits(c)['claimant_requests_first']))
    def test16_claim_scope_eleventh(self):
        c=self.base();c['procedural_rule_facts']=[{'rule_id':'claim_scope','claim_omitted':True}]
        self.assertTrue(any('第11项' in x['law'] for x in m.compile_procedural_fits(c)['claimant_requests_first']))
    def test17_fact_and_media_original_location(self):
        c=self.base();c['hearing_rights']=[{'debate_allowed':False,'anchor':{**self.anchor(c,'未经质证'),'media_time':'00:13:20'}}]
        row=next(x for x in m.compile_procedural_fits(c)['cases'] if x['rule_id']=='debate')['matched'][0]
        self.assertEqual(row['original_refs'][0]['media_time'],'00:13:20')
    def test18_no_record_does_not_mean_legal_or_illegal(self):
        c=self.base();r=m.compile_procedural_fits(c)
        self.assertEqual(r['decision_count'],0);self.assertEqual(len(r['cases']),7)
    def test19_same_fact_three_paths(self):
        c=self.base();r=m.compile_procedural_fits(c)
        self.assertEqual(len(r['three_domain_tracks_locked_open']),3)
    def test20_distinct_doc_type_weights(self):
        c=self.base();c['documents'].append({'doc_id':'party','doc_type':'目录','body':'同一内容'})
        r=m.compile_procedural_fits(c)
        d={x['doc_id']:x for x in r['retrieval_document_weights']}
        self.assertGreater(d['trial']['user_tunable_type_weight'],d['party']['user_tunable_type_weight'])
    def test21_not_overwriting_source_anchor(self):
        c=self.base();c['evidence_chain']=[{'major':True,'adopted':True,'cross_examined':False,'anchor':self.anchor(c,'未经质证')}]
        r=m.compile_procedural_fits(c)
        self.assertEqual(r['cases'][0]['matched'][0]['source_roots'],['HearingOriginal'])
    def test22_onetime_call_existing_foundation(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);shutil.copy(SRC,d/'procedure_rules.py')
            (d/'court_foundation_engine.py').write_text('CALLED=0\ndef run_unified_case(case):\n global CALLED\n CALLED+=1\n return {"path_separation":{"criminal":1,"civil":1,"org":1},"same_fact_network":"one","original_case_engine":{"path_separation":{"criminal":1,"civil":1,"org":1}}}\n','utf-8')
            sp=importlib.util.spec_from_file_location('compiler_tmp',d/'procedure_rules.py');mm=importlib.util.module_from_spec(sp);sys.modules[sp.name]=mm;sp.loader.exec_module(mm)
            out=mm.run_case(self.base());self.assertEqual(len(out['original_case_engine']['path_separation']),3)
    def test23_pretrial_acceptance_needs_original(self):
        c=self.base();c['evidence_chain']=[{'major':True,'adopted':True,'cross_examined':False,'pretrial_accepted':True,'explained_at_hearing':True,'pretrial_anchor':{'doc_id':'not','start':0,'end':1,'exact':'a'}}]
        self.assertTrue(m.compile_procedural_fits(c)['claimant_requests_first'])
    def test25_verified_opportunity_and_waiver_both_required(self):
        c=self.base();c['evidence_chain']=[{'major':True,'adopted':True,'cross_examined':False,'waived_after_opportunity':True,'waiver_anchor':self.anchor(c,'主要证据A')}]
        self.assertTrue(m.compile_procedural_fits(c)['claimant_requests_first'])
    def test26_weight_overrides(self):
        c=self.base();c['document_type_weights']={'庭审笔录':9.0}
        self.assertEqual(m.compile_procedural_fits(c)['retrieval_document_weights'][0]['user_tunable_type_weight'],9.0)
    def test27_chronological_order(self):
        c=self.base();c['service_chain']=[{'default_judgment':True,'summons_legally_served':False,'service_date':'2026-07-10','hearing_date':'2026-07-08'}]
        t=m.compile_procedural_fits(c)['chronological_process_timeline'];self.assertEqual([x['date'] for x in t],['2026-07-08','2026-07-10'])
    def test28_claim_document_not_independent_court_record(self):
        c=self.base();c['documents'][0]['origin_class']='party_claim_document';c['evidence_chain']=[{'major':True,'adopted':True,'cross_examined':False,'anchor':self.anchor(c,'未经质证')}]
        r=m.compile_procedural_fits(c)['cases'][0]['matched'][0];self.assertFalse(r['original_process_record_verified'])
    def test29_civil_criminal_cross_does_not_close_civil_retrial(self):
        c=self.base();c['litigation_type']='民刑交叉';c['evidence_chain']=[{'major':True,'adopted':True,'cross_examined':False}]
        self.assertTrue(any('第4项' in a['law'] for a in m.compile_procedural_fits(c)['claimant_requests_first']))
    def test24_right_first(self):
        c=self.base();c['hearing_rights']=[{'debate_allowed':False}]
        r=m.compile_procedural_fits(c)
        self.assertEqual(r['claimant_requests_first'][0]['priority'],'claimant_right_first')

if __name__=='__main__':unittest.main()
