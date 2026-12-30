"""Source adapters for Concordia views and ACHIX competing hypotheses.

Only inspect conditions of the existing action ledger. The host supplies
falsifiable alternatives, never observations or grades. Rebuild the view and
ACH matrix on source withdrawal, without turning simulations into facts.
"""
from collections import defaultdict
import re
from datetime import datetime, timedelta, timezone

from achix.diagnosticity import information_value_index
from achix.evidence import EvidenceItem, EvidenceGrade
from achix.hypotheses import Hypothesis, HypothesisKind, generation_checklist
from achix.matrix import ACHMatrix, Consistency
from concordia_document import Content, Document
from concordia_questions import (BEST_OPTION_PERCEPTION_QUESTION, AVAILABLE_OPTIONS_QUESTION, PERSON_BY_SITUATION_QUESTION,
                                 SITUATION_PERCEPTION_QUESTION)
from professional_skill_graph import day
from xiantian_evidence_feedback import _review_source, _qualified_statement
from xiantian_proposition_review import POS, NEG, groups, _ACTOR

PREFIX = 'CHALLENGE.CONTEXT.'
LOCAL = timezone(timedelta(hours=8))


def _clock(value):
    if not day(value) or re.search(r'[+-]\d\d:[6-9]\d$|\.\d{7,}', value):
        return None
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt.astimezone(LOCAL) if dt.tzinfo else dt.replace(tzinfo=LOCAL)
    except (ValueError, OverflowError):
        return None


def _date(value):
    instant = _clock(value)
    return instant.date() if instant else None


def _bounds(value):
    start = _clock(value)
    if not start:
        return None
    if len(value) == 10:
        end = start.replace(hour=23, minute=59, second=59, microsecond=999999)
    elif value[16:17] != ':':
        end = start.replace(second=59, microsecond=999999)
    else:
        end = start
    return start, end


def _order(event, made):
    left, right = _bounds(event), _bounds(made)
    return bool(left and right and left[0] <= right[1])


def _before(value, cutoff):
    left, right = _bounds(value), _bounds(cutoff)
    return bool(left and right and left[1] < right[0])


def _prior_source_issues(doc, anchor, event, cutoff):
    # Use only reported source clocks; a dated narrative of an event is not
    # proof that this source existed or was accessible at that event/choice.
    # An ordinary undated original keeps its existing conditional review;
    # a court's retrospective account requires source-specific clocks.
    formation = doc.get('reported_formation_times') or {}
    availability = doc.get('reported_availability_times') or {}
    kind = str(doc.get('doc_type_reported') or '').strip()
    # A report may retain a prior-looking paragraph in its evidence section.
    # Reuse the complete, already parsed body (with quoted headings excluded)
    # to identify a retrospective source even when its type was not reported.
    # This triggers a timing review only, never a finding about the document.
    retrospective_sections = {'facts', 'reasoning', 'result', 'procedure'}
    retrospective = (anchor['section'] in retrospective_sections
                     or any(section['section'] in retrospective_sections
                            for field in doc.get('machine_fields', ()) if field['field'] == 'body'
                            for section in field['structure']['sections'])
                     or kind.upper() in ('JUDGMENT', 'PROCEDURAL_DECISION', 'RULING', 'COURT_DECISION')
                     or kind.endswith(('判决书', '裁定书')))
    issues = set()
    if retrospective and not formation:
        issues.add('RETROSPECTIVE_SOURCE_FORMATION_UNRESOLVED')
    if retrospective and not availability:
        issues.add('RETROSPECTIVE_SOURCE_AVAILABILITY_UNRESOLVED')
    if any(not _order(event, t) or not _before(t, cutoff) for t in formation.values()):
        issues.add('SOURCE_DATE_UNRESOLVED_OR_LATE')
    if any(not _order(event, t) or not _before(t, cutoff) for t in availability.values()):
        issues.add('SOURCE_AVAILABILITY_UNRESOLVED_OR_LATE')
    # A report may combine the receipt of a draft with a later signed version.
    # Withdraw only that anchor until version identity and access are reconciled.
    if any(_before(seen, made) for seen in availability.values() for made in formation.values()):
        issues.add('SOURCE_VERSION_TIME_CONFLICT')
    return issues


