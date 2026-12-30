import copy
import unittest
from test_dossier_archive_review_main_controller import integrated_case, a, doc, live

def build():
    c=integrated_case();c['actors']['clerk_a']={'name':'clerk_a','role':'合成阅卷办理人员'}
    c['actors']['clerk_b']={'name':'clerk_b','role':'合成档案办理人员'}
    c['dossier_responsibility_observations']=[];c['dossier_copy_comparisons']=[]
    return c

def observation(c,kind,day,phrase,item='CIVIL_HEARING_RECORD',target='SYN-HR',batch='SYN-B1',
                actor=None,source_root=None,side=None,reference=None,relation=None):
    i=len(c['dossier_responsibility_observations'])+1
    identifier='SYN-OBS'+str(i)
    txt=f'{day} 正卷 SYN-V1 批次 {batch} 材料 {target} '+('庭审笔录 ' if item=='CIVIL_HEARING_RECORD' else '开庭通知 ')+(actor+' ' if actor else '')+phrase
    if reference:txt+=' '+reference
    d=doc(identifier,c['case_id'],'合成责任核查记录',txt)
    if source_root:d['source_root']=source_root
    c['documents'].append(d)
    r=dict(observation_id=identifier,case_id=c['case_id'],volume_id='SYN-V1',batch_id=batch,
           item_code=item,document_id=target,kind=kind,event_date=day,source_anchor=a(d),
           operation='ONLINE',effect_side=side,reference_document_id=reference,order_relation=relation)
    if actor:
        c['events'].append(dict(id='SYN-ACT'+str(i),case_id=c['case_id'],time=day,actor_id=actor,
            description=txt,source_ref=identifier,evidence_refs=[identifier]))
        r.update(actor_id=c['case_id']+'::'+actor,actor_source_label=actor,action_record_id='SYN-ACT'+str(i))
    c['dossier_responsibility_observations'].append(r)
    return r

def chain(c,item='CIVIL_HEARING_RECORD',target='SYN-HR',batch='SYN-B1',choice_day='2026-12-20',
          knowledge_actor='clerk_a',root=None):
    for kind,day,phrase,actor,side in [
        ('AUTH_SCOPE','2026-12-16','本项在授权范围',None,None),
        ('DUTY','2026-12-16','负责本项阅卷交付', 'clerk_a',None),
        ('PRIOR_KNOWLEDGE','2026-12-17','已知悉本项应开放', knowledge_actor,None),
        ('AVAILABLE_CHOICE','2026-12-18','可提供本项并完整导出','clerk_a',None),
        ('ACTUAL_SELECTION',choice_day,'决定不提供本项','clerk_a',None),
        ('DELIVERY_OMISSION',choice_day,'实际未提供本项',None,None),
        ('DIRECTIONAL_EFFECT','2026-12-25','请求方无法核对材料并质证',None,'CLAIMANT')]:
        observation(c,kind,day,phrase,item,target,batch,actor,source_root=root,side=side)
    return c

def run(c):
    return live.run_unified_case(copy.deepcopy(c))

def case_review(r):
    return r['dossier_responsibility_review']['by_case'][0]

def branch(h,code):
    return next(b for b in h['purpose_branch_map']['branches'] if b['branch_id']==code)

def assert_user_branches(test,h):
    p=h['purpose_branch_map']
    test.assertEqual(len(p['branches']),9)
    test.assertIsNone(p['decision']['selected_branch_id']);test.assertIsNone(p['decision']['user_judgment'])
    test.assertEqual(p['decision']['decision_owner'],'USER')
    test.assertNotIn('hypothesis_state',h)
    test.assertTrue(all(b['decision']==p['decision'] for b in p['branches']))


