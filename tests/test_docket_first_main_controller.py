import copy
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import live_engine as live
import docket_intake as intake

def docket(code,serial=1,year=2026):
    return f'（{year}）甲01{code}{serial}号'

def record(did,cid,body,title='合成材料'):
    return {'doc_id':did,'source_root':did,'case_id':cid,'title':title,'body':body}

def source_map(case):
    prepared,manifest=live._dossier_prepare(case)
    return prepared,manifest['docket_preflight']

def profile_row(actor,field,value,doc,anchor,exact=None,**kw):
    text=doc['body'];span=exact or text; start=text.index(span)
    return {'actor_id':actor,'field':field,'value':value,'doc_id':doc['doc_id'],
        'start':start,'end':start+len(span),'exact':span,'actor_anchor':anchor,
        'lawful_source_basis':'合成的依法提交原件','legal_relevance':'合成程序身份核对',**kw}

def subject_case():
    cid=docket('法赔')
    a=record('SYN-A',cid,'原告：合成甲，国籍为合成国A。合成甲，单位登记为个体工商户。')
    b=record('SYN-B',cid,'原告：合成甲，国籍为合成国B。合成甲，职权记载为合成授权。')
    c=record('SYN-C',docket('委赔',2),'被告：合成乙，国籍为合成国C。')
    rows=[profile_row('a','nationality','合成国A',a,'合成甲',exact='合成甲，国籍为合成国A'),
          profile_row('a','nationality','合成国B',b,'合成甲',exact='合成甲，国籍为合成国B'),
          profile_row('a','organization_legal_form','个体工商户',a,'合成甲',exact='合成甲，单位登记为个体工商户'),
          profile_row('a','statutory_authority','合成授权',b,'合成甲',exact='合成甲，职权记载为合成授权')]
    rows.append(profile_row('a','nationality','合成国C',c,'合成乙'))
    bad=profile_row('a','political_affiliation','合成国A',a,'合成甲')
    bad.pop('lawful_source_basis');rows.append(bad)
    return {'case_id':cid,'claim':'合成主体程序审查','actors':{'a':{'name':'合成甲','role':'原告','political_affiliation':'未经核验代称','economic_strength':'臆测'},'b':{'name':'合成乙','role':'被告'}},
            'documents':[a,b,c],'actor_profile_evidence':rows}

class DocketParsing(unittest.TestCase):
    def test_all_registry_exact_codes(self):
        for code,row in intake.CODES.items():
            with self.subTest(code=code):
                y=int(row['effective_from'][:4])+1
                if row.get('effective_to_new_filing'):y=2016
                d=intake.parse_docket(docket(code,9,y))
                self.assertEqual(d['type_code'],code)
                self.assertEqual(d['type_stage_candidate'],row['stage'])
                self.assertFalse(d['actual_case_stage_proved'])

    def test_long_type_no_short_matching(self):
        for code in ('法赔','委赔','委赔监','委赔提','委赔再','民辖终','执保','行赔初','赔确监'):
            self.assertEqual(intake.parse_docket(docket(code))['type_code'],code)
        self.assertEqual(intake.parse_docket(docket('委赔监错'))['type_status'],'UNKNOWN_EXACT_TYPE_NO_ROUTE')
        self.assertEqual(intake.parse_docket(docket('法赔监'))['type_status'],'UNKNOWN_EXACT_TYPE_NO_ROUTE')
        self.assertIsNone(intake.DOCKET_RE.search(docket('法赔监')))
        self.assertIsNone(intake.DOCKET_RE.search(docket('民辖终错')))

    def test_nonstandard_unknown_and_historical(self):
        self.assertIsNone(intake.parse_docket('2026甲01委赔1号'))
        self.assertIsNone(intake.parse_docket('（2026）甲01委赔X1号'))
        self.assertEqual(intake.parse_docket(docket('委赔',0))['type_status'],'MALFORMED_YEAR_OR_ORDINAL')
        self.assertEqual(intake.parse_docket(docket('委赔',1,2015))['type_status'],'HISTORICAL_NUMBER_REVERIFY')
        self.assertEqual(intake.parse_docket('(2026）甲01委赔1号')['type_status'],'MALFORMED_BRACKET_PAIR')
        self.assertEqual(intake.parse_docket('（2026）甲01委 赔 监 1号')['type_status'],'OCR_SPACING_REVIEW')
        self.assertEqual(intake.parse_docket(docket('民保令',1,2016))['type_status'],'CODE_VERSION_BOUNDARY_NEEDS_ACTUAL_DATE')
        self.assertEqual(intake.parse_docket(docket('民破',1,2026))['type_status'],'HISTORIC_CODE_DATE_CONFLICT_REVIEW')

    def test_court_candidate_not_fact(self):
        q=intake.parse_docket(docket('委赔监',12).replace('甲01','最高法'))
        self.assertEqual(q['court_level_candidate'],'SUPREME_COURT_CODE_CANDIDATE')
        self.assertFalse(q['court_identity_or_jurisdiction_proved'])

    def test_scope_owns_title_not_body_or_multiple(self):
        one=docket('法赔'); other=docket('委赔监',2)
        case={'documents':[{'doc_id':'q','title':one+' 合成决定','body':'转述另案'+other},
                          {'doc_id':'r','title':one+' '+other+' 对照资料','body':'合成'}]}
        prep,pf=source_map(case); self.assertEqual(len(pf['docket_procedure_intake']['dockets']),2)
        for group in pf['docket_procedure_intake']['dockets']:
            self.assertTrue(all(not m['own_docket_or_cross_case_relation_proved'] for m in group['occurrences']))
        self.assertIsNone(intake.title_docket(one+' '+other))
        self.assertEqual(intake.title_docket(one+' 合成决定'),one)
        ids=[c['case_id'] for c in prep['case_family']['cases']]
        self.assertIn(one,ids);self.assertIn('UNASSIGNED_DOCKET:r',ids);self.assertNotIn(other,ids)

