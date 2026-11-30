"""Synthetic routing tests, not adjudication or foreign-law verification."""
import importlib.util
import sys
import unittest
from pathlib import Path

P=Path(__file__).resolve().parents[1]/'scripts'/'foreign_litigation.py'
spec=importlib.util.spec_from_file_location('jwz_region_router_test',P)
m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)

class InterregionalTests(unittest.TestCase):
    def base(self):
        return {'claim':'争取个人刑责、单位民责及组织监督','actors':{'z':{'name':'张某','nationality':'CN','regional_identity':'香港居民'},'a':{'name':'李某','nationality':'CN','residence':'深圳'}}}
    def test01_mainland_forum_hk_party_routes_back_to_original_core(self):
        x=self.base();x['forum_region']='MAINLAND';v=m.analyze(x)
        self.assertTrue(v['activated']);self.assertEqual(v['route'],'MAINLAND_CORE_WITH_INTERREGIONAL_PROCEDURE')
        self.assertEqual(v['substantive_handoff'],'EXISTING_DOMESTIC_CORE')
    def test02_hk_forum_mainland_person_routes_to_local_law(self):
        x=self.base();x['forum_region']='HONG_KONG';v=m.analyze(x)
        self.assertEqual(v['route'],'LOCAL_FORUM_LAW_SELECTION_AND_LITIGATION')
        self.assertTrue(any(i['key']=='local_procedure_and_appeals' for i in v['review_questions']))
    def test03_macau_priority(self):
        x={'actors':{'m':{'region':'澳门','nationality':'CN'}},'forum_region':'MAINLAND'}
        self.assertEqual(m.analyze(x)['primary_scope'],'MAINLAND_HK_MACAU_TAIWAN')
    def test04_taiwan_priority(self):
        x={'actors':{'m':{'regional_identity':'台湾地区居民','nationality':'CN'}},'forum_region':'TAIWAN'}
        self.assertEqual(m.analyze(x)['route'],'LOCAL_FORUM_LAW_SELECTION_AND_LITIGATION')
    def test05_citizenship_separated_from_residence(self):
        row=m.classify_parties(self.base())[0]
        self.assertEqual(row['nationality_as_recorded'],'CN')
        self.assertEqual(row['regional_identity_as_recorded'],'香港居民')
    def test06_same_nationality_does_not_disable_interregional(self):
        x=self.base();x['forum_region']='MAINLAND'
        self.assertTrue(m.detect(x)['activated'])
    def test07_no_link_no_extra_module(self):
        x={'forum_region':'MAINLAND','actors':{'p':{'nationality':'CN','residence':'内地'}}}
        self.assertFalse(m.analyze(x)['activated'])
    def test08_other_country_deferred(self):
        x={'actors':{'a':{'nationality':'JP','residence':'日本'}},'forum_region':'MAINLAND'}
        self.assertEqual(m.analyze(x)['route'],'DEFERRED_OTHER_COUNTRY')
    def test09_missing_forum_preserves_both(self):
        x=self.base();self.assertEqual(m.analyze(x)['route'],'FORUM_UNRESOLVED_PRESERVE_BOTH_BRANCHES')
    def test10_conflicting_forum_is_not_guessed(self):
        x=self.base();x.update(forum_region='香港',court_region='澳门')
        self.assertEqual(m.detect(x)['forum']['status'],'CONFLICT_REQUIRES_VERIFICATION')
    def test11_mainland_not_equal_substantive_china_law(self):
        x=self.base();x['forum_region']='MAINLAND'
        self.assertIn('per legal relationship',m.analyze(x)['choice_of_law_notice'])
    def test12_no_final_legal_conclusion(self):
        x=self.base();x['forum_region']='HONG_KONG'
        self.assertEqual(m.analyze(x)['legal_conclusions'],[])
    def test13_three_tracks_remain_open(self):
        x=self.base();x['forum_region']='MAINLAND'
        self.assertEqual(set(m.analyze(x)['three_liability_tracks_remain_open']),{'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'})
    def test14_incorporation_not_citizenship(self):
        x={'organizations':[{'name':'公司甲','registration_place':'澳门','entity_type':'organization'}],'forum_region':'MAINLAND'}
        r=m.analyze(x);self.assertTrue(r['activated'])
        self.assertIsNone(r['party_identity_matrix'][0]['nationality_as_recorded'])
    def test15_explicit_marker_used_by_preexisting_controller(self):
        x=self.base();x['foreign_connections']={'interregional':True}
        self.assertTrue(m.detect(x)['activated'])

if __name__=='__main__':unittest.main()
