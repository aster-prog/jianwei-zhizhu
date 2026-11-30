"""Role/position -> affirmative duties -> observed conduct -> claimant remedies.

This is a discover-and-preserve operator, not a classifier of guilt.  The
independent statutory authority and original evidence must be verified before
any legal or criminal conclusion is emitted.  One shared event graph feeds all
PERSONAL_CRIMINAL, UNIT_CIVIL, ORGANIZATIONAL routes.
"""
from __future__ import annotations

from copy import deepcopy
import re
from typing import Any

DOMAINS = ('PERSONAL_CRIMINAL', 'UNIT_CIVIL', 'ORGANIZATIONAL')
OPERATORS = ('AFFIRMATIVE_DUTY', 'PROHIBITED_CONDUCT', 'DUTY_OF_CARE',
             'PROFESSIONAL_KNOWLEDGE', 'AUTHORITY_AND_AGENCY', 'OVERSIGHT_DUTY')

ROLE_HINTS = {
    'MILITARY': ('现役军人', '现役军官', '军官', '军士', '义务兵', '现役士兵', '武警官兵', '现役武警'),
    'JUDICIAL': ('法官', '审判员', '审判长', '执行法官', '书记员', '检察官', '检察员', '司法工作人员'),
    'MEDICAL': ('医生', '医师', '护士', '院长', '副院长', '科主任', '医务', '医院'),
    'EDUCATION': ('校长', '副校长', '教授', '教师', '高校', '教研'),
    'CORPORATE': ('经理', '董事', '监事', '法定代表人', '总经理', '副总经理', '负责人', '职员', '工作人员', '员工', '副院长'),
    'PUBLIC': ('公务员', '行政机关工作人员', '公职人员', '行政执法', '监察人员', '处长', '局长'),
    'LAWYER': ('律师', '法律顾问', '辩护人'),
}
ROLE_ORG_HINTS = {
    'MILITARY': ('解放军', '武警部队', '军队', '军事单位', '部队', '军事机关', '中央军委'),
    'JUDICIAL': ('人民法院', '中级法院', '高级法院', '法院', '检察院', '检察机关'),
    'MEDICAL': ('医院', '卫生', '医疗', '医学院附属医院'),
    'EDUCATION': ('学校', '大学', '学院', '教育'),
    'PUBLIC': ('政府', '行政机关', '司法局', '监察委'),
    'CORPORATE': ('公司', '企业', '集团', '事业单位', '研究院', '研究所'),
}

OPERATOR_PURPOSE = {
    'AFFIRMATIVE_DUTY': ('主动履职', '核查任职期间依法应主动完成的程序、保护、报告、审查、处置及管理职责', '查明怠于履行的具体义务、起止时间和责任后果'),
    'PROHIBITED_CONDUCT': ('禁止性义务', '核查是否存在禁止作为、越权、利益冲突、隐瞒、滥用职权等规范', '以违法行为及其后果构建主张，依法请求纠正和追责'),
    'DUTY_OF_CARE': ('专业注意与谨慎义务', '核查岗位要求的专业技能、必要注意、程序检查和风险防范', '用专业标准及客观偏离证明注意义务或过错命题'),
    'PROFESSIONAL_KNOWLEDGE': ('专业认识与主观认知', '核查职业资格、培训、法律告知、参与决策及反常行为的时间关系', '将职业认知与持续异常行为作为依法推断明知、故意或过失的证据线索'),
    'AUTHORITY_AND_AGENCY': ('职权与代理外观', '核查身份、岗位实际职权、单位名义、组织实施、履行及相对人信赖', '分别争取职务代理、表见代理、追认或其他单位民事责任'),
    'OVERSIGHT_DUTY': ('组织管理与监督职责', '核查单位及上级管理人员的制度义务、知情、监督和纠正行为', '识别单位及其他组织责任与有权机关监督路径'),
}


