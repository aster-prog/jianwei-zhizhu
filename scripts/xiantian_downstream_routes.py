"""Exact downstream review dependencies of the existing Xiantian provider.

This component neither compiles new facts nor changes legal elements. A
conditional review window can change when a declared source-bound provider
changes, but an assumed material response is never new evidence or proof.
The old generic same-action/path association remains a review link only.
"""
from collections import defaultdict, Counter
from hashlib import sha256
import json
from copy import deepcopy

CONTRACT_ID='JWZ_XIANTIAN_DOWNSTREAM_ROUTE_INDEX_V1'
SCOPE_KEYS=('case_id','volume_id','batch_id','item_code','document_id')

def digest(value):
    return sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),default=str).encode()).hexdigest()

def get(root,path):
    for key in path:
        if isinstance(root,dict):root=root.get(key)
        elif isinstance(root,list) and type(key) is int and 0<=key<len(root):root=root[key]
        else:return None
    return root

# Exact source-defined purpose IDs, not hits in document text or names guessed
# from a result. Only the concrete present model's material/response review
# options are evaluated. Technical/system, intent and actual legal effects
# require their own original records; they are not established by these bits.
_BASE={'REQUEST_CLARIFICATION','REQUESTER_INSPECT','REQUESTER_REOPEN','HANDLER_PENDING'}
_ORDINARY=_BASE|{'HANDLER_SUPPLEMENT','HANDLER_EXPLAIN','REQUESTER_REQUEST_REASON','BOTH_REASON_REVIEW','COUNTERPARTY_INSPECT','BOTH_INSPECT','BOTH_FINISH','COUNTERPARTY_ACCESS_PENDING'}
_RESTRICTION=_BASE|{'HANDLER_RESTRICT','REQUESTER_REQUEST_RESTRICTION_BASIS','BOTH_RESTRICTION_BASIS_REVIEW','COUNTERPARTY_ACCESS_PENDING'}
_PURPOSE={
 'SELECTIVE_OMISSION_FAVORS_CLAIMANT':_ORDINARY|_RESTRICTION,
 'SELECTIVE_OMISSION_FAVORS_COUNTERPARTY':_ORDINARY|_RESTRICTION,
 'ORDER_OBSCURING_FAVORS_CLAIMANT':_ORDINARY,
 'ORDER_OBSCURING_FAVORS_COUNTERPARTY':_ORDINARY,
 'ACCOUNTABILITY_OBSCURING':_ORDINARY|_RESTRICTION,
 'LAWFUL_RESTRICTION_OR_OTHER_VOLUME':_RESTRICTION,
 'SYSTEM_EXPORT_OR_RENUMBER':_ORDINARY,
 'MANAGEMENT_ERROR_OR_OMISSION':_ORDINARY,
 'MIXED_STAGES_DIFFERENT_ACTORS':_ORDINARY|_RESTRICTION,
}
_ROLE_OPTIONS={
 'REQUESTER':{'REQUEST_CLARIFICATION','REQUESTER_INSPECT','REQUESTER_REQUEST_REASON','REQUESTER_REQUEST_RESTRICTION_BASIS','REQUESTER_REOPEN'},
 'HANDLER':{'HANDLER_SUPPLEMENT','HANDLER_EXPLAIN','HANDLER_RESTRICT','HANDLER_PENDING'},
 'COUNTERPARTY_JOINT':{'COUNTERPARTY_INSPECT','BOTH_INSPECT','BOTH_FINISH','COUNTERPARTY_ACCESS_PENDING','BOTH_REASON_REVIEW','BOTH_RESTRICTION_BASIS_REVIEW'},
}

def _dossier_components(model):
    parts=model.get('component_models') or [model]
    for part in parts:
        if part.get('adapter')=='DOSSIER':
            yield part, ('DOSSIER::' if model.get('adapter')=='COMPOSITE' else '')

def _review_binding(branch, model, component, prefix, kind, opts, specific):
    providers=[prefix+p for p,available in _ROLE_OPTIONS.items() if opts&available]
    if not set(providers)<=set(model['providers']):raise AssertionError('DOWNSTREAM_ROUTE_DOSSIER_PROVIDER_UNREGISTERED')
    return {'branch_id':branch['branch_id'],'binding_kind':kind,'component_model_id':component['model_id'],
        'source_record_sha256':branch['source_reference']['source_record_sha256'],
        'original_branch_location':branch['source_reference']['path'],
        'provider_names':providers,'permitted_review_option_ids':sorted(prefix+o for o in opts),
        'exact_scope':deepcopy(component['scope']),'canonical_handler':component.get('actors',{}).get('HANDLER'),
        'source_doc_ids':list(component['evidence_refs']),
        'specific_binding':specific,
        'scope_of_calculation':'MATERIAL_AND_RESPONSE_REVIEW_WINDOWS_ONLY_NOT_PURPOSE_OR_LIABILITY_FINDING',
        'original_legal_gate_not_changed':True}

