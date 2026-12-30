"""Synthetic, offline regression cases for role windows and branch feedback."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import xiantian_branch_operands as operands
import xiantian_conductor as xi
import xiantian_dependency_weights as weights
import xiantian_evidence_feedback as evidence
import xiantian_lifecycle as lifecycle

LOCK = {'corpus_sha256': 'a'*64, 'source_occurrence_ids': ['record'],
        'source_root_by_occurrence': {'record': 'root'}, 'original_action_ids': [],
        'original_responsibility_path_ids': []}


def model(adapter, values, providers):
    return {'adapter': adapter, 'model_id': 'synthetic-' + adapter,
            'scope': {'case_id': 'synthetic', 'action_id': 'a', 'review_kind': 'DOCUMENT_RECEIPT'},
            'evidence_refs': ['record'], 'source_roots': ['root'],
            'original_action_ids': [], 'original_path_ids': [],
            'dimensions': [{'id': key, 'label': key, 'initial': [val],
                            'epistemic_state': 'HYPOTHETICAL', 'source_refs': ['record']}
                           for key, val in values.items()],
            'providers': providers}


def source_review(budget=xi.BUDGET):
    bits = evidence.SOURCE_BITS
    conditions = dict(zip(bits + [evidence.GATE], [1, 0, 1, 0, 0]))
    providers = {evidence.SOURCE: {'reads': bits, 'depends_on': []},
                 evidence.PROCEDURE: {'reads': bits+[evidence.GATE], 'depends_on': [evidence.SOURCE]}}
    data = model('EVIDENCE_FEEDBACK', conditions, providers)
    data['actors'] = {evidence.SOURCE: None, evidence.PROCEDURE: None, 'DECLARED_ACTION_ACTOR': 'A'}
    data['original_recorded_content_status'] = {'support_doc_ids': ['record'], 'countercontent_doc_ids': ['record']}
    data['downstream_route_bindings'] = [
        {'branch_id': 'direct', 'binding_kind': 'EXACT_ORIGINAL_ACTION_EVIDENCE_PROCEDURE_REVIEW',
         'source_record_sha256': 'b'*64, 'source_doc_ids': ['record'],
         'provider_names': [evidence.PROCEDURE],
         'permitted_review_option_ids': sorted(evidence.PROCEDURE_OPTIONS)}]
    return xi._explore(data, evidence.dynamic_calculate, LOCK, {'A'}, ['direct'], budget)


def system(m):
    # Two branches read the same projection, one reads its source-only counterpart.
    material = {name: operands._project(m, '', 'DOCUMENT_RECEIPT', process)
                for name, process in (('source', False), ('procedure', True))}
    index = {'rows': [{'branch_id': 'direct'}] + [
        {'branch_id': bid, 'projected_condition': {'links': [{'trace_id': trace_id}]}}
        for bid, trace_id in [('a', 'procedure'), ('b', 'procedure'), ('c', 'source')]],
        'material_review': {'traces': material}}
    return xi._route_system_detection([], [m], [], [], {'unlinked_lifecycle_scope_reasons': []},
                                      index)['scope_detection'][0]


class BalanceRepair(unittest.TestCase):
    def test_reopening_detects_gate_reset_and_preserves_unexpanded(self):
        for limit in (3, 5):
            m = source_review(dict(xi.BUDGET, action_depth=limit))
            report = m['dynamic_balance_detection']['conditional_graph_classification']
            states = {s['state_id'] for s in m['states'] if s['condition_values'][evidence.GATE]
                      and s['condition_values']['COUNTER_RECORD_REVIEWED']}
            self.assertTrue(states)
            self.assertEqual(set(report['conditional_restart_or_reopen_state_ids']), states)
            reopen = [e['transition_id'] for e in m['transitions']
                      if e['option_id'] == 'PRESERVE_UNRESOLVED_SOURCE_CONFLICT']
            self.assertEqual(bool(reopen), limit == 5)
            self.assertEqual(report['conditional_restart_or_reopen_transition_ids'], reopen)
            self.assertEqual(report['conditional_coverage_complete'], limit == 5)
            pending = system(m)['conditional_restart_or_reopen_frontier_refs']
            self.assertEqual(len(pending), int(limit == 3))
            for i in pending:
                self.assertEqual(m['frontier'][i]['option_id'], 'PRESERVE_UNRESOLVED_SOURCE_CONFLICT')

    def test_provider_and_actor_metadata_not_counted_as_zero_window_roles(self):
        m = source_review()
        for state in m['states']:
            rows = state['dependency_weight_indicators']['role_indicator_rows']
            self.assertEqual(len(rows), 1)
            self.assertIsNone(rows[0]['actor_ref'])
            self.assertEqual(rows[0]['procedural_role'], 'EVIDENCE_OR_PROCEDURE_REVIEW_TASK_ACTOR_TO_VERIFY')
            self.assertEqual(rows[0]['measurement']['value'], len(xi._options(state['provider_outputs'])))

    def test_paused_window_retains_same_role_and_other_party(self):
        initial = {'REPORT_ACCEPTED': 1, 'REPORT_CONSIDERED': 0, 'LEGAL_EFFECT_VERIFIED': 0,
                   'RESTART_CONDITION': 0, 'TASK_WINDOW:0': 1, 'TASK_WINDOW:1': 1}
        data = model('LIFECYCLE', initial, {
            'LIFE_REPORT': {'reads': list(initial), 'depends_on': []},
            'REVIEW_CONTINUATION': {'reads': list(initial), 'depends_on': ['LIFE_REPORT']}})
        data.update(source_report_kind='OBJECTIVE_PAUSE', actors={'REPORTED_PRIMARY': 'A', 'REPORTED_SECOND': None},
                    affected_task_dimensions=['TASK_WINDOW:0'], task_windows=[
                        {'dimension': 'TASK_WINDOW:0', 'actor_ref': 'A', 'procedural_role': 'REPORTED_ACTOR_TASK'},
                        {'dimension': 'TASK_WINDOW:1', 'actor_ref': 'B', 'procedural_role': 'OTHER_PARTY_TASK'}])
        m = xi._explore(data, lifecycle.dynamic_calculate, LOCK, {'A', 'B'}, [])
        self.assertEqual(len(m['states']), 2)
        for state in m['states']:
            rows = state['dependency_weight_indicators']['role_indicator_rows']
            roles = {(r['actor_ref'], r['procedural_role']): r['measurement']['value'] for r in rows}
            self.assertEqual(roles[('A', 'REPORTED_ACTOR_TASK')], state['condition_values']['TASK_WINDOW:0'])
            self.assertEqual(roles[('B', 'OTHER_PARTY_TASK')], 1)
            self.assertEqual(len(roles), 3)

    def test_joint_bucket_survives_component_prefix_and_unknown_is_not_zero(self):
        data = {'model_id': 'combo', 'adapter': 'COMPOSITE', 'evidence_refs': ['record']}
        outputs = {'joint': {'options': [{'option_id': 'inspect', 'procedural_role': 'DOSSIER::BOTH_PARTIES'}]},
                   'unavailable': {'unsupported': ['PENDING']}}
        item = weights.state_indicators(data, {'source_epoch_sha256': 'epoch'}, outputs)['role_indicator_rows'][0]
        self.assertEqual(item['allocation'], 'JOINT_ONCE_NOT_SPLIT')
        self.assertIsNone(item['measurement']['value'])

    def test_branch_feedback_changes_even_when_number_of_options_does_not(self):
        m = source_review()
        report = system(m)
        self.assertEqual(report['conditional_restart_or_reopen_transition_count'], 1)
        rows = report['branch_response_by_transition']
        reopen = next(e for e in m['transitions'] if e['option_id'] == 'PRESERVE_UNRESOLVED_SOURCE_CONFLICT')
        row = rows[reopen['transition_id']]
        self.assertEqual(row['direct_branch_ids'], ['direct'])
        self.assertEqual(row['projected_trace_ids'], ['procedure'])
        self.assertEqual(report['projected_branches_by_trace']['procedure'], ['a', 'b'])
        self.assertTrue(row['all_role_counts_unchanged'])
        self.assertTrue(row['reopens_conditional_review'])
        self.assertEqual(row['distinct_affected_branch_count'], 3)
        self.assertTrue(any('source' in r['projected_trace_ids'] for r in rows.values()))

    def test_wrong_scope_is_not_a_restart(self):
        data = model('UNRELATED', {evidence.GATE: 1}, {})
        self.assertEqual(xi._ROUTE_BALANCE._restart_switches(data), [])


if __name__ == '__main__':
    unittest.main()
