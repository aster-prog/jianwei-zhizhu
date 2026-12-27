"""Fixed synthetic controls. No private evidence or third-party prompts."""
import copy
import json
from pathlib import Path
import unittest

import authority_universe as authority
import constitutional_basis_graph as law
import machine_context_corpus as mc
import source_citation_review as citations
import xiantian_evidence_feedback as feedback
import xiantian_proposition_review as review

from test_xiantian_dynamic_balance import public

ROOT = Path(__file__).resolve().parents[1]


def fixture():
    return json.loads((ROOT / 'examples/synthetic-receipt.json').read_text(encoding='utf-8'))


def variant(kind):
    c = fixture()
    src = c['documents'][-1]
    body = src['body']
    if kind == 'person':
        src['body'] = body.replace('party_a', 'party_b')
    elif kind == 'denial':
        src['body'] = body.replace('收到', '未收到')
    elif kind == 'quote':
        src['body'] = '被告辩称：“' + body + '”'
    elif kind == 'missing':
        c['documents'].pop()
    elif kind in ('other', 'conflict', 'copy'):
        second = dict(src, doc_id='SECOND', source_root='SECOND')
        if kind == 'other':
            second['case_id'] = '（2025）甲01民初7号'
        if kind != 'copy':
            second['body'] = body.replace('收到', '未收到')
        c['events'][-1]['evidence_refs'].append('SECOND')
        c['documents'].append(second)
    elif kind != 'positive':
        raise ValueError(kind)
    return c


EXPECTED = {
    'positive': ('SUPPORT_ONLY', 'RECORD_CONDITIONS_MET'),
    'denial': ('COUNTER_ONLY', 'BLOCKED_BY_RECORD'),
    'person': ('UNKNOWN', 'UNKNOWN'),
    'quote': ('UNKNOWN', 'UNKNOWN'),
    'missing': ('UNKNOWN', 'UNKNOWN'),
    'other': ('SUPPORT_ONLY', 'RECORD_CONDITIONS_MET'),
    'conflict': ('CONFLICT', 'CONFLICT'),
    'copy': ('SUPPORT_ONLY', 'RECORD_CONDITIONS_MET'),
}


def summary(d):
    t = d['claimant_terminal_delivery']
    x = t['xiantian_dynamic_conduction']
    p = x['dependency_weight_contract']['proposition_review']
    by_id = {r['record_id']: r for r in p['by_action'].values()}
    rec = by_id['receipt']
    model = next((m for m in x['models']
                  if m['definition']['scope'].get('review_kind') == 'DOCUMENT_RECEIPT'), None)
    actual = model['states'][0]['provider_outputs'][feedback.SOURCE]['options'] if model else []
    bound = model['definition']['downstream_route_bindings'] if model else []
    links = {b['branch_id']: b['evidence_basis']['record_reviews']
             for b in t['downstream_branch_basis']['branch_basis']}
    return {'record': rec['state'], 'tasks': rec['review_windows']['option_ids'],
            'primary_rule': p['rules']['receipt-check']['state'],
            'exception_rule': p['rules']['exception-check']['state'],
            'unchanged': [by_id[k]['state'] for k in ('synthetic-a', 'synthetic-b')],
            'task_changes': rec['hypothetical_removals'], 'clusters': len(rec['group_members']),
            'options': [o['option_id'] for o in actual], 'route_count': len(bound),
            'verified_route_count': sum(any(q['action_id'] == rec['action_id'] and
                                         q['state'] == rec['state'] and
                                         q['task_ids'] == rec['review_windows']['option_ids']
                                         for q in links[b['branch_id']]) for b in bound),
            'effect': rec['timely_service_established'], 'pending': rec['pending']}


class PublicRecordReview(unittest.TestCase):
    def test_single_change_controls(self):
        for kind, (expected, rule) in EXPECTED.items():
            with self.subTest(kind=kind):
                row = summary(public(variant(kind)))
                self.assertEqual((row['record'], row['primary_rule']), (expected, rule))
                self.assertEqual(row['unchanged'], ['SUPPORT_ONLY', 'SUPPORT_ONLY'])
                self.assertIsNone(row['effect'])
                self.assertEqual(row['verified_route_count'], row['route_count'])
                if expected == 'SUPPORT_ONLY':
                    self.assertEqual(row['exception_rule'], 'UNKNOWN')
                    self.assertIn('COMPARE_PRIMARY_RECORD', row['options'])
                    self.assertNotIn('COMPARE_COUNTER_RECORD', row['options'])
                    self.assertGreater(row['route_count'], 0)
                    self.assertEqual(row['clusters'], 1)
                    delta = row['task_changes'][0]['delta']
                    self.assertEqual(delta['zero_meaning'], 'EQUAL_COUNT_REPLACEMENT_NOT_NO_CHANGE')
                    self.assertEqual(delta['gained_option_ids'], ['OBTAIN_MATCHED_ORIGINAL'])
                if kind == 'denial':
                    self.assertIn('COMPARE_COUNTER_RECORD', row['options'])
                    self.assertNotIn('COMPARE_PRIMARY_RECORD', row['options'])
                if kind == 'conflict':
                    self.assertEqual(row['clusters'], 2)
                    self.assertEqual([q['delta']['signed_delta'] for q in row['task_changes']], [-1, -1])
                if expected == 'UNKNOWN':
                    self.assertFalse(row['task_changes'])
                    self.assertFalse({'COMPARE_PRIMARY_RECORD', 'COMPARE_COUNTER_RECORD'} & set(row['options']))
                if kind == 'other':
                    self.assertIn('SOURCE_CASE_MISMATCH:SECOND', row['pending'])


