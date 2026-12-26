"""Independent raw-record trial/procedural-rights audit.

Never use an adjudication's own legitimacy claims as evidence that the procedure
was legal. Specialist passes read the same immutable original record network;
only their findings are merged. Findings are leads, not criminal convictions.
"""
from __future__ import annotations
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'rules' / 'procedural_audit_authorities.json'


def _as_rows(value):
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError('original records and judgment claims must be arrays')
    if any(not isinstance(x, dict) for x in value):
        raise ValueError('record must be an object')
    return deepcopy(value)


def _time(x):
    raw = str(x or '').strip()
    try:
        event=datetime.fromisoformat(raw.replace('Z', '+00:00'))
        if event.tzinfo is not None:
            event=event.astimezone(timezone.utc)
        return (0, event.isoformat())
    except (ValueError, TypeError):
        return (1, raw)


def _origin(r):
    # A declaration that the record is original is not proof of authenticity,
    # but allows a verified transcript / docket extraction to enter the audit.
    # The original carrier is preserved for the ultimate evidentiary decision.
    return (r.get('original_verified') is True and bool(r.get('record_id'))
            and bool(r.get('source_ref') or r.get('original_text') or r.get('file_ref')))


def _id(r):
    return str(r.get('record_id') or r.get('claim_id') or '')


def _key(r):
    return (str(r.get('instance') or 'UNKNOWN'), str(r.get('issue_id') or 'UNKNOWN'),
            str(r.get('exhibit_id') or 'UNKNOWN'))


def _sources(records):
    return {str(x['record_id']): str(x.get('source_root') or x['record_id'])
            for x in records if x.get('record_id')}


def _safe_find(kind, issue, instances, records, *, what='', refs=(), impact='', missing=()):
    return {'finding_type': kind, 'issue_id': issue, 'instances': sorted(str(i) for i in instances),
            'record_refs': sorted(set(str(r) for r in refs if r)), 'legal_duty': what,
            'rights_impact': impact, 'missing': list(missing), 'status': 'PRIMARY_RECORD_INPUT_SUPPORTED_VERIFY_CARRIER' if refs and not missing else 'PENDING_RAW_RECORDS'}


def _judgment_claim_check(data):
    records, claims = data['procedure'], data['claims']
    by = defaultdict(list)
    for p in records:
        if _origin(p): by[_key(p)].append(p)
    rows = []
    for claim in claims:
        ctype = str(claim.get('claim_type') or '')
        if ctype not in ('evidence_examined', 'procedure_legal', 'waiver_valid', 'participation_afforded'):
            continue
        if ctype == 'procedure_legal':
            # A judicial assertion of general procedural legality is not independently probative.
            rows.append(_safe_find('JUDGMENT_CANNOT_SELF_PROVE_LEGALITY', str(claim.get('issue_id') or 'GENERAL'),
                [claim.get('instance') or 'UNKNOWN'], records, what='Independent audit of original procedure and evidence',
                refs=[claim.get('source_ref')], missing=['specific_original_procedure_records'] if not records else []))
            continue
        if ctype == 'evidence_examined':
            same = by.get(_key(claim), [])
            # Explicit affirmative negative in authenticated raw record, not silence.
            neg = [x for x in same if x.get('cross_exam_held') is False and
                   (x.get('cross_exam_status') == 'NOT_ORGANIZED' or x.get('opportunity') is False)]
            if neg:
                rows.append(_safe_find('JUDGMENT_ORIGINAL_CONTRADICTION', str(claim.get('issue_id') or ''),
                    [claim.get('instance')], records, refs=[claim.get('source_ref')]+[_id(x) for x in neg],
                    what='Verify whether principal evidence actually underwent statutory examination',
                    impact='Potential unexamined principal evidence and deprivation of challenge',
                    missing=[]))
            elif not same:
                rows.append(_safe_find('JUDGMENT_CLAIM_NOT_INDEPENDENTLY_VERIFIED', str(claim.get('issue_id') or ''),
                    [claim.get('instance')], records, refs=[claim.get('source_ref')],
                    missing=['original_hearing_records_for_this_exhibit'],
                    what='Retrieve exhibit-specific original hearing and cross-examination record'))
        elif ctype in ('waiver_valid', 'participation_afforded'):
            same = by.get(_key(claim), [])
            false = [x for x in same if x.get('opportunity') is False or x.get('informed_waiver') is False]
            if false:
                rows.append(_safe_find('FORMAL_OPPORTUNITY_CONTRADICTED', str(claim.get('issue_id') or ''),
                    [claim.get('instance')], records, refs=[claim.get('source_ref')]+[_id(x) for x in false],
                    what='Verify actual prior notice, informed choice and realistic exercise of the right',
                    impact='Formal judgment language may mask functional denial'))
    return rows


def _opportunity_check(data):
    records=data['procedure']; out=[]
    for p in records:
        if not _origin(p):
            continue
        if p.get('waiver_recorded') is True and (p.get('opportunity') is False or p.get('informed_waiver') is False):
            out.append(_safe_find('WAIVER_WITHOUT_REAL_OPPORTUNITY', str(p.get('issue_id') or ''),
                [p.get('instance') or 'UNKNOWN'], records, refs=[_id(p)],
                what='Actual prior notice, knowledge of evidence, sufficient response opportunity and voluntary waiver',
                impact='Recorded waiver may not demonstrate lawful relinquishment'))
        if p.get('duty_to_notify') is True and p.get('notified') is False:
            out.append(_safe_find('NOTICE_DUTY_POTENTIALLY_UNFULFILLED', str(p.get('issue_id') or ''),
                [p.get('instance') or 'UNKNOWN'], records, refs=[_id(p)],
                what='Statutory notice and effective party participation', impact='Right to know and participate potentially impaired'))
        if p.get('court_required_collection') is True and p.get('investigation_denied') is True:
            out.append(_safe_find('COURT_COLLECTION_REQUEST_DENIED', str(p.get('issue_id') or ''),
                [p.get('instance') or 'UNKNOWN'], records, refs=[_id(p)],
                what='Verify written request, objective inability, relevance and lawful court collection duty',
                impact='Loss of access to necessary evidence'))
    return out



def _document_marker(row):
    """Retrospective written artifact; never assume a procedural act was performed."""
    kind = str(row.get('record_kind') or row.get('event_type') or '').upper()
    return row.get('is_posthoc_document') is True or kind in {
        'POSTHOC_DOCUMENT', 'SUPPLEMENTAL_DOCUMENT', 'RETROACTIVE_MINUTES',
        'SUPPLEMENTAL_MINUTES', 'BACKDATED_DOCUMENT', 'LATER_SERVICE_RECEIPT',
        'RETROSPECTIVE_PROCEDURE_EXPLANATION'
    }


def _posthoc_check(data):
    """Later paperwork supports proof of earlier irregularity, not its cure."""
    proc=data['procedure']; out=[]
    for doc in proc:
        if not _origin(doc) or not _document_marker(doc):
            continue
        created=doc.get('document_created_at') or doc.get('created_at') or doc.get('occurred_at')
        claimed=doc.get('claimed_procedure_at') or doc.get('described_procedure_at')
        old=[x for x in proc if x is not doc and _origin(x)
             and str(x.get('issue_id') or '') == str(doc.get('issue_id') or '')
             and (not doc.get('exhibit_id') or not x.get('exhibit_id') or
                  str(x.get('exhibit_id'))==str(doc.get('exhibit_id')))
             and (not claimed or _time(x.get('occurred_at')) <= _time(claimed))]
        time_confirmed=bool(created and claimed and _time(created)>_time(claimed))
        explicit_posthoc=doc.get('is_posthoc_document') is True
        if not (time_confirmed or explicit_posthoc):
            continue
        refs=[_id(doc)]+[_id(x) for x in old]
        finding=_safe_find('RETROSPECTIVE_DOCUMENT_AS_DEFECT_EVIDENCE',
            str(doc.get('issue_id') or 'UNKNOWN'),
            [str(doc.get('instance') or 'UNKNOWN')],proc, refs=refs,
            what='Original procedure time, actual act, contemporaneous carrier and later document creation',
            impact='Later paperwork may corroborate missing or irregular original procedure; paper creation is not exercise of the right',
            missing=[] if time_confirmed else ['document_creation_and_claimed_procedure_timestamps'])
        finding.update({'later_document_id':_id(doc), 'prior_original_record_ids':[_id(x) for x in old],
            'later_document_created_at':created, 'claimed_procedure_at':claimed,
            'document_is_evidence_not_cure':True,
            'prior_defect_as_claimant_evidence':'PROOF_PROPOSITION_TO_TEST',
            'proposed_attack': '保全后补文书及形成痕迹，对照原始庭审、送达、质证和权利行使机会；主张原审程序违法及对应救济',
            'procedural_activity_not_proved_by_document':True})
        out.append(finding)
    return out


def _official_conduct_check(data):
    """Linked official conduct supports procedural litigation theory AND an independent liability inquiry."""
    proc=data['procedure']; official=data['official']; results=[]
    for conduct in official:
        if not _origin(conduct):
            continue
        issue=str(conduct.get('issue_id') or '')
        act=str(conduct.get('actor_id') or '')
        if not issue or not act:
            continue
        connected=[p for p in proc if _origin(p) and str(p.get('issue_id') or '')==issue
            and (str(p.get('actor_id') or '')==act or _id(p) in
                 [str(v) for v in conduct.get('linked_original_record_ids', [])])]
        if not connected:
            continue
        candidate = bool(conduct.get('exceeded_authority') or conduct.get('knowingly_false_record')
                         or conduct.get('concealed_procedure') or conduct.get('document_backdated')
                         or conduct.get('alleged_misconduct'))
        if not candidate:
            continue
        row=_safe_find('OFFICIAL_CONDUCT_SUPPORTS_PROCEDURAL_CHALLENGE',issue,
            [x.get('instance') or 'UNKNOWN' for x in connected], proc+official,
            refs=[_id(conduct)]+[_id(x) for x in connected],
            what='Official identity/authority, original conduct, knowledge, rights restriction and causal effects',
            impact='Original official conduct evidence supports procedural objection, reliability challenge and separate investigation')
        row.update({'official_actor_id':act, 'official_record_id':_id(conduct),
            'linked_procedure_record_ids':[_id(x) for x in connected],
            'procedural_proof_value':'LINKED_CONDUCT_EVIDENCE_TO_ASSESS',
            'criminal_status':'UNDETERMINED_NOT_REQUIREMENT_FOR_PROCEDURAL_CLAIM',
            'claimant_attack':'以职权行为原始证据证明程序违法与证据形成异常，同时请求相应程序救济',
            'parallel_responsibility':'同一事实另行审查司法人员职务违法犯罪及组织责任',
            'no_criminal_conviction_precondition_for_other_procedural_grounds':True})
        results.append(row)
    return results