SECTOR_PROBES = {
    'MILITARY': {
        'AFFIRMATIVE_DUTY':'从公开的现行军人职责、财产保护、报告和首长监管规范出发核查必须作为事项',
        'PROHIBITED_CONDUCT':'结合群众财产与军地关系，核查有禁必止及不得私拿、损坏、侵占群众财物的纪律条文及处分条件',
        'DUTY_OF_CARE':'核查部队主管人员、管理岗位和普通官兵的区别，防止假借职权行事',
        'PROFESSIONAL_KNOWLEDGE':'军人纪律教育及岗位职责可支持明知推断，但需事件时间、原始证据与反常决定联系',
        'AUTHORITY_AND_AGENCY':'核查军人所属单位、实际授权、单位名义、外观信赖与履行，军事纪律责任不排斥单位民事责任',
        'OVERSIGHT_DUTY':'依纪律条令核查首长维护纪律、发现问题制止纠正、上级监督及责任倒查义务',
    },
    'JUDICIAL': {
        'AFFIRMATIVE_DUTY': '依法履行告知送达、听审辩论、组织质证、依法调查及依法说明裁判理由等具体审判职务（依程序类型核验）',
        'PROHIBITED_CONDUCT': '不得超越审判职权、违法限制当事人合法行权、规避必要的审判程序或故意枉法裁判',
        'DUTY_OF_CARE': '核查裁判事实基础、证据合法进入程序、送达及审判组织的基本合法条件',
        'PROFESSIONAL_KNOWLEDGE': '职业资格、培训、法律告知与异常程序决定是否共同支持依法推断明知',
        'AUTHORITY_AND_AGENCY': '实际承办、决定、审批、组织人员的法定职权链，禁止借职衔推定所有审判权',
        'OVERSIGHT_DUTY': '依法负有的审判管理、程序纠错和依法监督责任以及有权机关范围',
    },
    'MEDICAL': {
        'AFFIRMATIVE_DUTY': '核查该岗位依法应为的诊疗、告知、记录、财产保管或医院管理职责，按案件事实逐项匹配',
        'PROHIBITED_CONDUCT': '核查依法禁止侵占财产、越权处置或违法阻断患者及其他相对人权利的行为',
        'DUTY_OF_CARE': '核查医疗或管理岗位的专业注意、核验和风险防范职责及其适用范围',
        'OVERSIGHT_DUTY': '核查医院对工作人员职务行为、管理决定及实际履行的制度与监督职责',
    },
    'CORPORATE': {
        'AFFIRMATIVE_DUTY': '核查授权、合同履行、财产保护、内部报告、管理职责和岗位分工',
        'PROHIBITED_CONDUCT': '核查越权处分、利益冲突、隐匿交易、侵占或其他依法禁止的行为',
        'OVERSIGHT_DUTY': '核查单位授权外观、审批、实际履行及管理人员的监督纠正责任',
    },
    'PUBLIC': {
        'AFFIRMATIVE_DUTY': '核查法定受理、调查、告知、行政管理及依法保护权利的积极职权',
        'PROHIBITED_CONDUCT': '核查行政权力不得滥用、越权、徇私或违法限制程序权利的条件',
        'OVERSIGHT_DUTY': '核查依法负担的监管、报告、纠错与督办责任及权限',
    },
    'LAWYER': {
        'AFFIRMATIVE_DUTY': '依据律师法第三、二十五、三十、三十五条及实际委托核查律师依法代理、取证、权利维护等主动职责',
        'PROHIBITED_CONDUCT': '核查律师法第三十九、四十条利益冲突、故意虚假证据、妨碍取证及不正当影响司法行为，分别审查构成条件',
        'DUTY_OF_CARE': '核查委托范围、重大诉讼节点和律师法第三十条合理尽职行为，不得以败诉当然推断失职',
        'PROFESSIONAL_KNOWLEDGE': '律师专业知识、已获证据、程序请求及反常选择共同核查，不能单凭执业身份推断故意',
        'AUTHORITY_AND_AGENCY': '律师授权、律所统一受托及执业机构登记分别核实；对方代理身份不等于被告单位的职务代理',
        'OVERSIGHT_DUTY': '核查律师事务所利益冲突审查、重大案件监督及对本所律师管理，个人违法与机构疏于管理分立',
    },
    'EDUCATION': {
        'AFFIRMATIVE_DUTY': '核查教育机构管理、学生权益、资产及机构运营方面对应岗位的法定义务',
        'OVERSIGHT_DUTY': '核查校内决策、监督和对具体实施人员的管理职责',
    }
}

NORM_HINTS = {
    'AUTHORITY_AND_AGENCY': ['民法典第一百七十条（职务代理）', '民法典第一百七十二条（表见代理）', '民法典第一千一百九十一条（用人单位责任）'],
    'PROFESSIONAL_KNOWLEDGE': ['刑法有关罪名的主观要件与相应证明标准（依具体罪名核实）'],
    'OVERSIGHT_DUTY': ['依法适用的机构组织、纪律、监察及行业管理规范（逐项核实）'],
}


def _rows(case: dict) -> list[dict]:
    out, by_id = [], {}
    for section in ('actors', 'parties', 'defendant', 'defendants', 'plaintiffs', 'organizations', 'related_organizations'):
        src = case.get(section)
        if isinstance(src, dict):
            entries = [(str(src.get('id') or section), src)] if any(k in src for k in ('name','position','job_title','post','title')) else list(src.items())
        elif isinstance(src, list):
            entries = [(str(i), row) for i,row in enumerate(src)]
        else:
            continue
        for uid, item in entries:
            if not isinstance(item, dict):
                continue
            rid = str(item.get('id') or uid)
            if rid in by_id:
                old=by_id[rid]
                for field, val in item.items():
                    if (old.get(field) is None or old.get(field)=='') and val not in (None,''):
                        old[field]=val
                    elif old.get(field) not in (None,'') and val not in (None,'') and old[field]!=val:
                        old.setdefault('identity_source_conflicts',{}).setdefault(field,[]).append(
                            {'source_section':section, 'contradicting_value':val})
                continue
            row={'actor_id':rid, 'section':section, 'name':str(item.get('name') or ''), **item}
            by_id[rid]=row
            out.append(row)
    # Actors present only in a related-case original were previously invisible
    # to professional duty matching. Keep docket-local identity by default.
    for member in (case.get('case_family') or {}).get('cases') or []:
        if not isinstance(member,dict):continue
        cid=str(member.get('case_id') or '')
        raw=member.get('actors') or []
        entries=[{'actor_id':key,**v} for key,v in raw.items() if isinstance(v,dict)] if isinstance(raw,dict) else raw
        for actor in entries:
            if not isinstance(actor,dict):continue
            local=str(actor.get('actor_id') or actor.get('id') or '')
            if not local:continue
            person_id=cid+'::'+local
            if person_id in by_id:
                current=by_id[person_id]
                if actor.get('law_firm') and current.get('law_firm') and current['law_firm']!=actor['law_firm']:
                    current.setdefault('identity_source_conflicts',{}).setdefault('law_firm',[]).append(
                         {'source_section':'case_family.cases.actors','contradicting_value':actor['law_firm']})
                continue
            entry={'actor_id':person_id,'section':'case_family.cases.actors',
                   'case_id':cid,'source_local_actor_id':local,'name':str(actor.get('name') or ''),
                   **actor}
            entry['actor_id']=person_id
            by_id[person_id]=entry;out.append(entry)
    return out


def _position(row: dict) -> str:
    for key in ('position', 'job_title', 'post', 'occupational_title', '职务', '岗位', 'title', 'military_service_status', 'service_status'):
        value = row.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    other = row.get('role')
    if isinstance(other, str) and other.strip() and other.strip() not in ('原告','被告','证人','被害人','申请人','上诉人','控告人','第三人','辩护人','当事人'):
        return other.strip()
    return ''


