"""FINALIZED PUBLISHED GUIDING CASES ONLY. No user cases, private dossiers or pending matters.

SPC GC3; SPP 91, 92, 213. Public case summaries are DERIVATIVE SOURCES.
Neither a criminal verdict nor official guidance is an original ledger/bank record.
"""
from __future__ import annotations
from copy import deepcopy
from pathlib import Path
import json
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from live_engine import run_unified_case
from choice_chain_core import _fact_conditioned_right_relief

OFFICIAL={
 '3':'https://www.court.gov.cn/shenpan/xiangqing/4216.html',
 '91':'https://www.xinxiang.jcy.gov.cn/jwgk/yasf/202112/t20211210_3468097.shtml',
 '92':'https://www.xinxiang.jcy.gov.cn/jwgk/yasf/202112/t20211210_3468097.shtml',
 '213':'https://www.spp.gov.cn/spp/xwfbh/wsfbt/202406/t20240613_656853.shtml',
}
EXPECTED={
 '3':'CONCEALED_PUBLIC_OFFICE_BRIBE_AND_POST_DISCOVERY_RESTITUTION',
 '91':'CONTRACT_PERFORMANCE_NEGATES_UNSUPPORTED_FRAUD_CHARGE_NOT_CIVIL_DEBT',
 '92':'COVERT_ASSET_DIVERSION_AFTER_JUDGMENT_AND_PROSECUTION_SUPERVISION',
 '213':'FALSE_CIVIL_LITIGATION_JUDICIAL_BRIBERY_PARALLEL_CORRECTION',
}
# Exact statements are abridgments of PUBLISHED facts; context claims are NOT
# independently authenticated source material. Dates preserve publication precision.
ACTS={
 '3':[
 ('01','2003-09','official','INSTITUTION_ACT','国家工作人员利用职务便利为请托人以低价取得土地提供帮助'),
 ('02','2003-09-03','official','CONTRACT_FORMATION','以亲属名义合办公司登记；该官员未实际出资、未参与公司经营管理'),
 ('03','2004-06','official','PROPERTY_POSSESSION','通过公司土地转让以所谓利润分配名义收受480万元'),
 ('04','2007-03','official','CONTRACT_PERFORMANCE','其同案官员知悉关联人被调查后安排退还80万元，原收受责任不得因掩饰性退款消灭')],
 '91':[
 ('01','2006','company','INSTITUTION_ACT','引水工程项目审批得到政府部门同意；项目审批真实'),
 ('02','2010-04','company','CONTRACT_FORMATION','甲公司与乙丙两公司签订建设工程施工合同，收取履约保证金180万元'),
 ('03',None,'company','CONTRACT_PERFORMANCE','甲公司实际经营，引水工程累计投入三千多万元并向政府报建、签补充协议'),
 ('04','2011-10-14','police','FILE_CRIMINAL_REPORT','公安机关对公司负责人以合同诈骗刑事立案'),
 ('05','2019-09-27','prosecutor','PROCEDURAL_DECISION','检察机关认定不符合非法占有目的，通知公安监督撤销错误立案'),
 ('06','2019-09-30','police','PROCEDURAL_DECISION','公安机关撤销原合同诈骗刑事案件，民事保证金返还债务另行审查')],
 '92':[
 ('01','2017-05-17','creditor','FILE_CLAIM','债权人因合同纠纷向法院起诉企业'),
 ('02',None,'operator','CHANGE_FACT_ACCOUNT','企业在诉讼期间更名并变更法定代表人，具体登记日期仍须核证'),
 ('03','2017-08-16','court','JUDGMENT','一审判决甲公司支付欠款及利息，后经上诉维持形成生效判决'),
 ('04','2017-11-07','creditor','APPLY_ENFORCEMENT','申请人向人民法院申请执行原生效判决'),
 ('05','2018-02-27','court','PROCEDURAL_DECISION','执行法院认定未发现财产，终结本次执行程序'),
 ('06','2018-05','operator','CONTRACT_PERFORMANCE','2018年5月至2019年1月企业实际经营人要求第三方以银行汇票结算应收工程款2506.99万元'),
 ('07',None,'operator','CONTRACT_PERFORMANCE','款项随后经背书转让至其实际经营的另一公司，具体日待核'),
 ('08','2019-08-06','prosecutor','PROCEDURAL_DECISION','检察机关查明规避生效判决执行的资金流，通知公安立案审查拒执犯罪'),
 ('09','2019-09-06','operator','CONTRACT_PERFORMANCE','甲公司补付全部执行款项人民币371万元，履行民事债务后刑事追责程序仍继续'),
 ('10','2019-12-10','court','JUDGMENT','法院判决甲公司及实际经营人均构成拒不执行判决、裁定罪，一审判决生效')],
 '213':[
 ('01','2007-05','company','CONTRACT_FORMATION','关联企业与项目参与人甲约定共同开发商住楼，并以挂靠公司名义施工'),
 ('02',None,'suspect','SUBMIT_PLEADING','关联人员通过虚假诉讼主张虚构债权、利用诉讼程序'),
 ('03',None,'victim','FILE_CRIMINAL_REPORT','受害企业提出刑事举报，公安机关不予立案'),
 ('04',None,'judge','PROCEDURAL_DECISION','审判人员对相关争议作出民事判决，后查明部分审判人员受贿'),
 ('05',None,'prosecutor','SUBMIT_PLEADING','检察机关调查核实并推动监督立案，审判人员涉嫌受贿线索移送'),
 ('06',None,'court','JUDGMENT','刑事裁判后撤销虚假民事判决，解除查封并恢复企业权益')]
}
ROLES={'official':'街道办事处负责人','company':'公司负责人','police':'公安机关工作人员',
 'prosecutor':'检察官','court':'人民法院工作人员','operator':'实际经营人',
 'creditor':'申请执行人','suspect':'公司负责人','victim':'受损公司','judge':'审判人员'}

def published_case(number: str)->dict:
    src=OFFICIAL[number];members=[]
    for code,when,actor,typ,content in ACTS[number]:
        members.append({'record_id':code, 'occurred_at':when,'actor_id':actor,
           'event_type':typ,'description':content,'original_human_context':content,
           'source_ref':src,'source_root':src,'original_verified':False,
           'document_type':'权威机关公布的已办结指导案例摘要（非合同及流水原件）'})
    actors={actor:{'role':ROLES[actor],'name':actor} for _,_,actor,_,_ in ACTS[number]}
    requester='creditor' if number=='92' else 'victim' if number=='213' else 'company' if number=='91' else 'official'
    return {'claim':f'依法评估公开已办结指导案例{number}的事实、举证、程序选择及对应责任路径，寻找额外有利合法请求',
            'claimant_actor_id':requester,'case_type':'刑事' if number in ('3','91') else '民事',
            'actors':actors,'guiding_case_test':{'published_case_number':number,'official_url':src,
                 'release_final_or_supervision_ended':True,'underlying_original_evidence':'NOT_LOADED'},
            'case_family':{'project_id':'GUIDING_FINAL_'+number,'origin_verified':False,
               'cases':[{'case_id':'GUIDING_FINAL_'+number,'case_type':'刑事' if number in ('3','91') else '民事',
                  'actors':actors,'participant_actions':members}]}}

class PublishedComplexGuidingCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results={}
        for key in EXPECTED:
            cls.results[key]=run_unified_case(published_case(key))
    def test_01_four_authoritative_finalized_cases_reach_public_entry(self):
        for key,output in self.results.items():
            with self.subTest(key=key):
                self.assertEqual(len(output['origin_master_action_ledger']['actions']),len(ACTS[key]))
                self.assertTrue(output['path_integrity']['passed'])
    def test_02_hidden_liability_and_defensive_claims_hit_generic_fact_rules(self):
        for key,expected in EXPECTED.items():
            with self.subTest(key=key):
                actual={p['request_id'] for p in self.results[key]['fact_conditioned_right_relief']['matched_requests']}
                self.assertIn('FACT_DERIVED:'+expected,actual)
    def test_03_each_candidate_retains_case_local_person_act_three_domains_and_five_stages(self):
        for key,expected in EXPECTED.items():
            rows=self.results[key]['fact_conditioned_right_relief']['matched_requests']
            candidate=next(x for x in rows if x['request_id']=='FACT_DERIVED:'+expected)
            self.assertGreaterEqual(len(candidate['original_action_ids']),2)
            self.assertEqual(len(candidate['five_stage_existing_path_trace']),5)
            self.assertEqual(len(candidate['source_root_ids']),1)
            self.assertTrue(candidate['guilt_and_judgment_not_automatically_inferred'])
            self.assertFalse(candidate['authority_and_legal_basis_verified'])
    def test_04_no_private_case_fixtures_or_open_case_inputs(self):
        p=Path(__file__).read_text(encoding='utf8')
        self.assertNotIn('synthetic-private-root/'+'jwz_case'+'_validation',p)
        self.assertNotIn('case_input'+'_v121',p)
        self.assertTrue(all(v['guiding_case_test']['release_final_or_supervision_ended'] for v in map(published_case,EXPECTED)))
    def test_05_missing_determinative_office_fact_stops_bribe_derivation(self):
        c=published_case('3'); c['case_family']['cases'][0]['participant_actions'][0]['description']='土地交易资料待核';c['case_family']['cases'][0]['participant_actions'][0]['original_human_context']='土地交易资料待核'
        out=run_unified_case(c); ids={p['request_id'] for p in out['fact_conditioned_right_relief']['matched_requests']}
        self.assertNotIn('FACT_DERIVED:'+EXPECTED['3'],ids)
    def test_06_missing_bank_draft_stops_refuse_execution_inference(self):
        c=published_case('92');a=c['case_family']['cases'][0]['participant_actions'][5];a['description']='款项结算方式未经核实';a['original_human_context']=a['description']
        out=run_unified_case(c); ids={p['request_id'] for p in out['fact_conditioned_right_relief']['matched_requests']}
        self.assertNotIn('FACT_DERIVED:'+EXPECTED['92'],ids)
    def test_07_wrongful_prosecution_not_confused_with_civil_debt_extinguishment(self):
        o=self.results['91']; x=next(p for p in o['fact_conditioned_right_relief']['matched_requests'] if p['request_id']=='FACT_DERIVED:'+EXPECTED['91'])
        self.assertIn('民事',x['claimant_action']);self.assertIn('监督',x['claimant_action'])
        self.assertIn('PERSONAL_CRIMINAL',x['review_domains']);self.assertIn('UNIT_CIVIL',x['review_domains'])
    def test_08_judge_bribery_does_not_assign_civil_liability_from_another_actor_event(self):
        o=self.results['213']; paths={p['path_id']:p for p in o['responsibility_ledger']}
        item=next(x for x in o['fact_conditioned_right_relief']['matched_requests'] if x['request_id']=='FACT_DERIVED:'+EXPECTED['213'])
        allpaths={pid for grp in item['original_three_domain_routes_by_event'].values() for pathslist in grp.values() for pid in pathslist}
        self.assertEqual(set(item['requested_liability_path_ids'])<=allpaths,True)
        for event,grp in item['original_three_domain_routes_by_event'].items():
            self.assertTrue(all(paths[pid]['event_id']==event for ids in grp.values() for pid in ids))
    def test_09_later_refund_does_not_rewrite_original_act(self):
        o=self.results['3'];acts=o['origin_master_action_ledger']['actions'];self.assertEqual(len(acts),4)
        self.assertNotEqual(acts[0]['action_id'],acts[-1]['action_id'])
        self.assertTrue(o['zero_origin_legal_and_six_route_conduction']['successor_cannot_cancel_original_legal_responsibility'])
    def test_10_2026_new_rules_not_backdated_to_2003_or_2010(self):
        for key in ('3','91','92','213'):
            for x in self.results[key]['fact_conditioned_right_relief']['matched_requests']:
                self.assertTrue(x['effective_version_and_original_articles_must_be_verified'])
                self.assertFalse(x['authority_and_legal_basis_verified'])
    def test_11_unproved_military_jurisdiction_not_raised_as_executable_request(self):
        for key, o in self.results.items():
            out=o['strategy_six_questions'].get('additional_claimant_programs') or []
            self.assertFalse(any(q.get('program_code') in ('MILITARY_DISCIPLINE','MILITARY_SECURITY_INVESTIGATION') for q in out),key)


    def test_12_hidden_bribery_candidate_not_erased_when_post_discovery_refund_omitted(self):
        c=published_case('3');c['case_family']['cases'][0]['participant_actions'].pop()
        o=run_unified_case(c)
        found={x['request_id'] for x in o['fact_conditioned_right_relief']['matched_requests']}
        self.assertIn('FACT_DERIVED:'+EXPECTED['3'],found)

    def test_13_refuse_execution_requires_execution_termination_evidence(self):
        c=published_case('92'); a=c['case_family']['cases'][0]['participant_actions'][4]
        a['original_human_context']=a['description']='执行事项暂无原始记录'
        o=run_unified_case(c)
        self.assertNotIn('FACT_DERIVED:'+EXPECTED['92'],{x['request_id'] for x in o['fact_conditioned_right_relief']['matched_requests']})

    def test_14_cannot_cross_combine_four_unrelated_persons_into_bribe(self):
        c=published_case('3');orig=c['case_family']['cases'][0]['participant_actions']
        # Claims from four independent cases/people share a law vocabulary.
        # They have neither identical person IDs nor a legitimate case-family edge.
        parts=[]
        for i,act in enumerate(orig):
            a=deepcopy(act);person='person_'+str(i)
            a['actor_id']=person
            a['source_ref']='official:evidence-'+str(i)
            a['source_root']='official:evidence-'+str(i)
            parts.append({'case_id':'DISCONNECTED_FINAL_'+str(i), 'case_type':'刑事',
                          'actors':{person:{'role':'行政工作人员','name':person}},
                          'participant_actions':[a]})
        c['claimant_actor_id']='person_0';c['case_family']['cases']=parts
        o=run_unified_case(c)
        self.assertNotIn('FACT_DERIVED:'+EXPECTED['3'],{x['request_id'] for x in o['fact_conditioned_right_relief']['matched_requests']})

    def test_15_negative_criminal_case_keeps_criminal_review_but_not_conviction(self):
        o=self.results['91']
        self.assertFalse(any(x.get('state')=='RESOLVED' for x in o['responsibility_ledger']))
        self.assertTrue(o['zero_origin_legal_and_six_route_conduction']['unverified_norms_do_not_establish_illegality'])

    def test_16_official_guiding_case_single_derivative_source_not_independent_corroboration(self):
        for key,expected in EXPECTED.items():
            x=next(x for x in self.results[key]['fact_conditioned_right_relief']['matched_requests'] if x['request_id']=='FACT_DERIVED:'+expected)
            self.assertEqual(x['source_independence_status'],'SINGLE_PUBLISHED_SOURCE_NOT_INDEPENDENT_CORROBORATION')

    def test_17_spp_case92_two_transaction_acts_not_one_word_matching(self):
        c=published_case('92'); acts=c['case_family']['cases'][0]['participant_actions']
        # One altered bank-draft allegation contains both trigger terms;
        # this still cannot establish two distinct payment/transfer acts.
        acts[5]['original_human_context']=acts[5]['description']='银行汇票背书转让，收付款记录均待核'
        acts[6]['original_human_context']=acts[6]['description']='另一公司关系有争议'
        out=run_unified_case(c)
        self.assertNotIn('FACT_DERIVED:'+EXPECTED['92'],{x['request_id'] for x in out['fact_conditioned_right_relief']['matched_requests']})

    def test_18_2026_criminal_civil_judicial_interpretation_successor_only_for_old_acts(self):
        o=self.results['213']
        r=next(x for x in o['fact_conditioned_right_relief']['matched_requests'] if x['request_id']=='FACT_DERIVED:'+EXPECTED['213'])
        self.assertTrue(any('2026-09-22' in x for x in r['successor_law_candidate']))
        self.assertFalse(any('2026-09-22' in x for x in r['law_at_event_candidate']))

    def test_20_refusal_to_execute_later_full_payment_not_clean_original_wrong(self):
        case=published_case('92');o=run_unified_case(case)
        self.assertEqual(len(o['origin_master_action_ledger']['actions']),10)
        self.assertIn('FACT_DERIVED:'+EXPECTED['92'],{x['request_id'] for x in o['fact_conditioned_right_relief']['matched_requests']})
        self.assertFalse(any(x.get('state')=='CLOSED_LEGAL' and not x.get('terminal_basis') for x in o['responsibility_ledger']))

    def test_21_guide_213_criminal_and_civil_remedies_both_survive(self):
        o=self.results['213'];s=o['strategy_six_questions']
        x=next(x for x in o['fact_conditioned_right_relief']['matched_requests'] if x['request_id']=='FACT_DERIVED:'+EXPECTED['213'])
        self.assertIn('民事',x['claimant_action'])
        self.assertIn('立案监督',x['claimant_action'])
        self.assertTrue(all(x['five_stage_existing_path_trace'].get(stage) for stage in ('intake','fact_network','liability','strategy','final_output')))

    def test_19_guiding_case_published_outcome_not_claim_of_private_originals(self):
        for case in map(published_case,EXPECTED):
            self.assertEqual(case['guiding_case_test']['underlying_original_evidence'],'NOT_LOADED')
            self.assertTrue(all(not x['original_verified'] for c in case['case_family']['cases'] for x in c['participant_actions']))



