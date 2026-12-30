"""Use existing, scoped dossier hypotheses as competing review questions.

Only a source-anchored, reported condition can enter the pre-choice view.
A missing formation date stays explicit. Nothing here identifies an actual
motive, assigns responsibility or upgrades a related observation to support.
"""
from collections import Counter, defaultdict
import re

import actor_perspective as context
from documentary_source_conduction import _inside_quote
from dossier_archive_review import RULES
from dossier_responsibility_review import _token
from machine_context_corpus import capsule, sha_text
from xiantian_evidence_feedback import _qualified_statement
from xiantian_proposition_review import POS

SCOPE = ('volume_id', 'batch_id', 'item_code', 'document_id')
PRIOR = {'duty_before_choice': 'DUTY', 'knowledge_before_choice': 'PRIOR_KNOWLEDGE',
         'available_choice_before_action': 'AVAILABLE_CHOICE'}
SOURCE = 'DOSSIER_PURPOSE_BRANCH_MAP'
_DATE_MENTION = re.compile(r'\d{4}[-./]\d{1,2}[-./]\d{1,2}|(?:\d{4}年)?\d{1,2}月\d{1,2}日')


def _key(obs):
    span = obs['source_anchor']
    return (obs['kind'], obs.get('actor_id'), (obs.get('canonical_action_binding') or {}).get('action_id'),
            obs['event_date'], span['doc_id'], span['start'], span['end'], span['text_sha256'])


def _bound(obs, scope, identity, actions, raw, docs, origins, aliases):
    """Check the original source and the primary actor, not a shared filename."""
    binding = obs.get('canonical_action_binding') or {}
    aid = binding.get('action_id')
    act, original = actions.get(aid), raw.get(aid)
    actor, local = identity
    ref = obs['source_anchor']
    did = ref['doc_id']
    doc = docs.get(did)
    if (not act or not original or not doc or doc.get('blocking_issues') or did not in origins
            or act['case_id'] != scope['case_id'] or doc['case_id'] != scope['case_id']
            or context._identity(act, original) != identity or original.get('primary_actor_id') != actor
            or obs['actor_id'] != actor or binding.get('actor_id') != actor
            or binding.get('record_id') != act['record_id'] or binding.get('source_ref') != did
            or did not in act['evidence_refs'] or ref['source_root'] != doc['source_root']
            or act.get('source_root') not in (did, doc['source_root'])
            or ref['exact'] != act.get('original_human_context')
            or not context._date(obs['event_date']) or context._date(obs['event_date']) != context._date(act.get('occurred_at'))):
        return None
    text = ref['exact']
    # The archive may establish item identity elsewhere in the group.
    # Each individual knowledge claim and the decision need their own
    # unqualified, single-date record naming that material.
    material = RULES.get(scope['item_code'], {}).get('material_aliases', ())
    if (not all(_token(text, x) for x in (local, scope['volume_id'], scope['batch_id'],
                                          scope['document_id'], obs['event_date']))
            or not any(_token(text, name) for name in material)
            or any(_token(text, other) for other in aliases if other != local)
            or _DATE_MENTION.findall(text) != [obs['event_date']]
            or _qualified_statement(text)):
        return None
    fields = [f for f in doc['machine_fields'] if f['field'] == 'body' and f['content_sha256'] == ref['text_sha256']]
    if len(fields) != 1:
        return None
    f = fields[0]
    body = f['exact_supplied_text']
    left, right = ref['start'], ref['end']
    if (not f['structure']['full_text_covered'] or sha_text(body) != f['content_sha256']
            or body[left:right] != text or body[:left].rsplit('\n', 1)[-1].strip()
            or body[right:].split('\n', 1)[0].strip() or _inside_quote(body, left)):
        return None
    span = capsule(doc, f, left, right)
    if span['section'] not in ('unknown', 'evidence', 'procedure', 'facts', 'result') or span['quotation_refs']:
        return None
    anchor = {k: span[k] for k in ('doc_id', 'field_id', 'field_sha256', 'start', 'end', 'section',
                                   'speaker_role', 'original_page_numbers', 'sha256')}
    # POS describes an exact match to the report, never to a proposed motive.
    anchor.update(origin=origins[did], status=POS)
    times = dict(doc.get('reported_formation_times') or {})
    if original.get('created_at') is not None:
        times['action_created_at'] = original['created_at']
    return {'action_id': aid, 'occurred_at': obs['event_date'], 'created_at': original.get('created_at'),
            'formation_times': times, 'statement': text, 'kinds': [obs['kind']], 'pending': [], 'anchors': [anchor]}