class ProcedureMaps(unittest.TestCase):
    def get(self,code):
        p=intake.parse_docket(docket(code));return intake._route_map(p)
    def test_compensation_branch_not_a_linear_chain(self):
        p=self.get('法赔'); self.assertIn('委赔',[e['to'] for e in p['next_conditional_edges']])
        self.assertNotIn('OTHER_AGENCY_RECONSIDERATION',[e['to'] for e in p['next_conditional_edges']])
        m=self.get('委赔监'); ts={e['to'] for e in m['next_conditional_edges']}
        self.assertEqual(ts,{'委赔提','委赔再','SUPERVISION_REJECTED','REMAND_ACCEPTANCE'})
        self.assertNotIn('委赔再',self.get('委赔提')['forward_min_hops_if_conditions_met'])
        self.assertNotIn('委赔提',self.get('委赔再')['forward_min_hops_if_conditions_met'])
        self.assertIn('委赔提',p['forward_min_hops_if_conditions_met'])
        self.assertIn('委赔再',p['forward_min_hops_if_conditions_met'])
        self.assertTrue(all(not e['eligibility_verified'] and not e['case_link_verified'] for e in p['edges']))
        self.assertFalse(p['calendar_elapsed_or_deadline_computed_from_case_number'])

    def test_compensation_eligibility_source_and_exceptions(self):
        p=self.get('法赔'); e=next(e for e in p['edges'] if e['from']=='法赔' and e['to']=='委赔')
        self.assertIn('30日',e['statutory_clock']['nominal_period'])
        self.assertIn('二年',e['statutory_clock']['exceptions_to_check'])
        self.assertIn('compensation',e['authority_refs'])
        self.assertTrue(e['evidence_required'])

    def test_admin_comp_not_judicial_comp(self):
        p=self.get('行赔初'); self.assertIn('行赔终',[e['to'] for e in p['next_conditional_edges']])
        self.assertFalse(any(n['id'] in ('法赔','委赔') for n in p['nodes']))
    def test_first_and_supervision_map_no_assumed_next(self):
        for code,nexttype in (('民初','民终'),('刑初','刑终'),('行初','行终'),('民申','民再'),('刑监','刑再')):
            p=self.get(code)
            self.assertIn(nexttype,[e['to'] for e in p['next_conditional_edges']])
            self.assertTrue(all(e['status']=='CONDITIONAL_PATH_NOT_ESTABLISHED' for e in p['edges']))
    def test_unknown_and_catalog_only_not_fabricated(self):
        p=self.get('委赔监错');self.assertEqual(p['edges'],[])
        p=self.get('民辖终');self.assertEqual(p['coverage_status'],'OFFICIAL_TYPE_FAMILY_ONLY_LEGAL_TRANSITIONS_REQUIRE_REVIEW')
        self.assertNotIn('民终',[n['id'] for n in p['nodes']])
    def test_case_library_not_connected(self):
        p=self.get('委赔监');self.assertFalse(p['case_library_lookup']['database_connection_verified'])
        self.assertEqual(p['case_library_lookup']['matched_cases'],[])
        self.assertIsNone(p['case_library_lookup']['query_fields']['actual_cause_of_action'])
        self.assertTrue(p['constitutional_law_source_tree']['original_applicable_version_required'])

