"""见薇知著｜裁判成立基础审计＋问题重构单入口。

Use this entry instead of driving analysis from a judgment's selected issues.
The existing context_engine.run_unified_case is invoked exactly once AFTER an
independent foundation review, and its original civil/criminal/organization
branches remain untouched.
This deterministic audit identifies reviewable procedural nodes, not guilt,
judicial wrongdoing or the judicial effect of any unverified allegation.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime
import importlib.util
import json
import re
from pathlib import Path
from typing import Any

# Scope is a candidate civil-retrial ground, not an automatic finding or remedy.
CIVIL_GROUNDS = {
    'new_evidence': '民事诉讼法第211条第1项',
    'fact_support': '民事诉讼法第211条第2项',
    'forged_evidence': '民事诉讼法第211条第3项',
    'evidence_hearing': '民事诉讼法第211条第4项',
    'evidence_request': '民事诉讼法第211条第5项',
    'applicable_law': '民事诉讼法第211条第6项',
    'trial_panel': '民事诉讼法第211条第7项',
    'party_participation': '民事诉讼法第211条第8项',
    'debate_right': '民事诉讼法第211条第9项',
    'summons': '民事诉讼法第211条第10项',
    'claim_scope': '民事诉讼法第211条第11项',
    'underlying_instrument': '民事诉讼法第211条第12项',
    'judicial_corruption': '民事诉讼法第211条第13项',
}
LAW_ORIGINAL = 'https://sjt.ln.gov.cn/sjt/sjzc/flfg/2026092409574199449/index.shtml'

# Process validity is assessed first; independent fact and law examination is not stopped.
CHECKS = [
    ('jurisdiction', '法院审判权限、受案范围、管辖', None, '管辖及案件受理原始卷'),
    ('trial_panel', '审判组织组成、回避', 'trial_panel', '审判组织通知、回避申请及裁定'),
    ('party_participation', '诉讼主体及必要当事人参加', 'party_participation', '当事人、送达及参加诉讼记录'),
    ('service', '起诉状、证据、传票等依法送达', 'summons', '原始送达回证、电子送达轨迹'),
    ('summons', '合法传唤、缺席审判', 'summons', '传票、送达回证、庭审和缺席审理记录'),
    ('hearing', '是否应开庭、庭审及意见发表机会', 'debate_right', '庭审笔录及同步录音录像'),
    ('debate_right', '陈述、举证、辩论等实质诉讼权利', 'debate_right', '开庭记录、笔录异议、录音录像'),
    ('evidence_hearing', '裁判主要证据是否依法质证', 'evidence_hearing', '证据目录、交换、开庭质证及认证记录'),
    ('evidence_request', '主要证据书面调查申请及处理', 'evidence_request', '书面申请、法院处理记录、必要性说明'),
    ('judgment_scope', '诉讼请求是否遗漏、超出', 'claim_scope', '起诉状、追加变更申请、判决主文'),
    ('fact_support', '每项基本事实是否有合法充分的证据', 'fact_support', '主要证据原件、质证笔录、法院认证理由'),
    ('evidence_authenticity', '伪造、来源、真实性与独立性', 'forged_evidence', '证据原件、鉴定、来源根与形成过程'),
    ('new_evidence', '是否存在足以推翻原判的新证据', 'new_evidence', '新证据及形成/发现时间、原审提交情况'),
    ('underlying_instrument', '作为裁判基础的法律文书是否撤销变更', 'underlying_instrument', '原依据文书及撤销/变更的生效裁判'),
    ('judicial_corruption', '审判人员是否有依法可证的枉法等行为', 'judicial_corruption', '已依法查明或应移送的有效线索原件'),
    ('applicable_law', '法律有效版本、适用与责任要件', 'applicable_law', '行为时法源、法院说理及判项'),
]
ALIAS = {'一审': '一审', '二审': '二审', 'first': '一审', 'second': '二审', 'trial1': '一审', 'trial2': '二审', '1': '一审', '2': '二审'}
STAGE_FIELDS = ('程序身份', '诉讼目标', '争夺法律效果', '法律审查对象', '原审裁判结论')


def _norm_stage(v: Any) -> str:
    return ALIAS.get(str(v or '').lower(), str(v or '').strip())


def _documents(case: dict) -> dict[str, dict]:
    return {str(x['doc_id']): x for x in case.get('documents', [])
            if isinstance(x, dict) and x.get('doc_id') and isinstance(x.get('body'), str)}


def _verify_anchor(anchor: Any, docs: dict[str, dict]) -> dict:
    if not isinstance(anchor, dict):
        return {'verified': False, 'reason': 'missing_original_anchor'}
    doc_id = str(anchor.get('doc_id') or '')
    d = docs.get(doc_id)
    start, end = anchor.get('start'), anchor.get('end')
    exact = anchor.get('exact')
    if d is None:
        return {'verified': False, 'reason': 'document_not_retrieved', 'doc_id': doc_id}
    if not isinstance(start, int) or not isinstance(end, int) or not (0 <= start < end <= len(d['body'])):
        return {'verified': False, 'reason': 'invalid_original_offset', 'doc_id': doc_id}
    if exact != d['body'][start:end]:
        return {'verified': False, 'reason': 'original_mismatch', 'doc_id': doc_id}
    return {'verified': True, 'doc_id': doc_id, 'start': start, 'end': end,
            'source_root': d.get('source_root') or doc_id, 'exact': exact}


def _machine_court_source_structure(case: dict) -> list:
    """Use full-source, already machine-partitioned document roles, not hits.

    A real outer disposition and an independent outer court section in the
    same supplied body identify a *reported adjudication review candidate*.
    Quoted rulings, party statements, attachments, and foreign-case material
    cannot activate this source route. This is not a finding of authenticity,
    stage, actual service, withdrawal, legality or enforceability.
    """
    corpus=case.get('_machine_context_corpus') or {}
    if not corpus.get('search_open') or not corpus.get('whole_text_structure_computed_before_query'):
        return []
    import machine_context_corpus as machine
    actual_docs=_documents(case)
    out=[]
    target_case=case.get('case_id')
    for src in corpus.get('sources',[]):
        doc=actual_docs.get(src.get('doc_id'))
        if not doc or src.get('blocking_issues') or src.get('intake_parent_doc_id'):
            continue
        if target_case and src.get('case_id') not in (None,'',target_case):
            continue
        if str(doc.get('source_root') or doc['doc_id'])!=src.get('source_root') or doc.get('case_id')!=src.get('case_id'):
            continue
        body=doc['body']
        fields=[f for f in src.get('machine_fields',[]) if f.get('field')=='body']
        if len(fields)!=1:
            continue
        f=fields[0]; structure=f.get('structure') or {}
        if f.get('exact_supplied_text')!=body or f.get('content_sha256')!=machine.sha_text(body):
            continue
        # Independently rederive the exact structure from the same complete
        # body and supplied page boundaries; caller-supplied role labels alone
        # can never open this gate.
        expected=machine._layout(body,boundaries=[p['start'] for p in src.get('page_spans',[])])
        if structure!=expected:
            continue
        sections=[]
        for r in structure.get('sections',[]):
            if r.get('section') not in ('procedure','facts','reasoning','result'):
                continue
            start,end=r['start'],r['end']
            # Heading must be outer; a quote in a genuine section does not
            # convert an embedded ruling into the outer source disposition.
            heading=r.get('heading') or ''
            if not heading or any(q['quoted_span']['start']<=start<q['quoted_span']['end']
                                  for q in structure.get('quote_ranges',[])):
                continue
            if end<=start or not body[start:end].strip():
                continue
            sections.append({k:r[k] for k in ('section','heading','start','end','sha256')})
        roles={r['section'] for r in sections}
        if 'result' in roles and roles&{'procedure','facts','reasoning'}:
            out.append({'doc_id':src['doc_id'],'source_root':src['source_root'],
                'case_id':src.get('case_id'),'body_sha256':f['content_sha256'],
                'outer_section_anchors':sections,
                'status':'REPORTED_COURT_STRUCTURE_REVIEW_CANDIDATE_NOT_AUTHENTICATED'})
    return out


def reconstruct_problem(case: dict) -> dict:
    """Locked intent reconstruction; Query Rewrite/Expansion never overrides user goals.

    Reconstruct referents from explicit *user* prior context; prior assistant answers
    and retrieved material are never new claimant instructions. Procedure/examples
    are review candidates, never exclusive scope constraints.
    """
    if not isinstance(case, dict):
        raise TypeError('case must be dict')
    raw = str(case.get('raw_question') or case.get('question') or case.get('claim') or case.get('protected_goal') or '').strip()
    prior = case.get('prior_context', []) or []
    if isinstance(prior, str):
        prior = [prior]
    user_messages = []
    prior_explicit_goals = []
    for turn in prior if isinstance(prior, list) else []:
        if isinstance(turn, str):
            if turn.strip(): user_messages.append(turn.strip())
        elif isinstance(turn, dict) and str(turn.get('role', 'user')).lower() == 'user':
            content = str(turn.get('content') or turn.get('text') or '').strip()
            if content: user_messages.append(content)
            if turn.get('protected_goal'): prior_explicit_goals.append(str(turn['protected_goal']))
    last_goal = str(case.get('prior_protected_goal') or (prior_explicit_goals[-1] if prior_explicit_goals else '')).strip()
    explicit_goal = case.get('protected_goal') or case.get('claim') or case.get('goal')
    if explicit_goal:
        target = str(explicit_goal).strip()
        target_source = '当前用户明确目标'
    elif last_goal and (not raw or len(raw) <= 28 or any(w in raw for w in ('继续','这个','它','上一轮','再修改','第9'))):
        target = last_goal
        target_source = '用户前轮已确定而当轮未变更的目标'
    else:
        target = raw
        target_source = '当前问题原话'
    stage = str(case.get('case_stage') or case.get('procedural_status') or '')
    role = str(case.get('applicant_role') or case.get('litigation_role') or '待识别')
    signal = ' '.join([raw, target, stage, str(case.get('requested_review') or '')])
    has_trial_material = bool(case.get('trial_records') or case.get('procedural_events') or case.get('judgment_findings')) or any(
        x.get('doc_type') in ('判决书', '裁定书', '庭审笔录', '送达回证', '一审判决书', '二审判决书')
        for x in case.get('documents', []) if isinstance(x, dict))
    structural_sources = _machine_court_source_structure(case) if not has_trial_material else []
    court_audit = bool(case.get('court_audit_required')) or has_trial_material or bool(structural_sources) or any(
        x in signal for x in ('再审', '提审', '上诉', '抗诉', '审判监督', '原审', '一审', '二审', '裁判成立', '诉讼策略'))
    # When context explicitly identifies a retrial task, it can supply an omitted referent.
    if not court_audit and user_messages and any(x in raw for x in ('继续', '上一轮', '这个问题', '第9', '再修改')):
        court_audit = any(x in ' '.join(user_messages[-3:]) for x in ('再审', '原审', '两审', '审判监督', '程序违法'))
    reconstruction_basis = ('只读当前原话', '只读当前保护目标', '同一会话用户明示语境') if user_messages else ('只读当前原话', '只读当前保护目标')
    meta = '独立审计一审与二审裁判的程序合法性、证据来源与质证、基本事实证明及法律适用，再研究原审争点；并行保全实体责任、再审提审及检察监督的合法路径。'
    # The user-provided legal examples are INCLUDED as signals, NEVER promoted to scope limits.
    subtask_dag = ([
        {'id':'P0','name':'受保护问题与诉讼身份', 'depends_on':[]},
        {'id':'P1','name':'一二审独立程序成立基础','depends_on':['P0']},
        {'id':'P2','name':'两审原始证据准入、质证与事实支撑','depends_on':['P1']},
        {'id':'P3','name':'程序及证据基础缺陷的己方主张、请求、期限与救济效果','depends_on':['P2']},
        {'id':'P4','name':'法律效力版本与刑事个人、民事单位、组织责任并行归责','depends_on':['P2']},
        {'id':'P5','name':'再审、提审及监督路径择优并保留实体请求','depends_on':['P3','P4']},
        {'id':'P6','name':'己方主张建成后才对有证据的例外进行抗辩压力测试','depends_on':['P5']},
    ] if court_audit else [
        {'id':'P0','name':'原诉求及事实语境保真','depends_on':[]},
        {'id':'P1','name':'客观事实时序、原始证据和多责任路径','depends_on':['P0']},
    ])
    contextual_anchor = user_messages[-1][:260] if user_messages and (len(raw) < 85 or any(x in raw for x in ('这个','它','继续','上一轮','第9'))) else ''
    contextualized = (raw + ('｜先前用户语境：'+contextual_anchor if contextual_anchor else '') + ('｜上位任务：'+meta if court_audit else ''))
    return {
        'raw_question_immutable': raw,
        'protected_goal_immutable': target,
        'protected_goal_source': target_source,
        'applicant_role': role,
        'case_stage': stage or '待识别',
        'audit_required': court_audit,
        **({'court_audit_structural_source_refs':structural_sources} if structural_sources else {}),
        'real_task': meta if court_audit else '保留原诉求，先重构案件任务，再按事实时序和独立法定路径分析。',
        'task_dag': subtask_dag,
        'mention_as_example_not_exclusive_scope': ['程序违法','质证权','辩论权','送达'] if court_audit else [],
        'prohibited_shortcut': '禁止未计算己方权利救济前自行解释原审程序为何合法；未经原始记录证明的补正、例外或合法性推断不得关闭己方候选路径',
        'source_of_problem_reconstruction': list(reconstruction_basis),
        'original_query': raw,
        'query_plan': {
            'original': raw,
            'contextualized': contextualized,
            'expanded': ([
                '第一审第二审程序合法性与有效送达',
                '主要证据质证与法院认证、基本事实证据支撑',
                '审判组织、当事人参加与辩论权',
                '对重要证据的认证说理义务、已提交指导性及入库案例回应义务',
                '法院是否遗漏诉请、法律适用及实体责任',
                '再审法定事由、提审条件、检察监督与救济期限',
            ] if court_audit else []),
            'supersedes_original': False,
        },
        'excluded_false_reframes': ([
            '只按原审既定争点分析', '只检索程序违法不审裁判实体基础',
            '将判决的事实认定直接视为已被合法证明',
            '没有卷宗记录即推定合法或违法',
        ] if court_audit else []),
    }



# Independent due-process audit.  A party's claimed violation is never treated as
# an established procedural fact.  Unlike keyword-driven issue analysis, these
# checks always execute when a first/second instance review has been requested.
# Each chain preserves rule, evidentiary anchors, adverse explanations and remedy.
RIGHTS_RULES = {
    'cross_exam': {
        'duty': '最高法民诉法解释第103-105条；证据规定第85条',
        'civil_ground': CIVIL_GROUNDS['evidence_hearing'],
        'review': '须核对主要证据、质证机会、审前认可及拒绝发表意见的例外',
    },
    'debate': {
        'duty': '民诉法第211条第9项；民诉法解释辩论权相关条款',
        'civil_ground': CIVIL_GROUNDS['debate_right'],
        'review': '审查应否开庭、实际发表意见机会及法定例外',
    },
    'service_default': {
        'duty': '民诉法第211条第9-10项；法定送达和传唤规则',
        'civil_ground': CIVIL_GROUNDS['summons'],
        'review': '核对送达原始记录、传唤对象与方式及缺席审理情况',
    },
    'evidence_reasoning': {
        'duty': '证据规定第85条；民诉法解释第105条',
        'civil_ground': None,
        'review': '认证说理义务不自动等于未经质证；须另核基本事实无证据证明或法律适用错误等法定事由',
    },
    'guiding_case_response': {
        'duty': '最高法关于统一法律适用加强类案检索的指导意见（试行）第10条',
        'civil_ground': None,
        'review': '仅当指导性案例作为诉辩理由提交；不回应属于独立说理审计，不自动触发再审',
    },
    'in_library_case_response': {
        'duty': '人民法院案例库建设运行工作规程第21条',
        'civil_ground': None,
        'review': '入库案例的裁判文书回应义务与普通类案区分；单独核查法律效果',
    },
}


def scan_raw_procedure_records(docs: dict[str, dict]) -> dict:
    """Find *phrases to verify*, not infer wrongdoing from a bare keyword.

    The original source type matters: party submissions can raise allegations,
    but are never silently promoted to independent court/registry evidence.
    Only explicitly co-scoped document event IDs permit an automated cross-record
    contradiction; otherwise the user gets original offsets for case review.
    """
    signals = {
        'cross_exam_denied': (r'未经质证', r'未组织质证', r'未进行质证'),
        'cross_exam_affirmed': (r'均经质证', r'已经质证', r'已组织质证', r'依法质证'),
        'debate_denied': (r'未允许.{0,8}发表.{0,5}辩论', r'不允许.{0,8}辩论', r'应当开庭.{0,6}未开庭'),
        'service_denied': (r'未依法送达', r'未经传票传唤', r'未收到传票'),
    }
    snippets = []
    recognized = ('判决书','裁定书','庭审笔录','证据交换记录','送达回证','起诉状','上诉状','代理词','答辩状','申请书')
    for did, document in docs.items():
        dtype = str(document.get('doc_type') or '未分类')
        if not any(t in dtype for t in recognized): continue
        body = document['body']
        stage = _norm_stage(document.get('stage') or ('一审' if '一审' in dtype else '二审' if '二审' in dtype else ''))
        eid = str(document.get('event_id') or document.get('evidence_id') or '')
        for label, patterns in signals.items():
            for pattern in patterns:
                for match in re.finditer(pattern, body):
                    start, end = max(0,match.start()-45),min(len(body),match.end()+45)
                    snippets.append({'signal':label,'stage':stage or '审级待核','event_id':eid,
                        'doc_id':did,'doc_type':dtype, 'source_root':document.get('source_root') or did,
                        'original_span':[start,end],'original_excerpt':body[start:end],
                        'status':'textual_clue_not_finding',
                        'important_caveat':'需核对完整句否定范围、证据对象、真实性及原文上下文'})
    pairs = []
    for a in snippets:
        if a['signal'] != 'cross_exam_affirmed' or not a['event_id']: continue
        if '判决' not in a['doc_type'] and '裁定' not in a['doc_type']: continue
        for b in snippets:
            if b['signal']!='cross_exam_denied' or not b['event_id'] or b['doc_id']==a['doc_id']: continue
            if a['stage']!=b['stage'] or a['event_id']!=b['event_id']: continue
            if not any(x in b['doc_type'] for x in ('庭审笔录','证据交换记录')):continue
            pairs.append({'stage':a['stage'],'event_id':a['event_id'],
                          'judgment_record':a,'underlying_record':b,
                          'status':'conflicting_texts_need_full_context_and_legality_review'})
    return {'scanned_originals':len(docs),'signals':snippets,'paired_conflicts':pairs,
            'warnings':'文本提示不是法院违法认定；同一事项匹配不足、文书欠缺及否定语需回原始卷宗审查'}


def audit_substantive_procedural_rights(case: dict, docs: dict[str, dict], *, is_other_type: bool = False) -> dict:
    """Actively detect concealed deprivation from structured original-record chains.

    Input aliases: `evidence_chain`, `hearing_rights`, `service_chain`,
    `precedent_submissions`. Missing procedural evidence means unknown,
    never automatic compliance or illegality. Unverified supplied booleans
    create *leads* only. Anchors are checked against exact document offsets.
    """
    leads = []
    seen = set()

    def add(kind: str, stage: str, key: str, facts: list[dict],
            *, violated_condition: str, countercheck: str, affected: list[str] | None = None) -> None:
        fingerprint = (kind, stage, str(key))
        if fingerprint in seen: return
        seen.add(fingerprint)
        anchors = [_verify_anchor(a, docs) for a in facts if isinstance(a, dict)]
        valid = [a for a in anchors if a['verified']]
        rule = RIGHTS_RULES[kind]
        leads.append({
            'right': kind,
            'stage': stage or '审级待识别',
            'related_object': str(key),
            'potential_deprivation': violated_condition,
            'original_records': anchors,
            'verified_source_roots': sorted({a['source_root'] for a in valid}),
            'record_status': 'original_partially_verified' if valid else 'only_assertion_or_incomplete_records',
            'review_status': 'independent_procedural_issue_candidate_not_final_violation',
            'normative_duty': rule['duty'],
            'candidate_civil_retrial_ground': None if is_other_type else rule['civil_ground'],
            'legal_effect': '需独立核对法定构成及程序阶段；说理缺陷或违法线索不等于自动撤销、再审或改判',
            'verification_needed': rule['review'],
            'factual_questions_for_later_check': countercheck,
            'affected_finding_ids': list(affected or []),
            'procedure_impact_chain': ['原始程序行为','诉讼权利行使机会','证据及事实进入裁判的路径','法定救济效果'],
        })

    findings = [f for f in case.get('judgment_findings', []) if isinstance(f, dict)]
    evidence_to_findings = {}
    for f in findings:
        for evid in f.get('evidence_ids', []) or []:
            evidence_to_findings.setdefault(str(evid), []).append(str(f.get('finding_id') or '待识别'))

    for ev in case.get('evidence_chain', []) or []:
        if not isinstance(ev, dict) or not ev.get('evidence_id'): continue
        ident = str(ev['evidence_id'])
        stage = _norm_stage(ev.get('stage'))
        decisive = ev.get('major') is True or ev.get('decisive') is True or bool(evidence_to_findings.get(ident))
        used = ev.get('adopted') is True or ev.get('used_in_judgment') is True
        # Refusal to comment and pre-trial acceptance followed by explanation are
        # statutory exceptions to simplistic 'no hearing -> retrial' reasoning.
        # A procedural exception must be positively anchored in an original record.
        # Unsubstantiated court-side assertions never close the claimant's route.
        opportunity_recorded = (ev.get('opportunity_to_cross_exam') is True and
                                _verify_anchor(ev.get('opportunity_anchor'), docs)['verified'])
        refusal_recorded = (ev.get('refused_to_comment') is True and
                            _verify_anchor(ev.get('refusal_anchor'), docs)['verified'])
        waiver_recorded = (ev.get('waived_after_opportunity') is True and
                           _verify_anchor(ev.get('waiver_anchor'), docs)['verified'])
        recognized_pretrial = (ev.get('pretrial_accepted') is True and
                              ev.get('explained_at_hearing') is True and
                              _verify_anchor(ev.get('pretrial_acceptance_anchor'), docs)['verified'] and
                              _verify_anchor(ev.get('hearing_explanation_anchor'), docs)['verified'])
        statutory_exception = ((opportunity_recorded and (refusal_recorded or waiver_recorded)) or
                               recognized_pretrial)
        if decisive and used and ev.get('cross_examined') is False and not statutory_exception:
            add('cross_exam', stage, ident, [ev.get('anchor'), ev.get('cross_exam_anchor')],
                violated_condition='法院采纳的主要证据标记为未质证，需核对庭审与审前认可记录',
                countercheck='检查审前认可、庭审说明、当事人拒绝发表意见、合法非公开质证及证据是否确属主要证据',
                affected=evidence_to_findings.get(ident))
        # Do not infer missing reasons simply from unmentioned reasons.
        if used and decisive and ev.get('reasoned_evaluation') is False and ev.get('material_objection') is True:
            add('evidence_reasoning', stage, ident, [ev.get('anchor'), ev.get('judgment_reason_anchor')],
                violated_condition='重要证据遭明确异议但裁判认证理由记录为缺失',
                countercheck='逐项查找判决其他部分的整体证据分析及是否已经实质回应，不把无逐证说理等同无质证',
                affected=evidence_to_findings.get(ident))

    for rec in case.get('hearing_rights', []) or []:
        if not isinstance(rec, dict): continue
        stage = _norm_stage(rec.get('stage'))
        key = str(rec.get('hearing_id') or rec.get('event_id') or 'hearing')
        denied = rec.get('debate_allowed') is False or rec.get('severe_restriction') is True
        no_hearing = rec.get('hearing_required') is True and rec.get('hearing_held') is False
        if denied or no_hearing:
            add('debate', stage, key, [rec.get('anchor'), rec.get('opportunity_anchor')],
                violated_condition='庭审记录显示辩论机会被限制或应开庭而未开庭的候选事项',
                countercheck='核对实际陈述机会、依法不开庭情形、庭审全程录音录像和有无有效放弃')

    for rec in case.get('service_chain', []) or []:
        if not isinstance(rec, dict): continue
        stage = _norm_stage(rec.get('stage'))
        key = str(rec.get('service_id') or rec.get('event_id') or 'service')
        if rec.get('default_judgment') is True and (rec.get('summons_legally_served') is False or
                                                   rec.get('served_party') is False):
            add('service_default', stage, key, [rec.get('anchor'), rec.get('judgment_anchor')],
                violated_condition='缺席裁判对应的合法传唤或送达被记录为未完成',
                countercheck='核对代收、公告、电子送达法定条件、当事人实际知悉与参加记录、是否仅为送达证明缺失')
        if rec.get('pleading_copy_served') is False and rec.get('opportunity_to_debate') is False:
            add('debate', stage, key + ':pleading', [rec.get('anchor'), rec.get('hearing_anchor')],
                violated_condition='起诉状或上诉状副本送达异常与辩论机会缺失形成关联',
                countercheck='核查是否属于因违法送达导致无法行使辩论权及后续是否依法纠正')

    # A court's statement that procedure was observed is an assertion requiring
    # comparison with the primary process record, NOT proof of compliance.
    # This catches concealed deficits even when the judgment says "依法质证".
    procedural_statements = {}
    for rec in case.get('procedural_claims', []) or []:
        if not isinstance(rec, dict) or rec.get('completed') is None: continue
        key = (_norm_stage(rec.get('stage')), str(rec.get('check_id') or ''), str(rec.get('event_id') or ''))
        if not key[1]: continue
        anchor = _verify_anchor(rec.get('anchor'), docs)
        if not anchor['verified']: continue
        row = {'record_type': str(rec.get('record_type') or ''), 'completed': rec['completed'],
               'anchor': anchor, 'description': rec.get('description')}
        procedural_statements.setdefault(key, []).append(row)
    for (stage, check_id, event_id), statements in procedural_statements.items():
        court = [x for x in statements if x['record_type'] in ('judgment', '判决书','裁定书') and x['completed'] is True]
        underlying = [x for x in statements if x['record_type'] in ('hearing_minutes', 'service_record','exchange_record', '庭审笔录','送达回证','证据交换记录') and x['completed'] is False]
        if court and underlying:
            kind = {'evidence_hearing':'cross_exam','debate_right':'debate','service':'service_default','summons':'service_default'}.get(check_id)
            if kind:
                add(kind, stage, event_id+':procedural-record-conflict',
                    [dict(doc_id=x['anchor']['doc_id'],start=x['anchor']['start'],end=x['anchor']['end'],exact=x['anchor']['exact']) for x in court+underlying],
                    violated_condition='裁判称程序已完成，但经原文定位的庭审/送达/交换记录显示相反事项',
                    countercheck='比较原始记录完整性、时间顺序、同一事项范围、是否存在后续合法补正及法院陈述来源')

    for rec in case.get('precedent_submissions', []) or []:
        if not isinstance(rec, dict): continue
        if rec.get('submitted_as_argument') is not True or rec.get('court_responded') is not False: continue
        kind = str(rec.get('case_type') or '').lower()
        if kind in ('guiding', '指导性案例', 'guiding_case'):
            right = 'guiding_case_response'
        elif kind in ('in_library', '入库案例', 'case_library'):
            right = 'in_library_case_response'
        else: continue  # Ordinary cases have different response obligations.
        add(right, _norm_stage(rec.get('stage')), str(rec.get('case_id') or 'guiding-case'),
            [rec.get('submission_anchor'), rec.get('judgment_anchor')],
            violated_condition='当事人以特定案例作为诉辩理由提交，裁判回应标记缺失',
            countercheck='核对案例身份、提交时点、法律命题可比性、裁判文书全文与后续回应；非独立自动再审事由')

    return {
        'audited_independent_of_original_court_issues': True,
        'raw_document_procedure_scan': scan_raw_procedure_records(docs),
        'candidate_count': len(leads),
        'candidates': leads,
        'right_types_checked': list(RIGHTS_RULES),
        'principle': '先核程序合法性和诉讼权利实际保障，再核证据及基本事实；缺记录不是自动违法，裁判书自述不是自动合法',
        'retrial_vs_supervision': '每个缺陷先核独立法定再审要件；未达再审要件仍分别评估审判活动监督与说理义务，不能混同',
        'not_an_automatic_finding': True,
    }


# ONE decision ledger reconciles programmatic procedural checks, substantive
# participation rights and basic-fact deficiencies. Avoid repeated independent
# claimant / court explanatory narratives for the same legal issue.
RIGHT_TO_CHECK = {
    'cross_exam': 'evidence_hearing',
    'debate': 'debate_right',
    'service_default': 'summons',
    'evidence_reasoning': 'fact_support',
    'guiding_case_response': 'applicable_law',
    'in_library_case_response': 'applicable_law',
}
ANCILLARY_REASONS = {
    'evidence_reasoning': '认证说理问题不是未经质证；另核基本事实缺乏证据证明或法律适用错误是否分别成立',
    'guiding_case_response': '指导性案例未回应属独立说理义务；仍须另证法定再审事由及裁判影响',
    'in_library_case_response': '入库案例未回应属独立说理义务；仍须另证法定再审事由及裁判影响',
}


def _claimant_relief_for_issue(ground: str | None, kind: str, stage: str,
                               litigation_type: str, case_stage: str) -> dict:
    """Generate rights/effects before any opposing argument. Conditional, never automatic."""
    is_civil = ('刑事' not in litigation_type and '行政' not in litigation_type and
                litigation_type.lower() not in ('criminal', 'administrative'))
    final = any(token in case_stage for token in ('生效','再审','抗诉','检察监督'))
    is_reason_only = kind in ANCILLARY_REASONS
    if not is_civil:
        return {
            'legal_basis': '须依本案刑事或行政的现行法分别核验，禁止直接套用民事第211条',
            'primary_assertion': '主张法院先独立审查原程序违法对诉讼权利及裁判基础的影响',
            'primary_request': '依本案程序阶段向有权机关提出撤销、重新审理、监督纠正等有条件的合法请求',
            'alternative_request': '同步保留实体证据和责任方面的独立纠错请求',
            'target': '依案件类型及程序阶段确定有管辖权的法院/检察机关',
            'filing': '按实际阶段制作程序违法主张及证据索引',
            'status': 'candidate_requires_type_specific_law_and_original_records',
        }
    if is_reason_only:
        return {
            'legal_basis': '该说理义务本身不直接等于民事第211条某项事由；另核第211条第2、6、9项等是否独立成立',
            'primary_assertion': '主张裁判依法回应决定性证据异议或已提交的权威案例与法律命题',
            'primary_request': '请求对有关证据、事实认定及法条适用充分审查并说明理由；符合其他再审事由时另行依法请求再审',
            'alternative_request': '必要时依法申请针对审判活动及说理义务的独立监督，不以此代替裁判监督',
            'target': '本案审级法院；符合条件时向有权检察机关申请监督',
            'filing': '说理义务和裁判影响专项意见及已提交材料原始回证',
            'status': 'independent_reasoning_obligation_needs_effect_link',
            'critical_distinction': ANCILLARY_REASONS[kind],
        }
    is_legal_ground = bool(ground)
    return {
        'legal_basis': ground or '核验适用法条及纠错方式，不虚构独立再审事由',
        'primary_assertion': '主张该缺陷损及当事人依法行使诉讼权利、裁判取证程序或基本事实成立基础',
        'primary_request': ('在满足再审法定条件时，请求依法裁定再审并对受影响裁判依法撤销、改判或发回' if final
                            else '在法定上诉期限内请求二审依法审查该程序或证据违法，依法决定撤销发回或采取对应纠错措施'),
        'alternative_request': '保留主要事实缺乏证据证明、法律适用错误及有关单位民事责任等独立实体请求；符合条件时另行申请检察监督',
        'target': ('有管辖权的再审审查法院；符合法定条件时检察机关' if final
                   else '原审法院依法递交上诉状至有管辖权二审法院'),
        'filing': ('再审申请书及程序违法专项证据目录' if final else '上诉状、程序异议和原始程序证据目录'),
        'status': 'conditional_legal_remedy_not_granted' if is_legal_ground else 'separate_legal_effect_review',
    }



def item_has_statutory_ground(item: dict) -> bool:
    return bool(item.get('legal_ground')) and item.get('kind') not in ANCILLARY_REASONS

def compute_claimant_first_ledger(case: dict, stages: dict, rights: dict,
                                  factual: list[dict]) -> dict:
    """Structural entitlement: normalize once, calculate claimant relief FIRST."""
    lt = str(case.get('litigation_type') or case.get('proceeding_type') or '民事待核')
    case_stage = str(case.get('case_stage') or case.get('procedural_status') or '')
    src = []
    # Original-record candidate outranks an unverified party allegation; no issue
    # is suppressed just because a court asserted compliance in a judgment.
    for item in rights.get('candidates', []):
        kind = str(item['right']);stage = str(item['stage'])
        obj = str(item['related_object'])
        src.append({'kind':kind,'stage':stage,'object_id':obj,
                    'legal_ground':item.get('candidate_civil_retrial_ground'),
                    'source_status':item.get('record_status'),
                    'original_records':item.get('original_records',[]),
                    'description':item.get('potential_deprivation'),
                    'priority':0 if item.get('verified_source_roots') else 1})
    for stage, summary in stages.items():
        for check in summary['checks']:
            if check['review_state'] != 'documented_issue_candidate': continue
            kind=check['check_id']
            src.append({'kind':kind,'stage':stage,'object_id':check['check_id'],
                        'legal_ground':check.get('candidate_civil_retrial_ground'),
                        'source_status':'source_anchored_procedural_issue_requires_norm_check',
                        'original_records':[o['anchor'] for o in check['observations'] if o['anchor']['verified']],
                        'description':check['review_question'],'priority':0})
    for fact in factual:
        if not fact.get('issue_candidates'): continue
        kind = 'fact_support'
        src.append({'kind':kind,'stage':fact.get('stage') or '审级待识别',
                    'object_id':str(fact.get('finding_id') or '待识别'),
                    'legal_ground':CIVIL_GROUNDS['fact_support'] if not any(x in lt for x in ('刑事','行政')) else None,
                    'source_status':'evidence_formation_unverified_not_proved_error',
                    'original_records':[item['anchor'] for item in fact.get('evidence_chain',[]) if item['anchor']['verified']],
                    'description':'基本事实的证据支持与质证、认证过程必须分别复核','priority':1})
    ledger = []
    seen = set()
    for item in sorted(src,key=lambda d:(d['priority'],
                                            0 if item_has_statutory_ground(d) else 1,
                                            d['stage'],d['kind'],d['object_id'])):
        canonical = RIGHT_TO_CHECK.get(item['kind'],item['kind'])
        # The same legal issue and source is consolidated; different actual
        # evidentiary events MUST NOT be merged merely by semantic similarity.
        key=(item['stage'],canonical,item['object_id'])
        if key in seen: continue
        seen.add(key)
        entitlement = _claimant_relief_for_issue(item['legal_ground'],item['kind'],item['stage'],lt,case_stage)
        ledger.append({
            'stage':item['stage'],'issue':canonical,'original_record_object':item['object_id'],
            'positive_proposition':item['description'],
            'source_status':item['source_status'],'original_records':item['original_records'],
            'claimant_assertion':entitlement['primary_assertion'],
            'claimant_request':entitlement['primary_request'],
            'legal_basis_or_verification_needed':entitlement['legal_basis'],
            'alternative_rights_preserved':entitlement['alternative_request'],
            'submission_target':entitlement['target'],'document_to_file':entitlement['filing'],
            'entitlement_status':entitlement['status'],
            'claimed_effect_not_a_finding':True,
        })
    return {
        'priority_rule':'先计算己方可争取的请求、法律效果和取证行动；未经原始记录和法源证明，严禁主动替法院补正、构造合法性理由并关闭路径',
        'positive_routes_first':ledger,
        'candidate_count':len(ledger),
        'no_shorthand_if_missing':'资料缺失需启动调卷、调查取证及期限保全，不得把缺失写成违法，也不得替法院推定程序已经合法',
        'urgency_policy': '先核可用程序和法定期限、再审申请期间及特殊起算规定；不得因独立监察/说理监督而耽误法定上诉、再审救济期限',
        'forbidden_early_operations':['根据原判自行假设程序合法','在救济主张形成前自动替法院解释补正或法定例外','用实体说理抵销独立程序违法','因个人涉嫌犯罪而关闭单位民责'],
        'later_adversarial_review': '仅在己方合法路径完整建立后，基于取得的真实记录测试对方可证明的例外，不将其臆测为既成事实',
    }


def procedural_outcome_rates(case: dict) -> dict:
    """Empirical decision aid, not invented probabilities or causal estimates.

    Expected outcome_cases: case_id, original_source_id, source_verified=True,
    legal_system, case_stage, primary_accepted_ground, eligible_ground,
    retrial_accepted, judgment_vacated, remanded, merits_modified, supervision_corrected.
    Each result is a cohort-specific descriptive conditional frequency.
    """
    data = case.get('outcome_cases', []) or []
    if not isinstance(data,list):raise ValueError('outcome_cases must be list')
    seen = set();chosen=[]
    for r in data:
        if not isinstance(r,dict) or r.get('source_verified') is not True:continue
        cid=str(r.get('case_id') or '')
        root=str(r.get('original_source_id') or '')
        if not cid or not root:continue
        key=cid  # one distinct judicial case, even where multiple sources cite it
        if key in seen:continue
        seen.add(key);chosen.append(r)
    buckets={}
    for r in chosen:
        key=(str(r.get('legal_system') or '待核'),str(r.get('case_stage') or '待核'),
             str(r.get('eligible_ground') or '未标注'))
        buckets.setdefault(key,[]).append(r)
    results=[]
    for (legal_system,stage,ground), rows in sorted(buckets.items()):
        metrics={}
        for attr in ('retrial_accepted','judgment_vacated','remanded','merits_modified','supervision_corrected'):
            observed=[x[attr] for x in rows if type(x.get(attr)) is bool]
            n=len(observed);k=sum(observed)
            metrics[attr]={'denominator_verified_with_outcome':n,'count':k,
                            'observed_rate':round(k/n,5) if n else None,
                            'unit':'proportion','comparable_sample_too_small': n<20,
                            'selection_bias':'仅选中的已公开裁判不能代表全部申请或总体成功率'}
        results.append({'legal_system':legal_system,'case_stage':stage,'ground':ground,
                        'unique_verified_source_cases':len(rows),'metrics':metrics})
    return {'status':'observed_comparable_cases_only' if results else 'no_verified_same_cohort_data',
            'cohorts':results,'total_verified_inputs':len(chosen),
            'caveat':'不能将程序违法检出率、再审启动率、撤销率、实体改判率混用；未证实的影响率和个案胜诉概率不得生成'}

def audit_court_foundation(case: dict, reconstructed: dict | None = None) -> dict:
    """Run before any case reasoning; assess two court levels independently."""
    plan = reconstructed or reconstruct_problem(case)
    if not plan['audit_required']:
        return {'activated': False, 'reason': '无裁判监督场景，仍已执行问题重构', 'first_trial': None, 'second_trial': None}
    docs = _documents(case)
    lit_type = str(case.get('litigation_type') or case.get('proceeding_type') or '待识别')
    is_other_type = ('刑事' in lit_type or '行政' in lit_type or lit_type.lower() in ('criminal','administrative')) and '民事' not in lit_type
    input_records = [x for x in case.get('procedural_events', []) if isinstance(x, dict)]
    for rec in case.get('trial_records', []):
        if not isinstance(rec, dict):
            continue
        stage = _norm_stage(rec.get('stage'))
        # Accept either grouped stage-level checks or flat records.
        for c in rec.get('checks', []):
            if isinstance(c, dict):
                input_records.append(dict(c, stage=stage))
    trial_report = {}
    for stage in ('一审', '二审'):
        checks = []
        stage_records = [r for r in input_records if _norm_stage(r.get('stage')) == stage]
        for check_id, name, civil_ground, evidence_needed in CHECKS:
            matches = [r for r in stage_records if r.get('check_id') == check_id]
            considered = []
            for rec in matches:
                anchor = _verify_anchor(rec.get('anchor'), docs)
                finding = str(rec.get('finding') or rec.get('status') or 'unknown')
                # A named violation can be documented, but legal findings require separate rule testing.
                if anchor['verified'] and finding in ('violation', '违法', 'alleged_violation'):
                    status = 'source_anchored_violation_allegation_requires_norm_check'
                elif anchor['verified'] and finding in ('legal', '合法', 'compliant'):
                    status = 'source_anchored_compliance_allegation_requires_norm_check'
                elif finding in ('violation', '违法', 'alleged_violation'):
                    status = 'unverified_violation_allegation'
                else:
                    status = 'incomplete_or_unverified'
                considered.append({'record_id': rec.get('id'), 'finding_as_submitted': finding,
                                   'audit_state': status, 'anchor': anchor,
                                   'fact_time': rec.get('event_time'),
                                   'legal_source': rec.get('legal_source'),
                                   'description': rec.get('description')})
            has_evidence = any(x['anchor']['verified'] for x in considered)
            checks.append({'check_id': check_id, 'review_question': name,
                           'review_state': ('documented_issue_candidate' if any(x['audit_state'] == 'source_anchored_violation_allegation_requires_norm_check' for x in considered)
                                            else 'source_record_needs_norm_review' if has_evidence else 'not_verified'),
                           'candidate_civil_retrial_ground': None if is_other_type else CIVIL_GROUNDS.get(civil_ground),
                           'required_original_records': evidence_needed,
                           'observations': considered})
        trial_report[stage] = {
            'stage': stage,
            'checked_as_independent_proceeding': True,
            'checks': checks,
            'missing_or_unverified': [x['check_id'] for x in checks if x['review_state'] == 'not_verified'],
            'documented_issue_candidates': [x['check_id'] for x in checks if x['review_state'] == 'documented_issue_candidate'],
        }
    # Independent of procedural stage: test the formation of decisive adjudicative facts.
    independent_facts = []
    evidence = {str(x.get('evidence_id')): x for x in case.get('evidence_chain', []) if isinstance(x, dict) and x.get('evidence_id')}
    for finding in case.get('judgment_findings', []):
        if not isinstance(finding, dict):
            continue
        refs = list(finding.get('evidence_ids', []) or [])
        chain = []
        for evid in refs:
            e = evidence.get(str(evid))
            anchor = _verify_anchor(e.get('anchor'), docs) if e else {'verified': False, 'reason': 'no_evidence_record'}
            chain.append({'evidence_id': str(evid), 'original_verified': anchor['verified'],
                          'source_root': anchor.get('source_root'),
                          'cross_examination': e.get('cross_examined') if e else None,
                          'adopted_in_judgment': e.get('adopted') if e else None,
                          'fact_supported': e.get('supports_finding') if e else None,
                          'legal_acquisition': e.get('legally_obtained') if e else None,
                          'anchor': anchor})
        independent_facts.append({
            'finding_id': finding.get('finding_id'), 'stage': _norm_stage(finding.get('stage')),
            'court_stated_fact_not_assumed_true': finding.get('text'),
            'evidence_chain': chain,
            'issue_candidates': (['major_evidence_no_recorded_cross_examination'] if any(
                e['cross_examination'] is False and e['adopted_in_judgment'] is True for e in chain) else []) +
                (['finding_without_original_support_verified'] if not refs or not all(e['original_verified'] for e in chain) else []),
            'conclusion': '是否证明充分及证据能力须结合完整原卷审查，不能从记录缺失直接推定程序违法',
        })
    rights = audit_substantive_procedural_rights(case, docs, is_other_type=is_other_type)
    # Rights-based requests come FIRST; no speculative court justification is generated.
    claimant_relief = compute_claimant_first_ledger(case, trial_report, rights, independent_facts)
    outcome_rates = procedural_outcome_rates(case)
    cure_records = [x for x in case.get('second_instance_corrections', []) if isinstance(x, dict)]
    cure = [{'check_id': c.get('check_id'), 'specific_remedial_act': c.get('description'),
             'verified_original': _verify_anchor(c.get('anchor'), docs),
             'legal_effect': '待根据具体条款独立判断，不能自动认为二审补正一审全部违法'} for c in cure_records]
    return {
        'activated': True,
        'claimant_relief_first': claimant_relief,
        'empirical_procedural_outcomes': outcome_rates,
        'entry_gate': '独立重建原审裁判是否合法形成，而不是继承原审争议焦点',
        'burden_of_procedural_legality': '分别核查程序有效、当事人实质参与、主要证据依法质证、裁判认证有理由与基本事实充分证明',
        'first_trial': trial_report['一审'],
        'second_trial': trial_report['二审'],
        'decisive_fact_support_audit': independent_facts,
        'independent_substantive_rights_audit': rights,
        'second_instance_cure_not_presumed': True,
        'second_instance_correction_records': cure,
        'normative_sources': {'civil': None if is_other_type else LAW_ORIGINAL,
                              'citation_mode': '仅供核查的法条候选，需按案件类型、行为与裁判发生时间核对有效版本'},
        'next_stage': ['程序异常首先计算己方可主张的救济及最有利请求',
                       '独立审查基本事实证据能力与证明充分性',
                       '实体归责及法律适用三轨并行',
                       '再审/提审/检察监督的期限、权限、法律效果及实务同口径数据比较',
                       '己方路径形成后再查有原始证据支撑的对方抗辩'],
        'no_automatic_violation_or_retrial_finding': True,
    }




# JWZ DELIVERY CONTRACT v1: machine-stable identifiers, original Chinese evidence.
# This is part of the ONE executable entry, not another orchestration engine.
# A graph edge says "review opened", never "analysis completed".
TRACK_CONTRACT = {
    'PERSONAL_CRIMINAL': {
        'review_keys': ('criminal',),
        'effect': '按具体行为人、行为、主客观要件依法争取个人刑事责任审查；不预断犯罪成立',
        'request': '向有权机关提交具名行为、禁止性规范和犯罪构成要件审查请求',
        'recipient': '依人员身份、行为地点及罪名确定的有管辖权公安、军队保卫或检察机关',
        'filing': '刑事控告/监督线索及按事件组织的原始证据索引',
    },
    'UNIT_CIVIL': {
        'review_keys': ('civil',),
        'effect': '分别审查职务代理、表见代理、后续履行确认及单位侵权等条件；争取被代理人或单位依法担责',
        'request': '向有管辖权法院提出或保全单位民事责任主张，并按当前程序制作起诉、上诉、再审的适用请求',
        'recipient': '有管辖权的人民法院，已进入监督程序时另核有权检察机关',
        'filing': '单位民事归责专项意见、诉讼请求及原始证据目录',
    },
    'ORGANIZATIONAL': {
        'review_keys': ('organizational', 'public_supervision', 'party_discipline'),
        'effect': '按实际组织性质、人员身份及法定职权分别审查纪律、监察、领导与组织责任；不推定违法',
        'request': '向有权纪检监察、组织人事或其他主管机关提交具体行为与监督责任线索',
        'recipient': '按军地隶属、组织性质、权限核实的纪检监察及主管单位',
        'filing': '组织监督线索说明、事实时间轴和权责证据索引',
    },
}
DOMAIN_NODE = {
    'PERSONAL_CRIMINAL': 'personal_criminal',
    'UNIT_CIVIL': 'unit_civil',
    'ORGANIZATIONAL': 'discipline_organizational',
}
EXPECTED_OLD_DOMAIN_NAMES = {'个人刑事', '单位民事', '组织党纪监察'}


def build_terminal_delivery_contract(case: dict, original: dict, foundation: dict, goal: str) -> dict:
    """Trace each event through SOURCE→FACT→TRACK→EFFECT→REQUEST→ACTION.

    Refuses an invented success when any downstream track disappears.
    PENDING is an explicit deliverable with an exact gap and lawful next action;
    PENDING is NOT proof of guilt, liability, legal effectiveness, or filing.
    """
    research = original.get('research') if isinstance(original.get('research'), dict) else {}
    graph = research.get('fact_time_graph') if isinstance(research.get('fact_time_graph'), dict) else {}
    core = original.get('core') if isinstance(original.get('core'), dict) else {}
    rows = core.get('chronological_rows') if isinstance(core.get('chronological_rows'), list) else []
    by_event = {str(r['event_id']): r for r in rows if isinstance(r, dict) and r.get('event_id')}
    nodes = {str(n['event_id']): n for n in graph.get('nodes', [])
             if isinstance(n,dict) and n.get('kind')=='event' and n.get('event_id')}
    review_links = {(e.get('from'), e.get('to')) for e in graph.get('edges', [])
                    if isinstance(e, dict) and e.get('kind')=='opens_review'}
    original_events = case.get('events', []) or []
    original_events = sorted(original_events, key=lambda e: (not bool(e.get('time')) if isinstance(e,dict) else True,
                str(e.get('time') or '') if isinstance(e,dict) else ''))
    event_ids = [str(e.get('id')) for e in original_events if isinstance(e,dict) and e.get('id')]
    errors = []
    if len(event_ids)!=len(set(event_ids)) or len(event_ids)!=len(original_events):
        errors.append('INPUT_EVENTS_MISSING_OR_DUPLICATED')
    if original.get('same_fact_network') is not True:
        errors.append('ORIGINAL_ENGINE_FACT_NETWORK_NOT_CONFIRMED')
    if not EXPECTED_OLD_DOMAIN_NAMES <= set(original.get('path_separation') or []):
        errors.append('ORIGINAL_ENGINE_RESPONSIBILITY_TRACK_MISSING')
    graph_domains = set(graph.get('responsibility_domains') or [])
    if set(DOMAIN_NODE.values()) - graph_domains:
        errors.append('FACT_GRAPH_RESPONSIBILITY_DOMAINS_MISSING')
    records = []
    for event in original_events:
        if not isinstance(event,dict) or not event.get('id'): continue
        eid = str(event['id']); row=by_event.get(eid, {}); node=nodes.get(eid, {})
        input_refs = list(event.get('evidence_refs') or [])
        row_refs = list(row.get('evidence_refs') or [])
        node_refs = list(node.get('source_refs') or [])
        anchor_consistent = bool(row and node and
             str(row.get('actor')) == str(event.get('actor')) and
             row_refs == input_refs and node_refs == input_refs)
        if not anchor_consistent:
            errors.append('BROKEN_EVENT_PROVENANCE:'+eid)
        for track,config in TRACK_CONTRACT.items():
            domain=DOMAIN_NODE[track]
            graph_link=('event:'+eid,'domain:'+domain) in review_links
            questions=row.get('tracks') if isinstance(row.get('tracks'),dict) else {}
            questions_list=[questions.get(k,{}).get('question','')
                            for k in config['review_keys']
                            if isinstance(questions.get(k),dict) and questions[k].get('question')]
            proposition=row.get('positive_proposition') if isinstance(row.get('positive_proposition'),dict) else {}
            positive=str(proposition.get('candidate') or '')
            event_action=str(row.get('proposed_action') or '')
            problems=[]
            if not graph_link:problems.append('EVENT_TO_DOMAIN_EDGE_MISSING')
            if not anchor_consistent:problems.append('SOURCE_FACT_BINDING_MISSING')
            if not questions_list:problems.append('TRACK_SPECIFIC_REVIEW_MISSING')
            if not positive:problems.append('POSITIVE_PROPOSITION_MISSING')
            source_records=[{
                'doc_id':ref,
                'source_root': next((str(d.get('source_root') or ref) for d in case.get('documents', [])
                    if isinstance(d,dict) and str(d.get('doc_id'))==str(ref)), None),
                'source_status': 'DOCUMENT_AVAILABLE_UNVERIFIED' if any(
                    str(d.get('doc_id'))==str(ref) and isinstance(d.get('body'),str)
                    for d in case.get('documents',[]) if isinstance(d,dict)) else 'ORIGINAL_NOT_LOADED',
            } for ref in input_refs]
            sources_missing=not input_refs or any(z['source_status']=='ORIGINAL_NOT_LOADED' for z in source_records)
            status='BLOCKED' if problems else ('PENDING_SOURCE' if sources_missing else 'PENDING_LAW_VALIDATION')
            # The source may be present locally while legal force and sufficient proof remain to verify.
            blockers=list(problems)
            if sources_missing:blockers.append('ORIGINAL_EVIDENCE_PENDING')
            blockers.append('LEGAL_ELEMENTS_AND_EFFECTIVE_NORMS_NOT_ADJUDICATED')
            record={
                'event_id':eid, 'event_time':event.get('time'), 'actor_id':str(event.get('actor') or ''),
                'track':track, 'fact_network_node':'event:'+eid,
                'source_records':source_records,
                'positive_proposition':positive, 'specific_review_questions':questions_list,
                'legal_effect_candidate':config['effect'], 'claimant_request':config['request'],
                'recipient_to_verify':config['recipient'], 'document_to_prepare':config['filing'],
                'evidence_action':event_action,
                'transmission_state':status, 'pending_reasons':blockers,
                'legal_conclusion':'NOT_ADJUDICATED', 'filing_status':'NOT_FILED',
                'provenance_verified':anchor_consistent and bool(input_refs),
            }
            records.append(record)
            if problems:errors.append('TRACK_BROKEN:'+eid+':'+track+':'+','.join(problems))
    if not event_ids:errors.append('NO_INPUT_EVENTS_FOR_FACT_TRANSMISSION')
    if set(by_event)!=set(event_ids):errors.append('CORE_EVENT_COVERAGE_MISMATCH')
    if set(nodes)!=set(event_ids):errors.append('GRAPH_EVENT_COVERAGE_MISMATCH')
    expected={(eid,t) for eid in event_ids for t in TRACK_CONTRACT}
    actual={(r['event_id'],r['track']) for r in records}
    if actual!=expected:errors.append('TERMINAL_RECORD_SET_INCOMPLETE')
    # A user-supplied draft need not merge distinct legal proceedings into one filing.
    # Nevertheless, the machine's FULL structured delivery must retain every path.
    proc=foundation.get('claimant_relief_first',{}) if isinstance(foundation,dict) else {}
    proc_routes=proc.get('positive_routes_first',[]) or []
    for item in proc_routes:
        if not item.get('claimant_request') or not item.get('document_to_file'):
            errors.append('PROCEDURAL_REMEDY_NOT_PROPAGATED')
    if any(not all(r.get(k) for k in ('positive_proposition','specific_review_questions',
              'legal_effect_candidate','claimant_request','recipient_to_verify',
              'document_to_prepare')) for r in records):
        errors.append('TERMINAL_EFFECT_OR_ACTION_MISSING')
    status=('BLOCKED' if errors else 'CANDIDATE_CHAIN_COMPLETE')
    return {
        'contract_version':'JWZ_DELIVERY_V1',
        'maintenance_language':'Python+English machine states+JSON Schema+Chinese source law',
        'protected_goal':goal,
        'transmission_status':status,
        'candidate_chain_complete': status=='CANDIDATE_CHAIN_COMPLETE',
        'delivery_ready':False,  # underlying liability elements and legal sources NOT yet adjudicated
        'legally_verified':False, 'actually_filed':False,
        'substantive_assessment_status':'PRELIMINARY_HYPOTHESES',
        'expected_tracks_per_event':list(TRACK_CONTRACT),
        'event_ids_in_order':event_ids,
        'records':records,
        'procedural_remedies_first':proc_routes,
        'blocking_errors':sorted(set(errors)),
        'quality_note':'CANDIDATE_CHAIN_COMPLETE verifies source→event→candidate issue→candidate effect→proposed action linkage, NOT reasoned adjudication; legal sources and real filings must be separately verified.',
    }


def validate_delivery_contract(result:dict)->list[str]:
    """Stdlib runtime invariants; optional full JSON Schema validation in tests."""
    errors=[]
    required={'contract_version','maintenance_language','protected_goal','transmission_status',
              'delivery_ready','candidate_chain_complete','substantive_assessment_status',
              'legally_verified','actually_filed','expected_tracks_per_event',
              'event_ids_in_order','records','procedural_remedies_first','blocking_errors'}
    if not required<=set(result):return sorted('MISSING_'+k for k in required-set(result))
    if result['contract_version']!='JWZ_DELIVERY_V1':errors.append('UNKNOWN_CONTRACT_VERSION')
    if result['transmission_status'] not in ('BLOCKED','CANDIDATE_CHAIN_COMPLETE'):
        errors.append('INVALID_TRANSMISSION_STATUS')
    if result['candidate_chain_complete'] != (result['transmission_status']=='CANDIDATE_CHAIN_COMPLETE'):
        errors.append('CANDIDATE_TRACE_STATE_INCONSISTENT')
    if result['delivery_ready'] is not False:
        errors.append('FALSE_FINAL_DELIVERY_READY')
    if result['legally_verified'] is not False or result['actually_filed'] is not False:
        errors.append('UNSUPPORTED_LEGAL_OR_FILING_CLAIM')
    ids=set(result['event_ids_in_order']);tracknames=set(TRACK_CONTRACT)
    actual=[(x.get('event_id'),x.get('track')) for x in result['records'] if isinstance(x,dict)]
    if len(actual)!=len(set(actual)) or set(actual)!={(eid,t) for eid in ids for t in tracknames}:
        errors.append('TRACK_SET_NOT_EXACT')
    for record in result['records']:
        for key in ('specific_review_questions','positive_proposition','legal_effect_candidate',
                    'claimant_request','recipient_to_verify','document_to_prepare'):
            if not record.get(key) and result['transmission_status']!='BLOCKED':
                errors.append('EMPTY_TERMINAL_FIELD:'+str(record.get('event_id'))+':'+key)
        if record.get('legal_conclusion')!='NOT_ADJUDICATED' or record.get('filing_status')!='NOT_FILED':
            errors.append('UNSUPPORTED_COMPLETION:'+str(record.get('event_id')))
    if result['transmission_status']=='BLOCKED' and not result['blocking_errors']:
        errors.append('BLOCKED_WITHOUT_REASON')
    if result['blocking_errors'] and result['transmission_status']!='BLOCKED':
        errors.append('FALSE_PASS_WITH_BLOCKING_ERRORS')
    if not ids and result['transmission_status']!='BLOCKED':
        errors.append('FALSE_PASS_WITHOUT_EVENTS')
    return sorted(set(errors))


def run_unified_case(case: dict) -> dict:
    reconstructed = reconstruct_problem(case)
    foundation = audit_court_foundation(case, reconstructed)  # MUST run before original court's issues.
    # Invariant: every flagged defect first produces a claimant-side request.
    if foundation['activated']:
        requests=foundation['claimant_relief_first']['positive_routes_first']
        if any(not x.get('claimant_request') for x in requests):
            raise AssertionError('procedural defect cannot proceed without a claimant remedy route')
    orig = Path(__file__).with_name('context_engine.py')
    spec = importlib.util.spec_from_file_location('jwz_original_context_engine', orig)
    if spec is None or spec.loader is None:
        raise RuntimeError('existing context engine unavailable')
    module = importlib.util.module_from_spec(spec)
    # Existing context_engine can import its own dataclasses; register named module.
    import sys
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    working = deepcopy(case)
    if reconstructed['audit_required'] and not working.get('section_weights'):
        # Procedural raw records gain priority, without removing factual/evidence or civil-criminal analysis.
        working['section_weights'] = {'procedure': 2.2, 'facts': 1.3, 'claims': 1.25, 'defense': 1.15,
                                      'issues': 0.8, 'reasoning': 0.9, 'result': 0.8,
                                      'law': 1.2, 'unclassified': 0.35}
    existing = module.run_unified_case(working)  # exactly once; reuse original event and responsibility results.
    terminal = build_terminal_delivery_contract(case, existing, foundation,
                                                 reconstructed['protected_goal_immutable'])
    invariant_failures = validate_delivery_contract(terminal)
    if invariant_failures:
        raise AssertionError('TERMINAL_CONTRACT_INVARIANTS:' + ','.join(invariant_failures))
    return {'terminal_delivery_contract':terminal,
            'problem_reconstruction': reconstructed,
            'independent_court_foundation_audit': foundation,
            'claimant_remedies_before_adversarial_analysis': foundation.get('claimant_relief_first', {}),
            'single_fact_network_liabilities': {'shared_network': existing.get('same_fact_network'),
                'parallel_domains': existing.get('path_separation'),
                'closed_by_procedural_issue': None if terminal['blocking_errors'] else False,
                'terminal_gate': terminal['transmission_status'],
                'terminal_delivery_ready': terminal['delivery_ready'],
                'per_event_per_track_status': [{'event_id':r['event_id'], 'track':r['track'],
                     'status':r['transmission_state']} for r in terminal['records']],
                'errors':terminal['blocking_errors']},
            'original_case_engine': existing,
            'execution_order': ['problem_reconstruction','independent_court_foundation_audit','original_case_engine'],
            'decision_order': ['claimant_remedies_first','independent_liability_triple_tracks',
                               'empirical_remedy_comparison_if_verified','deferred_opposition_stress_test'],
            'rights_preserved': ['质证','辩论','合法送达','程序参与','主要证据认证说理','指导性与入库案例回应','裁判实体责任及各责任路径'],
            'limitations': '文书未提供或来源未核，只产生待核节点；法定再审成立与实体改判须据完整原始记录及有效法源评价'}


def main():
    ap = argparse.ArgumentParser(description='见薇知著：问题重构→两审裁判基础审计→民刑责任独立推理')
    ap.add_argument('--input', required=True)
    ap.add_argument('--output')
    ap.add_argument('--full', action='store_true')
    ns = ap.parse_args()
    case = json.loads(Path(ns.input).read_text(encoding='utf-8'))
    result = run_unified_case(case)
    if not ns.full:
        result = {k:v for k,v in result.items() if k != 'original_case_engine'} | {
            'original_case_engine_summary': {'preserved_paths': result['original_case_engine'].get('path_separation'),
                                            'same_fact_network': result['original_case_engine'].get('same_fact_network')}
        }
    out = json.dumps(result, ensure_ascii=False, indent=2, default=str) + '\n'
    if ns.output:
        Path(ns.output).write_text(out, encoding='utf-8')
    else:
        print(out)


if __name__ == '__main__':
    main()
