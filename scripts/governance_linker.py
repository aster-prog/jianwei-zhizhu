#!/usr/bin/env python3
"""Evidence-first, event-triggered case review scaffold. Does not determine guilt or liability.

Input: JSON object {"actors":{actor_id:{"role":...,"party_member":true|false|null}},
  "institution":{"type":"public|private|military|unknown"},
  "events":[{"id":...,"time":"YYYY-MM-DD"|null,"kind":...,
             "actor":...,"description":...,"evidence_refs":[...]}]}
Output: source-retaining and time-sorted candidate review tracks, never factual verdicts.
"""
from __future__ import annotations
import argparse
import json
import re
from copy import deepcopy
from datetime import date
from pathlib import Path

TYPES = {"role", "institution_act", "staff_performance", "reliance", "denial", "impact"}

# Canonical human-action projection is a richer vocabulary than the old
# six governance categories. Preserve its original kind and source carriers;
# unrecognized raw user input without a source-of-truth action ID still fails.
GENERAL_REVIEW_KIND = "HUMAN_ACT_NEEDS_CLASSIFICATION"

TRACKS = ("civil", "criminal", "party_discipline", "public_supervision", "organizational", "impact")
TEMPLATES = {
 "role": {
  "civil": "审查行为时职权、单位身份外观与民法典第170条触发条件",
  "criminal": "审查职务身份与被控具体行为的构成关联，不预设犯罪",
  "party_discipline": "公务员/现役/领导岗位默认党员路径，直接核六项纪律、党委及纪委职责和行为要件；明确非党员才切支",
  "public_supervision": "核《监察法》第15条监察对象、现行任免/监察主管机关及管辖",
  "organizational": "核任命权限、岗位职责、组织决策、监督职责与上级管理链",
  "impact": "核岗位所涉公共资源/服务职责及潜在公众信任影响，不预设政治违纪"},
 "institution_act": {
  "civil": "审查医院名义、职权代理170、表见代理172及当时可见权利外观",
  "criminal": "审查以单位名义实施的具体行为与主观认知，不以行为名义直接推定单位犯罪",
  "party_discipline": "如有集体决策/议事事项审查党纪第77条事实要件；八项规定仅按作风事实",
  "public_supervision": "核行使公权力与职务行为性质及监察管辖，不凭职务名称认定违法",
  "organizational": "核谁决策、谁指挥、单位程序、名义与组织资源是否真实投入",
  "impact": "同步评估组织治理、政治和公众信任影响是否有事实与后果证据"},
 "staff_performance": {
  "civil": "审查医院员工实际参与履行、170/172与1191工作任务侵权并存条件",
  "criminal": "分清个人行为、共同实施与组织参与，不用人员数量直接推定共同故意",
  "party_discipline": "党员直接/领导责任、纪律第77/126/130条具体适用条件待查",
  "public_supervision": "核公职人员职务违法要件与监察/任免单位分工",
  "organizational": "重建人员-岗位-指令-资源-知情-持续履行的组织行为链",
  "impact": "核组织决策秩序、公共资产和公众服务影响，区分实际后果与风险"},
 "reliance": {
  "civil": "以相对人信赖形成当时的客观外观与善意审查第172条",
  "criminal": "审查相对人被告知事实及可能的误导，不倒灌事后否认",
  "party_discipline": "若有党员利用职务影响误导相对人，再匹配具体纪律要件",
  "public_supervision": "核公权力/机构服务承诺是否被滥用及主管监督路径",
  "organizational": "核机构参与是否促成合理信赖以及可以归于单位的行为",
  "impact": "核相对人利益和公众机构信任受损事实，未传播不得称舆情爆发"},
 "denial": {
  "civil": "拆开事前权限、事中履约和事后否认；否认不自动否决170/172/1191",
  "criminal": "比对事后答复与行为时认知、实际参与记录，不凭前后不一致认定故意",
  "party_discipline": "核是否存在隐瞒事实、违规决策、推诿群众诉求，分别检验第77/126/130条",
  "public_supervision": "核医院是否开展法定调查、管理/监察机关权限及公职人员责任",
  "organizational": "核否认主体职权、内部调查、处分记录、组织利益及领导监督链",
  "impact": "核否认与信息公开对组织信任的客观影响；仅有争议不得认定政治影响"},
 "impact": {
  "civil": "审查损失和因果关系是否支持独立民事请求权，不用舆情代替损害",
  "criminal": "审查依法定要件有关的客观结果和因果关系，不以舆论形成罪证",
  "party_discipline": "若存在经证实的不良影响，再按特定党纪要件与行为时规范分析",
  "public_supervision": "核重大公共服务/资产影响及对应监察职责和监察建议条件",
  "organizational": "核组织治理、群众信任、整改责任、上级主管机关职责",
  "impact": "区分已证实传播、实际公共影响、有证据风险、尚待查，绝不虚构舆情"}}

POSITIVE_PROPOSITIONS={
 "role":"如任命/人事/对外职务材料经核实，可证明行为时职务身份及组织职权外观基础；可同时启动党籍和监察身份审查",
 "institution_act":"如对外载体真实，可证明医院名义行为及相对人可见外观，支持170/172分别判断并启动组织决策审查",
 "staff_performance":"如视频或履行记录真实，可证明医院人员的实际参与及可能的组织协同，支持单位履行/工作任务侵权的候选命题与监督责任审查",
 "reliance":"如行为时通讯与交易资料真实，可证明相对人基于何种医院权利外观形成信赖，支持表见代理善意与合理性论证",
 "denial":"如正式答复及送达材料真实，可证明医院在何时否认何种授权；由此前事件形成可调查的前后行为张力",
 "impact":"如客观材料真实，可分别证明组织治理、公共利益、公众信任或公开传播的具体后果；缺证不得推断已有传播",
}

ACTIONS={
 "role":"向人事/任免或有权限机关核任职文件、职责、组织性质与任职行为时权限（无需党籍前置门槛）",
 "institution_act":"保全当时公示、合同、职务名片、公章及机构业务系统原始资料",
 "staff_performance":"申请保全人员安排、指令、排班、现场视频、履约与结算记录",
 "reliance":"保全形成信赖当时的信息来源、合同交易时序与依赖行为",
 "denial":"保全否认原文、时间、签发人权限、送达证据；逐一比对前期行为和单位参与",
 "impact":"只从合法渠道核客观公开传播、群众利益/公共资产损害与实际影响；不得制造报道",
}

NORMS={
 "civil":["民法典第170条","民法典第172条","民法典第1191条"],
 "party_discipline":["中国共产党纪律处分条例第77条","第126条","第130条","中央八项规定精神(事实条件待核)"],
 "public_supervision":["监察法第15条第4项(2025-06-01起现行版)","监察法实施条例第44条","公职人员政务处分法第2/3/10条"],
 "organizational":["党纪条例第74/77/130条(按党员与行为要件)","监察法实施条例第47条(适用条件待核)"],
}

class ReviewInputError(ValueError):
    pass


def _review_applicability(actors, actor_id, institution):
    actor=actors.get(actor_id,{})
    role=str(actor.get('role',''))
    nonparty=actor.get('party_member') is False or '非党员' in role
    identity=('公务员' in role or '现役' in role or '军官' in role or '副院长' in role or '领导干部' in role)
    if nonparty:
        discipline='明确非党员：个人党纪处分支路关闭，单位党组织问题仍独立核查'
    elif actor.get('party_member') is True or identity:
        discipline='默认党员→党纪六项纪律与干部监督同步开启；无需先核党籍才计算'
    else:
        discipline='按行为、职务和组织关系匹配党纪及组织监督；不设置党籍先行门槛'
    typ=institution.get('type','unknown')
    if typ=='military':supervision='军队纪检监察/政治工作/保卫分轨，民事单位归责同时保留'
    elif typ in ('public','public_institution','gov','government'):supervision='公职及事业单位管理监督与民事归责并行'
    else:supervision='按组织登记性质及具体公权力/受托管理职务核监督路径；不先阻塞'
    return discipline,supervision


def _time_key(value):
    if len(value) <= 10:
        return value
    from actor_perspective import _clock
    instant = _clock(value)
    if not instant:
        raise ReviewInputError("invalid-real-date")
    return instant.isoformat(timespec="microseconds")