class Responsibility(unittest.TestCase):
    def test_clipped_scope_denial_does_not_feed_responsibility(self):
        c=chain(build());r=c['dossier_responsibility_observations'][0]
        d=next(x for x in c['documents'] if x['doc_id']==r['source_anchor']['doc_id'])
        d['body']='否认'+d['body'];r['source_anchor']=a(d,r['source_anchor']['exact'])
        report=run(c)['dossier_responsibility_review']
        self.assertIn(r['observation_id'],[x['observation_id'] for x in report['rejected_observations']])
    def test_previous_terminal_failure_unattributed_hypotheses_preserved(self):
        c=chain(build());c['documents'].append(doc('SYN-UNATTRIBUTED',c['case_id'],'庭审笔录','合成庭审笔录，制作主体待识别。'))
        r=run(c);t=r['claimant_terminal_delivery']
        un=t['unattributed_source_action_hypotheses'][0]
        self.assertIsNone(un['actor_id'])
        self.assertTrue(un['original_action_ids'])
        self.assertEqual(set(un['original_action_ids']),{a['action_id'] for a in r['origin_master_action_ledger']['actions'] if not a['actor_ids']})
        self.assertTrue(un['fact_signal_crime_hypotheses'] or un['element_review_only_registry_hypotheses'])
        bad=copy.deepcopy(t);bad.pop('unattributed_source_action_hypotheses')
        with self.assertRaises(AssertionError):live.validate_claimant_terminal_delivery({},r,bad)
        bad=copy.deepcopy(t);bad['unattributed_source_action_hypotheses'][0]['actor_id']='clerk_a'
        with self.assertRaises(AssertionError):live.validate_claimant_terminal_delivery({},r,bad)

    def test_judicial_responsibility_effective_time_is_not_backdated(self):
        import dossier_responsibility_review as review
        c={'type_code':'民初'}
        for day,state in [('2025-12-25','HISTORICAL_BEHAVIOR_EARLIER_RULE_REVIEW_REQUIRED'),('2026-09-25','PROMULGATION_TIMING_OR_TRANSITION_PENDING'),('2026-12-25','BEHAVIOR_TIME_PUBLIC_VERSION_CANDIDATE_TRANSITION_REVERIFY')]:
            rr=next(x for x in review._effective_sources(c,day,'ONLINE') if x['source_id']=='judicial_responsibility_2026')
            self.assertEqual(rr['version_state'],state);self.assertIn('重大过失',rr['condition'])

    def test_no_actor_invented_from_existing_gaps(self):
        x=case_review(run(build()))
        self.assertTrue(x['discrepancy_reviews']);self.assertFalse(x['actor_purpose_hypotheses'])
        self.assertTrue(x['unbound_gap_review_remains_open'])

    def test_anchored_selection_directed_hypothesis_and_paths(self):
        r=run(chain(build()));x=case_review(r);h=x['actor_purpose_hypotheses'][0]
        assert_user_branches(self,h)
        self.assertTrue(branch(h,'SELECTIVE_OMISSION_FAVORS_COUNTERPARTY')['supporting_or_relevant_observations'])
        self.assertEqual(h['effect_side_candidates'],['FAVORS_COUNTERPARTY'])
        self.assertTrue(h['no_legal_intent_finding_issued_by_this_layer'])
        act=next(a for a in r['origin_master_action_ledger']['actions'] if a['action_id']==h['selection_action']['action_id'])
        self.assertEqual(h['selection_action']['exact_path_ids_by_domain'],act['responsibility_exact_path_ids_by_domain'])
        self.assertEqual(set(h['all_domains_parallel']),{'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'})
        self.assertEqual(r['claimant_terminal_delivery']['dossier_responsibility_navigation'],r['strategy_six_questions']['dossier_responsibility_navigation'])

    def test_same_actor_two_dates_and_targets_same_direction(self):
        c=chain(build());chain(c,'CIVIL_HEARING_NOTICE','SYN-HN','SYN-B2','2026-12-21')
        x=case_review(run(c));self.assertEqual(len(x['continuous_directional_patterns']),1)
        self.assertFalse(x['continuous_directional_patterns'][0]['intent_or_shared_plan_proved'])

    def test_knowledge_of_different_actor_cannot_transfer(self):
        h=case_review(run(chain(build(),knowledge_actor='clerk_b')))['actor_purpose_hypotheses'][0]
        self.assertFalse(h['knowledge_before_choice']);assert_user_branches(self,h)
        self.assertTrue(any('选择前知悉' in x for x in branch(h,'SELECTIVE_OMISSION_FAVORS_COUNTERPARTY')['premises_and_unknowns_to_verify']))

    def test_knowledge_after_choice_cannot_be_prior(self):
        c=chain(build(),choice_day='2026-12-17')
        h=case_review(run(c))['actor_purpose_hypotheses'][0]
        self.assertFalse(h['knowledge_before_choice']);assert_user_branches(self,h)
        self.assertTrue(h['same_day_or_later_actor_knowledge'])

    def test_single_source_repeat_not_independent(self):
        h=case_review(run(chain(build(),root='SYN-SHARED')))['actor_purpose_hypotheses'][0]
        self.assertEqual(len(h['independent_support_roots']),1);assert_user_branches(self,h)

    def test_restriction_changes_hypothesis_not_conviction(self):
        c=chain(build());observation(c,'LAWFUL_RESTRICTION','2026-12-19','依法限制另卷保存')
        x=case_review(run(c));h=x['actor_purpose_hypotheses'][0]
        assert_user_branches(self,h)
        self.assertTrue(any(x['kind']=='LAWFUL_RESTRICTION' for x in branch(h,'LAWFUL_RESTRICTION_OR_OTHER_VOLUME')['supporting_or_relevant_observations']))
        self.assertTrue(any(x['kind']=='LAWFUL_RESTRICTION' for x in branch(h,'SELECTIVE_OMISSION_FAVORS_COUNTERPARTY')['counterevidence_or_conflicting_observations']))
        row=next(r for r in x['discrepancy_reviews'] if r['batch_id']=='SYN-B1')
        self.assertEqual(row['copy_comparison_state'],'SCOPE_AND_RESTRICTION_REPORTS_CONFLICT')

    def test_system_export_and_management_competition(self):
        c=chain(build());observation(c,'SYSTEM_EXPORT','2026-12-20','系统导出失败')
        observation(c,'MANAGEMENT_ERROR','2026-12-25','遗漏扫描发现后补齐')
        h=case_review(run(c))['actor_purpose_hypotheses'][0]
        assert_user_branches(self,h)
        self.assertTrue(any(x['kind']=='SYSTEM_EXPORT' for x in branch(h,'SYSTEM_EXPORT_OR_RENUMBER')['supporting_or_relevant_observations']))
        self.assertTrue(any(x['kind']=='MANAGEMENT_ERROR' for x in branch(h,'MANAGEMENT_ERROR_OR_OMISSION')['supporting_or_relevant_observations']))

    def test_human_name_bound_by_same_case_local_actor(self):
        c=chain(build());c['actors']['clerk_a']['name']='合成 Clerk甲'
        r=next(x for x in c['dossier_responsibility_observations'] if x['kind']=='ACTUAL_SELECTION')
        d=next(x for x in c['documents'] if x['doc_id']==r['source_anchor']['doc_id'])
        d['body']=d['body'].replace('clerk_a','合成 Clerk甲')
        r['actor_source_label']='合成 Clerk甲';r['source_anchor']=a(d)
        event=next(x for x in c['events'] if x['id']==r['action_record_id']);event['description']=d['body']
        h=case_review(run(c))['actor_purpose_hypotheses'][0];self.assertEqual(h['actor_id'],c['case_id']+'::clerk_a')

    def test_actual_selection_lacks_exact_original_actor(self):
        c=chain(build());r=next(x for x in c['dossier_responsibility_observations'] if x['kind']=='ACTUAL_SELECTION')
        r['actor_id']=c['case_id']+'::clerk_b'
        x=case_review(run(c));self.assertFalse(x['actor_purpose_hypotheses'])
        self.assertTrue(any(o.get('actor_attribution_pending') for f in x['discrepancy_reviews'] for o in f['observations'] if o['kind']=='ACTUAL_SELECTION'))

    def test_same_text_after_renumber_is_not_omission(self):
        c=chain(build());d=copy.deepcopy(c['documents'][0]);d['doc_id']='SYN-HR';d['source_root']='SYN-HR';c['documents'].append(d)
        cd=doc('SYN-COMPARE',c['case_id'],'合成原件与复制件比对','正卷 SYN-V1 批次 SYN-B1 原件与复制件 SYN-HR SYN-D1 同一材料，重编号。')
        c['documents'].append(cd)
        c['dossier_copy_comparisons']=[dict(case_id=c['case_id'],volume_id='SYN-V1',batch_id='SYN-B1',
            item_code='CIVIL_HEARING_RECORD',document_id='SYN-HR',copied_document_id='SYN-D1',comparison_anchor=a(cd))]
        x=case_review(run(c));h=x['actor_purpose_hypotheses'][0];assert_user_branches(self,h)
        self.assertTrue(branch(h,'SELECTIVE_OMISSION_FAVORS_CLAIMANT')['objective_counterfacts_or_boundaries'])
        self.assertTrue(next(r for r in x['discrepancy_reviews'] if r['batch_id']=='SYN-B1')['same_complete_reported_text'])

    def test_order_conflict_is_not_legal_order_violation(self):
        c=build();observation(c,'ORDER_EXPECTED','2026-12-20','目录顺序在之前',reference='SYN-D1',relation='BEFORE')
        observation(c,'ORDER_OBSERVED','2026-12-21','实际顺序在之后',reference='SYN-D1',relation='AFTER')
        r=next(r for r in case_review(run(c))['discrepancy_reviews'] if r['batch_id']=='SYN-B1')
        self.assertEqual(r['copy_comparison_state'],'SOURCE_REPORTED_ORDER_DIFFERENCE_NATIONAL_CONFORMITY_PENDING')
        self.assertFalse(r['actual_legal_effect_or_liability_established'])

    def test_same_order_does_not_flag(self):
        c=build();observation(c,'ORDER_EXPECTED','2026-12-20','目录顺序在之前',reference='SYN-D1',relation='BEFORE')
        observation(c,'ORDER_OBSERVED','2026-12-21','实际顺序在之前',reference='SYN-D1',relation='BEFORE')
        r=next(r for r in case_review(run(c))['discrepancy_reviews'] if r['batch_id']=='SYN-B1');self.assertFalse(r['order_difference_reported']);self.assertTrue(r['order_same_direction_reported']);self.assertEqual(len(r['observations']),2)

    def test_order_selective_purpose_while_legal_order_pending(self):
        c=build()
        for kind,day,phrase,actor,side in [
            ('DUTY','2026-12-16','负责本项阅卷交付','clerk_a',None),
            ('PRIOR_KNOWLEDGE','2026-12-17','已知悉本项顺序','clerk_a',None),
            ('AVAILABLE_CHOICE','2026-12-18','可更正本项顺序','clerk_a',None),
            ('ACTUAL_SELECTION','2026-12-20','人为调换本项','clerk_a',None),
            ('DIRECTIONAL_EFFECT','2026-12-25','请求方无法核对本项原顺序',None,'CLAIMANT')]:
            observation(c,kind,day,phrase,actor=actor,side=side)
        observation(c,'ORDER_EXPECTED','2026-12-19','目录顺序在之前',reference='SYN-D1',relation='BEFORE')
        observation(c,'ORDER_OBSERVED','2026-12-21','实际顺序在之后',reference='SYN-D1',relation='AFTER')
        x=case_review(run(c));h=x['actor_purpose_hypotheses'][0];assert_user_branches(self,h)
        self.assertTrue(any(z['kind']=='ORDER_OBSERVED' for z in branch(h,'ORDER_OBSCURING_FAVORS_COUNTERPARTY')['supporting_or_relevant_observations']))
        self.assertIn('PENDING',next(r for r in x['discrepancy_reviews'] if r['batch_id']=='SYN-B1')['national_order_rule_state'])

    def test_actual_archive_absence_not_promoted(self):
        c=chain(build());observation(c,'ARCHIVE_ABSENCE','2026-12-25','馆藏核验未存')
        r=next(r for r in case_review(run(c))['discrepancy_reviews'] if r['batch_id']=='SYN-B1')
        self.assertEqual(r['archive_absence_state'],'SOURCE_REPORTED_ABSENCE_REQUIRES_ORIGINAL_ARCHIVE_VERIFICATION');self.assertFalse(r['actual_legal_effect_or_liability_established'])

    def test_negated_or_unanchored_claim_not_used(self):
        c=chain(build());r=next(x for x in c['dossier_responsibility_observations'] if x['kind']=='PRIOR_KNOWLEDGE')
        r['source_anchor']['end']+=1
        x=run(c);h=case_review(x)['actor_purpose_hypotheses'][0]
        self.assertFalse(h['knowledge_before_choice']);self.assertTrue(x['dossier_responsibility_review']['rejected_observations'])

    def test_party_receipt_never_volume_gap(self):
        c=chain(build());c['dossier_acquisition_records']=[]
        x=run(c);self.assertFalse(x['dossier_responsibility_review']['by_case'])

if __name__=='__main__':unittest.main()
