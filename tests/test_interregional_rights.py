"""Counterfactual tests: rights must arise from concrete procedural facts, never regional identity alone."""
import importlib.util
from pathlib import Path
import json
import sys
import tempfile
import unittest

SRC = Path(__file__).resolve().parents[1] / 'scripts' / 'foreign_litigation.py'
spec = importlib.util.spec_from_file_location('jwz_rights_v195', SRC)
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)


class ProceduralBenefits(unittest.TestCase):
    def claim(self, forum='MAINLAND', domicile=None, verified=False, role='被告'):
        party = {'regional_identity': '香港居民', 'nationality': 'CN', 'litigation_role': role}
        if domicile is not None:
            party['domicile_in_mainland'] = domicile
            party['domicile_mainland_verified'] = verified
        return {'claim': '争取实质诉讼权利并追究单位民责及个人刑责',
                'actors': {'p1': party}, 'forum_region': forum, 'case_stage': '一审判决'}

    def test_01_claimant_rights_mapped_before_law_selection(self):
        r = mod.analyze(self.claim(domicile=False, verified=True))
        self.assertTrue(r['claimant_procedural_rights_first'])
        self.assertTrue(r['rights_to_strategy_handoff_required'])
        self.assertEqual(r['legal_conclusions'], [])
        self.assertTrue(any(x['right_id'] == 'MAINLAND_APPEAL_30_DAYS' for x in r['claimant_procedural_rights_first']))

    def test_02_30_day_appeal_requires_domicile_not_nationality(self):
        r = mod.analyze(self.claim(domicile=True, verified=True))
        v = next(x for x in r['claimant_procedural_rights_first'] if x['right_id'] == 'MAINLAND_APPEAL_30_DAYS')
        self.assertEqual(v['eligibility'], 'INELIGIBLE_IF_VERIFIED')
        self.assertFalse(v['actually_granted'])

    def test_03_unknown_mainland_domicile_is_not_presumed_absent(self):
        r = mod.analyze(self.claim())
        v = next(x for x in r['claimant_procedural_rights_first'] if x['right_id'] == 'MAINLAND_APPEAL_30_DAYS')
        self.assertEqual(v['eligibility'], 'UNDETERMINED_DOMICILE')

    def test_04_no_automatic_plaintiff_answer_period(self):
        r = mod.analyze(self.claim(role='原告', domicile=False, verified=True))
        self.assertFalse(any(x['right_id'] == 'MAINLAND_DEFENSE_30_DAYS' for x in r['claimant_procedural_rights_first']))

    def test_05_identity_and_residence_are_not_conflicting_facts(self):
        case = self.claim()
        case['actors']['p1']['residence'] = '深圳'
        row = mod.classify_parties(case)[0]
        self.assertFalse(row['identity_conflict'])
        self.assertTrue(row['cross_region_residence_difference'])

    def test_06_mainland_defendant_in_hk_has_different_procedure(self):
        case = {'claim':'质疑违法送达并追究民事责任', 'forum_region': 'HONG_KONG',
                'actors': {'a': {'nationality': 'CN', 'residence': '深圳', 'litigation_role':'被告'}}}
        r = mod.analyze(case)
        self.assertEqual(r['route'], 'LOCAL_FORUM_LAW_SELECTION_AND_LITIGATION')
        self.assertTrue(any(x['right_id'] == 'HK_SERVICE_OUT_AND_JURISDICTION_CHALLENGE' for x in r['claimant_procedural_rights_first']))
        self.assertFalse(any(x['right_id'] == 'MAINLAND_APPEAL_30_DAYS' for x in r['claimant_procedural_rights_first']))

    def test_07_macao_outside_domicile_has_procedure_not_china_30day(self):
        case={'claim':'审查送达', 'forum_region':'MACAU',
              'actors':{'a':{'residence':'珠海','litigation_role':'被告'}}}
        r=mod.analyze(case)
        self.assertTrue(any(x['right_id']=='MACAU_NONLOCAL_SERVICE_REVIEW' for x in r['claimant_procedural_rights_first']))

    def test_08_taiwan_rules_not_invented(self):
        case={'claim':'争取合法参与权','forum_region':'TAIWAN', 'actors':{'a':{'residence':'深圳'}}}
        r=mod.analyze(case)
        self.assertEqual(r['claimant_procedural_rights_first'][0]['eligibility'], 'LOCAL_LAW_VERIFICATION_REQUIRED')
        self.assertEqual(r['claimant_procedural_rights_first'][0]['official_source'],'')

    def test_09_region_only_safely_normalizes(self):
        case={'claim':'争取救济','actors':{'a':{'regional_identity':'香港居民'}},'forum_region':'MAINLAND'}
        result=mod.normalize_interregional_input(case)
        self.assertEqual(result['foreign_connections'],{'interregional':True})
        self.assertNotIn('foreign_connections',case)

    def test_10_no_cross_border_no_forced_module(self):
        c={'claim':'民事合同争议','forum_region':'MAINLAND','actors':{'a':{'residence':'深圳'}}}
        self.assertFalse(mod.analyze(c)['activated'])
        self.assertEqual(mod.normalize_interregional_input(c),c)

    def test_11_foreign_other_stays_deferred(self):
        c={'claim':'案件','forum_region':'MAINLAND','actors':{'a':{'residence':'新加坡'}}}
        self.assertEqual(mod.analyze(c)['route'],'DEFERRED_OTHER_COUNTRY')
        self.assertEqual(mod.analyze(c)['claimant_procedural_rights_first'],[])

    def test_12_default_without_verified_service_never_labeled_violation(self):
        r=mod.analyze(self.claim())
        for x in r['claimant_procedural_rights_first']:
            self.assertEqual(x['adjudication'],'NOT_ADJUDICATED')
            self.assertFalse(x['actually_granted'])

    def test_13_normalized_single_controller_and_strategy_handoff(self):
        with tempfile.TemporaryDirectory() as d:
            scripts=Path(d)/'scripts';scripts.mkdir()
            (scripts/'foreign_litigation.py').write_text(SRC.read_text(encoding='utf8'),encoding='utf8')
            (scripts/'responsibility_contract.py').write_text('calls=0\ndef run_unified_case(case):\n global calls\n calls+=1\n return {"foreign_litigation": __import__("jwz_rights_v195").analyze(case), "strategy_six_questions": {}, "responsibility_ledger": []}\n',encoding='utf8')
            sp=importlib.util.spec_from_file_location('jwz_standalone_adapter_v195',scripts/'foreign_litigation.py')
            m=importlib.util.module_from_spec(sp);sys.modules[sp.name]=m;sp.loader.exec_module(m)
            c={'claim':'依法上诉','actors':{'a':{'regional_identity':'香港居民'}},'forum_region':'MAINLAND'}
            out=m.run_unified_case(c)
            self.assertTrue(out['interregional_handoff_audit']['input_normalized'])
            self.assertEqual(out['interregional_handoff_audit']['core_invocations'],1)
            self.assertGreater(out['interregional_handoff_audit']['rights_enumerated'],0)
            self.assertEqual(len(out['strategy_six_questions']['interregional_procedural_action_items']),out['interregional_handoff_audit']['rights_enumerated'])

if __name__=='__main__':unittest.main()
