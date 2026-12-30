import json
import re
from collections import defaultdict
from copy import deepcopy
from datetime import date
from pathlib import Path
from docket_intake import parse_docket, title_docket
from machine_context_corpus import document_context

REGISTRY=json.loads((Path(__file__).resolve().parents[1]/'rules/dossier_archive_registry.json').read_text(encoding='utf8'))
RULES={r['item_code']:r for r in REGISTRY['procedural_material_rules']}
METHODS={'PARTY_SERVICE_RECEIPT':('送达','签收'),'PARTY_SUBMISSION':('提交','递交'),
         'COURT_FILE_INSPECTION':('阅卷','查阅卷宗'),'AUTHORIZED_COUNSEL_INSPECTION':('阅卷','查阅卷宗'),
         'COURT_PROVIDED_COPY':('卷宗复制','卷宗复印','卷宗副本','复制卷宗')}
VIEW_METHODS=set(METHODS)-{'PARTY_SERVICE_RECEIPT','PARTY_SUBMISSION'}
VOLUME={'MAIN':('正卷','诉讼卷正本'),'SUPPLEMENT':('副卷',),'OTHER':('其他卷','另卷'),'UNKNOWN':()}
AFFIRM=('授权','同意','准许','允许','许可','批准')
PENDING=re.compile(
    r'否认|转述|据称|假设|如果|是否|能否|尚待|待核|待审|待批|不明|不详|不确定|未明确|存疑|'
    r'未获|未经|尚未|未能|未予|不予|拒绝|并非|没有|不属于|不在授权范围|无证据|'
    r'(?:未|无|不|未曾|不曾|未取得|未得到|未实际|未被|申请|拟)(?:依法|正式|明确|书面|有效|实际|获得|予以|已)?'
    r'(?:授权|同意|准许|允许|许可|批准|阅卷|查阅|复制|复印|送达|签收|提交|递交|收到|全部|全卷)|'
    r'撤销|撤回|作废|失效|过期|待确认|未确认|无法确认|不能确认|未生效|未核实')
REVOCATION=re.compile(r'[,，]\s*(?:但|而)?(?:随后|之后|现已|后|现)?(?:该|本次|上述|此|原)?(?:授权|许可|批准|决定)?(?:后来|已经|依法|予以|到期|已|被|现|后|\s){0,8}(?:撤销|撤回|失效|作废|过期|尚待核实|待核实)')
CLAUSE_BREAK='，,。！？；;?!\n\r'
CLAUSE_END=re.compile('['+CLAUSE_BREAK+']')
COMPLETE=('全部正卷','全部授权范围','全部授权卷宗','全部正卷材料','全正卷','授权范围内全部','全卷查阅')
TRIGGERS={
 'CASE_ACCEPTED':('已立案','受理案件','已受理'),'SERVICE':('已送达','签收','送达记录'),
 'ANSWER_SUBMITTED':('已提交答辩','收到答辩'),'EVIDENCE_SUBMITTED':('收到证据','提交证据','证据收据'),
 'AGENT_APPEARED':('代理人出庭','委托代理人','委托诉讼代理人'),
 'HEARING':('举行庭审','开庭审理','庭审笔录','实际开庭','开庭时间'),
 'DECISION_MADE':('作出裁判','作出决定','判决如下','裁定如下','决定如下','已经作出'),
 'APPEAL_ACCEPTED':('受理上诉','二审已受理','上诉案件已立案'),
 'REVIEW_APPLICATION':('收到再审申请','收到申诉','监督申请','收到抗诉','已申请再审'),
 'INDICTMENT_SERVED':('已送达起诉书','签收起诉书','起诉书副本送达'),
 'DISCLOSURE_REQUEST':('申请阅卷','申请查阅','请求复制卷宗'),
 'EXCULPATORY_REQUEST':('调取无罪','调取罪轻','申请调取'),
 'ADMIN_DEFENSE_PERIOD':('收到起诉状副本','已送达起诉状副本'),
 'DAMAGE_DISPUTED':('损害争议','损害事实有争议','赔偿数额有争议'),
 'COMP_APPLICATION':('收到赔偿申请','赔偿申请已提交'),
 'COMMITTEE_APPLICATION':('收到委员会申请','申请赔偿委员会','赔偿委员会已受理'),
 'CROSS_EXAMINATION':('组织质证','举行质证','质证笔录'),
 'PRODUCTION_REQUEST':('要求提供证据','申请调取证据','调取证据通知'),
 'REVIEW_DECISION':('决定重新审理','驳回申诉','监督决定'),
 'EXECUTION_STARTED':('立案执行','启动执行','恢复执行'),
 'OBJECTION_FILED':('收到执行异议','收到执行复议','执行异议已提出'),
 'TERMINATION_OCCURRED':('终结本次执行程序','终本裁定'),
 'ARCHIVED':('已归档','归档完成','归档交接')}
