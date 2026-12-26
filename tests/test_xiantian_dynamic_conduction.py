"""Public-entry and exact recomputation regression on entirely synthetic documents."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_dossier_responsibility_review import (
    build, chain, observation, run, case_review, branch, doc, live,
)
import xiantian_conductor as xi
import dossier_responsibility_review as dossier

ROOT = Path(__file__).resolve().parents[1]


def synthetic():
    case = chain(build())
    observation(case, 'LAWFUL_RESTRICTION', '2026-12-19', '依法限制另卷保存')
    observation(case, 'MANAGEMENT_ERROR', '2026-12-25', '遗漏扫描发现后补齐')
    observation(case, 'SYSTEM_EXPORT', '2026-12-25', '系统导出失败')
    return case


def terminal(result):
    return result['claimant_terminal_delivery']


def dynamic(result):
    return terminal(result)['xiantian_dynamic_conduction']


def selected_model(result):
    return next(m for m in dynamic(result)['models']
                if m['adapter'] == 'DOSSIER' and m['scope']['batch_id'] == 'SYN-B1'
                and m['definition']['actors']['HANDLER'] is not None)


def follow(model, start, actions):
    sid = start
    trail = []
    for option in actions:
        candidates = [e for e in model['transitions']
                      if e['from_state_id'] == sid and e['option_id'] == option]
        if len(candidates) != 1:
            raise AssertionError((sid, option, len(candidates)))
        edge = candidates[0]
        trail.append(edge)
        sid = edge['to_state_id']
    return trail


class XiantianGeneration(unittest.TestCase):
    def test_recursive_order_all_levels_and_xor(self):
        gen = xi.generation()
        self.assertEqual(gen['trigram_order'], ['乾','兑','离','震','巽','坎','艮','坤'])
        self.assertTrue(gen['no_houtian_orientation_or_interpretation'])
        self.assertEqual([r['capacity'] for r in gen['levels']], [2,4,8,16,32,64,128])
        expected = [0]
        for n, row in enumerate(gen['levels'], 1):
            self.assertEqual(row['depth'], n)
            expected = [p | (b << (n-1)) for p in expected for b in (1,0)]
            self.assertEqual(row['order'], expected)
            self.assertEqual(set(expected), set(range(1 << n)))
            for code in expected:
                for mask in range(1 << n):
                    moved = code ^ mask
                    self.assertIn(moved, expected)
                    self.assertEqual(moved ^ mask, code)


class PublicXiantian(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = synthetic()
        env = dict(os.environ, JWZ_OFFICIAL_FETCH_MODE='OFFLINE_EXPLICIT')
        with tempfile.TemporaryDirectory() as tmp:
            inp, out = Path(tmp)/'synthetic.json', Path(tmp)/'terminal.json'
            inp.write_text(json.dumps(cls.case, ensure_ascii=False), encoding='utf-8')
            subprocess.run([sys.executable, str(ROOT/'scripts/live_engine.py'),
                            '--input', str(inp), '--output', str(out), '--full'],
                           cwd=ROOT, env=env, check=True, capture_output=True, text=True)
            with out.open(encoding='utf-8') as stream:
                cls.result = json.load(stream)
        cls.t = terminal(cls.result)
        cls.d = dynamic(cls.result)
        cls.m = selected_model(cls.result)
        cls.states = {s['state_id']: s for s in cls.m['states']}

    def test_public_cli_conservation_and_schedule(self):
        self.assertEqual(self.d['policy'], xi.POLICY)
        self.assertEqual(self.d['source_lock']['corpus_sha256'],
                         self.result['machine_context_intake']['corpus_sha256'])
        inv = {b['branch_id'] for b in self.d['branch_inventory']}
        self.assertEqual(inv, {b['branch_id'] for b in self.t['user_decision_delivery']['branches']})
        self.assertEqual(len(inv), len(self.d['branch_inventory']))
        self.assertEqual(self.d['source_lock']['original_action_ids'],
                         [a['action_id'] for a in self.result['origin_master_action_ledger']['actions']])
        self.assertEqual(self.d['source_lock']['original_responsibility_path_ids'],
                         self.result['origin_master_action_ledger']['shared_liability_path_ids'])
        self.assertEqual([r['name'] for r in self.d['provider_schedule']],
                         [n for n,_ in xi.SCHEDULE])
        hashes = {}
        for receipt in self.d['provider_schedule']:
            self.assertTrue(receipt['actual_provider_invoked'])
            dep = {n:hashes[n] for n in receipt['dependencies']}
            self.assertEqual(dep, receipt['dependency_output_sha256'])
            self.assertEqual(receipt['input_dependency_sha256'],
                             xi.digest([self.d['source_lock']['corpus_sha256'],dep]))
            hashes[receipt['name']] = receipt['output_projection_sha256']
        self.assertTrue(self.d['coverage']['branches_retained_without_typed_dynamic_dependencies'] > 0)
        self.assertTrue(self.d['coverage']['all_original_branches_preserved_even_if_unexpanded'])
        self.assertFalse(self.d['coverage']['whole_real_world_or_all_legal_possibilities_proven_exhaustive'])

    def test_feedback_request_material_both_finish_and_reopen(self):
        start = next(s for s in self.m['initial_state_ids']
                     if self.states[s]['condition_values']['REQUEST_OPEN'] == 0
                     and self.states[s]['condition_values']['BOTH_ACCESS'] == 1
                     and self.states[s]['condition_values']['MATERIAL_AVAILABLE'] == 1)
        path = ('REQUEST_CLARIFICATION','HANDLER_SUPPLEMENT','BOTH_INSPECT',
                'BOTH_FINISH','REQUESTER_REOPEN')
        edges = follow(self.m, start, path)
        open_state = self.states[edges[0]['to_state_id']]
        after_material = self.states[edges[1]['to_state_id']]
        self.assertEqual(open_state['condition_values']['REQUEST_OPEN'], 1)
        self.assertEqual(edges[0]['actor_ref'], self.m['definition']['actors']['REQUESTER'])
        self.assertEqual(after_material['condition_values']['MATERIAL_RESPONSE'], 1)
        both = self.states[edges[2]['to_state_id']]['condition_values']
        self.assertEqual((both['REQUESTER_REVIEWED'],both['COUNTER_REVIEWED']), (1,1))
        closed = self.states[edges[3]['to_state_id']]['condition_values']
        self.assertEqual((closed['ROUND_CLOSED'],closed['REQUEST_OPEN']), (1,0))
        self.assertEqual(edges[4]['to_state_id'], edges[0]['to_state_id'])
        by_role = {r['procedural_role']:r for r in edges[1]['by_subject_conditional_option_changes']}
        self.assertIn('REQUESTER_INSPECT', by_role['REQUESTER']['gained_conditional_option_ids'])
        self.assertIn('COUNTERPARTY_INSPECT', by_role['COUNTERPARTY_JOINT']['gained_conditional_option_ids'])
        self.assertIn('HANDLER_SUPPLEMENT', by_role['HANDLER']['lost_conditional_option_ids'])
        cycle_ids = {r['transition_id'] for r in self.m['cycles']}
        self.assertIn(edges[4]['transition_id'], cycle_ids)
        for edge in edges:
            self.assertTrue(edge['no_external_action'] and edge['hypothetical_not_observed'])
            self.assertEqual(self.states[edge['from_state_id']]['code'] ^ edge['xor_change_mask'],
                             self.states[edge['to_state_id']]['code'])

    def test_no_change_shared_destination_and_budget_frontier(self):
        pending = next(e for e in self.m['transitions'] if e['option_id']=='HANDLER_PENDING')
        self.assertEqual(pending['from_state_id'], pending['to_state_id'])
        self.assertEqual(pending['xor_change_mask'], 0)
        self.assertFalse(pending['changed_dimension_ids'])
        self.assertTrue(all(not p['inputs_changed'] and not p['outputs_changed']
                            for p in pending['provider_propagation']))
        # Same original nine bits are not the same effective history when
        # the reason for a written reply changes the lawful follow-up tasks.
        pairs = {}
        for e in self.m['transitions']:
            pairs.setdefault(e['from_state_id'],{})[e['option_id']]=e
        alternatives=[p for p in pairs.values() if {'HANDLER_EXPLAIN','HANDLER_RESTRICT'} <= p.keys()]
        self.assertTrue(alternatives)
        for p in alternatives:
            ordinary,restricted=p['HANDLER_EXPLAIN'],p['HANDLER_RESTRICT']
            a,b=self.states[ordinary['to_state_id']],self.states[restricted['to_state_id']]
            self.assertNotEqual(a['state_id'],b['state_id'])
            self.assertEqual(a['code'] & 511,b['code'] & 511)
            self.assertEqual(a['condition_values']['REASON_RESTRICTION'],0)
            self.assertEqual(b['condition_values']['REASON_RESTRICTION'],1)
            opts_a=xi._options(a['provider_outputs']);opts_b=xi._options(b['provider_outputs'])
            self.assertIn('REQUESTER_REQUEST_REASON',opts_a)
            self.assertNotIn('REQUESTER_REQUEST_REASON',opts_b)
            self.assertIn('REQUESTER_REQUEST_RESTRICTION_BASIS',opts_b)
            self.assertNotIn('REQUESTER_REQUEST_RESTRICTION_BASIS',opts_a)
            self.assertIn('BOTH_REASON_REVIEW',opts_a)
            self.assertIn('BOTH_RESTRICTION_BASIS_REVIEW',opts_b)
            self.assertTrue(all(o['no_legal_right_removed'] for o in [*opts_a.values(),*opts_b.values()]))
            self.assertEqual(opts_b['REQUESTER_REQUEST_RESTRICTION_BASIS']['changes']['REASON_RESTRICTION'],0)
            self.assertEqual(opts_a['REQUESTER_REQUEST_REASON']['changes']['REASON_RESTRICTION'],0)
            self.assertEqual(ordinary['source_refs'],restricted['source_refs'])
        reopen=next(e for e in self.m['transitions'] if e['option_id']=='REQUESTER_REOPEN')
        self.assertEqual(reopen['changes']['REASON_RESTRICTION'],0)
        self.assertEqual(len({e['transition_id'] for e in self.m['transitions']}),len(self.m['transitions']))
        self.assertGreater(self.d['coverage']['unexpanded_state_or_transition_count'], 0)
        self.assertTrue(any(m['frontier'] for m in self.d['models']))
        self.assertTrue(all(f['reason'] for m in self.d['models'] for f in m['frontier']))

    def test_incremental_output_equals_state_by_state_recompute(self):
        specs = copy.deepcopy(self.m['definition']['providers'])
        specs['EXISTING_PATH_REVIEW'] = {'reads':[], 'depends_on':list(specs)}
        order = xi._provider_order(specs)
        actual = cached = 0
        input_keys, observed_hashes = {}, {}
        for state in self.m['states']:
            outputs = {}
            trace = {r['provider']:r for r in state['provider_trace']}
            for name in order:
                spec = specs[name]
                inp = {k:state['condition_values'][k] for k in spec['reads']}
                previous = {k:outputs[k] for k in spec['depends_on']}
                if name == 'EXISTING_PATH_REVIEW':
                    outputs[name] = {'options': [], 'effects': [],
                        'related_existing_branch_ids_to_recheck_not_activate_ref': 'model.related_existing_branch_ids',
                        'related_existing_branch_ids_sha256': xi.digest(self.m['related_existing_branch_ids']),
                        'related_existing_branch_count': len(self.m['related_existing_branch_ids']),
                        'currently_conditional_option_ids': sorted(xi._options(previous)),
                        'preserves_statutory_thresholds_and_original_branches': True}
                else:
                    outputs[name] = dossier.dynamic_calculate(self.m['definition'], name, inp, previous)
                self.assertEqual(outputs[name], state['provider_outputs'][name])
                rec = trace[name]
                self.assertEqual(xi.digest(outputs[name]), rec['output_sha256'])
                signature = xi.digest([name, inp, previous])
                self.assertRegex(rec['input_sha256'],r'^[0-9a-f]{64}$')
                self.assertEqual(input_keys.setdefault(signature,rec['input_sha256']),rec['input_sha256'])
                self.assertEqual(observed_hashes.setdefault(rec['input_sha256'],signature),signature)
                actual += rec['execution']=='ACTUAL_CALCULATION'
                cached += rec['execution']=='CACHED_IDENTICAL_DECLARED_INPUT'
        self.assertEqual(actual, self.m['metrics']['actual_fine_calculation_calls'])
        self.assertEqual(cached, self.m['metrics']['cached_provider_reuses'])
        self.assertGreater(actual, 0); self.assertGreater(cached, 0)
        self.assertEqual(actual+cached, len(self.m['states'])*len(order))
        self.assertEqual(self.m['metrics']['computed_input_output_bytes'] +
                         self.m['metrics']['reused_input_output_bytes'],
                         self.m['metrics']['naive_recompute_input_output_bytes'])
        self.assertTrue(any(p['inputs_changed'] and p['outputs_changed']
                            and p['execution']=='ACTUAL_CALCULATION'
                            for edge in self.m['transitions'] for p in edge['provider_propagation']))
        self.assertTrue(any(not p['inputs_changed'] and not p['outputs_changed']
                            and p['execution']!='ACTUAL_CALCULATION'
                            for edge in self.m['transitions'] for p in edge['provider_propagation']))
        actor_ids = {a['actor_id'] for a in self.result['all_participant_actor_root']['participants']}
        fresh = xi._explore(self.m['definition'],dossier.dynamic_calculate,
                            self.d['source_lock'],actor_ids,self.m['related_existing_branch_ids'],
                            self.m['budget'],force_full_provider_recompute=True)
        self.assertEqual(fresh['metrics']['cached_provider_reuses'],0)
        self.assertEqual(fresh['metrics']['actual_fine_calculation_calls'],actual+cached)
        self.assertGreater(fresh['metrics']['computed_input_output_bytes'],
                           self.m['metrics']['computed_input_output_bytes'])
        def state_value(row):
            return {k:v for k,v in row.items() if k!='provider_trace'}
        self.assertEqual([state_value(s) for s in fresh['states']], [state_value(s) for s in self.m['states']])
        def trace_value(row):
            return [{k:v for k,v in p.items() if k!='execution'} for p in row['provider_trace']]
        self.assertEqual([trace_value(s) for s in fresh['states']],
                         [trace_value(s) for s in self.m['states']])
        def edge_value(row):
            return {**row,'provider_propagation':[{k:v for k,v in p.items() if k!='execution'}
                                                   for p in row['provider_propagation']]}
        self.assertEqual([edge_value(e) for e in fresh['transitions']],
                         [edge_value(e) for e in self.m['transitions']])
        self.assertEqual((fresh['frontier'],fresh['cycles']),(self.m['frontier'],self.m['cycles']))

    def test_unknown_actor_is_never_assigned_and_conflicts_retained(self):
        unbound = [m for m in self.d['models'] if m['adapter']=='DOSSIER'
                   and m['definition']['actors']['HANDLER'] is None]
        self.assertTrue(unbound)
        for m in unbound:
            self.assertEqual(m['definition']['original_action_ids'], [])
            self.assertEqual(m['definition']['original_path_ids'], [])
            self.assertTrue(all(o['actor_ref'] is None for s in m['states']
                                for o in s['provider_outputs']['HANDLER']['options']))
        h = case_review(self.result)['actor_purpose_hypotheses'][0]
        alt = branch(h,'SELECTIVE_OMISSION_FAVORS_COUNTERPARTY')
        kinds = {o['kind'] for o in alt['counterevidence_or_conflicting_observations']}
        self.assertTrue({'LAWFUL_RESTRICTION','MANAGEMENT_ERROR','SYSTEM_EXPORT'} <= kinds)
        self.assertTrue(h['no_legal_intent_finding_issued_by_this_layer'])
        restricted = next(d for d in self.m['definition']['dimensions'] if d['id']=='RESTRICTION_LAWFUL')
        self.assertEqual(set(restricted['initial']),{0,1})
        self.assertIn('CONFLICTING_SCOPE_REPORTS',restricted['epistemic_state'])
        self.assertGreaterEqual(len(restricted['source_refs']),2)
        self.assertTrue(all(m['definition']['evidence_refs'] for m in self.d['models']
                            if m['adapter']=='DOSSIER'))

    def test_docket_guard_one_hot_and_no_actual_occurrence(self):
        m = next(m for m in self.d['models'] if m['adapter']=='DOCKET')
        for s in m['states']:
            self.assertEqual(sum(s['condition_values'][d] for d in m['definition']['stage_dimensions']),1)
            for name,out in s['provider_outputs'].items():
                if name.startswith('procedure_edge:'):
                    for opt in out['options']:
                        self.assertTrue(opt['no_external_action'])
                        self.assertFalse(opt['effect']['actual_occurrence_proved'])
                        self.assertTrue(all(s['condition_values'][k]==v for k,v in opt['conditions'].items()))
        self.assertTrue(m['transitions'])

    def test_public_gate_rejects_tamper(self):
        live.validate_claimant_terminal_delivery(self.case, self.result, self.t)
        cases = [
            (self.d['policy'], 'decision_owner', 'MODEL'),
            (self.d['generation'], 'no_houtian_orientation_or_interpretation', False),
            (self.d['source_lock'], 'corpus_sha256', 'not-source-hash'),
            (self.m['states'][0]['provider_trace'][0], 'output_sha256', 'wrong-output'),
            (next(m['frontier'][0] for m in self.d['models'] if m['frontier']), 'reason', 'DROPPED'),
            (self.m['transitions'][0], 'option_id', 'FABRICATED'),
            (self.result['release_convergence_contract'], 'candidate_route_order', []),
        ]
        for obj, key, bad in cases:
            with self.subTest(key=key):
                old = obj[key]; obj[key] = bad
                try:
                    with self.assertRaises(AssertionError):
                        live.validate_claimant_terminal_delivery(self.case,self.result,self.t)
                finally:
                    obj[key] = old

    def test_new_real_material_changes_source_lock_and_provider_input(self):
        after = copy.deepcopy(self.case)
        observation(after,'PRIOR_KNOWLEDGE','2026-12-26','已签收更正回证',actor='clerk_a')
        observation(after,'CORRECTION_REQUEST','2026-12-26','申请更正并要求补齐',actor='party_a')
        with patch.dict(os.environ,{'JWZ_OFFICIAL_FETCH_MODE':'OFFLINE_EXPLICIT'}):
            newer = run(after)
        changed = dynamic(newer); model = selected_model(newer)
        self.assertEqual(model['model_id'], self.m['model_id'])
        self.assertEqual(model['definition']['actors']['REQUESTER'], after['case_id']+'::party_a')
        self.assertTrue(any(o['actor_ref']==after['case_id']+'::party_a'
                            for s in model['states']
                            for o in s['provider_outputs']['REQUESTER']['options']))
        self.assertNotEqual(changed['source_lock']['corpus_sha256'], self.d['source_lock']['corpus_sha256'])
        self.assertNotEqual(model['typed_model_sha256'], self.m['typed_model_sha256'])
        self.assertTrue(set(changed['source_lock']['source_occurrence_ids']) >
                        set(self.d['source_lock']['source_occurrence_ids']))
        old = {s['code']:s for s in self.m['states']}
        shared = [s for s in model['states'] if s['code'] in old]
        self.assertTrue(shared)
        self.assertTrue(set(s['state_id'] for s in model['states']).isdisjoint(self.states))
        for s in shared:
            self.assertNotEqual(s['source_corpus_sha256'], old[s['code']]['source_corpus_sha256'])
            self.assertTrue(all(a['input_sha256'] != b['input_sha256']
                                for a,b in zip(s['provider_trace'],old[s['code']]['provider_trace'])))
        self.assertTrue(any(r['execution']=='ACTUAL_CALCULATION'
                            for r in model['states'][0]['provider_trace']))

    def test_actual_provider_conditions_and_sensitive_score_prohibition(self):
        # Legal capability and independent bilateral access, not a social
        # strength score, change the prospective review task windows.
        for s in self.m['states']:
            vals=s['condition_values']
            handler={o['option_id'] for o in s['provider_outputs']['HANDLER']['options']}
            counter={o['option_id'] for o in s['provider_outputs']['COUNTERPARTY_JOINT']['options']}
            if not vals['MATERIAL_AVAILABLE']:
                self.assertNotIn('HANDLER_SUPPLEMENT',handler)
            if not vals['BOTH_ACCESS']:
                self.assertNotIn('COUNTERPARTY_INSPECT',counter)
                self.assertNotIn('BOTH_INSPECT',counter)
            if not vals['RESTRICTION_LAWFUL']:
                self.assertNotIn('HANDLER_RESTRICT',handler)
        self.assertTrue(self.d['policy']['no_sensitive_attribute_strength_or_influence_score'])
        forbidden={'political_affiliation','nationality','registered_capital','economic_strength','political_influence','strength_score'}
        for model in self.d['models']:
            self.assertFalse(forbidden & {d['id'] for d in model['definition']['dimensions']})
        self.d['policy']['strength_score']=100
        try:
            with self.assertRaises(AssertionError):
                live.validate_claimant_terminal_delivery(self.case,self.result,self.t)
        finally:
            self.d['policy'].pop('strength_score')

    def test_blocked_gate_does_not_invoke_conductor(self):
        bad = copy.deepcopy(self.case)
        for doc in bad['documents']:doc['body_complete']=False
        with patch.object(live._XIANTIAN,'Controller',side_effect=AssertionError('must not invoke')), \
             patch.object(live._XIANTIAN,'build',side_effect=AssertionError('must not invoke')):
            result = run(bad)
        t = terminal(result)
        self.assertTrue(result['keyword_calculation_blocked_due_to_source_coverage'])
        self.assertFalse(t['keyword_calculation_open'])
        self.assertEqual(t['original_supplied_input_preserved'],bad)
        self.assertNotIn('xiantian_dynamic_conduction',t)


if __name__ == '__main__':
    unittest.main()
