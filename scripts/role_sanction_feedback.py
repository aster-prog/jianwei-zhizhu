"""Proposed JWZ v1.11.9: exact-action duty-to-liability-to-sanction feedback.

Executed only against an authentic full-engine output. Review candidates are NOT
findings of legal breach, administrative sanction, civil liability, or crime.
"""
from __future__ import annotations
from copy import deepcopy
from collections import defaultdict
import json

DOMAINS = ('PERSONAL_CRIMINAL', 'UNIT_CIVIL', 'ORGANIZATIONAL')
SOURCES = {
    'CPL_2023': 'https://www.gzhzcourt.gov.cn/upload/editor/file/2025/08/04/6388989731436328121054632.pdf',
    'LAWYER_2017': 'https://xzfy.moj.gov.cn/c/2021-01-06/487877.shtml',
    'JUDICIAL_2026': 'https://www.court.gov.cn/fabu/xiangqing/514791.html',
}
JUDICIAL = {'JUDGMENT','JUDICIAL_REVIEW','PROCEDURAL_DECISION','AUTO_WITHDRAWAL_DECISION',
            'COURT_ACCEPTANCE','HEARING_DEFAULT','COURT_REVIEW_PROMISED', 'SERVE_OPPONENT',
            'SEND_COURT_MAIL_TO_GUAN'}
PLEADINGS = {'FILE_CLAIM','FILE_COUNTERCLAIM','NEW_CLAIM_FILED','CHOOSE_SEPARATE_ACTION',
             'SELECT_LITIGATION_PARTY','SUBMIT_PLEADING','DRAFT_NEW_CLAIM'}
EVIDENCE = {'SUBMIT_EXHIBIT','CHANGE_FACT_ACCOUNT','REUSE_WECHAT_IN_CLAIM','WITNESS_STATEMENT',
            'CLAIM_ACCEPTANCE_OCCURRED','SUBMIT_PLEADING'}

def _candidate(actor, event_type):
    """Specific review triggers, not a declaration that the conduct is illegal."""
    s = actor['sector']; out = []
    def add(code, law, article, duty, threshold, consequence, target, evidence):
        out.append(dict(candidate_id=code, legal_source=SOURCES[law], article=article,
          duty_or_prohibition=duty, elements_to_verify=threshold,
          possible_liability_or_sanction=consequence, receiving_authority=target,
          original_proof_requests=evidence, applicability_at_event='CHECK_OCCURRENCE_DATE_VERSION_AND_ROLE',
          status='REVIEW_CANDIDATE_NOT_ESTABLISHED'))
    if s in ('JUDGE','COURT_SUPPORT') and event_type in JUDICIAL:
        add('JUDICIAL_2026_ART_8','JUDICIAL_2026','第8条第（二）（七）项；第13、14条依职权分担',
            '法定审判职责、程序合法及诉讼权利保障',
            '核查行为时职责与旧法，是否故意明显违反法定程序或严重侵犯诉讼权利；明确个人作用',
            '符合条件依干部管理权限追究司法责任；不同于刑事定罪',
            '有关人民法院督察部门；依法涉及职务违法犯罪移交有权机关',
            ['审判记录','送达凭证','补正处理','承办人分工','合议庭评议','争议异议处理记录'])
        add('JUDICIAL_2026_ART_9','JUDICIAL_2026','第9条第（一）（二）项',
            '重大过失导致错误裁判与严重后果审查',
            '重大过失、错认事实/违反证据规则、错误裁判、严重后果、因果关系',
            '达到法定条件方可追究司法责任；依法排除合理法律理解分歧',
            '有关人民法院督察部门', ['一二审原始证据对照','裁判前已知材料','后果及因果链'])
    if s == 'LAWYER' and (event_type in PLEADINGS or event_type in EVIDENCE):
        add('LAWYER_ART_40_49','LAWYER_2017','第40条第（六）项、第49条第（四）项',
            '律师不得故意提供虚假证据或诱使他人提供虚假证据',
            '真实律师资格与代理职责、实际提供行为、故意、具体证据虚假及妨碍证明',
            '符合构成要件者由司法行政机关依法处罚；涉嫌犯罪依法另查',
            '律师执业地司法行政机关；律师协会依行业规范处理',
            ['律师委托与具体提交材料','证据形成修改日志','来源与当事人指示','是否实际知悉前案'])
    if s in ('PARTY','LEGAL_REPRESENTATIVE','LAWYER','LITIGATION_AGENT','PARTICIPANT_UNCLASSIFIED') and event_type in PLEADINGS:
        add('CPL_ART_115','CPL_2023','第115条',
            '禁止恶意串通或单方捏造民事案件基本事实利用诉讼侵害他人权益',
            '核查原始基本事实是否捏造、主观目的、程序发动与侵害对象；非仅两诉并存',
            '符合条件驳回请求、罚款拘留，构成犯罪另行审查',
            '受诉人民法院；涉嫌刑事由有权机关处理',
            ['原始诉状签署和起诉日期','在先案件受理与送达原件','事实陈述版本','律师委托与形成过程'])
    if s in ('WITNESS','PARTY','LAWYER','LITIGATION_AGENT') and event_type in EVIDENCE:
        add('CPL_ART_114','CPL_2023','第114条第（一）（二）项',
            '不得伪造毁灭重要证据或者指使贿买胁迫他人作伪证',
            '须有具体伪造、毁灭、指使、贿买或胁迫等行为及法定影响；普通证言矛盾不足',
            '符合条件由人民法院罚款拘留，构成犯罪另查',
            '审理法院；依法有权调查机关', ['证人历次证言原件','询问时身份提示','原始微信及形成过程','独立证据印证'])
    return out


