"""Local, reproducible record comparisons under the one Xiantian source lock.

Each result describes what a supplied record says. It never proves service,
validity, authorship, intent or responsibility. No network or model side effects.
"""
from collections import defaultdict
from datetime import date
import re

from rapidfuzz.distance import Levenshtein

from machine_context_corpus import capsule, sha_text, _byte_map
import xiantian_dependency_weights as weights

POS = 'EXACT_CONTENT_SUPPORT_RECORDED_NOT_FACT'
NEG = 'EXACT_COUNTERCONTENT_RECORDED_NOT_FACT'
TYPED = ('SERVICE_RECEIPT_REQUEST', 'NONATTENDANCE_WITHDRAWAL_RECORD',
         'DOCUMENT_RECEIPT', 'DOCUMENT_SUBMISSION')
_ACTOR = r'原告|被告|申请人|被申请人|上诉人|被上诉人|赔偿请求人|赔偿义务机关|第三人|诉讼代理人'
_RECORD = re.compile(
    rf'(?P<role>{_ACTOR})(?P<polarity>并未|未|没有|已经|已)?'
    r'(?P<verb>收到|签收|递交|提交)(?:了)?'
    r'(?:编号(?:为)?(?P<number>[A-Za-z0-9\u4e00-\u9fff()（）_-]{1,60}?)的)?'
    r'(?:(?P<hearing>\d{4}(?:-\d{2}-\d{2}|年\d{1,2}月\d{1,2}日))开庭的?)?'
    r'(?P<object>传票|开庭通知书?|起诉状副本|裁定书|决定书|判决书|申请书|答辩状|证据清单|送达回证|送达回执)'
    r'(?:[（(]编号[：:]?(?P<suffix>[A-Za-z0-9\u4e00-\u9fff_-]{1,60})[）)])?[。；]?')
_BODY = re.compile(r'(?:(?:证据材料|证据目录|审理经过|本院查明|经审理查明|法院查明|经查明|判决如下|裁定如下)[：:]\s*)?'
                   r'(?P<day>\d{4}(?:-\d{2}-\d{2}|年\d{1,2}月\d{1,2}日))\s+'
                   r'(?P<actor>[^\s：:]+)[ \t：:]+(?P<content>.+)')
_STATES = {(False, False): 'UNKNOWN', (True, False): 'SUPPORT_ONLY',
           (False, True): 'COUNTER_ONLY', (True, True): 'CONFLICT'}
_TASKS = {
    'UNKNOWN': ['OBTAIN_MATCHED_ORIGINAL', 'SEEK_OPPOSING_RECORD'],
    'SUPPORT_ONLY': ['CHECK_SUPPORT_ORIGINAL', 'SEEK_OPPOSING_RECORD'],
    'COUNTER_ONLY': ['OBTAIN_MATCHED_ORIGINAL', 'CHECK_COUNTER_ORIGINAL'],
    'CONFLICT': ['CHECK_SUPPORT_ORIGINAL', 'CHECK_COUNTER_ORIGINAL', 'RECONCILE_CONFLICT']
}


def _day(value):
    try:
        year, month, day = map(int, re.split('[-年月]', value.rstrip('日')))
        return date(year, month, day).isoformat()
    except (ValueError, AttributeError, TypeError):
        return None


def record_sentence(text):
    return _BODY.fullmatch(text)


def parse(text):
    m = _RECORD.fullmatch(text) if isinstance(text, str) else None
    if not m or (m['number'] and m['suffix']):
        return None
    hearing = _day(m['hearing'])
    if m['hearing'] and not hearing:
        return None
    return {'kind': 'DOCUMENT_RECEIPT' if m['verb'] in ('收到', '签收') else 'DOCUMENT_SUBMISSION',
            'role': m['role'], 'verb': m['verb'], 'object': m['object'],
            'number': m['number'] or m['suffix'], 'hearing': hearing,
            'denied': m['polarity'] in ('并未', '没有', '未')}


def missing_keys(spec):
    missing = []
    if not spec['number']:
        missing.append('DOCUMENT_NUMBER')
    if spec['object'] in ('传票', '开庭通知', '开庭通知书'):
        if not spec['hearing']:
            missing.append('HEARING_DATE')
    return missing


