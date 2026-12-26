from __future__ import annotations
from collections import defaultdict, deque
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import re

REGISTRY=json.loads((Path(__file__).resolve().parents[1]/'rules/docket_procedure_registry.json').read_text(encoding='utf8'))
CODES=REGISTRY['codes']
_COURT=r'(?:最高法|[\u3400-\u9fff])(?:[0-9]{4}|[0-9]{2})?'
_TYPE=r'(?:'+'|'.join(map(re.escape,sorted(CODES,key=lambda x:(-len(x),x))))+r')'
DOCKET_RE=re.compile(r'[（(][0-9]{4}[）)]'+_COURT+_TYPE+r'[0-9]+号')
_SHAPE=re.compile(r'[（(][ \t\u3000]*(?P<year>[0-9]{4})[ \t\u3000]*[）)][ \t\u3000]*(?P<court>'+_COURT+r')[ \t\u3000]*(?P<type>[\u3400-\u9fff](?:[ \t\u3000]*[\u3400-\u9fff]){0,6})[ \t\u3000]*(?P<number>[0-9]+)[ \t\u3000]*号')
_COURT_PREFIXES=set('京津冀晋内辽吉黑沪苏浙皖闽赣鲁豫鄂湘粤桂琼渝川贵云藏陕甘青宁新军兵')
_CASE_FIELDS={'case_id','docket_number','case_number','case_no','parent_case_id','review_case_id','retrial_case_id','prior_case_id','noticed_case_id','receiving_case_id'}
_ACTOR_BUCKETS=('actors','participants','parties','plaintiffs','defendants','agents','plaintiff','defendant','claimants','respondents','organizations','related_organizations','institutions','officials','judges','lawyers','representatives','witnesses','experts','interpreters','judicial_staff','third_parties')
_PROFILES={
    'legal_subject_nature':('legal_subject_nature','subject_nature','subject_type','person_type','entity_type'),
    'procedural_identity':('procedural_identity','party_role','role','capacity'),
    'nationality':('nationality','citizenship','country_of_citizenship'),
    'political_affiliation':('political_affiliation','political_status','party_membership'),
    'organization_legal_form':('organization_legal_form','legal_form','registration_type'),
    'organization_ownership':('organization_ownership','ownership_type','ownership'),
    'enterprise_size_class':('enterprise_size_class','enterprise_size','size_class'),
    'statutory_office':('statutory_office','position','job_title','occupation'),
    'organization_role':('organization_role','institution','organization','employer'),
    'office_term':('office_term','tenure'),
    'statutory_authority':('statutory_authority','authority','power'),
    'delegated_authority':('delegated_authority','agency_authorization','mandate'),
    'registered_capital':('registered_capital',),
    'documented_assets':('documented_assets','asset_balance'),
    'documented_financial_resources':('documented_financial_resources','verified_funding','turnover'),
    'documented_negotiation_mandate':('documented_negotiation_mandate','negotiation_authorization'),
}
_EXPLICIT_ONLY={'nationality','political_affiliation','organization_legal_form','organization_ownership','enterprise_size_class',
                'statutory_authority','delegated_authority','registered_capital','documented_assets','documented_financial_resources','documented_negotiation_mandate'}
_RESOURCE_FIELDS={'registered_capital','documented_assets','documented_financial_resources','documented_negotiation_mandate'}
_ROLE_HEADING=re.compile(r'(?m)^[ \t]*(原告|被告人|被告|上诉人|被上诉人|再审申请人|被申请人|赔偿请求人|赔偿义务机关|申诉人|被申诉人|申请执行人|被执行人|自诉人|第三人|申请人|复议申请人|被复议人)(?:[（(][^）)\r\n]{1,20}[）)])?[：:]\s*([^，,。；;\r\n]{1,80})')