def _local_stamp(value):
    return value if len(value) == 10 else _clock(value).isoformat()


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _proposals(items):
    if not isinstance(items, list):
        raise ValueError('actor_perspectives must be an array')
    index = {}
    for item in items:
        if not isinstance(item, dict) or set(item) != {'case_id', 'record_id', 'actor_id', 'hypotheses'}:
            raise ValueError('invalid perspective target')
        key = tuple(item[k] for k in ('case_id', 'record_id', 'actor_id'))
        hs = item['hypotheses']
        if (not all(map(_text, key)) or key in index or not isinstance(hs, list) or len(hs) < 2):
            raise ValueError('require one scoped comparison of at least two alternatives')
        seen, statements = set(), set()
        for h in hs:
            if (not isinstance(h, dict) or set(h) != {'id', 'statement', 'kind', 'predictions'}
                    or not all(_text(h[k]) for k in ('id', 'statement'))
                    or h['id'] in seen or h['statement'].strip() in statements
                    or not isinstance(h['predictions'], dict)):
                raise ValueError('ambiguous hypotheses')
            HypothesisKind(h['kind'])
            seen.add(h['id'])
            statements.add(h['statement'].strip())
            for rid, cell in h['predictions'].items():
                if (not _text(rid) or not isinstance(cell, dict) or set(cell) != {'relation', 'reason'}
                        or not _text(cell['reason']) or cell['relation'] not in ('+', '-', '?')):
                    raise ValueError('expected an explained ACH comparison per record')
        index[key] = hs
    return index


def _identity(a, raw):
    # Only a named performer. A recipient, employer or co-signer cannot
    # borrow that person's information set simply by appearing on an act.
    actor = (raw.get('capacities') or {}).get('acting_actor')
    local = (raw.get('local_capacity_actor_ids') or {}).get('acting_actor')
    if (not actor or not local or a.get('actor_ids') != [actor]
            or raw.get('case_id') != a.get('case_id') or a['case_id'] in ('', None, 'UNKNOWN_CASE')
            or raw.get('source_record_digest') != a['source_record_digest']):
        return None
    return actor, local


def _evidence(a, identity, reviews, docs, origins, others):
    """Retain record positions only. Never promote untyped text to legal support."""
    row = reviews.get(a['action_id'])
    local_day = _date(a.get('occurred_at'))
    if not local_day:
        return []
    if row is not None and local_day.isoformat() != a['occurred_at'][:10]:
        return []  # require reconciliation with the typed review date
    if row is not None:
        if row.get('actor_id') != identity[0] or row.get('source_digest') != a['source_record_digest']:
            return []
        anchors = row['anchors']
    else:
        anchors = []
        if not _date(a.get('occurred_at')) or not _text(a.get('original_human_context')):
            return anchors
        for did in sorted(set(a.get('evidence_refs') or ())):
            doc = docs.get(did)
            if not doc or doc.get('case_id') != a['case_id'] or doc.get('blocking_issues'):
                continue
            matches, _ = _review_source(doc, dict(a, occurred_at=local_day.isoformat()), identity[1], others, 'CONTEXT_RECORD')
            for hit in matches:
                s = hit['source_anchor']
                anchors.append({k: s[k] for k in ('doc_id', 'field_id', 'field_sha256', 'start',
                    'end', 'section', 'speaker_role', 'original_page_numbers', 'sha256')} | {'status':hit['status']})
    return [dict(x, origin=origins[x['doc_id']]) for x in anchors if x['status'] in (POS, NEG, 'REVIEW_OTHER_STATEMENT')
            and x['doc_id'] in a['evidence_refs'] and x['doc_id'] in origins]


def _state(anchors, excluded):
    signs = {x['status'] for x in anchors if x['origin'] != excluded}
    if 'REVIEW_OTHER_STATEMENT' in signs:
        return 'REVIEW_OTHER_STATEMENT'
    if signs == {POS, NEG}:
        return 'CONFLICT'
    return 'SUPPORT_ONLY' if POS in signs else 'COUNTER_ONLY' if NEG in signs else 'UNKNOWN'


