"""One source group, several checks. Leave unbound branches unassigned."""
import unittest
from collections import Counter

import machine_context_corpus as corpus
import skill_conduction as sc
import xiantian_evidence_feedback as feedback
from test_record_review import fixture, public


class ServiceDateCoverage(unittest.TestCase):
    def test_free_context_does_not_inherit_court_nonappearance_rebuttals(self):
        event, source = fixture()['events'][0], fixture()['documents'][0]
        act = dict(case_id=event['case_id'], occurred_at=event['time'],
                   original_human_context=event['description'])
        doc = corpus.build([{**source, 'body': source['body'].replace(event['description'], '原告已到庭')}])['sources'][0]
        rows, _ = feedback._review_source(doc, act, 'party_a', set(), 'CONTEXT_RECORD')
        self.assertFalse(rows[0]['same_action_scope_actor_date'])

    def test_iso_and_chinese_civil_dates_feed_the_same_review(self):
        event, source = fixture()['events'][0], fixture()['documents'][0]
        act = dict(case_id=event['case_id'], occurred_at=event['time'],
                   original_human_context=event['description'])
        for day, expected in [('2025-01-02', True), ('2025年1月2日', True),
                              ('2025年01月02日', True), ('2025年1月3日', False),
                              ('2025年2月30日', False), ('2025-01-02 2025年1月2日', False)]:
            raw = source['body'].replace(event['time'], day)
            doc = corpus.build([dict(source, body=raw)])['sources'][0]
            rows, _ = feedback._review_source(doc, act, 'party_a', set(), feedback._kind(event['description']))
            self.assertEqual(rows[0]['same_action_scope_actor_date'], expected, day)
            self.assertIn(day, rows[0]['source_anchor']['exact'])


class ContextFeedback(unittest.TestCase):
    def test_one_action_two_subjects_and_material_references(self):
        from test_actor_perspective import sample, run
        from actor_perspective import route_feedback
        from xiantian_conductor import _inventory
        review = run(sample())
        aid, view = next(iter(review['actor_perspectives']['by_action'].items()))
        case = view['case_id']
        actor = case + '::' + view['actor_id']
        act = dict(case_id=case, action_id=aid, actor_ids=[actor],
                   source_record_digest=view['source_record_digest'], responsibility_exact_path_ids_by_domain={})
        branches, rows = [], []
        for bid, who, cid in [('own', actor, case), ('other', case + '::party_b', case),
                              ('foreign', actor, 'unrelated')]:
            for material in (False, True):
                key = bid + ('-record' if material else '')
                branches.append(dict(branch_id=key, family='ACTOR_DOMAIN_PURPOSE_HYPOTHESIS',
                                     original_actions=[] if material else [act],
                                     original_paths_by_exact_action={aid: {}}, source_reference={},
                                     source_context=dict(case_id=cid, actor_id=who)))
                if material:
                    rows.append(dict(branch_id=key, projected_condition={'links': [{'action_id': aid}]}))
        inventory = _inventory(branches, [], {aid: act})
        result = route_feedback(review, inventory, {'rows': rows}, 'epoch', {aid: act})
        cut = result['DEMO-REQUEST'][aid]
        self.assertEqual(cut['direct_review_branch_ids'], ['own'])
        self.assertEqual(cut['material_only_branch_ids'], ['own-record'])
        self.assertEqual(cut['changed_counterevidence_hypothesis_ids'], ['inaction'])
        self.assertEqual(inventory[2]['linked_original_action_ids'], [aid])
        self.assertEqual(sc._record_feedback({'cut': cut['task_change']}), {})
        mixed = dict(cut['task_change'], gained_option_ids=['RECORD.LOCATE_ORIGINAL'])
        self.assertEqual(sc._record_feedback({'cut': mixed}), {
            'cut': {'gained_option_ids': ['RECORD.LOCATE_ORIGINAL'], 'lost_option_ids': []}})

    def test_same_size_replacement_reaches_context_intent_arbiter_and_control(self):
        old = 'CHALLENGE.CONTEXT.TEST_ALTERNATIVE'
        new = 'CHALLENGE.CONTEXT.SEEK_SOURCE'
        def window(task):
            return sc.measurement('act', 'epoch', 'actor', 'conditional',
                                  'CONDITIONAL_TASK_WINDOW_COUNT', 1,
                                  option_ids=[task], status='EXACT_CONDITIONAL')
        change = sc.compare_measurements(window(old), window(new))
        report = {'task_window': window(old), 'operators': {'red_team': {'group': change}}}
        checks = {name: {'option_ids': [old] if sc._accepts(name, old) else []} for name in sc.CATEGORIES}
        effect = sc._origin_feedback(report, checks, window(old))['group']
        self.assertEqual(set(effect['by_specialist']), {sc.CONTEXT, sc.INTENT, sc.ARBITER, sc.CONTROL})
        self.assertFalse(effect['unbound_option_ids'])
        for row in effect['by_specialist'].values():
            self.assertEqual((row['gained_option_ids'], row['lost_option_ids']), ([new], [old]))
            self.assertEqual(row['signed_delta'], 0)
            self.assertEqual(row['zero_meaning'], 'EQUAL_COUNT_REPLACEMENT_NOT_NO_CHANGE')
        with self.assertRaisesRegex(AssertionError, 'SKILL_REMOVAL_SCOPE_DRIFT'):
            sc._origin_feedback(report, checks, dict(window(old), subject_key='other'))
        change['signed_delta'] = False
        with self.assertRaisesRegex(AssertionError, 'SKILL_REMOVAL_OPTION_DRIFT'):
            sc._origin_feedback(report, checks, window(old))