# One actor/choice/event network, shared by the sequence audit and litigation strategy.
# Timelines alone are NOT causal findings; actor identity, sources and action choices
# remain separate, including opposed or incompatible procedural choices.
def normalize_case_family(case):
    """Merge related proceedings for one audit, without merging persons or source roots by name.

    User assertions open investigative paths. Independent originals establish links.
    Identity links require case-specific ID mapping plus verification material.
    """
    working = deepcopy(case)
    family = case.get('case_family') or {}
    if not isinstance(family, dict):
        raise ValueError('case_family must be a structured object')
    members = family.get('cases') or case.get('related_cases') or []
    auto_found=[]
    if not members:
        # Metadata-only docket discovery; a co-mentioned number proves neither
        # same transaction nor a ruling's correctness. No judgment is parsed for merits.
        docket_regex=re.compile(r'[（(]20\d{2}[）)][\u4e00-\u9fff0-9]{1,12}(?:民初|民终|刑初|刑终|行初|行终|执|法赔)\d{1,8}号?')
        carriers=(case.get('documents') or [])+(case.get('case_documents') or [])
        for row in carriers:
            if not isinstance(row,dict):continue
            carrier_ref=str(row.get('doc_id') or row.get('source_ref') or row.get('file_id') or '')
            discovered=set()
            for key in ('case_id','docket_number','parent_case_id','appeal_case_id'):
                if row.get(key):discovered.add(str(row[key]))
            for key in ('title','file_name','name','original_text','text','body'):
                raw=row.get(key)
                if isinstance(raw,str):discovered.update(docket_regex.findall(raw[:200000]))
            for case_id in sorted(discovered):auto_found.append({'case_id':case_id,'source_ref':carrier_ref})
        seen_auto={}
        for entry in auto_found:
            seen_auto.setdefault(entry['case_id'],set()).add(entry['source_ref'])
        if len(seen_auto)>=2:
            members=[{'case_id':cid,'discovery_evidence_refs':sorted(refs)}
                     for cid,refs in sorted(seen_auto.items())]
    if not isinstance(members, list) or any(not isinstance(x, dict) for x in members):
        raise ValueError('case_family.cases must be objects')
    case_ids = [str(m.get('case_id') or '') for m in members]
    if any(not c for c in case_ids) or len(set(case_ids)) != len(case_ids):
        raise ValueError('each linked proceeding must have a unique case_id')
    project = str(family.get('project_id') or family.get('transaction_id') or 'PROJECT_ORIGIN_PENDING')
    link_sources = list(family.get('origin_evidence_refs') or [])
    asserted = bool(family.get('asserted_same_transaction') or family.get('transaction_id') or family.get('project_id'))
    verified = bool(family.get('origin_verified') is True and link_sources)
    links = family.get('identity_links') or []
    if not isinstance(links,list):raise ValueError('identity_links must be an array')
    actors = working.get('actors') or {}
    if isinstance(actors,list):actors={str(a.get('actor_id') or a.get('id')):a for a in actors if isinstance(a,dict)}
    if not isinstance(actors,dict):raise ValueError('actors must be an object or array')
    actors=deepcopy(actors)
    actor_mapping={}
    candidate_person_links=[]
    for link in links:
        mapping=link.get('case_actor_ids') or {}
        if not isinstance(mapping,dict):raise ValueError('case_actor_ids must be object')
        canonical=str(link.get('canonical_actor_id') or '')
        if link.get('identity_verified') is True and link.get('identity_evidence_refs') and canonical:
            for cid,local_id in mapping.items():
                old=(str(cid),str(local_id))
                if old in actor_mapping and actor_mapping[old]!=canonical:
                    raise ValueError('one person linked to two verified identities')
                actor_mapping[old]=canonical
        else:
            candidate_person_links.append({'case_actor_ids':deepcopy(mapping),
                'identity_status':'PENDING_INDEPENDENT_IDENTITY_PROOF',
                'sources_to_verify':list(link.get('identity_evidence_refs') or [])})
    cols=('events','original_procedure_records','original_evidence_records',
          'original_official_conduct_records','party_procedural_choices',
          'procedural_choice_records','judgment_claims')
    trace={k:[] for k in cols}
    matrix=[]
    refs_by_case={}
    actor_roles={}
    for member in members:
        cid=str(member['case_id']);local_actors=member.get('actors') or {}
        if isinstance(local_actors,list):local_actors={str(a.get('actor_id') or a.get('id')):a for a in local_actors if isinstance(a,dict)}
        if not isinstance(local_actors,dict):raise ValueError('case actors must be objects')
        aliases={}
        for aid,a in local_actors.items():
            if not isinstance(a,dict):continue
            canon=actor_mapping.get((cid,str(aid)),cid+'::'+str(aid))
            aliases[str(aid)]=canon
            current=actors.get(canon)
            if current and current.get('identity_evidence_refs') and a.get('identity_evidence_refs') and current.get('full_name')!=a.get('full_name'):
                raise ValueError('conflicting verified actor identities')
            actors.setdefault(canon,{**deepcopy(a),'actor_id':canon,'case_origin_ids':[cid]})
            actor_roles.setdefault(canon,[]).append({'case_id':cid,'role':a.get('role') or a.get('party_role'),
                  'side':a.get('side') or a.get('party_side'),'identity_verified':(cid,str(aid)) in actor_mapping})
        def actor_id(x):
            if x is None:return None
            x=str(x)
            return aliases.get(x,actor_mapping.get((cid,x),cid+'::'+x))
        case_refs=set()
        for col in cols:
            for obj in member.get(col) or []:
                if not isinstance(obj,dict):raise ValueError('case rows must be objects')
                row=deepcopy(obj);row['case_id']=cid
                if col=='events':
                    rid=str(row.get('id') or row.get('event_id') or '')
                    if not rid:raise ValueError('case event ID required')
                    row['original_event_id']=rid
                    row['id']=cid+'::'+rid
                else:
                    rid=str(row.get('record_id') or row.get('claim_id') or '')
                    if not rid:raise ValueError('case record ID required')
                    row['original_record_id']=rid
                    if col=='judgment_claims':row['claim_id']=cid+'::'+rid
                    else:row['record_id']=cid+'::'+rid
                    if row.get('event_id') and '::' not in str(row['event_id']):row['event_id']=cid+'::'+str(row['event_id'])
                    for key in ('responds_to_record_id','reply_to'):
                        if row.get(key) and isinstance(row[key],str) and '::' not in row[key]:
                            row[key]=cid+'::'+row[key]
                    if row.get('connects_to') and isinstance(row['connects_to'],list):
                        row['connects_to']=[cid+'::'+str(z) if '::' not in str(z) else str(z) for z in row['connects_to']]
                if not row.get('party_side') and row.get('actor_id') and str(row['actor_id']) in local_actors:
                    origin_actor=local_actors[str(row['actor_id'])]
                    if isinstance(origin_actor,dict):
                        row['party_side']=origin_actor.get('side') or origin_actor.get('party_side')
                        row.setdefault('actor_role',origin_actor.get('role') or origin_actor.get('party_role'))
                for key in ('actor_id','decision_actor_id','implementing_actor_id','reviewing_actor_id','supervising_actor_id','responds_to_actor_id'):
                    if row.get(key):row[key]=actor_id(row[key])
                if row.get('actor') and str(row['actor']) in aliases:row['actor']=aliases[str(row['actor'])]
                # Source roots are never namespaced: identical original carriers must remain detectable.
                for key in ('source_ref','file_ref','source_root'):
                    if row.get(key):case_refs.add(str(row[key]))
                trace[col].append(row)
        refs_by_case[cid]=sorted(case_refs)
        matrix.append({'case_id':cid,'parent_case_id':member.get('parent_case_id'),
              'review_case_id':member.get('appeal_case_id') or member.get('review_case_id'),
              'procedural_role':member.get('procedural_role'),'court':member.get('court'),
              'case_type':member.get('case_type'),'claims_direction':member.get('claims_direction'),
              'actors':sorted(set(aliases.values())),'record_count':sum(len(member.get(c) or []) for c in cols),
              'verified_source_roots':sorted(case_refs)})
    for col in cols:
        working[col]=_as_rows(working.get(col))+trace[col]
    working['actors']=actors
    basis=[{'from_case_id':str(m['case_id']),'to_case_id':str(m.get('parent_case_id') or ''),
            'link_type':'DECLARED_INSTANCE_OR_ORIGIN_NEEDS_OFFICIAL_DOCKET'}
           for m in members if m.get('parent_case_id')]
    # These are source-reported procedural relations, not a declaration
    # of common transaction or legal identity. Recheck exact source anchors
    # against the registered full text; unbound/forged metadata cannot link.
    reported_links=[];pending_reported_links=[];other_pending_links=[]
    corpus=case.get('_machine_context_corpus') or {}
    if corpus.get('search_open') and family.get('source_reported_procedural_links'):
        import documentary_source_conduction as ds
        for rel in family['source_reported_procedural_links']:
            if not isinstance(rel,dict) or not ds.checked_anchor(corpus,rel.get('source_anchor') or {}):continue
            if rel.get('from_case_id')==rel.get('to_case_id'):continue
            if rel.get('actual_link_or_legal_effect_not_adjudicated') is not True:continue
            # Verify link predicate against immutable source text, not just a
            # caller-supplied label pointing to any valid in-corpus span.
            source=next((x for x in corpus['sources'] if x['doc_id']==rel['source_anchor']['doc_id']),None)
            if source is None or rel.get('to_case_id')!=source.get('case_id'):continue
            if (rel.get('source_voice')!='COURT_DOCUMENT_REPORT_NOT_ADJUDICATED_FACT' or
                rel.get('source_status') not in {
                    'OPERATIVE_TEXT_REPORTED_NOT_EFFECT_OR_AUTHENTICITY',
                    'SOURCE_REPORTED_PROCEDURAL_SUCCESSION',
                    'SOURCE_REPORTED_SCOPE_LINK_NOT_PROOF_OF_IDENTICAL_TRANSACTION'}):
                pending=(pending_reported_links if rel.get('source_status')=='PARTY_REPORTED_RELATION_PENDING_CORROBORATION'
                         else other_pending_links)
                pending.append(deepcopy(rel));continue
            reported_links.append(deepcopy(rel))
    basis.extend(reported_links)
    all_ids=list(case_ids)
    for rel in reported_links:
        for cid in (rel['from_case_id'],rel['to_case_id']):
            if cid not in all_ids:all_ids.append(cid)
    for m in members:
        for candidate in (m.get('parent_case_id'), m.get('appeal_case_id')):
            if candidate and str(candidate) not in all_ids:all_ids.append(str(candidate))
    family_report={'project_id':project,'case_ids':case_ids,'all_linked_case_ids':all_ids,
          'unloaded_connected_case_ids':[cid for cid in all_ids if cid not in case_ids],
          'required_origin_case_ids':[str(m['parent_case_id']) for m in members if m.get('parent_case_id')],
          'origin_primary_record_gaps':[str(m['parent_case_id']) for m in members if m.get('parent_case_id') and str(m['parent_case_id']) not in case_ids],
          'chronology_first_before_judgment_issues':True,
          'case_matrix':matrix,
          'origin_status':'ORIGINALS_VERIFIED_LINK_CANDIDATE' if verified else
               'USER_ASSERTED_OR_LINK_PENDING' if asserted else 'UNLINKED_REVIEW_PENDING',
          'origin_evidence_refs':link_sources,'auto_discovered_case_refs':auto_found,
          'shared_origin_is_not_judicial_finding':True,
          'proceeding_links':basis,'source_reported_procedure_relation_count':len(reported_links),'party_reported_scope_relations_pending':pending_reported_links,
          'nonoperative_scope_relations_pending':other_pending_links,'cross_case_identity_links':deepcopy(links),
          'unverified_person_similarity_candidates':candidate_person_links,
          'actor_role_transitions':actor_roles,'case_original_refs':refs_by_case,
          'user_goal_unmodified':case.get('claim') or case.get('protected_goal'),
          'chronology_policy':'events sorted by occurrence, never by docket or document order'}
    return working,family_report