class SubjectEvidence(unittest.TestCase):
    def test_source_conflict_and_unproved_sensitive_unknown(self):
        c=subject_case();_,pf=source_map(c)
        canon={'participants':[{'actor_id':'a','case_roles':[{'case_id':'','local_actor_id':'a'}]},
                               {'actor_id':'b','case_roles':[{'case_id':'','local_actor_id':'b'}]}]}
        p=intake.bind_subject_profiles(pf['subject_source_intake'],canon)
        a,b=p['actor_profiles']; f=a['fields']
        self.assertEqual(f['nationality']['status'],'CONFLICTING_SOURCE_REPORTS')
        self.assertEqual({v['value'] for v in f['nationality']['observations']},{'合成国A','合成国B'})
        self.assertEqual(f['organization_legal_form']['status'],'SOURCE_ANCHORED_REPORTED_NOT_ADJUDICATED')
        self.assertEqual(f['political_affiliation']['status'],'UNKNOWN_SOURCE_OR_RELEVANCE_MISSING')
        self.assertEqual(f['political_affiliation']['observations'],[])
        self.assertEqual(b['fields']['nationality']['status'],'UNKNOWN')
        self.assertFalse(a['political_influence_inferred']); self.assertFalse(a['economic_strength_inferred'])
        self.assertTrue(all(not row['legal_fact_established'] for row in f.values()))
        self.assertTrue(p['unbound_party_heading_candidates'])
        self.assertTrue(all(not x['actor_identity_or_side_verified'] for x in p['unbound_party_heading_candidates']))

    def test_no_profile_actor_created_no_name_merge(self):
        c=subject_case();_,pf=source_map(c)
        p=intake.bind_subject_profiles(pf['subject_source_intake'],{'participants':[]})
        self.assertEqual(p['actor_profiles'],[]);self.assertTrue(p['unbound_local_observations'])

    def test_wrong_doc_offset_and_influence_input_not_promoted(self):
        c=subject_case(); bad=copy.deepcopy(c['actor_profile_evidence'][0]);bad['end']+=1
        c['actor_profile_evidence']=[bad];_,pf=source_map(c)
        self.assertTrue(pf['subject_source_intake']['source_gaps'])
        p=intake.bind_subject_profiles(pf['subject_source_intake'],{'participants':[{'actor_id':'a','case_roles':[{'local_actor_id':'a','case_id':''}]}]})
        self.assertEqual(p['actor_profiles'][0]['fields']['nationality']['observations'],[])

    def test_resource_only_specific_amount_and_authority(self):
        cid=docket('民初'); d=record('SYN-R',cid,'合成单位A：登记资本120元；此为演示数额。')
        row=profile_row('a','registered_capital','120',d,'合成单位A',observed_at='2026-12-25',resource_kind='registered_capital',unit='元')
        case={'case_id':cid,'actors':{'a':{'name':'合成单位A','resource_strength':'猜测'}},'documents':[d],'actor_profile_evidence':[row]}
        _,p=source_map(case)
        output=intake.bind_subject_profiles(p['subject_source_intake'],{'participants':[{'actor_id':'a','case_roles':[{'local_actor_id':'a','case_id':''}]}]})
        actor=output['actor_profiles'][0]
        self.assertEqual(actor['fields']['registered_capital']['status'],'SOURCE_ANCHORED_REPORTED_NOT_ADJUDICATED')
        self.assertFalse(actor['economic_strength_inferred'])

class FullEntry(unittest.TestCase):
    def test_actual_main_entry_conservation_and_navigation(self):
        case=json.loads((ROOT/'examples/synthetic-case.json').read_text())
        with patch.dict(os.environ,{'JWZ_OFFICIAL_FETCH_MODE':'OFFLINE_EXPLICIT'}):
            old=live.run_unified_case(copy.deepcopy(case))
            augmented=copy.deepcopy(case)
            augmented['docket_number']=docket('委赔监')
            augmented['actors']['party_a']['political_affiliation']='未核个人资料'
            got=live.run_unified_case(augmented)
        self.assertEqual(old['origin_master_action_ledger'],got['origin_master_action_ledger'])
        self.assertEqual(old['responsibility_ledger'],got['responsibility_ledger'])
        nav=got['claimant_terminal_delivery']['docket_navigation']
        self.assertEqual(nav['dockets'][0]['type_code'],'委赔监')
        self.assertIn('委赔提',nav['dockets'][0]['next_conditional_nodes'])
        self.assertIn('委赔再',nav['dockets'][0]['next_conditional_nodes'])
        self.assertEqual(got['strategy_six_questions']['docket_navigation'],nav)
        self.assertEqual(got['docket_intake_execution_order'][1:3],['extract_exact_docket_types','derive_conditional_procedure_maps'])
        self.assertEqual(got['docket_procedure_intake']['actual_case_links_created'],0)
        import jsonschema
        jsonschema.validate(got['claimant_terminal_delivery'],json.loads((ROOT/'contracts/claimant-substantive-delivery.schema.json').read_text()))

if __name__=='__main__':unittest.main()
