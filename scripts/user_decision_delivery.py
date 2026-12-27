"""Global, source-conserved user-only decision delivery; no independent facts or merits arbiter."""
from collections import defaultdict
from copy import deepcopy
import hashlib
import json

DOMAINS=('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL')
POLICY={'decision_owner':'USER','selected_branch_id':None,'user_judgment':None,
        'all_branches_conditional_not_findings':True,'no_model_selection_ranking_or_probability':True,
        'objective_fact_law_and_authority_gates_preserved':True,'user_choice_does_not_change_evidence_or_legal_elements':True,
        'no_filing_or_external_action_authorized_by_selection':True,
        'source_order_is_display_or_dependency_not_route_preference':True}
# Known decision-producing providers, including all unactivated registry routes.
# Other strategy collections with decision-bearing records are discovered below.
STRATEGY_FIELDS=(
 'rights_to_preserve','action_owner_target_document_deadline_status','role_duty_claimant_rights_first',
 'law_firm_organization_rights_first','role_behavior_revision_claimant_attacks','interregional_procedural_rights_first',
 'interregional_procedural_action_items','procedural_offense_defense','statutory_power_procedural_leverage',
 'power_authority_audit','independent_procedural_remedies','procedural_attack_from_official_conduct',
 'posthoc_documents_as_claimant_evidence','institutional_misconduct_inquiry','actor_procedure_choice_matrix',
 'cross_case_choice_matrix','cross_case_actor_continuity','professional_intent_priority_audit',
 'judicial_personnel_criminal_statute_inquiry','court_organization_and_authority_first','actor_continuity_offense_defense',
 'preissue_litigation_attack','rights_generated_claimant_actions','rights_generated_claimant_requests',
 'human_initiated_action_demands','evidence_burden_proof_actions','cross_procedure_transfer_actions','all_procedural_evidence_ports',
 'norm_to_claimant_actions','reverse_liability_to_proof_tasks','person_duty_to_specific_responsibility_requests',
 'procedural_initiation_as_litigation_attack','connected_human_choice_attack_plans','within_original_action_capacity_attacks',
 'continuous_behavior_responsibility_channel_tasks','continuous_behavior_cooperation_and_procedure_review',
 'procedural_instance_and_related_case_inheritance','claimant_offense_procedural_effects','unmapped_cross_case_procedure_sources',
 'same_transaction_procedural_rights_first','legal_authority_actionable_programs','law_source_tree_actionable_requests',
 'official_source_legal_research_requests','additional_claimant_programs','person_statute_practice_sentence_continuation',
 'same_person_concurrence_interval_review')
DECISION_FIELDS={'request_id','program_code','candidate_route','right_id','hypothesis_id','task_id','research_id','provider_review_id',
 'outlet_id','operator_id','edge_id','inquiry_id','request','claimant_request','claimant_action','procedural_action','procedure_action',
 'candidate_receiving_procedures','review_channel','conditional_paths','candidate_remedies'}
# These are internal trace inventories, not further elections; corresponding original
# branch sources are enumerated explicitly. Never treat their scores as priorities for the user.
TRACE_ONLY={'self_generated_candidate_priority','legal_authority_route_coverage','statutory_element_offense_proof_matrix',
 'offense_hypotheses_from_suspicion','role_sanction_feedback','all_received_source_reverse_inventory','role_behavior_revision_claimant_attacks',
 'continuous_behavior_events_and_exact_role_links','real_world_fact_context_network','origin_master_action_ledger',
 'all_participant_actor_root','rights_origin_first','person_to_procedure_neural_integrity','responsibility_neural_traction',
 'signed_origin_derivation','second_layer_derivation','law_source_tree_network','official_article_resolution',
 'official_source_provider_network','pdf_structural_derivation','docket_navigation','dossier_archive_navigation',
 'dossier_responsibility_navigation','procedural_genesis_and_fee_conduction','official_practice_signal_atlas','anomaly_parasitic_conduction',
 'user_decision_delivery_ref','legal_authority_research_fallback','criminal_charge_sentencing_weight'}

