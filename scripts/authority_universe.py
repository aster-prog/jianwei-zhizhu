"""Unified source-first legal issue-spotting consumer of canonical human-action facts.

A substantive offense must never depend on a separate offense's success/failure.
No new human identities, source roots, liability paths or legal findings are created.
"""
from __future__ import annotations
from functools import lru_cache
from collections import defaultdict
import fact_temporal_context as _fact_context
import machine_context_corpus as _machine
import constitutional_basis_graph as _CONSTITUTION
from copy import deepcopy
from pathlib import Path
import json
import hashlib
import re

DOMAINS=('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL')
STAGES=('intake','fact_network','liability','strategy','final_output')
ROOT=Path(__file__).resolve().parents[1]
REGISTRY=ROOT/'rules'/'authority_universe.json'


def _event_paths(result):
    """Index original three-domain routes once; never allocate a new path."""
    out=defaultdict(lambda:defaultdict(list))
    ids=set()
    for route in result['responsibility_ledger']:
        pid=route['path_id'];aid=str(route['event_id']);domain=route['domain']
        if pid in ids or domain not in DOMAINS or not all(stage in route['trace'] for stage in STAGES):
            raise AssertionError('invalid or duplicate original five-stage liability path: '+str(pid))
        ids.add(pid);out[aid][domain].append(pid)
    return {aid:{d:sorted(domains.get(d,[])) for d in DOMAINS}
            for aid,domains in out.items()}


def _carry_exact_paths(ledger, action_id, domains, values):
    """Project inherited fields to all existing stages, never cross event/actor."""
    for domain,ids in domains.items():
        if domain not in DOMAINS or not ids:
            raise AssertionError('derived stage dropped original responsibility domain')
        for pid in ids:
            path=ledger[pid]
            if str(path['event_id'])!=str(action_id) or path['domain']!=domain:
                raise AssertionError('derived stage borrowed another event liability path')
            for target in (path,*(path['trace'][stage] for stage in STAGES)):
                for key,value in values.items():
                    target[key]=deepcopy(value)


def _prohibition_candidates_by_action(result):
    """Role-based prohibitions are research candidates, not proved violations."""
    out=defaultdict(set)
    for duty in (result.get('role_duty_obligation_audit') or {}).get('duty_ledger') or []:
        if duty.get('operator')!='PROHIBITED_CONDUCT':continue
        authorities=duty.get('applicable_law_candidates') or []
        for aid in duty.get('actual_event_ids') or []:
            for value in authorities:
                if value:out[str(aid)].add(str(value))
    return {aid:sorted(items) for aid,items in out.items()}

# Investigative facets describe questions, not findings or presumed defendants.
ELEMENT_AXES = ('HUMAN_CONDUCT', 'ROLE_AND_DUTY', 'PRIOR_KNOWLEDGE',
                'BENEFIT_AND_FUNDS', 'RESPONSIBLE_ACTOR', 'CAUSAL_EFFECT')
AXIS_QUESTIONS = {
    'HUMAN_CONDUCT': '谁于何时实施何种行为及具体步骤',
    'ROLE_AND_DUTY': '谁负何种行为时有效的职责、权限与禁止义务',
    'PRIOR_KNOWLEDGE': '何人于何时获知何事实而作何选择',
    'BENEFIT_AND_FUNDS': '财产由谁控制、经何账户流转及最终归谁受益',
    'RESPONSIBLE_ACTOR': '具体发起、批准、指使、帮助及实施者分别是谁',
    'CAUSAL_EFFECT': '实际结果、损害及行为之间的因果如何验证',
}
AXIS_ORIGINALS = {
    'HUMAN_CONDUCT': '原始操作、文书制作、交接与实际实施记录',
    'ROLE_AND_DUTY': '任职任期、岗位职责、授权、审批和禁止性规范原文',
    'PRIOR_KNOWLEDGE': '先前通知、送达、通讯、指示及其时间戳',
    'BENEFIT_AND_FUNDS': '原始凭证、全量账户流水、实际控制和利益流转',
    'RESPONSIBLE_ACTOR': '签名、印章使用、账户操作者、职务身份及上下级指令',
    'CAUSAL_EFFECT': '交易履行、财产损益、程序后果及独立因果证据',
}

# These are evidence *discovery* labels, NOT statutory-element findings.
FACET_TERMS={
 'DECEPTION':('虚构交易','虚构事实','隐瞒真相','欺骗','骗取','诈骗','虚构债权','编造交易'),
 'PROPERTY_DISPOSITION':('转账','汇款','交付财产','处分财产','转移款项','付款','打款','银行流水','财产交付','支付资金'),
 'ILLEGAL_GAIN':('非法占有','据为己有','私吞','侵吞','占为己有','骗走财产','将款项转入个人账户','侵占'),
 'FABRICATED_CIVIL_RELATION':('捏造合同','捏造债权','捏造民事关系','捏造债务','虚构民事纠纷','无中生有的借贷','不存在的借款','虚假债权'),
 'FAKE_FILING':('伪造起诉','凭空捏造诉讼','捏造事实起诉','虚假诉讼'),
 'FORGED_EVIDENCE':('伪造证据','篡改证据','伪造证明','篡改合同','编造证言','伪造证言','虚假证据'),
 'WITNESS_INTERFERENCE':('指使作伪证','贿买证人','威胁证人','妨害作证','阻碍证人作证'),
 'EVIDENCE_DESTRUCTION':('毁灭证据','销毁证据','帮助毁灭证据'),
 'FAKE_SEAL_OR_DOCUMENT':('伪造印章','假公章','伪造公文','伪造证件','伪造公司印章'),
 'OFFICE_PROPERTY':('利用职务便利侵占','侵占单位财物','职务侵占','本单位资产','单位财产被占'),
 'OFFICE_FUNDS':('挪用公司资金','挪用单位资金','挪用资金'),
 'PUBLIC_PROPERTY':('公款被侵占','国有财产被侵占','国家财产被占','贪污','侵吞公款'),
 'BRIBERY_BENEFIT':('行贿','受贿','收受贿赂','索贿','利益输送','收受好处费'),
 'OFFICIAL_POWER':('职务权限','审批决定','司法工作人员','国家工作人员','承办法官','依法履职','审判员','滥用公权','行使公权'),
 'ABUSE_OF_POWER':('滥用职权','明知违规仍','故意违法审批','枉法裁判','故意违背事实和法律','利用程序规避审查'),
 'DUTY_OMISSION':('拒不履职','不履行职责','应当审查却不审','明知应审不审','玩忽职守'),
 'JUDICIAL_DECISION':('裁判决定','枉法裁判','枉法判决','违法裁判','作出判决','作出裁定','庭审裁判'),
 'EXECUTION_ABUSE':('违法执行','违规冻结','执行滥权','执行失职','滥用执行权'),
 'EXECUTION_EVASION':('拒不执行生效裁判','有能力执行而拒不执行','拒执'),
 'PROPERTY_CONCEALMENT':('隐匿财产逃避执行','转移财产逃避执行','隐瞒可供执行财产')}


@lru_cache(maxsize=9)
def _authority_validator(raw, name):
    from jsonschema import Draft202012Validator
    spec=json.loads(raw)['$defs'][name]
    Draft202012Validator.check_schema(spec)
    return Draft202012Validator(spec)


def _validator_for(name):
    return _authority_validator((ROOT/'schemas'/'continuity_conduction.schema.json').read_bytes(), name)


def load_registry():
    o=json.loads(REGISTRY.read_text(encoding='utf-8'))
    routes=o['routes']; ids=[r['route_id'] for r in routes]
    if not ids or len(ids)!=len(set(ids)):raise AssertionError('central legal authority keys duplicate/missing')
    if not o.get('no_offense_monopoly'):raise AssertionError('single offense monopoly forbidden')
    try:
        _validator_for('authority_universe_registry').validate(o)
    except ImportError:
        # Python structural checks below remain mandatory; absence of the optional
        # dependency is transparent, never a claim of schema validation success.
        o['jsonschema_optional_runtime_unavailable']=True
    byid=set(ids)
    for r in routes:
        if r['domain'] not in DOMAINS or not r['source']['official_url'].startswith('https://'):
            raise AssertionError('legal authority must link a concrete original official source')
        if not r['specific_elements_to_prove'] or not r['procedure']['request'] or not r['procedure']['favorable_effect']:
            raise AssertionError('authority must reach specific element and procedure')
        if set(r['clink_article_links'])-byid:raise AssertionError('Clink points to missing article')
        if any(f not in FACET_TERMS for f in r['facets_any']):
            raise AssertionError('undefined structured fact facet')
        axes=r.get('element_inquiry_axes')
        if not isinstance(axes,list) or len(axes)!=len(r['specific_elements_to_prove']):
            raise AssertionError('each statutory element requires an explicit reverse investigation mapping')
        if any(not isinstance(row,list) or not row or set(row)-set(ELEMENT_AXES) for row in axes):
            raise AssertionError('unmapped or invalid statutory-element investigation axis')
    _validate_source_tree(o['law_source_tree'])
    _CONSTITUTION.validate_catalog(o['law_source_tree'])
    return o


def _validate_source_tree(tree):
    nodes={n['node_id']:n for n in tree['nodes']}
    if len(nodes)!=len(tree['nodes']) or tree['constitution_root']!='PRC_CONSTITUTION':
        raise AssertionError('constitution rooted official law source tree lost nodes')
    needed={'PRC_CONSTITUTION','PRC_NATIONAL_LAW','PRC_ADMIN_REG','PRC_SUPERVISION_REG',
            'PRC_DEPARTMENT_RULE','PRC_LOCAL_GOV_RULE','PRC_LOCAL_LEGISLATION',
            'PRC_JUDICIAL_INTERPRETATION','PRC_MILITARY_REG','PRC_PARTY_INTERNAL',
            'PRC_PARTY_DISCIPLINE','HKSAR_BASIC_LAW','HKSAR_ORDINANCES','HKSAR_COMMON_LAW'}
    if not needed.issubset(nodes):raise AssertionError('statutory/Party/HK law source system disappeared')
    for node in nodes.values():
        if node['parent_id'] is not None and node['parent_id'] not in nodes:
            raise AssertionError('law source parent not found: '+node['node_id'])
        if not str(node['official_index']).startswith('https://'):
            raise AssertionError('missing official law publication entry: '+node['node_id'])
        seen=set();item=node
        while item['parent_id'] is not None:
            if item['node_id'] in seen:raise AssertionError('law source tree cycle')
            seen.add(item['node_id']);item=nodes[item['parent_id']]
    if len(tree.get('normative_relationships') or [])<9:
        raise AssertionError('constitutional effect / interpretation / disciplinary relation graph lost')
    for e in tree['normative_relationships']:
        if e['from_node'] not in nodes or e['to_node'] not in nodes:
            raise AssertionError('normative graph link to nonexistent legal system')
    if nodes['PRC_PARTY_INTERNAL']['parent_id'] is not None:
        raise AssertionError('party discipline must not be mistaken for a state-law rank')
    if nodes['HKSAR_BASIC_LAW']['parent_id']!='PRC_CONSTITUTION' or not tree['hong_kong_only_on_fact_trigger']:
        raise AssertionError('Hong Kong legal system conditional independence lost')
    seen_inst=set()
    for instrument in tree['indexed_instruments']:
        if instrument['instrument_id'] in seen_inst or instrument['node_id'] not in nodes:
            raise AssertionError('law title index duplicate or orphan')
        seen_inst.add(instrument['instrument_id'])
        if instrument['citation_status']!='NOT_A_VERIFIED_ARTICLE_CITATION':
            raise AssertionError('uncorroborated law portal presented as verified statutory provision')
    systems={x['system_id'] for x in tree['research_systems']}
    if len(systems)!=len(tree['research_systems']) or len(systems)<15:
        raise AssertionError('full civil-criminal-administrative oversight discovery systems lost')
    if any(x['source_node_id'] not in nodes or x['primary_domain'] not in DOMAINS
           or not x['claimant_instrument'] for x in tree['research_systems']):
        raise AssertionError('law system lacks applicable source/action/route')
    return tree


def _source_five_dimensions(action, case, role_ledger):
    """Project only supported original fields, not AI-invented mental states."""
    buckets={
        'objective_conduct':('original_human_context','choice_made','selected_option','behavior_type','source_field'),
        'knowledge_and_choice':('actor_knowledge','knowledge_status','prior_notice','known_before_choice','subjective_state','intent_indicators','choice_voluntariness'),
        'benefit_flow':('benefit_flow','beneficiary','funds_destination','money_flow','economic_gain','property_disposition'),
        'legal_and_factual_effect':('actual_effect','rights_effect','loss_effect','procedure_effect','claimant_harm','legal_effect'),
        'role_and_duty':('role','position','service_status','competence','statutory_duty','duty_omission','prohibition','duty_violation'),
    }
    data={k:[] for k in buckets}
    eid=action['action_id']
    originals=[action]+[r for r in case.get('events') or [] if isinstance(r,dict) and
            str(r.get('id') or r.get('event_id') or '')==eid]
    for obj in originals:
        for target,fields in buckets.items():
            for key in fields:
                value=obj.get(key)
                if isinstance(value,str) and value.strip():data[target].append(value.strip())
                elif isinstance(value,(list,tuple)):
                    data[target].extend(x for x in value if isinstance(x,str) and x.strip())
        if obj is not action:
            for key in ('description','original_text','kind'):
                if obj.get(key):data['objective_conduct'].append(str(obj[key]))
    subjects={_canon(x) for x in action.get('actor_ids') or []}
    for duty in role_ledger:
        if eid not in {str(z) for z in duty.get('actual_event_ids') or []} or _canon(duty.get('actor_id')) not in subjects:
            continue
        for key in ('operator','duty_name','duty_question','position','sector'):
            if duty.get(key):data['role_and_duty'].append(str(duty[key]))
    for key in data:data[key]=list(dict.fromkeys(data[key]))
    return data


def _tree_action_text(action, case):
    # Backward-compatible plain-text view, anchored in exact original event.
    return ' '.join(x for v in _source_five_dimensions(action,case,[]) .values() for x in v).lower()


def _source_tree_research(case, result, registry, actions, paths):
    # Every (action, legal system) is screened; no keyword exclusion may close a
    # criminal, party, military, civil or organizational liability path.
    tree=_validate_source_tree(registry['law_source_tree'])
    roles=result.get('role_duty_obligation_audit',{}).get('roles') or []
    actors=result.get('all_participant_actor_root',{}).get('participants') or []
    role_text={}
    for row in list(roles)+list(actors):
        aid=_canon(row.get('actor_id') or row.get('id'))
        if aid:role_text[aid]=' '.join(str(row.get(k) or '') for k in ('sector','position','role','party_role','institution','service_status')).lower()
    procedures=result['strategy_six_questions'];coverage=[];inquiries=[];refs=defaultdict(set)
    by_action={a['action_id']:a for a in actions.values()}
    for aid,act in by_action.items():
        exact={domain:sorted(p['path_id'] for p in result['responsibility_ledger'] if
             str(p.get('event_id'))==aid and p.get('domain')==domain) for domain in DOMAINS}
        if any(not exact[d] for d in DOMAINS) or exact!={d:sorted(act['responsibility_exact_path_ids_by_domain'][d]) for d in DOMAINS}:
            raise AssertionError('law source tree attempted project-level or misattributed route: '+aid)
        dims=_source_five_dimensions(act,case,result.get('role_duty_obligation_audit',{}).get('duty_ledger') or [])
        text=' '.join(x for v in dims.values() for x in v).lower()
        text+=' '+' '.join(role_text.get(_canon(pid),'') for pid in act.get('actor_ids') or [])
        # Only case-original HK factor opens HK branch; unrelated keyword in a law
        # title/portal does not trigger applicable HK laws.
        hk_gate=any(v in text for v in ('香港','hong kong','hksar')) or bool(case.get('hk_case_factor_verified'))
        for sys in tree['research_systems']:
            hit=sorted({token for token in sys['triggers'] if token.lower() in text})
            is_hk=sys['source_node_id'].startswith('HKSAR_')
            status='PENDING_SOURCE_FACTS_NOT_EXCLUDED'
            if is_hk and not hk_gate:status='HKSAR_NOT_TRIGGERED_NO_FORCED_MAINLAND_LAW_MIXING'
            elif hit:status='OPEN_LEGAL_SYSTEM_REVIEW_ARTICLE_VERSION_PENDING'
            coverage.append({'action_id':aid,'system_id':sys['system_id'],'status':status,
                 'signal_matches':hit,'source_node_id':sys['source_node_id']})
            if not hit or (is_hk and not hk_gate):continue
            legal_id='SOURCE_TREE_REVIEW:'+aid+':'+sys['system_id']
            inquiry={'research_id':legal_id,'action_id':aid,'actor_ids':list(act.get('actor_ids') or []),
               'case_id':act['case_id'],'occurred_at':act.get('occurred_at'),
               'original_evidence_refs':list(act.get('evidence_refs') or []),
               'source_root':act.get('source_root'),'five_dimensional_evidence_fields':deepcopy(dims),
               'source_node_id':sys['source_node_id'],
               'research_system_id':sys['system_id'],'signal_matches':hit,
               'legal_question':sys['legal_question'],
               'official_research_entry':next(n['official_index'] for n in tree['nodes'] if n['node_id']==sys['source_node_id']),
               'possible_instruments_not_verified':sorted({v['title_zh'] for v in tree['indexed_instruments'] if v['node_id']==sys['source_node_id'] and (not v.get('duplicate_same_norm_alias_only') or v.get('military_specialized_cross_index'))}),
               'original_law_text_lookup_required':True,
               'article_and_occurrence_version':'PENDING_OFFICIAL_TEXT_AND_EVENT_DATE_CHECK',
               'claimant_request':'核验具体条文、法定要件及有利例外后，'+sys['claimant_instrument'],
               'target':sys['competent_recipient'],
               'primary_domain':sys['primary_domain'],
               'linked_event_liability_path_ids':list(exact[sys['primary_domain']]),
               'open_three_domain_routes_by_event':deepcopy(exact),
               'candidate_not_established':True,'case_specific_law_applicability_not_presumed':True,
               'actual_external_submission':'NOT_EXECUTED'}
            inquiries.append(inquiry)
            for pid in inquiry['linked_event_liability_path_ids']:
                refs[pid].add(legal_id)
                route=paths[pid];route.setdefault('source_tree_review_ids',[]).append(legal_id)
                for st in STAGES:
                    route['trace'][st].setdefault('source_tree_review_ids',[]).append(legal_id)
        act['source_tree_review_ids']=sorted(q['research_id'] for q in inquiries if q['action_id']==aid)
    # Same subject across legal systems; no silence where existing 14 named offenses do not match.
    report={'tree_id':tree['tree_id'],'constitution_root':tree['constitution_root'],
        'catalog_node_count':len(tree['nodes']),'indexed_instrument_count':len(tree['indexed_instruments']),
        'research_system_count':len(tree['research_systems']),
        'law_structure_nodes':deepcopy(tree['nodes']),
        'per_action_system_coverage':coverage,'per_action_inquiries':inquiries,
        'status':'SOURCE_INDEX_CONNECTED_ALL_ORIGINAL_ARTICLE_TEXT_NOT_INGESTED',
        'version_and_jurisdiction_not_claimed_verified':True,
        'law_source_catalog_not_complete_text_database':True,
        'operative_basis_ingress':_CONSTITUTION.ingress(tree,by_action)}
    result['law_source_tree_network']=report
    result['legal_authority_universe']['source_tree_id']=tree['tree_id']
    result['legal_authority_universe']['law_source_tree_system_count']=len(tree['research_systems'])
    procedures['law_source_tree_network']=deepcopy(report)
    procedures['law_source_tree_actionable_requests']=deepcopy(inquiries)
    # Set references only on actual old duty actor-action links; unverified person identity cannot travel by homonym.
    for row in result.get('role_duty_obligation_audit',{}).get('duty_ledger') or []:
        own=_canon(row.get('actor_id'))
        row['source_tree_review_ids']=sorted({q['research_id'] for q in inquiries if
            q['action_id'] in set(map(str,row.get('actual_event_ids') or [])) and own in set(map(_canon,q['actor_ids']))})
    for row in result.get('role_sanction_feedback',{}).get('actions') or []:
        row['source_tree_review_ids']=sorted(q['research_id'] for q in inquiries if q['action_id']==row['action_id'])
    procedures['origin_master_action_ledger']=deepcopy(result['origin_master_action_ledger'])
    if result.get('preissue_choice_conduction'):
        result['preissue_choice_conduction']['origin_master_action_ledger']=deepcopy(result['origin_master_action_ledger'])
    if result.get('role_sanction_feedback'):
        procedures['role_sanction_feedback']=deepcopy(result['role_sanction_feedback'])
    return report


