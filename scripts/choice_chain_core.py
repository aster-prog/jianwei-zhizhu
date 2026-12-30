"""Single public controller: pre-filing strategic choice -> original court foundation -> claimant remedies -> shared liability.
The existing litigation_core is a *single invoked provider*, not a second independently driven case.
Machine findings are allegations/review hypotheses until source and elements are verified.
"""
from __future__ import annotations
from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timezone
import argparse
import importlib.util
import json
import hashlib
import re
import fact_temporal_context as _fact_context
from pathlib import Path
from typing import Any

ROOT=Path(__file__).resolve().parents[1]
LAW=ROOT/'rules/choice_chain_law.json'
STAGES=('legal_relation','person','right_and_duty','knowledge','choice','human_action',
        'derived_procedure','proof','legal_effect','relief','three_liability_domains','final_output')
DOMAINS=('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL')


def _exact_action_paths(routes, action_id):
    """Only the SAME canonical human action may own a liability route.

    A project-level three-domain inventory is not evidence that a particular
    person committed a civil wrong, official infraction or crime. Missing actor-
    exact paths remain OPEN for identification, never borrowed from other acts.
    """
    return {d:sorted({r['path_id'] for r in routes
                      if str(r.get('event_id') or '')==str(action_id)
                      and r.get('domain')==d and r.get('path_id')}) for d in DOMAINS}


def _route_domain_candidate(route_name):
    """A statutory/disciplinary review candidate is not an established sanction."""
    key=str(route_name or '').upper()
    if key.startswith('CRIMINAL_'):
        return ('PERSONAL_CRIMINAL',)
    if key=='CIVIL_UNIT_ACT_OR_AGENCY':
        return ('UNIT_CIVIL',)
    if key in ('PUBLIC_SUPERVISION','PUBLIC_DISCIPLINE','COURT_ORGANIZATION',
               'COURT_OFFICIAL_DUTY_INQUIRY','LAWYER_PROFESSIONAL_DISCIPLINE',
               'PROCURATORATE_STATUTORY_COMPETENCE'):
        return ('ORGANIZATIONAL',)
    return ()  # procedural rights have no automatic criminal or disciplinary sanction


def _operator_for_route(route_name):
    k=str(route_name or '').upper()
    if k.startswith('CRIMINAL_'):
        return ('PROHIBITED_CONDUCT','PROFESSIONAL_KNOWLEDGE','AUTHORITY_AND_AGENCY')
    if k=='CIVIL_UNIT_ACT_OR_AGENCY':
        return ('AUTHORITY_AND_AGENCY','DUTY_OF_CARE','AFFIRMATIVE_DUTY')
    if k in ('PUBLIC_SUPERVISION','PUBLIC_DISCIPLINE','COURT_ORGANIZATION',
             'COURT_OFFICIAL_DUTY_INQUIRY','PROCURATORATE_STATUTORY_COMPETENCE'):
        return ('OVERSIGHT_DUTY','AFFIRMATIVE_DUTY','PROHIBITED_CONDUCT','AUTHORITY_AND_AGENCY')
    if k=='LAWYER_PROFESSIONAL_DISCIPLINE':
        return ('PROHIBITED_CONDUCT','DUTY_OF_CARE','PROFESSIONAL_KNOWLEDGE')
    return ('DUTY_OF_CARE','AFFIRMATIVE_DUTY','AUTHORITY_AND_AGENCY')
KINDS={
  'PRIOR_CASE_OPENED','PRIOR_CASE_SERVICED','PRIOR_CASE_OBJECTION','PRIOR_CASE_NOTICED',
  'INTENTION_TO_FILE','CHOOSE_SEPARATE_ACTION','FILE_CLAIM','FILE_COUNTERCLAIM',
  'SELECT_LITIGATION_PARTY','SELECT_CLAIM','SELECT_AGENT','ENGAGE_ATTORNEY',
  'SUBMIT_PLEADING','SUBMIT_EXHIBIT','CHANGE_FACT_ACCOUNT','WITHDRAW_PARTY',
  'COURT_ACCEPTANCE','PROCEDURAL_OBJECTION_FILED','COURT_INTENTION_RECORDED',
  'PROCEDURAL_DECISION','EVIDENCE_APPLICATION','COURT_INVESTIGATION_APPLICATION',
  'COURT_REVIEW_PROMISED','AUTO_WITHDRAWAL_DECISION','JUDICIAL_REVIEW','JUDGMENT'
}
CHOICE_TYPES={'INTENTION_TO_FILE','CHOOSE_SEPARATE_ACTION','FILE_CLAIM','FILE_COUNTERCLAIM','SELECT_LITIGATION_PARTY','SELECT_CLAIM','SELECT_AGENT','ENGAGE_ATTORNEY','SUBMIT_PLEADING','SUBMIT_EXHIBIT','WITHDRAW_PARTY'}
NOTICES={'PRIOR_CASE_SERVICED','PRIOR_CASE_NOTICED','PRIOR_CASE_OBJECTION'}
JUDICIAL={'COURT_ACCEPTANCE','PROCEDURAL_DECISION','JUDICIAL_REVIEW','COURT_REVIEW_PROMISED','AUTO_WITHDRAWAL_DECISION','JUDGMENT'}


def _list(x):
    return x if isinstance(x,list) else [x] if x else []


def _iso(value):
    if not value:return (1,'')
    try:
        x=datetime.fromisoformat(str(value).replace('Z','+00:00'))
        if x.tzinfo is None:x=x.replace(tzinfo=timezone.utc)
        return (0,x.astimezone(timezone.utc).isoformat())
    except (TypeError,ValueError):return (0,str(value))


def _evidence(item):
    refs=[str(x) for x in _list(item.get('evidence_refs') or item.get('source_ref')) if x]
    root=str(item.get('source_root') or item.get('file_id') or item.get('doc_id') or (refs[0] if refs else ''))
    # 'verified' is a source-attribution claim in the input, never an external proof of authenticity.
    verified=bool(item.get('original_verified') is True and refs and root)
    return refs,root,verified


def _parties(case):
    rows=case.get('actors') or {}
    return rows if isinstance(rows,dict) else {str(x.get('actor_id') or x.get('id')):x for x in rows if isinstance(x,dict)}


def _cases(case):
    family=case.get('case_family') or {}
    members=family.get('cases') or case.get('related_cases') or []
    out=[];seen=set()
    for row in members:
        if not isinstance(row,dict):continue
        cid=str(row.get('case_id') or '')
        if not cid or cid in seen:raise ValueError('duplicate/empty family case id')
        seen.add(cid)
        out.append(row)
    return out


def _nodes_from_people(actor_root, rights=None):
    """One fact register. A procedural node is a VIEW of a human action, never a second extraction.

    No action-type whitelist, form of procedure, document name, or court assertion may
    delete an upstream person's act. Source roots and every person's capacity survive.
    """
    sources = {x['action_id']:x for x in (rights or {}).get('action_right_links', [])}
    nodes=[]
    for act in actor_root['actions']:
        caseid=act['case_id']
        canonical=act['primary_actor_id']
        local=(act.get('local_capacity_actor_ids',{}).get('acting_actor') or
               act.get('local_capacity_actor_ids',{}).get('decision_maker') or
               act.get('local_capacity_actor_ids',{}).get('document_author') or
               act.get('local_capacity_actor_ids',{}).get('testifier') or
               act.get('local_capacity_actor_ids',{}).get('evidence_provider') or
               act.get('local_capacity_actor_ids',{}).get('implementer') or canonical)
        category=str(act.get('behavior_type') or 'HUMAN_ACT_NEEDS_CLASSIFICATION').upper()
        if not category:category='HUMAN_ACT_NEEDS_CLASSIFICATION'
        source_rights=sources.get(act['action_id'],{})
        capacities=act['capacities']
        nodes.append({
          'node_id':act['action_id'],'source_human_action_id':act['action_id'],
          'case_id':caseid,'record_id':act['record_id'],'source_field':act['source_field'],
          'source_record_digest':act['source_record_digest'],
          'occurred_at':act['occurred_at'],'created_at':act['created_at'],
          'actor_id':local,'canonical_actor_id':canonical,
          'actor_capacity':act.get('actor_capacity'),
          'capacity_actor_ids':dict(act.get('local_capacity_actor_ids',{})),
          'canonical_capacity_actor_ids':{k:v for k,v in capacities.items() if k!='unknown_operator'},
          'party_side':act['role_context'],
          'choice':act['selected_option'] if act['selected_option']!='CHOICE_NOT_DOCUMENTED' else category,
          'actual_behavior':act['behavior'],'type':category,
          'evidence_refs':list(act['evidence_refs']),'source_root':act['source_root'],
          'source_claims_original_verified':act['claimed_verified_original'],
          'prior_case_id':act.get('prior_case_id',''),
          'explicit_prior_node_ids':list(act.get('prior_action_refs',[])),
          'professional_role':act.get('professional_role'),
          'recorded_fabrication':act.get('recorded_fabrication'),
          'legal_relation_fabrication_candidate':act.get('legal_relation_fabrication_candidate'),
          'coordination_indicator':act.get('coordination_indicator'),
          'raw_status':act.get('raw_status','UNDETERMINED'),
          'alleged_abnormality':act.get('alleged_abnormality'),
          'actor_duty_notice_source':act.get('actor_duty_notice_source'),
          'claimant_request':act.get('claimant_request'),
          'link_source':act.get('link_source'),
          'upstream_right_or_power_ids':list(source_rights.get('origin_right_or_power_ids',[])),
          'rights_first_generated_by_person':bool(rights),
          'original_human_context':act.get('original_human_context') or '',
          'choice_voluntariness_allegation':act['choice_voluntariness_allegation'],
          'procedural_effect':act['actual_effect'],
          'procedure_is_derived_not_a_filter':True
        })
    if len(nodes)!=len(actor_root['actions']) or {n['node_id'] for n in nodes}!={a['action_id'] for a in actor_root['actions']}:
        raise AssertionError('a person action was hidden by a procedure/document classifier')
    return nodes


def _actor_links(family):
    links={};pending=[]
    for link in _list(family.get('identity_links')):
        if not isinstance(link,dict):continue
        alias=str(link.get('canonical_actor_id') or '')
        mapping=link.get('case_actor_ids') or {}
        verified=link.get('identity_verified') is True and bool(_list(link.get('identity_evidence_refs')))
        for cid,aid in mapping.items():
            key=(str(cid),str(aid))
            if verified:
                if key in links and links[key]!=alias:raise ValueError('conflicting verified identity links')
                links[key]=alias
            else:pending.append({'case_id':str(cid),'actor_id':str(aid),'candidate_id':alias,'identity_evidence_pending':True})
    return links,pending


def _role(actor, node):
    text=' '.join(str(actor.get(k) or '') for k in ('role','position','job_title','institution','occupation')).lower()
    text+=' '+str(node.get('professional_role') or '').lower()+' '+str(node.get('actor_capacity') or '').lower()
    if any(w in text for w in ('审判','法官','法院','judge','court','书记员','检察','公安','司法人员')):return 'JUDICIAL_OR_PUBLIC'
    if any(w in text for w in ('律师','代理','advocate','counsel','attorney')):return 'LEGAL_AGENT'
    return 'OTHER_OR_UNVERIFIED'


# Role is a PRECONDITION, not a retrospective annotation on an observed anomaly.
ROLE_OPERATORS=('AFFIRMATIVE_DUTY','PROHIBITED_CONDUCT','DUTY_OF_CARE',
                'PROFESSIONAL_KNOWLEDGE','AUTHORITY_AND_AGENCY','OVERSIGHT_DUTY')
LAW_SOURCES={
 'COURT':('中华人民共和国人民法院组织法','2018修订，2019-01-01施行','https://xzfy.moj.gov.cn/c/2021-01-06/487594.shtml'),
 'COURT_ACCOUNTABILITY':('人民法院司法责任追究条例','法发〔2026〕11号，2026-10-21公开；历史行为适用需核实施行衔接','https://www.court.gov.cn/fabu/xiangqing/514791.html'),
 'LAWYER_ADMIN':('中华人民共和国律师法','2017修正，有效时间及具体行为核查','https://zmdzy.hncourt.gov.cn/upload/file/20250710/20250710121207_74230.pdf'),
 'PROCURATORATE':('中华人民共和国人民检察院组织法','2018修订，2019-01-01施行','https://www.spp.gov.cn/spp/fl/201810/t20181026_396824.shtml'),
 'JUDGE':('中华人民共和国法官法','2019修订，2019-10-01施行','https://www.beijing.gov.cn/zhengce/zhengcefagui/qtwj/201904/t20190424_781213.html'),
 'PUBLIC_SUPERVISION':('中华人民共和国监察法','2024修正，2025-06-01施行','https://www.12388.gov.cn/html/law/8.html'),
 'PUBLIC_DISCIPLINE':('中华人民共和国公职人员政务处分法','2020-07-01施行','https://www.beijing.gov.cn/zhengce/zhengcefagui/202103/t20210304_2298461.html'),
 'FALSE_LITIGATION':('两高办理虚假诉讼刑事案件司法解释','2018-10-01施行','https://www.court.gov.cn/zixun/xiangqing/120681.html'),
}
SECTOR_WORDS={
 'JUDGE':('法官','审判员','审判长','执行法官','院长'),
 'COURT_SUPPORT':('书记员','法官助理','司法警察','法院工作人员'),
 'PROCURATOR':('检察官','检察院','检察人员'),
 'POLICE':('人民警察','公安','侦查员'),
 'GOVERNMENT':('公务员','政府','行政执法','机关干部'),
 'LAWYER':('律师','attorney','counsel'),
 'CORPORATE':('董事','监事','总经理','公司负责人'),
 'MILITARY':('军官','现役军人','军士'),
}


def _sector(actor):
    title=' '.join(str(actor.get(k) or '') for k in ('role','position','job_title','occupation','institution','office_title'))
    # A workplace label alone is never enough to prove actual judicial appointment or military service.
    if ('诉讼代理人' in title or '委托代理人' in title or '代理律师' in title) and not any(w in title for w in ('律师','attorney','counsel')):
        return 'LITIGATION_AGENT'
    if '法定代表人' in title and not any(w in title for w in ('董事','经理','监事')):
        return 'LEGAL_REPRESENTATIVE'
    for kind,keys in SECTOR_WORDS.items():
        if any(k in title for k in keys):return kind
    if '法院' in title:return 'COURT_SUPPORT'
    if '人民检察院' in title:return 'PROCURATOR'
    return 'STATUS_UNDETERMINED' if title else None


def _actor_sources(case):
    groups=[('',case)]+[(str(r.get('case_id') or ''),r) for r in _list((case.get('case_family') or {}).get('cases'))+_list(case.get('related_cases'))]
    # Indexed dockets may supply job-title clues before a related-case finding.
    groups += [(str(r.get('case_id') or ''),r) for r in _list(case.get('litigation_index'))+_list(case.get('case_corpus')) if isinstance(r,dict)]
    for cid,record in groups:
        if not isinstance(record,dict):continue
        rows=record.get('actors') or {}
        if isinstance(rows,dict): rows=[{'actor_id':key,**v} for key,v in rows.items() if isinstance(v,dict)]
        for row in _list(rows):
            if isinstance(row,dict) and (row.get('actor_id') or row.get('id')):
                yield cid,str(row.get('actor_id') or row.get('id')),row
        # Source-record title can identify a duty candidate even when actor
        # metadata was never manually normalized. Never presume appointment.
        for key in ('pre_filing_choices','filing_choices','party_procedural_choices','original_procedure_records','events'):
            for record_item in _list(record.get(key)):
                if not isinstance(record_item,dict):continue
                local=str(record_item.get('actor_id') or record_item.get('actor') or '')
                role=str(record_item.get('professional_role') or record_item.get('actor_capacity') or record_item.get('role') or '')
                if local and role:
                    yield cid,local,{'role':role,'source_ref':record_item.get('source_ref'),
                       'tenure_start':record_item.get('tenure_start'),
                       'tenure_end':record_item.get('tenure_end')}



# Every participant, not just government/professional personnel, is the initiating
# unit of the fact network. A procedure never appears without a recorded human act
# or an expressly unverified operator gap.
PARTICIPANT_CARRIERS=(
 'original_human_conduct','person_actions','pre_procedure_actions',
 'pre_litigation_conduct','contract_formation_actions','contract_performance_actions',
 'property_possession_actions','notices_and_demands','actor_knowledge_records',
 'actor_interaction_records','underlying_transaction_actions',
 'pre_filing_choices','filing_choices','party_procedural_choices','original_procedure_records',
 'procedural_actions','events','participant_actions','party_actions','witness_statements',
 'testimony_records','evidence_actions','evidence_production','agent_authorizations',
 'pleadings','expert_opinions','investigation_records','official_actions','correspondence'
)
PARTICIPANT_GROUPS=('actors','participants','parties','plaintiffs','defendants','agents',
 'representatives','witnesses','experts','interpreters','judicial_staff','third_parties')
PERSON_CAPACITIES={
 'acting_actor':('actor_id','actor','performed_by','initiated_by'),
 'decision_maker':('decision_maker_id','approved_by'),
 'implementer':('implementer_id','executed_by'),
 'document_author':('document_author_id','prepared_by'),
 'instructing_person':('instructed_by_id','instruction_actor_id'),
 'evidence_provider':('evidence_provider_id','source_person_id'),
 'testifier':('witness_id','testifier_id'),
 'represented_party':('represented_actor_id','on_behalf_of_actor_id'),
}

def _participant_root(case):
    """Prior to procedure naming, preserve every person/capacity and every human act.

    Action records supplied by a party are source claims, not verified fact findings.
    Stable IDs distinguish local case actors unless an evidenced identity link exists.
    """
    family=case.get('case_family') or {}
    mapped,pending=_actor_links(family)
    groups=[('',case)]
    for k in ('cases',):
        groups += [(str(x.get('case_id') or ''),x) for x in _list(family.get(k)) if isinstance(x,dict)]
    groups += [(str(x.get('case_id') or ''),x) for k in ('related_cases','litigation_index','case_corpus')
               for x in _list(case.get(k)) if isinstance(x,dict)]
    participants={}; actions=[]; observed=set(); gaps=[]
    def stable(cid,local):
        local=str(local)
        return mapped.get((cid,local)) or (cid+'::'+local if cid else local)
    def add(cid,local,role='',field='',source='',extra=None):
        pid=stable(cid,local)
        d=participants.setdefault(pid,{'actor_id':pid,'case_roles':[], 'case_ids':[],
           'record_refs':[], 'position_candidates':[], 'identity_is_verified_across_cases':
                bool(mapped.get((cid,str(local)))), 'duties_open_before_case_issue':True})
        if cid not in d['case_ids']:d['case_ids'].append(cid)
        rec={'case_id':cid,'local_actor_id':str(local),'role':str(role or ''),'source_field':field,
             'source_ref':source or None}
        if rec not in d['case_roles']:d['case_roles'].append(rec)
        if source and source not in d['record_refs']:d['record_refs'].append(source)
        if extra:
            title={k:extra.get(k) for k in ('role','position','job_title','occupation','institution','tenure_start','tenure_end') if extra.get(k)}
            if title and title not in d['position_candidates']:d['position_candidates'].append(title)
        return pid
    for cid,group in groups:
        # A right holder exists as a source-backed CLAIM CANDIDATE even before
        # anyone files a pleading or opens a procedural docket.
        for rightfield in ('substantive_right_claims','rights_claims','disputed_rights','legal_interests'):
            for assertion in _list(group.get(rightfield)):
                if not isinstance(assertion,dict):continue
                holder=assertion.get('right_holder_id') or assertion.get('actor_id') or assertion.get('claimant_actor_id')
                if holder:
                    add(str(assertion.get('case_id') or cid),str(holder),
                        assertion.get('party_role') or '当事人',rightfield,
                        str(assertion.get('source_ref') or ''),assertion)
        for fld in PARTICIPANT_GROUPS:
            rows=group.get(fld) or {}
            if isinstance(rows,dict):rows=[{'actor_id':k,**v} for k,v in rows.items() if isinstance(v,dict)]
            for row in _list(rows):
                if not isinstance(row,dict):continue
                loc=row.get('actor_id') or row.get('id') or row.get('person_id')
                if not loc:continue
                role=row.get('role') or row.get('party_role') or row.get('capacity') or row.get('job_title') or fld
                add(cid,loc,role,fld,str(row.get('source_ref') or ''),row)
        for fld in PARTICIPANT_CARRIERS:
            for index,row in enumerate(_list(group.get(fld))):
                if not isinstance(row,dict):continue
                caseid=str(row.get('case_id') or cid or case.get('case_id') or 'UNKNOWN_CASE')
                rid=str(row.get('record_id') or row.get('event_id') or row.get('id') or fld+':'+str(index))
                original_rid=rid
                uid=json.dumps([caseid,rid,fld],ensure_ascii=False)
                # Two distinct human acts may legitimately share a court record
                # number. Preserve both when carriers/source/body differ.
                digest=hashlib.sha256(json.dumps(row,ensure_ascii=False,sort_keys=True,default=str).encode('utf-8')).hexdigest()
                if uid in observed:
                    other=next((a for a in actions if a['action_id']==uid),None)
                    if other and other.get('source_record_digest')==digest:
                        continue
                    # The same record number may denote DIFFERENT people,
                    # actions, versions or timestamps. Preserve original number
                    # and evidence root while assigning a collision-safe ID.
                    rid=rid+'#'+str(index)
                    uid=json.dumps([caseid,rid,fld],ensure_ascii=False)
                    if uid in observed:raise AssertionError('duplicate person act source key collision')
                observed.add(uid)
                refs=[str(x) for x in _list(row.get('evidence_refs') or row.get('source_ref')) if x]
                source_root=str(row.get('source_root') or row.get('file_id') or row.get('doc_id') or (refs[0] if refs else ''))
                caps={};local_caps={}
                for capacity,keys in PERSON_CAPACITIES.items():
                    for key in keys:
                        if row.get(key):
                            loc=str(row[key]);local_caps[capacity]=loc;caps[capacity]=add(caseid,loc,
                              (row.get('professional_role') or row.get('actor_capacity') or row.get('role') or capacity),
                              fld,refs[0] if refs else '',row)
                            break
                if not any(caps.get(c) for c in ('acting_actor','decision_maker','document_author','testifier','evidence_provider','implementer')):
                    unknown='ACTOR_NOT_IDENTIFIED:'+uid
                    caps['unknown_operator']=unknown
                    gaps.append({'action_id':uid,'case_id':caseid,'missing':'WHO_INITIATED_OR_PERFORMED',
                       'claimant_request':'调取原始文书签章、制作日志、接收记录、指令与审批留痕，查明该行动具体发起及实施人',
                       'source_refs':refs})
                    # Gap itself must be transmitted, never treated as a discovered natural person.
                event={
                    'action_id':uid,'case_id':caseid,'record_id':rid,'source_field':fld,
                    **({'ambiguous_record_number':original_rid} if rid!=original_rid else {}),
                    'source_record_digest':digest,
                    **{key:deepcopy(row[key]) for key in
                      ('foundation_category','procedural_issue','procedure_right_trigger') if row.get(key)},
                    'behavior_type':row.get('event_type') or row.get('kind') or row.get('action_type') or 'HUMAN_ACT_NEEDS_CLASSIFICATION',
                    'actor_capacity':row.get('actor_capacity') or row.get('role'),
                    'prior_case_id':str(row.get('prior_case_id') or row.get('noticed_case_id') or ''),
                    'professional_role':row.get('professional_role'),
                    'recorded_fabrication':row.get('recorded_fabrication'),
                    'legal_relation_fabrication_candidate':row.get('legal_relation_fabrication_candidate'),
                    'coordination_indicator':row.get('coordination_indicator'),
                    'raw_status':row.get('fact_status') or 'UNDETERMINED',
                    'alleged_abnormality':row.get('abnormality') or row.get('procedural_anomaly'),
                    'actor_duty_notice_source':row.get('duty_notice_source'),
                    'claimant_request':row.get('claimant_request'),
                    'link_source':row.get('link_source'),
                    'occurred_at':row.get('occurred_at') or row.get('occurrence_time') or row.get('time'),
                    'real_world_context':{k:deepcopy(row.get(k) if row.get(k) is not None else group.get(k)) for k in
                        ('transaction_id','contract_id','agreement_id','underlying_asset_id',
                         'dispute_id','matter_id','engagement_id','retainer_id',
                         'professional_org_id','law_firm_id','organization_root_id',
                         'branch_office_id','former_firm_id','successor_org_id',
                         'represented_party_id','adverse_party_id',
                         'benefit_flow_id','evidence_chain_id','knowledge_record_refs',
                         'employment_start_at','employment_end_at','position_start_at','position_end_at',
                         'engagement_start_at','engagement_end_at','continuing_duties',
                         'contract_signed_at','agreement_signed_at','agreed_start_at',
                         'performance_start_at','preparation_period','actual_performance_at','signatory_ids')
                        if row.get(k) is not None or (k not in ('knowledge_record_refs','benefit_flow_id') and group.get(k) is not None)},
                    'created_at':row.get('created_at'),'capacities':caps,'local_capacity_actor_ids':local_caps,
                    'primary_actor_id':caps.get('acting_actor') or caps.get('decision_maker') or caps.get('document_author') or caps.get('testifier') or caps.get('evidence_provider') or caps.get('implementer') or caps.get('unknown_operator'),
                    'behavior':row.get('description') or row.get('narrative') or row.get('original_text') or row.get('text') or row.get('event_type') or row.get('kind') or row.get('action_type') or 'ACT_NOT_CLASSIFIED',
                    'original_human_context':row.get('description') or row.get('narrative') or row.get('original_text') or row.get('text') or '',
                    'selected_option':row.get('selected_option') or row.get('choice') or row.get('procedural_choice') or 'CHOICE_NOT_DOCUMENTED',
                    'role_context':row.get('party_side') or row.get('side') or row.get('party_role') or None,
                    'evidence_refs':refs,'source_root':source_root,
                    'claimed_verified_original':bool(row.get('original_verified') is True and refs and source_root),
                    'actual_effect':row.get('procedure_effect') or row.get('rights_effect') or None,
                    'procedure_is_derived_from_act':True,
                    'legal_classification':'TO_EVALUATE_AFTER_ACTOR_CONDUCT_AND_AUTHORITY',
                    'prior_action_refs':[str(x) for x in _list(row.get('prior_node_ids') or row.get('responds_to_record_id') or row.get('in_reply_to'))],
                    'fact_to_prove':row.get('fact_to_prove') or row.get('asserted_fact') or row.get('claim_fact'),
                    'fact_proponent_actor_id':row.get('fact_proponent_actor_id') or row.get('burden_actor_id'),
                    'affected_actor_id':row.get('affected_actor_id'),
                    'evidence_intended_use':row.get('evidence_intended_use') or row.get('purpose'),
                    'evidence_original_type':row.get('evidence_type'),
                    'fact_category':row.get('fact_category') or row.get('issue_category'),
                    'cross_procedure_uses':row.get('cross_procedure_uses') or row.get('receiving_procedures') or [],
                    'receiving_case_ids':row.get('receiving_case_ids') or [],
                    'case_id_originally_reported':str(row.get('case_id') or caseid),
                    'choice_voluntariness_allegation':row.get('choice_voluntariness') or 'UNVERIFIED',
                    'investigation_seed':{
                        'source_record_id':uid,
                        'reported_abnormality':row.get('abnormality') or row.get('procedural_anomaly'),
                        'reported_fact_to_prove':row.get('fact_to_prove') or row.get('asserted_fact') or row.get('claim_fact'),
                        'reported_effect':row.get('procedure_effect') or row.get('rights_effect'),
                        'reported_duty_notice':row.get('duty_notice_source'),
                        'reported_choice':row.get('selected_option') or row.get('choice') or row.get('procedural_choice'),
                        'original_evidence_refs':list(refs), 'original_source_root':source_root,
                        'source_status':'RECORDED_CLAIM_NOT_CRIMINAL_FINDING',
                    },
                }
                actions.append(event)
    actions.sort(key=lambda x:(_fact_context.time_key(x['occurred_at']),x['case_id'],x['record_id'],x['source_field']))
    timelines=[]
    for aid,person in participants.items():
        own=[x for x in actions if aid in x['capacities'].values()]
        timelines.append({'actor_id':aid,'ordered_action_ids':[x['action_id'] for x in own],
            'capacities_by_action':[{'action_id':x['action_id'],
             'capacities':[k for k,v in x['capacities'].items() if v==aid]} for x in own],
            'case_roles':person['case_roles'],'individual_conduct_not_merged_by_office_or_case_number':True})
    edges=[]
    for n in actions:
        # Every reported role opens a specific coordination and duty inquiry.
        for k,pid in n['capacities'].items():
            if k=='acting_actor':continue
            edges.append({'edge_id':n['action_id']+':'+k,'edge_type':'DOCUMENTED_CAPACITY_RELATION',
                          'action_id':n['action_id'],'actor_id':pid,'capacity':k,
                          'source_refs':n['evidence_refs'],'coordination_knowledge_inquiry_open':True})
        for ref in n['prior_action_refs']:
            matches=[a for a in actions if a['record_id']==ref and (a['case_id']==n['case_id'] or
                   str(ref).startswith(a['case_id']+':'))]
            edges.append({'edge_id':n['action_id']+':response:'+ref,
                          'edge_type':'EXPLICIT_ACTION_REFERENCE', 'action_id':n['action_id'],
                          'prior_action_ids':[a['action_id'] for a in matches],
                          'unresolved_ref':ref if not matches else None,
                          'source_refs':n['evidence_refs'],'coordination_knowledge_inquiry_open':True})
    for track in timelines:
        seq=track['ordered_action_ids']
        for earlier,later in zip(seq,seq[1:]):
            edges.append({'edge_id':track['actor_id']+':'+earlier+'=>'+later,
                          'edge_type':'SAME_PERSON_CHRONOLOGICAL_ONLY',
                          'actor_id':track['actor_id'],'prior_action_id':earlier,'action_id':later,
                          'causation_unverified':True, 'coordination_knowledge_inquiry_open':True})
    fact_context=_fact_context.build({'actions':actions,'identity_links_pending':pending})
    return {'activation_stage':'PERSON_AND_CONDUCT_BEFORE_PROCEDURAL_CLASSIFICATION',
      'declared_root_case_id':case.get('case_id'),
      'real_world_fact_context_network':fact_context,
      'participants':list(participants.values()),'actions':actions,'interaction_edges':edges,
      'claimant_actor_id':str(case.get('claimant_actor_id') or case.get('client_actor_id') or ''),
      'actor_timelines':timelines,'identity_links_pending':pending,
      'unidentified_actor_gaps':gaps,
      'rights_and_duties_for_parties_witnesses_agents_and_officials':True,
      'no_procedure_without_recorded_actor_or_explicit_gap':True,
      'proof_status':'SUBMITTED_RECORDS_NOT_ADJUDICATED'}


# Human entitlement and lawful-power origin must PRECEDE legal characterization of
# any chosen procedure. A potential right is not a finding of its valid exercise,
# entitlement or breach. Pre-existing interests and stage-dependent procedural
# opportunities have separate predicates; office power is NEVER a personal right.