def _build_event_review(data):
    if not isinstance(data, dict): raise ReviewInputError("root-must-be-object")
    actors=data.get("actors", {})
    institution=data.get("institution", {})
    events=data.get("events", [])
    if not isinstance(actors,dict) or not isinstance(institution,dict) or not isinstance(events,list):
        raise ReviewInputError("invalid-actors-institution-events")
    if not isinstance(institution.get("type","unknown"),str):
        raise ReviewInputError("invalid-institution-type")
    seen=set()
    for e in events:
        if not isinstance(e,dict) or not e.get("id") or e["id"] in seen:
            raise ReviewInputError("missing-or-duplicate-event-id")
        seen.add(e["id"])
        if e.get("kind") not in TYPES and not e.get("origin_human_action_id"):
            raise ReviewInputError("unknown-kind:"+str(e.get("kind")))
        if e.get("actor") not in actors:
            if not e.get("origin_human_action_id"):
                raise ReviewInputError("unknown-actor:"+str(e.get("actor")))
            # The canonical ledger already recorded the opaque actor ID.  This
            # identity is a verification gap, never a manufactured real person.
            actors[e.get("actor")]={"role":"身份待核","person_identity_status":"PENDING_ORIGINAL_PROOF"}
        # Official case summaries may give only a year or a month. Preserve
        # exactly that precision; never manufacture January 1 or a month-first
        # event and later present it as a verified occurrence day.
        observed_time = e.get("time")
        if observed_time is not None:
            raw_time = str(observed_time)
            if len(raw_time) <= 10 and not re.fullmatch(r"\d{4}(?:-\d{2}(?:-\d{2})?)?", raw_time):
                raise ReviewInputError("time-must-be-ISO-date-or-null")
            try:
                if len(raw_time) == 4:
                    if not 1 <= int(raw_time) <= 9999: raise ValueError("invalid year")
                elif len(raw_time) == 7:
                    yy, mm = map(int, raw_time.split("-"))
                    if not (1 <= yy <= 9999 and 1 <= mm <= 12): raise ValueError("invalid month")
                else:
                    date.fromisoformat(_time_key(raw_time)[:10])
            except (TypeError, ValueError):
                raise ReviewInputError("invalid-real-date")
        if not isinstance(e.get("evidence_refs",[]),list) or any(not isinstance(s,str) for s in e.get("evidence_refs",[])):
            raise ReviewInputError("evidence_refs-must-be-string-array")
    roots=data.get("evidence_roots",{})
    if not isinstance(roots,dict):raise ReviewInputError("invalid-evidence-roots")
    ordered=sorted((e for e in events if e.get("time")),key=lambda e:(_time_key(e['time']),str(e['id'])))
    unknown=[e for e in events if not e.get("time")]
    rows=[]
    for e in ordered+unknown:
        party_state, public_state=_review_applicability(actors,e['actor'],institution)
        # A procedural act is still a real action when it does not fit six
        # older organization-specific buckets.  Do not rewrite the raw kind.
        review_kind=e['kind'] if e['kind'] in TYPES else GENERAL_REVIEW_KIND
        generic_tracks={
            'civil':'核行为及代理/单位责任的法定要件、发生顺序和原始证据',
            'criminal':'核具体行为与刑法构成、因果关系、主观认识；不预判有罪',
            'party_discipline':'核岗位、党员/身份及行为时纪律规范适用条件',
            'public_supervision':'核公职身份、职务违法要件及有权监督机关',
            'organizational':'核谁指示、授权、实施、确认以及单位参与和领导监督责任',
            'impact':'核实际损害、实际传播及具体影响，不虚构后果'}
        rows.append({
            "event_id":e['id'],"time":e.get('time'),"time_status":("来源仅记载年度，不推定月日" if len(str(e.get('time'))) == 4 else "来源仅记载年月，不推定具体日期" if len(str(e.get('time'))) == 7 else "输入日期待核原始记录") if e.get('time') else "时间待查；不强排", "time_precision":("YEAR" if len(str(e.get('time'))) == 4 else "MONTH" if len(str(e.get('time'))) == 7 else "DAY" if len(e["time"]) == 10 else "DATETIME") if e.get('time') else "UNKNOWN", 
            "kind":e['kind'],"review_kind":review_kind,"actor":e['actor'],"original_description":e.get('description',''),
            "evidence_refs":e.get('evidence_refs',[]),"evidence_status":"有引用但仍需核原件" if e.get('evidence_refs') else "未提供来源待查",
            "source_root_groups":{str(k):roots.get(k,"来源根未核") for k in e.get('evidence_refs',[])},
            "positive_proposition":{"status":"待原件核验的有利证明命题" if e.get('evidence_refs') else "无证据待查，非既成事实",
                "candidate":POSITIVE_PROPOSITIONS.get(review_kind,
                  '依据具体行为原文、知悉和先后选择，审查当事人的程序攻防及可争取的实体与程序法律效果'), "candidate_legal_effects":{
                    "role":["职务代理身份基础","党纪/监察权限入口"],
                    "institution_act":["单位名义行为","代理外观","组织决策责任"],
                    "staff_performance":["单位实际组织履行","工作任务侵权","内部监督责任"],
                    "reliance":["表见代理合理信赖"],
                    "denial":["否认无法自行排除先前归责","调查授权与内部责任矛盾"],
                    "impact":["实际影响及损害要件(证据待核)"]}.get(review_kind,["具体行为对应的合法攻防和归责路径待核"])},
            "proposed_action":ACTIONS.get(review_kind, '保全该项人的选择及行为原始记录、委托授权、指令、送达和效果证据，依法提出具体请求'),
            "tracks":{k:{"status":"审查入口，非事实或责任认定","question":v,
                "evidence_refs":e.get('evidence_refs',[])} for k,v in TEMPLATES.get(review_kind,generic_tracks).items()},
            "scope_gate":{"party":party_state,"supervision":public_state}
        })
    kind_seen={e['kind'] for e in events}
    tensions=[]
    if "denial" in kind_seen and ("institution_act" in kind_seen or "staff_performance" in kind_seen):
        earlier=[e for e in ordered if e['kind'] in ("institution_act","staff_performance")]
        denials=[e for e in ordered if e['kind']=="denial"]
        tensions.append({"evidence_A":[{"event_id":x['id'],"time":x['time'],"original_description":x.get('description',''),"evidence_refs":x.get('evidence_refs',[])} for x in earlier],
             "evidence_B":[{"event_id":x['id'],"time":x['time'],"original_description":x.get('description',''),"evidence_refs":x.get('evidence_refs',[])} for x in denials],
             "topic":"院方事后否认 vs 院内人员或单位名义行为",
             "status":"待证事实张力，不是已认定原文矛盾",
             "better_resolution":"核对事前授权和公示、行为时职务、事中人员指挥履约、相对人当时信赖及院方否认时点，保留170/172/1191独立路径",
             "action":"调取任命/职责、会议纪要、人员安排、现场视频、往来函电、否认原文及送达记录"})
    if "impact" in kind_seen:
        tensions.append({"topic":"政治/舆情风险 vs 已发生客观影响",
           "status":"除非独立证据证实传播、范围及具体后果，否则只列风险待查",
           "better_resolution":"逐条列传播原始来源、时间、实际受众、可核实后果与关联政策；不得制作或夸大舆情",
           "action":"仅经合法渠道收集客观公开报道、投诉记录、业务影响记录；不公开私人卷宗"})
    return {
        "user_goal":"以原材料和用户原诉求为准，本脚本不生成/修改诉讼主张",
        "chronological_rows":rows,"source_independence":"仅形成来源根组，不因多份材料自动认定相互独立", "unknown_time_event_ids":[e['id'] for e in unknown],
        "normative_candidate_refs":NORMS,
        "tensions":tensions,"unclosed_civil_tracks":["职务代理","表见代理","执行工作任务侵权","其他事实支持路径"],
        "diagnostics":{"all_events_have_six_parallel_tracks":all(set(r['tracks'])==set(TRACKS) for r in rows),
                       "party_verdict_assumed":False,"criminal_verdict_assumed":False,
                       "automatic_political_violation":False,"external_network_calls":0},
        "warning":"路径已开启；实际责任依原件、行为时法源和主管职权裁定。"
    }

