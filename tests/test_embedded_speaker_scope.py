"""Anonymous speaker-section scope, not an actual case fixture."""
import unittest
from test_source_jurisdiction_conduction import A,B,C,E,d,parse
from test_xiantian_dynamic_balance import public
import documentary_source_conduction as ds
OTHER='（2025）甲0102执保19号'
def carrier(body,cid=C):
    return d('SYN-SPEAKER',cid,'匿名赔偿决定书',f'示范人民法院\n决定书\n{cid}\n'+body)

class EmbeddedSpeakerScope(unittest.TestCase):
    def test_numbered_request_keeps_party_and_court_boundary(self):
        text=(f'赔偿请求人甲某提出赔偿申请称：第一项另核。第二项请求审查{OTHER}案保全裁定。'
              f'本院经审查查明：本院于2025年4月5日作出{E}民事裁定书，裁定解除保全。'
              '决定如下：不予赔偿。')
        q,c=parse(carrier(text));old=next(v for v in q['links'] if v['from_case_id']==OTHER);new=next(v for v in q['links'] if v['from_case_id']==E)
        self.assertEqual(old['source_status'],'PARTY_REPORTED_RELATION_PENDING_CORROBORATION')
        self.assertEqual(old['source_voice'],'PARTY_REPORTED_IN_DOCUMENT')
        self.assertTrue(ds.checked_anchor(c,old['speaker_scope_report']['section_marker_anchor']))
        self.assertEqual(new['source_voice'],'COURT_DOCUMENT_REPORT_NOT_ADJUDICATED_FACT')
        self.assertNotEqual(new['source_status'],'PARTY_REPORTED_RELATION_PENDING_CORROBORATION')
    def test_quoted_court_words_do_not_reset_actual_speaker(self):
        q,_=parse(carrier(f'赔偿请求人甲某提出赔偿申请称：引用“本院认为：请求另核”。另请求审查{OTHER}案保全裁定。'
                          f'本院认为：{E}案保全裁定的审查范围另核。决定如下：不予赔偿。'))
        old=next(v for v in q['links'] if v['from_case_id']==OTHER);new=next(v for v in q['links'] if v['from_case_id']==E)
        self.assertEqual(old['source_status'],'PARTY_REPORTED_RELATION_PENDING_CORROBORATION')
        self.assertEqual(new['source_voice'],'COURT_DOCUMENT_REPORT_NOT_ADJUDICATED_FACT')
    def test_opposing_embedded_statement_not_authoritative_stage_and_operative_resets(self):
        q,c=parse(carrier(f'赔偿义务机关示范法院答辩称：{OTHER}案保全裁定应另核。'
                          f'本院赔偿委员会认为：程序另核。决定如下：撤销示范人民法院作出的{A}不予受理案件决定书；指令示范人民法院重新作出决定。',B))
        other=next(v for v in q['links'] if v['from_case_id']==OTHER);op=next(v for v in q['links'] if v['from_case_id']==A)
        self.assertEqual(other['source_status'],'PARTY_REPORTED_RELATION_PENDING_CORROBORATION')
        self.assertEqual(other['speaker_scope_report']['speaker_scope_kind'],'RESPONDENT_ACCOUNT_EMBEDDED_IN_COURT_DOCUMENT')
        self.assertEqual(op['source_status'],'OPERATIVE_TEXT_REPORTED_NOT_EFFECT_OR_AUTHENTICITY')
        self.assertTrue(ds.checked_anchor(c,other['speaker_scope_report']['section_marker_anchor']))
