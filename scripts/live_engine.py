"""Unified public entry: one original actor graph; no second case compiler.


The responsibility-contract helpers validate the *existing* event-specific routes.
They do not run procedure_rules or mint a second liability ledger.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
from copy import deepcopy
import importlib.util
import json
import re
import hashlib
import os
import tempfile
import sys
from datetime import date,timedelta
from calendar import monthrange
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOMAINS = ('PERSONAL_CRIMINAL', 'UNIT_CIVIL', 'ORGANIZATIONAL')
STAGES = ('intake', 'fact_network', 'liability', 'strategy', 'final_output')




def _load(name: str):
    path = ROOT / 'scripts' / (name + '.py')
    if not path.is_file():
        raise FileNotFoundError('required released module absent: ' + str(path))
    import sys
    key = 'jwz_released_' + name
    spec = importlib.util.spec_from_file_location(key, path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    spec.loader.exec_module(module)
    return module




def _priority(goal: str, action: dict, route: dict, explicit: list) -> dict:
    """Traceable investigation ordering, NOT a finding or claim substitution."""
    domain = route['domain']
    name = str(route.get('route') or '')
    preferred = {str(x).lower() for x in explicit if isinstance(x, (str, int))}
    preference = str(domain).lower() in preferred or name.lower() in preferred
    cues = {
        'UNIT_CIVIL': ('单位', '合同', '代理', '侵权', '财产', '医院', '被代理'),
        'PERSONAL_CRIMINAL': ('刑事', '犯罪', '主观', '追责', '虚假诉讼'),
        'ORGANIZATIONAL': ('组织', '监察', '纪委', '监督', '履职', '职权'),
    }
    matched = [q for q in cues[domain] if q in goal]
    refs = list(action.get('evidence_refs') or [])
    score = (10 if preference else 0) + 2 * min(len(matched), 3) + (1 if refs else 0)
    return {'path_id': route['path_id'], 'event_id': route['event_id'], 'domain': domain,
            'candidate_score': score, 'matched_goal_terms': matched,
            'explicit_preference_matched': preference, 'original_evidence_refs': refs,
            'source_root': action.get('source_root'), 'priority_is_provisional': True,
            'no_liability_or_legal_validity_found': True}




def bind_shared_responsibility(case: dict, result: dict, responsibility_module=None) -> dict:
    """Reverse-conduct decision contract against the SAME master, never re-extract.


    Refuse ambiguous event identity, lost paths, false closures, and detached rights.
    """
    responsibility = responsibility_module or _load('responsibility_contract')
    protected_goal = responsibility._goal(case)
    rules = json.loads(responsibility.RULE_PATH.read_text(encoding='utf-8'))
    domain_inventory = responsibility._routes(case, rules)
    master = result['origin_master_action_ledger']
    actions = {str(a['action_id']): a for a in master['actions']}
    if len(actions) != len(master['actions']):
        raise AssertionError('duplicate canonical actions')
    ledger = result['responsibility_ledger']
    routes = {str(r['path_id']): r for r in ledger}
    if len(routes) != len(ledger):
        raise AssertionError('duplicate canonical route')
    stages = result.get('responsibility_pipeline') or {}
    if any(set(stages.get(stage, {})) != set(routes) for stage in STAGES):
        raise AssertionError('a canonical route was lost before public delivery')
    index = defaultdict(lambda: {d: [] for d in DOMAINS})
    for pid, route in routes.items():
        event = str(route.get('event_id') or '')
        domain = route.get('domain')
        if event not in actions or domain not in DOMAINS:
            raise AssertionError('orphan/incorrect canonical responsibility route: ' + pid)
        index[event][domain].append(pid)
    for aid, action in actions.items():
        actual = {d: sorted(index[aid][d]) for d in DOMAINS}
        if any(not actual[d] for d in DOMAINS):
            raise AssertionError('missing original act liability domain: ' + aid)
        expected = {d: sorted((action.get('responsibility_exact_path_ids_by_domain') or {}).get(d) or [])
                    for d in DOMAINS}
        if actual != expected:
            raise AssertionError('actor action and independent liability projection disagree: ' + aid)
    refs = {str(ref) for a in actions.values() for ref in a.get('evidence_refs') or []}
    refs |= {str(row.get('doc_id')) for row in case.get('documents') or []
             if isinstance(row, dict) and row.get('doc_id')}
    terminal_states = set((rules.get('states') or {}).get('terminal') or [])
    for route in ledger:
        state = route.get('state')
        if state in terminal_states:
            # Standalone module's source, legal-basis and result-closure gate;
            # no guess about adjudication made from the word "closed".
            basis = route.get('terminal_basis')
            if not isinstance(basis, dict):
                raise AssertionError('terminal route has no original verified terminal basis')
            responsibility._terminal(basis, route, rules, refs)
    rights = result.get('rights_origin_first') or {}
    right_ids = {str(r['right_id']) for r in rights.get('rights') or []}
    strategy = result.get('strategy_six_questions') or {}
    final_origin = {str(x['right_id']) for x in rights.get('right_to_strategy_actions') or []}
    if not final_origin <= right_ids:
        raise AssertionError('invented claimant right id')
    if not final_origin <= set(master.get('unexercised_rights_preserved_in_strategy') or []):
        raise AssertionError('original unexercised right did not survive strategy')
    requested = case.get('preferred_routes') or []
    if not isinstance(requested, list):
        requested = [requested]
    preferred = [_priority(protected_goal, actions[str(r['event_id'])], r, requested) for r in ledger]
    domain_order = {d: i for i, d in enumerate(DOMAINS)}
    preferred.sort(key=lambda r: (-r['candidate_score'], domain_order[r['domain']],
                                  r['event_id'], r['path_id']))
    response = {
        'source_engine': 'scripts/continuity_conductor.py',
        'source_actions': list(actions), 'canonical_route_ids': sorted(routes),
        'responsibility_contract_module_used': 'scripts/responsibility_contract.py',
        'legacy_procedure_rules_controller_not_invoked': True,
        'five_stage_route_conservation': True,
        'event_domain_paths': dict(index),
        'claimant_right_ids': sorted(right_ids),
        'claimant_rights_in_final': sorted(final_origin),
        'candidate_route_order': preferred,
        'candidate_selection_not_court_finding': True,
        'source_independence_note': 'Repeated records from one original root are not independent corroboration',
        'cross_liability_note': 'Personal criminal, unit civil and organizational routes remain independent on same event facts',
    }
    if set(response['canonical_route_ids']) != set(master['shared_liability_path_ids']):
        raise AssertionError('master liability inventory diverged')
    if len(preferred) != len(routes):
        raise AssertionError('candidate strategy omitted original liability route')
    return response






def verify_core_zero(result: dict) -> dict:
    """Fail-closed audit of the original rights/actor/choice/procedure chain.


    This function ONLY verifies the incumbent choice_chain_core output.  It
    never compiles facts, issues, legal rules or liability paths anew.
    """
    master = result.get('origin_master_action_ledger') or {}
    actors = result.get('all_participant_actor_root') or {}
    rights = result.get('rights_origin_first') or {}
    acts = master.get('actions') or []
    originals = actors.get('actions') or []
    original_ids = {str(a['action_id']) for a in originals}
    master_ids = {str(a['action_id']) for a in acts}
    if len(original_ids) != len(originals) or len(master_ids) != len(acts) or original_ids != master_ids:
        raise AssertionError('CORE0 actor/right action ledger diverged from original acts')
    # Identity alone is insufficient: a silent content rewrite can preserve every
    # action ID while changing the legally decisive actor, date or evidence.
    originals_by_id = {str(a['action_id']): a for a in originals}
    invariant_fields = ('case_id', 'record_id', 'source_field', 'occurred_at',
        'source_root', 'source_record_digest', 'evidence_refs',
        'original_human_context', 'investigation_seed')
    for action in acts:
        aid = str(action['action_id'])
        source = originals_by_id[aid]
        for field in invariant_fields:
            if field in source and action.get(field) != source[field]:
                raise AssertionError('CORE0 original fact/provenance altered: ' + aid + '/' + field)
        primary = source.get('primary_actor_id')
        if 'primary_actor_id' in source and primary and not str(primary).startswith('ACTOR_NOT_IDENTIFIED:') and primary not in (action.get('actor_ids') or []):
            raise AssertionError('CORE0 original actor detached: ' + aid)
        # Documentary-only carriers are deliberately not assigned to a person.
        # Their unresolved actor candidate must remain at the original root.
        unresolved = bool(primary and str(primary).startswith('ACTOR_NOT_IDENTIFIED:'))
        if unresolved:
            if action.get('actor_ids') or action.get('capacity_relations'):
                raise AssertionError('CORE0 documentary carrier assigned to an unproved actor: ' + aid)
        elif 'capacities' in source and action.get('capacity_relations') != source['capacities']:
            raise AssertionError('CORE0 actor capacity altered: ' + aid)
        if 'selected_option' in source and action.get('choice_made') != source['selected_option']:
            raise AssertionError('CORE0 original human choice altered: ' + aid)
    if not rights.get('rights') or not master.get('connected_human_choice_network'):
        raise AssertionError('CORE0 original rights or single action graph missing')
    right_ids = {str(r['right_id']) for r in rights['rights']}
    network = master['connected_human_choice_network']
    edges = network.get('edges') or []
    edge_ids = {str(e['edge_id']) for e in edges}
    if len(edge_ids) != len(edges):
        raise AssertionError('CORE0 duplicate behavior relationship')
    active = set(master_ids)
    for edge in edges:
        if {str(edge.get('from_action_id')), str(edge.get('to_action_id'))} - active:
            raise AssertionError('CORE0 behavior edge detached from source action')
        action_lookup = {str(a['action_id']): a for a in acts}
        if isinstance(edge.get('source_evidence_refs'), dict):
            for linked_id in (str(edge['from_action_id']), str(edge['to_action_id'])):
                if (edge['source_evidence_refs'].get(linked_id) !=
                        list(action_lookup[linked_id].get('evidence_refs') or [])):
                    raise AssertionError('CORE0 evidence edge detached from original action')
        if isinstance(edge.get('human_choices'), dict):
            for linked_id in (str(edge['from_action_id']), str(edge['to_action_id'])):
                if edge['human_choices'].get(linked_id) != action_lookup[linked_id].get('choice_made'):
                    raise AssertionError('CORE0 choice edge detached from original action')
    for row in acts:
        aid = str(row['action_id'])
        for field in ('source_root', 'actor_ids', 'knowledge_or_instruction_links',
                      'choice_made', 'connected_human_choice_edge_ids',
                      'derived_procedure_node_id', 'evidence_proof_route_ids',
                      'duty_legal_norm_binding_ids', 'source_right_or_power_ids',
                      'final_claimant_action', 'responsibility_exact_path_ids_by_domain'):
            if field not in row:
                raise AssertionError('CORE0 source action missing ' + field + ': ' + aid)
        if str(row['derived_procedure_node_id']) != aid:
            raise AssertionError('CORE0 procedure was not derived from the same human act')
        if set(row['connected_human_choice_edge_ids']) - edge_ids:
            raise AssertionError('CORE0 a linked behavior was lost')
        if set(row['source_right_or_power_ids']) - right_ids:
            raise AssertionError('CORE0 source right not in original rights ledger')
        if not row['final_claimant_action']:
            raise AssertionError('CORE0 original act has no terminal offensive/defensive request')
        if set(row['responsibility_exact_path_ids_by_domain']) != set(DOMAINS):
            raise AssertionError('CORE0 an action lost a parallel responsibility domain')
    continuity = result.get('case_continuity_conduction') or {}
    continuity_ids = [str(x['action_id']) for x in continuity.get('events') or []]
    if len(continuity_ids) != len(master_ids) or set(continuity_ids) != master_ids:
        raise AssertionError('CORE0 continuity lost original human act')
    if not result.get('preissue_choice_conduction') or not result.get('procedure_evidence_conduction'):
        raise AssertionError('CORE0 procedural choice or evidence evaluation missing')
    if not result.get('automatic_norm_chains'):
        raise AssertionError('CORE0 original statutory norm candidate chain missing')
    strategies = result.get('strategy_six_questions') or {}
    if not isinstance(strategies.get('origin_master_action_ledger'), dict):
        raise AssertionError('CORE0 original rights/actions missing from litigation strategy')
    if set(str(a['action_id']) for a in strategies['origin_master_action_ledger'].get('actions') or []) != master_ids:
        raise AssertionError('CORE0 strategy has detached or dropped original actions')
    preflight = result.get('preissue_choice_conduction') or {}
    multinational = preflight.get('multinational_fact_gate') or {}
    if multinational.get('multinational_fact_trigger'):
        foreign = result.get('foreign_litigation') or {}
        if not foreign.get('activated'):
            raise AssertionError('CORE0 multinational facts did not trigger foreign review')
    if multinational.get('interregional_procedure_is_separate_from_multinational_citizenship') is not True:
        raise AssertionError('CORE0 cross-border and HK/MO/TW procedure review conflated')
    return {
        'verified': True, 'governing_ledger': 'origin_master_action_ledger',
        'original_actions': len(master_ids), 'behavior_connections': len(edge_ids),
        'procedure_from_human_action': True, 'source_rights_preserved': True,
        'procedural_evidence_norm_and_strategy_handoffs_checked': True,
        'multinational_trigger_audited': bool(multinational.get('multinational_fact_trigger')),
        'interregional_independence_audited': True,
        'independent_controller_created': False,
        'merits_and_actual_statutory_violation_not_inferred': True,
    }


# Six independent review programs are legal/procedural *candidates*, not six new
# liability domains.  No new actor, factual event, evidence root or case controller.
SIX_REVIEW_PROGRAMS = (
    ('MILITARY_DISCIPLINE', '军队纪律', 'ORGANIZATIONAL',
     '核定涉事人员军籍、任职期间、军队纪律规范及主管机关处分权限',
     '经核定有权的军队纪检部门', '军队纪律问题线索反映及原始军籍、纪律规范调取申请',
     'MILITARY_STATUS_AND_TENURE_PENDING'),
    ('UNIT_AND_LEADERSHIP', '单位及领导责任', 'ORGANIZATIONAL',
     '核定单位管理职责、领导知悉及指令、失察和监督义务；单位民责另行保持',
     '单位主管部门、监察或有权监督机关', '单位管理、主管领导履职及具体指令调查申请',
     'UNIT_DUTY_AND_LEADERSHIP_IDENTITY_PENDING'),
    ('CIVIL_RETURN_AND_DAMAGES', '民事返还赔偿', 'UNIT_CIVIL',
     '核定权利归属、实际占有及损失、单位名义、职务代理、表见代理、追认和侵权构成',
     '有管辖权的民事法院或适格义务主体', '返还原物、赔偿损失及单位责任的诉讼请求或备位请求',
     'CIVIL_ENTITLEMENT_AND_RELIEF_ELEMENTS_PENDING'),
    ('PUBLIC_SECURITY_PENALTY', '治安责任', 'ORGANIZATIONAL',
     '核定行为时有效治安管理处罚规范及处罚构成、时效、有权机关；不得混同刑事犯罪',
     '具有法定权限的公安机关', '治安违法线索及依法调查处理申请',
     'ADMINISTRATIVE_OFFENSE_ELEMENTS_AND_FORUM_PENDING'),
    ('PERSONAL_CRIMINAL', '个人刑事责任', 'PERSONAL_CRIMINAL',
     '核定个人具体行为、主观要件、犯罪构成、证据标准及侦查管辖',
     '有管辖权的公安、检察或其他法定侦查机关', '刑事控告及按具体罪名申请依法受理审查',
     'OFFENSE_ELEMENTS_AND_JURISDICTION_PENDING'),
    ('MILITARY_SECURITY_INVESTIGATION', '军队保卫部门侦查', 'PERSONAL_CRIMINAL',
     '核定军人身份、涉军犯罪事项及军队保卫机关实际法定侦查权限',
     '依法有该案侦查权的军队保卫部门', '涉军事项侦查管辖核验及相应犯罪线索移送申请',
     'MILITARY_CRIMINAL_JURISDICTION_PENDING'),
)




def conduct_zero_origin_and_new_claims(case: dict, result: dict) -> dict:
    """Evaluate, never regenerate, one existing real-human-action ledger.


    Negative grades require a documented *verified* legal finding. Restitution,
    remedy and characterization changes remain separate acts, not acquittals or
    extinguishment of an older root. The six review programs remain candidates.
    """
    master = result['origin_master_action_ledger']
    actions = {str(a['action_id']): a for a in master['actions']}
    if len(actions) != len(master['actions']):
        raise AssertionError('CORE0 duplicate actual human action')
    ledger = result['responsibility_ledger']
    route_by_id = {str(r['path_id']): r for r in ledger}
    pipeline = result['responsibility_pipeline']
    if len(route_by_id) != len(ledger):
        raise AssertionError('CORE0 duplicated three-domain responsibility path')
    norm_evaluations = case.get('verified_action_norm_evaluations') or []
    if not isinstance(norm_evaluations, list):
        raise TypeError('verified_action_norm_evaluations must be a list')
    evaluated = {}
    for item in norm_evaluations:
        if not isinstance(item, dict):
            raise TypeError('norm evaluation must be a record')
        aid = str(item.get('action_id') or '')
        if aid not in actions or aid in evaluated:
            raise AssertionError('unlinked or duplicate original act norm evaluation')
        grade = item.get('legal_grade')
        if grade not in (-1, 0, 1):
            raise ValueError('legal_grade must be -1, 0 or 1')
        # A quoted fragment, guessed article or later paper cannot establish illegality.
        proof = all(item.get(k) for k in ('official_norm_source', 'norm_article',
                'effective_version', 'verified_elements', 'original_evidence_refs'))
        if item.get('official_source_verified') is not True or not proof:
            raise AssertionError('legal grade promoted without verified original norm, elements, date and proof')
        supplied = item['original_evidence_refs']
        if isinstance(supplied, str):
            supplied = [supplied]
        if not set(map(str, supplied)) <= set(map(str, actions[aid].get('evidence_refs') or [])):
            raise AssertionError('verified legal grade detached from event original evidence')
        evaluated[aid] = dict(item)
    input_links = case.get('human_action_legal_successions') or []
    if not isinstance(input_links, list):
        raise TypeError('human_action_legal_successions must be a list')
    links = {}
    for item in input_links:
        if not isinstance(item, dict):
            raise TypeError('human legal succession must be a record')
        later, earlier = str(item.get('later_action_id') or ''), str(item.get('earlier_action_id') or '')
        kind = item.get('relation')
        if later not in actions or earlier not in actions or later == earlier or later in links:
            raise AssertionError('invalid, duplicate or self-linked succession')
        if kind not in ('RETURN_OR_RESTITUTION', 'REMEDY', 'PROCEDURAL_RECHARACTERIZATION',
                        'SAME_WRONG_CONTINUATION', 'INDEPENDENT'):
            raise ValueError('unknown legal succession type')
        if kind != 'INDEPENDENT' and not item.get('original_link_evidence_refs'):
            raise AssertionError('unproved legal succession cannot inherit original responsibility')
        ts0, ts1 = actions[earlier].get('occurred_at'), actions[later].get('occurred_at')
        if ts0 and ts1 and str(ts1) < str(ts0):
            raise AssertionError('later restitution/act predates alleged source act')
        links[later] = {'prior': earlier, 'relation': kind,
                        'source_refs': list(item.get('original_link_evidence_refs') or []),
                        'chronology_verified': bool(ts0 and ts1)}
    grouped = {}
    visiting = set()
    def original_root(aid):
        if aid in grouped:
            return grouped[aid]
        if aid in visiting:
            raise AssertionError('cyclical asserted behavior succession')
        visiting.add(aid)
        link = links.get(aid)
        root = aid if not link or link['relation'] == 'INDEPENDENT' else original_root(link['prior'])
        visiting.remove(aid)
        grouped[aid] = root
        return root
    rows = []
    for aid, act in actions.items():
        link = links.get(aid)
        grade = evaluated[aid]['legal_grade'] if aid in evaluated else None
        root = original_root(aid)
        if link and link['relation'] in ('RETURN_OR_RESTITUTION', 'REMEDY') and grade not in (0, None):
            raise AssertionError('subsequent remedy may not regrade prior violation or pose as same violation')
        row = {'action_id': aid, 'zero_origin': aid,
               'original_responsibility_root': root,
               'legal_grade': grade if grade is not None else 'PENDING_OFFICIAL_NORM_REVIEW',
               'grade_is_norm_driven': True,
               'legal_basis': evaluated.get(aid),
               'follow_up_type': (link or {}).get('relation', 'INDEPENDENT_ROOT'),
               'follow_up_original_refs': (link or {}).get('source_refs', []),
               'chronology_verified': (link or {}).get('chronology_verified'),
               'no_restitution_or_relabeling_can_erase_original_violation': True,
               'original_human_actor_ids': list(act.get('actor_ids') or []),
               'source_root': act.get('source_root'),
               'source_right_ids': list(act.get('source_right_or_power_ids') or []),
               'original_evidence_refs': list(act.get('evidence_refs') or []),
               'event_exact_domain_routes': deepcopy(act['responsibility_exact_path_ids_by_domain']),
               'original_root_open_routes_only_as_context': [],
               'own_event_responsibility_independently_preserved': True}
        if root != aid:
            parent = actions[root]
            row['original_root_open_routes_only_as_context'] = sorted(
                pid for vals in parent['responsibility_exact_path_ids_by_domain'].values() for pid in vals)
        rows.append(row)
    roots = {x['action_id']: x for x in rows}
    for row in rows:
        root = roots[row['original_responsibility_root']]
        if row['action_id'] != root['action_id'] and root['legal_grade'] == -1:
            if not all(route_by_id[pid].get('state') not in ('CLOSED_LEGAL', 'RESOLVED')
                       or route_by_id[pid].get('terminal_basis') for d in DOMAINS
                       for pid in root['event_exact_domain_routes'][d]):
                raise AssertionError('a subsequent remedial act erased original legal responsibility')
        for domain in DOMAINS:
            own = row['event_exact_domain_routes'].get(domain) or []
            if not own or not set(own) <= set(route_by_id):
                raise AssertionError('original zero-root event lost one of three responsibility domains')
            for pid in own:
                if route_by_id[pid].get('event_id') != row['action_id']:
                    raise AssertionError('same root liability illegally transferred to a second actor')
                if any(pid not in pipeline.get(stage, {}) for stage in STAGES):
                    raise AssertionError('zero-root path lost from five-stage transmission')
    already = case.get('formally_raised_claim_ids') or []
    if not isinstance(already, list):
        raise TypeError('formally_raised_claim_ids must be a list')
    prior_claims = set(map(str, already))
    programs = []
    for aid in actions:
        for code, label, parent_domain, basis_question, recipient, document, condition in SIX_REVIEW_PROGRAMS:
            parents = roots[aid]['event_exact_domain_routes'][parent_domain]
            # This is a review branch, never an invented statutory route or verdict.
            stage_links = {stage: {pid: pipeline[stage][pid] for pid in parents} for stage in STAGES}
            reqid = json.dumps(['REVIEW_PROGRAM', aid, code], ensure_ascii=False, separators=(',', ':'))
            programs.append({'request_id': reqid, 'program_code': code, 'name': label,
                'action_id': aid, 'original_responsibility_root': roots[aid]['original_responsibility_root'],
                'program_is_candidate_not_adjudication': True, 'role': 'LEGAL_OR_PROCEDURAL_REVIEW',
                'not_an_additional_liability_domain': True,
                'source_root': actions[aid].get('source_root'),
                'parent_liability_domain': parent_domain, 'own_event_parent_route_ids': list(parents),
                'five_stage_existing_path_trace': stage_links,
                'legal_basis_to_verify': basis_question,
                'legal_basis_state': condition,
                'necessary_original_evidence': list(actions[aid].get('evidence_refs') or []),
                'evidence_advantage': '从原始行为、原始证据及主体身份建立责任基础，避免用后续补救替代违法判断',
                'opponent_argument_and_rebuttal': '对方或称已返还、已补正、属他方行为；逐行为核验原始规范、时点、权限与责任终结依据',
                'legal_effect_to_seek': label + '项下依法成立的责任或程序效果',
                'competent_recipient_candidate': recipient, 'document_to_prepare': document,
                'deadline': '按行为时法律及具体程序核查', 'actual_execution': 'NOT_FILED',
                'claim_status': ('ALREADY_EXPRESSLY_IDENTIFIED' if code in prior_claims
                                 else 'DISCOVERED_NOT_LISTED_AS_FORMAL_CLAIM'),
                'independent_program_and_full_three_domain_network_preserved': True})
    # Preserve every original review path, but evaluate military competence PER
    # ACTOR AND PER ACT. Other persons, procedural protectors, victims, and
    # military impersonators cannot borrow a military officer's status.
    # An original publication is not proof of military status or an offense.
    def _military_actor_predicate(action):
        raw_roles = action.get('actor_roles_at_action') or []
        role_names = [str(item.get('role') or '') for group in raw_roles
                      for item in (group if isinstance(group, list) else [group])
                      if isinstance(item, dict)]
        positive = ('现役军人', '现役军官', '军官', '军士', '现役士兵',
                    '军事检察官', '军事检察院检察官', '武警官兵', '解放军军人')
        negative = ('冒充军人', '伪造军官', '假军人', '非现役军人', '退役军人')
        status = any(x in title for title in role_names for x in positive)
        status = status and not any(x in title for title in role_names for x in negative)
        context = str(action.get('original_human_context') or '')
        # Need concrete misconduct of the SAME actor, not a nearby lawsuit,
        # judicial inquiry, military airport, or somebody else's alleged wrong.
        military_duty = ('违规私分军队财产', '侵占军队财产', '军人违纪',
                         '擅自出售军用物资', '军人滥用职权', '徇私枉法',
                         '军队人员受贿', '军人受贿')
        military_crime = ('涉嫌军人犯罪', '军人违反职责罪',
                          '军事职务犯罪', '军队保卫部门立案侦查')
        direct_wrong = status and any(term in context for term in military_duty)
        direct_crime = status and any(term in context for term in military_crime)
        return status, direct_wrong, direct_crime, role_names


    for program in programs:
        if program['program_code'] not in ('MILITARY_DISCIPLINE',
                                          'MILITARY_SECURITY_INVESTIGATION'):
            program['trigger_status']='REVIEW_CANDIDATE_NEEDS_MERITS_AND_AUTHORITY_PROOF'
            continue
        action = actions[program['action_id']]
        status, misconduct, criminal, roles = _military_actor_predicate(action)
        qualifies = misconduct if program['program_code']=='MILITARY_DISCIPLINE' else criminal
        program['source_actor_roles_for_military_gate']=roles
        program['military_actor_role_asserted_not_verified']=status
        program['action_specific_military_wrongdoing_signal']=bool(qualifies)
        program['status_and_offense_elements_remain_unverified']=True
        if qualifies:
            program['trigger_status']='EXACT_MILITARY_ACTOR_AND_CONDUCT_CANDIDATE_PENDING_VERIFICATION'
        else:
            program['trigger_status']='NO_EXACT_MILITARY_ACTOR_WRONGDOING_OR_JURISDICTION_REVIEW_RETAINED'
            program['cannot_initiate_without_identity_and_competence']=True
            if program['claim_status']=='DISCOVERED_NOT_LISTED_AS_FORMAL_CLAIM':
                program['claim_status']='REVIEW_PRESERVED_NOT_ACTIONABLE_WITHOUT_MILITARY_FACT'
    if len(programs) != len(actions) * 6:
        raise AssertionError('one of six claimant review options vanished')
    if {x['action_id'] for x in rows} != set(actions):
        raise AssertionError('human zero-root ledger missing original action')
    if any(set(p['five_stage_existing_path_trace']) != set(STAGES) or
           any(set(p['five_stage_existing_path_trace'][stage]) !=
               set(p['own_event_parent_route_ids']) for stage in STAGES) for p in programs):
        raise AssertionError('six-way review program lost five-stage path conservation')
    return {'single_origin_master': 'origin_master_action_ledger',
            'human_action_baseline': 0, 'legal_grade_rule': 'ONLY_VERIFIED_TIME_VALID_NORM_CAN_SET_NEGATIVE_OR_POSITIVE',
            'norm_evaluations_applied': len(evaluated),
            'unverified_norms_do_not_establish_illegality': True,
            'separate_unrelated_behavior_root': True,
            'successor_cannot_cancel_original_legal_responsibility': True,
            'same_source_evidence_not_independently_multiplied': True,
            'actions': rows, 'six_route_programs': programs,
            'six_route_review_programs_per_actual_action': 6,
            'new_claims_for_claimant': [p for p in programs if p['claim_status'] == 'DISCOVERED_NOT_LISTED_AS_FORMAL_CLAIM'],
            'three_domain_same_action_conserved': True,
            'five_stage_existing_paths_conserved': True,
            'norm_application_or_merits_pending_if_unverified': True}








def derive_source_right_and_norm_claims(case: dict, result: dict) -> dict:
    """Discover fact-supported *candidate* relief from the incumbent core law/rights graph.


    Unlike the six named review channels, routes here are not a fixed catalog.
    Each output originates in an existing actor-specific law binding or an
    unexercised right. A candidate is never evidence that its elements are met.
    Do not re-extract facts, create new responsibility paths, or issue findings.
    """
    master = result['origin_master_action_ledger']
    actions = {str(x['action_id']): x for x in master['actions']}
    routes = {str(x['path_id']): x for x in result['responsibility_ledger']}
    pipeline = result['responsibility_pipeline']
    norm_bindings = (result.get('automatic_norm_chains') or {}).get('bindings') or []
    outlets = (result.get('responsibility_neural_traction') or {}).get('norm_to_specific_liability_outlets') or []
    if norm_bindings and not outlets and any(row.get('law_routes') for row in norm_bindings):
        raise AssertionError('dynamic discovery lost original normative outlets')
    original_keys = set()
    binding_by_id = {}
    for binding in norm_bindings:
        bid = str(binding['binding_id'])
        if bid in binding_by_id:
            raise AssertionError('duplicate original legal norm binding')
        binding_by_id[bid] = binding
        aid = str(binding['event_id'])
        if aid not in actions:
            raise AssertionError('original legal norm detached from human action')
        for legal in binding.get('law_routes') or []:
            original_keys.add((bid, str(binding['actor_id']), aid, str(legal['route'])))


    raised = {str(x) for x in (case.get('formally_raised_claim_ids') or [])}
    if not isinstance(case.get('formally_raised_claim_ids', []), list):
        raise TypeError('formally_raised_claim_ids must be a list')
    seen = set()
    discovered = []
    for outlet in outlets:
        bid, aid, actor, law_route = (str(outlet[k]) for k in
                                      ('norm_binding_id', 'action_id', 'actor_id', 'candidate_legal_route'))
        orig = (bid, actor, aid, law_route)
        if orig not in original_keys:
            raise AssertionError('norm outlet has no source original law binding')
        if orig in seen:
            raise AssertionError('duplicate same person/action/law route')
        seen.add(orig)
        action = actions[aid]
        parent = binding_by_id[bid]
        exact = action['responsibility_exact_path_ids_by_domain']
        targeted = outlet.get('specific_potential_liability_outlets_by_domain') or {}
        applicable = {d: sorted(set(targeted.get(d) or [])) for d in DOMAINS}
        for d, pids in applicable.items():
            if not set(pids) <= set(exact.get(d) or []):
                raise AssertionError('dynamic law candidate borrowed another act liability')
            for pid in pids:
                if pid not in routes or routes[pid]['event_id'] != aid or routes[pid]['domain'] != d:
                    raise AssertionError('dynamic law candidate assigned wrong event or domain')
        pids = sorted({pid for vals in applicable.values() for pid in vals})
        if any(pid not in pipeline.get(stage, {}) for pid in pids for stage in STAGES):
            raise AssertionError('dynamic law request absent from full five stage chain')
        five = {stage: {pid: pipeline[stage][pid] for pid in pids}
                for stage in STAGES}
        request_id = json.dumps(['DYNAMIC_NORM', actor, aid, law_route],
                                ensure_ascii=False, separators=(',', ':'))
        legal = next((item for item in parent.get('law_routes') or []
                      if str(item['route']) == law_route), None)
        if legal is None:
            raise AssertionError('norm outlet cannot retrieve original article candidates')
        domain_rebuttal = {
            'UNIT_CIVIL': '单位或称无权代理、未履行、犯罪与单位无关；审查真实职务、单位名义、合理信赖、履行/追认与法定归责。',
            'PERSONAL_CRIMINAL': '对方或称普通纠纷、无主观明知；审查原始指令、事前知悉、行为选择与犯罪构成，不能凭异常直接定罪。',
            'ORGANIZATIONAL': '主管单位或称人员越权、已补救或监督职责不存在；逐项核对任期、法定权限、主动义务、上下级指令及行为时规范。'
        }
        rebuttals = [domain_rebuttal[d] for d in DOMAINS if applicable[d]]
        if not rebuttals:
            rebuttals = ['法律构成和责任归属尚待核实，不得因暂无匹配下游分支而销毁该法源调查线索。']
        discovered.append({
            'request_id': request_id, 'origin': 'EXISTING_PERSON_ACTION_NORM_BINDING',
            'action_id': aid, 'actor_id': actor,
            'actor_capacity_relation_ids': list(outlet.get('actor_capacity_relation_ids') or []),
            'source_root': action.get('source_root'),
            'rights_or_power_ids': list(action.get('source_right_or_power_ids') or []),
            'prior_notice_links': list(parent.get('prior_notice') or []),
            'norm_binding_id': bid, 'norm_outlet_id': outlet['outlet_id'],
            'legal_route': law_route, 'article_candidates': list(legal.get('articles') or []),
            'original_legal_source_candidate': legal.get('official_source'),
            'valid_version_requirement': legal.get('version_required'),
            'norm_proof_status': legal.get('proof_status'),
            'legal_elements_to_prove': legal.get('candidate_elements'),
            'source_independent_evidence_refs': list(action.get('evidence_refs') or []),
            'evidence_proof_route_ids': list(action.get('evidence_proof_route_ids') or []),
            'authority_and_legal_basis_verified': False,
            'candidate_liability_path_ids_by_domain': applicable,
            'undecided_exact_domain_inventory_for_context_only': {
                d: list(exact.get(d) or []) for d in DOMAINS},
            'five_stage_existing_path_trace': five,
            'route_attribution': 'EXACT_EVENT_STATUTORY_ELEMENTS_PENDING' if pids else 'LEGAL_NORM_REVIEW_WITHOUT_ATTRIBUTED_LIABILITY_PATH_PENDING',
            'claimant_goal_effect': outlet.get('claimant_request') or parent.get('claimant_positive_theory'),
            'legal_effect': '依核实法条及构成争取责任或程序救济，未核不得作为已确定请求',
            'claimant_action': parent.get('claimant_positive_theory') or outlet.get('claimant_request'),
            'competent_body_candidate': parent.get('target'),
            'instrument': parent.get('instrument'),
            'deadline_rule': '按行为时有效规范、程序类型及知悉日核验',
            'evidence_advantage': '独立原始材料、行为时点、单位名义及证明标准逐项审查；不将同源复述计为独立证据',
            'opponent_arguments_and_rebuttal': rebuttals,
            'actual_execution': 'NOT_FILED',
            'claim_status': ('ALREADY_EXPRESSLY_IDENTIFIED' if request_id in raised else
                             'NOT_LISTED_PENDING_EXISTING_PLEADING_REVIEW'),
            'candidate_only_not_a_legal_finding': True})
    if seen != original_keys:
        raise AssertionError('at least one original person/act/statutory path disappeared before claims')
    rights = result.get('rights_origin_first') or {}
    right_records = {str(x['right_id']): x for x in rights.get('rights') or []}
    right_programs = []
    for entry in rights.get('right_to_strategy_actions') or []:
        rid = str(entry['right_id'])
        if rid not in right_records:
            raise AssertionError('orphan originally identified legal right')
        request_id = json.dumps(['DYNAMIC_RIGHT', rid], ensure_ascii=False, separators=(',', ':'))
        right_programs.append({
            'request_id': request_id, 'origin': 'PRE_EXISTING_UNEXERCISED_RIGHT',
            'right_id': rid, 'right_holder_id': right_records[rid].get('actor_id'),
            'source_refs': list(right_records[rid].get('source_refs') or []),
            'legal_right_candidate': right_records[rid],
            'claimant_action': entry, 'authority_and_legal_basis_verified': False,
            'stage_status': 'RIGHT_IDENTIFIED_BEFORE_PROCEDURAL_ACT_NO_FABRICATED_LIABILITY_PATH',
            'claim_status': ('ALREADY_EXPRESSLY_IDENTIFIED' if request_id in raised else
                             'NOT_LISTED_PENDING_EXISTING_PLEADING_REVIEW'),
            'actual_execution': 'NOT_FILED', 'right_not_extinguished_by_existing_case_label': True})
    if len({x['request_id'] for x in discovered + right_programs}) != len(discovered) + len(right_programs):
        raise AssertionError('duplicate legal or rights-based request')
    return {'same_canonical_action_ledger': True,
            'law_routes_in_original_core': len(original_keys),
            'dynamic_norm_claims': discovered, 'preexisting_right_opportunities': right_programs,
            'new_candidates_not_listed_in_existing_ids': [p for p in discovered + right_programs
                 if p['claim_status'] != 'ALREADY_EXPRESSLY_IDENTIFIED'],
            'not_predefined_six_channel_templates': True,
            'not_a_complete_online_legal_corpus': True,
            'original_statute_and_full_case_evidence_must_be_reverified': True,
            'no_new_controller_or_fact_root_created': True}




# Full-source evidence bridge: preserve original documents BEFORE the existing
# original-person/act controller. A document is a carrier, not proof its claims
# are true, and does not automatically establish its purported author's conduct.
_DOCKET_INTAKE = _load('docket_intake')
_ARCHIVE_INTAKE = _load('dossier_archive_review')
_ARCHIVE_RESPONSIBILITY = _load('dossier_responsibility_review')
_USER_DECISION = _load('user_decision_delivery')
_MACHINE_CONTEXT = _load('machine_context_corpus')
_SOURCE_FORENSICS = _load('source_forensic_units')
_XIANTIAN = _load('xiantian_conductor')
_DOWNSTREAM_TRACE = _load('downstream_provider_trace')
_DOWNSTREAM_BASIS = _load('downstream_branch_basis')
_CONSTITUTIONAL = _load('constitutional_basis_graph')
_DOCKET = _DOCKET_INTAKE.DOCKET_RE
_DOC_KIND = (
    ('合并审理申请', 'FILE_CONSOLIDATION_REQUEST'),
    ('反诉状', 'FILE_COUNTERCLAIM'),
    ('变更诉讼请求', 'AMEND_CLAIM_REQUEST'),
    ('撤回起诉', 'WITHDRAW_CLAIM_REQUEST'),
    ('撤诉申请', 'WITHDRAW_CLAIM_REQUEST'),
    ('上诉状', 'FILE_APPEAL'),
    ('起诉状', 'FILE_CLAIM'),
    ('受理通知', 'COURT_ACCEPTANCE_NOTICE'),
    ('庭审笔录', 'HEARING_RECORD'),
    ('送达回证', 'PROCEDURAL_SERVICE'),
    ('快递面单退件', 'PROCEDURAL_MAIL_RETURN'),
    ('快递面单回执', 'PROCEDURAL_MAIL_DISPATCH'),
    ('快递面单', 'PROCEDURAL_MAIL_DISPATCH'),
    ('授权委托书', 'LAWYER_AUTHORIZATION_RECORD'),
    ('律师事务所函', 'LAW_FIRM_ENGAGEMENT_RECORD'),
    ('民事判决书', 'JUDGMENT'),
    ('民事裁定书', 'PROCEDURAL_DECISION'),
)
_LAWYER_HEADING = re.compile(r'委托诉讼代理人[：:]\s*([\u4e00-\u9fa5]{2,5})[，,\s]+([^\n\r]{0,75}?律师事务所)\s*律\s*师')


_GREGORIAN_DATE = re.compile(r'([12]\d{3})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日')
_CHINESE_DATE = re.compile(r'([二〇○零一三四五六七八九]{4})\s*年\s*([一二三四五六七八九十]{1,3})\s*月\s*([一二三四五六七八九十]{1,3})\s*日')
_CHINESE_DIGITS = {'零':0,'〇':0,'○':0,'一':1,'二':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9}

def _original_date(text: str) -> str | None:
    plain=_GREGORIAN_DATE.search(text)
    if plain:
        try:return date(*map(int,plain.groups())).isoformat()
        except ValueError:return None
    special=_CHINESE_DATE.search(text)
    if special:
        y,m,d=special.groups()
        year=int(''.join(str(_CHINESE_DIGITS[v]) for v in y))
        def number(v):
            if '十' not in v:return _CHINESE_DIGITS[v]
            l,r=v.split('十',1)
            return (10 if not l else _CHINESE_DIGITS[l]*10)+(0 if not r else _CHINESE_DIGITS[r])
        try:return date(year,number(m),number(d)).isoformat()
        except ValueError:return None
    return None


def _dates_reported_by_document(body: str, title: str) -> dict:
    # These are reported dates in a source, not independently certified platform acts.
    starts=[]
    for m in re.finditer(r'(?:本院|法院)[\s\S]{0,30}?(?:于|在)\s*([12]\d{3}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日)[\s\S]{0,10}?(?:立案受理|立案)',body):
        iso=_original_date(m.group(1))
        if iso:starts.append({'date':iso,'original_excerpt':m.group()[:180],
             'source_status':'COURT_NARRATIVE_REPORT_NEEDS_REGISTRY_ORIGINAL'})
    issued=None
    if '判决书' in title or '裁定书' in title:
        # Accept a date ONLY adjacent to the judicial signing block. Scanned
        # watermark/export timestamps, contract dates, payments and footnotes
        # are not disposition dates. The OCR alternate zero ○ is common.
        matches=list(re.finditer(r'审\s*判\s*(?:长|员)|法\s*官\s*助\s*理',body))
        for signature in reversed(matches):
            signing_block=body[signature.start():signature.start()+360]
            # Guard against a judge's name mentioned in a narrative instead of
            # the final signature: the final 3,000 characters must contain it.
            if signature.start() < len(body)-3200:continue
            candidates=[(m.start(),_original_date(m.group())) for pattern in
                (_CHINESE_DATE,_GREGORIAN_DATE) for m in pattern.finditer(signing_block)]
            candidates=[(n,d) for n,d in candidates if d]
            if candidates:
                issued=sorted(candidates,key=lambda x:x[0])[0][1]
                break
    return {'reported_acceptances':starts, 'disposition_signature_date':issued,
            'date_sources_not_equivalent_to_original_case_flow_registry':True}


# Intake scope describes the materials actually held, never the unknowable
# universe of all historical court records. An all-pages judgment can be the
# complete available input without being a complete court main volume.
_JUDGMENT_TYPES = ('判决书', '裁定书', '调解书', '决定书')
_SCOPE_ALIASES = {
    'JUDGMENT_ONLY': 'ADJUDICATION_DOCUMENTS',
    'ADJUDICATION_DOCUMENTS': 'ADJUDICATION_DOCUMENTS',
    '裁判文书': 'ADJUDICATION_DOCUMENTS',
    'COMPLETE_MAIN_VOLUME': 'COMPLETE_MAIN_VOLUME',
    '正卷全部': 'COMPLETE_MAIN_VOLUME',
    'COMPLETE_PROCEDURAL_MAIN_VOLUME': 'COMPLETE_MAIN_VOLUME',
    'RECEIVED_DOCUMENTS': 'RECEIVED_DOCUMENTS',
    'AVAILABLE_DOCUMENT_SET': 'RECEIVED_DOCUMENTS',
    'COMPLETE_TWO_INSTANCE_DOSSIER': 'COMPLETE_TWO_INSTANCE_DOSSIER',
    'TWO_INSTANCE_COMPLETE': 'COMPLETE_TWO_INSTANCE_DOSSIER',
    '两审全卷': 'COMPLETE_TWO_INSTANCE_DOSSIER',
    '一二审全卷': 'COMPLETE_TWO_INSTANCE_DOSSIER',
    'COMPLETE_STAGE_DOSSIER': 'COMPLETE_STAGE_DOSSIER',
    '一审全卷': 'COMPLETE_STAGE_DOSSIER',
    '二审全卷': 'COMPLETE_STAGE_DOSSIER',
    '一审正卷': 'COMPLETE_MAIN_VOLUME',
    '二审正卷': 'COMPLETE_MAIN_VOLUME',
    'RETRIAL_STAGE_DOSSIER': 'COMPLETE_STAGE_DOSSIER',
    '再审正卷': 'COMPLETE_MAIN_VOLUME',
    '再审卷': 'COMPLETE_STAGE_DOSSIER',
    'COMPLETE_SAME_PROCEEDING_RETRIAL_CHAIN': 'COMPLETE_SAME_PROCEEDING_RETRIAL_CHAIN',
    '同一诉讼一二审再审全卷': 'COMPLETE_SAME_PROCEEDING_RETRIAL_CHAIN',
    '一审二审再审': 'COMPLETE_SAME_PROCEEDING_RETRIAL_CHAIN',
    'COMPLETE_SAME_ORIGIN_CASE_FAMILY': 'COMPLETE_SAME_ORIGIN_CASE_FAMILY',
    '同源诉讼一二审再审卷': 'COMPLETE_SAME_ORIGIN_CASE_FAMILY',
    '同源一二审再审': 'COMPLETE_SAME_ORIGIN_CASE_FAMILY',
    'COMPLETE_RELATED_CASE_FAMILY': 'COMPLETE_RELATED_CASE_FAMILY',
    '关联诉讼一二审全卷': 'COMPLETE_RELATED_CASE_FAMILY',
    '关联诉讼一二审': 'COMPLETE_RELATED_CASE_FAMILY',
}




def _stage_from_original_docket(case_id: str) -> str:
    return _DOCKET_INTAKE.legacy_stage(case_id)


def _verified_appeal_link(source: dict, documents: list, first_id: str, second_id: str) -> dict | None:
    """Accept a documentary-origin stage edge, not a title or matching lawyer."""
    for d in documents:
        if not isinstance(d,dict) or str(d.get('case_id') or d.get('docket_number') or '')!=second_id:
            continue
        import documentary_source_conduction as docsource
        if docsource.appeal_parent(d,second_id)==first_id:
            return {'first_case_id':first_id,'second_case_id':second_id,
                    'origin_document_id':str(d.get('doc_id') or d.get('file_id') or ''),
                    'relation':'APPEAL_REPORTED_BY_SECOND_INSTANCE_ORIGINAL',
                    'not_inferred_from_case_number_similarity':True}
    return None



def _cross_docket_scope_network(source:dict, documents:list, inventory:dict,
                                 per_case:dict, verified_case:list,
                                 appeal_links:list)->dict:
    '''One source root, many independent proceedings: never collapse case identity.

    Relations are investigative candidates until a cited source contains an
    exact relevant text anchor. A complete indexed collection proves only the
    declared collection, not that every court record in the world was received.
    '''
    by_id={str(d.get('doc_id') or d.get('file_id') or ''):d for d in documents if isinstance(d,dict)}
    present=set(per_case)
    expected=list(dict.fromkeys(map(str,inventory.get('expected_case_ids') or inventory.get('case_ids') or [])))
    if expected and len(expected)!=len(set(expected)):
        raise ValueError('DUPLICATE_CASE_SCOPE_ID')
    declared_case_list=bool(inventory.get('case_listing_complete') and expected)
    missing=sorted(set(expected)-present)
    extra=sorted(present-set(expected)) if declared_case_list else []
    same_proceeding=[{'from_case_id':x['first_case_id'],'to_case_id':x['second_case_id'],
                      'relation_type':'SAME_PROCEEDING_APPEAL','evidence_document_id':x['origin_document_id'],
                      'source_status':'APPEAL_NARRATED_IN_SECOND_INSTANCE_ORIGINAL'} for x in appeal_links]
    retrial_links=[]
    for retrial in sorted(cid for cid,r in per_case.items() if r['instance_stage']=='RETRIAL'):
        for doc in documents:
            if str(doc.get('case_id') or doc.get('docket_number') or '')!=retrial:continue
            body=str(doc.get('body') or '')
            if '再审' not in body:continue
            for original in sorted(present-{retrial}):
                if per_case[original]['instance_stage'] not in ('FIRST_INSTANCE','SECOND_INSTANCE'):continue
                pos=body.find(original)
                if pos<0:continue
                near=body[max(0,pos-140):pos+180]
                if '再审' not in near and '原审' not in near:continue
                rec={'from_case_id':original,'to_case_id':retrial,
                     'relation_type':'SAME_PROCEEDING_RETRIAL',
                     'evidence_document_id':str(doc.get('doc_id') or doc.get('file_id') or ''),
                     'source_status':'RETRIAL_NARRATED_IN_ORIGINAL_PENDING_AUTHENTICITY'}
                if rec not in retrial_links:retrial_links.append(rec)
    supplied_relations=[]
    family=source.get('case_family') if isinstance(source.get('case_family'),dict) else {}
    for data in (inventory.get('case_relations') or [],family.get('relations') or []):
        if not isinstance(data,list):raise TypeError('case relation inventory must be list')
        supplied_relations.extend(data)
    relation_types={'SAME_ORIGIN_DISTINCT_PROCEEDING','RELATED_INDEPENDENT_PROCEEDING',
                    'SAME_PROCEEDING_APPEAL','SAME_PROCEEDING_RETRIAL'}
    relations=[]
    for raw in supplied_relations:
        if not isinstance(raw,dict):raise TypeError('case relationship must be object')
        kind=str(raw.get('relation_type') or '')
        if kind not in relation_types:raise ValueError('UNKNOWN_CASE_RELATION_TYPE:'+kind)
        origin=str(raw.get('from_case_id') or '')
        dest=str(raw.get('to_case_id') or '')
        if not origin or not dest or origin==dest:raise ValueError('INVALID_CROSS_CASE_RELATION_ENDPOINT')
        evidence=str(raw.get('origin_document_id') or '')
        quote=str(raw.get('original_quote') or '')
        src=by_id.get(evidence) or {}
        body=str(src.get('body') or '')
        words={'SAME_ORIGIN_DISTINCT_PROCEEDING':('同源','同一交易','同一事实','同一合同','共同交易'),
               'RELATED_INDEPENDENT_PROCEEDING':('关联','共同','交叉','同一主体','同一资金','相同证据'),
               'SAME_PROCEEDING_APPEAL':('不服','上诉'),
               'SAME_PROCEEDING_RETRIAL':('再审','原审')}
        anchored=bool(origin in present and dest in present and evidence in by_id
          and quote and quote in body and origin in quote and dest in quote
          and any(term in quote for term in words[kind]))
        relations.append({'from_case_id':origin,'to_case_id':dest,
                          'relation_type':kind,'evidence_document_id':evidence,
                          'original_quote':quote,'original_text_relation_anchored':anchored,
                          'source_status':('ORIGINAL_TEXT_ANCHORED_PENDING_AUTHENTICITY' if anchored
                                           else 'USER_ASSERTED_REQUIRES_ORIGINAL_VERIFICATION'),
                          'do_not_merge_actor_or_legal_effect':True})
    verified_set=set(verified_case)
    all_case_rolls=bool(present and verified_set==present)
    case_inventory_all=bool(declared_case_list and not missing and not extra and all_case_rolls)
    anchored_relations=[r for r in relations if r['original_text_relation_anchored']]
    # A case-family scope must be CONNECTED to its declared member cases, not
    # counted complete merely because each unrelated docket arrived.
    def connects(edges):
        if not present:return False
        reach={sorted(present)[0]}
        while True:
            nxt=reach|{x for a,b in edges for x in (a,b) if a in reach or b in reach}
            if nxt==reach:break
            reach=nxt
        return reach==present
    same_edges=[(r['from_case_id'],r['to_case_id']) for r in anchored_relations
                if r['relation_type']=='SAME_ORIGIN_DISTINCT_PROCEEDING']
    related_edges=[(r['from_case_id'],r['to_case_id']) for r in anchored_relations
                   if r['relation_type'] in ('RELATED_INDEPENDENT_PROCEEDING','SAME_ORIGIN_DISTINCT_PROCEEDING')]
    proc_edges=[(r['from_case_id'],r['to_case_id']) for r in same_proceeding+retrial_links]
    scope_mode=source.get('input_source_scope') or inventory.get('scope') or ''
    scope_mode=_SCOPE_ALIASES.get(str(scope_mode),str(scope_mode))
    stages={r['instance_stage'] for r in per_case.values()}
    retrial_chain=bool(case_inventory_all and {'FIRST_INSTANCE','SECOND_INSTANCE','RETRIAL'}<=stages
                      and connects(proc_edges) and len(present)>=3)
    same_origin_family=bool(case_inventory_all and len(present)>=2 and
             connects(proc_edges+same_edges) and bool(same_edges))
    related_family=bool(case_inventory_all and len(present)>=2 and
             connects(proc_edges+related_edges) and any(r['relation_type']=='RELATED_INDEPENDENT_PROCEEDING'
                for r in anchored_relations))
    complete_by_family_mode={
        'COMPLETE_SAME_PROCEEDING_RETRIAL_CHAIN':retrial_chain,
        'COMPLETE_SAME_ORIGIN_CASE_FAMILY':same_origin_family,
        'COMPLETE_RELATED_CASE_FAMILY':related_family}
    full=complete_by_family_mode.get(scope_mode)
    return {'case_ids_supplied':sorted(present), 'expected_case_ids':expected,
       'case_universe_authoritatively_enumerated':declared_case_list,
       'missing_case_ids':missing,'unexpected_case_ids':extra,
       'all_individual_case_rolls_verified':all_case_rolls,
       'document_volume_class_by_case':{cid:sorted({str(d.get('volume_kind') or
           (inventory.get('volume_kind_by_case') or {}).get(cid) or
           ('MAIN_VOLUME_DECLARED' if str(inventory.get('volume_kind') or '') in ('MAIN_VOLUME','PROCEDURAL_MAIN_VOLUME')
             else 'UNSPECIFIED'))
           for d in documents if (str(d.get('case_id') or d.get('docket_number') or '')==cid or
             (not (d.get('case_id') or d.get('docket_number')) and
              _DOCKET_INTAKE.title_docket(str(d.get('title') or d.get('file_name') or ''))==cid))})
           for cid in sorted(present)},
       'original_narrated_proceeding_links':same_proceeding+retrial_links,
       'cross_case_assertions_and_evidence':relations,
       'same_proceeding_first_appeal_retrial_complete':retrial_chain,
       'same_origin_distinct_proceedings_complete':same_origin_family,
       'related_independent_proceedings_complete':related_family,
       'declared_family_scope_complete':full,
       'unverified_relations_still_open_for_inquiry':len(relations)-len(anchored_relations),
       'absence_of_other_case_record_never_a_merits_or_exculpatory_finding':True,
       'scope_relative_to_declared_case_and_volume_inventory_not_the_universe':True,
       'no_case_facts_actor_identity_or_responsibility_merged_by_scope_labels':True}


def _instance_scope_from_received_sources(source: dict, documents: list,
                                          inventory: dict, report: dict) -> dict:
    """Origin-level scope lattice: document < one instance < linked two instances.

    Stage completeness is source-local; a second-instance full roll never
    certifies the first-instance full roll. A roll listing alone never certifies
    page-level extraction or content completeness.
    """
    declared=report['input_scope_mode']
    rows=report['per_case']
    per_case={r['case_id']:r for r in rows}
    expected_by_case=inventory.get('case_document_ids') or {}
    complete_by_case=inventory.get('listing_complete_by_case') or {}
    all_expected=set(map(str,inventory.get('document_ids') or []))
    supplied_ids={str(d.get('original_supplied_identifier') or d.get('doc_id') or d.get('file_id') or '')
                  for d in documents if isinstance(d,dict)}
    inventory_all=bool(inventory.get('listing_complete') and all_expected and all_expected==supplied_ids)
    single_case=len(rows)==1
    verified_case=[]
    for r in rows:
        cid=r['case_id']; observed=set(r['document_ids'])
        case_list=expected_by_case.get(cid)
        observed_original={str(d.get('original_supplied_identifier') or d.get('doc_id') or '')
                           for d in documents if isinstance(d,dict) and str(d.get('doc_id') or '') in observed}
        coverage=bool(inventory_all and (
            (isinstance(case_list,list) and bool(complete_by_case.get(cid))
             and set(map(str,case_list))==observed_original)
            or (single_case and not expected_by_case)))
        body_docs=[d for d in documents if isinstance(d,dict)
                   and str(d.get('doc_id') or d.get('file_id') or '') in observed]
        full_pages=bool(body_docs and all(
            d.get('body_complete') is True or
            (isinstance(d.get('page_count'),int) and d['page_count']>0
             and d.get('read_page_count')==d['page_count']) for d in body_docs))
        stage=_stage_from_original_docket(cid)
        r['instance_stage']=stage
        r['volume_manifest_complete']=coverage
        r['full_original_pages_verified']=full_pages
        r['stage_text_and_manifest_verified']=bool(coverage and full_pages and
              r['all_supplied_bodies_present'] and not r['any_body_explicitly_incomplete'])
        r['missing_originals_are_inquiry_entries_not_exonerations']=True
        if r['stage_text_and_manifest_verified'] and stage!='UNDETERMINED_INSTANCE':
            verified_case.append(cid)
    first=sorted(cid for cid in verified_case if per_case[cid]['instance_stage']=='FIRST_INSTANCE')
    second=sorted(cid for cid in verified_case if per_case[cid]['instance_stage']=='SECOND_INSTANCE')
    stage_links=[link for a in first for b in second
                 if (link:=_verified_appeal_link(source,documents,a,b))]
    family_scope=_cross_docket_scope_network(source,documents,inventory,per_case,verified_case,stage_links)
    report['case_volume_instance_family_axes']=family_scope
    pair_count=len(stage_links)
    two_instances=bool(pair_count and len(rows)==2 and len(first)==1 and len(second)==1)
    # A declared two-instance roll cannot pass on only the appellate record.
    stage_modes={'COMPLETE_MAIN_VOLUME','COMPLETE_STAGE_DOSSIER','COMPLETE_TWO_INSTANCE_DOSSIER'}
    report['verified_source_scope_level']=(
        'LINKED_TWO_INSTANCE_COMPLETE_SOURCE' if two_instances else
        'SINGLE_INSTANCE_COMPLETE_SOURCE' if len(verified_case)==1 and len(rows)==1 else
        'ADJUDICATION_DOCUMENTS_ONLY' if declared=='ADJUDICATION_DOCUMENTS' else
        'RECEIVED_DOCUMENTS_WITH_UNVERIFIED_STAGE_COMPLETENESS')
    report['verified_complete_first_instance_case_ids']=first
    report['verified_complete_second_instance_case_ids']=second
    report['verified_complete_retrial_case_ids']=sorted(cid for cid in verified_case
                                                       if per_case[cid]['instance_stage']=='RETRIAL')
    report['verified_complete_retrial_review_case_ids']=sorted(cid for cid in verified_case
                                                       if per_case[cid]['instance_stage']=='RETRIAL_REVIEW')
    report['verified_cross_instance_documentary_links']=stage_links
    report['linked_two_instance_complete']=two_instances
    if family_scope['same_proceeding_first_appeal_retrial_complete']:
        report['verified_source_scope_level']='LINKED_FIRST_APPEAL_RETRIAL_COMPLETE_SOURCE'
    elif family_scope['same_origin_distinct_proceedings_complete']:
        report['verified_source_scope_level']='SAME_ORIGIN_CASE_FAMILY_COMPLETE_SOURCE'
    elif family_scope['related_independent_proceedings_complete']:
        report['verified_source_scope_level']='RELATED_CASE_FAMILY_COMPLETE_SOURCE'
    report['first_instance_missing_not_substituted_by_appeal']=not bool(first)
    report['second_instance_missing_not_substituted_by_first']=not bool(second)
    report['all_stages_only_if_each_original_roll_verified']=True
    report['scope_does_not_establish_every_existing_or_inaccessible_court_file']=True
    # Distinguish incomplete input from a complete *known* collection.
    report['input_collection_inventory_complete']=inventory_all
    if declared in ('COMPLETE_SAME_PROCEEDING_RETRIAL_CHAIN',
                    'COMPLETE_SAME_ORIGIN_CASE_FAMILY','COMPLETE_RELATED_CASE_FAMILY'):
        valid=bool(family_scope['declared_family_scope_complete'])
        if not valid and source.get('full_dossier_strict'):
            raise ValueError('MULTICASE_ORIGINAL_SCOPE_RELATION_OR_INVENTORY_UNVERIFIED')
        report['scope_complete']=valid
    elif declared=='COMPLETE_TWO_INSTANCE_DOSSIER':
        if not two_instances and source.get('full_dossier_strict'):
            raise ValueError('TWO_INSTANCE_ORIGINAL_VOLUME_COMPLETENESS_UNVERIFIED')
        report['scope_complete']=bool(two_instances)
    elif declared=='COMPLETE_STAGE_DOSSIER':
        if len(verified_case)!=1 or len(rows)!=1:
            if source.get('full_dossier_strict'):
                raise ValueError('STAGE_ORIGINAL_VOLUME_COMPLETENESS_UNVERIFIED')
            report['scope_complete']=False
        else:
            report['scope_complete']=True
    elif declared in stage_modes and source.get('full_dossier_strict'):
        # For an explicit main-volume claim, separately expose page fidelity;
        # retain the pre-existing inventory gate for backwards compatibility.
        report['stage_source_text_fidelity_requires_page_verification']=True
    # Stronger verified evidence automatically promotes a previously declared
    # main-volume input to a confirmed linked two-stage scope; not vice versa.
    if two_instances and declared in ('COMPLETE_MAIN_VOLUME','VERIFIED_INVENTORY_SET'):
        report['input_scope_mode']='COMPLETE_TWO_INSTANCE_DOSSIER'
        report['scope_promotion_basis']='TWO_CASE_MANIFESTS_FULL_PAGES_AND_APPEAL_ORIGINAL'
        report['court_main_volume_completeness_verified']=True
    report['terminal_scope_must_equal_origin_scope']=True
    return report


def _scope_of_received_documents(source: dict, documents: list, inventory: dict) -> dict:
    """Determine source-relative completeness BEFORE adjudicative fact extraction.

    The user may supply the full judgment but not the court's procedural roll.
    A judgment-only run never has to invent/obtain a roll inventory. A complete
    main-volume assertion, by contrast, requires its original inventory and all
    listed files. Case-local scopes prevent one case's full roll from silently
    certifying its related appeal or the other original lawsuit.
    """
    asserted=str(source.get('input_source_scope') or inventory.get('scope') or '').strip()
    declared=_SCOPE_ALIASES.get(asserted, '')
    if asserted and not declared:
        raise ValueError('UNKNOWN_DOCUMENTARY_INPUT_SCOPE:'+asserted)
    inventory_identifies_main=bool(inventory.get('volume_kind') in ('MAIN_VOLUME','PROCEDURAL_MAIN_VOLUME')
        or any(marker in str(inventory.get('source') or '') for marker in ('正卷','程序正卷')))
    expected={str(x) for x in inventory.get('document_ids') or []}
    supplied={str(d.get('original_supplied_identifier') or d.get('doc_id') or d.get('file_id') or '')
              for d in documents if isinstance(d,dict)}
    verified=bool(inventory.get('listing_complete') and expected and supplied==expected)
    nonempty=bool(documents) and all(isinstance(d,dict) and isinstance(d.get('body'),str)
        and d.get('body').strip() for d in documents)
    per_case={}
    for d in documents:
        if not isinstance(d,dict):continue
        did=str(d.get('doc_id') or d.get('file_id') or '')
        title=str(d.get('title') or d.get('file_name') or d.get('doc_type') or '')
        cid=str(d.get('case_id') or d.get('docket_number') or '')
        if not cid:
            cid=_DOCKET_INTAKE.title_docket(title) or str(source.get('case_id') or 'UNASSIGNED_DOCKET:'+did)
        row=per_case.setdefault(cid,{'case_id':cid,'document_ids':[],
                'judgment_only':True,'all_supplied_bodies_present':True,
                'any_body_explicitly_incomplete':False})
        row['document_ids'].append(did)
        kind=bool(any(t in title for t in _JUDGMENT_TYPES))
        row['judgment_only']=row['judgment_only'] and kind
        row['all_supplied_bodies_present']=row['all_supplied_bodies_present'] and bool(str(d.get('body') or '').strip())
        row['any_body_explicitly_incomplete']=row['any_body_explicitly_incomplete'] or d.get('body_complete') is False
    all_judgment=bool(per_case) and all(x['judgment_only'] for x in per_case.values())
    declared_downgraded=False
    if declared=='ADJUDICATION_DOCUMENTS' and not all_judgment:
        # User supplies the corpus, not our old label. Record the mistaken
        # narrower declaration but never reject nonjudgment attachments.
        declared='RECEIVED_DOCUMENTS'
        declared_downgraded=True
    mode=declared or ('COMPLETE_MAIN_VOLUME' if inventory_identifies_main
                       else 'ADJUDICATION_DOCUMENTS' if all_judgment and not verified
                       else 'VERIFIED_INVENTORY_SET' if verified else 'RECEIVED_DOCUMENTS')
    missing_body=[str(d.get('doc_id') or d.get('file_id') or '') for d in documents
                  if isinstance(d,dict) and (not isinstance(d.get('body'),str) or not d.get('body','').strip())]
    body_explicitly_partial=[str(d.get('doc_id') or d.get('file_id') or '') for d in documents
                  if isinstance(d,dict) and d.get('body_complete') is False]
    source_text_completeness_verified_ids=[str(d.get('doc_id') or d.get('file_id') or '') for d in documents
                  if isinstance(d,dict) and (d.get('body_complete') is True or
                    (isinstance(d.get('page_count'),int) and d.get('page_count')>0
                     and d.get('read_page_count')==d.get('page_count')))]
    strict=bool(source.get('full_dossier_strict'))
    # A user's adjudication-only source is complete at THAT source level, but it
    # does not imply a full procedural main volume or fact corroboration.
    if strict and inventory.get('listing_complete') and expected and supplied != expected and not (declared=='ADJUDICATION_DOCUMENTS'):
        raise ValueError('FULL_DOSSIER_INVENTORY_UNVERIFIED_OR_INCOMPLETE')
    if strict and mode=='COMPLETE_MAIN_VOLUME' and not verified:
        raise ValueError('FULL_DOSSIER_INVENTORY_UNVERIFIED_OR_INCOMPLETE')
    # Strict means "read the entire supplied scope", not "pretend all court
    # records exist here". For mixed available evidence no original volume
    # manifest is mandatory; absence instead limits the conclusion's scope.
    if strict and (missing_body or body_explicitly_partial):
        raise ValueError('FULL_DOSSIER_UNREAD_DOCUMENTS:'+','.join(missing_body+body_explicitly_partial))
    inventory_by_case=inventory.get('case_document_ids') or {}
    declared_case_listing=inventory.get('listing_complete_by_case') or {}
    # A collection inventory spanning several dockets proves the collection was
    # enumerated, NOT that each court's independently held main roll was complete.
    def local_roll_verified(r):
        if not verified:return False
        if len(per_case)==1:return True
        records=inventory_by_case.get(r['case_id'])
        if not isinstance(records,list) or not declared_case_listing.get(r['case_id']):return False
        observed={str(d.get('original_supplied_identifier') or d.get('doc_id') or '')
                  for d in documents if str(d.get('doc_id') or '') in set(r['document_ids'])}
        return set(map(str,records))==observed
    if strict and mode=='COMPLETE_MAIN_VOLUME' and any(not local_roll_verified(r) for r in per_case.values()):
        raise ValueError('FULL_DOSSIER_CASE_LOCAL_INVENTORY_UNVERIFIED')
    for r in per_case.values():
        main_verified=bool(mode=='COMPLETE_MAIN_VOLUME' and local_roll_verified(r))
        if mode=='COMPLETE_MAIN_VOLUME':
            level='MAIN_VOLUME_ONLY_IF_CASE_INVENTORY_COVERS_EACH_VOLUME'
            within=main_verified and r['all_supplied_bodies_present']
        elif r['judgment_only']:
            level='SUPPLIED_ADJUDICATION_DOCUMENTS_FULL_TEXT'
            within=r['all_supplied_bodies_present'] and not r['any_body_explicitly_incomplete']
        else:
            level='RECEIVED_SOURCE_DOCUMENTS_NOT_COURT_FULL_VOLUME'
            within=r['all_supplied_bodies_present'] and not r['any_body_explicitly_incomplete']
        r['documentary_scope']=level
        r['complete_within_supplied_source_scope']=bool(within)
        r['complete_original_court_main_volume_established']=main_verified
        r['source_has_not_established_every_case_fact']=True
        r['other_instances_not_assumed_covered']=True
    report={'input_scope_mode':mode,'declared_scope_expanded_to_preserve_supplied_materials':declared_downgraded,'per_case':list(per_case.values()),
        'inventory_verified_for_supplied_collection':verified,
        'scope_complete':bool(nonempty and not body_explicitly_partial and (
            verified or mode in ('ADJUDICATION_DOCUMENTS','RECEIVED_DOCUMENTS'))),
        'court_main_volume_completeness_verified':bool(mode=='COMPLETE_MAIN_VOLUME' and verified and all(r['complete_original_court_main_volume_established'] for r in per_case.values())),
        'body_explicitly_partial_ids':body_explicitly_partial,
        'missing_text_ids':missing_body,
        'source_text_completeness_verified_ids':source_text_completeness_verified_ids,
        'all_original_document_pages_independently_verified':len(source_text_completeness_verified_ids)==len(documents),
        'unknown_page_completeness_does_not_block_review_but_disables_original_full_text_certification':True,
        'partial_document_text_not_treated_as_full':True,
        'adjudication_text_completeness_not_entire_docket_or_truth':True,
        'no_unavailable_court_records_automatically_imposed_on_adjudication_scope':True,
        'all_case_scope_claims_bound_to_original_doc_ids':True}
    return _instance_scope_from_received_sources(source,documents,inventory,report)



# Canonical intake is an audit of *everything the caller supplied*, not a
# relevance-filtered query result. Classification and evidentiary weight follow
# registration; inability to decode a file cannot erase its existence.
_MATERIAL_BUCKETS=('documents','materials','attachments','uploaded_files',
                   'source_files','evidence_files','evidence_materials',
                   'files','uploads','images','pdf_files','evidence_documents','exhibits','case_documents')
_PROCEDURAL_DOCUMENT_CUES=('庭审笔录','听证笔录','送达','传票','立案','起诉状',
 '答辩状','上诉状','反诉状','申诉书','再审申请','取证','证据目录','质证','阅卷','保全',
 '执行异议','诉讼申请','代理手续','法院通知','调查笔录','询问笔录','讯问笔录')

def _register_all_supplied_materials(source:dict)->dict:
    """Zero-origin intake, deterministic paths, no keyword or relevance selection."""
    aliases=_DOCKET_INTAKE.normalize_case_fields(source)
    out=[];paths=[];ids=set();missing=[];unread=[];seen_original={};case_family=source.get('case_family') or {}
    if not isinstance(case_family,dict):raise TypeError('case_family must be object')
    groups=[('root',source,None,None)]
    for idx,item in enumerate(case_family.get('cases') or []):
        if not isinstance(item,dict):raise TypeError('case_family.cases entries must be objects')
        groups.append((f'case_family.cases[{idx}]',item,str(item.get('case_id') or ''),None))
    for key in ('related_cases','litigation_index','case_corpus','court_case_index'):
        for idx,item in enumerate(source.get(key) or []):
            if isinstance(item,dict) and any(k in item for k in _MATERIAL_BUCKETS):
                groups.append((f'root.{key}[{idx}]',item,str(item.get('case_id') or ''),None))
    for prefix,container,parent_id,parent_doc_id in groups:
        for key in _MATERIAL_BUCKETS+('embedded_attachments','embedded_files','children'):
            raw=container.get(key)
            if raw is None:continue
            if not isinstance(raw,list):raise TypeError('material collection '+prefix+'.'+key+' must be array')
            for index,entry in enumerate(raw):
                path=f'{prefix}.{key}[{index}]'
                if isinstance(entry,dict):
                    item=deepcopy(entry)
                elif isinstance(entry,str):
                    # A path or URI is a material reference, never its content.
                    path_or_uri=bool(re.match(r'(?i)^(?:https?://|file:|sediment:|/|[A-Za-z]:\\)',entry)
                           or re.search(r'(?i)\.(?:pdf|jpe?g|png|tiff?|docx?|zip|mp3|mp4)$',entry.strip()))
                    item={'material_reference':entry} if path_or_uri else {'body':entry}
                else:
                    raise TypeError('material item must be object or string at '+path)
                original_id=str(item.get('doc_id') or item.get('file_id') or
                        item.get('material_id') or item.get('attachment_id') or '')
                did=original_id or 'INPUT:'+prefix.replace('.','_')+':'+key+':'+str(index)
                duplicate=False
                if did in ids:
                    duplicate=True
                    # Preserve BOTH supplied occurrences with unique canonical
                    # carrier IDs; identical original identifiers do not prove
                    # that two documents are independently sourced.
                    base=did
                    counter=2
                    while did in ids:
                        did=base+'::INPUT_OCCURRENCE_'+str(counter)
                        counter+=1
                ids.add(did)
                item['doc_id']=did
                if parent_id and not item.get('case_id'):item['case_id']=parent_id
                if parent_doc_id:item['intake_parent_doc_id']=parent_doc_id
                # Explicitly supplied original bytes must be decoded and their
                # independent page/layout receipt attached BEFORE any text or
                # relevance processing. References/path strings remain opaque;
                # incomplete or unavailable native/OCR input cannot open search.
                item=_MACHINE_CONTEXT.prepare_raw_item(item)
                for candidate in ('body','text','original_text','extracted_text','transcript','content','ocr_text'):
                    if candidate in item and isinstance(item[candidate],str):
                        item['body']=item[candidate]
                        break
                if 'body' not in item or not isinstance(item['body'],str):
                    item['body']=''
                # Exact concatenation of supplied page strings is a machine
                # representation, never a claim to decode or OCR a native file.
                if not item['body'] and isinstance(item.get('pages'),list) and item['pages']:
                    ps=item['pages']
                    if all(isinstance(q,dict) and isinstance(q.get('text',q.get('body')),str) for q in ps):
                        chunks=[];p=0
                        for i,q in enumerate(ps,1):
                            v=q.get('text',q.get('body'));chunks.append(v)
                            q.setdefault('start',p);p+=len(v);q.setdefault('end',p)
                            if not v and q.get('blank_page') is True:q['blank_page']=True
                        item['body']=''.join(chunks);item['machine_page_concat_from_supplied_texts']=True
                digest=hashlib.sha256(item['body'].encode('utf8')).hexdigest() if item['body'].strip() else None
                conflicting_identifier=bool(duplicate and original_id and
                       seen_original.get(original_id)!=digest)
                if original_id and original_id not in seen_original:
                    seen_original[original_id]=digest
                item['original_intake_path']=path
                item['original_supplied_identifier']=original_id or None
                item['repeated_supplied_identifier']=duplicate
                item['repeated_identifier_text_conflict']=conflicting_identifier
                if duplicate and original_id and not item.get('source_root'):
                    item['source_root']=('COLLIDING_IDENTIFIER:'+did if conflicting_identifier
                                         else original_id)
                if not (item.get('title') or item.get('file_name') or item.get('doc_type')):
                    item['title']='输入材料：'+path
                # Store file identity and undecoded status without deleting the
                # original opaque asset/reference from the working input.
                if not item['body'].strip():
                    unread.append(did)
                if item.get('body_complete') is False or item.get('read_page_count') is not None and (
                    not isinstance(item.get('page_count'),int) or item.get('read_page_count')!=item.get('page_count')):
                    missing.append(did)
                out.append(item)
                if any(k in item for k in _MATERIAL_BUCKETS+('embedded_attachments','embedded_files','children')):
                    groups.append((path,item,str(item.get('case_id') or parent_id or ''),did))
                paths.append({'doc_id':did,'intake_path':path,'intake_parent_doc_id':parent_doc_id,
                   'supplied_identifier':original_id or None,
                   'repeated_supplied_identifier':duplicate,
                   'same_identifier_text_conflict':conflicting_identifier,
                   'source_container':key,'case_id':str(item.get('case_id') or ''),
                   'media_type':str(item.get('mime_type') or item.get('media_type') or ''),
                   'has_full_text_in_input':bool(item['body'].strip()),
                   'body_complete_flag':item.get('body_complete'),
                   'source_root':str(item.get('source_root') or did),
                   'reference_only':bool(not item['body'].strip()),
                   'source_reference':(item.get('material_reference') or item.get('file_uri')
                           or item.get('source_uri') or item.get('path')),
                   'read_page_count':item.get('read_page_count'),
                   'page_count':item.get('page_count'),
                   'content_sha256':hashlib.sha256(item['body'].encode('utf8')).hexdigest() if item['body'].strip() else None})
    source['documents']=out
    return {'input_material_count':len(paths),'input_paths':paths,
        **({'structured_case_id_spellings':aliases} if aliases else {}),
        'registered_source_ids':[x['doc_id'] for x in paths],
        'unread_material_ids':unread,'explicitly_partial_ids':missing,
        'registered_every_supplied_bucket_item':True,
        'relevance_filtering_forbidden_at_registration':True,
        'classification_must_not_remove_inputs':True}


def _classify_registered_scope(documents:list,report:dict,intake:dict)->dict:
    """Identify scope of the supplied corpus, not legal proof or court completeness.

    Multiple levels coexist. Highest level describes organizational structure;
    completeness is independently certified from full-text/pages/roll catalogs.
    """
    all_ids=[str(d['doc_id']) for d in documents]
    if all_ids!=intake['registered_source_ids'] or len(all_ids)!=len(set(all_ids)):
        raise AssertionError('CORE0_INTAKE_SOURCE_SET_LOST_BEFORE_SCOPE_CLASSIFICATION')
    procedural=[];document_only=[]
    for d in documents:
        did=str(d['doc_id'])
        title=' '.join(str(d.get(k) or '') for k in ('title','file_name','doc_type'))
        if any(x in title for x in _PROCEDURAL_DOCUMENT_CUES):procedural.append(did)
        else:document_only.append(did)
    per_case=report.get('per_case') or []
    cases={r['case_id'] for r in per_case}
    known_stages={r.get('instance_stage') for r in per_case if r.get('instance_stage')!='UNDETERMINED_INSTANCE'}
    axes=report.get('case_volume_instance_family_axes') or {}
    procedural_edges=axes.get('original_narrated_proceeding_links') or []
    family_edges=axes.get('cross_case_assertions_and_evidence') or []
    cross_instance=bool(procedural_edges) or len(known_stages)>=2
    cross_cases=len(cases)>=2
    family_candidate=bool(cross_cases and (family_edges or
        report.get('input_scope_mode') in ('COMPLETE_SAME_ORIGIN_CASE_FAMILY','COMPLETE_RELATED_CASE_FAMILY')))
    case_full=bool(report.get('scope_complete') and (
        report.get('linked_two_instance_complete') or
        report.get('verified_complete_first_instance_case_ids') or
        report.get('verified_complete_second_instance_case_ids') or
        report.get('verified_complete_retrial_case_ids') or
        report.get('verified_complete_retrial_review_case_ids')))
    structural_verified=bool(axes.get('same_origin_distinct_proceedings_complete') or
        axes.get('related_independent_proceedings_complete') or
        axes.get('same_proceeding_first_appeal_retrial_complete'))
    detected=['DOCUMENT_LEVEL'] if documents else []
    if procedural:detected.append('PROCEDURAL_LEVEL')
    if cross_instance:detected.append('CROSS_INSTANCE_LEVEL')
    if case_full:detected.append('WHOLE_CASE_LEVEL')
    if family_candidate or structural_verified:detected.append('STRUCTURAL_FULL_LEVEL')
    highest=( 'STRUCTURAL_FULL_LEVEL' if 'STRUCTURAL_FULL_LEVEL' in detected else
             'CROSS_INSTANCE_LEVEL' if 'CROSS_INSTANCE_LEVEL' in detected else
             'WHOLE_CASE_LEVEL' if 'WHOLE_CASE_LEVEL' in detected else
             'PROCEDURAL_LEVEL' if 'PROCEDURAL_LEVEL' in detected else
             'DOCUMENT_LEVEL' if documents else 'NO_INPUT')
    unread=list(intake['unread_material_ids'])
    full_text_ok=bool(documents and not unread and not intake['explicitly_partial_ids'])
    return {'all_user_provided_materials_count':len(all_ids),
      'all_user_provided_material_ids_in_intake_order':all_ids,
      'source_input_paths':deepcopy(intake['input_paths']),
      'detected_levels':detected,'highest_detected_level':highest,
      'document_level_carriers':document_only,'procedural_level_carriers':procedural,
      'case_ids_encountered':sorted(cases),'instance_stages_encountered':sorted(known_stages),
      'cross_instance_links':deepcopy(procedural_edges),
      'cross_case_relation_candidates':deepcopy(family_edges),
      'unread_ids':unread,'partial_ids':list(intake['explicitly_partial_ids']),
      'all_supplied_text_read':full_text_ok,
      'supplied_materials_all_registered':len(all_ids)==len(intake['input_paths']),
      'declared_dossier_or_court_universe_complete':bool(report.get('scope_complete') and
          ((structural_verified and highest=='STRUCTURAL_FULL_LEVEL') or
           (case_full and highest=='WHOLE_CASE_LEVEL'))),
      'structural_level_verified':structural_verified,
      'scope_classification_not_an_evidentiary_exclusion':True,
      'no_missing_or_unread_material_can_be_silently_dropped':True,
      'original_documents_unaltered_for_substantive_legal_assessment':True}


def _blocked_machine_manifest(source,intake,corpus):
    ids=intake['registered_source_ids'];blocked=[x['doc_id'] for x in corpus['blocked_source_details']]
    unread=list(dict.fromkeys(intake['unread_material_ids']+blocked));records=[]
    for r,d in zip(intake['input_paths'],source['documents']):
        records.append({'doc_id':r['doc_id'],'source_root':r['source_root'],'content_sha256':r['content_sha256'],
              'intake_path':r['intake_path'],'read_all_text':r['has_full_text_in_input'] and r['doc_id'] not in blocked,
              'repeated_identifier_text_conflict':r['same_identifier_text_conflict'],'source_reference':r['source_reference']})
    scope={'all_user_provided_materials_count':len(ids),'all_user_provided_material_ids_in_intake_order':ids,
       'source_input_paths':deepcopy(intake['input_paths']),'unread_ids':list(intake['unread_material_ids']),
       'partial_ids':list(intake['explicitly_partial_ids']),'highest_detected_level':'MACHINE_CONTEXT_GATE_BLOCKED_NO_LEXICAL_CLASSIFICATION',
       'all_supplied_text_read':False,'supplied_materials_all_registered':True,'declared_dossier_or_court_universe_complete':False}
    source['original_material_scope_classification']=deepcopy(scope)
    return {'mode':'MACHINE_CONTEXT_GATE_BLOCKED_NO_KEYWORD_CALCULATION','complete':False,
       'machine_context_intake':corpus,'source_count':len(ids),'read_count':sum(x['read_all_text'] for x in records),
       'unread_document_ids':unread,'source_documents':records,'original_material_intake':deepcopy(intake),
       'original_material_scope_classification':scope,'mapped_record_ids':[],'unmapped_source_ids':ids,
       'no_keyword_classification_or_legal_fact_derivation':True,'docket_preflight':None,'archive_preflight':None}


def _scoped_input_without_unverified_carriers(original,documents,registry,full,projection):
    """Use the incumbent controller once; hold unavailable carriers outside it.

    This is source availability, not a relevance, merits or user-choice filter.
    Original input and every held dependency are preserved in the outer receipt.
    """
    active,reg,corpus,mappings=projection
    exact_ids={r['calculation_doc_id'] for r in mappings if r['calculation_scope_kind']=='VERIFIED_SOURCE_OCCURRENCE'}
    active_roots={d['source_root'] for d in corpus['sources']};full_roots={d['source_root'] for d in full['sources']}
    held=[];material_keys=set(_MATERIAL_BUCKETS+('embedded_attachments','embedded_files','children','case_documents'))
    source_id_fields={'source_ref','source_refs','source_doc_id','source_document_id','source_doc_ids','document_source_ref','evidence_ref','evidence_refs','identity_evidence_refs','origin_evidence_refs','position_evidence_refs','parent_stage_source_ref','authorization_evidence_refs','proof_evidence_refs','source_root','origin_source_roots'}
    def refs(x):
        if isinstance(x,str):return [x] if x else []
        if isinstance(x,list):return [z for v in x for z in refs(v)]
        if isinstance(x,dict):return [str(x[k]) for k in ('doc_id','source_doc_id','source_root','source_ref') if isinstance(x.get(k),str) and x[k]]
        return []
    def unsupported(obj):
        out=[]
        for k,v in obj.items():
            if k in source_id_fields or k.endswith('_evidence_refs') or k.endswith('_source_ref') or k.endswith('_source_anchor') or k in ('source_anchor','authorization_anchor','evidence_anchor','identity_anchor'):
                for r in refs(v):
                    # Ambiguous root or unregistered original reference cannot
                    # supply a verified document simply by a caller label.
                    if (k.endswith('root') or k.endswith('roots')):
                        if r in full_roots and (r not in active_roots or any(q['source_root']==r and q['doc_id'] not in exact_ids for q in full['sources'])):out.append(r)
                    elif r not in exact_ids:out.append(r)
        return sorted(set(out))
    def clean(obj,path,container=False):
        if isinstance(obj,list):
            return [z for j,v in enumerate(obj) if (z:=clean(v,path+'['+str(j)+']')) is not None]
        if not isinstance(obj,dict):return obj
        bad=unsupported(obj)
        if bad and not container:
            held.append({'input_path':path,'unavailable_or_unverified_refs':bad,'original_supplied_record':deepcopy(obj),'status':'SUPPLIED_RECORD_DEPENDENCY_PENDING_NOT_COMPUTED'})
            return None
        if bad and container:
            # Keep independent records of the same case; withhold the container
            # level asserted relation/identity/authority and its exact refs.
            hold_keys=set(source_id_fields)|{'parent_case_id','asserted_same_transaction','identity_verified','related_case_id','relation_verified','origin_link_verified','parent_stage_status','source_anchor','authorization_anchor','evidence_anchor','identity_anchor'}
            held.append({'input_path':path,'unavailable_or_unverified_refs':bad,'original_supplied_record':{k:deepcopy(v) for k,v in obj.items() if k in hold_keys or k.endswith('_evidence_refs') or k.endswith('_source_ref')},'status':'SUPPLIED_CONTAINER_RELATION_DEPENDENCY_PENDING_NOT_COMPUTED'})
        else:hold_keys=set()
        out={}
        for k,v in obj.items():
            if k in material_keys or k in hold_keys or (bad and (k.endswith('_evidence_refs') or k.endswith('_source_ref') or k.endswith('_source_anchor'))):continue
            child_container=k=='case_family'
            if k=='cases' and isinstance(v,list):
                out[k]=[z for j,q in enumerate(v) if (z:=clean(q,path+'.cases['+str(j)+']',True)) is not None];continue
            q=clean(v,path+'.'+str(k),child_container)
            if q is not None or v is None:out[k]=q
        return out
    source=clean(original,'root',True)
    _DOCKET_INTAKE.normalize_case_fields(source)
    source['documents']=active
    # Partial-scope computation is not a request to certify a complete dossier.
    # The supplied completeness request/expected inventory still exists in the
    # outer original input; active preflight must not assert whole-archive read.
    source['full_dossier_strict']=False
    if isinstance(source.get('dossier_inventory'),dict):source['dossier_inventory']['listing_complete']=False
    # Preserve the selected original context metadata in the scoped source
    # registry, not as unverified claim/word occurrences inside the case.
    scope={'contract_id':'JWZ_MACHINE_VERIFIED_CALCULATION_SCOPE_V1','full_source_search_open':False,'whole_source_cover_verified':False,
        'calculation_scope_search_open':True,'full_machine_context_intake':full,'full_original_material_intake':registry,
        'full_source_forensic_inventory':_SOURCE_FORENSICS.inventory(full),
        'original_supplied_input_preserved':deepcopy(original),'calculation_source_occurrences':mappings,
        'calculation_corpus_sha256':corpus['corpus_sha256'],'full_corpus_sha256':full['corpus_sha256'],
        'unavailable_or_unverified_sources':deepcopy(full['blocked_source_details']),
        'held_supplied_records':held,'all_original_material_occurrences_preserved':True,
        'scope_is_not_whole_document_or_entire_court_archive_certification':True,
        'pending_source_or_record_is_not_a_fact_or_negative_finding':True}
    return source,reg,corpus,scope


def _candidate_machine_scope(original):
    # No extra machine passes for all-readable input at the ordinary entry.
    source=deepcopy(original);registry=_register_all_supplied_materials(source)
    full=_MACHINE_CONTEXT.build(source['documents'],registry,source.get('dossier_acquisition_records'))
    _MACHINE_CONTEXT.verify(full,source['documents'],registry,source.get('dossier_acquisition_records'))
    projection=_MACHINE_CONTEXT.verified_calculation_projection(source['documents'],registry,full,source.get('dossier_acquisition_records'))
    if projection is None:return source,registry,full,None
    scoped,reg,corpus,scope=_scoped_input_without_unverified_carriers(original,source['documents'],registry,full,projection)
    # Input-record quarantine can remove an acquisition anchor. Rebuild the
    # actual calculation corpus with precisely those surviving acquisition
    # records, rather than inheriting any claim based on the unavailable one.
    corpus=_MACHINE_CONTEXT.build(scoped['documents'],reg,scoped.get('dossier_acquisition_records'))
    _MACHINE_CONTEXT.verify(corpus,scoped['documents'],reg,scoped.get('dossier_acquisition_records'))
    if not corpus['search_open']:raise AssertionError('VERIFIED_CALCULATION_SCOPE_REBUILD_FAILED')
    scope['calculation_corpus_sha256']=corpus['corpus_sha256']
    return scoped,reg,corpus,scope

def _dossier_prepare(case: dict, allow_blocked_delivery: bool=False, downstream_trace=None, _registered=None) -> tuple[dict, dict]:
    """Attach every supplied original to the existing case/fact graph, not a keyword subset.

    Legal form metadata creates a documentary-review event with explicit proof
    status. Actors are recorded only from named source headings/IDs; no judicial
    or attorney intent, misconduct or service validity is inferred.
    """
    source=deepcopy(case) if _registered is None else _registered[0]
    # The single core selects `claim` as the immutable top-level goal;
    # the court foundation previously selected `protected_goal` instead.
    # Align the two *for execution only*, preserving the other explicit
    # claimant goal as an independent surviving objective, not deleting it.
    chief=source.get('claim');subgoal=source.get('protected_goal')
    if isinstance(chief,str) and chief.strip() and isinstance(subgoal,str) and subgoal.strip() and chief.strip()!=subgoal.strip():
        source['original_claim_and_protected_goal_conflict']={
            'claim_verbatim':chief,'additional_protected_goal_verbatim':subgoal,
            'alignment_basis':'ONE_CANONICAL_ROOT_PLUS_EXPLICIT_ADDITIONAL_PROTECTED_OBJECTIVE',
            'both_goals_preserved':True}
        source.setdefault('additional_protected_claimant_objectives',[]).append(subgoal)
        source['protected_goal']=chief
    if _registered is None:
        intake=_register_all_supplied_materials(source)
        documents=source['documents']
        corpus=_MACHINE_CONTEXT.build(documents,intake,source.get('dossier_acquisition_records'))
        _MACHINE_CONTEXT.verify(corpus,documents,intake,source.get('dossier_acquisition_records'))
    else:
        intake,corpus=_registered[1:3];documents=source['documents']
        _MACHINE_CONTEXT.verify(corpus,documents,intake,source.get('dossier_acquisition_records'))
    source['_machine_context_corpus']=corpus;source['_machine_context_input_registry']=intake
    if not corpus['search_open']:
        if source.get('full_dossier_strict') and not allow_blocked_delivery:
            raise ValueError('FULL_DOSSIER_UNREAD_DOCUMENTS:'+','.join(x['doc_id'] for x in corpus['blocked_source_details']))
        return source,_blocked_machine_manifest(source,intake,corpus)
    if downstream_trace is not None:
        downstream_trace.activate(corpus['corpus_sha256'])
    for d,row in zip(documents,corpus['sources']):
        d['_machine_context_source']=row
    # Every source is already verified. Feed documentary report records into
    # the existing input root before the single genuine docket/subject preflight.
    import documentary_source_conduction as docsource
    docplan=docsource.prepare(source,documents,corpus)
    source['_documentary_source_plan']=docplan
    docket_preflight=_DOCKET_INTAKE.preflight(source,documents,_MATERIAL_BUCKETS)
    archive_preflight=_ARCHIVE_INTAKE.review(source,documents,docket_preflight['docket_procedure_intake'])
    if not documents:
        if source.get('full_dossier_strict'):
            raise ValueError('FULL_DOSSIER_NO_DOCUMENTS_SUPPLIED')
        empty_scope={'all_user_provided_materials_count':0,'detected_levels':[],
                     'highest_detected_level':'NO_INPUT','supplied_materials_all_registered':True,
                     'all_user_provided_material_ids_in_intake_order':[]}
        source['original_material_scope_classification']=deepcopy(empty_scope)
        return source, {'mode':'NO_FULL_DOCUMENTS_SUPPLIED', 'complete':False,'machine_context_intake':corpus,
                        'unread_document_ids':[], 'mapped_record_ids':[],
                        'original_material_intake':intake,
                        'docket_preflight':docket_preflight,
                        'archive_preflight':archive_preflight,
                        'original_material_scope_classification':empty_scope,
                        'not_full_dossier_verified':True}
    if not isinstance(documents,list):
        raise TypeError('documents must be list of complete documentary source records')
    inventory=source.get('dossier_inventory') or {}
    scope_report=_scope_of_received_documents(source,documents,inventory)
    bounded_scope=_registered is not None and _registered[3] is not None
    if bounded_scope:
        scope_report.update(scope_complete=False,court_main_volume_completeness_verified=False,
            all_original_document_pages_independently_verified=False,
            limited_verified_calculation_scope_not_whole_dossier=True)
    classified=_classify_registered_scope(documents,scope_report,intake)
    if bounded_scope:classified['limited_verified_calculation_scope_not_whole_supplied_input']=True;classified['declared_dossier_or_court_universe_complete']=False
    scope_report['material_scope_classification']=deepcopy(classified)
    source['original_material_scope_classification']=deepcopy(classified)
    source['document_input_scope_mode']=scope_report['input_scope_mode']
    source['document_input_scope_by_case']=deepcopy(scope_report['per_case'])
    source['documentary_origin_scope']=deepcopy(scope_report)
    expected=set(str(x) for x in inventory.get('document_ids') or [])
    supplied=set(str(d.get('original_supplied_identifier') or d.get('doc_id') or d.get('file_id') or '')
                 for d in documents if isinstance(d,dict))
    listing_verified=bool(inventory.get('listing_complete'))
    inventory_gaps=sorted(expected-supplied)
    extra_documents=sorted(supplied-expected)
    if source.get('full_dossier_strict') and scope_report['input_scope_mode'] == 'COMPLETE_MAIN_VOLUME' and (
        not listing_verified or not expected or inventory_gaps or extra_documents):
        raise ValueError('FULL_DOSSIER_INVENTORY_UNVERIFIED_OR_INCOMPLETE:'+json.dumps({
           'listing_complete':listing_verified,'missing_document_ids':inventory_gaps,
           'unlisted_document_ids':extra_documents,'inventory_empty':not bool(expected)},ensure_ascii=False))
    family=source.setdefault('case_family',{})
    existing={str(c['case_id']):c for c in family.get('cases') or []
              if isinstance(c,dict) and c.get('case_id')}
    covered_document_ids=set(docplan['covered_doc_ids'])
    source_manifest=[];mapped=[];unread=[];lawyer_history=[]
    # Split hearing-transcript pages are one original record, not four
    # independent witnesses. Read their speaker key from the actual roster;
    # never attribute the court's or clerk's words to the advocate.
    hearing_rosters={}
    for page in documents:
        if not isinstance(page,dict):continue
        name=str(page.get('title') or page.get('file_name') or '')
        m=re.search(r'《?庭审笔录》?\s*([12]\d{3}[.\-_]\d{1,2}[.\-_]\d{1,2})',name)
        if not m:continue
        raw=str(page.get('body') or '')
        counsel=re.search(r'委托诉讼代理人[：:]\s*([\u4e00-\u9fa5]{2,5})[，,]\s*'
                  r'([^\r\n]{2,78}?律师事务所)\s*律师[\s\S]{0,38}?以下简称[“\"]?被代',raw)
        if counsel is None:
            # PDF watermarks and cross-column digits can split 律/师/事务所.
            # Only normalize a bounded, explicitly named roster excerpt for
            # parsing. NEVER replace the original text or treat OCR as proof.
            for at in re.finditer(r'委托诉讼代理人[：:]',raw):
                excerpt=raw[at.start():at.start()+420]
                compact=re.sub(r'[\s0-9\u200b]+','',excerpt)
                counsel=re.search(r'委托诉讼代理人[：:]([\u4e00-\u9fa5]{2,5})[，,]'
                  r'(.{2,78}?律师事务所)律师.{0,70}?以下简称[“\"]?被代',compact)
                if counsel:break
        if counsel:
            key=(str(page.get('case_id') or ''),m.group(1))
            row={'lawyer':counsel.group(1),'firm':re.sub(r'\s+','',counsel.group(2)),
                 'roster_doc_id':str(page.get('doc_id') or '')}
            # A contradictory page in the same hearing blocks attribution.
            if key in hearing_rosters and hearing_rosters[key]!=row:
                hearing_rosters[key]=None
            else:hearing_rosters[key]=row
    for index,doc in enumerate(documents):
        if not isinstance(doc,dict):raise TypeError('document source record must be object')
        did=str(doc.get('doc_id') or doc.get('file_id') or '')
        if not did or did in {x['doc_id'] for x in source_manifest}:
            raise ValueError('full-dossier document requires unique original doc_id')
        body=doc.get('body')
        if not isinstance(body,str) or not body.strip():
            unread.append(did); body=''
        title=str(doc.get('title') or doc.get('file_name') or doc.get('doc_type') or '')
        primary=str(doc.get('case_id') or doc.get('docket_number') or '')
        # Court dossier file title, not the docket references quoted inside it,
        # identifies its case. A cross-case quotation never changes provenance.
        if not primary:
            primary=_DOCKET_INTAKE.title_docket(title) or ''
        if not primary:
            primary=str(source.get('case_id') or '')
        cid=primary or 'UNASSIGNED_DOCKET:'+did
        docket=existing.setdefault(cid,{'case_id':cid,'actors':[],
                          'original_procedure_records':[], 'dossier_document_ids':[]})
        docket.setdefault('dossier_document_ids',[]).append(did)
        root=str(doc.get('source_root') or did)
        # Infer an appellate parent only where a full judicial source explicitly
        # describes an appeal against the identified first-instance decision.
        # A stray mentioned case number is not a stage relationship.
        if '民终' in cid and body and not docket.get('parent_case_id'):
            parent=docsource.appeal_parent(doc,cid)
            if parent:
                docket['parent_case_id']=parent
                docket['parent_stage_source_ref']=did
                docket['parent_stage_status']='ORIGINAL_JUDGMENT_REPORTED_NEEDS_LOWER_COURT_ORIGINAL'
        # An original motion referencing both matters and the same underlying
        # transaction opens a review; it never establishes mandatory joinder.
        if '合并审理申请' in title and body and len(set(_DOCKET.findall(body)))>=2:
            family.setdefault('cross_case_transaction_review_origins',[]).append(did)
            if ('同一' in body and any(v in body for v in ('装修','交易','工程','合同'))):
                family.setdefault('asserted_same_transaction',True)
                family.setdefault('origin_evidence_refs',[]).append(did)
        digest=hashlib.sha256(body.encode('utf8')).hexdigest() if body else None
        all_pages_proven=bool(body and (doc.get('body_complete') is True or
              (isinstance(doc.get('page_count'),int) and doc['page_count']>0
               and doc.get('read_page_count')==doc['page_count'])))
        source_manifest.append({'doc_id':did,'case_id':cid,'source_root':root,
            'title':title,'content_sha256':digest,'read_all_text':all_pages_proven,
            'extracted_text_available':bool(body),
            'full_source_pages_verified':all_pages_proven,
            'media_type':doc.get('mime_type') or doc.get('media_type'),
            'original_asset_locator':(doc.get('file_uri') or doc.get('material_reference')
                 or doc.get('source_uri') or doc.get('path')),
            'original_binary_sha256':doc.get('original_binary_sha256'),
            'original_extracted_text_sha256':doc.get('original_extracted_text_sha256'),
            'original_intake_path':doc.get('original_intake_path'),
            'original_supplied_identifier':doc.get('original_supplied_identifier'),
            'repeated_supplied_identifier':doc.get('repeated_supplied_identifier',False),
            'repeated_identifier_text_conflict':doc.get('repeated_identifier_text_conflict',False),
            'text_characters':len(body),'document_date':doc.get('date'),
            'received_at':doc.get('received_at'),
            'document_exists_not_proof_of_claims':True})
        # Record actual named lawyer/firm appearances as sourced candidates.
        # Never silently merge persons merely because they share a name.
        appearances=[(m.group(1),m.group(2).strip()) for m in _LAWYER_HEADING.finditer(body)]
        # Exact cross-page hearing roster can establish a named candidate when
        # the raw PDF text layer broke the ordinary one-line heading parser.
        hearing_match=re.search(r'《?庭审笔录》?\s*([12]\d{3}[.\-_]\d{1,2}[.\-_]\d{1,2})',title)
        hearing_roster=hearing_rosters.get((cid,hearing_match.group(1))) if hearing_match else None
        if hearing_roster and hearing_roster['roster_doc_id']==did:
            identity=(hearing_roster['lawyer'],hearing_roster['firm'])
            if identity not in appearances:appearances.append(identity)
        if '律师事务所函' in title or '律师事务所函' in body[:140]:
            # A PDF title such as '67-被上诉人《律师事务所函》' is not
            # itself a registered firm; derive identity from the document body.
            office=re.search(r'(?m)^\s*([^\n\r]{2,75}?律师事务所)\s*函(?:\s|$)',body[:1200])
            if office:
                firm_name=re.sub(r'^\d+[-－_、.]*','',office.group(1)).strip()
                for app in re.finditer(r'指派\s*([\u4e00-\u9fa5]{2,5})\s*律师',body):
                    appearances.append((app.group(1),firm_name))
        for name,firm in dict.fromkeys(appearances):
            local='LAWYER:'+name
            actor={'actor_id':local,'name':name,'position':'律师',
                   'law_firm':firm, 'source_ref':did,
                   'position_evidence_refs':[did],
                   'capacity_source_status':'REPORTED_IN_DOCUMENT_PENDING_MANDATE_CHECK'}
            existing_actors=docket.setdefault('actors',[])
            if isinstance(existing_actors,dict):
                existing_actors=[{'actor_id':a,**v} for a,v in existing_actors.items() if isinstance(v,dict)]
                docket['actors']=existing_actors
            if not any(str(a.get('actor_id'))==local and a.get('law_firm')==firm
                       for a in existing_actors if isinstance(a,dict)):
                existing_actors.append(actor)
            lawyer_history.append({'actor_local_id':local,'name':name,'firm':firm,
                 'case_id':cid,'source_ref':did,'same_name_not_verified_same_person':True,
                 'party_represented':str(doc.get('represented_party_id') or 'VERIFY_AUTHORIZATION_BY_DATE'),
                 'event_or_document_date':str(doc.get('signed_at') or doc.get('issued_at') or doc.get('date') or ''),
                 'continuing_retainer_not_assumed':True})
        signed_type=' '.join([str(doc.get('doc_type') or ''),title])
        typ=next((event for term,event in _DOC_KIND if term in signed_type),None)
        if typ is None:
            # Inspect structural header, never arbitrary matching words in the
            # narrative or a quoted lower judgment.
            first=next((line.strip() for line in body.splitlines() if line.strip()),'')
            typ=next((event for term,event in _DOC_KIND if re.match(re.escape(term)+r'(?:$|[：:，,。\s])',first)),None)
        reported_dates=_dates_reported_by_document(body,title)
        # Litigant pleadings may ALLEGE an ordinary or summary proceeding.
        # They cannot determine the court's actual adjudicative procedure.
        # First-instance judgment classification is done only below, after
        # identifying this document's OWN court-case heading.
        # The court title/date in a copied lower-instance judgment belongs to
        # the lower docket, not to the appeal folder containing that copy.
        heading=re.sub(r'\s+','',body[:1100])
        source_docket=next((q.group() for q in _DOCKET.finditer(heading)),None)
        owns_disposition=(not source_docket or source_docket==re.sub(r'\s+','',cid))
        if '民初' in cid and owns_disposition and typ=='JUDGMENT':
            reported_mode=('ORDINARY_FIRST_INSTANCE' if '依法适用普通程序' in body[:4000]
                           else 'SIMPLIFIED_FIRST_INSTANCE' if '依法适用简易程序' in body[:4000]
                           else None)
            if reported_mode:
                docket['procedure_kind']=reported_mode
                docket.setdefault('procedure_kind_source_refs',[]).append(did)
                docket['procedure_mode_source_status']='OWN_FIRST_INSTANCE_JUDGMENT_REPORTED_NEEDS_ORIGINAL_FLOW'
        if '民终' in cid and owns_disposition and docket.get('parent_case_id'):
            # Distinguish a ruling ending an appeal AGAINST A JUDGMENT from
            # an appeal against a first-instance interlocutory ruling. Article
            # 183's 30-day term cannot be inferred merely from the final
            # document being titled "裁定书".
            procedural_exit=('民事裁定书' in heading[:550] and
                '自动撤回上诉' in re.sub(r'\s+','',body) and
                ('原审判决' in body or '一审判决' in body or '原判决' in body or
                 re.search(r'不服.{0,120}?民初.{0,120}?民事判决',re.sub(r'\s+','',body[:3000])) is not None))
            heading_type=('APPEAL_JUDGMENT_TERMINATED_BY_PROCEDURAL_RULING' if procedural_exit else
                          'APPEAL_RULING' if '民事裁定书' in heading[:550] else
                          'APPEAL_JUDGMENT' if '民事判决书' in heading[:550] else None)
            if heading_type:
                previously=docket.get('procedure_kind')
                if previously and previously!=heading_type:
                    docket.setdefault('procedure_kind_source_conflicts',[]).append({
                        'prior':previously,'new':heading_type,'source_ref':did})
                else:
                    docket['procedure_kind']=heading_type
                    docket.setdefault('procedure_kind_source_refs',[]).append(did)
        if owns_disposition:
            for item in reported_dates['reported_acceptances']:
                docket.setdefault('source_reported_acceptance_dates',[]).append({'source_ref':did,**item})
            if reported_dates['disposition_signature_date']:
                docket.setdefault('source_reported_disposition_dates',[]).append({
                   'source_ref':did,'date':reported_dates['disposition_signature_date'],
                   'decision_type':typ, 'court_heading_docket':source_docket,
                   'status':'DOCUMENT_SIGNATURE_DATE_NOT_SERVICE_OR_EFFECTIVE_DATE'})
        else:
            docket.setdefault('quoted_prior_stage_document_refs',[]).append({'source_ref':did,'quoted_case_id':source_docket})
        # All original text is retained, including unclassified source material.
        # No matching label = uncovered legal event REVIEW, not "no anomaly".
        if did in covered_document_ids:
            # One source report document (or evidenced continuation of one
            # document) maps to existing root records; no per-page acts.
            linked=[]
            for g0 in [source]+list(existing.values()):
                for key in ('events','original_procedure_records','original_evidence_records','original_official_conduct_records'):
                    for rr in g0.get(key) or []:
                        if not isinstance(rr,dict):continue
                        if rr.get('source_ref')==did or did in (rr.get('source_material_occurrence_ids') or []):
                            # A new documentary carrier must not erase the existing
                            # own-court judgment event type consumed by the original
                            # civil/joinder/appeal providers. Keep its exact source
                            # record, provenance and uncertainty; the original
                            # classifier, not a quoted judgment elsewhere, owns it.
                            if (typ=='JUDGMENT' and owns_disposition and
                                rr.get('case_id')==cid and rr.get('event_type')=='DOCUMENTARY_PROCEDURAL_SOURCE_REPORT' and
                                rr.get('fact_status')=='DOCUMENTARY_SOURCE_REPORT_NOT_VERIFIED_ACT_OR_LEGAL_EFFECT'):
                                rr['event_type']=typ
                            rid=rr.get('record_id') or rr.get('id')
                            if rid:linked.append({'doc_id':did,'case_id':rr.get('case_id') or g0.get('case_id') or cid,'record_id':rid,'event_type':rr.get('event_type') or rr.get('kind') or 'REPORTED_DOCUMENT'})
            # Explicit action citing the whole split document carries both
            # page sources; map exact evidence source only when no own row.
            if not linked:
                for g0 in [source]+list(existing.values()):
                    for key in ('events','original_procedure_records'):
                        for rr in g0.get(key) or []:
                            if not isinstance(rr,dict) or did not in (rr.get('evidence_refs') or []):continue
                            rid=rr.get('record_id') or rr.get('id')
                            if rid:linked.append({'doc_id':did,'case_id':rr.get('case_id') or g0.get('case_id') or cid,'record_id':rid,'event_type':rr.get('event_type') or 'REPORTED_DOCUMENT'})
            mapped.extend(linked)
            continue
        if typ:
            record_id='DOSSIER_DOC:'+did
            recorded=doc.get('signed_at') or doc.get('issued_at') or doc.get('date')
            event_time_source='DECLARED_DOCUMENT_METADATA' if recorded else 'NOT_ESTABLISHED'
            if not recorded and typ in ('JUDGMENT','PROCEDURAL_DECISION'):
                recorded=reported_dates['disposition_signature_date'] if owns_disposition else None
                if recorded:event_time_source='COURT_DOCUMENT_SIGNATURE_DATE_NOT_EFFECTIVE_DATE'
            if not recorded and typ=='HEARING_RECORD':
                m=re.search(r'时\s*间\s*[：:]\s*([12]\d{3}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日)',body[:800])
                if m:
                    recorded=_original_date(m.group(1));event_time_source='HEARING_HEADER_DATE_NOT_HEARING_AUTHENTICITY'
                else:
                    m=re.search(r'([12]\d{3})[.\-_](\d{1,2})[.\-_](\d{1,2})',title)
                    if m:
                        try:recorded=date(*map(int,m.groups())).isoformat()
                        except ValueError:pass
                        if recorded:event_time_source='FILENAME_DATE_CROSS_PAGE_REQUIRES_ORIGINAL'
            if not recorded and typ=='PROCEDURAL_MAIL_DISPATCH':
                m=re.search(r'ACCEPTEDDATE\s*([12]\d{3}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日)',body[:900])
                if m:
                    recorded=_original_date(m.group(1));event_time_source='POSTAL_SLIP_DISPATCH_NOT_SERVICE_EFFECT'
            if not recorded and typ=='FILE_CONSOLIDATION_REQUEST':
                # Only a date on a dated application signing page, not a court watermark.
                signatures=list(re.finditer(r'(?m)^\s*代理人[：:]\s*[\u4e00-\u9fa5]{2,5}\s*$',body))
                if signatures:
                    sample=body[signatures[-1].end():signatures[-1].end()+90]
                    m=_GREGORIAN_DATE.search(sample)
                    if m:recorded=_original_date(m.group());event_time_source='APPLICATION_SIGNING_DATE_NOT_COURT_RECEIPT'
            action={'record_id':record_id, 'event_type':typ,
                 'document_event_date_source':event_time_source,
                 'case_id':cid,'occurred_at':recorded,
                 'received_at':doc.get('received_at'),
                 'source_ref':did,'source_root':root,'evidence_refs':[did],
                 'description':body,'document_type':doc.get('doc_type') or title,
                 'document_original_sha256':digest,
                 'documentary_event_only_not_verified_filing_or_truth':True,
                 'fact_status':'DOCUMENTARY_CARRIER_PENDING_ACT_VERIFICATION'}
            operator=doc.get('actor_id') or doc.get('issuer_actor_id') or doc.get('signer_actor_id')
            # Source-level signer of a procedural application, never a counsel
            # merely named in a judgment, pleadings list or hearing roster.
            if not operator and typ in ('FILE_CONSOLIDATION_REQUEST','FILE_PROCEDURAL_OBJECTION','FILE_APPEAL','FILE_COUNTERCLAIM'):
                footer=body[body.rfind('此致'):] if '此致' in body else body
                signer=re.search(r'(?m)^\s*(?:委托诉讼代理人|代理律师|代理人)[：:]\s*([\u4e00-\u9fa5]{2,5})\s*$',footer)
                if signer and (recorded or typ=='FILE_CONSOLIDATION_REQUEST'):
                    # A signed motion page may be separated from its first
                    # page; bind only this source to its explicitly named signer.
                    operator='LAWYER:'+signer.group(1)
                    action['actor_attribution_proof']='SIGNED_MOTION_SOURCE_NAMED_PERSON_NOT_PROVEN_MANDATE_SCOPE'
            if operator:action['actor_id']=str(operator)
            docket.setdefault('original_procedure_records',[]).append(action)
            mapped.append({'doc_id':did,'case_id':cid,'record_id':record_id,'event_type':typ})
            if typ=='HEARING_RECORD':
                m=re.search(r'《?庭审笔录》?\s*([12]\d{3}[.\-_]\d{1,2}[.\-_]\d{1,2})',title)
                roster=hearing_rosters.get((cid,m.group(1))) if m else None
                if roster:
                    lines=body.splitlines();speech=[]
                    for k,line in enumerate(lines):
                        speaker=re.match(r'^[ \t]*被代[：:][ \t]*(.*)$',line)
                        if not speaker:continue
                        content=[speaker.group(1).strip()]
                        for next_line in lines[k+1:k+6]:
                            if re.match(r'^[ \t]*(?:审|被代|书记员|上代|原代)[：:]',next_line):break
                            if any(t in next_line for t in ('四川省成都市中级人民法院','2026-10-08','公司91510107')):break
                            if next_line.strip():content.append(next_line.strip())
                        speech.append(''.join(content)[:600])
                    if speech:
                        actor='LAWYER:'+roster['lawyer']
                        speaker_doc_ids=list(dict.fromkeys([roster['roster_doc_id'],did]))
                        speech_record='DOC_SPEECH:'+did+':被代'
                        source_date=recorded
                        if not source_date and m:
                            dm=re.match(r'([12]\d{3})[.\-_](\d{1,2})[.\-_](\d{1,2})',m.group(1))
                            if dm:
                                try:source_date=date(*map(int,dm.groups())).isoformat()
                                except ValueError:pass
                        speech_action={'record_id':speech_record,'event_type':'HEARING_AGENT_STATEMENT',
                            'actor_id':actor,'case_id':cid,'occurred_at':source_date,
                            'source_ref':did,'source_root':root,'evidence_refs':speaker_doc_ids,
                            'description':'\n'.join('被代：'+t for t in speech),
                            'document_type':'HEARING_AGENT_SPEECH_EXTRACT_NOT_WHOLE_COURT_TRANSCRIPT',
                            'speaker_alias':'被代','speaker_identity_evidence_refs':speaker_doc_ids,
                            'actor_attribution_proof':'SAME_CASE_SAME_HEARING_CROSS_PAGE_EXPLICIT_SPEAKER_KEY',
                            'document_event_date_source':'COURT_HEARING_FILENAME_AND_HEADER_CONCORDANCE_PENDING_AUTHENTICITY',
                            'documentary_event_only_not_verified_filing_or_truth':True,
                            'fact_status':'ORIGINAL_HEARING_TRANSCRIPT_SPEAKER_STATEMENT_PENDING_AUTHENTICITY'}
                        docket.setdefault('original_procedure_records',[]).append(speech_action)
                        mapped.append({'doc_id':did,'case_id':cid,'record_id':speech_record,
                                       'event_type':'HEARING_AGENT_STATEMENT'})
    # Preserve explicit originally supplied case relationships/actors; do not
    # overwrite it with filename-derived links or assume the same client.
    family['cases']=list(existing.values())
    manifest={'mode':'COMPLETE_DOCUMENT_CORPUS_PRE_ROOT','machine_context_intake':corpus,
        'canonical_and_additional_claimant_objective_records':deepcopy(
             source.get('original_claim_and_protected_goal_conflict') or {}),
        'source_scope':scope_report,
        'docket_preflight':docket_preflight,
                        'archive_preflight':archive_preflight,
        'original_material_intake':deepcopy(intake),
        'original_material_scope_classification':deepcopy(classified),
        'source_count':len(documents),'read_count':len(documents)-len(unread),
        'inventory_source':str(inventory.get('source') or 'NOT_SPECIFIED'),
        'inventory_listing_complete':listing_verified,
        'inventory_expected_document_count':len(expected),
        'inventory_missing_document_ids':inventory_gaps,
        'inventory_unlisted_document_ids':extra_documents,
        'unread_document_ids':unread,'source_documents':source_manifest,
        'mapped_record_ids':mapped,'unmapped_source_ids':sorted(
            set(x['doc_id'] for x in source_manifest)-set(x['doc_id'] for x in mapped)),
        'lawyer_appearances':lawyer_history,
        'all_full_bodies_entered_without_query_preselection':True,
        'documents_not_converted_to_criminal_findings':True,
        'unmapped_source_material_retained_for_further_fact_extraction':True,
        'no_documentary_appearance_is_verified_retainer_or_misconduct':True,
        'complete':bool(scope_report['scope_complete'] and not unread),
        'complete_original_main_volume':bool(scope_report['court_main_volume_completeness_verified'] and not unread),
        'complete_source_scope_only_not_all_case_facts':True}
    if source.get('full_dossier_strict') and unread:
        raise ValueError('FULL_DOSSIER_UNREAD_DOCUMENTS:'+','.join(unread))
    return source,manifest


def _stage_and_duration_review(case:dict,manifest:dict,result:dict)->dict:
    """Stage, filing, judgment and statutory-term facts with no guessed suspension."""
    by_case={}
    for d in case.get('documents') or []:
        if not isinstance(d,dict):continue
        cid=str(d.get('case_id') or '')
        if not cid:
            cid=next((r['case_id'] for r in manifest.get('source_documents',[])
                if r['doc_id']==str(d.get('doc_id') or d.get('file_id') or '')),'')
        if not cid:continue
        row=by_case.setdefault(cid,{'case_id':cid,'filing_origins':[],
           'decision_origins':[],'suspension_and_extension_origins':[],
           'upstream_downstream_stage_records':[]})
        if d.get('accepted_at'):
            row['filing_origins'].append({'at':d['accepted_at'],'source_ref':d.get('doc_id')})
        if d.get('judgment_at') or d.get('final_disposition_at'):
            row['decision_origins'].append({'at':d.get('judgment_at') or d.get('final_disposition_at'),
                'source_ref':d.get('doc_id')})
        if d.get('extension_or_suspension_records'):
            row['suspension_and_extension_origins'].append({'source_ref':d.get('doc_id'),
                 'value':d['extension_or_suspension_records']})
    cases=(case.get('case_family') or {}).get('cases') or []
    for c in cases:
        if not isinstance(c,dict):continue
        cid=str(c.get('case_id') or '')
        if not cid:continue
        row=by_case.setdefault(cid,{'case_id':cid,'filing_origins':[],
           'decision_origins':[],'suspension_and_extension_origins':[],
           'upstream_downstream_stage_records':[]})
        for key,target in [('accepted_at','filing_origins'),('judgment_at','decision_origins')]:
            if c.get(key):row[target].append({'at':c[key],'source_ref':c.get('source_ref')})
        for e in c.get('source_reported_acceptance_dates') or []:
            row['filing_origins'].append({'at':e['date'],'source_ref':e.get('source_ref'),
                'status':'REPORTED_IN_JUDGMENT_NOT_ORIGINAL_REGISTRATION'})
        for e in c.get('source_reported_disposition_dates') or []:
            row['decision_origins'].append({'at':e['date'],'source_ref':e.get('source_ref'),
                'decision_type':e.get('decision_type'),
                'status':'SIGNATURE_DATE_NOT_LEGAL_EFFECTIVE_DATE'})
        for key in ('parent_case_id','review_case_id','retrial_case_id'):
            if c.get(key):row['upstream_downstream_stage_records'].append({
                'relation':key,'to_case_id':c[key],
                'source_status':'CLAIMED_CASE_RELATION_REQUIRE_ORIGINAL_REVIEW'})
        category=str(c.get('procedure_kind') or c.get('procedure') or '')
        row['stage_or_procedure']=category or 'UNVERIFIED_CASE_STAGE'
        row['original_rights_and_claims_survive_stage_change']=True
    result_rows=[]
    for row in by_case.values():
        opens=row['filing_origins'];ends=row['decision_origins']
        def normalized(d):
            v=str(d.get('at') or '')[:10]
            try:return date.fromisoformat(v).isoformat()
            except ValueError:return ''
        valid_starts=sorted([v for v in opens if normalized(v)],key=lambda r:normalized(r))
        valid_ends=sorted([v for v in ends if normalized(v)],key=lambda r:normalized(r))
        start=normalized(valid_starts[0]) if valid_starts else None
        end=normalized(valid_ends[-1]) if valid_ends else None
        row['filing_date_source_conflicts']=len({normalized(x) for x in valid_starts})>1
        # Different interlocutory ruling and subsequent merits judgment are
        # not contradictory signature dates of ONE disposition.
        by_decision={}
        for item in valid_ends:
            by_decision.setdefault(str(item.get('decision_type') or 'UNVERIFIED'),set()).add(normalized(item))
        row['disposition_date_source_conflicts']=any(len(v)>1 for v in by_decision.values())
        row['multiple_legitimate_dispositions_may_exist']=len(by_decision)>1
        row['date_records_have_stage_provenance']=True
        elapsed=None
        try:
            if start and end:
                elapsed=(date.fromisoformat(str(end)[:10])-date.fromisoformat(str(start)[:10])).days
        except ValueError:pass
        row['observed_elapsed_calendar_days']=elapsed
        kind=row.get('stage_or_procedure')
        limit={'ORDINARY_FIRST_INSTANCE':(6,'months','CPL_2023_ART_152'),
               'APPEAL_JUDGMENT':(3,'months','CPL_2023_ART_183'),
               'APPEAL_JUDGMENT_TERMINATED_BY_PROCEDURAL_RULING':(3,'months','CPL_2023_ART_183'),
               'APPEAL_RULING':(30,'days','CPL_2023_ART_183')}.get(kind)
        nominal=None
        if limit and start:
            try:
                d0=date.fromisoformat(str(start)[:10]);n,unit,article=limit
                if unit=='days':nominal=d0+timedelta(days=n)
                else:
                    m=d0.month-1+n
                    yyyy=d0.year+m//12;mm=m%12+1
                    nominal=date(yyyy,mm,min(d0.day,monthrange(yyyy,mm)[1]))
            except ValueError:pass
        row['nominal_term_review']={
          'applicable_source_article':limit[2] if limit else 'PROCEDURAL_MODE_UNVERIFIED',
          'nominal_deadline':nominal.isoformat() if nominal else None,
          'term_classification_from_reported_court_source':kind,
          'observed_end_after_nominal':bool(nominal and end and str(end)[:10]>nominal.isoformat()),
          'status':('PRELIMINARY_DELAY_REVIEW_NOT_LEGAL_VIOLATION' if nominal and end and str(end)[:10]>nominal.isoformat()
                    else 'WITHIN_NOMINAL_WINDOW_PENDING_ORIGINALS' if nominal and end
                    else 'REQUIRES_ORIGINAL_FILING_STAGE_AND_DISPOSITION_DATES'),
          'exclusion_extension_and_suspension_not_yet_proven':True,
          'court_registry_acceptance_and_signatures_originals_required':True}
        row['statutory_review']={
            'PRC_CPL_2023_ART_152':'一审普通程序六个月；延期须核批准及适用除外期间',
            'PRC_CPL_2023_ART_183':'判决上诉三个月；裁定上诉三十日，依程序类型分别适用',
            'case_specific_applicability':'REPORTED_STAGE_CANDIDATE_NEEDS_ORIGINALS' if limit else 'NOT_VERIFIED',
            'period_exclusions_and_approvals':'CHECK_ORIGINALS',
            'no_automatic_overdue_finding':True}
        row['claimant_request']='逐审级调取受理、审限起止、延长审批、中止恢复、扣除期间、移卷及裁判送达原始记录'
        result_rows.append(row)
    return {'case_stage_chronology':result_rows,
       'full_dossier_source_count':manifest.get('source_count',0),
       'case_stage_inheritance_not_lawyer_authorization_inheritance':True,
       'unverified_stage_origins_remain_explicit':True}

def _continuing_attorney_source_review(manifest:dict)->dict:
    # Retainers, case parties and conflicts are separate proof questions;
    # same-name appearance alone is NOT verified cross-case identity.
    by_name={}
    for row in manifest.get('lawyer_appearances') or []:
        by_name.setdefault(row['name'],[]).append(row)
    candidates=[]
    for name,appearances in sorted(by_name.items()):
        cases={r['case_id'] for r in appearances}
        firms={r['firm'] for r in appearances}
        if len(cases)<2 and len(firms)<2:continue
        ordered=sorted(appearances,key=lambda a:(a.get('event_or_document_date') or '~',a['case_id'],a['source_ref']))
        real_clients={a['party_represented'] for a in ordered if a['party_represented']!='VERIFY_AUTHORIZATION_BY_DATE'}
        candidates.append({'lawyer_name':name,
          'firm_names_as_documented':sorted(firms),
          'case_ids':sorted(cases),'date_ordered_appearances':ordered,
          'professional_continuity_status':'SAME_NAME_MULTI_CASE_EVIDENCE_LEAD_NOT_PROVEN_ONE_LICENSEE',
          'same_lawyer_identity_to_verify':['律师执业证号','律师事务所指派函','各案授权委托及变更时间'],
          'firm_management_duty_activation':['执业管理','利益冲突审查','受托合同登记','档案保存','投诉查处与监督纠正'],
          'professional_active_duty_activation':['依授权代理并维护委托人合法权益','核对前诉与关联诉讼的程序选择和重要告知','依法审查证据真实性与程序义务'],
          'prohibition_review':['同一案件双方代理及其他法定利益冲突','故意虚假证据及妨碍取证','违规影响司法处理'],
          '2017_law_until_2026_08_31':'律师法第23、25、30、39、40条，按具体行为核',
          '2026_law_from_2026_09_01':'律师法第26、28、33、42、43条，按具体行为核',
          'official_sources':{
              '2017':'https://xzfy.moj.gov.cn/c/2021-01-06/487877.shtml',
              '2026':'https://sfj.beijing.gov.cn/sfj/zwgk/2024zcwj/744120751/fl91/744123073/'},
          'distinct_actual_clients_reproduced':sorted(real_clients),
          'possible_adverse_side_conflict_requires_client_roles':len(real_clients)>=2,
          'same_parties_across_dockets_not_by_itself_conflict':True,
          'request_to_claimant':'调取执业证、四审级各次授权与律所指派函、业务登记、冲突审查、委托变更与送达交接，按事件时序审查各人各所履职',
          'criminal_or_firm_fault_not_inferred_from_continuity':True,
          'original_event_liability_paths_not_borrowed':True})
    return {'candidate_count':len(candidates),'review_candidates':candidates,
       'every_repeat_identity_under_original_evidence_review':True,
       'no_automatic_identity_or_conflict_finding':True}


def _dossier_reverse_gate(case:dict,manifest:dict,result:dict)->dict:
    """A pass must mean every generated source action survived the real controller.

    This is not a content-comprehension score: untouched evidentiary material
    remains visibly unmapped to human events until its actual role is verified.
    """
    required={(str(x['case_id']),str(x['record_id'])) for x in manifest.get('mapped_record_ids') or []}
    action_rows=(result.get('origin_master_action_ledger') or {}).get('actions') or []
    observed={(str(x.get('case_id') or ''), str(x.get('record_id') or '')) for x in action_rows
              if x.get('source_field')=='original_procedure_records' and x.get('record_id')}
    missing=sorted(rid for cid,rid in required-observed)
    # A present source without a verified personal author is a provenance gap,
    # not an absent source action. Never use mere substring ID matching.
    parties=(result.get('role_duty_obligation_audit') or {}).get('roles') or []
    found={str(r.get('actor_id') or ''):r for r in parties}
    def firm_key(x):
        return re.sub(r'\s+','',re.sub(r'^\d+[-－_、.]*','',str(x or '')))
    absent_attorneys=[]
    for appearance in manifest.get('lawyer_appearances') or []:
        actor=appearance['case_id']+'::'+appearance['actor_local_id']
        firm=appearance['firm']
        role=found.get(actor) or {}
        candidate_firms=[str(x.get('name') or '') for x in role.get('law_firm_identity_candidates') or []]
        if role.get('institution'):candidate_firms.append(str(role['institution']))
        if not any(firm_key(firm)==firm_key(o) for o in candidate_firms):
            absent_attorneys.append({'actor_id':actor,'source_ref':appearance['source_ref'],'firm':firm})
    stages=result.get('strategy_six_questions',{}).get('procedural_instance_and_related_case_inheritance') or []
    observed_links={(str(x.get('from_case_id')),str(x.get('to_case_id'))) for x in stages}
    missing_stages=[]
    for member in (case.get('case_family') or {}).get('cases') or []:
        if not isinstance(member,dict):continue
        parent=member.get('parent_case_id')
        if parent and (str(parent),str(member.get('case_id'))) not in observed_links:
            missing_stages.append({'from_case_id':str(parent),'to_case_id':str(member.get('case_id'))})
    status='SOURCE_ACTION_AND_ROLE_STAGE_COVERAGE_PASSED' if not (missing or absent_attorneys or missing_stages) else 'INCOMPLETE_DO_NOT_CLAIM_FULL_DOSSIER'
    scoped=manifest.get('source_scope') or {}
    scoped=manifest.get('source_scope') or {}
    report_scope=result.get('documentary_origin_scope')
    if report_scope is not None and report_scope!=scoped:
        raise AssertionError('FULL_DOSSIER_ROOT_SCOPE_CHANGED_AFTER_FACT_NETWORK')
    classified=manifest.get('original_material_scope_classification') or {}
    root_report=result.get('original_material_scope_classification')
    if root_report is not None and root_report!=classified:
        raise AssertionError('CORE0_SUPPLIED_MATERIAL_CLASSIFICATION_CHANGED_AFTER_ROOT')
    original_ids=list(classified.get('all_user_provided_material_ids_in_intake_order') or [])
    ledger_ids=[str(row.get('doc_id') or '') for row in manifest.get('source_documents') or []]
    if original_ids!=ledger_ids or len(set(original_ids))!=len(original_ids):
        raise AssertionError('CORE0_SUPPLIED_SOURCE_DROPPED_FROM_MANIFEST')
    intake_hashes={r['doc_id']:r.get('content_sha256') for r in classified.get('source_input_paths') or []}
    for row in manifest.get('source_documents') or []:
        if row.get('content_sha256')!=intake_hashes.get(row['doc_id']):
            raise AssertionError('CORE0_SUPPLIED_SOURCE_BYTES_CHANGED_AFTER_REGISTRATION')
    review={'status':status,
      'audited_source_scope':deepcopy(scoped),
      'all_supplied_material_ids_preserved':original_ids,
      'all_supplied_material_count':len(original_ids),
      'original_material_scope_classification':deepcopy(classified),
      'unread_user_material_ids_preserved':list(classified.get('unread_ids') or []),
      'linked_two_instance_scope_verified':bool(scoped.get('linked_two_instance_complete')),
      'case_volume_instance_family_axes':deepcopy(scoped.get('case_volume_instance_family_axes') or {}),
      'first_instance_original_ids':list(scoped.get('verified_complete_first_instance_case_ids') or []),
      'second_instance_original_ids':list(scoped.get('verified_complete_second_instance_case_ids') or []),
      'expected_original_document_events':len(required),
      'delivered_original_document_events':len(required)-len(missing),
      'missing_source_record_ids':missing,
      'undelivered_reported_attorney_firm_duties':absent_attorneys,
      'missing_stage_inheritance_links':missing_stages,
      'nonprocedural_unmapped_source_ids':list(manifest.get('unmapped_source_ids') or []),
      'full_text_source_count':manifest.get('source_count',0),
      'full_text_read_count':manifest.get('read_count',0),
      'all_origins_proved_true':False,
      'unmapped_sources_cannot_be_described_as_no_anomalies':True}
    if case.get('full_dossier_strict') and status!='SOURCE_ACTION_AND_ROLE_STAGE_COVERAGE_PASSED':
        raise AssertionError('FULL_DOSSIER_REVERSE_COVERAGE_GAP:'+json.dumps(review,ensure_ascii=False))
    return review



def _verified_original_binary_source(row:dict)->bool:
    """Fail-closed: claimed full pages do not authenticate an original document.

    A local original PDF/plain-text file must have a caller-supplied independent
    SHA-256 and the parsed text must match the separately pinned text digest.
    A URL, a self-reported `read_all_text` flag or a summary does not satisfy this.
    """
    import os,subprocess
    locator=str(row.get('original_asset_locator') or '')
    sha=str(row.get('original_binary_sha256') or '').lower()
    text_sha=str(row.get('original_extracted_text_sha256') or '').lower()
    if not re.fullmatch(r'[0-9a-f]{64}',sha) or not re.fullmatch(r'[0-9a-f]{64}',text_sha):return False
    if not locator or '://' in locator:return False
    path=Path(locator)
    if not path.is_file() or path.stat().st_size>100_000_000:return False
    digest=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):digest.update(chunk)
    if digest.hexdigest()!=sha:return False
    if path.suffix.lower()=='.pdf':
        try:
            extracted=subprocess.check_output(['pdftotext','-layout',str(path),'-'],timeout=15)
        except (OSError,subprocess.SubprocessError):return False
    elif path.suffix.lower() in ('.txt','.md','.json'):
        extracted=path.read_bytes()
    else:return False
    return hashlib.sha256(extracted).hexdigest()==text_sha and row.get('content_sha256')==text_sha


def audit_evidence_to_terminal(manifest:dict,result:dict)->dict:
    """No fact may be promoted simply because a document or a liability route exists.

    Audit each supplied carrier independently of human-action projections. A published
    case digest is a *traceable public derivative*, not certified original evidence.
    Stage completion means trace construction only; judicial findings are independent.
    """
    sources=manifest.get('source_documents') or []
    actions=(result.get('origin_master_action_ledger') or {}).get('actions') or []
    one=(result.get('legal_authority_universe') or {}).get('signed_origin_derivation') or {}
    two=(result.get('legal_authority_universe') or {}).get('second_layer_derivation') or {}
    ones={str(r.get('action_id')) for r in one.get('branch_rows') or []}
    twos={str(r.get('source_action_id')) for r in two.get('second_layer_rows') or []}
    liability=result.get('responsibility_ledger') or []
    expected_domains=set(DOMAINS)
    expected_stages=set(STAGES)
    native_unmapped=set(map(str,manifest.get('unmapped_source_ids') or []))
    source_rows=[]
    for doc in sources:
        doc_id=str(doc.get('doc_id') or '')
        source_root=str(doc.get('source_root') or '')
        attached=[a for a in actions if doc_id in [str(v) for v in a.get('evidence_refs') or []]
                     or source_root and source_root==str(a.get('source_root') or '')]
        action_ids=[str(a['action_id']) for a in attached]
        all_actions_conducted=True
        for a in attached:
            aid=str(a['action_id'])
            routes=[r for r in liability if str(r.get('event_id'))==aid]
            if aid not in ones or aid not in twos or {r.get('domain') for r in routes}!=expected_domains:
                all_actions_conducted=False;break
            for r in routes:
                if set((r.get('trace') or {})) !=expected_stages:
                    all_actions_conducted=False;break
                for stage in (r.get('trace') or {}).values():
                    if (stage.get('signed_origin_source_record_digest') != a.get('source_record_digest')
                         or stage.get('signed_origin_source_root') != a.get('source_root')
                         or stage.get('signed_origin_actor_ids') != a.get('actor_ids')):
                        all_actions_conducted=False;break
        # Text read and primary-evidence authenticity are separate from existence of a title.
        binary_verified=_verified_original_binary_source(doc)
        original_complete=(doc.get('full_source_pages_verified') is True and
                           doc.get('read_all_text') is True and binary_verified)
        auto_derived=doc_id not in native_unmapped
        status=('ORIGINAL_PROVENANCE_AND_FULL_CONDUCTION_VERIFIED'
                if original_complete and auto_derived and bool(action_ids) and all_actions_conducted
                else 'PUBLISHED_OR_PARTIAL_SOURCE_INQUIRY_OPEN')
        source_rows.append({'document_id':doc_id,'original_content_sha256':doc.get('content_sha256'),
            'source_root':source_root,'readable_source_excerpt':bool(doc.get('extracted_text_available')),
            'complete_original_text_verified':original_complete,
            'original_binary_and_text_sha256_matched':binary_verified,
            'native_event_extraction_verified':auto_derived,
            'linked_action_ids':action_ids,'linked_action_stages_verified':bool(action_ids) and all_actions_conducted,
            'no_liability_or_merits_inferred_from_source_presence':True,'status':status})
    all_full=bool(source_rows) and all(r['status']=='ORIGINAL_PROVENANCE_AND_FULL_CONDUCTION_VERIFIED' for r in source_rows)
    return {'status':'FULL_ORIGINAL_EVIDENCE_TO_TERMINAL_VERIFIED' if all_full else 'SOURCE_TO_TERMINAL_GAPS_RETAINED',
        'source_count':len(source_rows),'fully_authenticated_and_conducted_count':sum(r['status']=='ORIGINAL_PROVENANCE_AND_FULL_CONDUCTION_VERIFIED' for r in source_rows),
        'carriers':source_rows,'all_original_sources_completed':all_full,
        'derivative_public_judgments_do_not_equal_underlying_original_exhibits':True,
        'unknown_actors_do_not_acquire_imputed_criminal_or_unit_liability':True,
        'gaps_require_source_or_actor_verification_not_silent_drop':True}

# Terminal order is SUBSTANTIVE, not a police-style collection itinerary.
# This is a projection of the SAME authoritative zero-root, signed-law, and
# liability networks, NOT a replacement source ledger or new merits provider.
SUBSTANTIVE_TERMINAL_ORDER = ('EXPOSED_PROHIBITION_LIABILITY',
    'ALL_ACTOR_CRIMINAL_ELEMENTS', 'CLAIMANT_RELIEF_STRUCTURAL_LEVERAGE')


def _terminal_procedural_leverage(case: dict) -> list[dict]:
    """Procedure-specific burden allocation, not a universal compensation presumption."""
    case_type=str(case.get('case_type') or '')
    role=' '.join(str(case.get(k) or '') for k in
        ('procedural_identity','proceeding_type','national_compensation_stage','case_stage'))
    out=[]
    if ('行政' in case_type and '诉讼' in case_type) or 'ADMINISTRATIVE_LITIGATION' in role:
        out.append({'rule_id':'ADMIN_ACTION_ART34',
            'applicable_only_if':'行政诉讼中对被诉行政行为合法性的审查',
            'burden_holder':'被告行政机关',
            'duty':'对被诉行政行为提供证据及所依据的规范性文件',
            'source':'行政诉讼法第34条、第37条',
            'official_source':'https://www.samr.gov.cn/zw/zfxxgk/fdzdgknr/bgt/art/2025/art_ba3b20d736d14aeeb1ace665f0f51a21.html',
            'leverage':'要求法院依法审查被告举证及逾期举证的法定后果，按现有记录提出具体争点',
            'not_claiming_all_damage_elements_shift':True})
        if '赔偿' in case_type or '赔偿' in role:
            out.append({'rule_id':'ADMIN_DAMAGES_ART38',
                'applicable_only_if':'行政赔偿或行政补偿诉讼中的损害事实',
                'burden_holder':'通常为原告；因被告原因不能举证时依法由被告承担',
                'duty':'损害及原因须按行政诉讼法第38条分别核对',
                'source':'行政诉讼法第38条',
                'official_source':'https://www.samr.gov.cn/zw/zfxxgk/fdzdgknr/bgt/art/2025/art_ba3b20d736d14aeeb1ace665f0f51a21.html',
                'leverage':'不将行为合法性举证责任错误扩展到全部损害、数额及因果',
                'not_claiming_all_damage_elements_shift':True})
    if '赔偿委员会' in role or 'COMPENSATION_COMMITTEE' in role:
        out.append({'rule_id':'STATE_COMP_COMMITTEE_LAWFULNESS',
            'applicable_only_if':'人民法院赔偿委员会审理国家赔偿案件',
            'burden_holder':'赔偿义务机关',
            'duty':'对其职权行为合法性及法定抗辩承担相应举证责任',
            'source':'最高法赔偿委员会审理国家赔偿案件程序规定第13条；赔偿委员会质证程序规定第6至7条',
            'official_source':'https://www.court.gov.cn/zixun/xiangqing/2396.html',
            'leverage':'围绕已暴露职权行为、合法性证据及其法定免责抗辩组织请求，不以自行取得副卷为前置',
            'not_claiming_all_damage_elements_shift':True})
    return out


def build_claimant_terminal_delivery(case: dict, result: dict) -> dict:
    """Mandatory three-tier claimant deliverable built from 0-root existing providers.

    Preserve all people/actions and their exact paths. Exposed conduct is NOT a
    final violation, a recorded passage is NOT adjudicated criminal sufficiency.
    """
    master=result['origin_master_action_ledger']
    acts=list(master['actions'])
    law=result['legal_authority_universe']
    signed={x['action_id']:x for x in law['signed_origin_derivation']['branch_rows']}
    grades={x['action_id']:x for x in result['zero_origin_legal_and_six_route_conduction']['actions']}
    routes={x['path_id']:x for x in result['responsibility_ledger']}
    for x in acts:
        aid=x['action_id']
        if aid not in signed or aid not in grades:
            raise AssertionError('SUBSTANTIVE_T1_MISSING_ZERO_OR_SIGNED_ACT:'+aid)
    reviews={aid:[] for aid in signed}
    role_norms=defaultdict(list)
    for binding in result['strategy_six_questions'].get('norm_to_claimant_actions') or []:
        aid=str(binding.get('event_id') or '')
        if aid not in signed:
            raise AssertionError('SUBSTANTIVE_ROLE_NORM_UNBOUND_FROM_ZERO')
        role_norms[aid].append({
            'actor_id':binding.get('actor_id'),
            'event_id':aid,
            'official_norm_candidates':deepcopy(binding.get('law_routes') or []),
            'role_and_prohibition_operators':list(binding.get('role_precondition_operator_ids') or []),
            'claimant_action':binding.get('claimant_action'),
            'target_candidate':binding.get('target'),
            'document_candidate':binding.get('instrument'),
            'case_specific_prohibition_or_duty_not_adjudicated':True})
    for row in law['per_event_candidates']:
        aid=row['action_id']
        if aid not in reviews:raise AssertionError('SUBSTANTIVE_FOREIGN_LAW_ACT')
        reviews[aid].append(row)
    stage1=[]
    for a in acts:
        aid=a['action_id'];grade=grades[aid];sign=signed[aid]
        # Statute-first and fact-specific: dormant hypotheses are not presented
        # as an already exposed offense or prohibitory norm.
        matched=[r for r in reviews[aid] if r.get('fact_supported_route_activation')]
        normed=[]
        for r in matched:
            normed.append({'norm_route':r['candidate_route'],
                'law_article':r['law_article_zh'],
                'legal_source_url':r['official_source_url'],
                'law_version_state':r['source_version_status'],
                'responsibility_domain':r['primary_domain'],
                'lawful_counter_explanation':r['lawful_alternative_to_test'],
                'known_fact_facets':list(r['fact_facets']),
                'candidate_relief':r['procedure']['favorable_effect'],
                'requested_route':r['procedure']['request'],
                'competent_authority_candidate':r['procedure']['recipient'],
                'element_gap':list(r['elements_to_verify']),
                'same_actor_exact_route_ids':list(r['primary_event_liability_path_ids']),
                'not_judicially_established':True})
        if not normed and (sign.get('normative_breach_allegation') or grade['legal_grade']==-1):
            # Keep the prohibited-conduct allegation and legal inquiry OPEN,
            # but do not invent an exact statutory fit from the accusation.
            normed.append({'norm_route':'PROHIBITION_TO_IDENTIFY',
                'law_article':(grade['legal_basis'] or {}).get('norm_article'),
                'legal_source_url':(grade['legal_basis'] or {}).get('official_norm_source'),
                'law_version_state':(grade['legal_basis'] or {}).get('effective_version') or 'SPECIFIC_OFFICIAL_NORM_PENDING',
                'responsibility_domain':'MULTI_DOMAIN_REVIEW',
                'lawful_counter_explanation':'原始事实及具体禁止规范适用仍待核',
                'known_fact_facets':[], 'candidate_relief':'禁止性行为依法归责与救济待逐条确定',
                'requested_route':'按已暴露原始行为和职责先核禁止规范及救济',
                'competent_authority_candidate':'依程序身份与法定职权核定',
                'element_gap':[],
                'same_actor_exact_route_ids':sorted(pid for z in a['responsibility_exact_path_ids_by_domain'].values() for pid in z),
                'not_judicially_established':True})
        liability_effects=[]
        for domain,route_ids in a['responsibility_exact_path_ids_by_domain'].items():
            for pid in route_ids:
                row=routes[pid]
                liability_effects.append({'path_id':pid,'domain':domain,
                    'route':row['route'],
                    'current_state':row['state'],
                    'candidate_legal_effect':deepcopy(row.get('legal_effect')),
                    'claimant_execution_state':deepcopy(row.get('strategy_action')),
                    'claim_is_not_auto_proved_by_domain':True})
        stage1.append({'action_id':aid,'case_id':a['case_id'],
            'occurred_at':a.get('occurred_at'),'actor_ids':list(a['actor_ids']),
            'original_behavior':a['original_human_context'],
            'original_source_root':a.get('source_root'),
            'source_record_digest':a.get('source_record_digest'),
            'evidence_refs':list(a.get('evidence_refs') or []),
            'prohibition_signal':bool(sign['normative_breach_allegation']),
            'verified_law_grade_input':grade['legal_grade'],
            'normative_fit_candidates':normed,
            'professional_and_public_duty_article_candidates':deepcopy(role_norms.get(aid,[])),
            'three_responsibility_paths':deepcopy(a['responsibility_exact_path_ids_by_domain']),
            'candidate_liability_effects':liability_effects,
            'status':'EXPOSED_CONDUCT_STATUTORY_REVIEW' if normed else 'ORIGINAL_ACT_PRESERVED_NO_REGISTERED_FACT_SPECIFIC_PROHIBITION',
            'not_a_legal_finding':True})
    # All zero-root actors, including roles with no attributed action, remain in scope.
    participants=[x['actor_id'] for x in result['all_participant_actor_root']['participants']]
    people=sorted(set(participants)|{pid for a in acts for pid in a['actor_ids']})
    hypo_by_act=defaultdict(list)
    for h in law['per_event_offense_hypotheses']:
        if h['source_action_id'] not in signed:raise AssertionError('SUBSTANTIVE_CRIME_SOURCE_NOT_IN_ZERO')
        hypo_by_act[h['source_action_id']].append(h)
    stage2=[];unattributed=[]
    for pid in people+[None]:
        related=[a for a in acts if (not a['actor_ids'] if pid is None else pid in a['actor_ids'])]
        if pid is None and not related:continue
        relevant=[];dormant=[]
        for a in related:
            for h in hypo_by_act[a['action_id']]:
                supported=[];missing=[];unmapped=[]
                for el in h['elements_and_case_evidence']:
                    # An excerpt from another case without mapped actor/action
                    # is only an inquiry lead, not a satisfied element.
                    passages=[x for x in el['recorded_evidence_passages']
                              if x.get('linked_to_original_action_reference')]
                    item={'element':el['element'],
                          'recorded_original_passages':passages,
                          'evidentiary_status':'RECORDED_SOURCE_ANCHOR_NOT_YET_LEGALLY_PROVED' if passages
                             else 'UNPROVED_CONSTITUENT_ELEMENT',
                          'source_gaps':el['unproved_element_facts'],
                          'contrary_evidence_review':el['contrary_evidence_and_alternative_explanations']}
                    if passages:supported.append(item)
                    else:missing.append(item)
                    unmapped.extend(el['unmapped_original_behavior_leads'])
                item={'hypothesis_id':h['hypothesis_id'],
                    'source_action_id':a['action_id'], 'possible_offense':h['possible_offense'],
                    'law_article':h['law_article_zh'],
                    'law_version':h['law_version'],
                    'known_or_recorded_element_leads':supported,
                    'unproved_entry_elements':missing,
                    'all_entry_elements_count':len(h['elements_and_case_evidence']),
                    'linked_case_behavior_only':h['suspicion_basis']['other_actions_context_only'],
                    'unassigned_evidence_leads_not_imputed_to_actor':unmapped,
                    'source_evidence_refs':h['suspicion_basis']['source_evidence_refs'],
                    'source_signal_priority':h['source_signal_priority'],
                    'legal_and_criminal_intent_not_concluded':True,
                    'competent_actor_exact_criminal_routes':list(a['responsibility_exact_path_ids_by_domain']['PERSONAL_CRIMINAL'])}
                if h['source_signal_priority']=='ELEMENT_BASED_REVIEW_NO_KEYWORD':dormant.append(item)
                else:relevant.append(item)
        target=unattributed if pid is None else stage2
        target.append({'actor_id':pid,
            'original_action_ids':[a['action_id'] for a in related],
            'fact_signal_crime_hypotheses':relevant,
            'element_review_only_registry_hypotheses':dormant,
            'all_offense_hypotheses_checked':len(relevant)+len(dormant),
            'unattributed_actor_status': ('ORIGINAL_ACTION_PRESENT_OPERATOR_UNIDENTIFIED_NO_GUILT_INFERENCE' if pid is None else
                'NO_ATTRIBUTED_BEHAVIOR_NO_GUILT_INFERENCE' if not related else 'ACTOR_LINKED_TO_ZERO_ORIGINAL_ACTIONS'),
            'no_conspiracy_or_personal_guilt_inherited_from_organization':True})
    # Real-world leverage precedes supplemental discovery. No instruction to
    # force opponents to expose incriminating files; no police investigative plan.
    burden=_terminal_procedural_leverage(case)
    actions_by_id={a['action_id']:a for a in acts}
    programs=[]
    for row in law['per_event_candidates']:
        a=actions_by_id[row['action_id']]
        programs.append({'source_action_id':row['action_id'],
            'actor_ids':list(a['actor_ids']),
            'statutory_route':row['candidate_route'],
            'legal_basis':row['law_article_zh'],
            'responsibility_domain':row['primary_domain'],
            'claimant_favorable_effect':row['procedure']['favorable_effect'],
            'claimant_request':row['procedure']['request'],
            'competent_target_candidate':row['procedure']['recipient'],
            'original_evidence_refs':list(row['evidence_refs']),
            'source_version_state':row['source_version_status'],
            'source_status':'LEGAL_AND_FACT_ELEMENTS_PENDING_ORIGINAL_VERIFICATION',
            'recorded_fact_activation_signal':bool(row.get('fact_supported_route_activation')),
            'recorded_normative_breach_allegation':bool(signed[row['action_id']]['normative_breach_allegation']),
            'event_exact_liability_paths':list(row['primary_event_liability_path_ids']),
            'not_an_external_filing':True})
    existing=result['strategy_six_questions']
    right_actions=[deepcopy(x) for x in existing['action_owner_target_document_deadline_status']]
    other_routes=[deepcopy(x) for x in result['zero_origin_legal_and_six_route_conduction']['six_route_programs']]
    stage3={'law_burden_and_authority_leverage':burden,
        'exposed_behavior_connected_relief':programs,
        'every_existing_path_action_right_preserved':right_actions,
        'other_six_conditional_review_ports_not_six_punishments':other_routes,
        'structural_pressure_candidates':_USER_DECISION.structural_review_choices(),
        'supplementary_collection_only':{
            'role':'OPTIONAL_NONBLOCKING_EVIDENCE_COLLECTION',
            'optional_collection_does_not_choose_or_cancel_other_paths':True,
            'examples':['副卷或内部档案调阅依法有权时可选','对方自行提供不利证据不得作为其他救济路径成立前提'],
            'never_a_police_guide':True},
        'recorded_action_vs_actual_filing_separate':True}
    result0={'contract_version':'CLAIMANT_SUBSTANTIVE_DELIVERY_V2',
        'protected_goal':str(case.get('claim') or case.get('goal') or ''),
        'priority_order':list(SUBSTANTIVE_TERMINAL_ORDER),
        'section_order_is_display_not_user_route_priority':True,
        'tier1_exposed_prohibited_conduct_and_liability':stage1,
        'tier2_all_actor_offense_and_entry_elements':stage2,
        'tier3_claimant_relief_and_structural_procedure':stage3,
        'full_zero_root_actor_ids':people,
        'full_zero_root_action_ids':[a['action_id'] for a in acts],
        'all_source_hypotheses_count':len(law['per_event_offense_hypotheses']),
        'investigation_guide_is_invalid_delivery':True,
        'legal_finding_and_filing_not_claimed':True,
        'gaps_do_not_cancel_exposed_rights':True}
    if unattributed:result0['unattributed_source_action_hypotheses']=unattributed
    validate_claimant_terminal_delivery(case,result,result0, _provisional=True)
    return result0


def validate_claimant_terminal_delivery(case:dict, result:dict, terminal:dict, *, _provisional=False) -> None:
    """Rebuild the complete input and limited scope before accepting partial delivery."""
    scope=result.get('machine_calculation_scope')
    if not _provisional and result.get('source_only_navigation'):
        expected=run_unified_case(case)
        if (not _XIANTIAN._exact_replay(expected,result)
                or not _XIANTIAN._exact_replay(terminal,result.get('claimant_terminal_delivery'))
                or result['origin_master_action_ledger']['actions'] or result['responsibility_ledger']):
            raise AssertionError('MACHINE_SCOPE_SOURCE_ONLY_NAVIGATION_CHANGED')
        return
    if not _provisional and (scope is not None or terminal.get('machine_calculation_scope') is not None):
        with _MACHINE_CONTEXT._RAW.extraction_epoch():
            registered=_candidate_machine_scope(case)
            if (registered[3] is None or not _XIANTIAN._exact_replay(registered[3],scope)
                    or not _XIANTIAN._exact_replay(terminal.get('machine_calculation_scope'),scope)):
                raise AssertionError('MACHINE_SCOPE_FULL_OR_CALCULATION_LOCK_CHANGED')
            scoped,_=_dossier_prepare(case,allow_blocked_delivery=True,_registered=registered)
            return _validate_claimant_terminal_delivery(scoped,result,terminal,_provisional=False)
    return _validate_claimant_terminal_delivery(case,result,terminal,_provisional=_provisional)


def _validate_claimant_terminal_delivery(case:dict, result:dict, terminal:dict, *, _provisional=False) -> None:
    """Failure injection must block dropping actors, elements, paths or tier ordering."""
    if tuple(terminal.get('priority_order') or [])!=SUBSTANTIVE_TERMINAL_ORDER:
        raise AssertionError('TERMINAL_INVALID_DELIVERY_ORDER')
    actions=result['origin_master_action_ledger']['actions']
    if ([r['action_id'] for r in terminal['tier1_exposed_prohibited_conduct_and_liability']]
            != [a['action_id'] for a in actions]):
        raise AssertionError('TERMINAL_PROHIBITED_CONDUCT_ACTION_LOST')
    actor_ids=sorted({r['actor_id'] for r in result['all_participant_actor_root']['participants']}
       |{v for a in actions for v in a['actor_ids']})
    stage2=terminal['tier2_all_actor_offense_and_entry_elements']
    if sorted(r['actor_id'] for r in stage2)!=actor_ids:
        raise AssertionError('TERMINAL_ALL_ACTOR_CRIMINAL_REVIEW_LOST')
    law=result['legal_authority_universe']
    wanted={h['hypothesis_id'] for h in law['per_event_offense_hypotheses']}
    unresolved=terminal.get('unattributed_source_action_hypotheses') or []
    unassigned_ids={a['action_id'] for a in actions if not a['actor_ids']}
    if ((len(unresolved)!=1 if unassigned_ids else bool(unresolved)) or
        any(row.get('actor_id') is not None or
            set(row['original_action_ids'])!=unassigned_ids or
            row.get('unattributed_actor_status')!='ORIGINAL_ACTION_PRESENT_OPERATOR_UNIDENTIFIED_NO_GUILT_INFERENCE'
            for row in unresolved)):
        raise AssertionError('TERMINAL_UNIDENTIFIED_ACTIONS_LOST_OR_ASSIGNED')
    hypothesis_action={h['hypothesis_id']:h['source_action_id'] for h in law['per_event_offense_hypotheses']}
    unknown_hypotheses={h['hypothesis_id'] for row in unresolved for h in
          row['fact_signal_crime_hypotheses']+row['element_review_only_registry_hypotheses']}
    if unknown_hypotheses!={i for i,a in hypothesis_action.items() if a in unassigned_ids}:
        raise AssertionError('TERMINAL_UNIDENTIFIED_HYPOTHESES_LOST_OR_MISASSIGNED')
    attributed_seen={h['hypothesis_id'] for a in stage2 for h in
           a['fact_signal_crime_hypotheses']+a['element_review_only_registry_hypotheses']}
    if attributed_seen & unknown_hypotheses:
        raise AssertionError('TERMINAL_UNIDENTIFIED_HYPOTHESES_ASSIGNED_TO_ACTOR')
    seen=attributed_seen|unknown_hypotheses
    if wanted!=seen or terminal['all_source_hypotheses_count']!=len(law['per_event_offense_hypotheses']):
        raise AssertionError('TERMINAL_OFFENSE_OR_ENTRANCE_ELEMENTS_LOST')
    for a in actions:
        final=next(x for x in terminal['tier1_exposed_prohibited_conduct_and_liability'] if x['action_id']==a['action_id'])
        if final['three_responsibility_paths'] != a['responsibility_exact_path_ids_by_domain']:
            raise AssertionError('TERMINAL_THREE_DOMAIN_RESPONSIBILITY_LOST')
        source_bindings=[x for x in result['strategy_six_questions'].get('norm_to_claimant_actions') or []
                         if x.get('event_id')==a['action_id']]
        actual_bindings=final['professional_and_public_duty_article_candidates']
        if [x['official_norm_candidates'] for x in actual_bindings]!=[x.get('law_routes') or [] for x in source_bindings]:
            raise AssertionError('TERMINAL_ROLE_PROHIBITION_NORM_LOST')
        wanted_routes=sorted(pid for x in a['responsibility_exact_path_ids_by_domain'].values() for pid in x)
        actual_effects={r['path_id']:r for r in final['candidate_liability_effects']}
        if sorted(actual_effects)!=wanted_routes or len(actual_effects)!=len(final['candidate_liability_effects']):
            raise AssertionError('TERMINAL_KNOWN_LIABILITY_EFFECT_DISAPPEARED')
        for pid,r in actual_effects.items():
            original=next(x for x in result['responsibility_ledger'] if x['path_id']==pid)
            if r['candidate_legal_effect']!=original.get('legal_effect'):
                raise AssertionError('TERMINAL_LIABILITY_EFFECT_CHANGED')
        for d,ids in final['three_responsibility_paths'].items():
            if not ids or any(pid not in {r['path_id'] for r in result['responsibility_ledger']} for pid in ids):
                raise AssertionError('TERMINAL_RESPONSIBILITY_IDS_ORPHANED:'+d)
    source_hypotheses={h['hypothesis_id']:h for h in law['per_event_offense_hypotheses']}
    for a in stage2:
        for h in a['fact_signal_crime_hypotheses']+a['element_review_only_registry_hypotheses']:
            ref=source_hypotheses[h['hypothesis_id']]
            if h['source_action_id']!=ref['source_action_id'] or h['possible_offense']!=ref['possible_offense'] or h['law_article']!=ref['law_article_zh']:
                raise AssertionError('TERMINAL_CRIMINAL_LAW_OR_ACTOR_BINDING_CHANGED')
            source_elements=[x['element'] for x in ref['elements_and_case_evidence']]
            actual_elements=[x['element'] for x in h['known_or_recorded_element_leads']+h['unproved_entry_elements']]
            if (h['all_entry_elements_count']!=len(source_elements) or
                sorted(actual_elements)!=sorted(source_elements)):
                raise AssertionError('TERMINAL_OFFENSE_ELEMENT_GAP_HIDDEN')
            for item in h['known_or_recorded_element_leads']:
                ref_element=next(e for e in ref['elements_and_case_evidence'] if e['element']==item['element'])
                valid=[z for z in ref_element['recorded_evidence_passages'] if z.get('linked_to_original_action_reference')]
                if not valid or item['recorded_original_passages']!=valid:
                    raise AssertionError('TERMINAL_INVENTED_SATISFIED_ELEMENT')
            for item in h['unproved_entry_elements']:
                if item['recorded_original_passages']:
                    raise AssertionError('TERMINAL_INVENTED_ELEMENT_EVIDENCE')
    # Recompute the first-tier statute bindings instead of trusting a count.
    reviews=result['legal_authority_universe']['per_event_candidates']
    by_act=defaultdict(list)
    for row in reviews:
        if row.get('fact_supported_route_activation'):
            by_act[row['action_id']].append(row['candidate_route'])
    for row in terminal['tier1_exposed_prohibited_conduct_and_liability']:
        actual=[z['norm_route'] for z in row['normative_fit_candidates'] if z['norm_route']!='PROHIBITION_TO_IDENTIFY']
        if sorted(actual)!=sorted(by_act[row['action_id']]):
            raise AssertionError('TERMINAL_EXPOSED_PROHIBITED_ARTICLE_DROPPED_OR_ADDED')
        original_signed=next(x for x in law['signed_origin_derivation']['branch_rows'] if x['action_id']==row['action_id'])
        original_grade=next(x for x in result['zero_origin_legal_and_six_route_conduction']['actions'] if x['action_id']==row['action_id'])
        if (row['prohibition_signal']!=original_signed['normative_breach_allegation'] or
                row['verified_law_grade_input']!=original_grade['legal_grade']):
            raise AssertionError('TERMINAL_EXPOSED_PROHIBITION_SIGNAL_TAMPERED')
        if (row['prohibition_signal'] or row['verified_law_grade_input']==-1) and not row['normative_fit_candidates']:
            raise AssertionError('TERMINAL_EXPOSED_PROHIBITION_CANDIDATE_ERASED')
    stage3=terminal['tier3_claimant_relief_and_structural_procedure']
    if stage3['law_burden_and_authority_leverage']!=_terminal_procedural_leverage(case):
        raise AssertionError('TERMINAL_WRONG_PROCEDURAL_PROOF_BURDEN')
    wanted_candidates=[(r['action_id'],r['candidate_route']) for r in result['legal_authority_universe']['per_event_candidates']]
    exposed_candidates=[(r['source_action_id'],r['statutory_route']) for r in stage3['exposed_behavior_connected_relief']]
    if exposed_candidates!=wanted_candidates:
        raise AssertionError('TERMINAL_CONDITIONAL_REMEDY_BRANCH_DROPPED')
    if stage3.get('structural_pressure_candidates')!=_USER_DECISION.structural_review_choices():
        raise AssertionError('TERMINAL_STRUCTURAL_PATH_CHOICE_CHANGED')
    if ({r.get('path_id') for r in stage3['every_existing_path_action_right_preserved'] if r.get('path_id')} !=
        {r['path_id'] for r in result['responsibility_ledger']}):
        raise AssertionError('TERMINAL_REMEDY_PATH_MISSING')
    if stage3['supplementary_collection_only']['role']!='OPTIONAL_NONBLOCKING_EVIDENCE_COLLECTION':
        raise AssertionError('TERMINAL_POLICE_COLLECTION_GUIDE_INVALID')
    if not terminal['investigation_guide_is_invalid_delivery']:
        raise AssertionError('TERMINAL_POLICE_COLLECTION_GUIDE_INVALID')
    # This is the same public terminal verifier used before release. Earlier
    # construction has not attached the final provider reference; completed
    # deliveries must pass both the original proof and the user-only decision gate.
    if not _provisional:
        m=case.get('_machine_context_corpus')
        if not m:
            # The original public validator is also callable with the un-normalized
            # original user case. Re-register without searching before checking.
            source=deepcopy(case);intake=_register_all_supplied_materials(source)
            m=_MACHINE_CONTEXT.build(source['documents'],intake,source.get('dossier_acquisition_records'))
            _MACHINE_CONTEXT.verify(m,source['documents'],intake,source.get('dossier_acquisition_records'))
        else:
            _MACHINE_CONTEXT.verify(m,case['documents'],case.get('_machine_context_input_registry'),case.get('dossier_acquisition_records'))
        # Some legacy direct tests inject a case without the original fields;
        # in that case the final authoritative index must still match the result
        # and each original source/hash, not merely a status flag.
        if terminal.get('machine_context_intake')!=result.get('machine_context_intake') or not terminal['machine_context_intake']['search_open']:
            raise AssertionError('MACHINE_CONTEXT_TERMINAL_COVERAGE_CHANGED_OR_BLOCKED')
        if m!=result['machine_context_intake']:raise AssertionError('MACHINE_CONTEXT_SOURCE_OR_STRUCTURE_TAMPERED')
        verified_case=case if case.get('_machine_context_corpus') else {**source,'_machine_context_corpus':m,'_machine_context_input_registry':intake}
        session=_MACHINE_CONTEXT.session_for_case(verified_case)
        _load('authority_universe').verify_context_projection(verified_case,result,session)
        # Revalidate every dossier anchor, including rejected/quoted anchors, against the full corpus.
        visited=set()
        def verify_anchors(value):
            if isinstance(value,(dict,list)):
                marker=id(value)
                if marker in visited:return
                visited.add(marker)
            if isinstance(value,list):
                for x in value:verify_anchors(x)
            elif isinstance(value,dict):
                if value.get('context_sha256') and value.get('field_id'):
                    if not session.verify_capsule(value):raise AssertionError('MACHINE_CONTEXT_DOSSIER_ANCHOR_CHANGED')
                    return
                for x in value.values():
                    if isinstance(x,(dict,list)):verify_anchors(x)
        verify_anchors(terminal.get('dossier_archive_navigation'))
        verify_anchors(terminal.get('dossier_responsibility_navigation'))
        verify_anchors((result.get('pdf_structural_derivation') or {}).get('context_original_spans'))
        _USER_DECISION.validate(case,result,terminal)
        _CONSTITUTIONAL.validate_terminal_reverse(case,result,terminal)
        _XIANTIAN.validate(result,terminal,(('DOSSIER',_ARCHIVE_RESPONSIBILITY),('DOCKET',_DOCKET_INTAKE)),review_rules=case.get('record_review_rules'), actor_perspectives=case.get('actor_perspectives'))
        receipt=terminal.get('downstream_provider_trace')
        if not isinstance(receipt,dict) or receipt!=result.get('downstream_provider_trace'):
            raise AssertionError('DOWNSTREAM_RUNTIME_RECEIPT_MISSING_OR_CHANGED')
        # Basis validation replays provider receipts once and reuses only that pass.
        _DOWNSTREAM_BASIS.validate(result,terminal,receipt)


def _snapshot_real_world_root(result:dict)->dict:
    """Retain real-world action and source meaning, not a verbal 'facts first' flag."""
    master=result['origin_master_action_ledger']
    original=result['all_participant_actor_root']
    return deepcopy({'original_acts':original['actions'],
        'master_acts':master['actions'],
        'fact_network':master['real_world_fact_context_network'],
        'connected_human_choice_network':master['connected_human_choice_network'],
        'rights':result['rights_origin_first'],
        'action_ids_in_occurrence_order':[a['action_id'] for a in master['actions']]})


def _verify_execution_drift(result:dict, snapshot:dict, step:str, terminal:dict|None=None)->bool:
    # Re-check the full source identity, dates, actors, rights, causal edges and
    # original-text content, not just the action count, IDs or a status boolean.
    verify_core_zero(result)
    if _snapshot_real_world_root(result)!=snapshot:
        raise AssertionError('REAL_WORLD_ORIGINAL_FACT_DRIFT_AT:'+step)
    if terminal is not None:
        ids=snapshot['action_ids_in_occurrence_order']
        actual=[x['action_id'] for x in terminal['tier1_exposed_prohibited_conduct_and_liability']]
        if actual!=ids:
            raise AssertionError('REAL_WORLD_TERMINAL_ORDER_DRIFT_AT:'+step)
        canonical={str(a['action_id']):a for a in snapshot['master_acts']}
        for row in terminal['tier1_exposed_prohibited_conduct_and_liability']:
            src=canonical[str(row['action_id'])]
            fields={'case_id':'case_id','occurred_at':'occurred_at','actor_ids':'actor_ids',
                    'original_behavior':'original_human_context',
                    'original_source_root':'source_root',
                    'source_record_digest':'source_record_digest',
                    'evidence_refs':'evidence_refs',
                    'three_responsibility_paths':'responsibility_exact_path_ids_by_domain'}
            for target,origin in fields.items():
                if row.get(target)!=src.get(origin):
                    raise AssertionError('REAL_WORLD_TERMINAL_FACT_FIELD_DRIFT_AT:'+step+':'+str(row['action_id'])+':'+target)
        for row in terminal['tier2_all_actor_offense_and_entry_elements']:
            expected=[a['action_id'] for a in snapshot['master_acts'] if row['actor_id'] in a['actor_ids']]
            if row['original_action_ids']!=expected:
                raise AssertionError('REAL_WORLD_TERMINAL_ACTOR_ROUTE_DRIFT_AT:'+step)
        if terminal.get('full_zero_root_action_ids')!=ids:
            raise AssertionError('REAL_WORLD_TERMINAL_ACTIONS_DRIFT_AT:'+step)
        if 'root_to_anomaly_execution_sequence' in terminal['tier3_claimant_relief_and_structural_procedure']:
            timeline=[x['action_id'] for x in terminal['tier3_claimant_relief_and_structural_procedure']['root_to_anomaly_execution_sequence']
                      if x['phase']=='ORIGINAL_HUMAN_ACTION']
            if timeline!=ids:
                raise AssertionError('REAL_WORLD_ACTIONS_REPLACED_BY_PROCEDURE_AT:'+step)
    return True


def validate_machine_context_blocked(original_case,result):
    terminal=result.get('claimant_terminal_delivery') or {}
    source=deepcopy(original_case);registry=_register_all_supplied_materials(source)
    manifest=_MACHINE_CONTEXT.build(source['documents'],registry,source.get('dossier_acquisition_records'))
    if (_MACHINE_CONTEXT.verified_calculation_projection(source['documents'],registry,manifest,source.get('dossier_acquisition_records')) is not None or manifest['search_open'] or terminal.get('machine_context_intake')!=manifest
       or result.get('machine_context_intake')!=manifest or terminal.get('original_supplied_input_preserved')!=original_case
       or terminal.get('source_registry_and_known_gaps')!=registry
       or terminal.get('next_required_machine_inputs')!=manifest['blocked_source_details']
       or not _XIANTIAN._exact_replay(terminal.get('source_forensic_inventory'),_SOURCE_FORENSICS.inventory(manifest))
       or terminal.get('keyword_calculation_open') is not False or terminal.get('dossier_or_purpose_projection_performed') is not False
       or terminal.get('decision_owner')!='USER' or terminal.get('selected_branch_id') is not None or terminal.get('user_judgment') is not None
       or set(result)!={'claimant_terminal_delivery','machine_context_intake','full_dossier_origin_coverage','keyword_calculation_blocked_due_to_source_coverage'}):
        raise AssertionError('MACHINE_CONTEXT_BLOCKED_FALSE_RELEASE_OR_ORIGINAL_CHANGED')
    return True

def build_additional_claimant_programs(zero_origin,dynamic,derived,order):
    """Existing final assembly, now an actual traceable provider calculation.

    This is the incumbent candidate concatenation and objective PDF predecessor
    gate, not a new inference, ranking, or legal result.
    """
    if not isinstance(order,dict) or order.get('total_stages')!=13:
        raise AssertionError('missing sequential PDF child/proof gate from incumbent controller')
    programs=deepcopy(zero_origin['new_claims_for_claimant']+dynamic['new_candidates_not_listed_in_existing_ids']+
        [x for x in derived if x['claim_status']!='ALREADY_EXPRESSLY_IDENTIFIED'])
    eligible=order['fully_eligible_for_final_strategic_conclusion'] is True
    for candidate in programs:
        candidate['pdf_predecessor_gate']=('FULL_REVIEW_COMPLETED_NOT_A_LEGAL_FINDING'
            if eligible else 'PREDECESSOR_SUBITEMS_PENDING_CANNOT_PROMOTE')
        candidate['eligible_to_claim_established_legal_result']=False
    return programs


def run_unified_case(case: dict, *, services=(), public_law=None, review_branches=False, proof_receipts=None) -> dict:
    with _MACHINE_CONTEXT._RAW.extraction_epoch():
        return _run_unified_case(case, services=services, public_law=public_law,
                                 review_branches=review_branches, proof_receipts=proof_receipts)


def _run_unified_case(case: dict, *, services, public_law, review_branches=False, proof_receipts=None) -> dict:
    if not isinstance(case, dict):
        raise TypeError('case must be a dict')
    original_supplied_case=deepcopy(case)
    # Activation occurs only AFTER the full source gate verifies. The scoped
    # receipt records real downstream provider execution, not simulated law.
    with _DOWNSTREAM_TRACE.ProviderTrace() as downstream_trace:
        registered=_candidate_machine_scope(case)
        scope=registered[3]
        case, dossier_manifest = _dossier_prepare(case,allow_blocked_delivery=True,downstream_trace=downstream_trace,_registered=registered)
        corpus=dossier_manifest['machine_context_intake']
        if not corpus['search_open']:
            blocked={'contract_version':'JWZ_MACHINE_CONTEXT_BLOCKED_V1',
               'source_forensic_inventory':_SOURCE_FORENSICS.inventory(corpus),
               'machine_context_intake':corpus,'source_registry_and_known_gaps':dossier_manifest['original_material_intake'],
               'original_supplied_input_preserved':original_supplied_case,
               'keyword_calculation_open':False,'dossier_or_purpose_projection_performed':False,
               'no_legal_fact_actor_or_responsibility_root_created':True,
               'decision_owner':'USER','selected_branch_id':None,'user_judgment':None,
               'next_required_machine_inputs':corpus['blocked_source_details']}
            if corpus['search_open'] or blocked['keyword_calculation_open'] or blocked['dossier_or_purpose_projection_performed']:
                raise AssertionError('MACHINE_CONTEXT_BLOCKED_TERMINAL_FALSE_RELEASE')
            out={'claimant_terminal_delivery':blocked,'machine_context_intake':corpus,'full_dossier_origin_coverage':dossier_manifest,
               'keyword_calculation_blocked_due_to_source_coverage':True}
            validate_machine_context_blocked(original_supplied_case,out)
            if proof_receipts is not None:
                raise ValueError("blocked source cannot accept proof receipts")
            if review_branches:
                out["branch_review"] = {"status": "NO_VERIFIED_TASKS", "decision": None}
            return out
        docket_preflight=dossier_manifest.pop('docket_preflight')
        archive_preflight=dossier_manifest.pop('archive_preflight')
        controller = _XIANTIAN.Controller(corpus)
        original = _load('continuity_conductor')
        result = controller.call('canonical_continuity',lambda:original.run_unified_case(case,allow_source_only_navigation=True))
        if result.get('source_only_navigation'):
            # Existing docket/subject/archive preflight actually runs even if
            # the exact original action root is empty. The later per-action
            # providers are inapplicable, not falsely marked as passed.
            result['docket_procedure_intake']=docket_preflight['docket_procedure_intake']
            result['docket_subject_review']=controller.call('docket_subject_binding',lambda:_DOCKET_INTAKE.bind_subject_profiles(docket_preflight['subject_source_intake'],result['all_participant_actor_root']))
            result['dossier_archive_review']=controller.call('archive_binding',lambda:_ARCHIVE_INTAKE.bind(archive_preflight,result))
            result['machine_context_intake']=corpus
            result['full_dossier_origin_coverage']=dossier_manifest
            terminal={'contract_version':'JWZ_SOURCE_ONLY_CONDITIONAL_NAVIGATION_V1','machine_context_intake':corpus,
               'source_forensic_inventory':_SOURCE_FORENSICS.inventory(corpus),
               'source_only_navigation':result['source_only_navigation'],'docket_navigation':_DOCKET_INTAKE.terminal_navigation(result['docket_procedure_intake'],result['docket_subject_review']),
               'dossier_archive_navigation':_ARCHIVE_INTAKE.terminal(result['dossier_archive_review']),
               'decision_owner':'USER','selected_branch_id':None,'user_judgment':None,
               'actual_invoked_provider_schedule':controller.records,'no_legal_fact_or_responsibility_inferred_from_empty_root':True}
            if scope is not None:
                if _candidate_machine_scope(original_supplied_case)[3]!=scope:raise AssertionError('MACHINE_SCOPE_FULL_OR_CALCULATION_LOCK_CHANGED')
                result['machine_calculation_scope']=scope;terminal['machine_calculation_scope']=scope
            if proof_receipts is not None:
                raise ValueError("no original action for proof receipts")
            if review_branches:
                result["branch_review"] = {"status": "NO_VERIFIED_TASKS", "decision": None}
            return {'claimant_terminal_delivery':terminal,**result}
        result['docket_procedure_intake']=docket_preflight['docket_procedure_intake']
        if any(case.get('_documentary_source_plan',{}).get(k) for k in ('written_carriers','reports','links','fragment_groups','signature_roles','jurisdiction_scope_reports','unresolved_filing_scope_reports')):
            import documentary_source_conduction as docsource
            result['documentary_source_review']=docsource.bind(case['_documentary_source_plan'],result,corpus)
        result['docket_subject_review']=controller.call('docket_subject_binding',lambda:_DOCKET_INTAKE.bind_subject_profiles(docket_preflight['subject_source_intake'],result['all_participant_actor_root']))
        result['docket_intake_execution_order']=docket_preflight['execution_order']
        result['dossier_archive_review']=controller.call('archive_binding',lambda:_ARCHIVE_INTAKE.bind(archive_preflight,result))
        result['dossier_responsibility_review']=controller.call('dossier_responsibility',lambda:_ARCHIVE_RESPONSIBILITY.review(case,result['dossier_archive_review'],result))
        result['documentary_origin_scope'] = deepcopy(dossier_manifest.get('source_scope') or {})
        result['original_material_scope_classification']=deepcopy(
            dossier_manifest.get('original_material_scope_classification') or {})
        result['full_dossier_reverse_coverage'] = _dossier_reverse_gate(case,dossier_manifest,result)
        result['full_dossier_origin_coverage'] = dossier_manifest
        result['attorney_multi_case_duty_and_prohibition_review'] = _continuing_attorney_source_review(dossier_manifest)
        result['cross_stage_term_and_rights_review'] = _stage_and_duration_review(case, dossier_manifest, result)
        result.setdefault('strategy_six_questions', {})['full_dossier_origin_coverage'] = deepcopy(dossier_manifest)
        result['strategy_six_questions']['documentary_origin_scope'] = deepcopy(result['documentary_origin_scope'])
        result['strategy_six_questions']['original_material_scope_classification'] = deepcopy(
            result['original_material_scope_classification'])
        result['strategy_six_questions']['cross_stage_term_and_rights_review'] = deepcopy(result['cross_stage_term_and_rights_review'])
        result['strategy_six_questions']['full_dossier_reverse_coverage'] = deepcopy(result['full_dossier_reverse_coverage'])
        result['strategy_six_questions']['attorney_multi_case_duty_and_prohibition_review'] = deepcopy(result['attorney_multi_case_duty_and_prohibition_review'])
        core_zero = verify_core_zero(result)
        immutable_root = _snapshot_real_world_root(result)
        # One master only. Do not call responsibility_contract.run_unified_case(),
        # which is a retained legacy CLI and would recompile separate case events.
        bound = controller.call('shared_responsibility',lambda:bind_shared_responsibility(case,result))
        zero_origin = controller.call('zero_origin_claims',lambda:conduct_zero_origin_and_new_claims(case,result))
        dynamic = controller.call('dynamic_source_norm_rights',lambda:derive_source_right_and_norm_claims(case,result))
        result['zero_origin_legal_and_six_route_conduction'] = zero_origin
        result['dynamic_source_norm_right_derivation'] = dynamic
        derived = (result.get('fact_conditioned_right_relief') or {}).get('matched_requests') or []
        # Exact same assembly and predecessor constraints, with a named
        # runtime provider so every returned branch has a real source receipt.
        order = result.get('pdf_structural_derivation')
        result.setdefault('strategy_six_questions', {})['additional_claimant_programs']=build_additional_claimant_programs(zero_origin,dynamic,derived,order)
        eligible=order['fully_eligible_for_final_strategic_conclusion'] is True
        result['pdf_structural_public_gate'] = {
            'source_controller': 'choice_chain_core.py',
            'first_incomplete_stage': order.get('first_incomplete_stage'),
            'completed_stage_count': order['completed_stage_count'],
            'final_strategic_conclusion_authorized': False,
            'objective_proof_review_completion_only':eligible,
            'decision_owner':'USER',
            'pending_candidates_are_not_filed_or_established_claims': True,
            'external_action_performed': False}
        result['evidence_to_terminal_provenance_gate'] = audit_evidence_to_terminal(dossier_manifest,result)
        result.setdefault('strategy_six_questions', {})['evidence_to_terminal_provenance_gate'] = deepcopy(result['evidence_to_terminal_provenance_gate'])
        result['release_convergence_contract'] = bound
        result['core_zero_integrity'] = core_zero
        result.setdefault('strategy_six_questions', {})['self_generated_candidate_priority'] = deepcopy(
            bound['candidate_route_order'])
        if (result['strategy_six_questions'].get('original_material_scope_classification') !=
            dossier_manifest.get('original_material_scope_classification')):
            raise AssertionError('CORE0_SUPPLIED_SCOPE_DROPPED_FROM_STRATEGY')
        if (result['full_dossier_reverse_coverage'].get('original_material_scope_classification') !=
            dossier_manifest.get('original_material_scope_classification')):
            raise AssertionError('CORE0_SUPPLIED_SCOPE_DROPPED_FROM_TERMINAL_AUDIT')
        original.reverse_verify(result)
        _verify_execution_drift(result, immutable_root, 'BEFORE_PROCEDURAL_DERIVATION')
        # Foundation/fees derive directly from canonical zero-root BEFORE terminal
        # and BEFORE anomaly attention weights. Never promote unverified legality.
        result['machine_context_intake']=corpus
        foundation = _load('procedural_genesis_conduction')
        result['procedural_genesis_and_fee_conduction'] = controller.call('procedural_genesis',lambda:foundation.derive(result))
        result['strategy_six_questions']['procedural_genesis_and_fee_conduction'] = deepcopy(result['procedural_genesis_and_fee_conduction'])
        _verify_execution_drift(result, immutable_root, 'AFTER_PROCEDURAL_DERIVATION')
        claimant_delivery=controller.call('claimant_terminal',lambda:build_claimant_terminal_delivery(case,result))
        claimant_delivery['docket_navigation']=_DOCKET_INTAKE.terminal_navigation(result['docket_procedure_intake'],result['docket_subject_review'])
        if result.get('documentary_source_review'):
            claimant_delivery['documentary_source_review']=result['documentary_source_review']
        result['strategy_six_questions']['docket_navigation']=deepcopy(claimant_delivery['docket_navigation'])
        claimant_delivery['dossier_archive_navigation']=_ARCHIVE_INTAKE.terminal(result['dossier_archive_review'])
        result['strategy_six_questions']['dossier_archive_navigation']=deepcopy(claimant_delivery['dossier_archive_navigation'])
        claimant_delivery['dossier_responsibility_navigation']=_ARCHIVE_RESPONSIBILITY.terminal(result['dossier_responsibility_review'])
        result['strategy_six_questions']['dossier_responsibility_navigation']=deepcopy(claimant_delivery['dossier_responsibility_navigation'])
        foundation.attach(result, claimant_delivery)
        _verify_execution_drift(result, immutable_root, 'AFTER_PROCEDURAL_ATTACHMENT', claimant_delivery)
        # Verified authority/current-attention sources annotate ONE original zero-root graph,
        # never enter the case evidence ledger, legal proof, or invent new claimant rights.
        _load('official_practice_signals').attach(case,result,claimant_delivery)
        _verify_execution_drift(result, immutable_root, 'AFTER_PUBLIC_SOURCE_ANNOTATION', claimant_delivery)
        # Read-only anomaly derivative: no alteration to the 0-root compiler or legal gates.
        _load('anomaly_parasitic_conduction').attach(result,claimant_delivery)
        _verify_execution_drift(result, immutable_root, 'AFTER_ANOMALY_AND_TERMINAL', claimant_delivery)
        _MACHINE_CONTEXT.verify(corpus,case['documents'],case['_machine_context_input_registry'],case.get('dossier_acquisition_records'))
        claimant_delivery['machine_context_intake']=corpus
        result['strategy_six_questions']['machine_context_intake_ref']={'terminal_field':'claimant_terminal_delivery.machine_context_intake','corpus_sha256':corpus['corpus_sha256']}
        claimant_delivery['user_decision_delivery']=controller.call('global_user_branches',lambda:_USER_DECISION.build(case,result,claimant_delivery))
        result['strategy_six_questions']['user_decision_delivery_ref']={
            'terminal_field':'claimant_terminal_delivery.user_decision_delivery',
            'decision_owner':'USER','model_inference_not_user_selection':True,
            'provider_review_order_and_scores_not_user_route_rank':True}
        # The downstream typed child calculation reads these exact source-name/version
        # links before the same Xiantian controller expands conditional paths.
        claimant_delivery['constitutional_authority_reverse']=_CONSTITUTIONAL.build_terminal_reverse(case,result,claimant_delivery)
        result['constitutional_authority_reverse']=claimant_delivery['constitutional_authority_reverse']
        claimant_delivery['xiantian_dynamic_conduction']=downstream_trace.call_unprofiled(_XIANTIAN.build,
            result,claimant_delivery,(('DOSSIER',_ARCHIVE_RESPONSIBILITY),('DOCKET',_DOCKET_INTAKE)),controller.records,review_rules=case.get('record_review_rules'), actor_perspectives=case.get('actor_perspectives'))
    receipt=downstream_trace.receipt()
    result['downstream_provider_trace']=receipt
    claimant_delivery['downstream_provider_trace']=receipt
    claimant_delivery['downstream_branch_basis']=_DOWNSTREAM_BASIS.build(result,claimant_delivery,receipt)
    validate_claimant_terminal_delivery(case,result,claimant_delivery)
    if scope is not None:
        if scope['calculation_corpus_sha256']!=corpus['corpus_sha256'] or scope['full_machine_context_intake']['search_open'] or _candidate_machine_scope(original_supplied_case)[3]!=scope:
            raise AssertionError('MACHINE_SCOPE_FULL_OR_CALCULATION_LOCK_CHANGED')
        # Whole source and deferred records are outer evidence navigation only,
        # never another action ledger or a document supplied to a provider.
        result['machine_calculation_scope']=scope
        claimant_delivery['machine_calculation_scope']=scope
    if review_branches or proof_receipts is not None:
        # This local side report never feeds the decision ledger or the service request.
        result['branch_review'] = _load('branch_replay').review(
            {'claimant_terminal_delivery': claimant_delivery, **result}, proof_receipts)
    if services:
        claimant_delivery['external_service_results'] = _load('auxiliary_services').collect(
            services, public_law, len(claimant_delivery['full_zero_root_action_ids']))
    # Human-facing primary output is liability, crimes/elements, then remedies.
    # The verbose analytic provider payload remains available as secondary data.
    return {'claimant_terminal_delivery':claimant_delivery, **result}




def main() -> None:
    p = argparse.ArgumentParser(description='Converged current-release litigation engine')
    p.add_argument('--input', required=True)
    p.add_argument('--output')
    p.add_argument('--full', action='store_true')
    p.add_argument('--service', action='append', choices=('lawbotter', 'wjorg-legal', 'vgraph'), default=[])
    p.add_argument('--public-law', help='Exact public title from the bundled constitutional index')
    p.add_argument('--review-branches', action='store_true', help='Replay the verified conditional and material checks')
    p.add_argument('--proof-receipts', help='Local UTF-8 JSON array of synthetic receipt envelopes. Implies --review-branches')
    args = p.parse_args()
    case = json.loads(Path(args.input).read_text(encoding='utf-8'))
    # Native PDF backends can print setup messages. Keep stdout a JSON stream.
    from contextlib import redirect_stdout
    with redirect_stdout(sys.stderr):
        if args.review_branches or args.proof_receipts is not None:
            receipts = None
            if args.proof_receipts is not None:
                receipts = _load("branch_receipts").parse_packets(Path(args.proof_receipts).read_bytes())
            result = run_unified_case(case, services=args.service, public_law=args.public_law,
                                      review_branches=True, proof_receipts=receipts)
        elif args.service:
            result = run_unified_case(case, services=args.service, public_law=args.public_law)
        else:
            result = run_unified_case(case)
    if not args.full:
        result['original_case_engine'] = {'summary_only': True, 'canonical_provider_calls': 1}
    # Preserve the exact JSON value and formatting while avoiding an extra
    # whole-result serialized string at peak memory. A failed/interrupted
    # write never masquerades as a valid terminal result.
    if args.output:
        target=Path(args.output)
        tmp=None
        try:
            with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=target.parent,prefix="."+target.name+".",suffix=".tmp",delete=False) as out:
                tmp=Path(out.name)
                json.dump(result,out,ensure_ascii=False,indent=2,default=str)
                out.write("\n")
            os.replace(tmp,target)
        finally:
            if tmp and tmp.exists():tmp.unlink()
    else:
        json.dump(result,sys.stdout,ensure_ascii=False,indent=2,default=str)
        sys.stdout.write("\n")




if __name__ == '__main__':
    main()
