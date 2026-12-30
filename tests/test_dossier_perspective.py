"""Scoped dossier review through the actual archive and comparison adapters."""
import copy
import unittest
from unittest.mock import patch

from test_dossier_responsibility_review import a, build, chain, live, observation
import actor_perspective as actor
import dossier_perspective as dossier
from xiantian_proposition_review import groups

MANAGEMENT = 'MANAGEMENT_ERROR_OR_OMISSION'


def fixture(change=None):
    case = chain(build())
    observation(case, 'PRIOR_KNOWLEDGE', '2026-12-20', '已签收更正回证', actor='clerk_a')
    observation(case, 'PRIOR_KNOWLEDGE', '2026-12-21', '已核对本项', actor='clerk_a')
    observation(case, 'PRIOR_KNOWLEDGE', '2026-12-16', '已知悉本项应开放', actor='clerk_b')
    observation(case, 'PRIOR_KNOWLEDGE', '2026-12-16', '已知悉本项应开放', actor='clerk_a', batch='SYN-B2')
    observation(case, 'PRIOR_KNOWLEDGE', '2026-12-16', '转述“已签收更正回证”', actor='clerk_a')
    for d in case['documents']:
        if d['doc_id'] in ('SYN-OBS3', 'SYN-OBS4'):
            d['source_root'] = 'one-origin'
    if change:
        number, old, new = change
        doc = next(d for d in case['documents'] if d['doc_id'] == f'SYN-OBS{number}')
        event = next(e for e in case['events'] if e['id'] == f'SYN-ACT{number}')
        obs = next(o for o in case['dossier_responsibility_observations'] if o['observation_id'] == doc['doc_id'])
        doc['body'] = event['description'] = doc['body'].replace(old, new)
        obs['source_anchor'] = a(doc)
    case, manifest = live._dossier_prepare(case)
    cid = case['case_id']
    people = [{'actor_id': cid + '::' + key, 'case_roles': [{'case_id': cid, 'local_actor_id': key}]}
              for key in ('clerk_a', 'clerk_b')]
    # Only the bound action columns consumed by the actual archive review.
    actions = []
    for e in case['events']:
        if not e['id'].startswith('SYN-ACT'):
            continue
        aid = e['id']
        who = cid + '::' + e['actor_id']
        actions.append(dict(case_id=cid, action_id=aid, record_id=aid, occurred_at=e['time'],
            source_record_digest='digest-' + aid, actor_ids=[who], primary_actor_id=who, source_root=e['source_ref'],
            evidence_refs=e['evidence_refs'], original_human_context=e['description'], behavior=e['description'],
            capacities={'acting_actor': who}, local_capacity_actor_ids={'acting_actor': e['actor_id']},
            responsibility_exact_path_ids_by_domain={}))
    result = {'origin_master_action_ledger': {'actions': actions},
              'all_participant_actor_root': {'actions': copy.deepcopy(actions), 'participants': people},
              'machine_context_intake': manifest['machine_context_intake']}
    result['dossier_responsibility_review'] = live._ARCHIVE_RESPONSIBILITY.review(
        case, manifest['archive_preflight'], result)
    return result


def run_view(result, previous=None):
    review = {'actor_perspectives': {'by_action': {'SYN-ACT5': previous} if previous else {}},
              'origin_removal_effects': {}}
    origins = groups(result['machine_context_intake']['sources'])
    dossier.attach(result, review, origins)
    return review['actor_perspectives']['by_action'].get('SYN-ACT5'), review['origin_removal_effects']


