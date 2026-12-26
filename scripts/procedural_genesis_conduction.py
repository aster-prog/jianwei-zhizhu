"""Root-derived procedural validity and litigation-cost chain, not a verdict.

The independent root action ledger is authoritative. Each legal question has
an explicit record requirement, fee category and provenance-to-output trace.
Absence of records cannot prove nonpayment, invalid proceedings or guilt.
"""
from __future__ import annotations
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
import json
import re

ROOT=Path(__file__).resolve().parents[1]
RULES=json.loads((ROOT/'rules/procedural_genesis_rules.json').read_text(encoding='utf-8'))
CHECKS=RULES['checks']
STAGES=('intake','fact_network','liability','strategy','final_output')
# These are *review triggers*, never a basis to manufacture a procedural act.
# In particular investment amounts and negotiating withdrawal do not establish
# a court fee / actual withdrawal event.
PRECISE_EVENT_CUES={
    'RIGHT_CLAIM_FORMATION':('合作协议','合同订立','签订合同','签署合同','诉讼请求','起诉状','权利形成'),
    'FILING_JURISDICTION':('起诉状','提起诉讼','起诉申请','立案登记','受理通知','移送管辖','管辖异议'),
    'FEE_DUE_PREPAYMENT':('诉讼费','案件受理费','保全费以外的受理费','预交费用','预缴诉讼费','缴费通知','诉讼费票据','退费申请'),
    'PARTY_ADDITION_CAPACITY':('追加被告','追加儿童','追加当事人','追加未成年人','申请追加','代理授权','授权委托书','法定代理'),
    'PRESERVATION_FEE_SECURITY':('财产保全','保全裁定','申请保全','解除保全','账户冻结','冻结裁定','保全担保','保全申请费'),
    'SERVICE_HEARING':('送达','庭审','质证','听证','开庭','传票'),
    'WITHDRAW_TRANSFER_DISPOSAL':('撤诉申请','申请撤诉','准许撤诉','撤回起诉','移送管辖','移送裁定','解除保全','撤诉裁定'),
    'FEE_ALLOCATION_REFUND':('诉讼费负担','费用负担','退费','退还诉讼费','退还案件受理费','费用移交'),
    'CROSS_CASE_PROCEDURAL_EFFECT':('跨案','另诉','再次起诉','再诉','移送管辖','执行裁定','撤诉裁定','关联案件')}

def _actual_trigger(act, spec):
    # Source metadata can identify a procedural act without a textual cue.
    kind=str(act.get('documented_procedure_event_type') or '').upper()
    text=str(act.get('original_human_context') or '')
    cues=PRECISE_EVENT_CUES.get(spec['id'],tuple(spec['cues']))
    matched=any(c in text for c in cues)
    # A *discussion* or *plan* is still a human fact, not a judicial disposal.
    if spec['id']=='WITHDRAW_TRANSFER_DISPOSAL' and not kind and (
        any(c in text for c in ('撤诉协调','协调撤诉','拟撤诉','讨论撤诉','可能撤诉','协商撤诉'))
        and not any(c in text for c in ('申请撤诉','准许撤诉','撤诉裁定','移送裁定','移送管辖','解除保全'))):
        return False
    return matched or (kind in {
        'FILE_CLAIM','COURT_ACCEPTANCE','PROCEDURAL_SERVICE','HEARING_RECORD',
        'COURT_HEARING_TRANSCRIPT','FILE_CONSOLIDATION_REQUEST','PROCEDURAL_OBJECTION_FILED',
        'JUDGMENT','FINAL_MERITS_JUDGMENT','FILE_WITHDRAWAL','PROCEDURAL_MAIL_DISPATCH'
    } and spec['id'] in ('FILING_JURISDICTION','SERVICE_HEARING','CROSS_CASE_PROCEDURAL_EFFECT'))

DOMAINS=('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL')


