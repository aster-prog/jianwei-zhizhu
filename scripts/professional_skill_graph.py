"""Action-bound review operators. Inputs are existing ledger and source records.

These are local computations, not calls to language models. The outputs govern
review work only. A count of open checks has no evidentiary or legal meaning.
"""
from collections import defaultdict, Counter
from hashlib import sha256
from datetime import datetime
import json
import re

from fact_temporal_context import relative
from xiantian_proposition_review import POS, NEG
from xiantian_dependency_weights import measurement, compare_measurements

# Each method has an independently addressable result (see SKILL_PATHS.md).
OPERATORS = (
    'investigation', 'prosecution', 'evidence_plan', 'evidence_evaluation',
    'norm_validity', 'china_law', 'research_sources', 'chronology',
    'claim_chart', 'research_start', 'case_brief', 'research_coach',
    'answer_audit', 'evidence_chronology', 'inconsistencies', 'red_team',
    'deadline_basis', 'foreign_law', 'file_analysis', 'text_provenance',
    'intake', 'deadlines', 'transfer',
)
STAGE = {
    'INVESTIGATION': 'INVESTIGATION', 'CRIMINAL_INVESTIGATION': 'INVESTIGATION',
    '侦查': 'INVESTIGATION', '审查起诉': 'PROSECUTION', 'REVIEW_PROSECUTION': 'PROSECUTION',
    'PROSECUTION_REVIEW': 'PROSECUTION', '审判': 'TRIAL', 'TRIAL': 'TRIAL',
    'CASE_ACCEPTED': 'ACCEPTANCE', '受理': 'ACCEPTANCE', 'FINAL_JUDGMENT': 'FINAL',
    '终审裁判': 'FINAL', 'APPEAL': 'APPEAL', '上诉': 'APPEAL',
    'SERVICE': 'SERVICE', '送达': 'SERVICE', 'HEARING': 'HEARING', '开庭': 'HEARING',
    'RETRIAL_ORDER': 'RETRIAL_ORDER', '裁定再审': 'RETRIAL_ORDER',
    'RETRIAL_APPLICATION': 'RETRIAL_APPLICATION', '申请再审': 'RETRIAL_APPLICATION',
}


def digest(x):
    return sha256(json.dumps(x, ensure_ascii=False, sort_keys=True,
                             separators=(',', ':')).encode()).hexdigest()


def day(value):
    # Partial dates are useful for ordering intervals, not for clock arithmetic.
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}(?:[T ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)?)?', value):
        return None
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00')).date()
    except ValueError:
        return None


def source_checkpoint(a, epoch, source_ids, fields):
    """Stable handles survive context compaction. Never restore by substring."""
    return {'epoch': epoch, 'action_id': a['action_id'], 'case_id': a['case_id'],
            'source_record': a['source_record_digest'], 'actor_ids': a['actor_ids'],
            'event': a.get('occurred_at'), 'text_hash': digest(a.get('original_human_context')),
            'requested_ids': list(a.get('evidence_refs') or []),
            'field_ids': [[d, f['field_id'], f['content_sha256']]
                          for d in source_ids for f in fields[d]]}


def restore(checkpoint, a, corpus):
    sources = {s['doc_id']: s for s in corpus['sources']}
    ids = same_case_documents(a, sources)
    fields = {i: sources[i]['machine_fields'] for i in ids}
    current = source_checkpoint(a, corpus['corpus_sha256'], ids, fields)
    if (not corpus['search_open'] or digest(current) != digest(checkpoint) or
            any(sha256(f['exact_supplied_text'].encode()).hexdigest() != f['content_sha256']
                for doc in fields.values() for f in doc)):
        raise AssertionError('SOURCE_CHECKPOINT_STALE')
    return [sources[d] for d in ids]


def same_case_documents(a, sources):
    return sorted({i for i in a.get('evidence_refs') or [] if i in sources and
                   a.get('case_id') and a['case_id'] != 'UNKNOWN_CASE' and sources[i].get('case_id') == a['case_id']
                   and not sources[i].get('blocking_issues')})