def structural_review_choices():
    return [
       {'route':'RESPONDENT_STATUTORY_BURDEN_AND_NO_PROOF_EFFECT',
        'condition':'具体审判或赔偿程序适用对应举证分配规则',
        'action':'可向有权审查机关提出被诉职权行为、权限及合法性证明责任问题；不以副卷取得为前置',
        'possible_effect':'依法核查举证分配及相应不利后果；不能自动转移全部损害、数额或因果的证明责任'},
       {'route':'IDENTIFIED_LAWFUL_PROCEDURAL_OR_ORGANIZATIONAL_NODE',
        'condition':'有原始事实支持的行为矛盾、程序职权问题、相互冲突的正式说明或组织管理职责',
        'action':'可就可由已掌握证据直接检验的具体矛盾，申请有权机关依法审查、回应或监督',
        'possible_effect':'审查职责、权限与程序保障；具体纠正及责任须依法独立核定'},
       {'route':'LAWFUL_PUBLIC_ACCOUNTABILITY_OPTION',
        'condition':'涉及公共利益且内容可依法公开，并已核实事实、保密义务及个人信息边界',
        'action':'可依法说明可核实的程序争点及公开证据；不传播未证实犯罪指控、隐私或秘密，不施压妨碍审判',
        'possible_effect':'可能促进依法关注，不代替诉讼救济或法定责任认定'}]

def _digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,default=str,separators=(',',':')).encode()).hexdigest()

def _list(x):
    return x if isinstance(x,list) else []

def _get(x,path):
    for key in path:
        if isinstance(x,dict):x=x.get(key)
        elif isinstance(x,list) and type(key) is int and 0<=key<len(x):x=x[key]
        else:return None
    return x

