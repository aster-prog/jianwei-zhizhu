"""Read-only, source-conserved anomaly inference overlay over incumbent 0-root.

This module NEVER extracts fresh acts, changes a liability route, or infers guilt.
It asks why a chronologically preceding recorded event conflicts with a later
pleading/use of the same matter, and traces the inquiry all the way to output.
"""
from __future__ import annotations
from collections import defaultdict, deque
from copy import deepcopy
from datetime import date
from pathlib import Path
import hashlib
import json
import re

ROOT=Path(__file__).resolve().parents[1]
RULES=json.loads((ROOT/'rules/anomaly_parasitic_rules.json').read_text(encoding='utf-8'))
FEATURE_PATTERNS=RULES['feature_patterns']
PAIR_RULES=tuple((r['relation_type'],r['earlier_feature'],r['later_feature'],
                  r['strict_chronology']) for r in RULES['pair_rules'])
if not FEATURE_PATTERNS or not PAIR_RULES or any(a not in FEATURE_PATTERNS or b not in FEATURE_PATTERNS
    for _,a,b,_ in PAIR_RULES):
    raise AssertionError('PARASITE_RULE_CONTRACT_INVALID')
STAGES=('intake','fact_network','liability','strategy','final_output')
DOMAINS=('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL')


def _features(action):
    text=str(action.get('original_human_context') or '')
    # Source claims and adverse positions may be described with different words;
    # mark recorded cue, not its truth.
    return {key:[p for p in phrases if p in text] for key,phrases in FEATURE_PATTERNS.items()
            if any(p in text for p in phrases)}


def _project_anchors(action):
    # Textual project labels open an INQUIRY; they do not certify a contract
    # relation, actor identity, independent source, or a causal transfer.
    body=str(action.get('original_human_context') or '')
    return set(re.findall(r'(?<![a-zA-Z0-9])F\d{4,6}(?![0-9])',body,re.I))


def _stamp(value):
    try:return date.fromisoformat(str(value)[:10])
    except (ValueError,TypeError):return None


def _connected_actions(actions,net):
    adj={str(a['action_id']):set() for a in actions}
    ids=set(adj)
    # Only inherited, precisely source-identified fact-graph edges.
    direct=set()
    for edge in net.get('fact_context_edges') or []:
        x,y=str(edge.get('from_action_id') or ''),str(edge.get('to_action_id') or '')
        if x not in ids or y not in ids:continue
        adj[x].add(y);adj[y].add(x);direct.add(tuple(sorted((x,y))))
    # Peripheral *suspected* links for cases where 0-root metadata lacks a
    # project ID although the supplied original-action text names the same
    # project number. Flag every such connection as unverified.
    textual=set(); byproject=defaultdict(list)
    for action in actions:
        for key in _project_anchors(action):byproject[key].append(str(action['action_id']))
    for members in byproject.values():
        for j in range(len(members)-1):
            x,y=members[j],members[j+1]
            if y not in adj[x]:
                adj[x].add(y);adj[y].add(x);textual.add(tuple(sorted((x,y))))
    components={}
    for aid in ids:
        if aid in components:continue
        seen={aid};q=deque([aid]);family=aid
        while q:
            x=q.popleft()
            for y in adj[x]:
                if y not in seen:seen.add(y);q.append(y)
        for x in seen:components[x]=family
    return components,direct,textual