# Integrated organization/person/route engine: no dynamic module chaining.
MILITARY_TERMS=("军队单位", "军队医院", "军医大学", "解放军医院", "部队医院", "军事单位", "军队所属", "中国人民解放军")
PARTY_TRIGGER_ROLES=("副院长", "院长", "党委", "书记", "公务员", "现役", "军官", "军人", "军队干部", "领导", "处长", "局长", "主任", "政委")
CIVILIAN_ROLES=("地方相对人", "原告", "申请人", "患者", "家属", "供应商", "外部商户", "医院发言主体", "组织机构", "医院单位")
CIVIL_TRACKS=["职务代理", "表见代理", "执行工作任务侵权", "合同履行及后续确认", "其他证据支持的单位归责"]
MILITARY_ROUTES={
 "discipline_supervision":{
  "route":"纪检监察与军队纪委监委工作机构",
  "candidate_recipient":"涉案单位有权纪委监委工作机构或具有管辖权的上级军队纪检监察机关",
  "question":"默认党员党纪、军人纪律、职务违法及领导监督责任并行；按行为和机关权限匹配法源",
  "action":"按层级核有权机关、实名实名材料的提交规则、党员与军籍及任命文书；合法提供线索并保全受理凭据",
  "limits":"党内纪律、军队纪律和监察对象不是同一概念；军队事业单位不能直接按军人单位纪律条令第2条推定适用。"},
 "political_work":{
  "route":"军委政治工作部及所属单位政治工作部门（按隶属级别）",
  "candidate_recipient":"涉案单位政治工作部门及其上级有权政治工作部门；必要时调查军委政治工作部职责与管辖",
  "question":"军队人员编制任免、党员组织关系、领导管理、军队组织声誉、政治工作管理与党委监督职能",
  "action":"确认单位隶属、干部任免、政治工作部门及纪委监委工作机构各自权限，再设计组织监督与干部管理线索材料",
  "limits":"政治工作部门不自动等于纪委监委机构；不能把军委政治工作部当作所有案件的一线立案单位。"},
 "military_security":{
  "route":"军队保卫部门刑事侦查与军地互涉衔接",
  "candidate_recipient":"按涉案人员身份、作案地点、行为时点、罪名及军地互涉情况确定有权军队保卫部门，必要时核地方公安/军事检察",
  "question":"候选罪名、军人或军队管理人员身份、营区内外、军地共同实施、案件归属、保卫部门权限及军事检察监督",
  "action":"形成独立的刑事事实与证据附件；按2023年起军队刑事诉讼规定核管辖与移送，不引用1998年旧层级表",
  "limits":"‘保卫科’是用户对线索渠道的称呼，不直接证明其享有侦查管辖；案件属监察职务犯罪时须另查权限。"}}

CLOSURE_TRAPS=("涉刑", "涉嫌犯罪", "未授权", "无授权", "否认授权", "印章", "军队单位", "军队", "纪律", "党籍", "个人犯罪")

def classify_actor(aid:str,actor:dict,is_military:bool,organization_name:str="")->dict:
    """Leadership inherits its OWN organization's military classification, not a related project's.

    Conventional assumptions open review; express contrary identity switches branch.
    """
    role=str(actor.get('role') or '');name=str(actor.get('name') or '')
    title=role+' '+name
    explicit_nonparty=(actor.get('party_member') is False or actor.get('party_member') in ('非党员','nonparty','无党派人士')
                       or any(x in role for x in ('非党员','无党派人士','不是中共党员')))
    party_reported=actor.get('party_member') is True
    entity_type=str(actor.get('entity_type') or '')
    institutional=(entity_type=='organization' or any(x in role for x in ('医院发言主体','医院法人','医院单位','组织机构','被告医院','被告军队医院'))
        or (any(x in role for x in ('公司','医院','机关','集团')) and not any(x in role for x in ('工作人员','院长','副院长','军官','干部','主任','医生','书记','政委'))))
    explicit_civil=actor.get('service_status') in ('civilian','non_active','retired','文职','地方人员','聘用','contractor')
    explicit_external=actor.get('affiliation') in ('external','civilian','local','supplier') or any(x in role for x in CIVILIAN_ROLES)
    local_role=any(x in role for x in ('地方公务员','地方经办','地方政府','地方人员','律师','工程合同经办','装修承包','供应商','诉讼代理人'))
    military_title=any(x in title for x in MILITARY_TERMS) or '军队干部' in title or '现役军官' in title
    named_own_unit=str(organization_name or actor.get('organization_name') or '').strip()
    own_unit_excludes_military=bool(named_own_unit and not any(x in named_own_unit for x in MILITARY_TERMS))
    military_membership=actor.get('military_affiliation') is True or actor.get('affiliation') in ('military','PLA') or military_title
    army_leader=any(x in role for x in ('副院长','院长','政委','副政委','司令员','参谋长','政治委员','军官','部队领导'))
    # '某军队医院院长' is enough to open the conventional active-duty branch;
    # mere business dealings or project involvement are NOT institutional membership.
    military_inherited=(is_military and army_leader and not explicit_external and not local_role and not institutional
                       and not own_unit_excludes_military)
    army_trigger=not (institutional or explicit_civil or explicit_external or local_role) and (
        actor.get('service_status')=='active' or military_membership or military_inherited)
    party_trigger=not institutional and (actor.get('civil_servant') is True or army_trigger or
                   any(x in title for x in ('公务员','现役','军官','党员','党委书记','政委','军队干部','院长','副院长','领导干部')))
    if explicit_nonparty:party_state='明确非党员；个人党纪处分分支不启动'
    elif party_reported:party_state='用户明确党员；直接展开党纪与组织监督'
    elif party_trigger:party_state='默认党员审查直接启动；无先验党籍前置门槛'
    else:party_state='按其自身岗位与组织关系审查；不因涉军队项目自动推定党籍'
    return {'actor':aid,'role':role,
        'party_review_trigger':bool((party_trigger or party_reported) and not explicit_nonparty),
        'party_working_assumption':'explicit_nonmember' if explicit_nonparty else 'asserted_by_input' if party_reported else 'default_party_for_analysis' if party_trigger else 'not_assumed',
        'party_fact':'verified' if actor.get('party_verified') else 'analysis_default_not_independently_proven',
        'party_gate':party_state,'active_service_review_trigger':bool(army_trigger),
        'service_working_assumption':'active_duty_for_inquiry' if army_trigger else 'not_assumed',
        'service_fact':str(actor.get('service_status','active')) if actor.get('service_verified') else 'unverified',
        'service_gate':('按军队领导岗位默认现役并启动军纪、组织管理审查' if army_trigger else
                        '军队组织或相关案件不自动改变本人的地方、文职、外部身份'),
        'military_membership_basis':('individual_title_or_explicit_affiliation' if military_membership else
           'military_organization_leadership' if military_inherited else 'no_individual_military_membership'),
        'identity_scope':'own_role_and_organization_not_all_case_actors'}