def _evidence_feedback_binding(branch,raw,model,link):
    """Only a concrete original evidence/task operand, never a same-case law hit.
    Raw producer action/actor/source or precise existing proof-path linkage is
    mandatory. An original-action link by itself is insufficient.
    """
    from xiantian_proposition_review import TYPED as TYPED_RECORD_KINDS
    from xiantian_evidence_feedback import SOURCE,PROCEDURE,SOURCE_OPTIONS,PROCEDURE_OPTIONS
    scope=model['scope'];aid=scope['action_id'];actor=model['declared_actor_ref'];root=scope['source_root']
    if scope.get('review_kind') in ('DOCUMENTARY_DATE_VARIANTS','DOCUMENTARY_PROCEDURAL_SCOPE'):
        # The comparison operates over individually bound carriers. Each
        # downstream original relief/responsibility path remains its own path.
        if scope.get('review_kind')=='DOCUMENTARY_PROCEDURAL_SCOPE' and branch['family']==('PARTY_REPORTED_PROCEEDING_LINK_REVIEW' if scope.get('party_comparison_only') else 'ORIGINAL_PROCEEDING_LINK_REVIEW'):
            matches=[r for r in model['source_field_audit'] if r['relation_id']==raw.get('link_id') and
                r['exact_relation_record_sha256']==branch['source_reference']['source_record_sha256'] and
                r['relation_id']==link.get('exact_original_procedural_source_link_id')]
            if len(matches)!=1:return None
            report=matches[0]
            return {'branch_id':branch['branch_id'],'binding_kind':('PARTY_SOURCE_COMPARISON_ONLY' if scope.get('party_comparison_only') else 'EXACT_PROCEDURAL_JURISDICTION_SCOPE_REVIEW_WINDOWS'),
                'component_model_id':model['model_id'],'source_record_sha256':branch['source_reference']['source_record_sha256'],
                'original_branch_location':branch['source_reference']['path'],'provider_names':[SOURCE,PROCEDURE],
                'permitted_review_option_ids':sorted(SOURCE_OPTIONS|{'COMPARE_PROCEDURE_GATE','PRESERVE_UNRESOLVED_SOURCE_CONFLICT'}),
                'exact_scope':deepcopy(scope),'source_doc_ids':list(model['evidence_refs']),
                'specific_binding':{'original_action_id':report['original_action_id'],'source_relation_id':report['relation_id'],
                    'source_relation_scope':report['jurisdiction_scope'],'source_field_audit_sha256':digest(model['source_field_audit'])},
                'scope_of_calculation':'SOURCE_PROCEDURAL_REVIEW_SCOPE_ONLY_NOT_ACTUAL_JURISDICTION_OR_LIABILITY',
                'original_legal_gate_not_changed':True}
        if scope.get('party_comparison_only') or len(link['exact_action_ids'])!=1:return None
        original_id=link['exact_action_ids'][0]
        if {a['action_id'] for a in branch.get('original_actions',[])}!={original_id}:return None
        peer=next((v for v in model['comparison_action_scopes'] if v['action_id']==original_id),None)
        if not peer:return None
        family=branch['family'];pid=raw.get('path_id');operand={}
        if family=='EXACT_THREE_DOMAIN_PATH':
            if (raw.get('event_id')!=original_id or pid not in peer['original_path_ids'] or
                pid not in link['exact_path_ids'] or raw.get('signed_origin_source_record_digest')!=peer['source_record_digest'] or
                not set(raw.get('evidence_refs') or []) & set(peer['evidence_refs'])):return None
            operand={'original_path_id':pid,'domain':raw['domain'],'proof_operand':'EXACT_SOURCE_DATE_AND_JURISDICTION_REVIEW_NOT_LIABILITY'}
        elif family=='PROVIDER_REVERSE_LIABILITY_TO_PROOF_TASKS':
            if raw.get('action_id')!=original_id or pid not in peer['original_path_ids'] or pid not in link['exact_path_ids'] or raw.get('original_source_root')!=peer['source_root']:return None
            operand={'original_path_id':pid,'proof_operand':'EXACT_SOURCE_DATE_AND_JURISDICTION_REVIEW_NOT_LIABILITY'}
        else:return None
        opts=sorted(SOURCE_OPTIONS|{'COMPARE_PROCEDURE_GATE','PRESERVE_UNRESOLVED_SOURCE_CONFLICT'})
        return {'branch_id':branch['branch_id'],'binding_kind':('EXACT_DOCUMENTARY_DATE_VARIANT_REVIEW_WINDOWS' if scope['review_kind']=='DOCUMENTARY_DATE_VARIANTS' else 'EXACT_DOCUMENTARY_PROCEDURAL_SCOPE_PATH_REVIEW_WINDOWS'),
            'component_model_id':model['model_id'],'source_record_sha256':branch['source_reference']['source_record_sha256'],
            'original_branch_location':branch['source_reference']['path'],'provider_names':[SOURCE,PROCEDURE],
            'permitted_review_option_ids':opts,'exact_scope':deepcopy(peer),
            'source_doc_ids':list(model['evidence_refs']),'specific_binding':{
                'original_action_id':original_id,'source_report_group_id':scope['review_id'],
                'source_field_audit_sha256':digest(model['source_field_audit']),
                'comparison_action_ids_not_common_fact':list(model['original_action_ids']),**operand},
            'scope_of_calculation':'SOURCE_AND_JURISDICTION_REVIEW_ONLY_NOT_SAME_ACTION_IDENTITY_OR_LIABILITY',
            'original_legal_gate_not_changed':True}
    if link['exact_action_ids']!=[aid]:return None
    if {a['action_id'] for a in branch.get('original_actions',[])}!={aid}:return None
    family=branch['family'];evidence=set(model['evidence_route_ids']);refs=set(model['evidence_refs']);source_opts=set();procedure_opts=set();operand={}
    binding_kind='EXACT_ORIGINAL_ACTION_EVIDENCE_PROCEDURE_REVIEW'
    if scope.get('review_kind')=='DOCUMENTARY_CARRIER':
        # Bind only the original document proof task. Remaining material
        # windows use the same evaluated states through the operand index.
        if (family!='PROVIDER_EVIDENCE_BURDEN_PROOF_ACTIONS' or raw.get('action_id')!=aid
                or raw.get('case_id')!=scope['case_id']
                or raw.get('actor_id')!=(actor if actor else 'ACTOR_NOT_IDENTIFIED:'+aid)
                or raw.get('evidence_route_id') not in evidence
                or (raw.get('admissibility') or {}).get('independent_source_root')!=root):
            return None
        source_opts=SOURCE_OPTIONS
        binding_kind='EXACT_DOCUMENT_CARRIER_PROOF_TASK'
        operand={'evidence_route_id':raw['evidence_route_id'],'proof_operand':'WRITTEN_CARRIER_ONLY'}
    elif family=='EXACT_THREE_DOMAIN_PATH':
        # Only source review may flow to an existing responsibility path.
        # Association alone, a sibling action or an unverified actor cannot do so.
        pid=raw.get('path_id');domain=raw.get('domain')
        original=link.get('exact_original_action_source_scope') or {}
        if (scope.get('review_kind') not in TYPED_RECORD_KINDS or
            raw.get('event_id')!=aid or original.get('action_id')!=aid or original.get('actor_ids')!=[actor] or
            original.get('case_id')!=scope['case_id'] or original.get('source_root')!=root or
            str(original.get('occurred_at') or '')[:10]!=scope['source_action_date'] or
            not model.get('original_record_digest') or original.get('source_record_digest')!=model['original_record_digest'] or
            raw.get('signed_origin_source_record_digest')!=model['original_record_digest'] or
            pid not in model['original_path_ids'] or pid not in link['exact_path_ids'] or
            pid not in branch['original_paths_by_exact_action'][aid].get(domain,[])):return None
        shared=refs & set(raw.get('evidence_refs') or []) & set(original.get('evidence_refs') or [])
        observed=sorted({r['source_anchor']['doc_id'] for r in model['source_observations']
            if r.get('actor_id')==actor and r.get('event_date')==scope['source_action_date']
            and r['kind'] in ('EXACT_CONTENT_SUPPORT_RECORDED_NOT_FACT','EXACT_COUNTERCONTENT_RECORDED_NOT_FACT')
            and r['source_anchor']['doc_id'] in shared})
        if not observed:return None
        binding_kind='EXACT_ACTION_PATH_SOURCE_REVIEW_ONLY'
        source_opts=SOURCE_OPTIONS
        operand={'original_path_id':pid,'domain':domain,'matched_source_doc_ids':observed,
                 'proof_operand':'EXACT_MATERIAL_REVIEW_NOT_LIABILITY_OR_ELIGIBILITY'}
    elif raw.get('action_id')!=aid:return None
    elif family=='PROVIDER_EVIDENCE_BURDEN_PROOF_ACTIONS':
        rid=raw.get('evidence_route_id')
        if rid not in evidence or raw.get('actor_id')!=actor or raw.get('case_id')!=scope['case_id'] or (raw.get('admissibility') or {}).get('independent_source_root')!=root:return None
        source_opts=SOURCE_OPTIONS;procedure_opts={'COMPARE_PROCEDURE_GATE','PRESERVE_UNRESOLVED_SOURCE_CONFLICT'};operand={'evidence_route_id':rid,'proof_operand':'EXACT_ORIGINAL_MATERIAL_AVAILABILITY_AND_REVIEW'}
    elif family=='PROVIDER_REVERSE_LIABILITY_TO_PROOF_TASKS':
        pid=raw.get('path_id');rids=set(raw.get('evidence_route_ids') or [])
        if pid not in model['original_path_ids'] or pid not in link['exact_path_ids'] or not rids & evidence or raw.get('original_source_root')!=root or raw.get('possible_actors_for_that_actual_action')!=[actor]:return None
        source_opts=SOURCE_OPTIONS;operand={'original_path_id':pid,'evidence_route_ids':sorted(rids & evidence),'proof_operand':'ORIGINAL_SOURCE_ACQUISITION_AND_REVIEW_NOT_LIABILITY_ELEMENT'}
    elif family=='PROVIDER_HUMAN_INITIATED_ACTION_DEMANDS':
        if raw.get('actor_id')!=actor or raw.get('case_id')!=scope['case_id'] or raw.get('source_root')!=root or not refs & set(raw.get('source_refs') or []) or raw.get('role_or_choice')!=model['original_declared_proposition']:return None
        source_opts=SOURCE_OPTIONS;procedure_opts=PROCEDURE_OPTIONS;operand={'proof_operand':'EXACT_DECLARED_ACTION_SOURCE_AND_PROCEDURAL_TASK'}
    elif family=='PROVIDER_RIGHTS_GENERATED_CLAIMANT_ACTIONS':
        if (raw.get('capacity_actor_ids') or {}).get('acting_actor')!=actor or raw.get('case_id')!=scope['case_id'] or raw.get('source_root')!=root or not refs & set(raw.get('source_refs') or []):return None
        procedure_opts=PROCEDURE_OPTIONS;operand={'proof_operand':'EXACT_ACTION_RIGHTS_REVIEW_NOT_NEW_RIGHT'}
    elif family=='DYNAMIC_NORM_REQUEST':
        if raw.get('actor_id')!=actor or raw.get('source_root')!=root or raw.get('norm_binding_id') not in model['norm_route_ids'] or not evidence & set(raw.get('evidence_proof_route_ids') or []):return None
        procedure_opts={'COMPARE_PROCEDURE_GATE','PRESERVE_UNRESOLVED_SOURCE_CONFLICT'};operand={'norm_binding_id':raw['norm_binding_id'],'proof_operand':'EXACT_BEHAVIOR_TIME_PROCEDURAL_AUTHORITY_REVIEW_NOT_VERIFIED_NORM'}
    else:return None
    providers=[p for p,opts in [(SOURCE,source_opts),(PROCEDURE,procedure_opts)] if opts]
    return {'branch_id':branch['branch_id'],'binding_kind':binding_kind,
        'component_model_id':model['model_id'],'source_record_sha256':branch['source_reference']['source_record_sha256'],
        'original_branch_location':branch['source_reference']['path'],'provider_names':providers,
        'permitted_review_option_ids':sorted(source_opts|procedure_opts),'exact_scope':deepcopy(scope),
        'source_doc_ids':list(model['evidence_refs']),'specific_binding':{'original_action_id':aid,'declared_actor_ref':actor,
            'source_field_audit_sha256':digest(model['source_field_audit']),**operand},
        'scope_of_calculation':'ORIGINAL_MATERIAL_AND_PROCEDURAL_REVIEW_WINDOWS_ONLY_NOT_FACT_OR_LIABILITY',
        'original_legal_gate_not_changed':True}