def derive(result):
    root=result['origin_master_action_ledger']
    actions=root['actions'];byid={str(a['action_id']):a for a in actions}
    if len(byid)!=len(actions):raise AssertionError('PARASITE_DUPLICATE_ZERO_ROOT_ACTION')
    net=root['real_world_fact_context_network'];family,direct,textual=_connected_actions(actions,net)
    feature={aid:_features(a) for aid,a in byid.items()}
    rows=[]
    index=defaultdict(list)
    for a in actions:
        aid=str(a['action_id'])
        for f in feature[aid]:index[f].append(aid)
    positions={str(a['action_id']):i for i,a in enumerate(actions)}
    # Source identities are not evidence independency certificates. Preserve
    # duplication caution even when two materials have different filenames.
    for rule,left,right,chronology in PAIR_RULES:
        for x in index[left]:
            for y in index[right]:
                if x==y or family[x]!=family[y]:continue
                ax,ay=byid[x],byid[y]
                tx,ty=_stamp(ax.get('occurred_at')),_stamp(ay.get('occurred_at'))
                if rule=='TRANSFER_WITHDRAWAL_SAME_DAY':
                    if not tx or tx!=ty:continue
                elif chronology:
                    if tx and ty and tx>ty:continue
                    if tx and ty and tx==ty:continue
                # Unconnected same-case/actor mentions do not create proof edges.
                if rule=='KNOWN_PROJECT_VS_NONACQUISITION':
                    same_person=bool(set(ax.get('actor_ids') or []) & set(ay.get('actor_ids') or []))
                    review='SAME_VERIFIED_ACTOR_CONFLICT_TO_EXAMINE' if same_person else 'PERSONAL_KNOWLEDGE_NOT_PROVEN_BY_PROJECT_LINK'
                else:review='CONNECTED_EVENTS_INVESTIGATE_NOT_PROOF_OF_COLLUSION'
                key=tuple(sorted((x,y)))
                relation=('ORIGINAL_FACT_GRAPH_DIRECT' if key in direct else
                          'TEXTUAL_PROJECT_LINK_TO_VERIFY' if key in textual else
                          'ORIGINAL_FACT_GRAPH_COMPONENT_OR_TEXTUAL_LEAD_ONLY')
                lead=[x,y];unique_roots=sorted({str(byid[z].get('source_root') or '') for z in lead})
                route_ids={d:sorted({pid for z in lead for pid in
                    byid[z]['responsibility_exact_path_ids_by_domain'].get(d,[])}) for d in DOMAINS}
                # Present existing signed ±1 and ±2 lineage by exact action
                # IDs, without producing a new criminal/prohibitory hypothesis.
                signed=result['legal_authority_universe']['signed_origin_derivation']['branch_rows']
                second=result['legal_authority_universe']['second_layer_derivation']['second_layer_rows']
                signed_ids={str(a['action_id']) for a in signed}
                second_ids={str(a['source_action_id']) for a in second}
                if not set(lead)<=signed_ids or not set(lead)<=second_ids:
                    raise AssertionError('PARASITE_SIGNED_LAYER_LOST')
                stage=result['responsibility_pipeline']
                for d,ps in route_ids.items():
                    for pid in ps:
                        if any(pid not in stage[s] for s in STAGES):
                            raise AssertionError('PARASITE_FIVE_STAGE_LOST')
                flags={
                    'chronology':('BEFORE' if tx and ty and tx<ty else
                                  'SAME_DAY_NO_ORDER' if tx and ty and tx==ty else
                                  'DATE_PRECISION_PENDING'),
                    'case_continuity':relation,
                    'textual_project_anchor_is_not_proof':relation!='ORIGINAL_FACT_GRAPH_DIRECT',
                    'actor_knowledge':review,
                    'proof_state':'ANOMALY_INQUIRY_NOT_ESTABLISHED_OFFENSE',
                    'same_source_independence_unproven':True,
                }
                # Weight ranks a connected *review question* only, capped and
                # never used as likelihood of guilt, legal effectiveness, or
                # closure. Direct linkage and known time outrank word repetition.
                score=(2*len(set(lead))+ 3*(relation=='ORIGINAL_FACT_GRAPH_DIRECT') +
                       2*(flags['chronology']=='BEFORE') + 2*(rule=='KNOWN_PROJECT_VS_NONACQUISITION' and review=='SAME_VERIFIED_ACTOR_CONFLICT_TO_EXAMINE') +
                       2*(rule in ('EXPANSION_TO_PRESERVATION','PRESERVATION_TO_RELEASE','TRANSFER_WITHDRAWAL_SAME_DAY')))
                trace_id='PARASITE:'+hashlib.sha256(json.dumps([rule,x,y],ensure_ascii=False).encode()).hexdigest()[:20]
                upstream=(result.get('procedural_genesis_and_fee_conduction') or {})
                upstream_nodes=sorted({nid for z in lead for nid in upstream.get('by_original_action',{}).get(z,[])})
                rows.append({
                    'root_procedural_genesis_node_ids':upstream_nodes,
                    'procedure_review_is_independent_not_anomaly_precondition':True,
                    'trace_id':trace_id,'relation_type':rule,
                    'original_action_ids':lead,
                    'case_ids':[ax.get('case_id'),ay.get('case_id')],
                    'first_layer_exact_action_ids':lead,
                    'second_layer_exact_action_ids':lead,
                    'inherited_existing_fact_edge_ids':sorted(set(ax.get('fact_context_relation_edge_ids') or [])|set(ay.get('fact_context_relation_edge_ids') or [])),
                    'original_record_digests':{z:byid[z]['source_record_digest'] for z in lead},
                    'evidence_refs_by_action':{z:list(byid[z].get('evidence_refs') or []) for z in lead},
                    'source_root_ids':unique_roots,
                    'existing_three_responsibility_paths':route_ids,
                    'existing_five_stage_path_ids':{s:sorted({pid for arr in route_ids.values() for pid in arr}) for s in STAGES},
                    'recorded_feature_passages':{x:feature[x][left],y:feature[y][right]},
                    'flags':flags,
                    'weight':{'review_score':int(score),'rank_only':True,'same_material_never_multiplied_as_independent_proof':True,
                              'not_a_finding_or_legal_proof_probability':True},
                    'must_test_adverse_alternatives':['同一项目不等于同一债权','已获项目不当然否定解除或清算请求','不同程序行为不自动证明共同故意','原件形成及传递顺序应核'],
                })
    # A long source may report BOTH an earlier and a contrary later fact.
    # Retain its contradiction as ONE-source review, never two independent acts.
    for a in actions:
        aid=str(a['action_id']);f=feature[aid]
        for rule,left,right,_ in PAIR_RULES:
            if left not in f or right not in f:continue
            rid='PARASITE:'+hashlib.sha256(json.dumps([rule,aid,'ONE_SOURCE'],ensure_ascii=False).encode()).hexdigest()[:20]
            ps={d:list(a['responsibility_exact_path_ids_by_domain'].get(d,[])) for d in DOMAINS}
            upstream=(result.get('procedural_genesis_and_fee_conduction') or {})
            rows.append({'root_procedural_genesis_node_ids':list(upstream.get('by_original_action',{}).get(aid,[])),
                'procedure_review_is_independent_not_anomaly_precondition':True,
                'trace_id':rid,'relation_type':rule,'original_action_ids':[aid],
                'case_ids':[a.get('case_id')],
                'first_layer_exact_action_ids':[aid], 'second_layer_exact_action_ids':[aid],
                'inherited_existing_fact_edge_ids':list(a.get('fact_context_relation_edge_ids') or []),
                'original_record_digests':{aid:a['source_record_digest']},
                'evidence_refs_by_action':{aid:list(a.get('evidence_refs') or [])},
                'source_root_ids':[str(a.get('source_root') or '')],
                'existing_three_responsibility_paths':ps,
                'existing_five_stage_path_ids':{s:sorted({pid for ids in ps.values() for pid in ids}) for s in STAGES},
                'recorded_feature_passages':{aid:f[left]+f[right]},
                'flags':{'chronology':'SINGLE_SOURCE_CANNOT_PROVE_SEQUENCE',
                    'case_continuity':'ONE_ORIGINAL_RECORD','actor_knowledge':'ONE_REPORT_NO_INDEPENDENT_CORROBORATION',
                    'proof_state':'ANOMALY_INQUIRY_NOT_ESTABLISHED_OFFENSE',
                    'same_source_independence_unproven':True,'textual_project_anchor_is_not_proof':True},
                'weight':{'review_score':1,'rank_only':True,'same_material_never_multiplied_as_independent_proof':True,
                          'not_a_finding_or_legal_proof_probability':True},
                'must_test_adverse_alternatives':['同一段记载两事不等于两个独立证据','查原始形成时序与各自真正提出者']})
    # Keep links to procedural reviews as optional parallel inquiries.
    # Neither a fee record nor an unverified procedural validity is a gate
    # for seeing an already recorded real-world anomaly.
    upstream=(result.get('procedural_genesis_and_fee_conduction') or {})
    for row in rows:
        needed=sorted({nid for aid in row['original_action_ids']
            for nid in upstream.get('by_original_action',{}).get(str(aid),[])})
        if sorted(row.get('root_procedural_genesis_node_ids',[])) != needed:
            raise AssertionError('PARASITE_ORIGIN_PROCEDURAL_FOUNDATION_DROPPED')
        row['weight']['procedure_dependency_is_not_fact_or_anomaly_precondition']=True
    # The same alleged event pair cannot multiply itself by two same-kind
    # terms. One row per source-pair/type, stable ordering for reproducibility.
    rows.sort(key=lambda r:(-r['weight']['review_score'],r['relation_type'],
                            positions[r['original_action_ids'][0]],positions[r['original_action_ids'][-1]]))
    if len(set(r['trace_id'] for r in rows))!=len(rows):
        raise AssertionError('PARASITE_DUPLICATED_DERIVATION')
    by_action={aid:[] for aid in byid}
    by_type=defaultdict(list)
    for row in rows:
        origin=row['original_action_ids'][0]
        by_type[(row['relation_type'],family[origin])].append(row)
    review_clusters=[]
    for (kind,component),members in by_type.items():
        aidset={aid for row in members for aid in row['original_action_ids']}
        rid='PARASITE_REVIEW:'+hashlib.sha256(json.dumps([kind,sorted(aidset)],ensure_ascii=False).encode()).hexdigest()[:16]
        review_clusters.append({'review_id':rid,'relation_type':kind,
          'contributing_trace_ids':[row['trace_id'] for row in members],
          'original_action_ids':sorted(aidset,key=lambda x:positions[x]),
          'distinct_source_roots_not_assumed_independent':sorted({
              str(byid[aid].get('source_root') or '') for aid in aidset}),
          'review_weight_max_not_sum':max(row['weight']['review_score'] for row in members),
          'no_repeated_source_weight_multiplier':True,
          'law_and_crime_elements_remain_independent':True})
    review_clusters.sort(key=lambda r:(-r['review_weight_max_not_sum'],r['relation_type']))
    for row in rows:
        for aid in row['original_action_ids']:by_action[aid].append(row['trace_id'])
    return {'version':'ZERO_ROOT_ANOMALY_PARASITIC_V1','source':'READ_ONLY_EXISTING_MASTER',
            'priority_contract':'REVIEW_ATTENTION_ONLY_NO_ORIGINAL_LIABILITY_REWEIGHT',
            'original_action_count_unchanged':len(actions),
            'original_route_count_unchanged':len(result['responsibility_ledger']),
            'traces':rows,'review_order':[r['trace_id'] for r in rows],
            'review_clusters':review_clusters,
            'cluster_review_order':[r['review_id'] for r in review_clusters],
            'by_original_action':by_action,
            'terminal_duty':'KEEP_INQUIRY_VISIBLE_WITH_EXACT_ROOT_PATHS_AND_UNPROVED_ELEMENTS',
            'no_crime_or_conspiracy_found_by_keywords':True}