def _alternatives(branches, admitted):
    """Retain the original distinction between relevance and adverse records."""
    candidates = []
    for branch in branches:
        related = {admitted[_key(o)] for o in branch['supporting_or_relevant_observations'] if _key(o) in admitted}
        adverse = {admitted[_key(o)] for o in branch['counterevidence_or_conflicting_observations'] if _key(o) in admitted}
        cells = {}
        for rid in sorted(related | adverse):
            if rid in related and rid in adverse:
                cells[rid] = {'relation': '?', 'reason': 'BOTH_LISTS_REVIEW_REQUIRED'}
            elif rid in adverse:
                cells[rid] = {'relation': '-', 'reason': 'COUNTEREVIDENCE_OR_CONFLICT_TO_CHECK'}
            else:
                cells[rid] = {'relation': '?', 'reason': 'RELATED_ONLY_NOT_SUPPORT'}
        candidates.append({'id': branch['branch_id'], 'statement': branch['conditional_purpose_or_mechanism'],
                           'kind': 'direct', 'predictions': cells})
    return candidates


def _evaluate(candidates, prior, target, previous, cut=None):
    # Reuse the same Concordia Document.view and ACHIX matrix for both passes.
    row = context._compare(candidates, prior, target, set(), cut)
    visible = row['visible_record_ids']
    missing = [rid for rid in visible if not prior[rid]['formation_times']]
    tasks = set(row['task_ids'])
    for rid in visible:
        tasks.discard(context.PREFIX + 'CHECK_KNOWLEDGE.' + rid)
        for kind in prior[rid]['kinds']:
            tasks.add(context.PREFIX + 'CHECK_' + kind + '.' + rid)
    for rid in missing:
        tasks.add(context.PREFIX + 'VERIFY_CREATION.' + rid)
    for kind in PRIOR.values():
        if not any(kind in prior[rid]['kinds'] for rid in visible):
            tasks.add(context.PREFIX + 'SEEK_' + kind)
    tasks.update(set(previous.get('task_ids', [])) - {context.PREFIX + 'REQUEST_ALTERNATIVES'})
    row.update(task_ids=sorted(tasks), formation_pending_record_ids=missing,
               related_only={h['id']: [prior[rid]['action_id'] for rid in visible
                             if h['predictions'].get(rid, {}).get('relation') == '?'
                             and row['target_record'] == 'SUPPORT_ONLY'] for h in candidates})
    return row


