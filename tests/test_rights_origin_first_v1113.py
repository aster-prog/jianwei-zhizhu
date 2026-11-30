"""Right/person origin precedes judicial procedure; true public-power duties stay distinct.
Synthetic fixtures; neither entitlement nor wrongdoing is presumed.
"""
import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import choice_chain_core as c

class FakeCore:
    def run_unified_case(self,case):
        assert 'rights_origin_first' in case, 'prior rights never reached the existing controller'
        return {'neural_conduction':{'passed':True},'responsibility_ledger':[
            {'domain':d,'path_id':'PATH:'+d} for d in c.DOMAINS], 'strategy_six_questions':{}}

def base():
    return {'claim':'维护原告财产和完整诉讼机会','claimant_actor_id':'P','case_type':'民事',
      'case_family':{'project_id':'ONE_CONTRACT','cases':[
        {'case_id':'FIRST','actors':{'P':{'role':'原告'},'D':{'role':'被告'}},
         'pre_filing_choices':[{'record_id':'prepare','actor_id':'P','event_type':'SELECT_CLAIM','source_ref':'contract_original','occurred_at':'2025-01-01'}],
         'original_procedure_records':[{'record_id':'reply','actor_id':'D','event_type':'DEFEND','source_ref':'response','occurred_at':'2025-02-01'}]}
       ]},'substantive_right_claims':[{'right_holder_id':'P','right_type':'RETURN_PROPERTY',
         'claim_id':'property','case_id':'FIRST','source_ref':'original_contract'}]}

