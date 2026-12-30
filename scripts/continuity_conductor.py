"""Canonical action continuity conductor (v1.11.11).

Uses EXISTING per-event role_duty_engine.liability_links; does not mint project-level
liability routes. One authoritative root graph, generator -> consumers -> reverse audit.
The allegations and statutory reviews in this module are investigation candidates.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
import importlib.util
import json
import re

# Canonical per-event facts and routes remain owned by the old role/liability engines.

DOMAINS = ('PERSONAL_CRIMINAL', 'UNIT_CIVIL', 'ORGANIZATIONAL')
STAGES = ('intake', 'fact_network', 'liability', 'strategy', 'final_output')
SEPARATE = {'CHOOSE_SEPARATE_ACTION', 'NEW_CLAIM_FILED', 'FILE_CLAIM', 'DRAFT_NEW_CLAIM'}
ROLE_CHANNELS = {
    'JUDICIAL': '司法责任、涉嫌职务犯罪及内部督察（各按有权机关审查）',
    'COURT_SUPPORT': '审判辅助人员履职、纪检监察及必要时刑事审查',
    'PUBLIC': '公职人员违法违纪、纪检监察与刑事职务犯罪并行审查',
    'MILITARY': '现役身份核定后依军队纪检监察、保卫及权限审查',
    'LAWYER': '律师执业监管与符合要件时刑事责任',
    'PARTY': '当事人诉讼行为、民事制裁及符合要件时刑事责任',
}


def _canon(value):
    """Normalize only the existing event/role case namespace, never a name."""
    v = str(value or '')
    return v.replace('::PERSON::', '::', 1) if '::PERSON::' in v else v


def _actor_ids(action):
    return {_canon(x) for x in action.get('actor_ids', []) if x}


def _triplet(src, dst, domain):
    return sorted(set(src.get(domain, [])) | set(dst.get(domain, [])))


def _written_decision_bodies(case, actions):
    # A short supplied description is not the text of the cited decision.
    # Resolve a single reviewed occurrence through all original identifiers.
    corpus = case.get('_machine_context_corpus') or {}
    if not corpus.get('search_open'):
        return {}
    docs = {v['doc_id']: v for v in corpus['sources']}
    bound = {}
    for ref in (case.get('_documentary_source_plan') or {}).get('written_carriers', []):
        if ref['document_kind'] not in ('RULING', 'DECISION', 'JUDGMENT'):
            continue
        doc = docs.get(ref['doc_id'])
        if not doc or doc.get('case_id') != ref['case_id'] or doc['source_root'] != ref['source_root']:
            continue
        peers = [a for a in actions.values() if a.get('case_id') == ref['case_id']
                 and ref['doc_id'] in (a.get('evidence_refs') or [])]
        if len(peers) != 1 or peers[0].get('record_id') != ref['record_id'] or peers[0].get('source_root') != ref['source_root']:
            continue
        body = [f for f in doc['machine_fields'] if f['field'] == 'body']
        if len(body) != 1:
            continue
        text = ''.join(body[0]['exact_supplied_text'].split())
        head = text[:200].replace('（','(').replace('）',')')
        cid = ref['case_id'].replace('（','(').replace('）',')')
        if cid in head and '人民法院' in head and re.search(r'(?:裁定|判决|决定)书', head):
            bound[peers[0]['action_id']] = body[0]
    return bound


def _project_case_links(family, actions, events, bodies=None):
    """Real stage-parent links AND fact-origin sibling proceedings, with event IDs."""
    matrix = family.get('case_matrix') or []
    out = []
    loaded = {str(x['case_id']) for x in matrix}
    grouped=defaultdict(list)
    for aid,row in actions.items():grouped[str(row['case_id'])].append(row)
    for cid in grouped:
        grouped[cid].sort(key=lambda r:(str(r.get('occurred_at') or ''),r['action_id']))
    seen = set()
    def add(left,right,kind,source=None,dest=None):
        if not left or not right or left==right or (left,right) in seen:return
        seen.add((left,right))
        source=grouped.get(left,[]) if source is None else source;dest=grouped.get(right,[]) if dest is None else dest
        joined=source+dest
        routes={d:sorted({pid for r in joined for pid in events[r['action_id']]['exact_event_liability_links'][d]}) for d in DOMAINS}
        source_roots={str(a.get('source_root')) for a in source if a.get('source_root')}
        target_roots={str(a.get('source_root')) for a in dest if a.get('source_root')}
        stage_id='CASE_STAGE:'+json.dumps([left,right],ensure_ascii=False,separators=(',',':'))
        out.append({'stage_link_id':stage_id,'from_case_id':left,'to_case_id':right,'link_kind':kind,
          'source_action_ids':[r['action_id'] for r in source],
          'target_action_ids':[r['action_id'] for r in dest],
          'shared_source_roots':sorted(source_roots & target_roots),
          'exact_liability_path_ids_by_domain':routes,
          'original_case_loaded':left in loaded,'receiving_case_loaded':right in loaded,
          'documentary_stage_link_verified':False,
          'source_earliest_observed_date':next((str(x['occurred_at']) for x in source if x.get('occurred_at')),None),
          'target_earliest_observed_date':next((str(x['occurred_at']) for x in dest if x.get('occurred_at')),None),
          'requires':['前后审级案卷目录及受理/送达原件','立案和移卷时间',
                      '原审争议与上诉/再审请求','具体人员承办、授权与通知记录'],
          'no_personal_mandate_automatically_inherited':True,
          'claimed_rights_and_original_record_history_preserved':True})
    # Parent declaration is stronger than inferred review; one relationship, one link.
    for member in matrix:
        current=str(member['case_id'])
        prior=str(member.get('parent_case_id') or '')
        if any(r.get('link_kind')=='CIVIL_APPEAL_TARGET_REPORTED' and r.get('from_case_id')==prior
               and r.get('to_case_id')==current and r.get('source_anchor') for r in family.get('proceeding_links',[])):
            continue
        add(prior,current,'PARENT_OR_ORIGIN_LINK')
    for member in matrix:
        current=str(member['case_id'])
        review=str(member.get('review_case_id') or '')
        add(current,review,'DECLARED_REVIEW_LINK')
    # Expressly recorded procedural review scope (e.g. a prior decision
    # set aside and an instruction to decide again) enters the existing
    # stage handoff, without asserting a common contract or actor.
    for rel in family.get('proceeding_links',[]):
        if not isinstance(rel,dict) or not rel.get('source_anchor') or not rel.get('jurisdiction_scope'):continue
        left,right=rel.get('from_case_id'),rel.get('to_case_id')
        if not left or not right or left==right:continue
        # Exact source occurrence determines the receiving document's
        # original action. The prior proceeding's docket alone does NOT carry
        # all prior acts, personnel or responsibility paths into this scope.
        did=rel['source_anchor']['doc_id']
        target=[a for a in grouped.get(right,[]) if did in (a.get('evidence_refs') or []) or a.get('source_ref')==did]
        if len(target)!=1:target=[]
        candidates=[]
        key=rel.get('link_kind');anchor=''.join(rel['source_anchor']['exact'].split())
        for a in grouped.get(left,[]):
            field=(bodies or {}).get(a['action_id'])
            c=''.join((field['exact_supplied_text'] if field else str(a.get('original_human_context') or '')).split())
            # This is a material source candidate, not same underlying act.
            # Match the cited decision class only where the actual unique
            # prior document has the same docket AND disposition evidence.
            if left.replace('（','(').replace('）',')') not in c.replace('（','(').replace('）',')'):continue
            # A narrative in a prior document is not its disposition.
            # For full text use only the operative clause, not party arguments.
            if field:
                clauses = re.split(r'(?:裁定|决定|判决)如下[：:]', c)
                if len(clauses) != 2:
                    continue
                c = c[:100] + clauses[1][:350]
            if key in ('REVIEW_SET_ASIDE_PRIOR_COMPENSATION_DECISION','REQUEST_NONACCEPTANCE_REVIEW'):
                if '不予受理' in anchor and '不予受理' in c and '决定书' in c:candidates.append(a)
                elif '不予受理' not in anchor and '赔偿决定书' in c:candidates.append(a)
            elif key in ('COMMITTEE_SUPERVISION_TARGET_REPORTED','CIVIL_APPEAL_TARGET_REPORTED'):
                if not field and not (a.get('source_field')=='original_procedure_records' and str(a.get('record_id')).startswith('DOCUMENTARY-SOURCE:')):continue
                body=''.join((field['exact_supplied_text'] if field else str(a.get('original_human_context') or '')).split())
                normalized=body.replace('（','(').replace('）',')')
                own=left.replace('（','(').replace('）',')')
                doc_type='决定' if key=='COMMITTEE_SUPERVISION_TARGET_REPORTED' else ('判决' if '号民事判决' in anchor else '裁定')
                heading='赔偿委员会(?:国家赔偿|赔偿)?' if doc_type=='决定' else '民事'
                if (re.match(r'^(?:[0-9-]+)?[㐀-鿿]{2,45}人民法院'+heading+doc_type+'书'+re.escape(own)+r'(?!之[一二三四五六七八九十百千0-9])',normalized)
                        and len(re.findall(doc_type+'如下[：:]',normalized))==1):
                    candidates.append(a)
            elif key=='REMADE_DECISION_REPORTS_PRIOR_COMMITTEE_INSTRUCTION':
                if '决定书' in c and '指令' in c and '撤销' in c:candidates.append(a)
            elif key=='PRESERVATION_PROCEEDING_EXPLICITLY_REFERENCED':
                if ('裁定' in anchor and '民事裁定书' in c and (('解除' in anchor)==('解除' in c)) and re.search(r'保全|查封|冻结',c)):candidates.append(a)
            elif key=='UNDERLYING_CIVIL_PROCEEDING_EXPLICITLY_REFERENCED':
                if '撤诉' in anchor and '裁定书' in c and re.search(r'准许[^。；]{0,40}撤回|撤诉',c):candidates.append(a)
                elif '移送' in anchor and '裁定书' in c and re.search(r'本案移送.{2,48}?人民法院',c):candidates.append(a)
        prior=candidates if len(candidates)==1 else []
        add(left,right,rel.get('link_kind') or 'SOURCE_REPORTED_PROCEDURAL_REVIEW',prior,target)
        row=next((x for x in out if x['from_case_id']==left and x['to_case_id']==right),None)
        if row is not None:
            scope_row={**deepcopy(rel),'exact_receiving_source_actions':[a['action_id'] for a in target],
                'specific_prior_document_action_candidates':[a['action_id'] for a in prior],
                'prior_action_identity_not_assumed':True,'unresolved_prior_scope_or_receiving_action':not(prior and target),
                'not_a_merits_or_personal_mandate_handoff':True}
            if prior and prior[0]['action_id'] in (bodies or {}):
                field = bodies[prior[0]['action_id']]
                scope_row['prior_carrier_body_reference'] = {
                    'action_id':prior[0]['action_id'], 'field_id':field['field_id'],
                    'content_sha256':field['content_sha256'], 'material_comparison_only':True}
            row.setdefault('source_reported_scope_relations',[]).append(scope_row)
            row['no_personal_mandate_automatically_inherited']=True
            if row['link_kind'] not in ('PARENT_OR_ORIGIN_LINK','DECLARED_REVIEW_LINK'):
                # Other exact relations between this pair may add a different
                # explicitly bound source action. Preserve all exact IDs only.
                for name,acts in [('source_action_ids',prior),('target_action_ids',target)]:
                    row[name]=list(dict.fromkeys(row[name]+[a['action_id'] for a in acts]))
                row['exact_liability_path_ids_by_domain']={d:sorted({p for aid in row['source_action_ids']+row['target_action_ids'] for p in events[aid]['exact_event_liability_links'][d]}) for d in DOMAINS}
                row['scope_limited_to_exact_source_document_actions_not_whole_docket']=True
    # A separately originated lawsuit is still connected for origin/choice review,
    # NOT an invented appeal or an automatically illegal action.
    family_status=str(family.get('origin_status') or '')
    case_ids=sorted(set(grouped)&loaded,key=lambda cid:(next((str(r['occurred_at']) for r in grouped[cid] if r.get('occurred_at')),'~'),cid))
    if len(case_ids)>1 and family_status!='UNLINKED_REVIEW_PENDING':
        for i,left in enumerate(case_ids):
            for right in case_ids[i+1:]:
                source_roots={str(a.get('source_root')) for a in grouped[left] if a.get('source_root')}
                right_roots={str(a.get('source_root')) for a in grouped[right] if a.get('source_root')}
                if (source_roots & right_roots) or family.get('origin_evidence_refs'):
                    add(left,right,'SHARED_ORIGIN_SEPARATE_PROCEEDINGS_REVIEW')
    out.sort(key=lambda link:(link.get('source_earliest_observed_date') or '~',
                              link.get('target_earliest_observed_date') or '~',
                              link['from_case_id'],link['to_case_id']))
    return out


def _actor_identity_gate(first, second, family):
    # Proceedings, documents and shared source roots cannot create a person ID.
    # Even two actions from one docket may be by entirely different people.
    common = _actor_ids(first) & _actor_ids(second)
    if first['case_id'] == second['case_id']:
        return ('SAME_CASE_SHARED_CANONICAL_PERSON' if common else
                'DISTINCT_PEOPLE_SAME_CASE_CONTEXT_ONLY' if _actor_ids(first) and _actor_ids(second)
                else 'SAME_CASE_ACTOR_IDENTITY_NOT_ESTABLISHED')
    if not common:
        return 'IDENTITY_NOT_ESTABLISHED'
    verified = family.get('cross_case_identity_links') or []
    for link in verified:
        if not (link.get('identity_verified') is True and link.get('identity_evidence_refs')):
            continue
        canonical = _canon(link.get('canonical_actor_id'))
        if canonical in common:
            mapping = link.get('case_actor_ids') or {}
            if first['case_id'] in mapping and second['case_id'] in mapping:
                return 'VERIFIED_CROSS_CASE_PERSON'
    # Preserve same normalized ID as evidence lead; cross-case equality needs originals.
    return 'SAME_CANONICAL_ID_CROSS_CASE_IDENTITY_PROOF_REQUIRED'


def _signals(before, after, edge):
    """Three material questions, never three presumptions of a common purpose."""
    previous = str(before.get('choice_made') or '')
    subsequent = str(after.get('choice_made') or '')
    same_source = bool(edge.get('source_root_in_common'))
    same_actor = bool(_actor_ids(before) & _actor_ids(after))
    return {
        'conduct_consistency': {'question':'前后实际选择与行为目标是否一致',
            'objective_indicators': {'same_verified_person_candidate': same_actor,
                                     'same_original_carrier': same_source,
                                     'documented_pre_post_choices': [previous, subsequent]},
            'state':'OPEN_CONTEXTUAL_CORROBORATION'},
        'benefit_flow_consistency': {'question':'利益实际流向何方、行为人或单位是否实际受益',
            'state':'OPEN_ORIGINAL_PAYMENT_ASSET_AND_JUDGMENT_EFFECT_REVIEW',
            'required_originals':['合同履行/款项和财产流转','判决及执行效果','行为人利益关系资料']},
        'responsibility_avoidance_consistency': {'question':'各阶段是否共同转移/逃避有权审查及责任',
            'observed_choices':[previous,subsequent],
            'state':'OPEN_AVAILABLE_LAWFUL_ALTERNATIVE_AND_EXPLANATION_REVIEW',
            'required_originals':['前案送达与异议','后案起诉状与立案登记','法院释明和程序决定']},
    }


def _review_channels(first, second, roles, participants=None):
    people = _actor_ids(first) | _actor_ids(second)
    channels = {'CRIMINAL_PROCEDURE': '审查具体虚假诉讼、妨害诉讼、职务犯罪构成及立案材料',
                'CIVIL_UNIT': '核实单位名义、代理权限、表见代理、参与履行与侵权归责',
                'ORGANIZATION_SUPERVISION': '核实组织、领导监督及纪检监察职责与具体受理权限'}
    participants = participants or {}
    for actor in people:
        part = participants.get(actor) or {}
        litigation_roles = [str(r.get('role') or '') for r in part.get('case_roles') or []]
        if any(x in role for role in litigation_roles for x in ('原告','被告','当事人','反诉原告','反诉被告')):
            channels.setdefault('LITIGANT_CRIMINAL_RESPONSIBILITY',
                '按该原告/被告具体提交或组织实施行为审查虚假诉讼、妨害诉讼及相关刑事责任，保留单位民事及组织责任')
        role = roles.get(actor) or {}
        sec = str(role.get('sector') or '')
        if sec in ROLE_CHANNELS:
            channels.setdefault('ROLE:'+sec, ROLE_CHANNELS[sec])
        pos = str(role.get('position') or '')
        if '军' in pos or role.get('military_status_probe',{}).get('text'):
            channels.setdefault('ACTIVE_SERVICE_STATUS_CHECK', ROLE_CHANNELS['MILITARY'])
        if any(x in pos for x in ('法官','审判员','书记员','庭长','院长')):
            channels.setdefault('JUDICIAL_PERSONNEL_CHECK', ROLE_CHANNELS['JUDICIAL'])
    return channels


def _restore_procedure_actions(case:dict, actions:dict) -> None:
    """Restore source event_type by exact (case,record,location) key, not by narrative.

    The fact root remains in original master. An UNKNOWN choice cannot overwrite
    an explicitly recorded filing/counterclaim/consolidation/withdrawal action.
    """
    original={}
    groups=[('',case)]
    for member in (case.get('case_family') or {}).get('cases') or []:
        if isinstance(member,dict):groups.append((str(member.get('case_id') or ''),member))
    groups += [(str(m.get('case_id') or ''),m) for m in case.get('related_cases') or [] if isinstance(m,dict)]
    for cid,obj in groups:
        for field in ('pre_filing_choices','filing_choices','party_procedural_choices',
                      'participant_actions','original_procedure_records','events'):
            for row in obj.get(field) or []:
                if not isinstance(row,dict):continue
                rid=str(row.get('record_id') or row.get('id') or '')
                if not rid:continue
                raw=str(row.get('event_type') or row.get('kind') or row.get('action_type') or '').upper()
                key=(str(row.get('case_id') or cid),rid,field)
                if raw:original[key]=(raw,row)
    for aid,action in actions.items():
        try:
            c,r,field=json.loads(aid)
        except (ValueError,TypeError):continue
        match=original.get((str(c),str(r),str(field)))
        if not match:continue
        kind,raw=match
        action['documented_procedure_event_type']=kind
        action['documented_procedure_type_source']='EXACT_ORIGINAL_RECORD_ID_NOT_LEGAL_CONCLUSION'
        action['documented_procedure_source_refs']=list(dict.fromkeys(
            str(x) for x in ([raw.get('source_ref')]+list(raw.get('evidence_source_refs') or [])) if x))
        action['documented_event_type_does_not_prove_procedural_validity']=True


def _same_origin_procedure_lifecycle(case:dict,result:dict) -> None:
    """Append conditional procedure law effects to existing acts and five-stage routes.

    Separate suit vs counterclaim, mandatory merger, ordinary joinder, res
    judicata, partial withdrawal and appellate termination are DIFFERENT gates.
    No extra event/actor root and no invented criminal or firm misconduct.
    """
    net=result['case_continuity_conduction']
    master=result['origin_master_action_ledger']['actions']
    sources={x['action_id']:x for x in master}
    original=case.get('case_family') or {}
    cases=original.get('cases') or []
    def incomplete(reason, **details):
        # An absent structured act does NOT imply no underlying legal dispute.
        gap={'status':'SOURCE_TO_PROCEDURE_MAPPING_INCOMPLETE',
             'reason':reason,'case_ids':[str(x.get('case_id')) for x in cases if isinstance(x,dict)],
             'original_document_refs':sorted({str(v) for x in cases if isinstance(x,dict)
                 for v in x.get('dossier_document_ids') or []}),
             'next_action':'回查案件目录与原始诉讼行为，恢复立案、反诉、合并及审级事实后重新运行同源程序派生',
             'missing_is_not_evidence_of_no_procedure':True,**details}
        net.setdefault('unmapped_cross_case_procedure_sources',[]).append(gap)
        result['strategy_six_questions'].setdefault('unmapped_cross_case_procedure_sources',[]).append(deepcopy(gap))
        net['same_transaction_procedural_rights']=[]
        result['strategy_six_questions']['same_transaction_procedural_rights_first']=[]
        # Source completeness and cross-case proof are separate gates: two
        # unrelated complete judgments do not owe a synthetic consolidation.
        claimed_origin=bool(original.get('asserted_same_transaction') or
            original.get('origin_evidence_refs') or case.get('cross_case_origin_review_required'))
        if case.get('full_dossier_strict') and len(cases)>=2 and claimed_origin and reason!='CROSS_CASE_ORIGIN_RELATION_UNRESOLVED':
            raise AssertionError('FULL_DOSSIER_SOURCE_PROGRAM_COVERAGE_GAP:'+reason)
    if len(cases)<2:
        incomplete('LESS_THAN_TWO_STRUCTURED_PROCEEDINGS')
        return
    if not (original.get('asserted_same_transaction') or (result.get('case_family_network') or {}).get('origin_evidence_refs')):
        incomplete('CROSS_CASE_ORIGIN_RELATION_UNRESOLVED')
        return
    by_case={str(x.get('case_id')):x for x in cases if isinstance(x,dict) and x.get('case_id')}
    records=sorted((r for r in master if r.get('case_id') in by_case and r.get('documented_procedure_event_type')),
                   key=lambda r:(str(r.get('occurred_at') or '~'),r['action_id']))
    if not records:
        incomplete('SOURCE_DOCUMENTS_NOT_MAPPED_TO_PROCEDURAL_ACTIONS')
        return
    def find(kinds=(), words=(), case_filter=None):
        return next((r for r in records if (case_filter is None or r['case_id']==case_filter) and
           (r.get('documented_procedure_event_type') in kinds or
           (words and any(w in str(r.get('original_human_context') or '') for w in words)))),None)
    # A case marked as a true appeal inherits its parent, not another original claim.
    originals=[x for x in by_case.values() if not x.get('parent_case_id')]
    eligible={r['case_id'] for r in records}
    origs=[x for x in originals if str(x['case_id']) in eligible]
    if len(origs)<2:
        incomplete('ORIGINAL_CASE_STAGE_OR_ACTION_NOT_MAPPED',mapped_case_ids=sorted(eligible))
        return
    def start(m):
        rows=[r for r in records if r['case_id']==m['case_id'] and r['documented_procedure_event_type'] in ('FILE_CLAIM','COURT_ACCEPTANCE','PRIOR_CASE_OPENED')]
        return min((str(x.get('occurred_at') or '~') for x in rows),default='~')
    origs.sort(key=lambda m:(start(m),str(m['case_id'])))
    prior_case=origs[0]['case_id'];later_case=origs[1]['case_id']
    # An authentic earlier judgment proves that a prior docket existed, NOT
    # the identity or legal propriety of the litigant's initial filing.
    origin=(find(('FILE_CLAIM',),case_filter=prior_case)
            or find(('PRIOR_CASE_OPENED','JUDGMENT','FINAL_MERITS_JUDGMENT'),case_filter=prior_case))
    separate=(find(('FILE_CLAIM','SELECT_LITIGATION_PARTY','CHOOSE_SEPARATE_ACTION'),case_filter=later_case)
              or find(('JUDGMENT','FINAL_MERITS_JUDGMENT'),case_filter=later_case))
    # A motion about combining separate proceedings may be stored in EITHER
    # original court file; the folder placement does not establish its filing.
    merge=find(('FILE_CONSOLIDATION_REQUEST',),('合并审理申请','合并申请'))
    accept=find(('COURT_ACCEPTANCE','PRIOR_CASE_OPENED'),case_filter=later_case)
    counter=find(('FILE_COUNTERCLAIM',),case_filter=later_case)
    if counter is None:
        counter=next((r for r in records if r['case_id']==later_case and r['documented_procedure_event_type']=='JUDGMENT' and '反诉' in str(r.get('original_human_context') or '')),None)
    withdraw=find(('WITHDRAW_PARTY','WITHDRAW_CLAIM'),case_filter=later_case)
    # A contract mentioning '支付' is not a judicial payment disposition.
    # Preserve original actor/action provenance: attach judgment effects ONLY
    # to actual judgment events describing an affirmative payment result.
    payment=next((r for r in records if r['case_id']==later_case
       and r.get('documented_procedure_event_type') in ('JUDGMENT','FINAL_MERITS_JUDGMENT')
       and any(w in str(r.get('original_human_context') or '')
               for w in ('判令支付','判支付','判给付','支付','给付','折价补偿','付款','尾款'))),None)
    # Review appeal by declaration, NOT case-number suffix.
    reviews=[r for r in records if by_case[r['case_id']].get('parent_case_id')==later_case]
    appeal_termination=next((r for r in reviews if r['documented_procedure_event_type'] in
                         ('AUTO_WITHDRAWAL_DECISION','FINAL_DISPOSITION_OF_APPEAL')),None)
    # The hearing objection, court's notice and verification promise are independently
    # documented human acts. A later procedural disposal may be linked to them but
    # neither proves knowledge of collusion nor converts an objection into a verdict.
    agent_challenge=next((r for r in reviews if r['documented_procedure_event_type']=='PROCEDURAL_OBJECTION_FILED'
       and any(w in str(r.get('original_human_context') or '') for w in ('代理资格','代理身份','身份异议','代理不适格'))),None)
    # An old lawyer's service is a source-specific event, never an arbitrary
    # '送达' SMS to the opposing litigant. Verify named addressee and dispatch.
    counsel_names={str(a.get('name')) for a in (case.get('case_family') or {}).get('lawyer_appearances',[])
                   if isinstance(a,dict) and a.get('name')}
    for counsel in (case.get('case_family') or {}).get('former_counsel_names',[]):
        name=(counsel.get('name') or counsel.get('actor_name')) if isinstance(counsel,dict) else counsel
        if name: counsel_names.add(str(name))
    def is_old_counsel_service(r):
        if r.get('documented_procedure_event_type') not in ('PROCEDURAL_SERVICE','PROCEDURAL_MAIL_DISPATCH'):return False
        body=str(r.get('original_human_context') or '')
        named=re.search(r'收件人(?:姓名)?[：:\s]*([\u4e00-\u9fa5]{2,5})',body)
        # The format of the court's express-slip is a concrete provenance
        # identifier; scanning for generic service/witness/counsel is invalid.
        return bool(('法院专递' in body or '快递面单' in body or '邮政特快' in body)
                    and named and (named.group(1) in counsel_names or '代理人' in body[:900]))
    former_services=[r for r in reviews if is_old_counsel_service(r)]
    former_service=former_services[0] if former_services else None
    verification_promise=next((r for r in reviews if
        (r['documented_procedure_event_type'] in ('HEARING_RECORD','PROCEDURAL_DECISION','COURT_HEARING_TRANSCRIPT')
         or '庭审笔录' in str(r.get('original_human_context') or '')[:100])
       and (re.search(r'庭后.{0,8}核实|核实.{0,12}未到庭|核实.{0,12}缺席',
               re.sub(r'\s+','',str(r.get('original_human_context') or ''))) is not None)),None)
    if appeal_termination is None:
        appeal_termination=next((r for r in reviews if '自动撤回上诉' in re.sub(r'\s+','',str(r.get('original_human_context') or ''))),None)
    if origin is None or separate is None:
        incomplete('LITIGATION_ORIGIN_OR_SEPARATE_PROCEDURAL_CARRIER_UNMAPPED',
                   prior_case_has_carrier=origin is not None,
                   later_case_has_carrier=separate is not None)
        return
    all_named=[r for r in (origin,separate,merge,accept,counter,withdraw,payment,
                           agent_challenge,former_service,verification_promise,appeal_termination) if r]
    ledger={x['path_id']:x for x in result['responsibility_ledger']}
    programs=[]
    def create(code,lead,related,article,question,elements,request,target,instrument,effect,alternates):
        if lead is None:return
        aid=lead['action_id'];bid=origin['action_id']
        p='SAME_ORIGIN_PROC:'+code+':'+aid
        refs=sorted(set(y for x in [lead]+[r for r in related if r] for y in x.get('documented_procedure_source_refs') or []))
        exact={d:sorted(x['path_id'] for x in ledger.values() if x.get('event_id')==aid and x.get('domain')==d)
               for d in DOMAINS}
        row={'program_id':p,'type':code,'case_id':lead['case_id'],'triggering_action_id':aid,
         'related_context_action_ids':sorted(set(r['action_id'] for r in related if r and r['action_id']!=aid)),
         'original_earliest_case_action_id':bid,'actual_actor_ids':list(lead.get('actor_ids') or []),
         'fact_chain_in_occurrence_order':[{'action_id':x['action_id'],'at':x.get('occurred_at'),
            'event_type':x.get('documented_procedure_event_type'), 'case_id':x.get('case_id')}
            for x in records if x in all_named or x==lead or x in related],
         'same_transaction_basis':'ORIGINAL_ASSERTION_REQUIRE_SOURCE_CROSSCHECK',
         'legal_article':article,'procedural_question':question,'constituent_elements_to_verify':elements,
         'claimant_action':request,'recipient':target,'instrument':instrument,'favorable_effect':effect,
         'lawful_alternatives_to_exclude':alternates,'source_refs':refs,
         'source_independence_check':'SAME_COURT_RECORD_NOT_INDEPENDENT_MULTI_SOURCE',
         'counterclaim_source_status':'COUNTERCLAIM_REPORTED_IN_JUDGMENT_NOT_ORIGINAL_FILING' if code=='COUNTERCLAIM_NOT_ERASED_BY_SEPARATE_PAYMENT_SUIT' and lead.get('documented_procedure_event_type')!='FILE_COUNTERCLAIM' else 'VERIFY_ORIGINAL_PLEADING',
         'exact_event_liability_path_ids_by_domain':exact,'rights_and_liability_paths_not_reduced':True,
         'hypothesis_test_before_terminal_disposition':True,'current_status':'AFFIRMATIVE_INVESTIGATION_AND_REMEDY',
         'law_effective_version':'2022_CIVIL_INTERPRETATION_AND_2023_CIVIL_PROCEDURE_VERIFY_EVENT_DATE'}
        programs.append(row)
        for d,ids in exact.items():
            for pid in ids:
                route=ledger[pid]
                route.setdefault('same_transaction_procedure_program_ids',[]).append(p)
                for stage in STAGES:
                    route['trace'][stage].setdefault('same_transaction_procedure_program_ids',[]).append(p)
        lead.setdefault('same_transaction_procedure_program_ids',[]).append(p)
        for context in related:
            if context and context['action_id']!=aid:
                context.setdefault('related_procedure_context_program_ids',[]).append(p)
    create('SEPARATE_CLAIM_VS_COUNTERCLAIM_AND_MERGER',merge or separate,
       [origin,separate,accept,counter],
       '《民诉法解释》（2022修正）第232、233、247、248条；第326条仅二审新反诉时适用',
       '同一交易先诉在审，后续另案是否应提出反诉或合并；起诉权、合并审查与重复起诉各有不同要件',
       ['本反诉是否同一法律关系或同一事实、同一当事人范围及管辖','原、后诉主体、标的、诉请及先案进度','后案请求是价款给付而先案请求返款，不能因交易相同当然认重复起诉','合并申请实际提交、审查与裁定、是否构成必要共同诉讼'],
       '依法调取双案起诉、答辩、反诉及合并申请和审批处理，逐项审查另诉与反诉合并的法定条件，保留本方所有已提出和可提出的实体请求',
       '受诉及依法有权再审法院；必要时有权检察机关',
       '关联诉讼程序选择审查及完整原卷调取申请',
       '依法纠正程序失衡，保障反诉、辩论、质证、再审及既有实体请求',
       ['原告合法另诉权','不同诉讼请求合法并行','反诉条件不成就或合并不适宜'])
    earlier_documented_acceptance=[]
    for c in cases:
        if not isinstance(c,dict) or str(c.get('case_id'))!=str(later_case):continue
        for t in c.get('source_reported_acceptance_dates') or []:
            if isinstance(t,dict) and t.get('date'):
                earlier_documented_acceptance.append(t)
    acceptance_dates=[str(x['date']) for x in earlier_documented_acceptance]
    accepted_date=min(acceptance_dates) if acceptance_dates else str(accept.get('occurred_at') or '')[:10] if accept else ''
    application_date=str(merge.get('occurred_at') or '')[:10] if merge else ''
    if merge and accepted_date and application_date and application_date<accepted_date:
        create('MERGER_APPLICATION_ACCEPTANCE_TIME_CONFLICT',merge,[accept,origin],
         '民诉法关于起诉、立案审查及证据真实性规定；《民诉法解释》第232、233条',
         '申请文书落款早于后案载明立案日期，却称两案已立案，须分别核制作、提交、接件及真正受案时间',
         ['文书落款时间非提交时间','法院实际受案记录及受理通知','文书原始版本与后台上传日志'],
         '保全合并申请原始电子文书、立案登记、诉讼服务平台上传日志及受理批复，要求说明形成与程序所处阶段',
         '关联案件受诉法院／依法受理再审法院','原始程序文书形成与流转调查申请',
         '发现有无失实程序叙事并依法修复受损质证与程序选择权利',
         ['提前草拟文书','事后提交','同日前案受理但另案尚在立案审查'])
        programs[-1]['observed_application_document_date']=application_date
        programs[-1]['reported_later_case_acceptance_date']=accepted_date
        programs[-1]['acceptance_date_source_refs']=sorted(set(str(r.get('source_ref') or '') for r in earlier_documented_acceptance))
        programs[-1]['date_difference_is_investigation_lead_not_filing_fraud']=True
    if counter:
        create('COUNTERCLAIM_NOT_ERASED_BY_SEPARATE_PAYMENT_SUIT',counter,[origin,separate,payment],
         '《民诉法解释》第232、233条；《民事诉讼法》审级及反诉审查规则',
         '反诉已有正式程序地位，后案与先案反向请求及撤回部分被告不得抹除既有反诉',
         ['反诉是否已实际受理及诉请范围','法庭是否逐项审理并回应','原本诉和反诉证据分别承担的证明责任'],
         '逐项审计反诉受理、质证、裁判，并请求依法纠正遗漏审理或未回应的既有诉讼请求',
         '受诉法院／依法有权再审法院','反诉审查及权利守恒清单',
         '完整恢复反诉、举证及实体救济，不被另案处理自动灭失',
         ['法院已经逐项审理且合法驳回','请求重复处理需区分'])
    if withdraw:
        create('PARTIAL_WITHDRAWAL_SHIFTS_PERSON_AND_LIABILITY',withdraw,[origin,separate,payment],
         '《民事诉讼法》第148条及《民诉法解释》有关撤诉、当事人范围规定（按行为时核）',
         '撤回一名被告改变诉讼主体配置，是否改变剩余主体举证或法律责任，必须按同一行为核查',
         ['撤回理由、被撤人诉讼地位及原请求','谁提议、谁获悉、法院何时准许','撤回后判决主体与责任是否扩张'],
         '调取撤诉申请、裁定和对应合议／释明笔录，审查其他主体抗辩与既有权利是否受到程序转移影响',
         '原受诉法院／依法有权再审法院','部分撤诉权利与责任变化专项申请',
         '保护本方程序参与和原有责任争点，依法审查撤诉效果',
         ['诉权正常处分','合法撤回且其他主体权利未受影响'])
    if payment:
        create('SAME_TRANSACTION_OPPOSITE_CLAIMS_AND_JUDGMENT_EFFECT',payment,[origin,separate,counter,withdraw],
         '《民法典》第793条及《民诉法解释》第232、233条；按现行有效民事证据规则核查',
         '同一交易产生返款与另案新增给付，需分清合同效力、验收、证据归属与各自请求权，不以同源自动否认独立债权',
         ['第一案裁判的基础事实及证据','后案验收与付款前提是否独立查明','新增个人连带责任原始身份及适用规则'],
         '逐份核对两案合同效力与验收、举证责任及最终给付依据，依法申请再审并保全两案共用证据原件',
         '依法有权再审法院／检察监督机关','跨案裁判基础及请求权对照表',
         '依法争取撤销不当新增给付、返还原已付款或根据真实工程质量调整责任',
         ['合同无效仍有折价补偿请求权','不同请求可以合法并存','公司法上的独立个人责任条件'])
    if appeal_termination:
        create('APPEAL_TERMINATION_WITHOUT_MERITS_REVIEW',appeal_termination,
         [origin,separate,withdraw,payment],
         '《民事诉讼法》第146、157、181条及《民诉法解释》送达、代理及二审程序规定（行为时核）',
         '后案上诉未经实体判决而按撤诉终结，需核真实送达、代理变更、缺席原因及核实记录，不能视为实体裁判',
         ['原委托与变更通知何时到达法院','传票及续庭通知送达谁、代收是否转达','已提出异议、当庭表示核实及裁定形成时间','未参与举证质证和实体审查的权利后果'],
         '请求调查送达平台、原代理交接、庭后核实、合议及裁定形成记录，并依法争取撤诉裁定程序救济与后案生效判决再审',
         '依法有权审理再审的法院及监督机关','续庭送达／撤回上诉程序审查申请',
         '恢复合法程序参与与上诉审查机会，既有实体权利及跨案取证请求不灭失',
         ['送达合法且无正当缺席','审判人员实际完成核实并合法作出处分'])
    if agent_challenge:
        create('AGENT_CAPACITY_NOT_ERASING_FIRSTHAND_EVIDENCE',agent_challenge,
         [origin,separate,appeal_termination,verification_promise],
         '《民事诉讼法》（2023修正）第61、63条及证人证言、当事人陈述审查规则（依法核对）',
         '委托诉讼代理资格与本人直接知悉的事实和证据调查申请是不同法律问题；异议不能当然消除事实证据或直接导致上诉撤回',
         ['代理人身份及法定授权材料','直接知悉的行为和证据原件','法院是否提供补正及依法参加程序的机会','已提出调查取证申请是否单独审查'],
         '分别审查代理资格、本人知悉事实与证据申请，保全当庭异议、补正通知及批处原件，依法争取继续参与或依法替换适格代理人',
         '二审法院／依法有权再审法院','代理资格与证据来源分离审查申请',
         '不以代理资格争议消除本人事实说明及依法举证、质证和诉讼救济',
         ['代理人实际不适格且已依法提供补正机会','特定证据可依法不采但须说明理由'])
    if former_service:
        create('NOTICE_TO_PREVIOUS_LAWYER_VALIDITY_AND_REAL_HANDOFF',former_service,
         [agent_challenge,verification_promise,appeal_termination]+former_services[1:],
         '《民事诉讼法》（2023修正）第87、88条；律师事务所受托管理义务依送达行为时版本分别审查',
         '诉讼文书寄向既有或原代理人时，必须按当时有效委托及法院知悉的变更事实审查送达效力、代收与实际通知；寄递成功不自动证明当事人本人收悉',
         ['法院何时收到解除或变更委托通知','发送、签收主体及代收权限','新旧代理交接与实际转递证据','线上与邮寄送达平台原始日志'],
         '调取原委托、终止及告知文件、专递签收、旧所内部交接和平台送达日志，依法核实传唤效力并请求相应程序补正或再审救济',
         '二审法院／依法有权再审法院／有关律所依法有权监督机关',
         '旧代理通知、法定送达与机构履职核验申请',
         '保障真实知悉庭期、充分陈述与上诉权；律所仅在独立构成要件满足时承担相应责任',
         ['委托当时有效且送达法定完成','当事人依法获悉但无正当理由不到庭'])
    if (verification_promise and appeal_termination
        and str(verification_promise.get('occurred_at') or '')[:10]==str(appeal_termination.get('occurred_at') or '')[:10]
        and str(verification_promise.get('occurred_at') or '')<=str(appeal_termination.get('occurred_at') or '')):
        create('SAME_DAY_VERIFY_PROMISE_AND_WITHDRAWAL_DISPOSITION',appeal_termination,
         [verification_promise,agent_challenge,origin,separate,payment]+former_services,
         '《民事诉讼法》（2023修正）第146、157、181条及第87、88条；依法审查二审缺席处分条件',
         '庭审载明待核实缺席理由，同日即作自动撤回上诉裁定，须查核实是否实际完成及合议程序；同日并非当然违法',
         ['休庭、核实、合议、拟稿、签发先后时间戳','送达资格及代理变更是否先予查明','上诉人既有异议、取证及补正材料的批处','程序处理如何阻断二审实体审查'],
         '依法申请保全庭后核实记录、合议笔录、审判流程及裁定签发日志，分别审查送达与缺席依据，并要求说明是否具备按撤回上诉处理的条件',
         '依法有权再审法院／检察监督机关','庭后核实与同日撤回裁定形成全过程审查申请',
         '争取恢复当事人程序参与及二审实体审查机会，后案实体请求和三责候选继续保全',
         ['庭后已依法完成核实并记录','送达有效且缺席无正当理由','合议及签发程序均合法'])
    firm_rows=(result.get('role_duty_obligation_audit') or {}).get('law_firm_organization_duty_ledger') or []
    # An attorney can have earlier representation/notice obligations even when
    # no exact attorney event is itself the later judicial disposition.
    # Such links are context/possible professional duty, NEVER borrowed guilt.
    active_cases={x['case_id'] for x in all_named}
    for firm in firm_rows:
        linked=set(firm.get('linked_actor_event_ids') or [])
        direct=[p['program_id'] for p in programs if p['triggering_action_id'] in linked]
        contextual=[p['program_id'] for p in programs
            if p['triggering_action_id'] not in linked and any(
                r['action_id'] in linked and r['case_id'] in active_cases and
                str(r.get('occurred_at') or '') <= str(sources[p['triggering_action_id']].get('occurred_at') or '')
                for r in master)]
        if direct:firm.setdefault('same_transaction_procedural_program_ids',[]).extend(direct)
        if contextual:
            firm.setdefault('same_transaction_procedural_context_only_ids',[]).extend(contextual)
    net['law_firm_institutional_procedure_handoff']=[
       {'lawyer_actor_id':f['lawyer_actor_id'],'firm_name':f['firm_name'],
        'direct_act_program_ids':f.get('same_transaction_procedural_program_ids') or [],
        'same_transaction_context_only_program_ids':f.get('same_transaction_procedural_context_only_ids') or [],
        'scope':'VERIFY_WHICH_CASES_AND_WHEN_LAWYER_ACTUALLY_KNEW_AND_ACTED',
        'firm_management_prohibition_needs_OWN_ELEMENTS':True,
        'claimant_right':'请求调取受托合同、利益冲突审查、诉讼指令、反诉/合并选择、证据调查及庭期通知交接记录；不得推定知情或通谋'}
       for f in firm_rows if f.get('same_transaction_procedural_program_ids') or f.get('same_transaction_procedural_context_only_ids')]
    net['same_transaction_procedural_rights']=programs
    result['strategy_six_questions']['same_transaction_procedural_rights_first']=deepcopy(programs)
    result['strategy_six_questions']['law_firm_same_transaction_procedure_review']=[
       {'firm_name':f['firm_name'],'lawyer_name':f['lawyer_name'],
        'organization_duty_kind':f['organization_duty_kind'],
        'program_ids':f.get('same_transaction_procedural_program_ids') or [],
        'context_only_program_ids':f.get('same_transaction_procedural_context_only_ids') or [],
        'legal_authority':f['legal_authority'],
        'institutional_wrongdoing_not_automatically_established':True}
       for f in firm_rows if f.get('same_transaction_procedural_program_ids') or f.get('same_transaction_procedural_context_only_ids')]
    result['same_transaction_procedure_handoff_audit']={'stage':'EXACT_EVENT_AND_SOURCE_REFS',
      'generated_conditional_procedure_claims':len(programs),
      'all_legal_paths_retained':True,'civil_counterclaim_not_confused_with_repetitive_litigation':True,
      'appellate_auto_withdrawal_not_treated_as_merits_judgment':True}


def _verify_same_origin_procedure(result:dict)->None:
    net=result.get('case_continuity_conduction') or {}
    programs=net.get('same_transaction_procedural_rights',[])
    if result['strategy_six_questions'].get('same_transaction_procedural_rights_first')!=programs:
        raise AssertionError('same-transaction procedural law rights dropped from strategy output')
    actions={a['action_id']:a for a in result['origin_master_action_ledger']['actions']}
    paths={p['path_id']:p for p in result['responsibility_ledger']}
    for p in programs:
        aid=p['triggering_action_id'];pid=p['program_id']
        if aid not in actions or pid not in actions[aid].get('same_transaction_procedure_program_ids',[]):
            raise AssertionError('procedural right lost its canonical human action')
        for domain,ids in p['exact_event_liability_path_ids_by_domain'].items():
            if not ids:raise AssertionError('lost one of three liability review branches')
            for rid in ids:
                r=paths[rid]
                if r.get('event_id')!=aid or r.get('domain')!=domain:
                    raise AssertionError('same-origin program borrowed unrelated liability')
                if pid not in r.get('same_transaction_procedure_program_ids',[]):
                    raise AssertionError('procedure law failed to pass liability route')
                for stage in STAGES:
                    if pid not in r['trace'][stage].get('same_transaction_procedure_program_ids',[]):
                        raise AssertionError('program lost at '+stage)
        if not all(p.get(k) for k in ('legal_article','procedural_question','claimant_action','recipient','instrument','favorable_effect')):
            raise AssertionError('generic procedure note used instead of actionable legal right')


def _attack_legal_programs(link:dict, actions:dict, roles:dict, nodes:dict) -> list[dict]:
    """Action-linked CLAIMANT legal effect candidates; legal conditions, not guilt findings.

    No statute is triggered by document count alone. There is one original causal network;
    programs bind to existing event IDs, never allocate a new responsibility path.
    """
    a,b=(actions[x] for x in link['action_ids'])
    prior,later=sorted((a,b),key=lambda x:(str(x.get('occurred_at') or '~'),x['action_id']))
    behavior=str(later.get('documented_procedure_event_type') or later.get('choice_made') or '').upper()
    context=' '.join(str(x.get('original_human_context') or '') for x in (prior,later))
    triggered=bool(link.get('separate_filing_choice_review',{}).get('triggered')
       or (a['case_id']!=b['case_id'] and behavior in SEPARATE))
    if not triggered:return []
    prior_notice=any(z in str(prior.get('choice_made') or '').upper() for z in ('NOTICE','SERVIC','PRIOR_CASE'))
    assert_order=bool(prior.get('occurred_at') and later.get('occurred_at') and
                      str(prior['occurred_at'])<str(later['occurred_at']))
    prior_knowledge='PRIOR_NOTICE_BEFORE_CHOICE_REQUIRES_PROOF_OF_ACTUAL_RECEIPT' if prior_notice and assert_order else 'NOTICE_AND_CHOICE_ORDER_PENDING'
    shared_actor=link.get('actor_identity_gate') in ('SAME_CASE_SHARED_CANONICAL_PERSON','VERIFIED_CROSS_CASE_PERSON')
    source_status=link.get('original_provenance_status')
    target_case=str(later['case_id'])
    target_event=later['action_id']
    cross_refs=sorted({str(x) for x in (link.get('cross_event_evidence_refs') or []) if x})
    event_routes=nodes[target_event]['exact_event_liability_links']
    actor_ids=nodes[target_event]['actor_ids']
    candidates=[]
    def add(code,law,article,elements,question,recipient,instrument,request,effect,
            originals,gate,domain='PERSONAL_CRIMINAL',alternate=None):
        pid='PROCEDURE_EFFECT:'+link['continuity_link_id']+':'+target_event+':'+code
        candidates.append({'program_id':pid,'continuity_link_id':link['continuity_link_id'],
          'triggering_action_id':target_event,'connected_prior_action_id':prior['action_id'],
          'case_id':target_case,'actual_actor_ids':list(actor_ids),
          'prior_notice_status':prior_knowledge,'cross_case_identity_status':link.get('actor_identity_gate'),
          'legal_proposition':question,'candidate_offense_or_right':code,
          'specific_law':law,'article':article,'constituent_elements_to_prove':elements,
          'applicability_gate':gate,'available_procedure':instrument,
          'recipient_with_jurisdiction_check':recipient,'claimant_action':request,
          'favorable_legal_effect':effect,'original_evidence_refs':list(cross_refs),
          'independent_source_status':source_status,'missing_originals':list(originals),
          'exact_event_liability_path_ids_by_domain':{d:list(v) for d,v in event_routes.items()},
          'prior_evidence_context_only_liability_paths':{d:list(v) for d,v in nodes[prior['action_id']]['exact_event_liability_links'].items()},
          'prior_link_is_context_not_attribution':True,
          'primary_liability_domain':domain,'alternate_explanation_to_test':alternate or
            '独立合法起诉、双方诉讼标的与请求不同、后续新事实、真实诉讼权利行使',
          'legal_version_check':'VERIFY_ACT_DATE_AND_ORIGINAL_EFFECTIVE_TEXT',
          'route_state':'CANDIDATE_USER_MAY_ASSERT_SUBJECT_TO_PROOF',
          'offense_established':False,'state_action_executed':False})
    add('REPEATED_FILING_AND_COUNTERCLAIM_REVIEW',
      'https://cicc.court.gov.cn/html/1/380/385/12829.html',
      '民诉法解释（2022修正）第233、247、248、326条',
      ['反诉主体/请求关联/管辖','前后案当事人、诉讼标的、请求是否满足重复起诉全部要件','生效后新事实及二审反诉适用条件'],
      '前诉已发动而后诉另立案号，原反诉/合并处理机会与单独起诉目的应被联合审查',
      '后诉受诉人民法院；已生效的依审级申请再审/检察监督',
      '程序异议、关联案件原卷调取、证据保全与重复起诉审查申请',
      '请求查明两案同源法律关系、前诉知悉、后诉另诉理由，符合法定条件时裁定不予受理或驳回起诉',
      '阻断不当重复起诉并恢复本方辩论、反诉、质证及救济权利',
      ['前后起诉状、立案/送达原件','反诉/合并审理申请及管辖资料','生效文书及新事实原始证据'],
      'MUST_VERIFY_REPETITION_247_AND_COUNTERCLAIM_233_NOT_ASSUME',domain='UNIT_CIVIL')
    add('FALSE_LITIGATION_307_1',
      'https://www.court.gov.cn/zixun/xiangqing/120681.html',
      '刑法第307条之一；两高法释〔2018〕17号第1、2、5、6、8条',
      ['是否凭空捏造民事法律关系、虚构纠纷或隐瞒已全额清偿','是否以捏造事实提起民事诉讼',
       '妨害司法秩序或严重侵害合法权益','各行为人的知悉、指令及实际参与、共同故意','单位参与时主管与直接责任人的区分'],
      '结合知悉在先、另诉选择、主体/证据安排与诉讼后果，主张核查涉嫌虚假诉讼罪的客观行为链',
      '有管辖权的公安机关；涉嫌司法工作人员职务犯罪的依权限向检察机关或监察机关提出线索',
      '刑事报案／被害人控告及原始证据清单；请求依法立案审查',
      '依法提出涉嫌虚假诉讼犯罪线索，要求接收、审查并告知；不立案时按法定程序申请复议及检察立案监督',
      '争取刑事程序启动与证据调查，刑事审查不排除单位民事责任',
      ['两案完整诉状和变更稿','捏造基础事实与真实原件比对','实际知悉前诉的送达/通讯记录','关联指令/款项利益流向','立案与裁判/保全/执行结果'],
      'ONLY_IF_FABRICATED_CIVIL_RELATION_OR_QUALIFIED_EXPLANATION_2018')
    add('ALTERED_TRUE_DISPUTE_EVIDENCE_CRIME_DIVERSION',
      'https://www.court.gov.cn/zixun/xiangqing/120681.html',
      '两高法释〔2018〕17号第7条；刑法第280条、第307条按行为分别核验',
      ['真实民事关系是否存在','是否有伪造印章、妨害作证、帮助毁灭伪造证据等具体行为','证据形成、提交、组织人和主观明知'],
      '若原基础民事关系真实而诉中篡改证据，不应机械套用虚假诉讼罪，应转审具体证据犯罪',
      '公安机关或依法管辖的侦查机关；民事受诉法院可请求移送线索',
      '涉嫌证据犯罪线索控告、原始载体鉴定／调取申请',
      '请求就具体伪证、毁证、伪造印章等行为审查对应法条并保存电子形成/提交日志',
      '保留其他刑事归责及民事证据排除、再审权利',
      ['证据初始版本和修改/上传记录','印章签章来源','证人/代理人指示与证言形成资料'],
      'IF_REAL_DISPUTE_NOT_INVENTED_THEN_DIVERT_TO_ACTUAL_OFFENSE_ELEMENTS')
    add('CRIMINAL_ACCEPTANCE_AND_SUPERVISION_110_113',
      'https://www.spp.gov.cn/spp/zdgz/201810/t20181027_396818.shtml',
      '刑诉法（2018修正）第110至113条',
      ['报案控告事实与人员指向','法定受理及管辖','不立案决定/理由是否存在','被害人监督申请资格'],
      '用户有权依法报案、控告；符合条件时申请立案监督，而非等待行为人承认主观故意',
      '公安机关／依法有权的检察机关或人民法院；不立案监督向有权检察机关',
      '刑事控告书、受案回执申请；不立案复议申请／检察立案监督申请（依决定形成再启）',
      '请求接收报案/控告、审查有无犯罪事实需要追责；有不立案决定时请求提供理由并依法复议或监督',
      '将民事异常事实转化为独立法定刑事程序权利',
      ['控告及提交凭证','决定、回执、移送通知','违法行为原始证据和被害关系'],
      'FILING_SUPERVISION_ONLY_AFTER_RELEVANT_REFUSAL_OR_NONFILING',domain='PERSONAL_CRIMINAL')
    add('CIVIL_RETRIAL_AND_PROSECUTORIAL_REVIEW',
      'https://cicc.court.gov.cn/html/1/218/62/83/443.html',
      '民诉法（2023修正）第210、211条及审判监督章；依法另核检察监督条款',
      ['有无生效裁判','伪造主要证据、未经质证、基本事实缺证、剥夺辩论权等法定再审事由',
       '再审法定期限、管辖及在先审级关系'],
      '前后案连续程序选择如果影响既判事实、证据或辩论权，用户可依法申请再审和相应监督',
      '依法有权再审法院；符合条件时有权检察机关',
      '再审申请书、关联案件原卷调取申请及监督申请',
      '依客观时间关联两案正卷、代理材料与审理决定，逐项对应法定再审事由请求救济',
      '争取撤销或纠正错误裁判、恢复本方程序及实体权利',
      ['两案裁判、送达/生效凭证','各审级完整诉状、证据/质证记录','程序异议与法院处理原件'],
      'ONLY_IF_EFFECTIVE_JUDGMENT_AND_STATUTORY_RETRIAL_GROUND',domain='UNIT_CIVIL')
    add('PARALLEL_UNIT_CIVIL_ATTRIBUTION_2026_19',
      'https://www.court.gov.cn/zixun/xiangqing/512441.html',
      '法释〔2026〕19号第3、4、17、19、20条（自2026-09-22施行）；民法典有关代理/侵权条款',
      ['单位人员职务身份及单位名义','代理权限或表见代理外观及合理信赖','合同形成履行、追认或组织参与',
       '所争取的合同归属、违约责任及独立侵权归责','案件是否具有同一事实/关联事实且法律适用时间满足要求'],
      '个人行为涉嫌犯罪仍应正面主张有权代理、表见代理及单位独立民事责任',
      '有管辖权的民事法院；既有诉讼按受诉审级提出实体及程序主张',
      '民事起诉/反诉、变更或追加请求、单位归责及民刑并行审理意见',
      '依法请求单位承担合同违约或侵权责任，不因个人涉嫌犯罪自动驳回民事权利',
      '争取单位民事承担责任、保全财产及民刑并行救济',
      ['岗位/单位名义与委托手续','合同、付款履行和后续确认','组织参与及相对人合理信赖证据'],
      'APPLY_2026_RULE_AT_VALID_PROCEDURAL_TIME_AND_ACT_DATE_CHECK',domain='UNIT_CIVIL')
    sectors={str((roles.get(actor) or {}).get('sector') or '') for actor in actor_ids}
    judicial=bool({'JUDICIAL','COURT_SUPPORT','JUDGE'} & sectors)
    military='MILITARY' in sectors
    if judicial:
        add('JUDICIAL_OFFICIAL_CRIME_AND_DUTY_REVIEW',
          'https://www.court.gov.cn/zixun/xiangqing/120681.html',
          '刑法第399条、第397条依具体职责核验；法释〔2018〕17号第5条',
          ['司法工作人员真实职务和任期','是否利用职权参与共同造假或故意违背法定程序',
           '裁判或执行中的具体行为、主观故意及危害后果','有无共同实施/通谋的独立材料'],
          '对明知在先仍实施具体异常程序决定的司法人员，申请职务责任与犯罪构成并行审查',
          '法院督察/有权监察机关；涉嫌司法人员职务犯罪依检察机关侦查职权核验',
          '司法人员违法履职线索反映、调卷保全及涉嫌职务犯罪控告/移送申请',
          '请求核查承办分工、审理审批、知悉时间及程序选择，依法由相应有权机关审查',
          '推动责任追究及相关程序纠错，不以不利裁判自动推定犯罪',
          ['分案/审批/评议/送达记录','前序异议签收和知悉记录','原卷与程序选择原因'],
          'ONLY_WITH_SPECIFIC_OFFICIAL_ACT_DUTY_INTENT_AND_HARM')
        add('JUDICIAL_DISCIPLINARY_SUPERVISION_2026',
          'https://www.court.gov.cn/fabu/xiangqing/514791.html',
          '法发〔2026〕11号《人民法院司法责任追究条例》第2、3条（核实施行及行为日期）',
          ['司法人员立案、审判、执行或监督管理职责','故意违反职责或重大过失及严重后果',
           '各岗位原始决策与责任分工、知悉、可行法定替代选择','依法有权追责机关及原适用规范'],
          '司法工作人员程序选择及处置构成单独岗位责任命题，可与涉嫌犯罪和裁判救济并行',
          '有权人民法院督察/干部管理机关；依具体身份涉及纪委监委的依法移送',
          '司法责任线索反映、原始岗位职责与办案分工记录调取申请',
          '申请依法核查司法人员具体违反审判职责的行为、后果与岗位责任并保全承办记录',
          '争取依法追究相应司法责任、纠正不当程序措施并保全证据',
          ['岗位与任期原件','审级卷宗、分案和评议记录','异议及知悉、监督处置时间线'],
          'EXAMINE_EFFECTIVE_DATE_PROCEDURAL_POST_APPLICABILITY_AND_DUTY',domain='ORGANIZATIONAL')
    if military:
        add('ACTIVE_DUTY_MILITARY_DISCIPLINE_AND_CRIMINAL',
          'https://www.court.gov.cn/zixun/xiangqing/120681.html',
          '涉军责任另核当时有效军队纪律与有关刑事管辖规范；禁止凭身份推定罪责',
          ['现役身份及任期','军队单位/政治工作和纪律职责','个人行为与单位名义及命令','军事司法或军队纪检监察管辖'],
          '核实涉案现役军人岗位职责后，按军地权限同步提出纪检监察与必要刑事线索',
          '依法有权的军队纪检监察机关及依管辖确定的侦查机关',
          '涉军岗位纪律与涉嫌违法犯罪线索材料及原始记录保全申请',
          '请求核查具体涉军岗位规范和责任，不因军人身份而排除单位民事归责',
          '保证涉军监督、个人刑责、单位民责并行传导',
          ['军籍/任职/任期材料','命令、分工、军队单位身份与利益流向'],
          'ACTIVE_STATUS_AND_MILITARY_COMPETENCE_REQUIRE_ORIGINAL',domain='ORGANIZATIONAL')
    # Every path is an actionable conditional *candidate*, not a confirmed crime.
    if not shared_actor:
        for row in candidates:
            row['common_person_status']='CROSS_CASE_PERSON_NOT_PROVED_NO_NAME_MERGE'
    return candidates


def _attach_procedural_effects(result:dict) -> None:
    """Generator->receivers->five-stage reverse endpoint, preserving old exact links."""
    net=result['case_continuity_conduction']
    if 'claimant_offense_procedural_effects' in net:return
    acts={r['action_id']:r for r in result['origin_master_action_ledger']['actions']}
    events={r['action_id']:r for r in net['events']}
    roles={_canon(r.get('actor_id')):r for r in result.get('role_duty_obligation_audit',{}).get('roles',[])}
    ledger={r['path_id']:r for r in result['responsibility_ledger']}
    programs=[]
    for link in net['connections']:
        programs.extend(_attack_legal_programs(link,acts,roles,events))
    # Distinct claims/rights are retained even where two documents have one evidence root.
    if len({x['program_id'] for x in programs})!=len(programs):
        raise AssertionError('duplicate conditional claimant program')
    endpoint={}
    for r in programs:
        eid=r['triggering_action_id'];pid=r['program_id'];endpoint[pid]=eid
        exact=events[eid]['exact_event_liability_links']
        if r['exact_event_liability_path_ids_by_domain']!=exact:
            raise AssertionError('candidate program detached from legacy per-event liability links')
        for domain, ids in exact.items():
            for lid in ids:
                route=ledger[lid]
                route.setdefault('claimant_procedure_program_ids',[])
                if pid not in route['claimant_procedure_program_ids']:
                    route['claimant_procedure_program_ids'].append(pid)
                for phase in STAGES:
                    trace=route['trace'][phase]
                    trace.setdefault('claimant_procedure_program_ids',[])
                    if pid not in trace['claimant_procedure_program_ids']:
                        trace['claimant_procedure_program_ids'].append(pid)
        acts[eid].setdefault('claimant_procedure_program_ids',[]).append(pid)
        prior=r['connected_prior_action_id']
        if prior not in acts:raise AssertionError('prior original human action lost in procedure effect')
        acts[prior].setdefault('contextual_claimant_procedure_program_ids',[]).append(pid)
        for domain, ids in r['prior_evidence_context_only_liability_paths'].items():
            for lid in ids:
                prior_route=ledger.get(lid)
                if not prior_route or prior_route['event_id']!=prior or prior_route['domain']!=domain:
                    raise AssertionError('backward legal-effect context wrongly attributed')
                prior_route.setdefault('contextual_claimant_procedure_program_ids',[]).append(pid)
                for phase in STAGES:
                    prior_route['trace'][phase].setdefault('contextual_claimant_procedure_program_ids',[]).append(pid)
    # Existing sanctions/legacy roles are receivers, not separate legal inference engines.
    feedback={x['action_id']:x for x in result.get('role_sanction_feedback',{}).get('actions',[])}
    for eid,row in feedback.items():
        row['claimant_procedure_program_ids']=list(acts.get(eid,{}).get('claimant_procedure_program_ids',[]))
    for row in result.get('role_duty_obligation_audit',{}).get('duty_ledger',[]):
        row['claimant_procedure_program_ids']=sorted({pid for eid,a in acts.items()
          if eid in set(map(str,row.get('actual_event_ids') or []))
          and _canon(row.get('actor_id')) in _actor_ids(a)
          for pid in a.get('claimant_procedure_program_ids',[])})
    net['claimant_offense_procedural_effects']=programs
    strategy=result['strategy_six_questions']
    strategy['claimant_offense_procedural_effects']=deepcopy(programs)
    strategy['origin_master_action_ledger']=deepcopy(result['origin_master_action_ledger'])
    if 'preissue_choice_conduction' in result:
        result['preissue_choice_conduction']['origin_master_action_ledger']=deepcopy(result['origin_master_action_ledger'])
    if feedback:strategy['role_sanction_feedback']=deepcopy(result['role_sanction_feedback'])


def _verify_procedural_effects(result:dict) -> None:
    net=result['case_continuity_conduction']
    programs=net.get('claimant_offense_procedural_effects')
    if programs is None:raise AssertionError('criminal-to-claimant procedure legal effects never generated')
    got=result['strategy_six_questions'].get('claimant_offense_procedural_effects')
    if got!=programs:raise AssertionError('legal program lost between generator and claimant strategy')
    acts={r['action_id']:r for r in result['origin_master_action_ledger']['actions']}
    ledger={r['path_id']:r for r in result['responsibility_ledger']}
    existing={x['program_id'] for x in programs}
    for program in programs:
        aid=program['triggering_action_id']; pid=program['program_id']
        if aid not in acts or pid not in acts[aid].get('claimant_procedure_program_ids',[]):
            raise AssertionError('claimant program not linked to originating human act')
        prior=program['connected_prior_action_id']
        if not program.get('prior_link_is_context_not_attribution') or prior not in acts:
            raise AssertionError('prior event context/attribution distinction lost')
        if pid not in acts[prior].get('contextual_claimant_procedure_program_ids',[]):
            raise AssertionError('earlier action did not receive later procedure claim')
        for domain,ids in program['prior_evidence_context_only_liability_paths'].items():
            for lid in ids:
                earlier=ledger.get(lid)
                if not earlier or earlier['event_id']!=prior or earlier['domain']!=domain:
                    raise AssertionError('prior evidence backward legal effect mismatched event')
                if pid not in earlier.get('contextual_claimant_procedure_program_ids',[]):
                    raise AssertionError('prior evidence route dropped legal effect')
                for phase in STAGES:
                    if pid not in earlier['trace'][phase].get('contextual_claimant_procedure_program_ids',[]):
                        raise AssertionError('prior evidence stage lost legal-effect link: '+phase)
        if not all(program.get(k) for k in ('candidate_offense_or_right','constituent_elements_to_prove',
                       'available_procedure','recipient_with_jurisdiction_check','claimant_action','favorable_legal_effect')):
            raise AssertionError('claimant offense candidate has no actual procedure and desired effect')
        for domain,ids in program['exact_event_liability_path_ids_by_domain'].items():
            for route_id in ids:
                route=ledger.get(route_id)
                if not route or route['domain']!=domain or route['event_id']!=aid:
                    raise AssertionError('candidate offense reattributed away from original event')
                if pid not in route.get('claimant_procedure_program_ids',[]):
                    raise AssertionError('legal-effect responsibility receiver dropped claimant program')
                for stage in STAGES:
                    if pid not in route['trace'][stage].get('claimant_procedure_program_ids',[]):
                        raise AssertionError('claimant legal effect lost in responsibility stage '+stage)
    for old in result.get('role_duty_obligation_audit',{}).get('duty_ledger',[]):
        actual=set(map(str,old.get('actual_event_ids') or []))
        actor=_canon(old.get('actor_id'))
        want={pid for e in programs if e['triggering_action_id'] in actual
              and actor in _actor_ids(acts[e['triggering_action_id']]) for pid in (e['program_id'],)}
        if want!=set(old.get('claimant_procedure_program_ids') or []):
            raise AssertionError('legacy occupational duty lost user legal procedure')
    if len(existing)!=len(programs):raise AssertionError('duplicate program ID at reverse check')


def conduct(case: dict, result: dict) -> dict:
    """Enhance the sole original source master without creating liability paths."""
    master = result['origin_master_action_ledger']
    actions = {str(x['action_id']): x for x in master['actions']}
    _restore_procedure_actions(case, actions)
    family = result.get('case_family_network') or {}
    ledger = result['responsibility_ledger']
    paths = {str(x['path_id']): x for x in ledger}
    if len(paths) != len(ledger):
        raise AssertionError('canonical liability routes not unique')
    duty = result.get('role_duty_obligation_audit') or {}
    legacy = duty.get('duty_ledger') or []
    roles = {_canon(r.get('actor_id')): r for r in duty.get('roles') or []}
    participants = {_canon(p.get('actor_id')):p for p in
        result.get('all_participant_actor_root',{}).get('participants',[]) if p.get('actor_id')}
    feedback = result.get('role_sanction_feedback') or {}
    feedback_actions = {str(x['action_id']):x for x in feedback.get('actions') or []}
    if feedback_actions and set(actions) != set(feedback_actions):
        raise AssertionError('sanction feedback action loss before continuity')
    events = {}
    for aid, action in actions.items():
        by_domain = action.get('responsibility_exact_path_ids_by_domain') or {}
        expected = {d:sorted(p['path_id'] for p in ledger
                  if str(p.get('event_id')) == aid and p.get('domain') == d) for d in DOMAINS}
        if {d:sorted(by_domain.get(d) or []) for d in DOMAINS} != expected:
            raise AssertionError('event exact liabilities mismatch canonical ledger: '+aid)
        if any(not expected[d] for d in DOMAINS):
            raise AssertionError('event lost one of three domains: '+aid)
        matched = []
        for row in legacy:
            role_actor = _canon(row.get('actor_id'))
            if role_actor not in _actor_ids(action):
                continue
            actual_ids = set(map(str, row.get('actual_event_ids') or []))
            if aid not in actual_ids:
                continue
            binds = row.get('liability_links') or {}
            for dom in DOMAINS:
                if not set(expected[dom]).issubset(binds.get(dom) or []):
                    raise AssertionError('legacy per-actor exact event liability link lost: '+aid+':'+dom)
                for route_id in binds.get(dom) or []:
                    route = paths.get(route_id)
                    if route is None or route.get('domain') != dom or str(route.get('event_id')) not in actual_ids:
                        raise AssertionError('legacy role duty has extraneous or cross-event path: '+str(route_id))
            matched.append(row['operator_id'])
        events[aid] = {'action_id':aid,'actor_ids':sorted(_actor_ids(action)),
           'case_id':action['case_id'], 'occurred_at':action['occurred_at'],
           'source_root':action.get('source_root'), 'evidence_refs':list(action.get('evidence_refs') or []),
           'exact_event_liability_links':deepcopy(expected),
           'legacy_exact_role_operator_ids':sorted(set(matched)),
           'role_link_status':'EXACT_ROLE_EVENT_BINDING' if matched else 'NO_MATCHED_OCCUPATIONAL_DUTY_OPEN',
           'no_project_level_liability_attribution':True}
        action['legacy_exact_role_operator_ids'] = sorted(set(matched))
        action['exact_event_liability_links_from_old_engine'] = deepcopy(expected)
    # Generator: the existing human-action graph is the ONLY origin for continuity.
    graph = master.get('connected_human_choice_network') or {}
    edges = graph.get('edges') or []
    output = []
    by_action = defaultdict(set)
    for row in edges:
        left = str(row['from_action_id']);right = str(row['to_action_id'])
        if left not in actions or right not in actions:
            raise AssertionError('origin human graph contains non-existent event')
        lhs,rhs = actions[left],actions[right]
        exact = {d:_triplet(events[left]['exact_event_liability_links'],
                            events[right]['exact_event_liability_links'], d) for d in DOMAINS}
        if any(not exact[d] for d in DOMAINS):
            raise AssertionError('cross-action continuity lost liability domain')
        event_link_id = 'CONTINUITY:'+str(row['edge_id'])
        gate = _actor_identity_gate(lhs, rhs, family)
        channels = _review_channels(lhs, rhs, roles, participants)
        both_cases = lhs['case_id'] != rhs['case_id']
        selection = bool(both_cases and (str(rhs.get('choice_made') or '').upper() in SEPARATE
                         or str(rhs.get('original_human_context') or '').find('另诉') >= 0))
        review = {'continuity_link_id':event_link_id,'source_edge_id':row['edge_id'],
           'action_ids':[left,right], 'case_ids':[lhs['case_id'],rhs['case_id']],
           'case_link_kind':'CROSS_CASE' if both_cases else 'SAME_CASE',
           'actor_identity_gate':gate,
           'original_source_root':row.get('source_root_in_common'),
           'cross_event_evidence_refs':sorted(set(events[left]['evidence_refs']+events[right]['evidence_refs'])),
           'original_provenance_status':row.get('source_verification'),
           'signals':_signals(lhs,rhs,row), 'review_channels':channels,
           'objective_joint_conduct_review':{'same_actor_previous_and_later':bool(_actor_ids(lhs)&_actor_ids(rhs)),
                'earlier_choice':lhs.get('choice_made'),'later_choice':rhs.get('choice_made'),
                'earlier_recorded_at':lhs.get('occurred_at'),'later_recorded_at':rhs.get('occurred_at'),
                'common_source_is_not_independent_corroboration':bool(row.get('source_root_in_common')),
                'behavior_consistency':'CHECK_ORIGINAL_ACTION_AND_RIGHTS_TARGET',
                'benefit_direction':'CHECK_PAYMENT_PROPERTY_COURT_ORDER_AND_EXECUTION',
                'evasion_direction':'CHECK_NOTICE_ALT_PROCEDURE_AND_RIGHTS_RESTRICTION',
                'joint_intent_proof':'OPEN_ORIGINAL_CONTACT_INSTRUCTION_AND_CAUSALITY'},
           'exact_liability_path_ids_by_domain':exact,
           'separate_filing_choice_review':{'triggered':selection,
             'questions':['前案已经开始且当事人/代理人实际知悉吗',
                          '反诉的当事人范围、请求关联及管辖条件成立吗',
                          '选择另诉有何独立实体与程序基础',
                          '是否符合重复起诉三个要件或生效后新事实例外',
                          '事实是否被编造、利益与损害如何形成',
                          '民诉法第122、126条形式起诉条件是否成立，受理后的事实和程序审查是否履行'],
             'norm_candidates':['民事诉讼法第122、126条','民诉法解释第233条','民诉法解释第247、248条',
                                '民诉法解释第326条（二审反诉）','民事诉讼法第115条',
                                '刑法第307条之一（核实具体构成要件）',
                                '两高2018年虚假诉讼刑事解释第1、5、6、8条（按具体身份区分）'],
             'filing_vs_later_review_gates':{
                 'initiation':'ORIGINAL_COMPLAINT_AND_ACTUAL_DECISION_PROOF_PENDING',
                 'formal_acceptance':'CIVIL_PROCEDURE_122_126_SUBJECT_SCOPE_AND_JURISDICTION_CHECK',
                 'later_merits_and_procedural_oversight':'ORIGINAL_RECORD_ROLE_DUTY_SCOPE_REVIEW_OPEN',
                 'criminal_liability_scope':'EVIDENCE_AND_STATUTORY_ELEMENTS_WITHOUT_CONFESSION_GATE'},
             'criminal_or_collusion_inquiry':'OPEN_OBJECTIVE_FACT_AND_PERSON_SPECIFIC_INTENT_PROOF'},
           'claimant_action':'调取两案起诉状、反诉选择记录、送达与委托原件、分案及审批记录，按同一人连续行为核对利益及避责流向；依各程序分别争取救济与调查',
           'responsibility_effect_state':'THREE_PARALLEL_REVIEWS_OPEN_NO_AUTOMATIC_OFFENSE'}
        output.append(review)
        for aid in (left,right):by_action[aid].add(event_link_id)
        for dom in DOMAINS:
            for pid in exact[dom]:
                route = paths[pid]
                route.setdefault('continuity_link_ids',[])
                if event_link_id not in route['continuity_link_ids']:
                    route['continuity_link_ids'].append(event_link_id)
                for stage in STAGES:
                    trace=route.setdefault('trace',{}).setdefault(stage,{})
                    trace.setdefault('continuity_link_ids',[])
                    if event_link_id not in trace['continuity_link_ids']:
                        trace['continuity_link_ids'].append(event_link_id)
    # Receiving terminals: existing duty rows, sanction rows, action master, claimant strategy.
    for aid, action in actions.items():
        link_ids=sorted(by_action[aid]);action['continuity_liability_link_ids']=link_ids
        if aid in feedback_actions:
            feedback_actions[aid]['continuity_liability_link_ids']=link_ids
            if feedback_actions[aid].get('exact_liability_paths_by_domain')!=events[aid]['exact_event_liability_links']:
                raise AssertionError('sanction receiver event-specific exact path changed: '+aid)
    for row in legacy:
        row['continuity_liability_link_ids'] = sorted({lid for aid,a in actions.items()
            if aid in set(map(str,row.get('actual_event_ids') or []))
            and _canon(row.get('actor_id')) in _actor_ids(a) for lid in by_action[aid]})
    strategy = result['strategy_six_questions']
    strategy['origin_master_action_ledger'] = deepcopy(master)
    if 'preissue_choice_conduction' in result:
        result['preissue_choice_conduction']['origin_master_action_ledger'] = deepcopy(master)
    # One edge -> actor-specific statutory and procedural destination; no global
    # crime accusation, no removal of unit/apparent-agency or organizational routes.
    channel_tasks=[]
    for link in output:
        for aid in link['action_ids']:
            source=events[aid]
            for channel,description in link['review_channels'].items():
                channel_tasks.append({'task_id':link['continuity_link_id']+':'+aid+':'+channel,
                  'continuity_link_id':link['continuity_link_id'],
                  'case_id':source['case_id'],'action_id':aid,
                  'actual_actor_ids':source['actor_ids'],
                  'role_operator_ids':source['legacy_exact_role_operator_ids'],
                  'actor_identity_gate':link['actor_identity_gate'],
                  'identity_requires_knowledge_and_coordination_hypothesis_test':True,
                  'identity_is_not_proof_of_common_intent':True,
                  'original_evidence_refs':source['evidence_refs'],
                  'source_root':source['source_root'],
                  'review_channel':channel,'task':description,
                  'exact_event_liability_path_ids_by_domain':deepcopy(source['exact_event_liability_links']),
                  'legal_elements_status':'OPEN_ORIGINAL_LEGAL_SOURCE_AND_FACT_REVIEW',
                  'action':'将该具体人该次行为、前后知悉、授权、后果分别提交依法有权的程序或监督机关审查',
                  'actual_external_submission':'NOT_SUBMITTED'})
    # Retain the original sanction provider's statutory candidates; connect its
    # review/penalty endpoint to the exact canonical action and never fabricate a
    # candidate criminal offence or new law from a generic channel label.
    tasks_by_action=defaultdict(list);reverse_channel=defaultdict(list)
    for t in channel_tasks:
        aid=t['action_id'];tid=t['task_id'];tasks_by_action[aid].append(tid)
        reverse_channel[t['review_channel']].append({'task_id':tid,'action_id':aid,
             'actual_actor_ids':list(t['actual_actor_ids']),
             'exact_event_liability_path_ids_by_domain':deepcopy(t['exact_event_liability_path_ids_by_domain'])})
        for d in DOMAINS:
            for pid in t['exact_event_liability_path_ids_by_domain'][d]:
                route=paths[pid]
                route.setdefault('continuity_review_channel_task_ids',[])
                route['continuity_review_channel_task_ids'].append(tid)
                for phase in STAGES:
                    route['trace'][phase].setdefault('continuity_review_channel_task_ids',[])
                    route['trace'][phase]['continuity_review_channel_task_ids'].append(tid)
    for old in legacy:
        tids=sorted({tid for aid,row in actions.items()
          if aid in set(map(str,old.get('actual_event_ids') or []))
          and _canon(old.get('actor_id')) in _actor_ids(row)
          for tid in tasks_by_action.get(aid,[])})
        old['continuity_review_channel_task_ids']=tids
    if feedback_actions:
        result['role_sanction_feedback']['continuity_channel_to_person_action_reverse_index']=dict(reverse_channel)
        for aid,row in feedback_actions.items():
            row['continuity_review_channel_task_ids']=sorted(tasks_by_action.get(aid,[]))
            for person in row.get('person_duty_and_sanction_checks') or []:
                person['continuity_review_channel_task_ids']=sorted(tasks_by_action.get(aid,[]))
    strategy['continuous_behavior_responsibility_channel_tasks']=deepcopy(channel_tasks)
    if 'role_sanction_feedback' in result and result['role_sanction_feedback'].get('actions'):
        for aid,feedback_row in feedback_actions.items():
            for person in feedback_row.get('person_duty_and_sanction_checks') or []:
                person['continuity_liability_link_ids']=sorted(by_action[aid])
        for rows in (result['role_sanction_feedback'].get('sanction_to_person_action_reverse_index') or {}).values():
            for pointer in rows:
                pointer['continuity_liability_link_ids']=sorted(by_action.get(str(pointer.get('action_id')),set()))
        strategy['role_sanction_feedback']=deepcopy(result['role_sanction_feedback'])
    strategy['continuous_behavior_cooperation_and_procedure_review'] = deepcopy(output)
    strategy['continuous_behavior_events_and_exact_role_links'] = deepcopy(list(events.values()))
    stages = _project_case_links(family,actions,events,_written_decision_bodies(case,actions))
    # Cross-instance inheritance goes through the SAME action-level route traces.
    for stage_link in stages:
        stage_id=stage_link['stage_link_id']
        for aid in stage_link['source_action_ids']+stage_link['target_action_ids']:
            actions[aid].setdefault('procedural_stage_continuity_ids',[])
            if stage_id not in actions[aid]['procedural_stage_continuity_ids']:
                actions[aid]['procedural_stage_continuity_ids'].append(stage_id)
            for d in DOMAINS:
                for pid in events[aid]['exact_event_liability_links'][d]:
                    route=paths[pid]
                    route.setdefault('procedural_stage_continuity_ids',[])
                    if stage_id not in route['procedural_stage_continuity_ids']:
                        route['procedural_stage_continuity_ids'].append(stage_id)
                    for phase in STAGES:
                        t=route['trace'][phase]
                        t.setdefault('procedural_stage_continuity_ids',[])
                        if stage_id not in t['procedural_stage_continuity_ids']:
                            t['procedural_stage_continuity_ids'].append(stage_id)
            if aid in feedback_actions:
                feedback_actions[aid]['procedural_stage_continuity_ids']=list(actions[aid]['procedural_stage_continuity_ids'])
    for row in legacy:
        row['procedural_stage_continuity_ids']=sorted({sid for aid,a in actions.items()
           if aid in set(map(str,row.get('actual_event_ids') or []))
           and _canon(row.get('actor_id')) in _actor_ids(a)
           for sid in a.get('procedural_stage_continuity_ids',[])})
    strategy['procedural_instance_and_related_case_inheritance'] = deepcopy(stages)
    # Final and preissue copies are snapshots; always commit after ALL master edits.
    strategy['origin_master_action_ledger']=deepcopy(master)
    if 'preissue_choice_conduction' in result:
        result['preissue_choice_conduction']['origin_master_action_ledger']=deepcopy(master)
    if feedback_actions:strategy['role_sanction_feedback']=deepcopy(result['role_sanction_feedback'])
    result['case_continuity_conduction']={'status':'ACTUAL_EVENT_EXACT_REVERSE_VERIFIED_PENDING_LEGAL_ELEMENTS',
       'events':list(events.values()),'connections':output,'channel_tasks':channel_tasks,'stage_inheritance':stages,
       'same_person_behavior_requires_affirmative_knowledge_and_coordination_inquiry':True,
       'every_connected_event_three_liability_paths_preserved':True,
       'no_new_project_level_liability_routes':True}
    _attach_procedural_effects(result)
    _same_origin_procedure_lifecycle(case,result)
    _load_authority_provider().attach(case,result)
    reverse_verify(result)
    return result


def reverse_verify(result: dict) -> None:
    """Independent reverse audit from strategy, sanctions, exact routes back to acts."""
    _verify_procedural_effects(result)
    _verify_same_origin_procedure(result)
    _load_authority_provider().verify(result)
    net = result['case_continuity_conduction']
    ledger={p['path_id']:p for p in result['responsibility_ledger']}
    master={a['action_id']:a for a in result['origin_master_action_ledger']['actions']}
    # Derive original-action completeness independently of delivered connection
    # snapshots, including otherwise isolated acts with no continuity edge.
    delivered_event_ids=[x['action_id'] for x in net.get('events') or []]
    if len(delivered_event_ids)!=len(master) or set(delivered_event_ids)!=set(master):
        raise AssertionError('canonical human act silently omitted from continuity network')
    if len(ledger)!=len(result['responsibility_ledger']):
        raise AssertionError('duplicate canonical event responsibility path')
    for row in net['events']:
        aid=row['action_id']
        expected={d:sorted(pid for pid,route in ledger.items()
                            if str(route.get('event_id'))==aid and route.get('domain')==d)
                  for d in DOMAINS}
        if any(not expected[d] for d in DOMAINS) or row.get('exact_event_liability_links')!=expected:
            raise AssertionError('reverse event liability discrepancy: human event lost exact three-way responsibility')
    for link in net.get('connections') or []:
        a,b=link['action_ids']
        if a not in master or b not in master or a==b:
            raise AssertionError('continuity relationship detached from human action origin')
        first,second=master[a],master[b]
        if first['case_id']==second['case_id']:
            expected=('SAME_CASE_SHARED_CANONICAL_PERSON' if _actor_ids(first)&_actor_ids(second)
                      else 'DISTINCT_PEOPLE_SAME_CASE_CONTEXT_ONLY' if _actor_ids(first) and _actor_ids(second)
                      else 'SAME_CASE_ACTOR_IDENTITY_NOT_ESTABLISHED')
            if link.get('actor_identity_gate')!=expected:
                raise AssertionError('same-case human actors conflated before responsibility review')
        elif not (_actor_ids(first)&_actor_ids(second)) and link.get('actor_identity_gate')!='IDENTITY_NOT_ESTABLISHED':
            raise AssertionError('cross-case distinct people misrepresented as the same person')
    final=result['strategy_six_questions']
    delivered={x['continuity_link_id']:x for x in final['continuous_behavior_cooperation_and_procedure_review']}
    created={x['continuity_link_id']:x for x in net['connections']}
    if set(delivered)!=set(created):raise AssertionError('generator->strategy continuity lost')
    feedback={a['action_id']:a for a in result.get('role_sanction_feedback',{}).get('actions',[])}
    tasks={x['task_id']:x for x in result['strategy_six_questions'].get('continuous_behavior_responsibility_channel_tasks',[])}
    source_tasks={x['task_id']:x for x in net['channel_tasks']}
    if tasks!=source_tasks:raise AssertionError('criminal/disciplinary/military/organizational channel missing at final')
    reverse_channels=(result.get('role_sanction_feedback') or {}).get('continuity_channel_to_person_action_reverse_index') or {}
    if feedback and {x['task_id'] for rows in reverse_channels.values() for x in rows}!=set(source_tasks):
        raise AssertionError('sanction review channels disappeared at reverse endpoint')
    active_links={x['continuity_link_id']:x for x in net['connections']}
    for task in source_tasks.values():
        if (task.get('actor_identity_gate')!=active_links[task['continuity_link_id']]['actor_identity_gate'] or
            task.get('identity_requires_knowledge_and_coordination_hypothesis_test') is not True or
            task.get('identity_is_not_proof_of_common_intent') is not True):
            raise AssertionError('original actor identity signal was corrupted in duty/sanction review')
        if task['action_id'] in feedback and task['task_id'] not in feedback[task['action_id']].get('continuity_review_channel_task_ids',[]):
            raise AssertionError('old criminal/disciplinary sanction receiver lost action task')
        if set(task['exact_event_liability_path_ids_by_domain'])!=set(DOMAINS):
            raise AssertionError('cross-procedure responsibility terminal lost parallel legal domain')
        for domain,identifiers in task['exact_event_liability_path_ids_by_domain'].items():
            if not identifiers:raise AssertionError('empty duty/penalty exact liability route')
            for pid in identifiers:
                r=ledger.get(pid)
                if r is None or r['domain']!=domain or r['event_id']!=task['action_id']:
                    raise AssertionError('criminal/disciplinary task points at wrong human event')
                if task['task_id'] not in r.get('continuity_review_channel_task_ids',[]):
                    raise AssertionError('criminal/disciplinary task disconnected from canonical liability route')
                for phase in STAGES:
                    if task['task_id'] not in r['trace'][phase].get('continuity_review_channel_task_ids',[]):
                        raise AssertionError('criminal/disciplinary task suppressed at stage '+phase)
    for stage in net.get('stage_inheritance') or []:
        sid=stage['stage_link_id']
        for domain,identifiers in stage['exact_liability_path_ids_by_domain'].items():
            for pid in identifiers:
                route=ledger.get(pid)
                if route is None or route['domain']!=domain or route['event_id'] not in stage['source_action_ids']+stage['target_action_ids']:
                    raise AssertionError('appeal/retrial origin inheritance points to unrelated responsibility event')
                if sid not in route.get('procedural_stage_continuity_ids',[]):
                    raise AssertionError('stage instance link lost at liability ledger')
                if sid not in master[route['event_id']].get('procedural_stage_continuity_ids',[]):
                    raise AssertionError('stage instance link lost at origin act')
                for phase in STAGES:
                    if sid not in route['trace'][phase].get('procedural_stage_continuity_ids',[]):
                        raise AssertionError('stage instance link lost at '+phase)

    legacy=(result.get('role_duty_obligation_audit') or {}).get('duty_ledger') or []
    roles_by_action=defaultdict(list)
    for row in legacy:
        actor=_canon(row.get('actor_id'))
        for aid in set(map(str,row.get('actual_event_ids') or [])):
            if aid in master and actor in _actor_ids(master[aid]):
                roles_by_action[aid].append(row)
    for e in net['events']:
        aid=e['action_id']
        for dom in DOMAINS:
            want=set(e['exact_event_liability_links'][dom])
            actual={pid for pid,p in ledger.items() if p.get('event_id')==aid and p.get('domain')==dom}
            if want!=actual or not want:raise AssertionError('reverse event liability discrepancy: '+aid)
        if aid in feedback and feedback[aid].get('continuity_liability_link_ids') != master[aid].get('continuity_liability_link_ids'):
            raise AssertionError('role sanction feedback dropped connected events')
        for row in roles_by_action[aid]:
            if not set(master[aid].get('continuity_liability_link_ids') or []).issubset(set(row.get('continuity_liability_link_ids') or [])):
                raise AssertionError('legacy duty receiver lost original linked act')
            if not set(x['task_id'] for x in source_tasks.values()
                if x['action_id']==aid).issubset(set(row.get('continuity_review_channel_task_ids') or [])):
                raise AssertionError('old role duty criminal/supervision task receiver lost')
            for d in DOMAINS:
                want=set(e['exact_event_liability_links'][d])
                if not want.issubset(set(row.get('liability_links',{}).get(d) or [])):
                    raise AssertionError('reverse legacy duty event-specific liability missing')
    reverse=defaultdict(set)
    for link in net['connections']:
        for aid in link['action_ids']:reverse[aid].add(link['continuity_link_id'])
        if set(link['exact_liability_path_ids_by_domain']) != set(DOMAINS):
            raise AssertionError('joint context lost mandatory parallel domains')
        for domain, pids in link['exact_liability_path_ids_by_domain'].items():
            for pid in pids:
                route=ledger[pid]
                if route['domain'] != domain or route['event_id'] not in link['action_ids']:
                    raise AssertionError('cross-event path wrongly attributed')
                if link['continuity_link_id'] not in route.get('continuity_link_ids',[]):
                    raise AssertionError('reverse liability receiver lost connection')
                for stage in STAGES:
                    if link['continuity_link_id'] not in route['trace'][stage].get('continuity_link_ids',[]):
                        raise AssertionError('stage '+stage+' suppressed continuous responsibility inquiry')
    for aid,link_ids in reverse.items():
        if set(master[aid].get('continuity_liability_link_ids') or [])!=link_ids:
            raise AssertionError('back propagation from final to original human act failed: '+aid)
    if len(ledger)!=len(result['responsibility_ledger']):
        raise AssertionError('liability route conservation violated')
    schema=Path(__file__).resolve().parents[1]/'schemas/continuity_conduction.schema.json'
    if schema.is_file():
        try:from jsonschema import Draft202012Validator
        except ImportError:pass  # Python assertions above remain authoritative.
        else:
            validator=Draft202012Validator(json.loads(schema.read_text(encoding='utf-8')))
            validator.validate(net)


def _load_authority_provider():
    """Load one official-article registry provider; reuse original action IDs."""
    import sys
    path=Path(__file__).resolve().with_name('authority_universe.py')
    spec=importlib.util.spec_from_file_location('jwz_unified_law_authority_provider',path)
    if spec is None or spec.loader is None:raise ImportError('missing unified source law provider')
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module


def _load_existing_core():
    root=Path(__file__).resolve().parent
    spec=importlib.util.spec_from_file_location('jwz_original_choice_chain_core', root/'choice_chain_core.py')
    if spec is None or spec.loader is None: raise ImportError('missing original one-source controller')
    import sys
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module


def run_unified_case(case:dict,*,allow_source_only_navigation=False)->dict:
    original=_load_existing_core()
    result=original.run_unified_case(case,allow_source_only_navigation=allow_source_only_navigation)
    if result.get("source_only_navigation"):return result
    if 'case_continuity_conduction' not in result:
        # The existing `conduct` producer already delivers legal requests and
        # verified authority callbacks; a second pass has no new source facts.
        conduct(case,result)
    reverse_verify(result)
    original.validate(result)
    return result


def main():
    p=argparse.ArgumentParser(description='One-source actor event role-liability continuity controller')
    p.add_argument('--input',required=True)
    p.add_argument('--output')
    p.add_argument('--full',action='store_true')
    a=p.parse_args()
    result=run_unified_case(json.loads(Path(a.input).read_text(encoding='utf-8')))
    if not a.full:result['original_case_engine']={'summary_only':True,'full_provider_invoked_once':True}
    contents=json.dumps(result,ensure_ascii=False,indent=2,default=str)+'\n'
    if a.output:Path(a.output).write_text(contents,encoding='utf-8')
    else:print(contents)


if __name__=='__main__':main()