def law_checks(mentions, receipts):
    """Separate identity, location, version, text, application and entailment."""
    out = []
    for i, m, check in mentions:
        versions = check['versions']
        unique = len(m['candidate_instruments']) == 1
        locations = [v for v in versions if v.get('clause_digest')]
        eligible = [v for v in locations if v['in_recorded_window'] and not v['overlapping_windows']]
        selected = eligible[0] if unique and len(eligible) == 1 else None
        pins = [j for j in selected['exact_text_receipt_indices']
                if receipts[j]['status'] == 'EXACT_DIGEST' and receipts[j].get('raw_document_match') is True] if selected else []
        out.append({'mention': i, 'unique_title': unique,
                    'catalog_clause': bool(unique and m['article_key'] and locations),
                    'time_candidate': selected['version_id'] if selected else None,
                    'matching_originals': pins,
                    'subdivision_pending': bool(m.get('paragraph') or m.get('item')),
                    'application': None, 'entailment': None})
    return out


def time_checks(a, raw, r):
    occurred, created = a.get('occurred_at'), raw.get('created_at')
    at, formed = day(occurred), day(created)
    hearing = day((r.get('target') or {}).get('hearing'))
    return {'event': occurred, 'creation': created, 'order': relative(occurred, created),
            'creation_minus_event_days': (formed - at).days if formed and at else None,
            'hearing_minus_event_days': (hearing - at).days if at and hearing else None,
            'start_candidate': at.isoformat() if at and r.get('kind') == 'DOCUMENT_RECEIPT'
                               and r.get('state') == 'SUPPORT_ONLY' else None,
            'legal_start': None, 'legal_due': None}


def record_questions(a, r, docs, conflicts):
    anchors = r.get('anchors', [])
    selected = [i for i, x in enumerate(anchors) if x['status'] in (POS, NEG)]
    if any(anchors[i]['doc_id'] not in docs for i in selected):
        raise AssertionError('PROFESSIONAL_RECORD_SCOPE_DRIFT')
    omitted = [k for k in ('case_id', 'actor_ids', 'occurred_at', 'original_human_context')
               if not a.get(k)]
    omitted += list(r.get('pending') or [])
    if not day(a.get('occurred_at')):
        omitted.append('EXACT_EVENT_DAY')
    if len(a['actor_ids']) != 1:
        omitted.append('UNIQUE_ACTOR')
    if not docs:
        omitted.append('MATCHED_SOURCE')
    if set(a.get('evidence_refs') or []) - set(docs):
        omitted.append('UNBOUND_REFERENCE')
    if not r:
        omitted.append('TYPED_PROPOSITION')
    state = r.get('state', 'UNKNOWN')
    answerable = bool(selected and not omitted and not conflicts and
                      state in ('SUPPORT_ONLY', 'COUNTER_ONLY'))
    # A query is a local immutable reference to the verbatim proposition.
    # Text, including negation, is never exported to lookup providers.
    return {'clarification': sorted(set(omitted)), 'answerable_as_report': answerable,
            'query_rewrite': [a['case_id'], a['actor_ids'], a.get('occurred_at'),
                              a['action_id'], digest(a.get('original_human_context'))],
            'context_relevance': dict(sorted(Counter(x['status'] for x in anchors).items())),
            'unsupported_answer_risk': not answerable, 'citations': selected,
            'rejected_or_other_voice': len(anchors) - len(selected), 'real_world_answer': None}


def dependent_tasks(state, rules):
    tasks = {
        'UNKNOWN': {'RECORD.LOCATE_ORIGINAL', 'CHALLENGE.SEEK_BOTH_SIDES'},
        'SUPPORT_ONLY': {'RECORD.VERIFY_SUPPORT', 'CHALLENGE.SEEK_COUNTER'},
        'COUNTER_ONLY': {'RECORD.VERIFY_COUNTER', 'CHALLENGE.SEEK_SUPPORT'},
        'CONFLICT': {'RECORD.VERIFY_SUPPORT', 'RECORD.VERIFY_COUNTER', 'CHALLENGE.RECONCILE'},
    }[state].copy()
    tasks.update('PROCEDURE.' + status + '.' + rid for rid, status in rules.items())
    return tasks


