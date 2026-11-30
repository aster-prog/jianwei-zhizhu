"""Regression: dual-device integrity and one-graph responsibility wiring."""
import copy
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from live_engine import derive_source_right_and_norm_claims, bind_shared_responsibility, verify_core_zero, conduct_zero_origin_and_new_claims
from release_sync_gate import compare, snapshot


class StubResponsibility:
    @staticmethod
    def _goal(case):
        return case['claim']
    @staticmethod
    def _routes(case, rules):
        return {d: ['candidate'] for d in ('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL')}
    @staticmethod
    def _terminal(basis, route, rules, refs):
        if not basis.get('authority_verified'):
            raise AssertionError('false terminal closure')
    class RulePath:
        @staticmethod
        def read_text(encoding):
            return '{"states": {"terminal": ["CLOSED_LEGAL","RESOLVED"]}}'
    RULE_PATH = RulePath()


def fixture():
    domains = ['PERSONAL_CRIMINAL', 'UNIT_CIVIL', 'ORGANIZATIONAL']
    route_ids = ['A:' + d for d in domains]
    routes = [{'path_id': i, 'event_id': 'A', 'domain': d, 'route': 'candidate', 'state': 'PENDING'}
              for i,d in zip(route_ids,domains)]
    action = {'action_id':'A','evidence_refs':['DOC-1'],'source_root':'DOC-1',
              'responsibility_exact_path_ids_by_domain':{d:[i] for d,i in zip(domains,route_ids)}}
    pipeline = {stage:{i:'OPEN' for i in route_ids}
                for stage in ('intake','fact_network','liability','strategy','final_output')}
    result = {'origin_master_action_ledger':{'actions':[action],
              'shared_liability_path_ids':route_ids,
              'unexercised_rights_preserved_in_strategy':['RIGHT-1']},
              'responsibility_ledger':routes,'responsibility_pipeline':pipeline,
              'rights_origin_first':{'rights':[{'right_id':'RIGHT-1'}],
              'right_to_strategy_actions':[{'right_id':'RIGHT-1'}]},
              'strategy_six_questions':{}}
    return result

class ReleaseSync(unittest.TestCase):
    def test_positive_same_act_multiple_responsibility_domains(self):
        contract=bind_shared_responsibility({'claim':'争取被告单位承担合同与代理责任','documents':[]}, fixture(), StubResponsibility)
        self.assertEqual(len(contract['candidate_route_order']),3)
        self.assertEqual(contract['candidate_route_order'][0]['domain'],'UNIT_CIVIL')
        self.assertTrue(contract['legacy_procedure_rules_controller_not_invoked'])
    def test_missing_route_cannot_hide_in_strategy(self):
        x=fixture();x['responsibility_pipeline']['final_output'].pop('A:UNIT_CIVIL')
        with self.assertRaises(AssertionError):bind_shared_responsibility({'claim':'合同'},x,StubResponsibility)
    def test_other_event_cannot_take_liability(self):
        x=fixture();x['responsibility_ledger'][0]['event_id']='B'
        with self.assertRaises(AssertionError):bind_shared_responsibility({'claim':'合同'},x,StubResponsibility)
    def test_false_closure_rejected(self):
        x=fixture();x['responsibility_ledger'][0]['state']='CLOSED_LEGAL';x['responsibility_ledger'][0]['terminal_basis']={'authority_verified':False}
        with self.assertRaises(AssertionError):bind_shared_responsibility({'claim':'合同'},x,StubResponsibility)
    def test_original_right_cannot_disappear(self):
        x=fixture();x['origin_master_action_ledger']['unexercised_rights_preserved_in_strategy']=[]
        with self.assertRaises(AssertionError):bind_shared_responsibility({'claim':'合同'},x,StubResponsibility)
    def test_corrupt_second_device_snapshot_detected(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp);(path/'source.py').write_text('x=1',encoding='utf-8')
            a=snapshot(path)
            (path/'source.py').write_text('x=2',encoding='utf-8')
            diff=compare(snapshot(path),a)
            self.assertFalse(diff['equal']);self.assertEqual(diff['modified'],['source.py'])
    def test_unexpected_and_missing_file_detected(self):
        a={'files':{'a':{'sha256':'A'}}};b={'files':{'b':{'sha256':'B'}}}
        self.assertEqual(compare(a,b)['unexpected'],['a'])
        self.assertEqual(compare(a,b)['missing'],['b'])



def core_zero_fixture():
    result=fixture()
    action=result['origin_master_action_ledger']['actions'][0]
    action.update({'actor_ids':['PERSON-1'], 'knowledge_or_instruction_links':[],
       'choice_made':'ACTION_RECORDED', 'connected_human_choice_edge_ids':[],
       'derived_procedure_node_id':'A', 'evidence_proof_route_ids':['EVIDENCE-A'],
       'duty_legal_norm_binding_ids':[], 'source_right_or_power_ids':['RIGHT-1'],
       'final_claimant_action':'调查并请求依法承担责任'})
    result['origin_master_action_ledger']['connected_human_choice_network']={
       'edges':[], 'source_root_groups':[], 'one_source_of_truth':True}
    result['all_participant_actor_root']={'actions':[{'action_id':'A'}]}
    result['case_continuity_conduction']={'events':[{'action_id':'A'}]}
    result['preissue_choice_conduction']={'multinational_fact_gate':{
       'multinational_fact_trigger':False,
       'interregional_procedure_is_separate_from_multinational_citizenship':True}}
    result['procedure_evidence_conduction']={'routes':[{'action_id':'A'}]}
    result['automatic_norm_chains']={'bindings':[]}
    result['strategy_six_questions']['origin_master_action_ledger']={
       'actions':[{'action_id':'A'}]}
    return result


