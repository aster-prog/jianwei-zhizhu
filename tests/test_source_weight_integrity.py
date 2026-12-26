"""Independent, anonymous regressions for attribution and weighted dependencies."""
import copy
import json
import subprocess
import sys
import tempfile
import shutil
import unittest
from pathlib import Path

from test_documentary_dynamic_conduction import case, COMP
import docket_intake as intake
import live_engine as live
import machine_context_corpus as mc
import xiantian_dependency_weights as w
import xiantian_conductor as xi
import xiantian_downstream_routes as routes
import xiantian_evidence_feedback as feedback


class SourceAttribution(unittest.TestCase):
    def links(self,c):
        x,_=live._dossier_prepare(c)
        return [a for a in x['case_family']['source_reported_procedural_links'] if a['from_case_id']==COMP]

    def test_order_does_not_erase_original_source_or_speaker(self):
        c=case()
        orig=c['documents'][-1]
        quoted=dict(orig,source_root='SYN-SECOND',doc_id='SYN-ALT',
             body=orig['body'].replace('决定如下：','赔偿请求人甲某提出赔偿申请称：请求')+'本院决定如下：驳回申请。')
        c['documents'].append(quoted)
        a=self.links(c)
        c['documents'][-2:]=reversed(c['documents'][-2:])
        b=self.links(c)
        # Only intake positions and context fingerprints must change on reorder.
        def semantic(x):
            if isinstance(x,dict):return {k:semantic(v) for k,v in x.items() if k not in {'intake_path','context_sha256'}}
            if isinstance(x,list):return [semantic(v) for v in x]
            return x
        self.assertEqual(semantic(a),semantic(b))
        self.assertTrue(all(x['source_anchor']['context_sha256']!=y['source_anchor']['context_sha256'] for x,y in zip(a,b)))
        self.assertEqual(len({r['link_id'] for r in a}),2)
        self.assertEqual({r['source_status'] for r in a},{'OPERATIVE_TEXT_REPORTED_NOT_EFFECT_OR_AUTHENTICITY','PARTY_REPORTED_RELATION_PENDING_CORROBORATION'})
        self.assertEqual(len({r['source_anchor']['sha256'] for r in a}),1)

    def test_quoted_and_negated_dispositions_retain_limits(self):
        for lead,tail,expected in [
            ('本院查阅另案文书记载：“决定如下：','”本院决定如下：驳回申请。','QUOTED'),
            ('本院查明，未','','NEGATED'),('决定如下：不予','','NEGATED'),
            ('决定如下：是否','','NEGATED')]:
            c=case()
            d=c['documents'][-1];d['body']=d['body'].replace('决定如下：',lead)+tail
            row,=self.links(c)
            self.assertTrue(row['source_status'].startswith(expected),row['source_status'])
            if expected=='NEGATED':self.assertIn(lead,row['source_anchor']['exact'])

    def test_separate_instruction_cannot_borrow_first_case(self):
        c=case()
        d=c['documents'][-1]
        d['body']=d['body'].replace('责令示范人民法院','二、指令乙方人民法院就（2025）乙0102法赔28号')
        r,=self.links(c)
        self.assertNotIn('指令',r['source_anchor']['exact'])

    def test_parenthesis_alias_retains_original_characters(self):
        c=json.loads(json.dumps(case(),ensure_ascii=False).replace('（','(').replace('）',')'))
        raw=copy.deepcopy(c)
        r,=self.links(c)
        self.assertEqual(c,raw)
        self.assertIn('(2025)',r['source_anchor']['exact'])
        self.assertEqual(r['source_status'],'OPERATIVE_TEXT_REPORTED_NOT_EFFECT_OR_AUTHENTICITY')

    def test_standard_docket_wins_without_erasing_bad_occurrence(self):
        for a,b in [(COMP,COMP.replace('法赔','法 赔')),(COMP,COMP.replace('（','('))]:
            for pair in ((a,b),(b,a)):
                idx=intake.docket_map({'cases':list(pair)},[],())
                self.assertEqual(idx['dockets'][0]['parsed']['type_status'],'STANDARD_TYPE_CANDIDATE')
                self.assertEqual(len({x['type_status'] for x in idx['occurrences']}),2)

    def test_public_scan_covers_registered_docket_families(self):
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            for path in ('scripts/privacy_check.py','rules/docket_procedure_registry.json',
                         'rules/public_facing_metadata_frozen.json','README.md'):
                (base/path).parent.mkdir(exist_ok=True)
                shutil.copyfile(root/path,base/path)
            samples=['（2026）'+'川01'+code+'87654321号' for code in intake.CODES]
            (base/'fixture.txt').write_text('\n'.join(samples),encoding='utf8')
            p=subprocess.run([sys.executable,str(base/'scripts/privacy_check.py')],text=True,capture_output=True)
            self.assertEqual(p.returncode,1,p.stderr)
            self.assertEqual({x for x in p.stdout.splitlines() if x.startswith('fixture.txt:')},
                             {f'fixture.txt:{i}: case_number' for i in range(1,len(samples)+1)})

    def test_same_sentence_must_assert_unambiguous_actor_date_and_statement(self):
        desc='原告提交书面核验本案开庭通知送达凭证的申请'
        action={'case_id':COMP,'occurred_at':'2025-01-02','original_human_context':desc}
        for text,ok in [(desc,True),('据悉'+desc,False),('“'+desc+'”',False),('若'+desc,False),
                        ('2025-01-03 '+desc,False),('party_b '+desc,False),(desc+'一事未予确认',False),(desc+'不属实',False),(desc+'未获证实',False)]:
            d=dict(case()['documents'][1],body='证据材料：2025-01-02 party_a '+text+'。')
            source=mc.build([d])['sources'][0]
            rows,_=feedback._review_source(source,action,'party_a',{'party_b'},feedback._kind(desc))
            self.assertEqual(any(x['same_action_scope_actor_date'] for x in rows),ok,text)

    def test_refusal_is_distinct_from_nonreceipt_and_subject_mismatch(self):
        desc='原告提交书面核验本案开庭通知送达凭证的申请'
        action={'case_id':COMP,'occurred_at':'2025-01-02','original_human_context':desc}
        never=desc.replace('提交','没有提交')
        for text,expected in [(never,'EXACT_COUNTERCONTENT'),(never.replace('原告','被告'),'REFERENCED_SOURCE'),
                  (never.replace('开庭通知','传票'),'REFERENCED_SOURCE'),
                  (never.replace('原告没有提交','未收到'),'RECEIPT_REPORT'),
                  ('不能证明原告已到庭','REFERENCED_SOURCE'),('原告已到庭','EXACT_COUNTERCONTENT')]:
            d=dict(case()['documents'][1],body='证据材料：2025-01-02 party_a '+text+'。')
            source=mc.build([d])['sources'][0]
            kind='NONATTENDANCE_WITHDRAWAL_RECORD' if '到庭' in text else feedback._kind(desc)
            rows,_=feedback._review_source(source,action,'party_a',set(),kind)
            self.assertTrue(rows[0]['status'].startswith(expected),text)

    def test_shared_root_retains_both_readings_without_duplicate_weight(self):
        desc='原告提交书面核验本案开庭通知送达凭证的申请'
        docs=[dict(case()['documents'][1],doc_id=str(i),source_root='R',
                   body='证据材料：'+day+' party_a '+text+'。') for i,(day,text) in enumerate([
            ('2025-01-02',desc),('2025-01-02',desc),('2025-01-02',desc.replace('提交','未提交')),('2025-01-03',desc)])]
        a=dict(case_id=COMP,action_id='A',actor_ids=['P'],occurred_at='2025-01-02',source_root='R',
               original_human_context=desc,evidence_refs=['0','1','2','3','1'])
        result=dict(machine_context_intake=mc.build(docs),origin_master_action_ledger=dict(actions=[a]),
                    all_participant_actor_root=dict(participants=[dict(actor_id='P',case_roles=[dict(case_id=COMP,local_actor_id='party_a')])]))
        model,=feedback.dynamic_models(result)
        status=model['original_recorded_content_status']
        self.assertEqual(status['support_doc_ids'],['0','1'])
        self.assertEqual(status['countercontent_doc_ids'],['2'])
        self.assertEqual(status['shared_roots_not_independent'],['R'])
        self.assertTrue(status['conflicting_recorded_content'])
        rows=model['source_observations']
        self.assertEqual(len({r['observation_id'] for r in rows}),4)
        self.assertIsNone(rows[-1]['event_date'])
        self.assertEqual(rows[-1]['date_mentions_not_attributed'],['2025-01-03'])
        lock=dict(source_occurrence_ids=a['evidence_refs'],source_root_by_occurrence={x:'R' for x in a['evidence_refs']},corpus_sha256='X')
        graph=w.graph(model,model['providers'],lock)
        self.assertTrue(all(e['declared_operand_coefficient']==1 and e['source_binding']['distinct_source_roots']==['R'] for e in graph['edges']))
        self.assertEqual(model['dimensions'][0]['source_refs'],['0','1'])
        self.assertEqual(model['dimensions'][2]['source_refs'],['2'])
        out=feedback.dynamic_calculate(model,feedback.SOURCE,dict(zip(feedback.SOURCE_BITS,(1,0,1,0))),{})
        self.assertEqual({o['option_id']:o['source_refs'] for o in out['options']},
                         {'COMPARE_PRIMARY_RECORD':['0','1'],'COMPARE_COUNTER_RECORD':['2']})


