"""JWZ sole controller: immutable goal, shared facts, conserved parallel liability paths.

Provider engines perform specialist analyses once. Route closure requires provenance gates;
this software contract never substitutes for a judicial or statutory finding.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RULE_PATH = ROOT / 'rules/core_rules.json'
SCHEMA_PATH = ROOT / 'schemas/decision_contract.schema.json'
MANDATORY = ('PERSONAL_CRIMINAL', 'UNIT_CIVIL', 'ORGANIZATIONAL')


def _source_module(name: str, path: Path):
    if not path.is_file():
        raise FileNotFoundError(f'Missing required provider: {path}')
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(str(path))
    import sys
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _goal(case: dict) -> str:
    goal = case.get('claim') or case.get('protected_goal') or case.get('question') or case.get('raw_question')
    if not isinstance(goal, str) or not goal.strip():
        raise ValueError('claimant goal is required; never invent one')
    return goal


def _time_key(value: Any) -> tuple:
    if not value:
        return (1, '', '')
    raw = str(value).strip()
    try:
        time = datetime.fromisoformat(raw.replace('Z', '+00:00'))
        if time.tzinfo is None:
            time = time.replace(tzinfo=timezone.utc)
        return (0, time.astimezone(timezone.utc).isoformat(), raw)
    except (ValueError, TypeError):
        return (0, raw, raw)  # Never manufacture missing event dates.


def _events(case: dict) -> list[dict]:
    rows, seen = [], set()
    for index, item in enumerate(case.get('events') or []):
        if not isinstance(item, dict):
            continue
        eid = str(item.get('id') or f'UNIDENTIFIED_EVENT_{index}')
        if eid in seen:
            raise ValueError('duplicate event id: ' + eid)
        seen.add(eid)
        refs = item.get('evidence_refs') or []
        if isinstance(refs, str):
            refs = [refs]
        rows.append({'event_id': eid, 'occurrence_time': item.get('time'),
                     'actor': item.get('actor'), 'kind': item.get('kind'),
                     'original_description': item.get('description'),
                     'evidence_refs': [str(v) for v in refs],
                     'original_input_index': index})
    if not rows:
        rows = [{'event_id': 'CASE_REVIEW_PENDING_EVENTS', 'occurrence_time': None,
                 'actor': None, 'kind': 'unstructured_case',
                 'original_description': None, 'evidence_refs': [], 'original_input_index': 0}]
    return sorted(rows, key=lambda e: (_time_key(e['occurrence_time']), e['original_input_index']))


def _path_id(event_id: str, domain: str, route: str) -> str:
    return json.dumps([event_id, domain, route], ensure_ascii=False, separators=(',', ':'))


def _routes(case: dict, rules: dict) -> dict[str, list[str]]:
    routes = {domain: list(names) for domain, names in rules['domains'].items()}
    if not set(MANDATORY).issubset(routes):
        raise ValueError('required liability domains missing in machine rules')
    extras = case.get('responsibility_candidates') or {}
    if not isinstance(extras, dict):
        raise ValueError('responsibility_candidates must be an object')
    for domain, items in extras.items():
        if domain not in routes:
            raise ValueError(f'unknown responsibility domain: {domain}')
        for item in items or []:
            value = item.get('route') if isinstance(item, dict) else item
            if not value or not str(value).strip():
                raise ValueError('empty responsibility route')
            name = str(value)
            if name not in routes[domain]:
                routes[domain].append(name)
    for domain in MANDATORY:
        if not routes[domain]:
            raise ValueError(f'empty mandatory domain: {domain}')
    return routes


def _foreign(case: dict) -> dict:
    """Lazy-load existing adapter only for a cross-border/interregional trigger.

    Nationality and HK/MO/TW regional identity are different fields. A PRC
    nationality alone is not a foreign lawsuit; multiple verified countries,
    a foreign country, or a recorded cross-region nexus opens review, not law.
    """
    country_aliases = {
        '中国': 'CN', '中华人民共和国': 'CN', '中國': 'CN', 'PRC': 'CN',
        'CHINA': 'CN', 'CN': 'CN', 'CHINESE': 'CN', '香港': 'CN',
        'HONG KONG': 'CN', '澳门': 'CN', '澳門': 'CN', 'MACAU': 'CN',
        '台湾': 'CN', '臺灣': 'CN', 'TAIWAN': 'CN',
    }
    regions = ('香港', 'hong kong', '澳门', '澳門', 'macau', 'macao',
               '台湾', '臺灣', '台灣', 'taiwan')
    declared = case.get('nationalities') or []
    if isinstance(declared, str): declared = [declared]
    nationalities = list(declared) if isinstance(declared, list) else []
    region_candidate = False
    for field in ('actors', 'parties', 'plaintiffs', 'defendants', 'organizations', 'related_organizations'):
        group = case.get(field) or []
        if isinstance(group, dict):
            members = [group] if any(key in group for key in ('name','nationality','region','residence','domicile')) else list(group.values())
        elif isinstance(group, list): members = group
        else: members = []
        for person in members:
            if not isinstance(person, dict): continue
            nat = person.get('nationality') or person.get('citizenship') or person.get('country_of_citizenship')
            if nat: nationalities.append(nat)
            regional = ' '.join(str(person.get(k) or '') for k in
                   ('regional_identity','region','residence','domicile','incorporation_region','registration_place'))
            if any(token in regional.lower() for token in regions): region_candidate = True
    canonical = {country_aliases.get(str(n).strip().upper(),str(n).strip().upper())
                 for n in nationalities if str(n).strip()}
    explicit = any(bool(case.get(k)) for k in
          ('cross_border_facts','foreign_connections','interregional_connections'))
    forum = str(case.get('actual_forum') or case.get('forum') or case.get('jurisdiction') or '')
    region_candidate |= any(token in forum.lower() for token in regions)
    required = bool(explicit or region_candidate or len(canonical) > 1 or
                    (canonical and canonical != {'CN'}))
    if not required:
        return {'activated': False, 'triggers': [], 'module': 'not_loaded',
                'implementation_state': 'NOT_LOADED', 'review_questions': [], 'legal_conclusions': []}
    mod = _source_module('jwz_foreign_conditional', ROOT / 'scripts/foreign_litigation.py')
    result = mod.analyze(deepcopy(case))
    result.setdefault('implementation_state', 'PLACEHOLDER_ONLY' if result.get('activated') else 'NOT_LOADED')
    return result


def _mapped_effect(domain: str, route: str, case: dict) -> dict:
    values = (case.get('proposed_legal_effects') or {}).get(domain) or {}
    proposed = values.get(route) if isinstance(values, dict) else None
    default = {
        'PERSONAL_CRIMINAL': '依法审查个人犯罪构成、共同参与及刑事程序责任',
        'UNIT_CIVIL': '依法争取单位合同、代理、侵权或其他民事责任',
        'ORGANIZATIONAL': '依法审查组织管理、监督与主管机关责任'
    }
    return {'candidate_effect': proposed or default[domain],
            'source': 'case_proposal_unverified' if proposed else 'review_candidate_only',
            'legal_basis_verified': False}


def _action(route: dict, case: dict) -> dict:
    actions = case.get('liability_actions') or {}
    action = actions.get(route['path_id']) or actions.get(route['domain']) or {}
    if not isinstance(action, dict):
        raise ValueError('route action must be an object')
    if action.get('actual_status') in ('已执行', 'filed', 'executed') and not action.get('receipt'):
        raise ValueError('executed action requires a receipt')
    return {k: action.get(k) for k in ('target', 'document', 'procedure', 'deadline', 'owner')} | {
        'actual_status': action.get('actual_status', '未执行／待明确具体程序'),
        'receipt': action.get('receipt'), 'action_provenance': action.get('source_ref')}


def _terminal(decision: dict, route: dict, rules: dict, refs: set[str]) -> None:
    if decision['state'] == 'RESOLVED' and decision.get('result_verified') is not True:
        raise ValueError('illegal route resolution: result not verified')
    if decision['state'] == 'CLOSED_LEGAL' and decision.get('authority_verified') is not True:
        raise ValueError('illegal route closure: authority not verified')
    required = rules['terminal_gates'][decision['state']]
    missing = [key for key in required if not decision.get(key)]
    if missing:
        raise ValueError(f'illegal route closure {route["path_id"]}: missing {missing}')
    support = decision.get('reason_evidence_refs') or [decision.get('source_ref')]
    if isinstance(support, str):
        support = [support]
    if not support or any(str(x) not in refs for x in support):
        raise ValueError(f'illegal route closure {route["path_id"]}: untracked evidence')



def _audit_parallel_routes(events: list[dict], rows: list[dict], pipeline: dict, stages: list[str]) -> None:
    """One event ledger; three independent routes; five intact handoffs."""
    ids = [str(row['path_id']) for row in rows]
    expected = set(ids)
    if len(ids) != len(expected):
        raise AssertionError('duplicate responsibility path')
    by_event: dict[str, set[str]] = {}
    for row in rows:
        eid = str(row['event_id'])
        domain = str(row['domain'])
        if domain not in MANDATORY:
            raise AssertionError('unknown responsibility domain: ' + domain)
        if str(row['path_id']) != _path_id(eid, domain, str(row['route'])):
            raise AssertionError('responsibility path detached from original action')
        by_event.setdefault(eid, set()).add(domain)
        for stage in stages:
            if not (row.get('trace') or {}).get(stage, {}).get('state'):
                raise AssertionError('route stage missing: ' + stage + ': ' + row['path_id'])
    event_ids = {str(event['event_id']) for event in events}
    if set(by_event) != event_ids:
        raise AssertionError('responsibility event graph diverged')
    if any(not set(MANDATORY).issubset(by_event[eid]) for eid in event_ids):
        raise AssertionError('event lost parallel criminal/civil/organization routes')
    if any(set(pipeline.get(stage) or {}) != expected for stage in stages):
        raise AssertionError('responsibility stage lost original route')


def build_contract(case: dict, existing: dict, rules: dict) -> dict:
    events, stages = _events(case), rules['stages']
    if stages != ['intake', 'fact_network', 'liability', 'strategy', 'final_output']:
        raise ValueError('noncanonical responsibility stages')
    domains = _routes(case, rules)
    refs = {str(d['doc_id']) for d in case.get('documents', []) if isinstance(d, dict) and d.get('doc_id')}
    refs.update(str(x) for x in (case.get('evidence_roots') or {}))
    for event in events:
        refs.update(event['evidence_refs'])
    decisions = {}
    for d in case.get('liability_decisions') or []:
        if not isinstance(d, dict):
            raise ValueError('terminal decision must be an object')
        pid = _path_id(str(d.get('event_id')), str(d.get('domain')), str(d.get('route')))
        if pid in decisions:
            raise ValueError('duplicate terminal decision: '+pid)
        decisions[pid] = d
    upstream = existing.get('terminal_delivery_contract') or {}
    upstream_rows = upstream.get('records') or []
    output_paths, pipeline = [], {stage: {} for stage in stages}
    for event in events:
        for domain, names in domains.items():
            for name in names:
                pid = _path_id(event['event_id'], domain, name)
                effect = _mapped_effect(domain, name, case)
                linked = next((r for r in upstream_rows if r.get('event_id') == event['event_id']
                               and r.get('track') == domain), None)
                route = {'path_id': pid, 'event_id': event['event_id'], 'domain': domain,
                         'route': name, 'state': 'PENDING', 'evidence_refs': list(event['evidence_refs']),
                         'legal_effect': effect, 'strategy_action': {},
                         'trace': {
                             'intake': {'state': 'OPEN', 'protected_goal_preserved': True},
                             'fact_network': {'state': 'ANALYZED' if event['evidence_refs'] else 'PENDING',
                                              'source_refs': list(event['evidence_refs']), 'shared_event_id': event['event_id']},
                             'liability': {'state': 'ANALYZED' if linked else 'PENDING',
                                           'upstream_terminal_status': linked.get('transmission_state') if linked else 'UNLINKED_PENDING',
                                           'upstream_candidate_proposition': linked.get('positive_proposition') if linked else None,
                                           'upstream_review_questions': linked.get('specific_review_questions') if linked else [],
                                           'prior_characterization_does_not_close_route': True},
                             'strategy': {'state': 'LEGAL_EFFECT_MAPPED', 'candidate_effect': effect['candidate_effect'],
                                          'claimant_first': True, 'legal_basis_verified': False},
                             'final_output': {}}}
                action = _action(route, case)
                route['strategy_action'] = action
                complete = all(action.get(field) for field in ('target', 'document', 'procedure', 'owner'))
                route['state'] = 'ACTION_READY' if complete else 'PENDING'
                route['trace']['final_output'] = {'state': route['state'], 'included': True,
                                                  'reason': 'action supplied' if complete else 'route retained pending lawful action'}
                decision = decisions.pop(pid, None)
                if decision:
                    state = decision.get('state')
                    if state in rules['states']['terminal']:
                        _terminal(decision, route, rules, refs)
                        route['state'] = state
                        route['terminal_basis'] = deepcopy(decision)
                        route['trace']['final_output'] = {'state': state, 'included': True,
                                                          'reason': 'verified result or documented legal exclusion'}
                    elif state not in rules['states']['nonterminal']:
                        raise ValueError(f'unknown decision state: {state}')
                output_paths.append(route)
                for stage in stages:
                    pipeline[stage][pid] = route['trace'][stage]['state']
    if decisions:
        raise ValueError('decision for unregistered route: '+str(list(decisions)))
    _audit_parallel_routes(events, output_paths, pipeline, stages)
    ids = {p['path_id'] for p in output_paths}
    docs = case.get('documents') or []
    provenance = {str(d['doc_id']): str(d.get('source_root') or d['doc_id'])
                  for d in docs if isinstance(d, dict) and d.get('doc_id')}
    original = existing.get('original_case_engine', {})
    research = original.get('research', {})
    graph = research.get('fact_time_graph') or {}
    audit = research.get('responsibility_consistency') or {}
    foundation = existing.get('independent_court_foundation_audit', {})
    relief = deepcopy(existing.get('claimant_remedies_before_adversarial_analysis') or
                      (foundation.get('claimant_relief_first') if foundation.get('activated') else {}) or {})
    if existing.get('procedural_rule_compiler'):
        relief['v17_procedural_FITS_claims'] = existing['procedural_rule_compiler'].get('claimant_requests_first', [])
    return {'protected_goal': _goal(case), 'problem_reconstruction': existing.get('problem_reconstruction', {}),
            'event_chronology': events,
            'shared_fact_network': {'event_ids': [e['event_id'] for e in events], 'source_roots': provenance,
                                    'one_graph_for_all_domains': True,
                                    'upstream_graph_summary': {'available': bool(graph),
                                        'upstream_event_ids': graph.get('chronological_event_ids', [])},
                                    'upstream_missing_review_edges': audit.get('lost_edges', []),
                                    'downstream_policy': 'Conserve all routes even if an upstream provider omits edges'},
            'responsibility_ledger': output_paths, 'responsibility_pipeline': pipeline,
            'path_integrity': {'passed': True, 'expected_count': len(output_paths), 'actual_count': len(ids),
                               'violations': [], 'upstream_losses_are_visible_not_silent': audit.get('lost_edges', []),
                               'upstream_terminal_status': upstream.get('transmission_status'),
                               'upstream_blocking_errors': upstream.get('blocking_errors', []),
                               'scope_of_pass': 'Continuity only; never implies legal findings'},
            'claimant_remedies_before_adversarial_analysis': relief,
            'strategy_six_questions': {
                'preferred_routes': {'goal': _goal(case), 'candidate_priority': case.get('preferred_routes') or [],
                                     'rule': 'Priority never terminates a route'},
                'decisive_facts_law': {'source_roots': provenance,
                                      'authority_check': 'Verify original article, version and procedural authority'},
                'unnecessary_routes': {'verified_only': True, 'excluded': case.get('verified_unnecessary_steps') or []},
                'rights_to_preserve': case.get('rights_to_preserve') or ['依法举证质证及辩论', '证据保全', '民刑与组织责任分别请求'],
                'opposition_and_rebuttal': {'position': 'after positive claimant analysis',
                                            'counterarguments': case.get('counterarguments') or []},
                'action_owner_target_document_deadline_status': [
                    {'path_id': p['path_id'], **p['strategy_action']} for p in output_paths]},
            'foreign_litigation': _foreign(case), 'original_case_engine': existing,
            'contract_id': rules['contract_id'],
            'execution_order': ['claimant_goal_locked', 'court_foundation_before_opposition',
                                'v17_procedural_compiler_and_single_legacy_pass', 'shared_fact_ledger',
                                'parallel_liability', 'positive_effects', 'actions', 'terminal_integrity_gate'],
            'limitations': ['Legal findings require original evidence and law verification',
                            'No automatic filing or court result']}


def validate_contract(output: dict) -> None:
    rules = json.loads(RULE_PATH.read_text(encoding='utf-8'))
    rows, stages = output['responsibility_ledger'], rules['stages']
    ids = [row['path_id'] for row in rows]
    if len(set(ids)) != len(ids) or not output['path_integrity']['passed']:
        raise AssertionError('path identity violation')
    _audit_parallel_routes(output['event_chronology'], rows, output['responsibility_pipeline'], stages)
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        return
    Draft202012Validator(json.loads(SCHEMA_PATH.read_text(encoding='utf-8'))).validate(output)


def run_unified_case(case: dict) -> dict:
    if not isinstance(case, dict):
        raise TypeError('case must be an object')
    _goal(case)
    rules = json.loads(RULE_PATH.read_text(encoding='utf-8'))
    provider = _source_module('jwz_procedure_v170', ROOT / 'scripts/procedure_rules.py')
    original = provider.run_case(deepcopy(case))
    result = build_contract(case, original, rules)
    validate_contract(result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description='Single-controller responsibility ledger')
    parser.add_argument('--input', required=True)
    parser.add_argument('--output')
    parser.add_argument('--full', action='store_true')
    args = parser.parse_args()
    case = json.loads(Path(args.input).read_text(encoding='utf-8'))
    result = run_unified_case(case)
    if not args.full:
        result['original_case_engine'] = {'summary_only': True, 'full_engine_computed': True,
                                          'shared_fact_network': True}
    data = json.dumps(result, ensure_ascii=False, indent=2, default=str) + '\n'
    if args.output:
        Path(args.output).write_text(data, encoding='utf-8')
    else:
        print(data)


if __name__ == '__main__':
    main()
