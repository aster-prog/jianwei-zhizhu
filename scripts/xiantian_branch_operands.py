"""Read the original producer operands, then project existing provider states.

Only the material-review part of a branch is computed here. A review of an
action record cannot activate an offense, identify an officeholder, establish
a right or substitute for an applicable version of an official instrument.
"""
from collections import Counter, defaultdict
import json
import re
from xiantian_proposition_review import TYPED as TYPED_RECORD_KINDS
from xiantian_evidence_feedback import carrier_scope_matches

from xiantian_downstream_routes import digest, _actor_deltas, _dossier_components
from xiantian_evidence_feedback import SOURCE, PROCEDURE, SOURCE_OPTIONS, PROCEDURE_OPTIONS

CALCULATED = 'EXACT_TYPED_CONDITIONAL_REVIEW_CALCULATED'
OWNER = 'PROVIDER_ACTION_OWNER_TARGET_DOCUMENT_DEADLINE_STATUS'
DUTY = 'PROVIDER_ROLE_DUTY_CLAIMANT_RIGHTS_FIRST'
ADDITIONAL = 'PROVIDER_ADDITIONAL_CLAIMANT_PROGRAMS'
RIGHT = 'PROVIDER_RIGHTS_GENERATED_CLAIMANT_REQUESTS'
HISTORY = 'HISTORICAL_ACTOR_CHOICE_RECORD'
MATRIX = 'PROVIDER_ACTOR_PROCEDURE_CHOICE_MATRIX'
TIMELINE = 'PROVIDER_PREISSUE_LITIGATION_ATTACK'
GENESIS = 'PROCEDURAL_GENESIS_AND_FEES'
EDGE = 'PROVIDER_CONNECTED_HUMAN_CHOICE_ATTACK_PLANS'
CONTEXT = 'PROVIDER_CONNECTED_CONTEXTUAL_PROOF_AND_LAW_REVIEW'
CONTINUITY = 'PROVIDER_CONTINUOUS_BEHAVIOR_COOPERATION_AND_PROCEDURE_REVIEW'
CHANNEL = 'PROVIDER_CONTINUOUS_BEHAVIOR_RESPONSIBILITY_CHANNEL_TASKS'
OFFICIAL = 'PROVIDER_OFFICIAL_SOURCE_LEGAL_RESEARCH_REQUESTS'
INITIATION = 'PROVIDER_PROCEDURAL_INITIATION_AS_LITIGATION_ATTACK'

# Key on the actual producer structure. In particular, ADDITIONAL contains
# three different kinds of rows and OWNER has three unrelated primary keys.
SINGLE = {
    'LAW_ROUTE_ACTIVE_CANDIDATE': ('action_id', 'candidate_route'),
    'PROVIDER_LEGAL_AUTHORITY_ACTIONABLE_PROGRAMS': ('action_id', 'candidate_route'),
    'OFFICIAL_ARTICLE_RESEARCH_OPTION': ('action_id', 'source_request_id'),
    'ACTOR_DOMAIN_PURPOSE_HYPOTHESIS': ('source_action_id', 'existing_path_id'),
    'ACTOR_INTENT_INQUIRY': ('action_id', 'objective_evidence_proof_route_ids'),
    'ALL_CRIMINAL_OFFENSE_ELEMENTS': ('source_action_id', 'elements_and_case_evidence'),
    'DYNAMIC_NORM_REQUEST': ('action_id', 'norm_binding_id'),
    'EXACT_THREE_DOMAIN_PATH': ('event_id', 'path_id'),
    'LAW_ROUTE_ALL_COVERAGE': ('action_id', 'candidate_route'),
    'PROVIDER_ALL_PROCEDURAL_EVIDENCE_PORTS': ('action_id', 'source_root'),
    CHANNEL: ('action_id', 'continuity_link_id'),
    'PROVIDER_EVIDENCE_BURDEN_PROOF_ACTIONS': ('action_id', 'evidence_route_id'),
    'PROVIDER_HUMAN_INITIATED_ACTION_DEMANDS': ('action_id', 'role_or_choice'),
    'PROVIDER_LAW_SOURCE_TREE_ACTIONABLE_REQUESTS': ('action_id', 'legal_question'),
    'PROVIDER_NORM_TO_CLAIMANT_ACTIONS': ('event_id', 'binding_id'),
    OFFICIAL: ('action_id', 'provider_id'),
    INITIATION: ('action_id', 'chosen_procedural_attack'),
    'PROVIDER_PERSON_DUTY_TO_SPECIFIC_RESPONSIBILITY_REQUESTS': ('action_id', 'norm_binding_id'),
    'PROVIDER_REVERSE_LIABILITY_TO_PROOF_TASKS': ('action_id', 'path_id'),
    'PROVIDER_RIGHTS_GENERATED_CLAIMANT_ACTIONS': ('action_id', 'origin_right_or_power_ids'),
    'ROLE_SANCTION_CONDITION': ('action_id', 'norm_binding_id'),
    'SIX_CONDITIONAL_PROGRAMS': ('action_id', 'program_code'),
    'ZERO_SOURCE_CLAIM_OPPORTUNITIES': ('action_id', 'program_code'),
}
PROCESS = {OWNER, INITIATION, GENESIS, MATRIX, HISTORY, TIMELINE, 'PROVIDER_ALL_PROCEDURAL_EVIDENCE_PORTS',
           'PROVIDER_RIGHTS_GENERATED_CLAIMANT_ACTIONS', 'PROVIDER_HUMAN_INITIATED_ACTION_DEMANDS'}
# Narrower than the selection task. A prior observation never borrows a
# handler's subsequent choice as its own act, even on the same document.
OBSERVATION_OPTIONS = {
    'DUTY': {'REQUEST_CLARIFICATION', 'REQUESTER_REQUEST_REASON', 'HANDLER_EXPLAIN'},
    'PRIOR_KNOWLEDGE': {'REQUEST_CLARIFICATION', 'REQUESTER_INSPECT', 'BOTH_REASON_REVIEW'},
    'AVAILABLE_CHOICE': {'HANDLER_SUPPLEMENT', 'HANDLER_EXPLAIN', 'HANDLER_RESTRICT', 'HANDLER_PENDING'},
    'ACTUAL_SELECTION': {'REQUEST_CLARIFICATION', 'REQUESTER_INSPECT', 'HANDLER_SUPPLEMENT',
                         'HANDLER_EXPLAIN', 'HANDLER_RESTRICT', 'REQUESTER_REQUEST_RESTRICTION_BASIS'},
}


def _paths(a):
    return a.get('responsibility_exact_path_ids_by_domain') or {}


