"""反证回归：证明问题不被程序举例收缩；审查先于原审争点。"""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / 'scripts' / 'court_foundation_engine.py'
spec = importlib.util.spec_from_file_location('jwz_court_foundation_test', ENGINE)
eng = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = eng
spec.loader.exec_module(eng)


class FoundationTests(unittest.TestCase):
    def base(self):
        return {'question': '重构再审诉讼策略，程序性违法、质证权、辩论权只是例如，不要沿着原审争点陷进去',
                'claim': '先独立审计原审两级裁判的合法程序、合法证据、事实证明和法律适用，保全实体责任主张',
                'case_stage': '二审生效，拟申请再审'}

    def test_query_reconstruction_not_limited_to_example(self):
        c = self.base()
        result = eng.reconstruct_problem(c)
        self.assertEqual(result['raw_question_immutable'], c['question'])
        self.assertEqual(result['protected_goal_immutable'], c['claim'])
        self.assertTrue(result['audit_required'])
        self.assertIn('证据', result['real_task'])
        self.assertIn('事实', result['real_task'])
        self.assertIn('实体', result['real_task'])
        self.assertFalse(result['query_plan']['supersedes_original'])
        self.assertIn('只检索程序违法不审裁判实体基础', result['excluded_false_reframes'])

    def test_two_stages_separate_and_missing_is_unknown(self):
        r = eng.audit_court_foundation(self.base())
        self.assertTrue(r['activated'])
        self.assertTrue(r['first_trial']['checked_as_independent_proceeding'])
        self.assertTrue(r['second_trial']['checked_as_independent_proceeding'])
        self.assertEqual(len(r['first_trial']['checks']), len(eng.CHECKS))
        self.assertTrue(all(k['review_state'] == 'not_verified' for k in r['first_trial']['checks']))
        self.assertTrue(r['second_instance_cure_not_presumed'])

    def test_forged_anchor_never_becomes_documented(self):
        c = self.base()
        c['documents'] = [{'doc_id': 'T', 'body': '庭审中未组织质证'}]
        c['procedural_events'] = [{'stage': '一审', 'check_id': 'evidence_hearing',
                                   'finding': 'violation', 'anchor': {'doc_id': 'T', 'start': 0, 'end': 4, 'exact': '不存在'}}]
        r = eng.audit_court_foundation(c)
        target = next(x for x in r['first_trial']['checks'] if x['check_id'] == 'evidence_hearing')
        self.assertEqual(target['review_state'], 'not_verified')
        self.assertEqual(target['observations'][0]['anchor']['reason'], 'original_mismatch')
        self.assertFalse(r['first_trial']['documented_issue_candidates'])

    def test_real_anchor_is_review_candidate_not_final_illegality(self):
        c = self.base()
        text = '法院开庭，笔录载明双方未就主证质证。'
        c['documents'] = [{'doc_id': 'T', 'body': text, 'source_root': 'hearing_1'}]
        c['procedural_events'] = [{'stage': '一审', 'check_id': 'evidence_hearing', 'finding': 'violation',
                                   'anchor': {'doc_id': 'T', 'start': 0, 'end': len(text), 'exact': text}}]
        r = eng.audit_court_foundation(c)
        a = next(x for x in r['first_trial']['checks'] if x['check_id'] == 'evidence_hearing')
        self.assertEqual(a['review_state'], 'documented_issue_candidate')
        self.assertEqual(a['candidate_civil_retrial_ground'], '民事诉讼法第211条第4项')
        self.assertTrue(r['no_automatic_violation_or_retrial_finding'])
        b = next(x for x in r['second_trial']['checks'] if x['check_id'] == 'evidence_hearing')
        self.assertEqual(b['review_state'], 'not_verified')

    def test_evidence_adoption_without_hearing_is_a_lead(self):
        c = self.base()
        t = '原始证明文件。'
        c['documents'] = [{'doc_id': 'E', 'body': t, 'source_root': 'S'}]
        c['evidence_chain'] = [{'evidence_id': 'e1', 'adopted': True, 'cross_examined': False,
                                'anchor': {'doc_id': 'E', 'start': 0, 'end': len(t), 'exact': t}}]
        c['judgment_findings'] = [{'finding_id': 'f1', 'stage': '二审', 'text': '已认定履行', 'evidence_ids': ['e1']}]
        r = eng.audit_court_foundation(c)
        self.assertIn('major_evidence_no_recorded_cross_examination', r['decisive_fact_support_audit'][0]['issue_candidates'])
        self.assertIn('充分', r['decisive_fact_support_audit'][0]['conclusion'])

    def test_pronoun_recovers_explicit_previous_goal_not_assistant_opinion(self):
        c = {'question': '继续修这个问题', 'prior_context': [
            {'role':'user','content':'我们要审计两审裁判是否合法','protected_goal':'撤销原判并保全单位责任'},
            {'role':'assistant','content':'只讨论法院认为合同效力的问题'}]}
        p = eng.reconstruct_problem(c)
        self.assertEqual(p['protected_goal_immutable'], '撤销原判并保全单位责任')
        self.assertTrue(p['audit_required'])
        self.assertNotIn('只讨论法院认为',p['query_plan']['contextualized'])
        self.assertEqual(p['task_dag'][1]['name'], '一二审独立程序成立基础')

    def test_current_user_explicit_goal_overrides_old(self):
        c={'question':'继续', 'protected_goal':'审查二审新违法并保留刑事责任',
           'prior_protected_goal':'只关注合同条款', 'case_stage':'二审'}
        p=eng.reconstruct_problem(c)
        self.assertEqual(p['protected_goal_immutable'], '审查二审新违法并保留刑事责任')
        self.assertEqual(p['protected_goal_source'], '当前用户明确目标')

    def test_no_audit_if_not_court_case(self):
        c = {'claim': '分析公司合同签署及表见代理', 'events': []}
        self.assertFalse(eng.reconstruct_problem(c)['audit_required'])
        self.assertFalse(eng.audit_court_foundation(c)['activated'])

    def test_non_civil_does_not_assign_civil_retrial_ground(self):
        c = self.base()
        c['litigation_type'] = '刑事'
        r = eng.audit_court_foundation(c)
        self.assertTrue(all(z['candidate_civil_retrial_ground'] is None for z in r['first_trial']['checks']))
        self.assertIsNone(r['normative_sources']['civil'])

    def test_full_thirteen_civil_grounds_have_review_nodes(self):
        mapped = {v[2] for v in eng.CHECKS if v[2]}
        self.assertTrue(set(eng.CIVIL_GROUNDS) <= mapped)

    def test_second_instance_cure_unverified(self):
        c = self.base()
        c['second_instance_corrections'] = [{'check_id': 'debate_right', 'description': '二审认为已纠正'}]
        r = eng.audit_court_foundation(c)
        self.assertTrue(r['second_instance_cure_not_presumed'])
        self.assertFalse(r['second_instance_correction_records'][0]['verified_original']['verified'])

    def test_wrapper_invokes_old_engine_once_after_audit(self):
        # Reproduce dependency without inventing a live external model or changing its shipped code.
        with tempfile.TemporaryDirectory() as td:
            from shutil import copy2
            d = Path(td)
            copy2(ENGINE, d / 'court_foundation_engine.py')
            (d/'context_engine.py').write_text('''\ndef run_unified_case(case):\n    assert case["test_audit_has_run"]()\n    case["old_engine_calls"].append(1)\n    return {"old_call_count": len(case["old_engine_calls"]), "section_weights": case.get("section_weights"), "path_separation": ["个人刑事", "单位民事", "组织党纪监察"], "same_fact_network": True}\n''')
            sp = importlib.util.spec_from_file_location('jwz_staged_entry', d/'court_foundation_engine.py')
            temp_engine = importlib.util.module_from_spec(sp)
            sys.modules[sp.name] = temp_engine
            sp.loader.exec_module(temp_engine)
            c = self.base()
            completed = []
            orig = temp_engine.audit_court_foundation
            def marker(*args, **kwargs):
                result = orig(*args, **kwargs)
                completed.append(True)
                return result
            temp_engine.audit_court_foundation = marker
            c['old_engine_calls'] = []
            c['test_audit_has_run'] = lambda: bool(completed)
            out = temp_engine.run_unified_case(c)
            self.assertEqual(out['original_case_engine']['old_call_count'], 1)
            self.assertGreater(out['original_case_engine']['section_weights']['procedure'],out['original_case_engine']['section_weights']['reasoning'])
            self.assertEqual(out['execution_order'], ['problem_reconstruction','independent_court_foundation_audit','original_case_engine'])
            self.assertTrue(out['original_case_engine']['same_fact_network'])


if __name__ == '__main__':
    unittest.main()