def _compare(candidates, prior, target, base_tasks, excluded=None):
    # Content holds references, not whole documents. Excluded text, later
    # knowledge and the target action itself never enter the agent view.
    tasks = set(base_tasks)
    current = _state(target, excluded)
    if current != 'SUPPORT_ONLY':
        tasks.add('CHECK_TARGET_' + current)
    # One original passage cannot make two observations by changing an ID.
    # Re-evaluate after each source cut. Different passages of a single
    # document still carry distinct observations.
    target_spans = {(x['origin'], x['sha256']) for x in target if x['origin'] != excluded}
    owners = defaultdict(set)
    for rid, row in prior.items():
        if row['pending'] or _state(row['anchors'], excluded) != 'SUPPORT_ONLY':
            continue
        for x in row['anchors']:
            if x['origin'] != excluded and x['status'] == POS:
                owners[x['origin'], x['sha256']].add(rid)
    ambiguous = {rid for span, ids in owners.items() if len(ids) > 1 or span in target_spans for rid in ids}
    items, blocked = [], {}
    for rid, row in prior.items():
        issues = set(row['pending'])
        if rid in ambiguous:
            issues.add('DUPLICATE_SOURCE_PASSAGE')
        state = _state(row['anchors'], excluded)
        if state != 'SUPPORT_ONLY':
            issues.add(state)
        if issues:
            blocked[rid] = sorted(issues)
            tasks.add('VERIFY_ACCESS.' + rid)
        tags = {'prior'} | ({'blocked'} if issues else set())
        items.append(Content(rid, tags=tags))
    doc = Document(items)
    visible = [c.text for c in doc.view(include_tags=['prior'], exclude_tags=['blocked'])]
    for rid in visible:
        tasks.add('CHECK_KNOWLEDGE.' + rid)
    hs = [Hypothesis(h['id'], h['statement'], HypothesisKind(h['kind'])) for h in candidates]
    # OBSERVED means an exact, source-bound text was observed, never that a
    # statement is true. No ACH ranking, probability, or weighted attribution.
    evidence = [EvidenceItem(prior[r]['action_id'], prior[r]['statement'], EvidenceGrade.OBSERVED,
                    source=r) for r in visible if current == 'SUPPORT_ONLY']
    matrix = ACHMatrix(hs, evidence)
    for ev in evidence:
        for h in candidates:
            cell = h['predictions'].get(ev.source)
            if cell:
                matrix.set(ev.id, h['id'], Consistency(cell['relation']), note=cell['reason'])
    diagnostic = [e.id for e in evidence if information_value_index(matrix, e.id) > 0]
    against = {h.id: [cell.evidence_id for cell in matrix.contradictions(h.id)] for h in hs}
    if not candidates:
        status = 'AWAITING_ALTERNATIVES'
    elif current != 'SUPPORT_ONLY':
        status = 'TARGET_UNRESOLVED'
    elif not visible:
        status = 'NO_ADMISSIBLE_PRIOR_CONTEXT'
    elif diagnostic:
        status = 'DIFFERENTIATING_RECORDS'
    else:
        status = 'NOT_DISTINGUISHED'
    if candidates:
        tasks.add(status)
        for ev in evidence:
            if ev.id in diagnostic:
                tasks.add('TEST_DIFFERENCE.' + ev.source)
        for hid, ids in against.items():
            if ids:
                tasks.add('CHALLENGE_EXPLANATION.' + hid)
    return {'status': status, 'target_record': current, 'visible_record_ids': visible,
            'excluded_records': blocked, 'diagnostic_action_ids': diagnostic, 'contradictions': against,
            'coverage': generation_checklist(hs), 'task_ids': sorted(PREFIX + k for k in tasks)}