EXCEPTIONS={'HEARING':('依法书面审理','未开庭审理','依法不开庭','书面审查'),
 'CROSS_EXAMINATION':('依法书面审查','无需组织质证','未组织质证'),
 'ANSWER_SUBMITTED':('未提交答辩','未收到答辩'),'AGENT_APPEARED':('无委托代理人','本人参加诉讼'),
 'DECISION_MADE':('尚未作出决定','尚未作出裁判'),'TERMINATION_OCCURRED':('执行中','未终本'),
 'ARCHIVED':('尚未归档','审理中')}
REPORTS={'OFFICIAL_REPORTED_NONEXISTENCE':('不存在','未形成','未制作'),
 'OUTSIDE_AUTHORIZED_SCOPE':('不在授权范围','不予查阅','依法不公开'),
 'STORED_OTHER_VOLUME_REPORTED':('另卷保存','副卷保存','另案保存','已移送'),
 'NOT_APPLICABLE_REPORTED':('不适用','依法无须','依法无需')}
def rows(x):
    return [r for r in x if isinstance(r,dict)] if isinstance(x,list) else []
def norm(v):
    q=parse_docket(str(v or ''))
    return q['normalized_docket'] if q and q['type_status']=='STANDARD_TYPE_CANDIDATE' else None
def owned(doc):
    explicit=[norm(doc.get(k)) for k in ('case_id','docket_number','case_number') if doc.get(k)]
    title=norm(title_docket(doc.get('title') or doc.get('file_name') or ''))
    values=set(explicit+([title] if title else []))
    return next(iter(values)) if len(values)==1 and None not in values else None
def thick(doc):
    return isinstance(doc.get('body'),str) and bool(doc['body'].strip())
def contains(t,words):
    return any(w in t for w in words)
def anchor(docs,cid,a,cues=(),token=()):
    if not isinstance(a,dict):return None
    did=str(a.get('doc_id') or '');d=docs.get(did); p=a.get('start');q=a.get('end');t=a.get('exact')
    if not d or owned(d)!=cid or not thick(d) or type(p)!=int or type(q)!=int or not isinstance(t,str) or not t.strip() or not(0<=p<q<=len(d['body'])) or d['body'][p:q]!=t:return None
    if (cues and not contains(t,cues)) or any(not x or str(x) not in t for x in token):return None
    ctx=document_context(d,p,q)
    if not ctx or a.get('text_sha256',ctx['field_sha256'])!=ctx['field_sha256'] or a.get('quote',t)!=t:return None
    if any(k in a and a[k]!=ctx[k] for k in ('source_root','field_id','field_sha256','sha256','context_sha256','exact_hit','utf8_byte_start','utf8_byte_end','original_page_numbers')):return None
    return {'doc_id':did,'start':p,'end':q,'exact':t,'source_root':ctx['source_root'],'text_sha256':ctx['field_sha256'],'source_span_matched':True,'source_authenticity_independently_verified':False,'context_source':ctx}
def iso(v):
    try:return date.fromisoformat(v).isoformat()
    except (TypeError,ValueError):return None
def anchored_date(docs,cid,r,key):
    v=iso(r.get(key));a=anchor(docs,cid,r.get(key+'_anchor'),token=(v,)) if v else None
    return (v,a) if a else (None,None)
def direct_source_role(a):
    return bool(a and (a.get('context_source') or {}).get('section') not in ('quoted','mixed','claims','defense','attachment','transcript','table_cell'))
