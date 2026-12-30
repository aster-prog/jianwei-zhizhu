"""0-root real-world factual continuity. Dates order events; never partition a transaction.

Facts and agreements are upstream of legal/procedural classification. A procedure
may itself create later facts; therefore this is ANALYTICAL priority, not the
false assertion that every worldly event precedes every hearing.
"""
from __future__ import annotations
from calendar import monthrange
from collections import defaultdict
from copy import deepcopy
from datetime import date
import hashlib
import json
import re


def interval(value):
    """Retain source precision. Non-padded dates accepted; missing days NOT invented."""
    raw=str(value or '').strip()
    m=re.match(r'^(\d{4})(?:[-/.年](\d{1,2})(?:[-/.月](\d{1,2}))?)?',raw)
    if not m:return None
    y=int(m.group(1));mo=int(m.group(2)) if m.group(2) else None
    dy=int(m.group(3)) if m.group(3) else None
    try:
        if mo is None:return (date(y,1,1),date(y,12,31),'YEAR')
        if dy is None:return (date(y,mo,1),date(y,mo,monthrange(y,mo)[1]),'MONTH')
        one=date(y,mo,dy);return (one,one,'DAY')
    except ValueError:return None


def relative(a,b):
    aa,bb=interval(a),interval(b)
    if not aa or not bb:return 'TEMPORAL_ORDER_NOT_ESTABLISHED'
    if aa[1]<bb[0]:return 'BEFORE'
    if bb[1]<aa[0]:return 'AFTER'
    return 'SAME_OR_PRECISION_OVERLAP_NO_PROVEN_ORDER'


def time_key(value):
    x=interval(value)
    return (0,x[0].toordinal(),x[1].toordinal()) if x else (1,0,0)


def _kind(act):
    category=str(act.get('behavior_type') or '').upper()
    body=str(act.get('original_human_context') or '')
    if category in ('CONTRACT_FORMATION','CONTRACT_SIGNING','SIGN_CONTRACT') or (category not in ('CONTRACT_PERFORMANCE','PERFORMANCE','STAFF_PERFORMANCE','PREPARATION','CONTRACT_PREPARATION') and any(w in body for w in ('签订合同','签署合同','双方签约'))):
        return 'AGREEMENT_FORMATION'
    if category in ('PREPARATION','CONTRACT_PREPARATION') or any(w in body for w in ('筹备期','开始筹备','筹备工作')):
        return 'PREPARATION'
    if category in ('CONTRACT_PERFORMANCE','PERFORMANCE','STAFF_PERFORMANCE') or any(w in body for w in ('开始履行','实际履行','组织施工','交付')):
        return 'ACTUAL_PERFORMANCE'
    if category in ('FILE_CLAIM','COURT_ACCEPTANCE','JUDGMENT','SUBMIT_PLEADING','PROCEDURAL_DECISION'):
        return 'PROCEDURAL_CONDUCT'
    return 'REAL_WORLD_ACT_NEEDS_SPECIFIC_CLASSIFICATION'


# Each independently evidenced relationship is an edge source. The first
# contract ID must NEVER hide the same disputed object appearing in other cases.
_RELATION_FIELDS=('transaction_id','contract_id','agreement_id','underlying_asset_id',
                  'dispute_id','matter_id','engagement_id','retainer_id',
                  'benefit_flow_id','evidence_chain_id')

def _linkages(act):
    c=act.get('real_world_context') or {}
    return [(k,str(c[k])) for k in _RELATION_FIELDS if c.get(k)]


def _linkage(act):
    values=_linkages(act)
    return values[0] if values else None


def _professional_org(act):
    c=act.get('real_world_context') or {}
    return str(c.get('law_firm_id') or c.get('professional_org_id') or '').strip()


def _matter_identifiers(act):
    c=act.get('real_world_context') or {}
    return {(k,str(c[k])) for k in ('underlying_asset_id','dispute_id','matter_id') if c.get(k)}


def _actor_ids(act):
    """Only canonical IDs established by the root identity gate; names/roles are not identities."""
    return {str(x) for x in (act.get('capacities') or {}).values() if x and not str(x).startswith('ACTOR_NOT_IDENTIFIED:')}