def _rows(result,terminal):
    """Yield every registered and discovered option source, not only activated records."""
    families=[
      ('EXACT_THREE_DOMAIN_PATH',('responsibility_ledger',)),
      ('LAW_ROUTE_ALL_COVERAGE',('legal_authority_universe','per_event_route_coverage')),
      ('LAW_ROUTE_ACTIVE_CANDIDATE',('legal_authority_universe','per_event_candidates')),
      ('ALL_CRIMINAL_OFFENSE_ELEMENTS',('legal_authority_universe','per_event_offense_hypotheses')),
      ('SIX_CONDITIONAL_PROGRAMS',('zero_origin_legal_and_six_route_conduction','six_route_programs')),
      ('ZERO_SOURCE_CLAIM_OPPORTUNITIES',('zero_origin_legal_and_six_route_conduction','new_claims_for_claimant')),
      ('DYNAMIC_NORM_REQUEST',('dynamic_source_norm_right_derivation','dynamic_norm_claims')),
      ('DYNAMIC_RIGHT_OPPORTUNITY',('dynamic_source_norm_right_derivation','preexisting_right_opportunities')),
      ('FACT_CONDITIONED_REMEDY',('fact_conditioned_right_relief','matched_requests')),
      ('PROCEDURAL_GENESIS_AND_FEES',('procedural_genesis_and_fee_conduction','nodes')),
      ('ANOMALY_TRACE_HYPOTHESIS',('anomaly_parasitic_conduction','traces')),
      ('ANOMALY_CLUSTER_HYPOTHESIS',('anomaly_parasitic_conduction','review_clusters')),
      ('PUBLIC_PRACTICE_SIGNAL_OPTION_NOT_CASE_PROOF',('official_practice_signals','related_public_signals')),
      ('ACTOR_INTENT_INQUIRY',('strategy_six_questions','objective_knowledge_and_intent_conduction','records'))]
    strategy=result.get('strategy_six_questions') or {}
    fields=set(STRATEGY_FIELDS)
    for k,v in strategy.items():
        if k in TRACE_ONLY and k not in fields:continue
        if isinstance(v,list) and any(isinstance(r,dict) and DECISION_FIELDS.intersection(r) for r in v):
            fields.add(k)
    families.extend(('PROVIDER_'+k.upper(),('strategy_six_questions',k)) for k in sorted(fields))
    for family,path in families:
        source=_get(result,path)
        if isinstance(source,list):
            for i,row in enumerate(source):yield family,'result',path+(i,),row,{}
        elif isinstance(source,dict):
            # A provider can return an independent single option or a conditional collection.
            yield family,'result',path,source,{}
    # Some conditional providers return an envelope with many distinct nodes.
    # Expand the real nested options, not merely their aggregate envelope.
    nested=(
      ('COURT_ORGANIZATION_AND_AUTHORITY_NODE',('court_organization_and_authority_first','nodes')),
      ('COURT_PERSON_POWER_CANDIDATE',('court_organization_and_authority_first','actor_power_catalog')),
      ('ORIGINAL_AND_REVIEW_CASE_FOUNDATION',('case_family_and_foundation_first','case_matrix')),
      ('ORIGINAL_PROCEEDING_LINK_REVIEW',('case_family_and_foundation_first','proceeding_links')),
      ('PARTY_REPORTED_PROCEEDING_LINK_REVIEW',('case_family_and_foundation_first','party_reported_scope_relations_pending')),
      ('ORIGINAL_CASE_EVIDENCE_GAP',('case_family_and_foundation_first','origin_primary_record_gaps')),
      ('PARTY_PROCEDURAL_REVIEW_OPTION',('preissue_litigation_attack','claimant_first_attacks')),
      ('ROLE_SANCTION_CONDITION',('role_sanction_feedback','actions')),
      ('DYNAMIC_ACTOR_CASE_OPTION',('dynamic_actor_case_discovery','candidates')),
      ('ACTOR_CROSS_CASE_DUTY_OPTION',('attorney_multi_case_duty_and_prohibition_review','review_candidates')),
      ('OFFICIAL_ARTICLE_RESEARCH_OPTION',('official_article_resolution','requests')))
    network=_get(result,('strategy_six_questions','real_world_fact_context_network')) or {}
    nested+=tuple(('FACT_CONTEXT_'+k.upper(),('real_world_fact_context_network',k)) for k in sorted(network) if k.endswith('_inquiries'))
    for family,relative in nested:
        p=('strategy_six_questions',)+relative
        for i,row in enumerate(_list(_get(result,p))):yield family,'result',p+(i,),row,{}
    for i,issue in enumerate(_list(_get(result,('strategy_six_questions','actor_procedure_choice_matrix')))):
        for side,records in sorted((issue.get('competing_side_choices') or {}).items()):
            for j,row in enumerate(_list(records)):
                yield 'HISTORICAL_ACTOR_CHOICE_RECORD','result',('strategy_six_questions','actor_procedure_choice_matrix',i,'competing_side_choices',side,j),row,{'historical_side':side,'issue_id':issue.get('issue_id'),'not_a_new_user_choice':True}
    # Do not hide verified legal bars; they are objective limitations, not model choices.
    excluded=_get(result,('strategy_six_questions','unnecessary_routes','excluded'))
    for i,row in enumerate(_list(excluded)):yield 'LEGAL_LIMITATION_OR_EXCLUSION','result',('strategy_six_questions','unnecessary_routes','excluded',i),row,{}
    for i,row in enumerate(_list(_get(result,('strategy_six_questions','opposition_and_rebuttal','counterarguments')))):
        yield 'OPPOSING_ARGUMENT','result',('strategy_six_questions','opposition_and_rebuttal','counterarguments',i),row,{}
    for i,record in enumerate(_list(_get(result,('strategy_six_questions','objective_knowledge_and_intent_conduction','records')))):
        for domain,hs in sorted((record.get('hypotheses_by_domain') or {}).items()):
            for j,h in enumerate(_list(hs)):
                yield 'ACTOR_DOMAIN_PURPOSE_HYPOTHESIS','result',('strategy_six_questions','objective_knowledge_and_intent_conduction','records',i,'hypotheses_by_domain',domain,j),h,{'action_id':record.get('action_id'),'actor_id':record.get('actor_id'),'domain':domain}
    for i,d in enumerate(_list(_get(result,('docket_procedure_intake','dockets')))):
        for j,edge in enumerate(_list(_get(d,('procedure_map','edges')))):
            yield 'DOCKET_CONDITIONAL_PROCEDURAL_EDGE','result',('docket_procedure_intake','dockets',i,'procedure_map','edges',j),edge,{'case_id':_get(d,('parsed','normalized_docket'))}
    for i,c in enumerate(_list(_get(result,('dossier_responsibility_review','by_case')))):
        for kind in ('actor_purpose_hypotheses','unattributed_purpose_hypotheses'):
            for j,h in enumerate(_list(c.get(kind))):
                for k,b in enumerate(_list(_get(h,('purpose_branch_map','branches')))):
                    yield 'DOSSIER_PURPOSE_BRANCH','result',('dossier_responsibility_review','by_case',i,kind,j,'purpose_branch_map','branches',k),b,{
                        'case_id':c.get('case_id'),'actor_id':h.get('actor_id'),'action_id':_get(h,('selection_action','action_id')),
                        'volume_id':h.get('volume_id'),'batch_id':h.get('batch_id'),'item_code':h.get('item_code'),'document_id':h.get('document_id')}
    for k in ('law_burden_and_authority_leverage','structural_pressure_candidates'):
        for i,row in enumerate(_list(_get(terminal,('tier3_claimant_relief_and_structural_procedure',k)))):
            yield 'PROCEDURAL_'+k.upper(),'terminal',('tier3_claimant_relief_and_structural_procedure',k,i),row,{}
    # Remaining element-matrix rows need their own inquiry branch if no original
    # coverage parent can be found; an absent parent is never a dismissal.
    coverage={(r.get('action_id'),r.get('candidate_route')) for r in _list(_get(result,('legal_authority_universe','per_event_route_coverage')))}
    for i,row in enumerate(_list(_get(result,('legal_authority_universe','per_event_element_proof_matrix')))):
        if (row.get('source_action_id'),row.get('candidate_law_route')) not in coverage:
            yield 'UNMATCHED_LEGAL_ELEMENT_INQUIRY','result',('legal_authority_universe','per_event_element_proof_matrix',i),row,{}