def _document_record(a):
    kind = a.get('documented_procedure_event_type')
    return (kind == 'DOCUMENTARY_PROCEDURAL_SOURCE_REPORT'
            or (kind == 'PROCEDURAL_DECISION' and str(a.get('record_id')).startswith('DOCUMENTARY-SOURCE:')
                and str(a.get('source_root')).startswith('DOCUMENT-PAGE-GROUP:')))


def _same_record(r, a):
    if not a or len(a.get('actor_ids') or []) > 1:
        return False
    actors = a.get('actor_ids') or []
    if not actors and not _document_record(a):
        return False
    actor = actors[0] if actors else None
    if 'occurrence_date' in r and r['occurrence_date'] != str(a.get('occurred_at') or '')[:10]:
        return False
    if 'linked_event_liability_path_ids' in r:
        paths = {p for group in _paths(a).values() for p in group}
        if not r['linked_event_liability_path_ids'] or not set(r['linked_event_liability_path_ids']) <= paths:
            return False
    if 'actor_id' in r and not _actor_matches(r['actor_id'], a):
        return False
    for key, target in (('case_id', a['case_id']), ('origin_case_id', a['case_id']),
                        ('source_root', a['source_root']), ('original_source_root', a['source_root']),
                        ('occurred_at', a['occurred_at']), ('occurrence_time', a['occurred_at']),
                        ('signed_origin_source_record_digest', a['source_record_digest']),
                        ('zero_root_source_record_id', a['action_id'])):
        if key in r and r[key] != target:
            return False
    for key in ('original_actor_ids', 'actor_ids', 'actual_actor_ids', 'possible_actors_for_that_actual_action'):
        if key in r and r[key] != actors:
            return False
    for key in ('capacity_actor_ids', 'human_capacity_actor_ids'):
        if key in r and (r[key] or {}).get('acting_actor') != actor:
            return False
    for key in ('source_refs', 'evidence_refs', 'original_evidence_refs'):
        if key in r and (not r[key] or not set(r[key]) <= set(a['evidence_refs'])):
            return False
    for key in ('norm_binding_id', 'binding_id'):
        if key in r and r[key] not in a['duty_legal_norm_binding_ids']:
            return False
    proof = set(a['evidence_proof_route_ids'])
    for key in ('objective_evidence_proof_route_ids', 'evidence_proof_route_ids',
                'action_scoped_proof_route_ids', 'evidence_route_ids'):
        if key in r and (not r[key] or not set(r[key]) <= proof):
            return False
    if 'evidence_route_id' in r and r['evidence_route_id'] not in proof:
        return False
    if 'continuity_link_id' in r and r['continuity_link_id'] not in a['continuity_liability_link_ids']:
        return False
    for name in ('exact_liability_path_ids_by_domain', 'exact_event_liability_path_ids_by_domain',
                 'liability_path_ids_by_domain', 'event_liability_paths_by_domain', 'exact_liability_paths_by_domain'):
        if name in r and r[name] != _paths(a):
            return False
    if 'exact_open_paths_by_domain' in r and r['exact_open_paths_by_domain'] != a['responsibility_open_paths_by_domain']:
        return False
    if 'role_or_choice' in r and r['role_or_choice'] != a.get('original_human_context'):
        return False
    if 'program_code' in r:
        own = r.get('own_event_parent_route_ids') or []
        if not own or not set(own) <= set(_paths(a).get(r.get('parent_liability_domain'), [])):
            return False
    for key in ('existing_path_id', 'path_id'):
        if key in r and r[key] not in _paths(a).get(r.get('domain'), []):
            return False
    return True


def _profiles(scenarios, master):
    """Reuse the exact, pre-existing single-case bridge. No suffix matching."""
    groups = defaultdict(list)
    identities = defaultdict(set)
    for aid, rows in scenarios.items():
        a = master.get(aid)
        if not a:
            continue
        for row in rows:
            link = row.get('exact_root_case_profile_binding') or {}
            local = link.get('root_profile_actor_id')
            if not local:
                continue
            who = link.get('canonical_action_actor_id')
            identities[local].add((row.get('case_id'), who))
            if (link.get('basis') == 'EXACT_ROOT_CASE_AND_LOCAL_ACTOR_ID_SAME_CASE_MACHINE_SOURCE_ONLY'
                    and link.get('canonical_case_role_local_actor_id') == local
                    and link.get('explicit_root_case_id') == row.get('case_id') == a['case_id']
                    and row.get('behavior_date') == a['occurred_at'] and row.get('actor_id') == who
                    and a['actor_ids'] == [who] and link.get('no_participant_merge_or_name_matching') is True):
                groups[local].append(aid)
    return {k: v for k, v in groups.items() if len(identities[k]) == 1 and len(v) == len(set(v))}


def _written_profiles(models, master, anchors):
    # A caller's own written event may point to its declared actor in an
    # earlier case. Require one exact case and one canonical participant per
    # local ID. A second case or a competing declaration closes this route.
    found = defaultdict(list)
    owners = defaultdict(set)
    for m in models:
        s = m['scope']
        q = s.get('written_role_record') or {}
        local = q.get('local_actor_id')
        if s.get('review_kind') != 'DOCUMENTARY_CARRIER' or not local:
            continue
        key = s['action_id']
        a = master.get(key)
        owners[local].add((q.get('case_id'), q.get('actor_id')))
        if (a and len(anchors[key]) == 1 and anchors[key][0][0] == m['model_id']
                and q.get('action_id') == key and q.get('case_id') == a['case_id']
                and q.get('record_id') == a['record_id'] and [q.get('actor_id')] == a['actor_ids']
                and q.get('source_record_digest') == a['source_record_digest']
                and q.get('source_ref') == s['doc_id'] and q.get('not_an_identity_or_authority_finding') is True):
            found[local].append(key)
        else:
            owners[local].add((None, None))
    return {k:v for k,v in found.items() if len(owners[k]) == 1 and len(v) == len(set(v))}


def _record_ids(a):
    # The same producer exports both references for a family-level record.
    return {'CASE_EVENT:' + a['action_id'], a['case_id'] + '::' + a['record_id']}


def _record(ref, master):
    found = [aid for aid, a in master.items() if ref in _record_ids(a)]
    return found[0] if len(found) == 1 else None


def _actor_matches(actor, a):
    if a['actor_ids']:
        return a['actor_ids'] == [actor]
    return (_document_record(a)
            and actor in (None, '', 'ACTOR_NOT_IDENTIFIED:' + a['action_id'],
                          'UNRESOLVED_ACTOR:' + a['case_id'] + '::' + a['record_id']))