def _dossier_action_task_binding(branch,raw,model,part,prefix,link,master):
    """Existing scoped response can change a specific original selection's
    source-review task, not whether an earlier duty/knowledge event occurred.
    Require the original evidence-route or exact action request and its
    canonical source/date/handler, never an adjacent event of the same clerk.
    """
    aid=raw.get('action_id');a=master.get(aid) or {};scope=part['scope'];handler=part.get('actors',{}).get('HANDLER')
    if not aid or not handler or {x['action_id'] for x in branch.get('original_actions',[])}!={aid} or aid not in link['exact_action_ids']:return None
    if a.get('case_id')!=scope['case_id'] or a.get('actor_ids')!=[handler]:return None
    observations=[o for o in part.get('source_observations',[]) if o.get('kind')=='ACTUAL_SELECTION' and
        (o.get('canonical_action_binding') or {}).get('action_id')==aid and (o.get('canonical_action_binding') or {}).get('actor_id')==handler and
        o.get('event_date')==str(a.get('occurred_at'))[:10] and o['source_anchor']['source_root']==a.get('source_root') and
        o['source_anchor']['doc_id'] in a.get('evidence_refs',[]) and o['source_anchor']['exact']==a.get('original_human_context')]
    if len(observations)!=1:return None
    obs=observations[0];root=a['source_root'];refs=set(a.get('evidence_refs') or []);er=set(a.get('evidence_proof_route_ids') or []);family=branch['family'];proof={}
    # The exact item can be inspected/corrected or its restriction explained.
    # This never recalculates the truth of a duty or legal element.
    material={'REQUEST_CLARIFICATION','REQUESTER_INSPECT','REQUESTER_REOPEN','HANDLER_PENDING','HANDLER_SUPPLEMENT','HANDLER_EXPLAIN','HANDLER_RESTRICT','REQUESTER_REQUEST_REASON','REQUESTER_REQUEST_RESTRICTION_BASIS','BOTH_REASON_REVIEW','BOTH_RESTRICTION_BASIS_REVIEW','COUNTERPARTY_INSPECT','BOTH_INSPECT'}
    if family=='PROVIDER_REVERSE_LIABILITY_TO_PROOF_TASKS':
        pid=raw.get('path_id');rids=er & set(raw.get('evidence_route_ids') or [])
        if not rids or pid not in link['exact_path_ids'] or pid not in (obs['canonical_action_binding'].get('exact_path_ids_by_domain') or {}).get(raw.get('domain'),[]) or raw.get('original_source_root')!=root or raw.get('possible_actors_for_that_actual_action')!=[handler]:return None
        proof={'original_path_id':pid,'evidence_route_ids':sorted(rids)}
    elif family=='PROVIDER_EVIDENCE_BURDEN_PROOF_ACTIONS':
        if raw.get('evidence_route_id') not in er or raw.get('actor_id')!=handler or raw.get('case_id')!=scope['case_id'] or (raw.get('admissibility') or {}).get('independent_source_root')!=root:return None
        proof={'evidence_route_id':raw['evidence_route_id']}
    elif family=='PROVIDER_HUMAN_INITIATED_ACTION_DEMANDS':
        if raw.get('actor_id')!=handler or raw.get('case_id')!=scope['case_id'] or raw.get('source_root')!=root or not refs & set(raw.get('source_refs') or []) or raw.get('role_or_choice')!=obs['source_anchor']['exact']:return None
        proof={'exact_source_action_request':True}
    elif family=='PROVIDER_RIGHTS_GENERATED_CLAIMANT_ACTIONS':
        if (raw.get('capacity_actor_ids') or {}).get('acting_actor')!=handler or raw.get('case_id')!=scope['case_id'] or raw.get('source_root')!=root or not refs & set(raw.get('source_refs') or []):return None
        proof={'exact_source_rights_review_request':True}
    elif family=='DYNAMIC_NORM_REQUEST':
        if raw.get('actor_id')!=handler or raw.get('source_root')!=root or raw.get('norm_binding_id') not in (a.get('duty_legal_norm_binding_ids') or []) or not er & set(raw.get('evidence_proof_route_ids') or []):return None
        proof={'norm_binding_id':raw['norm_binding_id']};material={'REQUEST_CLARIFICATION','REQUESTER_REQUEST_REASON','REQUESTER_REQUEST_RESTRICTION_BASIS','HANDLER_EXPLAIN','HANDLER_RESTRICT','BOTH_REASON_REVIEW','BOTH_RESTRICTION_BASIS_REVIEW'}
    else:return None
    return _review_binding(branch,model,part,prefix,'EXACT_DOSSIER_SELECTION_EVIDENCE_PROCEDURE_TASK',material,
        {'original_action_id':aid,'observation_id':obs['observation_id'],'source_anchor':deepcopy(obs['source_anchor']),**proof,
         'only_current_same_item_source_and_procedure_review_not_original_fact_or_liability':True})