class ExactSourceUnits(unittest.TestCase):
    def _inspect(self, body):
        c = fixture()
        sid = c['documents'][-1]
        sid['body'] = body
        src = mc.build([sid])['sources'][0]
        description = c['events'][-1]['description']
        return review.compare_source(src, {'original_human_context': description}, 'party_a',
                                     review.parse(description), '2025-01-03')[0]

    def test_exact_anchor_and_character_diff(self):
        body = fixture()['documents'][-1]['body']
        rows = self._inspect(body + '\n' + body.replace('收到', '未收到'))
        self.assertEqual([r['status'] for r in rows], [review.POS, review.NEG])
        self.assertTrue(any(op[0] == 'insert' for op in rows[1]['difference_ranges']))
        for row in rows:
            a = row['source_anchor']
            full = body + '\n' + body.replace('收到', '未收到')
            self.assertEqual(full[a['start']:a['end']], a['exact'])
            self.assertEqual(full.encode()[a['utf8_byte_start']:a['utf8_byte_end']].decode(), a['exact'])

    def test_negative_collisions_cannot_be_repaired_by_similarity(self):
        body = fixture()['documents'][-1]['body']
        for change in ('原告并非未收到','原告可能收到','被告收到','原告签收','原告未必收到'):
            with self.subTest(change=change):
                self.assertTrue(all(r['status'] not in (review.POS, review.NEG)
                                    for r in self._inspect(body.replace('原告收到', change))))
        for altered in (body.replace('T-1','T-2'), body.replace('1月4日','1月5日'),
                        body.replace('01-03','01-04'), '证据材料：“前句。\n'+body+'”',
                        body.replace('01-03', '01-32'), body.replace('收到', '是否收到')):
            self.assertTrue(all(r['status'] not in (review.POS, review.NEG) for r in self._inspect(altered)))

    def test_cluster_transitivity_case_separation_and_stability(self):
        src = fixture()['documents'][-1]
        a = dict(src, doc_id='A', source_root='R')
        b = dict(src, doc_id='B', source_root='R', body='不同版本')
        c = dict(b, doc_id='C', source_root='Q')
        d = dict(c, doc_id='D', case_id='另案')
        e = dict(c, doc_id='E', source_root='F', body='附件')
        sources = mc.build([a,b,c,d,e])['sources']
        sources[-1]['intake_parent_doc_id'] = 'B'
        clusters = review.groups(sources)
        self.assertEqual(clusters, {'A':'A', 'B':'A', 'C':'A', 'D':'D', 'E':'A'})
        self.assertEqual(clusters, review.groups(list(reversed(sources))))

    def test_minimal_cut_and_slot_substitution(self):
        signs = {'r':[review.POS,review.NEG], 'q':[review.POS]}
        data = dict(group_polarities=signs, group_members={'r':['A','B'],'q':['C']},
                    action_id='a', actor_id='b')
        baseline = copy.deepcopy(data)
        r = review._weigh(data, '0'*64)
        self.assertEqual(r['same_origin_conflicts'], ['r'])
        self.assertEqual(r['minimal_cuts_by_sign']['support'], ['q','r'])
        self.assertEqual([q['remaining_state'] for q in r['hypothetical_removals']],
                         ['CONFLICT','UNKNOWN','SUPPORT_ONLY'])
        self.assertIsNone(r['evidence_strength'])
        self.assertEqual(data, baseline)

    def test_only_declared_and_unambiguous_rules(self):
        rules = [{'id':'R','case_id':'K','premises':['A']}]
        rows = {'a': dict(case_id='K', record_id='A', state='SUPPORT_ONLY')}
        self.assertEqual(review.evaluate_rules(rows, rules)['R']['state'], 'UNKNOWN')
        rules[0]['exceptions'] = ['E']
        rows['b'] = dict(case_id='OTHER', record_id='E', state='COUNTER_ONLY')
        self.assertEqual(review.evaluate_rules(rows, rules)['R']['state'], 'UNKNOWN')
        rows['b']['case_id'] = 'K'
        self.assertEqual(review.evaluate_rules(rows, rules)['R']['state'], 'RECORD_CONDITIONS_MET')
        rows['b']['state'] = 'SUPPORT_ONLY'
        self.assertEqual(review.evaluate_rules(rows, rules)['R']['state'], 'BLOCKED_BY_RECORD')
        rows['c'] = dict(rows['b'])
        self.assertEqual(review.evaluate_rules(rows, rules)['R']['state'], 'UNKNOWN')
        with self.assertRaises(ValueError):
            review.evaluate_rules(rows, rules + rules)
        with self.assertRaises(ValueError):
            review.evaluate_rules(rows, [dict(rules[0], exceptions=['A'])])

    def test_cross_action_propagation_has_no_unrelated_rule_effect(self):
        rows = {}
        for k,group in [('A','common'), ('B','common'), ('C','other')]:
            rows[k] = dict(case_id='case', record_id=k, state='SUPPORT_ONLY',
                           hypothetical_removals=[dict(remove_origin_groups=[group],remaining_state='UNKNOWN')])
        rules=[dict(id='first',case_id='case',premises=['A','B'],exceptions=[]),
               dict(id='second',case_id='case',premises=['C'],exceptions=[])]
        before = copy.deepcopy(rows)
        effects = review.propagation(rows, rules, review.evaluate_rules(rows, rules))
        self.assertEqual(effects['common']['changed_action_states'], {'A':'UNKNOWN','B':'UNKNOWN'})
        self.assertEqual(effects['common']['reevaluated_rule_ids'], ['first'])
        self.assertEqual(effects['common']['changed_rule_states']['first']['after'], 'UNKNOWN')
        self.assertEqual(rows, before)

    def test_underspecified_and_late_receipts(self):
        self.assertEqual(review.missing_keys(review.parse('原告收到传票')), ['DOCUMENT_NUMBER', 'HEARING_DATE'])
        self.assertIsNone(review.parse('原告收到编号为T-1的2025年2月31日开庭传票'))
        t = review.parse('原告收到编号为T-1的2025年1月4日开庭的传票')
        self.assertEqual((t['number'],t['hearing']), ('T-1','2025-01-04'))
        action = dict(action_id='X',record_id='X',case_id='K',source_record_digest='H',occurred_at='2025-01-05')
        r = review.register(action,'A',t['kind'],t,[],[],[],{},'E')
        self.assertEqual(r['days_from_declared_event_to_hearing'], -1)
        self.assertIsNone(r['timely_service_established'])