def affirmative_record(docs,a,identifiers=()):
    if not a:return False
    body=docs[a['doc_id']]['body'];p,q=a['start'],a['end']
    for value in identifiers:
        if value.isascii() and not any(m.end()<=q for m in re.compile(r'(?<![A-Za-z0-9_-])'+re.escape(value)+r'(?![A-Za-z0-9_-])').finditer(body,p,q+1)):
            return False
    left=max(body.rfind(ch,0,p) for ch in CLAUSE_BREAK)+1
    end=CLAUSE_END.search(body,q)
    right=end.start() if end else len(body)
    clause=re.sub(r'\s+','',body[left:right])
    return not PENDING.search(clause) and not REVOCATION.match(body,right) and body[right:right+1] not in ('？','?') and not clause.endswith(('？','?'))
def document_complete(d,n):
    return d and thick(d) and d.get('body_complete') is True and type(d.get('page_count'))==int and d['page_count']==n and d.get('read_page_count')==n
def rangespan(r):
    a,b=r.get('start_page'),r.get('end_page')
    return (a,b) if type(a)==int and type(b)==int and 0<a<=b else None
def page_token(a,b):
    return ('第'+str(a)+'页',str(a)+'-'+str(b),str(a)+'–'+str(b),str(a)+'至'+str(b)) if a==b else (str(a)+'-'+str(b),str(a)+'–'+str(b),str(a)+'至'+str(b))
def extent_token(a,b):
    return (str(a)+'-'+str(b),str(a)+'–'+str(b),str(a)+'至'+str(b), '共'+str(b-a+1)+'页')
def evidence_ids(*items):
    return sorted({a['doc_id'] for a in items if isinstance(a,dict) and a.get('doc_id') and a.get('source_span_matched')})