def bind(models,inventory,branches,result,terminal,*,records=None):
    """Attach only exact typed downstream operands, not all review affiliations."""
    by_branch={b['branch_id']:b for b in branches}
    master={a['action_id']:a for a in (result.get('origin_master_action_ledger') or {}).get('actions',[])}
    constitution=terminal.get('constitutional_authority_reverse') or {};law_rows={r['branch_id']:r for r in constitution.get('branch_reverse_rows',[])}
    by_model=defaultdict(list)
    for inv in inventory:
        b=by_branch[inv['branch_id']];ref=b['source_reference'];raw=get(result if ref['origin']=='result' else terminal,ref['path'])
        if digest(raw)!=ref['source_record_sha256']:raise AssertionError('DOWNSTREAM_ROUTE_SOURCE_RECORD_DRIFT')
        if records is not None:records[inv['branch_id']]=raw
        for link in inv['dynamic_dependency_bindings']:by_model[link['model_id']].append((b,raw,link))
    for model in models:
        found=[]
        for b,raw,link in by_model[model['model_id']]:
            if not isinstance(raw,dict):continue
            ctx=b.get('source_context') or {};family=b['family'];ref=b['source_reference']
            if model.get('adapter')=='EVIDENCE_FEEDBACK':
                binding=_evidence_feedback_binding(b,raw,model,link)
                if binding is not None:found.append(binding)
                continue
            if family=='DOCKET_CONDITIONAL_PROCEDURAL_EDGE' and model.get('adapter')=='DOCKET' and link['same_docket_conditional_edge']:
                # Exact source row index AND entire raw edge, not mere same docket.
                for name,row in model['edges_by_provider'].items():
                    if row['index']==ref['path'][-1] and row['edge']==raw:
                        found.append({'branch_id':b['branch_id'],'binding_kind':'EXACT_DOCKET_EDGE_CONDITION',
                            'component_model_id':model['model_id'],'source_record_sha256':ref['source_record_sha256'],
                            'original_branch_location':ref['path'],'provider_names':[name],
                            'permitted_review_option_ids':[model['model_id']+':edge:'+str(row['index'])],
                            'exact_scope':deepcopy(model['scope']),'source_doc_ids':list(model['evidence_refs']),
                            'specific_binding':{'edge_index':row['index'],'guard_dimension':row['guard'],
                                'edge_source_hash':digest(row['edge'])},
                            'scope_of_calculation':'HYPOTHETICAL_EDGE_CONDITION_NOT_ACTUAL_STAGE_OR_ELIGIBILITY',
                            'original_legal_gate_not_changed':True})
            for part,prefix in _dossier_components(model):
                task_binding=_dossier_action_task_binding(b,raw,model,part,prefix,link,master)
                if task_binding is not None:
                    found.append(task_binding);continue
                # Exact purpose ID and all original volume/batch/material/actor fields.
                if family=='DOSSIER_PURPOSE_BRANCH' and raw.get('branch_id') in _PURPOSE and isinstance(raw.get('possible_user_procedural_paths_not_executed'),list):
                    handler=part.get('actors',{}).get('HANDLER')
                    if all(ctx.get(k)==part['scope'].get(k) and ctx.get(k) is not None for k in SCOPE_KEYS) and ctx.get('actor_id')==handler:
                        # Unknown actor remains unknown; only that exact material review.
                        found.append(_review_binding(b,model,part,prefix,'EXACT_DOSSIER_PURPOSE_REVIEW_WINDOWS',
                            _PURPOSE[raw['branch_id']],{'source_purpose_id':raw['branch_id'],
                            'source_procedural_choices_sha256':digest(raw['possible_user_procedural_paths_not_executed']),
                            'not_purpose_confirmation':True,'unidentified_handler_not_assigned':handler is None}))
                elif family=='EXACT_THREE_DOMAIN_PATH':
                    # Scope connection requires the exact original ACTUAL_SELECTION
                    # observation and path membership, not another action of same person.
                    pid=raw.get('path_id');aid=raw.get('event_id')
                    if not pid or not aid or pid not in part.get('original_path_ids',[]):continue
                    for obs in part.get('source_observations',[]):
                        cb=obs.get('canonical_action_binding') or {}
                        if obs.get('kind')!='ACTUAL_SELECTION' or cb.get('action_id')!=aid or cb.get('actor_id')!=part.get('actors',{}).get('HANDLER'):
                            continue
                        if pid not in (cb.get('exact_path_ids_by_domain') or {}).get(raw.get('domain'),[]):continue
                        found.append(_review_binding(b,model,part,prefix,'EXACT_ORIGINAL_PATH_EVIDENCE_REVIEW_WINDOWS',_ORDINARY|_RESTRICTION,
                            {'original_action_id':aid,'original_path_id':pid,'domain':raw['domain'],
                            'observation_id':obs['observation_id'],'source_anchor':deepcopy(obs['source_anchor']),
                            'no_change_to_culpability_liability_or_legal_effect':True}))
                        break
        keys=[v['branch_id'] for v in found]
        if len(set(keys))!=len(keys):raise AssertionError('DOWNSTREAM_ROUTE_AMBIGUOUS_TYPED_BINDING')
        for binding in found:
            cr=law_rows.get(binding['branch_id'])
            if cr is not None:
                if cr['source_reference']['source_record_sha256']!=binding['source_record_sha256']:
                    raise AssertionError('DOWNSTREAM_CONSTITUTIONAL_BRANCH_SOURCE_DRIFT')
                binding['constitutional_lookup_ids']=list(dict.fromkeys(r['lookup_id'] for r in cr['source_legal_lookup_refs']))
                binding['constitutional_schema_catalog_sha256']=constitution['catalog_manifest']['sha256']
                binding['constitutional_subject_scenario_action_ids']=cr['source_subject_scenario_action_ids']
                binding['constitutional_reverse_basis_sha256']=digest(cr)
        if model.get('adapter')=='EVIDENCE_FEEDBACK':
            # Exact existing named-law reverse references; no new applicability
            # claim or source created for a conditional review window.
            registry=constitution.get('named_version_article_lookup_registry') or {};legal={}
            for binding in found:
                cr=law_rows.get(binding['branch_id']) or {}
                for ref in cr.get('source_legal_lookup_refs') or []:
                    lid=ref['lookup_id']
                    if lid not in registry:raise AssertionError('EVIDENCE_FEEDBACK_LAW_LOOKUP_UNREGISTERED')
                    row=legal.setdefault(lid,{'lookup_id':lid,'instrument_id':ref['instrument_id'],'title_zh':ref['title_zh'],
                         'behavior_date':ref.get('behavior_date'),'source_branch_ids':[],
                         'source_record_sha256_by_branch':{},'actual_applicability_or_procedure_authority_pending':True})
                    row['source_branch_ids'].append(binding['branch_id']);row['source_record_sha256_by_branch'][binding['branch_id']]=binding['source_record_sha256']
            model['behavior_time_authority_candidates']=[legal[k] for k in sorted(legal)]
            model['behavior_time_authority_state']='EXACT_NAMED_BRANCH_LOOKUPS_APPLICABILITY_PENDING' if legal else 'NO_VERIFIED_EXACT_BRANCH_LOOKUP'
        model['downstream_route_bindings']=sorted(found,key=lambda r:r['branch_id'])
    return models

