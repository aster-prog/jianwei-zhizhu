"""Public-entry downstream dependency acceptance, entirely synthetic input."""
import copy
import unittest
from collections import defaultdict, Counter
from unittest.mock import patch
from test_xiantian_dynamic_conduction import synthetic, dynamic, selected_model
from test_dossier_responsibility_review import observation, live, chain, build
from test_xiantian_dynamic_balance import public
import xiantian_conductor as xi

DOMAINS={'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'}

def terminal(r):
    return r['claimant_terminal_delivery']

def branches(r):
    return {b['branch_id']:b for b in terminal(r)['user_decision_delivery']['branches']}

def baseline():
    c=chain(build())
    observation(c,'SYSTEM_EXPORT','2026-12-20','系统导出失败')
    observation(c,'LAWFUL_RESTRICTION','2026-12-19','依法限制另卷保存')
    observation(c,'MANAGEMENT_ERROR','2026-12-25','发现后补齐')
    # Frozen 993 control: exact same phrase occurs in different document roles.
    c['documents'].append(dict(doc_id='SYN-ROLE-ORIGINAL',source_root='SYN-ROLE-ORIGINAL',
        case_id=c['case_id'],title='合成结构化裁判文本',
        body='原告诉称：甲提交证据。\n原告转述旧文书“本院查明：甲提交证据”。\n被告辩称：甲提交证据。\n证据材料：甲提交证据。\n本院查明：甲提交证据。\n本院认为：甲提交证据，但另有条件。\n判决如下：甲提交证据。\n附件：甲提交证据。',
        body_complete=True,page_count=1,read_page_count=1,version_id='SYN-V2',
        attachments=[{'doc_id':'SYN-CHILD','body':'另附独立文件：甲提交证据。'}],attachment_count=1,attachment_ids=['SYN-CHILD']))
    return c

def update(c):
    newer=copy.deepcopy(c)
    observation(newer,'PRIOR_KNOWLEDGE','2026-12-26','已签收更正回证',actor='clerk_a')
    observation(newer,'CORRECTION_REQUEST','2026-12-27','申请更正并要求补齐',actor='party_a')
    return newer