def _org_lineage(act):
    """Claimed parent organization is a provenance lead, never inferred from firm/branch names."""
    c=act.get('real_world_context') or {}
    return str(c.get('organization_root_id') or '').strip()


def _relation_overlap(a,b):
    """Require a specified fact, asset, or professional matter, not merely a shared actor."""
    la=set(_linkages(a));lb=set(_linkages(b))
    return sorted(la & lb)


def _source_refs(act):
    return sorted({str(x) for x in act.get('evidence_refs') or [] if x})


def _duties(act):
    """A duty is SOURCE CLAIMED, not automatically operative for all time."""
    c=act.get('real_world_context') or {}
    out=[]
    for item in c.get('continuing_duties') or []:
        if isinstance(item,str):item={'duty_name':item}
        if not isinstance(item,dict):continue
        name=str(item.get('duty_name') or item.get('name') or item.get('duty_id') or '').strip()
        if not name:continue
        out.append({'duty_name':name,'duty_id':str(item.get('duty_id') or name),
            'duty_holder_id':str(item.get('duty_holder_id') or ''),
            'source_refs':sorted({str(x) for x in (item.get('source_refs') or []) if x}),
            'survives_engagement_end_claimed':item.get('survives_engagement_end') is True,
            'duration_basis':item.get('duration_basis'),
            'claimed_end_at':item.get('claimed_end_at')})
    return out


def _signers(act):
    c=act.get('real_world_context') or {}
    explicit=[str(x) for x in c.get('signatory_ids') or [] if x]
    if explicit:return sorted(set(explicit))
    return sorted(set(act.get('capacities',{}).values())-{'','None'}) if _kind(act)=='AGREEMENT_FORMATION' else []