def _verify_legacy_role_provider(audit:dict,result:dict) -> int:
    """Compare real old role provider with canonical primary actor IDs, no name-only merge."""
    actors={a['actor_id']:a for a in audit['duty_preconditions_first']['actors']}
    # Cross-provider hard gate: preflight canonical IDs CASE::PERSON and legacy
    # occupational IDs CASE::PERSON::PERSON must lead to the SAME action IDs.
    # An empty legacy duty ledger used to pass even when every person was active.
    legacy=result.get('role_duty_obligation_audit') or {}
    legacy_rows=legacy.get('duty_ledger') or []
    original_primary={a['action_id']:a.get('primary_actor_id')
                      for a in audit['all_participant_actor_root']['actions']}
    legacy_duty_by_actor=defaultdict(list)
    for item in legacy_rows:
        key=str(item.get('actor_id') or '')
        normalized=key.replace('::PERSON::','::',1) if '::PERSON::' in key else key
        legacy_duty_by_actor[normalized].append(item)
    missing_legacy=[]
    verified_legacy_events=set()
    # Only a VERIFIED case-qualified legacy role identity can bind a human
    # source action. The old standalone test fixture also has global 'judge'
    # role without proof that it denotes any particular case-qualified judge.
    # Keep such identities unresolved rather than invent cross-case equivalence.
    for actor_id,old in legacy_duty_by_actor.items():
        expected={aid for aid,primary in original_primary.items() if primary==actor_id}
        if not expected:continue
        original_role=actors.get(actor_id)
        if original_role is None:
            raise AssertionError('legacy actor missing in preflight identity: '+actor_id)
        if len(old)!=len(original_role['duties']):
            missing_legacy.append((actor_id,'DUTY_OPERATOR_COUNT_MISMATCH'))
            continue
        for duty in old:
            delivered=set(duty.get('actual_event_ids') or [])
            if not expected.issubset(delivered):
                missing_legacy.append((actor_id,'PERSON_EVENTS_LOST'))
                continue
            for aid in expected:
                for domain in DOMAINS:
                    want={r['path_id'] for r in result['responsibility_ledger']
                          if str(r.get('event_id'))==aid and r.get('domain')==domain}
                    got=set((duty.get('liability_links') or {}).get(domain) or [])
                    if not want or not want.issubset(got):
                        missing_legacy.append((actor_id,'LEGAL_DUTY_TO_PATH_MISSING:'+domain))
            verified_legacy_events.update(expected)
    if missing_legacy:
        raise AssertionError('legacy role provider dropped exact person/action/duty/penalty wiring: '+str(missing_legacy[:6]))
    return len(verified_legacy_events)