def _position_from_original(case: dict, row: dict) -> tuple[str, list[str]]:
    """Discover a title immediately preceding a known person's name.

    The narrative remains an unverified source, not proof of appointment.
    Do not guess a worker from a generic occurrence of the word 副院长.
    """
    name = str(row.get('name') or '')
    if len(name) < 2:
        return '', []
    titles = ('现役军人','现役军官','现役士兵','现役武警','武警官兵','军官','军士','义务兵','副院长','院长','副校长','校长','副总经理','总经理','董事长','董事','经理',
              '法官','审判长','审判员','执行法官','检察官','医师','医生','护士','律师',
              '书记员','科主任','处长','局长','负责人','工作人员')
    for event in case.get('events') or []:
        if not isinstance(event,dict):continue
        body = str(event.get('description') or '')
        at = body.find(name)
        if at < 0: continue
        before = body[max(0,at-9):at]
        for title in titles:
            if before.endswith(title):
                return title, [str(v) for v in (event.get('evidence_refs') or [])]
    return '', []


def _org_text(row: dict, case: dict) -> str:
    ref = str(row.get('organization_id') or row.get('employer_id') or row.get('institution_id') or '')
    orgs = case.get('organizations') or case.get('institution') or {}
    if isinstance(orgs, dict):
        detail = orgs.get(ref)
        if isinstance(detail, dict):
            return ' '.join(str(detail.get(k) or '') for k in ('name','type','sector','organization_type'))
        if any(k in orgs for k in ('name','type','sector')):
            return ' '.join(str(orgs.get(k) or '') for k in ('name','type','sector'))
    return ' '.join(str(row.get(k) or '') for k in ('organization','office','law_firm','employer','organization_name','institution','organization_type','sector')).strip()


def _sector(pos: str, org: str, service_status: str='') -> str:
    if any(t in service_status for t in ('现役军人','现役军官','军官现役','现役军士','现役士兵','义务兵','现役武警')):
        return 'MILITARY'
    if any(x in pos for x in ROLE_HINTS['MILITARY']) and not any(x in pos for x in ('退役军人', '退伍军人', '退役军官', '退役军士', '退役士兵', '军队文职')):
        return 'MILITARY'
    if any(x in org for x in ROLE_ORG_HINTS['MILITARY']):
        # A military-run hospital/school does not turn every civilian clinician/teacher into active-duty personnel.
        for professional in ('MEDICAL','EDUCATION','JUDICIAL'):
            if any(x in pos for x in ROLE_HINTS[professional]) and pos not in ('院长','副院长'):
                return professional
        return 'MILITARY_AFFILIATED_UNVERIFIED'
    # Institution type outranks ambiguous job titles such as 副院长.
    for field, hints in ROLE_ORG_HINTS.items():
        if any(x in org for x in hints):
            return field
    for field in ('JUDICIAL', 'PUBLIC', 'LAWYER', 'MEDICAL', 'EDUCATION', 'CORPORATE'):
        if any(x in pos for x in ROLE_HINTS.get(field, ())):
            if pos in ('院长', '副院长'):
                return 'UNCERTAIN_INSTITUTION'
            return field
    return 'UNKNOWN_OCCUPATION'



# Existing occupational provider owns this branch. No second controller or fact ledger.
_LAWYER_SOURCE = 'https://xzfy.moj.gov.cn/c/2021-01-06/487877.shtml'
_FIRM_SOURCE = 'https://www.moj.gov.cn/pub/sfbgwapp/zwgk/tzggApp/202105/t20210517_395644.html'
_FIRM_DUTIES = (
    ('AFFIRMATIVE_DUTY', '律师法第二十三、二十五条；律师事务所管理办法第四十六条', '统一受托、利益冲突审查、执业管理', '执业机构登记、受托合同、案件登记、冲突审查记录'),
    ('PROHIBITED_CONDUCT', '律师法第五十条第（五）（八）项；律师事务所管理办法第四十六、五十条', '不得违规受理利益冲突业务；不得疏于管理造成严重后果', '同案及关联案各方委托人、实际知悉及审查决定、具体严重后果'),
    ('OVERSIGHT_DUTY', '律师法第二十三、五十条；律师事务所管理办法第四十九、五十条', '重大案件集体研究、检查督导及律师执业监督', '承办人员、负责人、审查审批、投诉报告及处理记录'),
    ('UNIT_CIVIL', '律师法第五十四条', '律师违法执业或过错致委托人损失时所在律所赔偿并可依法追偿', '委托人身份、实际委托关系、损害、过错、因果关系；对方当事人不直接适用第五十四条'),
)

def _lawyer_firm_candidates(actor: dict, position: str, case: dict | None = None) -> dict:
    """Extract the named practice office, NOT a proven legal group/branch relation."""
    raw=[]
    for key in ('office','law_firm','organization','organization_name','employer','institution'):
        val=actor.get(key)
        if isinstance(val,str) and '律师事务所' in val:
            raw.append((key,val.strip()))
    # Institution references are not names. Resolve the organization table
    # before deciding there is no employing/practicing firm.
    if case is not None:
        org_text=_org_text(actor,case)
        if '律师事务所' in org_text:
            candidate=org_text.split('律师事务所')[0].strip()+'律师事务所'
            if candidate:raw.append(('organization_id_resolved',candidate))
    for value in (actor.get('identity_source_conflicts') or {}).get('law_firm',[]):
        if not isinstance(value,dict):continue
        candidate=str(value.get('contradicting_value') or '').strip()
        if '律师事务所' in candidate:raw.append(('conflicting_original_firm_source',candidate))
    for match in re.finditer(r'([\u4e00-\u9fa5（）()·]{2,55}律师事务所)律师', position):
        raw.append(('position_text',match.group(1)))
    firms=[]
    for origin,name in raw:
        # OCR whitespace and numbered filenames are presentation variants;
        # leave materially distinct head/branch entities separate.
        canonical=re.sub(r'\s+','',re.sub(r'^\d+[-－_、.]*','',name))
        if not any(re.sub(r'\s+','',x['name'])==canonical for x in firms):
            firms.append({'name':canonical,'source_field':origin})
    return {'candidates':firms, 'status':'PRACTICE_INSTITUTION_NAMED_NOT_REGISTRATION_VERIFIED' if firms else 'FIRM_IDENTITY_TO_VERIFY',
       'never_merge_head_office_and_branch_by_similar_name':True,
       'actual_registration_and_branch_obligations_pending':True}