def attach(result, review, origins):
    """Extend the current review and its group cuts in place, once per action."""
    cases = (result.get('dossier_responsibility_review') or {}).get('by_case', [])
    if not any(c.get('actor_purpose_hypotheses') for c in cases):
        return
    views = review['actor_perspectives']['by_action']
    effects = review['origin_removal_effects']
    actions = {a['action_id']: a for a in result['origin_master_action_ledger']['actions']}
    root = result['all_participant_actor_root']
    raw = {a['action_id']: a for a in root['actions']}
    docs = {d['doc_id']: d for d in result['machine_context_intake']['sources']}
    owners = defaultdict(lambda: defaultdict(set))
    for actor in root['participants']:
        for r in actor.get('case_roles', []):
            if r.get('local_actor_id'):
                owners[r['case_id']][r['local_actor_id']].add(actor['actor_id'])
    counts = Counter((a['case_id'], raw.get(aid, {}).get('ambiguous_record_number', a['record_id']))
                     for aid, a in actions.items())
    hypotheses = [(c, h) for c in cases for h in c.get('actor_purpose_hypotheses', [])]
    assignments = Counter(h['selection_action']['action_id'] for _, h in hypotheses)
    for case, h in hypotheses:
        aid = h['selection_action']['action_id']
        previous = views.get(aid, {})
        if previous.get('proposed_hypotheses') or assignments[aid] != 1 or aid not in actions:
            continue
        actor = h['actor_id']
        identity = context._identity(actions[aid], raw.get(aid, {}))
        cid = case['case_id']
        if (not identity or identity[0] != actor or owners[cid][identity[1]] != {actor}
                or counts[cid, actions[aid]['record_id']] != 1):
            continue
        scope = {'case_id': cid, **{k: h[k] for k in SCOPE}}
        matches = [r for r in case['discrepancy_reviews'] if all(r.get(k) == v and v for k, v in scope.items())]
        if len(matches) != 1 or not matches[0]['item_identity_source_candidate']:
            continue
        records = matches[0]['observations']
        choice = h['actual_selection']
        if (choice not in records or choice['kind'] != 'ACTUAL_SELECTION' or choice['event_date'] != h['choice_date']
                or choice.get('canonical_action_binding') != h['selection_action']):
            continue
        args = (scope, identity, actions, raw, docs, origins, owners[cid])
        target = _bound(choice, *args)
        if not target or any(not context._order(actions[aid]['occurred_at'], t)
                             for t in target['formation_times'].values()):
            continue
        cutoff = context._date(h['choice_date'])
        admitted, prior = {}, {}
        for field, kind in PRIOR.items():
            for obs in h[field]:
                if obs['kind'] != kind or obs not in records:
                    continue
                item = _bound(obs, *args)
                if not item:
                    continue
                rid = actions[item['action_id']]['record_id']
                if not context._text(rid) or counts[cid, rid] != 1 or item['action_id'] == aid:
                    continue
                event = context._date(item['occurred_at'])
                if not event < cutoff:
                    item['pending'].append('NOT_STRICTLY_PRIOR')
                if any(not context._order(actions[item['action_id']]['occurred_at'], t)
                       or context._date(t) >= cutoff
                       for t in item['formation_times'].values()):
                    item['pending'].append('FORMATION_TIME_OUTSIDE_PRIOR_WINDOW')
                # Withhold the source only from the pre-choice perspective.
                # The original archive observation, scope and action stay intact.
                anchor, = item['anchors']
                did = anchor['doc_id']
                issues = context._prior_source_issues(docs[did], anchor,
                    actions[item['action_id']]['occurred_at'], h['choice_date'])
                if issues:
                    item['pending'] = sorted(set(item['pending']) | issues)
                    item['withheld_source_ids'] = [did]
                    item['withheld_source_reasons'] = {did:sorted(issues)}
                    item['anchors'] = []
                if rid in prior:
                    existing = prior[rid]
                    if item['anchors'] != existing['anchors']:
                        existing['pending'].append('AMBIGUOUS_RECORD_ANCHOR')
                    elif kind not in existing['kinds']:
                        existing['kinds'].append(kind)
                else:
                    prior[rid] = item
                if not item['pending']:
                    admitted[_key(obs)] = rid
        prior = dict(sorted(prior.items(), key=lambda x: (x[1]['occurred_at'], x[0])))
        candidates = _alternatives(h['purpose_branch_map']['branches'],
                                   {key: rid for key, rid in admitted.items() if not prior[rid]['pending']})
        if len(candidates) < 2 or len({c['id'] for c in candidates}) != len(candidates):
            continue
        anchors = target['anchors']
        before = _evaluate(candidates, prior, anchors, previous)
        local = identity[1]
        questions = [q.format(agent_name=local) for q in (context.SITUATION_PERCEPTION_QUESTION,
                     context.AVAILABLE_OPTIONS_QUESTION, context.PERSON_BY_SITUATION_QUESTION)]
        views[aid] = dict(before, source=SOURCE, scope=scope, actor_id=local, case_id=cid, action_id=aid,
            source_record_digest=actions[aid]['source_record_digest'], target_anchors=anchors,
            as_of=actions[aid]['occurred_at'], questions=questions, proposed_hypotheses=candidates,
            prior_records={rid: {k: v for k, v in row.items() if k != 'statement'} for rid, row in prior.items()},
            visible_statements={rid: prior[rid]['statement'] for rid in before['visible_record_ids']},
            benefit_flow_lead=previous.get('benefit_flow_lead'), signature_inquiry_indices=previous.get('signature_inquiry_indices', []),
            reported_context_only=True, actual_knowledge=None, actual_benefit=None, actual_motive=None,
            selected_hypothesis=None, **({'separate_context': previous} if previous else {}))
        cuts = {x['origin'] for row in prior.values() for x in row['anchors']} | {x['origin'] for x in anchors}
        if previous:
            cuts.update(g for g, e in effects.items() if aid in e.get('changed_perspectives', {}))
        for group in sorted(cuts):
            earlier = effects.get(group, {}).get('changed_perspectives', {}).get(aid, previous)
            after = _evaluate(candidates, prior, anchors, earlier, group)
            if before != after or earlier is not previous:
                event = effects.setdefault(group, {'changed_action_states': {}, 'changed_rule_states': {},
                                                   'reevaluated_rule_ids': []})
                if earlier is not previous:
                    after['separate_context'] = earlier
                event.setdefault('changed_perspectives', {})[aid] = after