def _verify_source_tree(result, registry, acts, ledger):
    tree=registry['law_source_tree']; net=result.get('law_source_tree_network')
    if not net or net.get('tree_id')!=tree['tree_id']:
        raise AssertionError('constitution-rooted source tree disappeared before final output')
    if net.get('operative_basis_ingress')!=_CONSTITUTION.ingress(tree,acts):
        raise AssertionError('constitutional operative source ingress lost original action or root')
    if net.get('law_structure_nodes')!=tree['nodes'] or net.get('catalog_node_count')!=len(tree['nodes']) or \
       net.get('indexed_instrument_count')!=len(tree['indexed_instruments']) or \
       net.get('research_system_count')!=len(tree['research_systems']):
        raise AssertionError('law source hierarchy or original official entry disappeared')
    coverage=net['per_action_system_coverage'];rs=tree['research_systems']
    if {(x['action_id'],x['system_id']) for x in coverage} != {(aid,sys['system_id']) for aid in acts for sys in rs}:
        raise AssertionError('a legal system disappeared from all-facts screening')
    strategy=result['strategy_six_questions'];inquiries=net['per_action_inquiries']
    if strategy.get('law_source_tree_network')!=net or strategy.get('law_source_tree_actionable_requests')!=inquiries:
        raise AssertionError('source system request lost before final claimant strategy')
    wanted={(x['action_id'],x['system_id']) for x in coverage if x['status']=='OPEN_LEGAL_SYSTEM_REVIEW_ARTICLE_VERSION_PENDING'}
    if {(q['action_id'],q['research_system_id']) for q in inquiries}!=wanted:
        raise AssertionError('legal system issue spotted but executable rights research missing')
    byaction=defaultdict(set)
    for q in inquiries:
        aid=q['action_id'];byaction[aid].add(q['research_id'])
        if not q['claimant_request'] or not q['target'] or not q['five_dimensional_evidence_fields'] or not q['original_law_text_lookup_required'] or q['article_and_occurrence_version']!='PENDING_OFFICIAL_TEXT_AND_EVENT_DATE_CHECK':
            raise AssertionError('legal source article and actionable procedure lost')
        exact={d:sorted(x['path_id'] for x in result['responsibility_ledger'] if x['event_id']==aid and x['domain']==d) for d in DOMAINS}
        if q['open_three_domain_routes_by_event']!=exact or q['linked_event_liability_path_ids']!=exact[q['primary_domain']]:
            raise AssertionError('source tree mixed another person event liability')
        for pid in q['linked_event_liability_path_ids']:
            if q['research_id'] not in ledger[pid].get('source_tree_review_ids',[]):
                raise AssertionError('source tree receiver lost at original liability')
            for stage in STAGES:
                if q['research_id'] not in ledger[pid]['trace'][stage].get('source_tree_review_ids',[]):
                    raise AssertionError('source tree evidence/claimant action lost at '+stage)
    for aid,act in acts.items():
        if set(act.get('source_tree_review_ids') or [])!=byaction[aid]:
            raise AssertionError('source tree → original event reverse transmission lost')
    for row in result.get('role_duty_obligation_audit',{}).get('duty_ledger') or []:
        own=_canon(row.get('actor_id'))
        expected={q['research_id'] for q in inquiries if q['action_id'] in set(map(str,row.get('actual_event_ids') or [])) and own in set(map(_canon,q['actor_ids']))}
        if set(row.get('source_tree_review_ids') or [])!=expected:
            raise AssertionError('legacy role provider dropped: source tree job duty receiver lost')
    for row in result.get('role_sanction_feedback',{}).get('actions') or []:
        if set(row.get('source_tree_review_ids') or [])!=byaction[row['action_id']]:
            raise AssertionError('source tree sanctions reverse endpoint lost')


def _canon(value):
    return str(value or '').replace('::PERSON::','::',1)


def _extract_facets(action,case):
    explicit=set()
    for key in ('legal_signals','conduct_tags','fact_facets','alleged_behavior_tags'):
        x=action.get(key) or []
        if isinstance(x,str):x=[x]
        if isinstance(x,(tuple,list,set)):explicit.update(str(a).upper() for a in x)
    source=str(action.get('original_human_context') or '')+' '+str(action.get('choice_made') or '')
    # Only attach original event text by an exact identifier; no project-level factual assignment.
    aid=str(action.get('action_id'))
    for event in (case.get('events') or []):
        if not isinstance(event,dict):continue
        if str(event.get('id') or event.get('event_id') or '')==aid:
            source+=' '+str(event.get('description') or '')+' '+str(event.get('original_text') or '')
            tags=event.get('fact_facets') or []
            if isinstance(tags,list):explicit.update(str(x).upper() for x in tags)
    inferred={f for f,phrases in FACET_TERMS.items() if any(phrase in source for phrase in phrases)}
    valid=explicit&set(FACET_TERMS)
    return sorted(inferred|valid),{'structured_labels':sorted(valid),'phrase_indicators':sorted(inferred),
       'not_a_substantive_evidentiary_finding':True}


def _all_supplied_reverse_source_inventory(case):
    """Index every canonical document occurrence, including unread carriers.

    This is an investigation coverage inventory; it does not decode files or
    conclude which person performed an act. Content hashes identify versions,
    not independent corroboration.
    """
    import hashlib
    records=[]
    for index,doc in enumerate(case.get('documents') or []):
        if not isinstance(doc,dict):
            raise TypeError('received document carrier must remain a mapping')
        did=str(doc.get('doc_id') or doc.get('material_id') or doc.get('id') or f'UNIDENTIFIED_DOCUMENT:{index}')
        content=' '.join(str(doc.get(k) or '') for k in ('body','text','original_text','extracted_text','transcript'))
        readable=bool(content.strip())
        records.append({'intake_occurrence_index':index,'document_id':did,
            'source_root':str(doc.get('source_root') or did),
            'case_id':str(doc.get('case_id') or ''),
            'text_available':readable,
            'readable_text_sha256':hashlib.sha256(content.encode('utf-8')).hexdigest() if readable else None,
            'investigation_state':'REVIEW_ORIGINAL_FOR_UNMAPPED_BEHAVIORS_EVEN_WITHOUT_MATCHING_PHRASES'
            if readable else 'UNREAD_OR_NON_TEXT_CARRIER_REQUIRES_ORIGINAL_EXTRACTION',
            'source_independence_and_actor_identity_not_yet_proven':True})
    return records


# The output is a proof ledger, not a police evidence-collection procedure.
# A phrase locates a verbatim passage; it does not prove an element or its author.
AXIS_EVIDENCE_MARKERS = {
    'HUMAN_CONDUCT': ('提交','制作','签署','指示','审批','履行','申请','操作','经办','实施'),
    'ROLE_AND_DUTY': ('任职','岗位','职责','授权','委托','经理','经办','批准','职务','监管'),
    'PRIOR_KNOWLEDGE': ('收悉','已知','知悉','收到通知','签收','告知','送达','事先','明知'),
    'BENEFIT_AND_FUNDS': ('收款','转账','汇款','账户','付款','支付','财产','受益','流水'),
    'RESPONSIBLE_ACTOR': ('签名','盖章','代理','经办人','负责人','批准','指令','控制'),
    'CAUSAL_EFFECT': ('损失','导致','因此','合同','判决','执行','债务','损害'),
}


def _source_passages(case, action, axes, session=None):
    """Full source opened first; locate all exact occurrences, no hit-window clipping."""
    session=session or _machine.session_for_case(case)
    rows={};indices={d['doc_id']:i for i,d in enumerate(session.manifest['sources'])}
    cited=set(map(str,action.get('evidence_refs') or []));root=str(action.get('source_root') or '')
    act_case=str(action.get('case_id') or '')
    terms={word for axis in axes for word in AXIS_EVIDENCE_MARKERS[axis]}
    for word,c in session.search(terms):
        did=c['doc_id'];source=session.sources[did];doc_case=str(source.get('case_id') or '')
        relation=('SAME_CASE_SOURCE_NOT_ACTOR_PROOF' if doc_case and doc_case==act_case else
            'OTHER_CASE_CONTEXT_NOT_ACTOR_PROOF' if doc_case and doc_case!=act_case else 'CASE_LINK_UNVERIFIED')
        spans=c['containing_paragraph_refs'];start=min(p['start'] for p in spans);end=max(p['end'] for p in spans)
        key=(did,c['field_id'],start,end,c['section'])
        if key not in rows:
            field=session.fields[(did,c['field_id'])][1]
            rows[key]={'document_id':did,'intake_occurrence_index':indices[did],
              'source_offset_in_line':0,'source_root':c['source_root'],'source_field':c['source_field'],
              'line_in_field':spans[0]['line_start'],'original_page_if_supplied':c['original_page_numbers'],
              'verbatim_excerpt':field['exact_supplied_text'][start:end],
              'case_relation':relation,'linked_to_original_action_reference':did in cited or did==root,
              'same_document_reference_is_not_speaker_or_actor_attribution':True,
              'evidentiary_status':'LOCATED_PASSAGE_NOT_ELEMENT_PROVED','actor_and_intent_not_inferred_from_phrase':True,
              'context_hits':[]}
        rows[key]['context_hits'].append(c)
    return list(rows.values())


def _offense_hypotheses(action, registry, reverse_rows, facets, linked_facets):
    """Crime hypotheses precede the legal-evidence matrix and adjudication.

    Enumerate every registered criminal theory even when lexical triggers miss;
    no hypothesis is promoted into an asserted crime without proof of elements.
    """
    groups={}
    for row in reverse_rows:groups.setdefault(row['candidate_law_route'],[]).append(row)
    hypotheses=[]
    for rule in registry['routes']:
        if rule['domain']!='PERSONAL_CRIMINAL':continue
        direct=sorted(set(rule['facets_any'])&set(facets))
        adjacent=sorted((set(rule['facets_any'])&set(linked_facets))-set(direct))
        rows=groups[rule['route_id']]
        hypotheses.append({
          'hypothesis_id':f'OFFENSE_HYP:{action["action_id"]}:{rule["route_id"]}',
          'source_action_id':action['action_id'],
          'original_actor_ids':list(action.get('actor_ids') or []),
          'possible_offense':rule['title_zh'],
          'law_article_zh':rule['law_article_zh'],
          'law_source_url':rule['source']['official_url'],
          'law_version':'EVENT_DATE_OFFICIAL_ARTICLE_TO_VERIFY',
          'suspicion_basis':{'original_action_id':action['action_id'],
             'direct_recorded_facets':direct,'other_actions_context_only':adjacent,
             'source_evidence_refs':list(action.get('evidence_refs') or [])},
          'elements_and_case_evidence':[{
            'element':r['registered_element_to_investigate'],
            'recorded_evidence_passages':r['verbatim_original_passages'],
            'unproved_element_facts':r['unverified_facts_required_by_element'],
            'contrary_evidence_and_alternative_explanations':r['contrary_evidence_status'],
            'unmapped_original_behavior_leads':r['unassigned_source_document_leads']}
            for r in rows],
          'source_signal_priority':'SOURCE_CUE_PRESENT' if direct else
             ('LINKED_BEHAVIOR_ONLY' if adjacent else 'ELEMENT_BASED_REVIEW_NO_KEYWORD'),
          'status':'SUSPECTED_LEGAL_THEORY_NOT_ESTABLISHED',
          'not_a_police_collection_plan':True,
          'criminal_conviction_not_assumed':True})
    hypotheses.sort(key=lambda h:({'SOURCE_CUE_PRESENT':0,'LINKED_BEHAVIOR_ONLY':1,
        'ELEMENT_BASED_REVIEW_NO_KEYWORD':2}[h['source_signal_priority']],h['possible_offense']))
    return hypotheses


def _source_document_leads(case, action, rule, session=None):
    """Facets only after entire corpus audit; all original hit roles remain visible."""
    session=session or _machine.session_for_case(case)
    bydoc={};indices={d['doc_id']:i for i,d in enumerate(session.manifest['sources'])}
    terms=defaultdict(set)
    for facet in rule['facets_any']:
        for word in FACET_TERMS[facet]:terms[word].add(facet)
    cited=set(map(str,action.get('evidence_refs') or []));root=str(action.get('source_root') or '')
    for word,c in session.search(terms):
        did=c['doc_id'];dc=str(session.sources[did].get('case_id') or '');ac=str(action.get('case_id') or '')
        relation=('SAME_CASE_CANDIDATE_NOT_ACTOR_PROOF' if dc and dc==ac else 'CROSS_CASE_CONTEXT_ONLY' if dc and dc!=ac else 'CASE_SCOPE_UNVERIFIED')
        if did not in bydoc:bydoc[did]={'document_id':did,'intake_occurrence_index':indices[did],
            'source_root':c['source_root'],'case_relation':relation,'matched_discovery_facets':set(),
            'not_yet_mapped_to_original_action':did not in cited and did!=root,
            'original_document_is_not_proof_of_actor_or_law_elements':True,'context_hits':[]}
        bydoc[did]['matched_discovery_facets'].update(terms[word])
        bydoc[did]['context_hits'].append(c)
    for row in bydoc.values():row['matched_discovery_facets']=sorted(row['matched_discovery_facets'])
    return list(bydoc.values())


def _reverse_element_inquiries(case, action, rule, facets, neighbors, paths, session):
    """Reverse every statutory element against all supplied original carriers.

    Deliver element, actual source passage, proof gap and contrary status. No
    instructions about how investigative authorities shall collect evidence.
    """
    aid=action['action_id']
    evidence=list(action.get('evidence_refs') or [])
    document_leads=_source_document_leads(case,action,rule,session)
    linked={d:sorted(paths[d]) for d in DOMAINS}
    rows=[]
    for i,(element,axes) in enumerate(zip(rule['specific_elements_to_prove'],rule['element_inquiry_axes'])):
        inquiry_id=f'ELEMENT_PROOF:{aid}:{rule["route_id"]}:{i}'
        passages=_source_passages(case,action,axes,session)
        # Element-led source discovery also works when no offense keyword hit.
        # An unmapped excerpt is a possible additional act, not actor attribution.
        unassigned=[{
          'document_id':row['document_id'],
          'intake_occurrence_index':row['intake_occurrence_index'],
          'source_root':row['source_root'],
          'case_relation':row['case_relation'],
          'original_excerpt':row['verbatim_excerpt'],'context_hits':row['context_hits'],
          'source_offset_in_line':row['source_offset_in_line'],
          'not_yet_mapped_to_original_action':True,
          'original_document_is_not_proof_of_actor_or_law_elements':True,
          'reverse_discovered_without_offense_keyword':True}
          for row in passages if not row['linked_to_original_action_reference']]
        unassigned.extend(dict(row) for row in document_leads
            if row['not_yet_mapped_to_original_action'] and
               (row['document_id'],row['intake_occurrence_index']) not in
               {(x['document_id'],x['intake_occurrence_index']) for x in unassigned})
        rows.append({
            'inquiry_id':inquiry_id,'source_action_id':aid,
            'source_case_id':action.get('case_id'),
            'original_actor_ids':list(action.get('actor_ids') or []),
            'original_source_root':action.get('source_root'),
            'original_evidence_refs':evidence,
            'candidate_law_route':rule['route_id'],
            'candidate_legal_domain':rule['domain'],
            'law_article_zh':rule['law_article_zh'],
            'legal_source_url':rule['source']['official_url'],
            'statutory_version_state':'OFFICIAL_ORIGINAL_AND_EVENT_DATE_TO_VERIFY',
            'element_index':i,'registered_element_to_investigate':element,
            'element_inquiry_axes':list(axes),
            'verbatim_original_passages':passages,
            'unverified_facts_required_by_element':[AXIS_QUESTIONS[axis] for axis in axes],
            'relevant_existing_evidence_types':[AXIS_ORIGINALS[axis] for axis in axes],
            'contrary_evidence_status':{'evaluation':'NOT_VERIFIED',
                'alternative_hypothesis':rule['lawful_alternative_review']},
            'unassigned_source_document_leads':unassigned,
            'other_original_behavior_ids_for_separate_review':sorted(neighbors),
            'recorded_action_facets':sorted(facets),
            'coverage_without_keyword_gate':True,
            'semantic_reexamination_scope':'ALL_RECEIVED_SOURCE_CARRIERS',
            'all_documents_must_be_reviewed_even_without_lexical_hit':True,
            'unverified_source_not_converted_to_proven_fact':True,
            'status':'ELEMENT_UNPROVED_REVERSE_SOURCE_REVIEW',
            'same_action_liability_paths_by_domain':linked,
            'police_evidence_gathering_instructions_absent':True,
            'not_an_offense_or_judgment_finding':True,
        })
    return rows