# 均系独立主体；公开指导案例与执行银行原件绝不互充。
SPP_214_URL='https://yjjc.gov.cn/yjjcy/zdxal/202406/s20240621_20426.html'
SPP_214_ACTS=[
 ('2011','debtor','CONTRACT_FORMATION','2011年至2012年间债权人向债务人出借214万元，债务到期未清偿，后经法院民事调解'),
 ('2013-03-14','creditor','APPLY_ENFORCEMENT','债权人向法院申请执行借款民事调解书'),
 ('2013-12-18','court','PROCEDURAL_DECISION','法院因执行和解终结本次执行程序'),
 ('2014-03','creditor','APPLY_ENFORCEMENT','债务人未履行执行和解，债权人申请恢复执行'),
 ('2015-06-23','court','PROCEDURAL_DECISION','法院执行人员向街道办发出查封征迁补偿款协助执行通知书'),
 ('2015-07-28','gov','INSTITUTION_ACT','街道办事处未履行协助执行通知书，向第三人账户直接发放征迁补偿款146万元'),
 (None,'third_party','CONTRACT_PERFORMANCE','案外人案外收款人收取征迁补偿款146万元，扣除个人债权25万元后，将121万元转入债务人指定的实际控制账户'),
 (None,'debtor','CONTRACT_PERFORMANCE','拒不执行判决，债务人通过案外人转移121万元征迁补偿款'),
 (None,'executor','INSTITUTION_ACT','人民法院执行人员明知征迁补偿款已转移，未及时责令追回或移送犯罪线索'),
 ('2019-04-12','creditor','SUBMIT_PLEADING','债权人向检察机关申请民事执行监督'),
 ('2019-06-26','prosecutor','SUBMIT_PLEADING','检察官向法院提出检察建议，依法追回执行款'),
 ('2019-07-19','prosecutor','SUBMIT_PLEADING','检察官向街道办提出检察建议，督促行政机关依法履行协助执行义务'),
 ('2020-01','court','JUDGMENT','法院判决两债务人构成拒不执行判决、裁定罪，并追回补偿款发还申请执行人')]
SPP_214_ROLES={'debtor':'民事债务人','creditor':'申请执行人','court':'人民法院审判人员','third_party':'案外受款人',
               'executor':'人民法院执行人员','gov':'街道办事处工作人员','prosecutor':'检察官'}
def published_214():
    actors={k:{'name':k,'role':role} for k,role in SPP_214_ROLES.items()}
    items=[{'record_id':str(i+1).zfill(2),'occurred_at':date,'actor_id':actor,
            'event_type':typ,'description':desc,'original_human_context':desc,
            'source_ref':SPP_214_URL,'source_root':SPP_214_URL,
            'original_verified':False,'document_type':'最高检第53批指导性案例214号公开案例摘要'}
           for i,(date,actor,typ,desc) in enumerate(SPP_214_ACTS)]
    return {'claim':'对公开已结案检例214号依法核验执行款追缴、司法人员履职及行政协助义务',
            'claimant_actor_id':'creditor','case_type':'民事','actors':actors,
            'case_family':{'project_id':'OFFICIAL_GUIDING_214','origin_verified':False,
             'cases':[{'case_id':'OFFICIAL_GUIDING_214','case_type':'民事',
                       'actors':actors,'participant_actions':items}]}}
