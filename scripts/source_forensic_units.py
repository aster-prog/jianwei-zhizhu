"""Read-only receipt, source lineage, version and exact locator audits.

Only supplied machine representations are compared. An inventory can describe
a closed corpus, but only an open calculation corpus can drive action reviews.
No renderer, OCR, model, network, file I/O or document modification occurs here.
"""
from collections import Counter, defaultdict
from copy import deepcopy
from rapidfuzz.distance import Levenshtein

from machine_context_corpus import _byte_map, capsule, sha_text, sha_value
from xiantian_proposition_review import groups, POS, NEG

CONTRACT_ID = 'JWZ_SOURCE_FORENSIC_UNITS_V1'


def _relation(a, b):
    if a is None or b is None:
        return 'UNKNOWN'
    return 'SAME' if a == b else 'DIFFERENT'


def _edits(a, b):
    """Raw code-point offsets, never normalize or approximate an anchor."""
    if a == b:
        return []
    if max(len(a), len(b)) > 12000:
        return None
    return [list(op) for op in Levenshtein.opcodes(a, b) if op.tag != 'equal']


def _paragraph_index(field):
    # Keep raw paragraph pointers in the corpus. Ignore only the line separator
    # for locating identical text at EOF. Full raw comparisons retain it.
    out = defaultdict(list)
    structure = field['structure']
    sections = {s['section_id']: s for s in structure['sections']}
    body = field['exact_supplied_text']
    for p in structure['paragraphs']:
        text = body[p['start']:p['end']].rstrip('\r\n')
        if not text:
            continue
        context = [[sections[i][k] for k in ('section', 'heading', 'speaker_marker')]
                   for i in p['section_ids']]
        out[sha_text(text)].append({'paragraph_id': p['paragraph_id'], 'context': context})
    return out


def _compare_paragraphs(left, right):
    a, b = _paragraph_index(left), _paragraph_index(right)
    changes = []
    for digest in sorted(a.keys() | b.keys()):
        old, new = a.get(digest, []), b.get(digest, [])
        if max(len(old), len(new)) > 1:
            status = 'AMBIGUOUS_MULTIPLICITY'
        elif not old or not new:
            status = 'ADD' if new else 'REMOVE'
        elif old[0]['context'] != new[0]['context']:
            status = 'CONTEXT_MOVED'
        elif old[0]['paragraph_id'] != new[0]['paragraph_id']:
            status = 'POSITION_MOVED'
        else:
            continue
        changes.append({'text_sha256': digest, 'status': status, 'left': old, 'right': new})
    return changes


def _page_views(page):
    native, ocr = page.get('native_text'), page.get('ocr_candidate') or {}
    words = ocr.get('words') or []
    candidate = ' '.join(w['reported_text'] for w in words) if words else None
    # Empty native text on a scan is absence, not an opposing transcript.
    comparable = candidate is not None and bool(native and native.strip())
    return {'page_number': page['page_number'], 'render_sha256': page.get('render_sha256'),
            'render_pixels': page.get('render_pixels'),
            'native_sha256': sha_text(native) if native else None,
            'native_blocks_sha256': sha_value(page['native_blocks']) if page.get('native_blocks') else None,
            'visual_inventory_sha256': sha_value({k: page.get(k) for k in
                ('annotation_inventory', 'visual_operations', 'native_glyph_visibility', 'image_placements')})
                if 'visual_operations' in page else None,
            'ocr_candidate_sha256': sha_text(candidate) if candidate else None,
            'ocr_status': ocr.get('status'), 'issues': page.get('issues', []),
            'native_ocr_relation': _relation(native, candidate) if comparable else 'UNKNOWN',
            'native_ocr_edits': _edits(native, candidate) if comparable else None}