def _system_foundation(case, data):
    """Review tribunal/office power and each procedural stage BEFORE framed issues or judgments.
    Missing documents are actionable audit gaps, not proven unlawful conduct.
    """
    family=case.get('_case_family_network') or {}
    case_ids=family.get('all_linked_case_ids') or [str(case.get('case_id') or 'CASE_ID_PENDING')]
    checklist=(
       ('JURISDICTION','管辖及立案', '人民法院组织法、相应诉讼法'),
       ('TRIBUNAL_COMPOSITION','审判组织、分案及回避', '人民法院组织法、法官法、相应诉讼法'),
       ('PARTY_REPRESENTATION','双方诉讼地位、代理资格及具体授权', '民事诉讼法第六十一、六十二条（民事案件）'),
       ('SERVICE_AND_NOTICE','实际送达、通知、参与机会', '相应程序法及有效司法解释'),
       ('EVIDENCE_AND_EXAMINATION','原始提交、证据交换、举证质证及调取', '相应程序法及证据规则'),
       ('HEARING_AND_RECORD','庭审决定、实际进行、记录与音视频', '相应程序法及法庭规则'),
       ('JUDGMENT_AND_REVIEW','裁判制作、送达、后审救济与程序补行', '相应程序法及审判监督规则'),
       ('SUPERVISION','监督职权、审判人员履职及程序纠错', '人民法院组织法、法官法、检察监督相关规范'))
    registry=json.loads((ROOT/'rules/judicial_institution_foundation.json').read_text(encoding='utf-8'))
    rows=[]
    base=data['procedure']+data['official']+data['choices']+data['case_events']
    for cid in case_ids:
        for category,subject,law in checklist:
            found=[r for r in base if str(r.get('case_id') or (cid if len(case_ids)==1 else ''))==cid and
                    str(r.get('foundation_category') or '').upper()==category]
            rows.append({'case_id':cid,'category':category,'review_subject':subject,
               'applicable_law_to_verify':law,
               'organization_law_sources':deepcopy(registry['institutions']['COURT']['sources']),
               'related_authority_families':{k:[x['law'] for x in v['sources']]
                   for k,v in registry['institutions'].items()},
               'original_record_ids':[_id(r) for r in found],
               'actor_ids':[str(r.get('actor_id') or r.get('decision_actor_id')) for r in found if r.get('actor_id') or r.get('decision_actor_id')],
               'state':'ORIGINAL_INPUT_AVAILABLE_VERIFY_AUTHENTICITY' if found else 'RECORD_NOT_PROVIDED_NOT_PROOF_OF_WRONG',
               'claimant_action':'调取该程序环节原始卷证、人员分工、授权凭证、平台操作日志，核对具体行为与行权效果',
               'no_merits_or_judgment_legitimacy_assumed':True})
    # Office-level institutional law is routed by actor, not just listed in a catalog.
    # A job title is an investigative trigger, not independent proof of appointment.
    raw_actors=case.get('actors') or {}
    if isinstance(raw_actors,list):
        raw_actors={str(a.get('actor_id') or a.get('id')):a for a in raw_actors if isinstance(a,dict)}
    power_catalog=[]
    for aid,actor in raw_actors.items():
        if not isinstance(actor,dict):continue
        sector=str(actor.get('institution_type') or actor.get('organization_type') or actor.get('sector') or '').strip().upper()
        office=str(actor.get('institution') or actor.get('organization') or '')
        role=str(actor.get('role') or actor.get('position') or '')
        kinds=[]
        if sector in ('COURT','JUDICIAL','TRIBUNAL') or any(q in role for q in ('法官','审判员','书记员','审判长')):
            kinds.append('COURT')
        if sector in ('PROCURATORATE','PROSECUTOR') or any(q in role for q in ('检察官','检察员')):
            kinds.append('PROCURATORATE')
        if sector in ('PUBLIC_SECURITY','POLICE') or ('警察' in role or '民警' in role):
            kinds.append('PUBLIC_SECURITY')
        if sector in ('GOVERNMENT','ADMINISTRATIVE','PUBLIC_OFFICE'):
            kinds.append('GOVERNMENT')
        if not kinds:continue
        original_actions=[r for r in base if str(aid) in
            {str(r.get(k) or '') for k in ('actor_id','decision_actor_id','implementing_actor_id','reviewing_actor_id','supervising_actor_id')}]
        for kind in kinds:
            power_catalog.append({'actor_id':str(aid),'institution_class':kind,'recorded_office':office,
               'recorded_position':role,'source_role_classification':'JOB_OR_OFFICE_CANDIDATE_VERIFY_STATUS',
               'case_ids':sorted(set(str(r.get('case_id')) for r in original_actions if r.get('case_id'))),
               'original_action_ids':[_id(r) for r in original_actions],
               'legal_source_candidates':deepcopy(registry['institutions'][kind]['sources']),
               'duty_questions':deepcopy(registry['institutions'][kind]['duty_questions']),
               'authority_version_and_time_to_verify':True,
               'authority_established':bool(actor.get('office_authority_verified') and actor.get('authority_source_ref')),
               'request':'核对任职授权、行为时职责法源、实际决定和执行记录及依法可请求的程序救济',
               'personal_wrongdoing_not_assumed_from_title':True})
    return {'review_first':True,'case_ids':case_ids,'nodes':rows,
      'actor_power_catalog':power_catalog,
      'required_originals_per_case':len(checklist),
      'unloaded_linked_case_ids':list(family.get('unloaded_connected_case_ids') or []),
      'law_source_candidates_not_auto_findings':True,
      'order':['constitutional_allocation_of_state_powers','court_organization_and_judge_legal_duties',
           'civil_criminal_administrative_procedure_by_case_kind','competent_actor_and_appointment',
           'original_procedural_events','party_opportunities','evidence_and_record_carriers',
           'subsequent_review_and_relief','judgment_reasoning_later']}


