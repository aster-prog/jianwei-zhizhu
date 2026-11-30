"""Negative controls for transmission from one case graph to three terminal paths."""
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from copy import deepcopy
import jsonschema
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('jwz_terminal_engine',ROOT/'scripts/court_foundation_engine.py')
eng=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=eng
spec.loader.exec_module(eng)
SCHEMA=json.loads((ROOT/'contracts/terminal-delivery.schema.json').read_text(encoding='utf-8'))


def fixture():
    event={'id':'e1','kind':'institution_act','actor':'a','time':'2024-01-02','description':'工作人员以单位名义签约','evidence_refs':['D1']}
    row={'event_id':'e1','time':event['time'],'kind':event['kind'],'actor':'a',
         'positive_proposition':{'candidate':'单位名义行为可能形成代理权外观，待核原件'},
         'tracks':{
             'civil':{'question':'核单位职权、代理权外观及相对人信赖'},
             'criminal':{'question':'核个人具体行为及主客观犯罪构成'},
             'organizational':{'question':'核组织内部决策及管理责任'},
             'public_supervision':{'question':'核公职人员监察事项和法定权限'},
             'party_discipline':{'question':'核党员纪律条件及身份'}},
         'proposed_action':'调取原合同、授权、单位任职与履行材料','evidence_refs':['D1']}
    graph={'nodes':[{'kind':'event','id':'event:e1','event_id':'e1','source_refs':['D1']}],
           'edges':[{'kind':'opens_review','from':'event:e1','to':'domain:'+d} for d in
              ('personal_criminal','unit_civil','discipline_organizational')],
           'responsibility_domains':['personal_criminal','unit_civil','discipline_organizational']}
    case={'claim':'争取个人刑责和单位民责以及组织监督','actors':{'a':{'role':'工作人员'}},
          'events':[event], 'documents':[{'doc_id':'D1','body':'工作人员以单位名义签约','source_root':'合同原件','doc_type':'合同'}]}
    original={'same_fact_network':True,'path_separation':['个人刑事','单位民事','组织党纪监察'],
              'core':{'chronological_rows':[row]},'research':{'fact_time_graph':graph}}
    foundation={'claimant_relief_first':{'positive_routes_first':[{'claimant_request':'申请再审','document_to_file':'再审申请书'}]}}
    return case,original,foundation

