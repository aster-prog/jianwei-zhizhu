"""JWZ interregional intake and case routing; no invented conflict-of-laws result.

MAINLAND, HONG_KONG, MACAU, and TAIWAN are judicial regions, not four nationalities.
This provider never decides jurisdiction or governing law without verified norms.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

REGIONS = ('MAINLAND', 'HONG_KONG', 'MACAU', 'TAIWAN', 'OTHER', 'UNKNOWN')
REGION_NAMES = {'MAINLAND': '中国内地', 'HONG_KONG': '香港特别行政区',
                'MACAU': '澳门特别行政区', 'TAIWAN': '台湾地区',
                'OTHER': '其他司法辖区', 'UNKNOWN': '尚未确认'}
SOURCES = {
    'mainland_interregional_procedure': 'https://cicc.court.gov.cn/html/1/380/385/12829.html',
    'mainland_regional_jurisdiction': 'https://cicc.court.gov.cn/html/1/218/149/156/2317.html',
    'mainland_hong_kong_service': 'https://www.court.gov.cn/zixun/xiangqing/116.html',
    'mainland_hong_kong_recognition': 'https://www.court.gov.cn/fabu/xiangqing/424082.html',
    'hong_kong_recognition': 'https://www.doj.gov.hk/cap645/sc/ordinance_and_arrangement/index.html',
    'mainland_macau_recognition': 'https://www.court.gov.cn/fabu/xiangqing/1041.html',
    'mainland_taiwan_recognition_2025': 'https://www.court.gov.cn/zixun/xiangqing/450891.html',
}
REGION_TOKENS = {
    'HONG_KONG': ('香港', 'hong kong', 'hk sar', 'hksar', 'hong_kong'),
    'MACAU': ('澳门', '澳門', 'macao', 'macau', 'macao sar', 'macau sar'),
    'TAIWAN': ('台湾', '臺灣', '台灣', 'taiwan', 'taipei', '臺北', '台北'),
    'MAINLAND': ('内地', '大陆', '大陸', 'mainland', '中国大陆', '中國大陸', '深圳', '广州', '廣州', '北京', '上海', '成都', '重庆', '重慶', '天津', '南京', '杭州', '武汉', '武漢', '苏州', '蘇州', '厦门', '廈門', '福州', '长沙', '長沙', '珠海', '东莞', '東莞', '佛山', '浙江', '江苏', '江蘇', '广东', '廣東', '福建', '四川', '云南', '雲南', '山东', '山東', '河南', '河北', '湖北', '湖南', '陕西', '陝西', '辽宁', '遼寧', '吉林', '黑龙江', '黑龍江', '安徽', '江西', '山西', '广西', '廣西', '贵州', '貴州', '海南', '宁夏', '寧夏', '甘肃', '甘肅', '青海', '新疆', '西藏', '内蒙古'),
}


def region(value: Any, *, forum: bool = False) -> str:
    if not isinstance(value, str) or not value.strip():
        return 'UNKNOWN'
    s = value.strip().lower().replace('-', '_')
    if s.upper() == 'OTHER':
        return 'OTHER'
    for code in ('HONG_KONG', 'MACAU', 'TAIWAN', 'MAINLAND'):
        if s.upper() == code or (s.upper() in {'HK':'HONG_KONG','MO':'MACAU','TW':'TAIWAN','CN_MAINLAND':'MAINLAND'} and {'HK':'HONG_KONG','MO':'MACAU','TW':'TAIWAN','CN_MAINLAND':'MAINLAND'}[s.upper()] == code) or any(t in s for t in REGION_TOKENS[code]):
            return code
    if forum and ('人民法院' in s or '中级法院' in s or '高级法院' in s):
        return 'MAINLAND'
    if s in ('cn', 'prc', 'china', '中国', '中國'):
        return 'MAINLAND' if forum else 'UNKNOWN'
    if s.upper() in ('US', 'JP', 'SG', 'UK', 'GB', 'DE', 'FR') or any(
        v in s for v in ('singapore', 'japan', 'japanese', 'united states', 'britain', '新加坡', '日本', '美国', '美國')
    ):
        return 'OTHER'
    return 'UNKNOWN'


def _party_rows(case: dict) -> list[dict]:
    rows = []
    for field in ('actors', 'parties', 'plaintiffs', 'defendants', 'organizations', 'related_organizations'):
        group = case.get(field)
        if isinstance(group, dict):
            # A single labelled entity is not a map of people.
            items = [(str(group.get('id') or field), group)] if any(k in group for k in ('name','nationality','region','residence','domicile','role')) else list(group.items())
        elif isinstance(group, list):
            items = [(str(i), v) for i, v in enumerate(group)]
        else:
            items = []
        for ident, p in items:
            if not isinstance(p, dict):
                continue
            rows.append({'source_field': field, 'actor_id': str(p.get('id') or ident), **p})
    return rows


def _first(p: dict, keys: tuple[str, ...]) -> Any:
    for key in keys:
        val = p.get(key)
        if val is not None and str(val).strip():
            return val
    return None


def classify_parties(case: dict) -> list[dict]:
    """Nationality, regional status, residence, incorporation are deliberately separate."""
    seen = set()
    result = []
    for p in _party_rows(case):
        marker = (p['source_field'], p['actor_id'])
        if marker in seen:
            continue
        seen.add(marker)
        nat = _first(p, ('nationality', 'citizenship', 'country_of_citizenship'))
        residency = _first(p, ('habitual_residence', 'residence', 'domicile', 'address'))
        regional = _first(p, ('regional_identity', 'region', 'resident_region', 'hukou_region', 'identity_region'))
        incorporation = _first(p, ('incorporation_region','registration_place','registered_address'))
        relevant_regions = {region(v) for v in (residency, regional, incorporation)} - {'UNKNOWN'}
        result.append({
            'actor_id': p['actor_id'], 'source_field': p['source_field'],
            'name': p.get('name') or p.get('role') or p['actor_id'],
            'actor_type': 'organization' if incorporation or p.get('entity_type') in ('organization','company') else 'person_or_pending',
            'nationality_as_recorded': nat, 'nationality_verified': bool(p.get('nationality_verified')),
            'party_role': p.get('litigation_role') or p.get('party_role') or p.get('role'),
            'domicile_mainland_as_recorded': p.get('domicile_in_mainland'),
            'domicile_mainland_verified': p.get('domicile_mainland_verified') is True,
            'regional_identity_as_recorded': regional, 'residence_as_recorded': residency,
            'incorporation_as_recorded': incorporation,
            'jurisdictional_connections': sorted(relevant_regions),
            'identity_conflict': False,  # Regional origin differs legitimately from current domicile.
            'cross_region_residence_difference': (region(regional) != 'UNKNOWN' and region(residency) != 'UNKNOWN' and region(regional) != region(residency)),
            'must_not_infer_nationality_from_region': True,
        })
    return result


def detect_forum(case: dict) -> dict:
    candidates = []
    for key in ('forum_region', 'court_region', 'litigation_forum', 'filing_region', 'court_location', 'forum', 'court'):
        value = case.get(key)
        if isinstance(value, dict):
            value = _first(value, ('region','jurisdiction','name','location'))
        if value:
            mapped = region(str(value), forum=True)
            candidates.append({'field': key, 'raw': str(value), 'region': mapped})
    valid = {x['region'] for x in candidates if x['region'] != 'UNKNOWN'}
    status = 'CONFLICT_REQUIRES_VERIFICATION' if len(valid) > 1 else 'EXPLICIT' if len(valid) == 1 else 'PENDING_FORUM'
    return {'region': next(iter(valid)) if len(valid) == 1 else 'UNKNOWN',
            'status': status, 'candidate_sources': candidates,
            'forum_law_default': 'LEX_FORI_PROCEDURAL_ONLY' if len(valid) == 1 else 'NOT_YET_DETERMINED'}


def detect(case: dict) -> dict:
    parties = classify_parties(case)
    forum = detect_forum(case)
    explicit = case.get('foreign_connections') or case.get('cross_border_facts') or case.get('interregional_connections')
    connections = set().union(*(set(x['jurisdictional_connections']) for x in parties)) if parties else set()
    fora = {forum['region']} - {'UNKNOWN'}
    foreign_nationalities = case.get('nationalities') or []
    if isinstance(foreign_nationalities, str):
        foreign_nationalities = [foreign_nationalities]
    known_citizenships = {str(x['nationality_as_recorded']).strip().lower() for x in parties if x['nationality_as_recorded']}
    known_citizenships.update(str(x).strip().lower() for x in foreign_nationalities if str(x).strip())
    triggers = []
    if connections & {'HONG_KONG','MACAU','TAIWAN'}:
        triggers.append('party_hk_mo_tw_link')
    if (connections | fora) & {'HONG_KONG','MACAU','TAIWAN'} and ((connections | fora) & {'MAINLAND'} or forum['region'] in ('HONG_KONG','MACAU','TAIWAN')):
        triggers.append('mainland_regional_forum_connection')
    if len(known_citizenships) > 1:
        triggers.append('multiple_citizenships')
    if explicit:
        triggers.append('explicit_cross_border_or_interregional_facts')
    if connections & {'OTHER'} or forum['region'] == 'OTHER':
        triggers.append('other_country_link_deferred')
    has_priority = bool((connections | fora) & {'HONG_KONG','MACAU','TAIWAN'})
    active = bool(triggers) or (forum['region'] in ('HONG_KONG','MACAU','TAIWAN','OTHER'))
    return {'activated': active, 'triggers': list(dict.fromkeys(triggers)),
            'nationalities': sorted(known_citizenships), 'party_identity_matrix': parties,
            'forum': forum, 'primary_scope': 'MAINLAND_HK_MACAU_TAIWAN' if has_priority else 'OTHER_DEFERRED',
            'identity_policy': 'Regional identity and citizenship are different; no citizenship inferred from residence, identity document, or corporate registration.'}


def _problems(forum: str, home: str) -> list[tuple[str, str, str]]:
    items = [
        ('forum_and_exclusive_jurisdiction', '审查受诉法院的管辖、协议管辖、专属管辖及平行诉讼', 'jurisdictional_facts'),
        ('forum_procedure_and_rights', '适用受诉法域程序法；审查诉权、送达、翻译、质证、辩论和救济期限', 'trial_records'),
        ('choice_of_law_per_issue', '逐个法律关系审查冲突规范、当事人法律选择、强制性规范；不得以受诉地直接确定全部实体法', 'relationship_facts'),
        ('cross_region_service_and_evidence', '核对适用的区际司法协助、送达、调查取证及文书真实性', 'service_facts'),
        ('preservation_and_execution', '审查财产所在地、保全权限、裁判或仲裁裁决相互认可执行及不予认可事由', 'asset_facts'),
    ]
    if forum in ('HONG_KONG','MACAU','TAIWAN'):
        items.append(('local_procedure_and_appeals', '优先检索受诉地区现行诉讼法及上诉、重审、监督/救济制度，不套用内地民诉法第211条', 'local_court_records'))
    if home != 'MAINLAND':
        items.append(('mainland_counterparty_effects', '评估内地资产、证据或被告关联、跨区送达和判决执行', 'mainland_connection_facts'))
    return items


# Statutory pathways are claimant-side REVIEW candidates, not findings of entitlement.
# Eligibility is controlled by forum, territorial domicile/service, role and case stage;
# regional identity never creates 30-day rights automatically.
RIGHTS_SOURCES = {
    'mainland_civil_procedure_2023': 'https://cicc.court.gov.cn/html/1/218/62/83/443.html',
    'mainland_hk_macao_special_service': 'https://www.court.gov.cn/zixun/xiangqing/116.html',
    'mainland_taiwan_special_service': 'https://www.court.gov.cn/shenpan/xiangqing/115.html',
    'hk_high_court_order11': 'https://www.civiljustice.hk/gaz_sub_leg/documents/rhc/RHC_Order_11.pdf',
    'hk_judiciary_service': 'https://www.judiciary.hk/zh/court_services_facilities/bailiff.html',
    'macau_cpc_193': 'https://bo.dsaj.gov.mo/bo/i/99/40/codprocivcn/codprociv0001.asp?printer=1',
}


def _role(value: Any) -> str:
    role = str(value or '').lower()
    if any(v in role for v in ('被告', 'defendant', 'respondent', '被申请')):
        return 'DEFENDANT'
    if any(v in role for v in ('原告', 'plaintiff', 'claimant', '申请人')):
        return 'PLAINTIFF'
    return 'ROLE_UNVERIFIED'


def _right(*, person: dict, right_id: str, rule: str, source: str,
           what_to_seek: str, claimant_action: str, prerequisites: list[str],
           original_records: list[str], eligibility: str) -> dict:
    return {
        'right_id': right_id, 'actor_id': person['actor_id'],
        'party_role': _role(person.get('party_role')),
        'legal_effect_to_seek': what_to_seek,
        'claimant_request_first': claimant_action,
        'normative_candidate': rule,
        'official_source': source,
        'eligibility': eligibility,
        'conditions_to_verify': prerequisites,
        'original_records_to_locate': original_records,
        'actually_granted': False,
        'adjudication': 'NOT_ADJUDICATED',
        'verification_warning': 'Do not promote identity or party allegations into judicial findings.',
    }


def find_procedural_opportunities(case: dict, status: dict) -> list[dict]:
    forum = status['forum']['region']
    if status['primary_scope'] != 'MAINLAND_HK_MACAU_TAIWAN':
        return []
    parties = status['party_identity_matrix']
    opportunities = []
    stage = str(case.get('case_stage') or case.get('procedural_status') or '')
    for p in parties:
        regs = set(p['jurisdictional_connections'])
        cross = bool(regs & {'HONG_KONG','MACAU','TAIWAN'}) if forum == 'MAINLAND' else forum in ('HONG_KONG','MACAU','TAIWAN') and ('MAINLAND' in regs or any('MAINLAND' in x['jurisdictional_connections'] for x in parties) or bool(case.get('interregional_connections')))
        if not cross:
            continue
        role = _role(p.get('party_role'))
        dom = p.get('domicile_mainland_as_recorded')
        domicile_verified = p.get('domicile_mainland_verified')
        domicile_eligibility = ('INELIGIBLE_IF_VERIFIED' if dom is True and domicile_verified else
                                'POTENTIAL_IF_DOMICILE_PROVED' if dom is False and domicile_verified else
                                'UNDETERMINED_DOMICILE')
        if forum == 'MAINLAND':
            if role != 'PLAINTIFF':
                opportunities.append(_right(person=p,right_id='MAINLAND_DEFENSE_30_DAYS',
                    rule='2023 PRC Civil Procedure Law Article 285, reference applicability in HK/MO/TW civil cases',
                    source=RIGHTS_SOURCES['mainland_civil_procedure_2023'],
                    what_to_seek='Where applicable, 30 days to respond to complaint; request correction if shortened',
                    claimant_action='Check actual domicile and lawful service; if eligible request 30-day answer period and remedial participation opportunity',
                    prerequisites=['civil proceeding', 'defendant', 'no domicile in Mainland', 'interregional special procedure applied or applicable', 'service date'],
                    original_records=['identity and domicile material', 'service receipt', 'complaint copy', 'notice of defense period'],
                    eligibility=domicile_eligibility if role=='DEFENDANT' else 'ROLE_AND_DOMICILE_UNDETERMINED'))
            opportunities.append(_right(person=p,right_id='MAINLAND_APPEAL_30_DAYS',
                rule='2023 PRC Civil Procedure Law Article 286, reference applicability in HK/MO/TW civil cases',
                source=RIGHTS_SOURCES['mainland_civil_procedure_2023'],
                what_to_seek='Where applicable, protect 30-day appeal right from lawful judgment service rather than assume ordinary 15 days',
                claimant_action='Check first-instance judgment and actual service date; invoke the special appeal period and seek correction of an erroneous late-filing determination',
                prerequisites=['civil first-instance ruling or judgment subject to appeal', 'no domicile in Mainland', 'interregional special procedure applicable', 'valid service date and case stage'],
                original_records=['judgment', 'service receipt', 'registered domicile / actual habitual residence', 'appeal filing receipt or refusal'],
                eligibility=domicile_eligibility))
            if regs & {'HONG_KONG','MACAU','TAIWAN'}:
                source=(RIGHTS_SOURCES['mainland_taiwan_special_service'] if 'TAIWAN' in regs else RIGHTS_SOURCES['mainland_hk_macao_special_service'])
                opportunities.append(_right(person=p,right_id='MAINLAND_INTERREGIONAL_SERVICE_REVIEW',
                    rule='Applicable special provisions for service to HK/MO/TW address, combined with court process law',source=source,
                    what_to_seek='Challenge defective service, default judgment or loss of participation rights if established; obtain underlying procedural records',
                    claimant_action='Request complete service files, method, addressee, delivery confirmation and procedural date comparison; then assess appeal/retrial/supervision route',
                    prerequisites=['service destination and time', 'applicable service rules', 'actual receipt and validity', 'judicial consequence'],
                    original_records=['service returns', 'agent authority and acceptance', 'hearing notice', 'default ruling', 'appeal/retrial time line'],
                    eligibility='CONDITIONAL_SERVICE_FACTS'))
        elif forum == 'HONG_KONG':
            opportunities.append(_right(person=p,right_id='HK_SERVICE_OUT_AND_JURISDICTION_CHALLENGE',
                rule='Hong Kong Rules of High Court Order 11, subject to particular proceedings and applicable law',
                source=RIGHTS_SOURCES['hk_high_court_order11'],
                what_to_seek='Where applicable challenge invalid out-of-jurisdiction service, forum jurisdiction and resulting default judgment',
                claimant_action='Check leave/exception, method of service, return date and any acknowledgment; preserve prompt challenge before substantive submission',
                prerequisites=['party outside HK when service occurred','claim/proceeding type','permission or exception for service out','applicable response deadline'],
                original_records=['sealed writ','leave order','proof of service','acknowledgment and defense','default judgment'],
                eligibility='CONDITIONAL_HK_RULES'))
        elif forum == 'MACAU':
            opportunities.append(_right(person=p,right_id='MACAU_NONLOCAL_SERVICE_REVIEW',
                rule='Macau Civil Procedure Code Article 193, other relevant CPC provisions and judicial cooperation',
                source=RIGHTS_SOURCES['macau_cpc_193'],
                what_to_seek='Where applicable contest irregular summons, request proper opportunity to defend and challenge default consequences',
                claimant_action='Identify actual foreign-region residence, service channel/return, response opportunity and lawful recourse under Macau rules',
                prerequisites=['civil proceeding','domicile outside Macau at service','applicable cooperation arrangement','actual service steps'],
                original_records=['original summons','registered mail and receipt','case docket','defense time line'],
                eligibility='CONDITIONAL_MACAU_RULES'))
        elif forum == 'TAIWAN':
            opportunities.append(_right(person=p,right_id='TAIWAN_LOCAL_PROCEDURAL_RECOURSE',
                rule='Taiwan region civil procedure/service rules: article-specific original text still requires verification',
                source='',
                what_to_seek='Identify available objection to service, jurisdiction, denial of hearing and corresponding review or appeal remedy',
                claimant_action='Locate receiving court rules and original procedural record first; do not transplant Mainland 30-day rules',
                prerequisites=['local cause and court','service abroad/region','specific provision and effective version','participation or refusal record'],
                original_records=['summons','service returns','docket','hearing transcript','judgment'],
                eligibility='LOCAL_LAW_VERIFICATION_REQUIRED'))
    return opportunities


def normalize_interregional_input(case: dict) -> dict:
    """Only add a machine trigger when a real recorded regional link exists.

    This is an input normalizer, not a converter of regional identity to citizenship.
    """
    working = deepcopy(case)
    status = detect(working)
    if status['activated'] and status['primary_scope']=='MAINLAND_HK_MACAU_TAIWAN':
        links = working.get('foreign_connections')
        if not links: working['foreign_connections']={'interregional':True}
        elif isinstance(links,dict): working['foreign_connections']={**links,'interregional':True}
        # Avoid overriding applicant-provided non-dict foreign connection data.
    return working


def analyze(case: dict) -> dict:
    status = detect(case)
    if not status['activated']:
        return {**status, 'module': 'not_loaded', 'implementation_state': 'NOT_LOADED',
                'routing_implemented': True, 'review_questions': [], 'legal_conclusions': []}
    forum = status['forum']['region']
    has_priority = status['primary_scope'] == 'MAINLAND_HK_MACAU_TAIWAN'
    if not has_priority:
        route = 'DEFERRED_OTHER_COUNTRY'
    elif forum == 'MAINLAND':
        route = 'MAINLAND_CORE_WITH_INTERREGIONAL_PROCEDURE'
    elif forum in ('HONG_KONG','MACAU','TAIWAN'):
        route = 'LOCAL_FORUM_LAW_SELECTION_AND_LITIGATION'
    else:
        route = 'FORUM_UNRESOLVED_PRESERVE_BOTH_BRANCHES'
    selected = []
    # Multiple nationalities trigger a DIFFERENT conditional international-law
    # review from HK/MO/TW interregional procedure.  Neither is a merits ruling.
    international = ('multiple_citizenships' in status['triggers'] or
                     'explicit_cross_border_or_interregional_facts' in status['triggers'] or
                     'other_country_link_deferred' in status['triggers']) and not has_priority
    if international:
        selected.extend([
          {'key':'criminal_jurisdiction','domain':'jurisdiction',
           'issue':'涉外刑事管辖、行为地、结果地、主体国籍及刑事协助须按案涉具体犯罪审查',
           'fact_refs':case.get('criminal_jurisdiction_facts') or [],
           'authority_refs':[], 'status':'PENDING_VERIFICATION',
           'missing':['verified_original_criminal_procedure_authority'], 'legal_conclusion':None},
          {'key':'foreign_civil_jurisdiction_and_service','domain':'civil_procedure',
           'issue':'涉外国籍主体的诉讼地位、管辖、送达及证据协助均待按具体法院和时点核原文',
           'fact_refs':case.get('cross_border_facts') or [],
           'authority_refs':[], 'status':'PENDING_VERIFICATION',
           'missing':['forum_and_party_originals'], 'legal_conclusion':None},
        ])
    verified = case.get('verified_foreign_authorities') or {}
    for key, issue, fact_key in _problems(forum, 'MAINLAND' if forum == 'MAINLAND' else 'OTHER'):
        if not has_priority:
            break
        materials = case.get(fact_key) or []
        laws = verified.get(key) or [] if isinstance(verified, dict) else []
        if isinstance(laws, dict):
            laws = [laws]
        verified_laws = [x for x in laws if isinstance(x, dict) and all(x.get(k) for k in ('original_text','official_source','effective_version','applicability_reason'))]
        selected.append({'key': key, 'domain': 'procedure' if key != 'choice_of_law_per_issue' else 'conflicts_law',
                         'issue': issue, 'fact_refs': materials, 'authority_refs': verified_laws,
                         'status': 'READY_FOR_LEGAL_ANALYSIS' if materials and verified_laws else 'PENDING_VERIFICATION',
                         'missing': ([fact_key] if not materials else [])+(['verified_original_authority'] if not verified_laws else []),
                         'legal_conclusion': None})
    return {**status, 'module': 'conditional_interregional_litigation' if has_priority else 'conditional_foreign_litigation',
            'implementation_state': 'PLACEHOLDER_ONLY', 'routing_implemented': True,
            'substantive_law_rules_state': 'NOT_IMPLEMENTED_NO_PREJUDGMENT',
            'route': route,
            'legal_conclusions': [], 'review_questions': selected,
            'substantive_handoff': 'EXISTING_DOMESTIC_CORE' if forum == 'MAINLAND' else 'LOCAL_LAW_SELECTION_BEFORE_INTERNATIONAL_STRATEGY' if route == 'LOCAL_FORUM_LAW_SELECTION_AND_LITIGATION' else 'PENDING',
            'claimant_procedural_rights_first': find_procedural_opportunities(case, status),
            'rights_to_strategy_handoff_required': True,
            'case_stage_as_recorded': case.get('case_stage') or case.get('procedural_status'),
            'mainland_core_not_disabled': True,
            'three_liability_tracks_remain_open': ['PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'],
            'source_candidates': deepcopy(SOURCES),
            'next_actions': [{'target': x['key'], 'collect': x['missing']} for x in selected if x['missing']],
            'choice_of_law_notice': 'Forum procedure is governed by lex fori; substantive law is determined per legal relationship under applicable conflict rules, subject to verified law.',
            'authority_policy': 'Official source, version, effective date, cross-region applicability and case-specific rule all require verification.'}


def run_unified_case(case: dict) -> dict:
    """Canonical I/O adapter; invokes the original responsibility controller once.

    Avoids a second litigation analyzer. Only normalizes proven region triggers,
    then carries claimant-side procedural opportunities to the existing strategy.
    """
    import importlib.util
    import sys
    from pathlib import Path
    working = normalize_interregional_input(case)
    source = Path(__file__).with_name('responsibility_contract.py')
    spec = importlib.util.spec_from_file_location('jwz_single_liability_controller', source)
    if spec is None or spec.loader is None:
        raise RuntimeError('Original responsibility controller missing')
    provider = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = provider
    spec.loader.exec_module(provider)
    result = provider.run_unified_case(working)
    # Common occupational-duty provider: runs for ALL forums and all case types.
    # The region adapter is already the mandatory bridge into the one liability
    # controller; attaching here does not create a competing litigation entrypoint.
    role_source = Path(__file__).with_name('role_duty_engine.py')
    if role_source.is_file():
        role_spec = importlib.util.spec_from_file_location('jwz_role_duty_engine', role_source)
        if role_spec is None or role_spec.loader is None:
            raise RuntimeError('Required role duty engine missing')
        role_module = importlib.util.module_from_spec(role_spec)
        sys.modules[role_spec.name] = role_module
        role_spec.loader.exec_module(role_module)
        role_result = role_module.audit(working, result)
    elif not (working.get('events') or result.get('responsibility_ledger')):
        # An isolated rights-only adapter can expose procedural candidates
        # without fabricating job-duty results. Any real fact/liability run
        # still requires the actual role provider and fails if it is absent.
        role_result = {'duty_ledger':[], 'roles':[], 'role_conflict_causal_audit':[],
                       'behavior_explanation_causal_audit':[],
                       'provider_status':'NO_FACT_PATHS_TEST_ADAPTER_ONLY'}
    else:
        raise RuntimeError('Required role duty engine missing')
    result['role_duty_obligation_audit'] = role_result
    # Conserve operator IDs through each matching existing responsibility route.
    # This enriches the ONE existing fact/route graph; it never starts another
    # evaluator, asserts guilt, or creates separate overlapping case facts.
    path_map = {row.get('path_id'):row for row in result.get('responsibility_ledger') or []}
    delivered = set()
    for operator in role_result['duty_ledger']:
        oid=operator['operator_id']
        for path_ids in operator['liability_links'].values():
            for pid in path_ids:
                if pid not in path_map:
                    raise AssertionError('duty operator linked to unknown responsibility route')
                route=path_map[pid]
                route.setdefault('role_duty_operator_refs', []).append(oid)
                trace=route.setdefault('trace',{})
                for stage in ('liability', 'strategy','final_output'):
                    trace.setdefault(stage,{}).setdefault('role_duty_operator_ids', []).append(oid)
                delivered.add((oid,pid))
    # Same original actor actions, NEW organization-duty references only.
    # No new controller, no additional event root, no claim of firm wrongdoing.
    firm_rows=role_result.get('law_firm_organization_duty_ledger') or []
    firm_delivered=set()
    for row in firm_rows:
        rid=row['operator_id']
        for eid,links in row['event_liability_candidate_paths_by_domain'].items():
            for domain,route_ids in links.items():
                for pid in route_ids:
                    route=path_map.get(pid)
                    if not route or route.get('event_id')!=eid or route.get('domain')!=domain:
                        raise AssertionError('law firm review attached to unrelated person or event')
                    route.setdefault('law_firm_duty_candidate_refs',[]).append(rid)
                    for stage in ('intake','fact_network','liability','strategy','final_output'):
                        if stage in route.get('trace',{}):
                            route['trace'][stage].setdefault('law_firm_duty_candidate_refs',[]).append(rid)
                    firm_delivered.add((rid,pid))
    result['law_firm_duty_handoff_audit']={
       'candidate_count':len(firm_rows),
       'exact_actor_event_candidate_links':len(firm_delivered),
       'all_firm_candidate_path_links_transmitted':all((r['operator_id'],pid) in firm_delivered
          for r in firm_rows for links in r['event_liability_candidate_paths_by_domain'].values()
          for ids in links.values() for pid in ids),
       'firm_identity_and_misconduct_not_auto_established':True,
       'head_office_and_branch_never_merged_without_registry':True,
       'personal_and_unit_paths_preserved':True}
    if not result['law_firm_duty_handoff_audit']['all_firm_candidate_path_links_transmitted']:
        raise AssertionError('law firm organization responsibility conduction failed')
    result['role_duty_handoff_audit'] = {
        'operators_started': len(role_result['duty_ledger']),
        'operator_path_bindings': len(delivered),
        'all_exact_event_links_transmitted': all(
            all((op['operator_id'], pid) in delivered for ids in op['liability_links'].values() for pid in ids)
            for op in role_result['duty_ledger']),
        'no_new_competing_liability_core': True,
        'no_verified_duty_from_job_title_alone': True}
    if not result['role_duty_handoff_audit']['all_exact_event_links_transmitted']:
        raise AssertionError('role-to-duty-to-liability neural conduction failed')
    result['role_duty_claimant_actions'] = [
        {'operator_id': d['operator_id'], 'actor_id': d['actor_id'],
         'duty_status': d['duty_legal_status'], 'request': d['claimant_action']['request'],
         'target': d['claimant_action']['target'], 'instrument': d['claimant_action']['instrument'],
         'effect': d['claimant_action']['effect_to_seek'], 'event_ids': d['actual_event_ids'],
         'liability_links': d['liability_links'],
         'liability_links_scope':'ACTOR_ONLY_ACROSS_OWN_EVENTS_NOT_PROJECT',
         'liability_links_by_event':deepcopy(d['liability_links_by_event']),
         'legal_source_version': d['legal_source_version'],
         'matched_normative_authorities':d['matched_normative_authorities'],
         'norm_source_urls':d['norm_source_urls'], 'authority_application':'CASE_SPECIFIC_REQUIREMENTS_PENDING',
         'actually_filed': False, 'legally_adjudicated': False}
        for d in role_result['duty_ledger']]
    inter = result.get('foreign_litigation') or analyze(working)
    positive = inter.get('claimant_procedural_rights_first', [])
    strategy = result.setdefault('strategy_six_questions', {})
    strategy['role_duty_claimant_rights_first'] = result['role_duty_claimant_actions']
    strategy['law_firm_organization_rights_first']=[{'operator_id':r['operator_id'],
        'lawyer_actor_id':r['lawyer_actor_id'],'firm_name':r['firm_name'],
        'firm_identity_status':r['firm_identity_status'],
        'organization_duty_kind':r['organization_duty_kind'],
        'legal_authority':r['legal_authority'],
        'official_source':r['official_source'],
        'claimant_action':deepcopy(r['claimant_action']),
        'linked_actor_event_ids':r['linked_actor_event_ids'],
        'event_liability_candidate_paths_by_domain':deepcopy(r['event_liability_candidate_paths_by_domain']),
        'independent_legal_elements_required':True}
        for r in firm_rows]
    result['law_firm_organization_claimant_actions']=strategy['law_firm_organization_rights_first']
    # Source-context reversal is an ACTIVE claimant opportunity, not passive metadata.
    # Temporal changes need an independent decision-reason/benefit audit and
    # source-linked evidence action; never announce misconduct as established.
    changed=[]
    for kind, name in (('role','role_conflict_causal_audit'),
                       ('behavior','behavior_explanation_causal_audit')):
        for idx, finding in enumerate(role_result.get(name) or []):
            actor_id=str(finding['actor_id'])
            roles=[r for r in role_result['roles'] if r['actor_id']==actor_id]
            original_event_ids=roles[0]['event_ids'] if roles else []
            path_ids=sorted({pid for event in original_event_ids for route in result.get('responsibility_ledger') or []
                             if route.get('event_id')==event for pid in [route.get('path_id')] if pid})
            item={'review_id':f'ROLE_REVISION:{actor_id}:{kind}:{idx}', 'actor_id':actor_id,
                  'kind':kind,'source_conflict':finding, 'related_event_ids':original_event_ids,
                  'liability_path_ids':path_ids,
                  'request':finding.get('claimant_request') or finding.get('claimant_relief_first'),
                  'target':'有权受理机关、审判机关或调查取证机关（依本案实际程序核验）',
                  'document':'前后岗位及行为解释矛盾核验、证据保全与责任审查申请',
                  'status':'EVIDENTIARY_DIFFERENCE_NEEDS_ORIGINALS_AND_CAUSAL_TEST',
                  'concealment_not_presumed':True}
            changed.append(item)
    result['role_behavior_revision_ledger']=changed
    strategy['role_behavior_revision_claimant_attacks']=changed
    strategy.setdefault('action_owner_target_document_deadline_status',[]).extend([
        {'review_id':r['review_id'],'owner':r['actor_id'],
         'target':r['target'],'document':r['document'],'request':r['request'],
         'deadline':'依据案件程序及诉讼期限核对', 'actual_status':'PROPOSED_NOT_FILED'}
        for r in changed])
    strategy.setdefault('action_owner_target_document_deadline_status', []).extend([
        {'operator_id': r['operator_id'], 'owner': r['actor_id'],
         'target': r['target'], 'document': r['instrument'],
         'deadline': 'APPLICABLE_PROCEDURE_AND_LIMITATION_PENDING',
         'request': r['request'], 'effect': r['effect'],
         'status': 'DUTY_AND_AUTHORITY_NOT_YET_VERIFIED'}
        for r in result['role_duty_claimant_actions']])
    strategy['interregional_procedural_rights_first'] = positive
    strategy['interregional_procedural_action_items'] = [
        {'actor_id': row['actor_id'], 'claimant_request': row['claimant_request_first'],
         'desired_legal_effect': row['legal_effect_to_seek'], 'eligibility': row['eligibility'],
         'source': row['official_source'], 'records': row['original_records_to_locate'],
         'status': 'LEGAL_CANDIDATE_NOT_GRANTED'} for row in positive
    ]
    if hasattr(provider, 'validate_contract'):
        provider.validate_contract(result)
    result['interregional_handoff_audit'] = {
        'input_normalized': working != case,
        'core_invocations': 1,
        'role_duty_operator_invocations': 1,
        'occupation_duty_actions_delivered': len(result['role_duty_claimant_actions']),
        'rights_enumerated': len(positive),
        'rights_delivered_to_strategy': len(strategy['interregional_procedural_action_items']),
        'domain_paths_preserved': [ 'PERSONAL_CRIMINAL', 'UNIT_CIVIL', 'ORGANIZATIONAL' ],
        'no_entitlement_assumed_from_regional_identity': True,
    }
    return result


def main() -> None:
    import argparse
    import json
    from pathlib import Path
    parser = argparse.ArgumentParser(description='JWZ interregional opportunity-first intake into single liability core')
    parser.add_argument('--input', required=True)
    parser.add_argument('--output')
    parser.add_argument('--full', action='store_true')
    args = parser.parse_args()
    data = json.loads(Path(args.input).read_text(encoding='utf-8'))
    result = run_unified_case(data)
    if not args.full:
        result['original_case_engine'] = {'summary_only': True,
                                          'original_analysis_executed': True}
    text = json.dumps(result, ensure_ascii=False, indent=2, default=str) + '\n'
    if args.output:
        Path(args.output).write_text(text, encoding='utf-8')
    else:
        print(text)


if __name__ == '__main__':
    main()