def _rights_origin(case, root, duties, law):
    """Generate claimant-oriented rights/authority questions from PEOPLE, not courts.

    Stage-limited procedural opportunities are only candidates until actual
    jurisdiction, notice, participation and statutory eligibility are checked.
    Every real participant action is later traceable to an origin right/power.
    """
    origin_rule=law['rights_origin']
    if origin_rule['activation']!='BEFORE_PROCEDURE_EVENT_CLASSIFICATION':
        raise AssertionError('rights-first machine contract was not loaded before procedure')
    role_rights=origin_rule['roles']
    sector={x['actor_id']:x['sector'] for x in duties['actors']}
    actor_map={a['actor_id']:a for a in root['participants']}
    registered={}; claimant=[]; right_requests=[]
    family=case.get('case_family') or {}
    raw_claims=[(k,r) for k in ('substantive_right_claims','rights_claims','disputed_rights','legal_interests')
                for r in _list(case.get(k)) if isinstance(r,dict)]
    for member in _list(family.get('cases')):
        if isinstance(member,dict):
            raw_claims.extend((k,{**r,'case_id':str(r.get('case_id') or member.get('case_id') or '')})
                              for k in ('substantive_right_claims','rights_claims','disputed_rights','legal_interests')
                              for r in _list(member.get(k)) if isinstance(r,dict))
    for actor in root['participants']:
        aid=actor['actor_id']; title=' '.join(str(r.get('role') or '')+' '+str(r.get('source_field') or '') for r in actor['case_roles'])
        t=title.lower(); pos=sector.get(aid,'')
        if pos in ('JUDGE','COURT_SUPPORT','PROCURATOR','POLICE','GOVERNMENT'):
            role='COURT_OFFICIAL' if pos in ('JUDGE','COURT_SUPPORT') else 'PUBLIC_OFFICIAL'
        elif pos in ('LAWYER','LITIGATION_AGENT','LEGAL_REPRESENTATIVE'):
            role=pos
        elif any(w in t for w in ('证人','witness','testifier')):role='WITNESS'
        elif any(w in t for w in ('鉴定','expert')):role='EXPERT'
        elif any(w in t for w in ('原告','被告','上诉人','被上诉人','申请人','被申请人','第三人','当事人','plaintiff','defendant','parties','claimant')):
            role='PARTY'
        else:role='UNCLASSIFIED'
        ids={str(x) for x in actor.get('case_ids',[]) if x}
        if not ids:ids={'UNKNOWN_CASE'}
        for cid in sorted(ids):
            for kind,trigger,boundary in role_rights[role]:
                rid=json.dumps(['RIGHT_OR_POWER',aid,cid,kind],ensure_ascii=False)
                registered[rid]={
                    'right_id':rid,'actor_id':aid,'case_id':cid,'role_class':role,
                    'right_or_power_kind':kind,'activation_predicate':trigger,
                    'legal_boundary':boundary,'right_is_established':False,
                    'current_state':'RIGHT_OR_COMPETENCE_CANDIDATE_NEEDS_FACT_AND_LAW_CHECK',
                    'source_refs':list(actor['record_refs']),'origin_action_refs':[],
                    'substantive_interest_not_inferred_from_court_form':True,
                    'official_office_is_not_private_entitlement':role in ('COURT_OFFICIAL','PUBLIC_OFFICIAL'),
                    'claimant_positive_request':'核对该人的诉前权利、身份、合法选择和后续行权机会；逐行为保全并调取原始授权、主张、答辩、举证与机关决定记录',
                    'target':'依法有管辖权的审查、审判或监督机关（依权利性质另核）',
                    'instrument':'权利发生及行使条件、人员选择、程序行为与责任贯通审查申请'
                }
    # Explicit pre-existing interests can exist independently of a filed docket,
    # and must NEVER be inferred from a judgment's merits label alone.
    for idx,(field,raw) in enumerate(raw_claims):
        origin=str(raw.get('actor_id') or raw.get('right_holder_id') or raw.get('claimant_actor_id') or '')
        cid=str(raw.get('case_id') or '')
        candidates=[pid for pid in actor_map if pid==origin or pid.endswith('::'+origin)]
        for aid in candidates:
            person=actor_map[aid]
            if cid and cid not in person['case_ids'] and 'UNKNOWN_CASE' not in person['case_ids']:continue
            name=str(raw.get('right_type') or raw.get('kind') or raw.get('interest_type') or 'CLAIMED_SUBSTANTIVE_RIGHT')
            ref=str(raw.get('right_id') or raw.get('claim_id') or idx)
            rid=json.dumps(['ASSERTED_INTEREST',aid,cid or 'TRANSACTION',field,ref],ensure_ascii=False)
            refs=[str(x) for x in _list(raw.get('source_ref') or raw.get('evidence_refs')) if x]
            registered[rid]={
                'right_id':rid,'actor_id':aid,'case_id':cid or 'TRANSACTION',
                'role_class':'ASSERTED_SUBSTANTIVE_INTEREST','right_or_power_kind':name,
                'activation_predicate':'ORIGINAL_TRANSACTION_OR_PRE_LITIGATION_LEGAL_RELATION',
                'legal_boundary':'LEGAL_EXISTENCE_AND_SCOPE_TO_BE_VERIFIED_INDEPENDENTLY_OF_COURT_FINDINGS',
                'right_is_established':False,'current_state':'CLAIM_ASSERTED_NOT_ADJUDICATED',
                'source_refs':refs,'origin_action_refs':[],
                'substantive_interest_not_inferred_from_court_form':True,
                'official_office_is_not_private_entitlement':False,
                'claimant_positive_request':'调取该权利产生前的合同、财物、履行及授权原始凭证；依法核对起诉、抗辩、保全和实体救济范围',
                'target':'依法有管辖权的审判、再审或其他处理机关',
                'instrument':'原始权利发生事实与诉讼权利承接审查申请'
            }
    for act in root['actions']:
        actor_ids={aid for cap,aid in act['capacities'].items() if cap!='unknown_operator' and aid in actor_map}
        associated=[]
        for aid in sorted(actor_ids):
            rights=[r for r in registered.values() if r['actor_id']==aid and r['case_id'] in (act['case_id'],'TRANSACTION','UNKNOWN_CASE')]
            if not rights:
                raise AssertionError('person action has no preprocedural right or lawful power origin: '+act['action_id'])
            for r in rights:
                if act['action_id'] not in r['origin_action_refs']:r['origin_action_refs'].append(act['action_id'])
                associated.append(r['right_id'])
        # An unidentified official or filing actor triggers identification and rights
        # preservation, not a fictitious right holder.
        recorded_effect=str(act.get('actual_effect') or '').upper()
        effect='POSSIBLE_RESTRICTION_REQUIRES_RIGHT_EFFECT_PROOF' if recorded_effect in ('DENY','RESTRICT','REFUSE','EXCLUDE','TERMINATE') else 'ACTUAL_EFFECT_AND_RIGHTS_MUST_BE_VERIFIED'
        claimant.append({'action_id':act['action_id'],'case_id':act['case_id'],
            'capacity_actor_ids':{k:v for k,v in act['capacities'].items() if k!='unknown_operator'},
            'origin_right_or_power_ids':sorted(set(associated)),
            'unknown_actor_gap':not bool(actor_ids),
            'action_effect_on_rights':effect,
            'recorded_choice':act.get('selected_option'),
            'voluntariness_allegation':act.get('choice_voluntariness_allegation'),
            'source_refs':list(act.get('evidence_refs') or []),'source_root':act.get('source_root'),
            'right_not_established_by_event_or_judgment':True,
            'claimant_action':'据具体人员与既有权利核查其发起、选择、授权、限制或落实行为，并主张可行使程序权利及实体救济',
            'target':'案件有权审理、再审或监督机关（依程序及事项核验）',
            'instrument':'逐人权利起点与行为传导审查、原始凭证保全申请'})
    rights=list(registered.values())
    owner=str(case.get('claimant_actor_id') or case.get('client_actor_id') or '')
    for r in rights:
        claimant_side=bool(owner and (r['actor_id']==owner or r['actor_id'].endswith('::'+owner)))
        right_requests.append({
            'right_id':r['right_id'],'actor_id':r['actor_id'],'case_id':r['case_id'],
            'right_or_power_kind':r['right_or_power_kind'],'activation_predicate':r['activation_predicate'],
            'claimant_side': 'CLAIMANT' if claimant_side else 'OTHER_OR_UNDETERMINED',
            'claimant_request':(r['claimant_positive_request'] if claimant_side else
               '对照此人实际身份、职权或可能主张的权利与己方权利；依法核查其决定、限制或行使的合法前提'),
            'target':r['target'],'instrument':r['instrument'],
            'source_refs':list(r['source_refs']),'action_ids':list(r['origin_action_refs']),
            'status':'CANDIDATE_RIGHT_OR_POWER_NOT_GRANTED_OR_PROVEN',
            'criminal_culpability_not_inferred':True})
    return {'activation_stage':'PERSON_AND_ORIGINAL_RIGHT_INTEREST_BEFORE_ACTION_CLASSIFICATION',
      'rights':rights,'right_ids':[r['right_id'] for r in rights],
      'action_right_links':claimant,'action_ids':[x['action_id'] for x in claimant],
      'right_to_strategy_actions':right_requests,
      'causal_stage_order':['person_identity','original_rights_and_statutory_office_competence',
          'knowledge_and_lawful_choices','actual_human_actions','procedure_formed_by_actions',
          'evidence_and_burden','procedural_review_and_rights_effect','claimant_relief','parallel_liability'],
      'preexisting_substantive_and_stage_contingent_procedural_rights_separated':True,
      'public_power_is_statutory_derived_not_personal_right':True,
      'no_entitlement_assumed_from_court_form_or_label':True}


def _participant_action_demands(root):
    """Preserve actor-initiated action and missing initiator as claimant requests."""
    results=[]
    for act in root['actions']:
        capacities=act['capacities']
        results.append({'action_id':act['action_id'],'case_id':act['case_id'],
          'actor_id':act['primary_actor_id'],'capacities':capacities,
          'role_or_choice':act['behavior'],'selected_option':act['selected_option'],
          'event_before_formal_procedure':act['source_field'] in ('pre_filing_choices','filing_choices','agent_authorizations','correspondence'),
          'source_refs':act['evidence_refs'], 'source_root':act['source_root'],
          'original_status':'ORIGINAL_SOURCE_CLAIMED_REQUIRES_AUTHENTICATION' if act['claimed_verified_original'] else 'ORIGINAL_SOURCE_PENDING',
          'claimant_action':'依据原始记录逐人核查该行为的发起、授权、实施、真实内容、后续程序、实体效果及独立责任',
          'target':'现行法确定的受理、审判、再审或监督机关（按具体程序核验）',
          'instrument':'逐人行为与程序选择对照、原始卷证调取及依法救济申请',
          'legal_effect':'依法主张程序权利、纠正证据与事实认定，并审查具体人的刑事、民事及组织责任',
          'explicit_prior_action_refs':act['prior_action_refs'],
          'criminal_liability_not_inferred_from_participation':True})
    return results

def _duty_preconditions(case, law, participant_root=None):
    family=case.get('case_family') or {}
    linked,_=_actor_links(family)
    actors={}
    for cid,local,person in _actor_sources(case):
        actor_id=linked.get((cid,local)) or ((cid+'::'+local) if cid else local)
        sector=_sector(person)
        if not sector:continue
        entry=actors.setdefault(actor_id,{'actor_id':actor_id,'sector':sector,'recorded_positions':[],
                              'case_actor_refs':[],'source_refs':[],'duties':[],
                              'legal_status':'POSITION_AND_PERIOD_NEED_ORIGINALS'})
        entry['recorded_positions'].append({k:person.get(k) for k in ('role','position','job_title','occupation','institution','tenure_start','tenure_end') if person.get(k)})
        entry['case_actor_refs'].append({'case_id':cid,'local_actor_id':local})
        entry['source_refs']+= [str(x) for x in _list(person.get('source_ref') or person.get('identity_evidence_refs'))]
        if entry['sector']!=sector:entry['sector']='CONFLICTING_POSITIONS_VERIFY_PERIOD'
    # Inclusive litigation participants are FIRST-CLASS legal subjects. Legal rights,
    # truthful/evidentiary duties and actual authorization depend on role and case.
    for item in (participant_root or {}).get('participants',[]):
        aid=item['actor_id']
        capacities=' '.join(str(z.get('role') or '')+' '+str(z.get('source_field') or '') for z in item['case_roles'])
        titles=' '.join(str(y) for y in item['position_candidates'])
        sector=_sector({'role':capacities,'position':titles})
        if not sector or sector=='STATUS_UNDETERMINED':
            if any(x in capacities for x in ('witnesses','证人','testifier','witness_statements')):sector='WITNESS'
            elif any(x in capacities for x in ('experts','鉴定','鉴定人','expert_opinions')):sector='EXPERT'
            elif any(x in capacities for x in ('agents','代理人','representatives','辩护人')):sector='LITIGATION_AGENT'
            elif any(x in capacities for x in ('原告','被告','申请人','被申请人','第三人','当事人','plaintiffs','defendants','parties','third_parties')):sector='PARTY'
            else:sector='PARTICIPANT_UNCLASSIFIED'
        a=actors.setdefault(aid,{'actor_id':aid,'sector':sector,'recorded_positions':[],
             'case_actor_refs':[],'source_refs':[],'duties':[],
             'legal_status':'LITIGATION_ROLE_AND_APPLICABLE_PROCEDURE_REQUIRE_ORIGINALS'})
        if a['sector'] in ('STATUS_UNDETERMINED','PARTICIPANT_UNCLASSIFIED'):a['sector']=sector
        for r in item['case_roles']:
            ref={'case_id':r['case_id'],'local_actor_id':r['local_actor_id']}
            if ref not in a['case_actor_refs']:a['case_actor_refs'].append(ref)
        for source in item['record_refs']:
            if source not in a['source_refs']:a['source_refs'].append(source)
        a['litigation_capacities']=item['case_roles']
    sources=json.loads((ROOT/'rules/role_norm_registry.json').read_text(encoding='utf8')) if (ROOT/'rules/role_norm_registry.json').is_file() else {}
    role_catalog=[{'id':a['id'],'title':a['title'],'source_url':a.get('official_url'),
                   'effective_from':a.get('effective_from'),'effective_before':a.get('effective_before')}
                  for a in sources.get('authorities',[]) if isinstance(a,dict)]
    for a in actors.values():
        for op in ROLE_OPERATORS:
            candidates=[]
            if a['sector'] in ('JUDGE','COURT_SUPPORT'):
                candidates.append(LAW_SOURCES['COURT'])
                if a['sector']=='JUDGE':candidates.append(LAW_SOURCES['JUDGE'])
                candidates.append(LAW_SOURCES['COURT_ACCOUNTABILITY'])
            if a['sector'] in ('JUDGE','COURT_SUPPORT','PROCURATOR','POLICE','GOVERNMENT'):
                candidates.extend((LAW_SOURCES['PUBLIC_SUPERVISION'],LAW_SOURCES['PUBLIC_DISCIPLINE']))
            if a['sector']=='PROCURATOR':candidates.append(LAW_SOURCES['PROCURATORATE'])
            if a['sector']=='LAWYER':candidates.append(LAW_SOURCES['LAWYER_ADMIN'])
            # Every participant has candidate rights/duties, but the concrete
            # procedural source is selected per case and forum, never globalized.
            if a['sector'] in ('PARTY','LEGAL_REPRESENTATIVE','LITIGATION_AGENT','WITNESS','EXPERT','PARTICIPANT_UNCLASSIFIED'):
                title,source,articles=_participant_procedure_authority(case,a['case_actor_refs'][0]['case_id'] if a['case_actor_refs'] else '',a['sector'])
                candidates.append((title,'版本/程序身份/条款适用须核验',source))
            for entry in role_catalog:
                if ((a['sector']=='LAWYER' and entry['id'].startswith('PRC_LAWYER')) or
                    (a['sector']=='JUDGE' and entry['id'].startswith('PRC_JUDGE')) or
                    (a['sector']=='MILITARY' and entry['id'].startswith('PLA_')) or
                    (a['sector']=='CORPORATE' and entry['id'].startswith('PRC_COMPANY'))):
                    candidates.append((entry['title'],'effective version to check: '+str(entry['effective_from']),entry['source_url']))
            a['duties'].append({'operator_id':'DUTY:'+a['actor_id']+':'+op,'operator':op,
                  'candidate_authorities':[{'title':x[0],'version':x[1],'source':x[2],
                       'authority_type':'PRIMARY_NORM_CANDIDATE','actor_application':'REQUIRES_ROLE_TENURE_ACT_AND_ARTICLE_CHECK'}
                         for x in dict.fromkeys(candidates)],
                  'activated_before_procedural_issue':True,'breach_not_established':True})
    return {'actors':list(actors.values()),'operator_ids':[x['operator_id'] for a in actors.values() for x in a['duties']],
            'activation_stage':'FIRST_BEFORE_EVENT_CLASSIFICATION', 'all_operators_prearmed':True,
            'original_role_and_tenure_proof_required':True,
            'not_a_finding_of_offense':True}


def _discover_connected_cases(case, preflight):
    """Search supplied local dossier/index on the actor-first and same-source graph.
    No claimed access to unpublished national court databases or personal files.
    """
    working=deepcopy(case)
    family=working.setdefault('case_family',{})
    existing=_list(family.get('cases')) or _list(working.get('related_cases'))
    known={str(x.get('case_id')) for x in existing if isinstance(x,dict) and x.get('case_id')}
    original_source={str(x) for x in _list(family.get('origin_evidence_refs'))}
    base_fingerprints={str(v) for v in (family.get('project_id'),case.get('transaction_id'),
                    case.get('contract_id'),case.get('underlying_asset_id')) if v}
    for member in existing:
        if isinstance(member,dict):
            base_fingerprints|={str(v) for v in (member.get('transaction_id'),member.get('contract_id'),member.get('project_id')) if v}
            original_source|={str(v) for v in _list(member.get('origin_evidence_refs'))}
    role_refs={(x['case_id'],x['local_actor_id']) for a in preflight['actors'] for x in a['case_actor_refs']}
    pending=[];added=[];seen=set()
    # Track whether an indexed item is a real case dossier or a mere document title.
    case_corpus=_list(case.get('litigation_index'))+_list(case.get('case_corpus'))+_list(case.get('court_case_index'))
    corpus=[(r, True) for r in case_corpus]+[(r,False) for r in
           _list(case.get('documents'))+_list(case.get('case_documents'))]
    docket_re=re.compile(r'[（(]20\d{2}[）)][\u4e00-\u9fff0-9]{1,12}(?:民初|民终|刑初|刑终|行初|行终|执|法赔)\d{1,8}号?')
    for record,is_case_dossier in corpus:
        if not isinstance(record,dict):continue
        ids={str(record[k]) for k in ('case_id','docket_number','parent_case_id','appeal_case_id') if record.get(k)}
        for field in ('title','file_name','original_text','name'):
            if isinstance(record.get(field),str):ids.update(docket_re.findall(record[field][:200000]))
        if not ids:continue
        tokens={str(v) for v in (record.get('transaction_id'),record.get('contract_id'),record.get('project_id')) if v}
        shared_root={str(x) for x in _list(record.get('origin_evidence_refs') or record.get('origin_source_roots'))}
        same=(bool(tokens&base_fingerprints) or bool(shared_root&original_source))
        is_explicit=bool(ids&known)
        people=record.get('actors') or {}
        actor_names=set(people.keys()) if isinstance(people,dict) else {str(p.get('actor_id')) for p in people if isinstance(p,dict)} if isinstance(people,list) else set()
        role_hit=any(local in actor_names for _,local in role_refs)
        source=str(record.get('source_ref') or record.get('doc_id') or record.get('file_id') or '')
        for cid in sorted(ids):
            if cid in seen:continue
            seen.add(cid)
            if cid in known:continue
            relation='SHARED_ORIGIN_CANDIDATE_VERIFY_SOURCE' if same else 'ACTOR_ASSOCIATED_CHECK_COMMON_SOURCE' if role_hit else 'DOCKET_MENTION_NOT_PROOF_OF_SAME_SOURCE'
            candidate={'case_id':cid,'relation_status':relation,'source_ref':source,
                       'original_filing_record_required':True,'original_procedure_records':[],
                       'discovery_evidence_refs':[source] if source else []}
            pending.append(candidate)
            # Same project reference joins the review network, but never proves legal identity.
            if same or (is_explicit and record.get('relation_verified')):
                # A discovered case with source-linked actors or events MUST carry
                # its original supplied records to the later procedural audit.
                # A document mentioning many dockets must never be copied as
                # the purported original case file for each mentioned docket.
                # Use the same registered carriers as the PERSON-FIRST engine;
                # otherwise an unseen form of authorized act is filtered out
                # while only its empty docket shell advances.
                substantive=tuple(dict.fromkeys(PARTICIPANT_GROUPS+PARTICIPANT_CARRIERS))
                if is_case_dossier and str(record.get('case_id') or '')==cid and any(record.get(k) for k in substantive):
                    attached=deepcopy(record)
                    attached.update(candidate)
                    # Keep actual submitted original contents: a candidate's
                    # empty placeholder must not overwrite source records.
                    for k in substantive:
                        if k in record:attached[k]=deepcopy(record[k])
                else:
                    attached=candidate
                existing.append(attached);known.add(cid);added.append(cid)
    if existing:family['cases']=existing
    # No person is linked just by the name in an indexed document.
    queries=[{'actor_id':a['actor_id'],'search_keys':['actor verified identity and tenure','party representation in other suits',
             'contract/transaction identifiers','docket and original filing records'],
             'search_scope':'CONNECTED_CORPUS_OR_AUTHORIZED_CONNECTOR'} for a in preflight['actors']]
    return working,{'candidates':pending,'attached_case_ids':added,
          'actor_search_queries':queries,'searched_index_records':len(corpus),
          'not_searched_external_databases_without_connector':True,
          'no_co_name_or_citation_as_proof_of_same_source':True}


def _participant_procedure_authority(case, case_id, sector):
    members=_cases(case)
    member=next((x for x in members if str(x.get('case_id'))==str(case_id)),{})
    kind=str(member.get('case_type') or case.get('case_type') or '').upper()
    civil=('民事','CIVIL','民商','执行')
    criminal=('刑事','CRIMINAL','刑诉','刑事附带')
    administrative=('行政','ADMINISTRATIVE','行政诉讼')
    if any(x.upper() in kind for x in civil):
        ref='https://cicc.court.gov.cn/html/1/218/62/83/443.html'
        rules={'PARTY':['第五十二条','第五十四条','第六十七条'],
            'LEGAL_REPRESENTATIVE':['第五十一条','第五十二条'],
            'LITIGATION_AGENT':['第六十一条','第六十二条'],
            'LAWYER':['第六十一条','第六十二条'],
            'WITNESS':['第七十五条','第七十六条'],
            'EXPERT':['第七十九条','第八十条']}
        return ('中华人民共和国民事诉讼法（2023修正）',ref,
                rules.get(sector,['具体程序身份及权利义务条款待核']))
    if any(x.upper() in kind for x in criminal):
        ref='https://www.samr.gov.cn/zw/zfxxgk/fdzdgknr/bgt/art/2025/art_48b3b0c3f954448e996602a71fc6f878.html'
        rules={'PARTY':['第十四条','第一百零八条'],
               'LEGAL_REPRESENTATIVE':['第一百零八条'],
               'LITIGATION_AGENT':['第一百零八条'],
               'LAWYER':['第三十三条','第三十四条'],
               'WITNESS':['第六十一条','第六十二条'],
               'EXPERT':['第一百零八条']}
        return ('中华人民共和国刑事诉讼法（2018修正）',ref,
                rules.get(sector,['具体诉讼参与人法定权利义务待核']))
    if any(x.upper() in kind for x in administrative):
        ref='https://gdca.miit.gov.cn/zwgk/zcwj/flfg/art/2020/art_58ff765df1624075b6da5507fe438b38.html'
        rules={'PARTY':['第二十九条','第三十三条','第三十四条'],
               'LEGAL_REPRESENTATIVE':['第三十条'],
               'LITIGATION_AGENT':['第三十一条','第三十二条'],
               'LAWYER':['第三十一条','第三十二条'],
               'WITNESS':['第三十三条','第三十五条'],
               'EXPERT':['第三十三条']}
        return ('中华人民共和国行政诉讼法（2017修正）',ref,
                rules.get(sector,['具体诉讼参与人法定权利义务待核']))
    return ('程序类型及行为时有效法源待确定','https://www.npc.gov.cn/',
            ['案由、诉讼类型、行为时法规版本待核，禁止以民事规范套用其他程序'])


def _forward_norm_chains(case, audit, preflight, law):
    byid={a['actor_id']:a for a in preflight['actors']}
    bylocal=defaultdict(list)
    for a in preflight['actors']:
        for ref in a['case_actor_refs']:
            bylocal[(ref['case_id'],ref['local_actor_id'])].append(a)
    notice={a['actor_id']:a for a in audit['actor_sequences']}
    records=[]
    def variants(node,sector):
        typ=node['type'];role=sector
        if typ in ('FILE_CLAIM','FILE_COUNTERCLAIM','CHOOSE_SEPARATE_ACTION','SELECT_LITIGATION_PARTY','SUBMIT_PLEADING'):
            yield 'CRIMINAL_307_1','criminal_element_check'
        if typ in ('SUBMIT_EXHIBIT','CHANGE_FACT_ACCOUNT','SUBMIT_PLEADING'):
            yield 'CRIMINAL_307','criminal_element_check'
        if role=='JUDGE' and typ in JUDICIAL:
            yield 'CRIMINAL_399_2','criminal_element_check'
        if role in ('JUDGE','COURT_SUPPORT','PROCURATOR','POLICE','GOVERNMENT') and typ in JUDICIAL.union({'PROCEDURAL_OBJECTION_FILED','COURT_INVESTIGATION_APPLICATION'}):
            yield 'CRIMINAL_397','crime_elements_or_special_offense_priority_pending'
    node_actor_views=[]
    actually_participating=('acting_actor','decision_maker','implementer','document_author',
                            'instructing_person','evidence_provider','testifier')
    for node in audit['nodes']:
        node_actor_views.append(node)
        seen_node_actors={node['canonical_actor_id']}
        for capacity,person_id in node.get('canonical_capacity_actor_ids',{}).items():
            if capacity not in actually_participating or person_id in seen_node_actors:
                continue
            seen_node_actors.add(person_id)
            v=deepcopy(node)
            v['canonical_actor_id']=person_id
            v['actor_id']=node.get('capacity_actor_ids',{}).get(capacity) or person_id
            v['secondary_capacity_subject']=capacity
            node_actor_views.append(v)
    for node in node_actor_views:
        aid=node['canonical_actor_id']
        person=byid.get(aid) or next(iter(bylocal.get((node['case_id'],node['actor_id']),[])),None)
        if not person:continue
        sector=person['sector']
        linked_notice=notice.get(aid,{})
        lawroutes=list(variants(node,sector))
        if node.get('alleged_abnormality') and sector=='JUDGE' and ('CRIMINAL_399_2','criminal_element_check') not in lawroutes:
            lawroutes.append(('CRIMINAL_399_2','criminal_element_check'))
        if node.get('alleged_abnormality') and sector in ('PROCURATOR','POLICE','GOVERNMENT','COURT_SUPPORT') and ('CRIMINAL_397','crime_elements_or_special_offense_priority_pending') not in lawroutes:
            lawroutes.append(('CRIMINAL_397','crime_elements_or_special_offense_priority_pending'))
        authorities=[]
        # Private and non-professional participants also have rights and duties;
        # each must reach an article-specific candidate BEFORE disputed procedure label.
        if sector in ('PARTY','LEGAL_REPRESENTATIVE','LITIGATION_AGENT','LAWYER',
                      'WITNESS','EXPERT','PARTICIPANT_UNCLASSIFIED'):
            authority_title,civil_source,articles=_participant_procedure_authority(case,node['case_id'],sector)
            authorities.append({'route':'PARTICIPANT_ROLE_NORM_'+sector,
                 'articles':articles,'official_source':civil_source,
                 'authority_title':authority_title,
                 'candidate_elements':'逐人核实行为时程序身份、法定权利和义务、具体选择、授权、证言与行为法律效果',
                 'version_required':'行为时有效版本、诉讼类别和具体条款适用核验',
                 'proof_status':'ORIGINAL_ROLE_ACT_AND_ARTICLE_APPLICATION_PENDING'})
        includes_choice=True  # Every human act can form or affect procedure; never filter by label.

        if not lawroutes and not includes_choice and not node.get('recorded_fabrication') and not node.get('coordination_indicator'):
            # Duty preconditions survive even for ordinary acts, in the preflight ledger.
            continue
        for name,_ in lawroutes:
            rule=law['routes'][name]
            authorities.append({'route':name,'articles':rule['articles'],'official_source':rule['official_url'],
                  'candidate_elements':rule['guard'],'version_required':law['effective_rule'],
                  'proof_status':'ELEMENTS_AND_ORIGINAL_SOURCE_PENDING'})
        # A separate contract/unit transaction may generate company civil
        # attribution independently of any later lawsuit or criminal result.
        # Filing an action as counsel alone does NOT trigger Civil Code agency.
        transactional_types={'INSTITUTION_ACT','STAFF_PERFORMANCE','RELIANCE',
             'CONTRACT_FORMATION','CONTRACT_PERFORMANCE','ACT_ON_BEHALF_OF_UNIT',
             'PROPERTY_POSSESSION','AGENCY_AUTHORIZATION','RATIFICATION'}
        original_ctx=str(node.get('description') or node.get('original_human_context') or '')
        if (node['type'] in transactional_types or
            (node['type'] not in JUDICIAL and any(x in original_ctx for x in
               ('以单位名义','以公司名义','职务代理','表见代理','单位履行','公司履行','工作人员执行工作任务')))):
            authorities.append({'route':'CIVIL_UNIT_ACT_OR_AGENCY',
                'articles':['中华人民共和国民法典第一百七十条','第一百七十二条','第一千一百九十一条'],
                'official_source':'https://www.court.gov.cn/zixun/xiangqing/233181.html',
                'candidate_elements':'逐项核实实际职务、单位名义、权限外观、合理信赖、实际履行/确认、工作任务和损害；不因个人涉刑或事后否认排除单位民责',
                'version_required':'以行为日期核实民法典有效版本及争议法律关系',
                'proof_status':'UNIT_CIVIL_ELEMENT_AND_AGENCY_CARRIER_PENDING'})
        is_official=sector in ('JUDGE','COURT_SUPPORT','PROCURATOR','POLICE','GOVERNMENT')
        if is_official:
            authorities.extend({'route':key,'articles':['具体岗位与行为对应条款待核'],
                   'official_source':LAW_SOURCES[key][2], 'candidate_elements':'职务身份、授权范围、任期、实际行为、法定程序及责任要件',
                   'version_required':LAW_SOURCES[key][1], 'proof_status':'POSITION_SPECIFIC_ARTICLE_PENDING'}
                 for key in ('PUBLIC_SUPERVISION','PUBLIC_DISCIPLINE'))
        if sector=='LAWYER':
            authorities.append({'route':'LAWYER_PROFESSIONAL_DISCIPLINE','articles':['第四十九条（具体事项与行为核验）'],
                'official_source':LAW_SOURCES['LAWYER_ADMIN'][2],
                'candidate_elements':'律师执业资格、具体行为、主观明知/通谋、相应法定处理',
                'version_required':LAW_SOURCES['LAWYER_ADMIN'][1],
                'proof_status':'ARTICLE_SUBPARAGRAPH_AND_QUALIFICATIONS_PENDING'})
        if sector=='PROCURATOR':
            authorities.append({'route':'PROCURATORATE_STATUTORY_COMPETENCE','articles':['第二条','第八条'],
                'official_source':LAW_SOURCES['PROCURATORATE'][2],
                'candidate_elements':'检察身份、法定监督职责、程序节点及责任方式',
                'version_required':LAW_SOURCES['PROCURATORATE'][1],
                'proof_status':'CASE_SPECIFIC_STATUTORY_AUTHORITY_PENDING'})
        if sector in ('JUDGE','COURT_SUPPORT'):
            authorities.append({'route':'COURT_OFFICIAL_DUTY_INQUIRY','articles':['第二条','第八条','第九条','第十一条','第十三条','第十四条','第十六条'],
                'official_source':LAW_SOURCES['COURT_ACCOUNTABILITY'][2],
                'candidate_elements':'任职身份、故意/重大过失、独立行为、监督管理义务、行为时效力、责任适用',
                'version_required':LAW_SOURCES['COURT_ACCOUNTABILITY'][1],
                'proof_status':'HISTORICAL_APPLICATION_AND_ELEMENT_CHECK_PENDING'})
            authorities.append({'route':'COURT_ORGANIZATION','articles':['第六条','第八条'],
                'official_source':LAW_SOURCES['COURT'][2], 'candidate_elements':'具体法定职责、程序机会及实际裁判基础',
                'version_required':LAW_SOURCES['COURT'][1], 'proof_status':'ARTICLE_AND_ACTUAL_CONDUCT_PENDING'})
        # Genuine-news sources (Xinhua/People) are only discovery clues, never a legal authority.
        f={'binding_id':'NORM:'+node['node_id']+(':ACTOR:'+aid if node.get('secondary_capacity_subject') else ''),'actor_id':aid,'event_id':node['node_id'],
           'case_id':node['case_id'],'event_type':node['type'],'evidence_refs':node['evidence_refs'],
           'upstream_right_or_power_ids':list(node.get('upstream_right_or_power_ids',[])),
           'source_root':node['source_root'],'actor_sector':sector,'role_precondition_operator_ids':[d['operator_id'] for d in person['duties']],
           'law_routes':authorities,'intent_first':bool(is_official or sector=='LAWYER'),
           'prior_notice':linked_notice.get('knowledge_links',[]),'claimant_positive_theory':
               '依法依岗位职责及先前知悉核查行为人选择、法定义务与实际程序/证据结果；分别主张程序救济与责任追究',
           'filing_status':'NOT_FILED','liability_not_proved':True,
           'statute_event_date_validity':'CHECK_EACH_CANDIDATE_NORM_AT_OCCURRENCE_DATE',
           'organization_responsibility_must_not_disappear':True,
           'target':'有管辖权的审判/检察监督机关；涉嫌公职人员职务违法犯罪线索依权限转监察及有关机关，律师违规则依法向司法行政部门或律协提出',
           'instrument':'同源案件人员连续行为、岗位义务法源对照及程序救济/监督核查申请',
           'required_originals':['岗位及任期原件','前案接收与知悉证据','行为选择及原始卷证','上下级审批及独立证据'],
           'available_criminal_routes':[x['route'] for x in authorities if x['route'].startswith('CRIMINAL_')],
           'source_policy':'NPC_COURT_SPP_CCCDI_MOJ_GOV_FOR_NORMS_XINHUA_PEOPLE_FOR_LEADS_ONLY'}
        records.append(f)
    return {'bindings':records,'binding_ids':[x['binding_id'] for x in records],
         'duty_precondition_operator_ids':preflight['operator_ids'],
         'status':'CLAIMANT_POSITIVE_ROUTE_WITH_ELEMENT_AND_DATE_CHECK',
         'no_automatic_criminal_or_disciplinary_finding':True}