def _document(source):
    rec = source.get('original_file_machine_receipt') or {}
    if rec and sha_value(rec) != source.get('original_file_machine_receipt_sha256'):
        raise AssertionError('SOURCE_FORENSIC_ORIGINAL_RECEIPT_DRIFT')
    pages = [_page_views(p) for p in rec.get('pages', [])]
    docx = rec.get('docx_views') or {}
    fields, tasks = {}, set()
    versions = []
    for f in source['machine_fields']:
        structure = f['structure']
        if not structure['full_text_covered'] or sha_text(f['exact_supplied_text']) != f['content_sha256']:
            raise AssertionError('SOURCE_FORENSIC_FIELD_DRIFT')
        identity = f['source_identity']
        if identity['doc_id'] != source['doc_id'] or identity['source_root'] != source['source_root']:
            raise AssertionError('SOURCE_FORENSIC_IDENTITY_DRIFT')
        versions.append(identity.get('version_id'))
        fields[f['field']] = {'field_id': f['field_id'], 'sha256': f['content_sha256'],
            'structure_sha256': sha_value(structure), 'paragraph_count': len(structure['paragraphs']),
            'cell_sha256': sha_value(f['cell_coordinate']) if 'cell_coordinate' in f else None}
        if any(not q['balanced'] for q in structure['quote_ranges']):
            tasks.add('CHECK_UNCLOSED_QUOTATION')
    # Aliases are separately supplied views even if the body was deduplicated.
    by_id = {f['field_id']: f for f in source['machine_fields']}
    aliases = {k: by_id[v] for k, v in source['text_field_aliases'].items()}
    body = aliases.get('body')
    alternatives = {}
    for name, f in aliases.items():
        if name != 'body' and body:
            edits = _edits(body['exact_supplied_text'], f['exact_supplied_text'])
            alternatives[name] = {'relation': _relation(body['content_sha256'], f['content_sha256']),
                                  'field_id': f['field_id'], 'edits': edits}
            if edits != []:
                tasks.add('COMPARE_SUPPLIED_TEXT_LAYERS')
    if source['blocking_issues']:
        tasks.add('RESOLVE_SOURCE_COVERAGE')
    if not rec:
        tasks.add('VERIFY_ORIGINAL_BYTES')
    if any(p['native_ocr_relation'] == 'DIFFERENT' for p in pages):
        tasks.add('RECONCILE_OCR_WITH_VISIBLE_ORIGINAL')
    if docx:
        tasks.add('CHECK_WORD_PARTS_AND_REVISIONS')
    return {'case_id': source.get('case_id'), 'source_root': source['source_root'],
            'parent_doc_id': source.get('intake_parent_doc_id'),
            'version_id': versions[0] if versions else None,
            'raw_sha256': rec.get('raw_sha256'), 'format': rec.get('format'),
            'reported_raw_digest_relation': _relation(
                source.get('reported_file_sha256_not_independently_verified'), rec.get('raw_sha256')),
            'batch_links_sha256': sha_value(source['reported_acquisition_batch_links'])
                if source['reported_acquisition_batch_links'] else None,
            'embedded_children': [{'locator': e['locator'], 'raw_sha256': e['raw_sha256']}
                                  for e in rec.get('embedded_inventory', [])],
            'page_map_sha256': sha_value(source['page_spans']) if source['page_spans'] else None,
            'receipt_sha256': source.get('original_file_machine_receipt_sha256'),
            'pages': pages, 'page_scope': source['page_scope'], 'fields': fields,
            'supplied_text_comparisons': alternatives, 'blocking_issues': source['blocking_issues'],
            'word_views': {'part_sha256': docx['part_sha256'],
                'revision_count': len(docx['revisions']), 'flags': docx['content_flags'],
                'reject_sha256': sha_value(docx['reject_view']), 'accept_sha256': sha_value(docx['accept_view']),
                'edits': docx.get('changed_character_ranges')} if docx else None,
            'version_comparison_indices': [], 'review_tasks': sorted(tasks)}


def _lineage(docs):
    """Resolve child -> container chains once. A container is not a witness."""
    resolved = {}
    for start in docs:
        path, seen = [], set()
        node = start
        while node not in resolved:
            if node in seen:
                state = ('CYCLE', None)
                break
            seen.add(node)
            path.append(node)
            parent = docs[node]['parent_doc_id']
            if not parent:
                state = ('REGISTERED_TOP_LEVEL', node)
                break
            if not isinstance(parent, str) or parent not in docs:
                state = ('UNREGISTERED_PARENT', None)
                break
            if docs[parent]['case_id'] != docs[node]['case_id']:
                state = ('DIFFERENT_CASE_PARENT', None)
                break
            node = parent
        else:
            state = resolved[node]
        for did in path:
            resolved[did] = state
            row = docs[did]
            row['lineage_status'], row['container_root_doc_id'] = state
            if state[1] is None:
                row['review_tasks'].append('REPAIR_CONTAINER_LINEAGE')