def parse_docket(raw):
    m=_SHAPE.fullmatch(raw) if isinstance(raw,str) else None
    if not m:return None
    g=m.groupdict(); year=int(g['year']); code=re.sub(r'\s+','',g['type']); court=g['court']; number=g['number']
    row=CODES.get(code); status='STANDARD_TYPE_CANDIDATE'
    if (raw.startswith('(') and '）' in raw) or (raw.startswith('（') and ')' in raw):status='MALFORMED_BRACKET_PAIR'
    elif not (1900<=year<=2999) or int(number)==0:status='MALFORMED_YEAR_OR_ORDINAL'
    elif year<2016:status='HISTORICAL_NUMBER_REVERIFY'
    elif row is None:status='UNKNOWN_EXACT_TYPE_NO_ROUTE'
    elif year<int(row['effective_from'][:4]):status='TYPE_NOT_IN_EFFECT_IN_NUMBER_YEAR'
    elif row.get('effective_to_new_filing') and year>int(row['effective_to_new_filing'][:4]):status='HISTORIC_CODE_DATE_CONFLICT_REVIEW'
    elif (year==int(row['effective_from'][:4]) and row['effective_from'][5:]!='01-01') or (row.get('effective_to_new_filing') and year==int(row['effective_to_new_filing'][:4])):
        status='CODE_VERSION_BOUNDARY_NEEDS_ACTUAL_DATE'
    elif re.search(r'\s',raw):status='OCR_SPACING_REVIEW'
    if court=='最高法':level='SUPREME_COURT_CODE_CANDIDATE'
    elif court[0] not in _COURT_PREFIXES or court.startswith('最高法'):level='COURT_CODE_NOT_VERIFIED'
    else:level={0:'HIGH_COURT_CODE_CANDIDATE',2:'INTERMEDIATE_COURT_CODE_CANDIDATE',4:'BASIC_COURT_CODE_CANDIDATE'}.get(len(court)-1,'COURT_CODE_NOT_VERIFIED')
    allowed=status in ('STANDARD_TYPE_CANDIDATE','CODE_VERSION_BOUNDARY_NEEDS_ACTUAL_DATE','OCR_SPACING_REVIEW')
    return {'raw':raw,'normalized_docket':f"（{g['year']}）{court}{code}{number}号",'filing_year':year,
        'court_code':court,'type_code':code,'serial_text':number,'serial_number':int(number),
        'court_level_candidate':level,'court_identity_or_jurisdiction_proved':False,'type_status':status,
        'type_stage_candidate':row['stage'] if row and allowed else None,
        'type_family':row['family'] if row and allowed else None,'type_code_source_id':row['source'] if row else None,
        'type_effective_from':row['effective_from'] if row else None,
        'leading_zero_serial_review':number.startswith('0'),'actual_case_stage_proved':False,
        'current_procedure_or_case_status_verified':False,'legal_effect_or_case_relationship_inferred':False}

def normalize_case_fields(record):
    """Normalize only complete, standard structured references on a working copy."""
    aliases=[]
    def visit(x,path):
        if isinstance(x,list):
            for i,q in enumerate(x):
                visit(q,f'{path}[{i}]')
        elif isinstance(x,dict):
            for field,value in x.items():
                here=f'{path}.{field}'
                if field in _CASE_FIELDS and isinstance(value,str) and value.startswith('('):
                    d=parse_docket(value)
                    if d and d['type_status']=='STANDARD_TYPE_CANDIDATE':
                        x[field]=d['normalized_docket']
                        aliases.append({'input_path':here,'raw':value,'normalized_docket':x[field]})
                elif isinstance(value,(list,dict)):
                    visit(value,here)
    visit(record,'root')
    return aliases


def title_docket(title):
    parsed=[parse_docket(m.group()) for m in _SHAPE.finditer(str(title or ''))]
    known=[x for x in parsed if x and x['type_status']=='STANDARD_TYPE_CANDIDATE']
    return known[0]['normalized_docket'] if known and len({x['normalized_docket'] for x in parsed if x})==1 else None

def legacy_stage(case_id):
    d=parse_docket(str(case_id or ''))
    return CODES.get(d['type_code'],{}).get('legacy_stage','UNDETERMINED_INSTANCE') if d and d['type_status']=='STANDARD_TYPE_CANDIDATE' else 'UNDETERMINED_INSTANCE'