def _actor_behavior_network(case, data):
    parties = case.get('actors') or {}
    parties = ({str(k): v for k,v in parties.items() if isinstance(v,dict)}
               if isinstance(parties,dict) else
               {str(v.get('actor_id') or v.get('id')):v for v in parties if isinstance(v,dict)}
               if isinstance(parties,list) else {})
    claimant_id = str(case.get('claimant_actor_id') or case.get('client_actor_id') or '')
    def ref_list(value):
        return [str(x) for x in (value if isinstance(value,list) else [value] if value else []) if x]
    def side_of(row, aid):
        actor = parties.get(aid) or {}
        raw=str(row.get('party_side') or row.get('side') or actor.get('party_side') or actor.get('side') or '').strip().upper()
        labels={'CLAIMANT':'CLAIMANT','己方':'CLAIMANT','我方':'CLAIMANT','APPLICANT':'CLAIMANT',
                'OPPONENT':'OPPONENT','对方':'OPPONENT','ADVERSE':'OPPONENT',
                'COURT':'COURT','法院':'COURT','TRIBUNAL':'COURT',
                'PROSECUTION':'PROSECUTION','公诉机关':'PROSECUTION',
                'POLICE':'POLICE','公安':'POLICE','GOVERNMENT':'GOVERNMENT','政府':'GOVERNMENT'}
        if raw in labels:return labels[raw]
        if aid and aid==claimant_id:return 'CLAIMANT'
        # Infer only an auditable candidate side from the user's precise
        # procedural role, never from a person's name or an office label.
        role=str(row.get('party_role') or actor.get('party_role') or actor.get('role') or '')
        claimant_role=str(case.get('procedural_identity') or case.get('litigation_role') or '')
        opposites={'原告':('被告','被上诉人'), '被告':('原告','公诉人'),
                   '申请人':('被申请人',),'上诉人':('被上诉人',),
                   '控告人':('被控告人',),'被害人':('被告人',)}
        if claimant_role and role==claimant_role:return 'CLAIMANT'
        if role in opposites.get(claimant_role,()):return 'OPPONENT'
        if any(x in role for x in ('审判长','审判员','法官','书记员')):return 'COURT'
        sector=str(row.get('institution_type') or actor.get('institution_type') or '').upper()
        if sector in ('COURT','JUDICIAL','TRIBUNAL'):return 'COURT'
        return 'SIDE_UNVERIFIED'
    containers=(('PROCEDURE',data['procedure']),('OFFICIAL',data['official']),
                ('PARTY_CHOICE',data['choices']),('CASE_EVENT',data['case_events']))
    nodes=[]
    for carrier,records in containers:
        for row in records:
            rid=_id(row)
            aid=str(row.get('actor_id') or row.get('decision_actor_id') or row.get('implementing_actor_id') or '').strip()
            if not aid:aid='UNRESOLVED_ACTOR:'+rid
            inferred=str(row.get('chosen_procedure') or row.get('procedural_choice') or
                         row.get('selected_option') or row.get('choice') or '')
            # An event_type is a recorded act, not automatically a voluntary selection.
            actual_act=str(row.get('event_type') or row.get('action') or row.get('actual_behavior') or '')
            selected=inferred or ('ACT_PERFORMED:'+actual_act if _origin(row) and actual_act and not _document_marker(row)
                                  else 'CHOICE_NOT_RECORDED')
            known=_origin(row)
            capacities=[]
            for field,capacity in (('actor_id','ACTOR'),('decision_actor_id','DECISION_MAKER'),
                                   ('implementing_actor_id','IMPLEMENTER'),('reviewing_actor_id','REVIEWER'),
                                   ('supervising_actor_id','SUPERVISOR')):
                if row.get(field) and (str(row[field]),capacity) not in {(v['actor_id'],v['capacity']) for v in capacities}:
                    capacities.append({'actor_id':str(row[field]),'capacity':capacity,
                                       'person_identity_pending_verification':True})
            n={'node_id':rid,'carrier':carrier,'case_id':str(row.get('case_id') or case.get('case_id') or 'CASE_ID_PENDING'), 'actor_id':aid,'actor_identity_verified':not aid.startswith('UNRESOLVED_ACTOR:'),
               'actor_capacity_links':capacities,
               'record_author_not_presumed_perpetrator':True,
               'writer_actor_id':row.get('record_author_actor_id') or row.get('record_author'),
               'actor_role':row.get('actor_role') or row.get('position') or (parties.get(aid) or {}).get('role'),
               'party_side':side_of(row,aid),'issue_id':str(row.get('issue_id') or 'ISSUE_UNSPECIFIED'),
               'case_event_id':str(row.get('event_id') or '') or None,
               'instance':str(row.get('instance') or 'UNKNOWN'),
               'occurred_at':row.get('occurred_at'),'document_created_at':row.get('document_created_at') or row.get('created_at'),
               'exhibit_id':row.get('exhibit_id'), 'selected_choice':selected,
               'available_choices':ref_list(row.get('available_choices') or row.get('available_options')),
               'actual_behavior':actual_act,'procedural_effect':row.get('procedure_effect'),
               'right_outcome':row.get('rights_outcome') or row.get('right_outcome'),
               'practical_participation_lost':row.get('participation_lost'),
               'rights_target':str(row.get('rights_target') or ''),'opportunity':row.get('opportunity'),
               'party_effective_participation':row.get('party_effective_participation'),
               'formally_regular':row.get('formally_regular'),
               'role_legal_power_to_verify':row.get('authority_basis') or row.get('duty_basis'),
               'source_ref':row.get('source_ref') or row.get('file_ref'),
               'source_root':str(row.get('source_root') or 'SOURCE_ROOT_PENDING:'+rid),
               'source_root_independently_identified':bool(row.get('source_root')),
               'original_verified':known,'evidentiary_status':('PRIMARY_RECORD_INPUT_CARRIER_VERIFY' if known else 'UNVERIFIED_CHOICE_NOT_FACT'),
               'posthoc_document_not_act':_document_marker(row),
               'explicit_prior_ids':list(dict.fromkeys(ref_list(row.get('connects_to'))+
                   ref_list(row.get('responds_to_record_id'))+ref_list(row.get('reply_to'))+
                   ref_list(row.get('linked_original_record_ids')))),
               'coordination_indicator':row.get('coordination_indicator'),
               'opponent_response_actor_id':row.get('responds_to_actor_id'),
               'claimed_legal_effect':row.get('claimed_legal_effect'),
               'actual_effect_source_pending':not bool(row.get('actual_effect_verified')),
               'original_description':row.get('original_text') or row.get('description')}
            nodes.append(n)
    nodes.sort(key=lambda n:(_time(n['occurred_at']),n['node_id']))
    if len({n['node_id'] for n in nodes})!=len(nodes):
        raise ValueError('duplicate procedural behavior record IDs')
    index={n['node_id']:n for n in nodes}
    by_actor=defaultdict(list);by_issue=defaultdict(list)
    for n in nodes:
        responsible={n['actor_id']}
        responsible.update(part['actor_id'] for part in n['actor_capacity_links'])
        for aid in responsible:
            by_actor[aid].append(n)
        by_issue[n['issue_id']].append(n)
    edges=[];unique=set();unresolved=[]
    def edge(first,second,kind,evidence=False):
        if first==second:return
        key=(first,second,kind)
        if key in unique:return
        unique.add(key)
        edges.append({'from_record_id':first,'to_record_id':second,'type':kind,
                      'explicit_link_recorded':evidence,
                      'causation_established':False,'chronology_only':not evidence})
    for n in nodes:
        for prev in n['explicit_prior_ids']:
            if prev in index:edge(prev,n['node_id'],'RECORDED_RESPONSE_OR_CONNECTION',True)
            else:unresolved.append({'node_id':n['node_id'],'missing_link_id':prev,'reason':'REFERENCED_ORIGINAL_NOT_IN_CASE'})
    for aid,events in by_actor.items():
        if aid.startswith('UNRESOLVED_ACTOR:'):continue
        for before,after in zip(events,events[1:]):
            edge(before['node_id'],after['node_id'],'SAME_PERSON_CONTINUITY')
    for issue,events in by_issue.items():
        for before,after in zip(events,events[1:]):
            if before['actor_id']!=after['actor_id']:
                edge(before['node_id'],after['node_id'],'DIFFERENT_ACTORS_SAME_ISSUE_SEQUENCE')
    def practical_restriction(n):
        return bool(n['procedural_effect'] in ('RESTRICT','OBSTRUCT','EXCLUDE','DENY') or
                    n['opportunity'] is False or n['party_effective_participation'] is False or
                    n['practical_participation_lost'] is True or
                    n['right_outcome'] in ('NOT_HEARD','NOT_EXAMINED','DENIED','LOST_RIGHT','PARTICIPATION_BLOCKED'))
    # A complete party choice matrix is kept even if neither party submitted a verified choice.
    matrix=[];findings=[];chains=[]
    for issue,events in by_issue.items():
        sides={side:[{'record_id':n['node_id'],'actor_id':n['actor_id'],
                      'selected_choice':n['selected_choice'],'actual_behavior':n['actual_behavior'],
                      'procedural_effect':n['procedural_effect'],'source_status':n['evidentiary_status']}
                      for n in events if n['party_side']==side]
               for side in ('CLAIMANT','OPPONENT','COURT','PROSECUTION','POLICE','GOVERNMENT','SIDE_UNVERIFIED')}
        matrix.append({'issue_id':issue,'competing_side_choices':sides,
                       'missing_competing_side_sources':[x for x in ('CLAIMANT','OPPONENT') if not sides[x]],
                       'none_of_the_missing_choices_are_invented':True})
        verified=[n for n in events if n['original_verified'] and not n['posthoc_document_not_act']]
        opposing={n['party_side'] for n in verified if n['party_side'] in ('CLAIMANT','OPPONENT')}
        authority=any(n['party_side'] in ('COURT','PROSECUTION','POLICE','GOVERNMENT') for n in verified)
        restriction=any(practical_restriction(n) for n in verified)
        explicit=any(x['type']=='RECORDED_RESPONSE_OR_CONNECTION' and
                      x['from_record_id'] in {n['node_id'] for n in verified} and
                      x['to_record_id'] in {n['node_id'] for n in verified} for x in edges)
        linked=(len(verified)>=3 and (len(opposing)==2 or (opposing and authority)) and restriction
                and (explicit or bool({n['rights_target'] for n in verified if n['rights_target']})))
        if not linked:continue
        refs=[n['node_id'] for n in verified]
        chain={'issue_id':issue,'record_ids':refs,'actor_ids':list(dict.fromkeys(n['actor_id'] for n in verified)),
               'actor_roles':[{'actor_id':n['actor_id'],'role':n['actor_role'],'party_side':n['party_side']}
                              for n in verified],
               'event_to_actor_to_choice_to_effect':[{'record_id':n['node_id'],'occurred_at':n['occurred_at'],
                    'actor_id':n['actor_id'],'side':n['party_side'],'choice':n['selected_choice'],
                    'actual_behavior':n['actual_behavior'],'effect':n['procedural_effect'],
                    'source_root':n['source_root']} for n in verified],
               'source_independent_roots':len({n['source_root'] for n in verified if n['source_root_independently_identified']}),
            'missing_source_root_records':[n['node_id'] for n in verified if not n['source_root_independently_identified']],
               'opponent_choices_checked':bool(sides['OPPONENT']),
               'claimant_choices_checked':bool(sides['CLAIMANT']),
               'causal_interpretation':'EVIDENCE_CANDIDATE_FOR_RECONSTRUCTION_NOT_PROVEN_CONSPIRACY',
               'sequential_formal_regular':all(n['formally_regular'] is True for n in verified)}
        chains.append(chain)
        finding=_safe_find('ACTOR_LINKED_ADVERSARIAL_PROCEDURE_CHAIN',issue,
                {n['instance'] for n in verified},data['procedure'],refs=refs,
                what='Examine both parties procedural choices, each official duty and named actor conduct across records',
                impact='Sequence of choices and rulings may restrict practical party rights or contaminate evidentiary basis')
        finding.update({'actor_ids':chain['actor_ids'],'ordered_personal_actions':chain['event_to_actor_to_choice_to_effect'],
                        'competing_choices':sides,'same_actor_and_different_actor_links':True,
                        'actor_identity_and_authority_need_originals':True,
                        'intended_attack':'以己方申请、对方选择、承办人裁决及后续行为的连续证据，分别主张程序违法、救济及归责',
                        'not_a_criminal_finding':True})
        findings.append(finding)
    # Same person's conduct across different issue labels or instances must not vanish.
    actor_patterns=[]
    for aid,events in by_actor.items():
        # Exact person's active participation includes decision/implementation/review
        # even where an institution is recorded as the nominal primary actor.
        verified=[n for n in events if n['original_verified'] and not n['posthoc_document_not_act']]
        if aid.startswith('UNRESOLVED_ACTOR:') or len(verified)<2 or len({n['issue_id'] for n in verified})<2:
            continue
        restriction=any(practical_restriction(n) for n in verified)
        targets={n['rights_target'] for n in verified if n['rights_target']}
        connected=any(bool({a['node_id'] for a in verified}&set(n['explicit_prior_ids'])) for n in verified)
        if not (restriction and (len(targets)==1 and targets or connected)):
            continue
        refs=[n['node_id'] for n in verified]
        actor_patterns.append({'actor_id':aid,'record_ids':refs,'issues':sorted({n['issue_id'] for n in verified}),
            'instances':sorted({n['instance'] for n in verified}), 'shared_rights_target':sorted(targets),
            'continuity_is_not_automatic_intent':True})
        f=_safe_find('PERSON_CROSS_ISSUE_PROCEDURAL_CONTINUITY',
            '+'.join(sorted({n['issue_id'] for n in verified})),
            {n['instance'] for n in verified},data['procedure'],refs=refs,
            what='Actor by name/ID, position and actual tenure, across issue labels and instance transitions',
            impact='Repeated actions by same identified person may jointly affect one litigant right')
        f.update({'actor_ids':[aid],'ordered_personal_actions':[
            {'record_id':n['node_id'],'issue_id':n['issue_id'],'actor_id':aid,'occurred_at':n['occurred_at'],
             'choice':n['selected_choice'],'actual_behavior':n['actual_behavior'],
             'effect':n['procedural_effect']} for n in verified],
            'intended_attack':'以同人跨节点连续行为检验权利实际受限的形成与后果，提出原卷调取及对应程序救济',
            'not_a_criminal_finding':True})
        findings.append(f)
    for n in nodes:
        if (not n['actor_identity_verified'] and n['original_verified'] and
            n['procedural_effect'] in ('RESTRICT','OBSTRUCT','EXCLUDE','DENY')):
            f=_safe_find('RESTRICTIVE_PROCEDURE_ACTOR_UNIDENTIFIED',n['issue_id'],
              [n['instance']],data['procedure'],refs=[n['node_id']],
              what='Identify actual deciding and implementing person, post, competence, instructions and dated original records',
              impact='Personal act not reconstructed; responsibility may not be assigned or closed')
            f.update({'actor_ids':[], 'unknown_actor_record_id':n['node_id'],
                      'intended_attack':'请求调取审判/办案人员分工、审批流、操作日志及原始决定，锁定行为人和单位责任',
                      'not_a_criminal_finding':True})
            findings.append(f)
    # Cross-case origin is audited separately from per-issue findings: a matter is not
    # divided simply because a second docket or reversed claim direction exists.
    family=case.get('_case_family_network') or {}
    family_ids=set(family.get('case_ids') or [])
    cross_project=[];case_sides=[]
    if len(family_ids)>1:
        for cid in sorted(family_ids):
            selected=[n for n in nodes if n['case_id']==cid]
            case_sides.append({'case_id':cid,'choices_by_side':{
                side:[{'actor_id':n['actor_id'],'record_id':n['node_id'],
                       'choice':n['selected_choice'],'effect':n['procedural_effect']}
                      for n in selected if n['party_side']==side]
                for side in ('CLAIMANT','OPPONENT','COURT','SIDE_UNVERIFIED')},
                'missing_raw_choices':[side for side in ('CLAIMANT','OPPONENT')
                     if not any(n['party_side']==side for n in selected)]})
        for aid,actions in by_actor.items():
            cids={n['case_id'] for n in actions}&family_ids
            if len(cids)<2 or aid.startswith('UNRESOLVED_ACTOR:'):continue
            # Verified actor-link records are needed before asserting identity;
            # different case-local actors never merge just because of a common name.
            shared=[n for n in actions if n['case_id'] in family_ids]
            record_ids=[n['node_id'] for n in shared]
            cross_project.append({'actor_id':aid,'case_ids':sorted(cids),
                'record_ids':record_ids,'choices':[n['selected_choice'] for n in shared],
                'source_roots':list(dict.fromkeys(n['source_root'] for n in shared)),
                'identity_derived_only_from_explicit_verified_cross_case_links':True,
                'conspiracy_or_unlawfulness_not_presumed':True})
            f=_safe_find('CROSS_CASE_SHARED_ACTOR_PROCEDURAL_SELECTION',
                'PROJECT_ORIGIN:'+str(family.get('project_id') or 'PENDING'),
                {n['instance'] for n in shared},data['procedure'],refs=record_ids,
                what='Reconstruct one named actor duties, attorney authority, litigant choices and actual conduct across all linked proceedings before reviewing judgment merits',
                impact='Compare how sequential selections in related suits affected party participation, proof and reciprocal judgments')
            f.update({'actor_ids':[aid],'ordered_personal_actions':[
                {'record_id':n['node_id'],'case_id':n['case_id'],'occurred_at':n['occurred_at'],
                 'choice':n['selected_choice'],'actual_behavior':n['actual_behavior'],
                 'effect':n['procedural_effect']} for n in shared],
                 'case_ids':sorted(cids),'origin_status':family.get('origin_status'),
                 'intended_attack':'按同一项目贯通双方诉讼选择、代理权、举证与法院裁决，回查原卷，分别主张程序救济、证据反驳及责任',
                 'not_a_criminal_finding':True})
            findings.append(f)
        all_refs=[n['node_id'] for n in nodes if n['case_id'] in family_ids]
        # Even if matching named actors are still unproved, protect the user's
        # cross-case investigation path as a concrete procedural-right candidate.
        f=_safe_find('COMMON_ORIGIN_MULTICASE_FOUNDATION_REVIEW',
                 'PROJECT_ORIGIN:'+str(family.get('project_id') or 'PENDING'),
                 {n['instance'] for n in nodes if n['case_id'] in family_ids},data['procedure'],refs=all_refs,
                 what='Verify same contract/property/source parties and bidirectional claims, agency, panels, raw evidence and judgment dependence before isolated issue sorting',
                 impact='Related-case procedural choices and evidence findings may bear on each other; original docket/evidence inspection required')
        f.update({'actor_ids':[x['actor_id'] for x in cross_project],
             'case_ids':sorted(family_ids),'origin_status':family.get('origin_status'),
             'ordered_personal_actions':[],
             'intended_attack':'先调取关联各案正副卷、双方授权、庭审记录、证据目录与裁判形成记录，按实际发生时间联立再审与检察监督请求',
             'not_a_criminal_finding':True})
        findings.append(f)
    # Apply professional-knowledge / intent PRIOR to remedies and merits.  This is a
    # claimant-first investigative question, not a presumption of malicious conduct.
    known_office=('审判长','审判员','法官','书记员','院长','庭长','执行法官','司法辅助')
    notice_codes=('PROCEDURAL_OBJECTION_FILED','SERVICE_OBJECTION_FILED',
                  'AGENT_QUALIFICATION_PENDING','AGENCY_POWER_REVIEW_ORDERED',
                  'COURT_REVIEW_PROMISED','HEARING_REVIEW_PROMISE')
    terminal_codes=('AUTO_WITHDRAWAL_DECISION','FINAL_DISPOSITION_OF_APPEAL',
                    'DISMISSAL','REJECT_EVIDENCE','ADVERSE_JUDGMENT')
    intent_ledgers=[]
    for aid,actions in by_actor.items():
        official_actions=[n for n in actions if (n['party_side']=='COURT' or
            any(token in str(n['actor_role'] or '') for token in known_office))]
        if not official_actions or aid.startswith('UNRESOLVED_ACTOR:'):continue
        official_actions.sort(key=lambda n:(_time(n['occurred_at']),n['node_id']))
        sources=[n for n in official_actions if n['original_verified'] and n['source_ref']]
        if not sources:continue
        associated_cases={n['case_id'] for n in sources}
        notices=[n for n in nodes if n['case_id'] in associated_cases and n['original_verified'] and
                 (str(n['actual_behavior'] or '').upper() in notice_codes or
                 'OBJECTION' in str(n['selected_choice'] or '').upper())]
        terminals=[n for n in sources if str(n['actual_behavior'] or '').upper() in terminal_codes or
            practical_restriction(n)]
        if not terminals:continue
        prior=[(notice,term) for notice in notices for term in terminals if
               _time(notice['occurred_at'])<=_time(term['occurred_at']) and
               notice['case_id']==term['case_id']]
        if not prior: continue  # Intent inquiry requires a documented earlier trigger, not a mere unfavorable ruling.
        source_refs=list(dict.fromkeys([n['node_id'] for n in sources]+[a['node_id'] for a,b in prior]))
        if not source_refs:continue
        knowledge='NOTICE_RECEIVED_BY_SAME_DECIDER_NOT_PROVEN'
        if any(a['actor_id']==aid or a['node_id'] in set(b['explicit_prior_ids']) for a,b in prior):
            knowledge='DIRECT_NOTICE_LINK_CANDIDATE_VERIFY_RECEIPT_AND_REVIEW'
        entry={'actor_id':aid,'case_ids':sorted(associated_cases),'professional_role':
             list(dict.fromkeys(str(x['actor_role']) for x in sources)),
             'record_ids':source_refs,'contemporaneous_notice_ids':[a['node_id'] for a,b in prior],
             'later_restrictive_decision_ids':[x['node_id'] for x in terminals],
             'knowledge_status':knowledge,'intent_hypotheses':
             ['KNOWING_PROCEDURAL_DEPRIVATION','SERIOUS_NEGLIGENCE','LAWFUL_EXPLANATION'],
             'distinct_questions':['applicable_duty_and_power','actual_awareness_and_notice_receipt',
              'available_lawful_choices','response_to_objection','reason_for_nonreview',
              'coordination_contacts','benefit_or_favor','harm_or_serious_consequence'],
             'not_a_crime_finding':True,'no_intent_inferred_from_office_alone':True}
        intent_ledgers.append(entry)
        f=_safe_find('PROFESSIONAL_INTENT_PRIORITY_INQUIRY','PERSON_INTENT:'+aid,
                {n['instance'] for n in sources},data['procedure'],refs=source_refs,
                what='Judge and procedural official: identify professional knowledge, notice, available lawful alternatives, actual decision and subjective state; test Civil/Administrative Article 399(2) and discipline by specific elements',
                impact='Procedural remedy first; independent criminal and organizational investigation without criminal presumption')
        f.update({'actor_ids':[aid],'ordered_personal_actions':[{'record_id':n['node_id'],
          'case_id':n['case_id'],'at':n['occurred_at'],'behavior':n['actual_behavior'],
          'party_side':n['party_side'],'effect':n['procedural_effect']} for n in sources],
          'prior_notice_ids':entry['contemporaneous_notice_ids'],
          'professional_knowledge_audit':entry,'criminal_offense_found':False,
          'intended_attack':'依法提出裁判合法性、质证辩论和调查取证救济；另请求核验司法人员职权、前序知悉、审批决定及主观故意线索'})
        findings.append(f)
    # Coordination/protection is a hypothesis requiring *an independently linked act*.
    # Multiple jobs or litigation losses cannot prove a common design.
    coord=[n for n in nodes if n['original_verified'] and n['explicit_prior_ids']
           and n['party_side']=='COURT']
    coordination=[n for n in coord if n.get('coordination_indicator') in ('VERIFIED_UNAUTHORIZED_DIRECTIVE','VERIFIED_OFF_RECORD_CONTACT','VERIFIED_CONCEALED_REVIEW')
       and any(index.get(x,{}).get('actor_id')!=n['actor_id']
         and index.get(x,{}).get('party_side')=='COURT' and index.get(x,{}).get('original_verified')
         and index.get(x,{}).get('source_root')!=n.get('source_root')
         for x in n['explicit_prior_ids'])]
    if coordination:
        ids=list(dict.fromkeys(n['node_id'] for n in coordination))
        f=_safe_find('POSSIBLE_COORDINATED_OFFICIAL_PROTECTION_INQUIRY',
           'LINKED_JUDICIAL_ACTS', {n['instance'] for n in coordination},
           data['procedure'],refs=ids,
           what='Original inter-official instruction, case assignment, review, communication and possible benefit; check institutional supervision and criminal elements',
           impact='Investigative lead for collusive conduct; no prior assumption of sheltering')
        f.update({'actor_ids':sorted({n['actor_id'] for n in coordination}),
          'ordered_personal_actions':[{'record_id':n['node_id'],'at':n['occurred_at'],
          'behavior':n['actual_behavior']} for n in coordination],
          'crime_established':False,'independent_source_and_intent_checks_required':True})
        findings.append(f)
    seq=_sequence_check(data)
    findings+=seq
    stage_names=('intake','source','actor','choice','behavior_sequence','rights','strategy','liability','final_output')
    node_ids={n['node_id'] for n in nodes}
    pipeline={stage:{n['node_id']:('PENDING_IDENTITY' if stage=='actor' and not n['actor_identity_verified'] else
               'SOURCE_VERIFICATION_PENDING' if stage=='source' and not n['original_verified'] else
               'PRESERVED_FOR_ANALYSIS') for n in nodes} for stage in stage_names}
    actor_timelines=[{'actor_id':aid,'ordered_record_ids':[n['node_id'] for n in events],
                      'issues':list(dict.fromkeys(n['issue_id'] for n in events)),
                      'actual_selected_choices':[n['selected_choice'] for n in events],
                      'evidence_roots':list(dict.fromkeys(n['source_root'] for n in events)),
                      'no_actor_identity_merging':True}
                     for aid,events in sorted(by_actor.items())]
    return {'nodes':nodes,'actor_timelines':actor_timelines,'competing_choice_matrix':matrix,
            'interaction_edges':edges,'linked_adversarial_chains':chains,'cross_issue_person_patterns':actor_patterns,
            'unresolved_reference_edges':unresolved,'cross_case_person_patterns':cross_project,'cross_case_choice_matrix':case_sides,
            'professional_intent_priority':intent_ledgers,'findings':findings,
            'pipeline':pipeline,'node_count':len(node_ids), 'root_count':len({n['source_root'] for n in nodes if n['source_root_independently_identified']}),
            'every_node_in_each_stage':all(set(pipeline[x])==node_ids for x in stage_names),
            'no_inferred_criminal_guilt':True, 'missing_identity_kept_not_silently_assigned':True}


