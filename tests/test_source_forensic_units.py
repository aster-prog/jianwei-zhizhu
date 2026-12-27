"""Synthetic only. Compare supplied layers without certifying a fact or document."""
import base64
import copy
import json
from pathlib import Path
import sys
import unittest

import jsonschema

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import live_engine as live
import machine_context_corpus as mc
import source_forensic_units as forensic
import xiantian_proposition_review as review
from test_machine_original_intake import native, rec, fitz, scanned
import test_record_review


def doc(did, body, **more):
    row = dict(doc_id=did, case_id='CASE', source_root='SYN', version_id=did, body=body)
    row.update(more)
    return row


def context(documents):
    result = {'origin_master_action_ledger': {'actions': [
        {'action_id': 'A', 'case_id': 'CASE', 'source_record_digest': 'H',
         'evidence_refs': [d['doc_id'] for d in documents]}]}}
    return result, {'machine_context_intake': mc.build(documents)}


def locate(t, text, index=0):
    src = t['machine_context_intake']['sources'][index]
    field = src['machine_fields'][0]
    start = field['exact_supplied_text'].index(text)
    return mc.capsule(src, field, start, start+len(text))


class Versions(unittest.TestCase):
    def test_identical_text_changes_roles_repetition_and_cell_edits(self):
        a = doc('V1', '本院查明：\n甲未收款。\n原告诉称：\n乙承认收款。\n收据原件。\n收据原件。',
                tables=[{'rows': [['金额', 200]]}])
        b = doc('V2', '本院查明：\n乙承认收款。\n原告诉称：\n甲未收款。\n收据原件。\n收据复印件。',
                tables=[{'rows': [['金额', 250]]}])
        r, t = context([a, b])
        before = copy.deepcopy(t)
        units = forensic.build(r, t)
        self.assertEqual(before, t)
        self.assertEqual(units, forensic.build(r, t))
        pair, = units['version_comparisons']
        body, cell = pair['field_differences']
        counts = [p['status'] for p in body['paragraph_changes']]
        self.assertEqual(counts.count('CONTEXT_MOVED'), 2)
        self.assertEqual(counts.count('AMBIGUOUS_MULTIPLICITY'), 1)
        self.assertEqual(counts.count('ADD'), 1)
        self.assertEqual(cell['field'], 'tables[0].rows[0].cells[1]')
        self.assertTrue(cell['edits'])
        self.assertEqual(pair['layers']['raw_sha256'], 'UNKNOWN')
        self.assertIsNone(pair['tampering_established'])

    def test_anchor_moved_disappeared_duplicated_wrong_actor_and_cross_page(self):
        quote = '甲未收款。'
        for after, status in [('本院查明：\n甲已收款。', 'QUOTE_MISSING'),
                              ('本院查明：\n甲未收款。甲未收款。', 'AMBIGUOUS_MULTIPLICITY'),
                              ('被告辩称：\n甲未收款。', 'CONTEXT_MOVED'),
                              ('本院查明：\n“甲未收款。”', 'CONTEXT_MOVED'),
                              ('本院查明：\n甲未收款。', 'POSITION_MOVED')]:
            with self.subTest(after=after):
                before = '本院查明：\n甲未收款。'
                cut = before.index('收')
                pages = [dict(page_number=i, start=x, end=y, text=before[x:y]) for i, x, y in
                         [(1, 0, cut), (2, cut, len(before))]]
                a, b = doc('OLD', before, pages=pages, page_count=2), doc('NEW', after)
                r, t = context([a, b])
                cap = locate(t, quote)
                t['constitutional_authority_reverse'] = {'source_citation_reviews': {'mentions': [
                    {'anchor': cap, 'action_checks': [{'action_id': 'A', 'versions': []}]}]}}
                out = forensic.build(r, t)
                row = out['by_action']['A']
                hit = out['anchors'][row['anchor_ids'][0]]
                self.assertEqual(hit['original_page_numbers'], [1, 2])
                self.assertEqual(hit['utf8_byte_start'], len(before[:before.index('甲')].encode()))
                self.assertEqual(hit['version_checks'][0]['status'], status)
                self.assertIn('REVIEW_ANCHOR_MOVEMENT', row['review_tasks'])
                self.assertIn('CHECK_CITATION_VERSION', row['review_tasks'])
                self.assertEqual(hit['doc_id'], 'OLD')
                cap['exact_hit'] = '虚构内容'
                bad = forensic.build(r, t)['by_action']['A']
                self.assertFalse(bad['anchor_ids'])
                self.assertIn('RECHECK_CITATION_LOCATION', bad['review_tasks'])

    def test_no_cross_case_or_undated_family_join(self):
        a = doc('A', '同一文本。')
        for other in [doc('B', '同一文本。', case_id='OTHER'), doc('B', '旧', version_id='A'),
                      doc('B', '旧', version_id=None, date='2026-02-01')]:
            out = forensic.build(*context([a, other]))
            self.assertFalse(out['version_comparisons'])
            if other['case_id'] == 'OTHER':
                self.assertEqual(out['by_action']['A']['unresolved_doc_ids'], ['B'])
                self.assertEqual(out['coverage']['possible_origin_groups'], 2)
            else:
                self.assertIn('DISAMBIGUATE_VERSION_AND_CONTAINER', out['by_action']['A']['review_tasks'])

    @unittest.skipIf(fitz is None, 'optional PDF adapter not installed')
    def test_pdf_same_render_and_text_with_different_original_bytes(self):
        docs = [mc.prepare_raw_item(rec(native(metadata=did), did, version_id=did, case_id='K',
                                        source_root='PDF')) for did in ('OLD', 'NEW')]
        u = forensic.inventory(mc.build(docs))
        self.assertTrue(u['source_gate_open'])
        self.assertEqual(u['coverage']['pages_with_render'], 4)
        layers = u['version_comparisons'][0]['layers']
        self.assertEqual(layers['raw_sha256'], 'DIFFERENT')
        self.assertEqual(layers['render_sha256'], 'SAME')
        self.assertEqual(layers['native_sha256'], 'SAME')
        self.assertEqual(layers['ocr_candidate_sha256'], 'UNKNOWN')

    @unittest.skipIf(fitz is None, 'optional PDF adapter not installed')
    def test_actual_attachment_backlink_and_mixed_page_separation(self):
        case = {'documents': [rec(native(attachment=True))]}
        _, manifest = live._dossier_prepare(case, allow_blocked_delivery=True)
        units = forensic.inventory(manifest['machine_context_intake'])
        parent, child = units['by_document'].values()
        self.assertEqual(child['parent_receipt']['byte_link'], 'EXACT')
        self.assertEqual(child['raw_sha256'], parent['embedded_children'][0]['raw_sha256'])
        with mc._RAW.extraction_epoch():
            document = mc.prepare_raw_item(rec(scanned(mixed=True)))
            closed = forensic.inventory(mc.build([document]))
        page = closed['by_document']['SYN-NATIVE']['pages'][0]
        self.assertFalse(closed['source_gate_open'])
        self.assertTrue(page['native_sha256'])
        self.assertTrue(page['render_sha256'])
        if page['ocr_candidate_sha256']:
            self.assertIn(page['native_ocr_relation'], ('SAME', 'DIFFERENT'))
        else:
            self.assertEqual(page['native_ocr_relation'], 'UNKNOWN')

    def test_closed_word_revisions_inventory_does_not_open_gate(self):
        def word(did, value):
            xml = ('<w:del w:id="1"><w:r><w:delText>100</w:delText></w:r></w:del>'
                   f'<w:ins w:id="2"><w:r><w:t>{value}</w:t></w:r></w:ins>')
            raw = base64.b64encode(test_record_review.DocumentRevisions._doc(xml)).decode('ascii')
            return doc(did, '', file_name=did+'.docx', file_content_base64=raw)
        case = {'documents': [word('OLD', '200'), word('NEW', '210')]}
        result = live.run_unified_case(case)
        terminal = result['claimant_terminal_delivery']
        jsonschema.validate(terminal, json.loads((ROOT/'contracts/machine-context-blocked.schema.json').read_text()))
        units = terminal['source_forensic_inventory']
        self.assertFalse(units['source_gate_open'])
        self.assertNotIn('by_action', units)
        self.assertNotIn('origin_master_action_ledger', result)
        self.assertTrue(units['by_document']['OLD']['word_views']['edits'])
        pair, = units['version_comparisons']
        self.assertEqual(pair['changed_word_parts'], ['word/document.xml'])
        self.assertEqual(pair['layers']['accept_sha256'], 'DIFFERENT')
        self.assertEqual(pair['layers']['reject_sha256'], 'SAME')
        with self.assertRaises(AssertionError):
            forensic.build(result, terminal)
        units['source_gate_open'] = 0
        with self.assertRaises(AssertionError):
            live.validate_machine_context_blocked(case, result)
        units['source_gate_open'] = False
        pair['changed_word_parts'].clear()
        with self.assertRaises(AssertionError):
            live.validate_machine_context_blocked(case, result)

    def test_partial_projection_keeps_blocked_views_outside_calculation(self):
        good, bad = doc('X', '正文'), doc('Y', '缺页', body_complete=False)
        _, _, active, scope = live._candidate_machine_scope({'documents': [good, bad]})
        self.assertEqual(active['source_occurrence_ids'], ['X'])
        full = scope['full_source_forensic_inventory']
        self.assertEqual(set(full['by_document']), {'X','Y'})
        self.assertFalse(full['source_gate_open'])
        self.assertNotIn('by_action', full)
        self.assertIn('RESOLVE_SOURCE_COVERAGE', full['by_document']['Y']['review_tasks'])