def _paths(node,edges,backward=False):
    out={node:0}; queue=deque([node]); adj=defaultdict(list)
    for e in edges:
        a,b=(e['to'],e['from']) if backward else (e['from'],e['to'])
        adj[a].append(b)
    while queue:
        a=queue.popleft()
        for b in adj[a]:
            if b not in out:out[b]=out[a]+1;queue.append(b)
    return out

def _route_map(d):
    family=d['type_family']; code=d['type_code']
    rule=REGISTRY['families'].get(family,{})
    members={x:v['stage'] for x,v in CODES.items() if family and v['family']==family}
    nodes={**members,**rule.get('virtual_nodes',{})}
    edges=[{**deepcopy(e),'status':'CONDITIONAL_PATH_NOT_ESTABLISHED','case_link_verified':False,'eligibility_verified':False} for e in rule.get('edges',[])]
    law_ids=['constitution','number']+([d['type_code_source_id']] if d['type_code_source_id'] else [])+rule.get('authority_source_ids',[])
    law_ids=list(dict.fromkeys(law_ids))
    return {'current_code_stage_candidate':code if family else None,'current_stage_is_case_type_hint_only':True,
        'nodes':[{'id':k,'label':v,'node_kind':'TYPE_CODE' if k in members else 'CONDITIONAL_PROCESS_OR_OUTCOME','actual_occurrence_proved':False} for k,v in nodes.items()],
        'edges':edges,'next_conditional_edges':[e for e in edges if e['from']==code],
        'preceding_conditional_edges':[e for e in edges if e['to']==code],
        'forward_min_hops_if_conditions_met':_paths(code,edges) if family else {},
        'reverse_min_hops_if_conditions_met':_paths(code,edges,True) if family else {},
        'distance_definition':'Minimum conditional graph transitions, not calendar time or actual procedural history; absent node is not a legal exclusion.',
        'calendar_elapsed_or_deadline_computed_from_case_number':False,
        'coverage_status':'CHECKED_CONDITIONAL_PROCEDURE_GRAPH' if edges else ('OFFICIAL_TYPE_FAMILY_ONLY_LEGAL_TRANSITIONS_REQUIRE_REVIEW' if family else 'UNKNOWN_OR_HISTORICAL_TYPE_REVIEW'),
        'law_source_ids':law_ids,'official_case_reference_source_ids':rule.get('official_case_source_ids',[]),
        'constitutional_law_source_tree':{'root':'constitution','code_standard':['number',d['type_code_source_id']] if d['type_code_source_id'] else ['number'],
            'statutes_and_interpretations':rule.get('authority_source_ids',[]),'original_applicable_version_required':True,'actual_substantive_issue_not_inferred_from_code':True},
        'case_library_lookup':{'entry_url':REGISTRY['sources']['case_library']['url'],
            'query_fields':{'case_number':d['normalized_docket'],'case_type_code':code,'court_code':d['court_code'],
                'court_level_candidate':d['court_level_candidate'],'case_family':family,'procedural_stage_candidate':d['type_stage_candidate'],
                'actual_cause_of_action':None,'dispositive_issue':None,'law_version_at_act':None,'decision_type':None,'verified_decisive_facts':None},
            'status':'QUERY_PLAN_ONLY_NOT_EXECUTED','database_connection_verified':False,'matched_cases':[]}}

def _list(v):
    return v if isinstance(v,list) else ([v] if v is not None else [])

def _walk(value,path,skip=()):
    if isinstance(value,dict):
        for k,v in value.items():
            if k not in skip:yield from _walk(v,path+'.'+str(k),skip)
    elif isinstance(value,list):
        for i,v in enumerate(value):yield from _walk(v,f'{path}[{i}]',skip)
    elif isinstance(value,str):yield path,value