# Signed derivation is a VIEW of the existing zero-root actions, never a new
# action ledger. A suspected normative breach opens -1 immediately; otherwise
# +1 accumulates distinct related anomalies. A fourth +1 signal triggers a
# criminal audit, not a statutory presumption of concerted intent.
_NEGATIVE_INDICATORS=('伪造证据','伪造文书','虚构交易','捏造诉讼','侵占财产','私自转移财产',
    '徇私枉法','滥用职权','销毁证据','隐匿财产','收受贿赂','冒用印章','诈骗','敲诈勒索','胁迫签约','强迫签订合同','以威胁逼迫签约')
_REMEDIAL_INDICATORS=('补救','退赔','退款','返还','改口','补签','追认','善后',
    '销毁','掩饰','串供','转移赃款','撤回陈述')


def _signed_norm_derivation(case, result, registry):
    """Same-fact branch audit: direct -1 or independent +1 escalation (>3).

    Anomaly counts are review triggers, not evidentiary or legal proof. Shared
    dockets, document copies, titles or the same actor alone cannot prove a
    single underlying transaction. Every legal/actor/route link stays exact.
    """
    actions=(result.get('origin_master_action_ledger') or {}).get('actions') or []
    byid={a['action_id']:a for a in actions}
    family=case.get('case_family') or {}
    case_meta={str(x.get('case_id')):x for x in (family.get('cases') or case.get('related_cases') or [])
               if isinstance(x,dict) and x.get('case_id')}
    family_same=family.get('asserted_same_transaction') is True
    family_anchor=str(family.get('project_id') or '') if family_same else ''
    top_id=str(case.get('case_id') or '')
    top_tokens={str(case.get(k)) for k in ('transaction_id','contract_id','underlying_asset_id') if case.get(k)}
    legal={r['route_id']:r for r in registry['routes'] if r['domain']=='PERSONAL_CRIMINAL'}
    prohibited_by_action=_prohibition_candidates_by_action(result)
    original_fields=('participant_actions','events','original_procedure_records',
                     'party_procedural_choices','institutional_actions','filing_choices')
    orig={}
    for item in [case]+list(case_meta.values()):
        cid=str(item.get('case_id') or top_id)
        for field in original_fields:
            for row in item.get(field) or []:
                if not isinstance(row,dict):continue
                rid=str(row.get('record_id') or row.get('id') or row.get('event_id') or '')
                if rid:orig.setdefault((cid,rid),[]).append(row)
    # Crime hypotheses must inherit the connected factual relation, not a
    # single case number or the first contract identifier in a record.
    # Linkage is only a SCOPE OF INVESTIGATION; it does not prove conspiracy.
    fact_graph=(result['origin_master_action_ledger'].get('real_world_fact_context_network') or {})
    parent={str(a['action_id']):str(a['action_id']) for a in actions}
    def leader(aid):
        while parent[aid]!=aid:
            parent[aid]=parent[parent[aid]]
            aid=parent[aid]
        return aid
    def join(a,b):
        x,y=leader(a),leader(b)
        if x!=y:parent[max(x,y)]=min(x,y)
    admissible_scope_edges={'SAME_IDENTIFIED_TRANSACTION_CONTEXT',
        'EARLIER_CONTRACT_PARTICIPATION',
        'SAME_ORGANIZATION_SAME_MATTER_CROSS_CASE',
        'REPORTED_DUTY_CONTINUITY_ACROSS_EVENTS',
        'VERIFIED_PERSON_SAME_MATTER_CROSS_ROLE',
        'SAME_PARENT_ORGANIZATION_SAME_MATTER',
        'EXPLICIT_CROSS_PROCEDURE_SOURCE_REFERENCE',
        'CROSS_PROCEDURE_DECLARED_ORIGIN_SAME_MATTER'}
    for edge in fact_graph.get('fact_context_edges') or []:
        l,r=str(edge['from_action_id']),str(edge['to_action_id'])
        if edge['relation_type'] in admissible_scope_edges and l in parent and r in parent:
            join(l,r)
    components=defaultdict(list)
    for aid in parent:components[leader(aid)].append(aid)
    connected_basis={}
    for group in components.values():
        if len(group)>1:
            value='CONTINUOUS_FACT_CONTEXT:'+hashlib.sha256(
                json.dumps(sorted(group),ensure_ascii=False).encode('utf-8')).hexdigest()[:20]
            for aid in group:connected_basis[aid]=value
    nodes=[]; grouped=defaultdict(list)
    for a in actions:
        aid=a['action_id'];cid=str(a.get('case_id') or '')
        source=case_meta.get(cid,{})
        tokens={str(source.get(k)) for k in ('transaction_id','contract_id','underlying_asset_id') if source.get(k)}
        if not tokens and cid==top_id:tokens=top_tokens
        # Project labels without a stated shared transaction cannot merge cases.
        fact_relation=(result['origin_master_action_ledger'].get('real_world_fact_context_network') or {})
        fact_row=next((row for row in fact_relation.get('fact_context_rows',[]) if row['action_id']==aid),{})
        explicit_link=fact_row.get('relation_key')
        basis=(connected_basis[aid] if aid in connected_basis else
               'ROOT_EXPLICIT_'+str(explicit_link[0]).upper()+':'+str(explicit_link[1]) if explicit_link else
               'SHARED_TRANSACTION_ASSERTED:'+family_anchor if family_anchor else
               'SPECIFIC_TRANSACTION:'+sorted(tokens)[0] if tokens else
               'CASE_UNLINKED:'+cid)
        originals=orig.get((cid,str(a.get('record_id') or '')),[])
        seed=a.get('investigation_seed') or {}
        narrative=str(a.get('original_human_context') or '')
        abnormal=str(seed.get('reported_abnormality') or '')
        explicit=any(row.get(k) is True for row in originals for k in
                     ('prohibited_conduct_alleged','prohibition_violation_alleged',
                      'duty_violation_alleged','criminal_violation_alleged'))
        direct=explicit or any(term in narrative for term in _NEGATIVE_INDICATORS)
        remedy=any(term in narrative for term in _REMEDIAL_INDICATORS)
        reported=bool(abnormal.strip() or any(row.get('coordination_indicator') or
                row.get('recorded_fabrication') or row.get('legal_relation_fabrication_candidate')
                for row in originals))
        if not reported and not direct:
            reported=any(w in narrative for w in ('异常','反常','矛盾','不一致','未说明原因','先后不同'))
        paths={d:sorted((a.get('responsibility_exact_path_ids_by_domain') or {}).get(d) or [])
               for d in DOMAINS}
        if any(not paths[d] for d in DOMAINS):
            raise AssertionError('signed origin branch lost exact three-domain paths: '+aid)
        canonical_action=(a.get('independent_execution_id') or a.get('original_execution_id')
                          or next((r.get('independent_execution_id') or r.get('original_execution_id')
                              for r in originals if r.get('independent_execution_id') or r.get('original_execution_id')),None))
        behavior_kind=str(a.get('behavior_type') or a.get('choice_made') or '')
        # Duplicate wording in one carrier is not multiple independent conduct.
        # Distinct execution IDs trump common dates; an unverified carrier yields
        # one provisional count per actor/time/type, never independent evidence.
        independence_key=(('EXECUTION',tuple(sorted(a.get('actor_ids') or [])),str(canonical_action))
                          if canonical_action and (a.get('evidence_refs') or originals) else
                          ('CARRIER',tuple(sorted(a.get('actor_ids') or [])),
                           str(a.get('occurred_at') or ''),str(a.get('source_root') or ''),behavior_kind))
        record={'action_id':aid,'case_id':cid,'basis_id':basis,
                'source_root':a.get('source_root'),'source_record_digest':a.get('source_record_digest'),
                'actor_ids':list(a.get('actor_ids') or []),'occurred_at':a.get('occurred_at'),
                'original_evidence_refs':list(a.get('evidence_refs') or []),
                'original_behavior_excerpt':narrative,'reported_abnormality':abnormal,
                'fact_context_relation_edge_ids':list((result['origin_master_action_ledger'].get('real_world_fact_context_network') or {}).get('by_action_edge_ids',{}).get(aid,[])),
                'independence_key':list(independence_key), 'independence_basis':('EXECUTION_ORIGINAL' if independence_key[0]=='EXECUTION' else 'CARRIER_TIME_ACTOR_TYPE_PENDING'),
                'normative_breach_allegation':direct,
                'reported_coordination_lead':bool(a.get('coordination_indicator') and (a.get('evidence_refs') or a.get('source_root'))),
                'coordination_not_joint_intent_proof':True,
                'event_prohibition_norm_candidates':list(prohibited_by_action.get(aid,[])),
                'norm_candidates_are_not_breach_proof':True,
                'remedial_or_concealment_indicator':remedy,
                'positive_anomaly_indicator':reported and not direct and not remedy,
                'signed_branch':'NEGATIVE_MINUS_ONE_SUSPECTED_BREACH' if direct else 'POSITIVE_PLUS_ONE_OPEN',
                'applicable_prohibited_norm_to_verify':'PROHIBITED_CONDUCT_OR_SPECIFIC_OFFENSE_ELEMENTS_AT_EVENT_DATE',
                'three_domain_exact_paths':paths,'criminal_offense_not_adjudicated':True}
        nodes.append(record);grouped[basis].append(record)
    families=[]
    for basis,items in sorted(grouped.items()):
        negative=[x for x in items if x['normative_breach_allegation']]
        abnormal=[x for x in items if x['positive_anomaly_indicator']]
        independent=[];seen=set();seen_excerpt=set()
        for x in sorted(abnormal,key=lambda r:(_fact_context.time_key(r['occurred_at']),r['action_id'])):
            # Repeated reports of the same actor's same behavior at the same
            # time are ONE anomaly even when several dockets quote it.
            key=json.dumps(x['independence_key'],ensure_ascii=False,sort_keys=True)
            excerpt_key=(tuple(sorted(x['actor_ids'])),str(x['occurred_at'] or ''),
                         re.sub(r'\s+','',x['original_behavior_excerpt']),
                         x['reported_abnormality'].strip())
            if key in seen or excerpt_key in seen_excerpt:continue
            seen.add(key);seen_excerpt.add(excerpt_key);independent.append(x)
        threshold=len(independent)>3
        coordinated=[x for x in items if x['reported_coordination_lead']]
        # One source-backed specific coordination lead can justify inquiry;
        # four unrelated anomalies are NOT an exclusive prerequisite, and
        # coordination is never a finding of agreement or joint guilt.
        launched=bool(negative) or threshold or bool(coordinated)
        status=('NEGATIVE_ROOT_MERGED_WITH_POSITIVE_ANOMALIES' if negative and threshold else
                'NEGATIVE_ROOT_DIRECT_OFFENSE_INQUIRY' if negative else
                'POSITIVE_FOURTH_ANOMALY_STANDALONE_NEGATIVE_HYPOTHESIS' if threshold else
                'SOURCE_IDENTIFIED_COORDINATION_HYPOTHESIS_REVIEW' if coordinated else
                'POSITIVE_CONTINUING_REVIEW_NOT_LAWFULNESS_FINDING')
        suspicious=sorted({x['action_id'] for x in negative+independent})
        children=[]
        for child in items:
            if not child['remedial_or_concealment_indicator']:continue
            # Never attach person B's restitution/concealment to person A merely
            # because their dockets share a transaction and B acted later.
            eligible=sorted((x for x in items if x['action_id']!=child['action_id']
                         and x['normative_breach_allegation']
                         and set(x['actor_ids']) & set(child['actor_ids'])
                         and _fact_context.relative(x['occurred_at'],child['occurred_at'])=='BEFORE'),
                         key=lambda x:(_fact_context.time_key(x['occurred_at']),x['action_id']))
            parent=eligible[-1] if eligible else None
            children.append({'subitem_action_id':child['action_id'],
                'parent_negative_action_id':parent['action_id'] if parent else None,
                'original_source_root':child['source_root'],
                'review':'REMEDY_RESTITUTION_CONCEALMENT_OR_NEW_OFFENSE_ELEMENTS',
                'parent_link_state':('SAME_ACTOR_CHRONOLOGY_PROVISIONAL' if parent else
                                     'UNLINKED_REMEDIAL_ACTION_NEEDS_ORIGINAL_ACTOR_CONNECTION'),
                'child_original_actor_ids':list(child['actor_ids']),
                'linked_parent_original_actor_ids':list(parent['actor_ids']) if parent else [],
                'independent_new_offense_review_open':True,
                'no_automatic_leniency_or_guilt':True})
        facets=set()
        for x in items:facets.update(_extract_facets(byid[x['action_id']],case)[0])
        offense_candidates=[{'route_id':r['route_id'],'law_article_zh':r['law_article_zh'],
           'elements_to_prove':list(r['specific_elements_to_prove']),
           'matching_suspicion_facets':sorted(facets & set(r['facets_any'])),
           'hypothesis_status':('FACT_FACET_PRIORITY_REVIEW' if facets & set(r['facets_any'])
                                else 'OPEN_ELEMENTS_REQUIRE_FACT_SPECIFIC_CHECK'),
           'all_originals_and_counterproof_needed':True} for r in legal.values()] if launched else []
        joined_paths={d:sorted({pid for x in items for pid in x['three_domain_exact_paths'][d]})
                      for d in DOMAINS}
        families.append({'basis_id':basis,'case_ids':sorted({x['case_id'] for x in items}),
            'original_action_ids':sorted(x['action_id'] for x in items),
            'direct_negative_action_ids':sorted(x['action_id'] for x in negative),
            'positive_anomaly_action_ids':sorted(x['action_id'] for x in independent),
            'independent_related_anomaly_count':len(independent),
            'threshold':'MORE_THAN_THREE_INDEPENDENT_RELATED_ANOMALIES',
            'fourth_anomaly_joint_crime_audit_trigger':threshold,
            'reported_coordination_review_trigger':bool(coordinated),
            'reported_coordination_cue_action_ids':sorted(x['action_id'] for x in coordinated),
            'coordination_lead_still_requires_intent_roles_benefit_and_counterproof':True,
            'criminal_inquiry_open':launched,'branch_status':status,
            'same_fact_link_proof_status':'ASSERTED_COMMON_TRANSACTION_OR_SPECIFIC_ID_NEEDS_SOURCE_CONFIRMATION',
            'hypotheses_by_statute':offense_candidates,
            'joint_intent_communication_division_of_roles_to_prove':bool(threshold or coordinated),
            'remedial_and_concealment_subitems':children,
            'exact_responsibility_paths_by_domain':joined_paths,
            'cross_person_joint_guilt_not_presumed':True,
            'unlisted_statutes_still_open_for_official_research':True})
    # New derived links are attached to the existing action and EVERY stage of
    # its original three paths, never to a neighboring person's legal liability.
    by_a={x['action_id']:x for x in nodes}
    path_index={r['path_id']:r for r in result['responsibility_ledger']}
    for action in actions:
        row=by_a[action['action_id']]
        action['signed_origin_derivation']=deepcopy(row)
        _carry_exact_paths(path_index,row['action_id'],row['three_domain_exact_paths'],{
            'signed_origin_action_id':row['action_id'],
            'signed_origin_branch':row['signed_branch'],
            'signed_origin_norm_candidates':row['event_prohibition_norm_candidates'],
            'signed_origin_actor_ids':row['actor_ids'],
            'signed_origin_occurred_at':row['occurred_at'],
            'signed_origin_source_root':row['source_root'],
            'signed_origin_source_record_digest':row['source_record_digest'],
            'signed_origin_fact_context_edge_ids':row['fact_context_relation_edge_ids']})
    return {'source':'EXISTING_ZERO_ORIGIN_FACT_NETWORK_NO_NEW_ACTIONS',
        'branch_rows':nodes,'same_fact_families':families,
        'abnormalities_are_independent_fact_inquiries_not_criminal_elements':True,
        'negative_branch_opens_without_waiting_for_three':True,
        'no_verified_violation_or_joint_guilt_assumed':True}