_FIRM_2026_BY_OPERATOR={
    'AFFIRMATIVE_DUTY':'律师法（2026修正）第二十六、二十八条；律师事务所管理办法第四十六条',
    'PROHIBITED_CONDUCT':'律师法（2026修正）第五十四条第（五）（八）项；律师事务所管理办法第四十六、五十条',
    'OVERSIGHT_DUTY':'律师法（2026修正）第二十六、五十四条；律师事务所管理办法第四十九、五十条',
    'UNIT_CIVIL':'律师法（2026修正）第五十八条（对委托人损失）',
}
_LAWYER_2026_ORIGINAL='https://sfj.beijing.gov.cn/sfj/zwgk/2024zcwj/744120751/fl91/744123073/'
_LAWYER_2017_ORIGINAL='https://xzfy.moj.gov.cn/c/2021-01-06/487877.shtml'

def _law_firm_rows(role: dict, source:dict, binds:dict, events:list[dict], paths:list[dict]) -> list[dict]:
    """Firm obligations are independent; routes are exact original actor-event candidates only."""
    rows=[]
    for firm in source['candidates']:
        # The organization has independent intake/conflict/oversight duties.
        # No personal act attribution means PENDING, not disappearance.
        event_refs={eid:{d:sorted(x['path_id'] for x in paths
            if x.get('event_id')==eid and x.get('domain')==d) for d in DOMAINS}
            for eid in binds['linked_event_ids']}
        for operator,articles,scope,proof in _FIRM_DUTIES:
            rowid=f"FIRM_DUTY:{role['actor_id']}:{operator}:{firm['name']}"
            source_url=_LAWYER_SOURCE if operator=='UNIT_CIVIL' else _FIRM_SOURCE
            by_event={}
            for eid in binds['linked_event_ids']:
                date=next((str(x.get('time') or '') for x in events if x.get('event_id')==eid),'')
                if date.startswith(('20','19')) and date[:10]>='2026-09-01':
                    by_event[eid]={'statute_version':'2026-09-01_ONWARD','legal_authority':_FIRM_2026_BY_OPERATOR[operator],
                        'official_source':_LAWYER_2026_ORIGINAL,'event_date':date}
                else:
                    by_event[eid]={'statute_version':'PRE_2026-09-01_NEEDS_ORIGINAL_DATE_CONFIRMATION' if not date else '2017_REVISION_APPLICABLE',
                        'legal_authority':articles, 'official_source':_LAWYER_2017_ORIGINAL,'event_date':date}
            rows.append({
             'operator_id':rowid, 'lawyer_actor_id':role['actor_id'], 'lawyer_name':role['name'],
             'firm_name':firm['name'],'firm_identity_source':firm['source_field'],
             'provenance_refs':list(role.get('position_source_refs') or []),
             'actor_exact_event_link_status':'EXACT_ACTOR_EVENT' if event_refs else 'UNATTRIBUTED_IN_SOURCE_REVIEW_PENDING',
             'firm_identity_status':'PRACTICE_OFFICE_IDENTIFIED_LEGAL_ENTITY_AND_TENURE_PENDING',
             'firm_registration_verified':False,'head_branch_relationship_verified':False,
             'organization_duty_kind':operator,
             'legal_authority':('；'.join(dict.fromkeys(v['legal_authority'] for v in by_event.values())) if by_event else articles),
             'event_date_norm_versions':by_event,
             'official_source':source_url,'legal_version':'EVENT_TIME_SPLIT_2017_2026_09_01',
             'duty_or_prohibition':scope,'required_original_proof':proof,
             'liability_status':'OPEN_CONDITIONAL_INSTITUTION_REVIEW_NOT_ESTABLISHED',
             'linked_actor_event_ids':sorted(event_refs),
             'event_liability_candidate_paths_by_domain':event_refs,
             'firm_liability_not_inferred_from_individual_wrongdoing':True,
             'distinct_civil_rule': 'LAWYER_ACT_2017_ARTICLE_54_OR_2026_ARTICLE_58_ONLY_FOR_ENTRUSTING_CLIENT' if operator=='UNIT_CIVIL' else 'REVIEW_ARTICLE_50_INDEPENDENT_ELEMENTS',
             'claimant_action':{
               'request':f'请求核查{firm["name"]}对所涉律师实际受托、利益冲突、重大案件监督及违法线索的管理履行；保全{proof}，依法区分个人、律所及必要的上级监督责任',
               'target':'律师事务所所在地有权司法行政机关、律师协会；涉及程序纠错向审理法院，民事赔偿依实体诉权另行核实',
               'instrument':'律师及执业机构责任与法定管理义务调查申请／投诉线索暨原件保全清单',
               'effect_to_seek':'核实并纠正侵权程序，依法审查独立组织责任、必要的行政行业处分及有条件的民事救济',
               'deadline':'核查行为时法及相应受理时限'},
             'no_automatic_professional_misconduct_or_criminal_guilt':True,
             'not_established_that_opposing_party_is_law_firm_client':True,
            })
    return rows