def docket_map(case,documents,material_keys):
    occurrences=[]; malformed=[]; grouped={}
    quality={'STANDARD_TYPE_CANDIDATE':0,'OCR_SPACING_REVIEW':1,'CODE_VERSION_BOUNDARY_NEEDS_ACTUAL_DATE':2}
    def priority(item):
        return (quality.get(item['type_status'],3),item['type_status'],item['raw'])
    def record(path,text,doc=None):
        key=path.rsplit('.',1)[-1]; found=list(_SHAPE.finditer(text))
        for m in found:
            d=parse_docket(m.group())
            if not d:continue
            oc={'input_path':path,'start':m.start(),'end':m.end(),'raw':m.group(),
                'source_doc_id':str(doc['doc_id']) if doc else None,
                'source_root':str(doc.get('source_root') or doc['doc_id']) if doc else None,
                'type_status':d['type_status'],
                'mention_kind':'BODY_REFERENCE_ONLY' if key in ('body','text','extracted_text','ocr_text','transcript','content') and doc else
                    ('STRUCTURED_IDENTIFIER_CANDIDATE' if key in _CASE_FIELDS else 'TEXT_REFERENCE_ONLY'),
                'own_docket_or_cross_case_relation_proved':False}
            canonical=d['normalized_docket']; rec=grouped.get(canonical)
            if rec is None:
                rec={'parsed':d,'procedure_map':_route_map(d),'occurrences':[]};grouped[canonical]=rec
            elif priority(d)<priority(rec['parsed']):
                # A prior OCR/malformed mention cannot mask an exact identifier.
                rec.update(parsed=d,procedure_map=_route_map(d))
            rec['occurrences'].append(oc);occurrences.append({'normalized_docket':canonical,**oc})
        if not found and key in _CASE_FIELDS and text.strip():
            malformed.append({'input_path':path,'supplied_value':text,'status':'NO_COMPLETE_CURRENT_STANDARD_DOCKET_PARSED'})
    for path,text in _walk(case,'root',material_keys):
        record(path,text)
    for doc in documents:
        base=doc.get('original_intake_path') or ('registered_documents.'+str(doc['doc_id']))
        for key in ('case_id','docket_number','case_number','title','file_name','doc_type','body'):
            if isinstance(doc.get(key),str):record(base+'.'+key,doc[key],doc)
    return {'type_registry_version':REGISTRY['version'],'official_types_registered':len(CODES),'source_registry':deepcopy(REGISTRY['sources']),
        'code_registry_scope':REGISTRY['code_scope'],'law_scope':REGISTRY['law_scope'],
        'dockets':list(grouped.values()),'occurrences':occurrences,'unparsed_structured_identifiers':malformed,
        'actual_case_links_created':0,'no_facts_or_new_actions_created':True}

def explicit_profile_statement(body,start,end,actor,value,field):
    """Require a local assertion. A supplied shorter span cannot erase a qualifier."""
    span=body[start:end]
    if not actor or not isinstance(value,str) or not value or span.count(actor)!=1:
        return False
    left=span.index(actor)+len(actor)
    pos=span.find(value,left)
    if pos<0:return False
    before=body[:start+left-len(actor)]
    after=body[start+pos+len(value):]
    prefix=re.split(r'[。！？；\n]',before)[-1]
    suffix=re.split(r'[。！？；\n]',after)[0]
    if re.search(r'(?:假设|如果|倘若|是否|据称|否认|转述|尚待核实|未证实)[^，,]{0,25}$',prefix):
        return False
    between=re.sub(r'\s+','',span[left:pos])
    if re.search(r'[。！？；]|不是|并非|不属于|可能|疑似|尚未|曾任|不再|否认|是否|据称|假设|如果',between):
        return False
    if re.search(r'^\s*[，,：:、]?\s*(?:该)?(?:身份|资格|党籍|信息|情况|岗位|一事|说法)?(?:仍|尚|还)?(?:有待|待|未|不明|不详|存疑|未知|不实|有争议|无法|需核|尚待)',suffix):
        return False
    if field=='political_affiliation':
        from documentary_source_conduction import _inside_quote
        if _inside_quote(body,start+left-len(actor)):return False
        # No inferred affiliation from a second person's words, family or office.
        return bool(re.fullmatch(r'[，,：:]?(?:政治面貌|政治身份|党籍(?:资料)?|党员身份|身份)?(?:登记|记载|注明|显示|明确)?(?:为|是|系|属于|[：:])?',between)
                    and re.match(r'^\s*(?:$|[，,。；;！？、\n）)])',after))
    return not re.search(r'(?:非|无|未|不担任)$',between)