def window(a, epoch, tasks, docs, indicator='professional_review_tasks'):
    return measurement(a['action_id'], epoch, digest([a['case_id'], a['actor_ids']]),
                       indicator, 'CONDITIONAL_TASK_WINDOW_COUNT',
                       len(tasks), status='EXACT_CONDITIONAL', option_ids=tasks, sources=docs)


def impact(a, epoch, state, rules, effects, docs, origins, perspective=None):
    """Hold non-proposition work fixed and withdraw the origin from every rule."""
    indicator = 'proposition_dependent_review_tasks'
    context = set((perspective or {}).get('task_ids', []))
    before = window(a, epoch, dependent_tasks(state, rules) | context, docs, indicator)
    out = {}
    for group, effect in effects:
        after_state = effect['changed_action_states'].get(a['action_id'], state)
        after_rules = {k: effect['changed_rule_states'].get(k, {}).get('after', s)
                       for k, s in rules.items()}
        revision = effect.get('changed_perspectives', {}).get(a['action_id'])
        after_context = set(revision['task_ids']) if revision else context
        after = window(a, epoch, dependent_tasks(after_state, after_rules) | after_context,
                       [d for d in docs if origins[d] != group], indicator)
        out[group] = compare_measurements(before, after, state, after_state)
    return out


