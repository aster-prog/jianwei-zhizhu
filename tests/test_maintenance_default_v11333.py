"""Standing maintenance invariants over actual released-source entry and one canonical graph."""
from pathlib import Path
import importlib.util
import json
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import responsibility_contract as contract
import release_sync_gate
import foreign_litigation
import choice_chain_core as core
from copy import deepcopy


class MaintenanceDefaultV11333(unittest.TestCase):
    def test_execution_and_rule_language(self):
        rules=json.loads((ROOT/'rules/core_rules.json').read_text(encoding='utf-8'))
        self.assertEqual(rules['maintenance_stack'],[
            'Python','English structured rules','JSON Schema 2020-12','verbatim Chinese legal sources'])
        self.assertEqual(rules['maintenance_runtime_requirements']['entry'],'scripts/live_engine.py')
        self.assertTrue((ROOT/'scripts/foreign_litigation.py').exists())

    def test_all_three_domains_are_still_present(self):
        rules=json.loads((ROOT/'rules/core_rules.json').read_text(encoding='utf-8'))
        self.assertEqual(set(rules['domains']),{'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'})
        self.assertEqual(rules['stages'],['intake','fact_network','liability','strategy','final_output'])
        paths=contract._routes({'responsibility_candidates':{'UNIT_CIVIL':['professional_service_tort']}},rules)
        self.assertIn('professional_service_tort',paths['UNIT_CIVIL'])
        self.assertIn('individual_offense_elements',paths['PERSONAL_CRIMINAL'])
        self.assertIn('internal_governance',paths['ORGANIZATIONAL'])

    def test_only_known_prc_nationality_stays_domestic(self):
        out=contract._foreign({'nationalities':['中国'],'actors':[{'name':'甲','nationality':'中华人民共和国'}]})
        self.assertFalse(out['activated'])
        self.assertEqual(out['module'],'not_loaded')

    def test_multinational_uses_real_foreign_adapter(self):
        out=contract._foreign({'nationalities':['中国','日本'], 'forum':'深圳市人民法院'})
        self.assertTrue(out['activated'])
        self.assertIn('multiple_citizenships',out['triggers'])
        self.assertNotEqual(out['module'],'not_loaded')

    def test_hongkong_contact_loads_without_fabricating_new_nationality(self):
        out=contract._foreign({'nationalities':['中国'],'forum':'深圳市人民法院',
                               'parties':[{'id':'p','name':'甲','nationality':'中国','residence':'香港'}]})
        self.assertTrue(out['activated'])
        self.assertIn('party_hk_mo_tw_link',out['triggers'])
        self.assertNotIn('multiple_citizenships',out['triggers'])

    def test_no_legal_termination_without_original_verified_basis(self):
        rules=json.loads((ROOT/'rules/core_rules.json').read_text(encoding='utf-8'))
        route={'path_id':'a','event_id':'e'}
        with self.assertRaises(ValueError):
            contract._terminal({'state':'RESOLVED','verified_result':'ok',
                                'source_ref':'s','result_verified':False},route,rules,{'s'})
        with self.assertRaises(ValueError):
            contract._terminal({'state':'CLOSED_LEGAL','legal_reason':'none',
                                'source_ref':'s','authority_verified':False},route,rules,{'s'})

    def test_release_source_wiring(self):
        wiring=release_sync_gate.assert_entry_wiring(ROOT)
        self.assertTrue(wiring)
        required=('scripts/live_engine.py','scripts/choice_chain_core.py',
             'scripts/continuity_conductor.py','scripts/authority_universe.py',
             'scripts/responsibility_contract.py','plugin.json','.codex-plugin/plugin.json',
             'schemas/decision_contract.schema.json',
             'tests/test_public_authority_source_to_terminal_v11347.py')
        self.assertTrue(all((ROOT/p).is_file() for p in required))
        self.assertTrue(release_sync_gate.snapshot(ROOT)['file_count'] >= len(required))

    def test_weight_only_candidate_priority(self):
        law=json.loads((ROOT/'rules/choice_chain_law.json').read_text(encoding='utf-8'))
        obj=law['fact_conditioned_relief_rules']['parasitic_weight_contract']
        w=obj['scoring_weights']
        self.assertGreater(w['typed_behavior_conjunct'],w['distinct_original_act'])
        self.assertGreater(w['exact_actor_role_conjunct'],w['distinct_original_act'])
        self.assertTrue(obj['never_skip_pending_liability'])
        self.assertIn('five_stage_route_ids',obj['cannot_change'])

    def test_json_schema_route_stages_cannot_silently_disappear(self):
        from jsonschema import Draft202012Validator
        schema=json.loads((ROOT/'schemas/decision_contract.schema.json').read_text(encoding='utf-8'))
        Draft202012Validator.check_schema(schema)
        trace=schema['$defs']['route']['properties']['trace']
        self.assertEqual(set(trace['required']),set(('intake','fact_network','liability','strategy','final_output')))
        self.assertIn('included',trace['properties']['final_output']['required'])

    def _synthetic_inquiry_output(self):
        """Synthetic-only, independent of actual litigants, files or docket numbers."""
        domains=('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL')
        stages=('intake','fact_network','liability','strategy','final_output')
        rows=[
            {'action_id':'SYN:A1','case_id':'SYN','actor_ids':['PERSON_X'],
             'occurred_at':'2026-01-10','original_human_context':'已收悉正式通知，记录已存档',
             'choice_made':'RECEIVE','evidence_refs':['ORIGINAL:1'], 'source_root':'ORIGINAL:1',
             'claimed_verified_original':True},
            {'action_id':'SYN:A2','case_id':'SYN','actor_ids':['PERSON_X'],
             'occurred_at':'2026-02-08','original_human_context':'随后否认曾收悉，改称另有授权',
             'choice_made':'CHANGE','evidence_refs':['ORIGINAL:2'], 'source_root':'ORIGINAL:2',
             'claimed_verified_original':False},
            {'action_id':'SYN:B1','case_id':'SYN','actor_ids':['PERSON_Y'],
             'occurred_at':'2026-01-01','original_human_context':'正常提交申请',
             'choice_made':'SUBMIT','evidence_refs':['ORIGINAL:3'], 'source_root':'ORIGINAL:3',
             'claimed_verified_original':False},
        ]
        routes=[];pipeline={s:{} for s in stages}
        for a in rows:
            a['responsibility_exact_path_ids_by_domain']={}
            for d in domains:
                pid=a['action_id']+':'+d
                a['responsibility_exact_path_ids_by_domain'][d]=[pid]
                route={'path_id':pid,'event_id':a['action_id'],'domain':d,
                       'trace':{s:{'state':'OPEN'} for s in stages}}
                routes.append(route)
                for s in stages:pipeline[s][pid]='OPEN'
        return {'origin_master_action_ledger':{'actions':rows},
                'responsibility_ledger':routes,'responsibility_pipeline':pipeline}

    def test_objective_intent_no_confession_gate_and_positive_first(self):
        result=self._synthetic_inquiry_output()
        before=deepcopy(result['origin_master_action_ledger'])
        inquiry=core._objective_knowledge_conduction(result)
        self.assertEqual(before,result['origin_master_action_ledger'])
        self.assertTrue(inquiry['admission_or_self_incrimination_not_prerequisite'])
        self.assertEqual(len(inquiry['records']),3)
        x={x['action_id']:x for x in inquiry['records']}
        self.assertIn('SYN:A1',x['SYN:A2']['same_identified_actor_prior_action_ids'])
        self.assertNotIn('SYN:B1',x['SYN:A2']['same_identified_actor_prior_action_ids'])
        self.assertEqual(x['SYN:A2']['criminal_finding'],'NOT_ADJUDICATED')
        self.assertFalse(x['SYN:A2']['mens_rea_admission_required'])
        self.assertIn('RECORDED_CHANGE_OR_CONTRADICTION_TO_COMPARE',x['SYN:A2']['recorded_indicators'])
        self.assertTrue(x['SYN:A2']['claimant_positive_proposition'])
        self.assertTrue(x['SYN:A2']['opposing_explanations_test_after_positive_proposition'])

    def test_objective_intent_all_three_domains_all_five_stages(self):
        result=self._synthetic_inquiry_output()
        inquiry=core._objective_knowledge_conduction(result)
        self.assertEqual({d for x in result['responsibility_ledger'] for d in [x['domain']]},
                         {'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'})
        for x in result['responsibility_ledger']:
            self.assertTrue(x['objective_knowledge_inquiry_id'])
            self.assertTrue(all(x['trace'][stage]['objective_knowledge_inquiry_id'] == x['objective_knowledge_inquiry_id']
                                for stage in ('intake','fact_network','liability','strategy','final_output')))
        self.assertEqual(len(inquiry['records']),3)

    def test_objective_intent_no_other_person_borrowed_or_bare_asserted_guilt(self):
        result=self._synthetic_inquiry_output()
        inquiry=core._objective_knowledge_conduction(result)
        by={r['action_id']:r for r in inquiry['records']}
        self.assertEqual(by['SYN:B1']['same_identified_actor_prior_action_ids'],[])
        self.assertEqual(by['SYN:A1']['same_identified_actor_prior_action_ids'],[])
        self.assertTrue(all(r['criminal_finding']=='NOT_ADJUDICATED' for r in inquiry['records']))
        self.assertTrue(all(not r['mens_rea_admission_required'] for r in inquiry['records']))

    def test_objective_inference_rejects_foreign_person_route(self):
        result=self._synthetic_inquiry_output()
        result['origin_master_action_ledger']['actions'][0]['responsibility_exact_path_ids_by_domain']['PERSONAL_CRIMINAL']=[
            'SYN:B1:PERSONAL_CRIMINAL']
        with self.assertRaisesRegex(AssertionError,'unrelated liability path'):
            core._objective_knowledge_conduction(result)

    def test_public_entry_negative_first_tamper_and_five_stage_gate(self):
        import live_engine
        case={'claim':'调查甲的已获通知与后续否认之间的客观行为及三责候选',
          'actors':{'PERSON_X':{'role':'职员'}},
          'events':[{'id':'SYN:01','actor_id':'PERSON_X','time':'2026-01-01',
               'description':'已收悉原始通知','source_root':'SYN:ROOT1','evidence_refs':['SYN:D1']},
                    {'id':'SYN:02','actor_id':'PERSON_X','time':'2026-01-20',
               'description':'改称未知悉并另行选择程序','source_root':'SYN:ROOT2','evidence_refs':['SYN:D2']}]}
        out=live_engine.run_unified_case(case)
        objective=out['objective_knowledge_and_intent_conduction']
        self.assertEqual(len(objective['records']),2)
        self.assertTrue(objective['terminal_prose_guard']['forbid_preemptive_lawyer_court_or_unit_exoneration'])
        self.assertTrue(any(r['same_identified_actor_prior_action_ids'] for r in objective['records']))
        core_result=core.run_unified_case(case)
        bad=deepcopy(core_result)
        bad['strategy_six_questions']['objective_knowledge_and_intent_conduction']['records'].pop()
        with self.assertRaisesRegex(AssertionError,'objective mens rea'):
            core.validate(bad)
        bad=deepcopy(core_result)
        bad['responsibility_ledger'][0]['trace']['final_output'].pop('objective_knowledge_inquiry_id')
        with self.assertRaisesRegex(AssertionError,'before final stage|hypothesis/path vanished'):
            core.validate(bad)

    def test_objective_inference_legal_rule_is_original_and_not_overstated(self):
        result=self._synthetic_inquiry_output()
        inquiry=core._objective_knowledge_conduction(result)
        rule=inquiry['adjudication_only_reference']['article']+'：'+inquiry['adjudication_only_reference']['verbatim_chinese']
        self.assertIn('第五十五条',rule)
        self.assertIn('排除合理怀疑',str(inquiry['adjudication_only_reference']['criminal_proof_requirements']))
        self.assertTrue(all(r['original_proof_status']!='PROVED_CRIMINAL_INTENT' for r in inquiry['records']))


    def test_suspicion_hypothesis_exact_every_path_not_prose_only(self):
        r=self._synthetic_inquiry_output()
        out=core._objective_knowledge_conduction(r)
        self.assertEqual(len(out['records']),3)
        for row in out['records']:
            self.assertEqual(set(row['hypotheses_by_domain']), {'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'})
            for d,hypotheses in row['hypotheses_by_domain'].items():
                self.assertEqual(len(hypotheses),len(row['exact_liability_path_ids_by_domain'][d]))
                for h in hypotheses:
                    self.assertTrue(h['positive_case_first'])
                    self.assertTrue(h['must_try_to_falsify'])
                    self.assertEqual(h['source_action_id'],row['action_id'])
                    self.assertEqual(h['investigative_working_assumption'],'IF_SUSPECTED_CONDUCT_TRUE_THEN_TRACE_EVIDENCE')
                    self.assertTrue(h['discriminating_originals_to_obtain'])
                    self.assertTrue(h['counterproof_tests_after_positive_construction'])
                    self.assertTrue(h['claimant_action'])
                    self.assertEqual(h['five_stage_existing_path_id'],{st:h['existing_path_id'] for st in ('intake','fact_network','liability','strategy','final_output')})
        self.assertEqual(len([h for row in out['records'] for hs in row['hypotheses_by_domain'].values() for h in hs]),len(r['responsibility_ledger']))

    def test_prior_notice_then_denial_detected_without_confession(self):
        r=self._synthetic_inquiry_output()
        r['origin_master_action_ledger']['actions'][1]['original_human_context']='否认收到先前通知并改称未参与'
        out=core._objective_knowledge_conduction(r)
        a={x['action_id']:x for x in out['records']}
        self.assertIn('SYN:A1',a['SYN:A2']['prior_notice_action_ids'])
        self.assertIn('PRIOR_RECORDED_NOTICE_LATER_DENIAL_CROSS_SOURCE_TEST',a['SYN:A2']['recorded_indicators'])
        self.assertFalse(a['SYN:A2']['mens_rea_admission_required'])
        self.assertNotIn('SYN:B1',a['SYN:A2']['prior_notice_action_ids'])
        self.assertEqual(a['SYN:A2']['criminal_finding'],'NOT_ADJUDICATED')

    def test_empty_cues_still_open_criminal_civil_organizational_investigation(self):
        r=self._synthetic_inquiry_output()
        r['origin_master_action_ledger']['actions'][2]['choice_made']='CHOICE_NOT_DOCUMENTED'
        r['origin_master_action_ledger']['actions'][2]['original_human_context']=''
        out=core._objective_knowledge_conduction(r)
        row=next(x for x in out['records'] if x['action_id']=='SYN:B1')
        self.assertEqual(row['inference_status'],'OPEN_ORIGINAL_EVIDENCE_DISCOVERY')
        self.assertEqual(sum(len(h) for h in row['hypotheses_by_domain'].values()),3)
        self.assertTrue(all(x['route_status']=='OPEN_INVESTIGATION_NOT_ADJUDICATED' for hs in row['hypotheses_by_domain'].values() for x in hs))

    def test_public_runtime_rejects_dropped_hypothesis_or_terminal_stage(self):
        import live_engine
        c={'claim':'检验不明事实条件下所有行为责任调查路径',
           'actors':{'X':{'role':'工作人员'}},
           'events':[{'id':'SYN:Q1','actor_id':'X','time':'2025-03-01',
                      'description':'工作人员接收文件','source_root':'SYN:ONLY','evidence_refs':['SYN:E1']}]} 
        good=core.run_unified_case(c)
        matrix=good['objective_knowledge_and_intent_conduction']['records'][0]['hypotheses_by_domain']
        self.assertEqual(set(matrix),{'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'})
        bad=deepcopy(good)
        del bad['objective_knowledge_and_intent_conduction']['records'][0]['hypotheses_by_domain']['UNIT_CIVIL']
        bad['strategy_six_questions']['objective_knowledge_and_intent_conduction']=deepcopy(bad['objective_knowledge_and_intent_conduction'])
        with self.assertRaisesRegex(AssertionError,'hypothesis-first investigation'):
            core.validate(bad)
        bad=deepcopy(good)
        pid=next(x['existing_path_id'] for x in matrix['PERSONAL_CRIMINAL'])
        route=next(x for x in bad['responsibility_ledger'] if x['path_id']==pid)
        del route['trace']['final_output']['investigative_hypothesis_id']
        with self.assertRaisesRegex(AssertionError,'hypothesis/path vanished'):
            core.validate(bad)

    def test_schema_rejects_bare_slogan_without_hypothesis_proof_plan(self):
        from jsonschema import Draft202012Validator
        schema=json.loads((ROOT/'schemas/litigation_strategy.schema.json').read_text(encoding='utf-8'))
        Draft202012Validator.check_schema(schema)
        prop=schema['properties']['objective_knowledge_and_intent_conduction']
        hypo=schema['$defs']['investigativeHypothesis']
        self.assertIn('hypotheses_by_domain',prop['properties']['records']['items']['required'])
        self.assertIn('discriminating_originals_to_obtain',hypo['required'])
        self.assertIn('affirmative_evidence_tests',hypo['required'])
        self.assertIn('adjudication_only_reference',prop['required'])
        self.assertIn('counterproof_tests_after_positive_construction',hypo['required'])
        valid=self._synthetic_inquiry_output()
        inquiry=core._objective_knowledge_conduction(valid)
        self.assertTrue(inquiry['records'][0]['hypotheses_by_domain']['PERSONAL_CRIMINAL'])

    def test_zero_root_seed_is_source_specific_not_defensive_slogan(self):
        import live_engine
        c={'claim':'虚构异常通知与资金控制事实的逐人调查',
           'actors':{'P':{'role':'负责人'},'Q':{'role':'承办人'}},
           'events':[{'record_id':'SYN:E1','actor_id':'P','occurred_at':'2025-01-02',
               'description':'甲事先签收授权文件，形成审批记录','source_root':'SRC:P1',
               'evidence_refs':['FILE:P1'], 'abnormality':'后续是否隐瞒先前审批'},
             {'record_id':'SYN:E2','actor_id':'P','occurred_at':'2025-02-03',
               'description':'甲随后否认知情并指令转账','source_root':'SRC:P2',
               'evidence_refs':['FILE:P2'], 'rights_effect':'钱款转出'},
             {'record_id':'SYN:E3','actor_id':'Q','occurred_at':'2025-02-04',
               'description':'乙独立收取案卷','source_root':'SRC:Q3',
               'evidence_refs':['FILE:Q3']} ]}
        out=live_engine.run_unified_case(c)
        actions={a['record_id']:a for a in out['origin_master_action_ledger']['actions']}
        inquiries={row['action_id']:row for row in out['objective_knowledge_and_intent_conduction']['records']}
        first=actions['SYN:E1'];second=actions['SYN:E2'];third=actions['SYN:E3']
        self.assertEqual(first['investigation_seed']['reported_abnormality'],'后续是否隐瞒先前审批')
        self.assertEqual(second['investigation_seed']['reported_effect'],'钱款转出')
        self.assertEqual(second['investigation_seed']['original_source_root'],'SRC:P2')
        self.assertEqual(inquiries[second['action_id']]['zero_root_investigation_seed'],second['investigation_seed'])
        self.assertTrue(any('FINANCIAL_CONTROL_OR_BENEFIT' in h['source_anchored_signal_tags']
                for h in inquiries[second['action_id']]['hypotheses_by_domain']['PERSONAL_CRIMINAL']))
        self.assertNotIn(first['action_id'],inquiries[third['action_id']]['same_identified_actor_prior_action_ids'])
        for action in (first,second,third):
            for hs in inquiries[action['action_id']]['hypotheses_by_domain'].values():
                for h in hs:
                    self.assertEqual(h['zero_root_source_record_id'],action['action_id'])
                    self.assertTrue(all(x['action_id']==action['action_id'] for x in h['affirmative_evidence_tests']))
                    self.assertEqual(h['affirmative_evidence_tests'][0]['source_root'],action['source_root'])
                    self.assertTrue(h['decision_proof_threshold_not_invoked_in_investigation'])
        self.assertNotIn('criminal_guilt_not_assumed',first)
        self.assertNotIn('criminal_guilt_not_assumed',out['all_participant_actor_root']['actions'][0])

    def test_trial_proof_standard_is_terminal_only(self):
        out=core._objective_knowledge_conduction(self._synthetic_inquiry_output())
        self.assertEqual(out['adjudication_only_reference']['use_phase'],
                         'COMPETENT_ADJUDICATION_ONLY_NOT_INVESTIGATION_SCREEN')
        for row in out['records']:
            self.assertNotIn('criminal_proof_requirements',row)
            self.assertNotIn('statute_evidence_rule',row)
            self.assertEqual(row['investigation_stage'],'OPEN_EVIDENCE_DISCOVERY_NO_TRIAL_PROOF_FILTER')
            for hypotheses in row['hypotheses_by_domain'].values():
                for h in hypotheses:
                    self.assertTrue(h['affirmative_evidence_tests'])
                    self.assertTrue(h['counterproof_tests_after_positive_construction'])

    def test_reverse_gate_rejects_zero_root_seed_tamper_and_investigation_erasure(self):
        import live_engine
        c={'claim':'虚构原件来源守恒', 'actors':{'P':{'role':'工作人员'}},
           'events':[{'id':'SYN:01','actor_id':'P','time':'2025-04-03',
                      'description':'工作人员收到文件后改称未收到',
                      'source_root':'SOURCE:1','evidence_refs':['DOCUMENT:1']}]}
        good=core.run_unified_case(c)
        bad=deepcopy(good)
        bad['objective_knowledge_and_intent_conduction']['records'][0]['zero_root_investigation_seed']['original_source_root']='FABRICATED'
        bad['strategy_six_questions']['objective_knowledge_and_intent_conduction']=deepcopy(bad['objective_knowledge_and_intent_conduction'])
        with self.assertRaisesRegex(AssertionError,'zero-root investigation source'):
            core.validate(bad)
        bad=deepcopy(good)
        h=bad['objective_knowledge_and_intent_conduction']['records'][0]['hypotheses_by_domain']['PERSONAL_CRIMINAL'][0]
        h['affirmative_evidence_tests']=[]
        bad['strategy_six_questions']['objective_knowledge_and_intent_conduction']=deepcopy(bad['objective_knowledge_and_intent_conduction'])
        with self.assertRaisesRegex(AssertionError,'hypothesis was replaced'):
            core.validate(bad)

    def test_schema_requires_root_and_action_specific_proof(self):
        from jsonschema import Draft202012Validator
        schema=json.loads((ROOT/'schemas/litigation_strategy.schema.json').read_text(encoding='utf8'))
        Draft202012Validator.check_schema(schema)
        hypothesis=schema['$defs']['investigativeHypothesis']
        self.assertIn('zero_root_source_record_id',hypothesis['required'])
        self.assertIn('affirmative_evidence_tests',hypothesis['required'])
        self.assertNotIn('guilt_or_unit_liability_not_prejudged',hypothesis['required'])
        self.assertIn('adjudication_only_reference',
           schema['properties']['objective_knowledge_and_intent_conduction']['required'])

    def test_plugin_feature_is_executable_not_slogan(self):
        m=json.loads((ROOT/'plugin.json').read_text(encoding='utf-8'))
        alt=json.loads((ROOT/'.codex-plugin/plugin.json').read_text(encoding='utf-8'))
        self.assertEqual(m['version'],alt['version'])
        self.assertEqual(m['extensions']['com.openai']['interface'],alt['interface'])
        info=m['extensions']['com.openai']['interface']['capabilities'][0]
        # Public capability text was explicitly frozen in v1.13.50.
        # Runtime capabilities are tested by legal/continuity contract tests,
        # not by forcing internal jargon back into user-facing descriptions.
        frozen=json.loads((ROOT/'rules/public_facing_metadata_frozen.json').read_text(encoding='utf-8'))
        self.assertEqual(m['extensions']['com.openai']['interface'],frozen)
        self.assertIn('诉请攻防为用',info)
        self.assertTrue((ROOT/'scripts/fact_temporal_context.py').is_file())
        self.assertTrue((ROOT/'tests/test_six_non_reset_continuity_v11352.py').is_file())


if __name__=='__main__': unittest.main()