CONDITIONS=('condition','conditions','predicate','activation_predicate','applicable_only_if','eligibility','trigger','trigger_status','state','status',
 'source_status','claim_status','authority_application','procedural_validity','legal_basis_state','norm_proof_status','valid_version_requirement','version_requirement',
 'legal_elements_to_prove','statutory_element_question','statutory_clock','evidence_required','document_requirements','necessary_original_evidence',
 'deadline_check','deadline_rule','deadline','legal_boundary','identity_gate','actor_identity_gate','temporal_order_status','authority_and_legal_basis_verified',
 'cannot_initiate_without_identity_and_competence','cannot_infer_new_procedure_or_crime_from_act_alone','review_state','reason','actual_execution','actual_status',
 'premises_and_unknowns_to_verify','objective_counterfacts_or_boundaries','flags','legal_requirement_not_waived','required',
 'independent_investigation_items','false_litigation_requires_fabricated_civil_facts','professional_knowledge_does_not_auto_prove_intent','provenance_status',
 'timing','liability_attribution','actual_filing_status','legal_outcome_status','required_originals_per_case')
SUPPORT=('evidence_refs','original_evidence_refs','source_evidence_refs','source_independent_evidence_refs','source_refs','source_root','original_source_root',
 'evidence_proof_route_ids','source_anchored_signal_tags','recorded_supporting_cues','affirmative_evidence_tests','recorded_indicators','matched_fact_facets',
 'neighbor_fact_facets_review_only','source_anchor','source_anchors','supporting_or_relevant_observations',
 'verbatim_law_anchors','evidence_advantage','proof_route_ids','source_proof_status','evidence_route_id','source_record_digest','original_behavior',
 'direct_recorded_facets','prior_notice_action_ids','recorded_prior_notice_or_instruction_ids','connecting_record','source_verification',
 'original_human_context','source_specific_conduct_to_investigate','original_right_or_power_ids','origin_by_action','chronology',
 'recorded_feature_passages','evidence_refs_by_action','original_record_digests','source_root_ids','original_record_ids','case_event_refs','evidence_to_preserve','cumulative_anomalies','actual_behavior')
COUNTER=('contrary_evidence_status','contrary_evidence_and_alternative_explanations','counterevidence_or_conflicting_observations',
 'opponent_argument_and_rebuttal','opponent_arguments_and_rebuttal','opposing_explanations_test_after_positive_proposition','adverse_explanations_to_test',
 'opposing_explanations','counterarguments','alternative_explanations','falsification_test','unverified_causation_knowledge_coordination_and_intent',
 'unverified_actor_roles','unproved_element_facts','unverified_facts_required_by_element','unmapped_original_behavior_leads','unassigned_source_document_leads',
 'missing_competing_side_sources','unknown_or_pending','objective_counterfacts_or_boundaries','unlisted_official_authority_search','must_test_adverse_alternatives')
EFFECTS=('legal_effect','candidate_legal_effect','legal_effect_to_seek','claimant_goal_effect','favorable_effect_if_confirmed','possible_effect','effect',
 'favorable_effect','claimant_favorable_effect','procedural_effect','possible_rights_effects_if_premises_hold','possible_responsibility_if_separate_elements_proved',
 'specific_potential_liability_outlets_by_domain','possible_legal_effect','possible_outcome','actual_effect','burden_holder','duty','leverage',
 'fee_payment_or_refund','candidate_receiving_procedures','rights_or_power_ids','right_or_power_kind','review_state','practical_route_for_claimant','right_or_legal_effect','possible_effects')
LAWS=('law_article_zh','law_article','law_source_url','law_version','law_article','legal_source_url','statutory_version_state','source_version_status',
 'legal_basis','legal_basis_to_verify','legal_basis_state','legal_source','statutory_basis_candidate','article_candidates','official_source','official_norm_candidates',
 'original_legal_source_candidate','valid_version_requirement','version_requirement','authority_refs','official_entry_url','source','source_version_state',
 'behavior_time_authority_candidates','material_norm','rule_id','authority_and_norm_version_must_be_verified','legal_source_version','authority_application',
 'matched_normative_authorities','norm_source_urls','legal_route','candidate_law_route','candidate_legal_route','source_class','research_family','source_url','existing_law_article_candidates',
 'possible_criminal_statutes_to_verify','possible_supervision_source','official_source_candidates','applicable_law_to_verify','organization_law_sources','related_authority_families','source_and_official_law')