def action_review(a, raw, stage, epoch, docs, origins, micro, r, rules, effects, checks, requests,
                  foreign, relation, previous, perspective=None):
    tasks = set()
    unknown_docs = sorted(set(a.get('evidence_refs') or []) - set(docs))
    conflicts = len(micro.get('conflict_paths') or [])
    qa = record_questions(a, r, docs, conflicts)
    clocks = time_checks(a, raw, r)
    state = r.get('state', 'UNKNOWN')
    tasks.update(dependent_tasks(state, rules))
    tasks.update((perspective or {}).get('task_ids', []))
    tasks.update('INTAKE.' + task for task in micro.get('review_tasks', []))
    if unknown_docs or not docs:
        tasks.add('INTAKE.CHECK_UNBOUND_SOURCES')
    if qa['clarification']:
        tasks.add('RECORD.CLARIFY_SCOPE')
    if not qa['answerable_as_report']:
        tasks.add('CHALLENGE.WITHHOLD_UNSUPPORTED_ANSWER')
    if conflicts or r.get('same_origin_conflicts'):
        tasks.add('CHALLENGE.COMPARE_SOURCE_VIEWS')
    roots = sorted({origins[d] for d in docs})
    if len(roots) < 2:
        tasks.add('RECORD.SEEK_SEPARATE_ORIGIN')
    else:
        tasks.add('RECORD.VERIFY_INDEPENDENCE')
    if clocks['order'] == 'AFTER':
        tasks.add('TIME.REVIEW_PREEXISTING_RECORD')
    if clocks['hearing_minus_event_days'] is not None and clocks['hearing_minus_event_days'] < 0:
        tasks.add('TIME.CHECK_POST_HEARING_DATE')
    missing_clock = []
    if r.get('kind') == 'DOCUMENT_RECEIPT' or stage in ('SERVICE', 'APPEAL', 'ACCEPTANCE', 'FINAL', 'RETRIAL_APPLICATION'):
        if not clocks['start_candidate']:
            missing_clock.append('TRIGGER')
        missing_clock.extend(['SERVICE_EFFECT', 'GOVERNING_RULE', 'EXCEPTIONS', 'CALENDAR'])
        tasks.update('TIME.VERIFY_' + f for f in missing_clock)
    if stage == 'RETRIAL_APPLICATION':
        tasks.add('PROCEDURE.SEEK_SEPARATE_RETRIAL_ORDER')
    if stage == 'RETRIAL_ORDER':
        tasks.add('PROCEDURE.VERIFY_DISPOSITION_AND_SCOPE')
    if not stage:
        tasks.add('PROCEDURE.IDENTIFY_STAGE')
    investigation = ['INTERVIEW', 'CUSTODY_RECORD', 'ARREST_REVIEW'] if stage == 'INVESTIGATION' else []
    prosecution = ['FILE_ACCESS', 'INTERVIEW', 'COLLECT', 'VERIFY', 'OPINION',
                   'EXCLUSION', 'REMEDY'] if stage == 'PROSECUTION' else []
    tasks.update('CRIMINAL.' + t for t in investigation + prosecution)
    if foreign:
        tasks.update(['REGION.VERIFY_CONNECTING_FACT', 'REGION.CHECK_LOCAL_ORIGINAL'])
    if relation:
        tasks.add('HANDOFF.CHECK_SENDER_RECEIVER')
    if checks:
        if any(not c['catalog_clause'] for c in checks):
            tasks.add('LAW.VERIFY_INSTRUMENT_AND_CLAUSE')
        if any(not c['time_candidate'] for c in checks):
            tasks.add('LAW.REBUILD_VERSION_HISTORY')
        if any(c['subdivision_pending'] for c in checks):
            tasks.add('LAW.VERIFY_SUBDIVISION')
        tasks.update(['LAW.CHECK_EXCEPTIONS', 'LAW.CHECK_ENTAILMENT'])
    pending = [q['source_request_id'] for q in requests if not q.get('article_text')]
    if pending or any(not c['matching_originals'] for c in checks):
        tasks.add('LAW.OBTAIN_OFFICIAL_ORIGINAL')
    paths = {k: len(v) for k, v in (a.get('responsibility_exact_path_ids_by_domain') or {}).items()}
    if paths.get('PERSONAL_CRIMINAL'):
        tasks.add('CRIMINAL.TEST_ALTERNATIVE_EXPLANATIONS')
    op = {
        'investigation': investigation, 'prosecution': prosecution,
        'evidence_plan': {'missing_ids': unknown_docs, 'clarify': qa['clarification']},
        'evidence_evaluation': {'origin_groups': roots, 'verified_independent': None,
                                'support_and_counter': r.get('minimal_cuts_by_sign', {})},
        'norm_validity': [c['time_candidate'] for c in checks],
        'china_law': checks, 'research_sources': pending,
        'chronology': {'stage_reported': stage, 'previous_strictly_earlier': previous,
                       'order_is_not_causation': True},
        'claim_chart': {'rule_states': rules, 'paths_by_domain': paths,
                        'record_state': state, 'elements_proved': None},
        'research_start': qa['query_rewrite'], 'case_brief': {
            'case_id': a['case_id'], 'action_id': a['action_id'], 'record_id': a['record_id'],
            'status': state, 'determination': None},
        'research_coach': (r.get('review_checks') or {}).get('decisive_material'),
        'answer_audit': qa, 'evidence_chronology': clocks,
        'inconsistencies': {'internal_origin': r.get('same_origin_conflicts', []),
                            'view_conflicts': conflicts, 'opposite_content': state == 'CONFLICT'},
        'red_team': impact(a, epoch, state, rules, effects, docs, origins, perspective),
        'deadline_basis': missing_clock,
        'foreign_law': {'case_review_triggered': foreign, 'applicable_law': None},
        'file_analysis': {'same_scope_docs': docs, 'views': len(micro.get('anchor_ids', []))},
        'text_provenance': qa['citations'],
        'intake': {'actor_ids': a['actor_ids'], 'event_time': a.get('occurred_at'),
                   'source_root': a.get('source_root')},
        'deadlines': {'trigger_candidate': clocks['start_candidate'], 'deadline': None},
        'transfer': {'named_relations': relation, 'receipt_confirmed': None},
    }
    if set(op) != set(OPERATORS):
        raise AssertionError('INCOMPLETE_OPERATOR_SET')
    return {'operators': op, 'task_window': window(a, epoch, tasks, docs)}