def build(root):
    actions=root.get('actions') or []
    byid={a['action_id']:a for a in actions};groups=defaultdict(list)
    for a in actions:
        for key in _linkages(a):groups[key].append(a)
    rows=[];edges=[];edge_ids=set();byaction=defaultdict(list);knowledge=[]
    cross_case_professional_inquiries=[];continuing_duty_inquiries=[]
    personal_history_inquiries=[];organization_lineage_inquiries=[]
    cross_procedure_inquiries=[];ambiguous_reference_inquiries=[]
    unverified_identity_inquiries=[]
    for a in actions:
        context=a.get('real_world_context') or {}
        aid=a['action_id'];rel=_linkage(a)
        refs=context.get('knowledge_record_refs', [])
        if isinstance(refs, str):refs=[refs]
        valid_refs=isinstance(refs, list) and all(isinstance(r,str) and r.strip() for r in refs)
        row={'action_id':aid,'source_record_digest':a.get('source_record_digest'),
             'recorded_occurrence':a.get('occurred_at'),
             'agreement_formation_date':context.get('contract_signed_at') or context.get('agreement_signed_at'),
             'agreed_commencement_date':context.get('agreed_start_at') or context.get('performance_start_at'),
             'preparation_period':deepcopy(context.get('preparation_period')),
             'actual_performance_date':context.get('actual_performance_at'),
             'context_role':_kind(a),'relation_key':list(rel) if rel else None,
             'relation_keys':[list(k) for k in _linkages(a)],
             'professional_org_id':_professional_org(a) or None,
             'organization_root_id':_org_lineage(a) or None,
             'documented_actor_ids':sorted(_actor_ids(a)),
             'reported_prior_case_id':a.get('prior_case_id') or None,
             'reported_knowledge_refs':list(refs) if valid_refs else [],
             **({} if valid_refs else {'knowledge_reference_format_pending':True}),
             'reported_benefit_flow_id':context.get('benefit_flow_id'),
             'engagement_start_at':context.get('engagement_start_at'),
             'engagement_end_at':context.get('engagement_end_at'),
             'reported_continuing_duties':_duties(a),
             'time_never_a_grouping_key':True,'recorded_time_not_statutory_culpability':True,
             'formation_to_actual_order':relative(context.get('contract_signed_at') or context.get('agreement_signed_at'),a.get('occurred_at')),
             'agreed_start_to_actual_order':relative(context.get('agreed_start_at') or context.get('performance_start_at'),a.get('occurred_at'))}
        rows.append(row)
    def add(l,r,kind,status):
        if l['action_id']==r['action_id']:return
        aid,bid=l['action_id'],r['action_id'];eid=json.dumps(['FACT_CONTEXT',kind,aid,bid],ensure_ascii=False,separators=(',',':'))
        if eid in edge_ids:return
        edge_ids.add(eid)
        edge={'edge_id':eid,'from_action_id':aid,'to_action_id':bid,'relation_type':kind,
              'temporal_relation':relative(l.get('occurred_at'),r.get('occurred_at')),
              'link_proof_state':status,'same_date_is_neither_duplicate_nor_independent_proof':True,
              'knowledge_causation_joint_intent_to_examine_not_presumed':True,
              'source_action_digests':{aid:l.get('source_record_digest'),bid:r.get('source_record_digest')}}
        edges.append(edge);byaction[aid].append(eid);byaction[bid].append(eid)
    for key,items in groups.items():
        # Spanning relation graph, NOT date partitions. Relation key is an
        # evidence inquiry until its original contract/transaction is examined.
        ordered=sorted(items,key=lambda a:(time_key(a.get('occurred_at')),a['action_id']))
        for l,r in zip(ordered,ordered[1:]):add(l,r,'SAME_IDENTIFIED_TRANSACTION_CONTEXT','MATCHED_EXPLICIT_RELATION_ID_ORIGINAL_TO_VERIFY')
        for sign in [a for a in items if _kind(a)=='AGREEMENT_FORMATION']:
            signers=set(_signers(sign))
            for later in items:
                if sign is later:continue
                order=relative(sign.get('occurred_at'),later.get('occurred_at'))
                if order!='BEFORE':continue
                overlaps=sorted(signers & set(later.get('capacities',{}).values()))
                if not overlaps:continue
                add(sign,later,'EARLIER_CONTRACT_PARTICIPATION', 'DOCUMENTED_ROLE_RELATION_WITH_SIGNATURE_SOURCE_PENDING')
                knowledge.append({'earlier_action_id':sign['action_id'],'later_action_id':later['action_id'],
                    'shared_actor_ids':overlaps,'relation_key':list(key),
                    'inference':'PRIOR_CONTRACT_PARTICIPATION_CONTRADICTS_UNQUALIFIED_LATER_IGNORANCE',
                    'specific_nonknowledge_exception':'ONLY_CONCRETE_CONTRARY_FACTS_OR_DEFECTS_REQUIRE_REVIEW',
                    'contract_participation_not_automatic_criminal_intent':True,
                    'source_refs':sorted(set(sign.get('evidence_refs') or []))})
    # A professional engagement is NOT a single filing or court case.
    # Connect same identified organization + same identified matter, even where
    # the client, case number, retainer and calendar date have changed. Never
    # connect unrelated matters merely because lawyers work at the same firm.
    org_matter_groups=defaultdict(list)
    for act in actions:
        org=_professional_org(act)
        if org:
            for matter in _matter_identifiers(act):
                org_matter_groups[(org,matter)].append(act)
    for (org,matter),items in org_matter_groups.items():
        if len(items)<2:continue
        ordered=sorted(items,key=lambda a:(time_key(a.get('occurred_at')),a['action_id']))
        for left,right in zip(ordered,ordered[1:]):
            if left.get('case_id')!=right.get('case_id'):
                add(left,right,'SAME_ORGANIZATION_SAME_MATTER_CROSS_CASE',
                    'BOTH_IDENTIFIERS_REPORTED_CHECK_ORIGINAL_ENGAGEMENT_AND_ASSET_RECORDS')
        clients={str(a.get('real_world_context',{}).get('represented_party_id') or '') for a in ordered}
        clients.discard('')
        if len(clients)>1:
            cross_case_professional_inquiries.append({
                'professional_org_id':org,'matter_key':list(matter),
                'case_ids':sorted({str(a.get('case_id')) for a in ordered}),
                'client_ids':sorted(clients),
                'action_ids':[a['action_id'] for a in ordered],
                'question':'CLIENT_ADVERSITY_AND_PROFESSIONAL_CONFLICT_REQUIRE_SOURCE_REVIEW',
                'duty_and_retainer_scope_require_original_RECORDS':True,
                'same_firm_not_personal_knowledge_or_joint_offense':True,
                'dates_order_acts_but_never_terminate_duties':True})
    # A reported person-equivalence that lacks original identity proof must
    # stay an OPEN investigation, not be silently discarded or treated as fact.
    pending_by_candidate=defaultdict(list)
    for link in root.get('identity_links_pending') or []:
        cid=str(link.get('case_id') or '')
        local=str(link.get('actor_id') or '')
        match=sorted(a['action_id'] for a in actions if a.get('case_id')==cid and
                     local in (a.get('local_capacity_actor_ids') or {}).values())
        pending_by_candidate[str(link.get('candidate_id') or '')].append({
            'case_id':cid,'local_actor_id':local,'related_action_ids':match,
            'identity_evidence_pending':True})
    for candidate,pending_rows in sorted(pending_by_candidate.items()):
        unverified_identity_inquiries.append({
            'claimed_canonical_actor_id':candidate,'case_actor_refs':pending_rows,
            'claimed_same_person_not_verified':True,
            'prior_knowledge_and_role_history_cannot_be_excluded_until_resolved':True,
            'not_permitted_to_transfer_personal_guilt_or_canonical_id':True})
    # An individual does not lose previously acquired information because their
    # job title, employing firm or procedural role changed. Only *root-verified*
    # canonical persons qualify for a SAME_PERSON edge; a matching name cannot.
    personal_groups=defaultdict(list)
    for act in actions:
        for person in _actor_ids(act):
            for matter in _matter_identifiers(act):
                personal_groups[(person,matter)].append(act)
    personal_seen=set()
    for (person,matter),items in sorted(personal_groups.items(),key=lambda x:str(x[0])):
        ordered=sorted(items,key=lambda a:(time_key(a.get('occurred_at')),a['action_id']))
        for left,right in zip(ordered,ordered[1:]):
            pair=(left['action_id'],right['action_id'],person)
            if pair in personal_seen:continue
            personal_seen.add(pair)
            add(left,right,'VERIFIED_PERSON_SAME_MATTER_CROSS_ROLE',
                'ROOT_CANONICAL_PERSON_AND_MATTER_MATCH_ORIGINAL_KNOWLEDGE_PENDING')
            personal_history_inquiries.append({
                'earlier_action_id':left['action_id'],'later_action_id':right['action_id'],
                'canonical_actor_id':person,'matter_key':list(matter),
                'former_organization':_professional_org(left) or None,
                'later_organization':_professional_org(right) or None,
                'former_role':left.get('actor_capacity'),'later_role':right.get('actor_capacity'),
                'prior_participation_or_knowledge':'OPEN_SOURCE_SPECIFIC_INFERENCE',
                'knowledge_access_and_content_require_individual_evidence':True,
                'employment_or_role_change_does_not_erase_prior_events':True,
                'prior_knowledge_not_automatic_intent_or_later_involvement':True,
                'source_refs':sorted(set(_source_refs(left)+_source_refs(right)))})
    # Parent institution / branches require an IDENTIFIED shared parent and
    # actual matter. No string-similarity or shared professional title grouping.
    lineage_groups=defaultdict(list)
    for act in actions:
        parent_org=_org_lineage(act)
        if parent_org:
            for matter in _matter_identifiers(act):lineage_groups[(parent_org,matter)].append(act)
    lineage_seen=set()
    for (parent_org,matter),items in sorted(lineage_groups.items(),key=lambda x:str(x[0])):
        ordered=sorted(items,key=lambda a:(time_key(a.get('occurred_at')),a['action_id']))
        for left,right in zip(ordered,ordered[1:]):
            pair=(left['action_id'],right['action_id'])
            if pair in lineage_seen:continue
            lineage_seen.add(pair)
            if _professional_org(left)==_professional_org(right):continue
            add(left,right,'SAME_PARENT_ORGANIZATION_SAME_MATTER',
                'REPORTED_PARENT_ORG_CHECK_REGISTRATION_BRANCH_MANAGEMENT_RECORDS')
            organization_lineage_inquiries.append({
                'earlier_action_id':left['action_id'],'later_action_id':right['action_id'],
                'reported_parent_organization_id':parent_org,'matter_key':list(matter),
                'first_branch':_professional_org(left),'later_branch':_professional_org(right),
                'firm_or_branch_history_must_be_checked':True,
                'organization_information_access_management_and_conflicts_open':True,
                'common_parent_not_proof_of_individual_information_transfer':True,
                'source_refs':sorted(set(_source_refs(left)+_source_refs(right)))})
    # After disengagement, a specifically identified duty can remain legally
    # relevant; its existence, bound person, start, duration and scope still
    # require the original engagement/rule and case-specific proof.
    for earlier in actions:
        reported=_duties(earlier)
        if not reported:continue
        ec=earlier.get('real_world_context') or {}
        for duty in reported:
            for later in actions:
                if later is earlier:continue
                if relative(earlier.get('occurred_at'),later.get('occurred_at'))!='BEFORE':continue
                lc=later.get('real_world_context') or {}
                same_engagement=(bool(ec.get('engagement_id')) and ec.get('engagement_id')==lc.get('engagement_id'))
                common_matter=bool(_matter_identifiers(earlier) & _matter_identifiers(later))
                same_org_matter=(bool(_professional_org(earlier)) and _professional_org(earlier)==_professional_org(later)
                                 and common_matter)
                same_org_root_matter=(bool(_org_lineage(earlier)) and
                                      _org_lineage(earlier)==_org_lineage(later) and common_matter)
                same_verified_person_holder=(bool(duty['duty_holder_id']) and
                     duty['duty_holder_id'] in (_actor_ids(earlier) & _actor_ids(later)) and common_matter)
                if not (same_engagement or same_org_matter or same_org_root_matter or same_verified_person_holder):continue
                if not duty['survives_engagement_end_claimed'] and ec.get('engagement_end_at') and \
                   relative(ec.get('engagement_end_at'),later.get('occurred_at'))=='BEFORE':
                    continue
                # Identification of the actual duty holder is a separate question.
                add(earlier,later,'REPORTED_DUTY_CONTINUITY_ACROSS_EVENTS',
                    'DUTY_RULE_HOLDER_DURATION_AND_APPLICATION_UNVERIFIED')
                continuing_duty_inquiries.append({
                    'origin_action_id':earlier['action_id'],'later_action_id':later['action_id'],
                    'duty':deepcopy(duty),'engagement_start_at':ec.get('engagement_start_at'),
                    'engagement_end_at':ec.get('engagement_end_at'),
                    'link_basis':('SAME_ENGAGEMENT' if same_engagement else
                                  'SAME_ORGANIZATION_AND_MATTER' if same_org_matter else
                                  'SAME_ORGANIZATION_ROOT_AND_MATTER' if same_org_root_matter else
                                  'SAME_VERIFIED_PERSON_DUTY_HOLDER_AND_MATTER'),
                    'professional_duty_may_outlast_retainer_without_auto_perpetuity':True,
                    'duty_holder_and_access_to_information_not_presumed':True,
                    'continuity_is_not_criminal_intent':True,
                    'source_refs':sorted(set((earlier.get('evidence_refs') or []) + duty['source_refs']))})
    # One later performance carrier can itself preserve an earlier signed
    # agreement. This is a *recorded* prior-awareness inquiry, not an invented
    # standalone August action or proof that a signature is genuine.
    for a in actions:
        c=a.get('real_world_context') or {}
        date_signed=c.get('contract_signed_at') or c.get('agreement_signed_at')
        if not date_signed or relative(date_signed,a.get('occurred_at'))!='BEFORE':continue
        represented=set(a.get('capacities',{}).values()) | set(a.get('local_capacity_actor_ids',{}).values())
        actors=sorted(set(_signers(a)) & represented)
        if not actors:continue
        knowledge.append({'earlier_action_id':None,'later_action_id':a['action_id'],
            'shared_actor_ids':actors,'relation_key':list(_linkage(a)) if _linkage(a) else None,
            'inference':'PRIOR_RECORDED_CONTRACT_SIGNATURE_REQUIRES_LATER_KNOWLEDGE_REVIEW',
            'specific_nonknowledge_exception':'ONLY_CONCRETE_CONTRARY_FACTS_OR_DEFECTS_REQUIRE_REVIEW',
            'contract_participation_not_automatic_criminal_intent':True,
            'source_refs':list(a.get('evidence_refs') or []),
            'recorded_prior_contract_date':date_signed,'original_signature_source_not_independently_verified':True})
    # An explicit reference survives even without a common agreement key.
    byrecord=defaultdict(list)
    for a in actions:
        byrecord[str(a.get('record_id') or '')].append(a)
    for later in actions:
        before_case=str(later.get('prior_case_id') or '')
        prior_refs=list(later.get('prior_action_refs') or [])
        for ref in prior_refs:
            # An explicit case scope outranks a duplicated record ID. A unique
            # cross-file citation stays in scope; collisions remain unresolved.
            raw=str(ref);specific_case=''
            if '::' in raw:
                specific_case,raw=raw.rsplit('::',1)
            candidates=[a for a in byrecord.get(raw,[]) if a is not later]
            if specific_case:
                candidates=[a for a in candidates if a.get('case_id')==specific_case]
            elif before_case:
                candidates=[a for a in candidates if a.get('case_id')==before_case]
            else:
                local=[a for a in candidates if a.get('case_id')==later.get('case_id')]
                if local:candidates=local
            if len(candidates)==1:
                earlier=candidates[0]
                cross=earlier.get('case_id')!=later.get('case_id')
                kind='EXPLICIT_CROSS_PROCEDURE_SOURCE_REFERENCE' if cross else 'EXPLICIT_FACT_OR_PROCEDURE_REFERENCE'
                add(earlier,later,kind,'SPECIFIC_PRIOR_SOURCE_CITED_CONTENT_AND_INHERITED_RIGHTS_PENDING' if cross else 'REFERENCE_DOCUMENT_EXISTS_CONTENT_PENDING')
                if cross:
                    cross_procedure_inquiries.append({
                        'prior_action_id':earlier['action_id'],'subsequent_action_id':later['action_id'],
                        'from_case_id':earlier.get('case_id'),'to_case_id':later.get('case_id'),
                        'referenced_record_id':raw,
                        'prior_judgment_or_procedure_effect_must_be_checked':True,
                        'underlying_fact_and_existing_knowledge_not_reset':True,
                        'case_link_not_proof_of_misconduct_or_personal_knowledge':True,
                        'source_refs':sorted(set(_source_refs(earlier)+_source_refs(later)))})
            else:
                ambiguous_reference_inquiries.append({
                    'later_action_id':later['action_id'],'referenced_record_id':str(ref),
                    'candidate_action_ids':sorted(a['action_id'] for a in candidates),
                    'reason':'NO_UNIQUE_PRIOR_SOURCE_OR_CONFLICTING_RECORD_IDS',
                    'unmatched_cross_case_reference_remains_investigable':True})
    # If a case explicitly states its earlier case ID, do not require a record
    # number merely to open a procedural-continuity review. An identified
    # matter/asset is required to join the *crime inquiry scope*.
    case_groups=defaultdict(list)
    for act in actions:case_groups[str(act.get('case_id') or '')].append(act)
    case_pairs=set()
    for later in actions:
        cid=str(later.get('prior_case_id') or '')
        for earlier in case_groups.get(cid,[]):
            if earlier is later:continue
            common=_relation_overlap(earlier,later)
            if not common:continue
            pair=(earlier['action_id'],later['action_id'])
            if pair in case_pairs:continue
            case_pairs.add(pair)
            add(earlier,later,'CROSS_PROCEDURE_DECLARED_ORIGIN_SAME_MATTER',
                'REPORTED_PRIOR_CASE_AND_COMMON_FACT_CHECK_ORIGINAL_PROCESS')
            cross_procedure_inquiries.append({
                'prior_action_id':earlier['action_id'],'subsequent_action_id':later['action_id'],
                'from_case_id':earlier.get('case_id'),'to_case_id':later.get('case_id'),
                'shared_relation_keys':[list(k) for k in common],
                'prior_judgment_or_procedure_effect_must_be_checked':True,
                'underlying_fact_and_existing_knowledge_not_reset':True,
                'case_link_not_proof_of_misconduct_or_personal_knowledge':True,
                'source_refs':sorted(set(_source_refs(earlier)+_source_refs(later)))})
    times={r['action_id']:r['recorded_occurrence'] for r in rows}
    # Neither identical dates nor four claimed coincidences prove independent
    # acts. Audit coincident behavior in a common semantic group, then examine
    # repeated decisions/benefits/timing as a pattern, not sum of keywords.
    patterns=[]
    for k,items in groups.items():
        if len(items)<2:continue
        cues=[];seen=set()
        for a in items:
            flag=str(a.get('alleged_abnormality') or (a.get('investigation_seed') or {}).get('reported_abnormality') or '')
            if not flag:continue
            fingerprint=(tuple(sorted(set(a.get('capacities',{}).values()))),a.get('source_root'),a.get('behavior'),flag)
            if fingerprint in seen:continue
            seen.add(fingerprint);cues.append(a['action_id'])
        if cues:patterns.append({'relation_key':list(k),'independently_identified_action_ids':cues,
            'simultaneity_or_repeated_coincidence':'CORRELATED_ANOMALY_REVIEW_OPEN',
            'distinct_conduct_requires_source_audit':True,'not_mathematical_evidence_accumulation':True,
            'does_not_establish_offense_or_joint_intent':True})
    return {'governing_rule':'REAL_WORLD_FACTS_GOVERN_PROCEDURE_AND_LAW_NOT_INVERSE',
        'time_role':'BEFORE_DURING_AFTER_RELATIONS_NOT_CASE_OR_TRANSACTION_PARTITION',
        'source_action_ids':sorted(byid),'fact_context_rows':rows,'fact_context_edges':edges,
        'by_action_edge_ids':{aid:sorted(byaction[aid]) for aid in byid},
        'prior_agreement_knowledge_inquiries':knowledge,'coincidence_pattern_inquiries':patterns,
        'cross_case_professional_conflict_inquiries':cross_case_professional_inquiries,
        'continuing_professional_duty_inquiries':continuing_duty_inquiries,
        'personal_role_change_knowledge_inquiries':personal_history_inquiries,
        'organization_branch_continuity_inquiries':organization_lineage_inquiries,
        'cross_procedure_fact_continuity_inquiries':cross_procedure_inquiries,
        'ambiguous_cross_procedure_source_inquiries':ambiguous_reference_inquiries,
        'unverified_cross_case_identity_inquiries':unverified_identity_inquiries,
        'six_non_reset_gates':{
            'TIME':'DATES_ORDER_EVENTS_ONLY','IDENTITY':'VERIFIED_PERSON_HISTORY_REVIEW',
            'ORGANIZATION':'PARENT_BRANCH_SOURCE_REVIEW','PROCEDURE':'PRIOR_ORIGIN_REVIEW',
            'DUTY':'RULE_SCOPE_DURATION_REVIEW','RESPONSIBILITY':'THREE_DOMAINS_INDEPENDENT_ASSESSMENT'},
        'investigation_incomplete_does_not_cancel_legal_path':True,
        'multiple_relation_keys_same_action_are_preserved':True,
        'retainer_end_is_not_automatic_end_of_all_duties':True,
        'firm_affiliation_not_automatic_personal_criminal_intent':True,
        'signed_contract_and_agreed_start_are_distinct_facts':True,
        'no_automatic_subjective_intent_or_group_liability':True}


def verify(root,graph):
    expected=build(root)
    if graph!=expected:raise AssertionError('0-root real-world fact chronology or relation graph changed, severed or fabricated')