def attach(master: dict, audit: dict, result: dict) -> dict:
    """Mutate the existing one-source master and current consumers; mint NO paths.

    Called immediately after _master_origin_ledger and before it is copied to
    output, not as another controller or a second provider pass.
    """
    paths = {r['path_id']: r for r in result['responsibility_ledger']}
    actors = {a['actor_id']: a for a in audit['duty_preconditions_first']['actors']}
    binding = {b['event_id']: b for b in audit['automatic_norm_chains']['bindings']}
    finals = {b['event_id']: b for b in result['strategy_six_questions']['norm_to_claimant_actions']}
    original_actions = {x['action_id']: x for x in audit['all_participant_actor_root']['actions']}
    verified_legacy_count=_verify_legacy_role_provider(audit,result)
    records=[];reverse=defaultdict(list)
    for master_row in master['actions']:
        aid=master_row['action_id']
        source=original_actions[aid]
        actor_ids=master_row['actor_ids']
        exact=master_row['responsibility_exact_path_ids_by_domain']
        for dom in DOMAINS:
            if not exact.get(dom) or not all(p in paths and paths[p]['domain']==dom and
                                                    str(paths[p].get('event_id'))==aid for p in exact[dom]):
                raise AssertionError('cannot feed sanctions from shared project liability route: '+aid+':'+dom)
        norm=binding.get(aid)
        unknown_operator=bool(source.get('capacities',{}).get('unknown_operator'))
        if norm is None and actor_ids and not unknown_operator:
            raise AssertionError('named human act lacks norm candidate binding: '+aid)
        if norm is not None and norm['actor_id'] not in actor_ids:
            raise AssertionError('norm actor not a participant in act: '+aid)
        received=finals.get(aid)
        if received is None and not unknown_operator:
            raise AssertionError('sanction/strategy consumer missing: '+aid)
        matched_ops=[];op_ids=set(audit['duty_preconditions_first']['operator_ids'])
        for person in actor_ids:
            role=actors.get(person)
            if role is None:raise AssertionError('role operator untracked for actual person: '+person)
            role_ops=[o['operator_id'] for o in role['duties']]
            if not set(role_ops)<=op_ids:raise AssertionError('person role/duty preflight disappeared')
            matched_ops.extend(role_ops)
        person_rows=[]
        sanction_review_ids=[]
        for person in actor_ids:
            role=actors[person]
            candidates=[] if unknown_operator else _candidate(role,source['behavior_type'])
            # Reuse the ONE master original normative source; never rebuild new
            # law in an isolated sanction controller. Exact actor + source + act.
            if norm is not None and norm.get('actor_id')==person and not unknown_operator:
                seen={c['candidate_id'] for c in candidates}
                for law_route in norm.get('law_routes') or []:
                    route_name=str(law_route.get('route') or '')
                    if not (route_name.startswith('CRIMINAL_') or
                            route_name in ('LAWYER_PROFESSIONAL_DISCIPLINE',
                            'COURT_OFFICIAL_DUTY_INQUIRY','PUBLIC_DISCIPLINE')):
                        continue
                    if route_name in seen:continue
                    candidates.append({'candidate_id':route_name,
                        'legal_source':law_route.get('official_source'),
                        'article':law_route.get('articles'),
                        'duty_or_prohibition':law_route.get('candidate_elements'),
                        'elements_to_verify':'原始行为、法定身份、时点、主观要件、危害后果、管辖与法律时效逐项审查；不得仅因裁判错误或职业身份推定犯罪',
                        'possible_liability_or_sanction':('依刑法及刑事程序审查，不等于已经犯罪'
                            if route_name.startswith('CRIMINAL_') else '依职权审查行政、行业、组织责任而非自动处分'),
                        'receiving_authority':'依刑事管辖、司法纪律或职业监管权限另行核实',
                        'original_proof_requests':['岗位及任期原件','诉讼文书形成及提交日志','证据原始载体','知悉与选择时序','合议分工或授权资料'],
                        'applicability_at_event':'CHECK_OCCURRENCE_DATE_VERSION_AND_ROLE',
                        'status':'REVIEW_CANDIDATE_NOT_ESTABLISHED'})
                    seen.add(route_name)
            occurred=str(source.get('occurred_at') or '')
            for candidate in candidates:
                if candidate['candidate_id'].startswith('JUDICIAL_2026_'):
                    if occurred and occurred[:10]<'2026-09-01':
                        candidate['applicability_at_event']='POSTDATED_RULE_NOT_APPLIED_RETROACTIVELY'
                    elif occurred and occurred[:10]<'2026-10-21':
                        candidate['applicability_at_event']='ISSUED_2026_09_01_PUBLISHED_2026_10_21_EFFECTIVE_DATE_NEEDS_OFFICIAL_CHECK'
                    else:
                        candidate['applicability_at_event']='CURRENT_RULE_ROLE_ELEMENTS_AND_EFFECTIVE_VERSION_CHECK'
            # No named illegal act is inferred merely from missing personal role.
            person_rows.append({'actor_id':person,'sector':role['sector'],
              'role_and_tenure_status':role['legal_status'],
              'duty_operator_ids':[o['operator_id'] for o in role['duties']],
              'statutory_candidate_links':candidates,
              'role_and_event_proof_required':True,
              'nonmatched_sanction_path':'OPEN_ROLE_AND_NORM_REVIEW' if not candidates else None})
            for item in candidates:
                review_id='SANCTION_CHECK:'+aid+':'+person+':'+item['candidate_id']
                item['review_id']=review_id
                sanction_review_ids.append(review_id)
                reverse[item['candidate_id']].append({'actor_id':person,'action_id':aid,
                   'duty_operator_ids':person_rows[-1]['duty_operator_ids'],
                   'exact_liability_path_ids_by_domain':deepcopy(exact),
                   'source_root':source['source_root']})
        row={'action_id':aid,'case_id':source['case_id'],'occurred_at':source['occurred_at'],
             'event_type':source['behavior_type'],'source_root':source['source_root'],
             'human_capacity_actor_ids':deepcopy(source['capacities']),
             'evidence_refs':list(source['evidence_refs']),
             'norm_binding_id':norm['binding_id'] if norm is not None else None,
             'actual_operator_unknown_and_sanctions_not_attributed':unknown_operator,
             'statutory_role_operator_ids':sorted(set(matched_ops)),
             'rights_or_powers_ids':list(master_row['source_right_or_power_ids']),
             'exact_liability_paths_by_domain':deepcopy(exact),
             'person_duty_and_sanction_checks':person_rows,
             'sanction_review_ids':sorted(sanction_review_ids),
             'culpability_or_sanction_established':False,
             'prosecution_or_administration_not_automatically_initiated':True,
             'claimant_action':(received['claimant_action'] if received is not None else
                               master_row['final_claimant_action']),
             'target':(received['target'] if received is not None else master_row['final_target']),
             'instrument':(received['instrument'] if received is not None else master_row['final_instrument'])}
        records.append(row)
        master_row['role_duty_sanction_feedback_action_id']=aid
        master_row['all_stages']['role_to_penalty_reverse_propagation']=aid
        if norm is not None:
            norm['liability_path_ids_by_domain']=deepcopy(exact)
            norm['role_duty_sanction_feedback_action_id']=aid
        if received is not None:
            received['project_shared_routes_for_discovery_only']=deepcopy(received.get('liability_path_ids_by_domain',{}))
            received['liability_path_ids_by_domain']=deepcopy(exact)
            received['role_duty_sanction_feedback_action_id']=aid
            received['person_duty_and_sanction_checks']=deepcopy(person_rows)
            received['sanction_review_ids']=sorted(sanction_review_ids)
        for domain in DOMAINS:
            for pid in exact[domain]:
                route=paths[pid]
                route.setdefault('statutory_duty_operator_ids',[])
                route.setdefault('sanction_review_candidate_ids',[])
                for oid in sorted(set(matched_ops)):
                    if oid not in route['statutory_duty_operator_ids']:route['statutory_duty_operator_ids'].append(oid)
                for review_id in sorted(sanction_review_ids):
                    if review_id not in route['sanction_review_candidate_ids']:
                        route['sanction_review_candidate_ids'].append(review_id)
                for stage in ('liability','strategy','final_output'):
                    route.setdefault('trace',{}).setdefault(stage,{})
                    route['trace'][stage].setdefault('statutory_duty_operator_ids',[])
                    route['trace'][stage].setdefault('sanction_review_candidate_ids',[])
                    for oid in sorted(set(matched_ops)):
                        if oid not in route['trace'][stage]['statutory_duty_operator_ids']:
                            route['trace'][stage]['statutory_duty_operator_ids'].append(oid)
                    for sid in sorted(sanction_review_ids):
                        if sid not in route['trace'][stage]['sanction_review_candidate_ids']:
                            route['trace'][stage]['sanction_review_candidate_ids'].append(sid)
    data={'status':'EXACT_ACTION_FEEDBACK_CANDIDATES_NOT_LIABILITY_FINDINGS',
          'original_action_count':len(original_actions),
          'legacy_operator_to_exact_event_verified_count':verified_legacy_count,
          'legacy_role_actual_event_gates_passed':True,
          'action_return_count':len(records),'actions':records,
          'sanction_to_person_action_reverse_index':dict(reverse),
          'normative_sources_date_validation_required':True,'separate_liability_domains_preserved':True,
          'scope':'actual provider path identity checked; normative elements require real legal/evidence scrutiny'}
    verify(master,audit,result,data)
    return data