def _match_events(case: dict, row: dict) -> list[dict]:
    target = {str(row.get('actor_id') or '')} - {''}
    if row.get('section')!='case_family.cases.actors' and not row.get('case_id'):
        if row.get('name'):target.add(str(row['name']))
    # Original case-local actor and normalized legal-role ledger share one
    # verified CASE::PERSON::ID -> CASE::ID mapping, never a name-only merge.
    identity=str(row.get('actor_id') or '')
    if identity.count('::PERSON::')==1:
        caseid,local=identity.split('::PERSON::',1)
        if caseid and local:target.add(caseid+'::'+local)
    elif '::LAWYER:' in identity:
        caseid,local=identity.split('::',1)
        target.add(caseid+'::PERSON::'+local)
    found=[]
    for i,e in enumerate(case.get('events') or []):
        if not isinstance(e, dict):continue
        raw = e.get('actor') or e.get('actor_id')
        actor = str(raw.get('id') or raw.get('name') or '') if isinstance(raw,dict) else str(raw or '')
        people = e.get('actor_ids') or []
        if actor in target or any(str(p) in target for p in people):
            found.append({'event_id':str(e.get('id') or f'UNIDENTIFIED_EVENT_{i}'),
                'description':e.get('description'), 'time':e.get('time'),
                'kind':e.get('kind'), 'evidence_refs':[str(x) for x in e.get('evidence_refs', [])]})
    return found


def _binding(actor: dict, events: list[dict], paths: list[dict]) -> dict:
    ids={e['event_id'] for e in events}
    match=[p for p in paths if p.get('event_id') in ids]
    return {'linked_event_ids':sorted(ids),
            'domain_path_ids':{d:[p['path_id'] for p in match if p.get('domain')==d] for d in DOMAINS},
            'status':'EXACT_EVENT_ACTOR_MATCH' if ids else 'ACTOR_EVENT_ASSOCIATION_PENDING',
            'never_infer_unrelated_actor_link': True}


def _role_source_audit(case: dict, actor: dict, selected_position: str) -> list[dict]:
    """Compare earlier/later source assertions and do not assume concealment intent."""
    ident=str(actor.get('actor_id') or '')
    name=str(actor.get('name') or '')
    statements=[]
    baseline={'actor_id':ident,'position':selected_position,
              'recorded_at':actor.get('position_recorded_at') or actor.get('recorded_at'),
              'effective_at':actor.get('position_start'),
              'source_refs':actor.get('position_evidence_refs') or actor.get('identity_evidence_refs') or [],
              'source_kind':'initial_actor_field'}
    if selected_position:statements.append(baseline)
    for field, vals in actor.get('identity_source_conflicts', {}).items():
        if field not in ('position','job_title','post','service_status','military_service_status','职务','岗位'):continue
        for x in vals:
            statements.append({'actor_id':ident,'position':str(x.get('contradicting_value') or ''),
              'recorded_at':x.get('recorded_at'),'effective_at':x.get('effective_at'),
              'source_refs':x.get('evidence_refs') or [],'source_kind':str(x.get('source_section') or 'other_field')})
    for raw in (case.get('role_records') or []) + (case.get('position_statements') or []):
        if not isinstance(raw,dict):continue
        if str(raw.get('actor_id') or raw.get('person_id') or '') != ident and (not name or str(raw.get('name') or '') != name):continue
        value=raw.get('position') or raw.get('job_title') or raw.get('service_status')
        if not value:continue
        statements.append({'actor_id':ident,'position':str(value),
            'recorded_at':raw.get('recorded_at') or raw.get('issued_at') or raw.get('created_at'),
            'effective_at':raw.get('effective_at') or raw.get('position_start'),
            'source_refs':[str(r) for r in (raw.get('evidence_refs') or [])],
            'source_kind':str(raw.get('source_kind') or 'role_record')})
    statements.sort(key=lambda x:(not bool(x['recorded_at']),str(x['recorded_at'] or ''),str(x['effective_at'] or ''), x['source_kind']))
    reviews=[]
    for i,early in enumerate(statements):
        for later in statements[i+1:]:
            if early['position']==later['position']:continue
            evidence_status='TIMELINE_AND_TENURE_TO_VERIFY'
            if early['effective_at'] and later['effective_at'] and early['effective_at']!=later['effective_at']:
                evidence_status='POSSIBLE_LEGITIMATE_SUCCESSION_NEEDS_APPOINTMENT_DOCUMENTS'
            elif early['recorded_at'] and later['recorded_at'] and str(early['recorded_at'])<str(later['recorded_at']):
                evidence_status='LATER_DIFFERENT_ASSERTION_NEEDS_REASON_AND_BENEFIT_AUDIT'
            reviews.append({'actor_id':ident,'earlier':deepcopy(early),'later':deepcopy(later),
                'chronology_status':evidence_status,
                'why_change_requires_inquiry':True,
                'interest_direction_hypotheses':['是否试图改变行为时的职务归属及权限范围',
                    '是否影响单位承担责任、个人责任或管理监督责任',
                    '是否试图合理化先前不符合程序的行为或改变证据解释'],
                'concealment_or_misrepresentation':'HYPOTHESIS_NOT_PROVED',
                'alternative_explanations_to_verify':['正常任免或岗位调整','不同文件记载的时间截面不同','岗位简称或文件错误'],
                'specific_originals_to_obtain':['任免命令及生效日期','前后原件与制作时间记录',
                    '岗位职责与授权文件','争议行为原始记录','变化前后受益主体及程序效果'],
                'claimant_request':'要求解释前后岗位记载差异、调取完整任免授权链并核查变更对行为归责和诉讼权利的影响',
                'corroboration_required':True})
    return reviews