def _profiles_input(case,documents):
    fields=defaultdict(list); unanchored=defaultdict(set); actor_names=defaultdict(set); pending=[]; doc_by_id={str(d['doc_id']):d for d in documents}
    family=case.get('case_family') or {}
    groups=[('',case,'root')]+[(str(c.get('case_id') or ''),c,f'case_family.cases[{i}]') for i,c in enumerate(family.get('cases') or []) if isinstance(c,dict)]
    for cid,group,path in groups:
        for bucket in _ACTOR_BUCKETS:
            data=group.get(bucket) or []
            rows=[(str(k),v) for k,v in data.items() if isinstance(v,dict)] if isinstance(data,dict) else [(str(i),v) for i,v in enumerate(_list(data)) if isinstance(v,dict)]
            for key,row in rows:
                actor=str(row.get('actor_id') or row.get('id') or row.get('person_id') or (key if isinstance(data,dict) else ''))
                if not actor:continue
                actor_names[(cid,actor)].update(str(row[k]) for k in ('name','full_name','legal_name') if isinstance(row.get(k),str) and row[k].strip())
                for field,aliases in _PROFILES.items():
                    for alias in aliases:
                        v=row.get(alias)
                        if not isinstance(v,(str,int,float)) or isinstance(v,bool) or not str(v).strip():continue
                        if field in _EXPLICIT_ONLY:
                            unanchored[(cid,actor)].add(field);continue
                        fields[(cid,actor)].append({'field':field,'value':v,'status':'DECLARED_UNVERIFIED',
                           'input_path':f'{path}.{bucket}[{key}].{alias}','source_ref':row.get('source_ref'),'source_span_verified':False})
    for cid,group,path in groups:
        for i,r in enumerate(_list(group.get('actor_profile_evidence'))):
            if not isinstance(r,dict):continue
            actor=str(r.get('actor_id') or ''); requested_case=str(r.get('case_id') or cid); group_case=str(group.get('case_id') or cid)
            localcase=cid if requested_case in ('',group_case,cid) else requested_case; field=r.get('field')
            if not actor or field not in _PROFILES:continue
            doc=doc_by_id.get(str(r.get('doc_id') or '')); v=r.get('value'); start=r.get('start'); end=r.get('end'); exact=r.get('exact')
            body=doc.get('body','') if doc else ''
            explicit_case=str(doc.get('case_id') or doc.get('docket_number') or '') if doc else ''
            intended_case=requested_case or group_case
            case_link=bool(doc and ((intended_case and explicit_case==intended_case) or (not intended_case and not explicit_case)))
            anchor=r.get('actor_anchor'); names=actor_names[(localcase,actor)]
            actor_link=bool(isinstance(anchor,str) and anchor and anchor in names and isinstance(exact,str) and anchor in exact
                        and sum(anchor in aliases for (scope,_),aliases in actor_names.items() if scope==localcase)==1)
            source_ok=bool(case_link and actor_link and isinstance(v,(str,int,float)) and not isinstance(v,bool) and str(v).strip()
                        and type(start) is int and type(end) is int and 0<=start<end<=len(body)
                        and isinstance(exact,str) and body[start:end]==exact and str(v) in exact)
            if source_ok and field in ('political_affiliation','statutory_office','organization_role','procedural_identity'):
                source_ok=explicit_profile_statement(body,start,end,anchor,v,field)
                if source_ok:
                    source_ok=not any(other in exact for (scope,aid),labels in actor_names.items()
                        if scope==localcase and aid!=actor for other in labels if other not in anchor)
            lawful_ok=bool((field not in _EXPLICIT_ONLY) or (r.get('lawful_source_basis') and r.get('legal_relevance')))
            resource_ok=bool(field not in _RESOURCE_FIELDS or (r.get('observed_at') and r.get('resource_kind') in ('registered_capital','documented_asset_value','audited_assets','bank_balance','documented_turnover','funding_commitment','written_mandate')))
            if field in _RESOURCE_FIELDS-{'documented_negotiation_mandate'}:
                resource_ok=bool(resource_ok and r.get('unit') and isinstance(exact,str) and str(r['unit']) in exact and re.search(r'[0-9一二三四五六七八九十百千万亿]',str(v)))
            if not(source_ok and lawful_ok and resource_ok):
                unanchored[(localcase,actor)].add(field)
                pending.append({'case_id':localcase,'actor_id':actor,'field':field,'input_path':f'{path}.actor_profile_evidence[{i}]',
                  'source_ref':str(r.get('doc_id') or ''),'status':'SOURCE_OR_RELEVANCE_NOT_ESTABLISHED','value_not_promoted':True})
                continue
            fields[(localcase,actor)].append({'field':field,'value':v,'status':'SOURCE_ANCHORED_REPORTED_NOT_ADJUDICATED',
                'doc_id':str(doc['doc_id']),'source_root':str(doc.get('source_root') or doc['doc_id']),
                'start':start,'end':end,'exact_sha256':hashlib.sha256(exact.encode('utf8')).hexdigest(),
                'value_offset':[exact.find(str(v)),exact.find(str(v))+len(str(v))],
                'input_path':f'{path}.actor_profile_evidence[{i}]','source_span_verified':True,
                'observed_at':r.get('observed_at'),'resource_kind':r.get('resource_kind'),'unit':r.get('unit'),'actor_anchor':anchor,
                'lawful_source_basis_declared':r.get('lawful_source_basis'),'legal_relevance_declared':r.get('legal_relevance'),
                'source_authenticity_or_legal_truth_verified':False})
    headings=[]
    for doc in documents:
        body=str(doc.get('body') or '')
        for m in _ROLE_HEADING.finditer(body):
            start,end=m.span(2); value=m.group(2).strip()
            if not value:continue
            headings.append({'role_candidate':m.group(1),'named_subject_excerpt':value,
                'doc_id':str(doc['doc_id']),'source_root':str(doc.get('source_root') or doc['doc_id']),
                'document_case_id_candidate':doc.get('case_id') or doc.get('docket_number') or title_docket(doc.get('title')),
                'start':start,'end':end,'source_span_verified':body[start:end]==m.group(2),
                'actor_identity_or_side_verified':False,'status':'UNBOUND_HEADLINE_SOURCE_CANDIDATE'})
    keys=set(fields)|set(unanchored)
    return {'local_observations':[{'case_id':cid,'local_actor_id':actor,'observations':fields[(cid,actor)],
                    'unanchored_field_names':sorted(unanchored[(cid,actor)])} for cid,actor in sorted(keys)],
            'unbound_party_heading_candidates':headings,'source_gaps':pending,'no_new_actor_created':True}