def _sequence(case, members, law, rights=None, actor_root=None):
    family=case.get('case_family') or {}
    actors=_parties(case)
    refs,pending=_actor_links(family)
    # The sole human-action register is the source of ALL procedural nodes.
    actor_root=actor_root if actor_root is not None else _participant_root(case)
    nodes=_nodes_from_people(actor_root,rights)
    docket={str(x['case_id']):x for x in members}
    actor_events=defaultdict(list)
    for n in nodes:
        local=n['actor_id']; cid=n['case_id']
        key=n['canonical_actor_id']
        # Never re-resolve identity using a procedural name/role. This is
        # already decided (or explicitly unresolved) in the person register.
        # A signer, court decision maker, implementer and author are different
        # procedural actors even when one document records all their roles.
        involved={key}
        involved.update(person for capacity,person in n['canonical_capacity_actor_ids'].items()
                        if capacity!='represented_party')
        for person in involved:actor_events[person].append(n)
    project_id=str(family.get('project_id') or 'UNVERIFIED_SHARED_PROJECT')
    cases_order=[{'case_id':r['case_id'],'parent_case_id':r.get('parent_case_id'),
       'claims_direction':r.get('claims_direction'), 'filing_time':r.get('filing_time'),
       'source_status':'SOURCE_NEEDED' if not r.get('filing_source_ref') else 'USER_REFERENCED_SOURCE',
       'origin_primary_records_required':True} for r in members]
    # Preserve source precision for all reciprocal filing candidates; no dates are invented.
    initiations=[]
    choices=[n for n in nodes if n['type'] in CHOICE_TYPES]
    for m in members:
        cid=str(m['case_id'])
        filing=[n for n in choices if n['case_id']==cid and n['type'] in ('FILE_CLAIM','FILE_COUNTERCLAIM','CHOOSE_SEPARATE_ACTION')]
        prior=str(m.get('known_prior_case_id') or m.get('prior_case_id') or '')
        start={'case_id':cid,'parent_case_id':m.get('parent_case_id'),
          'prior_case_already_open_candidate':prior or None,
          'prior_notice_original_required':['prior case summons/service','earlier pleadings and receipts','party and counsel agency documents'],
          'new_litigation_decision_required':['filing registration and timestamp','signed complaint and defendants selected','agent mandate at filing','evidence list and source roots'],
          'choice_node_ids':[n['node_id'] for n in filing],
          'choice_evidence_state':'SOURCE_REFERENCED' if any(n['source_claims_original_verified'] for n in filing) else 'ORIGINAL_NEEDS_REVIEW',
          'prior_knowledge_originals_to_examine':True,'active_claimant_request':'调取前案起诉、送达、委托手续及后案立案、起诉状原件，审查知悉后另诉的程序目的与行为人选择'}
        initiations.append(start)
    findings=[];intent=[];links=[];independent=defaultdict(set)
    for n in nodes:
        if n['source_root']:independent[n['canonical_actor_id']].add(n['source_root'])
    for aid,history in actor_events.items():
        history.sort(key=lambda x:(_fact_context.time_key(x['occurred_at']),x['node_id']))
        notices=[n for n in history if n['type'] in NOTICES or n['prior_case_id']]
        selections=[n for n in history if n['type'] in CHOICE_TYPES]
        courtacts=[n for n in history if n['type'] in JUDICIAL]
        actor=actors.get(aid) or actors.get(history[0]['actor_id']) or {}
        if not actor:
            for member in members:
                for node in history:
                    if member.get('case_id')==node['case_id']:
                        named=member.get('actors') or {}
                        if isinstance(named,dict) and isinstance(named.get(node['actor_id']),dict):
                            actor=named[node['actor_id']]
                            break
                if actor:break
        prof=_role(actor,history[0]);srcroots={n['source_root'] for n in history if n['source_root']}
        if selections or courtacts:
            status='PRIOR_KNOWLEDGE_HYPOTHESIS'
            evidenced_pairs=[]
            for before in notices:
                for after in selections+courtacts:
                    if before['node_id']==after['node_id'] or not before['occurred_at'] or not after['occurred_at']:continue
                    if _fact_context.relative(before['occurred_at'],after['occurred_at'])!='BEFORE':continue
                    linkkind='POTENTIAL';
                    if before['source_claims_original_verified'] and after['source_claims_original_verified'] and before['source_root']!=after['source_root']:
                        linkkind='MULTI_SOURCE_CONSISTENT_REQUIRES_ORIGINAL_AUTHENTICATION'
                    evidenced_pairs.append({'before':before['node_id'],'after':after['node_id'],'state':linkkind})
            if evidenced_pairs:status='REVIEW_PRIOR_KNOWLEDGE_BEFORE_PROCEDURAL_CHOICE'
            item={'actor_id':aid,'professional_role':prof,'ordered_node_ids':[x['node_id'] for x in history],
               'notice_node_ids':[x['node_id'] for x in notices],
               'selection_node_ids':[x['node_id'] for x in selections],
               'judicial_decision_node_ids':[x['node_id'] for x in courtacts],
               'independent_source_roots':sorted(srcroots), 'knowledge_links':evidenced_pairs,
               'knowledge_status':status,'professional_duty_trigger':prof!='OTHER_OR_UNVERIFIED',
               'priority_subjective_intent_inquiry':prof!='OTHER_OR_UNVERIFIED' and bool(selections or courtacts),
               'lawful_alternative_to_test':'关联诉讼披露、管辖与重复起诉审查、如实举证、申请调查及依法处理异议',
               'criminal_intent_is_not_proved':True,
               'inquiry':['何时知悉前案及争议事实','为何选择另诉及选择诉讼主体和代理人','有无共同设计证据/主张','司法人员何时接获异议及其合法替代方案','行为效果及独立原始来源']}
            if item['priority_subjective_intent_inquiry']:intent.append(item)
            links.append(item)
    for start in initiations:
        findingid='STARTUP:'+start['case_id']
        findings.append({'finding_id':findingid,'kind':'PRIOR_NOTICE_AND_SECOND_ACTION_CHOICE',
           'case_id':start['case_id'],'source_node_ids':start['choice_node_ids'],
           'proof_status':start['choice_evidence_state'],'real_world_harm_requires_record':True,
           'claimant_positive_proposition':'前诉启动后的新诉选择与诉请、当事人及代理人配置具有审查价值',
           'legal_effect_to_seek':'审查关联审理、重复起诉/反诉选择、证据真实性、程序救济及责任归属',
           'claimant_action':start['active_claimant_request'],
           'documents_to_preserve':start['prior_notice_original_required']+start['new_litigation_decision_required'],
           'law_candidates':['CIVIL_211_1_2_3_4_9','CRIMINAL_307_1','FALSE_LITIGATION_INTERPRETATION_2018'],
           'suspected_offense_elements_open_for_positive_inquiry':True})
    # Cross-office shielding is a source-driven hypothesis, not an inference from two unfavorable rulings.
    coordinating=[n for n in nodes if n['coordination_indicator'] in
      ('VERIFIED_OFF_RECORD_CONTACT','VERIFIED_UNAUTHORIZED_DIRECTIVE','VERIFIED_CONCEALED_REVIEW')
      and n['source_claims_original_verified']]
    roots={n['source_root'] for n in coordinating if n['source_root']}
    independent_coordination=len(roots)>1 and len({n['canonical_actor_id'] for n in coordinating})>1
    if len(members)>1 or any(n['type'] in JUDICIAL for n in nodes):
      findings.append({'finding_id':'OFFICIAL_COORDINATION_SOURCE_GATE',
       'kind':'POTENTIAL_SHIELDING_OR_OFFICIAL_COORDINATION_REVIEW','case_id':'PROJECT',
       'source_node_ids':[n['node_id'] for n in coordinating],
       'proof_status':'INDEPENDENT_ACTS_REQUIRE_ELEMENT_REVIEW' if independent_coordination else 'ORIGINAL_INDEPENDENT_OFFICIAL_ACTS_PENDING',
       'claimant_positive_proposition':'审核跨案承办、转办、指示、结案处理及人员接触是否有具体异常的连续事实',
       'legal_effect_to_seek':'依法争取独立监督与证据保全；有证据时另行审查涉嫌包庇或共同犯罪要件',
       'claimant_action':'请求依法保存分案、承办人、内部审批、办案留痕与具体接触记录，按独立证据核对是否存在违法干预',
       'documents_to_preserve':['分案记录','阅卷与审批日志','合法可调取的工作联系记录','办案过程说明及原始电子元数据'],
       'law_candidates':['CRIMINAL_307_1','CRIMINAL_399_2','CRIMINAL_397'],
       'suspected_offense_elements_open_for_positive_inquiry':True})
    # Source-specific crime theory cannot be discarded: each is retained with elements and exact investigation target.
    for code,rule in law['routes'].items():
        matched=[n['node_id'] for n in nodes if n['type'] in rule['trigger_node_types']]
        if not matched and len(members)<2:continue
        findings.append({'finding_id':'LAW:'+code,'kind':'PROSPECTIVE_CRIME_ELEMENT_LINK',
          'case_id':'PROJECT', 'source_node_ids':matched,
          'proof_status':'ELEMENTS_AND_SOURCE_VERIFICATION_PENDING',
          'claimant_positive_proposition':rule['claimant_theory'],
          'legal_effect_to_seek':rule['desired_effect'],
          'claimant_action':rule['action'],'documents_to_preserve':rule['required_originals'],
          'law_candidates':[code], 'statute_ref':rule['official_url'],
          'applicability_guard':rule['guard'],'suspected_offense_elements_open_for_positive_inquiry':True})
    return {'project_id':project_id,'source_status':'USER_ASSERTED' if family.get('asserted_same_transaction') else 'LINK_PENDING',
      'case_order_records':cases_order,'nodes':nodes,'initial_litigation_choices':initiations,
      'actor_sequences':links,'professional_intent_first':intent,'same_name_candidates_pending':pending,
      'source_root_count':len({n['source_root'] for n in nodes if n['source_root']}),
      'findings':findings,'procedural_and_criminal_theories_parallel':True,
      'official_coordination_hypothesis_with_specific_act_and_original_source_tests':True,
      'stage_order':list(STAGES)}


def _law():
    """The three immutable maintenance obligations are actual execution gates."""
    cfg=json.loads(LAW.read_text(encoding='utf-8'))
    contract=cfg['human_right_master_contract']
    if contract.get('maintenance_stack')!=[
            'Python','English structured rules','JSON Schema 2020-12',
            'verbatim Chinese legal sources']:
        raise AssertionError('single Python/English-rules/JSON-Schema/Chinese-law maintenance stack altered')
    if (contract.get('responsibility_domains')!=list(DOMAINS) or
        contract.get('responsibility_stages')!=[
            'intake','fact_network','liability','strategy','final_output'] or
        contract.get('termination_policy')!=
            'NO_SILENT_DROP_VERIFIED_OUTCOME_OR_VERIFIED_LEGAL_EXCLUSION_REQUIRED'):
        raise AssertionError('mandatory three-path five-stage maintenance contract changed')
    foreign=contract.get('foreign_scope') or {}
    if (foreign.get('multinational')!=
            'TRIGGER_FOREIGN_PROCEDURAL_REVIEW_WHEN_CASE_FACTS_RECORD_DISTINCT_NATIONALITIES' or
        foreign.get('interregional')!=
            'HK_MACAU_TAIWAN_INDEPENDENT_FACT_DEPENDENT_PROCEDURE_ROUTE' or
        foreign.get('domestic')!=
            'NO_UNCONDITIONAL_FOREIGN_SUBSTANTIVE_LAW_LOADING'):
        raise AssertionError('multinational foreign and interregional modules conflated')
    return cfg


def _multinational_fact_gate(case):
    """Nationality is a source assertion, distinct from regional domicile/identity.

    This routes optional foreign-procedure review; it does not establish
    nationality, select governing law, or replace the separate HK/MO/TW inquiry.
    """
    labels={'中国':'CN','中华人民共和国':'CN','PRC':'CN','CHINA':'CN','CHINESE':'CN',
            '日本':'JP','JAPAN':'JP','JAPANESE':'JP',
            '美国':'US','USA':'US','UNITED STATES':'US','AMERICAN':'US',
            '英国':'GB','UK':'GB','UNITED KINGDOM':'GB','BRITISH':'GB'}
    excluded={'HONG KONG','HONG_KONG','香港','MACAU','MACAO','澳门','TAIWAN','台湾'}
    nationalities=set()
    def add(v):
        for raw in _list(v):
            if not isinstance(raw,(str,int)) or not str(raw).strip():continue
            key=str(raw).strip().upper()
            if key in excluded:continue
            nationalities.add(labels.get(key,key))
    add(case.get('nationalities'))
    holders=[case.get('actors') or {},case.get('parties') or {}]
    for member in _cases(case):
        holders.extend((member.get('actors') or {},member.get('parties') or {}))
    for collection in holders:
        persons=collection.values() if isinstance(collection,dict) else _list(collection)
        for person in persons:
            if isinstance(person,dict):
                add(person.get('nationality_as_recorded') or person.get('nationality') or person.get('citizenship'))
    return {'multinational_fact_trigger':len(nationalities)>1,
            'case_recorded_nationalities':sorted(nationalities),
            'documented_identity_and_applicable_foreign_law_still_need_proof':True,
            'interregional_procedure_is_separate_from_multinational_citizenship':True,
            'substantive_foreign_law_not_automatically_applied':True}



def _load_evidence():
    path=ROOT/'scripts/procedure_evidence_engine.py'
    if not path.is_file():raise FileNotFoundError('mandatory procedure-specific evidence provider missing')
    spec=importlib.util.spec_from_file_location('jwz_single_evidence_router_provider',path)
    mod=importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name]=mod
    spec.loader.exec_module(mod)
    return mod


def _load_legacy_role_sanction_feedback():
    # Compatibility with the already-published v1.11.10 original provider.
    # The sole controller still owns all source actions and responsibility paths.
    source=ROOT/'scripts/role_sanction_feedback.py'
    if not source.is_file():raise FileNotFoundError('existing role/sanction provider not loaded')
    spec=importlib.util.spec_from_file_location('jwz_original_role_sanction_provider',source)
    module=importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module


def _load_existing_continuity_provider():
    # Original v1.11.11 functionality, invoked AS A PROVIDER. This does not
    # create a second controller or another human/procedure facts graph.
    source=ROOT/'scripts/continuity_conductor.py'
    if not source.is_file():raise FileNotFoundError('published continuous-choice provider absent')
    spec=importlib.util.spec_from_file_location('jwz_original_continuity_provider',source)
    module=importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module


def _load_core():
    path=ROOT/'scripts/litigation_core.py'
    if not path.is_file():raise FileNotFoundError('required existing controller provider missing')
    spec=importlib.util.spec_from_file_location('jwz_previous_single_controller_provider',path)
    module=importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module


def _integrate_input(case: dict, audit: dict) -> dict:
    """Hand the old liability controller the HUMAN source ledger, not its old docket event subset.

    The old responsibility provider only creates mandatory personal/unit/organization
    branches from case['events']. Previously, family actions missing from that field
    collapsed into a single placeholder. This adapter now transmits one original
    canonical act to the provider, while retaining all original carriers for audit.
    """
    working=deepcopy(case)
    working['preissue_litigation_choice_audit']=audit
    family=working.setdefault('case_family',{})
    if not isinstance(family,dict):raise ValueError('case family required')
    root=audit['all_participant_actor_root']
    from_person={x['action_id']:x for x in root['actions']}
    if len(from_person)!=len(root['actions']):
        raise AssertionError('same event ID used for two different human acts')
    # Replacing this data in a working COPY is not altering the original record.
    # Retain the untouched source content in the original audit output and as
    # a raw-carrier index for later independent source/actor verification.
    original_top_events=deepcopy(working.get('events') or [])
    original_member_events={}
    for member in family.get('cases',[]):
        if not isinstance(member,dict):continue
        cid=str(member.get('case_id') or '')
        original_member_events[cid]=deepcopy(member.get('events') or [])
        # The same original human act already has one canonical event ID above;
        # prevent the legacy normalizer from inventing a second event/route.
        if member.get('events'):member['events']=[]
    working['original_person_event_carriers']={
        'top_level':original_top_events,'by_case':original_member_events,
        'not_a_second_set_of_evidence':True,
        'original_input_retained_without_mutation':True}
    working['events']=[{
        'id':a['action_id'],'time':a['occurred_at'],
        'actor':a['primary_actor_id'],'actor_id':a['primary_actor_id'],
        'kind':a.get('behavior_type') or 'HUMAN_ACT_NEEDS_CLASSIFICATION',
        'description':a['behavior'],'evidence_refs':list(a['evidence_refs']),
        'source_root':a['source_root'],'case_id':a['case_id'],
        'original_record_id':a['record_id'],
        'origin_human_action_id':a['action_id'],
        **{key:deepcopy(a[key]) for key in
                      ('foundation_category','procedural_issue','procedure_right_trigger') if a.get(key)},
        'person_capacities':deepcopy(a['capacities']),
        'actor_ids':sorted({v for k,v in a['capacities'].items()
                          if k in ('acting_actor','decision_maker','implementer','document_author',
                                   'instructing_person','evidence_provider','testifier')}),
        'source_field':a['source_field'],
        'legal_status':'SOURCE_RECORD_EVIDENCE_AND_ELEMENTS_PENDING',
    } for a in root['actions']]
    generated={e['id'] for e in working['events']}
    if generated!=set(from_person):
        raise AssertionError('people did not create all liability-domain source events')
    # Map older user references only where the actual originating record is
    # unambiguous; never resolve two separate case acts by shared record number.
    aliases=defaultdict(set)
    for a in root['actions']:
        aliases[a['record_id']].add(a['action_id'])
        aliases[a['case_id']+':'+a['record_id']].add(a['action_id'])
    def uniquely(source):
        t=str(source)
        if t in generated:return t
        matches=aliases.get(t,set())
        return next(iter(matches)) if len(matches)==1 else t
    for issue in _list(working.get('procedural_issues')):
        if isinstance(issue,dict) and isinstance(issue.get('event_ids'),list):
            issue['original_event_ids_before_bridge']=list(issue['event_ids'])
            issue['event_ids']=[uniquely(e) for e in issue['event_ids']]
    for decision in _list(working.get('liability_decisions')):
        if not isinstance(decision,dict):continue
        eid=str(decision.get('event_id') or '')
        if eid and eid not in generated:
            replacement=uniquely(eid)
            if replacement==eid:
                raise ValueError('liability terminal decision references ambiguous or missing person action: '+eid)
            decision['original_event_id_before_bridge']=eid
            decision['event_id']=replacement
    # Preserve a source-labeled projection for the legacy procedural foundation,
    # WITHOUT registering a second original action or extra evidence source.
    for row in family.get('cases',[]):
        if not isinstance(row,dict):continue
        cid=str(row.get('case_id') or '')
        selections=_list(row.get('filing_choices'))+_list(row.get('pre_filing_choices'))
        existing={str(x.get('record_id') or x.get('id')) for x in _list(row.get('party_procedural_choices')) if isinstance(x,dict)}
        for original in selections:
            if not isinstance(original,dict):continue
            rid=str(original.get('record_id') or original.get('id') or '')
            if rid and rid not in existing:
                obj=deepcopy(original)
                obj.setdefault('procedural_choice',obj.get('selected_option') or obj.get('event_type') or 'CHOICE_UNVERIFIED')
                obj.setdefault('issue_id','PRIOR_LITIGATION_KNOWLEDGE_AND_NEW_FILING')
                obj.setdefault('instance','FIRST')
                obj['alias_of_original_human_action']=next((x['action_id'] for x in root['actions']
                    if x['case_id']==cid and x['record_id']==rid and x['source_field'] in ('filing_choices','pre_filing_choices')),None)
                obj['not_a_new_source_of_evidence']=True
                row.setdefault('party_procedural_choices',[]).append(obj)
                existing.add(rid)
    working['origin_to_liability_event_integrity']={
        'canonical_action_ids':sorted(generated),'transmitted_event_ids':[e['id'] for e in working['events']],
        'person_act_not_procedural_docket_is_route_foundation':True,
        'source_duplicate_projection_not_independent_corroboration':True}
    return working


# ONE MASTER LEDGER: people and their pre-existing rights generate actions;
# actions generate legal procedures. All later analyzers consume its IDs.
# This is a source-of-truth projection, not a new procedural evaluator/controller.
PROCEDURE_INITIATION_ACTS=CHOICE_TYPES | {
    'CRIMINAL_COMPLAINT','FILE_CRIMINAL_REPORT','APPLY_ENFORCEMENT',
    'DIRECT_AGENT_TO_SUE','AUTHORIZE_FILING','DRAFT_PLEADING','DESIGN_CLAIM',
    'CHOOSE_TO_DEFEND','FILE_EVIDENCE_CHALLENGE','FILE_DISCIPLINE_COMPLAINT',
    'APPLY_EVIDENCE_PRESERVATION','APPLY_PROPERTY_PRESERVATION',
    'APPLY_RECONSIDERATION','APPLY_RETRIAL','FILE_APPEAL',
    'SUBMIT_SUPERVISION_APPLICATION','PROCEDURAL_OBJECTION_FILED',
    'EVIDENCE_APPLICATION','COURT_INVESTIGATION_APPLICATION'
}