def _behavior_explanation_audit(case: dict, actor: dict, events: list[dict]) -> list[dict]:
    """Later conduct account must be checked against earlier act on same ISSUE.

    Never equate a later contradiction to proven deception; compare actual
    chronology, actor/authority, direct material gain and competing explanations.
    """
    actor_id=str(actor.get('actor_id') or '')
    name=str(actor.get('name') or '')
    statements=[]
    for e in case.get('events') or []:
        if not isinstance(e,dict):continue
        aid=e.get('actor_id') or e.get('actor')
        if isinstance(aid,dict):aid=aid.get('id') or aid.get('name')
        if str(aid) not in (actor_id,name):continue
        issue=e.get('issue_id') or e.get('disputed_object_id') or e.get('subject_id')
        assertion=e.get('asserted_fact') or e.get('behavior_explanation') or e.get('claim')
        if issue and assertion:
            statements.append({'id':str(e.get('id') or ''),'issue_id':str(issue),'statement':str(assertion),
                 'recorded_at':e.get('recorded_at') or e.get('created_at') or e.get('time'),
                 'occurred_at':e.get('time'),'source_refs':[str(x) for x in (e.get('evidence_refs') or [])],
                 'source_kind':'event'})
    for k in ('behavior_statements','conduct_explanations'):
        for row in case.get(k) or []:
            if not isinstance(row,dict):continue
            ident=str(row.get('actor_id') or row.get('person_id') or '')
            if ident not in (actor_id,name):continue
            issue=row.get('issue_id') or row.get('disputed_object_id')
            assertion=row.get('asserted_fact') or row.get('explanation') or row.get('statement')
            if issue and assertion:
                statements.append({'id':str(row.get('id') or ''),'issue_id':str(issue),'statement':str(assertion),
                    'recorded_at':row.get('recorded_at') or row.get('created_at'),
                    'occurred_at':row.get('occurred_at'), 'source_refs':[str(x) for x in (row.get('evidence_refs') or [])],
                    'source_kind':k})
    statements.sort(key=lambda x:(not bool(x['recorded_at']), str(x['recorded_at'] or ''),x['id']))
    reviews=[]
    for i,earlier in enumerate(statements):
        for later in statements[i+1:]:
            if earlier['issue_id']!=later['issue_id'] or earlier['statement']==later['statement']:continue
            reviews.append({'actor_id':actor_id,'issue_id':earlier['issue_id'],
                'earlier':deepcopy(earlier),'later':deepcopy(later),
                'comparison_status':'DIFFERENT_ACCOUNT_SAME_ISSUE_OLDER_ORIGINALS_NEEDED',
                'is_contradiction_established':False,
                'fact_to_prove':'同一事项后述为何与先前陈述或行为记载不同；核查行为时间与文书制作时间，不能用后补文本证明早先行为发生或程序已合法',
                'benefit_liability_causality':['变更解释是否降低个人违法归责','是否切断单位工作人员行为与单位责任的联系',
                    '是否影响程序救济、证据采信或监督责任','是否存在其他正当解释及原始证据'],
                'possible_concealment':'UNPROVEN_HYPOTHESIS_REQUIRING_EVIDENCE',
                'claimant_relief_first':'要求调取行为发生时的原始记录及历次陈述，审查后述选择对己方程序权利和民刑组织责任的实际影响',
                'proposed_evidence_actions':['比对原始记录和后补文书制作日期','核查决定审批、发文权限及受益主体',
                    '取得人事职责及行为发生时授权材料','区分客观事实冲突与仅措辞差异'],
                'duty_and_liability_tracks_preserved':list(DOMAINS)})
    return reviews


def _role_rights_action(sector: str, op: str, matched: dict, events: list[dict], fallback: dict) -> dict:
    if sector!='MILITARY':return fallback
    has_property=any(any(w in str(e.get('description') or '') for w in ('占有','侵占','拿走','拿','搬走','损坏','财产','财物','扣留','拒还','强占')) for e in events)
    if op=='PROHIBITED_CONDUCT' and has_property:
        return {'request':'首先主张停止侵害、返还财物并依法赔偿；据纪律条令第101条第4项请求核查现役身份及私拿损坏群众财物等具体违纪要件，同时追究应负监督责任者',
        'target':'依法有权受理的民事法院、相关军队管理及纪律监督机关（具体权限和申请资格待核）',
        'instrument':'财产返还与赔偿主张、涉军人员违规占有财物线索及原件目录',
        'effect_to_seek':'恢复财产权、依法追究直接个人与负有职责的组织人员责任，单位民事责任路径同时保留',
        'deadline':'按实际请求和受诉机关法定期间核实'}
    if op=='OVERSIGHT_DUTY':
        return {'request':'请求调查直接实施者、实际指挥人及负有制止、报告、查处职责的首长和监督人员，并依法纠正侵害、追究对应主体责任与领导责任',
        'target':'有权限的军队机关、纪律监督部门或依法受理法院（待核）',
        'instrument':'岗位及领导监督义务违反线索、权责时序表、原始证据目录',
        'effect_to_seek':'发现直接责任、监督责任和领导责任并取得纠正违法及实体救济',
        'deadline':'核查行为时法规与申请期限'}
    return fallback