CHOICES=('route','candidate_route','possible_offense','program_code','name','review_name','review_channel','right_or_power_kind','request',
 'claimant_request','claimant_action','procedural_action','procedure_action','task','target','competent_recipient_candidate','competent_body_candidate',
 'competent_target_candidate','procedure','instrument','document','document_to_prepare','deadline','recipient','from','to','title',
 'conditional_purpose_or_mechanism','historical_choice_paths_not_recommendations','possible_user_procedural_paths_not_executed',
 'suspected_proposition_to_test','claimant_positive_proposition','claimant_positive_theory','opposition_and_rebuttal','statement','question','relation_type','practical_route_for_claimant',
 'competing_side_choices','litigation_action','filing_instrument','review_subject','claimant_proposition','next_action','claimant_positive_request')
IDS=('path_id','request_id','hypothesis_id','inquiry_id','task_id','node_id','edge_id','operator_id','provider_review_id','research_id','outlet_id','right_id',
 'program_code','candidate_route','branch_id','existing_path_id','record_id','rule_id','trace_id','review_id','signal_id','finding_id','category')
NON_DECISION_FIELDS={'candidate_score','priority_score','review_score','review_weight_max_not_sum','priority','source_signal_priority',
                     'recommendation','recommended_branch_id','recommended_route','best_route','model_selected_branch','model_judgment'}
def _neutral_projection(value):
    # Drop internal attention rankings from the user decision view; raw source
    # record and hash still retain those technical calculation records.
    if isinstance(value,dict):return {k:_neutral_projection(v) for k,v in value.items() if k not in NON_DECISION_FIELDS}
    if isinstance(value,list):return [_neutral_projection(v) for v in value]
    return deepcopy(value)
def _pick(row,fields):return {k:_neutral_projection(row[k]) for k in fields if k in row and row[k] is not None}
def _ref(passages):
    """Exact source-linked original passages; unlinked leads stay visibly separate."""
    if not isinstance(passages,list):return []
    return [deepcopy(x) for x in passages if isinstance(x,dict) and x.get('linked_to_original_action_reference') is True]
def _unlinked_ids(passages):
    return sorted({str(x.get('document_id') or x.get('doc_id') or 'SOURCE_ID_PENDING') for x in passages if isinstance(x,dict) and x.get('linked_to_original_action_reference') is not True})
def _matrix_row(e):
    raw=e.get('verbatim_original_passages') or []
    return {'source_inquiry_id':e.get('inquiry_id'),'condition':e.get('registered_element_to_investigate'),
      'law':_pick(e,LAWS),'original_action_linked_passages':_ref(raw),'other_original_document_lead_ids':_unlinked_ids(raw),
      'unverified_facts':e.get('unverified_facts_required_by_element'),'counterevidence_status':e.get('contrary_evidence_status'),
      'source_status':e.get('status'),'unassigned_source_leads':e.get('unassigned_source_document_leads')}
def _offense_elements(r):
    out=[]
    for e in _list(r.get('elements_and_case_evidence')):
        raw=e.get('recorded_evidence_passages') or []
        out.append({'condition':e['element'],'original_action_linked_passages':_ref(raw),'other_original_document_lead_ids':_unlinked_ids(raw),
          'unproved_element_facts':e.get('unproved_element_facts'),'contrary_evidence_and_alternative_explanations':e.get('contrary_evidence_and_alternative_explanations'),
          'unmapped_original_behavior_leads':e.get('unmapped_original_behavior_leads')})
    return out

def _documentary_capsule(sources, value):
    """Recover a documentary span only by replaying its original field."""
    from machine_context_corpus import capsule
    source = sources.get(value.get('doc_id'))
    if not source or source.get('blocking_issues'):
        return None
    field = next((f for f in source['machine_fields'] if f['field_id'] == value.get('field_id')), None)
    if not field:
        return None
    try:
        current = capsule(source, field, value.get('start'), value.get('end'))
    except ValueError:
        return None
    aliases = {'exact': 'exact_hit', 'section_role': 'section', 'page_numbers': 'original_page_numbers'}
    required = ('doc_id','source_root','field_id','field_sha256','start','end','sha256','context_sha256',*aliases)
    if any(k not in value for k in required):
        return None
    if any(_digest(v) != _digest(current[aliases.get(k,k)]) for k,v in value.items()
           if k in aliases or k in current):
        return None
    if 'source_context' in value and _digest(value['source_context']) != _digest(current):
        return None
    return current


