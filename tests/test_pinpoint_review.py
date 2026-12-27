"""Synthetic references only. No external authority or factual claims."""
import copy
import json
import unittest

import machine_context_corpus as mc
import pinpoint_review as pp


def doc(name, body, case='local', **kwargs):
    return dict(doc_id=name, case_id=case, body=body, **kwargs)


def run(*docs):
    manifest = mc.build(docs)
    assert manifest['search_open']
    out = pp.build(manifest)
    assert json.loads(json.dumps(out)) == out
    return out


class Pinpoint(unittest.TestCase):
    def test_caption_reporter_pages_and_local_id(self):
        title = 'Doe v. North, Inc., 123 F.3d 456, 460–62 (9th Cir. 2002)'
        text = '合成📚 See ' + title + '. Id. at 465.\fId. at 465.'
        out = run(doc('A', text))
        full, same, other = out['citations']
        self.assertEqual(full['source']['exact_hit'], title)
        self.assertEqual(full['right'], 'North, Inc.')
        self.assertEqual(full['source']['page_number'], 1)
        self.assertEqual(full['pin'], '460')
        self.assertEqual(same['antecedent_index'], 0)
        self.assertEqual(other['status'], 'ORPHAN_ID')
        for c in out['citations']:
            r = c['source']
            self.assertEqual(text.encode()[r['utf8_byte_start']:r['utf8_byte_end']].decode(), r['exact_hit'])
        self.assertIsNone(out['authenticity'])
        self.assertIsNone(out['legal_applicability'])

    def test_orphan_id_unsupported_format_and_inverted_pin(self):
        out = run(doc('A', 'Id. at 12.\nFoo v. Bar, 12 FAKE. 456 (2010).\n'
                         'Foo v. Bar, 3 U.S. 54, 50 (2010).\nId. at 0.'))
        self.assertEqual([r['status'] for r in out['citations']], ['ORPHAN_ID'])
        self.assertTrue({'INCONSISTENT_REPORTER_PAGES', 'UNSUPPORTED_NAMED_FORM', 'UNPARSED_ID'}
                        <= {x['reason'] for x in out['warnings']})

    def test_caption_identity_no_company_or_case_substitution(self):
        same = 'Doe v. North LLC, 123 U.S. 450 (2001). Id. at 451.'
        altered = same.replace('LLC', 'Inc.')
        out = run(doc('A', same + '\f' + altered), doc('B', same, 'elsewhere', page_count=1, read_page_count=1))
        self.assertEqual([c['status'] for c in out['citations']], ['CONFLICTING_IDENTITY',
            'CONFLICTING_ANTECEDENT'] * 2 + ['FORMAT_ONLY', 'ADJACENT_NAMED_CANDIDATE'])
        self.assertNotIn('antecedent_index', out['citations'][1])

    def test_bates_exact_case_width_sequence_and_quoted_words(self):
        filing = doc('brief', '“付款已获准” (Bates ACME-000001–02)\n'
                    '“付款已批准” (Bates ACME-000001)\n参见 ACME000001、ACME-00001、ACME-000002-04。')
        record = doc('record', 'ACME-000001\n付款已批准\f附件\nACME-000002')
        other = doc('other', 'ACME-000001\n付款已获准', 'unrelated', page_count=1, read_page_count=1)
        out = run(filing, record, other)
        a, b, c, d, e = out['bates'][:5]
        self.assertEqual(a['status'], 'SAME_CASE_PAGE_CANDIDATE')
        self.assertEqual(a['quotation_status'], 'NO_VERBATIM_MATCH')
        self.assertNotIn('quoted_location', a)
        self.assertEqual(b['quotation_status'], 'LITERAL_ONLY')
        hit = b['quoted_location']
        self.assertEqual(record['body'][hit['start']:hit['end']], '付款已批准')
        self.assertEqual([c['status'], d['status'], e['status']], ['MISSING_EXACT_PAGE_LABEL'] * 3)

    def test_bates_duplicate_unpaged_cross_case_and_discontinuous_labels(self):
        filing = doc('brief', 'See EXH000001; EXH000002; EXH000003–04; EXH000004–01.')
        pages = doc('pages', 'EXH000001\nA\fEXH000001\nB\fEXH000004\nC\fEXH000003\nD')
        out = run(filing, pages, doc('unknown', 'EXH000002\nnot paginated'), doc('other', 'EXH000002\nX\fY', 'Other'))
        self.assertEqual([t['status'] for t in out['bates'][:4]], ['AMBIGUOUS_LABEL',
                         'MISSING_EXACT_PAGE_LABEL', 'PAGE_SEQUENCE_REQUIRES_REVIEW', 'INCONSISTENT_RANGE'])

    def test_speaker_in_a_quotation_does_not_establish_source_identity(self):
        filing = doc('brief', '“本院查明” (Bates EXH00001)')
        record = doc('record', 'EXH00001\n证人：其称“本院查明”。\f附件')
        out = run(filing, record)
        target = out['bates'][0]['quoted_location']
        self.assertEqual(target['speaker_marker'], '证人')
        self.assertTrue(target['inside_quotation'])
        self.assertIsNone(out['speaker_or_party_identity_verified'])
        self.assertIsNone(out['quotation_entails_claim'])

    def test_gate_and_source_replay(self):
        manifest = mc.build([doc('A', 'Id. at 11.', body_complete=False)])
        self.assertFalse(pp.build(manifest)['citations'])
        forged = copy.deepcopy(manifest)
        forged['search_open'] = True
        with self.assertRaisesRegex(ValueError, 'CORPUS_DRIFT'):
            pp.build(forged)
        empty = run(doc('B', '无匹配项'))
        self.assertEqual(empty['citations'] + empty['bates'] + empty['warnings'], [])