def calculate(model, upstream, history, source_epoch):
    """Child calculation inside EXISTING_PATH_REVIEW using actual declared outputs.

    This provides branch-specific task/edge conditions, not hypothetical evidence.
    No new action is generated. Exact references retained even when unavailable.
    """
    bindings=model.get('downstream_route_bindings') or []
    rows=[]
    for binding in bindings:
        selected={n:upstream[n] for n in binding['provider_names']}
        allowed=set(binding['permitted_review_option_ids'])
        options=[(provider,o) for provider,out in selected.items() for o in out.get('options',[]) if o['option_id'] in allowed]
        row={'branch_id':binding['branch_id'],'binding_kind':binding['binding_kind'],
             'source_record_sha256':binding['source_record_sha256'],
             'exact_binding_sha256':digest(binding),
             'source_epoch_sha256':source_epoch,
             'upstream_input_output_sha256':{n:digest(out) for n,out in selected.items()},
             'active_causal_provenance_sha256':digest(history),
             'currently_conditional_review_options':[{'option_id':o['option_id'],'provider':p,'actor_ref':o.get('actor_ref'),
                  'procedural_role':o['procedural_role'],'conditions':deepcopy(o['conditions']),
                  'source_refs':o.get('source_refs',binding['source_doc_ids'])} for p,o in options],
             'current_review_window_count_not_strength':len(options),
             'source_record_and_legal_thresholds_unchanged':True,'actual_evidence_or_legal_effect_established':False,
             'decision_owner':'USER','selected_branch_id':None,'user_judgment':None}
        if 'constitutional_lookup_ids' in binding:
            row['constitutional_lookup_ids']=binding['constitutional_lookup_ids']
            row['constitutional_reverse_basis_sha256']=binding['constitutional_reverse_basis_sha256']
            row['constitutional_schema_catalog_sha256']=binding['constitutional_schema_catalog_sha256']
        if binding['binding_kind']=='EXACT_DOCKET_EDGE_CONDITION':
            p=binding['provider_names'][0];effects=upstream[p]['effects']
            if len(effects)!=1:raise AssertionError('DOWNSTREAM_DOCKET_EDGE_OUTPUT_DRIFT')
            effect=effects[0]
            row['calculated_edge_condition']={k:effect[k] for k in ('hypothetical_current_position','hypothetical_all_edge_conditions','hypothetical_transition_available','actual_occurrence_proved','eligibility_verified')}
            if effect['hypothetical_transition_available']!=bool(options):raise AssertionError('DOWNSTREAM_DOCKET_EDGE_OPTION_DRIFT')
        rows.append(row)
    return rows