def _machine_refs(corpus,origin_acts,row,conditions,support,counter):
    """Reference exact located spans, or disclose document-only references without invented coordinates."""
    sources={d['doc_id']:d for d in corpus.get('sources',[])}
    refs=set();out={};visited=set();unresolved=[]
    def walk(value):
        if isinstance(value,(dict,list)):
            ident=id(value)
            if ident in visited:return
            visited.add(ident)
        if isinstance(value,list):
            for x in value:walk(x)
        elif isinstance(value,dict):
            if ('source_context' in value and value.get('record_not_fact') is True
                    or 'section_role' in value and 'field_id' in value and 'exact' in value):
                # Do not descend into a rejected wrapper and accidentally
                # register a valid nested hit under a stale outer reference.
                if isinstance(value.get('doc_id'),str):refs.add(value['doc_id'])
                verified = _documentary_capsule(sources, value)
                if verified is None:
                    unresolved.append(_digest(value))
                    return
                value = verified
            if value.get('context_sha256') and value.get('field_id') and value.get('doc_id') in sources:
                key=value['context_sha256'];out[key]={k:value.get(k) for k in ('context_sha256','doc_id','source_root','source_field','field_id',
                   'start','end','utf8_byte_start','utf8_byte_end','exact_hit','original_page_numbers','section','speaker_role','evidence_function','full_context_ref')}
                refs.add(value['doc_id']);return
            for k,v in value.items():
                if k in ('doc_id','document_id','source_ref','source_root','source_doc_id') and isinstance(v,str):refs.add(v)
                elif k in ('evidence_refs','source_evidence_refs','original_evidence_refs','document_ids','source_refs') and isinstance(v,list):refs.update(x for x in v if isinstance(x,str))
                if isinstance(v,(dict,list)):walk(v)
    walk(origin_acts);walk(row);walk(conditions);walk(support);walk(counter)
    source_rows=[]
    for d in sources.values():
        if d['doc_id'] not in refs and d['source_root'] not in refs:continue
        source_rows.append({'doc_id':d['doc_id'],'source_root':d['source_root'],'intake_path':d['intake_path'],
          'reported_version':d['reported_version'],'page_scope':d['page_scope'],
          'field_ids':[f['field_id'] for f in d['machine_fields']],
          'exact_locator_state':'EXACT_HIT_LOCATORS_AVAILABLE' if any(x['doc_id']==d['doc_id'] for x in out.values()) else 'DOCUMENT_LEVEL_ONLY_NO_EXACT_POSITION_ASSERTED'})
    return {'corpus_sha256':corpus.get('corpus_sha256'),'exact_context_hits':[out[k] for k in sorted(out)],
      **({'unresolved_documentary_span_sha256':sorted(set(unresolved))} if unresolved else {}),
      'whole_source_refs':source_rows,'unresolved_source_refs':sorted(refs-{s['doc_id'] for s in sources.values()}-{s['source_root'] for s in sources.values()}),
      'source_position_state':'SOURCE_REFERENCES_ONLY_NOT_FACT_OR_ACTOR_PROOF' if source_rows else 'NO_LINKED_ORIGINAL_LOCATION_YET',
      'full_context_lookup':'claimant_terminal_delivery.machine_context_intake.sources[].machine_fields[].structure',
      'absence_of_exact_location_not_converted_into_proof_or_branch_selection':True}

