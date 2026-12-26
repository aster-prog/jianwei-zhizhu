"""Anonymous own-procedure filing versus cited previous matter, end-to-end."""
import unittest
from test_source_jurisdiction_conduction import parse,d,M,C
from test_xiantian_dynamic_balance import public
import documentary_source_conduction as ds

OTHER='（2025）甲0102民初31号'
def decision(text,heading=True):
    header=f'示范人民法院\n决定书\n{C}\n' if heading else f'来源不明的决定文字\n{C}\n'
    return d('SYN-FILING-REVIEW',C,'匿名赔偿决定书',header+text+'\n决定如下：不予赔偿。')
class FilingScope(unittest.TestCase):
    def test_own_review_not_unique_cited_civil_docket(self):
        row=decision(f'前案涉及{M}。本院于2025年11月6日立案审查，申请人请求核对{M}案受理事项。')
        out,corp=parse(row)
        r=next(r for r in out['reports'] if r['report_kind']=='FILING_REVIEW_COMMENCEMENT')
        self.assertEqual(r['target_case_id'],C);self.assertEqual(r['source_case_id'],C)
        self.assertEqual(r['reported_filing_stage'],'FILING_REVIEW_COMMENCEMENT_REPORTED')
        self.assertEqual(r['target_scope_report']['scope_kind'],'EXACT_OWN_DECISION_PROCEDURAL_OPENING_REVIEW_FILING_REPORT')
        self.assertTrue(ds.checked_anchor(corp,r['target_scope_report']['sentence_anchor']))
        self.assertTrue(all(ds.checked_anchor(corp,x) for x in r['target_scope_report']['docket_reference_anchors']))
        self.assertFalse(any(q['target_case_id']==M and q['reported_date']=='2025-11-06' for q in out['reports']))
    def test_explicit_cited_filing_and_current_review_independent(self):
        row=decision(f'{M}案本院于2025年2月1日立案。本院于2025年11月6日立案审查。')
        out,_=parse(row); by={q['reported_date']:q for q in out['reports']}
        self.assertEqual(by['2025-02-01']['target_case_id'],M)
        self.assertEqual(by['2025-11-06']['target_case_id'],C)
        self.assertEqual(by['2025-02-01']['reported_filing_stage'],'FILING_OPENING_REPORTED')
        self.assertNotEqual(by['2025-02-01']['report_kind'],by['2025-11-06']['report_kind'])
    def test_multiple_local_cases_or_unknown_author_preserve_unresolved(self):
        for row in (decision(f'{M}案及{OTHER}案本院于2025年2月1日立案。'),
                    decision(f'曾见{M}。本院于2025年11月6日立案审查。',False)):
            with self.subTest(row=row['doc_id']):
                out,corp=parse(row)
                self.assertFalse(any(r['report_kind'].startswith('FILING') for r in out['reports']))
                self.assertTrue(out['pending_filing_scope_reports'])
                for q in out['pending_filing_scope_reports']:
                    self.assertIsNone(q['target_case_id']);self.assertTrue(q['no_target_case_or_actual_receipt_inferred'])
                    self.assertTrue(ds.checked_anchor(corp,q['source_anchor']))
    def test_real_entry_only_same_opening_stage_variants_model(self):
        def civil(did,date,verb):
            return d(did,M,'民事裁定书',f'示范人民法院\n民事裁定书\n{M}\n本院于{date}{verb}。裁定如下：待核。')
        docs=[civil('SYN-OPEN-A','2025年2月1日','立案'),civil('SYN-OPEN-B','2025年2月3日','立案'),
              civil('SYN-ACCEPT','2025年2月7日','立案受理'),
              decision(f'前案涉及{M}。本院于2025年11月6日立案审查，申请人请求核查{M}案。')]
        for v in docs:v.update(body_complete=True,page_count=1,read_page_count=1)
        result=public({'case_id':M,'claim':'匿名程序范围核对','actors':{},'events':[],'documents':docs})
        d0=result['documentary_source_review'];groups=d0['date_variant_review_paths'];self.assertEqual(len(groups),1)
        g=groups[0]
        self.assertEqual(g['reported_event_scope'],[M,'FILING_ACCEPTANCE','COURT_REPORTED_CONTEXT','FILING_OPENING_REPORTED'])
        self.assertEqual(g['recorded_date_variants'],['2025-02-01','2025-02-03'])
        self.assertTrue(any(r['report_kind']=='FILING_REVIEW_COMMENCEMENT' and r['target_case_id']==C for r in d0['document_source_reports']))
        model=next(m for m in result['claimant_terminal_delivery']['xiantian_dynamic_conduction']['models'] if m['scope'].get('review_kind')=='DOCUMENTARY_DATE_VARIANTS')
        self.assertEqual(model['definition']['original_recorded_content_status']['reported_date_variants'],['2025-02-01','2025-02-03'])
        self.assertTrue(model['definition']['downstream_route_bindings'])
        self.assertFalse(model['definition']['original_recorded_content_status']['actual_occurrence_or_actor_attribution_verified'])