def _signed_second_layer(result, signed, records, reverse_rows, crimes):
    """±2 inherits exact ±1 act and legal proofs; no new actor or case ledger."""
    reviews=defaultdict(list)
    for row in records:reviews[row['action_id']].append(row['review_id'])
    elements=defaultdict(list)
    for row in reverse_rows:elements[row['source_action_id']].append(row['inquiry_id'])
    hypotheses=defaultdict(list)
    for row in crimes:hypotheses[row['source_action_id']].append(row['hypothesis_id'])
    parents={aid:family for family in signed['same_fact_families']
             for aid in family['original_action_ids']}
    children=defaultdict(list);parent_children=defaultdict(list)
    for family in signed['same_fact_families']:
        for child in family['remedial_and_concealment_subitems']:
            children[child['subitem_action_id']].append(deepcopy(child))
            if child['parent_negative_action_id']:
                parent_children[child['parent_negative_action_id']].append(deepcopy(child))
    rows=[]
    ledger={r['path_id']:r for r in result['responsibility_ledger']}
    for first in signed['branch_rows']:
        aid=first['action_id'];family=parents[aid]
        status=('NEGATIVE_TWO_CRIME_PROOF' if first['normative_breach_allegation'] else
                'POSITIVE_TWO_ESCALATED_OFFENSE_AUDIT' if (family['fourth_anomaly_joint_crime_audit_trigger'] or
                   family['reported_coordination_review_trigger']) and first['positive_anomaly_indicator'] else
                'POSITIVE_TWO_OPEN_ACT_AND_ANOMALY_RELATIONS')
        row={'source_action_id':aid,'source_case_id':first['case_id'],
             'source_root':first['source_root'],'original_actor_ids':list(first['actor_ids']),
             'original_evidence_refs':list(first['original_evidence_refs']),
             'inherited_source_record_digest':first['source_record_digest'],
             'inherited_fact_context_edge_ids':list(first['fact_context_relation_edge_ids']),
             'inherited_prohibition_norm_candidates':list(first['event_prohibition_norm_candidates']),
             'inherited_signed_branch':first['signed_branch'],
             'second_layer_state':status,'same_fact_basis_id':first['basis_id'],
             'first_layer_covered_action_ids':list(family['original_action_ids']),
             'linked_actions_are_context_not_actor_liability':True,
             'legal_review_ids':sorted(reviews[aid]),
             'statutory_element_inquiry_ids':sorted(elements[aid]),
             'individual_offense_hypothesis_ids':sorted(hypotheses[aid]),
             'independent_related_anomaly_count':family['independent_related_anomaly_count'],
             'signed_branch_merged_with_positive_anomalies':family['branch_status']=='NEGATIVE_ROOT_MERGED_WITH_POSITIVE_ANOMALIES',
             'remedial_and_concealment_subitems':children[aid],
             'original_offense_related_subitems':parent_children[aid],
             'exact_three_domain_paths':deepcopy(first['three_domain_exact_paths']),
             'reported_coordination_review_trigger':family['reported_coordination_review_trigger'],
             'reported_coordination_cue_action_ids':list(family['reported_coordination_cue_action_ids']),
             'no_criminal_guilt_inferred_from_family_scope':True}
        rows.append(row)
        # Dependents are projections through the original existing paths, not
        # free-standing stages or a replacement responsibility ledger.
        _carry_exact_paths(ledger,aid,row['exact_three_domain_paths'],{
            'signed_second_layer_source_action_id':aid,
            'signed_second_layer_review_ids':row['legal_review_ids'],
            'signed_second_layer_related_subitem_action_ids':[
                x['subitem_action_id'] for x in row['original_offense_related_subitems']],
            'signed_second_layer_norm_candidates':row['inherited_prohibition_norm_candidates'],
            'signed_second_layer_inherited_digest':row['inherited_source_record_digest'],
            'signed_second_layer_fact_context_edge_ids':row['inherited_fact_context_edge_ids'],
            'signed_second_layer_coordination_review_trigger':row['reported_coordination_review_trigger'],
            'signed_second_layer_evidence_refs':row['original_evidence_refs']})
    return {'basis':'EXISTING_ZERO_ROOT_THROUGH_SIGNED_FIRST_LAYER',
            'second_layer_rows':rows,'new_case_or_liability_ledger_created':False,
            'branches_coexist_without_personal_guilt_transfer':True}

def _verify_signed_origin_derivation(result):
    view=(result.get('legal_authority_universe') or {}).get('signed_origin_derivation')
    if not isinstance(view,dict):raise AssertionError('signed +1/-1 derivation missing')
    if view!=result['strategy_six_questions'].get('signed_origin_derivation'):
        raise AssertionError('signed derivation lost at terminal claimant strategy')
    actions={a['action_id']:a for a in result['origin_master_action_ledger']['actions']}
    rows={r['action_id']:r for r in view['branch_rows']}
    if len(rows)!=len(actions) or set(rows)!=set(actions):
        raise AssertionError('signed origin branch omitted an original human act')
    ledger={r['path_id']:r for r in result['responsibility_ledger']}
    prohibited=_prohibition_candidates_by_action(result)
    seen=set()
    for family in view['same_fact_families']:
        ids=set(family['original_action_ids']);seen.update(ids)
        own=[rows[aid] for aid in ids]
        if any(r['basis_id']!=family['basis_id'] for r in own):
            raise AssertionError('signed branches merged unrelated underlying facts')
        negatives={r['action_id'] for r in own if r['normative_breach_allegation']}
        if set(family['direct_negative_action_ids'])!=negatives:
            raise AssertionError('prohibition breach hypothesis suppressed')
        positives=family['positive_anomaly_action_ids']
        keys=[json.dumps(rows[aid].get('independence_key'),ensure_ascii=False,sort_keys=True)
              for aid in positives]
        if (len(positives)!=family['independent_related_anomaly_count'] or
            len(keys)!=len(set(keys)) or any(
            not rows[aid]['positive_anomaly_indicator'] or aid not in ids for aid in positives)):
            raise AssertionError('anomaly numerator not original and distinct')
        if family['fourth_anomaly_joint_crime_audit_trigger']!=(len(positives)>3):
            raise AssertionError('fourth anomaly audit trigger lost')
        coordinated={r['action_id'] for r in own if r.get('reported_coordination_lead')}
        if (family.get('reported_coordination_review_trigger')!=bool(coordinated) or
            set(family.get('reported_coordination_cue_action_ids') or [])!=coordinated):
            raise AssertionError('source-backed joint conduct inquiry was deleted or forged')
        if family['criminal_inquiry_open']!=(bool(negatives) or len(positives)>3 or bool(coordinated)):
            raise AssertionError('negative branch or specific coordination inquiry suppressed')
        if family['criminal_inquiry_open'] and not family['hypotheses_by_statute']:
            raise AssertionError('criminal hypothesis needs full statute element review')
        if set(family['case_ids'])!={r['case_id'] for r in own}:
            raise AssertionError('same-fact scope lost source dockets')
        for d in DOMAINS:
            wanted=sorted({pid for r in own for pid in r['three_domain_exact_paths'][d]})
            if family['exact_responsibility_paths_by_domain'][d]!=wanted:
                raise AssertionError('same-fact review erased an original three-domain path')
        for child in family['remedial_and_concealment_subitems']:
            parent=child['parent_negative_action_id']
            if (child['subitem_action_id'] not in ids or
                (parent and (parent not in negatives or
                 not set(rows[parent]['actor_ids']) & set(rows[child['subitem_action_id']]['actor_ids'])))):
                raise AssertionError('remedial child detached or transferred between actors')
    if seen!=set(actions):raise AssertionError('signed source review group lost a human act')
    for aid,action in actions.items():
        row=rows[aid]
        if (action.get('signed_origin_derivation')!=row or row['actor_ids']!=action['actor_ids'] or
            row['source_root']!=action.get('source_root') or
            row['source_record_digest']!=action.get('source_record_digest') or
            row['occurred_at']!=action.get('occurred_at') or
            row['original_behavior_excerpt']!=str(action.get('original_human_context') or '') or
            row['reported_abnormality']!=str((action.get('investigation_seed') or {}).get('reported_abnormality') or '') or
            row['original_evidence_refs']!=list(action.get('evidence_refs') or []) or
            row.get('reported_coordination_lead')!=bool(action.get('coordination_indicator') and (action.get('evidence_refs') or action.get('source_root'))) or
            row.get('fact_context_relation_edge_ids')!=(result['origin_master_action_ledger'].get('real_world_fact_context_network') or {}).get('by_action_edge_ids',{}).get(aid,[]) or
            row['event_prohibition_norm_candidates']!=prohibited.get(aid,[]) or
            row.get('norm_candidates_are_not_breach_proof') is not True):
            raise AssertionError('signed branch borrowed human, source or evidence')
        for d,ids in row['three_domain_exact_paths'].items():
            expected=sorted(r['path_id'] for r in ledger.values() if r['event_id']==aid and r['domain']==d)
            if ids!=expected:raise AssertionError('signed branch reassigned personal/unit/organization route')
            for pid in ids:
                path=ledger[pid]
                if (path.get('signed_origin_action_id')!=aid or
                    path.get('signed_origin_branch')!=row['signed_branch'] or
                    path.get('signed_origin_norm_candidates')!=row['event_prohibition_norm_candidates'] or
                    path.get('signed_origin_actor_ids')!=row['actor_ids'] or
                    path.get('signed_origin_occurred_at')!=row['occurred_at'] or
                    path.get('signed_origin_source_root')!=row['source_root'] or
                    path.get('signed_origin_source_record_digest')!=row['source_record_digest'] or
                    path.get('signed_origin_fact_context_edge_ids')!=row['fact_context_relation_edge_ids']):
                    raise AssertionError('signed branch lost from specific event liability')
                for stage in STAGES:
                    trace=path['trace'][stage]
                    if (trace.get('signed_origin_action_id')!=aid or
                        trace.get('signed_origin_branch')!=row['signed_branch'] or
                        trace.get('signed_origin_norm_candidates')!=row['event_prohibition_norm_candidates'] or
                        trace.get('signed_origin_actor_ids')!=row['actor_ids'] or
                        trace.get('signed_origin_occurred_at')!=row['occurred_at'] or
                        trace.get('signed_origin_source_root')!=row['source_root'] or
                        trace.get('signed_origin_source_record_digest')!=row['source_record_digest'] or
                        trace.get('signed_origin_fact_context_edge_ids')!=row['fact_context_relation_edge_ids']):
                        raise AssertionError('signed branch lost from five-stage exact path')


def attach(case:dict,result:dict) -> dict:
    """Read ONE existing event network; generate independent Clink legal checks and user actions."""
    session=_machine.session_for_case(case)
    registry=load_registry()
    if result.get('legal_authority_universe'):
        verify(result);return result['legal_authority_universe']
    master=result['origin_master_action_ledger'];actions={a['action_id']:a for a in master['actions']}
    paths={r['path_id']:r for r in result['responsibility_ledger']}
    if len(paths)!=len(result['responsibility_ledger']):raise AssertionError('duplicate canonical route')
    original_paths=_event_paths(result)
    roles=result.get('role_duty_obligation_audit',{}).get('roles') or []
    roles_by_actor=defaultdict(set)
    for role in roles:roles_by_actor[_canon(role.get('actor_id'))].add(str(role.get('sector') or ''))
    original_facets={aid:set(_extract_facets(a,case)[0]) for aid,a in actions.items()}
    neighbors=defaultdict(set)
    for edge in (master.get('connected_human_choice_network') or {}).get('edges') or []:
        lhs=str(edge.get('from_action_id') or '');rhs=str(edge.get('to_action_id') or '')
        if lhs not in actions or rhs not in actions:raise AssertionError('Clink fact joined to nonexistent original action')
        neighbors[lhs].add(rhs);neighbors[rhs].add(lhs)
    # ±1 first: the same original event network determines who enters ±2.
    signed=_signed_norm_derivation(case,result,registry)
    opened={aid:family for family in signed['same_fact_families']
            if family['criminal_inquiry_open'] for aid in family['original_action_ids']}
    branch_by_id={row['action_id']:row for row in signed['branch_rows']}
    records=[];coverage=[];reverse_inquiries=[];offense_hypotheses=[];source_inventory=_all_supplied_reverse_source_inventory(case);byaction=defaultdict(list);byroute=defaultdict(list)
    for aid,a in actions.items():
        facets,origin=_extract_facets(a,case)
        actors={_canon(v) for v in a.get('actor_ids') or []}
        actor_roles=sorted({r for person in actors for r in roles_by_actor.get(person,())})
        expected=original_paths.get(aid,{d:[] for d in DOMAINS})
        if {d:sorted((a.get('responsibility_exact_path_ids_by_domain') or {}).get(d) or []) for d in DOMAINS}!=expected or any(not expected[d] for d in DOMAINS):
            raise AssertionError('unified authority law candidate requires existing exact event liability path: '+aid)
        fset=set(facets)
        reverse_ids=[]
        for rule in registry['routes']:
            for inquiry in _reverse_element_inquiries(case,a,rule,facets,neighbors[aid],expected,session):
                reverse_inquiries.append(inquiry)
                reverse_ids.append(inquiry['inquiry_id'])
        linked_facets=set().union(*(original_facets[x] for x in neighbors[aid])) if neighbors[aid] else set()
        offense_hypotheses.extend(_offense_hypotheses(a,registry,reverse_inquiries[-len(reverse_ids):],facets,linked_facets))
        a['statutory_element_reverse_inquiry_ids']=list(reverse_ids)
        # A legal hypothesis is shared investigation context, NOT guilt transfer:
        # retain on each existing domain and all five stages of the SAME act.
        _carry_exact_paths(paths,aid,expected,{
            'statutory_element_reverse_inquiry_ids':reverse_ids})
        # Linked behavior is context for questions, not another person's guilt.
        for rule in registry['routes']:
            matches=sorted(fset & set(rule['facets_any']))
            contextual=sorted((linked_facets-fset) & set(rule['facets_any']))
            local_qualifies=len(matches)>=rule['minimum_distinct_facets']
            has_facts=local_qualifies or bool(matches and len(matches+contextual)>=rule['minimum_distinct_facets'])
            # +1 fourth anomaly and -1 breach must reach actual ±2 route and
            # element review, even when no dictionary word matched this act.
            family_open=aid in opened and rule['domain']=='PERSONAL_CRIMINAL'
            branch_active=family_open and (branch_by_id[aid]['normative_breach_allegation']
                                            or branch_by_id[aid]['positive_anomaly_indicator'])
            other_events=sorted({x for x in neighbors[aid] if original_facets[x]&set(contextual)}) if has_facts and not local_qualifies else []
            sectors=set(rule['required_actor_roles']);status='NOT_ACTIVATED_MISSING_FACT_FACETS'
            if has_facts:
                if not local_qualifies:
                    status='CANDIDATE_CONNECTED_FACTS_NO_PERSONAL_GUILT_IMPUTATION'
                else:
                    status=('CANDIDATE_REVIEW_ORIGINAL_ACT_AND_ELEMENTS' if not sectors or sectors & set(actor_roles)
                        else 'ACTOR_ROLE_AND_TENURE_PENDING_DO_NOT_EXCLUDE')
            if not has_facts and branch_active:
                status=('CANDIDATE_NEGATIVE_TWO_ELEMENTS_PENDING' if branch_by_id[aid]['normative_breach_allegation']
                        else 'CANDIDATE_POSITIVE_TWO_CRIME_HYPOTHESIS_PENDING')
            coverage.append({'action_id':aid,'candidate_route':rule['route_id'],
               'status':status,'matched_fact_facets':matches,'neighbor_fact_facets_review_only':contextual,'neighbor_action_ids':other_events,
               'unverified_actor_roles':[] if not sectors else sorted(sectors-set(actor_roles)),
               'reason':'SIGNED_ORIGIN_REQUIRES_PERSONAL_CONSTITUENT_PROOF' if branch_active else
                        'REQUIRES_MINIMUM_INDEPENDENT_FACT_FACETS' if not has_facts else
                        'SUBJECT_AND_STATUTORY_ELEMENTS_REMAIN_TO_BE_PROVED'})
            if not has_facts and not branch_active:continue
            rid='LEGAL_REVIEW:'+aid+':'+rule['route_id']
            procedure=deepcopy(rule['procedure'])
            code=rule['route_id']
            if code in ('CRIMINAL_BRIBERY_385','CRIMINAL_EMBEZZLEMENT_382'):
                procedure['recipient']='按监察对象身份确定的有权监察机关；涉军按军队监察管辖另核'
            elif code in ('CRIMINAL_JUDICIAL_399_2','CRIMINAL_EXECUTION_399_3'):
                procedure['recipient']='有管辖权的检察机关司法工作人员职务犯罪侦查部门／监察机关，依刑诉法第19条及监察法实际分轨'
            elif code=='CRIMINAL_ABUSE_397' and ('JUDICIAL' in actor_roles or 'COURT_SUPPORT' in actor_roles):
                procedure['recipient']='依法有侦查权限的检察机关或监察机关，核对司法工作人员实际行为种类与管辖'
            elif code.startswith('CRIMINAL_'):
                procedure['recipient']='依法有权受理的公安机关；法律另有特别侦查管辖的按犯罪主体与案由确认'
            elif code=='CIVIL_ORGANIZATION_ATTRIBUTION':
                procedure['recipient']='依法有管辖权的民事受诉法院；已生效案件按法定再审或检察监督渠道'
            elif code=='ORGANIZATION_SUPERVISION':
                procedure['recipient']='依单位身份、军地隶属和监督对象管理权限确定的纪委监委及相关主管机关'
            record={'review_id':rid,'action_id':aid,'case_id':a['case_id'],
                'actor_ids':sorted(actors),'person_roles_from_original_sources':actor_roles,
                'candidate_route':rule['route_id'],'candidate_title_zh':rule['title_zh'],
                'law_article_zh':rule['law_article_zh'],
                'official_source_url':rule['source']['official_url'],
                'source_version_status':'ORIGINAL_ARTICLE_AND_APPLICABLE_DATE_TO_VERIFY',
                'occurred_at':a.get('occurred_at'),'source_root':a.get('source_root'),
                'evidence_refs':list(a.get('evidence_refs') or []),
                'fact_facets':matches,'neighbor_fact_facets_review_only':contextual,
                'supporting_neighbor_action_ids_not_subject_attribution':other_events,
                'signal_source_audit':origin,
                'identity_and_constituent_elements_status':status,
                'elements_to_verify':list(rule['specific_elements_to_prove']),
                'lawful_alternative_to_test':rule['lawful_alternative_review'],
                'procedure':procedure,
                'independent_of_false_litigation_eligibility':True,
                'cross_action_links_are_context_not_guilt_attribution':True,
                'clink_article_links':list(rule['clink_article_links']),
                'exact_liability_path_ids_by_domain':deepcopy(expected),
                'primary_domain':rule['domain'],
                'primary_event_liability_path_ids':list(expected[rule['domain']]),
                'origin_signed_branch':branch_by_id[aid]['signed_branch'],
                'derived_without_lexical_match':branch_active and not has_facts,
                'fact_supported_route_activation':bool(has_facts),
                'case_specific_crime_fact_status':('FACT_FACETS_IDENTIFIED_ELEMENT_PROOF_PENDING' if has_facts
                  else 'STATUTORY_INQUIRY_ONLY_NO_CASE_SPECIFIC_CRIME_FACT_PROVED'),
                'individual_criminal_elements_unproven':True,
                'route_state':'OPEN_EVIDENTIARY_AND_LEGAL_REVIEW_NOT_GUILT',
                'actual_external_submissions':'NONE_EXECUTED'}
            records.append(record);byaction[aid].append(rid)
            for pid in expected[rule['domain']]:
                route=paths[pid];route.setdefault('legal_authority_review_ids',[]).append(rid)
                for stage in STAGES:
                    route['trace'][stage].setdefault('legal_authority_review_ids',[]).append(rid)
                byroute[pid].append(rid)
        a['legal_authority_review_ids']=sorted(byaction[aid])
    second=_signed_second_layer(result,signed,records,reverse_inquiries,offense_hypotheses)
    # Bind to legacy actor/event duty and the independent sanction return endpoint.
    for row in result.get('role_duty_obligation_audit',{}).get('duty_ledger') or []:
        eventids=set(map(str,row.get('actual_event_ids') or []));person=_canon(row.get('actor_id'))
        row['legal_authority_review_ids']=sorted({review['review_id'] for review in records
            if review['action_id'] in eventids and person in review['actor_ids']})
    feed=result.get('role_sanction_feedback') or {}
    for row in feed.get('actions') or []:
        row['legal_authority_review_ids']=sorted(byaction.get(str(row['action_id']),[]))
    strategy=result['strategy_six_questions']
    registry_view={'status':'SOURCE_FIRST_MULTI_OFFENSE_REGISTRY_OPEN_NOT_ADJUDICATED',
       'registry_id':registry['registry_id'],'registry_scope':registry['scope'],
       'registered_routes':len(registry['routes']),
       'route_codes':[r['route_id'] for r in registry['routes']],
       'per_event_candidates':records,
       'per_event_route_coverage':coverage,
       'per_event_element_proof_matrix':reverse_inquiries,
       'per_event_offense_hypotheses':offense_hypotheses,
       'signed_origin_derivation':signed,
       'second_layer_derivation':second,
       'all_received_source_reverse_inventory':source_inventory,
       'element_reverse_discovery_is_not_keyword_gated':True,
       'unlisted_official_authority_search':deepcopy(registry['unlisted_authority_fallback']),
       'none_of_the_sources_assume_court_decision_or_criminal_guilt':True,
       'all_original_actions_checked':len(actions),
       'candidate_path_bindings_are_original_event_specific':True}
    result['legal_authority_universe']=registry_view
    strategy['legal_authority_actionable_programs']=deepcopy(records)
    strategy['legal_authority_route_coverage']=deepcopy(coverage)
    strategy['statutory_element_offense_proof_matrix']=deepcopy(reverse_inquiries)
    strategy['offense_hypotheses_from_suspicion']=deepcopy(offense_hypotheses)
    strategy['signed_origin_derivation']=deepcopy(signed)
    strategy['second_layer_derivation']=deepcopy(second)
    strategy['all_received_source_reverse_inventory']=deepcopy(source_inventory)
    strategy['legal_authority_research_fallback']=deepcopy(registry_view['unlisted_official_authority_search'])
    strategy['origin_master_action_ledger']=deepcopy(master)
    if result.get('preissue_choice_conduction'):
        result['preissue_choice_conduction']['origin_master_action_ledger']=deepcopy(master)
    if feed:strategy['role_sanction_feedback']=deepcopy(feed)
    _source_tree_research(case,result,registry,actions,paths)
    _official_article_conduction(case,result,registry,actions,paths)
    _official_provider_case_conduction(case,result,registry,actions,paths)
    verify(result)
    return registry_view