class CoreZeroInvariants(unittest.TestCase):
    def test_rights_and_behavior_generate_procedure(self):
        self.assertTrue(verify_core_zero(core_zero_fixture())['verified'])
    def test_missing_original_action_rejected(self):
        r=core_zero_fixture();r['all_participant_actor_root']['actions']=[]
        with self.assertRaisesRegex(AssertionError,'actor/right action'):
            verify_core_zero(r)
    def test_procedure_cannot_replace_source_human_choice(self):
        r=core_zero_fixture();r['origin_master_action_ledger']['actions'][0]['derived_procedure_node_id']='X'
        with self.assertRaisesRegex(AssertionError,'procedure was not derived'):
            verify_core_zero(r)
    def test_source_right_stays_connected(self):
        r=core_zero_fixture();r['origin_master_action_ledger']['actions'][0]['source_right_or_power_ids']=['FAKE']
        with self.assertRaisesRegex(AssertionError,'source right not'):
            verify_core_zero(r)
    def test_behavior_relation_cannot_silently_disappear(self):
        r=core_zero_fixture();r['origin_master_action_ledger']['actions'][0]['connected_human_choice_edge_ids']=['LOST']
        with self.assertRaisesRegex(AssertionError,'linked behavior was lost'):
            verify_core_zero(r)
    def test_original_human_act_cannot_disappear_from_continuity(self):
        r=core_zero_fixture();r['case_continuity_conduction']['events']=[]
        with self.assertRaisesRegex(AssertionError,'continuity lost'):
            verify_core_zero(r)
    def test_multinational_is_independent_gated_review(self):
        r=core_zero_fixture();r['preissue_choice_conduction']['multinational_fact_gate']['multinational_fact_trigger']=True
        with self.assertRaisesRegex(AssertionError,'multinational facts'):
            verify_core_zero(r)
        r['foreign_litigation']={'activated':True}
        self.assertTrue(verify_core_zero(r)['multinational_trigger_audited'])
    def test_interregional_gate_not_replaced_with_nationality(self):
        r=core_zero_fixture();r['preissue_choice_conduction']['multinational_fact_gate']['interregional_procedure_is_separate_from_multinational_citizenship']=False
        with self.assertRaisesRegex(AssertionError,'HK/MO/TW'):
            verify_core_zero(r)
    def test_strategy_cannot_drop_source_behavior(self):
        r=core_zero_fixture();r['strategy_six_questions']['origin_master_action_ledger']['actions']=[]
        with self.assertRaisesRegex(AssertionError,'strategy has'):
            verify_core_zero(r)