def _sequence_check(data):
    """Order-sensitive dependency audit, including cross-case authorization isolation.

    Only source-anchored records enter this pass. An absent record is not proof
    of nonexistence; a claimed full-volume absence is retained with its scope.
    A final disposition does not retroactively establish notice or attorney power.
    """
    verified=[x for x in data['procedure'] if _origin(x) and x.get('case_id')]
    bycase=defaultdict(list)
    for row in verified:
        bycase[str(row['case_id'])].append(row)
    findings=[]
    for cid, events in bycase.items():
        events.sort(key=lambda x: (_time(x.get('occurred_at')),int(x.get('sequence_rank') or 0),_id(x)))
        final_events=[e for e in events if str(e.get('event_type','')).upper()
                      in ('AUTO_WITHDRAWAL_DECISION','FINAL_DISPOSITION_OF_APPEAL')]
        for terminal in final_events:
            earlier=[e for e in events if (_time(e.get('occurred_at')),int(e.get('sequence_rank') or 0))
                <= (_time(terminal.get('occurred_at')),int(terminal.get('sequence_rank') or 0))]
            et=lambda *names:[e for e in earlier if str(e.get('event_type','')).upper() in names and e is not terminal]
            appearances=et('CURRENT_AGENT_APPEARED','CURRENT_AGENT_APPOINTED')
            agency_pending=et('AGENT_QUALIFICATION_PENDING','AGENCY_POWER_REVIEW_ORDERED')
            agency_resolved=et('AGENT_QUALIFICATION_RESOLVED')
            foreign_agent=et('SERVICE_TO_PRIOR_CASE_AGENT')
            service=et('SERVICE_ATTEMPT','SERVICE_TO_PRIOR_CASE_AGENT','SERVICE_RETURNED','SERVICE_CONFIRMED')
            objections=et('PROCEDURAL_OBJECTION_FILED','SERVICE_OBJECTION_FILED')
            objections_resolved=et('PROCEDURAL_OBJECTION_RESOLVED')
            promises=et('COURT_REVIEW_PROMISED','HEARING_REVIEW_PROMISE')
            reviews=et('COURT_REVIEW_COMPLETED','HEARING_REVIEW_COMPLETED')
            proof_requests=et('COURT_INVESTIGATION_APPLICATION','COURT_INVESTIGATION_REQUEST_ACKNOWLEDGED')
            proof_decisions=et('COURT_INVESTIGATION_REQUEST_RESOLVED')
            affected=[str(x) for x in (terminal.get('affected_parties') or [terminal.get('party_id')]) if x]
            if not affected:
                affected=sorted({str(e.get('party_id')) for e in service if e.get('party_id')})
            # Sender assertion, ticket creation and mail handoff never prove receipt.
            lawful_by_party={part:any(e.get('party_id')==part and
                e.get('service_completed') is True and e.get('recipient_authorized_in_case') is True
                and e.get('legal_service_criteria_checked') is True for e in service)
                for part in affected}
            returned_by_party={part:[_id(e) for e in service if e.get('party_id')==part and
                (e.get('service_completed') is False or str(e.get('delivery_status') or '').upper()
                 in ('RETURNED','UNDELIVERED','UNCLAIMED'))] for part in affected}
            missing_lawful=[part for part,good in lawful_by_party.items() if not good]
            # Distinguish 'none in supplied set' from a verified full-volume search.
            full_index=any(x.get('volume_scope_checked') == 'COMPLETE_CASE_VOLUME'
                           for x in earlier)
            ordered=lambda xs:[{'record_id':_id(x),'case_id':cid,'at':x.get('occurred_at'),
                'event_type':x.get('event_type'),'party_id':x.get('party_id')}
                for x in sorted({ _id(e):e for e in xs }.values(), key=lambda x:(_time(x.get('occurred_at')),int(x.get('sequence_rank') or 0),_id(x)))]
            def emit(code,nodes,duty,impact,*,requirements=(),effect=None):
                f=_safe_find(code,cid,[str(terminal.get('instance') or 'SECOND')],events,
                    refs=[_id(x) for x in nodes]+[_id(terminal)],what=duty,impact=impact,
                    missing=requirements)
                f.update({'case_id':cid,'terminal_record_id':_id(terminal),
                    'ordered_events':ordered(nodes+[terminal]),
                    'causal_chain':'PROCEDURAL_PRECONDITION_TO_FINAL_DISPOSITION',
                    'claimant_legal_effect':effect or '争取撤销/纠正阻断上诉审查的终局裁定，并恢复实质审理机会',
                    'misconduct_is_independent_investigation_lead':True,
                    'criminal_offense_found':False,
                    'rights_path_remains_open':True,
                    'legal_preconditions_not_proven_by_final_order':True})
                chain_items=nodes+[terminal]
                f['actor_ids']=sorted({str(x['actor_id']) for x in chain_items if x.get('actor_id')})
                f['ordered_personal_actions']=[{'record_id':_id(x),'actor_id':x.get('actor_id'),
                    'case_id':cid,'occurred_at':x.get('occurred_at'),'actual_behavior':x.get('event_type'),
                    'professional_role':x.get('actor_role')} for x in sorted(chain_items,key=lambda e:(_time(e.get('occurred_at')),int(e.get('sequence_rank') or 0),_id(e)))]
                competing={}
                for row in data.get('choices',[]):
                    if row.get('case_id')!=cid or not _origin(row):continue
                    if _time(row.get('occurred_at'))>_time(terminal.get('occurred_at')):continue
                    side=str(row.get('party_side') or 'UNKNOWN')
                    competing.setdefault(side,[]).append({'actor_id':row.get('actor_id'),
                      'record_id':_id(row),'chosen_procedure':row.get('chosen_procedure') or row.get('procedural_choice')})
                f['competing_choices']=competing
                findings.append(f)
                return f
            if missing_lawful and (service or foreign_agent or full_index):
                nodes=[e for e in service if e.get('party_id') in missing_lawful]
                f=emit('APPEAL_SERVICE_PRECONDITION_NOT_ESTABLISHED',nodes,
                    '逐上诉人验证本审代理权、送达对象、送达结果、法定传唤及到庭救济机会',
                    '未经证明的合法传唤不能产生自动撤回上诉的消灭上诉审查效果',
                    requirements=[] if full_index else ['verify_complete_service_records_and_alternative_modes'])
                f.update({'affected_parties':affected,'unproven_lawful_service_parties':missing_lawful,
                    'returned_service_record_ids':returned_by_party,
                    'full_volume_search_completed':full_index,
                    'service_result_not_proved_by_judicial_recital':True,
                    'wrong_recipient_not_cured_by_delivery_status':True,
                    'statutory_type':'APPEAL_AUTO_WITHDRAWAL_ORDER_NOT_DEFAULT_JUDGMENT',
                    'civil_211_10_not_automatically_applicable':True})
            if appearances and agency_pending and not agency_resolved and (foreign_agent or service):
                f=emit('CROSS_CASE_AGENCY_SCOPE_LEAKAGE',appearances+agency_pending+foreign_agent,
                    '分别核验两案委托书、审级、委托事项及送达权限；禁止从前案代理身份继承至后案',
                    '代理资格待决期间转送旧代理人，可能形成上诉人参加诉讼机会受损')
                f.update({'pending_agent_ids':[e.get('agent_id') for e in agency_pending],
                    'prior_case_agent_records':[_id(x) for x in foreign_agent],
                    'separate_case_authorization_required':True})
            unresolved=[ob for ob in objections if not any(
                x.get('addresses_record_id') == _id(ob) and
                _time(x.get('occurred_at'))<=_time(terminal.get('occurred_at')) for x in objections_resolved)]
            if unresolved:
                f=emit('PROCEDURAL_OBJECTION_UNRESOLVED_AT_DISPOSITION',unresolved,
                    '核对已收程序异议及法院对送达、代理权限、阅卷限制的实质处理',
                    '事先异议未审即剥夺上诉权，形成独立的程序权利受限链')
                f['objection_original_ids']=[_id(x) for x in unresolved]
            unmet=[q for q in promises if not any(
                _time(x.get('occurred_at'))>=_time(q.get('occurred_at')) and
                _time(x.get('occurred_at'))<=_time(terminal.get('occurred_at')) and
                x.get('verified_substantive_review') is True for x in reviews)]
            if unmet:
                f=emit('REVIEW_PROMISED_BUT_TERMINATED_WITHOUT_VERIFIED_REVIEW',unmet,
                    '对照庭审宣布的庭后调查义务、调查结果、法庭合议及终局裁定制作时间',
                    '程序尚承诺核查缺席事由，却已作出无正当理由的终局判断；须说明法定事实形成过程')
                f['unfulfilled_review_record_ids']=[_id(x) for x in unmet]
                f['requires_knowledge_and_intent_inquiry_not_conclusion']=True
            undecided=[x for x in proof_requests if not any(
                y.get('addresses_record_id') == _id(x) for y in proof_decisions)]
            if undecided:
                f=emit('INVESTIGATION_REQUEST_TERMINATED_WITH_APPEAL',undecided,
                    '就各书面申请分别核验客观不能自行取证、主要证据属性、法院实际处理及裁判影响',
                    '调查取证程序未闭合并被终局上诉处分打断；保留211(5)独立条件审查')
                f['investigation_request_ids']=[_id(x) for x in undecided]
                f['civil_211_5_requires_full_statutory_conditions']=True
    # An evidentiary proposition can be reused across related lawsuits without
    # allowing a judgment in one case to erase the separate review of the other.
    props=defaultdict(list)
    for e in verified:
        if e.get('cross_case_fact_key'):
            props[str(e['cross_case_fact_key'])].append(e)
    for fact, rows in props.items():
        cases={str(x['case_id']) for x in rows}
        rejected=[x for x in rows if x.get('fact_status') in ('REJECTED_BY_FINAL_JUDGMENT','NOT_ESTABLISHED')]
        carried=[x for x in rows if x.get('fact_status') in ('RELIED_ON','PENDING_APPEAL_REVIEW')]
        cut=[x for x in verified if str(x.get('case_id')) in {str(z['case_id']) for z in carried}
             and str(x.get('event_type') or '').upper()=='AUTO_WITHDRAWAL_DECISION']
        if len(cases)>1 and rejected and carried and cut:
            f=_safe_find('CROSS_CASE_DISPUTED_FACT_FROZEN_BY_PROCEDURAL_TERMINATION',fact,sorted(cases),verified,
                 refs=[_id(x) for x in rejected+carried+cut],
                 what='对照前案生效认定、后案不同前提、关联证据来源与被终止的上诉调查程序',
                 impact='同源争议事实尚未接受实质复核即因程序终止固化不利判项')
            f.update({'ordered_events':[{'record_id':_id(x),'case_id':x.get('case_id'),
                      'at':x.get('occurred_at'),'event_type':x.get('event_type')} for x in
                      sorted(rejected+carried+cut,key=lambda x:(_time(x.get('occurred_at')),int(x.get('sequence_rank') or 0),_id(x)))],
                      'claimant_legal_effect':'保全两案同源事实冲突，争取再审及恢复二审调查，并行保留刑事线索审查',
                      'misconduct_is_independent_investigation_lead':True,
                      'criminal_offense_found':False,'no_cross_case_preclusion_assumed':True,
                      'legal_preconditions_not_proven_by_final_order':True})
            findings.append(f)
    # General repeated restrictions are evaluated in the SAME chronology pass;
    # no second controller and no separation between service and wider conduct.
    rows = [x for x in data['procedure'] if _origin(x) and x.get('procedure_effect') in ('RESTRICT', 'OBSTRUCT', 'EXCLUDE', 'DENY')]
    by = defaultdict(list)
    for r in rows:
        by[(r.get('issue_id') or 'UNKNOWN', r.get('instance') or 'UNKNOWN')].append(r)
    for (issue, instance), seq in by.items():
        seq.sort(key=lambda r: (_time(r.get('occurred_at')), str(r.get('record_id'))))
        if len(seq) < 2:
            continue
        types = {x.get('event_type') for x in seq if x.get('event_type')}
        targets = {str(x.get('rights_target')) for x in seq if x.get('rights_target')}
        # A causal link/combined rights effect is required; mere multiple events not enough.
        connected = (len(types) >= 2 and len(targets) == 1 and targets) or any(x.get('connects_to') for x in seq)
        if not connected:
            continue
        formally = all(x.get('formally_regular') is True for x in seq)
        finding = _safe_find('CUMULATIVE_RIGHTS_SUPPRESSION', str(issue), [instance], data['procedure'],
            refs=[_id(x) for x in seq], what='Review full chain, institutional authority, access, denial and cumulative effect',
            impact='Multiple sequential decisions may cumulatively deprive an effective litigation opportunity')
        finding.update({'ordered_events': [dict(record_id=_id(x), occurred_at=x.get('occurred_at'),
                             actor_id=x.get('actor_id'), event_type=x.get('event_type'),
                             effect=x.get('procedure_effect')) for x in seq],
                        'each_node_formally_regular': formally,
                        'criminal_investigation_lead_only': bool(formally),
                        'criminal_offense_found': False,
                        'needs_actor_authority_knowledge_and_intent_evidence': True})
        findings.append(finding)
    return findings


