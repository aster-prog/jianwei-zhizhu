"""Synthetic public-entry proof for exact original-action review windows."""
import copy,unittest
from collections import Counter
from test_downstream_delivery import baseline,terminal,branches
from test_xiantian_dynamic_balance import public
import xiantian_conductor as xi
import xiantian_evidence_feedback as ef

FAMILY_COUNTS={'PROVIDER_REVERSE_LIABILITY_TO_PROOF_TASKS':10,'PROVIDER_EVIDENCE_BURDEN_PROOF_ACTIONS':1,'PROVIDER_HUMAN_INITIATED_ACTION_DEMANDS':1,'PROVIDER_RIGHTS_GENERATED_CLAIMANT_ACTIONS':1,'DYNAMIC_NORM_REQUEST':1}

def dynamic(r):return terminal(r)['xiantian_dynamic_conduction']
def models(r):return {m['definition']['scope']['review_kind']:m for m in dynamic(r)['models'] if m['adapter']=='EVIDENCE_FEEDBACK'}

def add(c,event_id,did,body,case_id=None):
    c['documents'].append({'doc_id':did,'source_root':did,'case_id':case_id or c['case_id'],'title':'合成补充原始核查记录','body':body,'body_complete':True,'page_count':1,'read_page_count':1})
    next(a for a in c['events'] if a['id']==event_id)['evidence_refs'].append(did)