class ZeroOriginLegalReview(unittest.TestCase):
    def _double(self):
        r=core_zero_fixture()
        domains=('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL')
        ids=['B:'+d for d in domains]
        a=copy.deepcopy(r['origin_master_action_ledger']['actions'][0])
        a.update({'action_id':'B','derived_procedure_node_id':'B','source_root':'DOC-B',
          'evidence_refs':['DOC-B'],'responsibility_exact_path_ids_by_domain':
          {d:[pid] for d,pid in zip(domains,ids)}})
        r['origin_master_action_ledger']['actions'].append(a)
        r['origin_master_action_ledger']['shared_liability_path_ids']+=ids
        r['responsibility_ledger'] += [{'path_id':pid,'event_id':'B','domain':d,
           'route':'candidate','state':'PENDING'} for d,pid in zip(domains,ids)]
        for stage in r['responsibility_pipeline']:
            r['responsibility_pipeline'][stage].update({pid:'OPEN' for pid in ids})
        return r
    def _legal(self,action,grade,source):
        return {'action_id':action,'legal_grade':grade,'official_norm_source':'official original',
                'norm_article':'verified article','effective_version':'valid for action',
                'verified_elements':['each required element'],
                'original_evidence_refs':[source],'official_source_verified':True}
    def test_six_review_channels_and_five_stages(self):
        r=conduct_zero_origin_and_new_claims({},self._double())
        self.assertEqual(len(r['actions']),2)
        self.assertEqual(len(r['six_route_programs']),12)
        self.assertTrue(all(len(p['five_stage_existing_path_trace'])==5 for p in r['six_route_programs']))
        # Six review tracks stay in the ledger; without an exact military actor
        # AND his own alleged offense neither military track is filing-ready.
        self.assertEqual(len(r['new_claims_for_claimant']),8)
        self.assertEqual(len([q for q in r['six_route_programs'] if q['program_code'].startswith('MILITARY')]),4)
    def test_original_minus_one_return_zero_and_parent_not_erased(self):
        case={'verified_action_norm_evaluations':[self._legal('A',-1,'DOC-1'),
               self._legal('B',0,'DOC-B')],
              'human_action_legal_successions':[{'earlier_action_id':'A','later_action_id':'B',
                'relation':'RETURN_OR_RESTITUTION','original_link_evidence_refs':['DOC-1']}]}
        r=conduct_zero_origin_and_new_claims(case,self._double())
        self.assertEqual([a['legal_grade'] for a in r['actions']],[-1,0])
        self.assertEqual(r['actions'][1]['original_responsibility_root'],'A')
        self.assertIn('A:UNIT_CIVIL',r['actions'][1]['original_root_open_routes_only_as_context'])
    def test_unrelated_action_is_new_root(self):
        r=conduct_zero_origin_and_new_claims({},self._double())
        self.assertEqual([x['original_responsibility_root'] for x in r['actions']],['A','B'])
    def test_unverified_law_cannot_impose_minus_one(self):
        with self.assertRaisesRegex(AssertionError,'verified original norm'):
            conduct_zero_origin_and_new_claims({'verified_action_norm_evaluations':[
                {'action_id':'A','legal_grade':-1,'official_norm_source':'unknown'}]},self._double())
    def test_relabeling_does_not_clear_negative(self):
        c={'verified_action_norm_evaluations':[self._legal('A',-1,'DOC-1')],
           'human_action_legal_successions':[{'earlier_action_id':'A','later_action_id':'B',
                'relation':'PROCEDURAL_RECHARACTERIZATION','original_link_evidence_refs':['DOC-1']}]}
        r=conduct_zero_origin_and_new_claims(c,self._double())
        self.assertEqual(r['actions'][0]['legal_grade'],-1)
        self.assertEqual(r['actions'][1]['original_responsibility_root'],'A')
    def test_missing_stage_fails_closed(self):
        r=self._double();r['responsibility_pipeline']['strategy'].pop('B:UNIT_CIVIL')
        with self.assertRaisesRegex(AssertionError,'five-stage'):
            conduct_zero_origin_and_new_claims({},r)
    def test_six_programs_not_duplicated_as_already_raised(self):
        codes=['MILITARY_DISCIPLINE','UNIT_AND_LEADERSHIP','CIVIL_RETURN_AND_DAMAGES',
                'PUBLIC_SECURITY_PENALTY','PERSONAL_CRIMINAL','MILITARY_SECURITY_INVESTIGATION']
        r=conduct_zero_origin_and_new_claims({'formally_raised_claim_ids':codes},core_zero_fixture())
        self.assertEqual(r['new_claims_for_claimant'],[])
    def test_cyclic_succession_is_rejected(self):
        refs=['DOC-1']
        links=[{'earlier_action_id':'A','later_action_id':'B','relation':'REMEDY',
                'original_link_evidence_refs':refs},
               {'earlier_action_id':'B','later_action_id':'A','relation':'REMEDY',
                'original_link_evidence_refs':['DOC-B']}]
        with self.assertRaisesRegex(AssertionError,'cyclical'):
            conduct_zero_origin_and_new_claims({'human_action_legal_successions':links},self._double())



# Dynamic legal derivation contracts: actual normative bindings from the original
# choice_chain_core, not repeated six fixed programs or new liability routes.
DYNAMIC_DOMAINS=('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL')
DYNAMIC_STAGES=('intake','fact_network','liability','strategy','final_output')
def dynamic_fixture():
    dom=DYNAMIC_DOMAINS;stage=DYNAMIC_STAGES
    action={'action_id':'E1','actor_ids':['P1'],'source_root':'D1','evidence_refs':['D1'],
      'source_right_or_power_ids':['R1'],'evidence_proof_route_ids':['EVID1'],
      'responsibility_exact_path_ids_by_domain':{d:[f'E1:{d}'] for d in dom}}
    law={'route':'CUSTOM_CIVIL_RESTITUTION','articles':['示例第十条'],
         'official_source':'https://official.example/original','version_required':'行为时有效待核',
         'proof_status':'PENDING','candidate_elements':'权属、占有及损失'}
    binding={'binding_id':'N1','actor_id':'P1','event_id':'E1','law_routes':[law],
             'prior_notice':['NOTICE1'],'target':'有管辖权的法院','instrument':'返还原物及其他救济申请',
             'claimant_positive_theory':'经核验争取返还'}
    outlet={'outlet_id':'O1','norm_binding_id':'N1','action_id':'E1','actor_id':'P1',
            'candidate_legal_route':'CUSTOM_CIVIL_RESTITUTION',
            'specific_potential_liability_outlets_by_domain':{
              'UNIT_CIVIL':['E1:UNIT_CIVIL'],'PERSONAL_CRIMINAL':[],'ORGANIZATIONAL':[]}}
    return {'origin_master_action_ledger':{'actions':[action]},
            'responsibility_ledger':[{'event_id':'E1','path_id':f'E1:{d}','domain':d} for d in dom],
            'responsibility_pipeline':{st:{f'E1:{d}':'OPEN' for d in dom} for st in stage},
            'automatic_norm_chains':{'bindings':[binding]},
            'responsibility_neural_traction':{'norm_to_specific_liability_outlets':[outlet]},
            'rights_origin_first':{'rights':[{'right_id':'R1','actor_id':'P1','source_refs':['D1']}],
             'right_to_strategy_actions':[{'right_id':'R1','claimant_action':'依法行使权利'}]}}