def _master_origin_ledger(result, audit, root, rights, evidence, preflight, law):
    """Construct full action-level rights->choice->procedure->relief trace.

    A procedure begins with a recorded human choice or lawful state initiation.
    Claimant procedural offensive actions have their own final strategy output.
    Unverified personal/organizational attribution stays OPEN, never invented.
    """
    master_rule=law['human_right_master_contract']
    if master_rule.get('exact_person_duty_liability',{}).get('project_routes')!='INVENTORY_ONLY_NEVER_EXACT_ACTOR_ROUTE':
        raise AssertionError('exact duty/action/sanction maintenance contract not loaded from law rules')
    if master_rule['origin']!='PRE_EXISTING_RIGHT_AND_IDENTIFIABLE_PERSON':
        raise AssertionError('human-right master law precedence was not loaded')
    if master_rule['responsibility_domains']!=list(DOMAINS):
        raise AssertionError('person/unit/organization domains machine rules were overwritten')
    scope=audit.get('multinational_fact_gate') or {}
    if 'multinational_fact_trigger' not in scope:
        raise AssertionError('foreign module conditional activation gate missing before shared fact master')
    bynode={n['node_id']:n for n in audit['nodes']}
    byright={x['action_id']:x for x in rights['action_right_links']}
    byev=defaultdict(list)
    for x in evidence['routes']:byev[str(x.get('action_id'))].append(x['evidence_route_id'])
    bynorm=defaultdict(list)
    for x in audit['automatic_norm_chains']['bindings']:
        bynorm[str(x['event_id'])].append(x['binding_id'])
    original_routes=result.get('responsibility_ledger') or []
    path_ids={r['path_id'] for r in original_routes if r.get('path_id')}
    bydomain={d:[r['path_id'] for r in original_routes if r.get('domain')==d and r.get('path_id')]
              for d in DOMAINS}
    if any(not bydomain[d] for d in DOMAINS):
        raise AssertionError('three shared responsibility paths must survive before master projection')
    byactor={x['actor_id']:x for x in root['participants']}
    action_final={x['action_id']:x for x in result['strategy_six_questions']['human_initiated_action_demands']}
    rights_final={x['right_id']:x for x in rights['right_to_strategy_actions']}
    if {x['action_id'] for x in root['actions']}!=set(action_final):
        raise AssertionError('person action lost before construction of master responsibility ledger')
    # A REAL responsibility provider has exact event IDs and a five-stage
    # pipeline. A thin mock only tests transmission, never substantive linkage.
    actual_by_event=defaultdict(set)
    for route in original_routes:
        if route.get('event_id') and route.get('domain') in DOMAINS:
            actual_by_event[str(route['event_id'])].add(route['domain'])
    fully_exact=bool(root['actions']) and bool(actual_by_event) and all(
        actual_by_event.get(a['action_id'])==set(DOMAINS) for a in root['actions'])
    if actual_by_event and not fully_exact:
        gaps={a['action_id']:sorted(set(DOMAINS)-actual_by_event.get(a['action_id'],set()))
              for a in root['actions'] if actual_by_event.get(a['action_id'])!=set(DOMAINS)}
        raise AssertionError('exact person-action personal/unit/organization domain rupture: '+str(list(gaps.items())[:3]))
    stage_pipeline=result.get('responsibility_pipeline') or {}
    if stage_pipeline:
        expected=set(path_ids)
        for stage in ('intake','fact_network','liability','strategy','final_output'):
            if set(stage_pipeline.get(stage,{}))!=expected:
                raise AssertionError('five-stage responsibility route dropped a path at '+stage)
    rows=[]; initiations=[]
    for action in root['actions']:
        aid=action['action_id']; node=bynode.get(aid)
        if node is None or node.get('source_human_action_id')!=aid:
            raise AssertionError('program procedure replaced rather than derived a person act')
        right=byright.get(aid)
        if right is None:raise AssertionError('original right not bound to person act')
        participants={v for k,v in action['capacities'].items() if k!='unknown_operator'}
        if any(x not in byactor for x in participants):
            raise AssertionError('human participant not found in source-of-truth register')
        family_refs={aid,action['record_id'],action['case_id']+':'+action['record_id']}
        exact=[r for r in original_routes if str(r.get('event_id') or '') in family_refs]
        exact_domains={d:sorted({r['path_id'] for r in exact if r.get('domain')==d})
                       for d in DOMAINS}
        label=str(action.get('behavior_type') or '').upper()
        selection=str(action.get('selected_option') or '')
        source_field=action['source_field']
        start=(label in PROCEDURE_INITIATION_ACTS or
               (source_field in ('filing_choices','pre_filing_choices') and
                selection!='CHOICE_NOT_DOCUMENTED'))
        source_roles=[byactor[x]['case_roles'] for x in participants]
        request=action_final[aid]
        if not request.get('claimant_action') or not request.get('instrument'):
            raise AssertionError('human initiation/defense choice did not reach actionable final request')
        row={
          'action_id':aid,'actor_ids':sorted(participants),'actor_roles_at_action':source_roles,
          'case_id':action['case_id'],'occurred_at':action['occurred_at'],
          'record_id':action['record_id'], 'source_field':source_field,'evidence_refs':list(action['evidence_refs']),
          'source_root':action['source_root'],'source_record_digest':action['source_record_digest'],
          'knowledge_or_instruction_links':list(action['prior_action_refs']),
          'capacity_relations':{k:v for k,v in action['capacities'].items() if k != 'unknown_operator'},
          'choice_made':selection,'choice_voluntariness':action['choice_voluntariness_allegation'],
          'original_human_context':action.get('original_human_context') or '',
          'investigation_seed':deepcopy(action['investigation_seed']),
          'start_or_contest_procedure_is_strategic_act':start,
          'procedural_initiation_is_action_not_court_form':True,
          'court_or_public_organ_receipt_is_separate_from_persons_choice':True,
          'source_right_or_power_ids':list(right['origin_right_or_power_ids']),
          'derived_procedure_node_id':node['node_id'],
          'evidence_proof_route_ids':list(byev.get(aid,[])),
          'duty_legal_norm_binding_ids':list(bynorm.get(aid,[])),
          'responsibility_exact_path_ids_by_domain':exact_domains,
          'responsibility_open_paths_by_domain':deepcopy(exact_domains),
          'attribution_state':('EVENT_EXACT_LINKS_REQUIRING_ELEMENT_REVIEW' if any(exact_domains.values())
                 else 'PERSONAL_ATTRIBUTION_PENDING_NOT_EXCLUDED'),
          'legal_classification_state':'PENDING_TARGET_PROCEDURE_AND_FACT_SPECIFIC_PROOF',
          'final_claimant_action':request['claimant_action'],
          'final_target':request['target'],'final_instrument':request['instrument'],
          'investigation_start_state':'OPEN_SOURCE_LINKED_HYPOTHESIS_DERIVATION',
          'all_stages':{'person':aid,'right':list(right['origin_right_or_power_ids']),
              'choice':aid,'procedure':node['node_id'],
              'evidence':list(byev.get(aid,[])),'norm':list(bynorm.get(aid,[])),
              'liability':deepcopy(exact_domains),
              'final_request':aid}
        }
        rows.append(row)
        if start:
            owner=str(root.get('claimant_actor_id') or result.get('claimant_actor_id') or '')
            # User-side classification does not rely on the party label in a court form.
            owner_roles={x for x in participants if owner and (x==owner or x.endswith('::'+owner))}
            attack_type='CLAIMANT_PROCEDURE_OFFENSE_OR_DEFENSE' if owner_roles else 'OPPOSING_OR_OTHER_ACTOR_PROCEDURE_CHOICE_TO_AUDIT'
            initiations.append({'action_id':aid,'attack_function':attack_type,'case_id':action['case_id'],
                'actor_ids':sorted(participants),'chosen_procedural_attack':label,
                'upstream_right_ids':list(right['origin_right_or_power_ids']),
                'source_refs':list(action['evidence_refs']),
                'prior_notice_and_decision_records':list(action['prior_action_refs']),
                'voluntariness_needs_evidence':action['choice_voluntariness_allegation'],
                'claimant_action':('主张本方程序发动权、保全和合法救济；审查对方发起程序的知悉、选择及实质目的'),
                'target':request['target'],'instrument':request['instrument'],
                'procedural_activation_state':(
                    'FORMAL_RECEIPT_OR_ADMISSIBILITY_REQUIRES_SEPARATE_STATE_ACTION' if label in
                       ('FILE_CLAIM','FILE_COUNTERCLAIM','FILE_APPEAL','CRIMINAL_COMPLAINT',
                        'FILE_CRIMINAL_REPORT','APPLY_ENFORCEMENT','APPLY_RETRIAL',
                        'SUBMIT_SUPERVISION_APPLICATION') else
                    'PERSON_PREPARATION_OR_DEFENSE_DOES_NOT_ITSELF_PROVE_FORMAL_FILING'),
                'outcome_status':'CANDIDATE_NOT_ADJUDICATED',
                'actual_external_filing':'NOT_EXECUTED_BY_PLUGIN'})
    # The original person-source chronology is the ONLY interaction graph.
    # Procedure, proof, legal norms and three responsibility domains are
    # consumers of these action IDs. Shared carrier != independent corroboration;
    # same person/neighboring dates != coordination, knowledge or criminal intent.
    by_action={r['action_id']:r for r in rows}
    by_input={a['action_id']:a for a in root['actions']}
    connected=[]; seen_edges=set()
    def join(earlier,later,kind,source_ref,verification):
        if earlier==later or earlier not in by_action or later not in by_action:return
        key=(earlier,later,kind)
        if key in seen_edges:return
        seen_edges.add(key)
        left,right=by_action[earlier],by_action[later]
        common_person=sorted(set(left['actor_ids'])&set(right['actor_ids']))
        common_root=left['source_root'] if left['source_root'] and left['source_root']==right['source_root'] else None
        proof_ids=sorted(set(left['evidence_proof_route_ids']+right['evidence_proof_route_ids']))
        norm_ids=sorted(set(left['duty_legal_norm_binding_ids']+right['duty_legal_norm_binding_ids']))
        exact_paths={domain:sorted(set(left['responsibility_exact_path_ids_by_domain'][domain]
                                      +right['responsibility_exact_path_ids_by_domain'][domain])) for domain in DOMAINS}
        route_ids={domain:sorted(set(left['responsibility_open_paths_by_domain'][domain]
                                      +right['responsibility_open_paths_by_domain'][domain])) for domain in DOMAINS}
        edge_id=json.dumps(['PERSON_ROOT_EDGE',kind,earlier,later],ensure_ascii=False,separators=(',',':'))
        connected.append({'edge_id':edge_id,'from_action_id':earlier,'to_action_id':later,
             'edge_kind':kind,'case_ids':[left['case_id'],right['case_id']],
             'actor_ids_in_common':common_person,'source_root_in_common':common_root,
             'connecting_record':source_ref,'source_verification':verification,
             'temporal_order_status':_fact_context.relative(by_input[earlier]['occurred_at'],by_input[later]['occurred_at']),
             'origin_right_or_power_ids_by_action':{earlier:list(left['source_right_or_power_ids']),
                                                   later:list(right['source_right_or_power_ids'])},
             'human_choices':{earlier:left['choice_made'],later:right['choice_made']},
             'original_human_context':{earlier:by_input[earlier].get('original_human_context') or '',
                                       later:by_input[later].get('original_human_context') or ''},
             'source_evidence_refs':{earlier:list(left['evidence_refs']),later:list(right['evidence_refs'])},
             'derived_procedure_node_ids':[left['derived_procedure_node_id'],right['derived_procedure_node_id']],
             'evidence_proof_route_ids':proof_ids,'legal_norm_binding_ids':norm_ids,
             'specific_law_retrieval_needed':not bool(norm_ids),
             'exact_responsibility_paths_by_domain':exact_paths,
             'open_responsibility_paths_by_domain':route_ids,
             'unverified_causation_knowledge_coordination_and_intent':True,
             'original_source_and_role_term_need_check':True,
             'claimant_positive_theory':'审查同源载体或同一行为人连续选择如何影响另一程序的事实、权利及责任；先确认证据和知悉时间，再核法定职责及主观要件',
             'claimant_action':'请求调取前后原始材料、授权和送达／知悉记录，交叉质证两次选择及真实后果，并按适用程序提出救济、监督及责任审查',
             'target':'有权审理、调查或监督机关（依程序、人员身份与行为时间分别核定）',
             'instrument':'同源事实与逐人连续行为审查、证据保全及跨程序使用申请',
             'adverse_explanations_to_test':['此前并未知悉','独立合法选择','系履职所需','两次材料并非同一事实来源'],
             'linked_conduct_intent_to_investigate':True})
    # Existing verified canonical identities underpin a chronological spine.
    # This must join persons across linked cases but NEVER merge same-name persons.
    for track in root['actor_timelines']:
        ordered=track['ordered_action_ids']
        for prior,later in zip(ordered,ordered[1:]):
            join(prior,later,'SAME_IDENTIFIED_PERSON_CONTINUOUS_CHOICE',track['actor_id'],
                 'IDENTITY_LINK_REQUIRES_ORIGINAL_MANDATE_WHEN_CROSS_CASE')
    # Root-indexed spanning links: all uses are reachable without O(n^2) edges.
    source_groups=defaultdict(list)
    for a in root['actions']:
        if a['source_root']:source_groups[a['source_root']].append(a)
    for source,group in source_groups.items():
        if len(group)<2:continue
        group=sorted(group,key=lambda x:(_fact_context.time_key(x['occurred_at']),x['case_id'],x['action_id']))
        for prior,later in zip(group,group[1:]):
            state=('SOURCE_ROOT_MATCH_AND_INPUT_ORIGINAL_CLAIMS_REQUIRE_INDEPENDENT_CHECK'
                if prior['claimed_verified_original'] and later['claimed_verified_original'] else
                 'SOURCE_ROOT_CANDIDATE_UNVERIFIED')
            join(prior['action_id'],later['action_id'],'SHARED_ORIGINAL_SOURCE_ROOT_NO_DOUBLE_COUNT',source,state)
    # Explicit replies/instructions are only linked when the old source ID has a
    # unique human-action match. Ambiguous references survive as source inquiries.
    by_ref=defaultdict(set)
    for a in root['actions']:
        for ref in (a['record_id'],a['case_id']+':'+a['record_id'],a['action_id']):
            by_ref[ref].add(a['action_id'])
    unresolved=[]
    for action in root['actions']:
        for ref in action['prior_action_refs']:
            candidates=by_ref.get(ref,set())
            if len(candidates)==1:
                join(next(iter(candidates)),action['action_id'],'EXPLICIT_PRIOR_INSTRUCTION_OR_REPLY',ref,
                     'REFERENCE_TO_ORIGINAL_PERSON_RECORD_PENDING_PROVENANCE_CHECK')
            else:
                unresolved.append({'action_id':action['action_id'],'reference':ref,
                    'candidate_prior_action_ids':sorted(candidates),
                    'claimant_action':'核对原始指令、代理授权或回应文件编号及提交时间，不得据同编号推定已经知悉'})
    # Actors sharing ONE act can have distinct capacities and authorities.
    # This is an intra-act relationship, not an invented second human action.
    capacity_links=[];capacity_by_action=defaultdict(list)
    for raw_edge in root['interaction_edges']:
        if raw_edge.get('edge_type')!='DOCUMENTED_CAPACITY_RELATION' or raw_edge.get('capacity')=='unknown_operator':continue
        aid=raw_edge['action_id']
        if aid not in by_action:raise AssertionError('role instruction was attached to an unknown original act')
        person=raw_edge['actor_id']
        if person not in byactor:raise AssertionError('original instruction/representation actor lost')
        row=by_action[aid]
        capacity_id=json.dumps(['PERSON_CAPACITY',aid,raw_edge['capacity'],person],
                               ensure_ascii=False,separators=(',',':'))
        detail={'capacity_relation_id':capacity_id,'action_id':aid,
              'actor_id':person,'capacity':raw_edge['capacity'],
              'other_people_in_same_original_act':[x for x in row['actor_ids'] if x!=person],
              'original_behavior_context':by_input[aid].get('original_human_context') or '',
              'source_refs':list(row['evidence_refs']),
              'origin_right_or_power_ids':list(row['source_right_or_power_ids']),
              'evidence_proof_route_ids':list(row['evidence_proof_route_ids']),
              'legal_norm_binding_ids':list(row['duty_legal_norm_binding_ids']),
              'open_responsibility_paths_by_domain':deepcopy(row['responsibility_open_paths_by_domain']),
              'claimant_action':'调取具体授权、指令、履职记录与制作日志，区分指令、决定、实施、代理和证明人的各自实际行为及责任',
              'target':row['final_target'],'instrument':'共同原始行为中人员身份、授权及相应职责审查申请',
              'same_original_carrier_requires_separate_actor_intent_test':True,
              'identity_role_authority_and_occurrence_need_verification':True}
        capacity_links.append(detail);capacity_by_action[aid].append(capacity_id)
    # Every edge is now a bidirectional review obligation in the SINGLE master:
    # it does not transfer rights between distinct holders or presume joint guilt.
    adjacency=defaultdict(list)
    for edge in connected:
        for endpoint in (edge['from_action_id'],edge['to_action_id']):
            adjacency[endpoint].append(edge['edge_id'])
    for row in rows:
        related=sorted(adjacency.get(row['action_id'],[]))
        row['connected_human_choice_edge_ids']=related
        row['all_stages']['connected_behavior_review']=list(related)
        row['all_stages']['context_preserved']=bool(by_input[row['action_id']].get('original_human_context'))
    # Unconnected acts remain reviewable without inventing another person's act.
    for row in rows:
        row['within_action_capacity_relation_ids']=list(capacity_by_action.get(row['action_id'],[]))
        row['all_stages']['specific_human_capacity_review']=list(row['within_action_capacity_relation_ids'])
    network={'edge_count':len(connected),'edges':connected,
      'interaction_edge_ids':[e['edge_id'] for e in connected],
      'by_action_edge_ids':{r['action_id']:r['connected_human_choice_edge_ids'] for r in rows},
      'source_root_groups':[{ 'source_root':source,'action_ids':[a['action_id'] for a in group],
         'shared_root_not_independent_corroboration':True} for source,group in sorted(source_groups.items()) if len(group)>1],
      'within_action_capacity_links':capacity_links,
      'within_action_capacity_by_action':{r['action_id']:list(r['within_action_capacity_relation_ids']) for r in rows},
      'unresolved_action_references':unresolved,
      'one_source_of_truth':True,'causal_knowledge_and_coordination_inquiry_open':True}
    all_ids={r['action_id'] for r in rows}
    if all_ids!={a['action_id'] for a in root['actions']}:
        raise AssertionError('person act vanished from master ledger')
    all_right_ids=set(rights_final)
    if any(set(x['source_right_or_power_ids'])-all_right_ids for x in rows):
        raise AssertionError('origin-right ID missing after action reaches master ledger')
    if any(not set(x['responsibility_open_paths_by_domain'][d])<=path_ids
           for x in rows for d in DOMAINS):
        raise AssertionError('unknown or dropped liability path at end of master neural ledger')
    return {'governing_source':'PERSON_AND_ORIGINAL_RIGHT_ACT_LEDGER_NOT_PROCEDURAL_DOCKET',
       'maintenance_scope':deepcopy(scope),
       'actions':rows,'initiation_as_attack':initiations,'connected_human_choice_network':network,
       'all_right_ids':[x['right_id'] for x in rights['rights']],
       'shared_liability_path_ids':sorted(path_ids),
       'project_inventory_paths_by_domain':{d:sorted(set(bydomain[d])) for d in DOMAINS},
       'final_action_ids':[x['action_id'] for x in rows],
       'unexercised_rights_preserved_in_strategy':list(rights_final),
       'no_formal_procedure_controls_actor_or_original_right_existence':True,
       'exact_event_three_domain_link_verified':fully_exact,
       'provider_stage_integrity_verified':bool(stage_pipeline),
       'integration_evidence_status':('FULL_PROVIDER_EXACT_ACTION_TRACE' if fully_exact and stage_pipeline
                                     else 'MOCK_OR_INCOMPLETE_PROVIDER_NEEDS_FULL_CASE_EXECUTION'),
       'not_a_verdict_and_not_a_claim_of_actual_filing':True}



def _responsibility_traction_network(result, audit, master, root):
    """Bidirectional exact-scoped: person <-> duty <-> act <-> legal element
    <-> evidence <-> liability route <-> claimant request.

    Project route sets are kept as inventory ONLY. A neighboring act is a lead
    for checking knowledge, authority and causation, never guilt transfer.
    This pure builder is also called by validate() for independent recomputation.
    """
    routes=result.get('responsibility_ledger') or []
    path_index={r['path_id']:r for r in routes if r.get('path_id')}
    actions={a['action_id']:a for a in master['actions']}
    original={a['action_id']:a for a in root['actions']}
    bindings=(audit.get('automatic_norm_chains') or {}).get('bindings') or []
    duties=(result.get('role_duty_obligation_audit') or {}).get('duty_ledger') or []
    by_action_duty=defaultdict(list)
    for duty in duties:
        for action_id in duty.get('actual_event_ids') or []:
            if action_id in actions:
                allowed=_exact_action_paths(routes,action_id)
                links={d:sorted(set((duty.get('liability_links_by_event') or {}).get(action_id,{}).get(d,[]))) for d in DOMAINS}
                if any(not set(links[d])<=set(allowed[d]) for d in DOMAINS):
                    raise AssertionError('role duty provider linked this worker to another human action: '+repr((duty['actor_id'],action_id,links,allowed)))
                if duty['actor_id'] not in actions[action_id]['actor_ids']:
                    raise AssertionError('role duty bound to a nonparticipating person')
                by_action_duty[action_id].append(duty)
    adjacency=defaultdict(set)
    for edge in master['connected_human_choice_network']['edges']:
        a,b=edge['from_action_id'],edge['to_action_id']
        adjacency[a].add(b);adjacency[b].add(a)
    for cap in master['connected_human_choice_network']['within_action_capacity_links']:
        if cap['actor_id'] not in actions[cap['action_id']]['actor_ids']:
            raise AssertionError("a person's documented capacity escaped its original act")
    outlets=[];feedback=[];operators_by_actor=defaultdict(set)
    for binding in bindings:
        aid=str(binding['event_id']);actor=str(binding['actor_id'])
        if aid not in actions or aid not in original:
            raise AssertionError("norm without original person's action")
        act=actions[aid]
        if actor not in act['actor_ids']:
            raise AssertionError('norm actor not present in actual original human action')
        exact=_exact_action_paths(routes,aid)
        if act['responsibility_exact_path_ids_by_domain']!=exact:
            raise AssertionError('norm and responsibility action identity diverged')
        original_duties={d['operator_id']:d for d in by_action_duty.get(aid,[]) if d['actor_id']==actor}
        for legal in binding.get('law_routes') or []:
            route_name=str(legal.get('route') or '')
            domain_types=_route_domain_candidate(route_name)
            legal_ops=_operator_for_route(route_name)
            early_ids=[oid for oid in binding['role_precondition_operator_ids']
                       if oid.startswith('DUTY:'+actor+':') and oid.rsplit(':',1)[-1] in legal_ops]
            linked_operators=sorted(set(early_ids)|set(
                oid for oid,d in original_duties.items() if d['operator'] in legal_ops))
            if not linked_operators:
                # Ordinary litigants may have no professional post, but retain
                # their procedural rights and proof route without fake duties.
                linked_operators=[]
            # A law route reaches only the responsibility SUBROUTE relevant to
            # the concrete statutory theory, never every same-domain candidate.
            named_routes={
                'CIVIL_UNIT_ACT_OR_AGENCY':{'authority_of_position','apparent_agency','performance_or_ratification','work_task_tort'},
                'CRIMINAL_307_1':{'individual_offense_elements','joint_participation'},
                'CRIMINAL_307':{'individual_offense_elements','joint_participation'},
                'CRIMINAL_399_2':{'individual_offense_elements','joint_participation'},
                'CRIMINAL_397':{'individual_offense_elements','joint_participation'},
                'PUBLIC_SUPERVISION':{'competent_authority_oversight','discipline_or_public_supervision'},
                'PUBLIC_DISCIPLINE':{'discipline_or_public_supervision'},
                'COURT_ORGANIZATION':{'internal_governance','competent_authority_oversight'},
                'COURT_OFFICIAL_DUTY_INQUIRY':{'discipline_or_public_supervision','competent_authority_oversight'},
                'LAWYER_PROFESSIONAL_DISCIPLINE':{'discipline_or_public_supervision'},
                'PROCURATORATE_STATUTORY_COMPETENCE':{'competent_authority_oversight'}}
            acceptable=named_routes.get(route_name)
            targeted={d:([pid for pid in exact[d] if acceptable is None or
                path_index[pid].get('route') in acceptable] if d in domain_types else [])
                      for d in DOMAINS}
            outlet_id=json.dumps(['DUTY_TO_LIABILITY',actor,aid,route_name],ensure_ascii=False,separators=(',',':'))
            if outlet_id in {o['outlet_id'] for o in outlets}:
                raise AssertionError('same person/action/norm outlet emitted twice')
            outlets.append({
                'outlet_id':outlet_id,'actor_id':actor,'action_id':aid,
                'case_id':act['case_id'],'behavior_context':act['original_human_context'],
                'actor_capacity_relation_ids':[x['capacity_relation_id'] for x in
                    master['connected_human_choice_network']['within_action_capacity_links']
                    if x['action_id']==aid and x['actor_id']==actor],
                'prearmed_operator_ids':linked_operators,
                'role_provider_operator_ids':sorted(set(linked_operators)&set(original_duties)),
                'norm_binding_id':binding['binding_id'],'candidate_legal_route':route_name,
                'article_candidates':deepcopy(legal.get('articles') or []),
                'official_source':legal.get('official_source'),
                'version_requirement':legal.get('version_required'),
                'statutory_element_question':legal.get('candidate_elements'),
                'exact_open_paths_by_domain':deepcopy(exact),
                'specific_potential_liability_outlets_by_domain':targeted,
                'no_punishment_inferred_for_rights_or_unverified_norm':not bool(domain_types),
                'evidence_refs':list(act['evidence_refs']),
                'proof_route_ids':list(act['evidence_proof_route_ids']),
                'related_actions_as_proof_leads':sorted(adjacency.get(aid,set())),
                'related_actions_do_not_inherit_this_persons_liability':True,
                'claimed_violation_status':'ELEMENT_AND_OFFICE_TERM_ORIGINALS_PENDING',
                'criminal_or_disciplinary_result_verified':False,
                'claimant_request':'逐人逐行为核对该岗位义务/禁止规范的要件、知悉、实施、法律后果与责任出口；依法调取原文与原始决定、指令、证据；分别提出程序救济及有权机关调查处理请求',
                'actual_filing':'NOT_FILED','actual_sanction':'NOT_ESTABLISHED'})
            for oid in linked_operators:operators_by_actor[actor].add(oid)
    by_route=defaultdict(list)
    for o in outlets:
        for d,ids in o['specific_potential_liability_outlets_by_domain'].items():
            for pid in ids:by_route[pid].append(o['outlet_id'])
    for pid,path in sorted(path_index.items()):
        aid=str(path.get('event_id') or '')
        if aid not in actions:
            # The action source-of-truth contract checks every real event.
            continue
        source=actions[aid]
        feedback.append({
            'path_id':pid,'domain':path['domain'],'action_id':aid,
            'possible_actors_for_that_actual_action':list(source['actor_ids']),
            'linked_norm_outlet_ids':sorted(by_route.get(pid,[])),
            'original_source_root':source['source_root'],
            'evidence_route_ids':list(source['evidence_proof_route_ids']),
            'source_right_or_power_ids':list(source['source_right_or_power_ids']),
            'neighbor_action_ids_to_check_not_to_impute':sorted(adjacency.get(aid,set())),
            'route_state':path.get('state') or 'PENDING',
            'role_identity_and_legal_elements_not_inferred_from_path_presence':True,
            'request':'以本责任路径反查实施者、代理/指令身份、具体义务和行为时条文，调取原始来源；用关联行为检验先前知悉、选择和后续效果，不推定他人的共同责任'})
    by_action=defaultdict(list)
    by_actor=defaultdict(list)
    for o in outlets:
        by_action[o['action_id']].append(o['outlet_id'])
        by_actor[o['actor_id']].append(o['outlet_id'])
    return {'version':'JWZ_EXACT_PERSON_DUTY_LIABILITY_V1120',
       'norm_to_specific_liability_outlets':outlets,
       'responsibility_to_evidence_and_duty_feedback':feedback,
       'outlet_ids_by_original_action':{a:sorted(by_action[a]) for a in sorted(actions)},
       'outlet_ids_by_original_actor':{a:sorted(v) for a,v in by_actor.items()},
       'operator_ids_by_original_actor':{a:sorted(v) for a,v in operators_by_actor.items()},
       'project_inventory_is_not_person_specific_attribution':True,
       'multi_direction_relation_proof_not_automatic_joint_guilt':True,
       'absence_of_event_specific_route_never_filled_by_another_events_routes':True}


def _strategy(result: dict,audit:dict,law:dict) -> dict:
    routes=result.get('responsibility_ledger') or []
    ids={r.get('path_id') for r in routes if r.get('path_id')}
    domains={r.get('domain') for r in routes}
    if not set(DOMAINS).issubset(domains):raise AssertionError('one of three liability domains lost')
    # Cross-case liability is shared but not incorrectly attributed to a specific unverified person's act.
    all_by_domain={d:sorted({r['path_id'] for r in routes if r.get('domain')==d and r.get('path_id')}) for d in DOMAINS}
    records=[]
    # Project-path preservation is NOT actor/event-specific attribution.
    route_by_event=defaultdict(list)
    for r in routes:
        if r.get('event_id') and r.get('path_id'):route_by_event[str(r['event_id'])].append(r)
    def actor_event_exact(source):
        matched=[]
        for ref in source:
            node=next((n for n in audit['nodes'] if n['node_id']==ref),None)
            if node is None:continue
            exact_tokens={str(ref),str(node['record_id']),str(node['case_id'])+':'+str(node['record_id'])}
            for token in exact_tokens:
                matched.extend(route_by_event.get(token,[]))
        return {d:sorted({r['path_id'] for r in matched if r.get('domain')==d}) for d in DOMAINS}
    for f in audit['findings']:
        source=f['source_node_ids']
        exact=actor_event_exact(source)
        target=('依法受理案件线索的公安、检察或监察机关；程序救济另向审判、再审法院主张' if f['finding_id'].startswith('LAW:')
                else '承办及再审审查法院；依职责分送监督机关')
        row={'finding_id':f['finding_id'], 'case_id':f['case_id'],
          'case_event_refs':source,'provenance_status':f['proof_status'],
          'source_right_or_power_ids':sorted({rid for n in audit['nodes'] if n['node_id'] in source for rid in n.get('upstream_right_or_power_ids',[])}),
          'claimant_proposition':f['claimant_positive_proposition'],
          'right_or_legal_effect':f['legal_effect_to_seek'],
          'claimant_action':f['claimant_action'],
          'target':target,
          'instrument':'跨案前诉知情、另诉决策、证据保全及程序救济／涉嫌犯罪线索审查申请',
          'timing':'按各审级、程序期限和时效逐案核验',
          'source_and_official_law':f.get('statute_ref'),
          'liability_domain_refs':deepcopy(exact),
          'project_inventory_only_not_actor_attribution':deepcopy(all_by_domain),
          'exact_actor_event_path_links':exact,
          'liability_attribution':'EVENT_EXACT_PROVENANCE_PENDING' if any(exact.values()) else 'PROJECT_ROUTES_PRESERVED_BUT_NOT_ACTOR_ATTRIBUTED',
          'actual_filing_status':'NOT_FILED','legal_outcome_status':'NOT_ADJUDICATED',
          'not_criminal_finding':True,'evidence_to_preserve':f['documents_to_preserve']}
        records.append(row)
    return {'claimant_first_attacks':records,'chronological_start_to_judgment':audit['nodes'],
        'actor_intent_priority':audit['professional_intent_first'],
        'all_discovered_origin_and_review_instances_audit_required':True,
        'source_independence_first':audit['source_root_count'],
        'criminal_routes_keep_civil_and_organizational_open':True,
        'protection_umbrella_review':'CANDIDATE_ONLY_IF_INDEPENDENT_EXPLICIT_COORDINATION_EVIDENCE',
        'law_version_rules':law.get('effective_rule'),
        'last_handoff_stage':'final_output'}



