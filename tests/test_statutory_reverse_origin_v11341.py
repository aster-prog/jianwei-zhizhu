"""Independent invented events only; no actual case or confidential document."""
import copy
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import authority_universe as law

DOMAINS=law.DOMAINS
STAGES=law.STAGES


def synthetic():
    aid='TESTCASE_A::ACTION_1'
    paths={d:[f'PATH:{aid}:{d}'] for d in DOMAINS}
    action={'action_id':aid,'case_id':'TESTCASE_A','actor_ids':['TESTCASE_A::PERSON_X'],
        'source_root':'DOCUMENT_01','occurred_at':'2026-01-01',
        'original_human_context':'公司工作人员提交一份清单。',
        'choice_made':'SUBMIT_DOCUMENT','evidence_refs':['DOCUMENT_01'],
        'responsibility_exact_path_ids_by_domain':copy.deepcopy(paths)}
    routes=[{'path_id':pid,'event_id':aid,'domain':d,'trace':{s:{} for s in STAGES}}
            for d in DOMAINS for pid in paths[d]]
    result={'origin_master_action_ledger':{'actions':[action],
         'connected_human_choice_network':{'edges':[]}},
        'responsibility_ledger':routes,'strategy_six_questions':{},
        'role_duty_obligation_audit':{'roles':[],'duty_ledger':[]},
        'role_sanction_feedback':{'actions':[]}}
    case={'documents':[
        {'doc_id':'DOCUMENT_01','case_id':'TESTCASE_A','body':'公司工作人员提交了一份清单。'},
        {'doc_id':'DOCUMENT_02','case_id':'TESTCASE_A','body':'附银行流水记载收款后转账，原清单未对应此笔资金。'},
        {'doc_id':'DOCUMENT_03','case_id':'DIFFERENT_CASE','body':'案外人亦提到转账；身份及关联均待核。'}],
        'official_article_fetch_limit':0, 'offline_statutory_review':True}
    return case,result