def _choice(row, master):
    rid = row.get('record_id') or ''
    if isinstance(rid, str):
        aid = _record(rid, master)
        if aid and _actor_matches(row.get('actor_id'), master[aid]):
            return aid
    return None


def _decode(f, r, master, profiles, duties, owners, rights=None, roots=None):
    """Return exact ordered operands. Never silently drop one endpoint."""
    if f == 'COURT_PERSON_POWER_CANDIDATE':
        refs = r.get('original_action_ids') or []
        ids = [_record(ref, master) for ref in refs]
        if any(not k or master[k]['actor_ids'] != [r.get('actor_id')]
               or master[k]['case_id'] not in r.get('case_ids', []) for k in ids):
            return [], 'POWER_RECORD_CONFLICT'
        return list(dict.fromkeys(ids)), 'POWER_RECORDS_ONLY'
    if f in ('PROVIDER_ACTOR_CONTINUITY_OFFENSE_DEFENSE', 'PROVIDER_INDEPENDENT_PROCEDURAL_REMEDIES'):
        ids = [_record(ref, master) for ref in (r.get('source_record_ids') or r.get('original_refs') or [])]
        if not ids or None in ids:
            return [], 'PROCEDURE_REFS_CONFLICT' if ids else 'NO_ACTION_OPERAND'
        paths = {p for k in ids for group in _paths(master[k]).values() for p in group}
        if not set(r.get('linked_responsibility_path_ids') or []) <= paths:
            return [], 'PROCEDURE_PATH_CONFLICT'
        return list(dict.fromkeys(ids)), 'PROCEDURE_CARRIER_RECORDS'
    if f == 'PROVIDER_PROCEDURAL_INSTANCE_AND_RELATED_CASE_INHERITANCE':
        ends = (r.get('source_action_ids') or [], r.get('target_action_ids') or [])
        if not all(ends):
            return [], 'MISSING_PROCEDURE_ENDPOINT'
        for ids, field in zip(ends, ('from_case_id','to_case_id')):
            if any(k not in master or master[k]['case_id'] != r.get(field) for k in ids):
                return [], 'PROCEDURE_REFS_CONFLICT'
        ids = ends[0] + ends[1]
        actual = r.get('exact_liability_path_ids_by_domain') or {}
        if not actual or any(set(group) != {p for k in ids for p in _paths(master[k]).get(domain, [])}
                             for domain, group in actual.items()):
            return [], 'PROCEDURE_PATH_CONFLICT'
        return ids, 'PROCEDURE_CARRIER_RECORDS'
    if f == 'ORIGINAL_AND_REVIEW_CASE_FOUNDATION':
        # Only unique, explicitly indexed carrier roots. A shared case number
        # or presence of a second proceeding is never a substitute.
        original = r.get('verified_source_roots') or []
        if not original:
            return [], 'NO_ACTION_OPERAND'
        members = [(roots or {}).get((r.get('case_id'), ref), []) for ref in original]
        if not all(len(group) == 1 for group in members):
            return [], 'CASE_ROOT_CONFLICT'
        return list(dict.fromkeys(group[0] for group in members)), 'EXACT_CASE_CARRIERS'
    if f in (OWNER, 'PROVIDER_PROCEDURAL_OFFENSE_DEFENSE', 'PROVIDER_RIGHTS_TO_PRESERVE') and r.get('right_id'):
        rows = (rights or {}).get(r['right_id'], [])
        if len(rows) != 1:
            return [], 'INTAKE_RIGHT_CONFLICT'
        record = rows[0]
        ids = record.get('event_ids') or []
        if not ids:
            return [], 'NO_ACTION_OPERAND'
        # A provisional, case-wide right may list every path in the file.
        # That fallback must never assign it to any one recorded action.
        if (record.get('liability_link_scope') != 'EVENT_EXACT'
                or r.get('target') != record.get('target')
                or (r.get('document') or r.get('instrument')) != record.get('document')):
            return [], 'INTAKE_RIGHT_CONFLICT'
        refs = set(record.get('evidence_refs') or [])
        paths = set(record.get('linked_liability_path_ids') or [])
        exact = set()
        for k in ids:
            if k not in master:
                return [], 'INTAKE_EVENT_CONFLICT'
            own = {pid for group in _paths(master[k]).values() for pid in group}
            if not own.intersection(paths) or (refs and not refs.intersection(set(master[k]['evidence_refs']) | _record_ids(master[k]))):
                return [], 'INTAKE_EVENT_CONFLICT'
            exact.update(own)
        if not paths <= exact:
            return [], 'INTAKE_PATH_CONFLICT'
        return ids, 'EXACT_PROCEDURAL_RIGHT'
    if f in (RIGHT, 'DYNAMIC_RIGHT_OPPORTUNITY', ADDITIONAL) and r.get('right_id'):
        target = r if f == RIGHT else r.get('legal_right_candidate') or {}
        local = target.get('actor_id')
        if r['right_id'] != target.get('right_id') or r.get('right_holder_id', local) != local:
            return [], 'RIGHT_SCOPE_CONFLICT'
        ids = target.get('action_ids') or target.get('origin_action_refs') or []
        if (not ids and target.get('case_id') == 'UNKNOWN_CASE'
                and not target.get('source_refs') and not r.get('source_refs')):
            return profiles.get(local, []), 'ROOT_PROFILE_REVIEW'
        if (not ids and local and target.get('case_id') and target.get('source_refs')
                and set(target['source_refs']) == set(r.get('source_refs') or [])):
            return [], 'ROLE_REFERENCE_ONLY'
        refs = set(r.get('source_refs') or [])
        if refs != set(target.get('source_refs') or []) or not ids or any(k not in master or master[k]['actor_ids'] != [local]
                          or master[k]['case_id'] != target.get('case_id')
                          or r['right_id'] not in master[k]['source_right_or_power_ids']
                          or not refs.intersection(master[k]['evidence_refs']) for k in ids):
            return [], 'RIGHT_SCOPE_CONFLICT'
        return ids, 'RIGHT_ORIGIN_RECORDS'
    if f in (DUTY, OWNER) and r.get('operator_id'):
        rows = duties.get(r['operator_id'], [])
        actor = r.get('actor_id') if f == DUTY else r.get('owner')
        if len(rows) != 1 or not actor or rows[0].get('actor_id') != actor:
            return [], 'OPERATOR_SCOPE_CONFLICT'
        ids = rows[0].get('event_ids') or []
        if not ids:
            return profiles.get(actor, []), 'ROOT_PROFILE_REVIEW'
        if all(k in master and master[k]['actor_ids'] == [actor] for k in ids):
            return ids, 'EXACT_OPERATOR_EVENTS'
        return [], 'OPERATOR_SCOPE_CONFLICT'
    if f == OWNER and r.get('path_id'):
        ids = owners.get(r['path_id'], [])
        return (ids if len(ids) == 1 else []), 'PATH_DOCUMENT_REVIEW'
    if f == 'PARTY_PROCEDURAL_REVIEW_OPTION':
        ids = r.get('case_event_refs') or []
        if ids and all(k in master and r.get('case_id') in ('PROJECT', master[k]['case_id']) for k in ids):
            expected = defaultdict(set)
            for k in ids:
                for domain, paths in _paths(master[k]).items():
                    expected[domain].update(paths)
            supplied = r.get('exact_actor_event_path_links') or {}
            if expected and expected == {key: set(paths) for key, paths in supplied.items()}:
                return ids, 'EXACT_CHOICE_EVENTS'
        return [], 'PROCEDURE_REFS_CONFLICT' if ids else 'NO_ACTION_OPERAND'
    if f in ('COURT_ORGANIZATION_AND_AUTHORITY_NODE', 'PROVIDER_COURT_ORGANIZATION_AND_AUTHORITY_FIRST'):
        nodes = r.get('nodes') if 'nodes' in r else [r]
        ids = []
        for node in nodes or []:
            refs = node.get('original_record_ids') or []
            actors = node.get('actor_ids') or []
            for ref in refs:
                if not isinstance(ref, str) or not ref.startswith('CASE_EVENT:'):
                    continue
                k = ref[len('CASE_EVENT:'):]
                if (k not in master or master[k]['case_id'] != node.get('case_id')
                        or len(master[k]['actor_ids']) != 1 or master[k]['actor_ids'][0] not in actors
                        or ('nodes' in r and node.get('case_id') not in (r.get('case_ids') or []))):
                    return [], 'FOUNDATION_SCOPE_CONFLICT'
                ids.append(k)
        return ids, 'CATEGORY_RECORDS_ONLY'
    if f == HISTORY:
        return [_choice(r, master)], 'HISTORICAL_CHOICE'
    if f in (MATRIX, 'PROVIDER_CROSS_CASE_CHOICE_MATRIX'):
        sides = r.get('competing_side_choices') if f == MATRIX else r.get('choices_by_side')
        ids = [_choice(q, master) for g in (sides or {}).values() for q in g]
        if any(not k or (f != MATRIX and r.get('case_id') != master[k]['case_id']) for k in ids):
            return [], 'CHOICE_RECORD_CONFLICT'
        return list(dict.fromkeys(ids)), 'CHOICE_MATRIX'
    if f == TIMELINE:
        ids = []
        for q in r.get('chronological_start_to_judgment') or []:
            k = q.get('source_human_action_id')
            a = master.get(k)
            if (not a or q.get('node_id') != k or not _actor_matches(q.get('canonical_actor_id'), a)
                    or any(q.get(j) != a.get(j) for j in ('case_id', 'source_record_digest', 'source_root',
                                                        'occurred_at', 'record_id'))):
                return [], 'TIMELINE_SCOPE_CONFLICT'
            ids.append(k)
        return ids, 'SOURCE_CHRONOLOGY'
    if f == GENESIS:
        ids = r.get('root_action_ids') or []
        origins = r.get('origin_by_action') or {}
        if (set(ids) != set(origins) or not set(r.get('matched_cue_action_ids') or []) <= set(ids)
                or any(k not in master or master[k]['case_id'] != r.get('case_id')
                       or any(origins[k].get(j) != master[k].get(j) for j in
                              ('source_record_digest', 'source_root', 'actor_ids', 'occurred_at', 'evidence_refs'))
                       for k in ids)):
            return [], 'ORIGIN_SCOPE_CONFLICT'
        return ids, 'PROCEDURAL_RECORDS'
    if f in (EDGE, CONTEXT, CONTINUITY):
        ids = {EDGE: [r.get('from_action_id'), r.get('to_action_id')],
               CONTEXT: r.get('source_action_ids'), CONTINUITY: r.get('action_ids')}[f] or []
        edge = r.get('edge_id') or r.get('source_edge_id')
        # The canonical directed edge has an ordered pair of action IDs.
        # Membership at both ends does not license a reversed chronology.
        try:
            identity = json.loads(edge)
        except (TypeError, ValueError):
            return [], 'EDGE_IDENTIFIER_CONFLICT'
        if (not isinstance(identity, list) or len(identity) != 4 or identity[0] != 'PERSON_ROOT_EDGE'
                or identity[2:] != ids or (f == EDGE and identity[1] != r.get('edge_kind'))):
            return [], 'EDGE_ORDER_CONFLICT'
        if len(ids) != 2 or any(k not in master or edge not in master[k]['connected_human_choice_edge_ids']
                                for k in ids):
            return [], 'EDGE_SCOPE_CONFLICT'
        for k in ids:
            a = master[k]
            if f == CONTEXT:
                if ((r.get('original_behavior_context') or {}).get(k) != a.get('original_human_context')
                        or not set(a['evidence_proof_route_ids']).intersection(r.get('target_evidence_route_ids') or [])
                        or not set(a['duty_legal_norm_binding_ids']).intersection(r.get('target_norm_binding_ids') or [])):
                    return [], 'PROOF_ENDPOINT_CONFLICT'
            if f == CONTINUITY and (r.get('continuity_link_id') != 'CONTINUITY:' + edge
                    or r.get('continuity_link_id') not in a['continuity_liability_link_ids']
                    or not set(a['evidence_refs']).intersection(r.get('cross_event_evidence_refs') or [])):
                return [], 'CONTINUITY_ENDPOINT_CONFLICT'
            if f == EDGE and (r.get('source_evidence_refs') or {}).get(k) != a['evidence_refs']:
                return [], 'EDGE_SOURCE_CONFLICT'
        if f != CONTEXT and r.get('case_ids') != [master[k]['case_id'] for k in ids]:
            return [], 'EDGE_CASE_CONFLICT'
        return ids, 'ORDERED_ENDPOINTS'
    if f in SINGLE or f == ADDITIONAL:
        field, operand = SINGLE[f] if f != ADDITIONAL else (
            'action_id', 'program_code' if 'program_code' in r else 'norm_binding_id')
        aid = r.get(field)
        if f in ('ROLE_SANCTION_CONDITION', 'PROVIDER_RIGHTS_GENERATED_CLAIMANT_ACTIONS') and not r.get(operand):
            # Missing actor means the right or norm cannot be attributed.
            # The explicit task of checking this exact record remains executable.
            a = master.get(aid)
            if (not a or a.get('actor_ids') != [] or not _document_record(a)
                    or r.get('case_id') != a['case_id'] or r.get('source_root') != a['source_root']):
                return [], 'UNRESOLVED_ACTOR_CONFLICT'
            if f == 'ROLE_SANCTION_CONDITION':
                if (r.get('norm_binding_id') is not None or a.get('duty_legal_norm_binding_ids')
                        or r.get('human_capacity_actor_ids') != {'unknown_operator': 'ACTOR_NOT_IDENTIFIED:' + aid}
                        or r.get('actual_operator_unknown_and_sanctions_not_attributed') is not True
                        or r.get('culpability_or_sanction_established') is not False
                        or r.get('evidence_refs') != a['evidence_refs'] or r.get('exact_liability_paths_by_domain') != _paths(a)
                        or not _same_record({k:v for k,v in r.items() if k!='norm_binding_id'}, a)):
                    return [], 'UNRESOLVED_ACTOR_CONFLICT'
            elif (r.get('origin_right_or_power_ids') != [] or r.get('capacity_actor_ids') != {}
                    or r.get('source_refs') != a['evidence_refs'] or r.get('unknown_actor_gap') is not True
                    or r.get('right_not_established_by_event_or_judgment') is not True or not _same_record(r, a)):
                return [], 'UNRESOLVED_ACTOR_CONFLICT'
            return [aid], 'UNATTRIBUTED_CARRIER_CHECK'
        if f == INITIATION and (aid not in master or not r.get('upstream_right_ids')
                or not set(r['upstream_right_ids']) <= set(master[aid]['source_right_or_power_ids'])):
            return [], 'INITIATION_SCOPE_CONFLICT'
        if r.get(operand) and _same_record(r, master.get(aid)):
            return [aid], operand
        return [], 'ACTION_OPERAND_CONFLICT'
    return [], 'NO_ACTION_OPERAND'