def _written_fee_cues(result):
    # Read only the disposition of an anchored original. A requested award
    # in the complaint is not a cost order. Never create a payment event.
    corpus=result.get('machine_context_intake') or {}
    cues=defaultdict(set)
    if not corpus.get('search_open') or not result.get('documentary_source_review'):
        return cues
    from documentary_source_conduction import verified_carriers, disposition
    docs={d['doc_id']:d for d in corpus['sources']}
    for act,anchors,group,_ in verified_carriers(result,docs):
        clause=disposition(anchors,act['case_id'],group)
        for sentence in re.split(r'[。；]',clause):
            if not re.match(r'^(?:[一二三四五六七八九十\d]+[、.])?(?:本案)?案件受理费',sentence):
                continue
            if re.search(r'申请|请求|主张|拟|是否|不予支持|另行决定|如果|假如',sentence):
                continue
            if re.search(r'\d[\d,.，]*元',sentence):
                cues['FEE_DUE_PREPAYMENT'].add(act['action_id'])
            if re.search(r'由[^。；]{1,100}?(?:负担|承担)',sentence):
                cues['FEE_ALLOCATION_REFUND'].add(act['action_id'])
    return cues


def derive(result:dict)->dict:
    master=result['origin_master_action_ledger']
    actions=master['actions']
    written=_written_fee_cues(result)
    route_ids={x['path_id'] for x in result['responsibility_ledger']}
    cases=defaultdict(list)
    by_action={str(a['action_id']):[] for a in actions}
    for a in actions:
        cases[str(a.get('case_id') or 'CASE_ID_PENDING')].append(a)
    rows=[]
    for case_id,items in sorted(cases.items()):
        ordered=sorted(items,key=lambda a:(str(a.get('occurred_at') or '9999-99-99'),str(a['action_id'])))
        for spec in CHECKS:
            # Judicial file authenticity and procedural validity cannot be
            # inferred merely from matching words. Cues only trigger review.
            matched=[a for a in ordered if _actual_trigger(a,spec) or a['action_id'] in written.get(spec['id'],())]
            anchors=matched  # Never assign unrelated acts to a missing procedural source.
            aids=[str(a['action_id']) for a in anchors]
            for aid in aids:by_action[aid].append(f'{case_id}:{spec["id"]}')
            paths={domain:sorted({pid for a in anchors for pid in
                a['responsibility_exact_path_ids_by_domain'].get(domain,[])}) for domain in DOMAINS}
            union=set().union(*(set(v) for v in paths.values()))
            if not union<=route_ids:raise AssertionError('PROCEDURAL_ROOT_ORPHAN_ROUTE')
            for stage in STAGES:
                if not union<=set(result['responsibility_pipeline'][stage]):
                    raise AssertionError('PROCEDURAL_ROOT_MISSING_FIVE_STAGE_ROUTE')
            refs={str(a['action_id']):{
                  'source_record_digest':a['source_record_digest'],
                  'source_root':a.get('source_root'),
                  'evidence_refs':list(a.get('evidence_refs') or []),
                  'occurred_at':a.get('occurred_at'),
                  'actor_ids':list(a.get('actor_ids') or [])} for a in anchors}
            rows.append({'node_id':f'{case_id}:{spec["id"]}',
                'case_id':case_id,'issue_id':spec['id'],'review_name':spec['name'],
                'root_action_ids':aids,'matched_cue_action_ids':[str(a['action_id']) for a in matched],
                'origin_by_action':refs,
                'chronology':[{'action_id':str(a['action_id']),'occurred_at':a.get('occurred_at')}
                              for a in anchors],
                'document_requirements':list(spec['source_originals']),
                'statutory_basis_candidate':spec['law'],
                'favorable_effect_if_confirmed':spec['effect'],
                'review_state':('SOURCE_CUE_RECORDED_ORIGINAL_TO_VERIFY' if matched
                    else 'NO_MATCHED_ACTION_INFORMATIONAL_ONLY'),
                'no_matched_procedural_act_is_not_a_factual_or_legal_precondition':not bool(matched),
                'procedural_validity':'NOT_ESTABLISHED_NOR_REJECTED',
                'fee_payment_or_refund':'UNVERIFIED_NOT_NONPAYMENT' if 'FEE' in spec['id'] else 'NOT_APPLICABLE',
                'exact_path_ids_by_domain':paths,
                'five_stage_exact_path_ids':{s:sorted(union) for s in STAGES},
                'weight':{'dependency_rank':spec['rank'],
                  'original_record_trigger_count':len(matched),
                  'priority_score':max(1,10-spec['rank'])+(2 if matched else 0),
                  'review_only_not_statutory_proof_or_crime_score':True},
                'sources_not_independent_by_filename_alone':True,
                'authority_and_norm_version_must_be_verified':True})
    # Each actual linked action can only occur at its original timestamp; the
    # order of legal questions does NOT order or condition human events.
    return {'contract_id':RULES['contract_id'],
        'zero_root_action_count':len(actions),'zero_root_route_count':len(route_ids),
        'review_order':[x['node_id'] for x in rows if x['root_action_ids']],
        'informational_unmapped_questions':[x['node_id'] for x in rows if not x['root_action_ids']],
        'review_order_not_objective_event_chronology':True,
        'nodes':rows,'by_original_action':{k:sorted(set(v)) for k,v in by_action.items()},
        'burden_contract':'PARTY_CLAIM_NOT_PROOF_OF_FEE_DEBT_OR_INVALID_FILING',
        'nonnegotiable_separation':['claim_right','filing_conditions','case_fee','preservation_fee',
                                     'fee_allocation_refund','judicial_act','civil_liability','criminal_elements'],
        'dependency_weight_is_review_order_only':True}