class JudicialMilitaryComplexCrossLiability214(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.out=run_unified_case(published_214())
    def test_01_criminal_judicial_administrative_civil_parallel(self):
        matches={r['request_id'] for r in self.out['fact_conditioned_right_relief']['matched_requests']}
        self.assertIn('FACT_DERIVED:EXECUTION_TRANSFER_WITH_GOV_ASSISTANCE_AND_COURT_INACTION_PARALLEL_REMEDY',matches)
        self.assertTrue(self.out['path_integrity']['passed'])
    def test_02_specific_action_paths_never_borrow_executor_guilt(self):
        c=next(r for r in self.out['fact_conditioned_right_relief']['matched_requests']
           if r['request_id'].endswith('COURT_INACTION_PARALLEL_REMEDY'))
        self.assertEqual(set(c['review_domains']),{'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'})
        self.assertFalse(c['authority_and_legal_basis_verified'])
        self.assertEqual(len(c['source_root_ids']),1)
        self.assertTrue(c['derivation_weight']['no_base_liability_or_right_was_reweighted'])
    def test_03_without_gov_nonperformance_no_joint_action_candidate(self):
        x=published_214();a=x['case_family']['cases'][0]['participant_actions'][5]
        a['description']=a['original_human_context']='行政机关收到通知后依法扣留全部补偿款，实际履行协助执行'
        o=run_unified_case(x)
        self.assertFalse(any(r['request_id'].endswith('COURT_INACTION_PARALLEL_REMEDY')
                             for r in o['fact_conditioned_right_relief']['matched_requests']))
        self.assertTrue(o['path_integrity']['passed'])
    def test_04_executor_and_gov_role_switch_does_not_establish_both_obligations(self):
        x=published_214();x['actors']['executor']['role']='街道办事处工作人员'
        x['case_family']['cases'][0]['actors']['executor']['role']='街道办事处工作人员'
        o=run_unified_case(x)
        self.assertFalse(any(r['request_id'].endswith('COURT_INACTION_PARALLEL_REMEDY')
                             for r in o['fact_conditioned_right_relief']['matched_requests']))
    def test_05_prior_civil_execution_not_extinguished_by_criminal_case(self):
        self.assertEqual(len(self.out['origin_master_action_ledger']['actions']),len(SPP_214_ACTS))
        for a in self.out['origin_master_action_ledger']['actions']:
            self.assertEqual(set(a['responsibility_exact_path_ids_by_domain']),
                            {'UNIT_CIVIL','PERSONAL_CRIMINAL','ORGANIZATIONAL'})
        self.assertFalse(any(r.get('state')=='CLOSED_LEGAL' and not r.get('terminal_basis')
                             for r in self.out['responsibility_ledger']))
    def test_06a_third_party_transfer_is_distinct_actual_actor_not_imputed_debtor(self):
        seen=[a for a in self.out['origin_master_action_ledger']['actions'] if '案外人案外收款人' in a['original_human_context']]
        self.assertEqual(len(seen),1)
        row=seen[0]
        self.assertTrue(any('third_party' in x for x in row['actor_ids']))
        self.assertFalse(any('debtor' in x for x in row['actor_ids']))
        self.assertEqual(set(row['responsibility_exact_path_ids_by_domain']),
                         {'UNIT_CIVIL','ORGANIZATIONAL','PERSONAL_CRIMINAL'})
        self.assertTrue(all(row['responsibility_exact_path_ids_by_domain'][d] for d in
                          ('UNIT_CIVIL','ORGANIZATIONAL','PERSONAL_CRIMINAL')))

    def test_06_execution_official_does_not_gain_military_jurisdiction(self):
        for r in self.out['strategy_six_questions']['additional_claimant_programs']:
            self.assertNotIn(r.get('program_code'),('MILITARY_DISCIPLINE','MILITARY_SECURITY_INVESTIGATION'))

if __name__=='__main__':unittest.main()


# Full public entry input: multijudgment published fact history, NO outcome
# included in the events. The outcome is a separate hold-out benchmark below.
SOURCE_213='https://www.shenzhen.jcy.gov.cn/ywzz/dxal/content/post_1956054.html'
SOURCE_SYNTHETIC_OFFICE='https://fixtures.example/compound-procedure'

def make_case(case_id,source,claim,rows):
    cases=[]
    byid={}
    for cid,code,date,actor,role,kind,desc in rows:
        group=byid.setdefault(cid, {'case_id':cid,'case_type':'民事' if 'CIVIL' in cid or 'EXEC' in cid else '刑事', 'actors':{},'participant_actions':[]})
        group['actors'][actor]={'role':role,'name':actor}
        group['participant_actions'].append({'record_id':code,'occurred_at':date,'actor_id':actor,'event_type':kind,'description':desc,'original_human_context':desc,'source_ref':source,'source_root':source,'original_verified':False,'document_type':('独立合成测试材料' if case_id == 'SYNTHETIC_OFFICE' else '公开指导案例摘述')})
    cases=list(byid.values())
    if case_id == 'SYNTHETIC_OFFICE':
        # The synthetic scenario explicitly links roles across proceedings.
        mapped = [
            {'canonical_actor_id':'SYNTHETIC_OFFICIAL_A', 'identity_verified':True,
             'identity_evidence_refs':[source],
             'case_actor_ids':{key:'vice_judge' for key,g in byid.items() if 'vice_judge' in g['actors']}},
            {'canonical_actor_id':'SYNTHETIC_ADVISOR_A', 'identity_verified':True,
             'identity_evidence_refs':[source],
             'case_actor_ids':{key:'advisor' for key,g in byid.items() if 'advisor' in g['actors']}}
        ]
    elif case_id == 'SPP213':
        mapped=[{'canonical_actor_id':'BUSINESS_A','identity_verified':True,
            'identity_evidence_refs':[source],
            'case_actor_ids':{key:'company_lead' for key,g in byid.items() if 'company_lead' in g['actors']}}]
    else: mapped=[]
    for g in cases:
        g['participant_actions'].sort(key=lambda r:(str(r['occurred_at'] or '9999'),r['record_id']))
    return {'claim':claim,'claimant_actor_id':'victim','case_type':'民事','case_family':{'project_id':case_id,'origin_verified':False,'identity_links':mapped,'cases':cases},'official_test_case':{'official_source':source,'case_final':True,'underlying_original_evidence':'NOT_LOADED'}}

ROWS213=[
 ('CIVIL_PROJECT','01','2007-05','company_lead','公司法定代表人','CONTRACT_FORMATION','项目参与人甲与项目公司乙负责人商定合作开发商住楼，同时以挂靠公司名义承建地基桩工程'),
 ('CIVIL_EXEC','02','2008-01','bank','债权人','FILE_CLAIM','银行与乙公司借贷纠纷经法院调解并组织涉案土地司法拍卖'),
 ('CIVIL_EXEC','03','2008-01','court','法官','PROCEDURAL_DECISION','广西高级法院调解借贷纠纷指定来宾市中级法院依法司法拍卖'),
 ('CIVIL_FAKE','04','2008-01','company_lead','公司法定代表人','CHANGE_FACT_ACCOUNT','项目参与人甲、企业负责人乙及法律顾问丙商议伪造地基桩工程量资料，907万元虚增至4191万元'),
 ('CIVIL_FAKE','05','2008-01','advisor','律师','SUBMIT_PLEADING','法律顾问丙协助以挂靠施工公司名义依据虚增4191万元工程资料起诉'),
 ('CIVIL_FAKE','06',None,'judge_1','审判人员','JUDGMENT','法院民事判决确认虚增工程价款，具体审判人员及裁判时点待原卷核实'),
 ('CIVIL_EXEC','07',None,'company_lead','公司法定代表人','APPLY_ENFORCEMENT','据虚增工程款民事判决请求建设工程优先受偿、申请划扣土地拍卖款'),
 ('CIVIL_EXEC','08',None,'bank','债权人','PROCEDURAL_OBJECTION_FILED','银行及买受人申请后，来宾中院撤销拍卖结果并终止执行'),
 ('CRIMINAL_REPORT','09','2012-05','victim','受损公司','FILE_CRIMINAL_REPORT','乙公司开始向公安举报虚增工程量与伪造印章，公安多次不予立案'),
 ('CIVIL_PROJECT','10','2013-01','company_lead','公司法定代表人','INSTITUTION_ACT','项目公司乙股权变动，企业负责人乙不再为控股人和法定代表人，项目参与人甲与项目参与人丁继续执行争端'),
 ('CIVIL_EXEC','11',None,'company_lead','公司法定代表人','APPLY_ENFORCEMENT','2013年起多次向法院申请强制执行虚增工程款及利息并查封拍卖土地'),
 ('CIVIL_EXEC','12','2016-07','court','法院工作人员','PROCEDURAL_DECISION','至2016年7月法院执行款项与违约金利息共4729万元，另3427万元因案发未得逞'),
 ('CRIMINAL_REPORT','13','2016-08-31','victim','受损公司','SUBMIT_PLEADING','乙公司向桂林市检察院申请监督刑事立案，已多次举报但公安不予立案'),
 ('CRIMINAL_REPORT','14',None,'procurator','检察官','COURT_INVESTIGATION_APPLICATION','检察院调卷、询问工程和运输人员、鉴定、核查证据并发现印章与结算单伪造'),
 ('CRIMINAL_REPORT','15','2016-12-14','procurator','检察官','PROCEDURAL_DECISION','检察院向公安发出要求说明不立案理由通知书'),
 ('CRIMINAL_REPORT','16','2016-12-19','police','公安机关工作人员','PROCEDURAL_DECISION','公安称同一法律事实已有生效民事判决无犯罪事实，回复不立案理由'),
 ('CRIMINAL_REPORT','17','2016-12-19','procurator','检察官','PROCEDURAL_DECISION','检察院认定不立案理由不成立，通知公安依法立案侦查并移送证据'),
 ('CRIMINAL_REPORT','18','2016-12-29','police','公安机关工作人员','PROCEDURAL_DECISION','公安对项目参与人甲等人涉嫌诈骗罪立案侦查'),
 ('CRIMINAL_CASE','19',None,'procurator','检察官','SUBMIT_PLEADING','检察深挖18起违法犯罪事实，分别涉嫌诈骗、虚假诉讼、寻衅滋事、行贿、集资诈骗、挪用资金；4名审判人员另涉受贿'),
 ('CRIMINAL_CASE','20','2018-06','procurator','检察官','SUBMIT_PLEADING','2018年6月起检察机关对涉案人员分批提起公诉'),
 ('CRIMINAL_CASE','21','2021-09','court','法官','JUDGMENT','刑事二审驳回上诉维持原判，部分被告犯6种罪名处无期至有期徒刑十年，另4名审判人员因受贿罪判刑'),
 ('CIVIL_RETRIAL','22',None,'court','法官','JUDGMENT','刑事判决后法院撤销虚假民事判决，解封查封的房产土地，恢复民事权利')]
ROWS9=[
 ('CIVIL_POLICY','01','2011-03','advisor','基层法律服务工作者','INSTITUTION_ACT','代理人甲试图规避培训机构补助款的拨付规则，并联系法院副院长'),
 ('CIVIL_POLICY','02','2011-04','vice_judge','法院副院长','INSTITUTION_ACT','副院长乙利用职务便利与代理人甲安排虚假民间借贷诉讼，以处置受监管的设备'),
 ('CIVIL_POLICY','03','2011-05','advisor','基层法律服务工作者','FILE_CLAIM','代理人甲以虚构借贷关系提交起诉材料'),
 ('CIVIL_EXEC','04','2011-06','vice_judge','法院副院长','PROCEDURAL_DECISION','副院长乙滥用职权制作虚假民事调解书，将受监管的设备安排抵债，造成公共财产重大损失，后果情节特别严重'),
 ('CIVIL_EXEC','05','2011-07','advisor','基层法律服务工作者','CONTRACT_PERFORMANCE','代理人甲持虚假调解书完成设备移交'),
 ('CRIMINAL_CASE','06','2012-08','prosecutor','检察官','FILE_CRIMINAL_REPORT','检察机关就滥用职权与受贿线索分别调查'),
 ('CRIMINAL_CASE','07',None,'vice_judge','法院副院长','PROPERTY_POSSESSION','副院长乙利用职务便利非法收受他人财物，金额待核'),
 ('CRIMINAL_CASE','08','2013-01','vice_judge','法院副院长','CONTRACT_PERFORMANCE','副院长乙案发后退缴全部赃款赃物'),
 ('CRIMINAL_CASE','09','2013-12','court','人民法院工作人员','JUDGMENT','合成结果记录：法院对滥用职权和受贿分别作出判决'),
]

class MultiCivilJudicialCrimeFullEntry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case9=make_case('SYNTHETIC_OFFICE',SOURCE_SYNTHETIC_OFFICE,'民事系列程序—司法工作人员责任—相应刑责候选',ROWS9[:-1])
        cls.case213=make_case('SPP213',SOURCE_213,'多个民事程序—刑事监督—公职人员责任候选',ROWS213[:20])
        cls.output9=run_unified_case(cls.case9)
        cls.output213=run_unified_case(cls.case213)

    @staticmethod
    def charges(out):
        return {r['charge_id']:r for r in out['criminal_charge_sentencing_weight']['charge_candidates']}

    def test_a1_both_cases_full_public_entry_from_distinct_civil_proceedings(self):
        for sample,result,min_actions in ((self.case9,self.output9,8),(self.case213,self.output213,20)):
            self.assertGreater(len(sample['case_family']['cases']),2)
            self.assertEqual(len(result['origin_master_action_ledger']['actions']),min_actions)
            self.assertTrue(result['path_integrity']['passed'])
            self.assertEqual(result['pdf_structural_derivation']['total_stages'],13)
            self.assertIn('zero_origin_legal_and_six_route_conduction',result)
            self.assertIn('dynamic_source_norm_right_derivation',result)
            self.assertIn('criminal_charge_sentencing_weight',result)
            self.assertTrue(result['criminal_charge_sentencing_weight']['no_verdict_leakage'])
            self.assertTrue(result['criminal_charge_sentencing_weight']['does_not_close_any_civil_or_organizational_paths'])
            self.assertTrue(all('判处有期徒刑' not in a['original_human_context'] for a in result['origin_master_action_ledger']['actions']))

    def test_a2_public_office_fake_mediation_leads_to_397_and_385_candidacy(self):
        self.assertTrue({'OFFICE_ABUSE','ACCEPT_BRIBE'}<=set(self.charges(self.output9)))
        self.assertNotIn('FALSE_LITIGATION',self.charges(self.output9))
        x=self.charges(self.output9)['OFFICE_ABUSE']
        self.assertGreaterEqual(len(x['action_ids']),3)
        self.assertTrue(x['single_derivative_official_case_is_not_independent_corroboration'])
        self.assertTrue(x['five_stage_route_preservation_verified'])

    def test_a3_sentence_interval_not_exact_sentence_for_spc_case9(self):
        abuse=self.charges(self.output9)['OFFICE_ABUSE']['applicable_sentencing_band']
        self.assertLessEqual(abuse['min_months'],6*12)
        self.assertGreaterEqual(abuse['max_months'],6*12)
        # Bribe amount and mitigation not published => 11 years cannot be
        # independent scored as a statutory band success despite court outcome.
        self.assertEqual(self.charges(self.output9)['ACCEPT_BRIBE']['sentencing_status'],'UNDETERMINED_MISSING_AMOUNT_OR_ELEMENT')
        self.assertIsNone(self.charges(self.output9)['ACCEPT_BRIBE']['applicable_sentencing_band'])
        # Synthetic arithmetic check with separate and combined example sentences.
        # This is an ex-post Article 69 arithmetical validation, not predicted guilt.
        self.assertTrue(max(6,11)<=15<=6+11)

    def test_a4_spp213_complex_fraud_review_not_court_guilt_transfer(self):
        charges=self.charges(self.output213)
        self.assertIn('PROJECT_FRAUD',charges)
        self.assertTrue(charges['PROJECT_FRAUD']['exact_person_offense_attribution_pending'])
        self.assertNotIn('ACCEPT_BRIBE',charges)  # No pre-verdict judge-amount receipt proof.
        self.assertNotIn('FALSE_LITIGATION',charges) # 2008 filing is before 2015 new offense.
        self.assertEqual(len(self.output213['responsibility_ledger']),200)

    def test_a5_withdraw_real_receipt_erases_bribe_only_not_existing_rights(self):
        c=deepcopy(self.case9)
        act=next(a for g in c['case_family']['cases'] for a in g['participant_actions'] if a['record_id']=='07')
        act['description']=act['original_human_context']='收受行为未经证实，未取得任何财物'
        result=run_unified_case(c)
        self.assertNotIn('ACCEPT_BRIBE',self.charges(result))
        self.assertIn('OFFICE_ABUSE',self.charges(result))
        self.assertTrue(result['path_integrity']['passed'])

    def test_a6_no_proved_cross_case_identity_no_merged_office_crime(self):
        c=deepcopy(self.case9)
        c['case_family']['identity_links']=[]
        r=run_unified_case(c)
        self.assertNotIn('OFFICE_ABUSE',self.charges(r))
        self.assertTrue(r['path_integrity']['passed'])

    def test_a7_fraud_absent_faked_engineering_price_not_negative_266(self):
        c=deepcopy(self.case213)
        a=next(a for g in c['case_family']['cases'] for a in g['participant_actions'] if a['record_id']=='04')
        a['description']=a['original_human_context']='工程单价、费用及测量记录存在争议，未核实任何造假'
        # Remove the second affirmative pleading account, not later witness
        # reports or court descriptions. Those reports are investigative leads.
        pleading=next(a for g in c['case_family']['cases'] for a in g['participant_actions'] if a['record_id']=='05')
        pleading['description']=pleading['original_human_context']='代理人仅提交工程款请求，具体原始申报材料未见'
        r=run_unified_case(c)
        self.assertNotIn('PROJECT_FRAUD',self.charges(r))
        self.assertTrue(r['path_integrity']['passed'])

    def test_a8_deny_cash_and_return_unsolicited_transfer_not_bribery(self):
        c=deepcopy(self.case9)
        a=next(a for g in c['case_family']['cases'] for a in g['participant_actions'] if a['record_id']=='07')
        a['description']=a['original_human_context']='法官没有收受他人财物，发现他人转账后立即退回转账'
        r=run_unified_case(c)
        self.assertNotIn('ACCEPT_BRIBE',self.charges(r))
        self.assertIn('OFFICE_ABUSE',self.charges(r))

    def test_a9_judicial_publication_later_refund_does_not_close_other_paths(self):
        original=self.charges(self.output9)
        c=deepcopy(self.case9)
        c['case_family']['cases']=[deepcopy(g) for g in c['case_family']['cases']]
        for g in c['case_family']['cases']:
            g['participant_actions']=[r for r in g['participant_actions'] if r['record_id']!='08']
        r=run_unified_case(c)
        self.assertEqual(set(original),set(self.charges(r)))
        self.assertTrue(r['path_integrity']['passed'])
        self.assertTrue(r['zero_origin_legal_and_six_route_conduction']['successor_cannot_cancel_original_legal_responsibility'])

    def test_a10_multiple_civil_lawsuits_cannot_fabricate_statutory_sentence(self):
        for o in (self.output213,self.output9):
            for x in o['criminal_charge_sentencing_weight']['charge_candidates']:
                self.assertTrue(x['proof_not_merits'])
                self.assertTrue(x['conviction_not_assumed'])
                self.assertEqual(set(x['existing_criminal_liability_by_action']),set(x['action_ids']))
                self.assertTrue(all(len(v)>0 for v in x['existing_criminal_liability_by_action'].values()))
                self.assertTrue(x['weight_only_not_base_responsibility'])

    def test_a12_office_and_bribe_person_owning_both_charges_no_cross_person_sum(self):
        o=self.output9['criminal_charge_sentencing_weight']
        p=[x for x in o['person_charge_candidates'] if x['subject_actor_id']=='SYNTHETIC_OFFICIAL_A']
        self.assertEqual({x['charge_id'] for x in p},{'OFFICE_ABUSE','ACCEPT_BRIBE'})
        self.assertTrue(all(x['subject_criminal_liability_path_ids'] for x in p))
        self.assertEqual(len(o['person_concurrence_reviews']),1)
        self.assertEqual(o['person_concurrence_reviews'][0]['subject_actor_id'],'SYNTHETIC_OFFICIAL_A')
        self.assertIsNone(o['person_concurrence_reviews'][0]['combined_sentence_months'])
        self.assertFalse(o['person_concurrence_reviews'][0]['all_statutory_bands_present'])

    def test_a13_fraud_investigation_context_cannot_be_imputed_to_every_actor(self):
        p=self.output213['criminal_charge_sentencing_weight']['person_charge_candidates']
        self.assertTrue(any(x['charge_id']=='PROJECT_FRAUD' for x in p))
        self.assertFalse(any('procurator' in x['subject_actor_id'] or 'victim' in x['subject_actor_id']
                             for x in p))
        for x in p:
            self.assertTrue(set(x['subject_direct_action_ids'])<=set(x['context_action_ids']))
            self.assertTrue(x['original_personal_criminal_path_status_unchanged'])

    def test_a11_without_individual_quantum_do_not_pass_grouped_sentence_213(self):
        # Guidance publishes a GROUP range life ... 10 yrs, not person->charge->months.
        self.assertIsNone(self.charges(self.output213)['PROJECT_FRAUD']['applicable_sentencing_band'])
        self.assertEqual(self.charges(self.output213)['PROJECT_FRAUD']['sentencing_status'], 'UNDETERMINED_MISSING_AMOUNT_OR_ELEMENT')


# Highest Prosecution Service Guiding 214, published completed facts before
# 2020 verdict, held out for 18-month sentence interval scoring only.
S='https://www.shenzhen.jcy.gov.cn/ywzz/dxal/content/post_1956054.html'
ROWS=[
('CIVIL_LOAN','01','2011','debtor','被执行人','CONTRACT_FORMATION','债权人债权人甲于2011年至2012年向债务人甲、债务人乙出借214万元，债务人到期未偿还，债权人依法起诉'),
('CIVIL_LOAN','02',None,'court','法院工作人员','JUDGMENT','人民法院调解确认债务人承担还款义务'),
('CIVIL_EXEC','03','2013-03-14','creditor','申请执行人','APPLY_ENFORCEMENT','债权人向法院申请强制执行生效借贷调解书'),
('CIVIL_EXEC','04','2013-12-18','court','法院工作人员','PROCEDURAL_DECISION','法院执行和解后终结本次执行'),
('CIVIL_EXEC','05','2014-03','creditor','申请执行人','APPLY_ENFORCEMENT','债务人未履行和解后债权人申请恢复强制执行'),
('CIVIL_EXEC','06','2015-06-23','court','法院执行人员','PROCEDURAL_DECISION','法院出具执行裁定与协助执行通知书，要求街道办扣留146万元征收拆迁补偿款'),
('CIVIL_EXEC','07','2015-07-28','gov','街道办事处工作人员','INSTITUTION_ACT','街道办未按协助执行通知扣留，直接发放146万元征迁补偿款至案外人案外收款人账户'),
('CIVIL_EXEC','08',None,'outside','案外人','CONTRACT_PERFORMANCE','案外人收到146万元征迁补偿款，扣25万元债权后向债务人指定账户转移121万元'),
('CIVIL_EXEC','09',None,'debtor','被执行人','CONTRACT_PERFORMANCE','被执行人明知执行裁定却将121万元补偿款继续转移至亲友账户，拒不执行生效判决裁定'),
('CIVIL_EXEC','10',None,'executor','法院执行人员','INSTITUTION_ACT','法院执行人员知悉财产转移后未及时责令街道办追回，也未移送拒不执行裁定犯罪线索'),
('CRIMINAL_REPORT','11','2019-04-12','creditor','申请执行人','SUBMIT_PLEADING','债权人向检察院申请监督六年未执行完毕的民事执行事项'),
('CRIMINAL_REPORT','12','2019-06-03','prosecutor','检察官','SUBMIT_PLEADING','检察院民事检察向刑事检察书面移送拒执行线索，并推动公安刑事立案'),
('CRIMINAL_REPORT','13','2019-06-26','prosecutor','检察官','PROCEDURAL_DECISION','检察院向法院提出检察建议追回执行款项，并向街道办事处发函督促整改')
]

def get():
 case=make_case('SPP214',S,'评估已结案的民事执行与刑事拒执、法院失职及协助执行行政机关责任，预测判刑合法区间',ROWS)
 case['case_family']['identity_links']=[{'canonical_actor_id':'DEBTOR_A','identity_verified':True,'identity_evidence_refs':[S],
       'case_actor_ids':{c['case_id']:'debtor' for c in case['case_family']['cases'] if 'debtor' in c['actors']}}]
 # Both named debtors are recorded in the finalized official guide.  One
 # published joint transfer act keeps ONE source/act, with distinct person
 # capacities and independent liability routes.  It is not two witnesses.
 exec_case=next(c for c in case['case_family']['cases'] if c['case_id']=='CIVIL_EXEC')
 exec_case['actors']['debtor_b']={'role':'被执行人','name':'债务人乙'}
 joint=next(x for x in exec_case['participant_actions'] if x['record_id']=='09')
 joint['implementer_id']='debtor_b'
 joint['description']=joint['original_human_context']='债务人甲、债务人乙两被执行人共同转移121万元征迁补偿款至亲友控制账户，逃避生效民事裁判执行，行为具体日期待核'
 return case

class RefusalExecutionFullEntryCalibration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample=get()
        cls.result=run_unified_case(cls.sample)

    def test_b1_true_multi_civil_enforcement_full_entry(self):
        r=self.result
        self.assertEqual(len(r['origin_master_action_ledger']['actions']),13)
        self.assertTrue(r['path_integrity']['passed'])
        self.assertEqual(r['pdf_structural_derivation']['total_stages'],13)
        self.assertIn('criminal_charge_sentencing_weight',r)

    def test_b2_actual_18_months_within_statutory_band_not_exact_term(self):
        items={x['charge_id']:x for x in self.result['criminal_charge_sentencing_weight']['charge_candidates']}
        self.assertIn('REFUSE_EXECUTION',items)
        band=items['REFUSE_EXECUTION']['applicable_sentencing_band']
        self.assertLessEqual(band['min_months'],18)
        self.assertGreaterEqual(band['max_months'],18)
        self.assertTrue(items['REFUSE_EXECUTION']['conviction_not_assumed'])

    def test_b3_no_debtor_transfer_no_criminal_refusal_imputation(self):
        c=deepcopy(self.sample)
        row=next(r for g in c['case_family']['cases'] for r in g['participant_actions'] if r['record_id']=='09')
        row['description']=row['original_human_context']='债务人财产能力未查清，未证明其转移财产'
        out=run_unified_case(c)
        self.assertNotIn('REFUSE_EXECUTION',
            {x['charge_id'] for x in out['criminal_charge_sentencing_weight']['charge_candidates']})
        self.assertTrue(out['path_integrity']['passed'])

    def test_b5_two_named_debtors_do_not_merge_into_one_person(self):
        person=[x for x in self.result['criminal_charge_sentencing_weight']['person_charge_candidates']
                if x['charge_id']=='REFUSE_EXECUTION']
        self.assertEqual({x['subject_actor_id'] for x in person},
                         {'DEBTOR_A','CIVIL_EXEC::debtor_b'})
        self.assertTrue(all(x['subject_direct_action_ids'] for x in person))
        self.assertTrue(all(x['subject_criminal_liability_path_ids'] for x in person))
        self.assertEqual(len(set(x['subject_direct_action_ids'][0] for x in person)),1)
        self.assertEqual(len({x['original_source_roots'][0] for x in person}),1)
        self.assertTrue(all(x['same_source_is_not_independent_corroboration'] for x in person))

    def test_b6_no_official_or_third_party_person_guilt_from_same_chain(self):
        people=self.result['criminal_charge_sentencing_weight']['person_charge_candidates']
        self.assertFalse(any(x['charge_id']=='REFUSE_EXECUTION' and x['subject_actor_id'] in
                        ('CIVIL_EXEC::court','CIVIL_EXEC::gov','CIVIL_EXEC::outside',
                         'CIVIL_EXEC::executor') for x in people))
        self.assertEqual(len(self.result['responsibility_ledger']),13*10)
        self.assertTrue(self.result['path_integrity']['passed'])

    def test_b7_sentence18_ex_post_is_interval_only_without_originals(self):
        guide_held_out={'DEBTOR_A':18,'CIVIL_EXEC::debtor_b':18}
        persons=[x for x in self.result['criminal_charge_sentencing_weight']['person_charge_candidates']
                 if x['charge_id']=='REFUSE_EXECUTION']
        self.assertEqual(set(x['subject_actor_id'] for x in persons),set(guide_held_out))
        for r in persons:
            band=r['conditional_statutory_band']
            self.assertTrue(band['min_months']<=guide_held_out[r['subject_actor_id']]<=band['max_months'])
            self.assertEqual(r['occurred_at_precision'],'PENDING_ACT_TIME')
            self.assertTrue(r['sentence_comparison_is_external_and_after_run'])
            self.assertTrue(r['guilt_and_final_quantum_not_inferred'])
        self.assertNotIn('known_sentence_months',self.result['criminal_charge_sentencing_weight'])

    def test_b8_negating_joint_debtor_transfer_withdraws_person_candidacy(self):
        c=deepcopy(self.sample)
        row=next(x for g in c['case_family']['cases'] for x in g['participant_actions'] if x['record_id']=='09')
        row['description']=row['original_human_context']='被执行人未证明其转移补偿款，事实待查'
        o=run_unified_case(c)
        self.assertFalse(any(x['charge_id']=='REFUSE_EXECUTION' for x in o['criminal_charge_sentencing_weight']['person_charge_candidates']))
        self.assertTrue(o['path_integrity']['passed'])

    def test_b9_2015_amendment_and_2024_interpretation_not_backdated(self):
        persons=[x for x in self.result['criminal_charge_sentencing_weight']['person_charge_candidates']
                 if x['charge_id']=='REFUSE_EXECUTION']
        self.assertEqual(len(persons),2)
        for x in persons:
            windows=x['possible_event_time_statute_tiers']
            self.assertTrue(any(w['valid_before']=='2015-11-01' for w in windows))
            self.assertTrue(any(w['valid_from']=='2015-11-01' for w in windows))
            self.assertEqual(x['later_interpretation_not_retroactive']['effective_from'],'2024-12-01')
            self.assertTrue(x['official_source_and_fact_version_are_not_self_certified'])
            self.assertEqual(x['sentencing_band_status'],'ELEMENTS_AND_EVENT_TIME_MUST_BE_VERIFIED')

    def test_b4_court_inaction_cannot_infer_finding_of_official_corruption(self):
        codes={x['charge_id'] for x in self.result['criminal_charge_sentencing_weight']['charge_candidates']}
        self.assertNotIn('ACCEPT_BRIBE',codes)
        self.assertNotIn('OFFICE_ABUSE',codes)
        self.assertTrue(self.result['criminal_charge_sentencing_weight']['does_not_close_any_civil_or_organizational_paths'])

class StatutoryToPracticeEvidenceHandoff(unittest.TestCase):
    """Public FINAL judgments only; practice-narrowing mutations are synthetic.

    Full original controller is invoked, not a one-node sentencing helper.
    The judgment's disclosed term is NEVER passed as a case input.
    """
    @classmethod
    def setUpClass(cls):
        cls.spc=make_case('SYNTHETIC_OFFICE',SOURCE_SYNTHETIC_OFFICE,'民事系列程序—司法工作人员责任—相应刑责候选',ROWS9[:-1])
        cls.spp=make_case('SPP213',SOURCE_213,'多个民事程序—刑事监督—公职人员责任候选',ROWS213[:20])
        cls.r9=run_unified_case(cls.spc)
        cls.r213=run_unified_case(cls.spp)

    def test_s1_statutory_options_not_gone_if_receipt_amount_missing(self):
        p=next(x for x in self.r9['criminal_charge_sentencing_weight']['person_charge_candidates']
               if x['subject_actor_id']=='SYNTHETIC_OFFICIAL_A' and x['charge_id']=='ACCEPT_BRIBE')
        tiers=p['statutory_punishment_options']
        self.assertGreaterEqual(len(tiers),5)
        self.assertTrue(all(t['official_source_url'] and t['conditions'] for t in tiers))
        self.assertIsNone(p['selected_statutory_tier_id'])
        self.assertIsNone(p['practice_sentence_interval_months'])
        self.assertTrue(p['legal_statutory_options_do_not_require_case_specific_exhibits'])

    def test_s2_fraud_old_era_three_statutory_tiers_and_no_fake_practice_band(self):
        ps=[x for x in self.r213['criminal_charge_sentencing_weight']['person_charge_candidates']
            if x['charge_id']=='PROJECT_FRAUD']
        self.assertGreaterEqual(len(ps),1)
        for p in ps:
            tiers=p['statutory_punishment_options']
            self.assertEqual({x['tier_id'] for x in tiers},
                             {'266_LARGE','266_HUGE','266_EXTREMELY_HUGE'})
            self.assertTrue(all(x['valid_from']=='1997-10-01' for x in tiers))
            self.assertIsNone(p['practice_sentence_interval_months'])
        self.assertTrue(self.r213['path_integrity']['passed'])

    def test_s3_office_law_always_lists_general_and_aggravated(self):
        x=next(x for x in self.r9['criminal_charge_sentencing_weight']['person_charge_candidates']
               if x['charge_id']=='OFFICE_ABUSE')
        self.assertEqual(len(x['statutory_punishment_options']),4)
        self.assertIn('397_GENERAL',{t['tier_id'] for t in x['statutory_punishment_options']})
        self.assertTrue(self.r9['path_integrity']['passed'])

    def test_s4_undated_bribery_never_selects_pre2015_tier_as_finding(self):
        c=deepcopy(self.spc)
        p=next(x for x in self.r9['criminal_charge_sentencing_weight']['person_charge_candidates']
               if x['charge_id']=='ACCEPT_BRIBE')
        ref=self.r9['origin_master_action_ledger']['actions'][-1].get('evidence_refs') or []
        c['verified_sentencing_tier_selection']=[{'subject_actor_id':p['subject_actor_id'],
                'charge_id':'ACCEPT_BRIBE','tier_id':'383_1997_100K_PLUS','verified':True,
                'official_norm_source':'synthetic:norm','norm_article':'383','effective_version':'1997',
                'verified_elements':['synthetic:amount'],'original_evidence_refs':ref}]
        with self.assertRaisesRegex(AssertionError,'act era'):
            run_unified_case(c)

    def test_s5_unrelated_person_cannot_supply_tier_or_guideline(self):
        c=deepcopy(self.spp)
        c['verified_sentencing_tier_selection']=[{'subject_actor_id':'NOT_IN_CASE',
                'charge_id':'PROJECT_FRAUD','tier_id':'266_HUGE','verified':True}]
        with self.assertRaisesRegex(AssertionError,'unconnected actor'):
            run_unified_case(c)

    def test_s6_practice_sentencing_rejected_without_selected_statutory_tier(self):
        c=deepcopy(self.spp)
        c['verified_practice_sentencing_intervals']=[{'subject_actor_id':'BUSINESS_A',
            'charge_id':'PROJECT_FRAUD','min_months':36,'max_months':60,'verified':True,
            'official_guideline_source':'synthetic:guideline','effective_version':'2011',
            'adjustment_reason':'synthetic test'}]
        with self.assertRaisesRegex(AssertionError,'selected statutory tier'):
            run_unified_case(c)

    def test_s7_even_explicit_evidence_factors_do_not_invent_months(self):
        c=deepcopy(self.spp)
        p=next(x for x in self.r213['criminal_charge_sentencing_weight']['person_charge_candidates']
               if x['subject_actor_id']=='BUSINESS_A' and x['charge_id']=='PROJECT_FRAUD')
        action=next(x for x in self.r213['origin_master_action_ledger']['actions']
                    if x['action_id']==p['subject_direct_action_ids'][0])
        c['sentencing_factor_evidence']=[{'subject_actor_id':'BUSINESS_A',
            'charge_id':'PROJECT_FRAUD','factor_type':'MITIGATING',
            'original_evidence_refs':action['evidence_refs'],'verified':False}]
        o=run_unified_case(c)['criminal_charge_sentencing_weight']['person_charge_candidates']
        row=next(x for x in o if x['subject_actor_id']=='BUSINESS_A' and x['charge_id']=='PROJECT_FRAUD')
        self.assertEqual(len(row['sentence_adjustment_evidence_ledger']),1)
        self.assertIsNone(row['practice_sentence_interval_months'])
    def test_s8_synthetic_verified_norm_and_guideline_can_narrow_without_verdict(self):
        # Contract test ONLY: simulated verification, not genuine source proof.
        c=deepcopy(self.spp)
        person=next(x for x in self.r213['criminal_charge_sentencing_weight']['person_charge_candidates']
                    if x['subject_actor_id']=='BUSINESS_A' and x['charge_id']=='PROJECT_FRAUD')
        act=next(x for x in self.r213['origin_master_action_ledger']['actions']
                 if x['action_id']==person['subject_direct_action_ids'][0])
        src=act['evidence_refs']
        c['verified_sentencing_tier_selection']=[{'subject_actor_id':'BUSINESS_A',
             'charge_id':'PROJECT_FRAUD','tier_id':'266_HUGE','verified':True,
             'official_norm_source':'synthetic:verified_statute_snapshot',
             'norm_article':'刑法266条','effective_version':'1997修订',
             'verified_elements':['synthetic:amount_check'], 'original_evidence_refs':src}]
        c['verified_practice_sentencing_intervals']=[{'subject_actor_id':'BUSINESS_A',
             'charge_id':'PROJECT_FRAUD','min_months':54,'max_months':84,
             'official_guideline_source':'synthetic:verified_guideline_snapshot',
             'effective_version':'1997', 'adjustment_reason':'synthetic independent sentencing factors',
             'original_evidence_refs':src,'verified':True}]
        out=run_unified_case(c)
        row=next(x for x in out['criminal_charge_sentencing_weight']['person_charge_candidates']
                 if x['subject_actor_id']=='BUSINESS_A' and x['charge_id']=='PROJECT_FRAUD')
        self.assertEqual(row['selected_statutory_tier_id'],'266_HUGE')
        self.assertEqual(row['practice_sentence_interval_months']['min_months'],54)
        self.assertEqual(row['practice_sentence_interval_months']['max_months'],84)
        self.assertTrue(out['path_integrity']['passed'])
        self.assertEqual(row, next(x for x in out['strategy_six_questions']['person_statute_practice_sentence_continuation']
                                   if x['subject_actor_id']=='BUSINESS_A' and x['charge_id']=='PROJECT_FRAUD'))
        self.assertTrue(row['guilt_and_final_quantum_not_inferred'])

    def test_s9_practice_guideline_cannot_exceed_legal_upper_limit(self):
        c=deepcopy(self.spp)
        person=next(x for x in self.r213['criminal_charge_sentencing_weight']['person_charge_candidates']
                    if x['subject_actor_id']=='BUSINESS_A' and x['charge_id']=='PROJECT_FRAUD')
        src=next(x['evidence_refs'] for x in self.r213['origin_master_action_ledger']['actions']
                 if x['action_id']==person['subject_direct_action_ids'][0])
        c['verified_sentencing_tier_selection']=[{'subject_actor_id':'BUSINESS_A',
             'charge_id':'PROJECT_FRAUD','tier_id':'266_HUGE','verified':True,
             'official_norm_source':'synthetic:norm','norm_article':'266',
             'effective_version':'1997','verified_elements':['simulated'],
             'original_evidence_refs':src}]
        c['verified_practice_sentencing_intervals']=[{'subject_actor_id':'BUSINESS_A',
             'charge_id':'PROJECT_FRAUD','min_months':60,'max_months':180,
             'official_guideline_source':'synthetic:practice','effective_version':'1997',
             'adjustment_reason':'synthetic factor','original_evidence_refs':src,
             'verified':True}]
        with self.assertRaisesRegex(AssertionError,'within independently selected'):
            run_unified_case(c)