def build(case,result,terminal):
    acts={a['action_id']:a for a in result['origin_master_action_ledger']['actions']}
    responsibility={r['path_id']:r for r in result['responsibility_ledger']}
    matrix=defaultdict(list)
    for e in _list(_get(result,('legal_authority_universe','per_event_element_proof_matrix'))):
        matrix[(e.get('source_action_id'),e.get('candidate_law_route'))].append(e)
    corpus=terminal.get('machine_context_intake') or result.get('machine_context_intake') or {}
    branches=[];counts=defaultdict(int);covered_inquiries=set()
    for family,origin,path,raw,ctx in _rows(result,terminal):
        row=raw if isinstance(raw,dict) else {'statement':raw}
        loc={'origin':origin,'path':list(path),'source_record_sha256':_digest(raw)}
        aid_candidates=[ctx.get('action_id')]+[row.get(k) for k in ('action_id','source_action_id','event_id','origin_fact_context_action_id','from_action_id','to_action_id','earlier_action_id','later_action_id','origin_action_id','subsequent_action_id')]
        for key in ('root_action_ids','original_action_ids','event_ids','related_action_ids'):
            aid_candidates.extend(x for x in _list(row.get(key)) if isinstance(x,str))
        path_id=row.get('path_id') or row.get('existing_path_id')
        if isinstance(path_id,str) and path_id in responsibility:aid_candidates.append(responsibility[path_id].get('event_id'))
        aids=list(dict.fromkeys(a for a in aid_candidates if isinstance(a,str) and a in acts))
        origin_acts=[{k:deepcopy(acts[a].get(k)) for k in ('action_id','case_id','actor_ids','occurred_at','original_human_context','source_root','evidence_refs','source_record_digest')} for a in aids]
        # Exact path-ID information remains per original action; no project or actor-level borrowing.
        by_action={a:deepcopy(acts[a]['responsibility_exact_path_ids_by_domain']) for a in aids}
        direct_paths=_pick(row,('path_id','existing_path_id','primary_event_liability_path_ids','own_event_parent_route_ids',
            'exact_open_paths_by_domain','exact_event_liability_path_ids_by_domain','event_liability_paths_by_domain',
            'same_action_liability_paths_by_domain','candidate_liability_path_ids_by_domain','exact_path_ids_by_domain','responsibility_exact_path_ids_by_domain'))
        conditions=_pick(row,CONDITIONS);support=_pick(row,SUPPORT);counter=_pick(row,COUNTER)
        if family=='HISTORICAL_ACTOR_CHOICE_RECORD':support['recorded_historical_choice']=row.get('selected_choice')
        laws=_pick(row,LAWS);effects=_pick(row,EFFECTS);choices=_pick(row,CHOICES)
        if isinstance(row.get('legal_right_candidate'),dict):
            rr=row['legal_right_candidate'];conditions['legal_right_candidate']=_pick(rr,CONDITIONS)
            effects['legal_right_candidate']=_pick(rr,EFFECTS);support['legal_right_candidate']=_pick(rr,SUPPORT)
            laws['legal_right_candidate']=_pick(rr,LAWS);choices['legal_right_candidate']=_pick(rr,CHOICES)
        if isinstance(row.get('strategy_action'),dict):
            choices['strategy_action']=_pick(row['strategy_action'],CHOICES)
            conditions['strategy_action']=_pick(row['strategy_action'],CONDITIONS)
        if isinstance(row.get('procedure'),dict):
            choices['procedure']=_pick(row['procedure'],CHOICES);effects['procedure']=_pick(row['procedure'],EFFECTS)
            conditions['procedure']=_pick(row['procedure'],CONDITIONS)
        if row.get('suspicion_basis'):support['suspicion_basis']=_neutral_projection(row['suspicion_basis'])
        if family=='PARTY_REPORTED_PROCEEDING_LINK_REVIEW':
            conditions['party_report_only_not_procedural_succession']=True
            support['comparison_source']=_pick(row,('source_anchor','source_voice','from_case_id','to_case_id','source_status'))
            counter['obtain_original_decision_and_independent_receipt']=True
        if family=='PUBLIC_PRACTICE_SIGNAL_OPTION_NOT_CASE_PROOF':
            conditions['public_signal_not_case_fact_or_applicable_statute']=True
        if family in ('ANOMALY_TRACE_HYPOTHESIS','ANOMALY_CLUSTER_HYPOTHESIS'):
            conditions['anomaly_no_offense_or_shared_intent_finding']=True
        if row.get('elements_and_case_evidence'):
            conditions['offense_element_reviews']=_offense_elements(row)
        if family=='LAW_ROUTE_ALL_COVERAGE':
            ms=matrix[(row.get('action_id'),row.get('candidate_route'))]
            conditions['all_registered_element_inquiries']=[_matrix_row(e) for e in ms]
            covered_inquiries.update(e['inquiry_id'] for e in ms if e.get('inquiry_id'))
        elif family=='UNMATCHED_LEGAL_ELEMENT_INQUIRY':
            conditions['unmatched_element_inquiry']=_matrix_row(row)
            if row.get('inquiry_id'):covered_inquiries.add(row['inquiry_id'])
        if family=='DOCKET_CONDITIONAL_PROCEDURAL_EDGE':
            laws['authority_source_registry_records']={i:deepcopy(_get(result,('docket_procedure_intake','source_registry',i))) for i in _list(row.get('authority_refs'))}
            effects['conditional_transition']={'from':row.get('from'),'to':row.get('to'),'actual_occurrence_not_proved_by_case_number':True}
        # Display sources even if their branch is dormant or blocked by a statutory precondition.
        branch={'branch_id':family+':'+json.dumps(path,ensure_ascii=False,separators=(',',':')),'family':family,
           'source_reference':loc,'source_record_identifiers':_pick(row,IDS),'source_context':ctx,
           'domain':row.get('domain') or row.get('candidate_legal_domain') or row.get('primary_domain') or row.get('parent_liability_domain') or ctx.get('domain'),
           'original_actions':origin_acts,'original_paths_by_exact_action':by_action,'source_specific_path_references':direct_paths,
           'possible_path_or_choice':choices,'conditions_and_statutory_gates':conditions,
           'recorded_support_or_source_leads':support,'recorded_counterevidence_or_unverified_conditions':counter,
           'authority_and_behavior_time_version':laws,'possible_effects_if_conditions_satisfied':effects,
           'explicit_open_fields':[name for name,data in [('具体条件/权限/期限',conditions),('原始行为与支持材料',support or origin_acts),
             ('相反证据及例外',counter),('适用法源/行为时版本',laws),('具体可能效果',effects)] if not data],
           'machine_context_evidence_refs':_machine_refs(corpus,origin_acts,row,conditions,support,counter),
           'user_decision':deepcopy(POLICY)}
        branches.append(branch);counts[family]+=1
    branches.sort(key=lambda b:b['branch_id'])
    if len({b['branch_id'] for b in branches})!=len(branches):raise AssertionError('GLOBAL_DECISION_DUPLICATE_SOURCE_BRANCH')
    all_inquiries={e['inquiry_id'] for e in _list(_get(result,('legal_authority_universe','per_event_element_proof_matrix'))) if e.get('inquiry_id')}
    if covered_inquiries!=all_inquiries:raise AssertionError('GLOBAL_DECISION_ELEMENT_COVERAGE_LOST')
    prefs=case.get('preferred_routes') or []
    return {'contract_id':'JWZ_GLOBAL_USER_DECISIONS_V1','policy':deepcopy(POLICY),
            'section_order_is_not_route_selection':True,'user_stated_preferences_as_input_only':deepcopy(prefs),
            'families_and_counts':dict(sorted(counts.items())),'branches':branches,
            'registered_element_inquiry_ids':sorted(all_inquiries),
            'complete_source_coverage_verified':True,'legal_and_factual_limits_not_removed':True,
            'no_new_fact_ledger_or_responsibility_root':True}