def _anchors(models, master, lock):
    """Keep source reports, role statements, and hypothetical options separate."""
    roots = lock['source_root_by_occurrence']
    result = defaultdict(list)
    for m in models:
        mid = m['model_id']
        if m['adapter'] == 'EVIDENCE_FEEDBACK':
            scope = m['scope']
            if scope.get('review_kind') == 'DOCUMENTARY_CARRIER':
                aid = scope['action_id']
                a = master.get(aid)
                if carrier_scope_matches(m, a, roots):
                    result[aid].append((mid, '', scope['review_kind'], {'carrier': list(m['evidence_refs'])}))
                continue
            if scope.get('review_kind') not in TYPED_RECORD_KINDS:
                continue
            aid = scope['action_id']
            a = master.get(aid)
            if (not a or a['case_id'] != scope['case_id'] or a['source_root'] != scope['source_root']
                    or not a['source_record_digest'] or a['source_record_digest'] != m['original_record_digest']
                    or a['actor_ids'] != [m['declared_actor_ref']] or m['original_action_ids'] != [aid]
                    or str(a['occurred_at'])[:10] != scope['source_action_date']):
                continue
            records = defaultdict(list)
            for obs in m['source_observations']:
                anchor = obs['source_anchor']
                doc = anchor['doc_id']
                if (doc in a['evidence_refs'] and doc in m['evidence_refs'] and doc in roots
                        and roots[doc] == anchor['source_root'] and obs.get('actor_id') == m['declared_actor_ref']
                        and obs.get('event_date') == scope['source_action_date']):
                    if obs['kind'] == 'EXACT_CONTENT_SUPPORT_RECORDED_NOT_FACT':
                        records['support'].append(doc)
                    elif obs['kind'] == 'EXACT_COUNTERCONTENT_RECORDED_NOT_FACT':
                        records['counter'].append(doc)
            state = m['original_recorded_content_status']
            if (bool(records['support']) != state['support_recorded']
                    or bool(records['counter']) != state['countercontent_recorded']):
                continue
            result[aid].append((mid, '', scope['review_kind'], dict(records)))
        for part, prefix in _dossier_components(m):
            for obs in part.get('source_observations') or []:
                binding = obs.get('canonical_action_binding') or {}
                aid = binding.get('action_id')
                a = master.get(aid)
                if not a or obs.get('kind') not in OBSERVATION_OPTIONS:
                    continue
                doc = obs['source_anchor']['doc_id']
                actor = obs.get('actor_id')
                if (actor and a['actor_ids'] == [actor] and actor == part['actors']['HANDLER']
                        and binding.get('actor_id') == actor and a['record_id'] == binding.get('record_id')
                        and aid in part['original_action_ids'] and a['case_id'] == part['scope']['case_id']
                        and str(a['occurred_at'])[:10] == obs['event_date']
                        and binding.get('exact_path_ids_by_domain') == _paths(a)
                        and doc == binding.get('source_ref') and doc in a['evidence_refs']
                        and doc in part['evidence_refs'] and doc in roots
                        and roots[doc] == a['source_root'] == obs['source_anchor']['source_root']):
                    result[aid].append((mid, prefix, obs['kind'], {'observation': [doc]}))
    return result