def _compare(left, right, docs):
    a, b = docs[left['doc_id']], docs[right['doc_id']]
    diffs = []
    fields = [{f['field']: f for f in src['machine_fields']} for src in (left, right)]
    for name in sorted(a['fields'].keys() | b['fields'].keys()):
        x, y = (d['fields'].get(name) for d in (a, b))
        if not x or not y:
            diffs.append({'field': name, 'status': 'ADDED_FIELD' if y else 'REMOVED_FIELD'})
        elif any(x[k] != y[k] for k in ('sha256', 'cell_sha256', 'structure_sha256')):
            u, v = (d[name] for d in fields)
            diffs.append({'field': name, 'status': 'FIELD_OR_STRUCTURE_CHANGED',
                          'edits': _edits(u['exact_supplied_text'], v['exact_supplied_text']),
                          'paragraph_changes': _compare_paragraphs(u, v)})
    def page_layer(d, key):
        values = [[p['page_number'], p[key]] for p in d['pages']]
        return values if values and all(v is not None for _, v in values) else None
    layers = {key: _relation(page_layer(a, key), page_layer(b, key)) for key in
              ('render_sha256', 'render_pixels', 'native_sha256', 'native_blocks_sha256',
               'visual_inventory_sha256', 'ocr_candidate_sha256')}
    for key in ('raw_sha256', 'page_map_sha256'):
        layers[key] = _relation(a[key], b[key])
    for key in ('reject_sha256', 'accept_sha256'):
        layers[key] = _relation((a['word_views'] or {}).get(key), (b['word_views'] or {}).get(key))
    parts = None
    if a['word_views'] and b['word_views']:
        old, new = [d['word_views']['part_sha256'] for d in (a, b)]
        parts = [name for name in sorted(old.keys() | new.keys()) if old.get(name) != new.get(name)]
    return {'left_doc_id': left['doc_id'], 'right_doc_id': right['doc_id'],
            'layers': layers, 'field_differences': diffs, 'changed_word_parts': parts,
            'order': 'ADJACENT_SUPPLIED_VERSIONS_NOT_CHRONOLOGY', 'tampering_established': None}


def inventory(corpus):
    """No query and no case inference, including when the source gate is closed."""
    sources = corpus['sources']
    output = {'contract_id': CONTRACT_ID, 'source_epoch_sha256': corpus['corpus_sha256'],
              'source_gate_open': corpus['search_open'], 'by_document': {}, 'version_comparisons': [],
              'coverage': {'source_count': len(sources), 'blocked_source_count': len(corpus['blocked_source_details'])},
              'authenticity_verified': None, 'source_independence_verified': None}
    if corpus['global_issues']:
        # Never silently merge conflicting occurrences under one document ID.
        output['unresolved_inventory'] = corpus['global_issues']
        return output
    docs = output['by_document']
    clusters = groups(sources)
    families = defaultdict(list)
    for src in sources:
        did = src['doc_id']
        row = docs[did] = deepcopy(_document(src))
        row['possible_origin_group'] = clusters[did]
        case = row['case_id']
        if case and case != 'UNKNOWN_CASE':
            families[case, row['source_root']].append(src)
    _lineage(docs)
    counts = Counter(clusters.values())
    for doc in docs.values():
        parent = doc['parent_doc_id']
        if parent and doc['container_root_doc_id']:
            children = docs[parent]['embedded_children']
            matches = [i for i, child in enumerate(children)
                       if doc['raw_sha256'] and child['raw_sha256'] == doc['raw_sha256']]
            doc['parent_receipt'] = {'doc_id': parent, 'matching_embedded_indices': matches,
                'byte_link': 'EXACT' if len(matches) == 1 else 'AMBIGUOUS' if matches else 'UNKNOWN'}
        if counts[doc['possible_origin_group']] > 1:
            doc['review_tasks'].append('CHECK_SHARED_ORIGIN')
    pairs = output['version_comparisons']
    for family in families.values():
        if len(family) < 2:
            continue
        rows = [docs[s['doc_id']] for s in family]
        versions = [r['version_id'] for r in rows]
        if (any(not isinstance(v, (str, int)) or type(v) is bool or not str(v).strip() for v in versions)
                or len(set(map(str, versions))) != len(rows)
                or any(r['parent_doc_id'] != rows[0]['parent_doc_id'] or
                       r['container_root_doc_id'] is None for r in rows)):
            for row in rows:
                row['review_tasks'].append('DISAMBIGUATE_VERSION_AND_CONTAINER')
            continue
        for left, right in zip(family, family[1:]):
            pair = _compare(left, right, docs)
            changed = (pair['field_differences'] or pair['changed_word_parts']
                       or 'DIFFERENT' in pair['layers'].values())
            for src in (left, right):
                row = docs[src['doc_id']]
                row['version_comparison_indices'].append(len(pairs))
                if changed and 'REVIEW_VERSION_DIFFERENCES' not in row['review_tasks']:
                    row['review_tasks'].append('REVIEW_VERSION_DIFFERENCES')
            pairs.append(pair)
    output['coverage'].update(version_pair_count=len(pairs), possible_origin_groups=len(counts),
        original_byte_receipts=sum(bool(d['raw_sha256']) for d in docs.values()),
        pages_with_render=sum(bool(p['render_sha256']) for d in docs.values() for p in d['pages']))
    return output