def verify(result:dict) -> None:
    net=result.get('legal_authority_universe')
    if not net:raise AssertionError('multi-offense legal authority screen not generated')
    live=load_registry()
    wanted={r['route_id'] for r in live['routes']}
    if net.get('registered_routes')!=len(wanted) or set(net.get('route_codes') or [])!=wanted:
        raise AssertionError('entire statutory offense family disappeared from source registry screen')
    acts={x['action_id']:x for x in result['origin_master_action_ledger']['actions']}
    programs=net['per_event_candidates']
    delivered=result['strategy_six_questions'].get('legal_authority_actionable_programs')
    if programs!=delivered:raise AssertionError('statutory candidate lost at final claimant procedure')
    coverage=result['strategy_six_questions'].get('legal_authority_route_coverage')
    if coverage!=net['per_event_route_coverage'] or len(coverage)!=len(acts)*net['registered_routes']:
        raise AssertionError('some statutory routes silently disappeared from candidate screening')
    if {(row['action_id'],row['candidate_route']) for row in coverage}!={(aid,rid) for aid in acts for rid in wanted}:
        raise AssertionError('coverage matrix reshuffled or suppressed a statutory route')
    active={(row['action_id'],row['candidate_route']) for row in coverage if not row['status'].startswith('NOT_ACTIVATED_')}
    candidates={(row['action_id'],row['candidate_route']) for row in programs}
    if active!=candidates:
        raise AssertionError('triggered legal offense/procedure candidate omitted despite coverage')
    coverage_map={(r['action_id'],r['candidate_route']):r for r in coverage}
    for review in programs:
        screen=coverage_map[(review['action_id'],review['candidate_route'])]
        supported=screen['status'] not in (
            'CANDIDATE_NEGATIVE_TWO_ELEMENTS_PENDING',
            'CANDIDATE_POSITIVE_TWO_CRIME_HYPOTHESIS_PENDING')
        if (review.get('fact_supported_route_activation') is not supported or
            review.get('case_specific_crime_fact_status') != (
              'FACT_FACETS_IDENTIFIED_ELEMENT_PROOF_PENDING' if supported
              else 'STATUTORY_INQUIRY_ONLY_NO_CASE_SPECIFIC_CRIME_FACT_PROVED')):
            raise AssertionError('candidate fact gate was promoted without case-specific support')
    ledger={x['path_id']:x for x in result['responsibility_ledger']}
    reverse_rows=net.get('per_event_element_proof_matrix')
    delivered_reverse=result['strategy_six_questions'].get('statutory_element_offense_proof_matrix')
    if not isinstance(reverse_rows,list) or reverse_rows!=delivered_reverse:
        raise AssertionError('statutory-element reverse inquiry lost at final claimant strategy')
    incoming_sources=net.get('all_received_source_reverse_inventory')
    final_sources=result['strategy_six_questions'].get('all_received_source_reverse_inventory')
    if (not isinstance(incoming_sources,list) or incoming_sources!=final_sources or
        any(row.get('intake_occurrence_index')!=idx or not row.get('source_root')
            or not row.get('investigation_state') for idx,row in enumerate(incoming_sources))):
        raise AssertionError('unmapped original material lost before legal reverse examination')
    expected_reverse={(aid,rule['route_id'],idx) for aid in acts for rule in live['routes']
                      for idx in range(len(rule['specific_elements_to_prove']))}
    if len(reverse_rows)!=len(expected_reverse) or len({r['inquiry_id'] for r in reverse_rows})!=len(reverse_rows):
        raise AssertionError('statutory-element reverse inquiry removed or duplicated')
    actual_reverse={(r['source_action_id'],r['candidate_law_route'],r['element_index']) for r in reverse_rows}
    if actual_reverse!=expected_reverse:
        raise AssertionError('statutory-element reverse inquiry coverage changed')
    _verify_signed_origin_derivation(result)
    second=net.get('second_layer_derivation')
    if not isinstance(second,dict) or second!=result['strategy_six_questions'].get('second_layer_derivation'):
        raise AssertionError('signed second-layer projection lost at final delivery')
    second_rows=second.get('second_layer_rows')
    if not isinstance(second_rows,list) or len(second_rows)!=len(acts) or len({x['source_action_id'] for x in second_rows})!=len(acts):
        raise AssertionError('second-layer consumed fewer actions than zero root')
    first_rows={r['action_id']:r for r in net['signed_origin_derivation']['branch_rows']}
    second_by_id={x['source_action_id']:x for x in second_rows}
    family_by_id={aid:f for f in net['signed_origin_derivation']['same_fact_families'] for aid in f['original_action_ids']}
    for aid,a in acts.items():
        row=second_by_id[aid];first=first_rows[aid];family=family_by_id[aid]
        expected_review=sorted(x['review_id'] for x in programs if x['action_id']==aid)
        expected_elements=sorted(x['inquiry_id'] for x in reverse_rows if x['source_action_id']==aid)
        expected_crimes=sorted(x['hypothesis_id'] for x in net['per_event_offense_hypotheses'] if x['source_action_id']==aid)
        expected_status=('NEGATIVE_TWO_CRIME_PROOF' if first['normative_breach_allegation'] else
            'POSITIVE_TWO_ESCALATED_OFFENSE_AUDIT' if (family['fourth_anomaly_joint_crime_audit_trigger'] or
                family['reported_coordination_review_trigger']) and first['positive_anomaly_indicator'] else
            'POSITIVE_TWO_OPEN_ACT_AND_ANOMALY_RELATIONS')
        if (row['original_actor_ids']!=a['actor_ids'] or row['source_case_id']!=a['case_id']
            or row['source_root']!=a.get('source_root') or row['original_evidence_refs']!=list(a.get('evidence_refs') or [])
            or row['inherited_source_record_digest']!=first['source_record_digest']
            or row.get('reported_coordination_review_trigger')!=family['reported_coordination_review_trigger']
            or row.get('reported_coordination_cue_action_ids')!=family['reported_coordination_cue_action_ids']
            or row.get('inherited_fact_context_edge_ids')!=first.get('fact_context_relation_edge_ids',[])
            or row['inherited_prohibition_norm_candidates']!=first['event_prohibition_norm_candidates']
            or row['inherited_signed_branch']!=first['signed_branch'] or row['second_layer_state']!=expected_status
            or row['same_fact_basis_id']!=first['basis_id'] or row['first_layer_covered_action_ids']!=family['original_action_ids']
            or row['legal_review_ids']!=expected_review or row['statutory_element_inquiry_ids']!=expected_elements
            or row['individual_offense_hypothesis_ids']!=expected_crimes or row['exact_three_domain_paths']!=first['three_domain_exact_paths']):
            raise AssertionError('second-layer severed first-layer fact/statute/actor/three-liability inheritance')
        expected_subitems=[c for c in family['remedial_and_concealment_subitems']
                           if c['parent_negative_action_id']==aid]
        if row.get('original_offense_related_subitems')!=expected_subitems:
            raise AssertionError('original offense lost attached remedial/after-effect subitems')
        for domain,ids in row['exact_three_domain_paths'].items():
            for pid in ids:
                route=ledger[pid]
                if (route.get('signed_second_layer_source_action_id')!=aid or
                    route.get('signed_second_layer_review_ids')!=expected_review or
                    route.get('signed_second_layer_norm_candidates')!=first['event_prohibition_norm_candidates'] or
                    route.get('signed_second_layer_inherited_digest')!=first['source_record_digest'] or
                    route.get('signed_second_layer_fact_context_edge_ids')!=first['fact_context_relation_edge_ids'] or
                    route.get('signed_second_layer_coordination_review_trigger')!=family['reported_coordination_review_trigger'] or
                    route.get('signed_second_layer_evidence_refs')!=first['original_evidence_refs'] or
                    route.get('signed_second_layer_related_subitem_action_ids')!=[
                        x['subitem_action_id'] for x in expected_subitems] or
                    any(route['trace'][stage].get('signed_second_layer_source_action_id')!=aid or
                        route['trace'][stage].get('signed_second_layer_review_ids')!=expected_review or
                        route['trace'][stage].get('signed_second_layer_norm_candidates')!=first['event_prohibition_norm_candidates'] or
                        route['trace'][stage].get('signed_second_layer_inherited_digest')!=first['source_record_digest'] or
                        route['trace'][stage].get('signed_second_layer_fact_context_edge_ids')!=first['fact_context_relation_edge_ids'] or
                        route['trace'][stage].get('signed_second_layer_coordination_review_trigger')!=family['reported_coordination_review_trigger'] or
                        route['trace'][stage].get('signed_second_layer_evidence_refs')!=first['original_evidence_refs'] or
                        route['trace'][stage].get('signed_second_layer_related_subitem_action_ids')!=[
                            x['subitem_action_id'] for x in expected_subitems] for stage in STAGES)):
                    raise AssertionError('second-layer disappeared from event-specific five-stage path')
        for child in row['remedial_and_concealment_subitems']:
            if child['subitem_action_id']!=aid or (child['parent_negative_action_id'] and
                not set(first_rows[child['parent_negative_action_id']]['actor_ids']) & set(first['actor_ids'])):
                raise AssertionError('second-layer remedial child attributed to unrelated actor')
    crimes=net.get('per_event_offense_hypotheses')
    if not isinstance(crimes,list) or crimes!=result['strategy_six_questions'].get('offense_hypotheses_from_suspicion'):
        raise AssertionError('suspected offense and element-evidence proof delivery lost')
    criminal_routes={r['route_id'] for r in live['routes'] if r['domain']=='PERSONAL_CRIMINAL'}
    expected_crimes={(aid,rid) for aid in acts for rid in criminal_routes}
    if {(r['source_action_id'],r['hypothesis_id'].split(':')[-1]) for r in crimes}!=expected_crimes or len(crimes)!=len(expected_crimes):
        raise AssertionError('suspected crimes missing or duplicated in proof deliverable')
    for hypothesis in crimes:
        aid=hypothesis['source_action_id']
        if (hypothesis['original_actor_ids']!=acts[aid]['actor_ids']
            or hypothesis.get('not_a_police_collection_plan') is not True
            or hypothesis.get('criminal_conviction_not_assumed') is not True
            or not hypothesis.get('elements_and_case_evidence')
            or any(e['element'] not in [r['registered_element_to_investigate']
                    for r in reverse_rows if r['source_action_id']==aid] for e in hypothesis['elements_and_case_evidence'])):
            raise AssertionError('crime proof hypothesis borrowed actor or lost statutory elements')
    per_action_reverse=defaultdict(set)
    for row in reverse_rows:
        aid=row['source_action_id'];pid=row['inquiry_id'];per_action_reverse[aid].add(pid)
        rule=next(x for x in live['routes'] if x['route_id']==row['candidate_law_route'])
        index=row['element_index']
        if (aid not in acts or row['source_case_id']!=acts[aid]['case_id']
            or row['original_actor_ids']!=acts[aid]['actor_ids']
            or row['original_source_root']!=acts[aid].get('source_root')
            or row['original_evidence_refs']!=list(acts[aid].get('evidence_refs') or [])
            or row['registered_element_to_investigate']!=rule['specific_elements_to_prove'][index]
            or row['element_inquiry_axes']!=rule['element_inquiry_axes'][index]
            or row['law_article_zh']!=rule['law_article_zh']
            or not row['unverified_facts_required_by_element'] or not row['relevant_existing_evidence_types']
            or row.get('police_evidence_gathering_instructions_absent') is not True
            or not isinstance(row.get('verbatim_original_passages'),list)
            or row.get('semantic_reexamination_scope')!='ALL_RECEIVED_SOURCE_CARRIERS'
            or row.get('all_documents_must_be_reviewed_even_without_lexical_hit') is not True):
            raise AssertionError('statutory-element reverse inquiry lost source, facts or falsification')
        if any(not item.get('document_id') or not item.get('verbatim_excerpt')
               or item.get('evidentiary_status')!='LOCATED_PASSAGE_NOT_ELEMENT_PROVED'
               or item.get('actor_and_intent_not_inferred_from_phrase') is not True
               for item in row['verbatim_original_passages']):
            raise AssertionError('evidence fragment provenance or proof status lost')
        if any(k in row for k in ('originals_to_retrieve','reverse_fact_questions',
              'claimant_evidence_action','recipient_pending_legal_jurisdiction')):
            raise AssertionError('police evidence-collection instructions in proof matrix')
        for lead in row['unassigned_source_document_leads']:
            if not lead.get('not_yet_mapped_to_original_action') or not lead.get('original_document_is_not_proof_of_actor_or_law_elements'):
                raise AssertionError('source search lead improperly converted to established actor/guilt')
        expected_paths={d:sorted(r['path_id'] for r in result['responsibility_ledger']
            if r['event_id']==aid and r['domain']==d) for d in DOMAINS}
        if row['same_action_liability_paths_by_domain']!=expected_paths or any(not expected_paths[d] for d in DOMAINS):
            raise AssertionError('statutory-element reverse inquiry borrowed or erased responsibility path')
    for aid,action in acts.items():
        if set(action.get('statutory_element_reverse_inquiry_ids') or [])!=per_action_reverse.get(aid,set()):
            raise AssertionError('statutory-element reverse inquiry lost from zero root')
    for route in ledger.values():
        aid=route['event_id'];ids=per_action_reverse[aid]
        if set(route.get('statutory_element_reverse_inquiry_ids') or [])!=ids:
            raise AssertionError('statutory-element reverse inquiry lost from liability ledger')
        for stage in STAGES:
            if set(route['trace'][stage].get('statutory_element_reverse_inquiry_ids') or [])!=ids:
                raise AssertionError('statutory-element reverse inquiry disappeared at '+stage)
    idset={p['review_id'] for p in programs}
    if len(idset)!=len(programs):raise AssertionError('duplicate statutory candidate ID')
    byact=defaultdict(set)
    for p in programs:
        aid=p['action_id'];rid=p['review_id'];byact[aid].add(rid)
        if aid not in acts or p['primary_domain'] not in DOMAINS:
            raise AssertionError('law candidate points at unknown human act/domain')
        if not p['procedure']['request'] or not p['procedure']['recipient'] or not p['procedure']['favorable_effect']:
            raise AssertionError('statutory offense without claimant legal procedure')
        exact={d:sorted(row['path_id'] for row in result['responsibility_ledger']
              if row['event_id']==aid and row['domain']==d) for d in DOMAINS}
        if p['exact_liability_path_ids_by_domain']!=exact or p['primary_event_liability_path_ids']!=exact[p['primary_domain']]:
            raise AssertionError('law review mixed liability event IDs')
        for path_id in p['primary_event_liability_path_ids']:
            route=ledger[path_id]
            if rid not in route.get('legal_authority_review_ids',[]):raise AssertionError('criminal/organizational law receiver dropped')
            for stage in STAGES:
                if rid not in route['trace'][stage].get('legal_authority_review_ids',[]):
                    raise AssertionError('candidate crime or statute lost at '+stage)
    for aid,a in acts.items():
        if set(a.get('legal_authority_review_ids',[]))!=byact.get(aid,set()):
            raise AssertionError('generator→original actor reverse law link disappeared')
    for row in result.get('role_duty_obligation_audit',{}).get('duty_ledger') or []:
        person=_canon(row.get('actor_id'))
        own={p['review_id'] for p in programs if p['action_id'] in set(map(str,row.get('actual_event_ids') or []))
            and person in p['actor_ids']}
        if set(row.get('legal_authority_review_ids',[]))!=own:
            raise AssertionError('legal norm→actor occupational duty backlink lost')
    for row in result.get('role_sanction_feedback',{}).get('actions') or []:
        aid=row['action_id']
        if set(row.get('legal_authority_review_ids',[]))!=byact.get(aid,set()):
            raise AssertionError('legal norm→sanction feedback endpoint lost')
    _verify_source_tree(result,live,acts,ledger)
    _verify_official_article_conduction(result)
    _verify_official_provider_case_conduction(result)
    return None