class DynamicSourceNormRegression(unittest.TestCase):
    def test_01_new_norm_not_a_six_template(self):
        x=derive_source_right_and_norm_claims({},dynamic_fixture())
        self.assertEqual(x['law_routes_in_original_core'],1)
        self.assertEqual(x['dynamic_norm_claims'][0]['legal_route'],'CUSTOM_CIVIL_RESTITUTION')
        self.assertEqual(len(x['preexisting_right_opportunities']),1)
    def test_02_three_domain_paths_do_not_mix(self):
        p=derive_source_right_and_norm_claims({},dynamic_fixture())['dynamic_norm_claims'][0]
        self.assertEqual(p['action_id'],'E1')
        self.assertEqual(p['candidate_liability_path_ids_by_domain']['UNIT_CIVIL'],['E1:UNIT_CIVIL'])
        self.assertEqual(p['source_independent_evidence_refs'],['D1'])
        self.assertEqual(set(p['five_stage_existing_path_trace']),set(DYNAMIC_STAGES))
        self.assertFalse(p['authority_and_legal_basis_verified'])
    def test_03_missing_original_norm_outlet_fails(self):
        g=dynamic_fixture();g['responsibility_neural_traction']['norm_to_specific_liability_outlets']=[]
        with self.assertRaises(AssertionError):derive_source_right_and_norm_claims({},g)
    def test_04_cross_action_responsibility_fails(self):
        g=dynamic_fixture();g['responsibility_neural_traction']['norm_to_specific_liability_outlets'][0]['specific_potential_liability_outlets_by_domain']['UNIT_CIVIL']=['E2:UNIT_CIVIL']
        with self.assertRaises(AssertionError):derive_source_right_and_norm_claims({},g)
    def test_05_missing_stage_fails(self):
        g=dynamic_fixture();g['responsibility_pipeline']['final_output'].pop('E1:UNIT_CIVIL')
        with self.assertRaises(AssertionError):derive_source_right_and_norm_claims({},g)
    def test_06_unverified_original_remains_unverified(self):
        g=dynamic_fixture();g['automatic_norm_chains']['bindings'][0]['law_routes'][0]['official_source']=None
        p=derive_source_right_and_norm_claims({},g)['dynamic_norm_claims'][0]
        self.assertIsNone(p['original_legal_source_candidate']);self.assertFalse(p['authority_and_legal_basis_verified'])
    def test_07_existing_formal_claim_deduplicates(self):
        g=dynamic_fixture();x=derive_source_right_and_norm_claims({},g)
        ids=[v['request_id'] for v in x['new_candidates_not_listed_in_existing_ids']]
        self.assertEqual(derive_source_right_and_norm_claims({'formally_raised_claim_ids':ids},g)['new_candidates_not_listed_in_existing_ids'],[])
    def test_08_new_norm_cannot_disappear(self):
        g=dynamic_fixture();g['automatic_norm_chains']['bindings'][0]['law_routes'].append({'route':'NEW_LEGAL_ROUTE'})
        with self.assertRaisesRegex(AssertionError,'original person/act/statutory path disappeared'):
            derive_source_right_and_norm_claims({},g)
    def test_09_other_actor_cannot_take_legal_route(self):
        g=dynamic_fixture();g['responsibility_neural_traction']['norm_to_specific_liability_outlets'][0]['actor_id']='P2'
        with self.assertRaises(AssertionError):derive_source_right_and_norm_claims({},g)
    def test_10_right_without_procedural_act_still_preserved(self):
        g=dynamic_fixture();g['rights_origin_first']['rights'].append({'right_id':'R2','actor_id':'P1'})
        g['rights_origin_first']['right_to_strategy_actions'].append({'right_id':'R2','claimant_action':'保全'})
        x=derive_source_right_and_norm_claims({},g)
        self.assertEqual(len(x['preexisting_right_opportunities']),2)
        self.assertIn('NO_FABRICATED_LIABILITY',x['preexisting_right_opportunities'][-1]['stage_status'])
    def test_11_duplicate_outlet_fails(self):
        g=dynamic_fixture();a=g['responsibility_neural_traction']['norm_to_specific_liability_outlets'];a.append(copy.deepcopy(a[0]))
        with self.assertRaises(AssertionError):derive_source_right_and_norm_claims({},g)
    def test_12_orphan_right_fails(self):
        g=dynamic_fixture();g['rights_origin_first']['right_to_strategy_actions'].append({'right_id':'FAKE'})
        with self.assertRaises(AssertionError):derive_source_right_and_norm_claims({},g)
    def test_13_duplicate_norm_binding_fails(self):
        g=dynamic_fixture();a=g['automatic_norm_chains']['bindings'];a.append(copy.deepcopy(a[0]))
        with self.assertRaises(AssertionError):derive_source_right_and_norm_claims({},g)
    def test_14_execution_cannot_be_falsely_claimed(self):
        p=derive_source_right_and_norm_claims({},dynamic_fixture())['dynamic_norm_claims'][0]
        self.assertTrue(p['candidate_only_not_a_legal_finding'])
        self.assertEqual(p['actual_execution'],'NOT_FILED')



