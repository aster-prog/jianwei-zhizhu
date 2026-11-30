"""Official-source-backed candidate norm matching, never automatic culpability.

Uses date-scoped reference rules. An organization-level source cannot prove the
individual's identity or jurisdiction. Individual versus institutional authority
is always evaluated separately, with claimant relief attached first.
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'rules' / 'role_norm_registry.json'


def _catalog() -> dict:
    r=json.loads(CATALOG.read_text(encoding='utf8'))
    assert r['registry_id']=='JWZ_ROLE_NORMS_V2'
    return r


def norm_candidates(sector: str, operator: str, events: list[dict], position: str = '', status: str = '') -> dict:
    texts=' '.join(str(e.get('description') or '')+' '+str(e.get('kind') or '') for e in events)
    dated=sorted({str(e['time'])[:10] for e in events if str(e.get('time') or '')[:10].count('-')==2})
    results=[]
    for src in _catalog()['authorities']:
        if sector=='MILITARY' and not src['id'].startswith('PLA_'):
            continue
        if sector=='CORPORATE' and src['id']!='PRC_COMPANY_2023':
            continue
        mapping = {'JUDICIAL':('PRC_JUDGE_2019',), 'PUBLIC':('PRC_PUBLIC_2020',),
                   'MEDICAL':('PRC_PHYSICIAN_2021',), 'EDUCATION':('PRC_TEACHER',),
                   'LAWYER':('PRC_LAWYER_2017',)}
        if sector not in ('MILITARY','CORPORATE') and src['id'] not in mapping.get(sector,()):
            continue
        if sector=='JUDICIAL' and not any(x in position for x in ('法官','审判员','审判长','执行法官','人民法院院长')):
            continue
        if sector=='MEDICAL' and not any(x in position for x in ('医师','医生')):
            continue
        if sector=='EDUCATION' and not any(x in position for x in ('教师','教授','教学')):
            continue
        if sector=='LAWYER' and '律师' not in position:
            continue
        if src['id']=='PRC_COMPANY_2023' and not any(t in position for t in ('董事','经理','监事','高级管理人员')):
            continue
        effective=[]
        for day in dated:
            effective.append({'event_day':day,'covered_by_textual_effective_window':
                src['effective_from'] <= day and (not src['effective_before'] or day < src['effective_before'])})
        if dated and not any(x['covered_by_textual_effective_window'] for x in effective):
            continue
        for rule in src['norms']:
            if rule['operator']!=operator:
                continue
            hit = [word for word in rule['trigger'] if word in texts]
            if rule['trigger'] and not hit:
                continue
            results.append({'authority_id':src['id'],'title':src['title'],
                'issuer':src['issuer'],'article':rule['article'],
                'official_source':src['official_url'],
                'effective_from':src['effective_from'],'effective_before':src['effective_before'],
                'covered_event_dates':effective,'matching_terms':hit,
                'investigative_purpose':rule['purpose'],
                'status':'SOURCE_LOCATED_EFFECTIVE_WINDOW_CHECKED_APPLICATION_PENDING',
                'cannot_prove_identity_breach_sanction_or_culpability':True})
    return {'matched':results,'dates':dated,'action_text':texts,
            'military_status_verification_required':sector=='MILITARY',
            'no_invented_sanction_from_discipline_slogan':True,
            'authority_constrained_to_actual_official_power':True,
            'private_party_lawful_activity_not_deemed_public_power':True}