def _case_source_aliases(action, lock, bindings):
    """Index one carrier by its root and its verified occurrence IDs.

    A multi-page decision has a group root distinct from every page root.
    Only _anchors validating all component roots, order, case and action
    can authorize those page aliases. Never treat attachments as aliases.
    """
    origin = action['source_root']
    docs = action['evidence_refs']
    aliases = {origin}
    aliases.update(doc for doc in docs if lock['source_root_by_occurrence'].get(doc) == origin)
    if (len(docs) > 1 and len(bindings) == 1 and bindings[0][2] == 'DOCUMENTARY_CARRIER'
            and bindings[0][3].get('carrier') == docs):
        aliases.update(docs)
    return aliases


def _court_carriers(models, anchors):
    # Only an anchored original disposition can supply a category review.
    # A service formula, party argument or quoted decision is not a receipt.
    groups = defaultdict(list)
    for model in models:
        scope = model['scope']
        if scope.get('review_kind') != 'DOCUMENTARY_CARRIER':
            continue
        aid = scope['action_id']
        if len(anchors[aid]) != 1 or anchors[aid][0][0] != model['model_id']:
            continue
        cid = scope['case_id']
        from documentary_source_conduction import disposition
        clause = disposition([v['source_anchor'] for v in model['source_observations']], cid, scope.get('page_group'))
        if not clause:
            continue
        groups[cid, 'JUDGMENT_AND_REVIEW'].append(aid)
        if re.match(r'(?:一、)?本案移送[^。；]{2,48}人民法院', clause):
            groups[cid, 'JURISDICTION'].append(aid)
    return groups