def _option_owners(row):
    groups=defaultdict(set)
    observed=set()
    for option in row['currently_conditional_review_options']:
        oid=option['option_id']
        if oid in observed:
            raise AssertionError('DOWNSTREAM_DUPLICATE_OPTION')
        observed.add(oid)
        groups[option.get('actor_ref'),option['procedural_role']].add(oid)
    if type(row['current_review_window_count_not_strength']) is not int or len(observed)!=row['current_review_window_count_not_strength']:
        raise AssertionError('DOWNSTREAM_WINDOW_COUNT_DRIFT')
    return groups


def _actor_deltas(prior,current):
    """One signed measurement per exact actor/role within this branch only."""
    old,new=_option_owners(prior),_option_owners(current)
    for key in sorted(old.keys()|new.keys(),key=lambda x:(x[0] is not None,str(x[0]),x[1])):
        left,right=old[key],new[key]
        if left==right:continue
        yield {'actor_ref':key[0],'procedural_role':key[1],
               'before_count':len(left),'after_count':len(right),
               'signed_delta':len(right)-len(left),
               'gained':sorted(right-left),'lost':sorted(left-right),
               'equal_count_replacement':len(left)==len(right)}


def changes(before,after):
    a={r['branch_id']:r for r in before};b={r['branch_id']:r for r in after}
    if len(a)!=len(before) or len(b)!=len(after) or a.keys()!=b.keys():
        raise AssertionError('DOWNSTREAM_CONDITIONAL_REVIEW_BRANCH_LOST')
    result=[]
    for bid in a:
        if a[bid]==b[bid]:continue
        if any(a[bid][k]!=b[bid][k] for k in ('binding_kind','exact_binding_sha256','source_record_sha256','source_epoch_sha256')):
            raise AssertionError('DOWNSTREAM_INCOMMENSURABLE_REVIEW_SCOPE')
        deltas=list(_actor_deltas(a[bid],b[bid]))
        guard=a[bid].get('calculated_edge_condition')!=b[bid].get('calculated_edge_condition')
        def by_id(row):
            return {o['option_id']:o for o in row['currently_conditional_review_options']}
        option_detail=by_id(a[bid])!=by_id(b[bid])
        kind=('ROLE_WINDOW_SET_CHANGED' if deltas else 'DOCKET_GUARD_CHANGED' if guard else
              'OPTION_DETAIL_CHANGED' if option_detail else 'PROVENANCE_OR_UPSTREAM_ONLY')
        av={o['option_id'] for o in a[bid]['currently_conditional_review_options']};bv={o['option_id'] for o in b[bid]['currently_conditional_review_options']}
        result.append({'branch_id':bid,'before_sha256':digest(a[bid]),'after_sha256':digest(b[bid]),
             'gained_conditional_review_option_ids':sorted(bv-av),'lost_conditional_review_option_ids':sorted(av-bv),
             'retained_conditional_review_option_ids':sorted(av&bv),
             'specific_calculated_edge_condition_changed':guard,
             'change_kind':kind,'conditional_effect_changed':bool(guard or option_detail),
             'window_unit':'CONDITIONAL_TASK_WINDOW_COUNT','role_window_deltas':deltas,
             'not_a_merits_change_or_decision':True})
    return result

