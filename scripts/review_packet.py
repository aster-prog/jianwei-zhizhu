"""Optional local read-only export consuming the one public engine.

The packet is confidential whenever its inputs are confidential. Nothing is
transmitted. Source text never supplies a filename, command or executable HTML.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
from html import escape
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from datetime import datetime
import os
import tempfile

import professional_skill_graph as graph


def timeline(result, terminal, basis):
    actions = result['origin_master_action_ledger']['actions']
    rows = []
    for a in actions:
        aid = a['action_id']
        item = basis['professional_skill_graph']['by_action'][aid]
        sources = graph.restore(item['checkpoint'], a, terminal['machine_context_intake'])
        ops = item['operators']
        forensic = basis['source_forensic_units']['by_action'][aid]
        observed = basis['skill_conduction']['by_action'][aid]
        if item['task_window']['scope_id'] != aid or observed['task_window']['scope_id'] != aid:
            raise AssertionError('REVIEW_PACKET_ACTION_SCOPE')
        rows.append({'case': a['case_id'], 'action': aid, 'actors': a['actor_ids'],
                     'stage_reported': ops['chronology']['stage_reported'],
                     'event': a.get('occurred_at'), 'created': ops['evidence_chronology']['creation'],
                     'statement': a.get('original_human_context'), 'record': ops['claim_chart']['record_state'],
                     'original_source_ids': [s['doc_id'] for s in sources],
                     'evidence_handles': forensic['anchor_ids'], 'missing': ops['evidence_plan']['missing_ids'],
                     'authority': ops['china_law'], 'role_bindings': a.get('capacity_relations', {}),
                     'review_tasks': item['task_window']['option_ids'],
                     'unassigned': observed['unbound_professional_options'],
                     'next_stage_inferred': False})
    return sorted(rows, key=lambda r: (str(r['case']),graph.day(r['event']) or datetime.max.date(),r['action']))


def identity_review(rows, participants):
    # Separate same spelling, different local ID and different procedural role.
    # No name-only joins and no cross-case subject weights.
    names = defaultdict(set)
    for p in participants:
        name = p.get('name') or p.get('display_name')
        if isinstance(name,str) and name.strip() and p.get('actor_id'):
            names[name.strip()].add(p['actor_id'])
    role_history = defaultdict(list)
    for r in rows:
        for actor in r['actors']:
            roles = sorted(k for k, v in r['role_bindings'].items() if v == actor)
            role_history[r['case'], actor].append({'event': r['event'], 'action': r['action'],
                                                   'roles': roles, 'evidence': r['evidence_handles']})
    return {'same_name_review': [sorted(ids) for _, ids in sorted(names.items()) if len(ids) > 1],
            'roles_by_case': [{'case': case, 'actor': actor, 'records': history,
                               'multiple_role_sets':len({tuple(e['roles']) for e in history}) > 1}
                              for (case,actor),history in sorted(role_history.items())],
            'identity_inferred': False}


def report_html(packet):
    def text(x):
        if x is None or x == '' or x == []:
            return '待核'
        return escape(str(x) if not isinstance(x,list) else '、'.join(map(str,x)),quote=True)
    names = {'SUPPORT_ONLY':'仅有支持记载','COUNTER_ONLY':'仅有相反记载',
             'CONFLICT':'记载有冲突','UNKNOWN':'尚待核对'}
    parts = ['''<!doctype html><html lang="zh"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>案卷复核</title><style>
body{font:16px/1.65 system-ui;color:#192f34;max-width:72rem;margin:3rem auto;padding:0 3%}
article{border-left:3px solid #14786a;margin-left:1rem;padding:0 1.5rem 1rem;overflow-wrap:anywhere}
h1,h2{letter-spacing:.035em}small{color:#475c61}summary{cursor:pointer;color:#11645a}
li{overflow-wrap:anywhere}blockquote{white-space:pre-wrap;margin:0;padding:1rem;background:#f1f5f5}
@media print{article{break-inside:avoid}details{display:block}}</style>
<h1>案卷复核</h1><p>本地审阅副本。下列文字保留各方记载，不认定送达、生效、身份或责任。同日记录不推断先后，日期不完整的另列待核。</p>''']
    previous = None
    for row in packet['timeline']:
        if previous != row['case']:
            parts.append('<h2>'+text(row['case'])+'</h2>')
            previous = row['case']
        dt = text(row['event'])
        if not graph.day(row['event']):
            dt += '（日期精度待核）'
        parts.append('<article><strong>'+dt+' · '+text(row['actors'])+'</strong>　'+
                     text(names.get(row['record']))+'<br><small>材料形成日期　'+
                     text(row['created'])+'　来源　'+text(row['original_source_ids'])+'</small>'+
                     '<blockquote>'+text(row['statement'])+'</blockquote>')
        if row['missing']:
            parts.append('<p>待核来源　'+text(row['missing'])+'</p>')
        parts.append('<details><summary>复核任务与原文定位</summary><ul>')
        for k in row['evidence_handles']:
            a=packet['anchors'][k]
            parts.append('<li>'+text(a['doc_id'])+'　页码 '+text(a['original_page_numbers'])+
                         '　'+text(a['speaker_role'])+'　字符范围 ['+text(a['start'])+', '+text(a['end'])+')</li>')
        parts.extend('<li>'+text(t)+'</li>' for t in row['review_tasks'])
        parts.append('</ul></details></article>')
    if not packet['timeline']:
        parts.append('<p>当前可核范围内没有已绑定的原始行为。请查阅清单中的原件状态。</p>')
    parts.append('<h2>原件状态</h2><ul>')
    for key, doc in packet['inventory'].items():
        parts.append('<li>'+text(key)+'　'+text(doc['review_tasks'] or '已检查所提供的层次')+'</li>')
    return ''.join(parts)+'</ul></html>'


def write_packet(result, stream, compare=None):
    import pinpoint_review
    terminal = result['claimant_terminal_delivery']
    basis = terminal.get('downstream_branch_basis')
    corpus = terminal['machine_context_intake']
    inventory = basis['source_forensic_units'] if basis else terminal['source_forensic_inventory']
    if inventory['source_epoch_sha256'] != corpus['corpus_sha256']:
        raise AssertionError('REVIEW_PACKET_SOURCE_EPOCH')
    rows = timeline(result, terminal, basis) if basis else []
    packet = {'epoch':corpus['corpus_sha256'], 'timeline':rows,
              'identity_review':identity_review(rows, (result.get('all_participant_actor_root') or {}).get('participants',[])),
              'anchors':inventory.get('anchors',{}), 'inventory':inventory['by_document'],
              'pending_full_source': (terminal.get('machine_calculation_scope') or {}).get(
                  'full_source_forensic_inventory',{}).get('by_document',{}),
              'scope_open':corpus['search_open'], 'global_issues':corpus.get('global_issues', []),
              'pinpoints':pinpoint_review.build(corpus) if corpus['search_open'] else None}
    with ZipFile(stream,'w',compression=ZIP_DEFLATED) as z:
        if compare:
            import review_word
            before,after = compare
            docs = {s['doc_id']:s for s in corpus['sources']}
            if not corpus['search_open'] or not any(
                {p['left_doc_id'],p['right_doc_id']} == {before,after} for p in inventory['version_comparisons']):
                raise ValueError('Choose two distinct, linked versions within the open source scope')
            def body(doc_id):
                fields = [f for f in docs[doc_id]['machine_fields'] if f['field']=='body']
                if len(fields)!=1 or not fields[0]['structure']['full_text_covered']:
                    raise ValueError('Complete body text required for revision review')
                value = fields[0]['exact_supplied_text']
                if sha256(value.encode()).hexdigest()!=fields[0]['content_sha256']:
                    raise AssertionError('REVIEW_PACKET_VERSION_DRIFT')
                return value
            raw = review_word.render(body(before), body(after))
            z.writestr('changes.docx',raw)
            packet['text_only_comparison']={'before':before,'after':after,'sha256':sha256(raw).hexdigest()}
        z.writestr('review.html',report_html(packet))
        z.writestr('review.json',json.dumps(packet,ensure_ascii=False,indent=2))


def main():
    p=argparse.ArgumentParser(description='Local review export. Keeps originals unchanged.')
    p.add_argument('--input',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--compare',nargs=2,metavar=('BEFORE_DOC_ID','AFTER_DOC_ID'))
    args=p.parse_args()
    if args.output.exists() or args.output.suffix.lower()!='.zip':
        p.error('Choose a new .zip output path')
    import live_engine
    case=json.loads(args.input.read_text(encoding='utf-8'))
    case['official_law_fetch_mode']='OFFLINE_EXPLICIT'
    result=live_engine.run_unified_case(case)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as td:
        tmp=Path(td)/'packet.zip'
        with tmp.open('wb') as fp:
            write_packet(result,fp,args.compare)
        # Atomic create-only publication. Do not replace an original or output.
        os.link(tmp,args.output)


if __name__=='__main__':
    main()