def validate(case,result,terminal):
    """Independently reconstruct the entire branch surface and reject any selected,
    altered, missing or substituted branch, even if the underlying route IDs survive."""
    tier=terminal['tier3_claimant_relief_and_structural_procedure']
    if tier.get('structural_pressure_candidates')!=structural_review_choices():
        raise AssertionError('GLOBAL_DECISION_STRUCTURAL_CHOICES_RANKED_OR_LOST')
    if result.get('pdf_structural_public_gate',{}).get('final_strategic_conclusion_authorized') is not False:
        raise AssertionError('GLOBAL_DECISION_MODEL_AUTHORIZED_CONCLUSION')
    actual=terminal.get('user_decision_delivery')
    if not isinstance(actual,dict) or actual.get('policy')!=POLICY:
        raise AssertionError('GLOBAL_DECISION_CONTRACT_MISSING_OR_USER_CHOICE_OVERRIDDEN')
    expected=build(case,result,terminal)
    if actual!=expected:
        raise AssertionError('GLOBAL_DECISION_BRANCH_DROPPED_CHANGED_OR_MODEL_SELECTED')
    for field in ('docket_navigation','dossier_archive_navigation','procedural_genesis_and_fee_conduction','official_practice_signal_atlas','anomaly_parasitic_conduction'):
        if field in (result.get('strategy_six_questions') or {}) and terminal.get(field)!=result['strategy_six_questions'][field]:
            raise AssertionError('GLOBAL_DECISION_PRIOR_NAVIGATION_DROPPED_OR_CHANGED:'+field)
    # Full dossier map is independently protected: branch policy and no selection
    # must survive to the public terminal, including unidentified actor alternatives.
    dossier=result.get('dossier_responsibility_review') or {}
    nav=terminal.get('dossier_responsibility_navigation') or {}
    if nav.get('by_case')!=dossier.get('by_case') or nav.get('purpose_user_selection_contract')!=dossier.get('purpose_user_selection_contract'):
        raise AssertionError('GLOBAL_DECISION_DOSSIER_BRANCHES_DROPPED_OR_CHANGED')
    for c in _list(nav.get('by_case')):
        for name in ('actor_purpose_hypotheses','unattributed_purpose_hypotheses'):
            for h in _list(c.get(name)):
                bm=h['purpose_branch_map'];p=bm['decision']
                if p.get('decision_owner')!='USER' or p.get('selected_branch_id') is not None or p.get('user_judgment') is not None:
                    raise AssertionError('GLOBAL_DECISION_DOSSIER_MODEL_SELECTION')
                for b in bm['branches']:
                    if b['decision']!=p:raise AssertionError('GLOBAL_DECISION_DOSSIER_BRANCH_MODEL_SELECTION')
    return True