def _source_check(data):
    originals = data['procedure'] + data['evidence'] + data['official'] + data.get('choices', []) + data.get('case_events', [])
    bad = [x for x in originals if x.get('original_verified') is True and not _origin(x)]
    roots = _sources(originals)
    out = []
    if bad:
        out.append(_safe_find('PROVENANCE_UNTRACEABLE', 'SOURCE_AUDIT', ['ALL'], originals,
            what='Original carrier, authenticity, extraction context and independently identifiable root',
            refs=[_id(r) for r in bad], missing=['original_carrier_or_source_ref']))
    seen={}
    for d in originals:
        if d.get('record_id'):
            if d['record_id'] in seen and seen[d['record_id']] != d:
                raise ValueError('conflicting duplicate original record ID: '+str(d['record_id']))
            seen[d['record_id']]=d
    return out, roots


def _remedies(case, findings):
    proceeding = str(case.get('proceeding_type') or case.get('case_type') or '').lower()
    stage = str(case.get('case_stage') or case.get('procedural_status') or '').lower()
    civil = ('民事' in proceeding or 'civil' in proceeding)
    criminal = ('刑事' in proceeding or 'criminal' in proceeding)
    effective = any(x in stage for x in ('生效','再审','审判监督','final','effective'))
    appeal = any(x in stage for x in ('二审','上诉','appeal','second'))
    law = json.loads(SOURCE.read_text(encoding='utf-8'))
    out=[]
    confirmations = case.get('official_misconduct_confirmations') or []
    verified_confirmation = any(isinstance(item,dict) and
        item.get('confirmation_type') in ('EFFECTIVE_CRIMINAL_JUDGMENT','DISCIPLINARY_DECISION') and
        item.get('original_verified') is True and item.get('source_ref') and
        item.get('applicable_official_actor') for item in confirmations)
    for f in findings:
        reason=f['finding_type']; proposed=[]
        rights_evidence = reason in ('JUDGMENT_ORIGINAL_CONTRADICTION', 'WAIVER_WITHOUT_REAL_OPPORTUNITY', 'FORMAL_OPPORTUNITY_CONTRADICTED', 'CUMULATIVE_RIGHTS_SUPPRESSION', 'ACTOR_LINKED_ADVERSARIAL_PROCEDURE_CHAIN', 'PERSON_CROSS_ISSUE_PROCEDURAL_CONTINUITY', 'RESTRICTIVE_PROCEDURE_ACTOR_UNIDENTIFIED', 'PROFESSIONAL_INTENT_PRIORITY_INQUIRY', 'APPEAL_SERVICE_PRECONDITION_NOT_ESTABLISHED', 'CROSS_CASE_AGENCY_SCOPE_LEAKAGE','PROCEDURAL_OBJECTION_UNRESOLVED_AT_DISPOSITION','REVIEW_PROMISED_BUT_TERMINATED_WITHOUT_VERIFIED_REVIEW')
        if civil and effective:
            if reason=='JUDGMENT_ORIGINAL_CONTRADICTION':proposed.append('CIVIL_211_4')
            if reason in ('RETROSPECTIVE_DOCUMENT_AS_DEFECT_EVIDENCE', 'OFFICIAL_CONDUCT_SUPPORTS_PROCEDURAL_CHALLENGE'):
                proposed.append('CIVIL_211_9')
            if rights_evidence:proposed.append('CIVIL_211_9')
            if reason in ('COURT_COLLECTION_REQUEST_DENIED','INVESTIGATION_REQUEST_TERMINATED_WITH_APPEAL'):proposed.append('CIVIL_211_5')
            if reason in ('CROSS_CASE_DISPUTED_FACT_FROZEN_BY_PROCEDURAL_TERMINATION','COMMON_ORIGIN_MULTICASE_FOUNDATION_REVIEW'):proposed.extend(('CIVIL_211_2','CIVIL_211_6'))
            if reason=='FIRST_INSTANCE_FOUNDATION_MISSING':proposed.extend(('CIVIL_211_2','CIVIL_211_6'))
            if reason in ('APPEAL_SERVICE_PRECONDITION_NOT_ESTABLISHED','CROSS_CASE_AGENCY_SCOPE_LEAKAGE'):proposed.append('CIVIL_211_6')
            if reason=='OFFICIAL_CONDUCT_SUPPORTS_PROCEDURAL_CHALLENGE' and verified_confirmation:
                proposed.append('CIVIL_211_13')
        elif criminal and effective and (rights_evidence or reason in ('RETROSPECTIVE_DOCUMENT_AS_DEFECT_EVIDENCE', 'OFFICIAL_CONDUCT_SUPPORTS_PROCEDURAL_CHALLENGE')):
            proposed.append('CRIMINAL_253_4')
        elif criminal and appeal and (rights_evidence or reason in ('RETROSPECTIVE_DOCUMENT_AS_DEFECT_EVIDENCE', 'OFFICIAL_CONDUCT_SUPPORTS_PROCEDURAL_CHALLENGE')):
            proposed.append('CRIMINAL_238_3')
        if not effective:
            action='立即依审级提出程序异议、证据调取/保全；核对法定上诉及其他救济期限'
        else:
            action='分列程序再审/审判监督请求与实体请求；核对生效日、法定条件及监督机关权限'
        out.append({'finding_type': reason, 'issue_id': f['issue_id'], 'original_refs': f['record_refs'],
            'original_issue_first': True, 'law_candidates': [law[k] for k in dict.fromkeys(proposed)],
            'authority_status': 'MATCH_CANDIDATES_REQUIRE_CASE_APPLICATION',
            'action': action, 'target': '受诉审级或依法有权的审判监督/检察监督机关（逐案核实）',
            'filing_document': '程序违法事实及原始证据对照表、程序救济申请（按案种审级定稿）',
            'separate_procedural_and_substantive_relief': True,
            'official_misconduct_does_not_suspend_other_procedural_claims': True,
            'posthoc_document_not_treated_as_restoration': True,
            'civil_211_13_possible_route': ('QUALIFIED_CONFIRMED_BASIS' if verified_confirmation else 'PENDING_CONFIRMED_DOCUMENT_NOT_A_BAR_TO_OTHER_GROUNDS')
              if reason=='OFFICIAL_CONDUCT_SUPPORTS_PROCEDURAL_CHALLENGE' else None,
            'civil_211_13_confirmed_conduct_threshold':
                '2022 civil procedure interpretation Article 392: effective criminal judgment or disciplinary decision confirms misconduct; independent 211(4)/(9) do not wait for it'})
    return out