class PublicConduction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sample = fixture()
        sample['events'][0]['created_at'] = '2025-01-02'
        sample['events'][-1]['knowledge_record_refs'] = ['synthetic-a']
        sample['actor_perspectives'] = [dict(case_id=sample['case_id'], actor_id='party_a',
              record_id='receipt', hypotheses=[
                  dict(id='prior', kind='direct', statement='此前已主动核查',
                       predictions={'synthetic-a': dict(relation='+', reason='此前有核对申请记录')}),
                  dict(id='first', kind='inverse', statement='此次才首次核查',
                       predictions={'synthetic-a': dict(relation='-', reason='先前核对申请与首次核查冲突')})
              ])]
        result = public(sample)
        terminal = result['claimant_terminal_delivery']
        cls.dynamic = terminal['xiantian_dynamic_conduction']
        cls.basis = terminal['downstream_branch_basis']
        cls.output = cls.basis['skill_conduction']
        cls.by_action = cls.output['by_action']
        cls.ids = {r['record_id']: r['action_id'] for r in result['origin_master_action_ledger']['actions']}

    def test_same_source_cut_reaches_controller_and_keeps_branch_roles_separate(self):
        aid = self.ids['receipt']
        change = self.dynamic['route_system_detection']['perspective_feedback']['SYNTHETIC-RECEIPT'][aid]
        self.assertTrue(change['prior_evidence_changed'] and change['counterevidence_changed'])
        self.assertTrue(change['review_only'])
        self.assertTrue(change['direct_review_branch_ids'])
        self.assertFalse(set(change['direct_review_branch_ids']) & set(change['material_only_branch_ids']))
        self.assertIn('CHALLENGE.CONTEXT.TEST_DIFFERENCE.synthetic-a', change['task_change']['lost_option_ids'])
        self.assertIn('CHALLENGE.CONTEXT.VERIFY_ACCESS.synthetic-a', change['task_change']['gained_option_ids'])

    def test_perspective_and_its_withdrawal_return_to_the_same_consumers(self):
        row = self.by_action[self.ids['receipt']]
        prior = self.ids['synthetic-a']
        feedback = row['origin_removal_feedback']['SYNTHETIC-RECEIPT']
        self.assertEqual(feedback['perspective_after']['diagnostic_action_ids'], [])
        self.assertEqual(feedback['perspective_after']['contradictions']['first'], [])
        for name in sc.CONTEXT_READERS:
            checks = row['specialists'][name]['checks']
            self.assertEqual(checks['diagnostic_action_ids'], [prior])
            self.assertEqual(checks['contradictions']['first'], [prior])
            self.assertIsNone(checks['actor_intent_established'])
            changes = feedback['by_specialist'][name]
            self.assertIn('CHALLENGE.CONTEXT.VERIFY_ACCESS.synthetic-a', changes['gained_option_ids'])
            self.assertIn('CHALLENGE.CONTEXT.TEST_DIFFERENCE.synthetic-a', changes['lost_option_ids'])

    def test_source_group_changes_joint_checks_without_reassigning_authorship(self):
        a, b, receipt = [self.ids[k] for k in ('synthetic-a', 'synthetic-b', 'receipt')]
        for aid in (a, receipt):
            row = self.by_action[aid]
            expected = self.basis['professional_skill_graph']['by_action'][aid]['operators']['red_team']['SERVICE']
            self.assertIn('origin_removal_feedback', row, 'lost joint-rule impact at specialty handoff')
            report = row['origin_removal_feedback']['SERVICE']
            for field in ('gained_option_ids', 'lost_option_ids', 'signed_delta', 'zero_meaning'):
                self.assertEqual(report[field], expected[field])
            self.assertIn('PROCEDURE.UNKNOWN.receipt-check', report['gained_option_ids'])
            self.assertIn('PROCEDURE.RECORD_CONDITIONS_MET.receipt-check', report['lost_option_ids'])
            for key in ('gained_option_ids', 'lost_option_ids'):
                self.assertEqual({op for item in report['by_specialist'].values() for op in item[key]},
                                 set(report[key]))
            if aid == a:
                self.assertEqual(report['by_specialist'][sc.COURT]['zero_meaning'],
                                 'EQUAL_COUNT_REPLACEMENT_NOT_NO_CHANGE')
            else:
                self.assertIn('RECORD.VERIFY_SUPPORT', report['by_specialist'][sc.EVIDENCE]['lost_option_ids'])
        self.assertNotIn('SERVICE', self.by_action[b]['origin_removal_feedback'])

    def test_material_refs_separate_from_direct_action_ids(self):
        count = Counter()
        for branch in self.basis['branch_basis']:
            bid = branch['branch_id']
            row = self.output['by_branch'][bid]
            self.assertEqual(row['action_ids'], branch['original_action_basis_ids'])
            projection = branch['dynamic_route_linkage'].get('projected_condition')
            if row['action_ids'] or not projection:
                self.assertFalse(row.get('material_review_refs'))
                continue
            count['projected'] += 1
            self.assertIsNone(row['review_sha256'])
            links = row.get('material_review_refs', [])
            if links:
                count['linked'] += 1
            for ref, paired in zip(links, projection['links']):
                self.assertEqual((ref['action_id'], ref['trace_id']), (paired['action_id'], paired['trace_id']))
                self.assertEqual(ref['scope'], 'MATERIAL_REVIEW_ONLY')
                aid = paired['action_id']
                groups = self.by_action[aid]['origin_removal_feedback']
                expected = sorted(g for g, edits in groups.items() if 'perspective_after' in edits and bid in
                                  self.dynamic['route_system_detection']['perspective_feedback'][g][aid]['material_only_branch_ids'])
                self.assertEqual(ref['perspective_origin_removal_groups'], expected)
                self.assertEqual(ref['origin_removal_groups'], sorted(set(sc._record_feedback(groups)) | set(expected)))
            self.assertIn(len(links), (0, len(projection['links'])))
        self.assertGreater(count['projected'], 0)
        self.assertEqual(count['linked'], count['projected'])