class PublicEntryDynamicProjection(unittest.TestCase):
    def test_single_original_controller_and_norm_right_output(self):
        """Run the public entry with a synthetic case and count incumbent calls."""
        from unittest.mock import patch
        import live_engine

        case = {
            'claim': '维护当事人程序参与权',
            'actors': {'party': {'role': '原告'}},
            'events': [{'id': 'SYN:E1', 'time': '2025-02-01', 'actor_id': 'party',
                        'description': '原告提交核对送达及举证期限的书面申请',
                        'source_root': 'SYN:D1', 'evidence_refs': ['SYN:D1']}],
            'official_law_fetch_mode': 'OFFLINE_EXPLICIT',
        }
        load = live_engine._load
        provider = load('continuity_conductor')
        def load_tracked(name):
            return provider if name == 'continuity_conductor' else load(name)
        with (patch.object(live_engine, '_load', side_effect=load_tracked),
              patch.object(provider, 'run_unified_case', wraps=provider.run_unified_case) as run,
              patch.object(provider, 'reverse_verify', wraps=provider.reverse_verify) as reverse):
            out = live_engine.run_unified_case(case)
        run.assert_called_once()
        reverse.assert_called()
        self.assertEqual(reverse.call_args.args[0]['origin_master_action_ledger'],
                         out['origin_master_action_ledger'])
        self.assertTrue(out['core_zero_integrity']['verified'])
        self.assertEqual(len(out['origin_master_action_ledger']['actions']), 1)
        self.assertIn('dynamic_norm_claims', out['dynamic_source_norm_right_derivation'])
        self.assertTrue(out['strategy_six_questions']['additional_claimant_programs'])

if __name__=='__main__':unittest.main()


# Historical terminal-delivery negative-control regression (original file
# restored as integration into this existing test module to respect 100-file cap).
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


def terminal_fixture():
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
        c,o,f=terminal_fixture();r=self.assess(c,o,f)
        self.assertEqual(r['transmission_status'],'CANDIDATE_CHAIN_COMPLETE')
        self.assertTrue(r['candidate_chain_complete']);self.assertFalse(r['delivery_ready'])
        self.assertEqual(len(r['records']),3)
        self.assertEqual({t['track'] for t in r['records']},set(eng.TRACK_CONTRACT))
        self.assertTrue(all(t['claimant_request'] and t['evidence_action'] for t in r['records']))
    def test_drop_civil_at_terminal_blocks(self):
        c,o,f=terminal_fixture();del o['core']['chronological_rows'][0]['tracks']['civil']
        r=self.assess(c,o,f);self.assertEqual(r['transmission_status'],'BLOCKED')
        self.assertTrue(any('UNIT_CIVIL' in x for x in r['blocking_errors']))
    def test_drop_organizational_at_terminal_blocks(self):
        c,o,f=terminal_fixture();row=o['core']['chronological_rows'][0]
        for k in ('organizational','public_supervision','party_discipline'):row['tracks'].pop(k)
        r=self.assess(c,o,f);self.assertFalse(r['delivery_ready'])
    def test_fake_path_labels_without_engine_blocks(self):
        c,o,f=terminal_fixture();o['core']={}
        r=self.assess(c,o,f);self.assertEqual(r['transmission_status'],'BLOCKED')
    def test_lost_fact_graph_edge_blocks(self):
        c,o,f=terminal_fixture();o['research']['fact_time_graph']['edges'].pop(1)
        r=self.assess(c,o,f);self.assertTrue(any('TRACK_BROKEN' in x for x in r['blocking_errors']))
    def test_bogus_actor_or_source_binding_blocks(self):
        c,o,f=terminal_fixture();o['core']['chronological_rows'][0]['actor']='other'
        r=self.assess(c,o,f);self.assertTrue(any('BROKEN_EVENT_PROVENANCE' in x for x in r['blocking_errors']))
    def test_missing_evidence_pending_not_fictitious_proof(self):
        c,o,f=terminal_fixture();c['documents']=[]
        r=self.assess(c,o,f);self.assertTrue(all(x['transmission_state']=='PENDING_SOURCE' for x in r['records']))
        self.assertFalse(r['legally_verified'])
        self.assertFalse(r['actually_filed'])
    def test_zero_events_cannot_claim_complete(self):
        c,o,f=terminal_fixture();c['events']=[];o['core']['chronological_rows']=[]
        o['research']['fact_time_graph']={'nodes':[],'edges':[],'responsibility_domains':list(eng.DOMAIN_NODE.values())}
        r=self.assess(c,o,f);self.assertEqual(r['transmission_status'],'BLOCKED')
    def test_empty_specific_action_blocks(self):
        c,o,f=terminal_fixture();o['core']['chronological_rows'][0]['proposed_action']=''
        r=self.assess(c,o,f);self.assertFalse(r['delivery_ready'])
    def test_first_claimant_remedy_is_preserved(self):
        c,o,f=terminal_fixture();r=self.assess(c,o,f)
        self.assertEqual(r['procedural_remedies_first'][0]['claimant_request'],'申请再审')
    def test_missing_claimant_remedy_blocks(self):
        c,o,f=terminal_fixture();f['claimant_relief_first']['positive_routes_first']=[{'claimant_request':'','document_to_file':'申请书'}]
        r=self.assess(c,o,f);self.assertFalse(r['delivery_ready'])
    def test_false_success_injected_rejected(self):
        c,o,f=terminal_fixture();r=self.assess(c,o,f);r['blocking_errors']=['DROPPED'];r['candidate_chain_complete']=True
        self.assertIn('FALSE_PASS_WITH_BLOCKING_ERRORS',eng.validate_delivery_contract(r))
    def test_no_unverified_filing_can_be_marked_as_completed(self):
        c,o,f=terminal_fixture();r=self.assess(c,o,f);r['records'][0]['filing_status']='FILED'
        self.assertTrue(eng.validate_delivery_contract(r))
        with self.assertRaises(jsonschema.ValidationError):jsonschema.validate(r,SCHEMA)
    def test_internal_and_source_law_remain_distinct(self):
        c,o,f=terminal_fixture();r=self.assess(c,o,f)
        self.assertEqual(r['records'][0]['legal_conclusion'],'NOT_ADJUDICATED')
        self.assertEqual(r['maintenance_language'],'Python+English machine states+JSON Schema+Chinese source law')
        self.assertFalse(r['delivery_ready']);self.assertTrue(r['candidate_chain_complete'])