def _delta(a, b):
    # Diagnostics only. No similarity cutoff can qualify an anchor.
    if max(len(a), len(b)) > 384:
        return None
    return [[op, i, j, k, l] for op, i, j, k, l in
            Levenshtein.opcodes(a, b) if op != 'equal']


def compare_source(source, action, local, target, day):
    from documentary_source_conduction import _inside_quote
    rows, fields = [], []
    for field in source['machine_fields']:
        if field['field'] != 'body':
            continue
        body = field['exact_supplied_text']
        if not field['structure']['full_text_covered'] or sha_text(body) != field['content_sha256']:
            raise AssertionError('RECORD_REVIEW_SOURCE_DRIFT')
        fields.append({'doc_id': source['doc_id'], 'source_root': source['source_root'],
                       'field_id': field['field_id'], 'field_sha256': field['content_sha256'],
                       'full_field_read': True})
        offsets = _byte_map(body)
        for p in field['structure']['paragraphs']:
            for sent in re.finditer(r'[^。；！？\n]+[。；！？]?', body[p['start']:p['end']]):
                text = sent[0].strip()
                if not text or (target['object'] not in text and local not in text):
                    continue
                start, end = p['start'] + sent.start(), p['start'] + sent.end()
                span = capsule(source, field, start, end, offsets)
                m = record_sentence(text)
                candidate = parse(m['content']) if m else None
                if _inside_quote(body, start) or span['section'] not in ('evidence', 'facts', 'procedure', 'result'):
                    reason = 'QUOTED_OR_DIFFERENT_VOICE'
                elif not m or not candidate:
                    reason = 'UNRESOLVED_EXPRESSION'
                elif m['actor'] != local or target['role'] != candidate['role']:
                    reason = 'DIFFERENT_ACTOR_OR_ROLE'
                elif _day(m['day']) != day:
                    reason = 'DIFFERENT_EVENT_DATE'
                elif missing_keys(target) or missing_keys(candidate):
                    reason = 'INCOMPLETE_OBJECT_KEY'
                elif any(target[k] != candidate[k] for k in target if k != 'denied'):
                    reason = 'DIFFERENT_DOCUMENT_HEARING_OR_ACT'
                else:
                    reason = POS if candidate['denied'] == target['denied'] else NEG
                rows.append({'status': reason, 'same_action_scope_actor_date': reason in (POS, NEG),
                             'source_anchor': {**span, 'exact': span['exact_hit'], 'text_sha256': span['sha256']},
                             'difference_ranges': _delta(action['original_human_context'],
                                                         m['content'] if m else text)})
    return rows, fields


def groups(sources):
    """Conservative transitive clustering. Distinct components need independent verification."""
    parent = {s['doc_id']: s['doc_id'] for s in sources}
    seen = {}
    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for src in sorted(sources, key=lambda s: s['doc_id']):
        did, case = src['doc_id'], src.get('case_id')
        keys = [('doc', did), ('root', src.get('source_root')), ('doc', src.get('intake_parent_doc_id'))]
        keys.append(('byte_identity', (src.get('original_file_machine_receipt') or {}).get('raw_sha256')))
        keys += [('body', f['content_sha256']) for f in src['machine_fields']
                 if f['field'] == 'body' and f['exact_supplied_text'].strip()]
        for kind, value in keys:
            if value:
                a, b = sorted((root(did), root(seen.setdefault((case, kind, value), did))))
                parent[b] = a
    return {did: root(did) for did in parent}