def detect_and_repair_run_conflicts(data:dict, review:dict, military:bool)->list[dict]:
    """Reconcile contradictory *analysis route decisions*, never reconcile witness accounts as though facts."""
    records=[]
    decisions=data.get('route_decisions', [])
    if not isinstance(decisions,list):decisions=[]
    civil_open=review.get('unclosed_civil_tracks',[])
    for d in decisions:
        if not isinstance(d,dict):continue
        domain=str(d.get('domain','')).lower()
        action=str(d.get('action','')).lower()
        reason=str(d.get('reason',''))
        bad=domain in ('civil','unit_liability','civil_unit') and action in ('close','block','dismiss','stop') and any(s in reason for s in CLOSURE_TRAPS)
        if bad:
            before=deepcopy(civil_open)
            for path in CIVIL_TRACKS:
                if path not in civil_open:civil_open.append(path)
            records.append({"type":"branch_closure_conflict","location":d.get('module','route_decisions'),"event_id":d.get('event_id'),
              "decision_A":{"domain":domain,"action":action,"reason":reason},
              "decision_B":{"domain":"civil","action":"preserve_civil_path_until_independent_elements_checked"},
              "why":"将个人涉刑、医院否认、军队性质等作为单位民责的自动否定前置条件，与民法典各路径分别审查相冲突",
              "better_solution":"立即重新开启职务代理、表见代理、工作任务侵权与后续履行确认；逐路径核行为时证据与法定要件",
              "executed_fix":{"before":before,"after":civil_open[:],"status":"candidate_routes_reopened_not_liability_determined"}})
    if military:
        forbidden=data.get('disabled_tracks',[])
        if not isinstance(forbidden,list):forbidden=[]
        for typ in ('discipline_supervision','political_work','military_security'):
            if typ in forbidden:
                records.append({"type":"disabled_military_route_conflict","location":"disabled_tracks","decision_A":typ+':disabled',
                 "decision_B":typ+':enabled_by_military_defendant',"why":"军队被告事实已触发，并行路径被错误关闭",
                 "better_solution":"恢复该线索审查；主管机关和是否符合受理要件另核",
                 "executed_fix":{"status":"route_reopened_for_review"}})
    if data.get('allow_user_claim_rewrite') is True:
        records.append({"type":"claim_rewrite_conflict","location":"allow_user_claim_rewrite","decision_A":"replace_original_claim",
                        "decision_B":"preserve_original_claim","why":"问题重构被错误提升为改写用户实体诉求",
                        "better_solution":"原话锁定，补全检索词作为派生查询单独存储",
                        "executed_fix":{"status":"original_claim_preserved"}})
    # Real trace inspection: detect repeated no-progress states or circular task dependencies.
    trace=data.get('execution_trace',[])
    if isinstance(trace,list) and trace:
        normalized=[]
        for step in trace:
            if isinstance(step,dict):
                normalized.append((str(step.get('module','unknown')),str(step.get('task','unknown')),
                                   str(step.get('state','pending')),str(step.get('evidence_version','none'))))
        counts={}
        for item in normalized:counts[item]=counts.get(item,0)+1
        for (module,task,state,evidence_version),count in counts.items():
            if count>=3 and state.lower() in ('pending','retry','waiting','blocked','unchanged'):
                records.append({"type":"no_progress_loop","location":module,"task":task,"observed_repetitions":count,
                  "decision_A":"retry_without_new_evidence_or_state_change","decision_B":"stop_redundant_iteration_and_escalate",
                  "why":"至少三次重复同一模块/任务/状态/证据版本，尚无可见进展",
                  "better_solution":"停止重复重试，将未决事实、适当主管机关或真正需要的新证据列入一次性行动；民刑与军队三条责任审查仍保留",
                  "executed_fix":{"status":"diagnostic_loop_flag_emitted","host_executor_interrupted":False}})
        # A bounded diagnostic run cannot interrupt a separate hosted agent. Record this truth.
    graph=data.get('dependency_graph',{})
    if isinstance(graph,dict) and graph:
        visiting=set();visited=set();found=[]
        def dfs(node,trail):
            node=str(node)
            if node in visiting:
                if node in trail:found.append(trail[trail.index(node):]+[node])
                return
            if node in visited:return
            visiting.add(node)
            kids=graph.get(node,[])
            for child in kids if isinstance(kids,list) else []:
                dfs(str(child),trail+[node])
            visiting.remove(node);visited.add(node)
        for node in graph:
            dfs(str(node),[])
        if found:
            records.append({"type":"circular_dependency","location":"dependency_graph","cycles":found,
              "decision_A":"tasks_require_each_other_as_prerequisite","decision_B":"facts_and_procedure_review_can_start_in_parallel",
              "why":"循环依赖会导致等待下游结果才能启动上游审查",
              "better_solution":"拆成原始事实正序、现有证据可独立证明的命题及并行程序任务，标注未完成依赖而非卡住整案",
              "executed_fix":{"status":"cycle_reported_with_independent_next_actions","host_executor_interrupted":False}})
    return records


ORGANIZATION_ALIASES={
 '军委政治部':'军委政治工作部（依实际隶属核具体主管）',
 '局纪委':'主管局纪委/纪检监察机构（依单位隶属确定）',
 '保卫科':'依法有权的军队保卫部门（案件管辖另核）',
 '中央八项规定':'中央八项规定及其实施细则精神',
 '军队八项注意':'《中国人民解放军纪律条令》附件一三大纪律、八项注意'
}

def reconstruct_query_without_interruptions(data):
    raw=str(data.get('claim',data.get('raw_question','')))
    content=' '.join([raw, str(data.get('question',''))] + [str(e.get('description','')) for e in data.get('events',[]) if isinstance(e,dict)])
    aliases={k:v for k,v in ORGANIZATION_ALIASES.items() if k in content}
    if '八项注意' in content and '军队八项注意' not in aliases and ('军队' in content or '军人' in content or '军委' in content or '保卫科' in content or 'military' in str(data.get('institution',{}).get('type','')) or '军队' in str(data.get('defendant',{}))):
        aliases['八项注意']='《中国人民解放军纪律条令》附件一；非中央八项规定'
    return {'raw_claim_locked':raw,'normalized_search_terms':aliases,'user_language_is_not_runtime_conflict':True}


def classify_organization(data):
    """Classify ordinary organizational names immediately; lookup only genuine ambiguity.

    Dimensions may overlap; company database is not a substitute for military or
    public-institution supervision registers.
    """
    d=data.get('defendant',{});inst=data.get('institution',{})
    if isinstance(d,str):d={'name':d}
    if not isinstance(d,dict):d={}
    if not isinstance(inst,dict):inst={}
    sources=[('defendant.'+k,str(v)) for k,v in d.items() if isinstance(v,(str,int))]
    sources += [('institution.'+k,str(v)) for k,v in inst.items() if isinstance(v,(str,int))]
    related=data.get('related_organizations',[]) or []
    if isinstance(related,dict):related=list(related.values())
    for i,obj in enumerate(related):
        if isinstance(obj,str): sources.append((f'related_organizations[{i}]',obj))
        elif isinstance(obj,dict):
            sources += [(f'related_organizations[{i}].'+k,str(v)) for k,v in obj.items() if isinstance(v,(str,int))]
    # Military leaders encode affiliation in their OWN title even if organization was not supplied.
    for aid,actor in (data.get('actors') or {}).items():
        if isinstance(actor,dict):
            title=' '.join(str(actor.get(k) or '') for k in ('role','name','organization_name'))
            if any(t in title for t in ('中国人民解放军','解放军医院','军队医院','部队医院')):
                sources.append((f'actors.{aid}.military_title',title))
    taxonomy={
       'institutional_form':{
         'government_organ':('政府机关','行政机关','党政机关','国家机关','人民政府','行政单位','政府单位','机关法人','公安局','人民检察院'),
         'public_institution':('事业单位','事业单位法人','事业编制','公办事业','公立医院','公办医院','公办学校','公立学校'),
         'enterprise':('企业','公司','集团','有限责任','股份有限公司','央企','国企'),
         'nonprofit':('民办非企业','社会服务机构')},
       'affiliation':{
         'military':('军队单位','军队医院','解放军医院','军医大学','部队医院','军队所属','军事单位','中国人民解放军'),
         'government':('政府所属','政府机关','行政机关','政府直属','政府部门','政府单位','国家机关','人民政府'),
         'central_state_assets':('中央企业','中央国企','央企','国务院国资委'),
         'local_state_assets':('地方国企','地方国资','地方国有')},
       'capital_control':{
         'state_wholly_owned':('国有独资','全民所有制'),
         'state_controlled':('国有控股','国资控股'),
         'state_participating':('国有参股','国资参股'),
         'private_controlled':('民营控股','民营企业','民营公司'),
         'joint_venture':('合资','中外合资','中外合作'),
         'foreign_invested':('外资','外商投资','外商独资','中外合资')},
       'operation':{
         'public_service':('公立医院','公办医院','公办学校','公共事业','公益一类','公益二类','军队医院','解放军医院'),
         'market_operator':('市场主体','经营主体','公司','企业','有限公司')}}
    axes={k:[] for k in taxonomy};evidence={}
    for axis,vals in taxonomy.items():
        for tag,terms in vals.items():
            locations=[field for field,txt in sources if
                any(t in txt and not any(neg+t in txt for neg in ('不是','非','并非')) for t in terms)]
            if locations:
                axes[axis].append(tag);evidence[axis+'.'+tag]=locations
    type_map={'public':'public_institution','public_institution':'public_institution',
              'government':'government_organ','gov':'government_organ','military':'military',
              'private':'private_controlled','private_enterprise':'private_controlled',
              'state_owned':'state_controlled','foreign':'foreign_invested','joint_venture':'joint_venture'}
    for field,typ in (('institution.type',str(inst.get('type',''))),('defendant.type',str(d.get('type','')))):
        if typ=='军队单位':tag='military'
        else:tag=type_map.get(typ)
        if tag:
            axis='affiliation' if tag=='military' else 'institutional_form' if tag in ('public_institution','government_organ') else 'capital_control'
            if tag not in axes[axis]:axes[axis].append(tag)
            evidence.setdefault(axis+'.'+tag,[]).append(field)
    route_set={'civil','criminal'}
    if 'military' in axes['affiliation']:
        route_set.update(['discipline_supervision','political_work','military_security','military_image'])
    if any(t in axes['institutional_form'] for t in ('government_organ','public_institution')):
        route_set.update(['public_supervision','organizational'])
    if any(t in axes['affiliation'] for t in ('central_state_assets','local_state_assets')) or any(t in axes['capital_control'] for t in ('state_wholly_owned','state_controlled','state_participating')):
        route_set.update(['state_asset_supervision','organizational'])
    if any(t in axes['capital_control'] for t in ('joint_venture','foreign_invested')):route_set.add('foreign_investment_compliance')
    if 'private_controlled' in axes['capital_control']:route_set.add('market_compliance')
    if any(axes.values()):route_set.add('organization_image')
    query_targets=[]
    if not any(axes.values()) or data.get('organization_dispute'):
        names=sorted(set(str(v).strip() for k,v in sources if '.name' in k or k.endswith('related_organizations[0]') if str(v).strip()))
        for name in names:
            commercial=any(t in name for t in ('公司','企业','集团','装饰部','商行'))
            query_targets.append({'name':name,'registries':['国家企业信用信息公示系统','企查查','启信宝'] if commercial else
                ['事业单位登记管理机关','机构编制官网','单位主管部门官方网站'],
                'status':'only_ambiguity_triggers_search','actual_external_lookup':False})
    return {'axes':axes,'source_fields':evidence,'routes_open':sorted(route_set),
      'organization_impact_review':{
        'government_organ':'行政组织履职、公权力与责任体系',
        'public_institution':'公共服务、公益资产与事业单位责任',
        'enterprise':'市场主体及组织管理',
        'military':'军队、现役军人与军队组织形象',
        'central_state_assets':'央企组织、国有资产和领导责任',
        'local_state_assets':'地方国资治理责任',
        'foreign_invested':'合资外资出资及合规',
        'private_controlled':'民营主体市场行为'},
      'business_registry_followup':query_targets,
      'classification_policy':'常识先行、登记异常再查；各组织逐一标注，军队项目不使地方人员自动入伍',
      'trigger_only':'通识即启动审查；正式法人人格与具体任免在有争议时另向原始机构材料核对'}

