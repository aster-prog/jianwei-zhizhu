import unittest
from test_actor_perspective import sample, view, run


def same_day():
    c = sample()
    c['events'][0].update(time='2025-01-02T02:00Z', created_at='2025-01-02T10:01+08:00')
    c['events'][1].update(time='2025-01-02T11:00+08:00', created_at='2025-01-02T11:01+08:00')
    c['documents'][0]['created_at'] = '2025-01-02T10:15+08:00'
    doc = c['documents'][1]
    doc['body'] = doc['body'].replace('01-04', '01-02')
    return c


class PerspectiveIntegrity(unittest.TestCase):
    def test_intra_day_before_and_cut(self):
        review = run(same_day())
        aid, item = next(iter(review['actor_perspectives']['by_action'].items()))
        self.assertEqual(item['visible_record_ids'], ['request'])
        self.assertEqual(item['prior_records']['request']['occurred_at'], '2025-01-02T10:00:00+08:00')
        self.assertEqual(item['status'], 'DIFFERENTIATING_RECORDS')
        cut = review['origin_removal_effects']['DEMO-REQUEST']['changed_perspectives'][aid]
        self.assertFalse(cut['visible_record_ids'])
        self.assertFalse(any(cut['contradictions'].values()))

    def test_prior_requires_resolution_on_each_clock(self):
        for stamp in ('2025-01-02', '2025-01-02T03:00Z', '2025-01-02T03:01Z'):
            for kind, i, field in [('events', 0, 'created_at'), ('documents', 0, 'created_at')]:
                c = same_day()
                c[kind][i][field] = stamp
                self.assertFalse(view(c)['visible_record_ids'], (kind, stamp))
        for i in (0, 1):
            c = same_day()
            c['events'][i]['time'] = '2025-01-02'
            self.assertFalse(view(c)['visible_record_ids'])

    def test_same_passage_on_reformatted_copy_not_two_opposing_records(self):
        c = sample()
        c['documents'].append(dict(c['documents'][0], doc_id='COPY',
                                    body='证据材料：另附清单。'+c['documents'][0]['body']))
        c['events'].append(dict(c['events'][0], id='copy', source_ref='COPY', evidence_refs=['COPY']))
        c['events'][1]['knowledge_record_refs'].append('copy')
        for h in c['actor_perspectives'][0]['hypotheses']:
            cell = h['predictions']['request']
            h['predictions']['copy'] = dict(cell, relation={'+':'-', '-':'+', '?':'?'}[cell['relation']])
        item = view(c)
        self.assertFalse(item['visible_record_ids'])
        self.assertFalse(any(item['contradictions'].values()))
        for rid in ('request', 'copy'):
            self.assertIn('DUPLICATE_SOURCE_PASSAGE', item['excluded_records'][rid])
        c['events'][-1]['description'] = '原告核对附件'
        c['documents'][-1]['body'] = '证据材料：2025-01-02 party_a 原告核对附件。'
        self.assertEqual(view(c)['visible_record_ids'], ['copy','request'])

    def test_target_cannot_be_its_own_prior(self):
        c = same_day()
        c['documents'][0].update(body=c['documents'][1]['body'], source_root='DEMO-DELAY')
        c['events'][0]['description'] = c['events'][1]['description']
        item = view(c)
        self.assertIn('DUPLICATE_SOURCE_PASSAGE', item['excluded_records']['request'])
        self.assertFalse(item['diagnostic_action_ids'])

    def test_governance_sort_uses_local_clock_without_rewriting_input(self):
        from governance_linker import build_parallel_review
        c = same_day()
        for e in c['events']:
            e.update(actor=e['actor_id'], kind='reliance')
        c['events'][0]['time'] = '2025-01-02T18:00+08:00'
        c['events'][1]['time'] = '2025-01-02T11:00Z'
        rows = build_parallel_review(c)['chronological_rows']
        self.assertEqual([r['event_id'] for r in rows], ['private','request','delay','notice'])
        self.assertEqual(rows[2]['time_precision'], 'DATETIME')
        self.assertEqual(rows[2]['time'], '2025-01-02T11:00Z')