def attach(result, review, proposals):
    """Project earlier first-person records and redo each affected source cut."""
    requested = _proposals(proposals if proposals is not None else [])
    root = result['origin_master_action_ledger']
    actions = {a['action_id']: a for a in root['actions']}
    actor_root = result.get('all_participant_actor_root') or {}
    raw = {a['action_id']: a for a in actor_root.get('actions', [])}
    network = result.get('real_world_fact_context_network') or {}
    context = {r['action_id']: r for r in network.get('fact_context_rows', ())}
    signatures = defaultdict(list)
    for i, row in enumerate(network.get('prior_agreement_knowledge_inquiries', ())):
        signatures[row['later_action_id']].append(i)
    docs = {d['doc_id']: d for d in result['machine_context_intake']['sources']}
    origins = groups(list(docs.values()))
    positions, roles, owners, aliases, cache = defaultdict(list), {}, defaultdict(set), defaultdict(set), {}
    declared_roles = defaultdict(set)
    for person in actor_root.get('participants', []):
        for role in person.get('case_roles', []):
            case, local = role.get('case_id'), role.get('local_actor_id')
            if local and role.get('source_field') == 'actors' and role.get('role'):
                declared_roles[case or actor_root.get('declared_root_case_id'), local].add(role['role'])
            if case and local:
                owners[case, local].add(person['actor_id'])
                aliases[case].add(local)
    for aid, a in actions.items():
        supplied_rid = raw.get(aid, {}).get('ambiguous_record_number', a['record_id'])
        positions[a['case_id'], supplied_rid].append(aid)
        identity = _identity(a, raw.get(aid, {}))
        if identity and owners[a['case_id'], identity[1]] == {identity[0]}:
            label = re.match(_ACTOR, str(a.get('original_human_context') or ''))
            declared = declared_roles[a['case_id'], identity[1]]
            if not label or not declared or declared == {label[0]}:
                roles[aid] = identity

    def locate(aid):
        if aid not in cache:
            a = actions[aid]
            cache[aid] = _evidence(a, roles[aid], review['by_action'], docs, origins,
                                   aliases[a['case_id']] - {roles[aid][1]})
        return cache[aid]

    views = {}
    effects = review['origin_removal_effects']
    for aid, a in actions.items():
        ctx = context.get(aid, {})
        refs = ctx.get('reported_knowledge_refs') or []
        flow = ctx.get('reported_benefit_flow_id')
        invalid_refs = ctx.get('knowledge_reference_format_pending')
        if not (refs or flow or signatures.get(aid) or requested or invalid_refs):
            continue
        if ctx and ctx['source_record_digest'] != a['source_record_digest']:
            raise AssertionError('PERSPECTIVE_SOURCE_DRIFT')
        case = a['case_id']
        identity = roles.get(aid)
        key = (case, a['record_id'], identity[1] if identity else None)
        candidates = requested.pop(key, []) if len(positions[key[:2]]) == 1 else []
        if not (refs or flow or signatures.get(aid) or candidates or invalid_refs):
            continue
        base = set()
        if flow:
            base.add('TRACE_BENEFIT_FLOW')
        if signatures.get(aid):
            base.add('CHECK_SIGNATURE_AND_NOTICE')
        if not identity:
            base.add('RESOLVE_ACTOR')
        if not candidates:
            base.add('REQUEST_ALTERNATIVES')
        cutoff = a.get('occurred_at')
        prior = {}
        expected = {rid for h in candidates for rid in h['predictions']}
        declared = {r for r in refs if _text(r)}
        if invalid_refs or not all(map(_text, refs)):
            base.add('CHECK_REFERENCE_FORMAT')
        for rid in sorted(declared | expected):
            matches = positions[case, rid]
            pid = matches[0] if len(matches) == 1 else None
            row = {'action_id': None, 'pending': [], 'anchors': []}
            prior[rid] = row
            if rid not in declared:
                row['pending'].append('NO_DECLARED_KNOWLEDGE_LINK')
            elif not pid:
                row['pending'].append('NO_UNIQUE_SAME_CASE_RECORD')
            elif not identity or roles.get(pid) != identity:
                row['pending'].append('DIFFERENT_OR_UNBOUND_ACTOR')
            else:
                event = actions[pid].get('occurred_at')
                made = raw[pid].get('created_at')
                if not all(map(_clock, (event, cutoff, made))):
                    row['pending'].append('INCOMPLETE_CLOCKS')
                elif not (_before(event, cutoff) and _before(made, cutoff) and _order(event, made)):
                    row['pending'].append('NOT_STRICTLY_PRIOR')
                else:
                    admitted, withheld = [], defaultdict(set)
                    for x in locate(pid):
                        issues = _prior_source_issues(docs[x['doc_id']], x, event, cutoff)
                        if issues:
                            withheld[x['doc_id']].update(issues)
                        else:
                            admitted.append(x)
                    if withheld:
                        row['withheld_source_ids'] = sorted(withheld)
                        row['withheld_source_reasons'] = {did: sorted(withheld[did]) for did in sorted(withheld)}
                        if not admitted:
                            row['pending'].extend(sorted(set().union(*withheld.values())))
                    row.update(action_id=pid, occurred_at=_local_stamp(event), created_at=_local_stamp(made),
                               statement=actions[pid]['original_human_context'], anchors=admitted)
        target = locate(aid) if identity else []
        dated_target = [x for x in target if all(_order(a.get('occurred_at'), t)
                         for t in docs[x['doc_id']].get('reported_formation_times', {}).values())]
        if len(dated_target) != len(target):
            base.add('CHECK_TARGET_DATE')
            target = dated_target
        stamp = raw.get(aid, {}).get('created_at')
        if stamp is not None and not _order(a.get('occurred_at'), stamp):
            base.add('CHECK_TARGET_DATE')
            target = []
        before = _compare(candidates, prior, target, base)
        # Statements are for the filtered view only. The ledger and original
        # positions remain available separately for a full-context check.
        local = identity[1] if identity else None
        questions = [q.format(agent_name=local) for q in (SITUATION_PERCEPTION_QUESTION,
                     AVAILABLE_OPTIONS_QUESTION, PERSON_BY_SITUATION_QUESTION)] if local else []
        views[aid] = dict(before, actor_id=local, case_id=case, action_id=aid,
            source_record_digest=a['source_record_digest'], target_anchors=target,
            as_of=a.get('occurred_at'), questions=questions,
            proposed_hypotheses=[dict(h, predictions={k:v for k,v in h['predictions'].items()
                                 if k in before['visible_record_ids']}) for h in candidates],
            prior_records={rid:{k:v for k,v in row.items() if k!='statement'} for rid,row in prior.items()},
            visible_statements={rid:prior[rid]['statement'] for rid in before['visible_record_ids']},
            benefit_flow_lead=flow, signature_inquiry_indices=signatures.get(aid, []),
            actual_knowledge=None, actual_benefit=None, actual_motive=None, selected_hypothesis=None)
        cuts = {x['origin'] for row in prior.values() for x in row['anchors']} | {x['origin'] for x in target}
        for group in sorted(cuts):
            after = _compare(candidates, prior, target, base, group)
            if before == after:
                continue
            event = effects.setdefault(group, {'changed_action_states': {}, 'changed_rule_states': {},
                                               'reevaluated_rule_ids': []})
            event.setdefault('changed_perspectives', {})[aid] = after
    review['actor_perspectives'] = {'by_action':views, 'unbound_targets':[
        {'case_id':case, 'record_id':rid, 'actor_id':actor, 'reason':'NO_UNIQUE_CASE_ACTION_ACTOR'}
        for case,rid,actor in sorted(requested)], 'decision_owner':'USER', 'hypotheses_are_observations':False}
    # Existing source-bound purpose maps also run when no host hypotheses were supplied.
    import dossier_perspective
    dossier_perspective.attach(result, review, origins)
    # Ask in each hypothetical actor's frame, never the user's decision frame.
    for row in views.values():
        actor = row.get('actor_id')
        if actor:
            row['goal_comparison'] = dict(question=BEST_OPTION_PERCEPTION_QUESTION.format(agent_name=actor),
                hypothesis_ids=[h['id'] for h in row['proposed_hypotheses']],
                selected_action=None, conditional_only=True)