class DownstreamPublic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case=baseline()
        cls.r=public(cls.case);cls.t=terminal(cls.r);cls.d=dynamic(cls.r);cls.b=branches(cls.r)
        cls.new=update(cls.case)
        cls.r2=public(cls.new);cls.d2=dynamic(cls.r2);cls.b2=branches(cls.r2)
        cls.receipt=cls.t['downstream_provider_trace'];cls.receipt2=terminal(cls.r2)['downstream_provider_trace']
        cls.basis=cls.t['downstream_branch_basis'];cls.basis2=terminal(cls.r2)['downstream_branch_basis']
        cls.route_index=cls.d['downstream_route_delivery_index'];cls.route_index2=cls.d2['downstream_route_delivery_index']

    def test_registered_source_and_original_path_conservation(self):
        self.assertEqual(len(self.r['machine_context_intake']['sources']),17)
        self.assertEqual(len(self.r2['machine_context_intake']['sources']),19)
        self.assertEqual(len(self.b),760)
        self.assertEqual(len(self.t['user_decision_delivery']['families_and_counts']),43)
        for r,d,b in [(self.r,self.d,self.b),(self.r2,self.d2,self.b2)]:
            master=r['origin_master_action_ledger']
            original={a['action_id']:a for a in master['actions']}
            paths={p['path_id']:p for p in r['responsibility_ledger']}
            self.assertEqual(set(d['source_lock']['original_action_ids']),set(original))
            self.assertEqual(set(d['source_lock']['original_responsibility_path_ids']),set(paths))
            self.assertEqual({x['branch_id'] for x in d['branch_inventory']},set(b))
            responsibility=[x for x in b.values() if x['family']=='EXACT_THREE_DOMAIN_PATH']
            self.assertEqual({x['source_record_identifiers']['path_id'] for x in responsibility},set(paths))
            self.assertEqual({x['domain'] for x in responsibility},DOMAINS)
            for x in b.values():
                for a in x['original_actions']:
                    self.assertIn(a['action_id'],original)
                    self.assertEqual(a['actor_ids'],original[a['action_id']]['actor_ids'])
                    self.assertEqual(x['original_paths_by_exact_action'][a['action_id']],
                                     original[a['action_id']]['responsibility_exact_path_ids_by_domain'])
                self.assertEqual(x['user_decision']['decision_owner'],'USER')
                self.assertIsNone(x['user_decision']['selected_branch_id'])
                self.assertIsNone(x['user_decision']['user_judgment'])

    def test_directional_competing_hypotheses_and_unattributed_preserved(self):
        rows=[b for b in self.b.values() if b['family']=='DOSSIER_PURPOSE_BRANCH']
        self.assertTrue(rows)
        by_id=defaultdict(list)
        for b in rows:
            by_id[b['source_record_identifiers'].get('branch_id')].append(b)
            if b['source_context'].get('actor_id') is None:
                self.assertFalse(b['original_actions'])
                self.assertFalse(b['original_paths_by_exact_action'])
        self.assertTrue(any(b['source_context'].get('actor_id') is None for b in rows))
        self.assertTrue(by_id['SELECTIVE_OMISSION_FAVORS_CLAIMANT'])
        self.assertTrue(by_id['SELECTIVE_OMISSION_FAVORS_COUNTERPARTY'])
        self.assertTrue(by_id['LAWFUL_RESTRICTION_OR_OTHER_VOLUME'])
        self.assertTrue(by_id['SYSTEM_EXPORT_OR_RENUMBER'])
        self.assertTrue(by_id['MANAGEMENT_ERROR_OR_OMISSION'])
        positive=next(b for b in by_id['SELECTIVE_OMISSION_FAVORS_COUNTERPARTY'] if b['source_context'].get('actor_id') is not None)
        self.assertTrue(positive['recorded_counterevidence_or_unverified_conditions'])
        self.assertTrue(positive['authority_and_behavior_time_version'])
        self.assertTrue(positive['machine_context_evidence_refs']['whole_source_refs'])

    def test_actual_provider_receipts_use_live_local_functions_and_original_source_epoch(self):
        import downstream_provider_trace as pt
        for r,proof in ((self.r,self.receipt),(self.r2,self.receipt2)):
            self.assertEqual(proof['contract_id'],pt.CONTRACT_ID)
            self.assertEqual(proof['corpus_sha256'],r['machine_context_intake']['corpus_sha256'])
            checks=pt.validate_receipt(proof,proof['corpus_sha256'],r,terminal(r))
            self.assertEqual(checks['call_count'],len(proof['calls']))
            self.assertTrue(checks['exact_output_matches'])
            calls={x['call_id']:x for x in proof['calls']}
            providers=defaultdict(list)
            for x in calls.values():
                providers[x['provider_id']].append(x)
                self.assertRegex(x['source_file_sha256'],r'^[0-9a-f]{64}$')
                self.assertRegex(x['function_source_sha256'],r'^[0-9a-f]{64}$')
                self.assertLessEqual(x['source_line_start'],x['source_line_end'])
                self.assertLess(x['entry_order'],x['exit_order'])
                if x['parent_call_id']:
                    parent=calls[x['parent_call_id']]
                    self.assertLess(parent['entry_order'],x['entry_order'])
                    self.assertLess(x['exit_order'],parent['exit_order'])
                self.assertIsInstance(x['input_summary'],dict)
                for out in x['outputs']:
                    self.assertRegex(out['sha256'],r'^[0-9a-f]{64}$')
            self.assertFalse(set(providers)&set(proof['not_invoked']))
            self.assertTrue(proof['machine_gate_opened_before_trace_activation'])
            self.assertTrue(proof['dynamic_internal_calls_excluded_from_duplicate_capture'])
            self.assertTrue(proof['provider_receipt_does_not_prove_legal_conclusion'])
            self.assertTrue(proof['no_raw_source_text_or_inferred_legal_fact_collected'])
            self.assertEqual(len(proof['expert_capability_mapping']),11)
            for name in ('scripts/dossier_responsibility_review.py:review','scripts/choice_chain_core.py:_master_origin_ledger',
                         'scripts/live_engine.py:bind_shared_responsibility','scripts/official_practice_signals.py:attach',
                         'scripts/anomaly_parasitic_conduction.py:attach','scripts/user_decision_delivery.py:build'):
                self.assertIn(name,providers)
            delivered_paths={(x['origin'],tuple(x['path'])) for x in checks['exact_output_matches']}
            self.assertIn(('terminal',('user_decision_delivery',)),delivered_paths)
            self.assertIn(('result',('dossier_responsibility_review',)),delivered_paths)
            for info in proof['expert_capability_mapping'].values():
                self.assertTrue(info['not_an_independent_ai_execution'])
                self.assertTrue(set(info['actual_function_call_ids'])<=calls.keys())
        self.assertNotEqual(self.receipt['corpus_sha256'],self.receipt2['corpus_sha256'])
        self.assertNotEqual(self.receipt['receipt_sha256'],self.receipt2['receipt_sha256'])

    def test_exact_typed_branch_dependencies_vs_review_affiliations_and_unmapped(self):
        import xiantian_downstream_routes as routes
        for r,d,b,index in ((self.r,self.d,self.b,self.route_index),
                            (self.r2,self.d2,self.b2,self.route_index2)):
            self.assertEqual(index['contract_id'],routes.CONTRACT_ID)
            rows={x['branch_id']:x for x in index['rows']}
            self.assertEqual(set(rows),set(b));self.assertEqual(len(rows),len(index['rows']))
            self.assertEqual(dict(Counter(x['status'] for x in rows.values())),index['status_counts'])
            self.assertTrue(index['source_association_not_misrepresented_as_typed_calculation'])
            typed=[x for x in rows.values() if x['typed_model_provider_bindings']]
            projected=[x for x in rows.values() if x.get('projected_condition')]
            review=[x for x in rows.values() if x['review_only_model_ids'] and not x['typed_model_provider_bindings'] and not x.get('projected_condition')]
            unmapped=[x for x in rows.values() if x['status']=='NO_VERIFIED_DYNAMIC_DEPENDENCY']
            self.assertTrue(typed);self.assertTrue(projected);self.assertTrue(unmapped)
            self.assertEqual(len(typed)+len(projected)+len(review)+len(unmapped),len(rows))
            self.assertTrue(all(not x['unmapped_reason'] and x['projected_condition']['links'] for x in projected))
            self.assertTrue(all(x['unmapped_reason'] and x['future_evidence_required'] for x in review+unmapped))
            for m in d['models']:
                definition=m['definition'];state_ids={s['state_id'] for s in m['states']}
                for binding in definition.get('downstream_route_bindings',[]):
                    bid=binding['branch_id'];source=b[bid]
                    self.assertTrue(binding['original_legal_gate_not_changed'])
                    self.assertEqual(binding['source_record_sha256'],source['source_reference']['source_record_sha256'])
                    self.assertTrue(set(binding['provider_names'])<=set(definition['providers']))
                    self.assertTrue(set(binding['source_doc_ids'])<=set(d['source_lock']['source_occurrence_ids']))
                    ix=next(x for x in rows[bid]['typed_model_provider_bindings'] if x['model_id']==m['model_id'])
                    self.assertEqual(ix['expanded_state_count'],len(state_ids))
                    self.assertEqual(ix['exact_binding_sha256'],routes.digest(binding))
                    if binding['binding_kind']=='EXACT_DOSSIER_PURPOSE_REVIEW_WINDOWS':
                        self.assertEqual(binding['exact_scope'],{k:source['source_context'][k] for k in routes.SCOPE_KEYS})
                        self.assertEqual(binding['canonical_handler'],source['source_context'].get('actor_id'))
                        if binding['canonical_handler'] is None:
                            self.assertTrue(binding['specific_binding']['unidentified_handler_not_assigned'])
                    elif binding['binding_kind']=='EXACT_ORIGINAL_PATH_EVIDENCE_REVIEW_WINDOWS':
                        specific=binding['specific_binding']
                        self.assertIn(specific['original_path_id'],source['original_paths_by_exact_action'][specific['original_action_id']][specific['domain']])
                    elif binding['binding_kind']=='EXACT_DOCKET_EDGE_CONDITION':
                        self.assertEqual(binding['specific_binding']['edge_index'],source['source_reference']['path'][-1])
                    elif binding['binding_kind']=='EXACT_ORIGINAL_ACTION_EVIDENCE_PROCEDURE_REVIEW':
                        aid=binding['specific_binding']['original_action_id']
                        self.assertEqual({a['action_id'] for a in source['original_actions']},{aid})
                        self.assertEqual(binding['exact_scope']['action_id'],aid)
                        self.assertEqual(binding['exact_scope'],definition['scope'])
                        self.assertEqual(binding['specific_binding']['source_field_audit_sha256'],routes.digest(definition['source_field_audit']))
                    elif binding['binding_kind']=='EXACT_DOSSIER_SELECTION_EVIDENCE_PROCEDURE_TASK':
                        aid=binding['specific_binding']['original_action_id']
                        self.assertEqual({a['action_id'] for a in source['original_actions']},{aid})
                        observation=binding['specific_binding']['source_anchor']
                        self.assertIn(observation['doc_id'],binding['source_doc_ids'])
                        self.assertTrue(binding['specific_binding']['only_current_same_item_source_and_procedure_review_not_original_fact_or_liability'])
                    else:self.fail('Unexpected typed binding without source-condition test: '+binding['binding_kind'])

    def test_actual_dependency_calculation_and_exact_changes_follow_only_bound_providers(self):
        import xiantian_downstream_routes as routes
        any_change=False;any_unchanged=False;any_restriction=False
        for m in self.d['models']:
            bindings={b['branch_id']:b for b in m['definition'].get('downstream_route_bindings',[])}
            ss={s['state_id']:s for s in m['states']}
            for s in m['states']:
                rows=s['downstream_condition_reviews']
                self.assertEqual({r['branch_id'] for r in rows},set(bindings))
                # Independent reconstruction from exact declared provider outputs, not branch text.
                epoch=rows[0]['source_epoch_sha256'] if rows else s['source_root_namespace_sha256']
                expected=routes.calculate(m['definition'],s['provider_outputs'],s['active_causal_provenance'],epoch)
                self.assertEqual(rows,expected)
                receipt=s['downstream_review_receipt']
                self.assertEqual(receipt['downstream_child_calculation_function'],'xiantian_downstream_routes.calculate')
                self.assertEqual(receipt['downstream_review_output_sha256'],routes.digest(rows))
                self.assertEqual(receipt['downstream_review_registered_branch_count'],len(bindings))
                self.assertEqual(receipt['downstream_review_source_namespace_sha256'],s['source_root_namespace_sha256'])
                self.assertEqual(receipt['downstream_review_causal_provenance_sha256'],routes.digest(s['active_causal_provenance']))
                for row in rows:
                    binding=bindings[row['branch_id']]
                    self.assertEqual(row['source_epoch_sha256'],s['source_root_namespace_sha256'])
                    self.assertEqual(row['active_causal_provenance_sha256'],routes.digest(s['active_causal_provenance']))
                    self.assertFalse(row['actual_evidence_or_legal_effect_established'])
                    self.assertTrue(row['source_record_and_legal_thresholds_unchanged'])
                    self.assertIsNone(row['selected_branch_id']);self.assertIsNone(row['user_judgment'])
                    for o in row['currently_conditional_review_options']:
                        self.assertIn(o['provider'],binding['provider_names'])
                        self.assertIn(o['option_id'],binding['permitted_review_option_ids'])
                        self.assertTrue(set(o['source_refs'])<=set(self.d['source_lock']['source_occurrence_ids']))
                    if binding['binding_kind']=='EXACT_DOSSIER_PURPOSE_REVIEW_WINDOWS' and binding['specific_binding']['source_purpose_id']=='LAWFUL_RESTRICTION_OR_OTHER_VOLUME':
                        any_restriction=True
                        self.assertNotIn('HANDLER_SUPPLEMENT',{o['option_id'] for o in row['currently_conditional_review_options']})
            for e in m['transitions']:
                a,b=ss[e['from_state_id']]['downstream_condition_reviews'],ss[e['to_state_id']]['downstream_condition_reviews']
                self.assertEqual(e['downstream_review_changes'],routes.changes(a,b))
                any_change|=bool(e['downstream_review_changes'])
                any_unchanged|=bool(a) and not bool(e['downstream_review_changes'])
                for ch in e['downstream_review_changes']:
                    self.assertIn(ch['branch_id'],bindings)
                    self.assertTrue(ch['not_a_merits_change_or_decision'])
        self.assertTrue(any_change);self.assertTrue(any_unchanged);self.assertTrue(any_restriction)

    def test_actual_new_sources_and_full_recomputation_same_conditional_output(self):
        import dossier_responsibility_review as dossier
        m=selected_model(self.r);newm=selected_model(self.r2)
        actor_ids={a['actor_id'] for a in self.r['all_participant_actor_root']['participants']}
        self.assertNotEqual(self.d['source_lock']['corpus_sha256'],self.d2['source_lock']['corpus_sha256'])
        self.assertEqual(m['model_id'],newm['model_id'])
        old={s['code']:s for s in m['states']}
        same=[s for s in newm['states'] if s['code'] in old]
        self.assertTrue(same)
        for s in same:
            self.assertNotEqual(s['state_id'],old[s['code']]['state_id'])
            self.assertNotEqual(s['source_root_namespace_sha256'],old[s['code']]['source_root_namespace_sha256'])
            p={r['provider']:r['input_sha256'] for r in old[s['code']]['provider_trace']}
            for row in s['provider_trace']:
                self.assertNotEqual(row['input_sha256'],p[row['provider']])
        fresh=xi._explore(m['definition'],dossier.dynamic_calculate,self.d['source_lock'],actor_ids,
                          m['related_existing_branch_ids'],m['budget'],force_full_provider_recompute=True)
        self.assertEqual([s['downstream_condition_reviews'] for s in fresh['states']],
                         [s['downstream_condition_reviews'] for s in m['states']])
        self.assertEqual([e['downstream_review_changes'] for e in fresh['transitions']],
                         [e['downstream_review_changes'] for e in m['transitions']])
        self.assertEqual(fresh['metrics']['cached_provider_reuses'],0)
        self.assertGreater(fresh['metrics']['actual_fine_calculation_calls'],m['metrics']['actual_fine_calculation_calls'])
        self.assertEqual(fresh['downstream_review_metrics']['exact_cached_review_reuses'],0)
        self.assertEqual(fresh['downstream_review_metrics']['actual_review_calculations'],len(fresh['states']))
        self.assertEqual(m['downstream_review_metrics']['actual_review_calculations']+m['downstream_review_metrics']['exact_cached_review_reuses'],len(m['states']))
        self.assertEqual([s['downstream_review_receipt'] for s in fresh['states']],
                         [s['downstream_review_receipt'] for s in m['states']])
        for s in same:
            self.assertNotEqual(s['downstream_review_receipt']['downstream_review_input_sha256'],
                                old[s['code']]['downstream_review_receipt']['downstream_review_input_sha256'])

        # Old 1021 exact synthetic IDs are conserved even though some now
        # have a precise new EVIDENCE_FEEDBACK model. Reconstruct the prior
        # no-legacy-model scope by ignoring ONLY the newly repaired adapter.
        new_model_ids={m['model_id'] for m in self.d['models'] if m['adapter']=='EVIDENCE_FEEDBACK'}
        legacy_unlinked=[row for row in self.d['branch_inventory']
                         if not any(x['model_id'] not in new_model_ids for x in row['dynamic_dependency_bindings'])]
        self.assertEqual(len(legacy_unlinked),314)
        self.assertEqual(xi.digest(sorted(x['branch_id'] for x in legacy_unlinked)),'6994e88a840a62535e8dc029a323135718a6b8793d472d9bf6198ca4911d7c61')
        current_unmapped={row['branch_id'] for row in self.route_index['rows'] if row['status']=='NO_VERIFIED_DYNAMIC_DEPENDENCY'}
        prior={r['branch_id'] for r in self.d['branch_inventory'] if not r['dynamic_dependency_bindings']}
        added={r['branch_id'] for r in self.d['branch_inventory'] if r.get('projected_dependency')} & prior
        self.assertEqual(len(prior),111)
        self.assertEqual(len(added),68)
        self.assertEqual(current_unmapped,prior-added)
        self.assertEqual(len(current_unmapped),43)
        self.assertTrue(current_unmapped<={x['branch_id'] for x in legacy_unlinked})
        b2=self.b2
        # A source-lock change is not a substantive change to every unrelated original record.
        stable=[x for x in legacy_unlinked if x['branch_id'] in b2 and x['source_reference']==b2[x['branch_id']]['source_reference']]
        self.assertEqual(len(stable),197)
        self.assertEqual(xi.digest(sorted(x['branch_id'] for x in stable)),'f413d29b59f9f09ad3c154da552adc4b66651adbd4ac9adbf842d92c0ecfe80b')
        unaffected=0;enriched=0;lead_ids={'SYN-OBS11','SYN-OBS12'}
        lead_distribution=Counter()
        old_ids=self.r['machine_context_intake']['source_occurrence_ids']
        new_ids=self.r2['machine_context_intake']['source_occurrence_ids']
        self.assertEqual((old_ids.index('SYN-CHILD'),new_ids.index('SYN-CHILD')),(16,18))
        old_sources={d['doc_id']:d for d in self.r['machine_context_intake']['sources']}
        new_sources={d['doc_id']:d for d in self.r2['machine_context_intake']['sources']}
        old_child,new_child=old_sources['SYN-CHILD'],new_sources['SYN-CHILD']
        self.assertEqual(old_child,new_child)
        for x in stable:
            a=self.b[x['branch_id']];b=b2[x['branch_id']]
            self.assertEqual(a['authority_and_behavior_time_version'],b['authority_and_behavior_time_version'])
            self.assertEqual(a['possible_path_or_choice'],b['possible_path_or_choice'])
            self.assertEqual(a['possible_effects_if_conditions_satisfied'],b['possible_effects_if_conditions_satisfied'])
            ca=a['conditions_and_statutory_gates'];cb=b['conditions_and_statutory_gates']
            if ca==cb:
                unaffected+=1
                continue
            # The frozen input adds two real source records. Same raw
            # candidate-row hash and no typed *hypothetical* dependency do
            # not prohibit an independent element-matrix source lead update.
            # Allow ONLY these two exact unassigned-source lead additions;
            # every original statutory element and action-linked passage
            # must remain identical, and there is no attribution or merits.
            self.assertEqual(a['family'],'LAW_ROUTE_ALL_COVERAGE')
            normalized=copy.deepcopy(cb);observed=set()
            for inquiry in normalized['all_registered_element_inquiries']:
                for did in inquiry['other_original_document_lead_ids']:
                    if did in lead_ids:observed.add(did)
                inquiry['other_original_document_lead_ids']=[did for did in inquiry['other_original_document_lead_ids'] if did not in lead_ids]
                keep=[]
                for lead in inquiry['unassigned_source_leads']:
                    if lead['document_id'] not in lead_ids:
                        did=lead['document_id']
                        self.assertEqual(lead['intake_occurrence_index'],new_ids.index(did))
                        if old_ids.index(did)!=new_ids.index(did):
                            self.assertEqual(did,'SYN-CHILD')
                            # Normalize solely the actual manifest-list ordinal
                            # of this existing attachment, after validating
                            # both corpora and the unchanged complete source.
                            lead['intake_occurrence_index']=old_ids.index(did)
                        keep.append(lead);continue
                    self.assertEqual(lead['intake_occurrence_index'],new_ids.index(lead['document_id']))
                    self.assertTrue(lead['not_yet_mapped_to_original_action'])
                    self.assertTrue(lead['original_document_is_not_proof_of_actor_or_law_elements'])
                    self.assertEqual(lead['case_relation'],'SAME_CASE_SOURCE_NOT_ACTOR_PROOF')
                    self.assertNotIn('actor_id',lead);self.assertNotIn('responsibility_path_id',lead)
                    observed.add(lead['document_id'])
                inquiry['unassigned_source_leads']=keep
            self.assertTrue(observed and observed<=lead_ids)
            lead_distribution[tuple(sorted(observed))]+=1
            for inquiry in ca['all_registered_element_inquiries']:
                for lead in inquiry['unassigned_source_leads']:
                    self.assertEqual(lead['intake_occurrence_index'],old_ids.index(lead['document_id']))
            self.assertEqual(ca,normalized)
            enriched+=1
        self.assertEqual((unaffected,enriched),(169,28))
        self.assertEqual(lead_distribution,Counter({('SYN-OBS11','SYN-OBS12'):22,('SYN-OBS12',):6}))

    def test_exact_source_positions_law_and_governance_not_a_strength_score(self):
        import downstream_branch_basis as basis
        from hashlib import sha256
        for r,d,b,contract,receipt,index in ((self.r,self.d,self.b,self.basis,self.receipt,self.route_index),
                                              (self.r2,self.d2,self.b2,self.basis2,self.receipt2,self.route_index2)):
            self.assertEqual(contract['contract_id'],basis.CONTRACT_ID)
            self.assertEqual(contract['policy'],basis.POLICY)
            forbidden={'strength_score','power_score','economic_strength_score','political_influence_score',
                       'guilt_score','responsibility_score','win_probability','recommendation','recommended_branch_id'}
            def keys(value):
                if isinstance(value,dict):
                    for key,v in value.items():
                        yield key
                        yield from keys(v)
                elif isinstance(value,list):
                    for v in value:yield from keys(v)
            self.assertFalse(forbidden & set(keys(contract)))
            self.assertEqual(contract['source_epoch_sha256'],r['machine_context_intake']['corpus_sha256'])
            self.assertEqual(contract['coverage']['original_branch_count'],len(b))
            self.assertEqual(contract['coverage']['basis_branch_count'],len(b))
            self.assertEqual({row['branch_id'] for row in contract['branch_basis']},set(b))
            registry=contract['source_position_registry'];sources={x['doc_id']:x for x in r['machine_context_intake']['sources']}
            calls={x['call_id']:x for x in receipt['calls']};irow={x['branch_id']:x for x in index['rows']}
            acts={a['action_id']:a for a in r['origin_master_action_ledger']['actions']}
            lawreg=contract['exact_official_article_request_registry'];aregs=contract['original_action_basis_registry']
            def validate_ref(ref):
                val=basis._get(r if ref['origin']=='result' else terminal(r),ref['path'])
                self.assertEqual(basis._digest(val),ref['source_record_sha256'])
                return val
            for did,doc in contract['source_document_registry'].items():
                self.assertEqual(doc['source_root'],sources[did]['source_root'])
                self.assertTrue(doc['authenticity_or_legal_truth_not_independently_proved'])
            for k,loc in registry.items():
                source=sources[loc['doc_id']]
                f=next(f for f in source['machine_fields'] if f['field_id']==loc['field_id'])
                text=f['exact_supplied_text'][loc['start']:loc['end']]
                self.assertEqual(sha256(text.encode()).hexdigest(),loc['sha256'])
                self.assertEqual(loc['source_root'],source['source_root'])
                self.assertEqual(loc['field_sha256'],f['content_sha256'])
                self.assertEqual(k,loc['context_sha256'])
            for aid,row in aregs.items():
                a=acts[aid]
                self.assertEqual(row['actor_ids'],a['actor_ids'])
                self.assertEqual(row['recorded_occurred_at'],a['occurred_at'])
                self.assertEqual(row['source_root'],a['source_root'])
                self.assertEqual(validate_ref(row['original_action_ref']),a)
                self.assertTrue(set(row['original_evidence_doc_ids'])<=set(a['evidence_refs']))
                for ref in row['documented_actor_profile_refs_only_source_reports']:
                    self.assertIn(ref['actor_id'],a['actor_ids'])
                    self.assertTrue(ref['not_a_general_strength_or_influence_metric'])
                    validate_ref(ref['observation_ref'])
                for ref in row['exact_action_actor_duty_refs']:
                    self.assertIn(ref['actor_id'],a['actor_ids']);validate_ref(ref)
            for row in contract['branch_basis']:
                raw=b[row['branch_id']];aids={x['action_id'] for x in raw['original_actions']}
                self.assertEqual(set(row['original_action_basis_ids']),aids)
                self.assertEqual(row['source_reference'],raw['source_reference'])
                self.assertEqual(row['source_context'],raw['source_context'])
                linkage=row['actual_runtime_provider_linkage']
                for rc in linkage['matched_receipts']:
                    c=calls[rc['call_id']]
                    self.assertEqual(c['provider_id'],rc['provider_id'])
                    self.assertEqual(rc['output_path'],raw['source_reference']['path'][:len(rc['output_path'])])
                    self.assertEqual(rc['observed_output_sha256'],rc['final_output_sha256'])
                dynamic_link=row['dynamic_route_linkage']
                self.assertEqual(dynamic_link['status'],irow[row['branch_id']]['status'])
                self.assertEqual(dynamic_link['typed_model_provider_bindings'],irow[row['branch_id']]['typed_model_provider_bindings'])
                evidence=row['evidence_basis']
                self.assertEqual(validate_ref(evidence['support_and_source_leads_ref']),raw['recorded_support_or_source_leads'])
                self.assertEqual(validate_ref(evidence['counterevidence_and_unverified_ref']),raw['recorded_counterevidence_or_unverified_conditions'])
                self.assertEqual(validate_ref(evidence['conditions_and_statutory_gates_ref']),raw['conditions_and_statutory_gates'])
                law=row['legal_basis'];self.assertTrue(law['no_nearby_case_action_or_general_law_inherited_as_applicable'])
                for ref in law['provider_law_candidate_refs']+law['registered_element_law_refs']+law['existing_verbatim_excerpt_refs']:
                    validate_ref(ref)
                for req in law['exact_official_article_request_refs']:
                    q=lawreg[req['request_id']]
                    rr=validate_ref(q['record_ref'])
                    self.assertIn(rr['action_id'],aids)
                    self.assertTrue(q['actual_applicability_not_inferred'])
                    if q['original_text_ref']:validate_ref(q['original_text_ref'])
                world=row['real_world_and_governance_basis']
                self.assertTrue(world['unproved_power_resources_constraints_organizational_relation_and_actual_effect_not_scored'])
                for ref in world['specific_scope_observation_refs']:
                    validate_ref(ref['observation_ref'])
                    if ref['context_sha256']:self.assertIn(ref['context_sha256'],registry)
                self.assertEqual(row['user_decision'],basis.POLICY)
            self.assertTrue(contract['coverage']['with_exact_runtime_output_prefix'])
            self.assertTrue(contract['coverage']['with_law_candidates_or_locators'])
            self.assertTrue(contract['coverage']['with_scope_observation'])
            self.assertTrue(contract['coverage']['without_linked_official_text'])
            # Explicitly offline input cannot be credited with actual
            # retrieval/full article text or behavior-time applicability.
            self.assertEqual(contract['coverage']['with_linked_official_text'],0)
            for request in lawreg.values():
                self.assertIsNone(request['original_text_ref'])
                self.assertEqual(request['text_status'],'OFFICIAL_ORIGINAL_TEXT_UNKNOWN_OR_NOT_FETCHED')
            # Same document name (synthetic responsibility record) occurs in
            # independent source objects, not a document-name join.
            docs=[(x['doc_id'],x['source_root'],x['source_title']) for x in sources.values() if x['doc_id'].startswith('SYN-OBS')]
            self.assertGreater(len(docs),1);self.assertEqual(len({d[1] for d in docs}),len(docs))
            self.assertEqual(len({d[2] for d in docs}),1)
            role_positions=[x for x in registry.values() if x['doc_id']=='SYN-ROLE-ORIGINAL']
            self.assertTrue({'claims','quoted','defense','evidence','facts','reasoning','result','attachment'}<=
                            {x['section'] for x in role_positions})
            self.assertTrue(any(x['doc_id']=='SYN-CHILD' and x['source_root']==sources['SYN-CHILD']['source_root'] for x in registry.values()))
            self.assertTrue(any(x['source_root']!=y['source_root'] and x['doc_id']!=y['doc_id']
                                for x in registry.values() for y in registry.values()))
        self.assertNotEqual(self.basis['source_epoch_sha256'],self.basis2['source_epoch_sha256'])

    def test_public_terminal_rejects_receipt_source_law_dependency_selection_tamper(self):
        import downstream_provider_trace as pt
        live.validate_claimant_terminal_delivery(self.case,self.r,self.t)
        m=next(m for m in self.d['models'] if m['definition'].get('downstream_route_bindings'))
        row=next(x for x in self.basis['branch_basis'] if x['evidence_basis']['branch_related_document_ids'] and x['legal_basis']['provider_law_candidate_refs'])
        law=row['legal_basis']['provider_law_candidate_refs'][0]
        mutations=[
            (self.receipt['calls'][0],'function_source_sha256','forged'),
            (row['evidence_basis'],'branch_related_document_ids',[]),
            (law,'source_record_sha256','forged'),
            (m['states'][0]['downstream_review_receipt'],'downstream_review_output_sha256','forged'),
            (self.route_index,'rows',self.route_index['rows'][1:]),
            (row['user_decision'],'selected_branch_id',row['branch_id']),
        ]
        for obj,key,bad in mutations:
            old=obj[key];obj[key]=bad
            digest0=self.receipt['receipt_sha256'];result_trace=self.r['downstream_provider_trace']
            mirror_digest=result_trace['receipt_sha256'];mirror_old=result_trace['calls'][0]['function_source_sha256']
            if obj is self.receipt['calls'][0]:
                # Re-sign BOTH copies of the corrupted record: source code
                # identity, rather than comparison to the other copy or a
                # self-consistent envelope checksum alone, must reject it.
                result_trace['calls'][0][key]=bad
                for tr in (self.receipt,result_trace):
                    tr['receipt_sha256']=pt._digest({k:v for k,v in tr.items() if k!='receipt_sha256'})
            try:
                with self.assertRaises(AssertionError):
                    live.validate_claimant_terminal_delivery(self.case,self.r,self.t)
            finally:
                obj[key]=old;self.receipt['receipt_sha256']=digest0
                result_trace['calls'][0]['function_source_sha256']=mirror_old
                result_trace['receipt_sha256']=mirror_digest