class DossierPerspective(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = fixture()

    def test_real_branch_map_and_group_withdrawal(self):
        with patch.object(actor.ACHMatrix, 'rank', side_effect=AssertionError('ranking prohibited')):
            v, effects = run_view(self.data)
        self.assertEqual(v['visible_record_ids'], ['SYN-ACT2', 'SYN-ACT3', 'SYN-ACT4'])
        self.assertEqual(len(v['proposed_hypotheses']), 9)
        self.assertEqual(v['formation_pending_record_ids'], v['visible_record_ids'])
        self.assertEqual(v['contradictions'][MANAGEMENT], ['SYN-ACT3', 'SYN-ACT4'])
        self.assertEqual(v['related_only']['ACCOUNTABILITY_OBSCURING'], v['visible_record_ids'])
        self.assertFalse(any(p['relation'] == '+' for h in v['proposed_hypotheses'] for p in h['predictions'].values()))
        self.assertIsNone(v['actual_knowledge'])
        self.assertIsNone(v['selected_hypothesis'])
        self.assertIsNone(v['actual_motive'])
        after = effects['SYN-OBS3']['changed_perspectives']['SYN-ACT5']
        self.assertEqual(after['visible_record_ids'], ['SYN-ACT2'])
        self.assertEqual(after['contradictions'][MANAGEMENT], [])
        self.assertNotIn('SYN-OBS4', effects)
        self.assertNotEqual(v['task_ids'], after['task_ids'])
        target_cut = effects['SYN-OBS5']['changed_perspectives']['SYN-ACT5']
        self.assertEqual(target_cut['status'], 'TARGET_UNRESOLVED')
        self.assertFalse(any(target_cut['contradictions'].values()))

    def test_prior_requires_unqualified_single_date_and_own_material(self):
        old = '已知悉本项应开放'
        changes = [(old, new) for new in ('没有证据表明其' + old, old + '的信息不属实', old + '？',
                    old + '，实际接收日为2026-12-22', old + '，实际接收日为2026年12月22日')]
        for before, after in changes + [('庭审笔录', '开庭通知')]:
            with self.subTest(statement=after):
                view, _ = run_view(fixture((3, before, after)))
                self.assertEqual(view['visible_record_ids'], ['SYN-ACT2', 'SYN-ACT4'])
                self.assertEqual(view['contradictions'][MANAGEMENT], ['SYN-ACT4'])
                self.assertNotIn('SYN-ACT3', view['prior_records'])
        view, _ = run_view(fixture((3, '庭审笔录', '开庭笔录')))
        self.assertIn('SYN-ACT3', view['visible_record_ids'])

    def test_unconfirmed_or_mismatched_selection_cannot_trigger_comparison(self):
        for old, new in [('决定不提供本项', '拟决定不提供本项'),
                         ('决定不提供本项', '没有证据显示其决定不提供本项'),
                         ('庭审笔录', '开庭通知')]:
            with self.subTest(statement=new):
                view, effects = run_view(fixture((5, old, new)))
                self.assertFalse(bool(view))
                self.assertFalse(effects)

    def test_creation_dates_and_timezone(self):
        data = copy.deepcopy(self.data)
        raw = data['all_participant_actor_root']['actions']
        next(x for x in raw if x['action_id'] == 'SYN-ACT2')['created_at'] = '2026-12-21'
        d = next(x for x in data['machine_context_intake']['sources'] if x['doc_id'] == 'SYN-OBS3')
        d['reported_formation_times'] = {'date': '2026-12-19T16:01:00Z'}
        v, _ = run_view(data)
        self.assertEqual(v['visible_record_ids'], ['SYN-ACT4'])
        self.assertEqual(set(v['excluded_records']), {'SYN-ACT2', 'SYN-ACT3'})
        self.assertEqual(v['contradictions'][MANAGEMENT], ['SYN-ACT4'])

    def test_wrong_scope_and_ambiguous_actor(self):
        for key in dossier.SCOPE:
            data = copy.deepcopy(self.data)
            data['dossier_responsibility_review']['by_case'][0]['actor_purpose_hypotheses'][0][key] = 'elsewhere'
            self.assertEqual(run_view(data), (None, {}))
        data = copy.deepcopy(self.data)
        people = data['all_participant_actor_root']['participants']
        people.append(dict(people[0], actor_id='different-person'))
        self.assertEqual(run_view(data), (None, {}))

    def test_duplicate_record_numbers_and_reversed_instants(self):
        data = copy.deepcopy(self.data)
        raw = {a['action_id']: a for a in data['all_participant_actor_root']['actions']}
        raw['SYN-ACT3']['ambiguous_record_number'] = 'SYN-ACT4'
        v, _ = run_view(data)
        self.assertEqual(v['visible_record_ids'], ['SYN-ACT2'])
        a = next(a for a in data['origin_master_action_ledger']['actions'] if a['action_id'] == 'SYN-ACT2')
        a['occurred_at'] = '2026-12-16T12:00:00+08:00'
        raw['SYN-ACT2']['created_at'] = '2026-12-16T03:59:59Z'
        v, _ = run_view(data)
        self.assertEqual(v['visible_record_ids'], [])
        self.assertEqual(v['status'], 'NO_ADMISSIBLE_PRIOR_CONTEXT')
        raw['SYN-ACT5']['created_at'] = '2026-12-19'
        self.assertEqual(run_view(data), (None, {}))

    def test_manual_comparison_untouched_and_generic_tasks_retained(self):
        manual = {'proposed_hypotheses': [{'id': 'manual'}]}
        view, effects = run_view(self.data, manual)
        self.assertIs(view, manual)
        self.assertFalse(effects)
        task = actor.PREFIX + 'TRACE_BENEFIT_FLOW'
        view, effects = run_view(self.data, {'task_ids': [task], 'benefit_flow_lead': 'report'})
        self.assertEqual(view['benefit_flow_lead'], 'report')
        self.assertEqual(view['task_ids'].count(task), 1)
        for effect in effects.values():
            self.assertIn(task, effect['changed_perspectives']['SYN-ACT5']['task_ids'])


if __name__ == '__main__':
    unittest.main()