class BoundedExpansion(unittest.TestCase):
    def test_reclaim_for_bound_review_only(self):
        limits=xi.BUDGET
        small=dict(initial_state_ids=[1],states=[1,2],transitions=[1])
        left=xi._remaining_capacity([small]*limits['dynamic_models'],limits)
        ready=dict(adapter='EVIDENCE_FEEDBACK',downstream_route_bindings=[{'branch_id':'B'}])
        self.assertTrue(xi._can_expand_evidence(ready,left,limits))
        self.assertFalse(xi._can_expand_evidence(dict(ready,adapter='COMPOSITE'),left,limits))
        self.assertFalse(xi._can_expand_evidence(dict(ready,downstream_route_bindings=[]),left,limits))
        for k,unit in xi._MODEL_LIMITS.items():
            self.assertFalse(xi._can_expand_evidence(ready,{**left,k:limits[unit]-1},limits))

    def test_large_models_debit_full_capacity(self):
        large=dict(initial_state_ids=[0]*16,states=[0]*160,transitions=[0]*480)
        remaining=xi._remaining_capacity([large]*3,xi.BUDGET)
        self.assertEqual(remaining['transitions'],0)
        self.assertFalse(xi._can_expand_evidence(dict(adapter='EVIDENCE_FEEDBACK',
                         downstream_route_bindings=[{'branch_id':'B'}]),remaining,xi.BUDGET))