class TestSingleEntrypoint(unittest.TestCase):
    def test_wrapper_preserves_original_engine_once_and_exposes_final_contract(self):
        import tempfile
        from shutil import copy2
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            copy2(ROOT/'scripts/court_foundation_engine.py',folder/'court_foundation_engine.py')
            c,o,f=terminal_fixture()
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
        c,o,f=terminal_fixture()
        new=deepcopy(c['events'][0]);new['id']='e2';new['time']='2023-12-31'
        c['events']=[c['events'][0],new]
        row=deepcopy(o['core']['chronological_rows'][0]);row['event_id']='e2';row['time']=new['time']
        o['core']['chronological_rows'].append(row)
        node=deepcopy(o['research']['fact_time_graph']['nodes'][0]);node['id']='event:e2';node['event_id']='e2'
        o['research']['fact_time_graph']['nodes'].append(node)
        for d in eng.DOMAIN_NODE.values():o['research']['fact_time_graph']['edges'].append({'kind':'opens_review','from':'event:e2','to':'domain:'+d})
        r=eng.build_terminal_delivery_contract(c,o,f,c['claim'])
        self.assertEqual(r['event_ids_in_order'],['e2','e1'])


# Actual current full-provider PDF-order chain (not a mock engine).
class CurrentParityGateRestoration(unittest.TestCase):
    def test_release_gate_requires_official_remote_source_fingerprints(self):
        from release_sync_gate import verify
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'t.py').write_bytes(b'print(1)')
            remote={'files':{'t.py':8},'version':'1.13.19','release_id':'observed'}
            errors=verify(root,remote)['errors']
            self.assertTrue(any('REMOTE_SHA256_REQUIRED' in e for e in errors))

    def test_release_gate_treats_same_byte_size_change_as_corruption(self):
        from release_sync_gate import verify
        from hashlib import sha256
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'a.py').write_bytes(b'SIX123')
            remote={'files':{'a.py':6},'sha256':{'a.py':sha256(b'OLD000').hexdigest()},'version':'1.13.19','release_id':'observed'}
            errors=verify(root,remote)['errors']
            self.assertTrue(any('DRIFTED_FILE_SHA256' in e for e in errors))



