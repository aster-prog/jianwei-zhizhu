"""Specialty returns, source conservation and action-scoped perturbations."""
import copy
import hashlib
import json
from pathlib import Path
import unittest

from test_xiantian_dynamic_balance import public
import downstream_provider_trace as trace
import responsibility_contract
import skill_conduction as sc

ROOT = Path(__file__).resolve().parents[1]


class SkillConduction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        case = json.loads((ROOT / 'examples/synthetic-receipt.json').read_text(encoding='utf-8'))
        case['actors']['party_a']['region'] = '香港'
        case['forum'] = '中国'
        doc = next(d for d in case['documents'] if d['doc_id'] == 'SYNTHETIC-ORDER')
        doc['doc_type'] = '裁定书'
        doc['body'] += '\n本院认为：尚需送达证明。\n裁定如下：另行审理。'
        cls.result = public(case)
        cls.t = cls.result['claimant_terminal_delivery']
        cls.proof = cls.t['downstream_provider_trace']
        cls.basis = cls.t['downstream_branch_basis']
        cls.graph = cls.basis['skill_conduction']

    def test_full_source_locked_public_replay(self):
        s = self.graph
        self.assertEqual(s, sc.build(self.result, self.t, self.proof))
        self.assertEqual(set(s['skills']), {p.parent.name for p in ROOT.glob('skills/*/SKILL.md')})
        self.assertEqual(len(s['skills']), 12)
        for file, digest in s['dependency_source_sha256'].items():
            self.assertEqual(hashlib.sha256((ROOT / 'scripts' / file).read_bytes()).hexdigest(), digest)
        calls = {c['call_id']: c for c in self.proof['calls']}
        for name, skill in s['skills'].items():
            self.assertEqual(skill['definition_sha256'],
                             hashlib.sha256((ROOT / 'skills' / name / 'SKILL.md').read_bytes()).hexdigest())
            self.assertFalse(skill['missing_or_changed_inputs'], name)
            self.assertTrue(skill['consumed_call_ids'], name)
            for cid in skill['consumed_call_ids']:
                self.assertIn(calls[cid]['provider_id'][8:], trace.SKILLS[name])
                self.assertNotEqual(calls[cid]['provider_id'].split(':')[-1], 'run_unified_case')
        judgment = s['skills'][sc.JUDGMENT]['output']
        self.assertEqual(judgment['missing_sections_by_document'], {'SYNTHETIC-ORDER': ['facts', 'issues']})
        self.assertIsNone(judgment['criminal_judgment_identity_verified'])
        self.assertEqual(s['skills'][sc.JUDGMENT]['action_check_count'], 1)
        regional = s['skills'][sc.REGION]['output']
        self.assertTrue(regional['activated'])
        self.assertTrue(regional['required_records_by_issue'])
        self.assertFalse(regional['authority_and_material_present'])
        self.assertIsNone(s['legal_strength'])
        for b in self.basis['branch_basis']:
            row = s['by_branch'][b['branch_id']]
            self.assertEqual(row['action_ids'], b['original_action_basis_ids'])
            if not row['action_ids']:
                self.assertIsNone(row['review_sha256'])
        for a in s['by_action'].values():
            self.assertFalse(a['unbound_professional_options'])
            self.assertFalse(a['unbound_forensic_tasks'])

    def test_duplicate_upstream_task_not_added_twice_and_only_own_branches_change(self):
        original = self.graph['by_action']
        aid = next(iter(original))
        source_task = 'CHECK_UNCLOSED_QUOTATION'
        option = 'INTAKE.' + source_task
        basis = dict(self.basis)
        for field in ('professional_skill_graph', 'source_forensic_units'):
            basis[field] = copy.deepcopy(basis[field])
        source = basis['source_forensic_units']['by_action'][aid]
        source['review_tasks'].append(source_task)
        source['review_task_count'] += 1
        w = basis['professional_skill_graph']['by_action'][aid]['task_window']
        self.assertNotIn(option, w['option_ids'])
        w['option_ids'] = sorted(w['option_ids'] + [option])
        w['value'] += 1
        updated = sc.build(self.result, self.t, self.proof, basis)
        after = updated['by_action'][aid]
        self.assertEqual(after['task_window']['value'], original[aid]['task_window']['value'] + 1)
        self.assertIn(source_task, after['specialists'][sc.CONTEXT]['checks']['source_task_refs'])
        self.assertEqual([k for k in after['specialists'] if
                          after['specialists'][k] != original[aid]['specialists'][k]], [sc.CONTEXT])
        self.assertEqual([a for a in original if original[a] != updated['by_action'][a]], [aid])
        changed = {b for b, r in updated['by_branch'].items() if r != self.graph['by_branch'][b]}
        self.assertTrue(changed)
        self.assertEqual(changed, {b for b, r in self.graph['by_branch'].items() if aid in r['action_ids']})
        w['scope_id'] = 'other action'
        with self.assertRaisesRegex(AssertionError, 'SKILL_ACTION_WINDOW'):
            sc.build(self.result, self.t, self.proof, basis)

    def test_changed_column_loses_only_its_own_binding(self):
        changed = dict(self.result)
        duty = changed['role_duty_obligation_audit'] = copy.deepcopy(changed['role_duty_obligation_audit'])
        duty['duty_ledger'][0]['actor_id'] = 'UNRELATED'
        updated = sc.build(changed, self.t, self.proof)
        skill = updated['skills'][sc.GOVERNANCE]
        self.assertEqual(skill['missing_or_changed_inputs'], ['duty'])
        self.assertEqual(skill['status'], 'PARTIAL_INPUTS')
        self.assertEqual(len(skill['uncredited_call_ids']), 1)
        self.assertEqual(updated['skills'][sc.LAW], self.graph['skills'][sc.LAW])
        self.assertEqual(updated['skills'][sc.CRIME], self.graph['skills'][sc.CRIME])

    def test_mapping_rehash_cannot_claim_another_call(self):
        proof = copy.deepcopy(self.proof)
        proof['expert_capability_mapping'][sc.CRIME]['actual_function_call_ids'].append('CALL-1')
        del proof['receipt_sha256']
        proof['receipt_sha256'] = trace._digest(proof)
        with self.assertRaisesRegex(AssertionError, 'DOWNSTREAM_SKILL_MAPPING_DRIFT'):
            sc.build(self.result, self.t, proof)

    def test_no_regional_trigger_no_adapter_or_invented_expert_execution(self):
        epoch = trace._digest([])
        with trace.ProviderTrace(epoch) as recorder:
            foreign = responsibility_contract._foreign({'nationalities': ['CN']})
        terminal = {'machine_context_intake': {'corpus_sha256': epoch, 'sources': []}}
        report = sc.build({'foreign_litigation': foreign}, terminal, recorder.receipt())
        regional = report['skills'][sc.REGION]
        self.assertEqual(regional['status'], 'NO_REGIONAL_TRIGGER')
        self.assertEqual(list(regional['input_bindings']), ['nexus'])
        self.assertEqual(report['status_counts']['NO_RETURN_BOUND'], 11)
        self.assertFalse(report['by_action'])
        self.assertFalse(report['by_branch'])