def audit(case: dict, liability: dict) -> dict:
    if not isinstance(case,dict):raise TypeError('case required')
    paths = liability.get('responsibility_ledger') or []
    actors = _rows(case)
    import importlib.util, sys
    from pathlib import Path
    spec=importlib.util.spec_from_file_location('jwz_role_normative_rules',Path(__file__).with_name('role_normative_rules.py'))
    norm_provider=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=norm_provider
    spec.loader.exec_module(norm_provider)
    norm_candidates=norm_provider.norm_candidates
    conflict_audits=[]
    behavior_audits=[]
    actual = []
    duties=[]
    firm_ledger=[]
    for a in actors:
        position = _position(a)
        inferred_title, inferred_refs = _position_from_original(case,a) if not position else ('',[])
        if not position: position = inferred_title
        # A procedural role (plaintiff, victim, defendant) is NOT an occupational post.
        if not position:
            continue
        org = _org_text(a, case)
        adjacent_title, adjacent_refs = _position_from_original(case,a)
        explicit_service=str(a.get('service_status') or a.get('military_service_status') or '')
        if not explicit_service and not _position(a) and adjacent_title in ROLE_HINTS['MILITARY']:
            explicit_service=adjacent_title
        sector = _sector(position,org,explicit_service)
        conflict_audits.extend(_role_source_audit(case,a,position))
        behavior_audits.extend(_behavior_explanation_audit(case,a,_match_events(case,a)))
        events = _match_events(case,a)
        binds = _binding(a,events,paths)
        posrefs = [str(x) for x in (a.get('identity_evidence_refs') or a.get('position_evidence_refs') or inferred_refs or [])]
        firm_candidates=_lawyer_firm_candidates(a,position,case) if sector=='LAWYER' else {'candidates':[],'status':'NOT_LAWYER'}
        if sector=='LAWYER' and firm_candidates['candidates'] and not org.strip():
            org=firm_candidates['candidates'][0]['name']
        role = {'actor_id':str(a.get('actor_id')), 'name':a.get('name'), 'position':position,
                'institution':org, 'sector':sector, 'position_source_refs':posrefs,
                'law_firm_identity_candidates':deepcopy(firm_candidates['candidates']),
                'organization_identity_status':firm_candidates['status'],
                'military_status_probe': {'text':explicit_service,'evidence_refs':adjacent_refs if not a.get('service_status') else posrefs,
                    'active_status_finally_verified':False},
                'position_status':'CONFLICTING_POSITION_SOURCES_PENDING' if a.get('identity_source_conflicts',{}).get('position') else 'NARRATIVE_TITLE_PENDING_CONFIRMATION' if inferred_title else 'SOURCE_TO_VERIFY' if posrefs else 'ASSERTED_POSITION_PENDING_PROOF',
                'time_scope_to_verify':{'start':a.get('position_start'),'end':a.get('position_end')},
                'event_ids':binds['linked_event_ids'],
                'identity_source_conflicts':deepcopy(a.get('identity_source_conflicts',{}))}
        actual.append(role)
        if sector=='LAWYER':firm_ledger.extend(_law_firm_rows(role,firm_candidates,binds,events,paths))
        for op in OPERATORS:
            label, query, effect = OPERATOR_PURPOSE[op]
            norm = list(NORM_HINTS.get(op,[]))
            if op in ('AFFIRMATIVE_DUTY','PROHIBITED_CONDUCT') and sector=='JUDICIAL':
                norm += ['刑事诉讼法、民事诉讼法或行政诉讼法有关审判职权及程序义务（按本案诉讼类型逐条核实）']
            if op=='PROHIBITED_CONDUCT' and sector=='JUDICIAL':
                norm += ['刑法第三百九十九条（仅在法定构成要件及主观故意条件成立时核查）']
            if sector=='CORPORATE' and any(t in position for t in ('董事','经理','监事','高级管理人员')) and op in ('AFFIRMATIVE_DUTY','PROHIBITED_CONDUCT','DUTY_OF_CARE'):
                norm += ['公司法第一百八十条（董事监事高管忠实勤勉义务，核实主体资格及施行版本）', '公司法第一百八十一条、第一百八十八条（依具体主体与行为确认适用）']
            if sector=='MEDICAL' and any(t in position for t in ('医师','医生')) and op in ('AFFIRMATIVE_DUTY','DUTY_OF_CARE'):
                norm += ['医师法相关医师执业义务（依行为日期和职业身份核对原始有效版本）']
            evidence=sorted({ref for e in events for ref in e['evidence_refs']})
            matched=norm_candidates(sector,op,events,position=position,status=explicit_service)
            # A military officer may also be a practicing doctor; legal specialties coexist.
            if sector=='MILITARY' and any(x in position for x in ('医生','医师')):
                extra=norm_candidates('MEDICAL',op,events,position=position)
                matched['matched'].extend(extra['matched'])
            norm.extend(f"{r['title']}·{r['article']}（{r['issuer']}，{r['effective_from']}起，需核实适用）" for r in matched['matched'])
            legal_status='OPEN_DUTY_VERIFICATION' if sector not in ('UNKNOWN_OCCUPATION','UNCERTAIN_INSTITUTION') else 'PENDING_INSTITUTION_CLASSIFICATION'
            default_action={'request':f'依法核查{label}、实际行为和相关责任，保全原始岗位职责、授权和履职记录',
                    'target':'依具体权利及责任确定有权受理机关（待核）',
                    'instrument':'岗位职责及违法/失职责任审查申请与证据清单（按受诉程序确定）',
                    'effect_to_seek':effect, 'deadline':'依程序阶段核对'}
            claimant_action=_role_rights_action(sector,op,matched,events,default_action)
            duties.append({'operator_id':f"DUTY:{role['actor_id']}:{op}",
                'actor_id':role['actor_id'],'position':position,'sector':sector,
                'operator':op,'duty_name':label,'duty_question':SECTOR_PROBES.get(sector,{}).get(op,query),
                'applicable_law_candidates':norm,
                'matched_normative_authorities':matched['matched'],
                'norm_source_urls':[x['official_source'] for x in matched['matched']],
                'public_power_permission_audit':{ 'public_office_must_have_authority': sector in ('MILITARY','PUBLIC','JUDICIAL'),
                    'lack_of_authority_triggers_review_not_automatic_criminal_liability':True,
                    'private_citizens_have_no_general_permission_precondition':True},
                'duty_legal_status':legal_status,
                'legal_source_version':'NOT_YET_VERIFIED',
                'duty_is_established':False,
                'actual_event_ids':binds['linked_event_ids'],
                'event_chronology':deepcopy(events),
                'evidence_refs':evidence,
                'required_proof':{'position_and_term':posrefs, 'actual_authority':'POSITION_RULES_PENDING',
                    'normative_source':'ORIGINAL_STATUTE_AND_VERSION_PENDING',
                    'event_and_causation':evidence, 'subjective_knowledge':'PROFESSIONAL_BASIS_PLUS_CONDUCT_PENDING'},
                'claimant_proposition':effect,
                'claimant_action':claimant_action,
                'liability_links':deepcopy(binds['domain_path_ids']),
                'liability_links_by_event':{eid:{d:sorted(p['path_id'] for p in paths
                    if p.get('event_id')==eid and p.get('domain')==d and p.get('path_id'))
                    for d in DOMAINS} for eid in binds['linked_event_ids']},
                'event_link_status':binds['status'],
                'criminal_liability_established':False,
                'civil_liability_established':False,
                'organizational_liability_established':False,
                'professional_knowledge_inference':{
                    'status':'SUPPORTING_PROPOSITION_NOT_GUILT_FINDING' if op=='PROFESSIONAL_KNOWLEDGE' else 'NOT_APPLICABLE',
                    'support':'professional_training_and_role_plus_abnormal_conduct_plus_chronology',
                    'requires_independent_corrobation':True,
                    'does_not_require_actor_confession':True} if op=='PROFESSIONAL_KNOWLEDGE' else None,
            })
    out={'status':'ACTIVATED' if duties else 'NO_OCCUPATIONAL_POST_IDENTIFIED',
         'duty_operator_version':'ROLE_DUTY_V1',
         'roles':actual,'duty_ledger':duties,
         'law_firm_organization_duty_ledger':firm_ledger,
         'law_firm_independent_duties_delivered':
             not any(r['sector']=='LAWYER' and r['law_firm_identity_candidates'] for r in actual) or bool(firm_ledger),
         'law_firm_actor_event_backlinks_pending':[r['actor_id'] for r in actual
             if r['sector']=='LAWYER' and r['law_firm_identity_candidates'] and not r['event_ids']],
         'role_conflict_causal_audit':conflict_audits,
         'behavior_explanation_causal_audit':behavior_audits,
         'role_norm_registry':'rules/role_norm_registry.json',
         'conflicting_roles_need_motive_benefit_and_source_audit':True,
         'shared_liability_domains':list(DOMAINS),
         'operator_set':list(OPERATORS),
         'duty_to_event_to_liability_trace_complete':all(
             set(x['liability_links'])==set(DOMAINS) and all(isinstance(v,list) for v in x['liability_links'].values()) for x in duties),
         'no_duty_or_guilt_from_title_alone':True,
         'positive_claimant_duties_before_opponent_exculpation':True,
         'original_statute_version_required':True}
    validate(out)
    return out