def preflight(case,documents,material_keys):
    docket=docket_map(case,documents,material_keys)
    subjects=_profiles_input(case,documents)
    return {'execution_order':['register_all_materials','extract_exact_docket_types','derive_conditional_procedure_maps',
        'prepare_source_bound_subject_fields','existing_canonical_actor_and_action_core','bind_subject_fields_to_existing_actor_ids'],
        'docket_procedure_intake':docket,'subject_source_intake':subjects}

def bind_subject_profiles(intake,participant_root):
    local={(x['case_id'],x['local_actor_id']):x for x in intake['local_observations']}
    profiles=[]; bound=set()
    for actor in participant_root.get('participants') or []:
        keys={(str(x.get('case_id') or ''),str(x.get('local_actor_id') or '')) for x in actor.get('case_roles') or []}
        observations=defaultdict(list); gaps=set()
        for key in sorted(keys):
            if key not in local:continue
            bound.add(key); row=local[key];gaps.update(row['unanchored_field_names'])
            for obs in row['observations']:observations[obs['field']].append(deepcopy(obs))
        field_rows={}
        for field in _PROFILES:
            items=observations[field]; anchored=[x for x in items if x['source_span_verified']]
            distinct={json.dumps(x['value'],ensure_ascii=False,sort_keys=True) for x in items}
            anchored_values={json.dumps(x['value'],ensure_ascii=False,sort_keys=True) for x in anchored}
            status=('CONFLICTING_SOURCE_REPORTS' if len(anchored_values)>1 else 'CONFLICTING_DECLARATIONS_OR_SOURCES' if len(distinct)>1 else
                'SOURCE_ANCHORED_REPORTED_NOT_ADJUDICATED' if anchored else
                'DECLARED_UNVERIFIED' if items else 'UNKNOWN_SOURCE_OR_RELEVANCE_MISSING' if field in gaps else 'UNKNOWN')
            field_rows[field]={'status':status,'observations':items,'unanchored_input_exists':field in gaps,'legal_fact_established':False}
        profiles.append({'actor_id':actor['actor_id'],'case_ids':deepcopy(actor.get('case_ids') or []),
            'case_roles':deepcopy(actor.get('case_roles') or []),'fields':field_rows,
            'economic_strength_inferred':False,'political_influence_inferred':False,'negotiation_capacity_inferred':False,
            'resource_and_political_status_do_not_determine_legal_merits':True})
    return {'actor_profiles':profiles,'unbound_local_observations':[deepcopy(v) for k,v in local.items() if k not in bound],
        'unbound_party_heading_candidates':deepcopy(intake['unbound_party_heading_candidates']),
        'source_gaps':deepcopy(intake['source_gaps']),'only_existing_canonical_actor_ids_used':True,
        'no_personality_or_sensitive_trait_inference':True,'no_strength_influence_or_risk_scores':True}