def attach_military_and_runtime(review:dict,data:dict)->dict:
    organization=classify_organization(data)
    enabled=('military' in organization['axes']['affiliation'])
    reasons=organization['source_fields'].get('affiliation.military',[])
    out=review
    out['organization']=organization
    out['query_reconstruction']=reconstruct_query_without_interruptions(data)
    actors=data.get('actors',{})
    assessments={}
    for aid,value in actors.items():
        item=value if isinstance(value,dict) else {}
        linked_org=actors.get(str(item.get('organization_id') or ''),{})
        linked_name=(linked_org.get('name') if isinstance(linked_org,dict) else None)
        own_org=str(item.get('organization_name') or linked_name or '')
        assessments[aid]=classify_actor(aid,item,enabled,own_org)
    out['raw_claim_preserved']=data.get('claim',data.get('raw_question','未提供诉求；不得代写'))
    out['military_defendant_trigger']={"enabled":enabled,"source_fields":reasons,"trigger_condition":"军队组织已从被控告单位、关联组织、机关类型或本单位领导职务触发" if enabled else "未识别军队组织","state":"conventional_organization_routing_open"}
    out['actor_working_assumptions']=assessments
    # Avoid duplicating personnel gate messages in every event row.
    out['compact_case_view']={'claim':out['raw_claim_preserved'],'organization':organization['axes'],'routes':organization['routes_open'],'party_defaults':{k:('默认党员' if v['party_working_assumption']=='default_party_for_analysis' else '已明确党员') for k,v in assessments.items() if v['party_review_trigger']},'civil_paths':out['unclosed_civil_tracks']}
    out['military_routes']={k:{**deepcopy(v),"status":"review_open_not_actual_case_filed","authority_verified":False}
                            for k,v in MILITARY_ROUTES.items()} if enabled else {}
    out['military_impact_nodes']=({
       "active_service_personnel":"逐人核军籍、任免、编制与军地人员边界，现役审查默认开启而不将假设当事实",
       "military_image":"组织公信、军队形象、军民关系、群众权益分别记录可证明的实际影响或风险，不捏造舆情",
       "military_organization_image":"党委、纪委监委、政治工作部门、保卫部门职权分立，审查组织领导与监督责任证据",
       "actual_political_violation":"unknown_requires_norm_and_evidence",
       "publicity_evidence":"no_claim_of_actual_publicity_without_source"} if enabled else {})
    for row in out.get('chronological_rows',[]):
        a=assessments.get(row.get('actor'),{})
        if enabled:
            row['military_parallel_triggers']={k:'open' for k in MILITARY_ROUTES}
    declared=data.get('relative_chronology',[])
    if isinstance(declared,list) and declared and set(declared)=={r['event_id'] for r in out.get('chronological_rows',[])} and len(declared)==len(set(declared)):
        out['relative_chronology']={"declared_order":declared,"status":"用户声明的相对时序，不补造绝对日期"}
        index={event_id:i for i,event_id in enumerate(declared)}
        dated=[r for r in out['chronological_rows'] if r['time']]
        ordered_dated=sorted(dated,key=lambda r:_time_key(r['time']))
        if [eid for eid in declared if eid in {r['event_id'] for r in dated}] != [r['event_id'] for r in ordered_dated]:
            out.setdefault('fact_audit_flags',[]).append({"type":"chronology_disagreement","location":"relative_chronology vs absolute date","better_solution":"保留原件日期顺序和当事人相对顺序两条记录；回查时间依据"})
        else:
            unknown=[r for r in out['chronological_rows'] if not r['time']]
            # Only unknown-date events may use the user-declared relative order; never displace dated events.
            out['chronological_rows']=sorted(out['chronological_rows'],key=lambda r:index[r['event_id']])
            for row in unknown:row['time_status']='绝对日期待查；按用户声明相对先后列示'
    else:out['relative_chronology']={"status":"未提供明确相对时序；输入顺序不能当作已证发生顺序"}
    conflicts=detect_and_repair_run_conflicts(data,out,enabled)
    out.setdefault('runtime_conflicts',[]).extend(conflicts)
    out['compact_case_view'].update({
       'chronology':[{'event_id':r['event_id'],'date':r['time'],'actor':r['actor'],
          'fact':r['original_description'],'sources':r['evidence_refs']} for r in out['chronological_rows']],
       'military_routes':[{'key':k,'recipient':v['candidate_recipient']} for k,v in out['military_routes'].items()],
       'runtime_faults':[{'type':c['type'],'location':c.get('location'),'solution':c.get('better_solution')}
                         for c in out.get('runtime_conflicts',[])],
       'fact_audit':out.get('fact_audit_flags',[]),
       'impact_focus':sorted(set(
         caption for group in organization['axes'].values() for tag in group
         for caption in [organization['organization_impact_review'].get(tag)] if caption)),
       'legal_analysis_status':'责任路径已启动；具体归责待原始证据和行为时规范逐项支持'
    })
    out['runtime_status']={"actual_execution":"local_deterministic_plugin_script",
       "branch_conflict_count":len(out['runtime_conflicts']),"military_routes_count":len(out['military_routes']),
       "no_automatic_branch_shutdown":True,"no_claim_that_remote_mcp_executed":True}
    return out



# v0.7.0 | 精确司法要素层：在唯一运行入口内，先绑定人-事-情节，再开展归责。
# 这是从公开的NLP实体消歧/关系抽取/标签纠错方法独立编写的可执行基线，
# 不是小包公的专有模型、权重或SDK，也不能替代法律语言模型对开放文本的理解。
import unicodedata
from datetime import datetime, timedelta