def _project(model, prefix, kind, process):
    """Evaluate the live outputs once per provider mask, including all role changes."""
    if kind in OBSERVATION_OPTIONS:
        providers = [prefix + x for x in ('REQUESTER', 'HANDLER', 'COUNTERPARTY_JOINT')]
        options = OBSERVATION_OPTIONS[kind]
        if process:
            options = options | {'REQUESTER_REOPEN', 'REQUESTER_REQUEST_RESTRICTION_BASIS', 'BOTH_RESTRICTION_BASIS_REVIEW'}
    else:
        providers = [SOURCE, PROCEDURE] if process else [SOURCE]
        options = SOURCE_OPTIONS | PROCEDURE_OPTIONS if process else SOURCE_OPTIONS
    allowed = {prefix + o for o in options}
    values = {}
    per_state = {}
    for state in model['states']:
        active = []
        for provider in providers:
            for option in state['provider_outputs'][provider]['options']:
                if option['option_id'] in allowed:
                    active.append({'provider': provider, 'option_id': option['option_id'],
                                   'actor_ref': option.get('actor_ref'), 'procedural_role': option['procedural_role']})
        key = digest(active)
        per_state[state['state_id']] = key
        values[key] = {'currently_conditional_review_options': active,
                       'current_review_window_count_not_strength': len(active)}
    transitions = {}
    by_change = {}
    changed = 0
    for edge in model['transitions']:
        left = per_state[edge['from_state_id']]
        right = per_state[edge['to_state_id']]
        pair = (left, right)
        if pair not in by_change:
            by_change[pair] = list(_actor_deltas(values[left], values[right]))
        delta = by_change[pair]
        transitions[edge['transition_id']] = digest(delta)
        changed += bool(delta)
    return {'model_id': model['model_id'], 'observation_kind': kind, 'include_procedure_review': process,
            'provider_names': providers, 'allowed_options': sorted(allowed),
            'initial_state_ids': list(model['initial_state_ids']),
            'state_value_ids': per_state, 'state_values': values,
            'transition_delta_ids': transitions, 'role_deltas': {digest(d): d for d in by_change.values()},
            'changed_transition_count': changed, 'unit': 'CONDITIONAL_TASK_WINDOW_COUNT',
            'same_projection_not_additive_across_branches': True}


def _pending(f, r, method):
    # Presence of a report is separate from an exact action-to-state join.
    if method.endswith('CONFLICT'):
        return method, '核对原行为两端、主体、时点、证据来源和路径是否相符'
    if method == 'ROLE_REFERENCE_ONLY':
        return 'ROLE_REFERENCE_ONLY', '材料提到该角色，未找到该角色本人的独立行为，不把文书制作人的行为转给被提及者'
    if f == 'PROVIDER_LAW_FIRM_ORGANIZATION_RIGHTS_FIRST':
        return 'NO_FIRM_EVENT', '机构和律师登记不能证明实际受托与管理行为，须分别核对委托、任期和履职原件'
    if method == 'POWER_RECORDS_ONLY':
        return 'NO_EXACT_PERSON_EVENT', '仅有岗位登记，无可对应的履职记录'
    if method == 'MISSING_PROCEDURE_ENDPOINT':
        return 'MISSING_PROCEDURE_ENDPOINT', '须分别核对前后程序行为及其间的原文连接，单方引用不代表程序承接'
    if f == 'DOCKET_CONDITIONAL_PROCEDURAL_EDGE':
        return 'DOCKET_EDGE_WITHOUT_TYPED_GUARD', '案号提供条件导航，须核对该边的程序触发条件和依据'
    if f == 'PROVIDER_CROSS_CASE_CHOICE_MATRIX':
        return 'NO_CHOICE_EVENT', '缺本案可以逐端核对的选择记录，保留核查入口'
    if f == 'PUBLIC_PRACTICE_SIGNAL_OPTION_NOT_CASE_PROOF':
        return 'EXTERNAL_PRACTICE_ONLY', '外部实务观察不计入个案证据'
    if method == 'ROOT_PROFILE_REVIEW':
        return 'NO_EXACT_PERSON_EVENT', '需要同案该人员的具体行为及来源，岗位登记不能替代履职记录'
    if f == GENESIS:
        return 'NO_MATCHED_PROCEDURAL_ACT', '核对对应程序行为及原件：' + '、'.join(map(str, r.get('document_requirements') or []))
    if f == 'COURT_ORGANIZATION_AND_AUTHORITY_NODE':
        return ('FOUNDATION_RECORD_NEEDS_MAPPING' if r.get('original_record_ids') else 'NO_CATEGORY_RECORD',
                '核查本案对应程序原始记录及办理主体：' + str(r.get('review_subject')))
    if f == 'PROVIDER_COURT_ORGANIZATION_AND_AUTHORITY_FIRST':
        missing = [n.get('category') for n in r.get('nodes', []) if not n.get('original_record_ids')]
        return ('INCOMPLETE_FOUNDATION' if missing else 'FOUNDATION_AGGREGATE', '按案逐项核对程序记录及授权，未挂接类别数 ' + str(len(missing)))
    if f == 'ORIGINAL_AND_REVIEW_CASE_FOUNDATION':
        return ('CASE_RECORDS_REQUIRE_SCOPE' if r.get('record_count') else 'NO_CASE_MATRIX_RECORD',
                '回查本案程序来源和原审、后审关系，不据案号推断发生')
    if f == 'PARTY_PROCEDURAL_REVIEW_OPTION':
        return ('PROCEDURE_REFS_NEED_MAPPING' if r.get('case_event_refs') else 'NO_CHOICE_EVENT',
                '核对诉讼选择的行为记录及立案、授权原件')
    if f in (OWNER, 'PROVIDER_PROCEDURAL_OFFENSE_DEFENSE', 'PROVIDER_RIGHTS_TO_PRESERVE') and r.get('right_id'):
        return 'INTAKE_WITHOUT_EVENT', '核实程序身份、受理和送达记录，保留主动查询入口'
    if f == 'PROVIDER_UNMAPPED_CROSS_CASE_PROCEDURE_SOURCES':
        return ('SECOND_PROCEEDING_PENDING' if len(set(r.get('case_ids') or [])) < 2 else 'PROCEEDING_LINK_PENDING',
                '需要第二程序及两案之间有来源的关系，不能以同案文书数量替代')
    if f == 'PROVIDER_INSTITUTIONAL_MISCONDUCT_INQUIRY':
        return ('ANOMALY_SCOPE_PENDING' if r.get('cumulative_anomalies') else 'NO_SPECIFIC_ANOMALY',
                '核查具体异常、原始行为和权限，不由程序缺口认定异常')
    if f in ('PROCEDURAL_STRUCTURAL_PRESSURE_CANDIDATES', 'PROVIDER_JUDICIAL_PERSONNEL_CRIMINAL_STATUTE_INQUIRY'):
        return 'GENERAL_CONDITION_ONLY', str(r.get('condition') or '独立调查清单，须另有具体权限和行为来源')
    return 'NO_VERIFIED_OPERAND', '需有独立来源的原行为、可计算条件及对应关系'