def review(case,documents,docket):
    docs={str(d['doc_id']):d for d in documents if isinstance(d,dict) and d.get('doc_id')}
    maps={g['parsed']['normalized_docket']:g for g in docket['dockets']}
    bycase=defaultdict(set); unknown=[]; rejected=[]; views=defaultdict(list); claims=defaultdict(list)
    for did,d in docs.items():
        c=owned(d)
        if c:bycase[c].add(did)
        else:unknown.append(did)
    root_case=norm(case.get('case_id'))
    if root_case:bycase.setdefault(root_case,set())
    for r in rows(case.get('dossier_acquisition_records')):
        c=norm(r.get('case_id'));m=r.get('method');ids=r.get('document_ids');rid=str(r.get('record_id') or '')
        if c not in bycase or m not in METHODS or not isinstance(ids,list) or not ids or not rid or any(str(x) not in bycase[c] for x in ids):
            rejected.append({'record_id':rid,'reason':'CASE_OR_DOCUMENT_LINK_PENDING'});continue
        vol=str(r.get('volume_id') or '');kind=r.get('volume_kind');bat=str(r.get('batch_id') or '')
        # The record must identify the documents, and a viewer receipt must identify the exact batch/volume.
        tokens=tuple(map(str,ids))+(vol,bat) if m in VIEW_METHODS else tuple(map(str,ids))
        a=anchor(docs,c,r.get('source_anchor'),METHODS[m],tokens)
        auth=anchor(docs,c,r.get('authorization_anchor'),AFFIRM,(vol,)) if m in VIEW_METHODS and vol else None
        if not affirmative_record(docs,a,tokens) or (m in VIEW_METHODS and (
                not direct_source_role(a) or not direct_source_role(auth) or not affirmative_record(docs,auth,(vol,))
                or not VOLUME.get(kind) or not contains(auth['exact'],VOLUME[kind]) or not contains(a['exact'],VOLUME[kind]))):
            rejected.append({'record_id':rid,'reason':'SOURCE_ACQUISITION_OR_AUTHORIZATION_PENDING','reported_source_anchor':a,'reported_authorization_anchor':auth});continue
        item={'record_id':rid,'method':m,'case_id':c,'document_ids':sorted(set(map(str,ids))),'source_anchor':a,'authorization_anchor':auth,'volume_id':vol,'volume_kind':kind,'batch_id':bat,'inventory_id':r.get('inventory_id'),'scope_kind':r.get('scope_kind'),'status':'SOURCE_ANCHORED_REPORTED_ACQUISITION_NOT_AUTHENTICATED'}
        claims[c].append(item)
        if m in VIEW_METHODS:views[(c,vol,kind)].append(item)
    inventory_rows=rows(case.get('dossier_archive_inventories'))
    inventories=defaultdict(list)
    for r in inventory_rows:
        c=norm(r.get('case_id'));v=str(r.get('volume_id') or '');k=r.get('volume_kind')
        if c in bycase and v and k in VOLUME:inventories[(c,v,k)].append(r)
        else:rejected.append({'record_id':str(r.get('inventory_id') or ''),'reason':'INVENTORY_CASE_OR_VOLUME_PENDING'})
    procedural=defaultdict(list); confirmations=defaultdict(list); materials=defaultdict(list)
    for r in rows(case.get('dossier_procedure_triggers')):
        c=norm(r.get('case_id'));tr=r.get('trigger');st=r.get('status')
        if c not in bycase or tr not in TRIGGERS or st not in ('OCCURRED','NOT_APPLICABLE'):continue
        a=anchor(docs,c,r.get('source_anchor'),TRIGGERS[tr] if st=='OCCURRED' else EXCEPTIONS.get(tr,('不适用',)))
        if a and not direct_source_role(a):
            rejected.append({'record_id':r.get('record_id'),'reason':'PROCEDURE_SOURCE_ROLE_NOT_OFFICIAL_EVENT_REPORT','reported_source_anchor':a});continue
        if not a or (st=='OCCURRED' and (contains(a['exact'],EXCEPTIONS.get(tr,())) or contains(a['exact'],('尚未','并未','未曾')))):continue
        d,da=anchored_date(docs,c,r,'event_date')
        procedural[(c,tr)].append({'status':st,'source_anchor':a,'event_date':d,'event_date_anchor':da})
    for r in rows(case.get('dossier_archive_confirmations')):
        c=norm(r.get('case_id'));i=r.get('item_code');st=r.get('status')
        if c not in bycase or i not in RULES or st not in REPORTS:continue
        a=anchor(docs,c,r.get('source_anchor'),REPORTS[st])
        if a and not direct_source_role(a):
            rejected.append({'record_id':r.get('record_id'),'reason':'SOURCE_ROLE_NOT_OFFICIAL_CONFIRMATION','reported_source_anchor':a});continue
        if a and contains(a['exact'],RULES[i]['material_aliases']):
            confirmations[(c,i)].append({'status':st,'source_anchor':a,'not_independently_authenticated':True})
    for r in rows(case.get('dossier_material_links')):
        c=norm(r.get('case_id'));i=r.get('item_code')
        if c not in bycase or i not in RULES:continue
        a=anchor(docs,c,r.get('source_anchor'),RULES[i]['material_aliases'])
        if a:materials[(c,i)].append(a)
    result=[]
    for c,ds in sorted(bycase.items()):
        cs=claims[c]; eligible_view=[x for x in cs if x['method'] in VIEW_METHODS]; served=sorted({did for x in cs if x['method']=='PARTY_SERVICE_RECEIPT' for did in x['document_ids']});submitted=sorted({did for x in cs if x['method']=='PARTY_SUBMISSION' for did in x['document_ids']})
        volume_reviews=[]
        for (cc,v,k),batches in sorted(views.items()):
            if cc!=c:continue
            volume_reviews.append(volume_review(c,v,k,batches,inventories[(c,v,k)],docs))
        view_ids={did for x in eligible_view for did in x['document_ids']}
        membership=defaultdict(set)
        for v in volume_reviews:
            for did in v['acquired_document_ids']:membership[did].add((v['volume_id'],v['volume_kind']))
        for v in volume_reviews:
            if any(len(membership[did])>1 for did in v['acquired_document_ids']):
                v['issues'].append('DOCUMENT_ID_REUSED_ACROSS_VOLUME_IDENTITIES');v['scope_status']='SOURCE_ANCHORED_INCOMPLETE_OR_BATCHED_DOSSIER'
        scope=('MIXED_PARTY_AND_DOSSIER_SOURCES' if eligible_view and (served or submitted) else
               'DOSSIER_ACQUISITION_REPORTED' if eligible_view else
               'PARTY_RECEIVED_DOCUMENTS_REPORTED' if served and not submitted else
               'PARTY_SUBMITTED_DOCUMENTS_REPORTED' if submitted and not served else
               'MIXED_PARTY_RECEIVED_AND_SUBMITTED' if served and submitted else 'ACQUISITION_UNKNOWN')
        candidates=[]
        for did in sorted(ds):
            d=docs[did];h=str(d.get('title') or '')+' '+str(d.get('doc_type') or '')
            if contains(h,('卷内目录','阅卷','卷宗','送达回证','签收')):candidates.append({'doc_id':did,'title':h.strip(),'status':'TITLE_STRUCTURE_CLUE_ONLY'})
            if thick(d):
                for match in re.finditer(r'[^。；\n]{0,72}(?:已签收|实际签收|送达回证|阅卷登记|授权阅卷|准许查阅|卷内目录|卷宗目录)[^。；\n]{0,72}',d['body']):
                    a=anchor(docs,c,{'doc_id':did,'start':match.start(),'end':match.end(),'exact':match.group()})
                    if a:candidates.append({'doc_id':did,'source_anchor':a,'status':'ORIGINAL_BODY_ACQUISITION_CLUE_REQUIRES_SCOPE_LINK'})
        code=maps.get(c,{}).get('parsed',{}).get('type_code')
        rules=[]; directions=[]
        if volume_reviews:
            for i,r in RULES.items():
                if code and (code in r['codes'] or '*' in r['codes']):
                    rules.append(material_review(c,r,volume_reviews,view_ids,docs,procedural[(c,r['trigger'])],confirmations[(c,i)],materials[(c,i)]))
            pm=maps.get(c,{}).get('procedure_map',{})
            for key,direction,side in [('preceding_conditional_edges','PRECEDING','from'),('next_conditional_edges','NEXT','to')]:
                for e in pm.get(key,[]):
                    target=e[side]
                    directions.append({'direction':direction,'target':target,'condition':e.get('condition'),'authority_refs':deepcopy(e.get('authority_refs',[])),
                        'material_candidates':[{'item_code':r['item_code'],'expected_material':r['expected_material'],'trigger':r['trigger'],'source_id':r['source_id'],'locator':r['locator']} for r in RULES.values() if target in r['codes']],
                        'actual_other_case_link_or_trigger_proved':False,'not_current_volume_missing_items':True})
        result.append({'case_id':c,'type_code':code,'material_origin_classification':scope,'party_received_document_ids':served,'party_submitted_document_ids':submitted,
                       'viewed_document_ids':sorted(view_ids),'unclassified_document_ids':sorted(ds-view_ids-set(served)-set(submitted)),'acquisition_records':cs,'title_structure_clues':candidates,
                       'volume_reviews':volume_reviews,'current_stage_material_review':rules,'conditional_related_stage_review':directions,
                       'national_statutory_directory_complete_verified':False,'actual_entire_court_archive_verified':False,'court_archive_absence_or_violation_proven':False,
                       'review_scope_policy':'仅在已来源锚定的阅卷范围生成材料核查；收件与来源未明不列卷宗缺件。'})
    return {'review_version':REGISTRY['version'],'national_directory_status':REGISTRY['national_archive_directory_status'],
            'national_archive_norm_ids':REGISTRY['national_archive_norm_ids'],'source_registry':deepcopy(REGISTRY['sources']),
            'local_reference_not_national_checklist':deepcopy(REGISTRY['local_reference']),'by_case':result,'unassigned_document_ids':sorted(unknown),'rejected_source_records':rejected,
            'actual_entire_court_archive_verified':False,'no_new_actions_or_liability_findings':True,'only_existing_root_bindings':True}