def verify(master:dict,audit:dict,result:dict,data:dict) -> None:
    if data.get('legacy_operator_to_exact_event_verified_count')!=_verify_legacy_role_provider(audit,result):
        raise AssertionError('legacy role duty source changed before penalty return')
    original={a['action_id'] for a in audit['all_participant_actor_root']['actions']}
    mapped={a['action_id'] for a in data.get('actions',[])}
    if original!=mapped or data['action_return_count']!=len(original):
        raise AssertionError('neural endings from human acts to sanctions lost')
    mastermap={a['action_id']:a for a in master['actions']}
    route_ids={r['path_id']:r for r in result['responsibility_ledger']}
    binds={r['event_id']:r for r in audit['automatic_norm_chains']['bindings']}
    finals={r['event_id']:r for r in result['strategy_six_questions']['norm_to_claimant_actions']}
    opposites=defaultdict(list)
    for item in data['actions']:
        aid=item['action_id'];ref=mastermap[aid]
        paths=item['exact_liability_paths_by_domain']
        if paths!=ref['responsibility_exact_path_ids_by_domain'] or \
           (aid in finals and paths!=finals[aid]['liability_path_ids_by_domain']) or \
           (aid in binds and paths!=binds[aid]['liability_path_ids_by_domain']):
            raise AssertionError('sanction→responsibility→human event exact-route return broken: '+aid)
        if item['norm_binding_id'] is None:
            if not item['actual_operator_unknown_and_sanctions_not_attributed']:
                raise AssertionError('known person norm source lost: '+aid)
        elif aid not in binds or item['norm_binding_id']!=binds[aid]['binding_id']:
            raise AssertionError('human→statute source cross-reference broken: '+aid)
        for domain in DOMAINS:
            if not paths.get(domain):raise AssertionError('missing required liability domain: '+aid)
            for pid in paths[domain]:
                r=route_ids.get(pid)
                if not r or r['domain']!=domain or str(r.get('event_id'))!=aid:
                    raise AssertionError('global instead of action-specific liability path: '+aid)
        for dom in DOMAINS:
            for pid in paths[dom]:
                route=route_ids[pid]
                if not set(item['statutory_role_operator_ids'])<=set(route.get('statutory_duty_operator_ids',[])):
                    raise AssertionError('legal duty not fed back into actual liability provider route: '+aid)
                if not set(item['sanction_review_ids'])<=set(route.get('sanction_review_candidate_ids',[])):
                    raise AssertionError('sanction endpoint not fed back into exact liability route: '+aid)
                for stage in ('liability','strategy','final_output'):
                    t=route.get('trace',{}).get(stage,{})
                    if not set(item['statutory_role_operator_ids'])<=set(t.get('statutory_duty_operator_ids',[])):
                        raise AssertionError('role duties dropped at responsibility pipeline stage '+stage)
                    if not set(item['sanction_review_ids'])<=set(t.get('sanction_review_candidate_ids',[])):
                        raise AssertionError('legal sanction review dropped at responsibility pipeline stage '+stage)
        for p in item['person_duty_and_sanction_checks']:
            if p['actor_id'] not in ref['actor_ids'] or not p['duty_operator_ids']:
                raise AssertionError('statutory role duties were silently detached: '+aid)
            for s in p['statutory_candidate_links']:
                if not s['legal_source'] or not s['original_proof_requests'] or s['status']!='REVIEW_CANDIDATE_NOT_ESTABLISHED':
                    raise AssertionError('a purported penalty is unsupported by original legal element proof')
                opposites[s['candidate_id']].append((p['actor_id'],aid))
    for kind,links in opposites.items():
        got={(r['actor_id'],r['action_id']) for r in data['sanction_to_person_action_reverse_index'].get(kind,[])}
        if got!=set(links):raise AssertionError('penalty→person reverse evidence link lost: '+kind)
