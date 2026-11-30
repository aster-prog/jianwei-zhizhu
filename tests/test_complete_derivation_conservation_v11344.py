"""Independent synthetic proof: 0 → ±1 → ±2 → original three paths/five stages."""
import copy
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import authority_universe as law

DOMAINS=law.DOMAINS
STAGES=law.STAGES


def synthetic(*, breach=False, prohibition_candidate=False, source='ORIGINAL:1'):
    aid='SYN:A1';actor='ACTOR_X'
    action={'action_id':aid,'case_id':'SYN','actor_ids':[actor],
        'record_id':'R1','occurred_at':'2026-02-01','source_root':source,
        'source_record_digest':'PROV_DIGEST_1','evidence_refs':[source],
        'original_human_context':'某工作人员作出待核的程序选择',
        'investigation_seed':{'reported_abnormality':'异常行为待查'},
        'responsibility_exact_path_ids_by_domain':{d:[f'ROUTE:{d}'] for d in DOMAINS}}
    routes=[{'path_id':f'ROUTE:{d}','event_id':aid,'domain':d,
             'trace':{stage:{} for stage in STAGES}} for d in DOMAINS]
    duty=[{'operator':'PROHIBITED_CONDUCT','actual_event_ids':[aid],
           'applicable_law_candidates':['示例禁止性规范第X条（需核实）']}] if prohibition_candidate else []
    case={'case_id':'SYN','official_article_fetch_limit':0,'offline_statutory_review':True,
          'documents':[],'events':([{'id':'R1','prohibited_conduct_alleged':True}]
                    if breach else [])}
    out={'origin_master_action_ledger':{'actions':[action],
            'connected_human_choice_network':{'edges':[]}},
         'responsibility_ledger':routes,'strategy_six_questions':{},
         'role_duty_obligation_audit':{'roles':[],'duty_ledger':duty},
         'role_sanction_feedback':{'actions':[]}}
    law.attach(case,out);law.verify(out)
    return case,out