def terminal_navigation(docket_review,subject_review):
    return {'full_docket_map_field':'docket_procedure_intake','full_subject_review_field':'docket_subject_review',
        'dockets':[{'case_number':r['parsed']['normalized_docket'],'type_code':r['parsed']['type_code'],
                    'type_status':r['parsed']['type_status'],'current_stage_candidate':r['parsed']['type_stage_candidate'],
                    'next_conditional_nodes':[e['to'] for e in r['procedure_map']['next_conditional_edges']],
                    'graph_distance_candidates':r['procedure_map']['forward_min_hops_if_conditions_met']}
                   for r in docket_review['dockets']],
        'existing_actor_profiles_count':len(subject_review['actor_profiles']),'no_actual_stage_or_case_link_proved_by_number':True,
        'normal_legal_findings_and_three_domain_gates_unchanged':True}


def dynamic_models(result):
    """Counterfactual procedure navigation over the exact existing docket graph.

    Neither the initial node nor any bit assignment is evidence of a case event.
    One model per existing normalized docket; no model per repeated mention.
    """
    intake=result.get('docket_procedure_intake') or {}
    models=[]
    seen=set()
    for record in intake.get('dockets') or []:
        parsed=record['parsed']; graph=record['procedure_map']
        case_id=parsed['normalized_docket']
        if case_id in seen:continue
        seen.add(case_id)
        start=graph.get('current_code_stage_candidate')
        nodes={n['id']:n for n in graph.get('nodes') or []}
        if start not in nodes:continue
        # Preserve the full graph and all incoming edges, but simulate forward
        # transitions only; a predecessor mention isn't proof of actual history.
        edges=graph.get('edges') or []
        reachable={start}|set(graph.get('forward_min_hops_if_conditions_met') or {})
        reachable &= set(nodes)
        occurrences=deepcopy(record.get('occurrences') or [])
        docs=sorted({o['source_doc_id'] for o in occurrences if o.get('source_doc_id')})
        roots=sorted({o['source_root'] for o in occurrences if o.get('source_root')})
        dim=[]
        def position(n):return 'position:'+n
        for n in sorted(reachable):
            dim.append({'id':position(n),'label':nodes[n]['label'],
                'actor_ref':None,'initial':[int(n==start)],'source_refs':docs,
                'epistemic_state':'COUNTERFACTUAL_STAGE_HINT_NOT_ACTUAL_OCCURRENCE'})
        providers={'procedure_position':{'reads':[position(n) for n in sorted(reachable)],'depends_on':[]}}
        active_edges={}
        for i,e in enumerate(edges):
            if e['from'] not in reachable or e['to'] not in reachable:continue
            key='procedure_edge:'+str(i); guard='legal_condition:'+str(i)
            dim.append({'id':guard,'label':e['condition'],'actor_ref':None,
                'initial':[0,1],'source_refs':docs,
                'epistemic_state':'COUNTERFACTUAL_LEGAL_CONDITIONS_NOT_VERIFIED'})
            providers[key]={'reads':list(dict.fromkeys([position(e['from']),position(e['to']),guard])),
                            'depends_on':['procedure_position']}
            active_edges[key]={'index':i,'guard':guard,'edge':deepcopy(e),
                'authority_source_registry_records':{a:deepcopy(intake.get('source_registry',{}).get(a))
                    for a in e.get('authority_refs') or []}}
        models.append({'model_id':'docket_procedure:'+case_id,
            'scope':{'case_id':case_id,'candidate_stage':start,'procedure_role':'CONDITIONAL_DOCKET_GRAPH',
                     'stage_hint_only':True,'actual_occurrence_proved':False,'case_link_verified':False},
            'evidence_refs':docs,'source_roots':roots,'original_action_ids':[],'original_path_ids':[],
            'dimensions':dim,'providers':providers,'stage_dimensions':[position(n) for n in sorted(reachable)],
            'edges_by_provider':active_edges,'original_procedure_map':deepcopy(graph),
            'docket_occurrence_anchors':occurrences,'parsed_docket':deepcopy(parsed),
            'authority_source_registry_records':{a:deepcopy(intake.get('source_registry',{}).get(a))
                for a in graph.get('law_source_ids') or []},
            'no_actual_stage_or_actor_or_new_case_inferred':True,
            'condition_bits_do_not_supply_evidence':True})
    return models