def build(result, terminal, forensic):
    corpus = terminal['machine_context_intake']
    epoch = corpus['corpus_sha256']
    if forensic['source_epoch_sha256'] != epoch:
        raise AssertionError('PROFESSIONAL_SOURCE_SCOPE_DRIFT')
    actions = {a['action_id']: a for a in result['origin_master_action_ledger']['actions']}
    raw = {a['action_id']: a for a in (result.get('all_participant_actor_root') or {}).get('actions', [])}
    sources = {s['doc_id']: s for s in corpus['sources']}
    fields = {d: s['machine_fields'] for d, s in sources.items()}
    origins = {d: row['possible_origin_group'] for d, row in forensic['by_document'].items()}
    review = ((terminal.get('xiantian_dynamic_conduction') or {}).get('dependency_weight_contract')
              or {}).get('proposition_review') or {}
    rules, effects, law, requests = (defaultdict(dict), defaultdict(list), defaultdict(list), defaultdict(list))
    rule_members = defaultdict(set)
    for rid, rule in review.get('rules', {}).items():
        for x in rule['inputs']:
            if x['action_id'] in actions:
                rule_members[rid].add(x['action_id'])
                rules[x['action_id']][rid] = rule['state']
    for group, event in review.get('origin_removal_effects', {}).items():
        affected = set(event['changed_action_states']) | set(event.get('changed_perspectives', {}))
        for rid in event['changed_rule_states']:
            affected.update(rule_members[rid])
        for aid in sorted(affected):
            effects[aid].append((group, event))
    cites = (terminal.get('constitutional_authority_reverse') or {}).get('source_citation_reviews') or {}
    for i, m in enumerate(cites.get('mentions', [])):
        for check in m['action_checks']:
            law[check['action_id']].append((i, m, check))
    resolution = (result.get('legal_authority_universe') or {}).get('official_article_resolution') or {}
    for q in resolution.get('requests', []):
        requests[q['action_id']].append(q)
    cases = (result.get('case_family_network') or {}).get('case_matrix') or []
    related = {row['case_id']: {k: row[k] for k in ('parent_case_id', 'review_case_id')
                                if row.get(k) and row[k] != row['case_id']} for row in cases}
    chronology = defaultdict(lambda: defaultdict(list))
    for aid, a in actions.items():
        d = day(a.get('occurred_at'))
        if d:
            chronology[a['case_id']][d.isoformat()].append(aid)
    order, prev = {}, {}
    for case, dates in sorted(chronology.items()):
        prior = None
        order[case] = []
        for when, ids in sorted(dates.items()):
            order[case].append({'day': when, 'actions': sorted(ids)})
            for aid in ids:
                prev[aid] = prior
            prior = when
    out = {}
    for aid, a in actions.items():
        root = raw.get(aid, {})
        if root and (root.get('source_record_digest') != a['source_record_digest'] or root.get('case_id') != a['case_id']):
            raise AssertionError('PROFESSIONAL_ACTION_SCOPE_DRIFT')
        docs = same_case_documents(a, sources)
        stage = STAGE.get(str(root.get('behavior_type', '')).strip().upper())
        perspective = review.get('actor_perspectives', {}).get('by_action', {}).get(aid)
        row = action_review(a, root, stage, epoch, docs, origins, forensic['by_action'][aid],
                            review.get('by_action', {}).get(aid, {}), rules[aid], effects[aid],
                            law_checks(law[aid], cites.get('receipt_audits', [])), requests[aid],
                            (result.get('foreign_litigation') or {}).get('activated') is True,
                            related.get(a['case_id'], {}), prev.get(aid), perspective)
        if perspective:
            row['actor_perspective'] = perspective
        row['checkpoint'] = source_checkpoint(a, epoch, docs, fields)
        out[aid] = row
    # Separate denominators. A missing source, an untyped action and a
    # rejected citation cannot compensate for one another in a total score.
    audit = {
        'action_count': len(actions),
        'untyped_actions': sorted(actions.keys() - review.get('by_action', {}).keys()),
        'unresolved_material': sorted(aid for aid, row in out.items()
            if row['operators']['evidence_plan']['missing_ids'] or not row['operators']['file_analysis']['same_scope_docs']),
        'undated_or_partial': sorted(aid for aid, a in actions.items() if not day(a.get('occurred_at'))),
        'answer_withheld': sorted(aid for aid, row in out.items()
            if not row['operators']['answer_audit']['answerable_as_report']),
        'unassigned_mentions': [i for i,m in enumerate(cites.get('mentions', [])) if not m['action_checks']],
        'unresolved_version_checks': sum(not c['time_candidate'] for row in out.values()
                                         for c in row['operators']['china_law']),
    }
    return {'contract_id': 'JWZ_PROFESSIONAL_SKILL_GRAPH_V1', 'audit': audit, 'source_epoch_sha256': epoch,
            'chronology_by_case': order, 'by_action': out, 'operator_ids': list(OPERATORS),
            'task_counts_are_not_evidence_weights': True, 'external_model_used': False}
