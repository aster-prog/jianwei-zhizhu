from neural_test_fixtures import make_paths
import importlib.util, types, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sp=importlib.util.spec_from_file_location('litigation_core_public',(ROOT/'scripts/litigation_core.py'))
core=importlib.util.module_from_spec(sp);sp.loader.exec_module(core)

def mocked(c):
    def run(w):
        names=('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL')
        paths,pipeline=make_paths('p:',event_id=(w.get('events') or [{}])[0].get('id') or 'CASE_REVIEW_PENDING_EVENTS')
        return {'protected_goal':w['claim'], 'event_chronology':[{'event_id':x.get('id')} for x in w.get('events',[])], 'responsibility_ledger':paths,
                'responsibility_pipeline':pipeline,'path_integrity':{'passed':True},
                'foreign_litigation':{'claimant_procedural_rights_first':[]},
                'role_duty_handoff_audit':{'all_exact_event_links_transmitted':True},
                'strategy_six_questions':{'action_owner_target_document_deadline_status':[{'path_id':p['path_id']} for p in paths]}}
    return types.SimpleNamespace(run_unified_case=run)

class PublicPowerTests(unittest.TestCase):
    def run_case(self,c):
        old=core._load
        def load(name,path):
            return mocked(c) if name=='jwz_interregional_provider' else old(name,path)
        with patch.object(core,'_load',side_effect=load):return core.run_unified_case(c)
    def data(self):
        return {'claim':'控告职权行为并争取单位责任','procedural_identity':'控告人',
          'events':[{'id':'e1','time':'2025-06-01','description':'法院收到证据'}],
          'documents':[{'doc_id':'D1','source_root':'ROOT1'}],
          'public_power_acts':[{'act_id':'a1','event_id':'e1','actor_id':'off1','agency':'某机关',
             'action':'原卷记录与后补笔录矛盾','evidence_refs':['D1'],
             'affected_right':'质证','competent_recipient':'有权审判监督机关'}]}
    def test_public_power_claimant_request_is_concrete(self):
        r=self.run_case(self.data())
        x=r['public_power_authority_audit']['records'][0]
        self.assertIn('职权',x['candidate_lawful_request'])
        self.assertEqual(len(x['liability_path_ids']),3)
        self.assertEqual(len(x['right_ids']),1)
        self.assertTrue(x['not_a_criminal_finding'])
        self.assertEqual(set(r['public_power_pipeline']['final_output']),{'a1'})
    def test_unverified_power_source_not_assumed_illegal_or_lawful(self):
        r=self.run_case(self.data()); x=r['public_power_authority_audit']['records'][0]
        self.assertEqual(x['power_source']['status'],'SPECIFIC_LAW_PENDING')
        self.assertEqual(r['real_world_procedural_strategy']['constraints_status'],'NOT_ASSUMED')
    def test_real_constraint_cannot_prove_case_violation(self):
        c=self.data();c['power_asymmetry']={'evidence_control':'对方掌握原卷，待核'}
        r=self.run_case(c)
        self.assertEqual(r['real_world_procedural_strategy']['constraints_status'],'CASE_FACTS_REQUIRE_VERIFICATION')
        self.assertTrue(r['real_world_procedural_strategy']['external_supervision_not_mandatory_prerequisite'])
    def test_unknown_shared_event_rejected(self):
        c=self.data();c['public_power_acts'][0]['event_id']='invented'
        with self.assertRaisesRegex(ValueError,'unknown event'):self.run_case(c)
    def test_right_cannot_disappear_in_pipeline(self):
        r=self.run_case(self.data());r['public_power_pipeline']['final_output'].clear()
        with self.assertRaisesRegex(AssertionError,'public-power route disappeared'):core._validate(r)
    def test_original_official_record_opens_claimant_right(self):
        c={'claim':'依法主张程序救济','original_official_conduct_records':[
            {'record_id':'O1','actor_id':'clerk','issue_id':'n1','source_ref':'原卷O1',
            'original_verified':True,'alleged_misconduct':True}]}
        r=self.run_case(c)
        self.assertEqual(r['public_power_authority_audit']['conservation']['opened'],1)
        self.assertTrue(any(x['issue_id']=='POWER_O1' for x in r['procedural_rights_ledger']))
    def test_no_public_act_no_fabricated_offense(self):
        r=self.run_case({'claim':'追究合同民责','procedural_identity':'原告'})
        self.assertEqual(r['public_power_authority_audit']['records'],[])
        self.assertEqual(r['public_power_pipeline']['final_output'],{})
    def test_source_input_only_candidate_not_verified_outcome(self):
        c=self.data();c['public_power_acts'][0]['authority']={
            'article':'行政诉讼法第三十四条','original_text':'被告对作出的行政行为负有举证责任',
            'official_source':'https://ipc.court.gov.cn/zh-cn/news/view-396.html',
            'effective_version':'2017 amended','applicability_reason':'待审实际是否行政诉讼'}
        r=self.run_case(c)
        self.assertEqual(r['public_power_authority_audit']['records'][0]['power_source']['status'],
                         'CANDIDATE_SOURCE_REQUIRES_ACTUAL_APPLICATION')
        self.assertNotIn('RESOLVED',r['public_power_pipeline']['final_output'].values())

if __name__=='__main__':unittest.main()