def volume_review(c,v,k,batches,inv,docs):
    ids={did for b in batches for did in b['document_ids']}; roots={b['source_anchor']['source_root'] for b in batches}
    out={'volume_id':v,'volume_kind':k,'batch_ids':sorted({b['batch_id'] for b in batches}),'acquired_document_ids':sorted(ids),'unique_source_root_count':len(roots),
         'scope_status':'SOURCE_ANCHORED_PARTIAL_OR_UNKNOWN_DOSSIER','directory_items':[],'missing_numbered_page_ranges':[],'issues':[],
         'actual_entire_court_archive_verified':False,'national_statutory_directory_complete_verified':False,'archive_date':None,'archive_date_anchor':None,'source_anchors':[]}
    for b in batches:
        out['source_anchors'].extend([b['source_anchor'],b['authorization_anchor']])
    if len({b['inventory_id'] for b in batches})>1:out['issues'].append('CONFLICTING_BATCH_INVENTORY_IDENTIFIERS')
    bidsets=defaultdict(set)
    for b in batches:bidsets[b['batch_id']].add(tuple(b['document_ids']))
    if any(len(x)>1 for x in bidsets.values()):out['issues'].append('CONFLICTING_BATCH_MEMBERSHIP')
    matched=[x for x in inv if x.get('inventory_id') and all(b['inventory_id']==x['inventory_id'] for b in batches)]
    if len(matched)!=1:
        out['issues'].append('MISSING_OR_CONFLICTING_VOLUME_DIRECTORY');return out
    r=matched[0];d=anchor(docs,c,r.get('directory_anchor'),('卷内目录','卷宗目录'),(v,))
    s=anchor(docs,c,r.get('scope_anchor'),COMPLETE,(v,))
    out['source_anchors'].extend(a for a in (d,s) if a)
    if not direct_source_role(d):d=None
    if not direct_source_role(s) or not affirmative_record(docs,s,(v,)):s=None
    if s and (contains(s['exact'],('未','不完整','部分','不予')) or not contains(s['exact'],VOLUME[k])):s=None
    if not d:out['issues'].append('DIRECTORY_SOURCE_ANCHOR_PENDING')
    if not s:out['issues'].append('COMPLETE_AUTHORIZED_SCOPE_SOURCE_PENDING')
    extent=rangespan({'start_page':r.get('numbered_pages_start'),'end_page':r.get('numbered_pages_end')})
    ep=anchor(docs,c,r.get('page_extent_anchor'),extent_token(*extent),(v,)) if extent else None
    if ep:out['source_anchors'].append(ep)
    if not direct_source_role(ep):ep=None;out['issues'].append('NUMBERED_PAGE_EXTENT_PENDING')
    ar,aa=anchored_date(docs,c,r,'archive_date')
    life=anchor(docs,c,r.get('lifecycle_anchor'),TRIGGERS['ARCHIVED'],(v,))
    if life:out['source_anchors'].append(life)
    if direct_source_role(life) and not contains(life['exact'],EXCEPTIONS['ARCHIVED']) and r.get('lifecycle')=='ARCHIVED':
        out['archive_date']=ar;out['archive_date_anchor']=aa;out['archive_lifecycle']='SOURCE_REPORTED_ARCHIVED'
        if aa:out['source_anchors'].append(aa)
    else:out['archive_lifecycle']='ARCHIVE_LIFECYCLE_UNKNOWN_OR_ONGOING'
    listed=set();spans=[]
    for x in rows(r.get('items')):
        did=str(x.get('document_id') or '');title=str(x.get('title') or '');span=rangespan(x);item=str(x.get('item_id') or '')
        a=anchor(docs,c,x.get('row_anchor'),page_token(*span),(title,)) if d and span and item and title else None
        if a and (a['doc_id']!=d['doc_id'] or not direct_source_role(a)):
            out['source_anchors'].append(a);a=None
        code=x.get('item_code')
        if not isinstance(code,str) or code not in RULES or not contains(title,RULES[code]['material_aliases']):code=None
        if not a or not did:
            out['issues'].append('DIRECTORY_ROW_SOURCE_PENDING');continue
        if did in listed or any(y['item_id']==item for y in out['directory_items']):out['issues'].append('DUPLICATE_DIRECTORY_ID')
        listed.add(did);spans.append(span)
        status=('LISTED_NOT_PROVIDED_IN_AUTHORIZED_SCOPE' if did not in ids else
                'LISTED_AND_READ_PAGE_COUNTS_MATCH' if document_complete(docs.get(did),span[1]-span[0]+1) else 'LISTED_PRESENT_UNREAD_OR_PAGE_COUNT_MISMATCH')
        if status!='LISTED_AND_READ_PAGE_COUNTS_MATCH':out['issues'].append(status)
        out['directory_items'].append({'item_id':item,'document_id':did,'title':title,'item_code':code,'start_page':span[0],'end_page':span[1],'row_anchor':a,'status':status})
    if not spans:out['issues'].append('NO_VERIFIED_DIRECTORY_ROWS')
    if r.get('items') and len(out['directory_items'])!=len(r['items']):out['issues'].append('UNMATCHED_DIRECTORY_ROWS')
    if extent and spans:
        cursor=extent[0]
        for f,t in sorted(spans):
            if f>cursor:out['missing_numbered_page_ranges'].append([cursor,f-1])
            if f<cursor:out['issues'].append('OVERLAPPING_NUMBERED_PAGE_RANGES')
            if f<extent[0] or t>extent[1]:out['issues'].append('ROW_OUTSIDE_NUMBERED_EXTENT')
            cursor=max(cursor,t+1)
        if cursor<=extent[1]:out['missing_numbered_page_ranges'].append([cursor,extent[1]])
    if out['missing_numbered_page_ranges']:out['issues'].append('DIRECTORY_PAGE_SEQUENCE_GAP')
    if ids-listed:
        out['unlisted_acquired_document_ids']=sorted(ids-listed);out['issues'].append('ACQUIRED_DOCUMENTS_NOT_IN_DIRECTORY')
    if any(b['scope_kind']=='PARTIAL' for b in batches) and not s:out['issues'].append('EXPLICIT_PARTIAL_SCOPE')
    if not out['issues'] and d and s and ep and all(b['scope_kind']=='COMPLETE_AUTHORIZED_VOLUME' or b['scope_kind']=='BATCH' for b in batches):
        out['scope_status']='DOCUMENTED_COMPLETE_AUTHORIZED_SCOPE_CANDIDATE'
    elif out['batch_ids']:out['scope_status']='SOURCE_ANCHORED_INCOMPLETE_OR_BATCHED_DOSSIER'
    out['confirmed_entire_archive']=False
    return out