class SignedWeights(unittest.TestCase):
    def test_unknown_numeric_types_intervals_and_reloaded_data(self):
        args=('scope','epoch','actor','windows','CONDITIONAL_TASK_WINDOW_COUNT')
        for n in (False,0.0,True,1.0,0):
            with self.assertRaises(AssertionError):w.measurement(*args,n)
        empty=w.measurement(*args,0,status='EXACT_CONDITIONAL')
        for n in (False,0.0):
            with self.assertRaises(AssertionError):w.compare_measurements(empty,dict(empty,value=n))
        for opts in ('x',['x','x'],[None]):
            with self.assertRaises(AssertionError):w.measurement(*args,1,status='EXACT_CONDITIONAL',option_ids=opts)
        with self.assertRaises(AssertionError):w.measurement(*args,status='SOURCE_BOUNDED_INTERVAL',interval=[False,1],sources=['doc'])
        with self.assertRaises(AssertionError):w.measurement(*args,status='SOURCE_BOUNDED_INTERVAL',interval=[1,2],sources='doc')

    def row(self,*items):
        return dict(branch_id='B',binding_kind='T',source_epoch_sha256='E',source_record_sha256='R',
          exact_binding_sha256='X',current_review_window_count_not_strength=len(items),
          currently_conditional_review_options=[dict(option_id=x,actor_ref=y,procedural_role='R') for x,y in items])

    def test_change_of_actor_and_equal_count_replacement(self):
        old=self.row(('x','A'))
        move,=routes.changes([old],[self.row(('x','B'))])
        self.assertEqual([(r['actor_ref'],r['signed_delta']) for r in move['role_window_deltas']],[('A',-1),('B',1)])
        changed,=routes.changes([old],[self.row(('z','A'))])
        d,=changed['role_window_deltas']
        self.assertEqual((d['signed_delta'],d['equal_count_replacement'],d['gained'],d['lost']),(0,True,['z'],['x']))

    def test_history_or_order_alone_is_no_conditional_change(self):
        a=self.row(('x','A'),('y','B'))
        for b in (dict(a,active_causal_provenance_sha256='next'),self.row(('y','B'),('x','A'))):
            diff,=routes.changes([a],[b])
            self.assertFalse(diff['conditional_effect_changed'])
            self.assertEqual(diff['role_window_deltas'],[])

    def test_do_not_compare_across_scope_or_count_twice(self):
        a=self.row(('x','A'))
        for b in (dict(a,source_epoch_sha256='other'),dict(a,exact_binding_sha256='other'),
                  self.row(('x','A'),('x','A')),dict(a,current_review_window_count_not_strength=2)):
            with self.assertRaises(AssertionError):routes.changes([a],[b])

    def test_partial_model_budget_is_unknown_and_total_is_conserved(self):
        branches=[dict(branch_id='B')]
        inventory=[dict(branch_id='B',source_reference={},dynamic_dependency_bindings=[dict(model_id='M')])]
        models=[dict(model_id='M',downstream_route_bindings=[dict(branch_id='B',binding_kind='T',provider_names=['P'],source_record_sha256='S')])]
        frontier=[dict(model_id='M')]
        ri=routes.index(models,[],inventory,branches,frontier)
        self.assertIsNone(ri['rows'][0]['typed_model_provider_bindings'][0]['role_window_transition_count'])
        ct=w.contract(inventory,[],models,frontier,branches,route_index=ri)
        self.assertIsNone(ct['unweighted_branch_inventory'][0]['weight'])