class OfficialSourceAccess(unittest.TestCase):
    def test_exact_official_domain_not_suffix_or_unverified_origin(self):
        import authority_universe as authority
        from hashlib import sha256
        url='https://ipc.court.gov.cn/zh-cn/news/view-6231.html'
        self.assertEqual(authority._official_url(url).hostname,'ipc.court.gov.cn')
        calls=[]
        # Deliberately synthetic parser control; never assert actual law text
        # or use it as legal evidence. No network request is performed.
        raw='<html><body><p>第五十二条 合成解析验证文字。</p><p>第六十九条 合成另一条。</p></body></html>'.encode()
        def fake_transport(u,method,body,headers):
            calls.append(u);return raw
        row=authority.resolve_specific_official_article(title='合成解析测试（不是实际法律）',
            article='第五十二条',occurrence_date='2026-12-25',official_html_url=url,transport=fake_transport)
        self.assertEqual(calls,[url])
        self.assertEqual(row['original_sha256'],sha256(raw).hexdigest())
        self.assertEqual(row['article_sha256'],sha256(row['article_text'].encode()).hexdigest())
        self.assertEqual(row['citation_status'],'OFFICIAL_ARTICLE_TEXT_FETCHED_VERSION_CHECK_PENDING')
        self.assertEqual(row['occurrence_date'],'2026-12-25')
        for bad in ('https://ipc.court.gov.cn.example.test/','https://unlisted.court.gov.cn/',
                    'https://example.test/','http://ipc.court.gov.cn/',
                    'https://ipc.court.gov.cn:443/','https://ipc.court.gov.cn:8443/',
                    'https://name:!@ipc.court.gov.cn/'):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    authority.resolve_specific_official_article(title='合成',article='第五十二条',
                        occurrence_date='2026-12-25',official_html_url=bad,transport=fake_transport)
        self.assertEqual(calls,[url])

if __name__=='__main__':unittest.main()