class StatutoryReverseZeroRoot(unittest.TestCase):
    def setup_result(self):
        case,result=synthetic()
        law.attach(case,result)
        law.verify(result)
        return case,result

    def test_every_element_reopens_investigation_without_keywords(self):
        _,result=self.setup_result()
        net=result['legal_authority_universe']
        self.assertEqual(len(net['per_event_candidates']),0)  # no initial allegation
        total=sum(len(r['specific_elements_to_prove']) for r in law.load_registry()['routes'])
        self.assertEqual(len(net['per_event_element_proof_matrix']),total)
        self.assertTrue(net['element_reverse_discovery_is_not_keyword_gated'])
        self.assertTrue(all(row['status']=='ELEMENT_UNPROVED_REVERSE_SOURCE_REVIEW'
            for row in net['per_event_element_proof_matrix']))

    def test_originals_unmapped_are_leads_not_actor_proof(self):
        _,result=self.setup_result()
        rows=[x for x in result['legal_authority_universe']['per_event_element_proof_matrix']
              if x['candidate_law_route']=='CRIMINAL_FRAUD_266']
        leads=rows[0]['unassigned_source_document_leads']
        self.assertEqual({x['document_id'] for x in leads},{'DOCUMENT_02','DOCUMENT_03'})
        self.assertEqual(next(x['case_relation'] for x in leads if x['document_id']=='DOCUMENT_03'),
                         'CROSS_CASE_CONTEXT_ONLY')
        self.assertTrue(all(x['original_document_is_not_proof_of_actor_or_law_elements'] for x in leads))
        self.assertIn('BENEFIT_AND_FUNDS',rows[2]['element_inquiry_axes'])

    def test_each_exact_path_retains_inquiry_through_five_stages(self):
        _,result=self.setup_result()
        ids={x['inquiry_id'] for x in result['legal_authority_universe']['per_event_element_proof_matrix']}
        self.assertEqual(set(result['origin_master_action_ledger']['actions'][0]['statutory_element_reverse_inquiry_ids']),ids)
        for route in result['responsibility_ledger']:
            self.assertEqual(set(route['statutory_element_reverse_inquiry_ids']),ids)
            for stage in STAGES:
                self.assertEqual(set(route['trace'][stage]['statutory_element_reverse_inquiry_ids']),ids)

    def test_falsification_and_procedure_not_early_exoneration(self):
        _,result=self.setup_result()
        for row in result['legal_authority_universe']['per_event_element_proof_matrix']:
            self.assertTrue(row['contrary_evidence_status'])
            self.assertTrue(row['police_evidence_gathering_instructions_absent'])
            self.assertTrue(row['not_an_offense_or_judgment_finding'])
            self.assertTrue(row['relevant_existing_evidence_types'])

    def test_unread_original_does_not_claim_text_search(self):
        case,result=synthetic()
        case['documents'].append({'doc_id':'IMAGE_NOT_READ','case_id':'TESTCASE_A',
                                  'mime_type':'image/png','file_uri':'opaque://example'})
        with self.assertRaisesRegex(ValueError,'MACHINE_CONTEXT_KEYWORD_GATE_CLOSED'):law.attach(case,result)
        self.assertNotIn('legal_authority_universe',result)
        self.assertEqual(len(result['origin_master_action_ledger']['actions']),1)
        self.assertIn('IMAGE_NOT_READ',law._machine.build(case['documents'])['source_occurrence_ids'])

    def test_tamper_lost_reverse_program_detected(self):
        _,result=self.setup_result()
        result['strategy_six_questions']['statutory_element_offense_proof_matrix'].pop()
        with self.assertRaisesRegex(AssertionError,'reverse inquiry lost at final'):law.verify(result)

    def test_tamper_stage_erasure_detected(self):
        _,result=self.setup_result()
        result['responsibility_ledger'][-1]['trace']['final_output']['statutory_element_reverse_inquiry_ids']=[]
        with self.assertRaisesRegex(AssertionError,'disappeared at final_output'):law.verify(result)

    def test_tamper_actor_or_case_reassignment_detected(self):
        _,result=self.setup_result()
        row=result['legal_authority_universe']['per_event_element_proof_matrix'][0]
        row['original_actor_ids']=['SOMEONE_ELSE']
        result['strategy_six_questions']['statutory_element_offense_proof_matrix'][0]['original_actor_ids']=['SOMEONE_ELSE']
        with self.assertRaisesRegex(AssertionError,'lost source, facts'):law.verify(result)

    def test_every_supplied_carrier_indexed_without_keyword(self):
        _,result=self.setup_result()
        inventory=result['legal_authority_universe']['all_received_source_reverse_inventory']
        self.assertEqual([r['document_id'] for r in inventory],
                         ['DOCUMENT_01','DOCUMENT_02','DOCUMENT_03'])
        self.assertTrue(all(r['readable_text_sha256'] for r in inventory))
        self.assertEqual(inventory,result['strategy_six_questions']['all_received_source_reverse_inventory'])
        self.assertTrue(all(row['all_documents_must_be_reviewed_even_without_lexical_hit']
                            for row in result['legal_authority_universe']['per_event_element_proof_matrix']))

    def test_unread_original_indexed_not_claimed_scanned(self):
        case,result=synthetic()
        case['documents'].append({'doc_id':'UNREAD_IMAGE','mime_type':'image/png','file_uri':'opaque://photo'})
        with self.assertRaisesRegex(ValueError,'MACHINE_CONTEXT_KEYWORD_GATE_CLOSED'):law.attach(case,result)
        row=law._machine.build(case['documents'])['sources'][-1]
        self.assertEqual(row['doc_id'],'UNREAD_IMAGE')
        self.assertIn('NO_READABLE_SUPPLIED_TEXT',row['blocking_issues'])
        self.assertEqual(row['machine_fields'],[])

    def test_tampered_unmapped_document_inventory_rejected(self):
        _,result=self.setup_result()
        result['strategy_six_questions']['all_received_source_reverse_inventory'].pop()
        with self.assertRaisesRegex(AssertionError,'unmapped original material lost'):
            law.verify(result)

    def test_unmapped_behavior_without_offense_keywords_reappears_with_original(self):
        case,result=synthetic()
        case['documents'].append({'doc_id':'DOC_HIDDEN', 'case_id':'TESTCASE_A',
                                  'body':'2026年2月乙方签署并提交了另一份文件，未对应原行动。'})
        law.attach(case,result)
        rows=result['legal_authority_universe']['per_event_element_proof_matrix']
        leads=[lead for r in rows for lead in r['unassigned_source_document_leads']
               if lead['document_id']=='DOC_HIDDEN']
        self.assertTrue(leads)
        self.assertTrue(any('签署' in lead.get('original_excerpt','') for lead in leads))
        self.assertTrue(all(lead['not_yet_mapped_to_original_action'] for lead in leads))
        self.assertFalse(any('已证明犯罪' in str(lead) for lead in leads))

    def test_offense_hypotheses_deliver_element_proof_not_police_guide(self):
        _,result=self.setup_result()
        net=result['legal_authority_universe']
        all_crime=[r for r in law.load_registry()['routes'] if r['domain']=='PERSONAL_CRIMINAL']
        theories=net['per_event_offense_hypotheses']
        self.assertEqual(len(theories),len(all_crime))
        self.assertEqual(theories,result['strategy_six_questions']['offense_hypotheses_from_suspicion'])
        self.assertEqual({r['possible_offense'] for r in theories}, {r['title_zh'] for r in all_crime})
        for theory in theories:
            self.assertTrue(theory['elements_and_case_evidence'])
            self.assertTrue(theory['not_a_police_collection_plan'])
            for e in theory['elements_and_case_evidence']:
                self.assertTrue(e['element'])
                self.assertTrue(e['unproved_element_facts'])
                self.assertNotIn('取证步骤',str(e))

    def test_specific_original_passage_not_proof_of_actor_or_intent(self):
        _,result=self.setup_result()
        rows=result['legal_authority_universe']['per_event_element_proof_matrix']
        extracted=[p for r in rows for p in r['verbatim_original_passages'] if p['document_id']=='DOCUMENT_02']
        self.assertTrue(extracted)
        self.assertTrue(any('转账' in item['verbatim_excerpt'] for item in extracted))
        self.assertTrue(all(item['evidentiary_status']=='LOCATED_PASSAGE_NOT_ELEMENT_PROVED' for item in extracted))

    def test_crime_proof_output_loss_detected(self):
        _,result=self.setup_result()
        result['strategy_six_questions']['offense_hypotheses_from_suspicion'].pop()
        with self.assertRaisesRegex(AssertionError,'proof delivery lost'):law.verify(result)

    def test_illegal_police_guide_in_proof_matrix_detected(self):
        _,result=self.setup_result()
        result['legal_authority_universe']['per_event_element_proof_matrix'][0]['originals_to_retrieve']=['调取']
        result['strategy_six_questions']['statutory_element_offense_proof_matrix'][0]['originals_to_retrieve']=['调取']
        with self.assertRaisesRegex(AssertionError,'police evidence-collection'):law.verify(result)

    def test_rule_registry_missing_element_axis_detected(self):
        import json
        import tempfile
        from unittest.mock import patch
        raw=json.loads(law.REGISTRY.read_text(encoding='utf-8'))
        raw['routes'][0]['element_inquiry_axes'].pop()
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'invalid_registry.json'
            path.write_text(json.dumps(raw,ensure_ascii=False),encoding='utf-8')
            with patch.object(law,'REGISTRY',path):
                with self.assertRaisesRegex((AssertionError,Exception), 'reverse investigation mapping|schema'):
                    law.load_registry()