def perspective_scope(branch, action, view):
    """A source can concern several parties. Only its performer owns the view."""
    if not branch or not action or not view or not view.get('actor_id'):
        return False
    actors = action['actor_ids']
    subject = branch.get('explicit_source_subject_id_not_assignment')
    return (not branch.get('explicit_scope_conflict_with_original_action')
            and len(actors) == 1 and subject in (None, actors[0])
            and branch.get('case_scope') in (None, action['case_id'])
            and all(view[key] == action[key] for key in ('action_id', 'case_id', 'source_record_digest')))


def route_feedback(review, inventory, route_index, epoch, actions):
    """Join one source cut to consumer scopes. Count only changes in review work."""
    from professional_skill_graph import window
    from xiantian_dependency_weights import compare_measurements
    views = review['actor_perspectives']['by_action']
    direct, material = defaultdict(set), defaultdict(set)
    scopes = {b['branch_id']: b for b in inventory}
    for branch in inventory:
        for action in branch['exact_original_action_source_scope_records']:
            aid = action['action_id']
            if perspective_scope(branch, action, views.get(aid)):
                direct[aid].add(branch['branch_id'])
    for branch in route_index['rows']:
        for link in branch.get('projected_condition', {}).get('links', []):
            aid = link['action_id']
            if perspective_scope(scopes.get(branch['branch_id']), actions.get(aid), views.get(aid)):
                material[aid].add(branch['branch_id'])
    out = {}
    for group, change in review['origin_removal_effects'].items():
        for aid, after in change.get('changed_perspectives', {}).items():
            before = views[aid]
            def measure(row):
                return window(actions[aid], epoch, row['task_ids'], [], 'actor_context_review_tasks')
            delta = compare_measurements(measure(before), measure(after), before['status'], after['status'])
            def changed(field):
                left, right = before.get(field, {}), after.get(field, {})
                return sorted(k for k in left.keys() | right.keys() if left.get(k) != right.get(k))
            out.setdefault(group, {})[aid] = {
                'direct_review_branch_ids':sorted(direct[aid]),
                'material_only_branch_ids':sorted(material[aid] - direct[aid]),
                'prior_evidence_changed':before['visible_record_ids'] != after['visible_record_ids'],
                'counterevidence_changed':before['contradictions'] != after['contradictions'],
                'changed_counterevidence_hypothesis_ids': changed('contradictions'),
                'changed_relevance_hypothesis_ids': changed('related_only'),
                'task_change':delta, 'review_only': True}
    return out