def attach(result:dict,terminal:dict)->dict:
    data=result.get('procedural_genesis_and_fee_conduction')
    if not data:raise AssertionError('PROCEDURAL_ROOT_NOT_GENERATED_BEFORE_TERMINAL')
    terminal['procedural_genesis_and_fee_conduction']=deepcopy(data)
    for row in terminal['tier1_exposed_prohibited_conduct_and_liability']:
        row['procedural_genesis_node_ids']=list(data['by_original_action'][str(row['action_id'])])
    for row in terminal['tier2_all_actor_offense_and_entry_elements']:
        row['procedural_genesis_node_ids']=sorted({node for aid in row['original_action_ids']
                         for node in data['by_original_action'][str(aid)]})
    terminal['tier3_claimant_relief_and_structural_procedure']['procedural_genesis_review_order']=list(data['review_order'])
    verify(result,terminal)
    return data


def verify(result:dict,terminal:dict)->bool:
    expected=derive(result)
    if result.get('procedural_genesis_and_fee_conduction')!=expected or \
       result.get('strategy_six_questions',{}).get('procedural_genesis_and_fee_conduction')!=expected or \
       terminal.get('procedural_genesis_and_fee_conduction')!=expected:
        raise AssertionError('PROCEDURAL_ROOT_TO_FINAL_BROKEN')
    for row in terminal['tier1_exposed_prohibited_conduct_and_liability']:
        if row.get('procedural_genesis_node_ids')!=expected['by_original_action'][str(row['action_id'])]:
            raise AssertionError('PROCEDURAL_TIER1_ORIGINAL_ACTION_LINK_BROKEN')
    for row in terminal['tier2_all_actor_offense_and_entry_elements']:
        nodes=sorted({n for aid in row['original_action_ids'] for n in expected['by_original_action'][str(aid)]})
        if row.get('procedural_genesis_node_ids')!=nodes:
            raise AssertionError('PROCEDURAL_TIER2_ORIGINAL_ACTION_LINK_BROKEN')
    if terminal['tier3_claimant_relief_and_structural_procedure'].get('procedural_genesis_review_order')!=expected['review_order']:
        raise AssertionError('PROCEDURAL_TIER3_PRECONDITION_LOST')
    return True