# Official SPC guiding cases 68, 166, 167 and 171 are test *scenarios*, not
# independent bank, contract, hearing or service originals. Historical article
# and modern article are separate; conclusions are provisional proposals.
GUIDING_CASE_SCENARIOS = {
    166: {
        'url':'https://www.court.gov.cn/shenpan/xiangqing/331171.html',
        'title':'最高人民法院指导案例166号｜合同纠纷',
        'goal':'原合同债务未清偿、和解违约金、解除保全之后的执行权',
        'records':[
          ('2016-03','FILE_CLAIM','债权人起诉请求支付货款'),
          ('2016-08','JUDGMENT','法院一审判决支付5284648.68元及利息'),
          (None,'CONTRACT_FORMATION','双方于上诉期间和解约定还款及80万元违约金，确切签订日官方摘要未载'),
          ('2016-10-14','CONTRACT_PERFORMANCE','债务人按时支付首期300万元'),
          (None,'SUBMIT_PLEADING','债权人依和解申请解除财产保全，实际解除日待核'),
          ('2016-12-31','CONTRACT_NONPERFORMANCE','债务人未依约支付剩余2772857.4元'),
          ('2017-01','APPLY_ENFORCEMENT','债权人依据原判申请执行未清偿债权'),
          ('2017-06','FILE_CLAIM','债权人另案诉请和解违约金80万元')],
        'expected':'PARTIAL_PAYMENT_RETAINS_ORIGINAL_DEBT_AND_INDEPENDENT_SETTLEMENT_BREACH',
        'negative_word':'和解','months':['2016-03','2017-01']},
    167: {
        'url':'https://www.court.gov.cn/shenpan/xiangqing/331181.html',
        'title':'最高人民法院指导案例167号｜买卖合同纠纷',
        'goal':'代位权执行终本后未实际清偿债权的另诉及利息',
        'records':[
          ('2012-01-20','CONTRACT_FORMATION','债权人与供货方采购合同订立'),
          ('2014-11-25','FILE_CLAIM','债权人对次债务人发起代位权诉讼'),
          ('2016-09-28','APPLY_ENFORCEMENT','债权人依据代位权判决申请执行'),
          ('2017-03-25','PROCEDURAL_DECISION','执行法院终结本次执行，因无财产未实际清偿'),
          (None,'FILE_CLAIM','债权人再向原债务人诉请返还剩余货款和利息，具体起诉日未知'),
          ('2018-08-13','JUDGMENT','山东高院作出一审判决'),
          ('2019-06-20','JUDGMENT','最高法二审判决原债务人返还153468000元及利息')],
        'expected':'SUBROGATION_EXECUTION_TERMINATION_NOT_PAYMENT_OR_DEBT_EXTINCTION',
        'negative_word':'终结本次执行','months':[]},
    171: {
        'url':'https://www.court.gov.cn/fabu/xiangqing/331221.html',
        'title':'最高人民法院指导案例171号｜建设工程施工合同纠纷',
        'goal':'执行时有效行使工程价款优先受偿权，排除仅以起诉日认定超期',
        'records':[
          ('2012-09-17','CONTRACT_FORMATION','发包人与承包人订立建设工程合同'),
          ('2014-11-24','PROCEDURAL_DECISION','法院通知将依据其他债权人申请拍卖在建工程'),
          ('2014-12-01','SUBMIT_PLEADING','承包人向执行法院递交联系函，主张工程价款优先受偿权'),
          ('2015-08-04','SUBMIT_PLEADING','承包人再次向发包人发函主张优先受偿权'),
          ('2018-01-31','FILE_CLAIM','承包人起诉请求确认工程欠款及优先受偿权')],
        'expected':'EARLIER_ENFORCEMENT_PRIORITY_NOTICE_PRESERVES_RIGHT_AT_TIME',
        'negative_word':'优先受偿权','months':[]},
    68: {
        'url':'https://www.court.gov.cn/shenpan/xiangqing/27841.html',
        'title':'最高人民法院指导案例68号｜企业借贷纠纷',
        'goal':'核原始银行流水、关联关系和双方承认借款背后的异常，审查虚假诉讼',
        'records':[
          (None,'CONTRACT_FORMATION','2007年7月至2009年3月双方陆续签订9份借款合同8650万元，单次签订日不详'),
          (None,'CONTRACT_PERFORMANCE','被告在2007至2009年间收款后当日或数日内转出7050万余元，其中6400万余元流向关联公司，各笔日期不详'),
          (None,'FILE_CLAIM','原告起诉请求返还借款及利息，起诉具体日期未见于官方摘要'),
          (None,'PROCEDURAL_OBJECTION_FILED','案外人主张双方虚构债务并侵害权益，提出日期待核'),
          ('2010-06-22','EVIDENCE_APPLICATION','原告依官方案情于该日申请保全被告5850万元财产')],
        'expected':'ABNORMAL_FUNDS_AND_RELATED_ACTORS_TRIGGER_ORIGINAL_EVIDENCE_INQUIRY',
        'negative_word':'转出','months':[]},
}


def _published_case_scenario(case_number):
    x=GUIDING_CASE_SCENARIOS[case_number]
    actors={'claimant':{'role':'原告或依法主张权利的主体'},
            'counterparty':{'role':'相对人或被告'},
            'court':{'role':'审判员'}}
    events=[]
    for idx,(when,code,narrative) in enumerate(x['records']):
        who = ('court' if code in ('JUDGMENT','PROCEDURAL_DECISION') else
               'counterparty' if code in ('CONTRACT_NONPERFORMANCE',) else 'claimant')
        events.append({'record_id':'published-act-'+str(idx+1),
             'actor_id':who,'event_type':code,'occurred_at':when,
             'description':narrative,'original_human_context':narrative,
             'source_root':x['url'],'source_ref':x['url'],
             'original_verified':False,
             'evidence_provenance':'SPC_PUBLISHED_SUMMARY_NOT_UNDERLYING_ORIGINAL'})
    return {'claim':x['goal'],'claimant_actor_id':'claimant',
        'case_type':'民事','actors':actors,
        'case_family':{'project_id':'SPC_GUIDING_'+str(case_number),
        'origin_verified':False,'cases':[{'case_id':'SPC_GUIDING_'+str(case_number),
        'case_type':'民事','actors':actors,'participant_actions':events}]},
        'guide_source':{'guiding_case_number':case_number,'official_url':x['url'],
            'source_kind':'PUBLISHED_GUIDING_CASE_NOT_CONTRACT_OR_BANK_ORIGINAL'}}