def _tasks(f, r, method, links, operands):
    """Choose record checks from observed inputs, never from a simulated response."""
    checks = []
    for link in links:
        operand = operands[link['action_id']]
        reports = operand['reports']
        if reports.get('carrier'):
            checks.append('CHECK_CARRIER_SIGNATURE_DATE_AND_ORIGINAL')
            if not operand['actor_ids']:
                checks.append('VERIFY_UNIDENTIFIED_DOCUMENT_AUTHOR')
            if not operand['occurred_at']:
                checks.append('VERIFY_DOCUMENT_DATE')
        elif reports.get('observation'):
            checks.append('CHECK_' + operand['observation_kind'] + '_RECORD')
        elif reports.get('support') and reports.get('counter'):
            checks.append('COMPARE_BOTH_RETAIN_CONFLICT')
        elif reports.get('support'):
            checks.append('CHECK_SUPPORT_AND_REQUEST_COUNTER')
        elif reports.get('counter'):
            checks.append('CHECK_COUNTER_AND_REQUEST_PRIMARY')
        else:
            checks.append('REQUEST_ORIGINAL_REPORTS')
    remaining = []
    if method == 'UNATTRIBUTED_CARRIER_CHECK':
        remaining.append('VERIFY_SOURCE_OF_POWER_AND_NORM_BEFORE_ATTRIBUTION')
    if method == 'EXACT_DOCUMENT_CATEGORY_REVIEW':
        remaining.append('CHECK_OPERATIVE_TEXT_' + r['category'])
    if method in ('ROOT_PROFILE_REVIEW','DECLARED_WRITTEN_ROLE'):
        remaining.append('VERIFY_IDENTITY_AT_EVENT')
    if f == OFFICIAL:
        remaining.append('CHECK_ISSUED_TEXT' if r.get('original_document_sha256') else 'OBTAIN_ISSUED_TEXT')
        remaining.append('VERIFY_EFFECT_ON_ACTION_DATE')
    elif f == 'LAW_ROUTE_ALL_COVERAGE':
        remaining.append('CHECK_MATCHED_FACETS' if r.get('matched_fact_facets') else 'OBTAIN_MISSING_FACT_FACETS')
    elif f == 'ALL_CRIMINAL_OFFENSE_ELEMENTS':
        remaining.extend('VERIFY_ELEMENT_' + str(i) for i, item in enumerate(r['elements_and_case_evidence'])
                         if not item.get('recorded_evidence_passages') or item.get('unproved_element_facts'))
    elif f == OWNER:
        remaining.extend('OBTAIN_' + name.upper() for name in ('owner', 'document', 'deadline', 'receipt')
                         if not r.get(name))
    elif r.get('program_code'):
        remaining.append('CHECK_PROGRAM_PREDICATES_' + str(r['program_code']))
    elif f in (CONTEXT, EDGE, CONTINUITY, CHANNEL):
        remaining.append('VERIFY_BOTH_ENDPOINTS_AND_CHRONOLOGY')
    elif r.get('norm_binding_id') or f == 'PROVIDER_NORM_TO_CLAIMANT_ACTIONS':
        remaining.append('VERIFY_ROLE_AND_NORM_AT_EVENT')
    elif r.get('right_id'):
        remaining.append('VERIFY_ACTIVATION_PREDICATE')
    return {'record_checks_in_operand_order': checks, 'independent_checks': remaining}


def _remaining(f, raw, method):
    if method == 'DECLARED_WRITTEN_ROLE':
        return '仅复核原输入明确指定的文书及人员编号，任期、身份、授权和责任未确认'
    if method == 'CASE_DOCUMENTS_ONLY':
        return '本案文书可核查，结构化案卷目录与前后程序关系仍须独立核实'
    if method == 'UNATTRIBUTED_CARRIER_CHECK':
        return '仅核文书载体和经办人身份，权利来源、职责、权限、条款及责任均未确认'
    if method == 'EXACT_DOCUMENT_CATEGORY_REVIEW':
        return '仅有本案文书主文可核，签发、送达、生效、权限与实际移交另核'
    if method == 'POWER_RECORDS_ONLY':
        return '仅复核具名人员对应的原件，职权、任期及授权须独立核对'
    if method == 'CATEGORY_RECORDS_ONLY':
        return '仅回查有来源的程序记录，其余类别及授权、真实性分别待核'
    if method == 'ROOT_PROFILE_REVIEW':
        return '仅回查同案人员材料，权利归属、职责、授权及任期仍须独立核实'
    if method == 'EXACT_CASE_CARRIERS':
        return '仅核对本案载体，审级关系和实际程序仍须另核'
    if f == GENESIS and raw.get('issue_id') in ('FEE_DUE_PREPAYMENT','FEE_ALLOCATION_REFUND'):
        return '费用记载只供核对，预缴、实收、退还及移交必须另核票据和流水'
    if f == OFFICIAL:
        if not raw.get('original_document_sha256'):
            return '尚需官方原文及行为时适用版本，门户地址不能替代原文'
        return '核对原文出处及行为时适用版本'
    if f == 'LAW_ROUTE_ALL_COVERAGE' and not raw.get('matched_fact_facets'):
        return '未匹配启动事实，保留逐要件核对，不自动启动该法律路径'
    if f in (EDGE, CONTEXT, CONTINUITY, CHANNEL):
        return '分别核对两端来源、时间、知悉及协作，连续出现不证明共同意图'
    if raw.get('program_code'):
        return '仍需核实该程序的身份、行为时条件和具体依据'
    if f == OWNER:
        return '核实责任人、文书、实际送达和期限起算，不据路径推定已送达'
    return '仅计算材料核对选项，原件真实性、具体适用条件和实际效果待核'