def _locator(src, field, start, end, offsets):
    hit = capsule(src, field, start, end, offsets)
    body = field['exact_supplied_text']
    out = {k: hit[k] for k in ('doc_id', 'field_id', 'field_sha256', 'sha256', 'start', 'end',
           'utf8_byte_start', 'utf8_byte_end', 'original_page_numbers', 'paragraph_ids',
           'section', 'parent_section', 'speaker_role', 'context_sha256')}
    out['headings'] = [s['heading'] for s in hit['full_context_ref']['section_refs']]
    out['quotation_scope'] = [[q['delimiter'], q['balanced']] for q in hit['quotation_refs']]
    out['prefix_sha256'] = sha_text(body[max(0, start - 32):start])
    out['suffix_sha256'] = sha_text(body[end:end + 32])
    return out


def _reanchor(src, field, quote, old):
    """Inspect a version neighbor without replacing the old anchor or its role."""
    audit = {'doc_id': src['doc_id'], 'status': 'FIELD_MISSING'}
    if not field:
        return audit
    text = field['exact_supplied_text']
    start = text.find(quote)
    if start < 0:
        audit['status'] = 'QUOTE_MISSING'
    elif text.find(quote, start + 1) >= 0:
        audit['status'] = 'AMBIGUOUS_MULTIPLICITY'
    else:
        new = _locator(src, field, start, start + len(quote), None)
        audit['candidate'] = new
        changed = [k for k in ('section', 'parent_section', 'speaker_role', 'headings',
            'quotation_scope', 'prefix_sha256', 'suffix_sha256') if old[k] != new[k]]
        audit['changed_context'] = changed
        audit['position_changed'] = any(old[k] != new[k] for k in
            ('start', 'end', 'utf8_byte_start', 'utf8_byte_end', 'paragraph_ids', 'original_page_numbers'))
        audit['status'] = ('CONTEXT_MOVED' if changed else
                           'POSITION_MOVED' if audit['position_changed'] else 'SAME_LOCAL_CONTEXT')
    return audit


