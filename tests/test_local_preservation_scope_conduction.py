"""Anonymous multi-docket source-scope regression, no private text or case facts."""
import unittest
from test_source_jurisdiction_conduction import parse,d,C,E
from test_xiantian_dynamic_balance import public
import documentary_source_conduction as ds

OTHER_E='（2025）甲0102执保19号'
REV='（2025）甲01委赔24号'
def full(text):
    return d('SYN-SCOPE',C,'匿名赔偿决定书',f'示范人民法院\n决定书\n{C}\n赔偿请求人称另涉{OTHER_E}。\n'+text+'\n决定如下：不予赔偿。')
REQUEST='甲某自述最早于2025年3月3日向本院申请解除对其财产的保全措施'
ORDER=f'本院于2025年3月15日作出{E}民事裁定书，裁定解除对相关财产的保全措施'
EXEC=f'本院于2025年3月19日解除相关保全措施，于当日向各方送达{E}之二民事裁定书。'

class LocalPreservationScope(unittest.TestCase):
    def test_exact_local_matter_not_global_document_ambiguity(self):
        row=full(REQUEST+'；'+ORDER+'。'+EXEC)
        out,corp=parse(row)
        reports=[r for r in out['reports'] if r['report_kind'].startswith('PRESERVATION')]
        self.assertEqual({r['report_kind'] for r in reports},{'PRESERVATION_RELEASE_REQUEST','PRESERVATION_RELEASE_ORDER','PRESERVATION_RELEASE_EXECUTION'})
        self.assertEqual({r['target_case_id'] for r in reports},{E})
        for r in reports:
            q=r['target_scope_report']
            self.assertTrue(ds.checked_anchor(corp,q['sentence_anchor']))
            self.assertTrue(all(ds.checked_anchor(corp,a) for a in q['docket_reference_anchors']))
            self.assertTrue(q['actual_application_identity_receipt_and_legal_effect_pending'])
            self.assertNotIn(OTHER_E,q['sentence_anchor']['exact'])
        self.assertEqual(next(r for r in reports if r['report_kind']=='PRESERVATION_RELEASE_REQUEST')['source_voice'],'PARTY_REPORTED_IN_DOCUMENT')
    def test_two_local_compatible_dockets_no_guess(self):
        row=full(REQUEST+'；'+ORDER+f'及{OTHER_E}同批裁定。')
        out,_=parse(row)
        self.assertFalse(any(r['report_kind']=='PRESERVATION_RELEASE_REQUEST' for r in out['reports']))
    def test_unrelated_neighbor_or_bare_case_no_merge(self):
        for text in (REQUEST+'。'+ORDER+'。',REQUEST+f'；本院于2025年3月15日查阅{E}案卷。',REQUEST+f'；另案{E}也存在裁定。'):
            with self.subTest(text=text):
                out,_=parse(full(text));self.assertFalse(any(r['report_kind']=='PRESERVATION_RELEASE_REQUEST' for r in out['reports']))
    def test_real_entry_preserves_local_reference_and_downstream(self):
        stated=full(REQUEST+'；'+ORDER+'。'+EXEC)
        answer=d('SYN-ANSWER',REV,'赔偿义务机关答辩状',
            f'示范人民法院\n关于赔偿案件的答辩状\n{REV}\n2025年3月2日，甲某向本院提交《解除财产保全措施申请书》，本院在{E}案作出保全裁定。')
        for q in (stated,answer):q.update(body_complete=True,page_count=1,read_page_count=1)
        result=public({'case_id':C,'claim':'匿名程序范围核对','actors':{},'events':[],'documents':[stated,answer]})
        pairs=result['documentary_source_review']['date_variant_review_paths']
        pair=next(p for p in pairs if p['reported_event_scope'][1]=='PRESERVATION_RELEASE_REQUEST')
        self.assertEqual(pair['reported_event_scope'][0],E); self.assertEqual(pair['recorded_date_variants'],['2025-03-02','2025-03-03'])
        models=result['claimant_terminal_delivery']['xiantian_dynamic_conduction']['models']
        m=next(v for v in models if v['scope'].get('review_kind')=='DOCUMENTARY_DATE_VARIANTS')
        self.assertTrue(any(x.get('target_scope_report') for x in m['definition']['source_field_audit']))
        self.assertTrue(m['definition']['downstream_route_bindings'])
        self.assertTrue(any(x['gained_conditional_review_option_ids'] or x['lost_conditional_review_option_ids'] for e in m['transitions'] for x in e['downstream_review_changes']))
        self.assertFalse(m['definition']['original_recorded_content_status']['actual_occurrence_or_actor_attribution_verified'])
