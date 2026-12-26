"""Synthetic material-only cases. No claimant or file IDs from actual input."""
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch
import live_engine
import xiantian_branch_operands as op
import xiantian_evidence_feedback as ef
import xiantian_conductor as xi
import machine_context_corpus as mc
import documentary_source_conduction as ds
import continuity_conductor as cc

FIRST='（2025）甲0102法赔8号'
REVIEW='（2025）甲01委赔9号'


def material():
    text='示范人民法院\n决定书\n'+FIRST+'\n本院审查，决定如下：不予赔偿。'
    ref={'doc_id':'W','source_root':'R','case_id':FIRST,'title':'决定书','body':text}
    corpus=mc.build([ref])
    case={'case_id':FIRST,'events':[{'id':'written','case_id':FIRST,'source_ref':'W','evidence_refs':['W'],
          'source_root':'R','source_document_written_action_only':True}]}
    plan=ds.prepare(case,[ref],corpus)
    a={'action_id':'A','record_id':'written','case_id':FIRST,'source_root':'R','evidence_refs':['W'],
       'source_record_digest':'1'*64,'original_human_context':'书面决定摘要','actor_ids':['actor'],
       'occurred_at':'2025-01-01','responsibility_exact_path_ids_by_domain':{'UNIT_CIVIL':['p']}}
    result={'machine_context_intake':corpus,'origin_master_action_ledger':{'actions':[a]},
            'documentary_source_review':ds.bind(plan,{'origin_master_action_ledger':{'actions':[a]}},corpus)}
    return a,corpus,plan,result