class LineageAndConflict(unittest.TestCase):
    def test_documentary_wrappers_replay_exactly_and_reject_conflicting_context(self):
        import documentary_source_conduction as documentary
        import user_decision_delivery as delivery
        r, t = context([doc('D', '裁定如下：合成文书。')])
        corpus = t['machine_context_intake']
        src = corpus['sources'][0]
        field = src['machine_fields'][0]
        anchor = documentary.span(src, field, list(range(len(field['exact_supplied_text']))), 5, 9)
        def replay(outer):
            refs = delivery._machine_refs(corpus, [], outer, [], [], [])
            t['user_decision_delivery'] = {'branches': [{'machine_context_evidence_refs': refs}]}
            return refs['exact_context_hits'], forensic.build(r, t)['coverage']
        for outer in (anchor, {k:v for k,v in anchor.items() if k != 'source_context'}):
            hits, coverage = replay(outer)
            self.assertEqual(hits[0]['exact_hit'], '合成文书')
            self.assertEqual(hits[0]['section'], 'result')
            self.assertEqual(coverage['unresolved_branch_hit_count'], 0)
        for outer in (dict(anchor, exact='虚构'), dict(anchor, start=0),
                      dict(anchor, source_context=dict(anchor['source_context'], speaker_role='伪造'))):
            hits, coverage = replay(outer)
            self.assertFalse(hits)
            self.assertEqual(coverage['unresolved_branch_hit_count'], 1)

    def test_date_review_keeps_action_ids_distinct_and_requires_original_binding(self):
        r, t = context([doc('ONE', '报告一：2025-01-02', source_root='ONE'),
                        doc('TWO', '报告二：2025-01-03', source_root='TWO')])
        actions, rows = [], []
        for i, (did, day) in enumerate([('ONE', '2025-01-02'), ('TWO', '2025-01-03')]):
            actions.append({'case_id': 'CASE', 'action_id': did, 'source_record_digest': did,
                            'evidence_refs': [did]})
            rows.append({'original_action_id': did, 'original_action_digest': did,
                         'reported_date': day, 'source_anchor': locate(t, day, i)})
        r['origin_master_action_ledger']['actions'] = actions
        r['documentary_source_review'] = {'document_source_reports': rows, 'date_variant_review_paths': [
            {'review_id': 'R', 'original_source_reports': rows, 'reported_event_scope': ['CASE', 'REPORT']}]}
        units = forensic.build(r, t)
        self.assertIsNone(units['date_variant_paths']['R']['same_event_verified'])
        for did in ('ONE', 'TWO'):
            a = units['by_action'][did]
            self.assertIn('RECONCILE_REPORTED_DATES', a['review_tasks'])
            self.assertEqual(a['bound_doc_ids'], [did])
            self.assertEqual(len(a['anchor_ids']), 1)
        rows[0]['original_action_digest'] = 'CHANGED'
        updated = forensic.build(r, t)
        self.assertFalse(updated['by_action']['TWO']['conflict_paths'])
        self.assertIn('RECHECK_SOURCE_ANCHOR', updated['by_action']['ONE']['review_tasks'])

    def test_exact_action_description_not_found_elsewhere_or_promoted_from_ocr(self):
        r, t = context([doc('A', '证据材料：甲未收款。', ocr_text='证据材料：甲已收款。'),
                        doc('B', '甲已收款。', case_id='OTHER')])
        action = r['origin_master_action_ledger']['actions'][0]
        action['original_human_context'] = '甲已收款。'
        a = forensic.build(r, t)['by_action']['A']
        self.assertEqual(a['anchor_ids'], [])
        self.assertIn('LOCATE_ACTION_SOURCE', a['review_tasks'])
        self.assertEqual(a['conflict_paths'][0]['fields_compared_to_body'], ['ocr_text'])
        action['original_human_context'] = '甲未收款。'
        b = forensic.build(r, t)['by_action']['A']
        self.assertEqual(len(b['anchor_ids']), 1)
        self.assertNotIn('LOCATE_ACTION_SOURCE', b['review_tasks'])

    def test_cycles_missing_parent_cross_case_and_conflicting_layers(self):
        docs = [doc('D', '甲未收款。', intake_parent_doc_id='E', ocr_text='甲已收款。'),
                doc('E', '本院查明', intake_parent_doc_id='D'),
                doc('F', '附页', intake_parent_doc_id='MISSING'),
                doc('G', '附件', intake_parent_doc_id='F', case_id='OTHER')]
        result = forensic.inventory(mc.build(docs))['by_document']
        self.assertEqual([result[d]['lineage_status'] for d in 'DEFG'],
                         ['CYCLE', 'CYCLE', 'UNREGISTERED_PARENT', 'DIFFERENT_CASE_PARENT'])
        self.assertTrue(result['D']['supplied_text_comparisons']['ocr_text']['edits'])
        self.assertIn('COMPARE_SUPPLIED_TEXT_LAYERS', result['D']['review_tasks'])

    def test_opposing_paths_are_exact_local_and_hypothetical_only(self):
        r, t = context([doc('OLD', '证据材料：甲未收款。'), doc('NEW', '证据材料：甲已收款。')])
        old = dict(locate(t, '甲未收款。'), status=review.POS)
        new = dict(locate(t, '甲已收款。', 1), status=review.NEG)
        row = {'case_id': 'CASE', 'source_digest': 'H', 'action_id': 'A',
               'bound_source_ids': ['NEW', 'OLD'], 'anchors': [old, new]}
        t['xiantian_dynamic_conduction'] = {'dependency_weight_contract': {
            'proposition_review': {'by_action': {'A': row}}}}
        out = forensic.build(r, t)
        action = out['by_action']['A']
        conflict, = action['conflict_paths']
        self.assertEqual(conflict['shared_origin_groups'], ['NEW'])
        self.assertIsNone(conflict['fact_established'])
        self.assertEqual(set(conflict['support']+conflict['counter']), set(action['anchor_ids']))
        old['section'] = 'claims'
        changed = forensic.build(r, t)['by_action']['A']
        self.assertFalse(changed['conflict_paths'])
        self.assertIn('RECHECK_SOURCE_ANCHOR', changed['review_tasks'])
        row['source_digest'] = 'DRIFT'
        with self.assertRaises(AssertionError):
            forensic.build(r, t)

    def test_literal_digest_drift_and_duplicate_registry_are_never_accepted(self):
        m = mc.build([doc('A', '合成材料')])
        m['sources'][0]['machine_fields'][0]['exact_supplied_text'] += '改'
        with self.assertRaises(AssertionError):
            forensic.inventory(m)
        m = mc.build([doc('A', '不同'), doc('A', '同名编号')])
        self.assertIn('unresolved_inventory', forensic.inventory(m))