def validate(out:dict) -> None:
    if len(out['duty_ledger']) != len(out['roles'])*len(OPERATORS):
        raise AssertionError('actor role duty chain lost')
    ids=[x['operator_id'] for x in out['duty_ledger']]
    if len(set(ids))!=len(ids):raise AssertionError('duplicate obligation operator')
    for row in out['duty_ledger']:
        if not all(row['operator_id'] and row['claimant_action'].get(z) for z in ('request','target','instrument','effect_to_seek')):
            raise AssertionError('duty failed to reach procedural action')
        if set(row['liability_links'])!=set(DOMAINS):raise AssertionError('missing civil-criminal-organizational liability track')
        per_event=row.get('liability_links_by_event') or {}
        if set(per_event)!=(set(row.get('actual_event_ids') or [])):
            raise AssertionError('person-duty event-specific responsibility event missing')
        for domain in DOMAINS:
            all_path_ids={pid for event in per_event.values() for pid in event.get(domain,[])}
            if all_path_ids!=set(row['liability_links'][domain]):
                raise AssertionError('role duty cross-event liability aggregation changed')
        for eid,links in per_event.items():
            if set(links)!=set(DOMAINS):
                raise AssertionError('specific role duty event did not retain all responsibility domains')
        if row['duty_is_established'] and row['legal_source_version']=='NOT_YET_VERIFIED':
            raise AssertionError('unverified position duty illegally promoted')
        if row['criminal_liability_established'] or row['civil_liability_established'] or row['organizational_liability_established']:
            raise AssertionError('automatic guilt or liability from post')

    orgids=set()
    for firm in out.get('law_firm_organization_duty_ledger',[]):
        if firm['operator_id'] in orgids:raise AssertionError('duplicated law firm responsibility candidate')
        orgids.add(firm['operator_id'])
        if firm['firm_registration_verified'] or firm['head_branch_relationship_verified']:
            raise AssertionError('law firm identity and branch relation fabricated')
        if not firm['linked_actor_event_ids']:
            if (not firm.get('firm_name') or not firm.get('firm_identity_source') or
                firm.get('event_liability_candidate_paths_by_domain') or
                firm.get('actor_exact_event_link_status')!='UNATTRIBUTED_IN_SOURCE_REVIEW_PENDING'):
                raise AssertionError('unsourced or falsely attributed firm liability')
        if set(firm['linked_actor_event_ids'])!=set(firm['event_liability_candidate_paths_by_domain']):
            raise AssertionError('law firm source actor-event continuity lost')
        for eid,links in firm['event_liability_candidate_paths_by_domain'].items():
            if set(links)!=set(DOMAINS):raise AssertionError('law firm lost parallel liability review paths')
        if not all(firm['claimant_action'].get(k) for k in ('request','target','instrument','effect_to_seek')):
            raise AssertionError('law firm legal duties failed to propagate into procedure')

    # JSON Schema verifies the same machine boundary as the Python assertions.
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        return
    import json
    from pathlib import Path
    schema_path=Path(__file__).resolve().parents[1] / 'schemas' / 'role_duty.schema.json'
    if not schema_path.is_file():
        raise AssertionError('role duty machine contract missing')
    Draft202012Validator(json.loads(schema_path.read_text(encoding='utf8'))).validate(out)
