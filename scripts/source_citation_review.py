"""Rehydrate literal Chinese citations. Supplied text never authorizes an HTTP call."""
from collections import defaultdict
from hashlib import sha256
import re
from datetime import date
from intervaltree import IntervalTree

import clause_index_audit as index
from constitutional_basis_graph import _CN, article_key, _date
from machine_context_corpus import capsule, _byte_map, sha_text

_NUM = _CN[:-1] + '{1,12}'
_LITERAL = re.compile(
    rf'《(?P<title>[^《》\r\n]{{1,100}})》[ \t　]*'
    rf'(?P<article>第{_NUM}条(?:之{_NUM})?)(?!之)'
    rf'(?P<paragraph>第{_NUM}款)?(?P<item>第(?:（{_NUM}）|{_NUM})项)?')
_CANDIDATE = {'WITHIN_RECORDED_VERSION_WINDOW_CANDIDATE_NOT_APPLICABILITY',
              'ON_OR_AFTER_RECORDED_EFFECTIVE_DATE_SUBSEQUENT_CHANGES_AND_TRANSITION_PENDING'}


def _audit_receipt(lookup, query):
    req, out = query['request'], query['result']
    rec = out.get('actual_official_article_receipt') or {}
    if not rec or 'instrument_id' not in req:
        return {'status': 'NO_TEXT_RECEIPT'}
    v = lookup.byvid.get(out.get('version_id'))
    key = req['article_key']
    if not v or v['instrument_id'] != req['instrument_id']:
        return {'status': 'NO_BOUND_VERSION'}
    anchor = next((a for a in v['articles'] if article_key(a['article_id']) == key), None)
    if not anchor or not anchor.get('article_sha256'):
        return {'status': 'NO_PINNED_CLAUSE'}
    # Elysia4 fingerprints normalized metadata. Use the exact UTF-8 digest
    # as the payload so normalized spelling never hides a changed character.
    def row(body_digest):
        return (v['instrument_id'], None, key, None, body_digest, v['official_url'],
                None, anchor['source_status'], v['version_id'])
    pinned = index.fingerprint_metadata([row(anchor['article_sha256'])])
    actual = sha256(rec['article_text'].encode('utf-8')).hexdigest()
    diff = index.compare_index(pinned, [row(actual)])
    if (actual != rec.get('article_sha256') or article_key(rec.get('article_id')) != key
            or rec.get('occurrence_date') != req.get('occurrence_date')
            or rec.get('official_record_url') != out.get('official_url')
            or (req.get('version_id') and req['version_id'] != v['version_id'])):
        return {'status': 'IDENTITY_MISMATCH'}
    return {'status': 'EXACT_DIGEST' if diff['status'] == 'valid' else 'TEXT_CHANGED_REVIEW',
            'pinned_index': pinned['corpus_hash'], 'observed_index': diff['corpus_hash'],
            'changed_clauses': diff['changed_clauses'], 'raw_document_match':
            bool(v.get('raw_sha256') and rec.get('original_sha256') == v['raw_sha256'])}


def version_windows(versions):
    tree = IntervalTree()
    for version in versions:
        start = _date(version.get('effective_from'))
        stop = _date(version.get('effective_until_exclusive'))
        if start and (not version.get('effective_until_exclusive') or (stop and start < stop)):
            tree.addi(start.toordinal(), stop.toordinal() if stop else date.max.toordinal()+1,
                      version['version_id'])
    return tree


def review_citations(lookup, corpus, actions, requests):
    receipts = [_audit_receipt(lookup, q) for q in requests]
    refs = defaultdict(list)
    windows = {}
    for aid, action in actions.items():
        for did in dict.fromkeys(action.get('evidence_refs', [])):
            refs[did].append(aid)
    rows = []
    for src in corpus.get('sources', []):
        if src.get('blocking_issues'):
            continue
        for field in src['machine_fields']:
            text = field['exact_supplied_text']
            if '《' not in text or not field['structure']['full_text_covered']:
                continue
            if sha_text(text) != field['content_sha256']:
                raise AssertionError('CITATION_SOURCE_DIGEST_DRIFT')
            offsets = None
            for match in _LITERAL.finditer(text):
                if offsets is None:
                    offsets = _byte_map(text)
                anchor = capsule(src, field, *match.span(), offsets=offsets)
                key = article_key(match['article'])
                ids = sorted({lookup.canonical(i) for i in lookup.bytitle.get(match['title'], ())})
                bound = []
                for aid in refs[src['doc_id']]:
                    action = actions[aid]
                    if not src.get('case_id') or src['case_id'] != action.get('case_id'):
                        continue
                    when = _date(action.get('occurred_at'))
                    day = when.isoformat() if when else None
                    versions = []
                    if key and len(ids) == 1 and ids[0] in lookup.inst:
                        if ids[0] not in windows:
                            windows[ids[0]] = version_windows(lookup.versions[ids[0]])
                        active = {x.data for x in windows[ids[0]].at(when.toordinal())} if when else set()
                        for v in lookup.find(ids[0], [key], day)['version_candidates']:
                            rel = v['recorded_version_date_relation']
                            linked = [i for i, q in enumerate(requests)
                                      if day and q['request'].get('instrument_id') == ids[0]
                                      and q['request'].get('article_key') == key
                                      and q['request'].get('occurrence_date') == day
                                      and q['result'].get('version_id') == v['version_id']]
                            versions.append({'version_id': v['version_id'], 'date_relation': rel,
                                'in_recorded_window': v['version_id'] in active and rel in _CANDIDATE,
                                'overlapping_windows': len(active) > 1, 'official_url': v['official_url'],
                                'clause_digest': v['article_locators'][0]['article_sha256_at_catalog_check'],
                                'request_indices': linked, 'exact_text_receipt_indices': [
                                    i for i in linked if receipts[i]['status'] == 'EXACT_DIGEST']})
                    bound.append({'action_id': aid, 'event_date': day, 'versions': versions})
                rows.append({'anchor': anchor, **match.groupdict(), 'article_key': key,
                             'candidate_instruments': ids, 'action_checks': bound,
                             'subdivision_verified': None, 'jurisdiction_verified': None,
                             'exception_excluded': None, 'legal_applicability': None,
                             'proposition_entailed': None})
    return {'receipt_audits': receipts, 'mentions': rows, 'source_text_triggers_fetch': False}
