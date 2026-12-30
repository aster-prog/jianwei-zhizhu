from copy import deepcopy
import unittest
from test_actor_perspective import sample, view
from test_perspective_integrity import same_day
from actor_perspective import _before, _order, _clock


class SourceClockScope(unittest.TestCase):
    def test_late_source(self):
        for field in ('signed_at','issued_at','received_at','served_at','published_at','available_at'):
            c=sample()
            c['documents'][0][field]='2025-02-01'
            before=deepcopy(c)
            result=view(c)
            self.assertFalse(result['visible_record_ids'],field)
            self.assertIsNone(result['actual_knowledge'])
            self.assertEqual(c,before)

    def test_unresolved_retrospective_statement(self):
        c=sample()
        d=c['documents'][0]
        d['body']+='\n本院认为：合成段落。\n判决如下：合成段落。'
        self.assertFalse(view(c)['visible_record_ids'])
        d.update(issued_at='2025-01-02',received_at='2025-01-03')
        self.assertEqual(view(c)['visible_record_ids'],['request'])
        d.update(received_at='2025-01-01')
        self.assertIn('SOURCE_VERSION_TIME_CONFLICT',view(c)['excluded_records']['request'])

    def test_precision(self):
        c=same_day()
        c['events'][1]['time']='2025-01-02T10:59:30+08:00'
        for stamp,ok in [('10:59',False),('10:59:00',True),('10:59:30',False),('10:59:59',False),('10:58',True)]:
            c['documents'][0]['received_at']='2025-01-02T'+stamp+'+08:00'
            self.assertEqual(bool(view(c)['visible_record_ids']),ok,stamp)

    def test_overlap_does_not_establish_reversal(self):
        a='2025-02-14T10:59+08:00'
        b='2025-02-14T02:59:30Z'
        self.assertFalse(_before(a,b))
        self.assertFalse(_before(b,a))
        self.assertTrue(_order(b,a))
        self.assertTrue(_order(a,b))
        self.assertTrue(_before(a,'2025-02-14T03:00Z'))

    def test_unusable_zone(self):
        for z in ('+07:60','+07:99','-07:77','+24:00'):
            self.assertIsNone(_clock('2025-01-02T10:59:00'+z))