class SourceCitations(unittest.TestCase):
    def test_compound_numbers_never_fall_back(self):
        self.assertEqual(law._article_mentions('第2条之一、第2条之三、第三条之一'), ['2-1','2-3','3-1'])
        self.assertEqual(law._article_mentions('第2条之、第0条、第2条之零、第3、5–6条'), ['3','5','6'])
        self.assertIsNone(law.article_key('0-2'))
        self.assertIsNone(law.article_key('第0条'))
        self.assertEqual(law.article_key('第二条之一'), '2-1')

    def test_half_open_windows_and_overlap(self):
        v=[dict(version_id='past',effective_from='2022-01-01',effective_until_exclusive='2025-01-01'),
           dict(version_id='new',effective_from='2025-01-01'), dict(version_id='future',effective_from='2027-01-01'),
           dict(version_id='unknown')]
        tree=citations.version_windows(v)
        def matches(day):
            return {i.data for i in tree.at(law._date(day).toordinal())}
        self.assertEqual(matches('2024-12-31'), {'past'})
        self.assertEqual(matches('2025-01-01'), {'new'})
        self.assertEqual(matches('2027-01-01'), {'new','future'})

    def test_titles_article_subdivision_quote_scope_and_time_stay_separate(self):
        c=fixture()
        src=c['documents'][0]
        src['body']='被告辩称：“依据《中华人民共和国宪法》第2条之一第1款第（三）项。”\n《虚构规范》第一条。'
        inputs={'a':dict(case_id=c['case_id'],occurred_at='2017-01-01',evidence_refs=[src['doc_id']]),
                'b':dict(case_id='other',occurred_at='2025-01-01',evidence_refs=[src['doc_id']])}
        r=citations.review_citations(law.Lookup(law.catalog()),mc.build([src]),inputs,[])
        a,b=r['mentions']
        self.assertFalse(r['source_text_triggers_fetch'])
        self.assertEqual((a['article_key'],a['paragraph'],a['item']),('2-1','第1款','第（三）项'))
        self.assertEqual(a['anchor']['section'],'quoted')
        self.assertIsNone(a['proposition_entailed'])
        self.assertEqual([q['action_id'] for q in a['action_checks']],['a'])
        self.assertFalse(a['action_checks'][0]['versions'][0]['in_recorded_window'])
        self.assertFalse(b['candidate_instruments'])

    def test_receipt_rehash_detects_even_one_character(self):
        import hashlib
        lookup=law.Lookup(copy.deepcopy(law.catalog()))
        v=lookup.versions['INST:001'][0]
        anchor=v['articles'][0]
        value='合成条文'
        digest=lambda s:hashlib.sha256(s.encode()).hexdigest()
        anchor['article_sha256']=digest(value)
        req=dict(instrument_id=v['instrument_id'], article_key=law.article_key(anchor['article_id']),
                 occurrence_date='2024-01-02',version_id=v['version_id'])
        rec=dict(article_text=value,article_id=anchor['article_id'],occurrence_date=req['occurrence_date'],
                 article_sha256=digest(value),official_record_url=v['official_url'],original_sha256=v['raw_sha256'])
        q=dict(request=req,result=dict(version_id=v['version_id'],actual_official_article_receipt=rec,official_url=v['official_url']))
        self.assertEqual(citations._audit_receipt(lookup,q)['status'],'EXACT_DIGEST')
        rec['article_text']+='甲'
        self.assertEqual(citations._audit_receipt(lookup,q)['status'],'IDENTITY_MISMATCH')
        rec['article_sha256']=digest(rec['article_text'])
        self.assertEqual(citations._audit_receipt(lookup,q)['status'],'TEXT_CHANGED_REVIEW')

    def test_equivalent_queries_coalesced_unrelated_dates_separate(self):
        from unittest.mock import patch
        case={'official_law_fetch_mode':'LIVE_LIMITED','constitutional_article_requests':[
            dict(instrument_id='INST:001',article_id=a,occurrence_date=d) for a,d in
            [('第三条','2025-01-01'),('第3条','2025-01-01'),('第三条','2025-01-02'),('第3条之一','2025-01-01')]]}
        with patch.object(law,'resolve_registered_article',return_value={'retrieval_status':'PENDING'}) as resolver:
            out=law._requested_receipts(case,law.Lookup(law.catalog()),True,None)
        self.assertEqual((len(out),resolver.call_count),(4,3))

    def test_200_error_page_is_not_official_text(self):
        with self.assertRaises(ValueError):
            authority._official_html_content('<html><title>503 Service unavailable</title>第二条 合成</html>'.encode())