def attach(result,terminal):
    payload=derive(result)
    result['anomaly_parasitic_conduction']=deepcopy(payload)
    result['strategy_six_questions']['anomaly_parasitic_conduction']=deepcopy(payload)
    terminal['anomaly_parasitic_conduction']=deepcopy(payload)
    for row in terminal['tier1_exposed_prohibited_conduct_and_liability']:
        row['anomaly_parasitic_trace_ids']=list(payload['by_original_action'][str(row['action_id'])])
    for row in terminal['tier2_all_actor_offense_and_entry_elements']:
        row['anomaly_parasitic_trace_ids']=sorted({rid
            for aid in row['original_action_ids'] for rid in payload['by_original_action'][str(aid)]})
    terminal['tier3_claimant_relief_and_structural_procedure']['anomaly_review_order']=list(payload['review_order'])
    terminal['tier3_claimant_relief_and_structural_procedure']['anomaly_cluster_review_order']=list(payload['cluster_review_order'])
    # Only the immutable original occurrence order precedes interpretation.
    # Already recorded anomalies are reviewed before optional procedural
    # legality questions. Such questions remain accessible in parallel.
    foundation=result['procedural_genesis_and_fee_conduction']
    terminal['tier3_claimant_relief_and_structural_procedure']['root_dependency_before_anomaly_score']=False
    terminal['tier3_claimant_relief_and_structural_procedure']['procedure_review_parallel_nonblocking']=True
    terminal['tier3_claimant_relief_and_structural_procedure']['root_to_anomaly_execution_sequence']=(
        [{'phase':'ORIGINAL_HUMAN_ACTION','action_id':str(a['action_id']),
          'occurred_at':a.get('occurred_at')}
          for a in result['origin_master_action_ledger']['actions']] +
        [{'phase':'FACT_DERIVED_ANOMALY','trace_id':tid}
          for tid in payload['review_order']] +
        [{'phase':'INDEPENDENT_PROCEDURE_REVIEW','node_id':nid}
          for nid in foundation['review_order']])
    verify(result,terminal)
    return payload