class TestTerminalConduction(unittest.TestCase):
    def assess(self,c,o,f):
        report=eng.build_terminal_delivery_contract(c,o,f,c['claim'])
        jsonschema.validate(report,SCHEMA)
        self.assertFalse(eng.validate_delivery_contract(report))
        return report

    def test_real_question_three_tracks_each_event(self):
        c,o,f=fixture();r=self.assess(c,o,f)
        self.assertEqual(r['transmission_status'],'CANDIDATE_CHAIN_COMPLETE')
        self.assertTrue(r['candidate_chain_complete']);self.assertFalse(r['delivery_ready'])
        self.assertEqual(len(r['records']),3)
        self.assertEqual({t['track'] for t in r['records']},set(eng.TRACK_CONTRACT))
        self.assertTrue(all(t['claimant_request'] and t['evidence_action'] for t in r['records']))
    def test_drop_civil_at_terminal_blocks(self):
        c,o,f=fixture();del o['core']['chronological_rows'][0]['tracks']['civil']
        r=self.assess(c,o,f);self.assertEqual(r['transmission_status'],'BLOCKED')
        self.assertTrue(any('UNIT_CIVIL' in x for x in r['blocking_errors']))
    def test_drop_organizational_at_terminal_blocks(self):
        c,o,f=fixture();row=o['core']['chronological_rows'][0]
        for k in ('organizational','public_supervision','party_discipline'):row['tracks'].pop(k)
        r=self.assess(c,o,f);self.assertFalse(r['delivery_ready'])
    def test_fake_path_labels_without_engine_blocks(self):
        c,o,f=fixture();o['core']={}
        r=self.assess(c,o,f);self.assertEqual(r['transmission_status'],'BLOCKED')
    def test_lost_fact_graph_edge_blocks(self):
        c,o,f=fixture();o['research']['fact_time_graph']['edges'].pop(1)
        r=self.assess(c,o,f);self.assertTrue(any('TRACK_BROKEN' in x for x in r['blocking_errors']))
    def test_bogus_actor_or_source_binding_blocks(self):
        c,o,f=fixture();o['core']['chronological_rows'][0]['actor']='other'
        r=self.assess(c,o,f);self.assertTrue(any('BROKEN_EVENT_PROVENANCE' in x for x in r['blocking_errors']))
    def test_missing_evidence_pending_not_fictitious_proof(self):
        c,o,f=fixture();c['documents']=[]
        r=self.assess(c,o,f);self.assertTrue(all(x['transmission_state']=='PENDING_SOURCE' for x in r['records']))
        self.assertFalse(r['legally_verified'])
        self.assertFalse(r['actually_filed'])
    def test_zero_events_cannot_claim_complete(self):
        c,o,f=fixture();c['events']=[];o['core']['chronological_rows']=[]
        o['research']['fact_time_graph']={'nodes':[],'edges':[],'responsibility_domains':list(eng.DOMAIN_NODE.values())}
        r=self.assess(c,o,f);self.assertEqual(r['transmission_status'],'BLOCKED')
    def test_empty_specific_action_blocks(self):
        c,o,f=fixture();o['core']['chronological_rows'][0]['proposed_action']=''
        r=self.assess(c,o,f);self.assertFalse(r['delivery_ready'])
    def test_source_collection_optional_not_terminal_success_gate(self):
        c,o,f=fixture()
        o['core']['chronological_rows'][0]['proposed_action']=''
        r=self.assess(c,o,f)
        self.assertEqual(r['transmission_status'],'CANDIDATE_CHAIN_COMPLETE')
        self.assertTrue(r['candidate_chain_complete'])
        self.assertFalse(r['delivery_ready'])

    def test_first_claimant_remedy_is_preserved(self):
        c,o,f=fixture();r=self.assess(c,o,f)
        self.assertEqual(r['procedural_remedies_first'][0]['claimant_request'],'申请再审')
    def test_missing_claimant_remedy_blocks(self):
        c,o,f=fixture();f['claimant_relief_first']['positive_routes_first']=[{'claimant_request':'','document_to_file':'申请书'}]
        r=self.assess(c,o,f);self.assertFalse(r['delivery_ready'])
    def test_false_success_injected_rejected(self):
        c,o,f=fixture();r=self.assess(c,o,f);r['blocking_errors']=['DROPPED'];r['candidate_chain_complete']=True
        self.assertIn('FALSE_PASS_WITH_BLOCKING_ERRORS',eng.validate_delivery_contract(r))
    def test_no_unverified_filing_can_be_marked_as_completed(self):
        c,o,f=fixture();r=self.assess(c,o,f);r['records'][0]['filing_status']='FILED'
        self.assertTrue(eng.validate_delivery_contract(r))
        with self.assertRaises(jsonschema.ValidationError):jsonschema.validate(r,SCHEMA)
    def test_internal_and_source_law_remain_distinct(self):
        c,o,f=fixture();r=self.assess(c,o,f)
        self.assertEqual(r['records'][0]['legal_conclusion'],'NOT_ADJUDICATED')
        self.assertEqual(r['maintenance_language'],'Python+English machine states+JSON Schema+Chinese source law')
        self.assertFalse(r['delivery_ready']);self.assertTrue(r['candidate_chain_complete'])

if __name__=='__main__':unittest.main()

class TestSingleEntrypoint(unittest.TestCase):
    def test_wrapper_preserves_original_engine_once_and_exposes_final_contract(self):
        import tempfile
        from shutil import copy2
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            copy2(ROOT/'scripts/court_foundation_engine.py',folder/'court_foundation_engine.py')
            c,o,f=fixture()
            source='''
def run_unified_case(case):
    assert case.get('claim') == '争取个人刑责和单位民责以及组织监督'
    result = %r
    result['old_engine_execution_count'] = 1
    return result
''' % o
            (folder/'context_engine.py').write_text(source,encoding='utf-8')
            spec=importlib.util.spec_from_file_location('jwz_integrated_contract',folder/'court_foundation_engine.py')
            mod=importlib.util.module_from_spec(spec)
            sys.modules[spec.name]=mod
            spec.loader.exec_module(mod)
            result=mod.run_unified_case(c)
            gate=result['terminal_delivery_contract']
            self.assertEqual(result['original_case_engine']['old_engine_execution_count'],1)
            self.assertTrue(gate['candidate_chain_complete'])
            self.assertFalse(gate['delivery_ready'])
            self.assertEqual(len(gate['records']),3)
            self.assertFalse(result['single_fact_network_liabilities']['errors'])
    def test_multi_event_objective_dates_sort_before_terminal_render(self):
        c,o,f=fixture()
        new=deepcopy(c['events'][0]);new['id']='e2';new['time']='2023-12-31'
        c['events']=[c['events'][0],new]
        row=deepcopy(o['core']['chronological_rows'][0]);row['event_id']='e2';row['time']=new['time']
        o['core']['chronological_rows'].append(row)
        node=deepcopy(o['research']['fact_time_graph']['nodes'][0]);node['id']='event:e2';node['event_id']='e2'
        o['research']['fact_time_graph']['nodes'].append(node)
        for d in eng.DOMAIN_NODE.values():o['research']['fact_time_graph']['edges'].append({'kind':'opens_review','from':'event:e2','to':'domain:'+d})
        r=eng.build_terminal_delivery_contract(c,o,f,c['claim'])
        self.assertEqual(r['event_ids_in_order'],['e2','e1'])