class CompleteDerivationConservation(unittest.TestCase):
    def test_prohibited_norm_candidate_does_not_prove_breach(self):
        _,out=synthetic(prohibition_candidate=True)
        first=out['legal_authority_universe']['signed_origin_derivation']['branch_rows'][0]
        second=out['legal_authority_universe']['second_layer_derivation']['second_layer_rows'][0]
        self.assertEqual(first['signed_branch'],'POSITIVE_PLUS_ONE_OPEN')
        self.assertEqual(first['event_prohibition_norm_candidates'],['示例禁止性规范第X条（需核实）'])
        self.assertEqual(second['inherited_prohibition_norm_candidates'],first['event_prohibition_norm_candidates'])
        self.assertTrue(first['norm_candidates_are_not_breach_proof'])

    def test_explicit_breach_opens_negative_and_inherits_prohibition(self):
        _,out=synthetic(breach=True,prohibition_candidate=True)
        first=out['legal_authority_universe']['signed_origin_derivation']['branch_rows'][0]
        second=out['legal_authority_universe']['second_layer_derivation']['second_layer_rows'][0]
        self.assertTrue(first['normative_breach_allegation'])
        self.assertEqual(second['second_layer_state'],'NEGATIVE_TWO_CRIME_PROOF')
        self.assertGreater(len(second['legal_review_ids']),0)

    def test_every_domain_stage_keeps_all_three_layers(self):
        _,out=synthetic(prohibition_candidate=True)
        first=out['legal_authority_universe']['signed_origin_derivation']['branch_rows'][0]
        second=out['legal_authority_universe']['second_layer_derivation']['second_layer_rows'][0]
        for route in out['responsibility_ledger']:
            for entry in [route]+[route['trace'][stage] for stage in STAGES]:
                self.assertEqual(entry['signed_origin_action_id'],'SYN:A1')
                self.assertEqual(entry['signed_second_layer_source_action_id'],'SYN:A1')
                self.assertEqual(entry['signed_origin_branch'],first['signed_branch'])
                self.assertEqual(entry['signed_origin_norm_candidates'],second['inherited_prohibition_norm_candidates'])
                self.assertEqual(entry['signed_second_layer_norm_candidates'],first['event_prohibition_norm_candidates'])
                self.assertEqual(entry['signed_second_layer_review_ids'],second['legal_review_ids'])
                self.assertEqual(len(entry['statutory_element_reverse_inquiry_ids']),len(second['statutory_element_inquiry_ids']))

    def test_derived_projection_does_not_alias_stage_mutations(self):
        _,out=synthetic(prohibition_candidate=True)
        route=out['responsibility_ledger'][0]
        route['trace']['final_output']['signed_origin_norm_candidates'].append('FORGED')
        self.assertNotIn('FORGED',route['signed_origin_norm_candidates'])
        self.assertNotIn('FORGED',route['trace']['intake']['signed_origin_norm_candidates'])
        with self.assertRaisesRegex(AssertionError,'signed branch lost'):
            law.verify(out)

    def test_tampered_root_norm_projection_rejected(self):
        _,out=synthetic(prohibition_candidate=True)
        for route in out['responsibility_ledger']:
            route['signed_origin_norm_candidates']=[]
            for stage in STAGES:route['trace'][stage]['signed_origin_norm_candidates']=[]
        with self.assertRaisesRegex(AssertionError,'signed branch lost'):
            law.verify(out)

    def test_forged_first_layer_norm_even_in_terminal_rejected(self):
        _,out=synthetic(prohibition_candidate=True)
        out['legal_authority_universe']['signed_origin_derivation']['branch_rows'][0]['event_prohibition_norm_candidates']=[]
        out['strategy_six_questions']['signed_origin_derivation']['branch_rows'][0]['event_prohibition_norm_candidates']=[]
        with self.assertRaisesRegex(AssertionError,'signed branch borrowed'):
            law.verify(out)

    def test_tampered_second_layer_digest_rejected(self):
        _,out=synthetic(prohibition_candidate=True)
        out['legal_authority_universe']['second_layer_derivation']['second_layer_rows'][0]['inherited_source_record_digest']='CORRUPTED'
        out['strategy_six_questions']['second_layer_derivation']['second_layer_rows'][0]['inherited_source_record_digest']='CORRUPTED'
        with self.assertRaisesRegex(AssertionError,'second-layer severed'):
            law.verify(out)

    def test_tampered_second_layer_norm_final_rejected(self):
        _,out=synthetic(prohibition_candidate=True)
        out['responsibility_ledger'][-1]['trace']['final_output']['signed_second_layer_norm_candidates']=[]
        with self.assertRaisesRegex(AssertionError,'second-layer disappeared'):
            law.verify(out)

    def test_route_projection_forbids_cross_actor_path(self):
        _,out=synthetic()
        route={r['path_id']:r for r in out['responsibility_ledger']}
        with self.assertRaisesRegex(AssertionError,'borrowed another event'):
            law._carry_exact_paths(route,'FORGED:A9',{'UNIT_CIVIL':['ROUTE:UNIT_CIVIL']},{'test':True})

    def test_candidate_without_specific_facets_cannot_be_marked_fact_supported(self):
        _,out=synthetic(breach=True)
        pending=[r for r in out['legal_authority_universe']['per_event_candidates']
                 if r['candidate_route'].startswith('CRIMINAL_') and not r['fact_facets']]
        self.assertTrue(pending)
        self.assertTrue(all(r['fact_supported_route_activation'] is False for r in pending))
        self.assertTrue(all(r['case_specific_crime_fact_status']==
            'STATUTORY_INQUIRY_ONLY_NO_CASE_SPECIFIC_CRIME_FACT_PROVED' for r in pending))
        pending[0]['fact_supported_route_activation']=True
        out['strategy_six_questions']['legal_authority_actionable_programs']=copy.deepcopy(
            out['legal_authority_universe']['per_event_candidates'])
        with self.assertRaisesRegex(AssertionError,'candidate fact gate was promoted'):
            law.verify(out)

    def test_missing_stage_is_not_silent(self):
        _,out=synthetic()
        route={r['path_id']:r for r in out['responsibility_ledger']}
        del route['ROUTE:UNIT_CIVIL']['trace']['final_output']
        with self.assertRaises(KeyError):
            law._carry_exact_paths(route,'SYN:A1',{'UNIT_CIVIL':['ROUTE:UNIT_CIVIL']},{'test':True})

    def test_receiving_domains_not_replaced_by_criminal_review(self):
        _,out=synthetic(breach=True)
        rows=out['responsibility_ledger']
        self.assertEqual({r['domain'] for r in rows},set(DOMAINS))
        self.assertEqual(len({r['path_id'] for r in rows}),3)
        self.assertTrue(all(len(r['trace'])==len(STAGES) for r in rows))

if __name__=='__main__':unittest.main()