class DocumentaryOperands(unittest.TestCase):
    def test_document_does_not_require_an_identified_signer(self):
        a,corpus,plan,r=material()
        a.update(actor_ids=[],occurred_at=None)
        m=ef.dynamic_models(r)[0]
        self.assertIsNone(m['declared_actor_ref'])
        self.assertTrue(m['original_recorded_content_status']['date_pending'])
        xi._check_evidence_feedback_scope(m,{'A':a})
        bad=copy.deepcopy(m)
        bad['source_observations'][0]['actor_id']='alien'
        with self.assertRaises(AssertionError):xi._check_evidence_feedback_scope(bad,{'A':a})
    def test_body_lock_and_dependency(self):
        a,corpus,plan,r=material()
        m=ef.dynamic_models(r)[0]
        self.assertTrue(ds.checked_anchor(corpus,m['source_observations'][0]['source_anchor']))
        self.assertEqual(m['providers'][ef.PROCEDURE]['depends_on'],[ef.SOURCE])
        values={v['id']:v['initial'][0] for v in m['dimensions']}
        def options():
            prior=ef.dynamic_calculate(m,ef.SOURCE,values,{})
            follow=ef.dynamic_calculate(m,ef.PROCEDURE,values,{ef.SOURCE:prior})
            return {o['option_id'] for o in prior['options']+follow['options']}
        self.assertIn('COMPARE_PRIMARY_RECORD',options())
        self.assertNotIn('COMPARE_PROCEDURE_GATE',options())
        values[ef.SOURCE_BITS[1]]=1
        self.assertIn('COMPARE_PROCEDURE_GATE',options())
        self.assertNotIn('COMPARE_PRIMARY_RECORD',options())
        self.assertFalse(m['original_recorded_content_status']['support_recorded'])
        self.assertTrue(m['no_actual_legal_effect_established'])
    def test_duplicate_or_cross_case_document_stays_unbound(self):
        a,corpus,plan,r=material()
        for field in ['source_root','case_id','record_id','doc_id']:
            other=copy.deepcopy(r)
            other['documentary_source_review']['explicit_written_carriers'][0][field]='alien'
            self.assertFalse(ef.dynamic_models(other))
        r['origin_master_action_ledger']['actions'].append(dict(a,action_id='B'))
        self.assertFalse(ef.dynamic_models(r))
    def test_category_is_operative_only(self):
        a,corpus,plan,r=material()
        m=dict(ef.dynamic_models(r)[0],adapter='EVIDENCE_FEEDBACK')
        anchors=op._anchors([m],{'A':a},{'source_root_by_occurrence':{'W':'R'}})
        groups=op._court_carriers([m],anchors)
        self.assertEqual(dict(groups),{(FIRST,'JUDGMENT_AND_REVIEW'):['A']})
        m['source_observations'][0]['source_anchor']['exact']='申请人转述：'+m['source_observations'][0]['source_anchor']['exact']
        self.assertFalse(op._court_carriers([m],anchors))
    def test_exact_prior_document_body_not_summary(self):
        a,corpus,plan,r=material()
        case={'_machine_context_corpus':corpus,'_documentary_source_plan':plan}
        self.assertIn('A',cc._written_decision_bodies(case,{'A':a}))
        self.assertFalse(cc._written_decision_bodies(case,{'A':dict(a,case_id='other')}))
        self.assertFalse(cc._written_decision_bodies(case,{'A':a,'B':dict(a,action_id='B')}))
    def test_original_root_aliases_never_add_weight_or_cross_cases(self):
        a,corpus,plan,r=material()
        record={'case_id':FIRST,'verified_source_roots':['R','W']}
        rows={(FIRST,'R'):['A'],(FIRST,'W'):['A']}
        def decode():
            return op._decode('ORIGINAL_AND_REVIEW_CASE_FOUNDATION',record,{'A':a},{},{},{},roots=rows)[0]
        self.assertEqual(decode(),['A'])
        rows[FIRST,'W'].append('B')
        self.assertFalse(decode())
        record['case_id']=REVIEW
        self.assertFalse(decode())
    def test_producer_ids_keep_actor_and_both_endpoints(self):
        a,*_=material()
        rows=[{'record_id':code,'actor_id':'actor'} for code in ('CASE_EVENT:A',FIRST+'::written')]
        q={'choices_by_side':{'COURT':rows},'case_id':FIRST}
        def ids():
            return op._decode('PROVIDER_CROSS_CASE_CHOICE_MATRIX',q,{'A':a},{},{},{})[0]
        self.assertEqual(ids(),['A'])
        rows[1]['actor_id']='other'
        self.assertFalse(ids())
        rows[1]['actor_id']='actor'
        q['case_id']=REVIEW
        self.assertFalse(ids())
    def test_party_comparison_is_not_succession(self):
        def links(body):
            d={'doc_id':'P','source_root':'PR','case_id':REVIEW,'title':'补充代理意见','body':body}
            corpus=mc.build([d])
            parsed=ds.source_reports(d,corpus['sources'][0])
            return (parsed or {}).get('links',[])
        self.assertFalse(links('另案'+FIRST+'。其决定书有冲突。'))
        self.assertFalse(links('如果'+FIRST+'《决定书》明确该事项。'))
        x=links('现对其与'+FIRST+'《决定书》的冲突，补充说明。')
        self.assertEqual(len(x),1)
        self.assertEqual(x[0]['source_status'],'PARTY_REPORTED_RELATION_PENDING_CORROBORATION')
        self.assertEqual(x[0]['source_voice'],'CLAIMANT_OR_PARTY_REPORTED')
        self.assertEqual(ds.relation_scope(x[0])['candidate'],'PARTY_COMPENSATION_COMPARISON')
    def test_cli_keeps_diagnostics_out_of_json(self):
        with tempfile.TemporaryDirectory() as path:
            file=Path(path)/'synthetic.json'
            file.write_text('{}')
            out,err=io.StringIO(),io.StringIO()
            def run(_):
                print('parser diagnostic')
                return {'ok':True}
            with patch.object(sys,'argv',['live_engine','--input',str(file),'--full']),patch.object(live_engine,'run_unified_case',run),redirect_stdout(out),redirect_stderr(err):
                live_engine.main()
            self.assertEqual(json.loads(out.getvalue()),{'ok':True})
            self.assertIn('parser diagnostic',err.getvalue())

    def test_unknown_actor_allows_only_carrier_tasks(self):
        a,*_=material()
        a.update(actor_ids=[], occurred_at=None, documented_procedure_event_type='DOCUMENTARY_PROCEDURAL_SOURCE_REPORT',
                 duty_legal_norm_binding_ids=[],evidence_proof_route_ids=[])
        r=dict(action_id='A',case_id=FIRST,source_root='R',source_refs=['W'],origin_right_or_power_ids=[],
               capacity_actor_ids={},unknown_actor_gap=True,right_not_established_by_event_or_judgment=True)
        f='PROVIDER_RIGHTS_GENERATED_CLAIMANT_ACTIONS'
        def decode():
            return op._decode(f,r,{'A':a},{},{},{})[0]
        self.assertEqual(decode(),['A'])
        r['source_refs']=['X']
        self.assertFalse(decode())
        f='ROLE_SANCTION_CONDITION'
        r=dict(action_id='A',case_id=FIRST,source_root='R',evidence_refs=['W'],norm_binding_id=None,
               human_capacity_actor_ids={'unknown_operator':'ACTOR_NOT_IDENTIFIED:A'},
               actual_operator_unknown_and_sanctions_not_attributed=True,culpability_or_sanction_established=False,
               exact_liability_paths_by_domain=op._paths(a))
        self.assertEqual(decode(),['A'])
        r['human_capacity_actor_ids']['unknown_operator']='ACTOR_NOT_IDENTIFIED:B'
        self.assertFalse(decode())

    def test_written_local_role_never_follows_cross_case_aliases(self):
        a,corpus,plan,r=material()
        plan['written_carriers'][0]['declared_local_actor_id']='officer'
        r['all_participant_actor_root']={'participants':[{'actor_id':'actor','case_roles':[{'case_id':FIRST,'local_actor_id':'officer'}]}]}
        r['documentary_source_review']=ds.bind(plan,r,corpus)
        m=dict(ef.dynamic_models(r)[0],adapter='EVIDENCE_FEEDBACK')
        lock={'source_root_by_occurrence':{'W':'R'}}
        anchors=op._anchors([m],{'A':a},lock)
        self.assertEqual(op._written_profiles([m],{'A':a},anchors),{'officer':['A']})
        other=copy.deepcopy(m)
        other['scope']['written_role_record']['case_id']=REVIEW
        self.assertFalse(op._written_profiles([other],{'A':a},anchors))
        self.assertFalse(op._written_profiles([m,other],{'A':a},anchors))

    def test_split_document_requires_every_page_in_original_order(self):
        docs=[{'doc_id':'PAGE'+str(i),'source_root':'ROOT'+str(i),'case_id':FIRST,
               'same_underlying_document':'one','title':'决定书第'+str(i)+'页',
               'source_original_acquisition':'同批收件第'+str(i)+'页','body':text}
               for i,text in enumerate(('示范人民法院\n决定书\n'+FIRST+'\n本院认为，','决定如下：不予赔偿。'),1)]
        g=ds.fragment_groups(docs)['PAGE1']
        corpus=mc.build(docs)
        a=dict(action_id='w',case_id=FIRST,source_root=g['group_id'],actor_ids=[],source_record_digest='2'*64,
               original_human_context='\n'.join(x['body'] for x in docs),record_id='DOCUMENTARY-SOURCE:part',
               documented_procedure_event_type='PROCEDURAL_DECISION',occurred_at=None,
               evidence_refs=['PAGE1','PAGE2'],responsibility_exact_path_ids_by_domain={'UNIT_CIVIL':['a']})
        r={'machine_context_intake':corpus,'origin_master_action_ledger':{'actions':[a]},
           'documentary_source_review':{'same_document_fragment_groups':[g]}}
        m=ef.dynamic_models(r)[0]
        self.assertEqual(len(m['source_observations']),2)
        self.assertEqual(m['original_action_ids'],['w'])
        self.assertTrue(ef.carrier_scope_matches(m,a))
        self.assertFalse(ef.carrier_scope_matches(m,a,{'PAGE1':'ROOT1','PAGE2':'foreign'}))
        def resolve(page2='ROOT2', copies=1):
            lock={'source_root_by_occurrence':{'PAGE1':'ROOT1','PAGE2':page2}}
            anchors=op._anchors([dict(m,adapter='EVIDENCE_FEEDBACK')]*copies,{'w':a},lock)
            aliases=op._case_source_aliases(a,lock,anchors['w'])
            roots={(FIRST,key):['w'] for key in aliases}
            row={'case_id':FIRST,'verified_source_roots':[a['source_root'],'PAGE1','PAGE2']}
            return op._decode('ORIGINAL_AND_REVIEW_CASE_FOUNDATION',row,{'w':a},{},{},{},roots=roots)
        self.assertEqual(resolve(),(['w'],'EXACT_CASE_CARRIERS'))
        for broken in (resolve('foreign'),resolve(copies=0),resolve(copies=2)):
            self.assertEqual(broken,([], 'CASE_ROOT_CONFLICT'))
        for refs in (['PAGE2','PAGE1'],['PAGE1'],['PAGE1','PAGE2','OTHER']):
            a['evidence_refs']=refs
            self.assertFalse(ef.dynamic_models(r))

    def test_interrupted_disposition_only_inside_one_locked_body(self):
        header='示范人民法院\n决定书\n'+FIRST+'\n依照规定，决定如\n'
        mark='示范公司ABCDEFGHIJK123\n'
        order='- 4 -\n下：\n驳回申请。'
        text=header+mark*3+order
        self.assertEqual(ds.disposition([{'exact':text}],FIRST),'驳回申请。')
        for bad in (header+mark+order,header+mark+'异文\n'+mark+order,
                    '当事人称'+text,text.replace(FIRST,REVIEW),text+'决定如下：其他。'):
            self.assertFalse(ds.disposition([{'exact':bad}],FIRST))
        self.assertFalse(ds.disposition([{'exact':header+mark*3},{'exact':order}],FIRST))
        self.assertFalse(ds.disposition([{'exact':header+'下：1示范人民法院'}],FIRST))

    def test_fee_disposition_reaches_the_original_procedural_weights(self):
        import procedural_genesis_conduction as pg
        a,_,_,r=material()
        def compute(request,clause):
            text='示范人民法院民事裁定书'+FIRST+request+'裁定如下：准许撤诉。'+clause
            r['machine_context_intake']=mc.build([{'doc_id':'W','source_root':'R','case_id':FIRST,
                                                   'title':'民事裁定书','body':text}])
            r.update(responsibility_ledger=[{'path_id':'p'}],responsibility_pipeline={s:['p'] for s in pg.STAGES})
            return {q['issue_id']:q for q in pg.derive(r)['nodes']}
        fee='案件受理费减半收取50元，由甲负担。'
        before=compute('申请人请求'+fee,'')
        after=compute('',fee)
        for issue in ('FEE_DUE_PREPAYMENT','FEE_ALLOCATION_REFUND'):
            self.assertEqual(before[issue]['root_action_ids'],[])
            self.assertEqual(after[issue]['root_action_ids'],['A'])
            self.assertEqual(after[issue]['weight']['priority_score']-before[issue]['weight']['priority_score'],2)
            self.assertEqual(after[issue]['fee_payment_or_refund'],'UNVERIFIED_NOT_NONPAYMENT')
            self.assertEqual(after[issue]['five_stage_exact_path_ids'],{s:['p'] for s in pg.STAGES})
        a['source_root']='wrong'
        self.assertFalse(compute('',fee)['FEE_ALLOCATION_REFUND']['root_action_ids'])
        a['source_root']='R'
        r['origin_master_action_ledger']['actions'].append(dict(a,action_id='B'))
        self.assertFalse(compute('',fee)['FEE_ALLOCATION_REFUND']['root_action_ids'])

    def test_parallel_authority_paths_are_stable_across_processes(self):
        import os
        import subprocess
        script = """import constitutional_basis_graph as cb
from types import SimpleNamespace
ids=['INST:003','INST:001','INST:002']
routes={k:[dict(instrument_id=k,article_keys=[])] for k in ids}
lookup=SimpleNamespace(c={'existing_route_basis':routes},inst=ids,canonical=lambda k:k,bytitle={})
for raw in ({'authority_refs':ids},dict(zip(('route_id','candidate_law_route','candidate_route'),ids))):
    print(*cb._metadata_lookup({},raw,lookup))
"""
        for seed in ('1','2','17'):
            env=dict(os.environ,PYTHONHASHSEED=seed,PYTHONPATH=str(Path(__file__).resolve().parents[1]/'scripts'))
            lines=subprocess.check_output([sys.executable,'-c',script],env=env,text=True).splitlines()
            self.assertEqual(lines,['INST:001 INST:002 INST:003']*2)