def _objective_knowledge_conduction(result: dict) -> dict:
    """Conserve objective knowledge/intent inquiries on incumbent per-action routes.

    An accused person's admission is neither required nor an input gate.
    Positive evidence-based propositions precede alternative explanations;
    every finding remains a candidate until lawful proof standards are met.
    This function never creates facts, criminal guilt, actors, or liability routes.
    """
    master = result['origin_master_action_ledger']
    actions = master['actions']
    ledger = {str(r['path_id']): r for r in result['responsibility_ledger']}
    stages = ('intake', 'fact_network', 'liability', 'strategy', 'final_output')
    law = json.loads((ROOT / 'rules/procedure_evidence_registry.json').read_text(encoding='utf-8'))
    criminal_article = law['verbatim_chinese_anchors']['CRIMINAL_ART55']
    # Phase-specific rule material: only terminal adjudication may use the proof
    # threshold; no route, suspicion or request may be filtered by it.
    signal_groups = {
        'KNOWLEDGE_DENIAL_CONFLICT': ('已收悉','知悉','告知','收到通知','签收','否认','未收到','不知情','改口','前后不一'),
        'DOCUMENT_OR_TRANSACTION_FABRICATION': ('伪造','虚构','捏造','假冒','篡改','虚增','作假','虚假'),
        'AUTHORITY_OR_ORGANIZATION_CONTROL': ('授权','代理','公章','职务','审批','指令','组织','放任','越权','印章'),
        'FINANCIAL_CONTROL_OR_BENEFIT': ('收款','转账','付款','受益','获利','财产','截留','挪用','返还','补偿'),
        'PROCEDURAL_INTERFERENCE': ('撤回','另诉','执行','送达','取证','阻止','移送','立案','审判','隐瞒'),
        'DUTY_AND_OMISSION': ('应当','拒绝','未履行','未处理','失职','监督','拖延','未答复'),
    }
    rows = []
    by_action = {}
    for action in actions:
        aid = str(action['action_id'])
        actor_ids = list(action.get('actor_ids') or [])
        actor = str(actor_ids[0]) if len(actor_ids)==1 else ''
        narrative = str(action.get('original_human_context') or action.get('behavior') or '')
        seed = action.get('investigation_seed') or {
            'source_record_id':aid, 'reported_abnormality':None, 'reported_fact_to_prove':None,
            'reported_effect':None, 'reported_duty_notice':None,'reported_choice':action.get('choice_made'),
            'original_evidence_refs':list(action.get('evidence_refs') or []),
            'original_source_root':action.get('source_root'),
            'source_status':'RECORDED_CLAIM_NOT_CRIMINAL_FINDING'}
        if seed.get('source_record_id') not in (aid,None):
            raise AssertionError('zero-root investigation source ID changed in downstream derivation')
        searchable = ' '.join(str(seed.get(field) or '') for field in
            ('reported_abnormality','reported_fact_to_prove','reported_effect','reported_duty_notice','reported_choice'))
        searchable = narrative+' '+searchable
        signal_tags = sorted(k for k,terms in signal_groups.items() if any(t in searchable for t in terms))
        denial = ('未收到', '未签收', '未参与', '未出席', '否认收到', '没有知悉', '未经告知', '不知情')
        explicit_notice = ('已收悉', '签收', '收到通知', '已知悉', '曾参与', '亲自参加', '事先获悉', '已告知')
        sequence_change = ('改称', '改口', '前后不一', '否认', '撤回', '变更主张', '更换主体', '另行起诉', '另诉')
        indicators = []
        if narrative and any(t in narrative for t in explicit_notice) and not any(t in narrative for t in denial):
            indicators.append('RECORDED_NOTICE_OR_PARTICIPATION_CLAIM')
        if narrative and any(t in narrative for t in sequence_change):
            indicators.append('RECORDED_CHANGE_OR_CONTRADICTION_TO_COMPARE')
        if action.get('choice_made') not in (None, '', 'CHOICE_NOT_DOCUMENTED'):
            indicators.append('DOCUMENTED_CHOICE_TO_COMPARE_WITH_AVAILABLE_ALTERNATIVES')
        if action.get('actual_effect') or action.get('procedural_effect'):
            indicators.append('RECORDED_EFFECT_TO_CHECK_CAUSALITY_AND_BENEFIT')
        if action.get('duty_legal_norm_binding_ids'):
            indicators.append('PERSON_SPECIFIC_DUTY_BINDING_TO_REVIEW')
        earlier = []
        for other in actions:
            oid = str(other['action_id'])
            if oid == aid or not actor or list(other.get('actor_ids') or []) != [actor]:
                continue
            if str(other.get('occurred_at') or '') and str(action.get('occurred_at') or '') and str(other['occurred_at']) < str(action['occurred_at']):
                earlier.append(oid)
        # Earlier *same-identified-person* activity is a candidate knowledge link;
        # unidentified or different actors and same-day unknown order never inherit it.
        earlier = sorted(set(earlier))
        if earlier:
            indicators.append('SAME_ACTOR_EARLIER_CHOICE_REQUIRES_ORIGINAL_CROSS_CHECK')
        # Cross-test the same identified actor's PREVIOUS recorded knowledge
        # against the NEXT recorded choice. Source claims remain propositions,
        # not proof that either recording is accurate.
        prior_notice_action_ids = sorted({str(previous['action_id']) for previous in actions
            if str(previous['action_id']) in earlier and any(
                token in str(previous.get('original_human_context') or previous.get('behavior') or '')
                for token in explicit_notice)})
        if prior_notice_action_ids and any(token in narrative for token in denial):
            indicators.append('PRIOR_RECORDED_NOTICE_LATER_DENIAL_CROSS_SOURCE_TEST')
        prior_notice_action_ids = list(prior_notice_action_ids)
        exact = {d:sorted(set(action['responsibility_exact_path_ids_by_domain'].get(d) or [])) for d in DOMAINS}
        if any(not exact[d] for d in DOMAINS) and any(str(r.get('event_id'))==aid for r in ledger.values()):
            raise AssertionError('objective inference may not erase a liability domain: '+aid)
        for domain, pids in exact.items():
            for pid in pids:
                r = ledger.get(pid)
                if not r or str(r.get('event_id')) != aid or r.get('domain') != domain:
                    raise AssertionError('objective inference borrowed an unrelated liability path: '+pid)
                for stage in stages:
                    if pid not in result['responsibility_pipeline'].get(stage, {}):
                        raise AssertionError('objective inference cannot skip a responsibility stage: '+pid)
        route_ids = [pid for domain in DOMAINS for pid in exact[domain]]
        refs = list(action.get('evidence_refs') or [])
        if refs and action.get('source_root'):
            original_state = ('RECORDED_ORIGINAL_VERIFIED_FOR_EXISTENCE_NOT_INTENT' if action.get('claimed_verified_original')
                              else 'SOURCE_CLAIM_PENDING_ORIGINAL_VERIFICATION')
        else:
            original_state = 'EVIDENCE_ROOT_NOT_YET_LINKED'
        row = {
            'inquiry_id':'OBJECTIVE_INTENT:'+aid, 'action_id':aid, 'actor_id':actor,
            'occurrence_time':action.get('occurred_at'), 'source_root':action.get('source_root'),
            'evidence_refs':refs, 'original_proof_status':original_state,
            'original_right_or_power_ids':list(action.get('source_right_or_power_ids') or []),
            'person_specific_duty_binding_ids':list(action.get('duty_legal_norm_binding_ids') or []),
            'objective_evidence_proof_route_ids':list(action.get('evidence_proof_route_ids') or []),
            'recorded_prior_notice_or_instruction_ids':list(action.get('knowledge_or_instruction_links') or []),
            'recorded_indicators':indicators, 'same_identified_actor_prior_action_ids':earlier,
            'prior_notice_action_ids':prior_notice_action_ids,
            'zero_root_investigation_seed':deepcopy(seed),
            'source_anchored_signal_tags':list(signal_tags),
            'same_original_act_capacity_relations':deepcopy(action.get('capacity_relations') or {}),
            'connected_original_behavior_edges':list(action.get('connected_human_choice_edge_ids') or []),
            'objective_fact_first':'按行为发生时间核明具体人的收悉、参与、授权、实际选择及对应法律效果',
            'claimant_positive_proposition':('已有行为或客观线索可据以提出主观认知、目的及责任调查命题；'
                '逐项连接事前可知事实、职业职责、可选程序、实际行为、行为效果与利益流向'
                if indicators else '逐行为保全原始事实及三责调查权；识别通知、参加、授权、选择和实际法律效果，不以缺少供述否定审查'),
            'inference_status':'OPEN_OBJECTIVE_INDICATOR_REVIEW' if indicators else 'OPEN_ORIGINAL_EVIDENCE_DISCOVERY',
            'mens_rea_admission_required':False,
            'investigation_stage':'OPEN_EVIDENCE_DISCOVERY_NO_TRIAL_PROOF_FILTER',
            'source_independence_audit':'同源材料不重复计数；核验载体、证明对象、事件时序和独立性',
            'opposing_explanations_test_after_positive_proposition':['真实合法独立程序选择','客观通知/行为未发生','主观认知相反证据及合理解释','机关职权、代理授权及法条适用条件'],
            'procedure_action':'调取收悉/庭审记录、授权与指令、原始操作日志、先后程序选项、款项/权利效果；分别请求依法调查、程序救济和组织责任审查',
            'criminal_finding':'NOT_ADJUDICATED', 'independently_prove_crime_elements':True,
            'exact_liability_path_ids_by_domain':exact,
            'route_ids':route_ids,
            'five_stage_inherited_route_ids':{phase:list(route_ids) for phase in stages},
        }
        # Hypothesis-first investigation: for EVERY existing individual/unit/
        # organization responsibility path, assume the suspected proposition
        # true solely to locate discriminating evidence. Then try to falsify it.
        # This neither presumes guilt nor shifts the criminal proof burden.
        hypothesis_templates = {
            'PERSONAL_CRIMINAL': (
                '核查本人是否知悉关键事实而实施、协助、指使或者持续实施具备犯罪构成要件的行为',
                ['本人行为与法定罪名客观构成','行为时认识与行为选择','个人参与或共同犯罪的具体联络及分工','行为后果与因果关系'],
                ['原始通知送达与签收','参与、指令、通讯及操作时间日志','前后行为版本与外部独立原件','财物流向、获益、控制记录'],
                '依法向有权侦查、检察机关提出逐行为调查线索及调取原件申请'),
            'UNIT_CIVIL': (
                '核查同一行为是否归属于单位、具有职务代理或表见代理外观、后续追认、履行或职务侵权责任',
                ['职务与单位名义','实际授权及权利外观','相对人合理信赖','单位实施、受益、确认或履行','行为损害及单位归责'],
                ['职务及任命记录','内部权限、印章与对外表示','履行、收付款和后续确认原件','信赖形成和损害资料'],
                '依法请求单位承担对应民事责任并保全授权、履行及资金证据'),
            'ORGANIZATIONAL': (
                '核查组织、管理者、监督者是否参与、知悉、放任或违反相应积极作为义务及禁止性规范',
                ['岗位法定权限、任期与职责','事前知悉及监督触发条件','实际干预、指令、缺位或放任','组织受益和责任路径'],
                ['机关或单位组织职责及有效规范','请示、审批、告知、监督及整改原件','组织行为日志、责任人员及利益流转'],
                '依法向有权监督、纪检监察或主管机关提出针对性职责审查及证据保全请求'),
        }
        row['hypotheses_by_domain'] = {}
        for domain in DOMAINS:
            suspicion, elements, originals, claimant_action = hypothesis_templates[domain]
            domain_hypotheses = []
            for pid in exact[domain]:
                hypothesis_id = 'HYP:' + pid
                # No static template may replace the original specific human act.
                # The observed source is a hypothesis trigger, not a proved crime.
                concrete = (narrative or str(seed.get('reported_abnormality') or '')
                            or str(seed.get('reported_fact_to_prove') or '')
                            or str(action.get('choice_made') or '')).strip()
                source_trace = [str(x) for x in (seed.get('original_evidence_refs') or refs) if x]
                positive_tests = [
                    {'question':'核对该次行为的原始记录与真实实施人','action_id':aid,
                     'source_refs':source_trace,'source_root':seed.get('original_source_root')},
                    {'question':'核对知悉、岗位职责、先后行为的时间关系','action_id':aid,
                     'prior_action_ids':list(earlier),'prior_notice_action_ids':list(prior_notice_action_ids)},
                    {'question':'核对本行为的实际决策、指令、利益流向与损害或权利后果',
                     'action_id':aid,'signal_tags':list(signal_tags),
                     'capacity_relations':deepcopy(action.get('capacity_relations') or {}),
                     'connected_behavior_edge_ids':list(action.get('connected_human_choice_edge_ids') or [])},
                ]
                domain_hypotheses.append({
                    'hypothesis_id':hypothesis_id, 'existing_path_id':pid,
                    'source_action_id':aid, 'actor_id':actor, 'domain':domain,
                    'investigative_working_assumption':'IF_SUSPECTED_CONDUCT_TRUE_THEN_TRACE_EVIDENCE',
                    'suspected_proposition_to_test':suspicion,
                    'source_specific_conduct_to_investigate':concrete,
                    'zero_root_source_record_id':seed['source_record_id'],
                    'source_anchored_signal_tags':list(signal_tags),
                    'recorded_supporting_cues':list(indicators),
                    'affirmative_evidence_tests':positive_tests,
                    'linked_original_behavior_edge_ids':list(action.get('connected_human_choice_edge_ids') or []),
                    'prior_recorded_knowledge_action_ids':list(prior_notice_action_ids),
                    'legal_elements_to_investigate':list(elements),
                    'discriminating_originals_to_obtain':list(originals),
                    'counterproof_tests_after_positive_construction':[
                        '核验每一原始来源的真伪、日期与同源性',
                        '比对本人身份、实际授权、事前知悉与可选合法行为',
                        '查证足以推翻本嫌疑假设的原始记录、合法目的及替代因果解释',
                        '逐项适用行为时有效法律及相应刑事、民事或监督程序证明标准'],
                    'claimant_action':claimant_action,
                    'route_status':'OPEN_INVESTIGATION_NOT_ADJUDICATED',
                    'positive_case_first':True, 'must_try_to_falsify':True,
                    'decision_proof_threshold_not_invoked_in_investigation':True,
                    'no_confession_prerequisite':True,
                    'five_stage_existing_path_id':{stage:pid for stage in stages},
                })
                route = ledger[pid]
                route['objective_knowledge_inquiry_id'] = row['inquiry_id']
                route['investigative_hypothesis_id'] = hypothesis_id
                for stage in stages:
                    route['trace'][stage]['objective_knowledge_inquiry_id'] = row['inquiry_id']
                    route['trace'][stage]['investigative_hypothesis_id'] = hypothesis_id
            row['hypotheses_by_domain'][domain] = domain_hypotheses
        rows.append(row)
        by_action[aid] = row['inquiry_id']
    rows.sort(key=lambda r:(str(r.get('occurrence_time') or '~'), r['action_id']))
    return {'version':'JWZ_OBJECTIVE_MENS_REA_CONDUCTION_V1',
            'source_controller':'choice_chain_core.py/origin_master_action_ledger',
            'legal_pleading_order':['positive_objective_fact','identity_and_duty',
                'chronological_knowledge_and_choice','causal_and_benefit_links',
                'subjective_inference_candidate','liability_and_relief',
                'adversarial_alternatives_and_proof_standards'],
            'admission_or_self_incrimination_not_prerequisite':True,
            'actor_specific_attorney_court_unit_and_individual_hypotheses_require_original_act_tests':True,
            'investigative_hypotheses_are_not_judgments':True,
            'investigation_first_and_proof_standard_at_decision':True,
            'adjudication_only_reference':{
                'article':criminal_article['article'],
                'verbatim_chinese':criminal_article['text'],
                'official_source':criminal_article['source'],
                'criminal_proof_requirements':list(criminal_article['proof_requirements']),
                'use_phase':'COMPETENT_ADJUDICATION_ONLY_NOT_INVESTIGATION_SCREEN',
            },
            'records':rows, 'inquiry_by_action':by_action,
            'no_new_actor_or_liability_ledger':True,
            'terminal_prose_guard':{'positive_evidence_and_time_first':True,
                'forbid_confession_as_prerequisite':True,
                'forbid_preemptive_lawyer_court_or_unit_exoneration':True,
                'defensive_hypotheses_only_after_claimant_positive_inference':True}}


def _fact_conditioned_right_relief(case, result, law):
    """Original human actions -> fact conjuncts -> article candidates -> requests.

    No case ID is matched. A guiding-case publication is a single derivative
    source, NEVER independent evidence for each event in its summary. A rule
    matches only concrete action descriptions, not user claim keywords.
    """
    cfg=law.get('fact_conditioned_relief_rules') or {}
    rules=cfg.get('rules') or []
    weight_profile=(cfg.get('parasitic_weight_contract') or {}).get('scoring_weights') or {}
    must_have=('distinct_original_act','typed_behavior_conjunct','exact_actor_role_conjunct',
               'verified_event_connection','original_act_cap')
    if any(not isinstance(weight_profile.get(key),int) or weight_profile[key]<1 for key in must_have):
        raise AssertionError('non-dispositive parasitic priority calibration missing/invalid')
    acts=(result.get('origin_master_action_ledger') or {}).get('actions') or []
    ledger={str(r['path_id']):r for r in result.get('responsibility_ledger') or []}
    pipeline=result.get('responsibility_pipeline') or {}
    action_map={str(a['action_id']):a for a in acts}
    if len(action_map)!=len(acts):raise AssertionError('fact-conditioned original action duplicate')
    discovered=[]
    formal=set(map(str,case.get('formally_raised_claim_ids') or []))
    for rule in rules:
        hits={}
        required=rule['required_terms'];alternates=rule.get('at_least_one') or []
        for a in acts:
            aid=str(a['action_id'])
            body=str(a.get('original_human_context') or '')
            for term in required+alternates:
                if term in body:hits.setdefault(term,set()).add(aid)
        if not all(t in hits for t in required):continue
        if alternates and not any(t in hits for t in alternates):continue
        selected=set().union(*(hits[t] for t in required))
        selected.update(*(hits.get(t,set()) for t in alternates))
        # A matching token in a later procedural account is not proof that an
        # *earlier, different kind of act* happened. Requirements may bind
        # specific proof-bearing behaviors, rather than a loose bag of words.
        typed=rule.get('required_typed_terms') or []
        # Existing preissue nodes preserve the actual behavior type; the master
        # action ledger only carries the action ID/source root, not that field.
        # Never infer it from a textual allegation or fabricate a second event.
        event_types={str(n['node_id']):str(n.get('type') or '') for n in
                     (result.get('preissue_choice_conduction') or {}).get('nodes') or []}
        typed_hits=[]
        for item in typed:
            ids={str(a['action_id']) for a in acts
                 if item['term'] in str(a.get('original_human_context') or '')
                 and event_types.get(str(a['action_id']))==item['event_type']}
            if not ids:typed_hits=[];break
            typed_hits.append(ids)
        if len(typed_hits)!=len(typed):continue
        if rule.get('require_distinct_typed_actions') and typed_hits:
            # Each distinct legal-action assertion needs its own human event.
            # The same narrative line cannot be counted as payment and later
            # transfer merely because both words occur there.
            distinct_possible=set()
            for options in typed_hits:
                distinct_possible.update(options)
            if len(distinct_possible)<len(typed_hits):continue
            if len(typed_hits)==2 and typed_hits[0]==typed_hits[1] and len(typed_hits[0])==1:
                continue
        # Enforce true original participant CAPACITY at the same event as the
        # alleged fact. A military prosecutor in this file cannot make another
        # human act a soldier's offense; a forged ID is not proof of service.
        role_conjuncts=rule.get('required_actor_role_conjunctions') or []
        role_ok=True
        for gate in role_conjuncts:
            eligible=False
            for a in acts:
                body=str(a.get('original_human_context') or '')
                if gate['term'] not in body:continue
                for group in a.get('actor_roles_at_action') or []:
                    for info in (group if isinstance(group,list) else [group]):
                        if not isinstance(info,dict):continue
                        role=str(info.get('role') or '')
                        if any(key in role for key in gate['role_any']):
                            eligible=True;break
                    if eligible:break
                if eligible:break
            if not eligible:
                role_ok=False;break
        if not role_ok:continue
        if len(selected)<2:continue  # reject a single assertion dressed as corroboration
        # Separate lawsuits or actors cannot be concatenated just because
        # their descriptions happen to contain the same legal vocabulary.
        # An explicit human-action edge or the same real case is needed;
        # mere mention of a case in a derivative publication is insufficient.
        if rule.get('require_event_connection'):
            acts_by_id={str(a['action_id']):a for a in acts}
            net=(result.get('origin_master_action_ledger') or {}).get('connected_human_choice_network') or {}
            linked={aid:set() for aid in acts_by_id}
            by_case={}; by_source={}; by_person={}
            for act in acts:
                aid=str(act['action_id'])
                if act.get('case_id'):
                    by_case.setdefault(str(act['case_id']),[]).append(aid)
                for actor in act.get('actor_ids') or []:
                    by_person.setdefault(str(actor),[]).append(aid)
            for group in list(by_case.values())+list(by_person.values()):
                for aid in group:
                    linked[aid].update(x for x in group if x!=aid)
            for edge in net.get('edges') or []:
                left,right=str(edge.get('from_action_id') or ''),str(edge.get('to_action_id') or '')
                if left in linked and right in linked:
                    linked[left].add(right);linked[right].add(left)
            visited=set();front=[next(iter(selected))]
            while front:
                aid=front.pop()
                if aid in visited:continue
                visited.add(aid)
                front.extend(linked.get(aid,set())-visited)
            if not selected<=visited:
                continue

        # Follow incumbent objectively recorded occurrence order; never sort
        # chronological acts by opaque action IDs or invent dates for unknowns.
        original_position={str(a['action_id']):j for j,a in enumerate(acts)}
        original_ids=sorted(selected,key=lambda aid: original_position[aid])
        source_roots=sorted({str(action_map[aid].get('source_root')) for aid in original_ids})
        paths={domain:sorted({pid for aid in original_ids for pid in
            action_map[aid]['responsibility_exact_path_ids_by_domain'].get(domain,[])})
            for domain in ('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL')}
        for dom, ids in paths.items():
            for pid in ids:
                if pid not in ledger or ledger[pid]['domain']!=dom or str(ledger[pid]['event_id']) not in selected:
                    raise AssertionError('fact-conditioned candidate stole another act liability')
                if any(pid not in pipeline.get(stage,{}) for stage in
                       ('intake','fact_network','liability','strategy','final_output')):
                    raise AssertionError('fact-conditioned relief lost five-stage path')
        requested=sorted({pid for d in rule['domains'] for pid in paths[d]})
        if not requested:raise AssertionError('fact-conditioned rule lost its review domains')
        request_id='FACT_DERIVED:'+rule['id']
        discovered.append({
           'request_id':request_id,'origin':'ORIGINAL_HUMAN_ACTION_AND_FACT_CONJUNCTION',
           'source_root_ids':source_roots,'original_action_ids':original_ids,
           'source_independence_status':('SINGLE_PUBLISHED_SOURCE_NOT_INDEPENDENT_CORROBORATION'
                if len(source_roots)==1 else 'MULTIPLE_ROOTS_INDEPENDENCE_NOT_VERIFIED'),
           'undated_action_ids_need_temporal_proof':[aid for aid in original_ids
                if not action_map[aid].get('occurred_at')],
           'matched_original_action_terms':{t:sorted(v) for t,v in hits.items()},
           'human_action_time_precision_preserved':True,
           'law_at_event_candidate':list(rule['law_at_event']),
           'successor_law_candidate':list(rule['successor_law']),
           'effective_version_and_original_articles_must_be_verified':True,
           'review_domains':list(rule['domains']),
           'original_three_domain_routes_by_event':{aid:deepcopy(action_map[aid]['responsibility_exact_path_ids_by_domain']) for aid in original_ids},
           'requested_liability_path_ids':requested,
           'five_stage_existing_path_trace':{stage:{pid:deepcopy(pipeline[stage][pid]) for pid in requested}
              for stage in ('intake','fact_network','liability','strategy','final_output')},
           'claimant_action':rule['request'],
           'opponent_arguments_and_rebuttal':rule['opposition'],
           'competent_body_candidate':rule['competent_body'],
           'instrument':rule['instrument'],
           'deadline_rule':'核行为时有效法、起算点、送达及在先行权材料；不可编造期限',
           'evidence_advantage':'保持每件原始行为及来源、节点间时序；公开指导案例只为次级验证资料',
           'claim_status':'ALREADY_EXPRESSLY_IDENTIFIED' if request_id in formal else 'NOT_LISTED_PENDING_EXISTING_PLEADING_REVIEW',
           'authority_and_legal_basis_verified':False,
           'guilt_and_judgment_not_automatically_inferred':True,
           'not_a_legal_finding':True,
           # Non-dispositive parasitic DERIVATION WEIGHT: existing fact graph only.
           # Concrete typed acts + role matches outrank mere repeated source facts.
           'derivation_weight': {
               'score': min(len(original_ids),weight_profile['original_act_cap'])*weight_profile['distinct_original_act']+
                        weight_profile['typed_behavior_conjunct']*len(typed_hits)+
                        weight_profile['exact_actor_role_conjunct']*len(role_conjuncts)+
                        (weight_profile['verified_event_connection'] if rule.get('require_event_connection') else 0),
               'components': {'distinct_original_acts':min(len(original_ids),weight_profile['original_act_cap']),
                              'typed_behavior_conjuncts':len(typed_hits),
                              'exact_actor_role_conjuncts':len(role_conjuncts),
                              'event_connection_tested':bool(rule.get('require_event_connection'))},
               'only_strategy_priority_not_legal_validity':True,
               'no_base_liability_or_right_was_reweighted':True},
           'actual_execution':'NOT_FILED'})
    return {'source':'INCUMBENT_CHOICE_CHAIN_CORE_ONLY','legal_rule_contract':cfg.get('contract_id'),
       'matched_requests':discovered,
       'weighted_review_order':[item['request_id'] for item in sorted(
           discovered,key=lambda r:(-r['derivation_weight']['score'],r['request_id']))],
       'independent_sources_not_inflated':True,
       'no_six_fixed_templates_used':True}



def _affirmative_private_judicial_forgery_text(description):
    """Denial/second-hand report is not the actor's affirmative forgery act."""
    body=str(description or '')
    if any(x in body for x in ('未伪造','并未伪造','没有伪造','并非伪造',
        '否认伪造','未编造','未冒充','没有虚构','并未虚构','被他人伪造','被冒用','无证据证明伪造','伪造指控不成立')):
        return False
    return any(x in body for x in ('伪造','自行编造','虚构','假冒','虚假','编造','假的'))