def _weigh(review, epoch):
    signs = review['group_polarities']
    positive = {g for g in signs if POS in signs[g]}
    negative = {g for g in signs if NEG in signs[g]}
    def status(cut):
        return _STATES[not positive.issubset(cut), not negative.issubset(cut)]
    def measure(state, cut):
        ids = _TASKS[state]
        return weights.measurement(review['action_id'], epoch, review['actor_id'] or 'UNBOUND',
            'original_record_review_windows', 'CONDITIONAL_TASK_WINDOW_COUNT',
            len(ids), status='EXACT_CONDITIONAL', option_ids=ids,
            sources=() if cut else [d for ds in review['group_members'].values() for d in ds])
    initial = status(set())
    before = measure(initial, set())
    cuts = {(g,) for g in signs}
    cuts.update(tuple(sorted(s)) for s in (positive, negative) if s)
    effects = []
    for removed in sorted(cuts):
        cut = set(removed)
        after = status(cut)
        effects.append({'remove_origin_groups': list(removed), 'remaining_state': after,
                        'delta': weights.compare_measurements(before, measure(after, cut), initial, after)})
    return {'state': initial, 'same_origin_conflicts': sorted(positive & negative),
            'review_windows': before, 'hypothetical_removals': effects,
            'minimal_cuts_by_sign': {'support': sorted(positive), 'counter': sorted(negative)},
            'evidence_strength': None, 'independence_verified': None, 'fact_established': None}


def register(action, actor, kind, spec, issues, rows, fields, clusters, epoch):
    members, signs = defaultdict(set), defaultdict(set)
    anchors = []
    for row in rows:
        a = row['source_anchor']
        did = a['doc_id']
        if row['status'] in (POS, NEG):
            members[clusters[did]].add(did)
            signs[clusters[did]].add(row['status'])
        anchors.append({k: a[k] for k in ('doc_id', 'field_id', 'field_sha256', 'start', 'end',
                         'section', 'speaker_role', 'original_page_numbers', 'sha256')} |
                       {'status': row['status'], 'difference_ranges': row.get('difference_ranges')})
    rec = {'action_id': action['action_id'], 'record_id': action['record_id'], 'case_id': action['case_id'],
           'actor_id': actor, 'kind': kind, 'target': spec, 'pending': issues,
           'bound_source_ids': sorted(set(action.get('evidence_refs') or [])),
           'source_digest': action['source_record_digest'], 'anchors': anchors,
           'reviewed_fields': [f['field_id'] for f in fields],
           'group_members': {k: sorted(v) for k, v in sorted(members.items())},
           'group_polarities': {k: sorted(v) for k, v in sorted(signs.items())}}
    rec.update(_weigh(rec, epoch))
    rec['review_checks'] = {
        'clarification_fields': list(issues),
        'source_content_examined': bool(fields),
        'relevant_anchored_record_ids': sorted({d for ds in members.values() for d in ds}),
        'rejected_or_unresolved_anchor_indices': [i for i,a in enumerate(anchors) if a['status'] not in (POS,NEG)],
        'answerable_as_recorded_content': rec['state'] in ('SUPPORT_ONLY', 'COUNTER_ONLY'),
        'claim_attribution_verified': None, 'real_world_answerable': None,
        'decisive_material': {
            'SERVICE_RECEIPT_REQUEST': '核对申请原件、提交登记及收件日志，另核实际送达。',
            'NONATTENDANCE_WITHDRAWAL_RECORD': '核对裁定、庭审签到和笔录，另核具体传票与送达时间。',
            'DOCUMENT_RECEIPT': '核对同案同人、同文号及相同庭次的签收原件、签收人身份和相反记录。',
            'DOCUMENT_SUBMISSION': '核对同案提交人、同文号的提交凭据、接收登记和相反记录。'
        }[kind]}

    if spec and spec['hearing'] and spec['kind'] == 'DOCUMENT_RECEIPT':
        day = _day(str(action.get('occurred_at'))[:10])
        rec['days_from_declared_event_to_hearing'] = (
            (date.fromisoformat(spec['hearing']) - date.fromisoformat(day)).days if day else None)
        rec['timely_service_established'] = None
    return rec


