"""Mutation tests for the canonical five-stage liability + eight-stage rights nerve.
Only the legal providers are stubbed; the public controller and audits are real.
"""
import types
import unittest
from unittest.mock import patch
from pathlib import Path
import importlib.util
from copy import deepcopy
spec=importlib.util.spec_from_file_location('jwz_neural',Path(__file__).resolve().parents[1]/'scripts/litigation_core.py')
core=importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)
STAGES=('intake','fact_network','liability','strategy','final_output')
DOMAINS=('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL')


def provider(case):
    events=case.get('events') or [{'id':'CASE_REVIEW_PENDING_EVENTS'}]
    rows=[]
    for event in events:
        eid=str(event['id'])
        for domain in DOMAINS:
            rows.append({'path_id':f'{eid}:{domain}', 'event_id':eid,'domain':domain,
                         'state':'PENDING', 'trace':{k:{'state':'PENDING'} for k in STAGES}})
    pipeline={stage:{r['path_id']:'PENDING' for r in rows} for stage in STAGES}
    return {'protected_goal':case['claim'], 'event_chronology':[{'event_id':str(e['id'])} for e in events],
        'responsibility_ledger':rows,'responsibility_pipeline':pipeline,'path_integrity':{'passed':True},
        'foreign_litigation':{'claimant_procedural_rights_first':[]},
        'strategy_six_questions':{'action_owner_target_document_deadline_status':[{'path_id':p['path_id']} for p in rows],'rights_to_preserve':[]}}

class NeuralMutationTests(unittest.TestCase):
    def run_case(self,case):
        old=core._load
        def load(name,path):
            return types.SimpleNamespace(run_unified_case=provider) if name=='jwz_interregional_provider' else old(name,path)
        with patch.object(core,'_load',side_effect=load):return core.run_unified_case(case)

    def data(self):
        return {'claim':'争取程序救济，追究个人、单位及组织责任','procedural_identity':'原告',
                'events':[{'id':'e1','time':'2024-06-01'},{'id':'e2','time':'2024-07-01'}],
                'procedural_issues':[{'id':'right1','kind':'质证','event_ids':['e1'],
                 'evidence_refs':['D1','D2']}],
                'documents':[{'doc_id':'D1','source_root':'same'}, {'doc_id':'D2','source_root':'same'}]}

    def test_one_graph_three_branches_per_event(self):
        out=self.run_case(self.data())
        self.assertEqual(out['neural_conduction']['shared_events'],2)
        self.assertEqual(out['neural_conduction']['liability_paths'],6)
        self.assertTrue(out['neural_conduction']['one_shared_fact_network'])

    def test_event_exact_right_not_attached_to_other_event(self):
        out=self.run_case(self.data())
        rights=[r for r in out['procedural_rights_ledger'] if r['issue_id']=='right1']
        self.assertEqual(len(rights),1)
        self.assertEqual(rights[0]['liability_link_scope'],'EVENT_EXACT')
        self.assertEqual(len(rights[0]['linked_liability_path_ids']),3)
        self.assertTrue(all(x.startswith('e1:') for x in rights[0]['linked_liability_path_ids']))
        self.assertTrue(all(not row.get('procedural_right_refs') for row in out['responsibility_ledger'] if row['event_id']=='e2'))

    def test_user_selected_foreign_event_path_rejected(self):
        c=self.data();c['procedural_issues'][0]['linked_liability_path_ids']=['e2:UNIT_CIVIL']
        with self.assertRaisesRegex(ValueError,'beyond its evidenced event'):self.run_case(c)

    def test_unregistered_event_ref_fails_not_assumed(self):
        c=self.data();c['procedural_issues'][0]['event_ids']=['future']
        with self.assertRaisesRegex(ValueError,'unknown event'):self.run_case(c)

    def test_repeated_source_is_one_source(self):
        out=self.run_case(self.data());r=next(r for r in out['procedural_rights_ledger'] if r['issue_id']=='right1')
        self.assertEqual(r['evidence_audit']['independent_root_count'],1)

    def test_liability_path_deletion_prevents_passing_gate(self):
        out=self.run_case(self.data());out['responsibility_pipeline']['strategy'].pop('e1:UNIT_CIVIL')
        with self.assertRaisesRegex(AssertionError,'liability domain disappeared'):core._conduct_neural_conduction(out,out['procedural_rights_ledger'])

    def test_no_removal_of_organizational_branch(self):
        out=self.run_case(self.data());out['responsibility_ledger']=[r for r in out['responsibility_ledger'] if r['domain']!='ORGANIZATIONAL']
        with self.assertRaisesRegex(AssertionError,'liability domain disappeared'):core._conduct_neural_conduction(out,out['procedural_rights_ledger'])

    def test_reverse_right_nerve_cannot_be_removed(self):
        out=self.run_case(self.data());r=next(r for r in out['procedural_rights_ledger'] if r['issue_id']=='right1')
        route=next(p for p in out['responsibility_ledger'] if p['path_id'] in r['linked_liability_path_ids'])
        route['trace']['final_output']['procedural_right_ids'].remove(r['right_id'])
        with self.assertRaisesRegex(AssertionError,'reverse legal-right nerve'):core._validate(out)

    def test_claimant_final_request_cannot_be_deleted(self):
        out=self.run_case(self.data());out['strategy_six_questions']['action_owner_target_document_deadline_status']=[x for x in out['strategy_six_questions']['action_owner_target_document_deadline_status'] if not x.get('right_id')]
        with self.assertRaisesRegex(AssertionError,'right disappeared from final requests'):core._validate(out)

    def test_role_operator_dropout_fails_even_if_liability_survives(self):
        out=self.run_case(self.data())
        out['role_duty_handoff_audit']={'operators_started':1,'all_exact_event_links_transmitted':True}
        out['role_duty_obligation_audit']={'duty_ledger':[{'operator_id':'DUTY:one','liability_links':{
            'PERSONAL_CRIMINAL':['e1:PERSONAL_CRIMINAL'],'UNIT_CIVIL':['e1:UNIT_CIVIL'],'ORGANIZATIONAL':['e1:ORGANIZATIONAL']}}]}
        with self.assertRaisesRegex(AssertionError,'role duty obligation lost'):core._conduct_neural_conduction(out,out['procedural_rights_ledger'])

    def test_unverified_procedural_closure_blocked(self):
        c=self.data();c['procedural_actions']={'right1':{'state':'CLOSED_LEGAL','reason':'无证据'}}
        with self.assertRaisesRegex(ValueError,'exclusion'):self.run_case(c)

    def test_right_attack_and_substantive_paths_remain_distinct(self):
        out=self.run_case(self.data())
        self.assertEqual(set(out['substantive_realization'])-{'rights_linked'}, {'personal_criminal','unit_civil','organizational'})
        self.assertTrue(out['neural_conduction']['passed'])

if __name__=='__main__': unittest.main()