def _criminal_charge_sentence_calibration(case, result, law):
    """Parasitic calibration over ONE existing real-human-action graph.

    Published holdings are never loaded as observations. Review candidates and
    statute bands are separate from guilt, judicial sentencing, and civil rights.
    """
    contract = law.get('criminal_charge_sentence_calibration') or {}
    rules = contract.get('judicial_cases') or []
    master = (result.get('origin_master_action_ledger') or {}).get('actions') or []
    paths = {str(x['path_id']): x for x in result.get('responsibility_ledger') or []}
    pipe = result.get('responsibility_pipeline') or {}
    stages = ('intake','fact_network','liability','strategy','final_output')
    rows=[]
    original_order={a['action_id']:i for i,a in enumerate(master)}
    for rule in rules:
        hits=[]; termmap={}
        for a in master:
            text=str(a.get('original_human_context') or '')
            # Never turn a categorical denial or immediately returned unsolicited
            # transfer into admitted bribery. Reversed receipt ≠ criminal guilt.
            if rule['code']=='ACCEPT_BRIBE' and any(neg in text for neg in (
                '未收受','没有收受','并未收受','不存在收受','拒绝收受','收受行为未经证实','未取得任何财物',
                '被诬告受贿','无证据证明受贿','立即退回转账','收到后立即退回')):
                continue
            groups=[tuple(t for t in group if t in text) for group in rule['needed']]
            if any(groups):
                hits.append(a)
                termmap[a['action_id']]=[list(g) for g in groups]
        evidence_groups=[]
        for group in rule['needed']:
            matches={a['action_id'] for a in hits if any(term in str(a.get('original_human_context') or '') for term in group)}
            if not matches:break
            evidence_groups.append(matches)
        if len(evidence_groups)!=len(rule['needed']):continue
        if rule['code'] in ('FORGED_STATE_DOCUMENT','FAKE_COURT_PROCEDURE_FRAUD'):
            # Author-created false judicial papers are not a REAL court trial.
            # Only an exact actor's document creation/presentation qualifies;
            # a victim's report or genuine court verification is not forgery.
            evtypes={str(x['node_id']):str(x.get('type') or '') for x in
                     (result.get('preissue_choice_conduction') or {}).get('nodes') or []}
            forged=[a for a in master if evtypes.get(a['action_id']) in
                    ('CHANGE_FACT_ACCOUNT','SUBMIT_EXHIBIT','INSTITUTION_ACT')
                and _affirmative_private_judicial_forgery_text(a.get('original_human_context'))
                and any(x in str(a.get('original_human_context') or '') for x in ('法院','人民法院'))
                and any(x in str(a.get('original_human_context') or '') for x in
                    ('判决书','裁定书','调解书','调解协议','解封公告','开庭通知','受理回执','法院公文'))]
            if not forged:continue
            if rule['code']=='FAKE_COURT_PROCEDURE_FRAUD':
                paid=[a for a in master if evtypes.get(a['action_id'])=='PROPERTY_POSSESSION'
                    and any(x in str(a.get('original_human_context') or '') for x in
                        ('收取','索取','获取','骗取','骗得','诈骗','支付','收到','获得'))
                    and any(x in str(a.get('original_human_context') or '') for x in
                        ('元','费','资金','款'))]
                if not any(set(a.get('actor_ids') or [])&set(b.get('actor_ids') or [])
                    for a in forged for b in paid):continue
        if rule['code']=='PROJECT_FRAUD':
            kinds={str(x['node_id']):str(x.get('type') or '') for x in
                   (result.get('preissue_choice_conduction') or {}).get('nodes') or []}
            # Later victim reports or judicial restatements of an alleged fraud
            # cannot substitute an alleged perpetrator's initial deceptive act.
            affirmative = [a for a in master if kinds.get(a['action_id']) in
                ('CHANGE_FACT_ACCOUNT','SUBMIT_PLEADING','CONTRACT_FORMATION','INSTITUTION_ACT')
                and any(t in str(a.get('original_human_context') or '') for t in ('伪造','虚增','捏造'))
                and any(t in str(a.get('original_human_context') or '') for t in ('工程量','工程造价','工程款','工程资料'))]
            if not affirmative:continue
        if rule['code']=='REFUSE_EXECUTION':
            # Asset receipt by an uninformed third party, or an official's
            # failure to assist, cannot stand in for the debtor's own refusal.
            debtor_actions=[]
            for a in master:
                roles=[str(role.get('role') or '') for r in a.get('actor_roles_at_action') or []
                       for role in (r if isinstance(r,list) else [r]) if isinstance(role,dict)]
                t=str(a.get('original_human_context') or '')
                if any(n in t for n in ('未证明其转移','未证实转移','未查明转移','无证据证实转移')):
                    continue
                if any('被执行人' in role or '债务人' in role for role in roles) and \
                   any(word in t for word in ('转移','隐匿','隐藏')) and \
                   any(word in t for word in ('补偿款','执行款','财产')):
                    debtor_actions.append(a)
            if not debtor_actions:continue
        chosen=set().union(*evidence_groups)
        if rule['code']=='FORGED_STATE_DOCUMENT':
            chosen={a['action_id'] for a in forged}
        elif rule['code']=='FAKE_COURT_PROCEDURE_FRAUD':
            # Fake papers and paid property must be attributable to the SAME
            # actor; no other person's statement becomes the actor's deed.
            participants={str(actor) for a in forged for actor in a.get('actor_ids') or []}
            chosen={a['action_id'] for a in forged+paid
                if participants.intersection(map(str,a.get('actor_ids') or []))}
        if len(chosen)<rule.get('min_actions',1):continue
        # All predicates must belong to a genuinely connected human-action
        # cluster. Merely sharing a publication URL never joins strangers.
        graph={a['action_id']:set() for a in master}
        by_case={};by_actor={}
        for a in master:
            aid=a['action_id']
            by_case.setdefault(str(a.get('case_id') or ''),set()).add(aid)
            for actor in a.get('actor_ids') or []:
                by_actor.setdefault(str(actor),set()).add(aid)
        for group in list(by_case.values())+list(by_actor.values()):
            for aid in group:graph[aid].update(group-{aid})
        for edge in ((result.get('origin_master_action_ledger') or {})
                    .get('connected_human_choice_network') or {}).get('edges') or []:
            left,right=edge.get('from_action_id'),edge.get('to_action_id')
            if left in graph and right in graph:
                graph[left].add(right);graph[right].add(left)
        reached=set();todo=[next(iter(chosen))]
        while todo:
            aid=todo.pop()
            if aid in reached:continue
            reached.add(aid);todo.extend(graph.get(aid,set())-reached)
        if not chosen<=reached:continue
        actors={actor for a in master if a['action_id'] in chosen for actor in a.get('actor_ids') or []}
        role_actions=[]
        for a in master:
            if a['action_id'] not in chosen:continue
            roles=[str(row.get('role') or '') for group in a.get('actor_roles_at_action') or []
                    for row in (group if isinstance(group,list) else [group]) if isinstance(row,dict)]
            if any(any(keyword in role for keyword in rule['official_role']) for role in roles):
                role_actions.append(a)
        if rule['official_role'] and not role_actions:continue
        # Source files and case-family identity are evidence; merely sharing one
        # published webpage is NOT proof the participants are the same person.
        if rule['code'] in ('OFFICE_ABUSE','ACCEPT_BRIBE'):
            exact_actor_group={actor for a in role_actions for actor in a.get('actor_ids') or []}
            if not exact_actor_group:continue
            if rule['code']=='OFFICE_ABUSE':
                # The same official must be linked to the abuse/false-adjudication
                # action, not an unrelated officer appearing in a separate case.
                if not any(len([a for a in role_actions if actor in (a.get('actor_ids') or [])])>=2 for actor in exact_actor_group):
                    continue
        chosen_rows=sorted([a for a in master if a['action_id'] in chosen],key=lambda x:original_order[x['action_id']])
        # Explicit formal proceedings are mandatory to apply post-2015 Article 307-1.
        if rule.get('requires_dated_new_filing'):
            types={str(n['node_id']):str(n.get('type') or '') for n in
                (result.get('preissue_choice_conduction') or {}).get('nodes') or []}
            new_claim=[a for a in chosen_rows if str(a.get('occurred_at') or '')[:10]>='2015-11-01'
                       and types.get(a['action_id']) in ('FILE_CLAIM','FILE_COUNTERCLAIM','SUBMIT_PLEADING')
                       and any(t in str(a.get('original_human_context') or '') for t in ('起诉','提起诉讼','诉讼'))
                       and any(t in str(a.get('original_human_context') or '') for t in
                           ('虚假诉讼','捏造债权','虚构债权','捏造民事法律关系','虚构民事法律关系',
                            '伪造合同提起诉讼','伪造证据提起诉讼','以捏造事实起诉','以虚构事实起诉'))]
            if not new_claim:continue
        observed_dates=sorted(str(a.get('occurred_at')) for a in chosen_rows if a.get('occurred_at'))
        if observed_dates and all(d<rule['available_at'] for d in observed_dates):continue
        liability={}
        for a in chosen_rows:
            ids=list(a.get('responsibility_exact_path_ids_by_domain',{}).get('PERSONAL_CRIMINAL') or [])
            for pid in ids:
                if pid not in paths or paths[pid]['event_id']!=a['action_id']:
                    raise AssertionError('sentencing weight took liability from different source act')
                if any(pid not in pipe.get(stage,{}) for stage in stages):
                    raise AssertionError('sentencing weight detached prior five-stage liability')
            liability[a['action_id']]=ids
        source_roots=sorted({str(a.get('source_root') or '') for a in chosen_rows})
        band=rule.get('punishment_if_aggravated')
        rows.append({
            'charge_id':rule['code'],'charge_candidate':rule['charge_zh'],
            'article':rule['article'],'official_statute_lookup':rule['source_url'],
            'action_ids':[a['action_id'] for a in chosen_rows],
            'action_actor_ids':{a['action_id']:list(a.get('actor_ids') or []) for a in chosen_rows},
            'source_roots':source_roots,
            'single_derivative_official_case_is_not_independent_corroboration':len(source_roots)==1,
            'require_elements_and_effective_version':rule['caveat'],
            'offense_legal_window_start':rule['available_at'],
            'observed_time_precision_preserved':observed_dates,
            'proof_not_merits':True,'conviction_not_assumed':True,
            'exact_person_offense_attribution_pending':True,
            'weight_only_not_base_responsibility':True,
            'weight': {'total':min(6,len(chosen))+sum(bool(x) for x in evidence_groups)+
                (2 if role_actions else 0), 'same_action_one_source_not_multiplied':True},
            'applicable_sentencing_band': (dict(band) if band else None),
            'sentencing_status':'CONDITIONAL_BAND_ELEMENTS_PENDING' if band else 'UNDETERMINED_MISSING_AMOUNT_OR_ELEMENT',
            'case_judgment_not_input_to_calibration':True,
            'existing_criminal_liability_by_action':liability,
            'five_stage_route_preservation_verified':True})
    # Legal sentencing tiers are statute-derived options, never a selected tier.
    # A missing amount, missing interview, or missing published underlying exhibit
    # may prevent tier selection but MUST NOT erase the underlying statutory text.
    for candidate in rows:
        rule=next(r for r in rules if r['code']==candidate['charge_id'])
        candidate['statutory_punishment_options']=[dict(t) for t in
            rule.get('statutory_sentence_catalog') or rule.get('historical_statutory_tiers') or []]
        if not candidate['statutory_punishment_options']:
            raise AssertionError('recognized charge has no lawful sentencing tier catalog')
        candidate['statutory_options_available_even_if_tier_unproved']=True
        candidate['selected_tier_id']=None
        candidate['practice_sentence_interval_months']=None
        candidate['tier_selection_not_a_verdict']=True

    # Subject-specific continuation.  The grouped published-case hypothesis is a
    # *context graph*, NEVER attribution of every context act to every person.
    # Reuse the incumbent actor/route ledger; do not compile a second case.
    subject_rows=[]
    all_actions={a['action_id']:a for a in master}
    procedural_types={str(n['node_id']):str(n.get('type') or '') for n in
                      (result.get('preissue_choice_conduction') or {}).get('nodes') or []}
    for candidate in rows:
        code=candidate['charge_id']
        rule=next(r for r in rules if r['code']==code)
        participants=set(a for people in candidate['action_actor_ids'].values() for a in people)
        for actor in sorted(participants):
            # Each charge needs the named actor's own act or a documented
            # implementing capacity in THAT act.  Case membership never counts.
            own=[all_actions[aid] for aid in candidate['action_ids']
                 if actor in (all_actions[aid].get('actor_ids') or [])]
            direct=[]
            for act in own:
                desc=str(act.get('original_human_context') or '')
                role_names=[str(z.get('role') or '') for g in act.get('actor_roles_at_action') or []
                            for z in (g if isinstance(g,list) else [g]) if isinstance(z,dict)]
                is_official=any(any(k in v for k in rule['official_role']) for v in role_names)
                kind=procedural_types.get(act['action_id'])
                if code=='REFUSE_EXECUTION':
                    if not any(('被执行人' in v or '债务人' in v) for v in role_names):continue
                    if any(x in desc for x in ('未证明其转移','未证实转移','未查明转移','无证据证实转移')):continue
                    if not (any(x in desc for x in ('转移','隐匿','隐藏')) and
                            any(x in desc for x in ('执行','补偿款','财产'))):continue
                elif code=='ACCEPT_BRIBE':
                    if not is_official or not (any(x in desc for x in ('收受','非法收受')) and
                                                  any(x in desc for x in ('财物','款项','贿赂'))):continue
                    if any(x in desc for x in ('未收受','没有收受','并未收受','不存在收受','拒绝收受','收受行为未经证实','未取得任何财物','被诬告受贿','无证据证明受贿','立即退回转账','收到后立即退回')):continue
                elif code=='OFFICE_ABUSE':
                    if not is_official or not any(x in desc for x in ('虚假','虚构','伪造','调解书','违规','低价过户')):continue
                elif code=='FORGED_STATE_DOCUMENT':
                    if kind not in ('CHANGE_FACT_ACCOUNT','SUBMIT_EXHIBIT','INSTITUTION_ACT'):continue
                    if not (_affirmative_private_judicial_forgery_text(desc) and
                        ('法院' in desc or '人民法院' in desc) and
                        any(x in desc for x in ('判决书','裁定书','调解书','调解协议','解封公告','开庭通知','受理回执','法院公文'))):continue
                elif code=='FAKE_COURT_PROCEDURE_FRAUD':
                    if kind!='PROPERTY_POSSESSION':continue
                    ownforged=[a for a in own if procedural_types.get(a['action_id']) in
                        ('CHANGE_FACT_ACCOUNT','SUBMIT_EXHIBIT','INSTITUTION_ACT')
                        and _affirmative_private_judicial_forgery_text(a.get('original_human_context'))
                        and '法院' in str(a.get('original_human_context') or '')]
                    if not ownforged or not any(x in desc for x in ('收取','索取','获取','骗取','骗得','诈骗','支付','收到','获得')):continue
                    if not any(x in desc for x in ('元','费','资金','款')):continue
                elif code=='PROJECT_FRAUD':
                    if kind not in ('CHANGE_FACT_ACCOUNT','SUBMIT_PLEADING','CONTRACT_FORMATION','INSTITUTION_ACT'):continue
                    if not (any(x in desc for x in ('伪造','虚增','捏造')) and
                            any(x in desc for x in ('工程量','工程造价','工程款','工程资料'))):continue
                elif code=='FALSE_LITIGATION':
                    if kind not in ('FILE_CLAIM','FILE_COUNTERCLAIM','SUBMIT_PLEADING'):continue
                    if not (any(x in desc for x in ('伪造','虚构','捏造')) and
                            any(x in desc for x in ('起诉','提起诉讼','诉讼'))):continue
                else:continue
                direct.append(act)
            if not direct:continue
            if code=='OFFICE_ABUSE':
                official_behavior=[a for a in own if any(k in str(a.get('original_human_context') or '')
                                   for k in ('职务便利','利用职务','副院长'))]
                if not official_behavior or len(own)<2:continue
            # The direct predicate and contextual prosecution facts have distinct
            # roles.  Never borrow a second actor's criminal liability path.
            direct_ids=[a['action_id'] for a in direct]
            actor_paths=[]
            for a in direct:
                for pid in a['responsibility_exact_path_ids_by_domain']['PERSONAL_CRIMINAL']:
                    if paths[pid]['event_id']!=a['action_id'] or any(pid not in pipe[st] for st in stages):
                        raise AssertionError('person-level charge stole or dropped a five-stage path')
                    actor_paths.append(pid)
            # A law-era reference must not pretend that an undated source act is
            # a verified date, nor turn 2015 amendment into an earlier act.
            dates=[str(a['occurred_at']) for a in direct if a.get('occurred_at')]
            date_state='PENDING_ACT_TIME' if len(dates)!=len(direct) else (
                'PARTIAL_DATE_PRECISION' if any(len(x)<10 for x in dates) else 'DAYS_RECORDED_ORIGINALS_PENDING')
            if dates and any(x < rule['available_at'] for x in dates):
                # Person-specific conduct predating creation of an offense cannot
                # be promoted just because another person's later act occurred.
                continue
            provisional_band=rule.get('punishment_if_aggravated')
            statutory_history=rule.get('statutory_sentence_catalog') or rule.get('historical_statutory_tiers') or []
            if not statutory_history:
                raise AssertionError('person charge lost legal sentencing tiers')
            historical_candidates=[]
            def _law_time_might_overlap(dt, start, end):
                # A recorded year or month is a TIME SPAN, not an invented day.
                # Thus a record '2015-11' may overlap both sides of a Nov-1
                # change ONLY if its span actually does. No lexicographic guess.
                part=str(dt)[:10]
                if len(part)>=10:
                    lo=part[:10];hi=part[:10]+'z'
                elif len(part)==7:
                    lo=part+'-01';hi=part+'-32'
                elif len(part)==4:
                    lo=part+'-01-01';hi=part+'-12-32'
                else:
                    return True
                return hi>start and (not end or lo<end)
            for hist in statutory_history:
                start,end=hist['valid_from'],hist.get('valid_before')
                if dates and all(not _law_time_might_overlap(dt,start,end) for dt in dates):
                    continue
                historical_candidates.append(dict(hist))
            if not historical_candidates:
                raise AssertionError('recognized charge lost all statute versions; check actual act dates')
            subject_rows.append({
                'charge_id':code,'charge_candidate':candidate['charge_candidate'],
                'subject_actor_id':actor,'subject_direct_action_ids':direct_ids,
                'context_action_ids':list(candidate['action_ids']),
                'context_is_not_conspiracy_or_automatic_attribution':True,
                'subject_criminal_liability_path_ids':sorted(set(actor_paths)),
                'original_source_roots':sorted({str(a.get('source_root') or '') for a in direct}),
                'same_source_is_not_independent_corroboration':True,
                'article':rule['article'],'official_statute_lookup':rule['source_url'],
                'offense_available_at':rule['available_at'],
                'occurred_at_precision':date_state,
                'punishment_tier_is_conditional':True,
                'conditional_statutory_band':dict(provisional_band) if provisional_band else None,
                'sentencing_band_status':('ELEMENTS_AND_EVENT_TIME_MUST_BE_VERIFIED' if provisional_band else
                                          'MISSING_AMOUNT_OR_REQUIRED_AGGRAVATION'),
                'possible_event_time_statute_tiers':historical_candidates,
                'statutory_punishment_options':historical_candidates,
                'statutory_tier_catalog_status':('PARTIAL_DATE_PENDING_VERSION' if
                     date_state!='DAYS_RECORDED_ORIGINALS_PENDING' else 'OPTIONS_LISTED_TIER_UNSELECTED'),
                'selected_statutory_tier_id':None,
                'legal_statutory_options_do_not_require_case_specific_exhibits':True,
                'practice_sentence_interval_months':None,
                'practice_sentencing_status':'EVIDENCE_AND_LAWFUL_ADJUSTMENT_PENDING',
                'final_sentence_disclaimer':contract.get('all_sentences_evidence_disclaimer',
                    '最终刑期以侦查、审判机关最终取得并依法审查认定的实际证据为准。'),
                'sentence_adjustment_evidence_ledger':[],
                'official_source_and_fact_version_are_not_self_certified':True,
                'no_later_interpretation_backdated':True,
                'later_interpretation_not_retroactive':dict(rule.get('later_interpretation_not_retroactive') or {}),
                'sentence_comparison_is_external_and_after_run':True,
                'guilt_and_final_quantum_not_inferred':True,
                'original_personal_criminal_path_status_unchanged':True,
                'unit_civil_and_organizational_paths_unchanged':True})
    # Only verified evidence may adjust a person-specific PRACTICE estimate.
    # The statutory range catalog above is supplied independently of that proof.
    # This read-only audit NEVER creates/changes/terminates a liability path.
    supplied_factors=case.get('sentencing_factor_evidence') or []
    if not isinstance(supplied_factors,list):
        raise TypeError('sentencing_factor_evidence must be a list')
    for factor in supplied_factors:
        if not isinstance(factor,dict):
            raise TypeError('sentencing factor must be a record')
        subject=str(factor.get('subject_actor_id') or '')
        code=str(factor.get('charge_id') or '')
        person=next((x for x in subject_rows if x['subject_actor_id']==subject and
                     x['charge_id']==code),None)
        if person is None:
            raise AssertionError('sentence evidence detached from actual charged actor')
        evidence=list(factor.get('original_evidence_refs') or [])
        own_refs={str(ref) for aid in person['subject_direct_action_ids']
                  for ref in (all_actions[aid].get('evidence_refs') or [])}
        if not evidence or not set(map(str,evidence))<=own_refs:
            raise AssertionError('sentence adjustment reused unrelated evidence')
        if factor.get('verified') is True and not all(factor.get(k) for k in
                    ('official_norm_source','norm_article','effective_version','lawful_adjustment_reason')):
            raise AssertionError('verified adjustment missing official legal basis')
        person['sentence_adjustment_evidence_ledger'].append({
            'factor_type':factor.get('factor_type','FACT_TO_REVIEW'),
            'original_evidence_refs':evidence,
            'verified':factor.get('verified') is True,
            'official_norm_source':factor.get('official_norm_source'),
            'norm_article':factor.get('norm_article'),
            'effective_version':factor.get('effective_version'),
            'lawful_adjustment_reason':factor.get('lawful_adjustment_reason'),
            'numeric_effect_not_invented':True,
        })
        person['practice_sentencing_status']=('FACTORS_LOGGED_NO_VERIFIED_QUANTITATIVE_GUIDELINE'
            if any(z['verified'] for z in person['sentence_adjustment_evidence_ledger'])
            else 'EVIDENCE_AND_LAWFUL_ADJUSTMENT_PENDING')

    # Named-actor, named-offense legal-tender and judicial-practice refinement.
    # Never infer a judicial range from a published disposition or fabricate a
    # percent reduction. An interval can be narrowed only by an independently
    # verified legal tier AND a separately sourced quantitative guideline.
    selections=case.get('verified_sentencing_tier_selection') or []
    practice=case.get('verified_practice_sentencing_intervals') or []
    for dataset,name in ((selections,'verified_sentencing_tier_selection'),
                         (practice,'verified_practice_sentencing_intervals')):
        if not isinstance(dataset,list):
            raise TypeError(name+' must be a list')
    keyed={(x['subject_actor_id'],x['charge_id']):x for x in subject_rows}
    consumed=set()
    for entry in selections:
        if not isinstance(entry,dict):raise TypeError('statutory tier selection must be a record')
        key_id=(str(entry.get('subject_actor_id') or ''),str(entry.get('charge_id') or ''))
        if key_id not in keyed or key_id in consumed:
            raise AssertionError('duplicate/unconnected actor statutory tier')
        consumed.add(key_id)
        row=keyed[key_id]
        if row['occurred_at_precision']=='PENDING_ACT_TIME':
            raise AssertionError('cannot select historical criminal tier without verified act era')
        selected=next((x for x in row['statutory_punishment_options']
                       if x['tier_id']==entry.get('tier_id')),None)
        if not selected:raise AssertionError('selected statutory tier is not valid at given act time')
        needed=('official_norm_source','norm_article','effective_version','verified_elements')
        if entry.get('verified') is not True or not all(entry.get(x) for x in needed):
            raise AssertionError('actor punishment tier requires independent legal verification')
        refs=list(entry.get('original_evidence_refs') or [])
        ownrefs={str(ref) for aid in row['subject_direct_action_ids']
                 for ref in (all_actions[aid].get('evidence_refs') or [])}
        if not refs or not set(map(str,refs))<=ownrefs:
            raise AssertionError('actor punishment tier requires own-action original evidence')
        row['selected_statutory_tier_id']=selected['tier_id']
        row['selected_statutory_tier_basis']={k:entry[k] for k in needed}
        row['selected_statutory_tier_evidence_refs']=refs
        row['sentencing_band_status']='SELECTED_WITH_VERIFIED_FACTS_NOT_CONVICTION'
    covered=set()
    for entry in practice:
        if not isinstance(entry,dict):raise TypeError('practice estimate must be a record')
        key_id=(str(entry.get('subject_actor_id') or ''),str(entry.get('charge_id') or ''))
        if key_id not in keyed or key_id in covered:
            raise AssertionError('duplicate/unconnected actor practice estimate')
        covered.add(key_id)
        row=keyed[key_id]
        if not row['selected_statutory_tier_id']:
            raise AssertionError('practice interval requires independently selected statutory tier')
        if entry.get('verified') is not True or not all(entry.get(k) for k in
                ('official_guideline_source','effective_version','adjustment_reason')):
            raise AssertionError('practice range cannot rely on unverified formula')
        lo,hi=entry.get('min_months'),entry.get('max_months')
        if (not isinstance(lo,int) or isinstance(lo,bool) or not isinstance(hi,int)
                or isinstance(hi,bool) or lo<0 or lo>hi):
            raise AssertionError('invalid practice sentence interval')
        tier=next(x for x in row['statutory_punishment_options']
                  if x['tier_id']==row['selected_statutory_tier_id'])
        lower,upper=tier.get('imprisonment_months_min'),tier.get('imprisonment_months_max')
        if (lower is None or upper is None or lo<lower or hi>upper):
            raise AssertionError('practice range must stay within independently selected imprisonment tier; statutory mitigation requires separate audit')
        refs=list(entry.get('original_evidence_refs') or [])
        ownrefs={str(ref) for aid in row['subject_direct_action_ids']
                 for ref in (all_actions[aid].get('evidence_refs') or [])}
        if not refs or not set(map(str,refs))<=ownrefs:
            raise AssertionError('practice estimate reuses unrelated evidence')
        row['practice_sentence_interval_months']={'min_months':lo,'max_months':hi,
             'legal_guideline_source':entry['official_guideline_source'],
             'adjustment_reason':entry['adjustment_reason'],
             'evidence_refs':refs,'conditional_not_judicial_result':True}
        row['practice_sentencing_status']='GUIDELINE_AND_EVIDENCE_BOUND_INTERVAL_NOT_CONVICTION'

    # Article 69 concurrence review per PERSON, never an automatic sum of
    # different persons' offenses.  It must not compute a combined term when
    # statutory bands, offense independence or mitigation are unresolved.
    grouped_subjects={}
    for row in subject_rows:grouped_subjects.setdefault(row['subject_actor_id'],[]).append(row)
    concurrence=[]
    for person,arr in sorted(grouped_subjects.items()):
        distinct={x['charge_id'] for x in arr}
        if len(distinct)<2:continue
        independent=len(set().union(*(set(x['subject_direct_action_ids']) for x in arr))) > max(
                    len(x['subject_direct_action_ids']) for x in arr)
        complete=all(x['conditional_statutory_band'] is not None for x in arr)
        concurrence.append({'subject_actor_id':person,'separate_charge_ids':sorted(distinct),
             'article':'中华人民共和国刑法第六十九条',
             'independence_of_criminal_acts_requires_review':True,
             'distinct_behavior_candidate':independent,
             'all_statutory_bands_present':complete,
             'statutory_option_catalogs_present_for_every_offense':all(
                 bool(x.get('statutory_punishment_options')) for x in arr),
             'same_person_separate_charge_legal_tier_options':{
                 x['charge_id']:[t['tier_id'] for t in x['statutory_punishment_options']]
                 for x in arr},
             'combined_practice_interval_status':'PENDING_PERSON_SPECIFIC_TIERS_AND_EVIDENCE',
             'combined_sentence_months':None,
             'state':'PENDING_INDEPENDENCE_AND_BANDS_NO_PREDICTED_TERM',
             'no_cross_person_or_cross_organization_aggregation':True})
    return {'source':'SAME_INCUMBENT_ORIGINAL_ACTS_ONLY','scope':'NON_DISPOSITIVE_CHARGE_SENTENCE_WEIGHT',
        'rule_contract':contract.get('rule_id'),'charge_candidates':rows,
        'person_charge_candidates':subject_rows,
        'person_concurrence_reviews':concurrence,
        'person_level_review_is_not_group_verdict':True,
        'ordered_offense_candidates':[x['charge_id'] for x in sorted(rows,key=lambda x:-x['weight']['total'])],
        'no_verdict_leakage':True,'does_not_close_any_civil_or_organizational_paths':True,
        'known_sentence_must_be_scored_externally_after_run':True,
        'all_recognized_charges_include_statutory_tier_options':all(
            bool(x.get('statutory_punishment_options')) for x in rows),
        'legal_tiers_are_not_practice_interval_or_conviction':True}


# The PDF ordering is an immutable predecessor dependency on the incumbent
# person/right/action graph.  It is NOT a second controller or source of law.
def _pdf_ordered_derivation(case, result, law):
    order=law['pdf_structural_order']
    stages=order['stages']
    if len(stages)!=13 or [s['index'] for s in stages]!=list(range(1,14)):
        raise AssertionError('PDF dependency source order drifted')
    if [s['source_heading'] for s in stages][5:7]!=['六','六']:
        raise AssertionError('PDF duplicate sixth headings were silently merged')
    if any(s['depends_on']!=([] if j==0 else [stages[j-1]['stage_id']]) for j,s in enumerate(stages)):
        raise AssertionError('PDF strict dependency order damaged')
    raw=str(case.get('claim') or case.get('protected_goal') or case.get('question') or '')
    goal=str(result.get('protected_goal') or raw)
    reconstruction=result.get('problem_reconstruction') or {}
    people=result.get('all_participant_actor_root') or {}
    master=result.get('origin_master_action_ledger') or {}
    rights=result.get('rights_origin_first') or {}
    evidence=result.get('procedure_evidence_conduction') or {}
    norm=result.get('automatic_norm_chains') or {}
    strategy=result.get('strategy_six_questions') or {}
    ledger=result.get('responsibility_ledger') or []
    pipeline=result.get('responsibility_pipeline') or {}
    documents=[d for d in (case.get('documents') or []) if isinstance(d,dict) and isinstance(d.get('body'),str) and d.get('body','').strip() and d.get('doc_id')]
    original_roots={str(d.get('source_root') or d['doc_id']) for d in documents}
    action_ids=sorted({str(a['action_id']) for a in master.get('actions') or []})
    right_ids=sorted({str(r['right_id']) for r in rights.get('rights') or []})
    route_ids=sorted({str(r['path_id']) for r in ledger if r.get('path_id')})
    source_refs=sorted({str(r) for a in master.get('actions') or [] for r in a.get('evidence_refs') or []})
    # Actual contextual matching is a non-controller provider and never
    # fabricates originals when the dossier has none.
    restored=[]
    import machine_context_corpus as _machine_context
    # The main controller has already verified every supplied occurrence.
    session=_machine_context.session_for_case(case)
    if documents and raw:
        source=ROOT/'scripts/context_engine.py'
        spec=importlib.util.spec_from_file_location('jwz_pdf_order_context_provider',source)
        if spec is None or spec.loader is None:raise ImportError('context provider missing')
        import sys
        module=sys.modules.get(spec.name)
        if module is None:
            module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
        original_docs=[module.Document(str(d['doc_id']),d['body'],str(d.get('source_root') or d['doc_id']),str(d.get('doc_type') or '未分类'),str(d.get('date') or '未核实')) for d in documents]
        restored=module.restore_context(raw,original_docs,top_k=5,neighbor_lines=1,machine_session=session)
    contexts=[{'doc_id':b.doc_id,'source_root':b.root,'start':b.start,'end':b.end,
               'source_text_sha256':hashlib.sha256(b.exact_context.encode('utf-8')).hexdigest(),
               'matched_offsets':[[s.start,s.end] for s in b.matched_spans],
               'context_source':session.locate(b.doc_id,'body',b.start,b.end),
               'matched_contexts':[session.locate(b.doc_id,'body',s.start,s.end) for s in b.matched_spans]} for b in restored]
    source_reuse=(evidence.get('source_reuse_audit') if evidence else None)
    active_cases=result.get('case_family_network') or {}
    chrono=result.get('event_chronology') or []
    # The word 'verified' in a client-supplied key is NOT verification.
    # Every proposed scholarly/legal conclusion needs a byte-matching original.
    originals={str(d['doc_id']):hashlib.sha256(d['body'].encode('utf-8')).hexdigest() for d in documents}
    def source_attested(key):
        value=case.get(key)
        rows=value if isinstance(value,list) else [value] if isinstance(value,dict) else []
        return bool(rows) and all(isinstance(x,dict) and
            x.get('original_doc_id') in originals and
            x.get('original_text_sha256')==originals[x['original_doc_id']] and
            x.get('claim_or_rule') for x in rows)
    proofs={
      'claim_lock':bool(goal and raw==goal and reconstruction.get('protected_goal_immutable')==goal),
      'semantic_completion':bool(reconstruction.get('raw_question_immutable')==raw and reconstruction.get('real_task')),
      'multi_intent_rewrite':bool(reconstruction.get('task_dag')),
      'question_expansion':bool(reconstruction.get('task_dag') and len(people.get('participants') or []) and len(right_ids)),
      'true_dispute':bool(reconstruction.get('real_task') and result.get('protected_goal')),
      'ranked_context':bool(contexts),
      'adjacent_merge':bool(contexts and all(row['matched_offsets'] for row in contexts)),
      'original_scope':bool(documents and all(d.get('source_root') for d in documents)),
      'chronological_facts':bool(chrono and active_cases.get('chronology_first_before_judgment_issues')),
      'actors_law_relation':bool(people.get('actions') and rights.get('rights')),
      'subtask_graph':bool(reconstruction.get('task_dag')),
      'factual_dependency':bool(master.get('connected_human_choice_network',{}).get('one_source_of_truth')),
      'independent_sources':isinstance(source_reuse,list),
      'conflicting_sources':isinstance(result.get('role_behavior_revision_ledger'),(list,dict)),
      'original_recheck':bool(documents and contexts and evidence.get('all_actions_reach_proof_review')),
      'case_chronology':bool(chrono),
      'true_issue':bool(result.get('preissue_choice_conduction',{}).get('findings')),
      'transaction_characterization':bool(result.get('real_world_procedural_strategy')),
      'claim_formation':bool(strategy.get('human_initiated_action_demands')),
      'abnormal_knowledge':bool(result.get('preissue_choice_conduction',{}).get('professional_intent_first')),
      'proof_action':bool(strategy.get('evidence_burden_proof_actions')),
      'responsibility_review':bool(route_ids and all(pipeline.get(k) for k in ('intake','fact_network','liability','strategy','final_output'))),
      'clause_links_case':source_attested('verified_clink_article_case_links'),
      'judicial_interpretation_links':source_attested('verified_clink_interpretation_links'),
      'article_level_relation':source_attested('verified_clink_article_graph'),
      'judgment_structure':source_attested('judgment_original_structure'),
      'reverse_decisive_node':source_attested('judgment_reverse_reasoning'),
      'original_facts_and_evidence':source_attested('judgment_original_fact_sources'),
      'historical_version':source_attested('verified_norm_history'),
      'asof_date_applicability':source_attested('verified_applicable_norm_dates'),
      'new_old_comparison':source_attested('verified_amendment_comparison'),
      'personal_criminal':bool([r for r in ledger if r.get('domain')=='PERSONAL_CRIMINAL']),
      'unit_civil':bool([r for r in ledger if r.get('domain')=='UNIT_CIVIL']),
      'organizational_role':bool([r for r in ledger if r.get('domain')=='ORGANIZATIONAL']),
      'case_matching':source_attested('verified_comparable_cases'),
      'behavioral_similarity':source_attested('verified_comparable_case_behavior'),
      'legal_version_similarity':source_attested('verified_comparable_case_norm_versions'),
      'key_issue_similarity':source_attested('verified_comparable_case_issues'),
      'official_case_reference':source_attested('verified_case_library_references'),
      'multiple_opinions':source_attested('independent_legal_opinions'),
      'common_reasoning':source_attested('opinion_shared_propositions'),
      'procedural_identity':bool(reconstruction.get('applicant_role') and reconstruction.get('applicant_role')!='待识别'),
      'conditions_preserved':source_attested('opinion_conditions'),
      'staff_authority':bool(result.get('early_role_duty_preconditions',{}).get('actors')),
      'actual_unit_behavior':bool(master.get('actions')),
      'agency_or_reliance':bool(strategy.get('norm_to_claimant_actions')),
      'parallel_responsibility':bool(all([r for r in ledger if r.get('domain')==d] for d in DOMAINS)),
      'protected_effect':bool(goal),
      'candidate_route_comparison':bool(strategy.get('preferred_routes')),
      'evidentiary_advantage':bool(strategy.get('reverse_liability_to_proof_tasks')),
      'rebuttal':bool(strategy.get('opposition_and_rebuttal')),
      'procedural_action':bool(strategy.get('human_initiated_action_demands')),
      'no_concept_substitution':bool(master.get('no_formal_procedure_controls_actor_or_original_right_existence')),
      'complete_network':bool(master.get('exact_event_three_domain_link_verified')),
      'targeted_actions':bool(strategy.get('person_duty_to_specific_responsibility_requests')),
    }
    # No user-supplied boolean can bypass absent original evidence. A case
    # marker is only a discovery signal: its underlying source still needs
    # separate corroboration before substantive findings.
    carry={'protected_goal':goal,'source_root_ids':sorted(original_roots),
           'action_ids':action_ids,'rights_ids':right_ids,'evidence_refs':source_refs,
           'liability_path_ids':route_ids,'completed_stage_ids':[],'completed_subitem_ids':[]}
    out=[];blocking=None
    for stage in stages:
        inherited=deepcopy(carry)
        rows=[]
        if blocking is None:
            for item_id in stage['required_subitems']:
                key=item_id.split(':',1)[1]
                passed=bool(proofs.get(key))
                rows.append({'id':item_id,'status':'PASS' if passed else 'PENDING_ORIGINAL_PROOF',
                    'original_sources_required_if_missing':[] if passed else [key],
                    'scope':'DERIVATION_REVIEW_NOT_ADJUDICATED'})
            ok=all(x['status']=='PASS' for x in rows)
            status='COMPLETE' if ok else 'INCOMPLETE_BLOCKS_SUCCESSORS'
            if ok:
                carry=deepcopy(inherited)
                carry['completed_stage_ids'].append(stage['stage_id'])
                carry['completed_subitem_ids'] += [x['id'] for x in rows]
            else:blocking=stage['stage_id']
        else:status='NOT_ENTERED_PREDECESSOR_INCOMPLETE'
        out.append({'stage_id':stage['stage_id'],'source_index':stage['index'],
          'source_heading':stage['source_heading'],'source_page':stage['source_page'],
          'title':stage['title'],'prerequisites':list(stage['depends_on']),
          'status':status,'children':rows,'inherited_snapshot':inherited,
          'cumulative_snapshot':deepcopy(carry),'blocked_by':blocking if status!='COMPLETE' else None})
    return {'rule_id':order['contract_id'],'source_pdf_sha256':order['original_pdf_sha256'],
       'immutable_goal':goal,'stages':out,'completed_stage_count':len(carry['completed_stage_ids']),
       'total_stages':len(stages),'first_incomplete_stage':blocking,
       'fully_eligible_for_final_strategic_conclusion':blocking is None,
       'context_original_spans':contexts,
       'premature_legal_result_prohibited':True,
       'one_existing_controller_only':True}


def _validate_pdf_ordered_derivation(out):
    r=out.get('pdf_structural_derivation')
    if not r:return # compatibility for the historical synthetic provider, not live release.
    stages=r['stages'];master=out['origin_master_action_ledger']
    contract=json.loads(LAW.read_text(encoding='utf-8'))['pdf_structural_order']
    if (r.get('rule_id')!=contract['contract_id'] or
        r.get('source_pdf_sha256')!=contract['original_pdf_sha256']):
        raise AssertionError('PDF original source contract/hash replaced')
    for i,stage in enumerate(r['stages']):
        expected=contract['stages'][i]
        for field in ('stage_id','title','source_page'):
            if stage.get(field)!=expected[field]:
                raise AssertionError('PDF stage hierarchy/original order was rewritten: '+field)
        if stage['prerequisites']!=expected['depends_on'] or stage['source_heading']!=expected['source_heading']:
            raise AssertionError('PDF predecessor order or repeated source numbering lost')
        if (stage['status']!='NOT_ENTERED_PREDECESSOR_INCOMPLETE' and
                [x['id'] for x in stage['children']]!=expected['required_subitems']):
            raise AssertionError('PDF mandatory subitem omitted or reordered')
    if len(stages)!=13 or [s['source_index'] for s in stages]!=list(range(1,14)):
        raise AssertionError('PDF ordered stages missing or swapped')
    carry=None;blocked=None
    for i,stage in enumerate(stages):
        if i==0:
            inherit=stage['inherited_snapshot'];carry=deepcopy(inherit)
            expected={str(a['action_id']) for a in master['actions']}
            if set(carry['action_ids'])!=expected:
                raise AssertionError('PDF stage one disconnected from original human actions')
            if (set(carry['liability_path_ids'])!={str(p['path_id']) for p in out['responsibility_ledger']} or
                set(carry['rights_ids'])!={str(z['right_id']) for z in out['rights_origin_first']['rights']}):
                raise AssertionError('PDF initial snapshot dropped original rights or original liability routes')
            if out.get('protected_goal') is not None and carry['protected_goal']!=out.get('protected_goal'):
                raise AssertionError('PDF stage one revised protected claimant goal')
        if stage['inherited_snapshot']!=carry:
            raise AssertionError('PDF stage lost inherited predecessor facts, rights or liability')
        if blocked is not None:
            if stage['status']!='NOT_ENTERED_PREDECESSOR_INCOMPLETE' or stage['children']:
                raise AssertionError('PDF successor illegally executed while predecessor incomplete')
            if stage['cumulative_snapshot']!=carry:
                raise AssertionError('PDF blocked successor changed cumulative state')
            continue
        children=stage['children']
        if not children:
            raise AssertionError('PDF entered stage has no subitem verification')
        allpass=all(c['status']=='PASS' for c in children)
        if allpass and stage['status']!='COMPLETE':
            raise AssertionError('PDF completed subitems not committed')
        if not allpass and stage['status']!='INCOMPLETE_BLOCKS_SUCCESSORS':
            raise AssertionError('PDF missing subitems did not block successor')
        if allpass:
            carry=deepcopy(carry)
            carry['completed_stage_ids'].append(stage['stage_id'])
            carry['completed_subitem_ids'] += [c['id'] for c in children]
        else:blocked=stage['stage_id']
        if stage['cumulative_snapshot']!=carry:
            raise AssertionError('PDF cumulative predecessor inheritance was edited')
    if r['first_incomplete_stage']!=blocked or r['fully_eligible_for_final_strategic_conclusion']!=(blocked is None):
        raise AssertionError('PDF false complete/failure status')
    if r['completed_stage_count']!=len(carry['completed_stage_ids']):
        raise AssertionError('PDF completion count inaccurate')
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        raise AssertionError('PDF 13-stage JSON Schema validator unavailable')
    schema=json.loads((ROOT/'schemas/preissue_choice.schema.json').read_text(encoding='utf-8'))
    Draft202012Validator({'$schema':schema['$schema'],**schema['$defs']['pdf_structural_derivation'],'$defs':schema['$defs']}).validate(r)


