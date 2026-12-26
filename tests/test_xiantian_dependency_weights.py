"""Source-locked signed dependencies: synthetic public entry and arithmetic contracts."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_xiantian_dynamic_conduction import synthetic, terminal, dynamic, selected_model
from test_dossier_responsibility_review import observation, run, live
import xiantian_conductor as xi
import xiantian_dependency_weights as w
import dossier_responsibility_review as dossier

ROOT=Path(__file__).resolve().parents[1]
UNIT='CONDITIONAL_TASK_WINDOW_COUNT'

def measured(options, **kw):
    return w.measurement('scope','epoch','actor_role','conditional_task_windows',UNIT,
                         len(options),status='EXACT_CONDITIONAL',option_ids=options,**kw)

class TypedArithmetic(unittest.TestCase):
    def test_signed_equal_replacement_and_unknown(self):
        a=measured(['a','b']); b=measured(['b','c'])
        delta=w.compare_measurements(a,b,'S0','S1')
        self.assertEqual(delta['signed_delta'],0)
        self.assertEqual(delta['zero_meaning'],'EQUAL_COUNT_REPLACEMENT_NOT_NO_CHANGE')
        self.assertEqual(delta['gained_option_ids'],['c'])
        self.assertEqual(delta['lost_option_ids'],['a'])
        self.assertEqual(w.compare_measurements(a,a)['zero_meaning'],'MEASURED_EQUAL_IN_THIS_INDICATOR')
        self.assertEqual(w.compare_measurements(a,measured(['a']))['signed_delta'],-1)
        self.assertEqual(w.compare_measurements(a,measured(['a','b','c']))['signed_delta'],1)
        for status in ('UNKNOWN','CONFLICTING_PENDING'):
            x=w.measurement('scope','epoch','actor_role','conditional_task_windows',UNIT,status=status)
            self.assertIsNone(x['value'])
            diff=w.compare_measurements(a,x)
            self.assertIsNone(diff['signed_delta']); self.assertIsNone(diff['delta_interval'])
            self.assertEqual(diff['direction'],'UNKNOWN'); self.assertIsNone(diff['zero_meaning'])
            with self.assertRaises(AssertionError):
                w.measurement('scope','epoch','actor_role','conditional_task_windows',UNIT,0,status=status)

    def test_no_cross_scale_subject_scope_or_epoch_comparison(self):
        a=measured(['a'])
        for key, bad in [('scope_id','different'),('source_epoch_sha256','later'),
                         ('subject_key','other'),('indicator_id','other'),
                         ('unit','BINARY_CONDITION_ASSIGNMENT')]:
            with self.subTest(key=key):
                with self.assertRaisesRegex(AssertionError,'INCOMMENSURABLE'):
                    w.compare_measurements(a,{**a,key:bad})
        bad={**a,'value':2}
        with self.assertRaisesRegex(AssertionError,'CARDINALITY'):
            w.compare_measurements(a,bad)
        # Sourced closed interval arithmetic, not an invented point estimate or probability.
        u='DECLARED_DEPENDENCY_OPERAND'
        x=w.measurement('s','e','a','i',u,status='SOURCE_BOUNDED_INTERVAL',interval=[1,3],sources=['doc-a'])
        y=w.measurement('s','e','a','i',u,status='SOURCE_BOUNDED_INTERVAL',interval=[2,5],sources=['doc-b'])
        delta=w.compare_measurements(x,y)
        self.assertEqual(delta['delta_interval'],[-1,4]);self.assertIsNone(delta['signed_delta'])
        self.assertEqual(delta['direction'],'SIGN_UNRESOLVED')
        with self.assertRaises(AssertionError):
            w.measurement('s','e','a','i',u,status='SOURCE_BOUNDED_INTERVAL',interval=[0,1])

class PublicWeights(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case=synthetic()
        with tempfile.TemporaryDirectory() as tmp:
            inp,out=Path(tmp)/'input.json',Path(tmp)/'terminal.json'
            inp.write_text(json.dumps(cls.case,ensure_ascii=False),encoding='utf-8')
            subprocess.run([sys.executable,str(ROOT/'scripts/live_engine.py'),'--input',str(inp),'--output',str(out),'--full'],
                           cwd=ROOT,env=dict(os.environ,JWZ_OFFICIAL_FETCH_MODE='OFFLINE_EXPLICIT'),check=True,capture_output=True,text=True)
            with out.open(encoding='utf-8') as f:cls.result=json.load(f)
        cls.t=terminal(cls.result);cls.d=dynamic(cls.result);cls.m=selected_model(cls.result)
        cls.c=cls.d['dependency_weight_contract'];cls.g=cls.m['dependency_weight_graph']
        cls.states={s['state_id']:s for s in cls.m['states']}

    def test_all_real_world_weight_unknown_and_original_unmapped_preserved(self):
        self.assertEqual(self.c['policy'],w.POLICY)
        self.assertEqual(self.c['rule_sha256'],w.RULE_SHA256)
        self.assertTrue(self.c['policy']['not_zero_sum'])
        self.assertTrue(self.c['policy']['no_strength_guilt_or_win_probability'])
        self.assertIsNone(self.c['real_world_influence_coefficient_source'])
        original={b['branch_id'] for b in self.t['user_decision_delivery']['branches']}
        self.assertEqual(original,{b['branch_id'] for b in self.d['branch_inventory']})
        unmapped={b['branch_id'] for b in self.d['branch_inventory'] if not b['dynamic_dependency_bindings']}
        # Preserve the old 314 actual no-model classifications BEFORE the
        # precisely scoped new original-action review adapter, rather than
        # treating an intentional repaired connection as a regression.
        evidence_models={m['model_id']:m['definition'] for m in self.d['models'] if m['adapter']=='EVIDENCE_FEEDBACK'}
        legacy_unmapped={b['branch_id'] for b in self.d['branch_inventory'] if not any(x['model_id'] not in evidence_models for x in b['dynamic_dependency_bindings'])}
        self.assertEqual(len(legacy_unmapped),314)
        self.assertEqual(len(unmapped),111)
        self.assertEqual(len(legacy_unmapped-unmapped),203)
        for b in self.d['branch_inventory']:
            if b['branch_id'] not in legacy_unmapped-unmapped:continue
            self.assertTrue(b['dynamic_dependency_bindings'])
            for binding in b['dynamic_dependency_bindings']:
                self.assertIn(binding['model_id'],evidence_models)
                original=binding['exact_original_action_source_scope']
                self.assertEqual(binding['exact_action_ids'],[original['action_id']])
                model=evidence_models[binding['model_id']]
                self.assertEqual(model['scope']['action_id'],original['action_id'])
                self.assertEqual(model['scope']['case_id'],original['case_id'])
                self.assertEqual(model['scope']['source_root'],original['source_root'])
                self.assertTrue(binding['original_action_report_not_proven_fact'])
        unweighted={b['branch_id']:b for b in self.c['unweighted_branch_inventory']}
        repaired=unmapped & {b['branch_id'] for b in self.d['branch_inventory'] if b.get('projected_dependency')}
        self.assertEqual(len(repaired),68)
        self.assertFalse(repaired & unweighted.keys())
        unmapped=unmapped-repaired
        self.assertEqual(len(unmapped),43)
        self.assertEqual(unmapped,set(unweighted))
        for branch in unmapped:
            row=unweighted[branch]
            self.assertIsNone(row['weight']);self.assertIsNone(row['unit']);self.assertIsNone(row['sign'])
            self.assertIn('NOT_ZERO',row['status'])
        self.assertTrue(all(not r['reuse_as_impact'] for r in self.c['legacy_weight_compartments']))
        self.assertTrue(all(r['real_world_numeric_influence_edges']==0 for r in self.c['model_summaries']))
        for m in self.d['models']:
            for e in m['dependency_weight_graph']['edges']:
                self.assertIsNone(e['real_world_impact_magnitude'])
                self.assertEqual(e['declared_operand_coefficient'],1)
                self.assertTrue(e['not_a_subject_strength_or_proof_weight'])
            for s in m['states']:
                rows=s['dependency_weight_indicators']['role_indicator_rows']
                ids=[]
                for row in rows:
                    self.assertIsNone(row['actual_social_or_legal_influence_magnitude'])
                    if row['actor_ref'] is None:
                        self.assertIn(row['allocation'],('ROLE_ONLY_UNATTRIBUTED','JOINT_ONCE_NOT_SPLIT'))
                    ids.extend(row['option_ids'])
                    self.assertEqual(row['measurement']['value'],len(row['option_ids']))
                self.assertEqual(len(ids),len(set(ids)))
                self.assertEqual(set(ids),set(xi._options(s['provider_outputs'])))

    def test_real_feedback_signed_allocations_replace_not_no_change_and_nonzero_sum(self):
        def deltas(edge):
            return {r['target']['procedural_role']:r['signed_weight_measurement']
                    for r in edge['influence_weight_trace']['subject_relation_allocations']}
        replacements=[deltas(e) for e in self.m['transitions'] if e['option_id']=='BOTH_INSPECT']
        self.assertTrue(replacements)
        self.assertTrue(any(x['BOTH_PARTIES']['signed_delta']==0 and
                            x['BOTH_PARTIES']['zero_meaning']=='EQUAL_COUNT_REPLACEMENT_NOT_NO_CHANGE' and
                            x['REQUESTER']['signed_delta']<0 and x['COUNTERPARTY_JOINT']['signed_delta']<0
                            for x in replacements))
        additions=[deltas(e) for e in self.m['transitions'] if e['option_id']=='HANDLER_SUPPLEMENT']
        self.assertTrue(any(x['REQUESTER']['signed_delta']>0 and x['COUNTERPARTY_JOINT']['signed_delta']>0 and
                            x['HANDLER']['signed_delta']<0 and sum(r['signed_delta'] for r in x.values())!=0
                            for x in additions))
        for edge in self.m['transitions']:
            values=deltas(edge)
            for x in values.values():
                self.assertEqual(x['signed_delta'],x['after_value']-x['before_value'])
                self.assertEqual(x['signed_delta'],len(x['gained_option_ids'])-len(x['lost_option_ids']))
            self.assertEqual(edge['decision_owner'],'USER')
            self.assertIsNone(edge['selected_branch_id']);self.assertIsNone(edge['user_judgment'])
            for bit in edge['influence_weight_trace']['action_to_condition_weights']:
                self.assertIn(bit['signed_delta'],(-1,0,1))
                self.assertEqual(bit['signed_delta'],bit['after_assignment']-bit['before_assignment'])
                self.assertIsNone(bit['real_world_impact_magnitude'])

    def test_zero_edges_exact_unique_inputs_and_source_duplicates(self):
        g=self.g; edges={e['edge_id']:e for e in g['edges']}
        self.assertEqual(len(edges),len(g['edges']))
        pending=next(e for e in self.m['transitions'] if e['option_id']=='HANDLER_PENDING')
        trace=pending['influence_weight_trace']
        self.assertEqual(set(x['edge_id'] for x in trace['declared_edge_weights']),set(edges))
        self.assertEqual(trace['measured_zero_dependency_edges_retained'],len(edges))
        self.assertTrue(all(x['effective_dependency_weight']==0 for x in trace['declared_edge_weights']))
        self.assertEqual(pending['from_state_id'],pending['to_state_id'])
        for edge in self.m['transitions']:
            t=edge['influence_weight_trace'];by_target={}
            for row in t['declared_edge_weights']:
                e=edges[row['edge_id']];name=e['target']['id']
                self.assertEqual(row['unit'],e['unit'])
                self.assertEqual(row['effective_dependency_weight'],int(row['before_operand']!=row['after_operand']))
                by_target[name]=by_target.get(name,0)+row['effective_dependency_weight']
            for r in t['provider_dependency_change_counts']:
                self.assertEqual(r['changed_unique_input_edge_count'],by_target.get(r['provider'],0))
        model=copy.deepcopy(self.m['definition']); specs=copy.deepcopy(model['providers'])
        specs['EXISTING_PATH_REVIEW']={'reads':[],'depends_on':list(specs)}
        clean=w.graph(model,specs,self.d['source_lock'])
        # Repeat the identical registered operand and upstream input, and same doc reference.
        name=next(k for k,s in specs.items() if s['reads'])
        specs[name]['reads'].append(specs[name]['reads'][0])
        dep=next(k for k,s in specs.items() if s['depends_on'])
        specs[dep]['depends_on'].append(specs[dep]['depends_on'][0])
        for dim in model['dimensions']:
            if dim.get('source_refs'):dim['source_refs'].append(dim['source_refs'][0])
        dup=w.graph(model,specs,self.d['source_lock'])
        self.assertEqual(dup['duplicate_declarations_coalesced'],clean['duplicate_declarations_coalesced']+2)
        self.assertEqual(dup['edges'],clean['edges'])
        self.assertEqual(dup['provider_source_weight_sha256'],clean['provider_source_weight_sha256'])

    def test_closed_walk_does_not_accumulate_feedback(self):
        summary=next(r for r in self.c['model_summaries'] if r['model_id']==self.m['model_id'])
        cycle=summary['cycle_conservation']
        self.assertTrue(cycle['no_repeat_accumulation'])
        self.assertEqual(cycle['checked_cycle_related_edges'],len(self.m['cycles']))
        example=cycle['closed_walk_example']
        self.assertGreater(len(example['transition_ids']),1)
        edges={e['transition_id']:e for e in self.m['transitions']}
        trail=[edges[i] for i in example['transition_ids']]
        self.assertEqual(trail[0]['from_state_id'],trail[-1]['to_state_id'])
        self.assertTrue(all(a['to_state_id']==b['from_state_id'] for a,b in zip(trail,trail[1:])))
        sums={}
        for e in trail:
            for a in e['influence_weight_trace']['subject_relation_allocations']:
                m=a['signed_weight_measurement'];key=(m['subject_key'],m['indicator_id'],m['unit'])
                sums[key]=sums.get(key,0)+m['signed_delta']
        self.assertTrue(sums);self.assertTrue(all(v==0 for v in sums.values()))
        self.assertTrue(all(r['closed_walk_net_delta']==0 for r in example['known_same_metric_net_deltas']))

    def test_real_source_change_and_full_recompute_identical_weights(self):
        actor_ids={a['actor_id'] for a in self.result['all_participant_actor_root']['participants']}
        fresh=xi._explore(self.m['definition'],dossier.dynamic_calculate,self.d['source_lock'],
                          actor_ids,self.m['related_existing_branch_ids'],self.m['budget'],
                          force_full_provider_recompute=True)
        self.assertEqual(fresh['dependency_weight_graph'],self.g)
        self.assertEqual([s['dependency_weight_indicators'] for s in fresh['states']],
                         [s['dependency_weight_indicators'] for s in self.m['states']])
        self.assertEqual([e['influence_weight_trace'] for e in fresh['transitions']],
                         [e['influence_weight_trace'] for e in self.m['transitions']])
        self.assertGreater(fresh['metrics']['actual_fine_calculation_calls'],self.m['metrics']['actual_fine_calculation_calls'])
        self.assertEqual(fresh['metrics']['cached_provider_reuses'],0)
        after=copy.deepcopy(self.case)
        observation(after,'PRIOR_KNOWLEDGE','2026-12-26','已签收更正回证',actor='clerk_a')
        observation(after,'CORRECTION_REQUEST','2026-12-26','申请更正并要求补齐',actor='party_a')
        with patch.dict(os.environ,{'JWZ_OFFICIAL_FETCH_MODE':'OFFLINE_EXPLICIT'}):
            newer=run(after)
        nm=selected_model(newer);ng=nm['dependency_weight_graph'];nd=dynamic(newer)
        self.assertEqual(nm['model_id'],self.m['model_id'])
        self.assertNotEqual(ng['source_epoch_sha256'],self.g['source_epoch_sha256'])
        self.assertNotEqual(nd['source_lock']['corpus_sha256'],self.d['source_lock']['corpus_sha256'])
        self.assertTrue(set(ng['provider_source_weight_sha256']) & set(self.g['provider_source_weight_sha256']))
        for p in set(ng['provider_source_weight_sha256']) & set(self.g['provider_source_weight_sha256']):
            self.assertNotEqual(ng['provider_source_weight_sha256'][p],self.g['provider_source_weight_sha256'][p])
        old={s['code']:s for s in self.m['states']}
        common=[s for s in nm['states'] if s['code'] in old]
        self.assertTrue(common)
        for s in common:
            t0={r['provider']:r for r in old[s['code']]['provider_trace']}
            for r in s['provider_trace']:
                self.assertNotEqual(r['input_sha256'],t0[r['provider']]['input_sha256'])
                self.assertNotEqual(r['weight_source_sha256'],t0[r['provider']]['weight_source_sha256'])
        self.assertTrue(any(r['execution']=='ACTUAL_CALCULATION' for r in nm['states'][0]['provider_trace']))

    def test_actual_public_gate_rejects_weight_tamper(self):
        live.validate_claimant_terminal_delivery(self.case,self.result,self.t)
        edge=self.g['edges'][0]
        change=self.m['transitions'][0]['influence_weight_trace']['declared_edge_weights'][0]
        items=[(self.c['policy'],'decision_owner','MODEL'),
               (edge['source_binding'],'source_doc_ids',['FORGED']),
               (edge,'unit','UNREGISTERED_UNIT'),
               (change,'effective_dependency_weight',2),
               (change,'effective_dependency_weight',bool(change['effective_dependency_weight'])),
               (change,'effective_dependency_weight',float(change['effective_dependency_weight'])),
               (self.m['states'][0]['provider_trace'][0],'weight_source_sha256','bad'),
               (self.c,'unweighted_branch_inventory',self.c['unweighted_branch_inventory'][1:])]
        for obj,key,bad in items:
            with self.subTest(key=key):
                old=obj[key];obj[key]=bad
                try:
                    with self.assertRaises(AssertionError):
                        live.validate_claimant_terminal_delivery(self.case,self.result,self.t)
                finally:obj[key]=old

if __name__=='__main__':
    unittest.main()