class RightOriginReconstruction(unittest.TestCase):
    def run_case(self,item=None):return c.run_unified_case(item or base(),existing_controller=FakeCore())
    def test_original_interest_precedes_filing(self):
        x=self.run_case();r=x['rights_origin_first'];
        interest=next(y for y in r['rights'] if y['right_or_power_kind']=='RETURN_PROPERTY')
        self.assertEqual(interest['source_refs'],['original_contract']);self.assertFalse(interest['right_is_established']);
        self.assertIn('prepare', str(interest['origin_action_refs']))
        self.assertEqual(x['execution_order'][2],'generate_preexisting_rights_and_conditional_procedural_opportunities_before_classifying_actions')
    def test_pre_lawsuit_right_without_a_procedure_survives_to_petition(self):
        case={'claim':'维护尚未起诉的权益','substantive_right_claims':[{'right_holder_id':'P','right_type':'PROPERTY','source_ref':'receipt'}]}
        x=self.run_case(case);r=x['rights_origin_first']
        self.assertEqual(len(r['action_right_links']),0)
        self.assertTrue(any(a['right_or_power_kind']=='PROPERTY' for a in x['strategy_six_questions']['rights_generated_claimant_requests']))
        self.assertEqual(x['preissue_choice_conduction']['nodes'],[])
    def test_party_filing_not_equated_to_proven_entitlement(self):
        x=self.run_case();rs=[r for r in x['rights_origin_first']['rights'] if r['role_class']=='PARTY']
        self.assertTrue(rs);self.assertTrue(all(r['right_is_established'] is False for r in rs))
        self.assertIn('STATUTORY_FILING_CONDITIONS',[r['activation_predicate'] for r in rs])
    def test_two_sides_procedural_rights_are_different_from_outcome(self):
        x=self.run_case();p=x['rights_origin_first']['rights']
        self.assertTrue(any(r['actor_id']=='FIRST::D' and r['right_or_power_kind']=='DEFENCE_AND_RESPONSE' for r in p))
        self.assertTrue(any(r['actor_id']=='FIRST::P' and r['right_or_power_kind']=='ACCESS_TO_JUDICIAL_RELIEF' for r in p))
    def test_evidence_route_receives_upstream_rights(self):
        x=self.run_case();n=next(n for n in x['preissue_choice_conduction']['nodes'] if n['record_id']=='prepare');
        self.assertTrue(n['upstream_right_or_power_ids'])
        self.assertTrue(any(a['origin_right_or_power_ids'] for a in x['rights_origin_first']['action_right_links']))
    def test_official_power_not_private_litigation_right(self):
        item={'claim':'审判行为核验','case_family':{'cases':[{'case_id':'C','actors':{'J':{'role':'审判员'}},
          'official_actions':[{'record_id':'decision','decision_maker_id':'J','event_type':'PROCEDURAL_DECISION','source_ref':'case_log'}]}]}}
        x=self.run_case(item);rs=x['rights_origin_first']['rights']
        self.assertEqual(len(rs),1)
        self.assertEqual(rs[0]['right_or_power_kind'],'OFFICIAL_POWER_NOT_PRIVATE_ENTITLEMENT')
        self.assertTrue(rs[0]['official_office_is_not_private_entitlement'])
        self.assertTrue(x['preissue_choice_conduction']['nodes'][0]['upstream_right_or_power_ids'])
    def test_witness_testimony_follows_person_rights_and_duties(self):
        item={'claim':'证人具体行为','actors':{'W':{'role':'证人'}},'witness_statements':[
            {'record_id':'w','actor_id':'W','event_type':'WITNESS_STATEMENT','source_ref':'interview'}]}
        x=self.run_case(item)
        self.assertTrue(any(r['role_class']=='WITNESS' for r in x['rights_origin_first']['rights']))
        self.assertTrue(x['rights_origin_first']['action_right_links'][0]['origin_right_or_power_ids'])
    def test_actor_unknown_creates_right_identity_gap_not_fictitious_subject(self):
        item={'claim':'确认证据制作人','events':[{'record_id':'unknown','event_type':'EVIDENCE_COMPILED','source_ref':'video'}]}
        x=self.run_case(item);a=x['rights_origin_first']['action_right_links'][0]
        self.assertTrue(a['unknown_actor_gap']);self.assertEqual(a['origin_right_or_power_ids'],[])
    def test_actual_denial_is_a_right_effect_candidate_not_final_illegality(self):
        item=base();item['case_family']['cases'][0]['original_procedure_records'].append(
          {'record_id':'deny','decision_maker_id':'J','professional_role':'审判员','event_type':'PROCEDURAL_DECISION',
           'source_ref':'minutes','procedure_effect':'DENY'})
        x=self.run_case(item);e=next(a for a in x['rights_origin_first']['action_right_links'] if 'deny' in a['action_id'])
        self.assertEqual(e['action_effect_on_rights'],'POSSIBLE_RESTRICTION_REQUIRES_RIGHT_EFFECT_PROOF')
        self.assertFalse(any(r['right_is_established'] for r in x['rights_origin_first']['rights']))
    def test_deleted_petitition_for_unexercised_right_stops(self):
        x=self.run_case();x['strategy_six_questions']['rights_generated_claimant_requests'].pop()
        with self.assertRaisesRegex(AssertionError,'unexercised right'):c.validate(x)
    def test_detached_right_in_sequence_stops(self):
        x=self.run_case();x['preissue_choice_conduction']['nodes'][0]['upstream_right_or_power_ids']=[]
        with self.assertRaisesRegex(AssertionError,'rights-to-procedure'):c.validate(x)
    def test_deleted_action_right_link_stops(self):
        x=self.run_case();x['strategy_six_questions']['rights_generated_claimant_actions'].clear()
        with self.assertRaisesRegex(AssertionError,'rights failed to generate'):c.validate(x)
    def test_right_activation_predicate_is_mandatory(self):
        x=self.run_case();x['rights_origin_first']['rights'][0]['activation_predicate']=''
        with self.assertRaisesRegex(AssertionError,'right origin'):c.validate(x)
    def test_right_status_never_upgrades_from_unverified_judgment(self):
        item=base();item['case_family']['cases'][0]['original_procedure_records'].append(
          {'record_id':'judgment','actor_id':'J','event_type':'JUDGMENT','source_ref':'court_judgment'})
        x=self.run_case(item)
        self.assertTrue(all(r['right_is_established'] is False for r in x['rights_origin_first']['rights']))
    def test_rights_and_paths_still_cover_three_domains(self):
        x=self.run_case();self.assertEqual({r['domain'] for r in x['responsibility_ledger']},set(c.DOMAINS))
        self.assertEqual({a['right_id'] for a in x['strategy_six_questions']['rights_generated_claimant_requests']},set(x['rights_origin_first']['right_ids']))
    def test_right_candidate_not_invented_for_unrelated_case(self):
        item=base();item['case_corpus']=[{'case_id':'UNRELATED','contract_id':'ELSE','actors':{'U':{'role':'被告'}},
          'original_procedure_records':[{'record_id':'remote','actor_id':'U','event_type':'JUDGMENT','source_ref':'other'}]}]
        x=self.run_case(item);self.assertFalse(any(r['case_id']=='UNRELATED' for r in x['rights_origin_first']['rights']))

    def test_evidence_route_claimant_request_is_right_linked(self):
        x=self.run_case();rows=x['strategy_six_questions']['evidence_burden_proof_actions']
        self.assertTrue(rows)
        self.assertTrue(any(row.get('upstream_right_or_power_ids') for row in rows))
    def test_removing_evidence_right_link_stops(self):
        x=self.run_case();row=next(row for row in x['strategy_six_questions']['evidence_burden_proof_actions']
                             if row.get('upstream_right_or_power_ids'))
        row['upstream_right_or_power_ids']=[]
        with self.assertRaisesRegex(AssertionError,'evidence burden proof standard'):c.validate(x)
    def test_removing_norm_right_link_stops(self):
        x=self.run_case();row=next(row for row in x['strategy_six_questions']['norm_to_claimant_actions']
                             if row.get('upstream_right_or_power_ids'))
        row['upstream_right_or_power_ids']=[]
        with self.assertRaisesRegex(AssertionError,'rights origin severed before law'):c.validate(x)
    def test_rights_terminal_gate_is_real(self):
        x=self.run_case();self.assertTrue(x['rights_origin_terminal_gate']['passed'])
        self.assertEqual(x['rights_origin_terminal_gate']['recognized_right_or_power_candidates'],len(x['rights_origin_first']['rights']))
        x['rights_origin_terminal_gate']['passed']=False
        with self.assertRaisesRegex(AssertionError,'origin right-to-request'):c.validate(x)

if __name__=='__main__':unittest.main()