ELEMENT_ACTIONS = (
    ('否认授权', 'denial'), ('未经授权', 'denial'), ('签署', 'institution_act'),
    ('签订', 'institution_act'), ('订立', 'institution_act'),
    ('组织', 'staff_performance'), ('指挥', 'staff_performance'),
    ('安排', 'staff_performance'), ('参与', 'staff_performance'),
    ('交付', 'staff_performance'), ('接收', 'staff_performance'),
    ('收货', 'staff_performance'), ('搬运', 'staff_performance'),
    ('搬走', 'staff_performance'), ('占有', 'staff_performance'),
    ('转移', 'staff_performance'), ('收取', 'staff_performance'),
    ('支付', 'staff_performance'), ('付款', 'staff_performance'),
    ('任命', 'role'), ('担任', 'role'), ('信赖', 'reliance'),
    ('相信', 'reliance'), ('依赖', 'reliance'),
)
ELEMENT_REGEX = re.compile('|'.join(re.escape(s) for s,_ in ELEMENT_ACTIONS))
DATE_REGEX = re.compile(r'(?<!\d)(20\d\d)[年/-](\d{1,2})[月/-](\d{1,2})日?')
MONEY_REGEX = re.compile(r'(?<!\d)(\d+(?:\.\d+)?)\s*(亿|万|千|百)?\s*元')
PERSON_NON_NAMES={'犯罪','申请','事实','案件','责任','主体','行为','证据','材料','程序','相关','医院','单位','人员','调查','法律','主张','继续','进行','使用','组织','共同','该案','当事','理由','应当','已经','诉讼','虚假','军队'}
TITLE_PERSON = re.compile(r'(副院长|院长|处长|局长|主任|政委|书记|军官|公务员|现役军人|工作人员|被告人|证人)[：:\s]*([\u4e00-\u9fa5]{2,3})(?=[，。；、\s]|签|组|指|担|参|搬|收|否|以|在|与|和|向|对)')
TERM_PATTERN = re.compile(r'(.+?)([，,；;。！？\n]|$)', re.S)


def _text_documents(case):
    docs=case.get('documents',[])
    if not isinstance(docs,list):raise ReviewInputError('documents-must-be-list')
    seen=set()
    for doc in docs:
        if not isinstance(doc,dict):raise ReviewInputError('document-must-be-object')
        did=doc.get('doc_id')
        body=doc.get('body',doc.get('text'))
        if not isinstance(did,str) or not did or did in seen or not isinstance(body,str):
            raise ReviewInputError('document-id-unique-and-body-string-required')
        seen.add(did)
        yield did,body,str(doc.get('source_root','未提供来源根')),str(doc.get('doc_type','未分类'))


def _alias_index(case):
    """仅将调用方确认的同一身份合并；同名不同人保留多候选。"""
    index={}
    actors=case.get('actors',{})
    if not isinstance(actors,dict):raise ReviewInputError('actors-must-be-object')
    for aid,info in actors.items():
        if not isinstance(info,dict):continue
        names=[info.get('name'),*(info.get('aliases') or [])]
        for alias in names:
            if isinstance(alias,str) and alias.strip():index.setdefault(alias.strip(),set()).add(aid)
    return index