# v1.13.2: Official TEXT, not portal link, is the unit of legal authority.
# The registries remain discovery indices; no second actor/fact/liability ledger.
# Default mode attempts live verification once and circuit-breaks on unavailable
# egress, with source/pending status explicitly visible in every final request.
import base64 as _base64
import os as _os
import hashlib as _hashlib
import io as _io
import re as _re
import urllib.parse as _urlparse
import urllib.request as _urlrequest
import zipfile as _zipfile
import xml.etree.ElementTree as _ET
from datetime import datetime as _datetime, timezone as _timezone
from html.parser import HTMLParser as _HTMLParser

_OFFICIAL_HOSTS = {'xzfg.moj.gov.cn','flk.npc.gov.cn','www.npc.gov.cn','npc.gov.cn',
 'www.gov.cn','www.moj.gov.cn','www.court.gov.cn','ipc.court.gov.cn','www.spp.gov.cn',
 'www.ccdi.gov.cn','www.12371.cn','www.mod.gov.cn',
 'www.doj.gov.hk','www.elegislation.gov.hk','elegislation.gov.hk',
 'resource.data.one.gov.hk','data.gov.hk',
 'rmfyalk.court.gov.cn','www.mps.gov.cn','www.mca.gov.cn','www.mof.gov.cn',
 'sousuo.www.gov.cn',
 'www.samr.gov.cn','www.mem.gov.cn','www.judiciary.hk'}
_OFFICIAL_FLK_OSS = 'flkoss.obs-bj2.cucloud.cn'
_ARTICLE_MAP = {
 'CRIMINAL_FRAUD_266':('中华人民共和国刑法','第二百六十六条'),
 'CRIMINAL_FALSE_LITIGATION_307_1':('中华人民共和国刑法','第三百零七条之一'),
 'CRIMINAL_EVIDENCE_307':('中华人民共和国刑法','第三百零七条'),
 'CRIMINAL_FORGED_SEAL_280':('中华人民共和国刑法','第二百八十条'),
 'CRIMINAL_DUTY_EMBEZZLEMENT_271':('中华人民共和国刑法','第二百七十一条'),
 'CRIMINAL_MISAPPROPRIATION_272':('中华人民共和国刑法','第二百七十二条'),
 'CRIMINAL_EMBEZZLEMENT_382':('中华人民共和国刑法','第三百八十二条'),
 'CRIMINAL_BRIBERY_385':('中华人民共和国刑法','第三百八十五条'),
 'CRIMINAL_ABUSE_397':('中华人民共和国刑法','第三百九十七条'),
 'CRIMINAL_JUDICIAL_399_2':('中华人民共和国刑法','第三百九十九条'),
 'CRIMINAL_EXECUTION_399_3':('中华人民共和国刑法','第三百九十九条'),
 'CRIMINAL_REFUSE_JUDGMENT_313':('中华人民共和国刑法','第三百一十三条'),
 'CIVIL_ORGANIZATION_ATTRIBUTION':('中华人民共和国民法典','第一百七十二条'),
 'ORGANIZATION_SUPERVISION':('中华人民共和国监察法','第十五条')}
_CHINESE_ARTICLE = _re.compile(r'^\s*(第[零〇一二三四五六七八九十百千万0-9]+条(?:之[零〇一二三四五六七八九十0-9]+)?)')

def _official_url(url, allow_oss=False):
    x=_urlparse.urlsplit(str(url))
    if x.scheme!='https' or not x.hostname or x.netloc.lower()!=x.hostname.lower() or x.username or x.password or x.port is not None or (x.hostname not in (_OFFICIAL_HOSTS | ({_OFFICIAL_FLK_OSS} if allow_oss else set())) and not _CONSTITUTION.exact_catalog_official_url(str(url))):
        raise ValueError('nonofficial law source URL blocked')
    return x