def evaluate_rules(reviews, rules):
    """Explicit record-level AND premises, OR exceptions, no inference from absence."""
    if not isinstance(rules, list):
        raise ValueError('record_review_rules must be an array')
    lookup = defaultdict(list)
    for aid, row in reviews.items():
        lookup[row['case_id'], row['record_id']].append(aid)
    result = {}
    for r in rules:
        if not isinstance(r, dict) or set(r) - {'id', 'case_id', 'premises', 'exceptions'}:
            raise ValueError('invalid record review rule')
        rid, case = r.get('id'), r.get('case_id')
        pre, exc = r.get('premises'), r.get('exceptions', [])
        if (not all(isinstance(x, str) and x.strip() for x in (rid, case))
                or rid in result or not pre or not isinstance(pre, list) or not isinstance(exc, list)
                or not all(isinstance(x, str) and x.strip() for x in pre + exc)
                or len(set(pre + exc)) != len(pre + exc)):
            raise ValueError('ambiguous record review inputs')
        inputs = []
        for event in pre + exc:
            matches = lookup[case, event]
            aid = matches[0] if len(matches) == 1 else None
            state = reviews[aid]['state'] if aid else 'UNKNOWN'
            inputs.append({'event_id': event, 'action_id': aid, 'state': state,
                           'role': 'PREMISE' if event in pre else 'EXCEPTION'})
        blocked = [v['event_id'] for v in inputs if
                   v['state'] == ('COUNTER_ONLY' if v['role'] == 'PREMISE' else 'SUPPORT_ONLY')]
        unresolved = [v['event_id'] for v in inputs if v['state'] in ('UNKNOWN', 'CONFLICT')]
        if 'exceptions' not in r:
            unresolved.append(None)
        state = ('CONFLICT' if any(i['state'] == 'CONFLICT' for i in inputs) else
                 'BLOCKED_BY_RECORD' if blocked else 'UNKNOWN' if unresolved else 'RECORD_CONDITIONS_MET')
        result[rid] = {'case_id': case, 'inputs': inputs, 'blocked_by': blocked, 'state': state,
                       'unresolved_event_ids': [i for i in unresolved if i is not None],
                       'exceptions_declared': 'exceptions' in r, 'actual_legal_effect': None,
                       'record_conditions_only': True}
    return result


def propagation(reviews, rules, evaluated):
    """Remove one origin everywhere, including all copies and opposite records.

    Recompute only dependent projections. A joint action is not a bag of
    independent votes, and the same record cannot be withdrawn on just one side.
    """
    affected = defaultdict(dict)
    for aid, row in reviews.items():
        for effect in row['hypothetical_removals']:
            removed = effect['remove_origin_groups']
            if len(removed) == 1 and effect['remaining_state'] != row['state']:
                affected[removed[0]][aid] = effect['remaining_state']
    by_action = defaultdict(set)
    for rid, rule in evaluated.items():
        for item in rule['inputs']:
            if item['action_id']:
                by_action[item['action_id']].add(rid)
    consequences = {}
    for group, changes in sorted(affected.items()):
        impacted = {r for aid in changes for r in by_action[aid]}
        modified = {aid: dict(reviews[aid],state=new) for aid,new in changes.items()}
        changed_rules = {}
        if impacted:
            subset = [r for r in rules if r['id'] in impacted]
            replay = evaluate_rules({**reviews, **modified}, subset)
            changed_rules = {k: {'before':evaluated[k]['state'], 'after':v['state']}
                             for k,v in replay.items() if v['state'] != evaluated[k]['state']}
        consequences[group] = {'changed_action_states':changes, 'reevaluated_rule_ids': sorted(impacted),
                               'changed_rule_states':changed_rules}
    return consequences


def contract(reviews, rules, citations):
    by_doc = defaultdict(set)
    for aid, row in reviews.items():
        for did in row['bound_source_ids']:
            by_doc[did].add(aid)
        row['citation_indices'] = []
    for idx, cite in enumerate(citations.get('mentions', [])):
        for link in cite['action_checks']:
            if link['action_id'] in reviews:
                reviews[link['action_id']]['citation_indices'].append(idx)
    evaluated = evaluate_rules(reviews, rules)
    return {'by_action': reviews, 'actions_by_document': {k: sorted(v) for k,v in sorted(by_doc.items())},
            'origin_removal_effects': propagation(reviews, rules, evaluated),
            'rules': evaluated, 'decision_owner': 'USER',
            'count_is_review_tasks_only': True, 'cross_action_addition_allowed': False}