class GuidingCaseSourceDrivenRegression(unittest.TestCase):
    def _run(self,number):
        from live_engine import run_unified_case
        return run_unified_case(_published_case_scenario(number))

    def test_01_all_four_official_cases_generate_fact_matched_relief(self):
        for num,item in GUIDING_CASE_SCENARIOS.items():
            with self.subTest(case=num):
                x=self._run(num)
                found=x['fact_conditioned_right_relief']['matched_requests']
                exact='FACT_DERIVED:'+item['expected']
                self.assertIn(exact,{r['request_id'] for r in found})
                row=next(r for r in found if r['request_id']==exact)
                self.assertGreaterEqual(len(row['original_action_ids']),2)
                self.assertEqual(row['source_root_ids'],[item['url']])
                self.assertEqual(row['source_independence_status'],
                    'SINGLE_PUBLISHED_SOURCE_NOT_INDEPENDENT_CORROBORATION')
                master_order=[a['action_id'] for a in x['origin_master_action_ledger']['actions']]
                self.assertEqual(row['original_action_ids'],
                    sorted(row['original_action_ids'],key=master_order.index))
                self.assertTrue(row['guilt_and_judgment_not_automatically_inferred'])
                self.assertFalse(row['authority_and_legal_basis_verified'])
                self.assertEqual(len(row['five_stage_existing_path_trace']),5)
                self.assertTrue(set(row['requested_liability_path_ids']))
                self.assertIn(exact,{p['request_id'] for p in
                    x['strategy_six_questions']['additional_claimant_programs']})
                self.assertEqual(x['pdf_structural_derivation']['completed_stage_count'],1)
                self.assertFalse(x['pdf_structural_public_gate']['final_strategic_conclusion_authorized'])

    def test_02_official_corpus_is_one_derivative_source_not_independent_originals(self):
        for n in GUIDING_CASE_SCENARIOS:
            with self.subTest(case=n):
                x=self._run(n)
                self.assertEqual({a['source_root'] for a in
                    x['origin_master_action_ledger']['actions']},
                    {GUIDING_CASE_SCENARIOS[n]['url']})
                self.assertFalse(x['pdf_structural_derivation']['fully_eligible_for_final_strategic_conclusion'])

    def test_03_a_missing_decisive_human_act_eliminates_law_candidate(self):
        from live_engine import run_unified_case
        for n,item in GUIDING_CASE_SCENARIOS.items():
            with self.subTest(case=n):
                case=_published_case_scenario(n)
                for a in case['case_family']['cases'][0]['participant_actions']:
                    a['description']=a['description'].replace(item['negative_word'],'其他中性事实')
                    a['original_human_context']=a['description']
                result=run_unified_case(case)
                ids={r['request_id'] for r in
                     result['fact_conditioned_right_relief']['matched_requests']}
                self.assertNotIn('FACT_DERIVED:'+item['expected'],ids)

    def test_04_month_year_is_not_silently_upgraded_to_an_invented_day(self):
        for n,item in GUIDING_CASE_SCENARIOS.items():
            if not item['months']:continue
            with self.subTest(case=n):
                x=self._run(n)
                actual={a.get('occurred_at') for a in x['origin_master_action_ledger']['actions']}
                self.assertTrue(set(item['months'])<=actual)
                self.assertFalse(any(t+'-01' in actual for t in item['months']))

    def test_05_three_domain_routes_are_open_even_for_alleged_civil_misconduct(self):
        x=self._run(68)
        for row in x['origin_master_action_ledger']['actions']:
            self.assertEqual(set(row['responsibility_exact_path_ids_by_domain']),
                             {'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'})
            self.assertEqual(set(row['source_right_or_power_ids']) & set(x['origin_master_action_ledger'].get('all_right_ids') or []),
                             set(row['source_right_or_power_ids']))
        self.assertTrue(all(p['actual_execution']=='NOT_FILED' for p in
            x['fact_conditioned_right_relief']['matched_requests']))

    def test_07_military_review_remains_but_has_no_unjustified_filing_candidate(self):
        case=_published_case_scenario(167)
        x=self._run(167)
        full=x['zero_origin_legal_and_six_route_conduction']['six_route_programs']
        self.assertEqual(len(full),len(x['origin_master_action_ledger']['actions'])*6)
        military=[p for p in full if p['program_code'].startswith('MILITARY')]
        self.assertTrue(military)
        self.assertTrue(all(p['trigger_status']==
            'NO_EXACT_MILITARY_ACTOR_WRONGDOING_OR_JURISDICTION_REVIEW_RETAINED' for p in military))
        self.assertFalse(any(p.get('program_code','').startswith('MILITARY') for p in
            x['strategy_six_questions']['additional_claimant_programs']))
        self.assertTrue(all(set(a['responsibility_exact_path_ids_by_domain'])==
            {'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'} for a in
            x['origin_master_action_ledger']['actions']))

    def test_08_invalid_partial_calendar_values_fail_without_fabricating_dates(self):
        from live_engine import run_unified_case
        for invalid in ('2016-13','2016-02-30','0000-01','2016-1'):
            with self.subTest(date=invalid):
                case=_published_case_scenario(166)
                case['case_family']['cases'][0]['participant_actions'][0]['occurred_at']=invalid
                with self.assertRaises((ValueError,AssertionError)):
                    run_unified_case(case)

    def test_06_versioned_article_candidates_not_historical_law_retroactivity(self):
        for n,item in GUIDING_CASE_SCENARIOS.items():
            with self.subTest(case=n):
                row=next(p for p in self._run(n)['fact_conditioned_right_relief']['matched_requests']
                         if p['request_id']=='FACT_DERIVED:'+item['expected'])
                self.assertTrue(row['law_at_event_candidate'])
                self.assertTrue(row['successor_law_candidate'])
                self.assertTrue(row['effective_version_and_original_articles_must_be_verified'])
                self.assertTrue(row['not_a_legal_finding'])

