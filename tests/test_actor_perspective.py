"""Anonymous event controls run against the actual participant and source adapters."""
import copy
import json
from pathlib import Path
import unittest
import actor_perspective as perspective
import choice_chain_core as core
import machine_context_corpus as corpus
import review_packet
import xiantian_evidence_feedback as feedback
import xiantian_proposition_review as records


def sample():
    return json.loads((Path(__file__).parents[1]/'examples/synthetic-perspective.json').read_text(encoding='utf-8'))


def run(c):
    root = core._participant_root(c)
    actions = [dict(a, actor_ids=sorted(set(a['capacities'].values()))) for a in root['actions']]
    data = dict(origin_master_action_ledger={'actions':actions}, all_participant_actor_root=root,
                real_world_fact_context_network=root['real_world_fact_context_network'],
                machine_context_intake=corpus.build(c['documents']))
    by_action = {}
    feedback.dynamic_models(data, reviews=by_action)
    review = records.contract(by_action, [], {})
    perspective.attach(data, review, c.get('actor_perspectives'))
    return review


def view(c):
    return next(iter(run(c)['actor_perspectives']['by_action'].values()))


class Perspective(unittest.TestCase):
    def test_distinguish_explanations_but_keep_alternative(self):
        c = sample()
        previous = copy.deepcopy(c)
        review = run(c)
        aid, a = next(iter(review['actor_perspectives']['by_action'].items()))
        self.assertEqual(c, previous)
        self.assertEqual(a['visible_record_ids'], ['request'])
        self.assertEqual(a['status'], 'DIFFERENTIATING_RECORDS')
        self.assertEqual(a['diagnostic_action_ids'], [a['prior_records']['request']['action_id']])
        self.assertEqual(a['contradictions'], {'approval':[], 'time':[], 'inaction':a['diagnostic_action_ids']})
        self.assertIn('party_a', a['goal_comparison']['question'])
        self.assertEqual(set(a['goal_comparison']['hypothesis_ids']), {'approval','time','inaction'})
        self.assertIsNone(a['goal_comparison']['selected_action'])
        self.assertEqual(a['benefit_flow_lead'], 'COST-REVIEW')
        self.assertIn('CHALLENGE.CONTEXT.TRACE_BENEFIT_FLOW', a['task_ids'])
        for field in ('actual_benefit','actual_motive','actual_knowledge','selected_hypothesis'):
            self.assertIsNone(a[field])
        effects = review['origin_removal_effects']
        self.assertEqual(set(effects), {'DEMO-REQUEST','DEMO-DELAY'})
        after = effects['DEMO-REQUEST']['changed_perspectives'][aid]
        self.assertEqual(after['diagnostic_action_ids'], [])
        self.assertEqual(after['contradictions']['inaction'], [])
        self.assertIn('CHALLENGE.CONTEXT.VERIFY_ACCESS.request', after['task_ids'])
        self.assertEqual(effects['DEMO-DELAY']['changed_perspectives'][aid]['status'], 'TARGET_UNRESOLVED')

    def test_no_fabricated_hypotheses_when_missing(self):
        c = sample()
        c.pop('actor_perspectives')
        a = view(c)
        self.assertEqual(a['status'], 'AWAITING_ALTERNATIVES')
        self.assertEqual(len(a['questions']), 3)
        self.assertFalse(a['proposed_hypotheses'])
        self.assertIn('CHALLENGE.CONTEXT.REQUEST_ALTERNATIVES', a['task_ids'])

    def test_exclude_later_text_and_other_private_views(self):
        c = sample()
        preds = c['actor_perspectives'][0]['hypotheses'][0]['predictions']
        for k in ('private','notice'):
            preds[k] = dict(relation='-', reason='excluded-private-text')
        a = view(c)
        self.assertNotIn('excluded-private-text', json.dumps(a))
        self.assertIn('DIFFERENT_OR_UNBOUND_ACTOR', a['excluded_records']['private'])
        self.assertIn('NOT_STRICTLY_PRIOR', a['excluded_records']['notice'])

    def test_ambiguous_form_and_group_level_refs(self):
        for bad in (1, {'request':False}, True, ['request',None]):
            c = sample()
            c['events'][1]['knowledge_record_refs'] = bad
            self.assertFalse(view(c)['visible_record_ids'])
        c = sample()
        c['knowledge_record_refs'] = c['events'][1].pop('knowledge_record_refs')
        self.assertFalse(view(c)['visible_record_ids'])
        c['events'][1]['knowledge_record_refs'] = 'request'
        self.assertEqual(view(c)['visible_record_ids'], ['request'])

    def test_same_day_and_formation_time_are_separate(self):
        for created in ('2025-01-04','2025-01-20','2024-12-31',None,'2025','9999-12-31T22:00:00Z'):
            c = sample()
            c['events'][0]['created_at'] = created
            self.assertFalse(view(c)['visible_record_ids'], created)
        c = sample()
        c['events'][0].update(time='2025-01-02T23:00:00+08:00',created_at='2025-01-02T08:30:00+08:00')
        self.assertFalse(view(c)['visible_record_ids'])
        c = sample()
        c['events'][1]['created_at'] = '2025-01-01'
        self.assertEqual(view(c)['status'], 'TARGET_UNRESOLVED')

    def test_document_date_separate_from_version_and_report(self):
        for stamp in ('date','created_at'):
            c = sample()
            c['documents'][0].update({stamp:'2025-01-05','version_id':'v1'})
            self.assertFalse(view(c)['visible_record_ids'])
        c = sample()
        c['events'][0].update(time='2025-01-02T20:00:00Z', created_at='2025-01-02T21:00:00Z')
        self.assertFalse(view(c)['visible_record_ids'])
        doc = c['documents'][0]
        doc['body'] = doc['body'].replace('01-02','01-03')
        self.assertEqual(view(c)['visible_record_ids'], ['request'])

    def test_cross_case_role_wrong_voice_and_incompatible_reports(self):
        for transform in (lambda s:'被告辩称：“'+s+'”',lambda s:s.replace('party_a','party_b'),
                          lambda s:s+'2025-01-02 party_a 原告未书面催办盖章授权并登记催办回执。'):
            c = sample()
            c['documents'][0]['body'] = transform(c['documents'][0]['body'])
            self.assertFalse(view(c)['diagnostic_action_ids'])
        c = sample()
        c['events'][0]['case_id'] = c['documents'][0]['case_id'] = 'OTHER'
        self.assertFalse(view(c)['visible_record_ids'])
        c = sample()
        c['events'][0]['description'] = c['events'][0]['description'].replace('原告','被告')
        c['documents'][0]['body'] = c['documents'][0]['body'].replace('原告','被告')
        self.assertFalse(view(c)['visible_record_ids'])

    def test_duplicates_and_identical_source_withdrawal(self):
        c = sample()
        c['events'].append(dict(c['events'][0], description='另一项行为'))
        self.assertFalse(view(c)['visible_record_ids'])
        c = sample()
        c['events'].append(dict(c['events'][1], description='另一项行为'))
        self.assertEqual(len(run(c)['actor_perspectives']['unbound_targets']),1)
        c = sample()
        c['documents'].append(dict(c['documents'][0], doc_id='DUP', source_root='DUP'))
        c['events'][0]['evidence_refs'].append('DUP')
        a = view(c)
        self.assertEqual(len(a['prior_records']['request']['anchors']),2)
        self.assertEqual(len(a['diagnostic_action_ids']),1)
        self.assertEqual(len(run(c)['origin_removal_effects']),2)

    def test_no_discriminator_for_equivalent_or_unknown_predictions(self):
        c = sample()
        hs = c['actor_perspectives'][0]['hypotheses']
        hs[1]['predictions']['request']['relation'] = '+'
        self.assertEqual(view(c)['status'], 'NOT_DISTINGUISHED')
        hs[0]['predictions']['request']['relation'] = '?'
        self.assertFalse(view(c)['diagnostic_action_ids'])
        hs[1]['id'] = hs[0]['id']
        with self.assertRaises(ValueError):
            run(c)

    def test_target_source_clock_and_qualified_prior(self):
        for stamp in ('created_at', 'date'):
            c = sample()
            c['documents'][1][stamp] = '2024-12-10'
            a = view(c)
            self.assertEqual(a['status'], 'TARGET_UNRESOLVED')
            self.assertFalse(a['diagnostic_action_ids'])
            self.assertIn('CHALLENGE.CONTEXT.CHECK_TARGET_DATE', a['task_ids'])
        for prefix in ('没有证据表明', '并无依据证明', '未见证据显示', '拟', '据称'):
            c = sample()
            for row, key in ((c['events'][0],'description'), (c['documents'][0],'body')):
                row[key] = row[key].replace('原告书面', '原告' + prefix + '书面')
            self.assertFalse(view(c)['visible_record_ids'])

    def test_different_ids_may_not_reuse_one_passage_with_opposite_predictions(self):
        c = sample()
        c['events'].append(dict(c['events'][0],id='copied'))
        c['events'][1]['knowledge_record_refs'].append('copied')
        for h in c['actor_perspectives'][0]['hypotheses']:
            original = h['predictions']['request']
            h['predictions']['copied'] = dict(original, relation={'+':'-', '-':'+', '?':'?'}[original['relation']])
        a = view(c)
        self.assertFalse(a['visible_record_ids'])
        for rid in ('request', 'copied'):
            self.assertIn('DUPLICATE_SOURCE_PASSAGE', a['excluded_records'][rid])
        self.assertFalse(any(a['contradictions'].values()))

    def test_export_escapes_inputs_and_keeps_reasons(self):
        c = sample()
        c['actor_perspectives'][0]['hypotheses'][0]['statement'] = '<script>alert(0)</script>'
        a = view(c)
        row = dict(actor_perspective=a, case=a['case_id'], actors=[a['actor_id']], event=a['as_of'],
                   created=None, record='UNKNOWN', original_source_ids=[], statement='演示',missing=[],evidence_handles=[],review_tasks=[])
        html = review_packet.report_html({'timeline':[row],'inventory':{}})
        self.assertIn('与解释冲突',html)
        self.assertIn('他人记录',html)
        self.assertNotIn('<script>',html)
        self.assertIn('&lt;script&gt;',html)
