"""Single public strategy controller. Procedure-rights first; liability paths conserved.

Execution: Python. Normative controls: structured English. Authorities: Chinese originals.
The pre-existing interregional adapter and liability engine are providers, invoked once.
No proposed procedural right is a finding that a tribunal will grant it.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RIGHTS_STAGES = ('identity', 'discovery', 'assertion', 'exercise', 'preservation',
                 'offense_defense', 'liability_effect', 'final_output')
TERMINAL = ('RESOLVED', 'CLOSED_LEGAL')
POWER_STAGES = ('intake','power_source','exercise_record','procedural_right','strategy','liability','final_output')

# Concrete claimant requests, not a generic list of things for an AI to research.
# Candidate actions require independent forum-specific authority verification.
CANDIDATES = {
    'service_notice': ('送达及参与权', '请求核查送达凭证、实际知悉日和期限起算；对瑕疵提出异议并请求相应程序救济', '送达异议及程序救济申请', '保障参与、恢复可依法争取的答辩或救济机会'),
    'jurisdiction': ('管辖异议与移送', '依程序身份、阶段及法院权限提出管辖异议、移送或其他适格申请', '管辖异议或移送申请', '依法确定有权受理机关，避免错误受诉阻断实体主张'),
    'evidence': ('举证质证及调查取证', '申请调取原始证据、核查来源及相互矛盾，提出质证与证明命题', '证据调查及质证申请', '固定事实、支撑个人与单位及组织责任'),
    'preservation': ('证据或财产保全', '依据紧急性和受诉机关权限申请保全，列明对象、地点、价值和灭失危险', '保全申请', '防止证据灭失或责任财产流失'),
    'hearing': ('听审辩论与程序参与', '核查依法应当告知及保障的参与、陈述、辩论权，提出具体程序异议及救济', '程序异议及听审申请', '使争议和证据进入依法应审的裁判范围'),
    'recusal': ('回避与公正审理', '针对具体利害关系及法定事由申请回避并保存受理答复', '回避申请', '排除依法应回避人员的程序参与'),
    'appeal': ('上诉或再审救济', '按受诉法域、裁判类型、送达日、程序身份核实救济方式及期限，及时提出适格申请', '上诉状或再审申请书', '依法争取撤销、变更或重新审查不利裁判'),
    'criminal_complaint': ('刑事控告及受理救济', '提交具体行为、主体、时序和证明材料，要求依法审查受理、处理及不立案救济', '刑事控告书及证据目录', '推动个人刑责审查并保全民事单位及组织责任'),
    'execution': ('执行异议与财产保障', '核查执行身份、执行行为及法定救济，依法提出异议或保全责任财产', '执行异议或相关申请', '保障实体请求及生效裁判实现'),
    'case_access': ('程序身份、职权及卷宗核验', '向有权机关核实案件受理、本人程序身份、已作决定及送达记录；据此提出适格具体请求', '程序事项查询及权利主张书', '锁定受理机关、程序入口与可争取救济'),
}
ALIASES = {
    'service': 'service_notice', 'notice': 'service_notice', '送达': 'service_notice', '通知': 'service_notice',
    'venue': 'jurisdiction', '管辖': 'jurisdiction', '调取': 'evidence', '质证': 'evidence', '证据': 'evidence',
    '保全': 'preservation', '参与': 'hearing', '听证': 'hearing', '开庭': 'hearing',
    '回避': 'recusal', '申诉': 'appeal', '上诉': 'appeal', '再审': 'appeal',
    '控告': 'criminal_complaint', '立案': 'criminal_complaint', '执行': 'execution',
}
LINKED_RIGHTS = {'service_notice': ('hearing', 'evidence'), 'appeal': ('service_notice', 'evidence'),
                 'criminal_complaint': ('evidence', 'preservation'),
                 'jurisdiction': ('hearing',), 'execution': ('preservation',)}
ROLE_DEFAULTS = {
    '刑事控告人': 'criminal_complaint', '控告人': 'criminal_complaint',
    '举报人': 'criminal_complaint', '申诉人': 'appeal', '上诉人': 'appeal',
    '申请执行人': 'execution', '被执行人': 'execution',
    '原告': 'evidence', '申请人': 'evidence', '被告': 'hearing',
    '犯罪嫌疑人': 'hearing', '辩护人': 'evidence', '被害人': 'evidence',
}


def _load(name: str, file: Path):
    spec = importlib.util.spec_from_file_location(name, file)
    if not spec or not spec.loader:
        raise FileNotFoundError(str(file))
    import sys
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _as_list(raw: Any) -> list:
    if raw is None:
        return []
    return raw if isinstance(raw, list) else [raw]


def _scope(case: dict) -> dict:
    role = case.get('procedural_identity') or case.get('litigation_role') or case.get('procedural_role') or case.get('party_role') or ''
    phase = case.get('case_stage') or case.get('procedural_status') or ''
    forum = case.get('actual_forum') or case.get('forum') or case.get('jurisdiction') or ''
    proceeding = case.get('proceeding_type') or case.get('case_type') or ''
    return {'role': str(role), 'phase': str(phase), 'forum': str(forum),
            'proceeding': str(proceeding), 'goal': case.get('claim') or case.get('protected_goal') or case.get('question') or case.get('raw_question')}


def _kind(value: str) -> str:
    low = str(value).strip().lower()
    if low in CANDIDATES:
        return low
    if low in ALIASES:
        return ALIASES[low]
    for alias, kind in ALIASES.items():
        if alias in low:
            return kind
    return ''


def _issues(case: dict, scope: dict, regional: list[dict]) -> list[dict]:
    issues, seen = [], set()
    def push(row: dict) -> None:
        key = str(row['issue_id'])
        if key in seen:
            raise ValueError('duplicate procedural issue identifier: ' + key)
        seen.add(key)
        issues.append(row)
    for index, raw in enumerate(_as_list(case.get('procedural_issues'))):
        item = {'kind': raw} if isinstance(raw, str) else raw
        if not isinstance(item, dict):
            raise ValueError('procedural_issues must contain strings or objects')
        code = _kind(item.get('kind') or item.get('type') or item.get('issue') or '')
        if not code:
            # Unknown issues are never discarded; retain user wording as a rights candidate.
            code = 'case_access'
        push({'issue_id': str(item.get('id') or f'ISSUE_{index+1}'), 'kind': code,
              'original_issue': deepcopy(item), 'evidence_refs': _as_list(item.get('evidence_refs')),
              'event_ids': _as_list(item.get('event_ids') or item.get('event_id')),
              'source': 'user_procedural_issues'})
    # Explicit event kind can open a right; don't infer procedural violations from ordinary words in an evidence narrative.
    for index, event in enumerate(_as_list(case.get('events'))):
        if not isinstance(event, dict) or not (event.get('procedural_issue') or event.get('procedure_right_trigger')):
            continue
        code = _kind(event.get('procedural_issue') or event.get('procedure_right_trigger')) or 'case_access'
        push({'issue_id': f'EVENT_{event.get("id") or index}', 'kind': code,
              'original_issue': {'procedural_event': deepcopy(event)},
              'evidence_refs': _as_list(event.get('evidence_refs')),
              'event_ids': [str(event.get('id') or f'UNIDENTIFIED_EVENT_{index}')],
              'source': 'event_trigger'})
    for index, right in enumerate(regional):
        if not isinstance(right, dict):
            continue
        push({'issue_id': f'INTERREGIONAL_{index+1}', 'kind': _kind(right.get('key') or right.get('right_id') or '') or 'case_access',
              'original_issue': {'regional_right': deepcopy(right)},
              'evidence_refs': _as_list(right.get('evidence_refs')),
              'event_ids': [], 'source': 'conditional_interregional_candidate'})
    # Expand lawful candidate opportunities rather than narrowing to the first named issue.
    # Secondary candidates are hypotheses for legal eligibility, never vested entitlements.
    for initial in list(issues):
        if initial['kind'] == 'preservation' and not (case.get('risk_of_loss') or initial['original_issue'].get('risk_of_loss')):
            continue
        for kind in LINKED_RIGHTS.get(initial['kind'], ()):
            generated_id = initial['issue_id'] + '_CONNECTED_' + kind
            if generated_id in seen:
                continue
            push({'issue_id': generated_id, 'kind': kind, 'original_issue': {'derived_from': initial['issue_id']},
                  'event_ids': list(initial['event_ids']), 'evidence_refs': list(initial['evidence_refs']),
                  'source': 'linked_procedural_opportunity_not_yet_verified'})
    if not issues:
        role = scope['role']
        fallback = next((kind for key, kind in ROLE_DEFAULTS.items() if key in role), 'case_access')
        push({'issue_id': 'PROACTIVE_RIGHTS_INTAKE', 'kind': fallback,
              'original_issue': {'role': role, 'phase': scope['phase']}, 'event_ids': [],
              'evidence_refs': [], 'source': 'role_first_discovery'})
    return issues



def _public_power_acts(case: dict) -> list[dict]:
    """Intake public acts without converting suspicions or job titles into legal findings."""
    result, seen = [], set()
    for key in ('public_power_acts', 'original_official_conduct_records'):
        for index, raw in enumerate(_as_list(case.get(key))):
            if not isinstance(raw, dict):
                raise ValueError(key+' must contain structured objects')
            ident = str(raw.get('act_id') or raw.get('record_id') or raw.get('id') or f'{key}_{index+1}')
            if ident in seen:
                raise ValueError('duplicate public power act id: '+ident)
            seen.add(ident)
            refs = _as_list(raw.get('evidence_refs') or raw.get('record_refs'))
            if raw.get('record_id') and str(raw['record_id']) not in [str(v) for v in refs]:
                refs.append(str(raw['record_id']))
            result.append({'act_id': ident, 'source_kind': key, 'raw': deepcopy(raw),
                           'event_ids': [str(v) for v in _as_list(raw.get('event_ids') or raw.get('event_id')) if v],
                           'evidence_refs': [str(v) for v in refs if v]})
    return result


def _public_issues(working: dict, case: dict) -> dict:
    """Open a durable claimant right for each alleged public-power event before providers run."""
    items = _as_list(working.get('procedural_issues'))
    registered = {str(x.get('id')) for x in items if isinstance(x, dict)}
    for row in _public_power_acts(case):
        ident = 'POWER_'+row['act_id']
        if ident in registered:
            raise ValueError('public-power rights key collision: '+ident)
        raw = row['raw']
        name = str(raw.get('agency') or raw.get('institution') or raw.get('actor_id') or '有关机关')
        request = ('核验'+name+'相关行为的法定职权、授权范围、履职程序及原始记录；'
                   '据已查事实提出程序异议、调查取证及相应救济，保留实体与组织归责')
        items.append({'id':ident, 'kind':raw.get('affected_right') or raw.get('procedural_issue') or 'case_access',
            'event_ids':row['event_ids'], 'evidence_refs':row['evidence_refs'],
            'claimant_request':raw.get('claimant_request') or request,
            'document':raw.get('filing_document') or '法定职权及实际程序核查与权利救济申请',
            'target':raw.get('competent_recipient') or '依法有权处理机关（按程序及法定权限核定）',
            'original_records_to_locate':_as_list(raw.get('original_records_to_locate')) or
                ['原决定、审批与职权依据','庭审或执法记录及送达签收','相关申请与处理回执'],
            'intended_legal_effect':raw.get('desired_effect') or '依法纠正违法程序并保持独立实体归责请求',
            'adversarial_use':'要求证明具体授权、职权期间、程序步骤及实际行权机会；原始记录与结论矛盾的，主张法定救济',
            'preservation_step':'保全原始决定文书、日志、录音录像、送达和签收及电子元数据'})
        registered.add(ident)
    working['procedural_issues']=items
    return working


def _public_power_audit(case: dict, result: dict, rights: list[dict]) -> tuple[dict,dict,dict]:
    """Power > duty > act > original record > claimant right > procedural leverage > liability.

    Objective procedural acts and responsibility paths have distinct legal tests.
    State control of information/decisions is a candidate real-world constraint,
    never evidence that a specific person or institution violated law.
    """
    from collections import defaultdict
    acts=_public_power_acts(case)
    paths={x['path_id'] for x in result['responsibility_ledger']}
    known_events={str(x['event_id']) for x in result.get('event_chronology') or []}
    right_index={r['issue_id']:r for r in rights}
    record_ids={str(x.get('record_id')) for part in ('original_procedure_records','original_evidence_records','original_official_conduct_records')
        for x in _as_list(case.get(part)) if isinstance(x,dict) and x.get('record_id')}
    document_ids={str(x.get('doc_id')) for x in _as_list(case.get('documents')) if isinstance(x,dict) and x.get('doc_id')}
    records=[]
    for row in acts:
        raw=row['raw']; aid=row['act_id']; eventids=row['event_ids']
        if any(e not in known_events for e in eventids):
            raise ValueError('public-power act linked to unknown event: '+aid)
        rid='POWER_'+aid
        if rid not in right_index:
            raise AssertionError('public-power finding lost claimant right: '+aid)
        right=right_index[rid]
        authority=raw.get('authority') or raw.get('legal_authority') or {}
        if not isinstance(authority,dict):raise ValueError('authority must be a structured object')
        citation_fields=('article','original_text','official_source','effective_version','applicability_reason')
        source_present=all(authority.get(k) for k in citation_fields)
        # Input describing a rule is not an independent finding of its applicability.
        state='CANDIDATE_SOURCE_REQUIRES_ACTUAL_APPLICATION' if source_present else 'SPECIFIC_LAW_PENDING'
        used=[str(x) for x in row['evidence_refs']]
        trace={stage:{'state':'PENDING','included':True} for stage in POWER_STAGES}
        trace['intake'].update({'actor_id':raw.get('actor_id'),'agency':raw.get('agency') or raw.get('institution'),
                                 'occurrence_time':raw.get('occurred_at') or raw.get('time')})
        trace['power_source'].update({'status':state,'article':authority.get('article')})
        trace['exercise_record'].update({'source_refs':used,'event_ids':eventids})
        trace['procedural_right'].update({'right_ids':[right['right_id']]})
        trace['strategy'].update({'request':right['claimant_request'],'recipient':right['target'],
                                 'document':right['document']})
        trace['liability'].update({'path_ids':list(right['linked_liability_path_ids'])})
        trace['final_output'].update({'retained':True,'status':'CLAIMANT_ACTION_PENDING'})
        records.append({'act_id':aid,'public_role':raw.get('official_role') or raw.get('institution_type') or 'POSITION_PENDING',
            'actor_id':raw.get('actor_id'),'agency':raw.get('agency') or raw.get('institution'),
            'actual_action':raw.get('action') or raw.get('description'),
            'occurrence_time':raw.get('occurred_at') or raw.get('time'), 'event_ids':eventids,
            'evidence_refs':used,'source_identified':[s for s in used if s in record_ids|document_ids],
            'source_pending':[s for s in used if s not in record_ids|document_ids],
            'duty_candidates':_as_list(raw.get('statutory_duties')),
            'power_source':{'status':state, 'proposed_article':authority.get('article'),
                 'original_text':authority.get('original_text'), 'official_source':authority.get('official_source'),
                 'effective_version':authority.get('effective_version'),
                 'applicability_reason':authority.get('applicability_reason')},
            'allegations_not_findings':_as_list(raw.get('allegations')),
            'opportunity_to_exercise_right':raw.get('actual_opportunity'),
            'right_ids':[right['right_id']], 'candidate_lawful_request':right['claimant_request'],
            'competent_recipient':right['target'], 'instrument':right['document'],
            'requested_effect':right['desired_legal_effect'],
            'liability_path_ids':list(right['linked_liability_path_ids']),
            'trace':trace,'not_a_criminal_finding':True})
    pipeline={stage:{r['act_id']:r['trace'][stage]['state'] for r in records} for stage in POWER_STAGES}
    matrix={'status':'CASE_SPECIFIC_POWER_AUDIT' if records else 'NO_PUBLIC_ACTS_RECORDED',
        'constitutional_policy':'Public powers require a competent source; exercise requires law and primary records.',
        'public_private_equality':'Article 11 and Article 13 rights must not be erased by economic-sector status.',
        'power_source_is_not_legal_exercise':True,'judgment_is_not_procedural_self_proof':True,
        'records':records,'source_needed':sum(r['power_source']['status']=='SPECIFIC_LAW_PENDING' for r in records),
        'conservation':{'passed':True,'opened':len(acts),'delivered':len(records)}}
    constraints=deepcopy(case.get('power_asymmetry') or case.get('real_world_constraints') or {})
    if constraints and not isinstance(constraints,dict): raise ValueError('power_asymmetry must be object')
    leverage=[{'act_id':r['act_id'], 'right_ids':r['right_ids'],
        'direct_procedure_request':r['candidate_lawful_request'],
        'primary_recipient':r['competent_recipient'], 'instrument':r['instrument'],
        'parallel_competence_check':'依法核验检察监督、监察监督、上级机关复核等是否对该具体事项有权处理；不替代原程序救济',
        'record_preservation':'保存职权依据、原始笔录、决定审批、通知送达、办结记录及后补文书形成时间',
        'substantive_liability_paths':r['liability_path_ids'],
        'status':'CANDIDATE_NOT_FILED'} for r in records]
    strategy={'real_world_constraints':constraints, 'constraints_status': 'CASE_FACTS_REQUIRE_VERIFICATION' if constraints else 'NOT_ASSUMED',
        'legal_equal_protection_not_same_as_resource_parity':True,
        'sequence':['position_and_goal','identify_power_holder_and_legal_source','original_act_and_record',
                    'right_actually_exercisable','claimant_first_legal_request','competent_external_supervision_if_available',
                    'parallel_liability_preserved','verify_actual_effect'],
        'procedural_breakthroughs':leverage, 'external_supervision_not_mandatory_prerequisite':True,
        'prohibited_shortcuts':['infer_illegality_from_state_actor','infer_disadvantage_from_private_status',
            'assume_supervisory_agency_has_jurisdiction','replace_original_relief_with_a_complaint',
            'assume_crime_from_procedural_anomaly']}
    return matrix,pipeline,strategy

def _records(case: dict, scope: dict, issues: list[dict], liability: dict) -> list[dict]:
    paths = liability['responsibility_ledger']
    path_ids = [r['path_id'] for r in paths]
    lawful = case.get('verified_procedural_authorities') or {}
    if not isinstance(lawful, dict):
        raise ValueError('verified_procedural_authorities must be object')
    actions = case.get('procedural_actions') or {}
    if not isinstance(actions, dict):
        raise ValueError('procedural_actions must be object')
    source_roots = {str(doc.get('doc_id')): str(doc.get('source_root') or doc.get('doc_id'))
                    for doc in case.get('documents', []) if isinstance(doc, dict) and doc.get('doc_id')}
    results = []
    for issue in issues:
        code, iid = issue['kind'], issue['issue_id']
        name, request, document, legal_effect = CANDIDATES[code]
        origin = issue['original_issue']
        regional = origin.get('regional_right') or {}
        if regional:
            request = regional.get('claimant_request_first') or request
            legal_effect = regional.get('legal_effect_to_seek') or legal_effect
        custom = origin if not origin.get('regional_right') else {}
        request = custom.get('claimant_request') or request
        document = custom.get('document') or document
        legal_effect = custom.get('intended_legal_effect') or legal_effect
        target = custom.get('target') or case.get('competent_authority') or scope['forum'] or '依法有权受理机关（待核）'
        ver = lawful.get(iid) or lawful.get(code) or {}
        if not isinstance(ver, dict):
            raise ValueError('authority entry must be an object')
        mandatory_authority = ('original_text', 'official_source', 'effective_version', 'applicability_reason')
        verified_inputs = all(ver.get(k) for k in mandatory_authority)
        act = actions.get(iid) or {}
        if not isinstance(act, dict):
            raise ValueError('procedural action entry must be an object')
        state = act.get('state') or 'PROPOSED'
        if state not in ('PROPOSED', 'ACTION_READY', 'ASSERTED', 'EXERCISED', 'PRESERVED', 'RESOLVED', 'CLOSED_LEGAL'):
            raise ValueError('unsupported procedural right state: ' + str(state))
        if state in ('ASSERTED', 'EXERCISED', 'PRESERVED', 'RESOLVED') and not act.get('receipt'):
            raise ValueError('claim of completed procedural action requires receipt')
        if state == 'RESOLVED' and not (act.get('verified_result') and act.get('result_ref')):
            raise ValueError('procedural right resolution requires verified result and result_ref')
        if state == 'CLOSED_LEGAL' and not (act.get('verified_legal_exclusion') and verified_inputs and act.get('reason') and act.get('evidence_refs')):
            raise ValueError('procedural right exclusion needs checked legal and evidence basis')
        if not request.strip() or not document.strip() or not target.strip() or not legal_effect.strip():
            raise ValueError('concrete procedural request/document/target/effect required')
        # Prefer event-exact neural conduction. Unbound rights remain explicitly
        # case-wide candidates; they do not prove every actor/event's liability.
        given_links = custom.get('linked_liability_path_ids')
        event_refs = {str(e) for e in issue['event_ids'] if e is not None}
        path_events = {str(row['event_id']) for row in paths if row.get('event_id') is not None}
        if event_refs and path_events and not event_refs <= path_events:
            raise ValueError('procedural right linked to unknown event: ' + iid)
        exact = ([row['path_id'] for row in paths if str(row.get('event_id')) in event_refs]
                 if event_refs and path_events else path_ids)
        links = list(given_links) if given_links is not None else exact
        if not links or any(pid not in path_ids for pid in links):
            raise ValueError('procedural right refers to missing liability path')
        if event_refs and path_events and any(pid not in exact for pid in links):
            raise ValueError('procedural right points beyond its evidenced event: ' + iid)
        right_id = json.dumps(['RIGHT', iid, code], ensure_ascii=False, separators=(',', ':'))
        trace = {stage: {'state': state, 'included': True} for stage in RIGHTS_STAGES}
        trace['identity'].update(scope)
        trace['discovery']['source'] = issue['source']
        trace['assertion']['request'] = request
        trace['exercise']['document'] = document
        trace['preservation']['measure'] = custom.get('preservation_step') or '保留原文、送达记录、提交回执及期限计算证据'
        trace['offense_defense']['adversarial_use'] = custom.get('adversarial_use') or '提出权利主张，针对不利程序决定审查异议与合法救济'
        trace['liability_effect']['linked_liability_path_ids'] = links
        results.append({'right_id': right_id, 'issue_id': iid, 'kind': code, 'title': name,
            'procedural_identity': deepcopy(scope), 'event_ids': issue['event_ids'],
            'evidence_refs': [str(v) for v in issue['evidence_refs']],
            'evidence_audit': {'source_roots_by_use': {str(ref): source_roots.get(str(ref), str(ref))
                                                for ref in issue['evidence_refs']},
                'independent_root_count': len({source_roots.get(str(ref), str(ref)) for ref in issue['evidence_refs']}),
                'same_root_multiple_uses_not_independent_proof': True},
            'claimant_request': request, 'target': target, 'document': document,
            'eligibility_conditions': deepcopy(regional.get('conditions_to_verify') or custom.get('eligibility_conditions') or []),
            'regional_candidate': deepcopy(regional) if regional else None,
            'original_records_to_locate': deepcopy(regional.get('original_records_to_locate') or custom.get('original_records_to_locate') or []),
            'preserve': trace['preservation']['measure'], 'procedural_attack_defense': trace['offense_defense']['adversarial_use'],
            'desired_legal_effect': legal_effect, 'linked_liability_path_ids': links,
            'liability_link_scope': 'EVENT_EXACT' if event_refs and path_events else 'CASE_WIDE_PENDING_FACT_BINDING',
            'deadline': custom.get('deadline') or act.get('deadline'),
            'deadline_check': '核实本程序适用法域、文书送达日、法定期限及可申请救济',
            'normative_candidate': deepcopy(regional.get('normative_candidate') or custom.get('normative_candidate')),
            'original_authority_locator': regional.get('official_source') or ver.get('official_source'),
            'authority': {'status': 'SOURCE_INPUT_PRESENT_VERIFY_APPLICABILITY' if verified_inputs else 'ORIGINAL_AUTHORITY_PENDING',
                          'original_text': ver.get('original_text'), 'official_source': ver.get('official_source'),
                          'effective_version': ver.get('effective_version'), 'applicability_reason': ver.get('applicability_reason')},
            'state': state, 'action_result': deepcopy(act), 'trace': trace,
            'legal_conclusion': None if not verified_inputs else 'requires_independent_application_to_facts'})
    return results



def _conduct_neural_conduction(result: dict, rights: list[dict]) -> dict:
    """One proof-to-action graph. No second legal engine; fail closed on dropped IDs.

    Mutates only trace references in the existing canonical liability ledger.
    Neither an opened route nor a submitted allegation establishes legal liability.
    """
    rows = result['responsibility_ledger']
    route_map = {r['path_id']: r for r in rows}
    if len(route_map) != len(rows):
        raise AssertionError('duplicate responsibility route in canonical ledger')
    expected_routes=set(route_map)
    for stage in ('intake','fact_network','liability','strategy','final_output'):
        if set(result['responsibility_pipeline'].get(stage, {})) != expected_routes:
            raise AssertionError('liability domain disappeared or extra path emerged at '+stage)
    final_path_requests={r.get('path_id') for r in result['strategy_six_questions'].get(
        'action_owner_target_document_deadline_status', []) if r.get('path_id')}
    if final_path_requests != expected_routes:
        raise AssertionError('responsibility route missing final strategy action')
    required_domains = {'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'}
    event_to_domains = {}
    for route in rows:
        eid = str(route.get('event_id', 'UNBOUND'))
        event_to_domains.setdefault(eid, set()).add(route['domain'])
        if route.get('state') in ('RESOLVED','CLOSED_LEGAL'):
            basis=route.get('terminal_basis') or {}
            if route['state']=='RESOLVED' and not all(basis.get(k) for k in ('result_verified','verified_result','source_ref')):
                raise AssertionError('terminal liability result lacks verified source')
            if route['state']=='CLOSED_LEGAL' and not all(basis.get(k) for k in ('authority_verified','legal_reason','authority_source','authority_version','reason_evidence_refs')):
                raise AssertionError('terminal liability exclusion lacks legal proof')
        for stage in ('intake','fact_network','liability','strategy','final_output'):
            if route['path_id'] not in result['responsibility_pipeline'].get(stage, {}):
                raise AssertionError('lost liability route at '+stage)
            if not route.get('trace',{}).get(stage,{}).get('state'):
                raise AssertionError('liability trace absent at '+stage)
    if any(not required_domains <= domains for domains in event_to_domains.values()):
        raise AssertionError('shared event missing mandatory criminal-civil-organizational branch')

    rights_by_id = {r['right_id']: r for r in rights}
    if len(rights_by_id) != len(rights):
        raise AssertionError('duplicate procedural right')
    strategy = result['strategy_six_questions']
    actions_by_right = {r.get('right_id') for r in strategy.get('action_owner_target_document_deadline_status', []) if r.get('right_id')}
    strategy_rights = {r.get('right_id') for r in strategy.get('rights_to_preserve', [])}
    offense = {r.get('right_id') for r in result.get('lawful_litigation_offense_defense', [])}
    realized = result.get('substantive_realization', {}).get('rights_linked', {})
    for rid, right in rights_by_id.items():
        if rid not in actions_by_right or rid not in strategy_rights or rid not in offense or rid not in realized:
            raise AssertionError('right lost before claimant final strategy: '+rid)
        if set(realized[rid]) != set(right['linked_liability_path_ids']):
            raise AssertionError('substantive legal-effect transmission differs: '+rid)
        if not all(right.get(k) for k in ('claimant_request','target','document','desired_legal_effect')):
            raise AssertionError('right missing actionable claimant petition: '+rid)
        for pid in right['linked_liability_path_ids']:
            if pid not in route_map:
                raise AssertionError('right linked to nonexistent liability route: '+rid)
            route = route_map[pid]
            route.setdefault('procedural_right_refs', [])
            if rid not in route['procedural_right_refs']:
                route['procedural_right_refs'].append(rid)
            for stage in ('liability','strategy','final_output'):
                refs = route['trace'][stage].setdefault('procedural_right_ids', [])
                if rid not in refs:
                    refs.append(rid)

    operators = (result.get('role_duty_obligation_audit') or {}).get('duty_ledger', [])
    handoff = result.get('role_duty_handoff_audit') or {}
    if handoff.get('operators_started',0) and len(operators) != handoff['operators_started']:
        raise AssertionError('role duty operator lost before claimant entry')
    if handoff.get('all_exact_event_links_transmitted') is False:
        raise AssertionError('role duty provider reported broken path')
    role_actions = {x['operator_id'] for x in result.get('role_duty_claimant_actions', [])}
    role_strategy = {x['operator_id'] for x in strategy.get('role_duty_claimant_rights_first', [])}
    operator_ids = set()
    operator_route_bindings = 0
    for op in operators:
        oid=op['operator_id']
        if oid in operator_ids or oid not in role_actions or oid not in role_strategy:
            raise AssertionError('role duty obligation lost, repeated or not actionable: '+oid)
        operator_ids.add(oid)
        if set(op['liability_links']) != required_domains:
            raise AssertionError('role duty no longer preserves three parallel branches')
        for domain, pids in op['liability_links'].items():
            for pid in pids:
                route = route_map.get(pid)
                if not route or route['domain'] != domain:
                    raise AssertionError('role duty linked to absent/mismatched liability domain')
                if oid not in route.get('role_duty_operator_refs', []):
                    raise AssertionError('role duty lost at liability ledger')
                for stage in ('liability','strategy','final_output'):
                    if oid not in route['trace'][stage].get('role_duty_operator_ids', []):
                        raise AssertionError('role duty lost at '+stage)
                operator_route_bindings+=1

    foreign = result.get('foreign_litigation') or {}
    regional = foreign.get('claimant_procedural_rights_first') or []
    regional_action = strategy.get('interregional_procedural_action_items') or []
    if len(regional) != len(regional_action):
        raise AssertionError('interregional right lost before strategy')
    if regional and ({(str(x.get('actor_id')),str(x.get('claimant_request_first'))) for x in regional} !=
                     {(str(x.get('actor_id')),str(x.get('claimant_request'))) for x in regional_action}):
        raise AssertionError('interregional candidate request changed before strategy')
    power_ids = {r['act_id'] for r in result['public_power_authority_audit']['records']}
    power_claims = {r['act_id'] for r in strategy.get('power_authority_audit', [])}
    if power_ids != power_claims:
        raise AssertionError('public power record lost before strategy')
    actor_network=result['independent_procedural_audit'].get('actor_procedure_network') or {}
    actor_delivery=result.get('actor_procedural_conduction') or {}
    net_nodes={n['node_id'] for n in actor_network.get('nodes') or []}
    if set(actor_delivery.get('node_ids') or [])!=net_nodes:
        raise AssertionError('original procedural actor events lost at core intake')
    for stage,stage_nodes in (actor_delivery.get('stage_ids') or {}).items():
        if set(stage_nodes)!=net_nodes:
            raise AssertionError('actor behavior route lost at '+stage)
    actor_rows=strategy.get('actor_continuity_offense_defense') or []
    types={'ACTOR_LINKED_ADVERSARIAL_PROCEDURE_CHAIN','PERSON_CROSS_ISSUE_PROCEDURAL_CONTINUITY',
           'RESTRICTIVE_PROCEDURE_ACTOR_UNIDENTIFIED',
           'CROSS_CASE_SHARED_ACTOR_PROCEDURAL_SELECTION','COMMON_ORIGIN_MULTICASE_FOUNDATION_REVIEW',
        'FIRST_INSTANCE_FOUNDATION_MISSING','PROFESSIONAL_INTENT_PRIORITY_INQUIRY',
        'POSSIBLE_COORDINATED_OFFICIAL_PROTECTION_INQUIRY',
        'APPEAL_SERVICE_PRECONDITION_NOT_ESTABLISHED','CROSS_CASE_AGENCY_SCOPE_LEAKAGE',
        'PROCEDURAL_OBJECTION_UNRESOLVED_AT_DISPOSITION',
        'REVIEW_PROMISED_BUT_TERMINATED_WITHOUT_VERIFIED_REVIEW',
        'INVESTIGATION_REQUEST_TERMINATED_WITH_APPEAL',
        'CROSS_CASE_DISPUTED_FACT_FROZEN_BY_PROCEDURAL_TERMINATION'}
    expected_actor_findings=[f for f in result['independent_procedural_audit']['findings']
                             if f['finding_type'] in types]
    if len(actor_rows)!=len(expected_actor_findings):
        raise AssertionError('actor continuity finding removed before claimant attack')
    for attack in actor_rows:
        if not attack['claimant_procedural_right_ids'] or not attack['claimant_requests']:
            raise AssertionError('behavior sequence failed to reach concrete claimant requests')
        if set(attack['claimant_procedural_right_ids'])-set(rights_by_id):
            raise AssertionError('actor choice references a lost right')
        if set(attack['linked_responsibility_path_ids'])-expected_routes:
            raise AssertionError('actor conduct lost liability links')
    foundation = result['independent_procedural_audit']['findings']
    if len(foundation) != result['procedural_foundation_handoff']['rights_opened_from_audit']:
        raise AssertionError('original procedure finding lost before rights')
    if not result['litigation_objective']['original_goal_preserved']:
        raise AssertionError('protected litigation goal changed')
    return {'passed': True, 'source_of_truth': 'single_canonical_liability_ledger',
            'shared_events': len(event_to_domains), 'liability_paths': len(rows),
            'procedural_rights': len(rights), 'right_to_liability_links': sum(len(r['linked_liability_path_ids']) for r in rights),
            'occupational_duty_operators': len(operators), 'operator_to_liability_links': operator_route_bindings,
            'public_power_acts': len(power_ids), 'original_procedural_findings': len(foundation),
            'actor_procedural_events': len(net_nodes), 'actor_continuity_attacks':len(actor_rows),
            'interregional_rights': len(regional), 'violations': [],
            'all_terminal_states_require_source_gates': True,
            'claimant_goal_never_rewritten': True,
            'one_shared_fact_network': True}


def _validate(result: dict) -> None:
    network=(result.get('independent_procedural_audit') or {}).get('actor_procedure_network')
    delivery=result.get('actor_procedural_conduction') or {}
    if not network or not delivery.get('every_original_node_to_final_strategy'):
        raise AssertionError('actual actor conduct sequence was not delivered')
    if not network.get('every_node_in_each_stage'):
        raise AssertionError('actor behavior stage chain failed')
    strategy_actor=result.get('strategy_six_questions') or {}
    if strategy_actor.get('actor_procedure_event_ledger')!=network.get('nodes'):
        raise AssertionError('actor original procedural node was removed or changed in final strategy')
    if strategy_actor.get('named_actor_continuity')!=network.get('actor_timelines'):
        raise AssertionError('actor personal chronology was removed or changed')
    if strategy_actor.get('actor_procedure_choice_matrix')!=network.get('competing_choice_matrix'):
        raise AssertionError('actor/opposing procedural choices changed in final strategy')
    if strategy_actor.get('cross_case_choice_matrix')!=network.get('cross_case_choice_matrix'):
        raise AssertionError('cross-case opposing procedural choices disappeared')
    if strategy_actor.get('cross_case_actor_continuity')!=network.get('cross_case_person_patterns'):
        raise AssertionError('cross-case human continuity disappeared')
    if strategy_actor.get('professional_intent_priority_audit')!=network.get('professional_intent_priority'):
        raise AssertionError('professional knowledge or intent inquiry vanished before final claims')
    if strategy_actor.get('origin_trial_records_required')!=(result.get('independent_procedural_audit') or {}).get('origin_docket_foundation_gaps'):
        raise AssertionError('origin trial dossier was excluded from four-case audit')
    if strategy_actor.get('case_family_and_foundation_first')!=result.get('case_family_network'):
        raise AssertionError('common-origin project vanished before litigation action')
    if strategy_actor.get('court_organization_and_authority_first')!=result.get('independent_court_institutional_foundation'):
        raise AssertionError('judicial organization/legal authority review was suppressed')
    if not result['independent_court_institutional_foundation'].get('review_first'):
        raise AssertionError('court foundation was not run first')
    if not isinstance(result['independent_court_institutional_foundation'].get('actor_power_catalog'),list):
        raise AssertionError('police/prosecutorate/court/government job-based norm routing absent')
    seen_actor_office={(v['actor_id'],v['institution_class']) for v in result['independent_court_institutional_foundation']['actor_power_catalog']}
    if len(seen_actor_office)!=len(result['independent_court_institutional_foundation']['actor_power_catalog']):
        raise AssertionError('duplicated person/office authority node')
    case_ids=result.get('case_family_network',{}).get('case_ids') or []
    if len(case_ids)>1:
        found_cases={m['case_id'] for m in result['independent_court_institutional_foundation']['nodes']}
        if set(result.get('case_family_network',{}).get('all_linked_case_ids') or case_ids)!=found_cases:
            raise AssertionError('linked proceeding excluded from organizational audit')
        required={'CROSS_CASE_SHARED_ACTOR_PROCEDURAL_SELECTION','COMMON_ORIGIN_MULTICASE_FOUNDATION_REVIEW',
        'FIRST_INSTANCE_FOUNDATION_MISSING','PROFESSIONAL_INTENT_PRIORITY_INQUIRY',
        'POSSIBLE_COORDINATED_OFFICIAL_PROTECTION_INQUIRY',
        'APPEAL_SERVICE_PRECONDITION_NOT_ESTABLISHED','CROSS_CASE_AGENCY_SCOPE_LEAKAGE',
        'PROCEDURAL_OBJECTION_UNRESOLVED_AT_DISPOSITION',
        'REVIEW_PROMISED_BUT_TERMINATED_WITHOUT_VERIFIED_REVIEW',
        'INVESTIGATION_REQUEST_TERMINATED_WITH_APPEAL',
        'CROSS_CASE_DISPUTED_FACT_FROZEN_BY_PROCEDURAL_TERMINATION'}
        findings=result['independent_procedural_audit']['findings']
        if not any(x['finding_type']=='COMMON_ORIGIN_MULTICASE_FOUNDATION_REVIEW' for x in findings):
            raise AssertionError('related transaction did not open a litigation challenge')
        preserved={x['finding_type'] for x in strategy_actor.get('actor_continuity_offense_defense') or []}
        if 'COMMON_ORIGIN_MULTICASE_FOUNDATION_REVIEW' not in preserved:
            raise AssertionError('project foundation review omitted from concrete claimant requests')
    if set(delivery.get('node_ids') or [])!={n['node_id'] for n in network.get('nodes',[])}:
        raise AssertionError('actor procedural node disappeared from pipeline')
    if set(delivery.get('stage_ids',{}))!=set(network.get('pipeline',{})):
        raise AssertionError('actor procedure pipeline stage missing')
    canonical_node_ids={n['node_id'] for n in network.get('nodes',[])}
    if len(canonical_node_ids)!=len(network.get('nodes',[])):
        raise AssertionError('duplicate actor original-record identity')
    for stage, entries in network.get('pipeline',{}).items():
        if set(entries)!=canonical_node_ids or delivery['stage_ids'][stage]!=entries:
            raise AssertionError('actor event conduction changed at '+stage)
    behavior_find_types={'ACTOR_LINKED_ADVERSARIAL_PROCEDURE_CHAIN',
        'PERSON_CROSS_ISSUE_PROCEDURAL_CONTINUITY','RESTRICTIVE_PROCEDURE_ACTOR_UNIDENTIFIED',
        'CROSS_CASE_SHARED_ACTOR_PROCEDURAL_SELECTION','COMMON_ORIGIN_MULTICASE_FOUNDATION_REVIEW',
        'FIRST_INSTANCE_FOUNDATION_MISSING','PROFESSIONAL_INTENT_PRIORITY_INQUIRY',
        'POSSIBLE_COORDINATED_OFFICIAL_PROTECTION_INQUIRY',
        'APPEAL_SERVICE_PRECONDITION_NOT_ESTABLISHED','CROSS_CASE_AGENCY_SCOPE_LEAKAGE',
        'PROCEDURAL_OBJECTION_UNRESOLVED_AT_DISPOSITION',
        'REVIEW_PROMISED_BUT_TERMINATED_WITHOUT_VERIFIED_REVIEW',
        'INVESTIGATION_REQUEST_TERMINATED_WITH_APPEAL',
        'CROSS_CASE_DISPUTED_FACT_FROZEN_BY_PROCEDURAL_TERMINATION'}
    required_attacks={(f['finding_type'],f['issue_id'],tuple(f['record_refs']))
        for f in result['independent_procedural_audit']['findings']
        if f['finding_type'] in behavior_find_types}
    supplied_attacks=strategy_actor.get('actor_continuity_offense_defense') or []
    actual_attacks={(x['finding_type'],x['issue_id'],tuple(x['source_record_ids'])) for x in supplied_attacks}
    if actual_attacks!=required_attacks or len(supplied_attacks)!=len(required_attacks):
        raise AssertionError('actor choice/behavior finding disappeared from final claimant attack')
    claimant_right_ids={r['right_id'] for r in result.get('procedural_rights_ledger') or []}
    registered_liability={p['path_id'] for p in result.get('responsibility_ledger') or []}
    for attack in supplied_attacks:
        if not attack.get('claimant_requests') or not attack.get('claimant_procedural_right_ids'):
            raise AssertionError('actor behavior not attached to an actual proposed request')
        if set(attack['claimant_procedural_right_ids'])-claimant_right_ids:
            raise AssertionError('actor behavior claimant right lost')
        if set(attack.get('linked_responsibility_path_ids') or [])-registered_liability:
            raise AssertionError('actor behavior responsibility path lost')
    if not result.get('neural_conduction', {}).get('passed'):
        raise AssertionError('neural conduction audit missing or failed')
    rights = result['procedural_rights_ledger']
    expected_rights = {r['right_id'] for r in rights}
    strategy = result['strategy_six_questions']
    for key, rows in (('claimant rights', strategy.get('rights_to_preserve', [])),
                      ('procedural offense-defense', result.get('lawful_litigation_offense_defense',[]))):
        if {r['right_id'] for r in rows} != expected_rights:
            raise AssertionError('neural right disappeared from '+key)
    action_rows = strategy.get('action_owner_target_document_deadline_status', [])
    expected_route_actions={p['path_id'] for p in result['responsibility_ledger']}
    if {r.get('path_id') for r in action_rows if r.get('path_id')} != expected_route_actions:
        raise AssertionError('liability action disappeared from final strategy')
    actions = {r['right_id'] for r in action_rows if r.get('right_id')}
    if actions != expected_rights:
        raise AssertionError('neural right disappeared from final requests')
    if set(result.get('substantive_realization',{}).get('rights_linked',{})) != expected_rights:
        raise AssertionError('neural right disappeared from liability realization')
    for domain, field in (('PERSONAL_CRIMINAL','personal_criminal'),
                          ('UNIT_CIVIL','unit_civil'),('ORGANIZATIONAL','organizational')):
        expected_routes={p['path_id'] for p in result['responsibility_ledger'] if p['domain']==domain}
        if set(result['substantive_realization'][field]) != expected_routes:
            raise AssertionError('liability domain disappeared from realized strategy: '+domain)
    if not rights:
        raise AssertionError('no procedurally actionable right retained')
    ids = [r['right_id'] for r in rights]
    if len(ids) != len(set(ids)):
        raise AssertionError('duplicate right identifier')
    expected = set(ids)
    for stage in RIGHTS_STAGES:
        if set(result['procedural_rights_pipeline'][stage]) != expected:
            raise AssertionError('lost procedural right at ' + stage)
    liab = {p['path_id'] for p in result['responsibility_ledger']}
    if any(set(row['linked_liability_path_ids']) - liab for row in rights):
        raise AssertionError('procedural right lost substantive liability connection')
    power_audit = result['public_power_authority_audit']
    power_ids = {r['act_id'] for r in power_audit['records']}
    if power_audit['conservation']['opened'] != len(power_ids) or not power_audit['conservation']['passed']:
        raise AssertionError('public-power event was lost')
    for stage in POWER_STAGES:
        if set(result['public_power_pipeline'][stage]) != power_ids:
            raise AssertionError('public-power route disappeared at '+stage)
    for power in power_audit['records']:
        if set(power['right_ids'])-expected or set(power['liability_path_ids'])-liab:
            raise AssertionError('public-power entry lost rights or liability route')
        if not power['right_ids'] or not power['liability_path_ids']:
            raise AssertionError('public-power entry must feed actionable claims and liability')
    for right in rights:
        for pid in right['linked_liability_path_ids']:
            route = next((p for p in result['responsibility_ledger'] if p['path_id']==pid), None)
            if route is None or right['right_id'] not in route.get('procedural_right_refs', []):
                raise AssertionError('reverse legal-right nerve missing from liability path')
            for stage in ('liability','strategy','final_output'):
                if right['right_id'] not in route['trace'][stage].get('procedural_right_ids',[]):
                    raise AssertionError('reverse legal-right nerve missing at '+stage)
    if not result['path_integrity']['passed']:
        raise AssertionError('original liability conservation failed')
    if not result['procedural_foundation_handoff']['findings_retained']:
        raise AssertionError('lost independent original-procedure finding')
    links = result.get('fact_to_procedure_to_liability') or {}
    for key, right_key in (('official_conduct','procedural_right_ids'),('posthoc_document_evidence','right_ids')):
        for item in links.get(key, []):
            if not item.get('source_record_ids') or not item.get(right_key):
                raise AssertionError('procedural proof cannot disappear from claimant rights: '+key)
            if set(item[right_key])-set(ids):
                raise AssertionError('procedural proof references unregistered right')
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        return
    schema = json.loads((ROOT / 'schemas/litigation_strategy.schema.json').read_text(encoding='utf-8'))
    Draft202012Validator(schema).validate(result)


def _audit_to_procedural_issues(case: dict, foundation: dict) -> dict:
    """Conserve raw-record findings as actionable rights before the old provider runs."""
    working = deepcopy(case)
    current = _as_list(working.get('procedural_issues'))
    existing = {str(item.get('id')) for item in current if isinstance(item, dict)}
    for index, finding in enumerate(foundation['findings']):
        iid = f'FOUNDATION_{index+1}'
        if iid in existing:
            raise ValueError('reserved foundation identifier collision')
        kind = ('evidence' if finding['finding_type'] in
            ('JUDGMENT_ORIGINAL_CONTRADICTION', 'JUDGMENT_CLAIM_NOT_INDEPENDENTLY_VERIFIED',
             'COURT_COLLECTION_REQUEST_DENIED', 'PROVENANCE_UNTRACEABLE') else 'hearing')
        kind = ('service_notice' if finding['finding_type']=='NOTICE_DUTY_POTENTIALLY_UNFULFILLED' else kind)
        remedy = next((x for x in foundation['remedy_candidates'] if
                       x['finding_type']==finding['finding_type'] and x['issue_id']==finding['issue_id']), {})
        behavioral = finding['finding_type'] in (
            'ACTOR_LINKED_ADVERSARIAL_PROCEDURE_CHAIN','PERSON_CROSS_ISSUE_PROCEDURAL_CONTINUITY',
            'RESTRICTIVE_PROCEDURE_ACTOR_UNIDENTIFIED','PROFESSIONAL_INTENT_PRIORITY_INQUIRY',
            'POSSIBLE_COORDINATED_OFFICIAL_PROTECTION_INQUIRY',
            'CROSS_CASE_SHARED_ACTOR_PROCEDURAL_SELECTION','COMMON_ORIGIN_MULTICASE_FOUNDATION_REVIEW',
            'FIRST_INSTANCE_FOUNDATION_MISSING','APPEAL_SERVICE_PRECONDITION_NOT_ESTABLISHED',
            'CROSS_CASE_AGENCY_SCOPE_LEAKAGE','PROCEDURAL_OBJECTION_UNRESOLVED_AT_DISPOSITION',
            'REVIEW_PROMISED_BUT_TERMINATED_WITHOUT_VERIFIED_REVIEW',
            'INVESTIGATION_REQUEST_TERMINATED_WITH_APPEAL',
            'CROSS_CASE_DISPUTED_FACT_FROZEN_BY_PROCEDURAL_TERMINATION')
        known_event_ids={str(e.get('id')) for e in _as_list(case.get('events')) if isinstance(e,dict) and e.get('id')}
        source_nodes=(foundation.get('actor_procedure_network') or {}).get('nodes') or []
        event_ids=list(dict.fromkeys(str(n['case_event_id']) for n in source_nodes if
            n['node_id'] in finding['record_refs'] and n.get('case_event_id') in known_event_ids))
        current.append({'id': iid, 'kind': kind, 'event_ids': event_ids,
            'evidence_refs': finding['record_refs'],
            'issue': finding['issue_id'], 'original_records_to_locate': finding.get('missing', []),
            'claimant_request': (
                '请求按具体行为人及程序选择还原双方申请、异议、裁决、执行及后续行为，调取原卷与操作记录；据连续程序侵害提出异议、审判监督及责任追究主张'
                if behavioral else
                '请调取保全后补文书形成痕迹及同期程序原卷，确认原程序违法、请求法定程序救济'
                if finding['finding_type']=='RETROSPECTIVE_DOCUMENT_AS_DEFECT_EVIDENCE' else
                '请依据涉职权行为原始证据核查权利受侵害过程，主张程序救济并移送核查职务责任'
                if finding['finding_type']=='OFFICIAL_CONDUCT_SUPPORTS_PROCEDURAL_CHALLENGE' else
                '以原始庭审、送达及证据记录核验“'+finding['finding_type']+'”，分别请求程序救济及实体纠正'),
            'document': remedy.get('filing_document') or '原始程序与裁判记载对照表及程序救济申请',
            'target': remedy.get('target') or '有权受理法院或检察机关（按身份审级核定）',
            'intended_legal_effect': '依法保全并恢复受限的程序权利，分别审查程序救济及实体责任',
            'normative_candidate': [l['article'] for l in remedy.get('law_candidates', [])],
            'adversarial_use': ('按双方各自程序选择及同一行为人的跨节点行为连续性举证；分别审查本人申请、对方回应、具体承办人选择、权利剥夺及相应责任'
                if behavioral else '后补文书支持原审违法主张，不构成实际程序补正；依法争取恢复程序权利'
                if finding['finding_type']=='RETROSPECTIVE_DOCUMENT_AS_DEFECT_EVIDENCE' else
                '以涉职权行为证明程序侵害、争取救济，并行追究行为人与组织责任'
                if finding['finding_type']=='OFFICIAL_CONDUCT_SUPPORTS_PROCEDURAL_CHALLENGE' else
                '先核原始卷宗与行权机会；除实际程序重作且权利获实质救济外，后补文书不得代替程序'),
            'preservation_step': '调取并保全原始庭审录音录像、笔录、送达回证、证据目录及提交回执'})
    working['procedural_issues'] = current
    return working


def run_unified_case(case: dict) -> dict:
    if not isinstance(case, dict):
        raise TypeError('case must be an object')
    scope = _scope(case)
    if not isinstance(scope['goal'], str) or not scope['goal'].strip():
        raise ValueError('protected claimant goal is required')
    # Normalize a shared transaction into all connected cases BEFORE issue extraction;
    # do not infer same person from similar names or convert a party allegation into fact.
    auditor = _load('jwz_raw_procedural_foundation', ROOT / 'scripts/procedural_foundation_audit.py')
    normalized, family = auditor.normalize_case_family(deepcopy(case))
    normalized['_case_family_network'] = deepcopy(family)
    # Organizational legality, actual authority and primary evidence precede judgments.
    foundation = auditor.audit(deepcopy(normalized))
    working = _public_issues(_audit_to_procedural_issues(normalized, foundation), normalized)
    # Region is conditional; underlying liability provider is called only once.
    adapter = _load('jwz_interregional_provider', ROOT / 'scripts/foreign_litigation.py')
    result = adapter.run_unified_case(deepcopy(working))
    regional = (result.get('foreign_litigation') or {}).get('claimant_procedural_rights_first') or []
    issues = _issues(working, scope, regional)
    event_order = {e['event_id']: index for index, e in enumerate(result.get('event_chronology') or [])}
    issues.sort(key=lambda issue: (min((event_order.get(str(eid), len(event_order)) for eid in issue['event_ids']),
                                        default=len(event_order)), issue['issue_id']))
    rights = _records(working, scope, issues, result)
    public_audit, public_pipe, realistic_strategy = _public_power_audit(case, result, rights)
    result['public_power_authority_audit'] = public_audit
    result['public_power_pipeline'] = public_pipe
    result['real_world_procedural_strategy'] = realistic_strategy
    result['case_family_network'] = deepcopy(family)
    result['independent_court_institutional_foundation'] = deepcopy(foundation['institutional_procedural_foundation'])
    result['independent_procedural_audit'] = foundation
    result['procedural_foundation_handoff'] = {
        'findings_opened': len(foundation['findings']),
        'rights_opened_from_audit': len([r for r in rights if r['issue_id'].startswith('FOUNDATION_')]),
        'findings_retained': len(foundation['findings']) == len([r for r in rights if r['issue_id'].startswith('FOUNDATION_')]),
        'originals_checked_before_legacy_provider': True,
        'procedural_remedy_separate_from_merits': True,
    }
    if not result['procedural_foundation_handoff']['findings_retained']:
        raise AssertionError('raw procedural finding disappeared before litigation strategy')
    right_ids = [r['right_id'] for r in rights]
    result['litigation_objective'] = {'procedural_identity': scope, 'mandate': 'Discover, assert, exercise and preserve claimant rights; deploy lawful procedural offense/defense to attain substantive liability.',
        'priority_order': ['claimant_position_and_goal', 'positive_rights_and_requests', 'evidence_and_deadline_preservation',
                           'lawful_attack_and_defense', 'parallel_substantive_liability', 'execution_and_result'],
        'original_goal_preserved': result['protected_goal'] == scope['goal']}
    result['procedural_rights_ledger'] = rights
    result['procedural_rights_pipeline'] = {stage: {r['right_id']: r['trace'][stage]['state'] for r in rights} for stage in RIGHTS_STAGES}
    result['procedural_rights_integrity'] = {'passed': True, 'opened': len(issues), 'delivered': len(right_ids),
        'no_disappearing_rights': set(right_ids) == {r['right_id'] for r in rights},
        'no_unsupported_grant_assumed': True}
    result['lawful_litigation_offense_defense'] = [
        {'right_id': r['right_id'], 'request': r['claimant_request'], 'target': r['target'],
         'instrument': r['document'], 'deadline_check': r['deadline_check'], 'preservation': r['preserve'],
         'effect': r['desired_legal_effect'], 'state': r['state']} for r in rights]
    result['substantive_realization'] = {'personal_criminal': [x['path_id'] for x in result['responsibility_ledger'] if x['domain']=='PERSONAL_CRIMINAL'],
        'unit_civil': [x['path_id'] for x in result['responsibility_ledger'] if x['domain']=='UNIT_CIVIL'],
        'organizational': [x['path_id'] for x in result['responsibility_ledger'] if x['domain']=='ORGANIZATIONAL'],
        'rights_linked': {r['right_id']: r['linked_liability_path_ids'] for r in rights}}
    strategy = result.setdefault('strategy_six_questions', {})
    strategy['rights_to_preserve'] = [{'right_id': r['right_id'], 'request': r['claimant_request'],
        'document': r['document'], 'target': r['target'], 'deadline_check': r['deadline_check'],
        'action_status': r['state']} for r in rights]
    strategy['procedural_offense_defense'] = result['lawful_litigation_offense_defense']
    strategy['statutory_power_procedural_leverage'] = realistic_strategy['procedural_breakthroughs']
    strategy['power_authority_audit'] = public_audit['records']
    strategy['independent_procedural_remedies'] = foundation['remedy_candidates']
    # Same evidence supports original procedural objections AND parallel official liability inquiry.
    finding_rights={i:[r['right_id'] for r in rights if r['issue_id']==f'FOUNDATION_{i+1}']
                    for i,_ in enumerate(foundation['findings'])}
    # Use index-stable IDs: the source finding sequence remains preserved.
    strategy['procedural_attack_from_official_conduct']=[{
        'finding_type':f['finding_type'], 'source_record_ids':f['record_refs'],
        'procedural_right_ids':finding_rights.get(i,[]),
        'claimant_request':'依据涉职权行为原始证据，主张程序违法及依法救济；同时移送职务违法犯罪线索审查',
        'procedural_ground_independent_of_criminal_verdict':True,
        'personal_criminal_paths':[x['path_id'] for x in result['responsibility_ledger'] if x['domain']=='PERSONAL_CRIMINAL'],
        'unit_civil_paths':[x['path_id'] for x in result['responsibility_ledger'] if x['domain']=='UNIT_CIVIL'],
        'organizational_paths':[x['path_id'] for x in result['responsibility_ledger'] if x['domain']=='ORGANIZATIONAL'],
        'crime_established':False} for i,f in enumerate(foundation['findings'])
        if f['finding_type']=='OFFICIAL_CONDUCT_SUPPORTS_PROCEDURAL_CHALLENGE']
    strategy['posthoc_documents_as_claimant_evidence']=[{
        'source_record_ids':f['record_refs'], 'right_ids':finding_rights.get(i,[]),
        'attack':'后补文书形成与程序履行不同；主张查明原审程序违法并依相应事由救济',
        'no_automatic_cure':True} for i,f in enumerate(foundation['findings'])
        if f['finding_type']=='RETROSPECTIVE_DOCUMENT_AS_DEFECT_EVIDENCE']
    result['fact_to_procedure_to_liability']={
        'official_conduct':strategy['procedural_attack_from_official_conduct'],
        'posthoc_document_evidence':strategy['posthoc_documents_as_claimant_evidence'],
        'procedural_rights_always_claimable_if_other_grounds_supported':True,
        'verified_actual_restoration_does_not_erase_prior_violation':True,
        'path_conservation':True}
    strategy['institutional_misconduct_inquiry'] = {
        'status': 'INVESTIGATIVE_LEAD_ONLY',
        'cumulative_anomalies': [x for x in foundation['findings'] if x['finding_type']=='CUMULATIVE_RIGHTS_SUPPRESSION'],
        'required': ['actor_and_official_authority', 'original_chronology', 'knowledge_and_intent',
                     'causal_link', 'statutory_offense_elements', 'competent_supervisory_procedure'],
        'never_automatically_aggravates_sentencing': True,
        'possible_criminal_statutes_to_verify': ['刑法第三百九十九条第一、二款（依刑事/民事/行政审判行为区分）'],
        'possible_supervision_source': 'https://www.shenzhen.jcy.gov.cn/ywzz/xfxg/content/post_1957030.html',
        'litigation_action': '将涉职权行为原始事实同时用于程序违法、证据失真和救济主张；另保全身份职权、明知、连续决定、后果、利益关联，向有权机关提出违法犯罪线索',
        'filing_instrument': '司法工作人员相关职务违法犯罪线索及证据时序表（附原件索引）',
        'do_not_replace_independent_procedural_remedy': True,
        'procedural_claims_do_not_await_criminal_findings': True,
        'same_facts_support_procedural_and_official_liability': True}
    strategy['action_owner_target_document_deadline_status'] += [
        {'right_id': r['right_id'], 'owner': scope['role'] or '程序身份待核',
         'target': r['target'], 'document': r['document'], 'deadline': r['deadline'],
         'actual_status': r['state'], 'receipt': r['action_result'].get('receipt')}
        for r in rights]
    actor_net = foundation.get('actor_procedure_network')
    if not isinstance(actor_net, dict) or not actor_net.get('every_node_in_each_stage'):
        raise AssertionError('actor/choice original-procedure network absent or incomplete')
    strategy['actor_procedure_choice_matrix'] = deepcopy(actor_net['competing_choice_matrix'])
    strategy['cross_case_choice_matrix'] = deepcopy(actor_net['cross_case_choice_matrix'])
    strategy['cross_case_actor_continuity'] = deepcopy(actor_net['cross_case_person_patterns'])
    strategy['case_family_and_foundation_first'] = deepcopy(family)
    strategy['origin_trial_records_required'] = deepcopy(foundation.get('origin_docket_foundation_gaps') or [])
    strategy['professional_intent_priority_audit'] = deepcopy(foundation.get('professional_intent_priority') or [])
    strategy['judicial_personnel_criminal_statute_inquiry'] = {
        'prioritization':'ACTOR_KNOWLEDGE_AND_POSSIBLE_INTENT_BEFORE_JUDGMENT_REASONING',
        'official_source_candidates':['中华人民共和国刑法第三百九十九条第二款（民事行政枉法裁判）',
            '中华人民共和国刑法第三百零七条之一（虚假诉讼罪）',
            '人民法院司法责任追究条例（2026年发布；行为时效与实施日期另核）',
            '两高关于办理虚假诉讼刑事案件适用法律若干问题的解释第五条、第六条（司法工作人员与诉讼代理人共同实施之要件）'],
        'independent_investigation_items':['judicial_job_scope','document_receipt_and_prior_knowledge',
            'explicit_choice_and_decision','contemporaneous_original_record','joint_contact_if_any',
            'benefit_trace_if_any','serious_consequences','contrary_explanations'],
        'false_litigation_requires_fabricated_civil_facts':True,
        'professional_knowledge_does_not_auto_prove_intent':True,
        'civil_retrial_and_criminal_inquiry_are_parallel':True,
        'no_criminal_guilt_established':True}
    strategy['court_organization_and_authority_first'] = deepcopy(foundation['institutional_procedural_foundation'])
    strategy['named_actor_continuity'] = deepcopy(actor_net['actor_timelines'])
    strategy['actor_procedure_event_ledger'] = deepcopy(actor_net['nodes'])
    contested_types={'ACTOR_LINKED_ADVERSARIAL_PROCEDURE_CHAIN',
                     'PERSON_CROSS_ISSUE_PROCEDURAL_CONTINUITY','RESTRICTIVE_PROCEDURE_ACTOR_UNIDENTIFIED',
                     'CROSS_CASE_SHARED_ACTOR_PROCEDURAL_SELECTION','COMMON_ORIGIN_MULTICASE_FOUNDATION_REVIEW',
        'FIRST_INSTANCE_FOUNDATION_MISSING','PROFESSIONAL_INTENT_PRIORITY_INQUIRY',
        'POSSIBLE_COORDINATED_OFFICIAL_PROTECTION_INQUIRY',
        'APPEAL_SERVICE_PRECONDITION_NOT_ESTABLISHED','CROSS_CASE_AGENCY_SCOPE_LEAKAGE',
        'PROCEDURAL_OBJECTION_UNRESOLVED_AT_DISPOSITION',
        'REVIEW_PROMISED_BUT_TERMINATED_WITHOUT_VERIFIED_REVIEW',
        'INVESTIGATION_REQUEST_TERMINATED_WITH_APPEAL',
        'CROSS_CASE_DISPUTED_FACT_FROZEN_BY_PROCEDURAL_TERMINATION'}
    actor_attacks=[]
    for i, finding in enumerate(foundation['findings']):
        if finding['finding_type'] not in contested_types:continue
        rids=finding_rights.get(i,[])
        if not rids:raise AssertionError('actor-continuity finding failed to open procedural claim')
        rr=[r for r in rights if r['right_id'] in rids]
        linked=sorted({pid for r in rr for pid in r['linked_liability_path_ids']})
        actor_attacks.append({'finding_type':finding['finding_type'],
            'issue_id':finding['issue_id'],'actor_ids':finding.get('actor_ids') or [],
            'source_record_ids':finding['record_refs'],
            'actor_action_chronology':deepcopy(finding.get('ordered_personal_actions') or finding.get('ordered_events') or []),
            'opposing_party_choices':deepcopy(finding.get('competing_choices') or {}),
            'claimant_procedural_right_ids':rids,
            'linked_responsibility_path_ids':linked,
            'claimant_requests':[{'right_id':r['right_id'],'request':r['claimant_request'],
                 'target':r['target'],'document':r['document'],'preservation':r['preserve']}
                 for r in rr],
            'official_power_and_actor_identity_to_verify':True,
            'a_procedural_lead_not_an_offense_verdict':True,
            'procedural_remedy_and_parallel_liability_both_preserved':True})
    strategy['actor_continuity_offense_defense'] = actor_attacks
    result['actor_procedural_conduction'] = {
        'node_ids':[x['node_id'] for x in actor_net['nodes']],
        'stage_ids':deepcopy(actor_net['pipeline']),
        'actor_ids':[x['actor_id'] for x in actor_net['actor_timelines']],
        'provenance_roots':actor_net['root_count'],
        'choices_in_strategy':len(strategy['actor_procedure_choice_matrix'])==len(actor_net['competing_choice_matrix']),
        'actor_timelines_in_strategy':len(strategy['named_actor_continuity'])==len(actor_net['actor_timelines']),
        'every_original_node_to_final_strategy':
            {x['node_id'] for x in strategy['actor_procedure_event_ledger']}==
            {x['node_id'] for x in actor_net['nodes']},
        'attack_findings_to_requests':len(actor_attacks),
        'opposing_side_not_assumed_claimant':True,
        'shared_sequence_not_automatic_criminal_intent':True}
    if not all((result['actor_procedural_conduction']['choices_in_strategy'],
                result['actor_procedural_conduction']['actor_timelines_in_strategy'],
                result['actor_procedural_conduction']['every_original_node_to_final_strategy'])):
        raise AssertionError('actor/procedural choice neural chain broken')
    result['neural_conduction'] = _conduct_neural_conduction(result, rights)
    result['execution_order'] = ['goal_and_identity', 'same_transaction_multiple_dockets_and_case_roles', 'court_organization_and_actor_lawful_authority', 'original_procedure', 'original_evidence',
        'actual_actor_and_choosing_parties_by_event', 'professional_knowledge_intent_and_coordinated_conduct_first', 'cross_issue_same_person_continuity',
        'real_rights_opportunity', 'posthoc_document_as_proof', 'official_conduct_as_procedural_proof',
        'judgment_vs_primary_records', 'statutory_public_power_and_real_world_constraints', 'positive_procedural_rights',
        'evidence_and_deadline', 'independent_procedural_remedies', 'offense_defense',
        'parallel_substantive_liability', 'separate_official_misconduct_inquiry', 'result_and_integrity']
    _validate(result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description='JWZ claimant-first litigation core')
    parser.add_argument('--input', required=True)
    parser.add_argument('--output')
    parser.add_argument('--full', action='store_true')
    args = parser.parse_args()
    result = run_unified_case(json.loads(Path(args.input).read_text(encoding='utf-8')))
    if not args.full:
        result['original_case_engine'] = {'summary_only': True, 'original_analysis_executed': True}
    body = json.dumps(result, ensure_ascii=False, indent=2, default=str) + '\n'
    if args.output:
        Path(args.output).write_text(body, encoding='utf-8')
    else:
        print(body)


if __name__ == '__main__':
    main()