def audit(case):
    if not isinstance(case, dict): raise TypeError('case must be object')
    proc = _as_rows(case.get('original_procedure_records'))
    evidence = _as_rows(case.get('original_evidence_records'))
    claims = _as_rows(case.get('judgment_claims'))
    official = _as_rows(case.get('original_official_conduct_records'))
    choices = _as_rows(case.get('party_procedural_choices')) + _as_rows(case.get('procedural_choice_records'))
    # Case-wide behavior is also linked; an event narrative is never upgraded to
    # an authenticated procedural act unless the original source is explicitly verified.
    case_events=[]
    for e in _as_rows(case.get('events')):
        if not (e.get('actor_id') or e.get('actor') or e.get('decision_actor_id')):
            continue
        identifier=e.get('id') or e.get('event_id')
        if not identifier:raise ValueError('actor-linked case event needs its own id')
        record=dict(e)
        record['record_id']='CASE_EVENT:'+str(identifier)
        record['event_id']=str(identifier)
        record['actor_id']=e.get('actor_id') or e.get('actor')
        record['occurred_at']=e.get('occurred_at') or e.get('time')
        record['event_type']=e.get('event_type') or e.get('kind')
        event_refs=e.get('evidence_refs') or []
        if isinstance(event_refs,str):event_refs=[event_refs]
        record['source_ref']=e.get('source_ref') or (event_refs[0] if event_refs else None)
        record['original_verified']=e.get('original_verified') is True
        case_events.append(record)
    originals = proc + evidence + official + choices + case_events
    if len({_id(r) for r in originals})!=len(originals) and originals:
        raise ValueError('original record IDs must be unique')
    if any(not _id(r) for r in originals): raise ValueError('each original record needs record_id')
    proc.sort(key=lambda r: (_time(r.get('occurred_at')), _id(r)))
    evidence.sort(key=lambda r: (_time(r.get('occurred_at')), _id(r)))
    official.sort(key=lambda r: (_time(r.get('occurred_at')), _id(r)))
    choices.sort(key=lambda r: (_time(r.get('occurred_at')), _id(r)))
    case_events.sort(key=lambda r: (_time(r.get('occurred_at')), _id(r)))
    data={'procedure':proc,'evidence':evidence,'claims':claims,'official':official,
          'choices':choices,'case_events':case_events}
    actor_network=_actor_behavior_network(case, data)
    system_foundation=_system_foundation(case, data)
    passes = (_judgment_claim_check, _opportunity_check, _posthoc_check, _official_conduct_check)
    with ThreadPoolExecutor(max_workers=len(passes)) as pool:
        futures = [pool.submit(fn,deepcopy(data)) for fn in passes]
        pieces = [x.result() for x in futures]
    source_findings, roots = _source_check(data)
    findings = source_findings+[f for group in pieces for f in group]+actor_network['findings']
    family=case.get('_case_family_network') or {}
    for cid in family.get('origin_primary_record_gaps') or []:
        child_ids=[str(x['case_id']) for x in family.get('case_matrix') or []
                   if str(x.get('parent_case_id'))==str(cid)]
        ref_ids=[str(x) for x in (family.get('origin_evidence_refs') or []) if x]
        f=_safe_find('FIRST_INSTANCE_FOUNDATION_MISSING',str(cid),child_ids,proc,
          refs=ref_ids,what='Retrieve trial-origin dossier, authority, party/agent power, evidence acceptance, examination, allegations and judgment basis before second-instance merits',
          impact='Lacking first-instance primary chain blocks comprehensive judicial-system legality review; second instance cannot self-prove it',
          missing=['first_instance_primary_records_not_structured_in_family'])
        f.update({'case_id':str(cid),'review_case_ids':child_ids,
            'needed_records':['first_instance_case_docket','trial_panel','agency_appointments',
            'both_sides_pleadings','evidence_exchange','hearing_audio_transcript',
            'judgment_signature_and_service'], 'not_a_finding_of_procedural_illegality':True,
            'intended_attack':'先调取一审完整正卷并联立二审原始程序，审查法院职权与裁判形成基础'})
        findings.append(f)
    findings.sort(key=lambda f:(f['issue_id'], f['finding_type'], '|'.join(f['record_refs'])))
    # Restore the whole procedural chain, including later hearings/cure and distinct instances.
    record_by_id = {_id(x): x for x in originals if _id(x)}
    for finding in findings:
        related = [record_by_id[r] for r in finding['record_refs'] if r in record_by_id]
        earlier = [r for r in related if r.get('cross_exam_held') is False or r.get('opportunity') is False]
        issue = finding['issue_id']
        subsequent = [r for r in proc if _origin(r) and str(r.get('issue_id') or '') == issue and
            (not earlier or any(_time(r.get('occurred_at')) > _time(old.get('occurred_at'))
                                for old in earlier))]
        later_papers=[r for r in subsequent if _document_marker(r)]
        subsequent_acts=[r for r in subsequent if not _document_marker(r) and
                         (r.get('cross_exam_held') is True or r.get('opportunity') is True)]
        # Paperwork is evidence of earlier procedure and possible concealment, not a cure.
        # A possible later exercise is not an adjudicated remedy; legal effect remains open.
        restored=[r for r in subsequent_acts if r.get('actual_procedural_activity_verified') is True
                  and r.get('opportunity') is True and r.get('party_effective_participation') is True
                  and r.get('restoration_effect_verified') is True]
        finding['subsequent_cure_audit'] = {
            'status': ('ACTUAL_EXERCISE_LEGAL_EFFECT_REVIEW' if restored else
                       'LATER_ACTIVITY_EFFECT_PENDING' if subsequent_acts else
                       'POSTHOC_PAPERWORK_SUPPORTS_PRIOR_DEFECT' if later_papers else
                       'NO_RESTORATION_EVIDENCE'),
            'later_record_ids': [_id(r) for r in later_papers+subsequent_acts],
            'posthoc_document_ids': [_id(r) for r in later_papers],
            'actual_activity_candidate_ids': [_id(r) for r in subsequent_acts],
            'actual_restoration_evidenced_ids': [_id(r) for r in restored],
            'later_instances': sorted({str(r.get('instance') or 'UNKNOWN') for r in subsequent}),
            'document_is_not_procedural_activity': True,
            'posthoc_document_as_evidence_of_prior_defect': bool(later_papers),
            'restoration_still_requires_law_and_factual_effect_review': True,
            'effect_of_cure_on_original_violation': 'REQUIRES_LAW_AND_FACT_REVIEW',
            'cannot_erase_original_claim_automatically': True}
        findings_by_original = [r for r in related if r in proc]
        finding['duty_behavior_opportunity_evidence_effect'] = {
            'normative_duty_to_verify': finding['legal_duty'],
            'actual_procedure': [{'record_id':_id(r), 'occurred_at':r.get('occurred_at'),
                'instance':r.get('instance'), 'actor_id':r.get('actor_id'),
                'event_type':r.get('event_type'), 'procedure_effect':r.get('procedure_effect')}
                for r in findings_by_original],
            'actual_opportunities_as_recorded': [{ 'record_id':_id(r), 'opportunity':r.get('opportunity'),
                'cross_exam_held':r.get('cross_exam_held'), 'waiver_recorded':r.get('waiver_recorded')}
                for r in findings_by_original],
            'original_source_refs': finding['record_refs'],
            'linked_judgment_claims': [x.get('claim_id') for x in claims
                if str(x.get('issue_id') or '')==issue],
            'fact_and_judgment_effect_to_verify': finding['rights_impact'] or 'SPECIFIC_CAUSATION_PENDING',
            'official_conduct_to_procedural_proof': [
                x.get('record_id') for x in official if str(x.get('issue_id') or '')==issue
                and _origin(x)],
            'misconduct_not_presumed': True}
    # Source verification is reported from supplied structured records, not an external forensic appraisal.
    gaps = []
    if claims and not proc:gaps.append('ORIGINAL_PROCEDURE_RECORDS_MISSING')
    if claims and not evidence:gaps.append('ORIGINAL_EVIDENCE_RECORDS_MISSING')
    byroot=defaultdict(list)
    for rid,root in roots.items():byroot[root].append(rid)
    return {'status': 'ORIGINALS_REQUIRED' if gaps else 'AUDITED_WITH_SOURCE_LIMITATIONS',
            'order': ['constitutional_and_judicial_organization','four_case_original_docket_and_parent_case','professional_actor_knowledge_and_intent','party_and_agent_authentication','primary_procedure','primary_evidence','actual_opportunity','source_independence',
                      'judgment_claim_comparison','rights_and_effect','remedies','misconduct_inquiry'],
            'actor_procedure_network':actor_network,'institutional_procedural_foundation':system_foundation,
            'origin_docket_foundation_gaps':family.get('origin_primary_record_gaps') or [],
            'professional_intent_priority':actor_network['professional_intent_priority'],
            'original_procedure_count':len(proc),'original_evidence_count':len(evidence),
            'original_official_conduct_count':len(official),
            'judgment_claim_count':len(claims),'missing_originals':gaps,
            'source_roots':dict(roots), 'independent_source_root_count':len(byroot),
            'same_root_is_not_independent_corroboration':True,
            'expert_passes': ['judicial_organization_and_professional_intent','first_instance_docket_inclusion','judgment_original_contradiction','actual_opportunity','actor_continuity_and_adversarial_choices', 'cumulative_sequence',
                'posthoc_document_provenance','official_conduct_procedure_link','source_independence'],
            'findings':findings, 'remedy_candidates':_remedies(case,findings),
            'procedural_claims_not_subordinated_to_merits':True,
            'no_final_judgment_self_proof':True,
            'offense_inference': 'INDEPENDENT_OF_PROCEDURAL_EVIDENCE_VALUE',
            'official_conduct_supports_procedural_claim_without_conviction':True,
            'no_automatic_sentencing_aggravation':True,
            'raw_documents_required_before_judgment_merits': bool(claims),
            'structured_primary_record_inputs_reviewed': bool(proc or evidence),
            'originals_directly_inspected': False,  # No binary original opened by this module.
            'original_carrier_authenticity_requires_separate_verification': True,
            'unverified_claims_must_not_be_treated_as_primary_records':True}