def extract_precise_elements(case):
    """抽取可溯源文字中的人物、行为、日期、数额与关系候选。

    不以近似姓名合并身份；不在同段多个主体间广播金额/罪名/情节；
    不凭只言片语生成罪名或认定违法。只按已标注上下文建立法律审查入口。
    """
    docs=list(_text_documents(case))
    alias_index=_alias_index(case)
    roster=case.get('actors',{})
    overrides={}
    feedback=[]
    for c in case.get('element_corrections',[]):
        if not isinstance(c,dict) or c.get('doc_id') not in {d[0] for d in docs} or c.get('actor_id') not in roster or not isinstance(c.get('alias'),str) or not c['alias']:
            raise ReviewInputError('invalid-element-correction')
        key=(c['doc_id'],c['alias'])
        if key in overrides and overrides[key]!=c['actor_id']:
            raise ReviewInputError('contradictory-element-corrections')
        overrides[key]=c['actor_id']
        feedback.append({'doc_id':c['doc_id'],'alias':c['alias'],'actor_id':c['actor_id'],
                         'scope':'document_only','state':'user_annotation_not_independent_fact_proof'})
    nodes={}
    events=[]
    exceptions=[]
    evidence_claims=[]
    for doc_id,body,root,doctype in docs:
        # 未登记的相同姓名跨文书不得自动成为同一自然人。
        local_index={k:set(v) for k,v in alias_index.items()}
        # 唯一被告医院/医院组织的通称，按组织而非自然人建模。多个医院并存时绝不强合。
        org_actors=[aid for aid,rec in roster.items() if isinstance(rec,dict) and
                    (rec.get('entity_type')=='organization' or str(rec.get('role','')) in ('被告医院','医院单位','医院法人'))]
        if '医院' in body:
            if len(org_actors)==1:
                org_id=org_actors[0]
                local_index.setdefault('医院',{org_id})
                local_index.setdefault('被告医院',{org_id})
            elif len(org_actors)==0:
                org_id=f'organization:{doc_id}:医院'
                local_index.setdefault('医院',{org_id})
                local_index.setdefault('被告医院',{org_id})
                nodes.setdefault(org_id,{'name':'医院','entity_type':'organization',
                   'role':'组织主体','source':{'doc_id':doc_id,'start':body.index('医院'),'end':body.index('医院')+2}})
        current_sentence_date=None
        for m in TITLE_PERSON.finditer(body):
            role,name=m.group(1),m.group(2)
            if name in PERSON_NON_NAMES or any(tok in name for tok in ('犯罪','申请','法院','诉讼','被告','案件','证据','事实')):continue
            if name not in local_index:
                local_index[name]={f'person:{doc_id}:{name}'}
                nodes[f'person:{doc_id}:{name}']={'name':name,'entity_type':'person','role':role,
                    'source':{'doc_id':doc_id,'start':m.start(2),'end':m.end(2)}}
            elif len(local_index[name])==1:
                nid=next(iter(local_index[name]))
                if nid in nodes and not nodes[nid].get('role'):nodes[nid]['role']=role
        # 只用能精确追溯的载体，文本是线索而非“法院查明”。
        for seg in TERM_PATTERN.finditer(body):
            clause=seg.group(1)
            if not clause.strip():continue
            offset=seg.start(1)
            explicit_date=DATE_REGEX.search(clause)
            parsed_date=None
            if explicit_date:
                try:
                    parsed_date=date(int(explicit_date[1]),int(explicit_date[2]),int(explicit_date[3])).isoformat()
                    current_sentence_date=parsed_date
                except ValueError:
                    current_sentence_date=None
                    exceptions.append({'type':'invalid_date','doc_id':doc_id,'span':[offset+explicit_date.start(),offset+explicit_date.end()]})
            effective_date=parsed_date or current_sentence_date
            mentioned=[]
            for name,ids in local_index.items():
                for match in re.finditer(re.escape(name),clause):
                    mentioned.append((match.start(),match.end(),name,ids))
            mentioned.sort(key=lambda a:(a[0],-(a[1]-a[0])))
            # 重叠别名只用最长匹配；同名多身份不猜。
            filtered=[]
            for m in mentioned:
                if any(not (m[1]<=n[0] or m[0]>=n[1]) for n in filtered):continue
                filtered.append(m)
            for verb in ELEMENT_REGEX.finditer(clause):
                action=verb.group()
                category=dict(ELEMENT_ACTIONS)[action]
                candidates=[v for v in filtered if v[0]<=verb.start()]
                nearest=max(candidates,key=lambda v:v[1],default=None)
                if nearest:
                    _,_,alias,ids=nearest
                    oid=overrides.get((doc_id,alias))
                    if oid: actor_id=oid; status='user_corrected_identity'
                    elif len(ids)==1:actor_id=next(iter(ids));status='unique_local_identity'
                    else:actor_id=None;status='same_name_multiple_candidates'
                else:
                    alias=None;actor_id=None;status='subject_not_explicit'
                # 减少“前一行为的甲”绑定到“逗号之后的乙”，逗号已分段。
                next_actor=min((v[0] for v in filtered if v[0]>verb.end()),default=len(clause))
                next_verb=min((m.start() for m in ELEMENT_REGEX.finditer(clause,verb.end())),default=len(clause))
                edge_end=min(next_actor,next_verb,len(clause))
                # 只选最靠近当前动作的数额，绝不跨动作、跨人分配。
                amount_scope=clause[verb.start():edge_end]
                money=[]
                for amt in MONEY_REGEX.finditer(amount_scope):
                    multiplier={'亿':100000000,'万':10000,'千':1000,'百':100,None:1}[amt.group(2)]
                    from decimal import Decimal
                    val=str(Decimal(amt.group(1))*multiplier)
                    money.append({'original':amt.group(),'value_yuan':val,
                                  'start':offset+verb.start()+amt.start(),'end':offset+verb.start()+amt.end()})
                span_start=offset+verb.start()
                span_end=offset+max(verb.end(),edge_end)
                event={'id':f'{doc_id}:{span_start}:{len(events)}',
                       'source':{'doc_id':doc_id,'root':root,'type':doctype,
                                 'start':span_start,'end':span_end,'quote':body[span_start:span_end]},
                       'original_clause':clause,'actor_id':actor_id,'actor_alias':alias,
                       'identity_binding':status,'action':action,'kind':category,
                       'date':effective_date,'date_status':'explicit_in_clausal_text' if parsed_date else ('inherited_within_same_sentence' if effective_date else 'unknown'),
                       'amounts':money,'assertion_status':'source_claim_not_verified',
                       'responsibility_effect':'candidate_only'}
                assert body[span_start:span_end]==event['source']['quote']
                events.append(event)
                if actor_id is None:
                    exceptions.append({'type':'ambiguous_identity' if nearest else 'unattributed_action',
                        'doc_id':doc_id,'action':action,'offset':span_start,
                        'candidates':sorted(nearest[3]) if nearest else [],
                        'review':'只审这个异常点，不停止其他事件或责任线'})
            if '授权' in clause:
                # 来源文字中两条说法不等于已经证明真实授权/未授权。
                evidence_claims.append({'doc_id':doc_id,'quote':clause,'source_root':root,
                   'proposition':'是否授权','stance':'negative_claim' if re.search(r'否认授权|未授权|无授权|未经授权|没有授权',clause) else 'positive_or_undetermined_claim'})
            if seg.group(2) in '。；;！？\n':current_sentence_date=None
    # 语言模型可提出复杂语义候选，但只有原文引用、身份、动作三项可验证时才采纳。
    # 失败仅拒绝这项候选，不回退到“不能分析”，不终止其他事件。
    suggestion_rejections=[]
    docs_map={did:(body,root,doctype) for did,body,root,doctype in docs}
    for suggestion in case.get('model_suggested_events',[]):
        if not isinstance(suggestion,dict):
            suggestion_rejections.append({'reason':'not_object'});continue
        did=suggestion.get('doc_id');start=suggestion.get('start');end=suggestion.get('end')
        quote=suggestion.get('quote');actor=suggestion.get('actor_id');action=suggestion.get('action')
        if (did not in docs_map or not isinstance(start,int) or isinstance(start,bool) or
            not isinstance(end,int) or isinstance(end,bool) or start<0 or end<=start or
            end>len(docs_map[did][0]) or quote!=docs_map[did][0][start:end]):
            suggestion_rejections.append({'reason':'original_span_mismatch','doc_id':did});continue
        if not isinstance(action,str) or action not in quote or action not in dict(ELEMENT_ACTIONS):
            suggestion_rejections.append({'reason':'action_not_grounded','doc_id':did});continue
        actor_info=roster.get(actor,nodes.get(actor))
        aliases=[]
        if isinstance(actor_info,dict):
            aliases=[actor_info.get('name'),*(actor_info.get('aliases') or [])]
        if not actor_info or not any(isinstance(n,str) and n and n in quote for n in aliases):
            suggestion_rejections.append({'reason':'actor_not_grounded_in_quote','doc_id':did});continue
        overlapping=[e for e in events if e['source']['doc_id']==did and e['action']==action and
                    start<=e['source']['start']<end]
        if any(e['actor_id'] is not None and e['actor_id']!=actor for e in overlapping):
            suggestion_rejections.append({'reason':'actor_conflicts_with_source_binding','doc_id':did});continue
        if any(e['actor_id']==actor for e in overlapping):
            continue
        if overlapping:
            overlapping[0]['actor_id']=actor
            overlapping[0]['identity_binding']='model_suggestion_exact_text_corroborated'
            overlapping[0]['actor_alias']=next((n for n in aliases if isinstance(n,str) and n in quote),None)
            continue
        body,root,doctype=docs_map[did]
        events.append({'id':f'model_verified:{did}:{start}:{len(events)}',
            'source':{'doc_id':did,'root':root,'type':doctype,'start':start,'end':end,'quote':quote},
            'original_clause':quote,'actor_id':actor,'actor_alias':next((n for n in aliases if isinstance(n,str) and n in quote),None),
            'identity_binding':'model_suggestion_with_exact_source_validation',
            'action':action,'kind':dict(ELEMENT_ACTIONS)[action],
            'date':None,'date_status':'not_automatically_inferred',
            'amounts':[],'assertion_status':'source_claim_not_verified',
            'responsibility_effect':'candidate_only'})
    events.sort(key=lambda e:(e['date'] is None,e['date'] or '',e['source']['doc_id'],e['source']['start']))
    uncertain=[]
    for e in events:
        if not e['date']:
            uncertain.append(e['id'])
    # 同待证事实的相反表述独立审计，绝不标作“运行冲突”。
    factual=[]
    by_stance={x['stance'] for x in evidence_claims}
    if 'negative_claim' in by_stance and 'positive_or_undetermined_claim' in by_stance:
        factual.append({'issue':'是否存在授权','status':'source_claims_require_original_context_check',
            'source_refs':[x['doc_id'] for x in evidence_claims],
            'not_runtime_conflict':True})
    by_actor={}
    for e in events:
        if e['actor_id']:by_actor.setdefault(e['actor_id'],[]).append(e['id'])
    return {'actors_detected':nodes,'events':events,'by_actor':by_actor,'ambiguous_or_exceptional':exceptions,
       'unknown_date_events':uncertain,'source_claims':evidence_claims,'factual_issues':factual,
       'correction_feedback':feedback,'model_annotation_rejections':suggestion_rejections,'original_documents':[{'doc_id':d,'root':r,'length':len(t)} for d,t,r,_ in docs],
       'model_implementation':'rule_and_annotation_baseline_not_proprietary_legal_llm',
       'no_cross_document_auto_merge':True,'no_unverified_criminal_verdict':True,
       'normative_track':'法律要件候选需按行为时规范独立核对',
       'empirical_track':'等待权威类案及决定性事实变量，不能无数据生成裁判统计'}


def _case_with_extracted_elements(data):
    if not data.get('documents'):
        return deepcopy(data),None
    graph=extract_precise_elements(data)
    enriched=deepcopy(data)
    actors=enriched.setdefault('actors',{})
    if not isinstance(actors,dict):raise ReviewInputError('actors-must-be-object')
    for aid,info in graph['actors_detected'].items():
        actors.setdefault(aid,{'name':info['name'],'role':info.get('role',''),
                'entity_type':'person','identity_source':'document_only_pending_verification'})
    event_ids={str(e.get('id')) for e in enriched.get('events',[]) if isinstance(e,dict)}
    if not enriched.get('events'):
        enriched['events']=[]
        for item in graph['events']:
            if not item['actor_id'] or item['actor_id'] not in actors:continue
            uid='extracted:'+item['id']
            if uid in event_ids:continue
            enriched['events'].append({'id':uid,'kind':item['kind'],'actor':item['actor_id'],
               'time':item['date'],'description':item['original_clause'],
               'evidence_refs':[item['source']['doc_id']]})
            event_ids.add(uid)
    roots=enriched.setdefault('evidence_roots',{})
    for d in graph['original_documents']:
        roots.setdefault(d['doc_id'],d['root'])
    return enriched,graph