if __name__=='__main__':unittest.main()

class SignedNormAndCommonFactAnomalyTests(unittest.TestCase):
    """Invented facts: direct -1, +1 count, same-fact merge and exact paths."""

    def run_actions(self, anomalies=0, negative=False, another_case=False,
                    duplicate=False, remedial=False, unrelated=False):
        case,result=synthetic()
        case['documents']=[]
        case['case_family']={'project_id':'INVENTED_TRANSACTION','asserted_same_transaction':True,
                            'cases':[]}
        actions=[];routes=[]
        def put(i,body,abnormal=None,case_id='TESTCASE_A',date=None):
            aid=f'{case_id}::ACTION_{i}'
            ids={d:[f'PATH:{aid}:{d}'] for d in DOMAINS}
            action={'action_id':aid,'case_id':case_id,
                'record_id':f'ACTION_{i}',
                'actor_ids':[f'{case_id}::PERSON_X'],
                'occurred_at':date or f'2026-01-{i+1:02d}',
                'source_root':f'DOCUMENT_{i}','evidence_refs':[f'DOCUMENT_{i}'],
                'original_human_context':body,
                'investigation_seed':{'reported_abnormality':abnormal},
                'responsibility_exact_path_ids_by_domain':copy.deepcopy(ids)}
            actions.append(action)
            for d in DOMAINS:
                routes.append({'path_id':ids[d][0], 'event_id':aid, 'domain':d,
                    'trace':{s:{} for s in STAGES}})
        if negative:put(0,'工作人员伪造证据并交付案卷。')
        for i in range(anomalies):
            cid='TESTCASE_B' if another_case and i>=2 else 'TESTCASE_A'
            body=f'工作人员在同源程序中完成第{i+1}次选择。'
            if duplicate and i==anomalies-1:body=f'工作人员在同源程序中完成第{i}次选择。'
            put(i+1,body,'前后记录异常',cid,'2026-02-01' if duplicate and i in (anomalies-2,anomalies-1) else None)
        if remedial:put(11,'工作人员事后返还并补救。',date='2026-04-01')
        if unrelated:
            case['case_family']['asserted_same_transaction']=False
            case['case_family']['project_id']=''
            case['case_family']['cases']=[{'case_id':'TESTCASE_B','contract_id':'OTHER'}]
        result['origin_master_action_ledger']['actions']=actions
        result['responsibility_ledger']=routes
        law.attach(case,result)
        law.verify(result)
        return result

    def test_positive_three_not_joint_trigger(self):
        x=self.run_actions(3)
        f=x['legal_authority_universe']['signed_origin_derivation']['same_fact_families'][0]
        self.assertEqual(f['independent_related_anomaly_count'],3)
        self.assertFalse(f['criminal_inquiry_open'])

    def test_positive_four_standalone_crime_audit(self):
        x=self.run_actions(4)
        f=x['legal_authority_universe']['signed_origin_derivation']['same_fact_families'][0]
        self.assertEqual(f['branch_status'],'POSITIVE_FOURTH_ANOMALY_STANDALONE_NEGATIVE_HYPOTHESIS')
        self.assertTrue(f['criminal_inquiry_open'])
        self.assertEqual(len(f['hypotheses_by_statute']),12)
        self.assertTrue(f['joint_intent_communication_division_of_roles_to_prove'])

    def test_direct_negative_without_anomalies(self):
        x=self.run_actions(negative=True)
        f=x['legal_authority_universe']['signed_origin_derivation']['same_fact_families'][0]
        self.assertTrue(f['criminal_inquiry_open'])
        self.assertEqual(f['branch_status'],'NEGATIVE_ROOT_DIRECT_OFFENSE_INQUIRY')

    def test_positive_four_merges_existing_negative(self):
        x=self.run_actions(4,negative=True)
        f=x['legal_authority_universe']['signed_origin_derivation']['same_fact_families'][0]
        self.assertEqual(f['branch_status'],'NEGATIVE_ROOT_MERGED_WITH_POSITIVE_ANOMALIES')
        self.assertEqual(len(f['direct_negative_action_ids']),1)
        self.assertEqual(f['independent_related_anomaly_count'],4)

    def test_same_fact_two_proceedings_grouped(self):
        x=self.run_actions(4,another_case=True)
        families=x['legal_authority_universe']['signed_origin_derivation']['same_fact_families']
        self.assertEqual(len(families),1)
        self.assertEqual(len(families[0]['case_ids']),2)
        self.assertTrue(families[0]['criminal_inquiry_open'])

    def test_unrelated_proceedings_not_combined(self):
        x=self.run_actions(4,another_case=True,unrelated=True)
        families=x['legal_authority_universe']['signed_origin_derivation']['same_fact_families']
        self.assertEqual(len(families),2)
        self.assertTrue(all(not f['criminal_inquiry_open'] for f in families))

    def test_duplicate_assertions_no_double_count(self):
        x=self.run_actions(4,duplicate=True)
        families=x['legal_authority_universe']['signed_origin_derivation']['same_fact_families']
        self.assertEqual(families[0]['independent_related_anomaly_count'],3)
        self.assertFalse(families[0]['criminal_inquiry_open'])

    def test_remedial_subitem_not_an_independent_anomaly(self):
        x=self.run_actions(3,negative=True,remedial=True)
        f=x['legal_authority_universe']['signed_origin_derivation']['same_fact_families'][0]
        self.assertEqual(f['independent_related_anomaly_count'],3)
        self.assertEqual(len(f['remedial_and_concealment_subitems']),1)
        self.assertTrue(f['remedial_and_concealment_subitems'][0]['parent_negative_action_id'])

    def test_cross_person_and_all_five_stages_preserved(self):
        x=self.run_actions(4,another_case=True,negative=True)
        law._verify_signed_origin_derivation(x)
        changed=copy.deepcopy(x)
        item=next(r for r in changed['responsibility_ledger'] if r['domain']=='UNIT_CIVIL')
        item['trace']['final_output'].pop('signed_origin_action_id')
        with self.assertRaises(AssertionError):law._verify_signed_origin_derivation(changed)

    def test_tampered_threshold_or_actor_detected(self):
        x=self.run_actions(4)
        y=copy.deepcopy(x)
        y['legal_authority_universe']['signed_origin_derivation']['same_fact_families'][0]['fourth_anomaly_joint_crime_audit_trigger']=False
        with self.assertRaises(AssertionError):law._verify_signed_origin_derivation(y)
        y=copy.deepcopy(x)
        y['origin_master_action_ledger']['actions'][0]['signed_origin_derivation']['actor_ids']=['OTHER_PERSON']
        with self.assertRaises(AssertionError):law._verify_signed_origin_derivation(y)
