from neural_test_fixtures import make_paths
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ENTRY = Path(__file__).resolve().parents[1] / 'scripts' / 'litigation_core.py'
spec = importlib.util.spec_from_file_location('litigation_core', ENTRY)
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)


def mocked_case(case):
    # Mock only the preserved external providers; test the new public controller's real logic.
    import types
    def run(old_case):
        domains = ['PERSONAL_CRIMINAL', 'UNIT_CIVIL', 'ORGANIZATIONAL']
        paths, pipeline = make_paths('path:')
        return {'protected_goal': old_case['claim'], 'responsibility_ledger': paths,
                'responsibility_pipeline': pipeline, 'path_integrity': {'passed': True},
                'foreign_litigation': {'claimant_procedural_rights_first': old_case.get('_regional_rights', [])},
                'strategy_six_questions': {'action_owner_target_document_deadline_status': [{'path_id':p['path_id']} for p in paths], 'rights_to_preserve': [], 'interregional_procedural_action_items': [{'actor_id':x.get('actor_id'), 'claimant_request':x.get('claimant_request_first')} for x in old_case.get('_regional_rights', [])]}}
    return types.SimpleNamespace(run_unified_case=run)


class RightsCoreTests(unittest.TestCase):
    def run_case(self, case):
        loader = core._load
        def selective_loader(name, path):
            if name == 'jwz_interregional_provider':
                return mocked_case(case)
            return loader(name, path)
        with patch.object(core, '_load', side_effect=selective_loader):
            return core.run_unified_case(case)

    def test_role_first_real_request_when_unspecified(self):
        r = self.run_case({'claim': '争取刑事控告处理及单位民责', 'procedural_identity': '控告人'})
        self.assertEqual(r['procedural_rights_ledger'][0]['kind'], 'criminal_complaint')
        self.assertIn('刑事控告书', r['procedural_rights_ledger'][0]['document'])
        self.assertEqual(len(r['substantive_realization']), 4)

    def test_service_right_expands_and_follows_liability(self):
        case = {'claim': '纠正送达障碍，追究行为人及单位责任', 'procedural_identity': '原告',
                'procedural_issues': [{'id': 's1', 'kind': '送达', 'evidence_refs': ['d1','d2']}],
                'documents': [{'doc_id': 'd1', 'source_root': 'a'}, {'doc_id': 'd2', 'source_root': 'a'}]}
        r = self.run_case(case)
        self.assertGreaterEqual(len(r['procedural_rights_ledger']), 3)
        for item in r['procedural_rights_ledger']:
            self.assertTrue(item['claimant_request'] and item['document'] and item['target'])
            self.assertEqual(len(item['linked_liability_path_ids']), 3)
            self.assertEqual(item['evidence_audit']['independent_root_count'], 1)
        self.assertEqual({x['right_id'] for x in r['procedural_rights_ledger']},
                         set(r['procedural_rights_pipeline']['final_output']))

    def test_result_not_claimed_without_receipt(self):
        case = {'claim': '依法争取程序救济', 'procedural_issues': [{'id': 'appeal', 'kind': 'appeal'}],
                'procedural_actions': {'appeal': {'state': 'RESOLVED'}}}
        with self.assertRaisesRegex(ValueError, 'receipt'):
            self.run_case(case)

    def test_illegal_closure_rejected(self):
        case = {'claim': '追究组织责任', 'procedural_issues': ['证据'],
                'procedural_actions': {'ISSUE_1': {'state': 'CLOSED_LEGAL', 'reason': '无法证明'}}}
        with self.assertRaisesRegex(ValueError, 'exclusion'):
            self.run_case(case)

    def test_regional_right_is_preserved_and_not_granted(self):
        case = {'claim': '依法争取送达及上诉', 'procedural_identity': '上诉人',
                '_regional_rights': [{'actor_id': 'person-1', 'right_id': 'regional_notice',
                   'claimant_request_first': '申请复核送达及上诉起算', 'legal_effect_to_seek': '保障法定救济机会'}]}
        r = self.run_case(case)
        self.assertTrue(any(x['claimant_request']=='申请复核送达及上诉起算' for x in r['procedural_rights_ledger']))
        self.assertTrue(all(x['legal_conclusion'] is None for x in r['procedural_rights_ledger']))


if __name__ == '__main__':
    unittest.main()