class EvidenceFeedbackPublic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case=baseline(); cls.base=public(cls.case)
        changed=copy.deepcopy(cls.case)
        # Distinct ordinary legal phrasing, re-entered as a new supplied
        # proposition and source, rather than a fixture-specific keyword.
        next(a for a in changed['events'] if a['id']=='synthetic-a')['description']='原告提交书面核验本案开庭通知送达凭证的申请'
        next(a for a in changed['events'] if a['id']=='synthetic-b')['description']='法院在民事裁定书中记载原告无正当理由未到庭，并按撤诉处理'
        add(changed,'synthetic-a','EF-SUPPORT-A','证据材料：2025-01-02 party_a 原告提交书面核验本案开庭通知送达凭证的申请。')
        add(changed,'synthetic-a','EF-OTHER-ACTOR','审理经过：2025-01-02 party_a 核对材料。2025-01-02 party_b 未收到书面核对传票送达回执申请。')
        add(changed,'synthetic-a','EF-CLAIM-ONLY','原告诉称：2025-01-02 party_a 未收到书面核对传票送达回执申请。')
        add(changed,'synthetic-b','EF-SUPPORT-B','审理经过：2025-01-04 trial_court 法院在民事裁定书中记载原告无正当理由未到庭，并按撤诉处理。')
        add(changed,'synthetic-b','EF-COUNTER-B','证据材料：2025-01-04 trial_court 原告已到庭。')
        cls.updated=public(changed)
    def test_complete_declaration_grammar_accepts_real_legal_wording_not_fragments(self):
        for statement,kind in [
          ('申请人提交书面申请核验本案开庭通知书送达回证','SERVICE_RECEIPT_REQUEST'),
          ('原告提交书面核验本案开庭通知送达凭证的申请','SERVICE_RECEIPT_REQUEST'),
          ('人民法院在《民事裁定书》中明确记载原告无正当理由未到庭，并按照撤诉处理','NONATTENDANCE_WITHDRAWAL_RECORD')]:
            self.assertEqual(ef._kind(statement),kind)
        for statement in ('原告未提交书面申请核验本案开庭通知送达回证','据称原告提交书面申请核验本案传票送达回证','法院在民事裁定书中转述原告未到庭并按撤诉处理','原告提交书面申请核验本案传票送达回证，法院是否收到仍未知','传票送达回执','法院在民事裁定书中记载原告已经到庭并按撤诉处理'):
            self.assertIsNone(ef._kind(statement))
    def test_existing_unverified_records_and_exact_typed_paths(self):
        r=self.base;d=dynamic(r);b=branches(r);self.assertGreaterEqual(len(b),760);self.assertEqual(len(r['origin_master_action_ledger']['actions']),6);self.assertEqual(len(d['source_lock']['original_responsibility_path_ids']),60)
        mm=models(r);self.assertEqual(len(mm),2)
        all_bound=[]
        for m in mm.values():
            md=m['definition'];state=md['original_recorded_content_status'];self.assertFalse(state['support_recorded']);self.assertFalse(state['countercontent_recorded']);self.assertFalse(state['actual_occurrence_or_actor_attribution_verified'])
            self.assertEqual(len(md['original_action_ids']),1)
            binds=md['downstream_route_bindings'];self.assertEqual(dict(Counter(b[x['branch_id']]['family'] for x in binds)),FAMILY_COUNTS)
            all_bound.extend(x['branch_id'] for x in binds)
            self.assertTrue(all(x['specific_binding']['original_action_id']==md['original_action_ids'][0] and x['constitutional_lookup_ids'] for x in binds))
            self.assertTrue(any(c['gained_conditional_review_option_ids'] or c['lost_conditional_review_option_ids'] for e in m['transitions'] for c in e['downstream_review_changes']))
            self.assertTrue(all(row['decision_owner']=='USER' and row['selected_branch_id'] is None and not row['actual_evidence_or_legal_effect_established'] for s in m['states'] for row in s['downstream_condition_reviews']))
        self.assertEqual(len(set(all_bound)),28)
        strict=[z for m in d['models'] for z in m['definition']['downstream_route_bindings'] if z['binding_kind']=='EXACT_DOSSIER_SELECTION_EVIDENCE_PROCEDURE_TASK']
        self.assertEqual(len(strict),14);self.assertEqual(dict(Counter(b[z['branch_id']]['family'] for z in strict)),FAMILY_COUNTS)
        self.assertTrue(all('SYN-ACT5' in z['specific_binding']['original_action_id'] for z in strict))
        self.assertGreaterEqual(d['downstream_route_delivery_index']['status_counts']['EXACT_TYPED_CONDITIONAL_REVIEW_CALCULATED'],92)
    def test_real_source_update_conflict_and_subject_context_separation(self):
        base=models(self.base);now=models(self.updated);self.assertEqual(set(base),set(now));self.assertNotEqual(dynamic(self.base)['source_lock']['corpus_sha256'],dynamic(self.updated)['source_lock']['corpus_sha256'])
        a=now['SERVICE_RECEIPT_REQUEST']['definition'];c=now['NONATTENDANCE_WITHDRAWAL_RECORD']['definition']
        self.assertTrue(a['original_recorded_content_status']['support_recorded']);self.assertFalse(a['original_recorded_content_status']['countercontent_recorded'])
        self.assertTrue(c['original_recorded_content_status']['support_recorded']);self.assertTrue(c['original_recorded_content_status']['countercontent_recorded']);self.assertTrue(c['original_recorded_content_status']['conflicting_recorded_content'])
        self.assertFalse(c['original_recorded_content_status']['actual_occurrence_or_actor_attribution_verified'])
        excluded=[r for r in a['source_observations'] if r['source_anchor']['doc_id'] in {'EF-OTHER-ACTOR','EF-CLAIM-ONLY'}];self.assertEqual(len(excluded),2);self.assertTrue(all(not r['kind'].startswith('EXACT_') and r['actor_id'] is None for r in excluded))
        self.assertEqual([x['initial'] for x in a['dimensions'][:3]],[[1],[0],[0]])
        self.assertEqual([x['initial'] for x in c['dimensions'][:3]],[[1],[0],[1]])
        for key in now:self.assertNotEqual(base[key]['states'][0]['downstream_review_receipt'],now[key]['states'][0]['downstream_review_receipt'])
    def test_same_source_path_changes_only_material_review_and_preserves_conflict(self):
        expected={'SERVICE_RECEIPT_REQUEST':['EF-SUPPORT-A'],
                  'NONATTENDANCE_WITHDRAWAL_RECORD':['EF-COUNTER-B','EF-SUPPORT-B']}
        baseline=dynamic(self.base);updated=dynamic(self.updated)
        for data in (baseline,updated):
            status=data['downstream_route_delivery_index']['status_counts']
            count=status['EXACT_TYPED_CONDITIONAL_REVIEW_CALCULATED']
            self.assertEqual(len(data['branch_inventory']),count+len(data['dependency_weight_contract']['unweighted_branch_inventory']))
            self.assertEqual(data['coverage']['branches_with_calculated_condition'],count)
        for kind,m in models(self.updated).items():
            md=m['definition']
            paths=[z for z in md['downstream_route_bindings'] if z['binding_kind']=='EXACT_ACTION_PATH_SOURCE_REVIEW_ONLY']
            self.assertEqual(len(paths),10)
            self.assertEqual({z['specific_binding']['original_path_id'] for z in paths},set(md['original_path_ids']))
            for z in paths:
                self.assertEqual(z['specific_binding']['matched_source_doc_ids'],expected[kind])
                self.assertEqual(z['provider_names'],[ef.SOURCE])
                self.assertEqual(set(z['permitted_review_option_ids']),ef.SOURCE_OPTIONS)
                self.assertTrue(z['original_legal_gate_not_changed'])
                self.assertTrue(any(c['branch_id']==z['branch_id'] and c['role_window_deltas']
                                    for e in m['transitions'] for c in e['downstream_review_changes']))

    def test_incremental_forced_full_replay_both_original_and_updated(self):
        for r in (self.base,self.updated):
            d=dynamic(r);actors={a['actor_id'] for a in r['all_participant_actor_root']['participants']}
            for m in models(r).values():
                fresh=xi._explore(m['definition'],ef.dynamic_calculate,d['source_lock'],actors,m['related_existing_branch_ids'],m['budget'],force_full_provider_recompute=True)
                for field in ('state_id','downstream_condition_reviews','downstream_review_receipt'):
                    self.assertEqual([s[field] for s in m['states']],[s[field] for s in fresh['states']])
                self.assertEqual([e['downstream_review_changes'] for e in m['transitions']],[e['downstream_review_changes'] for e in fresh['transitions']]);self.assertEqual(fresh['metrics']['cached_provider_reuses'],0)

    def test_material_branch_partition_with_recovered_sources(self):
        d=dynamic(self.updated)
        ix=d['downstream_route_delivery_index']
        pending=ix['material_review']['pending_counts']
        self.assertEqual(pending,{'GENERAL_CONDITION_ONLY':4,'INCOMPLETE_FOUNDATION':1,
            'INTAKE_WITHOUT_EVENT':3,'NO_CASE_MATRIX_RECORD':1,'NO_CATEGORY_RECORD':8,
            'NO_CHOICE_EVENT':1,'NO_EXACT_PERSON_EVENT':15,'NO_MATCHED_PROCEDURAL_ACT':8,
            'NO_SPECIFIC_ANOMALY':1,'SECOND_PROCEEDING_PENDING':1})
        by_id={r['branch_id']:r for r in ix['rows']}
        self.assertEqual(len(by_id),761)
        self.assertEqual(sum(bool(r['typed_model_provider_bindings']) for r in by_id.values()),112)
        old_source=[i for i in d['branch_inventory'] if i['dynamic_dependency_bindings']
                    and not by_id[i['branch_id']]['typed_model_provider_bindings']]
        missing=[i for i in d['branch_inventory'] if not i['dynamic_dependency_bindings']]
        self.assertEqual((len(old_source),len(missing)),(538,111))
        self.assertTrue(all('projected_dependency' in i for i in old_source))
        self.assertEqual(sum('projected_dependency' in i for i in missing),68)
        self.assertEqual(sum(r.get('projected_condition',{}).get('method')=='ROOT_PROFILE_REVIEW'
                             for r in by_id.values()),45)
        self.assertEqual(len(d['dependency_weight_contract']['unweighted_branch_inventory']),43)
        self.assertEqual(set(d['route_system_detection']['remaining_untyped_original_branch_ids']),
                         {bid for bid,v in by_id.items() if v['unmapped_reason']})
        for b in terminal(self.updated)['downstream_branch_basis']['branch_basis']:
            r=by_id[b['branch_id']]
            self.assertEqual(b['dynamic_route_linkage']['projected_condition'],r.get('projected_condition'))
            if r.get('projected_condition'):
                self.assertTrue(b['dynamic_route_linkage']['actual_state_calculation_refs'])
                self.assertTrue(r['projected_condition']['no_identity_or_legal_gate_changed'])

    def test_projected_state_and_signed_edges_from_actual_options(self):
        d=dynamic(self.updated)
        data=d['downstream_route_delivery_index']['material_review']
        actual={m['model_id']:m for m in d['models']}
        self.assertEqual(len(data['traces']),12)
        for tid,t in data['traces'].items():
            m=actual[t['model_id']]
            self.assertEqual(xi.digest(t),tid)
            self.assertEqual(t['initial_state_ids'],m['initial_state_ids'])
            self.assertEqual(set(t['state_value_ids']),{s['state_id'] for s in m['states']})
            self.assertEqual(set(t['transition_delta_ids']),{e['transition_id'] for e in m['transitions']})
            role_values={}
            for state in m['states']:
                sid=state['state_id']
                expected={(o.get('actor_ref'),o['procedural_role'],o['option_id'])
                          for p in t['provider_names'] for o in state['provider_outputs'][p]['options']
                          if o['option_id'] in t['allowed_options']}
                row=t['state_values'][t['state_value_ids'][sid]]
                got={(o.get('actor_ref'),o['procedural_role'],o['option_id'])
                     for o in row['currently_conditional_review_options']}
                self.assertEqual(got,expected)
                self.assertEqual(len(expected),row['current_review_window_count_not_strength'])
                role_values[sid]=expected
            changed=0
            for e in m['transitions']:
                left,right=role_values[e['from_state_id']],role_values[e['to_state_id']]
                delta=t['role_deltas'][t['transition_delta_ids'][e['transition_id']]]
                self.assertEqual({(v['actor_ref'],v['procedural_role'],o) for v in delta for o in v['gained']},right-left)
                self.assertEqual({(v['actor_ref'],v['procedural_role'],o) for v in delta for o in v['lost']},left-right)
                for v in delta:
                    self.assertEqual(v['signed_delta'],len(v['gained'])-len(v['lost']))
                changed+=left!=right
            self.assertEqual(changed,t['changed_transition_count'])
            self.assertGreater(changed,0)

    def test_original_reports_drive_checks_without_promoting_legal_gates(self):
        for inp,checks in [(self.base,{'REQUEST_ORIGINAL_REPORTS'}),
                           (self.updated,{'CHECK_SUPPORT_AND_REQUEST_COUNTER','COMPARE_BOTH_RETAIN_CONFLICT'})]:
            ix=dynamic(inp)['downstream_route_delivery_index']
            bs=branches(inp)
            relevant=[r['projected_condition']['review_tasks'] for r in ix['rows']
                      if bs[r['branch_id']]['family']=='PROVIDER_OFFICIAL_SOURCE_LEGAL_RESEARCH_REQUESTS']
            self.assertEqual(len(relevant),44)
            self.assertEqual({x for t in relevant for x in t['record_checks_in_operand_order']
                              if not x.endswith('_RECORD')},checks)
            self.assertTrue(all('OBTAIN_ISSUED_TEXT' in t['independent_checks'] for t in relevant))
            self.assertTrue(all('VERIFY_EFFECT_ON_ACTION_DATE' in t['independent_checks'] for t in relevant))

    def test_no_profile_alias_or_cross_case_inheritance(self):
        import xiantian_branch_operands as op
        master={a['action_id']:a for a in self.updated['origin_master_action_ledger']['actions']}
        profiles=terminal(self.updated)['constitutional_authority_reverse']['per_action_subject_scenarios']
        self.assertEqual(set(op._profiles(profiles,master)),{'party_a','trial_court','clerk_a'})
        fake=copy.deepcopy(profiles)
        for rows in fake.values():
            for q in rows:
                q['exact_root_case_profile_binding']['explicit_root_case_id']='OTHER'
        self.assertFalse(op._profiles(fake,master))
        a=next(iter(master))
        self.assertIsNone(op._choice({'record_id':'CASE_EVENT:'+a,'actor_id':'OTHER'},master))
        self.assertIsNone(op._choice({'record_id':master[a]['record_id'],'actor_id':master[a]['actor_ids'][0]},master))

    def test_no_silent_partial_ordered_endpoint_or_path_substitution(self):
        import xiantian_branch_operands as op
        from xiantian_downstream_routes import get
        r=self.updated
        master={a['action_id']:a for a in r['origin_master_action_ledger']['actions']}
        for b in branches(r).values():
            f=b['family']
            if f not in (op.CONTEXT,op.EDGE,op.CONTINUITY,'ACTOR_DOMAIN_PURPOSE_HYPOTHESIS'):
                continue
            loc=b['source_reference']
            source=copy.deepcopy(get(r if loc['origin']=='result' else terminal(r),loc['path']))
            ids,_=op._decode(f,source,master,{},{},{})
            self.assertTrue(ids)
            if f==op.CONTEXT:
                reverse=dict(source,source_action_ids=ids[::-1])
                self.assertFalse(op._decode(f,reverse,master,{},{},{})[0])
                source['source_action_ids'].pop()
            elif f==op.CONTINUITY:source['action_ids'][0]='missing'
            elif f==op.EDGE:source['source_evidence_refs'][ids[0]]=[]
            else:source['existing_path_id']='other'
            self.assertFalse(op._decode(f,source,master,{},{},{})[0])

    def test_dossier_source_does_not_borrow_other_dates_or_roots(self):
        import xiantian_branch_operands as op
        d=dynamic(self.updated)
        master={a['action_id']:a for a in self.updated['origin_master_action_ledger']['actions']}
        defs=[m['definition'] for m in d['models']]
        self.assertEqual(len(op._anchors(defs,master,d['source_lock'])),6)
        for k in master:
            for field in ('occurred_at','source_root','actor_ids'):
                fake=dict(master)
                fake[k]=dict(master[k],**{field:['other'] if field=='actor_ids' else 'other'})
                after=op._anchors(defs,fake,d['source_lock'])
                self.assertEqual(set(after),set(master)-{k})

    def test_new_category_and_filing_inputs_connect_only_identified_items(self):
        import xiantian_branch_operands as op
        case=copy.deepcopy(self.case)
        case['events'][0].update(foundation_category='SERVICE_AND_NOTICE',kind='FILE_CLAIM',
                                 procedure_right_trigger='case_access')
        case['events'][1]['procedural_issue']='case_access'
        result=public(case)
        bs=branches(result)
        ix=dynamic(result)['downstream_route_delivery_index']
        self.assertEqual(ix['material_review']['pending_counts']['NO_CATEGORY_RECORD'],7)
        rights=[r['projected_condition'] for r in ix['rows']
                if r.get('projected_condition',{}).get('method')=='EXACT_PROCEDURAL_RIGHT']
        self.assertEqual(len(rights),6)
        self.assertTrue(all(len(q['links'])==1 for q in rights))
        self.assertEqual(sorted(Counter(q['links'][0]['action_id'] for q in rights).values()),[3,3])
        linked=[x for x in ix['rows'] if bs[x['branch_id']]['family'] in
                ('COURT_ORGANIZATION_AND_AUTHORITY_NODE','PARTY_PROCEDURAL_REVIEW_OPTION',op.INITIATION)
                and x.get('projected_condition')]
        self.assertEqual(len(linked),4)
        aid=next(a['action_id'] for a in result['origin_master_action_ledger']['actions']
                 if a['record_id']==case['events'][0]['id'])
        self.assertTrue(all([v['action_id'] for v in x['projected_condition']['links']]==[aid] for x in linked))

    def test_event_right_needs_own_path_and_source(self):
        import xiantian_branch_operands as op
        master={a['action_id']:a for a in self.updated['origin_master_action_ledger']['actions']}
        a,b=list(master)[:2]
        r={'right_id':'right','document':'doc','target':'target'}
        item=dict(r,event_ids=[a],liability_link_scope='EVENT_EXACT',evidence_refs=master[a]['evidence_refs'],
                  linked_liability_path_ids=op._paths(master[a])['UNIT_CIVIL'])
        def receive(**values):
            return op._decode(op.OWNER,r,master,{},{},{},{'right':[dict(item,**values)]})[0]
        self.assertEqual(receive(),[a])
        self.assertFalse(receive(liability_link_scope='CASE_WIDE_PENDING_FACT_BINDING'))
        self.assertFalse(receive(evidence_refs=master[b]['evidence_refs']))
        self.assertFalse(receive(linked_liability_path_ids=op._paths(master[b])['UNIT_CIVIL']))
        self.assertFalse(receive(target='another'))

    def test_case_matrix_requires_unambiguous_original_carrier(self):
        import xiantian_branch_operands as op
        master={a['action_id']:a for a in self.updated['origin_master_action_ledger']['actions']}
        a,b=list(master)[:2]
        case=master[a]['case_id']
        source=master[a]['source_root']
        r={'case_id':case,'verified_source_roots':[source]}
        def read(roots):
            return op._decode('ORIGINAL_AND_REVIEW_CASE_FOUNDATION',r,master,{},{},{},roots=roots)[0]
        self.assertEqual(read({(case,source):[a]}),[a])
        self.assertFalse(read({(case,source):[a,b]}))
        self.assertFalse(read({('other',source):[a]}))

if __name__=='__main__':unittest.main()
