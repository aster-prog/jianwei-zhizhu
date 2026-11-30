import copy
import importlib.util
import pathlib
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('governance_linker',ROOT/'scripts/governance_linker.py')
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

BASE={
  "institution":{"type":"public"},
  "actors":{"vp":{"role":"副院长","party_member":None},
            "staff":{"role":"医院工作人员","party_member":None},
            "hospital":{"role":"医院发言主体","party_member":None},
            "party":{"role":"相对人","party_member":False}},
  "events":[
    {"id":"E5","time":"2024-05-01","kind":"denial","actor":"hospital","description":"医院事后否认授权（示例）","evidence_refs":["DOC5"]},
    {"id":"E1","time":"2024-01-01","kind":"role","actor":"vp","description":"副院长职务身份（示例）","evidence_refs":["DOC1"]},
    {"id":"E3","time":"2024-03-01","kind":"staff_performance","actor":"staff","description":"院内人员参与（示例）","evidence_refs":["DOC3"]},
    {"id":"E4","time":"2024-03-02","kind":"reliance","actor":"party","description":"对医院身份的信赖（示例）","evidence_refs":["DOC4"]},
    {"id":"E2","time":"2024-02-01","kind":"institution_act","actor":"vp","description":"以医院名义实施（示例）","evidence_refs":["DOC2"]},
    {"id":"E6","time":None,"kind":"impact","actor":"hospital","description":"组织与社会后果尚待查","evidence_refs":[]}
  ]}

class GovernanceTests(unittest.TestCase):
    def test_chronology_and_simultaneous_triggers(self):
        r=mod.build_parallel_review(BASE)
        self.assertEqual([e['event_id'] for e in r['chronological_rows']],['E1','E2','E3','E4','E5','E6'])
        self.assertTrue(r['diagnostics']['all_events_have_six_parallel_tracks'])
        first=r['chronological_rows'][0]
        self.assertIn('默认党员',first['tracks']['party_discipline']['question'])
        self.assertIn('监察',first['tracks']['public_supervision']['question'])
        self.assertIn('组织',r['chronological_rows'][2]['tracks']['organizational']['question'])
        self.assertIn('公众',r['chronological_rows'][2]['tracks']['impact']['question'])
        self.assertIn('默认党员',first['scope_gate']['party'])

    def test_no_autodismissal_from_later_denial(self):
        r=mod.build_parallel_review(BASE)
        self.assertIn('表见代理',r['unclosed_civil_tracks'])
        self.assertIn('执行工作任务侵权',r['unclosed_civil_tracks'])
        self.assertEqual(r['chronological_rows'][4]['event_id'],'E5')
        self.assertEqual(r['tensions'][0]['status'],'待证事实张力，不是已认定原文矛盾')

    def test_no_automatic_party_political_verdict_or_fake_provenance(self):
        r=mod.build_parallel_review(BASE)
        self.assertFalse(r['diagnostics']['party_verdict_assumed'])
        self.assertFalse(r['diagnostics']['automatic_political_violation'])
        self.assertEqual(r['chronological_rows'][-1]['evidence_status'],'未提供来源待查')
        self.assertEqual(r['chronological_rows'][0]['evidence_refs'],['DOC1'])
        self.assertIn('只列风险待查',r['tensions'][-1]['status'])

    def test_military_scope_not_ordinary_local(self):
        d=copy.deepcopy(BASE); d['institution']['type']='military'
        r=mod.build_parallel_review(d)
        self.assertIn('军队',r['chronological_rows'][0]['scope_gate']['supervision'])

    def test_party_false_does_not_prohibit_institutional_review(self):
        d=copy.deepcopy(BASE);d['actors']['vp']['party_member']=False
        r=mod.build_parallel_review(d)
        self.assertIn('单位党组织问题仍独立核查',r['chronological_rows'][0]['scope_gate']['party'])

    def test_source_refs_and_claims_not_fabricated(self):
        r=mod.build_parallel_review(BASE)
        for i,e in enumerate(r['chronological_rows']):
            self.assertEqual(e['evidence_refs'], BASE['events'][[v['id'] for v in BASE['events']].index(e['event_id'])]['evidence_refs'])
            self.assertEqual(e['tracks']['civil']['status'],'审查入口，非事实或责任认定')
        self.assertEqual(r['diagnostics']['external_network_calls'],0)

    def test_canonical_filing_action_must_not_disappear_in_old_governance(self):
        d=copy.deepcopy(BASE)
        d['events']=[{'id':'person-action-1','kind':'FILE_CLAIM','actor':'vp',
                      'origin_human_action_id':'person-action-1','time':'2024-02-08',
                      'description':'选择起诉并提交请求','evidence_refs':['FILING_RECEIPT']}]
        out=mod.build_parallel_review(d)
        row=out['chronological_rows'][0]
        self.assertEqual(row['kind'],'FILE_CLAIM')
        self.assertEqual(row['review_kind'],'HUMAN_ACT_NEEDS_CLASSIFICATION')
        self.assertEqual(row['evidence_refs'],['FILING_RECEIPT'])
        self.assertEqual(set(row['tracks']),set(mod.TRACKS))
        self.assertIn('person-action-1',[x['event_id'] for x in out['chronological_rows']])

    def test_bad_kind_actor_and_date_rejected(self):
        for field,value,expected in [('kind','invented','unknown-kind'),('actor','unknown','unknown-actor'),('time','yesterday','time-must-be')]:
            d=copy.deepcopy(BASE);d['events'][0][field]=value
            with self.assertRaisesRegex(mod.ReviewInputError,expected):mod.build_parallel_review(d)


    def test_positive_proposition_is_not_verdict(self):
        r=mod.build_parallel_review(BASE)
        role=r['chronological_rows'][0]
        self.assertIn('职务代理身份基础',role['positive_proposition']['candidate_legal_effects'])
        self.assertEqual(role['positive_proposition']['status'],'待原件核验的有利证明命题')
        no_source=r['chronological_rows'][-1]
        self.assertEqual(no_source['positive_proposition']['status'],'无证据待查，非既成事实')

    def test_same_root_not_double_counted(self):
        d=copy.deepcopy(BASE)
        d['evidence_roots']={'DOC1':'SAME_ORIGINAL','DOC2':'SAME_ORIGINAL'}
        r=mod.build_parallel_review(d)
        self.assertEqual(r['chronological_rows'][0]['source_root_groups']['DOC1'],
                         r['chronological_rows'][1]['source_root_groups']['DOC2'])
        self.assertIn('不因多份材料自动认定相互独立',r['source_independence'])

    def test_denial_conflict_cites_both_sources(self):
        r=mod.build_parallel_review(BASE)
        self.assertEqual(r['tensions'][0]['evidence_B'][0]['evidence_refs'],['DOC5'])
        self.assertEqual([a['event_id'] for a in r['tensions'][0]['evidence_A']],['E2','E3'])

    def test_bad_calendar_date_rejected(self):
        d=copy.deepcopy(BASE);d['events'][0]['time']='2024-15-32'
        with self.assertRaisesRegex(mod.ReviewInputError,'invalid-real-date'):
            mod.build_parallel_review(d)

if __name__=='__main__': unittest.main()