def material_review(c,r,volumes,view_ids,docs,ts,confirmations,explicit):
    statuses={x['status'] for x in ts}
    tr=('CONFLICTING_TRIGGER_REPORTS' if len(statuses)>1 else 'SOURCE_REPORTED_TRIGGER' if statuses=={'OCCURRED'} else 'SOURCE_REPORTED_EXCEPTION' if statuses=={'NOT_APPLICABLE'} else 'APPLICABILITY_PENDING')
    anchored=[a for a in explicit if a['doc_id'] in view_ids]
    title_ids=sorted(did for did in view_ids if contains(str(docs[did].get('title') or '')+' '+str(docs[did].get('doc_type') or ''),r['material_aliases']))
    entries=[{**deepcopy(x),'volume_id':v['volume_id'],'volume_kind':v['volume_kind']} for v in volumes for x in v['directory_items'] if x['item_code']==r['item_code'] or contains(x['title'],r['material_aliases'])]
    mentions=evidence_ids(*anchored,*[x['row_anchor'] for x in entries],*[x['source_anchor'] for x in ts],*[x['source_anchor'] for x in confirmations])
    flags={x['status'] for x in confirmations}
    if (len(flags)>1 or tr=='CONFLICTING_TRIGGER_REPORTS' or (flags and (anchored or title_ids or entries) and flags.intersection({'OFFICIAL_REPORTED_NONEXISTENCE','NOT_APPLICABLE_REPORTED'})) or (tr=='SOURCE_REPORTED_EXCEPTION' and (entries or anchored or title_ids))):
        status='CONFLICTING_SOURCE_REPORTS'
    elif 'OUTSIDE_AUTHORIZED_SCOPE' in flags:status='OUTSIDE_AUTHORIZED_SCOPE_REPORTED'
    elif 'STORED_OTHER_VOLUME_REPORTED' in flags:status='STORED_OTHER_VOLUME_REPORTED'
    elif 'OFFICIAL_REPORTED_NONEXISTENCE' in flags:status='SOURCE_REPORTED_NONEXISTENCE_NOT_ARCHIVE_ABSENCE_PROVED'
    elif 'NOT_APPLICABLE_REPORTED' in flags or tr=='SOURCE_REPORTED_EXCEPTION':status='NOT_APPLICABLE_REPORTED'
    elif anchored:status='PRESENT_SOURCE_ANCHORED_MATERIAL_CANDIDATE'
    elif any(x['status']=='LISTED_NOT_PROVIDED_IN_AUTHORIZED_SCOPE' for x in entries):status='LISTED_NOT_PROVIDED_IN_AUTHORIZED_SCOPE'
    elif any(x['status']=='LISTED_PRESENT_UNREAD_OR_PAGE_COUNT_MISMATCH' for x in entries) or any(not thick(docs[d]) for d in title_ids):status='PRESENT_UNREAD_OR_PAGE_COUNT_MISMATCH'
    elif entries or title_ids:status='PRESENT_TITLE_OR_DIRECTORY_CANDIDATE'
    elif tr!='SOURCE_REPORTED_TRIGGER':status='APPLICABILITY_PENDING'
    elif all(v['scope_status']=='DOCUMENTED_COMPLETE_AUTHORIZED_SCOPE_CANDIDATE' for v in volumes):status='NOT_SEEN_IN_SUPPLIED_AUTHORIZED_SCOPE'
    else:status='AUTHORIZED_SCOPE_NOT_FULLY_PROVIDED'
    source=REGISTRY['sources'][r['source_id']]; dates={x['event_date'] for x in ts if x['event_date']}
    if r['trigger']=='ARCHIVED':dates={v['archive_date'] for v in volumes if v['archive_date']}
    effective=source['effective_from']
    timing=('EVENT_DATE_OR_NORM_EFFECTIVE_DATE_PENDING' if not dates or not effective else 'CONFLICTING_EVENT_DATES_REVIEW' if len(dates)>1 else
            'EARLIER_VERSION_OR_TRANSITION_REVIEW_REQUIRED' if min(dates)<effective else 'CHECKED_PUBLIC_VERSION_CANDIDATE_FOR_ANCHORED_DATE')
    return {'item_code':r['item_code'],'trigger':r['trigger'],'trigger_state':tr,'trigger_reports':ts,'expected_material':r['expected_material'],'source_id':r['source_id'],'locator':r['locator'],'law_version_state':timing,'material_status':status,
            'observed_document_ids':sorted(set(title_ids)|{a['doc_id'] for a in anchored}),'source_anchors':anchored,'directory_matches':entries,'confirmation_reports':confirmations,
            'evidence_refs':mentions,'claimant_effect_to_test':r['claimant_effect'],'counterparty_effect_to_test':r['counterparty_effect'],
            'responsibility_chain_to_test':['核本程序实际发生及行为时规范','核卷别、应归档范围及授权边界','核原件是否实际形成、存续、移送或缺失','核负责主体的具体职责与可归责行为','核双方具体权利受损及因果、法定例外和反证','沿既有三轨路径审查而非自动归责'],
            'counter_evidence_or_exception':r['counter_evidence_or_exception'],'unknown_or_pending':['来源真实性、法律适用、实际归档范围及缺失原因','当事人实际行权、对方反证、履职主体与因果关系'],
            'archive_absence_proven':False,'violation_or_liability_proven':False,'legal_effect_established':False}