def validate(out):
    # No stage may override the PERSON/RIGHT source of truth. This gate runs
    # after old providers and final strategies, not merely on a status flag.
    master=out.get('origin_master_action_ledger') or {}
    final=out.get('strategy_six_questions') or {}
    if not master or master!=final.get('origin_master_action_ledger') or master!=out.get('preissue_choice_conduction',{}).get('origin_master_action_ledger'):
        raise AssertionError('source-of-truth human-rights master ledger missing in final strategy')
    if master.get('initiation_as_attack')!=final.get('procedural_initiation_as_litigation_attack'):
        raise AssertionError('launching the procedure was removed as a concrete attack action')
    origin=out.get('all_participant_actor_root') or {}
    action_ids={x['action_id'] for x in origin.get('actions') or []}
    _fact_context.verify(origin,origin.get('real_world_fact_context_network'))
    context=origin['real_world_fact_context_network']
    if master.get('real_world_fact_context_network')!=context or out.get('real_world_fact_context_network')!=context or final.get('real_world_fact_context_network')!=context:
        raise AssertionError('0-root real-world relation graph lost at legal/procedural terminal')
    for action in master.get('actions') or []:
        source=next((x for x in origin['actions'] if x['action_id']==action['action_id']),None)
        if not source or action.get('real_world_context')!=source.get('real_world_context') or action.get('fact_context_relation_edge_ids')!=context['by_action_edge_ids'].get(action['action_id'],[]):
            raise AssertionError('contract/transaction relation severed from original fact action')
    for path in out.get('responsibility_ledger') or []:
        aid=str(path.get('event_id') or '')
        attrs={'origin_fact_context_edges':context['by_action_edge_ids'].get(aid,[]), 'origin_fact_context_action_id':aid}
        if any(path.get(k)!=v for k,v in attrs.items()) or any(any((path.get('trace') or {}).get(stage,{}).get(k)!=v for k,v in attrs.items()) for stage in ('intake','fact_network','liability','strategy','final_output')):
            raise AssertionError('origin fact context disappeared inside five-stage responsibility conduction')
    if set(master.get('final_action_ids') or [])!=action_ids or {x['action_id'] for x in master['actions']}!=action_ids:
        raise AssertionError('master rights-choice-procedure chain does not conserve all real human acts')
    ev_ids={r['evidence_route_id'] for r in (out.get('procedure_evidence_conduction') or {}).get('routes') or []}
    norm_ids={r['binding_id'] for r in (out.get('automatic_norm_chains') or {}).get('bindings') or []}
    legal_rights={r['right_id'] for r in (out.get('rights_origin_first') or {}).get('rights') or []}
    path_by_id={r['path_id']:r for r in out.get('responsibility_ledger') or [] if r.get('path_id')}
    project_inv={d:sorted({r['path_id'] for r in out.get('responsibility_ledger') or []
                           if r.get('domain')==d and r.get('path_id')}) for d in DOMAINS}
    if any(not project_inv[d] for d in DOMAINS):
        raise AssertionError('unknown liability domain: project inventory dropped mandatory civil/criminal/organization route')
    if master.get('project_inventory_paths_by_domain')!=project_inv or \
       master.get('shared_liability_path_ids')!=sorted({p for ids in project_inv.values() for p in ids}):
        raise AssertionError('project inventory silently changed independently of true liability paths')
    objective=out.get('objective_knowledge_and_intent_conduction') or {}
    if objective.get('admission_or_self_incrimination_not_prerequisite') is not True or objective != final.get('objective_knowledge_and_intent_conduction'):
        raise AssertionError('objective mens rea positive inference removed or confession gate reintroduced')
    terminal_rule=objective.get('adjudication_only_reference') or {}
    if terminal_rule.get('use_phase')!='COMPETENT_ADJUDICATION_ONLY_NOT_INVESTIGATION_SCREEN':
        raise AssertionError('criminal trial standard reinserted into investigation entry')
    inquiries=objective.get('records') or []
    if len(inquiries)!=len(action_ids) or {x['action_id'] for x in inquiries}!=action_ids:
        raise AssertionError('objective intent inquiry dropped an original actor action')
    for inquiry in inquiries:
        if (inquiry.get('mens_rea_admission_required') is not False or
            not inquiry.get('claimant_positive_proposition') or
            inquiry.get('criminal_finding')!='NOT_ADJUDICATED'):
            raise AssertionError('intent inquiry prematurely suppressed claimant proof or declared guilt')
        aid=inquiry['action_id']
        original=next(x for x in master['actions'] if x['action_id']==aid)
        if inquiry.get('zero_root_investigation_seed')!=original.get('investigation_seed'):
            raise AssertionError('zero-root investigation source changed or vanished')
        paths=original['responsibility_exact_path_ids_by_domain']
        if inquiry['exact_liability_path_ids_by_domain'] != paths:
            raise AssertionError('actor-action liability and intent projection changed three domain exact responsibility routes')
        hypotheses=inquiry.get('hypotheses_by_domain') or {}
        if set(hypotheses)!=set(DOMAINS):
            raise AssertionError('hypothesis-first investigation silently dropped a liability domain')
        for d in DOMAINS:
            domain_hypotheses=hypotheses[d]
            if (len(domain_hypotheses)!=len(paths[d]) or
                {h.get('existing_path_id') for h in domain_hypotheses}!=set(paths[d])):
                raise AssertionError('hypothesis-first investigation silently dropped an exact path')
            for hypothesis in domain_hypotheses:
                pid=hypothesis['existing_path_id']
                if (hypothesis.get('hypothesis_id')!='HYP:'+pid or
                    hypothesis.get('source_action_id')!=aid or
                    hypothesis.get('domain')!=d or
                    hypothesis.get('investigative_working_assumption')!='IF_SUSPECTED_CONDUCT_TRUE_THEN_TRACE_EVIDENCE' or
                    hypothesis.get('positive_case_first') is not True or
                    hypothesis.get('must_try_to_falsify') is not True or
                    hypothesis.get('decision_proof_threshold_not_invoked_in_investigation') is not True or
                    hypothesis.get('zero_root_source_record_id')!=aid or
                    not isinstance(hypothesis.get('source_anchored_signal_tags'),list) or
                    not hypothesis.get('affirmative_evidence_tests') or
                    {t.get('action_id') for t in hypothesis['affirmative_evidence_tests']}!={aid} or
                    not hypothesis.get('discriminating_originals_to_obtain') or
                    not hypothesis.get('legal_elements_to_investigate')):
                    raise AssertionError('hypothesis was replaced by bare disclaimer, attribution or predetermined verdict')
                if hypothesis.get('five_stage_existing_path_id')!={stage:pid for stage in ('intake','fact_network','liability','strategy','final_output')}:
                    raise AssertionError('hypothesis did not inherit five stages of same action and path')
                route=path_by_id[pid]
                if (route.get('objective_knowledge_inquiry_id')!=inquiry['inquiry_id'] or
                    route.get('investigative_hypothesis_id')!=hypothesis['hypothesis_id'] or any(
                    route['trace'][st].get('objective_knowledge_inquiry_id')!=inquiry['inquiry_id'] or
                    route['trace'][st].get('investigative_hypothesis_id')!=hypothesis['hypothesis_id']
                    for st in ('intake','fact_network','liability','strategy','final_output'))):
                    raise AssertionError('investigative hypothesis/path vanished before final delivery')
    provider=out.get('responsibility_pipeline') or {}
    all_paths=set(path_by_id)
    if provider:
        for stage in _law()['human_right_master_contract']['responsibility_stages']:
            if set(provider.get(stage,{}))!=all_paths:
                raise AssertionError('responsibility path silently disappeared from '+stage)
    for route in path_by_id.values():
        state=route.get('state')
        if state not in ('RESOLVED','CLOSED_LEGAL'):
            continue
        basis=route.get('terminal_basis') or {}
        if not isinstance(basis,dict):basis={}
        required=(('verified_result','source_ref','result_verified') if state=='RESOLVED'
                  else ('legal_reason','authority_source','authority_version',
                        'reason_evidence_refs','authority_verified'))
        if not all(basis.get(k) for k in required):
            raise AssertionError('liability path terminated without verified outcome or legal exclusion')
    gate=master.get('maintenance_scope') or {}
    actual=out.get('preissue_choice_conduction',{}).get('multinational_fact_gate') or {}
    if gate!=actual or 'multinational_fact_trigger' not in gate:
        raise AssertionError('multinational trigger lost before source/master and final strategy')
    bridge=out.get('origin_to_liability_event_integrity') or {}
    if set(bridge.get('canonical_action_ids') or [])!=action_ids or set(bridge.get('transmitted_event_ids') or [])!=action_ids:
        raise AssertionError('real responsibility source event ledger not derived from person-right origins')
    if provider and action_ids and not master.get('exact_event_three_domain_link_verified'):
        raise AssertionError('actual provider held liability paths but lost exact event-to-three-domain neural conduction')
    for row in master['actions']:
        if (row['derived_procedure_node_id']!=row['action_id'] or
            set(row['source_right_or_power_ids'])-legal_rights or
            set(row['evidence_proof_route_ids'])-ev_ids or
            set(row['duty_legal_norm_binding_ids'])-norm_ids):
            raise AssertionError('person right source disconnected from procedure evidence or lawful norm')
        exact_expected=_exact_action_paths(out.get('responsibility_ledger',[]),row['action_id'])
        if row['responsibility_exact_path_ids_by_domain']!=exact_expected or \
           row['responsibility_open_paths_by_domain']!=exact_expected or \
           row['all_stages']['liability']!=exact_expected:
            raise AssertionError('actor-action liability substituted by project-level domain inventory')
        if provider and any(not exact_expected[d] for d in DOMAINS):
            raise AssertionError('real provider dropped an actor-specific responsibility path')
        if not row['final_claimant_action'] or not row['final_instrument'] or not row['final_target']:
            raise AssertionError('human agency and law right failed to reach concrete claimant action')
    if out.get('case_continuity_conduction') is not None:
        _load_existing_continuity_provider().reverse_verify(out)
    # Contextual influence is a real delivery requirement, not just a graph label.
    # Existing v1.11.10 occupational provider is also a receiving/sending
    # neural nerve; verify its actual source-event mapping before using any
    # independently computed secondary action/duty/sanction contract.
    if out.get('role_sanction_feedback') is not None:
        _load_legacy_role_sanction_feedback()._verify_legacy_role_provider(
            out['preissue_choice_conduction'],out)
    # Independently regenerate actor-specific duties and two-way liability
    # connections from ORIGINAL records, not from either delivered snapshot.
    expected_traction=_responsibility_traction_network(out,out['preissue_choice_conduction'],master,origin)
    if out.get('responsibility_neural_traction')!=expected_traction or \
       final.get('responsibility_neural_traction')!=expected_traction:
        raise AssertionError('person duty action liability network failed independent back-propagation audit')
    if final.get('reverse_liability_to_proof_tasks')!=expected_traction['responsibility_to_evidence_and_duty_feedback'] or \
       final.get('person_duty_to_specific_responsibility_requests')!=expected_traction['norm_to_specific_liability_outlets']:
        raise AssertionError('specific actor/duty/responsibility sanction outlet lost in final claimant strategy')
    by_feedback={x['path_id']:x for x in expected_traction['responsibility_to_evidence_and_duty_feedback']}
    for route in out['responsibility_ledger']:
        src=by_feedback.get(route['path_id'])
        if src is None:continue  # legacy mock project-only path, not a real action
        if (route.get('original_actor_duty_outlet_ids')!=src['linked_norm_outlet_ids'] or
            route.get('action_scoped_proof_route_ids')!=src['evidence_route_ids'] or
            route.get('neighbor_actions_for_intent_review_only')!=src['neighbor_action_ids_to_check_not_to_impute']):
            raise AssertionError('exact role responsibility did not return to original liability route and evidence')
        for stage in ('liability','strategy','final_output'):
            if (route.get('trace') or {}).get(stage,{}).get('actor_duty_outlet_ids')!=src['linked_norm_outlet_ids']:
                raise AssertionError('actor-norm consequence links disappeared from responsibility five-stage path')
    outlets=defaultdict(list)
    for o in expected_traction['norm_to_specific_liability_outlets']:
        outlets[o['norm_binding_id']].append(o['outlet_id'])
    for row in final.get('norm_to_claimant_actions') or []:
        if row.get('exact_person_duty_liability_outlet_ids')!=sorted(outlets[row['binding_id']]):
            raise AssertionError('actor-law binding no longer points to its own exact liability/sanction outlets')
    for row in (out.get('procedure_evidence_conduction') or {}).get('routes') or []:
        if row.get('exact_person_duty_liability_outlet_ids')!=expected_traction['outlet_ids_by_original_action'].get(str(row.get('action_id') or ''),[]):
            raise AssertionError('original proof route failed to transmit exact person/duty liability feedback')
    net=master.get('connected_human_choice_network') or {}
    edges=net.get('edges') or []
    delivered=final.get('connected_human_choice_attack_plans')
    if delivered!=edges or set(net.get('interaction_edge_ids') or [])!={e['edge_id'] for e in edges}:
        raise AssertionError('same-person/source-root conduct links did not reach claimant attack')
    action_by_id={x['action_id']:x for x in master['actions']}
    known_rights={r['right_id'] for r in (out.get('rights_origin_first') or {}).get('rights') or []}
    wanted_by_action=defaultdict(set)
    for e in edges:
        a,b=e['from_action_id'],e['to_action_id']
        if a not in action_ids or b not in action_ids or a==b:
            raise AssertionError('connected original act vanished before responsible strategy')
        if not e.get('claimant_action') or not e.get('instrument') or not e.get('target'):
            raise AssertionError('connected behavior has no actionable procedural offensive request')
        if not set(e['evidence_proof_route_ids'])<=ev_ids or not set(e['legal_norm_binding_ids'])<=norm_ids:
            raise AssertionError('source proof or legal element disconnected in actor link')
        expected_edge={d:sorted(set(action_by_id[a]['responsibility_exact_path_ids_by_domain'][d]
                                       +action_by_id[b]['responsibility_exact_path_ids_by_domain'][d])) for d in DOMAINS}
        if e['open_responsibility_paths_by_domain']!=expected_edge or \
           e['exact_responsibility_paths_by_domain']!=expected_edge:
            raise AssertionError('related human actions received unrelated project responsibility paths')
        if {key:set(ids) for key,ids in e['origin_right_or_power_ids_by_action'].items()} != {
             a:set(action_by_id[a]['source_right_or_power_ids']),
             b:set(action_by_id[b]['source_right_or_power_ids'])}:
            raise AssertionError('connected acts changed who held rights or power')
        if any(not set(ids)<=known_rights for ids in e['origin_right_or_power_ids_by_action'].values()):
            raise AssertionError('connected action references right never opened in origin')
        wanted_by_action[a].add(e['edge_id']);wanted_by_action[b].add(e['edge_id'])
    for aid,row in action_by_id.items():
        if set(row.get('connected_human_choice_edge_ids') or [])!=wanted_by_action[aid] or \
           set(row['all_stages'].get('connected_behavior_review') or [])!=wanted_by_action[aid]:
            raise AssertionError('human continuous choice neighbor was dropped before last stage')
    if {k:set(v) for k,v in net.get('by_action_edge_ids',{}).items()} != {
         aid:set(row.get('connected_human_choice_edge_ids') or []) for aid,row in action_by_id.items()}:
        raise AssertionError('mutual person/root network is not source-of-truth indexed')
    # Consumer modules must carry the SAME adjacency, not status flags only.
    edges_by_a=net.get('by_action_edge_ids') or {}
    from_edge=defaultdict(set)
    for e in edges:
        from_edge[e['from_action_id']].add(e['to_action_id'])
        from_edge[e['to_action_id']].add(e['from_action_id'])
    ev_orig={x['evidence_route_id']:x for x in (out.get('procedure_evidence_conduction') or {}).get('routes') or []}
    ev_final={x['evidence_route_id']:x for x in final.get('evidence_burden_proof_actions') or []}
    for evrow in ev_orig.values():
        aid=str(evrow.get('action_id') or '')
        for snap in (evrow,ev_final.get(evrow['evidence_route_id']) or {}):
            if (set(snap.get('connected_original_human_edge_ids') or [])!=set(edges_by_a.get(aid,[])) or
                set(snap.get('connected_other_human_action_ids') or [])!=from_edge.get(aid,set())):
                raise AssertionError('person relation lost in evidence or cross-procedure proof module')
    norm_orig={x['binding_id']:x for x in (out.get('automatic_norm_chains') or {}).get('bindings') or []}
    norm_final={x['binding_id']:x for x in final.get('norm_to_claimant_actions') or []}
    for normrow in norm_orig.values():
        aid=str(normrow.get('event_id') or '')
        for snap in (normrow,norm_final.get(normrow['binding_id']) or {}):
            if (set(snap.get('connected_original_human_edge_ids') or [])!=set(edges_by_a.get(aid,[])) or
                set(snap.get('connected_other_human_action_ids') or [])!=from_edge.get(aid,set())):
                raise AssertionError('person relation lost before law, duty and supervision linkage')
    target_reviews=final.get('connected_contextual_proof_and_law_review')
    if not isinstance(target_reviews,list) or {x['edge_id'] for x in target_reviews}!={x['edge_id'] for x in edges}:
        raise AssertionError('person source relationship failed to generate evidence/law offensive review')
    for review in target_reviews:
        e=next(x for x in edges if x['edge_id']==review['edge_id'])
        if (set(review['target_evidence_route_ids'])!=set(e['evidence_proof_route_ids']) or
            set(review['target_norm_binding_ids'])!=set(e['legal_norm_binding_ids']) or
            review['three_domain_routes']!=e['open_responsibility_paths_by_domain'] or
            not review.get('request') or not review.get('instrument')):
            raise AssertionError('same-root choice influence lost before proof, law or three liability tracks')
    caplinks=net.get('within_action_capacity_links') or []
    cap_ids={x['capacity_relation_id'] for x in caplinks}
    if final.get('within_original_action_capacity_attacks')!=caplinks:
        raise AssertionError('the original instruction/agency/judicial capacity edge lost before attack')
    original_capacity={(x['action_id'],x['capacity'],x['actor_id']) for x in
         origin.get('interaction_edges',[]) if x.get('edge_type')=='DOCUMENTED_CAPACITY_RELATION' and x.get('capacity')!='unknown_operator'}
    transmitted_capacity={(x['action_id'],x['capacity'],x['actor_id']) for x in caplinks}
    if original_capacity!=transmitted_capacity or len(caplinks)!=len(cap_ids):
        raise AssertionError('original command/agency/person-capacity relation lost behind procedural shell')
    expected_by_capacity=defaultdict(set)
    for link in caplinks:
        aid=link['action_id']
        if aid not in action_by_id or link['actor_id'] not in action_by_id[aid]['actor_ids']:
            raise AssertionError('human role edge does not belong to that original act')
        if not link['claimant_action'] or not link['instrument'] or not link['target']:
            raise AssertionError('human internal instruction or agency lacked claimant request')
        if not set(link['evidence_proof_route_ids'])<=ev_ids or not set(link['legal_norm_binding_ids'])<=norm_ids:
            raise AssertionError('human capacity not carried to source-proof and statutory route')
        if any(set(link['open_responsibility_paths_by_domain'][d])!=
               set(action_by_id[aid]['responsibility_open_paths_by_domain'][d]) for d in DOMAINS):
            raise AssertionError('role responsibility route silently deleted')
        expected_by_capacity[aid].add(link['capacity_relation_id'])
    for aid,action in action_by_id.items():
        if (set(action.get('within_action_capacity_relation_ids') or [])!=expected_by_capacity[aid] or
            set(action['all_stages'].get('specific_human_capacity_review') or [])!=expected_by_capacity[aid]):
            raise AssertionError('intra-act role authority lost between person and procedure stages')
    for x in ev_orig.values():
        aid=str(x.get('action_id') or '')
        for row in (x,ev_final.get(x['evidence_route_id']) or {}):
            if set(row.get('within_action_capacity_relation_ids') or [])!=expected_by_capacity[aid]:
                raise AssertionError('agent instruction/decision-maker relation missing from evidence module')
    for x in norm_orig.values():
        aid=str(x.get('event_id') or '')
        for row in (x,norm_final.get(x['binding_id']) or {}):
            if set(row.get('within_action_capacity_relation_ids') or [])!=expected_by_capacity[aid]:
                raise AssertionError('agent/judge capacity missing from lawful duty module')
    # Independently reconstruct all *mandatory* graph links from ORIGINAL persons
    # and sources. Deleting a link from both final copies must still fail.
    underlying=origin.get('actions') or []
    by_id={a['action_id']:a for a in underlying}
    expected_links=set()
    for track in origin.get('actor_timelines') or []:
        for a,b in zip(track['ordered_action_ids'],track['ordered_action_ids'][1:]):
            expected_links.add((a,b,'SAME_IDENTIFIED_PERSON_CONTINUOUS_CHOICE'))
    grouped=defaultdict(list)
    for a in underlying:
        if a.get('source_root'):grouped[a['source_root']].append(a)
    for group in grouped.values():
        group=sorted(group,key=lambda x:(_fact_context.time_key(x['occurred_at']),x['case_id'],x['action_id']))
        for a,b in zip(group,group[1:]):
            expected_links.add((a['action_id'],b['action_id'],'SHARED_ORIGINAL_SOURCE_ROOT_NO_DOUBLE_COUNT'))
    for a in underlying:
        for prior in a.get('prior_action_refs') or []:
            candidates=[x for x in underlying if str(prior) in (x['action_id'],x['record_id'],x['case_id']+':'+x['record_id'])]
            if len(candidates)==1 and candidates[0]['action_id']!=a['action_id']:
                expected_links.add((candidates[0]['action_id'],a['action_id'],'EXPLICIT_PRIOR_INSTRUCTION_OR_REPLY'))
    delivered_pairs={(e['from_action_id'],e['to_action_id'],e['edge_kind']) for e in edges}
    if not expected_links <= delivered_pairs:
        raise AssertionError('conserved human action graph silently dropped a required same-person/source/reply edge')
    init_ids={x['action_id'] for x in master['initiation_as_attack']}
    if not init_ids <= action_ids or any(not x.get('claimant_action') or not x.get('target')
             for x in master['initiation_as_attack']):
        raise AssertionError('procedural initiation suppressed as claimant offense/defense')
    audit=out['preissue_choice_conduction']
    check=audit.get('actor_to_procedure_conduction') or {}
    if not check.get('passed') or check.get('missing_action_triples') or not set(map(tuple,check.get('expected_action_triples') or []))<=set(map(tuple,check.get('observed_action_triples') or [])):
        raise AssertionError('actor to procedure original event conservation missing')
    if not set(map(tuple,check.get('expected_person_capacity_links') or []))<=set(map(tuple,check.get('observed_person_capacity_links') or [])):
        raise AssertionError('individual human decision maker or document author disappeared in final neural route')
    if check!=out.get('person_to_procedure_neural_integrity') or check!=out.get('strategy_six_questions',{}).get('person_to_procedure_neural_integrity'):
        raise AssertionError('person-to-procedure independent gate absent from final claimant strategy')
    strat=out['strategy_six_questions']['preissue_litigation_attack']
    want={f['finding_id'] for f in audit['findings']}
    got={x['finding_id'] for x in strat['claimant_first_attacks']}
    if want!=got or len(want)!=len(strat['claimant_first_attacks']):
        raise AssertionError('inception/knowledge/choice finding disappeared before claimant attack')
    if strat['chronological_start_to_judgment']!=audit['nodes']:
        raise AssertionError('prior notice and litigation choice nodes were lost')
    if strat['actor_intent_priority']!=audit['professional_intent_first']:
        raise AssertionError('professional mens rea candidates were silently dropped')
    if not all(item.get('claimant_action') and item.get('instrument') and item.get('target') for item in strat['claimant_first_attacks']):
        raise AssertionError('criminal and procedural attack stopped at keywords')
    expected={r['path_id'] for r in out['responsibility_ledger']}
    for x in strat['claimant_first_attacks']:
        if set(x['liability_domain_refs'])!=set(DOMAINS):raise AssertionError('domain lost before strategy')
        if any(set(x['liability_domain_refs'][d])-expected for d in DOMAINS):raise AssertionError('unknown liability link')
    # The complete actor network is a HARD terminal gate, not a textual skill promise.
    first=audit.get('all_participant_actor_root') or {}
    if not first or first!=out.get('all_participant_actor_root') or first!=out['strategy_six_questions'].get('all_participant_actor_root'):
        raise AssertionError('all-participant actor origin disappeared before final claimant strategy')
    action_first=audit.get('human_initiated_action_demands') or []
    final_human=out['strategy_six_questions'].get('human_initiated_action_demands') or []
    if action_first!=final_human or len(action_first)!=len(first.get('actions') or []):
        raise AssertionError('human action was lost behind a procedural label')
    if any(not a.get('primary_actor_id') or not a.get('procedure_is_derived_from_act') for a in first['actions']):
        raise AssertionError('unattributed procedural event without explicit operator gap')
    participants={p['actor_id'] for p in first['participants']}
    early_ids={p['actor_id'] for p in (out.get('early_role_duty_preconditions') or {}).get('actors',[])}
    if not participants <= early_ids:
        raise AssertionError('plaintiff/defendant/agent/witness/official role duty not armed before procedure')
    if {a['action_id'] for a in first['actions']}!={a['action_id'] for a in final_human}:
        raise AssertionError('lost actor action after program stage transition')
    if any(not (x.get('claimant_action') and x.get('target') and x.get('instrument') and x.get('legal_effect')) for x in final_human):
        raise AssertionError('actor initiated procedure did not reach an actionable request')
    # Rights/legitimate public power are FIRST-CAUSE nodes, not court-procedure
    # annotations. Exact action links survive to final petitions, and mutate-test.
    rights=audit.get('rights_origin_first') or {}
    final_rights=out.get('rights_origin_first') or {}
    if not rights or final_rights!=rights or out['strategy_six_questions'].get('rights_origin_first')!=rights:
        raise AssertionError('pre-existing right origin lost behind court procedure label')
    action_links=rights.get('action_right_links') or []
    if (out['strategy_six_questions'].get('rights_generated_claimant_actions')!=action_links or
        len(action_links)!=len(first['actions']) or
        {x['action_id'] for x in action_links}!={x['action_id'] for x in first['actions']}):
        raise AssertionError('person rights failed to generate every subsequent action request')
    final_right_actions=out['strategy_six_questions'].get('rights_generated_claimant_requests')
    if (final_right_actions!=rights.get('right_to_strategy_actions') or
        len(final_right_actions)!=len(rights.get('rights') or [])):
        raise AssertionError('right including pre-filing unexercised right failed to reach final claimant request')
    right_ids=set(rights.get('right_ids') or [])
    if {r['right_id'] for r in final_right_actions}!=right_ids or any(
       not (r.get('claimant_request') and r.get('target') and r.get('instrument') and r.get('activation_predicate'))
       for r in final_right_actions):
        raise AssertionError('right origin had no actionable claimant preservation and assertion demand')
    if len(right_ids)!=len(rights.get('rights') or []) or any(not r.get('claimant_positive_request') or
       r.get('right_is_established') is not False or not r.get('activation_predicate') for r in rights.get('rights',[])):
        raise AssertionError('right origin legality, activation predicate or source missing')
    right_by_id={r['right_id']:r for r in rights['rights']}
    for link in action_links:
        if any(rid not in right_ids for rid in link['origin_right_or_power_ids']):
            raise AssertionError('action linked to rights that were silently deleted')
        if not link['unknown_actor_gap'] and not link['origin_right_or_power_ids']:
            raise AssertionError('identified human action discarded its right/authority origin')
        if not link.get('claimant_action') or not link.get('instrument') or not link.get('target'):
            raise AssertionError('right generated no actionable claimant request')
    rights_to_acts={r['right_id']:set(r['origin_action_refs']) for r in rights['rights']}
    for link in action_links:
        if any(link['action_id'] not in rights_to_acts[rid] for rid in link['origin_right_or_power_ids']):
            raise AssertionError('rights-to-human-action reverse neural link is broken')
    for node in audit.get('nodes') or []:
        declared={x for link in action_links if link['action_id']==node['node_id']
                  for x in link['origin_right_or_power_ids']}
        if set(node.get('upstream_right_or_power_ids') or [])!=declared:
            raise AssertionError('rights-to-procedure origin disconnected at node')
    for right in rights['rights']:
        if right['official_office_is_not_private_entitlement'] and right['right_or_power_kind']!='OFFICIAL_POWER_NOT_PRIVATE_ENTITLEMENT':
            raise AssertionError('official authority incorrectly treated as private party entitlement')
    # The final receiver cannot silently drop a person, pre-activated job duty,
    # law element binding, source evidence, related-case candidate or claimant action.
    early=out.get('early_role_duty_preconditions') or {}
    if early!=audit.get('duty_preconditions_first') or early!=out['strategy_six_questions'].get('duty_preconditions_first'):
        raise AssertionError('early role duty precondition lost or delayed')
    discovered=audit.get('dynamic_actor_case_discovery') or {}
    if discovered!=out.get('dynamic_actor_case_discovery') or discovered!=out['strategy_six_questions'].get('dynamic_actor_case_discovery'):
        raise AssertionError('automatic related-case discovery lost before strategy')
    exact=audit.get('automatic_norm_chains') or {}
    if exact!=out.get('automatic_norm_chains'):raise AssertionError('norm chain source disappeared')
    binds=exact.get('bindings') or []
    final=out['strategy_six_questions'].get('norm_to_claimant_actions') or []
    if {b['binding_id'] for b in binds}!={b['binding_id'] for b in final} or len(binds)!=len(final):
        raise AssertionError('abnormal actor conduct not transmitted to law and final claimant attack')
    oid={x for a in early.get('actors',[]) for x in (d['operator_id'] for d in a['duties'])}
    if set(early.get('operator_ids') or [])!=oid or set(exact.get('duty_precondition_operator_ids') or [])!=oid:
        raise AssertionError('duty precondition operator disconnected from norm chains')
    for b in final:
        orig=next((x for x in binds if x['binding_id']==b['binding_id']),None)
        if not orig or not b.get('claimant_action') or not b.get('target') or not b.get('instrument'):
            raise AssertionError('lawful duty and criminal/discipline/oversight action missing')
        if not set(b['role_precondition_operator_ids'])<=oid:
            raise AssertionError('actor duty was not prearmed')
        if b['liability_path_ids_by_domain']!=_exact_action_paths(out['responsibility_ledger'],b['event_id']):
            raise AssertionError('role norm substituted unrelated project liability for this actor action')
        if provider and any(not b['liability_path_ids_by_domain'][d] for d in DOMAINS):
            raise AssertionError('actor-specific legal norm missing mandatory open responsibility route')
        if any(not x.get('official_source') or not x.get('version_required') for x in b['law_routes']):
            raise AssertionError('law source/version transmission missing')
        if orig['law_routes']!=b['law_routes'] or orig['evidence_refs']!=b['evidence_refs']:
            raise AssertionError('event-specific law/evidence source was modified in transit')
        matching_node=next((n for n in audit.get('nodes',[]) if n['node_id']==orig['event_id']),None)
        if matching_node is None or b.get('upstream_right_or_power_ids')!=matching_node.get('upstream_right_or_power_ids'):
            raise AssertionError('rights origin severed before law norm binding')
    # Only after the primary actor-specific normative exit has been checked:
    # re-audit the existing v1.11.10 sanction provider's reverse evidence paths.
    if out.get('role_sanction_feedback') is not None:
        _load_legacy_role_sanction_feedback().verify(
            master,out['preissue_choice_conduction'],out,out['role_sanction_feedback'])
    # Per-procedure evidence burden and proof-standard are mandatory, not just
    # free-text suggestions. No human action may lose its evidence-law route.
    ev=out.get('procedure_evidence_conduction') or {}
    final_ev=(out.get('strategy_six_questions') or {}).get('evidence_burden_proof_actions') or []
    if not ev or ev.get('routes')!=out.get('procedure_evidence_route_ledger'):
        raise AssertionError('procedure-specific evidence source is missing')
    if len(final_ev)!=len(ev['routes']) or {x['evidence_route_id'] for x in final_ev}!={x['evidence_route_id'] for x in ev['routes']}:
        raise AssertionError('evidence burden proof route missing in final strategy')
    ev_provider=_load_evidence()
    ev_provider.validate(ev,first)
    for orig,bound in zip(ev['routes'],final_ev):
        if bound.get('evidence_route_id')!=orig['evidence_route_id']:
            raise AssertionError('evidence action chronology changed before delivery')
        for field in ('procedure','burden','standard','standard_key','legal_source','verbatim_law_anchors','admissibility','source_refs','source_root','fact_to_prove','intended_use','burden_failure_favorable_effect_to_plead','upstream_right_or_power_ids'):
            if bound.get(field)!=orig.get(field):
                raise AssertionError('evidence burden proof standard or source altered in transmission')
        if bound.get('liability_path_ids_by_domain')!=_exact_action_paths(out['responsibility_ledger'],orig['action_id']):
            raise AssertionError('evidence action attributed another actor or project-wide responsibility routes')
        if not bound.get('claimant_request') or not bound.get('target') or not bound.get('instrument'):
            raise AssertionError('evidence proof standard lacked concrete claimant request')
    # CROSS-PROCEDURE + DUAL THRESHOLD hard invariant: no original act is lost;
    # every known receiving route keeps actor, original, target-law, standards and requests.
    xflow=(ev.get('cross_procedure_evidence_flow') or {})
    if out.get('cross_procedure_evidence_flow')!=xflow or out['strategy_six_questions'].get('all_procedural_evidence_ports')!=xflow.get('ports'):
        raise AssertionError('cross-procedure source actor evidence port missing from final strategy')
    delivered=out['strategy_six_questions'].get('cross_procedure_transfer_actions')
    if delivered!=xflow.get('transfers'):
        raise AssertionError('cross-procedure evidence transfer lost or target standard altered')
    dual=ev.get('dual_threshold_ledger')
    if out.get('dual_threshold_ledger')!=dual or out['strategy_six_questions'].get('initiation_vs_public_disposition_gates')!=dual:
        raise AssertionError('procedural initiation was conflated with public state disposition threshold')
    if (out.get('cross_procedure_terminal_gate') or {}).get('passed') is not True:
        raise AssertionError('cross-procedure dual gate final conservation missing')
    if not (out.get('procedure_evidence_terminal_gate') or {}).get('passed'):
        raise AssertionError('procedure-specific burden standard terminal gate missing')
    if not out.get('rights_origin_terminal_gate',{}).get('passed') or out['rights_origin_terminal_gate'].get('established_entitlements_claimed')!=0:
        raise AssertionError('origin right-to-request terminal gate missing or overstated')
    if not out.get('role_norm_terminal_gate',{}).get('passed'):
        raise AssertionError('role precondition transmission failed')
    old=out.get('neural_conduction') or {}
    if not old.get('passed'):raise AssertionError('legacy rights/liability neural transmission failed')
    if not out.get('preissue_integrity',{}).get('passed'):raise AssertionError('preissue chain not validated')
    _validate_pdf_ordered_derivation(out)
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        pass
    else:
        schema=json.loads((ROOT/'schemas/preissue_choice.schema.json').read_text(encoding='utf-8'))
        Draft202012Validator(schema).validate(audit)