class _NoCrossDomainRedirect(_urlrequest.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target=_official_url(newurl,allow_oss=True)
        origin=_official_url(req.full_url,allow_oss=True)
        if target.hostname!=origin.hostname:raise ValueError('official cross-domain redirect blocked; query its separately registered source directly')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def _official_http(url, *, method='GET', body=None, transport=None, allow_oss=False, timeout=5):
    _official_url(url,allow_oss=allow_oss)
    headers={'User-Agent':'JWZ-legal-source-audit/1.13.2',
             'Accept':'application/json,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/html,*/*'}
    if body is not None:headers['Content-Type']='application/json;charset=utf-8'
    if transport is not None:raw=transport(url,method,body,headers)
    else:
        with _urlrequest.build_opener(_NoCrossDomainRedirect()).open(_urlrequest.Request(url,data=body,headers=headers,method=method),timeout=timeout) as response:
            if _CONSTITUTION.exact_catalog_official_url(url) and response.geturl()!=url:raise ValueError('registered official article URL redirected; exact version/source must be separately recorded')
            raw=response.read(18_000_001)
    if not isinstance(raw,bytes) or not raw:raise ValueError('official source returned empty or nonbinary content')
    if len(raw)>18_000_000:raise ValueError('official original exceeds bounded retrieval size')
    return raw

def _json_response(data):
    out=json.loads(data.decode('utf-8-sig'))
    if (not isinstance(out,dict) or out.get('code') not in (200,'200',None)
            or out.get('success') is False or out.get('error') or out.get('errors')):
        raise ValueError('official legal database status not successful')
    return out

def _docx_article(raw:bytes, number:str):
    from docx_views import read_views
    views=read_views(raw)
    if views['content_flags'] or views['reject_view']!=views['accept_view']:
        raise ValueError('official Word amendment or visibility requires independent review')
    paragraphs=[line.strip() for line in views['accept_view']]
    begin=None;parts=[]
    for paragraph in paragraphs:
        if not paragraph:continue
        title=_CHINESE_ARTICLE.match(paragraph)
        if title and begin is not None:break
        if title and title.group(1)==number:begin=paragraph
        if begin is not None:parts.append(paragraph)
    if not parts:raise ValueError('requested article absent in original statutory Word')
    return '\n'.join(parts)

def _flk_article(title:str,number:str,event_date:str,*,transport=None):
    """Original from NPC database. Date status is conservative if history incomplete."""
    search='https://flk.npc.gov.cn/law-search/search/list'
    payload={'searchRange':1,'sxrq':[],'gbrq':[],'searchType':1,'sxx':[],
      'gbrqYear':[],'flfgCodeId':[],'zdjgCodeId':[], 'searchContent':title,
      'orderByParam':{'order':'-1','sort':''},'pageNum':1,'pageSize':100}
    j=_json_response(_official_http(search,method='POST',body=json.dumps(payload,ensure_ascii=False).encode(),transport=transport,timeout=15))
    rows=[r for r in j.get('rows',[]) if _re.sub(r'<[^>]+>','',str(r.get('title') or '')).strip()==title]
    if not rows:raise ValueError('official title not found in FLK; never substitute approximate law')
    if not _CONSTITUTION._date(event_date) or len(str(event_date))!=10:
        return {'status':'MISSING_VALID_EVENT_DATE','query_url':'https://flk.npc.gov.cn/search',
                'candidate_version_ids':[str(r.get('bbbs')) for r in rows]}
    if any(r.get('sxrq') and not _CONSTITUTION._date(r['sxrq']) for r in rows):
        raise ValueError('official effective date malformed')
    eligible=[r for r in rows if r.get('sxrq') and str(r['sxrq'])[:10]<=event_date]
    if not eligible:return {'status':'NO_SOURCE_EFFECTIVE_BY_EVENT_DATE','candidate_version_ids':[str(r.get('bbbs')) for r in rows]}
    # Distinguish verified original WORD from verified *historical applicability*.
    # A list of current/latest versions cannot prove absence of earlier changes.
    eligible.sort(key=lambda r:(str(r.get('sxrq'))[:10],str(r.get('gbrq'))[:10]),reverse=True)
    if len(eligible)>1 and (str(eligible[0].get('sxrq'))[:10],str(eligible[0].get('gbrq'))[:10])==(str(eligible[1].get('sxrq'))[:10],str(eligible[1].get('gbrq'))[:10]) and eligible[0].get('bbbs')!=eligible[1].get('bbbs'):
        return {'status':'OFFICIAL_EXACT_TITLE_VERSION_TIE_REQUIRES_REVIEW','candidate_version_ids':[str(r.get('bbbs')) for r in eligible]}
    target=eligible[0];bbbs=str(target.get('bbbs') or '')
    if not _re.fullmatch(r'[0-9a-fA-F]{32}',bbbs):raise ValueError('official version identifier malformed')
    detail_url='https://flk.npc.gov.cn/law-search/search/flfgDetails?'+_urlparse.urlencode({'bbbs':bbbs})
    detail=_json_response(_official_http(detail_url,transport=transport,timeout=15)).get('data') or {}
    if not isinstance(detail,dict) or not detail or detail.get('bbbs') not in (None,bbbs):raise ValueError('official detail identity mismatch')
    download='https://flk.npc.gov.cn/law-search/download/pc?'+_urlparse.urlencode({'format':'docx','bbbs':bbbs,'fileId':''})
    j=_json_response(_official_http(download,transport=transport,timeout=15))
    original_url=(j.get('data') or {}).get('url')
    if not original_url:raise ValueError('official Word download pointer absent')
    _official_url(original_url,allow_oss=True)
    if _urlparse.urlsplit(original_url).hostname!=_OFFICIAL_FLK_OSS:
        raise ValueError('official document redirected to unrecognized original-storage host')
    original=_official_http(original_url,transport=transport,allow_oss=True,timeout=15)
    content=_docx_article(original,number)
    # Version-specific original is retrieved, but commencement and amendment history
    # can require a separate official retrospective chronology determination.
    next_starts=sorted({str(r.get('sxrq') or '')[:10] for r in rows if str(r.get('sxrq') or '')[:10]>str(target.get('sxrq'))[:10]})
    active_window=(str(target.get('sxrq'))[:10],next_starts[0] if next_starts else None)
    history=detail.get('lsyg')
    historical_status=('OFFICIAL_ORIGINAL_FETCHED_VERSION_WINDOW_REQUIRES_FULL_AMENDMENT_HISTORY'
                       if history or not next_starts else 'OFFICIAL_ORIGINAL_FETCHED_NEXT_VERSION_START_KNOWN_HISTORY_NOT_COMPLETE')
    return {'status':historical_status,'jurisdiction':'MAINLAND','title':title,
       'article_id':number,'article_text':content,'original_sha256':_hashlib.sha256(original).hexdigest(),
       'article_sha256':_hashlib.sha256(content.encode('utf-8')).hexdigest(),
       'official_record_url':'https://flk.npc.gov.cn/detail2.html?'+_base64.urlsafe_b64encode(bbbs.encode()).decode(),
       'official_search_url':'https://flk.npc.gov.cn/search','official_version_id':bbbs,
       'publication_date':str(target.get('gbrq') or '')[:10],
       'commencement_date':str(target.get('sxrq') or '')[:10],
       'version_window_candidate':active_window,
       'historical_amendment_records_present':bool(history),
       'occurrence_date':event_date,'citation_status':'OFFICIAL_ARTICLE_TEXT_FETCHED_VERSION_CHECK_PENDING',
       'original_file_type':'docx','retrieved_at':_datetime.now(_timezone.utc).isoformat()}


class _HKBoundedZIPRange(_io.RawIOBase):
    """Read only a ZIP directory and selected member, from one immutable ETag.
    Official current XML ZIP exceeds 200MB; do not broaden the 18MB budget.
    """
    def __init__(self,url):
        _official_url(url)
        self.url=url;self.pos=0;self.size=0;self.etag=None;self.total=0;self.requests=0
        self._get(0,0,initial=True)
    def _get(self,start,end,initial=False):
        amount=end-start+1
        if amount<=0 or self.total+amount>18_000_000 or self.requests>=40:raise ValueError('HK range download budget exceeded')
        headers={'Range':f'bytes={start}-{end}','Accept-Encoding':'identity','User-Agent':'JWZ-legal-source-audit/1.13.2'}
        if self.etag:headers['If-Match']=self.etag
        with _urlrequest.build_opener(_NoCrossDomainRedirect()).open(_urlrequest.Request(self.url,headers=headers),timeout=15) as r:
            if r.geturl()!=self.url or r.status!=206 or r.headers.get('Content-Encoding') not in (None,'identity'):raise ValueError('HK official archive did not support exact bounded range')
            m=_re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',r.headers.get('Content-Range',''))
            etag=r.headers.get('ETag','')
            if not m or (int(m[1]),int(m[2]))!=(start,end) or not etag or etag.startswith('W/'):raise ValueError('HK ZIP range or immutable ETag missing')
            if initial:self.size=int(m[3]);self.etag=etag
            if int(m[3])!=self.size or etag!=self.etag:raise ValueError('HK ZIP changed during fetch')
            raw=r.read(amount+1)
        if len(raw)!=amount:raise ValueError('HK ZIP partial range length drift')
        self.total+=amount;self.requests+=1
        return raw
    def seekable(self):return True
    def tell(self):return self.pos
    def seek(self,offset,whence=0):
        self.pos={0:0,1:self.pos,2:self.size}[whence]+offset
        if self.pos<0:raise OSError('negative ZIP seek')
        return self.pos
    def read(self,size=-1):
        size=self.size-self.pos if size<0 else min(size,self.size-self.pos)
        if size<=0:return b''
        raw=self._get(self.pos,self.pos+size-1);self.pos+=len(raw);return raw

def _hksar_zip_article(cap:str,section:str,event_date:str,*,transport=None,lang='zh-Hant'):
    """Official DOJ current XML; the requested historical date remains pending."""
    if not _re.fullmatch(r'[1-9]\d{0,4}[A-Z]{0,3}',str(cap)) or not _re.fullmatch(r'\d{1,5}[A-Z]{0,3}',str(section)) or lang not in ('zh-Hant','en') or not event_date:
        raise ValueError('invalid Hong Kong chapter, section, language or historic date')
    try:_datetime.fromisoformat(event_date)
    except (ValueError,TypeError):raise ValueError('invalid Hong Kong historical occurrence date')
    n=int(_re.match(r'\d+',str(cap)).group())
    group='1_cap_300' if n<=300 else '301_cap_600' if n<=600 else '601_cap_end'
    url=f'https://resource.data.one.gov.hk/doj/data/hkel_c_leg_cap_{group}_{lang}.zip'
    if transport is not None:
        source=_io.BytesIO(_official_http(url,transport=transport));range_metadata={'transport_mode':'SUPPLIED_BOUNDED_ZIP_BYTES'}
    else:
        source=_HKBoundedZIPRange(url);range_metadata={'transport_mode':'LIVE_HTTP_RANGE_IMMUTABLE_ETAG','zip_total_size':source.size,'zip_etag':source.etag}
    with _zipfile.ZipFile(source) as z:
        # Exact filename and folder, never cap 1A for cap 1 or a schedule
        # image containing digit 1. The actual HKLM chapter manifest records
        # date and language; XML header is confirmed independently.
        pattern=r'^cap_'+_re.escape(str(cap))+r'_'+_re.escape(lang)+r'_c/cap_'+_re.escape(str(cap))+r'_(?:\d{14}|-{14})_'+_re.escape(lang)+r'_c\.xml$'
        files=[x for x in z.infolist() if _re.fullmatch(pattern,x.filename.replace(chr(92),'/'))]
        if len(files)!=1:raise ValueError('Hong Kong official archive exact chapter entry ambiguous or absent')
        f=files[0]
        if f.file_size>18_000_000 or f.compress_size>18_000_000:raise ValueError('Hong Kong chapter XML exceeds bounded retrieval size')
        original=z.read(f);root=_ET.fromstring(original)
    if transport is None:range_metadata.update({'downloaded_bytes':source.total,'range_requests':source.requests})
    ns='http://www.xml.gov.hk/schemas/hklm/1.0';prefix='{'+ns+'}';dc='{http://purl.org/dc/elements/1.1/}'
    meta=root.find(prefix+'meta')
    if not root.tag.startswith(prefix) or meta is None or meta.findtext(prefix+'docNumber')!=str(cap) or not str(root.get('identifier','')).startswith('/hk/cap'+str(cap)+'!') or meta.findtext(dc+'publisher')!='DoJ':
        raise ValueError('HKLM exact chapter metadata mismatch')
    main=root.find(prefix+'main')
    if main is None:raise ValueError('HKLM main body missing')
    candidates=[el for el in main.iter(prefix+'section') if el.get('name')=='s'+str(section) and el.get('temporalId')=='s'+str(section) and el.find(prefix+'num') is not None and el.find(prefix+'num').get('value')==str(section)]
    if len(candidates)!=1:raise ValueError('section XML identity not unambiguously verified against HKLM')
    el=candidates[0];words=' '.join(x.strip() for x in el.itertext() if x.strip())
    if len(words)<4:raise ValueError('section XML empty')
    return {'status':'CURRENT_OFFICIAL_HK_TEXT_FETCHED_HISTORIC_DATE_UNVERIFIED','jurisdiction':'HKSAR',
       'title':'Cap.'+str(cap),'article_id':'section '+str(section),'article_text':words,
       'article_sha256':_hashlib.sha256(words.encode()).hexdigest(),
       'original_sha256':_hashlib.sha256(original).hexdigest(),
       'official_record_url':'https://www.elegislation.gov.hk/hk/cap'+str(cap),
       'official_data_url':url,'occurrence_date':event_date,'archive_member':f.filename,
       'official_current_document_date':meta.findtext(dc+'date'),'section_start_period':el.get('startPeriod'),'section_status':el.get('status'),'hklm_section_id':el.get('id'),
       'archive_transport':range_metadata,'original_file_type':'hklm_xml',
       'citation_status':'OFFICIAL_CURRENT_ONLY_PAST_OCCURRENCE_NOT_VERIFIED',
       'retrieved_at':_datetime.now(_timezone.utc).isoformat()}


def _official_article_conduction(case,result,registry,actions,paths):
    """Make a source-specific request for EVERY detected candidate and original action.

    A retrieval failure changes citation status, NOT the user's responsibility or
    procedural rights. One network outage circuit-breaks; remaining requests stay
    OPEN with precise query/title/article/date and target evidence links.
    """
    mode,max_fetch=_CONSTITUTION.request_policy(case)
    candidates=result['legal_authority_universe']['per_event_candidates']
    reqs=[];fetched={};network_failure=None
    for review in candidates:
        code=review['candidate_route'];aid=review['action_id']
        spec=_ARTICLE_MAP.get(code)
        if not spec:raise AssertionError('triggered legal route lacks concrete instrument/article mapping: '+code)
        title,article=spec;when=str(review.get('occurred_at') or '')[:10]
        key=(title,article,when)
        item={'source_request_id':'OFFICIAL_ARTICLE:'+review['review_id'],'review_id':review['review_id'],
          'action_id':aid,'candidate_route':code,'case_id':review['case_id'],
          'actor_ids':list(review['actor_ids']),'jurisdiction':'MAINLAND',
          'instrument_title':title,'article_id':article,'occurrence_date':when,
          'official_search_url':'https://flk.npc.gov.cn/search',
          'linked_event_liability_path_ids':list(review['primary_event_liability_path_ids']),
          'clink_article_links':list(review.get('clink_article_links') or []),
          'claimant_request':review['procedure']['request'],
          'recipient':review['procedure']['recipient'],
          'desired_legal_effect':review['procedure']['favorable_effect'],
          'citation_status':'PENDING_OFFICIAL_ARTICLE_TEXT',
          'retrieval_status':'NOT_FETCHED','source_provenance':None,
          'lawful_procedure_not_waived_on_fetch_failure':True}
        if key in fetched:
            article_output=fetched[key]
        elif mode=='OFFLINE_EXPLICIT':
            article_output={'status':'OFFLINE_MODE_NO_EXTERNAL_REQUEST'}
        elif network_failure is not None:
            article_output={'status':'NETWORK_UNAVAILABLE_PRIOR_REQUEST', 'error':network_failure}
        elif len(fetched)>=max_fetch:
            article_output={'status':'RATE_LIMIT_PENDING_RETRIEVAL'}
        else:
            try:article_output=_flk_article(title,article,when)
            except (OSError,TimeoutError,ValueError,KeyError,UnicodeError,_zipfile.BadZipFile) as err:
                article_output={'status':'OFFICIAL_RETRIEVAL_FAILED', 'error':type(err).__name__+': '+str(err)[:160]}
                network_failure=article_output['error'] if isinstance(err,(OSError,TimeoutError)) else None
            fetched[key]=article_output
        item['retrieval_status']=article_output['status']
        if article_output.get('article_text'):
            item['citation_status']=article_output['citation_status']
            item['source_provenance']={k:article_output.get(k) for k in ('official_version_id',
              'original_sha256','article_sha256','official_record_url','publication_date',
              'commencement_date','version_window_candidate','historical_amendment_records_present',
              'retrieved_at')}
            item['article_text']=article_output['article_text']
        elif article_output.get('error'):item['fetch_error']=article_output['error']
        reqs.append(item)
        review['official_article_request_id']=item['source_request_id']
        review['verified_law_citation_status']=item['citation_status']
        for pid in item['linked_event_liability_path_ids']:
            route=paths[pid]
            route.setdefault('official_article_request_ids',[]).append(item['source_request_id'])
            for stage in STAGES:
                route['trace'][stage].setdefault('official_article_request_ids',[]).append(item['source_request_id'])
    strategy=result['strategy_six_questions']
    strategy['legal_authority_actionable_programs']=deepcopy(candidates)
    result['legal_authority_universe']['official_article_resolution']={'status':'MIXED_VERIFIED_AND_PENDING' if any(x.get('article_text') for x in reqs) else 'OFFICIAL_TEXT_UNVERIFIED_PENDING',
        'requests':reqs,'live_network_failed':network_failure is not None,
        'distinct_attempt_count':len(fetched),'distinct_attempt_limit':max_fetch,
        'official_text_fetched_count':sum(bool(x.get('article_text')) for x in reqs),
        'candidate_count':len(reqs),'only_verifiable_articles_can_be_cited':True}
    strategy['official_article_resolution']=deepcopy(result['legal_authority_universe']['official_article_resolution'])
    for a in result['origin_master_action_ledger']['actions']:
        a['official_article_request_ids']=[x['source_request_id'] for x in reqs if x['action_id']==a['action_id']]
    strategy['origin_master_action_ledger']=deepcopy(result['origin_master_action_ledger'])
    if result.get('preissue_choice_conduction'):
        result['preissue_choice_conduction']['origin_master_action_ledger']=deepcopy(result['origin_master_action_ledger'])
    for row in result.get('role_duty_obligation_audit',{}).get('duty_ledger') or []:
        row['official_article_request_ids']=[x['source_request_id'] for x in reqs if x['action_id'] in set(map(str,row.get('actual_event_ids') or [])) and _canon(row.get('actor_id')) in set(map(_canon,x['actor_ids']))]
    for row in result.get('role_sanction_feedback',{}).get('actions') or []:
        row['official_article_request_ids']=[x['source_request_id'] for x in reqs if x['action_id']==row['action_id']]
    if result.get('role_sanction_feedback'):
        strategy['role_sanction_feedback']=deepcopy(result['role_sanction_feedback'])


def _verify_official_article_conduction(result):
    net=result['legal_authority_universe'];resolved=net.get('official_article_resolution')
    if not resolved:raise AssertionError('official per-article source retrieval was skipped')
    if resolved!=result['strategy_six_questions'].get('official_article_resolution'):
        raise AssertionError('official article source disappeared before litigation final strategy')
    requests=resolved['requests'];reviews=net['per_event_candidates'];acts={x['action_id']:x for x in result['origin_master_action_ledger']['actions']};routes={x['path_id']:x for x in result['responsibility_ledger']}
    if len(requests)!=len(reviews) or len({r['source_request_id'] for r in requests})!=len(reviews):
        raise AssertionError('concrete source request lost or repeated')
    attempts={(q['instrument_title'],q['article_id'],q['occurrence_date']) for q in requests
              if q['retrieval_status'] not in ('OFFLINE_MODE_NO_EXTERNAL_REQUEST',
                  'NETWORK_UNAVAILABLE_PRIOR_REQUEST','RATE_LIMIT_PENDING_RETRIEVAL')}
    if (type(resolved.get('distinct_attempt_count')) is not int or len(attempts)!=resolved['distinct_attempt_count']
            or not len(attempts)<=resolved['distinct_attempt_limit']<=12):
        raise AssertionError('OFFICIAL_ATTEMPT_BUDGET_DRIFT')
    byreview={x['review_id']:x for x in reviews}
    byact=defaultdict(set);byduty=defaultdict(set)
    try:
        validator=_validator_for('official_article_request')
    except ImportError:
        validator=None  # Python structural and SHA reverse gates still mandatory.
    for request in requests:
        if validator is not None:validator.validate(request)
        review=byreview.get(request['review_id']);aid=request['action_id'];sid=request['source_request_id']
        if not review or aid not in acts or review.get('official_article_request_id')!=sid:
            raise AssertionError('official source linked to nonexistent review or event')
        if request['candidate_route']!=review['candidate_route'] or request['linked_event_liability_path_ids']!=review['primary_event_liability_path_ids']:
            raise AssertionError('official statute cites wrong personal event liability')
        if bool(request.get('article_text')):
            if not request['source_provenance'] or not request['source_provenance'].get('original_sha256') or \
               _hashlib.sha256(request['article_text'].encode()).hexdigest()!=request['source_provenance'].get('article_sha256'):
                raise AssertionError('official article original provenance or fingerprint removed')
            if request['citation_status']=='PENDING_OFFICIAL_ARTICLE_TEXT':
                raise AssertionError('retrieved article disguised as unverified')
        elif request['citation_status']!='PENDING_OFFICIAL_ARTICLE_TEXT':
            raise AssertionError('unfetched law presented as quotable text')
        byact[aid].add(sid)
        for pid in request['linked_event_liability_path_ids']:
            route=routes.get(pid)
            if not route or route['event_id']!=aid:
                raise AssertionError('official article transmitted to unrelated person')
            if sid not in route.get('official_article_request_ids',[]):
                raise AssertionError('official source receiver lost at original event')
            for stage in STAGES:
                if sid not in route['trace'][stage].get('official_article_request_ids',[]):
                    raise AssertionError('official source receiver lost at '+stage)
    for aid,act in acts.items():
        if set(act.get('official_article_request_ids') or [])!=byact.get(aid,set()):
            raise AssertionError('statutory article reverse link lost from person act')
    for row in result.get('role_duty_obligation_audit',{}).get('duty_ledger') or []:
        own={x['source_request_id'] for x in requests if x['action_id'] in set(map(str,row.get('actual_event_ids') or [])) and _canon(row.get('actor_id')) in set(map(_canon,x['actor_ids']))}
        if set(row.get('official_article_request_ids') or [])!=own:
            raise AssertionError('source article to occupational duty lost')
    for row in result.get('role_sanction_feedback',{}).get('actions') or []:
        own={x['source_request_id'] for x in requests if x['action_id']==row['action_id']}
        if set(row.get('official_article_request_ids') or [])!=own:
            raise AssertionError('source article to sanction feedback lost')


def resolve_specific_official_article(*, title, article, occurrence_date, jurisdiction='MAINLAND',
                                      hk_cap=None, hk_section=None, official_html_url=None, transport=None):
    """On-demand article resolver; live transport injectable for API integration tests.

    Never return a confident historical legal citation solely from a current text.
    """
    if jurisdiction=='MAINLAND':
        if official_html_url:return _official_html_article(official_html_url,article,occurrence_date,transport=transport)
        return _flk_article(title,article,occurrence_date,transport=transport)
    if jurisdiction=='HKSAR':return _hksar_zip_article(hk_cap,hk_section,occurrence_date,transport=transport)
    raise ValueError('territorial applicability has not been verified for requested jurisdiction')


class _OfficialHTMLText(_HTMLParser):
    """Extract displayed text only; never treat a JS shell as a statutory original."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth=0;self.text=[]
    def handle_starttag(self,tag,attrs):
        if tag.lower() in ('script','style','noscript','svg'):self.depth+=1
        elif tag.lower() in ('p','div','li','br','section','h1','h2','h3') and not self.depth:self.text.append('\n')
    def handle_endtag(self,tag):
        if tag.lower() in ('script','style','noscript','svg') and self.depth:self.depth-=1
        elif tag.lower() in ('p','div','li','section','h1','h2','h3') and not self.depth:self.text.append('\n')
    def handle_data(self,text):
        if not self.depth:self.text.append(text)


def _official_html_content(raw):
    # HTTP gzip transport is not the legal document. Keep original-byte hashes
    # on raw; decode only a bounded copy for text extraction.
    if raw[:2]==b'\x1f\x8b':
        import gzip,io
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as z:decoded=z.read(18_000_001)
        except (OSError,EOFError) as err:raise ValueError('invalid official gzip response') from err
        if len(decoded)>18_000_000:raise ValueError('official decoded content exceeds bounded size')
        raw=decoded
    content=raw.decode('utf-8-sig',errors='replace')
    # A transport success, mirrored menu or cached article heading on an
    # error page is not a usable original. Inspect control headings only.
    for heading in _re.findall(r'<(?:title|h1)\b[^>]*>(.*?)</(?:title|h1)\s*>',content,_re.I|_re.S):
        label=_re.sub(r'<[^>]*>','',heading).strip()
        if _re.search(r'^(?:(?:HTTP\s*)?(?:40[13489]|429|50[0-4])\b|service unavailable|bad gateway|access denied|too many requests|系统维护中|服务暂不可用|访问受限|安全验证|页面不存在)',label,_re.I):
            raise ValueError('official page reports an error or verification challenge')
    visible=_re.sub(r'<[^>]+>',' ',content[:5000]).strip()
    if _re.match(r'^(?:service unavailable|bad gateway|access denied|too many requests|系统维护中|服务暂不可用|访问受限|安全验证|页面不存在)',visible,_re.I):
        raise ValueError('official content is a failure notice')
    return content


def _official_html_article(url:str,article:str,occurrence_date:str,*,transport=None):
    """Official courts, ministries, party, military: resolve text, NOT date validity."""
    source=_official_url(url)
    raw=_official_http(url,transport=transport)
    content=_official_html_content(raw)
    if '<html' not in content.lower() and '<body' not in content.lower():
        raise ValueError('official page does not contain directly rendered HTML text')
    parser=_OfficialHTMLText();parser.feed(content)
    text=''.join(parser.text)
    # Page must visibly contain the exact article heading and its own content.
    lines=[_re.sub(r'\s+',' ',x).strip() for x in text.splitlines()]
    parts=[];started=False
    for line in lines:
        if not line:continue
        m=_CHINESE_ARTICLE.match(line)
        if m and started:break
        if started and (_re.match(r'^第[零〇一二三四五六七八九十百千万0-9]+[编章节]\s*',line) or line in ('【附件下载】','工作链接','中国共产党新闻网') or _re.match(r'^(?:扫一扫[，,:：\s]|扫一扫$|扫一扫在手机打开当前页$|分享到[：:]?|分享[：:]|责任编辑[：:]|来源[：:]|主办[单位方]?[：:]|版权所有[：:]?|Copyright\b|ICP备案|[京沪粤浙苏蜀川津渝冀豫鲁闽甘陕鄂湘赣桂琼晋蒙辽吉黑贵云藏青宁新]ICP备|公安备案|网站地图|联系我们[｜|：:]|网站标识码[：:])',line,_re.I)):
            break
        if m and m.group(1)==article:started=True
        if started:parts.append(line)
    if not parts:raise ValueError('official HTML did not expose requested concrete article')
    article_text='\n'.join(parts)
    return {'status':'OFFICIAL_HTML_ARTICLE_FETCHED_DATE_AND_PROMULGATION_PENDING',
      'jurisdiction':'MAINLAND', 'article_id':article,'article_text':article_text,
      'official_record_url':url,'issuer_domain':source.hostname,
      'original_sha256':_hashlib.sha256(raw).hexdigest(),
      'article_sha256':_hashlib.sha256(article_text.encode()).hexdigest(),
      'occurrence_date':occurrence_date,
      'citation_status':'OFFICIAL_ARTICLE_TEXT_FETCHED_VERSION_CHECK_PENDING',
      'retrieved_at':_datetime.now(_timezone.utc).isoformat()}


# One provider directory, not a competing responsibility engine. All case precedents
# and ministry guidance are discovered through the same original event IDs.
_PROVIDER_CASE_CLASSES={'COURT_GUIDING_CASE','COURT_GUIDING_AND_REFERENCE_CASE',
 'COURT_TYPICAL_CASE','PROCURATORIAL_GUIDING_CASE','JUDGMENT_PRECEDENT'}

def _official_provider_registry(registry):
    providers=registry['official_source_providers']
    ids={p['provider_id'] for p in providers}
    if len(ids)!=len(providers):raise AssertionError('duplicate authoritative provider entry')
    nodes={n['node_id'] for n in registry['law_source_tree']['nodes']}
    required={'NPC_FLK','MOJ_ADMIN_REG','STATE_RULES','SPC_LAW','SPC_GUIDING',
     'SPC_CASE_LIBRARY','SPP_LAW','SPP_GUIDING','MOD_LAWS','MOD_INTERPRETATION',
     'HK_DOJ','HK_ELEG','HK_OPEN_DATA','MPS','MOJ','MSS_GOV','MCA','STATE_COUNCIL'}
    if not required<=ids:raise AssertionError('official issuer or guiding-case source dropped')
    for row in providers:
        if row['law_source_tree_node'] not in nodes:
            raise AssertionError('official issuer disconnected from jurisdiction tree')
        _official_url(row['verified_entry_url'])
        if row['original_full_text_ingested']:
            raise AssertionError('portal index must never be labeled as completed full source ingestion')
    refs=registry['official_case_examples']
    for case in refs:
        if case['provider_id'] not in ids or not case['case_key'] or not case['case_no']:
            raise AssertionError('case guidance evidence source missing')
        _official_url(case['official_url'])
    for v in registry['case_guidance_deactivations']:
        _official_url(v['official_url'])
    if registry['joint_issuance_policy']['fixed_four_ministries_assumed']:
        raise AssertionError('multi-ministry signature illegally replaced with an invented fixed group')
    research=registry.get('institutional_research_group') or {}
    order=research.get('research_order') or []
    if order!=['SPP_LAW','SPC_LAW','MPS','MSS_GOV','MOJ','MOD_LAWS','STATE_COUNCIL']:
        raise AssertionError('two highs four ministries state council research order lost')
    if research.get('state_council_last')!=order[-1] or providers[-1]['provider_id']!='STATE_COUNCIL':
        raise AssertionError('State Council must be last in institutional research coverage')
    if (not research.get('actual_issuers_from_each_original') or
        not research.get('not_normative_effect_hierarchy') or
        not registry['joint_issuance_policy'].get('specific_document_signatories_override_research_group')):
        raise AssertionError('custom institutional source group may not counterfeit issuing authorities or statute rank')
    if not set(order)<=ids:
        raise AssertionError('two highs four ministries or State Council source absent')
    return providers


def _provider_search_scope(case, action, review_codes, system_ids, role_sector):
    """Research jurisdictions/issuer competence, never infer an offense or joint signature."""
    date=str(action.get('occurred_at') or '')[:10]
    text=' '.join(str(action.get(k) or '') for k in ('original_human_context','choice_made','position'))
    hk=bool(case.get('hk_case_factor_verified')) or any(t in text for t in ('香港','HKSAR','Hong Kong'))
    military=('MILITARY' in role_sector or any(t in text for t in ('现役军人','军官','军队单位','军人身份')))
    criminal=any(x.startswith('CRIMINAL_') for x in review_codes)
    judicial=('JUDICIAL_ROLE_DUTY' in system_ids or 'JUDICIAL_PROCEDURE' in system_ids or 'JUDICIAL' in role_sector)
    government=any(x in system_ids for x in ('ADMINISTRATIVE_AUTHORITY','ADMINISTRATIVE_PENALTY','PUBLIC_SECURITY_PENALTY','PUBLIC_OFFICE_SUPERVISION'))
    unit=any(x in system_ids for x in ('CIVIL_CONTRACT','CIVIL_TORT_PROPERTY','COMPANY_FIDUCIARY'))
    return {'hong_kong':hk,'military':military,'criminal':criminal,'judicial':judicial,'government':government,'civil':unit,
       'occurred_at':date,'source_only_not_subject_attribution':True}


def _official_provider_case_conduction(case,result,registry,actions,paths):
    """Register independently published official sources and precedent evidence.

    These entries are search tasks with actual official URLs, never fabricated
    case texts or new event-level liability paths. Access-control/login and egress
    failures are recorded, not interpreted as legal nullification.
    """
    providers=_official_provider_registry(registry)
    byid={x['provider_id']:x for x in providers}
    reviews=result['legal_authority_universe']['per_event_candidates']
    sysreviews=result['law_source_tree_network']['per_action_inquiries']
    role_rows=result.get('role_duty_obligation_audit',{}).get('roles') or []
    sectors=defaultdict(set)
    for x in role_rows:sectors[_canon(x['actor_id'])].add(str(x.get('sector') or ''))
    candidates_by_action=defaultdict(list)
    for row in reviews:candidates_by_action[row['action_id']].append(row)
    systems_by_action=defaultdict(set)
    for row in sysreviews:systems_by_action[row['action_id']].add(row['research_system_id'])
    plans=[];groupings=[];case_research=[];by_action=defaultdict(set)
    for aid,act in actions.items():
        actual_paths={d:sorted(p['path_id'] for p in result['responsibility_ledger'] if
            str(p.get('event_id'))==aid and p['domain']==d) for d in DOMAINS}
        if actual_paths!={d:sorted(act['responsibility_exact_path_ids_by_domain'][d]) for d in DOMAINS}:
            raise AssertionError('external authority provider switched from precise event liability')
        codes={r['candidate_route'] for r in candidates_by_action[aid]}
        sc=_provider_search_scope(case,act,codes,systems_by_action[aid],
          set().union(*(sectors.get(_canon(x),set()) for x in act.get('actor_ids') or [])))
        selected={'NPC_FLK','MOJ_ADMIN_REG','STATE_RULES','SPC_LAW','SPP_LAW','STATE_COUNCIL'}
        if sc['criminal']:selected|={'SPP_GUIDING','MPS'}
        if sc['judicial']:selected|={'SPC_GUIDING','SPC_CASE_LIBRARY','SPC_TYPICAL','SPP_GUIDING'}
        if sc['civil']:selected|={'SPC_CASE_LIBRARY','SPC_GUIDING'}
        if sc['government']:selected|={'MPS','MOJ','MSS_GOV','MCA','MOF','SAMR','MEM','CCDI','CCP_RULES'}
        if sc['military']:selected|={'MOD_LAWS','MOD_INTERPRETATION','CCDI'}
        if sc['hong_kong']:selected|={'HK_DOJ','HK_ELEG','HK_OPEN_DATA','HK_LEG_HISTORY','HK_JUDICIARY'}
        # Unselected providers remain visible in directory: a keyword match is
        # never evidence of an illegal act and cannot legally close a domain.
        for provider in providers:
            pid=provider['provider_id']
            active=pid in selected
            if provider['jurisdiction']=='HKSAR' and not sc['hong_kong']:active=False
            if provider['jurisdiction']=='MAINLAND_MILITARY' and not sc['military']:active=False
            if not active:continue
            rid='OFFICIAL_PROVIDER:'+aid+':'+pid
            family=('CASE_GUIDANCE' if provider['source_class'] in _PROVIDER_CASE_CLASSES else 'OFFICIAL_LAW_AND_RULE_SOURCE')
            plan={'provider_review_id':rid,'provider_id':pid,'action_id':aid,
                  'case_id':act['case_id'],'actor_ids':list(act.get('actor_ids') or []),
                  'original_source_root':act.get('source_root'),
                  'source_class':provider['source_class'],
                  'research_family':family,'jurisdiction':provider['jurisdiction'],
                  'official_entry_url':provider['verified_entry_url'],
                  'issued_original_required':True,'original_document_sha256':None,
                  'original_text_status':'OFFICIAL_PORTAL_REGISTERED_DOC_NOT_FETCHED',
                  'historic_effect_status':'BEHAVIOR_DATE_NORM_VERSION_UNVERIFIED',
                  'case_guidance_is_not_statute':family=='CASE_GUIDANCE',
                  'candidate_law_routes':sorted(codes),
                  'research_system_ids':sorted(systems_by_action[aid]),
                  'event_liability_paths_by_domain':deepcopy(actual_paths),
                  'original_evidence_refs':list(act.get('evidence_refs') or []),
                  'claimant_action':'在官方来源核对具体条文或案例原件、行为时版本、有效性及类案争点；依法向有权机关提出有利主张',
                  'real_external_retrieval':'NOT_EXECUTED_BY_THIS_CATALOG',
                  'state_action_or_case_similarity_established':False}
            plans.append(plan);by_action[aid].add(rid)
            groupings.append({'action_id':aid,'provider_id':pid,'source_group':family})
            # Discovery evidence can be attached only to EXISTING event paths.
            for dids in actual_paths.values():
                for lid in dids:
                    route=paths[lid]
                    route.setdefault('official_provider_review_ids',[]).append(rid)
                    for stage in STAGES:
                        route.setdefault('trace',{}).setdefault(stage,{}).setdefault('official_provider_review_ids',[]).append(rid)
    for row in registry['official_case_examples']:
        status='OFFICIAL_CASE_METADATA_REGISTERED_ORIGINAL_NOT_INGESTED'
        # A deactivated guiding case cannot be used as a live reference even
        # if law/case text was previously cached.
        case_research.append({**deepcopy(row),'status':status,
            'authority_rank':'CASE_GUIDANCE_NOT_ENACTED_LAW',
            'original_case_full_text_verified':False,
            'case_fact_similarity_verified':False,
            'event_links':sorted({x['action_id'] for x in plans if x['provider_id']==row['provider_id']})})
    report={'status':'OFFICIAL_PROVIDER_DIRECTORY_AND_GUIDANCE_LINKED_ORIGINALS_PENDING',
      'provider_count':len(providers),'registered_sources':deepcopy(providers),
      'joint_issuance_policy':deepcopy(registry['joint_issuance_policy']),
      'institutional_research_group':deepcopy(registry['institutional_research_group']),
      'case_examples':case_research,
      'guidance_deactivations':deepcopy(registry['case_guidance_deactivations']),
      'per_event_provider_research':plans,'per_action_source_families':groupings,
      'no_new_liability_ledger':True,'full_law_or_case_corpus_ingested':False}
    result['official_source_provider_network']=report
    result['legal_authority_universe']['official_source_provider_count']=len(providers)
    result['strategy_six_questions']['official_source_provider_network']=deepcopy(report)
    result['strategy_six_questions']['official_source_legal_research_requests']=deepcopy(plans)
    for act in result['origin_master_action_ledger']['actions']:
        act['official_provider_review_ids']=sorted(by_action[act['action_id']])
    result['strategy_six_questions']['origin_master_action_ledger']=deepcopy(result['origin_master_action_ledger'])
    if result.get('preissue_choice_conduction'):
        result['preissue_choice_conduction']['origin_master_action_ledger']=deepcopy(result['origin_master_action_ledger'])
    for duty in result.get('role_duty_obligation_audit',{}).get('duty_ledger') or []:
        duty['official_provider_review_ids']=sorted({x['provider_review_id'] for x in plans if
            x['action_id'] in set(map(str,duty.get('actual_event_ids') or [])) and
            _canon(duty.get('actor_id')) in {_canon(p) for p in x['actor_ids']}})
    for fb in result.get('role_sanction_feedback',{}).get('actions') or []:
        fb['official_provider_review_ids']=sorted(by_action[str(fb['action_id'])])
    if result.get('role_sanction_feedback'):
        result['strategy_six_questions']['role_sanction_feedback']=deepcopy(result['role_sanction_feedback'])
    return report


def _verify_official_provider_case_conduction(result):
    report=result.get('official_source_provider_network');live=load_registry()
    if not report or report.get('registered_sources')!=live['official_source_providers']:
        raise AssertionError('official provider baseline dropped or mutated')
    if report.get('joint_issuance_policy')!=live['joint_issuance_policy']:
        raise AssertionError('issuer-specific joint-issuance provenance disappeared')
    if report.get('institutional_research_group')!=live.get('institutional_research_group'):
        raise AssertionError('two highs four ministries State Council research grouping lost')
    if report.get('guidance_deactivations')!=live['case_guidance_deactivations']:
        raise AssertionError('guiding case effect withdrawal disappeared')
    if len(report.get('case_examples') or [])!=len(live['official_case_examples']):
        raise AssertionError('guiding cases missing from official source layer')
    strategy=result['strategy_six_questions']
    if strategy.get('official_source_provider_network')!=report or strategy.get('official_source_legal_research_requests')!=report['per_event_provider_research']:
        raise AssertionError('official issuer or guiding cases lost before claimant strategy')
    actions={x['action_id']:x for x in result['origin_master_action_ledger']['actions']}
    route_map={x['path_id']:x for x in result['responsibility_ledger']}
    try:
        checker=_validator_for('official_provider_research')
    except ImportError:checker=None
    byact=defaultdict(set);requests=report['per_event_provider_research']
    if len({p['provider_review_id'] for p in requests})!=len(requests):
        raise AssertionError('duplicated official source request')
    for item in requests:
        if checker is not None:checker.validate(item)
        aid=item['action_id'];rid=item['provider_review_id'];byact[aid].add(rid)
        if aid not in actions:raise AssertionError('official source reference detached from actual human conduct')
        exact={d:sorted(p['path_id'] for p in route_map.values() if p['event_id']==aid and p['domain']==d) for d in DOMAINS}
        if item['event_liability_paths_by_domain']!=exact:
            raise AssertionError('official publisher catalog misattributes unrelated event liability')
        if item['case_guidance_is_not_statute']!=(item['research_family']=='CASE_GUIDANCE'):
            raise AssertionError('guiding case silently upgraded into statute')
        for pid in [x for group in exact.values() for x in group]:
            route=route_map[pid]
            if rid not in route.get('official_provider_review_ids',[]):
                raise AssertionError('official source lost at canonical liability route')
            for stage in STAGES:
                if rid not in route['trace'][stage].get('official_provider_review_ids',[]):
                    raise AssertionError('official source lost in '+stage)
    council_by_action={row['action_id'] for row in requests if row['provider_id']=='STATE_COUNCIL'}
    if council_by_action!=set(actions):
        raise AssertionError('State Council official source failed to reach a human action')
    for aid,action in actions.items():
        if set(action.get('official_provider_review_ids') or [])!=byact[aid]:
            raise AssertionError('official source reversed original-event index removed')
    for row in result.get('role_duty_obligation_audit',{}).get('duty_ledger') or []:
        expected={p['provider_review_id'] for p in requests if p['action_id'] in set(map(str,row.get('actual_event_ids') or [])) and _canon(row.get('actor_id')) in {_canon(x) for x in p['actor_ids']}}
        if set(row.get('official_provider_review_ids') or [])!=expected:
            raise AssertionError('official source dropped from legacy actor duty receiver')
    for fb in result.get('role_sanction_feedback',{}).get('actions') or []:
        if set(fb.get('official_provider_review_ids') or [])!=byact[str(fb['action_id'])]:
            raise AssertionError('official source dropped from old sanction feedback receiver')


def fetch_official_provider_page(provider_id,*,document_url=None,transport=None):
    """Execute bounded official HTML original read, never conflate portal with a law.

    Public GET only. Index pages return source-original fingerprint but never
    a verified statutory provision or precedent applicability conclusion.
    """
    registry=load_registry();provider=next((p for p in _official_provider_registry(registry) if p['provider_id']==provider_id),None)
    if provider is None:raise ValueError('unregistered official law authority')
    url=document_url or provider['verified_entry_url'];parsed=_official_url(url)
    registered=_urlparse.urlsplit(provider['verified_entry_url'])
    if parsed.hostname!=registered.hostname:
        raise ValueError('specific official issuer does not match registered source host')
    raw=_official_http(url,transport=transport)
    decoded=_official_html_content(raw)
    if '<html' not in decoded.lower() and '<body' not in decoded.lower():
        raise ValueError('official source was not directly readable HTML; PDF/XML requires its specific adapter')
    parser=_OfficialHTMLText();parser.feed(decoded)
    body=' '.join(x.strip() for x in parser.text if x.strip())
    if len(body)<12:raise ValueError('official page text empty or blocked by client side/login')
    return {'provider_id':provider_id,'official_record_url':url,
      'raw_sha256':_hashlib.sha256(raw).hexdigest(),
      'extracted_sha256':_hashlib.sha256(body.encode('utf-8')).hexdigest(),
      'extract_preview':body[:450],
      'retrieved_at':_datetime.now(_timezone.utc).isoformat(),
      'raw_size_bytes':len(raw),
      'status':'SOURCE_WEBPAGE_FETCHED_NOT_AUTOMATICALLY_LEGAL_TEXT_OR_GUIDING_CASE',
      'case_or_law_effect_ascertained':False,
      'case_full_text_verified':False}


def guidance_case_effect(case_number:str, *, as_of_date:str):
    """Authority, reference effectiveness, not a criminal or merits finding."""
    registry=load_registry()
    if not _re.fullmatch(r'\d{4}-\d{2}-\d{2}',str(as_of_date)):
        return {'status':'DATE_OF_INTENDED_USE_REQUIRED','case_number':case_number}
    # A deactivated case remains in history, but cannot be represented as an
    # active case-guidance authority as of the specified decision/use date.
    for row in registry['case_guidance_deactivations']:
        if case_number in row['case_nos'] and as_of_date>=row['not_to_refer_from']:
            return {'status':'NO_LONGER_REFERABLE_AS_OF_DATE','case_number':case_number,
                'source':row['official_url'],'not_to_refer_from':row['not_to_refer_from']}
    return {'status':'REFERENCE_EFFECT_REQUIRES_CURRENT_OFFICIAL_STATUS_VERIFICATION',
        'case_number':case_number,'not_equivalent_to_enacted_statute':True}


def fetch_guidance_case_original(case_key:str,*,as_of_date:str,transport=None):
    """Fetch actual official case record or identify that only an index was read."""
    registry=load_registry()
    row=next((r for r in registry['official_case_examples'] if r['case_key']==case_key),None)
    if row is None:raise ValueError('unregistered guiding case key')
    provider=next(p for p in _official_provider_registry(registry) if p['provider_id']==row['provider_id'])
    host=_urlparse.urlsplit(row['official_url']).hostname
    if host!=_urlparse.urlsplit(provider['verified_entry_url']).hostname:
        raise ValueError('guiding case document host not its official publisher')
    fetched=fetch_official_provider_page(provider['provider_id'],document_url=row['official_url'],transport=transport)
    content=fetched['extract_preview']
    # A stable public listing can establish case number/title, not a complete
    # precedent, let alone the facts of a different pending case.
    number_seen=row['case_no'] in content or row['case_no'].replace('指导性案例','指导性案例 ') in content
    title_seen=row['title'] in content
    detail_page=row['official_url']!=provider['verified_entry_url']
    complete=number_seen and title_seen and detail_page
    state=guidance_case_effect(row['case_no'],as_of_date=as_of_date)
    return {**fetched,'case_key':case_key,'case_no':row['case_no'],
       'title':row['title'],'reference_effect':state,
       'case_full_text_verified':False,  # A 450-char excerpt never proves full-case completeness.
       'case_fact_similarity_verified':False,
       'status':'OFFICIAL_CASE_PAGE_READ_UNVERIFIED_COMPLETENESS' if complete else 'OFFICIAL_CASE_INDEX_OR_PARTIAL_TEXT_ONLY',
       'not_a_substitute_for_statute':True}


def verify_context_projection(case,result,session=None):
    session=session or _machine.session_for_case(case);seen=set()
    for row in result['legal_authority_universe']['per_event_element_proof_matrix']:
        for p in row['verbatim_original_passages']+row['unassigned_source_document_leads']:
            hits=p.get('context_hits')
            if not hits:raise AssertionError('SOURCE_CONTEXT_HIT_MISSING')
            for c in hits:
                # No reliance on a supplied digest: check exact source identity, coordinates, role and full context reference.
                marker=_machine.sha_value(c)
                if marker not in seen:
                    if not session.verify_capsule(c):raise AssertionError('SOURCE_CONTEXT_CAPSULE_CHANGED')
                    seen.add(marker)
                if p['document_id']!=c['doc_id'] or p['source_root']!=c['source_root']:
                    raise AssertionError('SOURCE_CONTEXT_DOCUMENT_MISATTRIBUTION')
                if 'verbatim_excerpt' in p or 'original_excerpt' in p:
                    spans=c['containing_paragraph_refs'];f=session.fields[(c['doc_id'],c['field_id'])][1]
                    expect=f['exact_supplied_text'][min(x['start'] for x in spans):max(x['end'] for x in spans)]
                    if p.get('verbatim_excerpt',p.get('original_excerpt'))!=expect:
                        raise AssertionError('SOURCE_CONTEXT_PARAGRAPH_TRUNCATED')
    return True