def bind(review,result):
    acts=result['origin_master_action_ledger']['actions']
    for c in review['by_case']:
        for m in c['current_stage_material_review']:
            ids=set(m['evidence_refs'])
            m['existing_canonical_action_bindings']=[{'action_id':a['action_id'],'evidence_refs':sorted(ids.intersection(a.get('evidence_refs') or [])),
                'exact_path_ids_by_domain':deepcopy(a['responsibility_exact_path_ids_by_domain']),'binding_is_review_only':True}
                for a in acts if norm(a['case_id'])==c['case_id'] and ids.intersection(a.get('evidence_refs') or [])]
    return review

def terminal(review):
    return {'full_review_field':'dossier_archive_review','national_directory_status':review['national_directory_status'],
       'by_case':[{'case_id':c['case_id'],'material_origin_classification':c['material_origin_classification'],'volumes':[{'volume_id':v['volume_id'],'volume_kind':v['volume_kind'],'scope_status':v['scope_status'],'issues':v['issues'],'source_anchors':v.get('source_anchors',[]),'directory_items':v.get('directory_items',[]),'acquired_document_ids':v.get('acquired_document_ids',[])} for v in c['volume_reviews']],
                   'material_review':[{'item_code':r['item_code'],'material_status':r['material_status'],'trigger_state':r['trigger_state'],'claimant_effect_to_test':r['claimant_effect_to_test'],'counterparty_effect_to_test':r['counterparty_effect_to_test'],'existing_canonical_action_bindings':r['existing_canonical_action_bindings'],'source_anchors':r['source_anchors'],'trigger_reports':r['trigger_reports'],'confirmation_reports':r['confirmation_reports'],'directory_matches':r['directory_matches'],'evidence_refs':r['evidence_refs']} for r in c['current_stage_material_review']]}
                  for c in review['by_case']],
       'rejected_source_records':review['rejected_source_records'],'no_archive_absence_or_violation_concluded_from_intake':True,'no_new_actions_or_liability_findings':True}