class DocumentRevisions(unittest.TestCase):
    @staticmethod
    def _doc(body):
        import io,zipfile
        from docx_views import W
        f=io.BytesIO()
        with zipfile.ZipFile(f,'w') as z:
            z.writestr('word/document.xml',f'<w:document xmlns:w="{W}"><w:body><w:p>{body}</w:p></w:body></w:document>')
        return f.getvalue()

    def test_original_views_no_automatic_acceptance_or_law_receipt(self):
        import machine_document_intake as intake
        raw=self._doc('<w:r><w:t>第二条 合成数值</w:t></w:r>'
                      '<w:del w:id="8" w:author="A"><w:r><w:delText>100</w:delText></w:r></w:del>'
                      '<w:ins w:id="9" w:author="B"><w:r><w:t>900</w:t></w:r></w:ins>')
        item=intake.prepare(dict(doc_id='SYN-WORD',file_name='test.docx',raw_bytes=raw))
        rec=item['_raw_machine_receipt']
        views=rec['docx_views']
        self.assertEqual(views['reject_view'],['第二条 合成数值100'])
        self.assertEqual(views['accept_view'],['第二条 合成数值900'])
        self.assertEqual([r['author'] for r in views['revisions']],['A','B'])
        self.assertTrue(views['changed_character_ranges'])
        self.assertFalse(rec['full_document_machine_gate_pass'])
        self.assertEqual(item['body'],'')
        self.assertFalse(mc.build([item])['search_open'])
        with self.assertRaises(ValueError):
            authority._docx_article(raw,'第二条')
        views['accept_view'][0]='tampered'
        self.assertIn('RAW_MACHINE_RECEIPT_MISSING_OR_CHANGED',intake.checked_receipt(item,[])[1])

    def test_unreadable_or_over_budget_does_not_open(self):
        from docx_views import inspect_original, read_views
        self.assertIn('DOCX_UNREADABLE_OR_LIMIT',inspect_original(b'broken')['issues'])
        with self.assertRaises(ValueError):
            read_views(self._doc('<w:r><w:t>x</w:t></w:r>'),limit=3)