def run_unified_case(case:dict,existing_controller=None,*,allow_source_only_navigation=False):
    if not isinstance(case,dict):raise TypeError('case must be a dict')
    law=_law()
    # HARD GATE: role/duty must fire before events, framed issues or adjudication.
    all_people=_participant_root(case)
    preflight=_duty_preconditions(case,law,all_people)
    discovered,search=_discover_connected_cases(case,preflight)
    # The unfiltered corpus is for discovery only. Once a case is linked, its
    # original acts appear in case_family.cases; unrelated indexed lawsuits
    # remain source candidates, not participants in this litigation project.
    active_view=deepcopy(discovered)
    for catalog_key in ('case_corpus','litigation_index','court_case_index'):
        active_view.pop(catalog_key,None)
    all_people=_participant_root(active_view)
    preflight=_duty_preconditions(active_view,law,all_people)
    rights=_rights_origin(active_view,all_people,preflight,law)
    members=_cases(discovered)
    evidence_provider=_load_evidence()
    # Actor-first evidence classification happens BEFORE issue or judgment framing.
    evidence=evidence_provider.audit(discovered,all_people,members)
    evidence_provider.validate(evidence,all_people)
    if allow_source_only_navigation and not all_people['actions']:
        # The authoritative source root is genuinely empty. Do not invoke the
        # old generic responsibility provider, which otherwise produces
        # placeholder event rows and violates exact person-action conduction.
        # Its existing role, rights, evidence and docket navigation still run.
        return {'source_only_navigation':{'status':'READABLE_SOURCE_WITHOUT_IDENTIFIED_ORIGINAL_ACT','decision_owner':'USER','actual_actor_action_liability_not_found_or_inferred':True},
           'all_participant_actor_root':all_people,'origin_master_action_ledger':{'actions':[],'shared_liability_path_ids':[],'empty_root_not_a_legal_finding':True},
           'responsibility_ledger':[],'rights_origin_first':rights,'procedure_evidence_conduction':evidence,'dynamic_actor_case_discovery':search}
    audit=_sequence(discovered,members,law,rights,all_people)
    origin_by_action={row['action_id']:row for row in rights['action_right_links']}
    # Independent conduction check: the actor register and procedural chronology
    # are different algorithms. Neither may silently discard a connected action.
    active_ids={str(x['case_id']) for x in members}
    active_ids.update(str(x['case_id']) for x in all_people['actions']
                      if x['source_field'] not in ('litigation_index','case_corpus','court_case_index'))
    expected={(str(a['case_id']),str(a['record_id']),str(a['source_field']))
              for a in all_people['actions'] if str(a['case_id']) in active_ids}
    actual={(str(n['case_id']),str(n['record_id']),str(n['source_field'])) for n in audit['nodes']}
    missing=expected-actual
    if missing:
        raise AssertionError('connected person act missing from original procedure neural chain: '+str(sorted(missing)[:6]))
    expected_people={(str(a['case_id']),str(a['record_id']),str(a['source_field']),cap,person)
        for a in all_people['actions'] if str(a['case_id']) in active_ids
        for cap,person in a['capacities'].items() if cap!='unknown_operator'}
    observed_people={(str(n['case_id']),str(n['record_id']),str(n['source_field']),cap,person)
        for n in audit['nodes'] for cap,person in n.get('canonical_capacity_actor_ids',{}).items()}
    if expected_people-observed_people:
        raise AssertionError('specific human role/decision maker lost under a procedural outer label: '+str(sorted(expected_people-observed_people)[:4]))
    audit['actor_to_procedure_conduction']={
        'expected_person_capacity_links':[list(x) for x in sorted(expected_people)],
        'observed_person_capacity_links':[list(x) for x in sorted(observed_people)],
        'expected_action_triples':[list(x) for x in sorted(expected)],
        'observed_action_triples':[list(x) for x in sorted(actual)],
        'missing_action_triples':[], 'passed':True}
    # The right holder generates an evidence/procedure route, not vice versa.
    for evrow in evidence['routes']:
        aid=str(evrow.get('action_id') or '')
        if not aid:
            continue
        evrow['upstream_right_or_power_ids']=list(origin_by_action.get(aid,{}).get('origin_right_or_power_ids',[]))
    audit['rights_origin_first']=deepcopy(rights)
    audit['procedure_evidence_conduction']=evidence
    audit['all_participant_actor_root']=all_people
    audit['human_initiated_action_demands']=_participant_action_demands(all_people)
    audit['duty_preconditions_first']=preflight
    audit['dynamic_actor_case_discovery']=search
    audit['automatic_norm_chains']=_forward_norm_chains(discovered,audit,preflight,law)
    working=_integrate_input(discovered,audit)
    multinational=_multinational_fact_gate(active_view)
    if multinational['multinational_fact_trigger']:
        # Only propagate actually recorded nationality candidates; the existing
        # foreign adapter performs the independent original-source/forum check.
        working['nationalities']=multinational['case_recorded_nationalities']
    audit['multinational_fact_gate']=deepcopy(multinational)
    working['rights_origin_first']=deepcopy(rights)
    working['early_role_duty_preconditions']=preflight
    core=existing_controller or _load_core()
    base=core.run_unified_case(working)
    base['preissue_choice_conduction']=audit
    base['origin_to_liability_event_integrity']=deepcopy(working['origin_to_liability_event_integrity'])
    base['person_to_procedure_neural_integrity']=deepcopy(audit['actor_to_procedure_conduction'])
    base['all_participant_actor_root']=all_people
    base['rights_origin_first']=deepcopy(rights)
    base['early_role_duty_preconditions']=preflight
    base['dynamic_actor_case_discovery']=search
    base['automatic_norm_chains']=audit['automatic_norm_chains']
    base['procedure_evidence_conduction']=evidence
    base['procedure_evidence_route_ledger']=deepcopy(evidence['routes'])
    base['cross_procedure_evidence_flow']=deepcopy(evidence['cross_procedure_evidence_flow'])
    base['dual_threshold_ledger']=deepcopy(evidence['dual_threshold_ledger'])
    strategy=_strategy(base,audit,law)
    base.setdefault('strategy_six_questions',{})['preissue_litigation_attack']=strategy
    base['strategy_six_questions']['person_to_procedure_neural_integrity']=deepcopy(audit['actor_to_procedure_conduction'])
    base['strategy_six_questions']['all_participant_actor_root']=deepcopy(all_people)
    base['strategy_six_questions']['rights_origin_first']=deepcopy(rights)
    base['strategy_six_questions']['rights_generated_claimant_actions']=deepcopy(rights['action_right_links'])
    base['strategy_six_questions']['rights_generated_claimant_requests']=deepcopy(rights['right_to_strategy_actions'])
    base['strategy_six_questions']['human_initiated_action_demands']=deepcopy(audit['human_initiated_action_demands'])
    base['strategy_six_questions']['duty_preconditions_first']=preflight
    base['strategy_six_questions']['dynamic_actor_case_discovery']=search
    links_by_domain={d:sorted({r['path_id'] for r in base.get('responsibility_ledger',[]) if r.get('domain')==d and r.get('path_id')}) for d in DOMAINS}
    base['strategy_six_questions']['evidence_burden_proof_actions']=[
       {**deepcopy(row),'liability_path_ids_by_domain':_exact_action_paths(base.get('responsibility_ledger',[]),row.get('action_id')),
        'path_attribution':'EVENT_EXACT_REVIEW_CANDIDATE' if any(_exact_action_paths(base.get('responsibility_ledger',[]),row.get('action_id')).values()) else 'NO_EVENT_EXACT_PROVIDER_LINK_PENDING',
        'actual_filing_status':'NOT_FILED','court_standard_decision':'NOT_ADJUDICATED'}
        for row in evidence['routes']]
    base['strategy_six_questions']['cross_procedure_transfer_actions']=deepcopy(evidence['cross_procedure_evidence_flow']['transfers'])
    base['strategy_six_questions']['all_procedural_evidence_ports']=deepcopy(evidence['cross_procedure_evidence_flow']['ports'])
    base['strategy_six_questions']['initiation_vs_public_disposition_gates']=deepcopy(evidence['dual_threshold_ledger'])
    base['strategy_six_questions']['per_case_proof_standards']=deepcopy(evidence['procedure_by_case'])
    base['strategy_six_questions']['source_reuse_and_no_double_count']=deepcopy(evidence['source_reuse_audit'])
    base['cross_procedure_terminal_gate']={'passed':True,'source_actions':len(evidence['cross_procedure_evidence_flow']['ports']),
        'transfer_routes':len(evidence['cross_procedure_evidence_flow']['transfers']),
        'paired_thresholds':len(evidence['dual_threshold_ledger']),'actual_external_transfer':'NOT_EXECUTED',
        'scope':'ACTOR_SOURCE_TRANSFER_ROUTING_NOT_ADMISSION_OR_MERITS'}
    base['procedure_evidence_terminal_gate']={'passed':True,'action_routes':len(evidence['routes']),
       'final_action_routes':len(base['strategy_six_questions']['evidence_burden_proof_actions']),
       'parallel_domains_preserved':all(bool(links_by_domain[d]) for d in DOMAINS),
       'legal_version_original_verification_not_claimed':True,'scope':'ROUTING_AND_CONSERVATION_NOT_EVIDENCE_FINDINGS'}
    route_ids={r.get('path_id') for r in base.get('responsibility_ledger',[]) if r.get('path_id')}
    by_domain={d:sorted({r['path_id'] for r in base.get('responsibility_ledger',[]) if r.get('domain')==d and r.get('path_id')}) for d in DOMAINS}
    base['strategy_six_questions']['norm_to_claimant_actions']=[
        {**deepcopy(b),'claimant_action':b['claimant_positive_theory'],
         'liability_path_ids_by_domain':_exact_action_paths(base.get('responsibility_ledger',[]),b['event_id']),
         'path_attribution':'EVENT_EXACT_REVIEW_CANDIDATE' if any(_exact_action_paths(base.get('responsibility_ledger',[]),b['event_id']).values()) else 'NO_EVENT_EXACT_PROVIDER_LINK_PENDING',
         'source_type':'ORIGINAL_LEGAL_NORM_AND_EVIDENCE_CANDIDATES_NOT_ADJUDICATION'}
        for b in audit['automatic_norm_chains']['bindings']]
    base['rights_origin_terminal_gate']={'passed':True,
       'recognized_right_or_power_candidates':len(rights['rights']),
       'rights_generated_final_requests':len(rights['right_to_strategy_actions']),
       'human_actions_linked_or_explicit_actor_unknown':len(rights['action_right_links']),
       'established_entitlements_claimed':0,
       'scope':'ORIGIN_AND_CONSERVATION_NO_DECISION_ON_VALIDITY_OR_MERITS'}
    base['role_norm_terminal_gate']={'passed':True,'all_litigation_participants':len(all_people['participants']),'human_actions':len(all_people['actions']),'activated_operators':len(preflight['operator_ids']),
         'dynamic_candidates':len(search['candidates']),'binding_count':len(audit['automatic_norm_chains']['bindings']),
         'final_requests':len(base['strategy_six_questions']['norm_to_claimant_actions']),
         'all_three_domains':all(by_domain[d] for d in DOMAINS),
         'scope_of_pass':'TRANSMISSION_ONLY_NOT_FINDINGS'}
    base['preissue_integrity']={'passed':True,'findings':len(audit['findings']),
        'delivered':len(strategy['claimant_first_attacks']),
        'actor_intent_routes':len(audit['professional_intent_first']),
        'original_first_instances_are_separate':True,'prior_notice_before_filing_is_mandatory':True,
        'old_controller_calls':1,'controller_identity':'choice_chain_core.py',
        'lawful_civil_criminal_organizational_paths_preserved':True}
    # The ONE master ledger is built from the SAME actor/right facts, rather than
    # by scanning legal-procedure documents again. Each initiated procedure is
    # itself an offensive/defensive CHOICE with an actionable request.
    master=_master_origin_ledger(base,audit,all_people,rights,evidence,preflight,law)
    source_context=deepcopy(all_people['real_world_fact_context_network'])
    master['real_world_fact_context_network']=deepcopy(source_context)
    for record in master['actions']:
        original=next(a for a in all_people['actions'] if a['action_id']==record['action_id'])
        record['real_world_context']=deepcopy(original['real_world_context'])
        record['coordination_indicator']=deepcopy(original.get('coordination_indicator'))
        record['fact_context_relation_edge_ids']=list(source_context['by_action_edge_ids'].get(record['action_id'],[]))
    base['real_world_fact_context_network']=deepcopy(source_context)
    base['strategy_six_questions']['real_world_fact_context_network']=deepcopy(source_context)
    base['preissue_choice_conduction']['real_world_fact_context_network']=deepcopy(source_context)
    for path in base.get('responsibility_ledger') or []:
        aid=str(path.get('event_id') or '')
        attrs={'origin_fact_context_edges':list(source_context['by_action_edge_ids'].get(aid,[])),
               'origin_fact_context_action_id':aid}
        path.update(deepcopy(attrs))
        for stage in ('intake','fact_network','liability','strategy','final_output'):
            path.setdefault('trace',{}).setdefault(stage,{}).update(deepcopy(attrs))
    # One master relation graph annotates already-run EVIDENCE and NORM routes.
    # No second controller, source record, evidence root or liability path is minted.
    edge_by_action=master['connected_human_choice_network']['by_action_edge_ids']
    capacity_by_action=master['connected_human_choice_network']['within_action_capacity_by_action']
    connected_actions=defaultdict(set)
    for edge in master['connected_human_choice_network']['edges']:
        a,b=edge['from_action_id'],edge['to_action_id']
        connected_actions[a].add(b);connected_actions[b].add(a)
    for evidence_route in evidence['routes']:
        action_id=str(evidence_route.get('action_id') or '')
        evidence_route['connected_original_human_edge_ids']=list(edge_by_action.get(action_id,[]))
        evidence_route['connected_other_human_action_ids']=sorted(connected_actions.get(action_id,set()))
        evidence_route['within_action_capacity_relation_ids']=list(capacity_by_action.get(action_id,[]))
    # Synchronize source, law provider output and claimant-side procedural requests.
    base['procedure_evidence_route_ledger']=deepcopy(evidence['routes'])
    by_evidence={row['evidence_route_id']:row for row in evidence['routes']}
    for row in base['strategy_six_questions']['evidence_burden_proof_actions']:
        exact=by_evidence[row['evidence_route_id']]
        for key in ('connected_original_human_edge_ids','connected_other_human_action_ids','within_action_capacity_relation_ids'):
            row[key]=deepcopy(exact[key])
    for binding in audit['automatic_norm_chains']['bindings']:
        action_id=binding['event_id']
        binding['connected_original_human_edge_ids']=list(edge_by_action.get(action_id,[]))
        binding['connected_other_human_action_ids']=sorted(connected_actions.get(action_id,set()))
        binding['within_action_capacity_relation_ids']=list(capacity_by_action.get(action_id,[]))
    by_binding={row['binding_id']:row for row in audit['automatic_norm_chains']['bindings']}
    for row in base['strategy_six_questions']['norm_to_claimant_actions']:
        source=by_binding[row['binding_id']]
        row['connected_original_human_edge_ids']=list(source['connected_original_human_edge_ids'])
        row['connected_other_human_action_ids']=list(source['connected_other_human_action_ids'])
        row['within_action_capacity_relation_ids']=list(source['within_action_capacity_relation_ids'])
    # The cross-action relationship changes actual evidence/intent review tasks,
    # not the source documents' authenticity or the receiving court's standards.
    base['strategy_six_questions']['connected_contextual_proof_and_law_review']=[{
        'edge_id':e['edge_id'],'source_action_ids':[e['from_action_id'],e['to_action_id']],
        'original_behavior_context':deepcopy(e['original_human_context']),
        'target_evidence_route_ids':list(e['evidence_proof_route_ids']),
        'target_norm_binding_ids':list(e['legal_norm_binding_ids']),
        'source_root':e['source_root_in_common'],
        'same_source_is_not_independent_evidence':True,
        'specific_law_check_required':e['specific_law_retrieval_needed'],
        'intent_knowledge_causation_not_proved':True,
        'request':e['claimant_action'],'target':e['target'],'instrument':e['instrument'],
        'three_domain_routes':deepcopy(e['open_responsibility_paths_by_domain'])}
        for e in master['connected_human_choice_network']['edges']]
    if existing_controller is None and all_people['actions'] and not (
        master['exact_event_three_domain_link_verified'] and master['provider_stage_integrity_verified']):
        raise AssertionError('real total engine failed to link every person action to all five stages and three domains')
    # Recompute duty -> action -> exact responsibility -> consequence candidates,
    # then reverse each exact liability route back to its person, proof and law.
    traction=_responsibility_traction_network(base,audit,master,all_people)
    # Liability/penalty is also a receiver: enrich the ORIGINAL responsibility
    # routes and their liability/strategy/final stages, not just the user-facing
    # strategy. Only specific legal consequence outlets reach their own route.
    feedback_by_path={f['path_id']:f for f in traction['responsibility_to_evidence_and_duty_feedback']}
    for liability in base.get('responsibility_ledger') or []:
        item=feedback_by_path.get(liability.get('path_id'))
        if item is None:continue
        liability['original_actor_duty_outlet_ids']=list(item['linked_norm_outlet_ids'])
        liability['action_scoped_proof_route_ids']=list(item['evidence_route_ids'])
        liability['neighbor_actions_for_intent_review_only']=list(item['neighbor_action_ids_to_check_not_to_impute'])
        for stage in ('liability','strategy','final_output'):
            liability.setdefault('trace',{}).setdefault(stage,{})['actor_duty_outlet_ids']=list(item['linked_norm_outlet_ids'])
    base['responsibility_neural_traction']=deepcopy(traction)
    base['strategy_six_questions']['responsibility_neural_traction']=deepcopy(traction)
    by_binding_outlets=defaultdict(list)
    for item in traction['norm_to_specific_liability_outlets']:
        by_binding_outlets[item['norm_binding_id']].append(item['outlet_id'])
    for row in base['strategy_six_questions']['norm_to_claimant_actions']:
        row['exact_person_duty_liability_outlet_ids']=sorted(by_binding_outlets[row['binding_id']])
    for row in base['automatic_norm_chains']['bindings']:
        row['exact_person_duty_liability_outlet_ids']=sorted(by_binding_outlets[row['binding_id']])
    byact_routes=traction['outlet_ids_by_original_action']
    for row in evidence['routes']:
        row['exact_person_duty_liability_outlet_ids']=list(byact_routes.get(str(row.get('action_id') or ''),[]))
    for row in base['strategy_six_questions']['evidence_burden_proof_actions']:
        row['exact_person_duty_liability_outlet_ids']=list(byact_routes.get(str(row.get('action_id') or ''),[]))
    base['procedure_evidence_route_ledger']=deepcopy(evidence['routes'])
    base['strategy_six_questions']['reverse_liability_to_proof_tasks']=deepcopy(
        traction['responsibility_to_evidence_and_duty_feedback'])
    base['strategy_six_questions']['person_duty_to_specific_responsibility_requests']=deepcopy(
        traction['norm_to_specific_liability_outlets'])
    # Preserve the v1.11.10 tested role/sanction provider without minting any
    # new controllers, paths, actors or evidence. It is fed the SAME master.
    if existing_controller is None:
        base['role_sanction_feedback']=_load_legacy_role_sanction_feedback().attach(master,audit,base)
    audit['origin_master_action_ledger']=deepcopy(master)
    base['origin_master_action_ledger']=master
    base['strategy_six_questions']['origin_master_action_ledger']=deepcopy(master)
    base['strategy_six_questions']['procedural_initiation_as_litigation_attack']=deepcopy(master['initiation_as_attack'])
    base['strategy_six_questions']['connected_human_choice_attack_plans']=deepcopy(master['connected_human_choice_network']['edges'])
    base['strategy_six_questions']['within_original_action_capacity_attacks']=deepcopy(master['connected_human_choice_network']['within_action_capacity_links'])
    if existing_controller is None:
        _load_existing_continuity_provider().conduct(active_view,base)
    base['execution_order']=['identify_every_person_and_human_action_before_procedure',
       'role_duty_precondition_before_all_issues',
       'generate_preexisting_rights_and_conditional_procedural_opportunities_before_classifying_actions',
       'dynamic_actor_case_discovery_and_shared_source_verification','procedure_specific_evidence_burden_and_proof_standard_before_issues',
       'cross_procedure_human_behavior_evidence_reuse_and_two_thresholds', 'litigation_role_and_project_source',
       'pre_filing_notice_and_new_action_decisions','first_instance_institutional_and_original_record_legality',
       'professionals_intent_and_lawful_alternatives',
       'all_actor_procedure_choices_and_related_appeals','source_independence_and_clink_offense_candidates',
       'claimant_rights_and_attacks','same_fact_three_liability_tracks','terminal_conduction_check']
    base['fact_conditioned_right_relief']=_fact_conditioned_right_relief(case,base,law)
    base['strategy_six_questions']['fact_conditioned_right_relief']=deepcopy(base['fact_conditioned_right_relief']['matched_requests'])
    base['criminal_charge_sentencing_weight']=_criminal_charge_sentence_calibration(case,base,law)
    base['strategy_six_questions']['criminal_charge_sentencing_weight']=deepcopy(base['criminal_charge_sentencing_weight']['charge_candidates'])
    # Legal-tier handoff reaches the claimant's terminal strategy without
    # changing original facts, rights, civil or organizational liability.
    # Fabricated procedure: do not confer court authority on private forged papers.
    # Classify the author / genuine court event separately using existing acts.
    _acts=base['origin_master_action_ledger']['actions']
    _types={str(n['node_id']):str(n.get('type') or '') for n in
        base.get('preissue_choice_conduction',{}).get('nodes',[])}
    _fabricated=[];_real=[];_check=[]
    for _act in _acts:
        _body=str(_act.get('original_human_context') or '')
        _kind=_types.get(_act['action_id'],'')
        _aids=list(_act.get('actor_ids') or [])
        if (any(_x in _body for _x in ('伪造','自行编造','虚构','假冒','虚假','编造','假的'))
            and any(_x in _body for _x in ('法院','人民法院'))
            and any(_x in _body for _x in ('判决书','裁定书','调解书','调解协议','解封公告','开庭通知','受理回执','法院公文'))
            and _kind in ('CHANGE_FACT_ACCOUNT','SUBMIT_EXHIBIT','INSTITUTION_ACT')):
            _fabricated.append({'action_id':_act['action_id'],'author_actor_ids':_aids,
                'source_root':_act.get('source_root'),'judicial_authenticity':'DOCUMENT_FABRICATION_CLUE_NEEDS_ORIGINAL_VERIFICATION',
                'formal_court_procedure_not_established_by_forged_document':True})
        if _kind in ('FILE_CLAIM','JUDGMENT') and ('真实' in _body or '实际' in _body or '依法' in _body):
            _real.append({'action_id':_act['action_id'],'actor_ids':_aids,
                'separate_real_proceeding_requires_official_docket':True})
        if any(x in _body for x in ('法院核验','向法院核实','未立案','未受理','根本未','并未向法院')):
            _check.append(_act['action_id'])
    base['fabricated_judicial_procedure_integrity_review']={
        'source':'INCUMBENT_HUMAN_ACT_LEDGER_READ_ONLY','suspected_fake_document_actions':_fabricated,
        'reported_real_procedure_actions':_real,'authenticity_verification_action_ids':_check,
        'forgery_is_not_genuine_filing_or_judgment':True,
        'true_filing_does_not_retroactively_legitimize_fake_prior_paper':True,
        'false_litigation_offense_requires_real_filing_act_instead_of_private_fake_notice':True,
        'criminal_fraud_requires_independent_deception_disposition_intent_elements':True,
        'offense_competition_and_concurrence_require_independent_review':True,
        'no_external_court_verification_performed_by_engine':True,
        'original_responsibility_route_count_unchanged':len(base['responsibility_ledger'])}
    base['strategy_six_questions']['fabricated_judicial_procedure_integrity_review']=deepcopy(
        base['fabricated_judicial_procedure_integrity_review'])
    base['strategy_six_questions']['fake_judicial_document_sentencing_note']=(
        law.get('criminal_charge_sentence_calibration',{}).get('all_sentences_evidence_disclaimer') or
        '最终刑期以侦查、审判机关最终取得并依法审查认定的实际证据为准。')
    base['strategy_six_questions']['person_statute_practice_sentence_continuation']=deepcopy(
        base['criminal_charge_sentencing_weight']['person_charge_candidates'])
    base['strategy_six_questions']['same_person_concurrence_interval_review']=deepcopy(
        base['criminal_charge_sentencing_weight']['person_concurrence_reviews'])
    # Objective evidence must generate positive inquiry BEFORE rebuttal/closure;
    # receive it in the existing action/path/final strategy, never a second ledger.
    objective = _objective_knowledge_conduction(base)
    base['objective_knowledge_and_intent_conduction'] = objective
    base['strategy_six_questions']['objective_knowledge_and_intent_conduction'] = deepcopy(objective)
    # Integrate PDF dependency checkpoints into the EXISTING actor/right/action source core.
    base['pdf_structural_derivation']=_pdf_ordered_derivation(case,base,law)
    base['strategy_six_questions']['pdf_structural_derivation']=deepcopy(base['pdf_structural_derivation'])
    # The prior controller already validates its own earlier pipeline before this final projection.
    validate(base)
    return base


def main():
    parser=argparse.ArgumentParser(description='Single preissue-to-liability public litigation entry')
    parser.add_argument('--input',required=True);parser.add_argument('--output');parser.add_argument('--full',action='store_true')
    a=parser.parse_args()
    out=run_unified_case(json.loads(Path(a.input).read_text(encoding='utf-8')))
    if not a.full:out['original_case_engine']={'summary_only':True,'full_provider_invoked_once':True}
    data=json.dumps(out,ensure_ascii=False,indent=2,default=str)+'\n'
    if a.output:Path(a.output).write_text(data,encoding='utf-8')
    else:print(data)

if __name__=='__main__':main()
