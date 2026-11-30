"""Acceptance checks against the one canonical runtime, including contradictions deliberately injected."""
from pathlib import Path
import importlib.util
import copy, json, unittest
ROOT=Path(__file__).resolve().parents[1]
s=importlib.util.spec_from_file_location('jwz_integrated',ROOT/'scripts/governance_linker.py')
e=importlib.util.module_from_spec(s);s.loader.exec_module(e)
base={'claim':'控方要求被告医院承担单位责任，并审查军队部门纪律及刑事责任','actors':{'a':{'role':'现役副院长'},'h':{'role':'被告医院','entity_type':'organization'}},'defendant':{'name':'解放军某军队医院','type':'军队单位'},'institution':{'type':'unknown'},'events':[{'id':'A','kind':'role','actor':'a','time':None,'evidence_refs':[]},{'id':'B','kind':'denial','actor':'h','time':None,'evidence_refs':[]}],'relative_chronology':['A','B']}
class UnifiedAcceptance(unittest.TestCase):
 def org(self,typename):
  x=copy.deepcopy(base);x['defendant']={'name':typename};x['institution']={'type':'unknown'}
  return e.build_parallel_review(x)
 def test_01_military_public_institution_coexist(self):
  x=self.org('某军队所属事业单位医院');ax=x['organization']['axes'];self.assertIn('military',ax['affiliation']);self.assertIn('public_institution',ax['institutional_form']);self.assertEqual(len(x['military_routes']),3)
 def test_02_government_org(self):
  x=self.org('某市人民政府机关');self.assertIn('government_organ',x['organization']['axes']['institutional_form']);self.assertIn('public_supervision',x['organization']['routes_open'])
 def test_03_state_central_enterprise(self):
  x=self.org('某中央企业央企'); self.assertIn('central_state_assets',x['organization']['axes']['affiliation']);self.assertIn('state_asset_supervision',x['organization']['routes_open'])
 def test_04_state_local_capital_participating(self):
  x=self.org('地方国企国有参股公司');self.assertIn('state_participating',x['organization']['axes']['capital_control'])
 def test_05_state_wholly_owned(self):
  x=self.org('国有独资公司');self.assertIn('state_wholly_owned',x['organization']['axes']['capital_control'])
 def test_06_state_controlled_foreign_venture(self):
  x=self.org('国有控股中外合资公司');ax=x['organization']['axes']['capital_control'];self.assertIn('state_controlled',ax);self.assertIn('joint_venture',ax);self.assertIn('foreign_invested',ax);self.assertIn('foreign_investment_compliance',x['organization']['routes_open'])
 def test_07_private_market_entity(self):
  x=self.org('民营企业'); self.assertIn('private_controlled',x['organization']['axes']['capital_control']);self.assertIn('market_compliance',x['organization']['routes_open'])
 def test_08_foreign_investment_not_equivalent_control(self):
  x=self.org('外商投资公司');self.assertIn('foreign_invested',x['organization']['axes']['capital_control']);self.assertNotIn('state_controlled',x['organization']['axes']['capital_control'])
 def test_09_role_civil_servant_default_party_without_party_proof(self):
  x=copy.deepcopy(base);x['actors']['a']={'role':'公务员'};o=e.build_parallel_review(x);self.assertTrue(o['actor_working_assumptions']['a']['party_review_trigger']);self.assertEqual(o['actor_working_assumptions']['a']['party_working_assumption'],'default_party_for_analysis');self.assertIn('默认党员',o['chronological_rows'][0]['scope_gate']['party'])
 def test_10_explicit_nonparty_only_closes_personal_party(self):
  x=copy.deepcopy(base);x['actors']['a']['party_member']=False;y=e.build_parallel_review(x);self.assertFalse(y['actor_working_assumptions']['a']['party_review_trigger']);self.assertEqual(len(y['military_routes']),3)
 def test_11_in_text_nonparty(self):
  x=copy.deepcopy(base);x['actors']['a']={'role':'现役军人，明确非党员'};o=e.build_parallel_review(x);self.assertFalse(o['actor_working_assumptions']['a']['party_review_trigger'])
 def test_12_political_alias_is_retrieval_not_conflict(self):
  x=copy.deepcopy(base);x['claim']='向军委政治部、局纪委、保卫科反映八项注意问题';o=e.build_parallel_review(x);self.assertEqual(o['runtime_conflicts'],[]);self.assertIn('军委政治部',o['query_reconstruction']['normalized_search_terms']);self.assertIn('八项注意',o['query_reconstruction']['normalized_search_terms'])
 def test_13_civil_criminal_cannot_close_unit(self):
  x=copy.deepcopy(base);x['route_decisions']=[{'module':'criminal','domain':'civil','action':'close','reason':'涉刑且医院否认授权'}];o=e.build_parallel_review(x);self.assertIn('表见代理',o['unclosed_civil_tracks']);self.assertEqual(o['runtime_conflicts'][0]['location'],'criminal')
 def test_14_evidence_chronology_not_runtime_fault(self):
  x=copy.deepcopy(base);x['events'][0]['time']='2025-05-01';x['events'][1]['time']='2025-01-01';o=e.build_parallel_review(x);self.assertTrue(o['fact_audit_flags']);self.assertFalse(o['runtime_conflicts'])
 def test_15_no_progress_loop_has_specific_module(self):
  x=copy.deepcopy(base);x['execution_trace']=[{'module':'fetch','task':'retry','state':'waiting','evidence_version':'0'}]*3;o=e.build_parallel_review(x);self.assertEqual(o['runtime_conflicts'][0]['location'],'fetch')
 def test_16_graph_cycle_explicit(self):
  x=copy.deepcopy(base);x['dependency_graph']={'A':['B'],'B':['A']};o=e.build_parallel_review(x);self.assertEqual(o['runtime_conflicts'][0]['type'],'circular_dependency')
 def test_17_compact_view_has_organization_and_party(self):
  o=e.build_parallel_review(base);self.assertEqual(o['compact_case_view']['claim'],base['claim']);self.assertIn('a',o['compact_case_view']['party_defaults']);self.assertTrue(o['compact_case_view']['organization'])
 def test_18_no_military_false_positive(self):
  o=self.org('被告不是军队单位');self.assertFalse(o['military_routes']);self.assertNotIn('military',o['organization']['axes']['affiliation'])
 def test_19_no_fake_reference_or_guilt(self):
  o=e.build_parallel_review(base);self.assertFalse(o['diagnostics']['criminal_verdict_assumed']);self.assertEqual(o['chronological_rows'][0]['evidence_refs'],[])
 def test_20_organization_entity_must_not_become_party_person(self):
  x=copy.deepcopy(base);x['actors']['h']['party_member']=None;out=e.build_parallel_review(x)
  self.assertFalse(out['actor_working_assumptions']['h']['party_review_trigger'])
  self.assertNotIn('h',out['compact_case_view']['party_defaults'])
 def test_21_compact_cli_output_prevents_repeated_boilerplate(self):
  import subprocess,sys,tempfile
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'case.json';path.write_text(json.dumps(base,ensure_ascii=False))
   out=subprocess.check_output([sys.executable,str(ROOT/'scripts/governance_linker.py'),'--input',str(path)],text=True)
   doc=json.loads(out);self.assertIn('chronology',doc);self.assertNotIn('chronological_rows',doc);self.assertEqual(len(doc['military_routes']),3)
 def test_22_single_runtime_no_shadow_module(self):
  self.assertFalse((ROOT/'scripts/military_routing.py').exists());self.assertNotIn('spec_from_file_location',(ROOT/'scripts/governance_linker.py').read_text());self.assertFalse((ROOT/'skills/military-parallel-routing').exists())
if __name__=='__main__':unittest.main()
