"""Public/synthetic 0-root chronology & knowledge context, no private dossier."""
import copy,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import choice_chain_core as core
import fact_temporal_context as temporal


def context_case():
    root='PUBLIC_SYNTHETIC_CONTRACT'
    return {'claim':'按合同与交易事实核验程序行为及交叉责任，不制造犯罪结论',
        'case_id':root,'offline_statutory_review':True,'official_article_fetch_limit':0,
        'case_type':'民事','actors':{'A':{'role':'合同当事人'},'B':{'role':'合同当事人'}},
        'participant_actions':[
          {'record_id':'SIGN','actor_id':'A','event_type':'CONTRACT_FORMATION',
           'occurred_at':'2026-08-10','contract_id':'CONTRACT-C','source_ref':'PUBLIC:AGREEMENT',
           'description':'双方签署一项项目合同。'},
          {'record_id':'PREP','actor_id':'A','event_type':'PREPARATION',
           'occurred_at':'2026-09-02','contract_id':'CONTRACT-C',
           'contract_signed_at':'2026-08-10','agreed_start_at':'2026-09-20',
           'preparation_period':{'start':'2026-08-20','end':'2026-09-19'},
           'signatory_ids':['A'],'source_ref':'PUBLIC:PREP',
           'description':'依8月合同开展筹备。'},
          {'record_id':'WORK','actor_id':'A','event_type':'CONTRACT_PERFORMANCE',
           'occurred_at':'2026-09-20','contract_id':'CONTRACT-C',
           'contract_signed_at':'2026-8-10','agreed_start_at':'2026-09-20',
           'signatory_ids':['A'],'source_ref':'PUBLIC:PERFORMANCE',
           'description':'依约开始实际履行。'},
          {'record_id':'HEARING','actor_id':'A','event_type':'FILE_CLAIM',
           'occurred_at':'2026-10-01','contract_id':'CONTRACT-C',
           'source_ref':'PUBLIC:PROCEDURE','description':'事后提起诉讼。'},
          {'record_id':'OTHER','actor_id':'B','event_type':'CONTRACT_PERFORMANCE',
           'occurred_at':'2026-09-20','contract_id':'UNRELATED-D',
           'source_ref':'PUBLIC:OTHER','description':'另一交易的同日履行。'}]}

class RealWorldTemporalContext(unittest.TestCase):
    def test_nonpadded_dates_and_precision_do_not_partition(self):
        self.assertEqual(temporal.relative('2026-9-30','2026-10-01'),'BEFORE')
        self.assertEqual(temporal.relative('2026-08','2026-09-20'),'BEFORE')
        self.assertEqual(temporal.relative('2026-09','2026-09-20'),'SAME_OR_PRECISION_OVERLAP_NO_PROVEN_ORDER')
        self.assertEqual(temporal.relative('bad','2026-09-20'),'TEMPORAL_ORDER_NOT_ESTABLISHED')
    def test_contract_preparation_start_and_procedure_remain_one_fact_circle(self):
        c=context_case();root=core._participant_root(c);graph=root['real_world_fact_context_network']
        by_record={a['record_id']:a['action_id'] for a in root['actions']}
        linked=[e for e in graph['fact_context_edges'] if e['relation_type']=='SAME_IDENTIFIED_TRANSACTION_CONTEXT']
        contract={by_record[x] for x in ('SIGN','PREP','WORK','HEARING')}
        self.assertTrue(all(e['from_action_id'] in contract and e['to_action_id'] in contract for e in linked))
        self.assertGreaterEqual(len(linked),3)
        self.assertFalse(any(by_record['OTHER'] in (e['from_action_id'],e['to_action_id']) for e in linked))
        # Distinct real-world timing roles are retained, not date-based modules.
        work=next(x for x in graph['fact_context_rows'] if x['action_id']==by_record['WORK'])
        self.assertEqual(work['agreement_formation_date'],'2026-8-10')
        self.assertEqual(work['agreed_commencement_date'],'2026-09-20')
        self.assertEqual(work['formation_to_actual_order'],'BEFORE')
        self.assertEqual(work['agreed_start_to_actual_order'],'SAME_OR_PRECISION_OVERLAP_NO_PROVEN_ORDER')
        self.assertTrue(any(x['later_action_id']==by_record['WORK'] and x['shared_actor_ids'] for x in graph['prior_agreement_knowledge_inquiries']))
    def test_knowledge_exception_not_automatic_exoneration_or_guilt(self):
        root=core._participant_root(context_case());graph=root['real_world_fact_context_network']
        self.assertTrue(all(x['contract_participation_not_automatic_criminal_intent'] for x in graph['prior_agreement_knowledge_inquiries']))
        forged=copy.deepcopy(graph);forged['fact_context_edges'][0]['link_proof_state']='FABRICATED'
        with self.assertRaisesRegex(AssertionError,'0-root real-world fact'):temporal.verify(root,forged)
    def test_signed_layers_preserve_fact_context_links_and_forbid_reassignment(self):
        import authority_universe as law
        out=core.run_unified_case(context_case())
        # Public controller may defer candidate law audit; attach the existing
        # provider, never build a second source ledger.
        if 'legal_authority_universe' not in out:law.attach(context_case(),out)
        law.verify(out)
        edge_by_action=out['real_world_fact_context_network']['by_action_edge_ids']
        signed=out['legal_authority_universe']['signed_origin_derivation']['branch_rows']
        second=out['legal_authority_universe']['second_layer_derivation']['second_layer_rows']
        for row in signed:self.assertEqual(row['fact_context_relation_edge_ids'],edge_by_action[row['action_id']])
        for row in second:self.assertEqual(row['inherited_fact_context_edge_ids'],edge_by_action[row['source_action_id']])
        for route in out['responsibility_ledger']:
            aid=route['event_id']
            self.assertEqual(route['signed_origin_fact_context_edge_ids'],edge_by_action[aid])
            self.assertEqual(route['signed_second_layer_fact_context_edge_ids'],edge_by_action[aid])
        altered=copy.deepcopy(out)
        altered['responsibility_ledger'][0]['trace']['final_output']['signed_second_layer_fact_context_edge_ids']=['FORGED_EDGE']
        with self.assertRaisesRegex(AssertionError,'second-layer disappeared'):law.verify(altered)

    def test_threat_or_coercion_is_specific_investigation_not_date_exception(self):
        import authority_universe as law
        self.assertTrue(any(x in law._NEGATIVE_INDICATORS for x in ('胁迫签约','诈骗','敲诈勒索')))
    def test_source_context_preserved_from_fact_to_three_liability(self):
        out=core.run_unified_case(context_case())
        graph=out['real_world_fact_context_network']
        self.assertEqual(graph,out['strategy_six_questions']['real_world_fact_context_network'])
        self.assertTrue(out['origin_master_action_ledger']['real_world_fact_context_network']==graph)
        master={a['action_id']:a for a in out['origin_master_action_ledger']['actions']}
        for path in out['responsibility_ledger']:
            aid=path['event_id'];want=graph['by_action_edge_ids'][aid]
            self.assertEqual(path['origin_fact_context_edges'],want)
            for stage in ('intake','fact_network','liability','strategy','final_output'):
                self.assertEqual(path['trace'][stage]['origin_fact_context_edges'],want)
        out['responsibility_ledger'][0]['trace']['final_output']['origin_fact_context_edges']=[]
        with self.assertRaisesRegex(AssertionError,'origin fact context disappeared'):
            core.validate(out)
if __name__=='__main__':unittest.main()