def verify(result,terminal):
    expected=derive(result)
    for current in (result.get('anomaly_parasitic_conduction'),
                    result.get('strategy_six_questions',{}).get('anomaly_parasitic_conduction'),
                    terminal.get('anomaly_parasitic_conduction')):
        if current!=expected:raise AssertionError('PARASITE_ROOT_TO_TERMINAL_DISCONTINUITY')
    for row in terminal['tier1_exposed_prohibited_conduct_and_liability']:
        if row.get('anomaly_parasitic_trace_ids')!=expected['by_original_action'][str(row['action_id'])]:
            raise AssertionError('PARASITE_TIER1_TRACE_DROPPED')
    for row in terminal['tier2_all_actor_offense_and_entry_elements']:
        expected_ids=sorted({rid for aid in row['original_action_ids']
             for rid in expected['by_original_action'][str(aid)]})
        if row.get('anomaly_parasitic_trace_ids')!=expected_ids:
            raise AssertionError('PARASITE_TIER2_TRACE_DROPPED')
    if terminal['tier3_claimant_relief_and_structural_procedure'].get('anomaly_review_order')!=expected['review_order']:
        raise AssertionError('PARASITE_TIER3_TRACE_DROPPED')
    if terminal['tier3_claimant_relief_and_structural_procedure'].get('anomaly_cluster_review_order')!=expected['cluster_review_order']:
        raise AssertionError('PARASITE_CLUSTER_REVIEW_DROPPED')
    stage3=terminal['tier3_claimant_relief_and_structural_procedure']
    foundation=result['procedural_genesis_and_fee_conduction']
    required_sequence=([{'phase':'ORIGINAL_HUMAN_ACTION','action_id':str(a['action_id']),
          'occurred_at':a.get('occurred_at')}
          for a in result['origin_master_action_ledger']['actions']] +
        [{'phase':'FACT_DERIVED_ANOMALY','trace_id':tid}
         for tid in expected['review_order']] +
        [{'phase':'INDEPENDENT_PROCEDURE_REVIEW','node_id':nid}
         for nid in foundation['review_order']])
    if (stage3.get('root_to_anomaly_execution_sequence') != required_sequence or
        stage3.get('root_dependency_before_anomaly_score') is not False or
        stage3.get('procedure_review_parallel_nonblocking') is not True):
        raise AssertionError('PARASITE_REAL_ACTION_OR_ANOMALY_EXECUTION_DRIFT')
    if any(not x['weight'].get('procedure_dependency_is_not_fact_or_anomaly_precondition')
           for x in expected['traces']):
        raise AssertionError('PARASITE_PROCEDURE_GATE_REINTRODUCED')
    if expected['original_action_count_unchanged']!=len(result['origin_master_action_ledger']['actions']):
        raise AssertionError('PARASITE_ZERO_ROOT_MUTATION')
    return True
