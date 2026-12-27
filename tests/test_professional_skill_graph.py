"""Offline controls for law, source and review dependencies. Synthetic data only."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import authority_universe as authority
import constitutional_basis_graph as law
import machine_context_corpus as mc
import professional_skill_graph as graph
import source_forensic_units as forensic
import xiantian_proposition_review as records
from test_record_review import variant


def example(kind='positive', stage='SERVICE', foreign=False, created='2025-01-04'):
    c = variant(kind)
    event = c['events'][-1]
    a = {'action_id':'A', 'case_id': event['case_id'], 'record_id':'receipt',
         'actor_ids':['party_a'], 'occurred_at':event['time'], 'source_record_digest':graph.digest(event),
         'original_human_context':event['description'], 'evidence_refs':event['evidence_refs']}
    corpus = mc.build(c['documents'])
    target = records.parse(event['description'])
    rows, fields = [], []
    for source in corpus['sources']:
        if source['doc_id'] in a['evidence_refs'] and source['case_id'] == a['case_id']:
            r, f = records.compare_source(source, a, 'party_a', target, a['occurred_at'])
            rows.extend(r)
            fields.extend(f)
    row = records.register(a, 'party_a', target['kind'], target, [], rows, fields,
                           records.groups(corpus['sources']), corpus['corpus_sha256'])
    review = records.contract({'A':row}, [dict(id='R', case_id=a['case_id'],
                              premises=['receipt'], exceptions=[])], {})
    result = {'origin_master_action_ledger':{'actions':[a]},
              'all_participant_actor_root':{'actions':[dict(a,behavior_type=stage,created_at=created)]},
              'foreign_litigation':{'activated':foreign}}
    terminal = {'machine_context_intake':corpus, 'xiantian_dynamic_conduction':{
                    'dependency_weight_contract':{'proposition_review':review}}}
    return result, terminal, forensic.build(result, terminal)


def run(*args, **kwargs):
    return graph.build(*example(*args, **kwargs))['by_action']['A']


class Professional(unittest.TestCase):
    def test_all_operator_results_and_record_states(self):
        for kind, state, answer in [('positive','SUPPORT_ONLY',True), ('denial','COUNTER_ONLY',True),
                                    ('copy','SUPPORT_ONLY',True), ('other','SUPPORT_ONLY',False),
                                    ('missing','UNKNOWN',False), ('quote','UNKNOWN',False),
                                    ('conflict','CONFLICT',False)]:
            row = run(kind)
            op = row['operators']
            self.assertEqual(set(op),set(graph.OPERATORS))
            self.assertEqual(len(op),23)
            self.assertEqual(op['claim_chart']['record_state'], state)
            self.assertIs(op['answer_audit']['answerable_as_report'],answer)
            self.assertIsNone(op['answer_audit']['real_world_answer'])
            self.assertIsNone(op['deadlines']['deadline'])
            self.assertEqual(row['task_window']['value'],len(set(row['task_window']['option_ids'])))
            self.assertIsNone(op['evidence_evaluation']['verified_independent'])

    def test_noisy_context_does_not_suppress_counter(self):
        for count in (0,2,4,6):
            r,t,f=example('conflict')
            review=t['xiantian_dynamic_conduction']['dependency_weight_contract']['proposition_review']
            row=review['by_action']['A']
            row['anchors'] += [dict(row['anchors'][0],status='DIFFERENT_ACTOR_OR_ROLE') for _ in range(count)]
            op=graph.build(r,t,f)['by_action']['A']['operators']
            self.assertEqual(op['answer_audit']['rejected_or_other_voice'],count)
            self.assertEqual(len(op['text_provenance']),2)
            self.assertTrue(op['inconsistencies']['opposite_content'])
            self.assertFalse(op['answer_audit']['answerable_as_report'])

    def test_same_origin_removed_globally(self):
        op=run('copy')['operators']
        self.assertEqual(len(op['evidence_evaluation']['origin_groups']),1)
        self.assertEqual(len(op['red_team']),1)
        delta=next(iter(op['red_team'].values()))
        self.assertEqual(delta['signed_delta'],0)
        self.assertIn('PROCEDURE.UNKNOWN.R',delta['gained_option_ids'])
        self.assertIn('PROCEDURE.RECORD_CONDITIONS_MET.R',delta['lost_option_ids'])
        self.assertEqual(delta['zero_meaning'],'EQUAL_COUNT_REPLACEMENT_NOT_NO_CHANGE')
        self.assertEqual(run('missing')['operators']['red_team'],{})

    def test_cold_resume_and_tamper(self):
        r,t,f=example()
        a=r['origin_master_action_ledger']['actions'][0]
        checkpoint=graph.build(r,t,f)['by_action']['A']['checkpoint']
        for _ in range(21):
            self.assertEqual(graph.restore(checkpoint,a,t['machine_context_intake'])[0]['doc_id'],'SERVICE')
        for field,value in [('actor_ids',['party_b']),('case_id','OTHER'),('occurred_at','2024-02-29'),
                            ('original_human_context',a['original_human_context'].replace('收到','未收到'))]:
            with self.assertRaises(AssertionError):
                graph.restore(checkpoint, {**a,field:value}, t['machine_context_intake'])
        t['machine_context_intake']['sources'][-1]['machine_fields'][0]['exact_supplied_text']+='!'
        with self.assertRaises(AssertionError):
            graph.restore(checkpoint,a,t['machine_context_intake'])

    def test_stage_jurisdiction_and_handoff_are_not_automatic(self):
        normal=run()
        self.assertFalse(normal['operators']['foreign_law']['case_review_triggered'])
        self.assertEqual(normal['operators']['investigation'],[])
        investigation=run(stage='侦查')
        self.assertIn('CRIMINAL.CUSTODY_RECORD', investigation['task_window']['option_ids'])
        self.assertFalse(investigation['operators']['prosecution'])
        prosecution=run(stage='审查起诉',foreign=True)
        self.assertEqual(len(prosecution['operators']['prosecution']),7)
        self.assertIn('REGION.CHECK_LOCAL_ORIGINAL',prosecution['task_window']['option_ids'])
        self.assertIsNone(prosecution['operators']['foreign_law']['applicable_law'])
        r,t,f=example(stage='申请再审')
        r['case_family_network']={'case_matrix':[{'case_id':r['origin_master_action_ledger']['actions'][0]['case_id'],
                                               'parent_case_id':'EARLIER'}]}
        ops=graph.build(r,t,f)['by_action']['A']['task_window']['option_ids']
        self.assertIn('HANDOFF.CHECK_SENDER_RECEIVER',ops)
        self.assertIn('PROCEDURE.SEEK_SEPARATE_RETRIAL_ORDER',ops)
        self.assertNotIn('PROCEDURE.VERIFY_DISPOSITION_AND_SCOPE',ops)

    def test_clock_precision(self):
        row=run(created='2025-01-01')
        self.assertIn('TIME.REVIEW_PREEXISTING_RECORD',row['task_window']['option_ids'])
        self.assertEqual(row['operators']['evidence_chronology']['creation_minus_event_days'],-2)
        for d in ['2025-02-29','2025-01','2025-13-01','2025-01-01T90:66']:
            self.assertIsNone(run(created=d)['operators']['evidence_chronology']['creation_minus_event_days'])
        self.assertEqual(run('denial')['operators']['deadlines']['trigger_candidate'],None)

    def test_untyped_retained_in_audit_and_not_promoted(self):
        r,t,f=example()
        t['xiantian_dynamic_conduction']={}
        report=graph.build(r,t,f)
        self.assertEqual(report['audit']['untyped_actions'],['A'])
        self.assertEqual(report['audit']['answer_withheld'],['A'])
        self.assertIn('TYPED_PROPOSITION',report['by_action']['A']['operators']['evidence_plan']['clarify'])
        with self.assertRaises(AssertionError):
            graph.build(r,t,dict(f,source_epoch_sha256='wrong'))

    def test_foreign_action_not_a_source(self):
        r,t,f=example()
        r['all_participant_actor_root']['actions'][0]['case_id']='OTHER'
        with self.assertRaises(AssertionError):
            graph.build(r,t,f)

    def test_text_identity_is_not_applicability(self):
        mention=dict(candidate_instruments=['I'],article_key='2-1',paragraph='第二款')
        versions=[dict(version_id='V',in_recorded_window=True,overlapping_windows=False,
                       clause_digest='ok',exact_text_receipt_indices=[0])]
        receipts=[dict(status='EXACT_DIGEST',raw_document_match=True)]
        def check():
            return graph.law_checks([(0,mention,dict(versions=versions))],receipts)[0]
        self.assertEqual(check()['matching_originals'],[0])
        self.assertTrue(check()['subdivision_pending'])
        self.assertIsNone(check()['entailment'])
        self.assertIsNone(check()['application'])
        for key,value in [('in_recorded_window',False),('overlapping_windows',True),('clause_digest',None)]:
            with patch.dict(versions[0],{key:value}):
                self.assertFalse(check()['matching_originals'])
        receipts[0]['raw_document_match']=False
        self.assertFalse(check()['matching_originals'])
        mention['candidate_instruments'].append('II')
        self.assertIsNone(check()['time_candidate'])


class SourcePolicy(unittest.TestCase):
    def test_zero_budget_and_consumed_attempts(self):
        case=dict(official_law_fetch_mode='LIVE_LIMITED',
                  constitutional_article_requests=[dict(instrument_id='INST:001',article_id='第三条',
                                                         occurrence_date='2025-01-03')])
        for extra,used in [(dict(max_official_law_fetches=0),0),(dict(official_article_fetch_limit=0),0),
                           (dict(offline_statutory_review=True),0),(dict(max_official_law_fetches=2),2)]:
            with patch.object(law,'resolve_registered_article') as resolver:
                out=law._requested_receipts({**case,**extra},law.Lookup(law.catalog()),True,None,used=used)
                resolver.assert_not_called()
                self.assertIn('PENDING',out[0]['result']['retrieval_status'])
        for bad in [-1,False,1.5,'NaN']:
            with self.assertRaises(ValueError):
                law.request_policy(dict(max_official_law_fetches=bad))

    def test_false_success(self):
        for raw in [b'<html><body>Service unavailable</body></html>', b'<h1>429 too many requests</h1>']:
            with self.assertRaises(ValueError):
                authority._official_html_content(raw)
        with self.assertRaises(ValueError):
            authority._json_response(b'{"code":200,"error":"temporarily unavailable"}')
        self.assertIn('article',authority._official_html_content(b'<body>article</body>'))

    def test_compound_unit_sequence(self):
        for text,want in [('第一千零二十条','1020'),('第一万零一条','10001'),('第二条之一','2-1'),
                          ('第二三十条',None),('第二条之十十',None),('第二条之百二',None)]:
            self.assertEqual(law.article_key(text),want,text)