def index(models,explored,inventory,branches,model_frontier):
    binds=defaultdict(list);actual={m['model_id']:m for m in explored};bs={b['branch_id']:b for b in branches};unexpanded={m['model_id'] for m in model_frontier}
    for m in models:
        declared=m.get('downstream_route_bindings',[])
        expected={v['branch_id'] for v in declared}
        if len(expected)!=len(declared):raise AssertionError('DOWNSTREAM_ROUTE_AMBIGUOUS_TYPED_BINDING')
        e=actual.get(m['model_id'])
        changed=Counter();effective=Counter();windows=Counter()
        if e:
            for state in e['states']:
                reviews=state['downstream_condition_reviews']
                if len(reviews)!=len(expected) or {r['branch_id'] for r in reviews}!=expected:
                    raise AssertionError('DOWNSTREAM_REVIEW_ACTUAL_STATE_COVERAGE_LOST')
            for edge in e['transitions']:
                seen=set()
                for change in edge['downstream_review_changes']:
                    bid=change['branch_id']
                    if bid not in expected or bid in seen:raise AssertionError('DOWNSTREAM_REVIEW_CHANGE_OUTSIDE_BINDING')
                    seen.add(bid);changed[bid]+=1
                    if change['conditional_effect_changed']:effective[bid]+=1
                    if change['role_window_deltas']:windows[bid]+=1
        for v in declared:
            bid=v['branch_id']
            counts={'expanded_state_count':len(e['states']) if e else 0,
                    'changed_transition_count':changed[bid],
                    'conditional_effect_transition_count':effective[bid] if e else None,
                    'role_window_transition_count':windows[bid] if e else None,
                    'trace_only_transition_count':changed[bid]-effective[bid] if e else None,
                    'frontier_count':len(e['frontier']) if e else 0}
            binds[bid].append({'model_id':m['model_id'],'binding_kind':v['binding_kind'],'provider_names':v['provider_names'],
              'source_record_sha256':v['source_record_sha256'],'exact_binding_sha256':digest(v),**counts,
              'actual_result_ref':'models[model_id].states[].downstream_condition_reviews[branch_id]',
              'actual_change_ref':'models[model_id].transitions[].downstream_review_changes[branch_id]',
              'model_frontier_unexpanded':m['model_id'] in unexpanded})
    rows=[]
    for i in inventory:
        bid=i['branch_id'];b=bs[bid];typed=binds[bid];bound={v['model_id'] for v in typed}
        refs=[v['model_id'] for v in i['dynamic_dependency_bindings'] if v['model_id'] not in bound]
        status=('EXACT_TYPED_CONDITIONAL_REVIEW_CALCULATED' if any(r['expanded_state_count'] for r in typed) else 'EXACT_TYPED_CONDITIONAL_REVIEW_NOT_EXPANDED' if typed else 'SOURCE_LINK_REVIEW_ONLY_NO_TYPED_CONDITION' if refs else 'NO_VERIFIED_DYNAMIC_DEPENDENCY')
        reason=(None if typed else 'ORIGINAL_SOURCE_ASSOCIATION_DOES_NOT_SPECIFY_WHICH_STATE_CONDITION_CHANGES_THIS_BRANCH' if refs else 'NO_EXACT_SOURCE_SCOPE_AND_TYPED_CALCULATION_RELATION_ESTABLISHED')
        rows.append({'branch_id':bid,'source_reference':i['source_reference'],'typed_model_provider_bindings':typed,'review_only_model_ids':refs,'status':status,'unmapped_reason':reason,
            'future_evidence_required':[] if typed else list(b.get('explicit_open_fields') or [])+['具体原行为、权限、时点及决定条件与本分支的对应关系须有独立来源；未证实不增加依赖'],
            'not_a_selection_or_legal_finding':True})
    if len(rows)!=len(branches):raise AssertionError('DOWNSTREAM_REVIEW_ORIGINAL_BRANCH_LOST')
    return {'contract_id':CONTRACT_ID,'rows':rows,'status_counts':dict(sorted(Counter(r['status'] for r in rows).items())),
            'source_association_not_misrepresented_as_typed_calculation':True,'no_new_ledger_or_legal_decision':True,'decision_owner':'USER','selected_branch_id':None,'user_judgment':None}