def apply(index, inventory, branches, raw, master, scenarios, models, explored, lock, rights_ledger=()):
    """Attach late-bound operands without multiplying the controller's state space."""
    profiles = _profiles(scenarios, master)
    anchors = _anchors(models, master, lock)
    court_records = _court_carriers(models, anchors)
    written = _written_profiles(models, master, anchors)
    by_case = defaultdict(list)
    for m in models:
        if m['scope'].get('review_kind') == 'DOCUMENTARY_CARRIER':
            by_case[m['scope']['case_id']].append(m['scope']['action_id'])
    duties, owners = defaultdict(list), defaultdict(list)
    rights, roots = defaultdict(list), defaultdict(list)
    for record in rights_ledger:
        rights[record['right_id']].append(record)
    for bid, b in branches.items():
        if b['family'] == DUTY and isinstance(raw[bid], dict) and raw[bid].get('operator_id'):
            duties[raw[bid]['operator_id']].append(raw[bid])
    for aid, a in master.items():
        if a.get('source_root') and a.get('case_id'):
            for ref in _case_source_aliases(a, lock, anchors.get(aid, ())):
                roots[a['case_id'], ref].append(aid)
        for paths in _paths(a).values():
            for path in paths:
                owners[path].append(aid)
    actual = {m['model_id']: m for m in explored}
    traces, operands, cache = {}, {}, {}
    by_id = {b['branch_id']: b for b in inventory}
    for row in index['rows']:
        if row['typed_model_provider_bindings']:
            continue
        bid = row['branch_id']
        b, source, inv = branches[bid], raw[bid], by_id[bid]
        f = b['family']
        if not isinstance(source, dict):
            continue
        ids, method = _decode(f, source, master, profiles, duties, owners, rights, roots)
        if not ids and method in ('ROOT_PROFILE_REVIEW','POWER_RECORDS_ONLY'):
            local = source.get('right_holder_id') or source.get('actor_id') or source.get('owner')
            # A prefixed ID is not a local-ID lookup. Only the explicit
            # original input declaration qualifies for document review.
            if local in written and not source.get('case_ids') and not source.get('original_action_ids'):
                ids, method = written[local], 'DECLARED_WRITTEN_ROLE'
        if (f == 'ORIGINAL_AND_REVIEW_CASE_FOUNDATION' and method == 'NO_ACTION_OPERAND'
                and not source.get('record_count') and not source.get('verified_source_roots')
                and by_case.get(source.get('case_id'))):
            ids, method = by_case[source['case_id']], 'CASE_DOCUMENTS_ONLY'
        if (method == 'CATEGORY_RECORDS_ONLY' and not ids
                and f == 'COURT_ORGANIZATION_AND_AUTHORITY_NODE' and not source.get('original_record_ids')):
            ids = court_records.get((source.get('case_id'), source.get('category')), [])
            if ids:
                method = 'EXACT_DOCUMENT_CATEGORY_REVIEW'
        original = inv['linked_original_action_ids']
        ctx = b.get('source_context') or {}
        if (ids and (len(set(ids)) != len(ids) or any(k not in master for k in ids)
                     or (original and set(original) != set(ids))
                     or any((ctx.get('case_id') and ctx['case_id'] != master[k]['case_id'])
                            or (ctx.get('actor_id') and not _actor_matches(ctx['actor_id'], master[k])) for k in ids))):
            ids, method = [], 'SOURCE_SCOPE_CONFLICT'
        if not ids:
            reason, requirement = _pending(f, source, method)
        else:
            reason, requirement = 'NO_EXPANDED_STATE', '本轮没有可核对的实际展开状态'
            if any(len(anchors[k]) != 1 for k in ids):
                reason = 'AMBIGUOUS_MODEL_SCOPE' if any(len(anchors[k]) > 1 for k in ids) else 'NO_EXACT_REVIEW_MODEL'
                requirement = '核对每一端的主体、日期、原件及唯一对应的计算模型'
            elif any(anchors[k][0][0] not in actual for k in ids):
                reason, requirement = 'MODEL_FRONTIER', '计算预算内尚未展开，保留原条件'
            else:
                links = []
                for aid in ids:
                    mid, prefix, kind, reports = anchors[aid][0]
                    a = master[aid]
                    process = (f in PROCESS or method in ('RIGHT_ORIGIN_RECORDS', 'EXACT_PROCEDURAL_RIGHT', 'EXACT_CHOICE_EVENTS',
                                                         'CATEGORY_RECORDS_ONLY', 'EXACT_DOCUMENT_CATEGORY_REVIEW', 'CASE_DOCUMENTS_ONLY'))
                    key = (mid, prefix, kind, process)
                    if key not in cache:
                        trace = _project(actual[mid], prefix, kind, process)
                        tid = digest(trace)
                        traces[tid] = trace
                        cache[key] = tid
                    tid = cache[key]
                    if aid not in operands:
                        operands[aid] = {k: a[k] for k in ('case_id', 'actor_ids', 'source_root',
                                                          'occurred_at', 'source_record_digest')}
                        operands[aid].update(model_id=mid, reports=reports, observation_kind=kind)
                    links.append({'action_id': aid, 'trace_id': tid})
                if all(traces[x['trace_id']]['state_value_ids'] for x in links):
                    mids = sorted({operands[k]['model_id'] for k in ids})
                    review = {'method': method, 'links': links, 'model_ids': mids,
                              'source_record_sha256': row['source_reference']['source_record_sha256'],
                              'review_tasks': _tasks(f, source, method, links, operands),
                              'scope': 'MATERIAL_REVIEW_ONLY', 'no_identity_or_legal_gate_changed': True}
                    if method in ('ROOT_PROFILE_REVIEW','DECLARED_WRITTEN_ROLE'):
                        review['root_profile_id'] = source.get('right_holder_id') or source.get('actor_id') or source.get('owner')
                    row.update(status=CALCULATED, unmapped_reason=None, projected_condition=review,
                               future_evidence_required=[_remaining(f, source, method)])
                    row['review_only_model_ids'] = [k for k in row['review_only_model_ids'] if k not in mids]
                    inv['dynamic_coverage'] = 'MATERIAL_REVIEW_STATE_PROJECTION'
                    inv['projected_dependency'] = {'model_ids': mids, 'action_ids': list(ids),
                                                   'binding_sha256': digest(review)}
                    continue
        row.update(unmapped_reason=reason, future_evidence_required=[requirement])
    index['material_review'] = {'traces': traces, 'source_operands': operands,
                                'calculation': 'xiantian_branch_operands._project',
                                'no_cross_model_or_cross_branch_sum': True,
                                'pending_counts': dict(sorted(Counter(x['unmapped_reason'] for x in index['rows']
                                                                      if x['unmapped_reason']).items()))}
    index['status_counts'] = dict(sorted(Counter(x['status'] for x in index['rows']).items()))
    return index