def dynamic_calculate(model,provider_name,values,dependency_outputs):
    """Read only declared dimensions; present hypothetical transitions, not advice."""
    if provider_name=='procedure_position':
        positions=[n for n in model['stage_dimensions'] if values[n]==1]
        return {'options':[],'effects':[{'kind':'COUNTERFACTUAL_CURRENT_POSITION',
                    'position_dimensions':positions,'one_hot':len(positions)==1,
                    'actual_occurrence_proved':False}],
                'position_dimensions':positions,'one_hot':len(positions)==1,'actual_occurrence_proved':False}
    row=model['edges_by_provider'][provider_name]; e=row['edge']; guard=row['guard']
    source='position:'+e['from']; target='position:'+e['to']
    upstream=dependency_outputs.get('procedure_position') or {}
    current=(upstream.get('one_hot') is True and upstream.get('position_dimensions')==[source]
             and values[source]==1)
    permission=current and values[guard]==1
    effect={'kind':'COUNTERFACTUAL_PROCEDURE_EDGE','from':e['from'],'to':e['to'],
        'hypothetical_current_position':current,'hypothetical_all_edge_conditions':values[guard],
        'hypothetical_transition_available':permission,
        'condition':e['condition'],
        # The immutable model definition carries the full edge, authority
        # records and occurrence anchors once. State calculations point to it.
        'original_edge_ref':{'model_id':model['model_id'],'provider':provider_name,
                             'source_field':'definition.edges_by_provider'},
        'docket_occurrence_ref':'definition.docket_occurrence_anchors',
        'evidence_required':deepcopy(e.get('evidence_required') or []),
        'evidence_refs':deepcopy(model['evidence_refs']),
        'legal_version_at_act_required':True,'actual_occurrence_proved':False,
        'case_link_verified':False,'eligibility_verified':False,
        'no_external_action':True}
    options=[]
    if permission:
        options.append({'option_id':model['model_id']+':edge:'+str(row['index']),
            'actor_ref':None,'procedural_role':'CONDITIONAL_DOCKET_GRAPH',
            'conditions':{source:1,guard:1},
            'changes':{source:0,target:1} if source!=target else {source:1},
            'description':e['condition']+'；仅演算满足法律条件时的下一节点，不代表已发生或核定条件成立',
            'effect':deepcopy(effect),'no_external_action':True,'decision_owner':'USER'})
    return {'options':options,'effects':[effect],
            'actual_occurrence_proved':False,'condition_bits_do_not_supply_evidence':True}