def build(result, terminal):
    """Join exact original action, citation, date, proposition and branch references."""
    corpus = terminal['machine_context_intake']
    if not corpus['search_open'] or corpus['global_issues']:
        raise AssertionError('SOURCE_FORENSIC_CALCULATION_GATE_CLOSED')
    out = inventory(corpus)
    docs, pairs = out['by_document'], out['version_comparisons']
    src = {s['doc_id']: s for s in corpus['sources']}
    fields = {(did, f['field_id']): f for did, s in src.items() for f in s['machine_fields']}
    by_name = {(did, f['field']): f for (did, _), f in fields.items()}
    anchors, by_action, offsets, cache = {}, {}, {}, {}
    out.update(anchors=anchors, by_action=by_action, date_variant_paths={},
               count_is_distinct_review_tasks_only=True, reanchoring_never_replaces_original=True)

    def register(ref):
        did, fid, lo, hi = (ref.get(k) for k in ('doc_id', 'field_id', 'start', 'end'))
        field = fields.get((did, fid))
        if (not field or type(lo) is not int or type(hi) is not int
                or not 0 <= lo < hi <= len(field['exact_supplied_text'])):
            return None
        text = field['exact_supplied_text']
        quote = text[lo:hi]
        if (('exact' in ref and ref['exact'] != quote)
                or ('exact_hit' in ref and ref['exact_hit'] != quote)
                or ('sha256' in ref and ref['sha256'] != sha_text(quote))
                or not any(k in ref for k in ('sha256', 'exact', 'exact_hit'))
                or ref.get('source_root', src[did]['source_root']) != src[did]['source_root']):
            return None
        key = did, fid, lo, hi
        if key not in cache:
            if (did, fid) not in offsets:
                offsets[did, fid] = _byte_map(text)
            cache[key] = _locator(src[did], field, lo, hi, offsets[did, fid])
        loc = cache[key]
        if any(ref[k] != loc[k] for k in loc.keys() & ref.keys()):
            return None
        if (ref.get('page_numbers', loc['original_page_numbers']) != loc['original_page_numbers']
                or ref.get('section_role', loc['section']) != loc['section']):
            return None
        aid = loc['context_sha256']
        if aid not in anchors:
            checks = []
            for idx in docs[did]['version_comparison_indices']:
                pair = pairs[idx]
                other = pair['left_doc_id'] if did == pair['right_doc_id'] else pair['right_doc_id']
                checks.append(_reanchor(src[other], by_name.get((other, field['field'])), quote, loc))
            anchors[aid] = {**loc, 'version_checks': checks}
        return aid

    dynamic = terminal.get('xiantian_dynamic_conduction') or {}
    contract = (dynamic.get('dependency_weight_contract') or {}).get('proposition_review') or {}
    reviews = contract.get('by_action') or {}
    citations = (terminal.get('constitutional_authority_reverse') or {}).get('source_citation_reviews') or {}
    per_action = defaultdict(list)
    for i, mention in enumerate(citations.get('mentions', [])):
        key = register(mention['anchor'])
        for check in mention['action_checks']:
            per_action[check['action_id']].append((i, key, check))
    documentary = result.get('documentary_source_review') or {}
    actions = {a['action_id']: a for a in result['origin_master_action_ledger']['actions']}
    reports = defaultdict(list)
    for r in documentary.get('document_source_reports', []):
        reports[r['original_action_id']].append(r)
    dates = defaultdict(set)
    for variant in documentary.get('date_variant_review_paths', []):
        path_id = variant['review_id']
        by_day = defaultdict(list)
        linked = set()
        for r in variant['original_source_reports']:
            key = register(r['source_anchor'])
            action = actions.get(r['original_action_id'])
            if (key and action and r['original_action_digest'] == action['source_record_digest']
                    and anchors[key]['doc_id'] in (action.get('evidence_refs') or [])
                    and docs[anchors[key]['doc_id']]['case_id'] == action['case_id']):
                by_day[r['reported_date']].append(key)
                linked.add(r['original_action_id'])
        if len(by_day) > 1:
            for aid in linked:
                dates[aid].add(path_id)
        out['date_variant_paths'][path_id] = {'recorded_dates_to_anchors': dict(by_day),
            'reported_event_scope': list(variant['reported_event_scope']), 'same_event_verified': None}

    for action in actions.values():
        aid, case = action['action_id'], action.get('case_id')
        refs = list(dict.fromkeys(action.get('evidence_refs') or []))
        bound = [d for d in refs if case and case != 'UNKNOWN_CASE' and d in docs and docs[d]['case_id'] == case]
        unknown = [d for d in refs if d not in bound]
        tasks = {task for d in bound for task in docs[d]['review_tasks']}
        if unknown:
            tasks.add('RESOLVE_DOCUMENT_REFERENCE')
        keys, conflicts, signed = set(), [], {POS: [], NEG: []}
        for did in bound:
            views = docs[did]['supplied_text_comparisons']
            different = sorted(k for k, v in views.items() if v['relation'] == 'DIFFERENT')
            if different:
                conflicts.append({'kind': 'SUPPLIED_TEXT_VIEW_DIFFERENCE', 'doc_id': did,
                                  'fields_compared_to_body': different, 'fact_established': None})
            # Full verbatim action only, within the same evidence document.
            # The existing action basis uses this unique-occurrence rule too.
            field = by_name.get((did, 'body'))
            phrase = action.get('original_human_context')
            if field and isinstance(phrase, str) and phrase.strip():
                body = field['exact_supplied_text']
                lo = body.find(phrase)
                if lo >= 0 and body.find(phrase, lo + 1) < 0:
                    key = register({'doc_id': did, 'field_id': field['field_id'], 'start': lo,
                                    'end': lo + len(phrase), 'exact': phrase})
                    if key:
                        keys.add(key)
        review = reviews.get(aid) or {}
        if review and (review['case_id'] != case or review['source_digest'] != action['source_record_digest']
                       or review['action_id'] != aid or review['bound_source_ids'] != sorted(set(refs))):
            raise AssertionError('SOURCE_FORENSIC_PROPOSITION_SCOPE_DRIFT')
        for anchor in review.get('anchors', []):
            key = register(anchor)
            if not key or anchor['doc_id'] not in bound:
                tasks.add('RECHECK_SOURCE_ANCHOR')
                continue
            keys.add(key)
            if anchor['status'] in signed:
                signed[anchor['status']].append(key)
        if signed[POS] and signed[NEG]:
            # Factor the opposing sets, preserving every pair without emitting
            # a quadratic cross product. Copies never create extra votes.
            def origins(sign):
                return {docs[anchors[k]['doc_id']]['possible_origin_group'] for k in signed[sign]}
            conflicts.append({'kind': 'OPPOSING_RECORDED_CONTENT', 'support': sorted(set(signed[POS])),
                'counter': sorted(set(signed[NEG])), 'shared_origin_groups': sorted(origins(POS) & origins(NEG)),
                'fact_established': None})
            tasks.add('RECONCILE_OPPOSING_RECORDS')
        for r in reports[aid]:
            k = register(r['source_anchor'])
            if (k and anchors[k]['doc_id'] in bound and r['original_action_digest'] == action['source_record_digest']):
                keys.add(k)
            else:
                tasks.add('RECHECK_SOURCE_ANCHOR')
        for path in sorted(dates[aid]):
            conflicts.append({'kind': 'REPORTED_DATE_VARIANTS_EVENT_IDENTITY_PENDING', 'path_id': path})
            tasks.add('RECONCILE_REPORTED_DATES')
        if not keys:
            tasks.add('LOCATE_ACTION_SOURCE')
        for _, key, check in per_action[aid]:
            if not key or anchors[key]['doc_id'] not in bound:
                tasks.add('RECHECK_CITATION_LOCATION')
            else:
                keys.add(key)
            active = [v for v in check['versions'] if v.get('in_recorded_window')]
            if (len(active) != 1 or active[0].get('overlapping_windows')
                    or not active[0].get('exact_text_receipt_indices')):
                tasks.add('CHECK_CITATION_VERSION')
        if any(v['status'] != 'SAME_LOCAL_CONTEXT' for key in keys for v in anchors[key]['version_checks']):
            tasks.add('REVIEW_ANCHOR_MOVEMENT')
        by_action[aid] = {'bound_doc_ids': bound, 'unresolved_doc_ids': unknown,
            'anchor_ids': sorted(keys), 'conflict_paths': conflicts,
            'citation_indices': [i for i, _, _ in per_action[aid]],
            'review_tasks': sorted(tasks), 'review_task_count': len(tasks)}
    # Keep branch-only locators separate. A branch location is not automatically
    # evidence of every action attached to it.
    rejected = 0
    for branch in (terminal.get('user_decision_delivery') or {}).get('branches', []):
        refs = branch.get('machine_context_evidence_refs') or {}
        rejected += len(refs.get('unresolved_documentary_span_sha256', []))
        for ref in refs.get('exact_context_hits', []):
            if not register(ref):
                rejected += 1
    out['coverage'].update(action_count=len(by_action), exact_anchor_count=len(anchors),
        unresolved_branch_hit_count=rejected, actions_with_conflicts=sum(bool(a['conflict_paths']) for a in by_action.values()),
        version_anchor_states=dict(Counter(v['status'] for a in anchors.values() for v in a['version_checks'])))
    return out
