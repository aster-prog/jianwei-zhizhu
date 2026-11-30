"""Conservation gate regression tests; synthetic only, not legal findings."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('jwz_rules_test',ROOT/'scripts/responsibility_contract.py')
core=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=core
spec.loader.exec_module(core)
RULES=json.loads((ROOT/'rules/core_rules.json').read_text(encoding='utf-8'))

BASE={
 'claim':'在同一事实网络中追究个人刑责、单位民责、组织责任',
 'actors': {'a': {'role': '副院长'}, 'b': {'role': '工作人员'}},
 'events':[
  {'id':'E2', 'time':'2024-02-02','actor':'b','kind':'staff_performance', 'evidence_refs':['DOC2']},
  {'id':'E1', 'time':'2024-01-01','actor':'a','kind':'institution_act', 'evidence_refs':['DOC1']}],
 'documents':[
   {'doc_id':'DOC1','source_root':'SR1','body':'原始文书A'},
   {'doc_id':'DOC2','source_root':'SR2','body':'原始文书B'}],
}
EXISTING={
 'original_case_engine':{
    'research':{'fact_time_graph':{'chronological_event_ids':['E1','E2']},
                'responsibility_consistency': {'lost_edges':[{'lost_domain':'unit_civil','event_id':'E2'}]}}},
 'independent_court_foundation_audit': {'activated':False},
 'claimant_remedies_before_adversarial_analysis':{}
}

class CoreContract(unittest.TestCase):
 def test_parallel_routes_each_event_every_stage(self):
  out=core.build_contract(BASE, EXISTING, RULES)
  core.validate_contract(out)
  ids={p['path_id'] for p in out['responsibility_ledger']}
  self.assertEqual(len(ids),2*sum(len(x) for x in RULES['domains'].values()))
  self.assertEqual([x['event_id'] for x in out['event_chronology']],['E1','E2'])
  for stage, ledger in out['responsibility_pipeline'].items():
   self.assertEqual(ids,set(ledger),stage)
  self.assertEqual(out['protected_goal'],BASE['claim'])
  self.assertEqual(len(out['path_integrity']['upstream_losses_are_visible_not_silent']),1)
  self.assertIn('UNIT_CIVIL',{p['domain'] for p in out['responsibility_ledger'] if p['event_id']=='E2'})
 def test_without_events_still_carries_all_domains(self):
  x=copy.deepcopy(BASE);x['events']=[]
  out=core.build_contract(x,EXISTING,RULES)
  self.assertEqual(set(p['domain'] for p in out['responsibility_ledger']),set(RULES['domains']))
  self.assertEqual(out['event_chronology'][0]['occurrence_time'],None)
 def test_unjustified_close_fails(self):
  x=copy.deepcopy(BASE)
  x['liability_decisions']=[{'event_id':'E1','domain':'UNIT_CIVIL','route':'apparent_agency',
                              'state':'CLOSED_LEGAL','legal_reason':'opponent denies authorization'}]
  with self.assertRaisesRegex(ValueError,'illegal route closure'):
   core.build_contract(x,EXISTING,RULES)
 def test_verified_close_auditable(self):
  x=copy.deepcopy(BASE)
  x['liability_decisions']=[{'event_id':'E1','domain':'UNIT_CIVIL','route':'apparent_agency',
     'state':'CLOSED_LEGAL','legal_reason':'explicitly adjudicated legal exclusion',
     'authority_source':'official_original_statute_source', 'authority_version':'current_at_event_time',
     'reason_evidence_refs':['DOC1'],'authority_verified':True}]
  out=core.build_contract(x,EXISTING,RULES)
  chosen=[r for r in out['responsibility_ledger'] if r['event_id']=='E1' and r['route']=='apparent_agency'][0]
  self.assertEqual(chosen['state'],'CLOSED_LEGAL')
  self.assertEqual(chosen['trace']['final_output']['state'],'CLOSED_LEGAL')
 def test_unverified_result_is_rejected(self):
  x=copy.deepcopy(BASE)
  x['liability_decisions']=[{'event_id':'E1','domain':'PERSONAL_CRIMINAL',
    'route':'individual_offense_elements','state':'RESOLVED','verified_result':'convicted',
    'source_ref':'DOC1'}]
  with self.assertRaisesRegex(ValueError,'result not verified'):
   core.build_contract(x,EXISTING,RULES)
 def test_foreign_trigger_is_conditional(self):
  self.assertFalse(core._foreign(BASE)['activated'])
  x=copy.deepcopy(BASE); x['actors']['a']['nationality']='CN';x['actors']['b']['nationality']='JP'
  out=core._foreign(x)
  self.assertTrue(out['activated'])
  self.assertEqual(out['module'],'conditional_foreign_litigation')
  self.assertIn('criminal_jurisdiction',[q['key'] for q in out['review_questions']])
 def test_independent_legacy_foundation_invoked_once(self):
  x=copy.deepcopy(BASE)
  with tempfile.TemporaryDirectory() as temp:
   folder=Path(temp)
   (folder/'scripts').mkdir();(folder/'rules').mkdir();(folder/'schemas').mkdir()
   (folder/'rules/core_rules.json').write_text((ROOT/'rules/core_rules.json').read_text(encoding='utf-8'),encoding='utf-8')
   (folder/'schemas/decision_contract.schema.json').write_text((ROOT/'schemas/decision_contract.schema.json').read_text(encoding='utf-8'),encoding='utf-8')
   (folder/'scripts/procedure_rules.py').write_text('''\ncalls = 0\ndef run_case(case):\n global calls\n calls += 1\n return {'original_case_engine':{'research':{}},'claimant_remedies_before_adversarial_analysis':{},'problem_reconstruction':{}}\n''',encoding='utf-8')
   old=core.ROOT;core.ROOT=folder
   try:
    out=core.run_unified_case(x)
    self.assertTrue(out['path_integrity']['passed'])
    self.assertEqual(out['execution_order'][2],'v17_procedural_compiler_and_single_legacy_pass')
    self.assertEqual(sys.modules['jwz_procedure_v170'].calls,1)
   finally: core.ROOT=old

 def test_source_graph_cannot_change_during_validation(self):
  out=core.build_contract(BASE, EXISTING, RULES)
  out['responsibility_ledger'][0]['event_id']='FORGED_EVENT'
  with self.assertRaisesRegex(AssertionError,'detached from original action'):
   core.validate_contract(out)

 def test_legal_label_cannot_reassign_another_person_route(self):
  out=core.build_contract(BASE, EXISTING, RULES)
  out['responsibility_ledger'][0]['event_id']='E2'
  with self.assertRaisesRegex(AssertionError,'detached from original action'):
   core.validate_contract(out)

 def test_parallel_liability_cannot_disappear(self):
  out=core.build_contract(BASE, EXISTING, RULES)
  out['responsibility_ledger']=[r for r in out['responsibility_ledger']
      if not (r['event_id']=='E2' and r['domain']=='ORGANIZATIONAL')]
  for stage in RULES['stages']:
   out['responsibility_pipeline'][stage]={r['path_id']:r['trace'][stage]['state']
       for r in out['responsibility_ledger']}
  with self.assertRaisesRegex(AssertionError,'parallel criminal/civil/organization'):
   core.validate_contract(out)

 def test_each_stage_must_keep_original_route(self):
  out=core.build_contract(BASE, EXISTING, RULES)
  lost=out['responsibility_ledger'][0]['path_id']
  del out['responsibility_pipeline']['final_output'][lost]
  with self.assertRaisesRegex(AssertionError,'stage lost original route'):
   core.validate_contract(out)

 def test_refined_skill_retains_runtime_guards(self):
  skill=(ROOT/'skills/case-issue-engine/SKILL.md').read_text(encoding='utf-8')
  for token in ('python scripts/live_engine.py --input','origin_master_action_ledger',
      'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL',
      'intake → fact_network → liability → strategy → final_output',
      '文书级、程序级、跨审级、全案件级、结构性全量'):
   self.assertIn(token,skill)
  self.assertLess(len(skill.encode('utf8')),10000)

if __name__=='__main__': unittest.main()