def _legal_knowledge_review(case):
    """Recover the original legal-source review contract inside the existing core.

    It records actual input originals, case factors and validity windows, not
    external verification or a prediction of any court's final decision.
    """
    from urllib.parse import urlparse
    sources=case.get('legal_sources') or []
    if not isinstance(sources,list):raise ReviewInputError('legal_sources must be a list')
    questions=[
        {'id':'Q1','title':'行为事实、知悉与连续选择及对应实体权利'},
        {'id':'Q2','title':'表见代理及单位责任'},
        {'id':'Q3','title':'军队纪检政治工作保卫并行'},
        {'id':'Q4','title':'个人刑责与职务监督独立构成要件'},
    ]
    for q in questions:
        q['retrieval']=[{'kind':k,'status':'SEARCH_CANDIDATE_ONLY'} for k in ('statute','case','expert','guide')]
    qids={q['id'] for q in questions}
    dates=sorted({_time_key(str(e['time']))[:10] for e in case.get('events',[]) if isinstance(e,dict)
                  and e.get('time') and re.fullmatch(r'\d{4}-\d\d-\d\d',str(e['time'])[:10])})
    anomalies=[];rows=[];excerpts=[];groups={};comparisons=[];identities=set();versions={}
    def document_url(value):
        if not isinstance(value,str):return False,'invalid_document_url'
        parsed=urlparse(value)
        if parsed.scheme!='https' or not parsed.netloc:return False,'invalid_document_url'
        if parsed.path in ('','/'):return False,'generic_homepage_not_a_document_link'
        return True,None
    def dated_effect(src,day):
        begin=str(src.get('effective_from') or '')[:10]
        end=str(src.get('effective_to') or src.get('effective_before') or '')[:10]
        if begin and day and begin>day:return 'not_yet_effective_at_event'
        if end and day and day>=end:return 'not_effective_after_repeal'
        if begin and day and not end:return 'possible_at_event_end_unknown'
        if begin and day:return 'possible_at_event_subject_to_legal_check'
        return 'effective_version_not_verified'
    typemap={'statute':'法定条文直接法源候选','regulation':'行政法规或规章原文候选',
             'judicial_interpretation':'司法解释条款效力待核',
             'judicial_normative':'司法规范性文件，仅按法定权限与效力审查',
             'judgment':'法院裁判参考案例，非规范性法律依据',
             'guiding_case':'指导性案例参考案例，核效力与裁判要旨',
             'reference_case':'参考案例，非规范性法律依据',
             'gazette_case':'公报参考案例，核适用条件',
             'typical_case':'典型参考案例，核全文',
             'expert':'专家观点仅供参考，不能取代法源',
             'guide':'实务指南参考，不能取代法源'}
    for idx,src in enumerate(sources):
        if not isinstance(src,dict):
            anomalies.append({'problem':'invalid_source_record','index':idx});continue
        sid=str(src.get('id') or '')
        if not sid or sid in identities:
            anomalies.append({'problem':'missing_or_duplicate_source_id','source_id':sid});continue
        identities.add(sid)
        kind=str(src.get('kind') or '')
        root=str(src.get('source_root') or sid)
        groups.setdefault(root,[]).append(sid)
        body=src.get('body') or ''
        quote=src.get('quote') or ''
        if not isinstance(body,str) or not isinstance(quote,str):
            anomalies.append({'problem':'source_text_must_be_string','source_id':sid});continue
        start=body.find(quote) if quote else -1
        original_quote=start>=0 and bool(quote)
        if quote and start<0:anomalies.append({'problem':'quoted_text_not_in_original_body','source_id':sid})
        goodurl,reason=document_url(src.get('url'))
        if reason:anomalies.append({'problem':reason,'source_id':sid})
        if kind not in typemap:anomalies.append({'problem':'unsupported_source_type','source_id':sid})
        for q in src.get('linked_questions') or []:
            if q not in qids:anomalies.append({'problem':'link_to_nonexistent_question','source_id':sid,'question_id':q})
        lawkey=(src.get('title'),src.get('article_or_number'))
        if kind in ('statute','regulation','judicial_interpretation'):
            variants=versions.setdefault(lawkey,set());variants.add((src.get('effective_from'),src.get('effective_to')))
        sections=[]
        tags=list(re.finditer(r'本院查明[:：]|本院认为[:：]|判决如下[:：]|裁判如下[:：]',body))
        for j,tag in enumerate(tags):
            end=tags[j+1].start() if j+1<len(tags) else len(body)
            sections.append({'kind':tag.group().rstrip('：:'),'start':tag.start(),
                             'end':end,'text':body[tag.start():end]})
        row={'source_id':sid,'source_root':root,'title':src.get('title'),
             'kind':kind,'argument_role':typemap.get(kind,'来源类型未核'),
             'original_webpage_checked_by_this_engine':False,
             'effect_for_earliest_event':dated_effect(src,dates[0] if dates else ''),
             'effect_for_each_event_date':{day:dated_effect(src,day) for day in dates},
             'document_sections':sections,
             'local_quote_exact':original_quote,'original_text_preserved':True,
             'source_independence_requires_root_audit':True,
             'legal_effect_requires_original_official_version':True}
        rows.append(row)
        if original_quote and goodurl:
            excerpts.append({'source_id':sid,'quote':quote,'start':start,'end':start+len(quote),
                             'url':src['url'],'verification':'仅在本引擎内核输入原文摘录，未在本引擎内联网核网页'})
        if kind in ('judgment','guiding_case','reference_case','gazette_case','typical_case'):
            focus=list(case.get('comparison_factors') or [])
            factors=list(src.get('case_factors') or [])
            comparisons.append({'source_id':sid,'common_factors':[v for v in focus if v in factors],
                                'different_or_unreported_factors':[v for v in focus if v not in factors],
                                'can_claim_comparable_holding':bool(src.get('court_reason') and src.get('court_holding')),
                                'no_statistical_probability_inferred':True})
    for lawkey,variants in versions.items():
        if len(variants)>1:anomalies.append({'type':'law_version_variation_not_runtime_conflict',
                                             'title':lawkey[0],'article':lawkey[1]})
    contract=[]
    for item in case.get('contract_review_rules') or []:
        if not isinstance(item,dict):continue
        phrase=str(item.get('phrase') or '')
        clause=str(item.get('clause') or '')
        contract.append({'id':item.get('id'),'matched':bool(phrase and phrase in clause),
                         'status':'只作原始合同文字规则比对，实际效力须逐案核对'})
    return {'questions':questions,'source_ledger':rows,'legal_source_anomalies':anomalies,
            'verified_local_excerpt_links':excerpts,'source_dependency_groups':[
               {'source_root':root,'source_ids':ids,'independent_corroborations':1}
               for root,ids in groups.items()],
            'case_fact_comparisons':comparisons,'contract_rule_comparison':contract,
            'strategy':{'side':case.get('party_side') or case.get('litigation_side') or '待核',
                        'court_or_forum':str(case.get('forum') or case.get('court') or '依法有权法院待核')},
            'real_time_database_calls_executed':False,'original_sources_not_online_verified':True,
            'court_holdings_not_forecast':True}

def build_parallel_review(data):
    if not isinstance(data,dict):raise ReviewInputError('root-must-be-object')
    normalized, element_graph=_case_with_extracted_elements(data)
    d=normalized.get('defendant',{})
    org=classify_organization(normalized)
    military='military' in org['axes']['affiliation']
    # Organization classification controls the parallel institutional routes, not each person's military status.
    # Preserve all original actor provenance and never propagate 'military' to unrelated defendants.
    raw=_build_event_review(normalized)
    # 输入类型只用于内部计算；对外的来源定位仍使用用户原字段，防止覆盖可审计来源。
    audit_input={**normalized,'institution':data.get('institution',{})}
    result=attach_military_and_runtime(raw,audit_input)
    # Keep legal-source provenance and validity review from the old public API;
    # the exact same review remains available to the downstream fact provider.
    result['legal_knowledge']=_legal_knowledge_review(normalized)
    if element_graph is not None:
        result['precision_elements']=element_graph
        result['compact_case_view']['element_extraction']={
            'events':len(element_graph['events']),
            'linked_actors':len(element_graph['by_actor']),
            'exception_points':element_graph['ambiguous_or_exceptional'],
            'corrections':len(element_graph['correction_feedback']),
            'date_status':'unknown_dates_remain_unordered' if element_graph['unknown_date_events'] else 'explicit_dates_only',
            'source_refs':[d['doc_id'] for d in element_graph['original_documents']],
            'norms':'pending_original_law_check','case_comparison':'no_statistics_without_verified_case_data'}
    return result


def main():
    parser=argparse.ArgumentParser(description='见薇知著统一案件分析入口')
    parser.add_argument('--input',required=True);parser.add_argument('--output');parser.add_argument('--full',action='store_true',help='输出完整证据与调试结构')
    args=parser.parse_args()
    content=json.loads(Path(args.input).read_text(encoding='utf-8'))
    result=build_parallel_review(content)
    output=json.dumps(result if args.full else result['compact_case_view'],ensure_ascii=False,indent=2)
    if args.output:Path(args.output).write_text(output+'\n',encoding='utf-8')
    else:print(output)

if __name__=='__main__':main()
