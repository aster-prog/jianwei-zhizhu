"""Deterministic full-source, lossless structural read gate and post-ingest context search.

This reads supplied machine-readable representations and, when explicit original
bytes are present, replays a bounded local-only original extraction receipt.
Text-layer coverage, physical rendering and evidentiary truth remain distinct.
"""
from __future__ import annotations
from bisect import bisect_left,bisect_right
from copy import deepcopy
from collections import defaultdict
import hashlib
import json
import re
import machine_document_intake as _RAW

def prepare_raw_item(item):
    """Registration hook before text/children indexing; never follows references."""
    return _RAW.prepare(item)

TEXT_FIELDS=('body','text','original_text','extracted_text','transcript','content','ocr_text')
VERSION='JWZ_MACHINE_SOURCE_CONTEXT_V1'
STRUCTURE_ROLES={
 'procedure':('文书所报告的程序经过','程序经过或文书署名者，待核真实性'),
 'claims':('当事人诉称/请求/控诉；不是法院查明','原告/请求方/上诉方或公诉方（以原栏名称为准）'),
 'defense':('相对方答辩/辩护；不是法院查明','被告/被上诉方/辩护方（以原栏名称为准）'),
 'issues':('争议焦点；问题本身不是事实认定','争点列示者待核'),
 'evidence':('证据材料或证据记载；真实性、证明对象及主体另核','证据提供者/制作人待核'),
 'facts':('该文书所记法院查明；仍非独立验证案件事实','该文书所报告的审判机关'),
 'reasoning':('该文书所记法院说理；不是新事实或裁判主文','该文书所报告的审判机关'),
 'law':('法源引用或裁判依据；行为时效力及适用另核','该文书引用者'),
 'result':('该文书所记裁判主文；送达与生效独立核查','该文书所报告的作出裁判机关'),
 'attachment':('附件区；不得冒作正文或裁判结论','附件制作及提供主体待核'),
 'signature':('署名/日期区；不等同实际行为或生效日期','原件署名所报告主体'),
 'transcript':('笔录中的具体发言；不自动成立发言内容','原文发言标记，身份待核'),
 'quoted':('转述/引用；引文自身的“本院查明”等不属于外层文书法院认定','引文原发言人待核'),
 'table_cell':('表格单元格，需同表表头、行列、原件及形成者核查','表格制作主体待核'),
 'unknown':('未标明文书功能或语境；只作原文线索','发言人未确认'),
 'mixed':('跨结构或引述边界；分解后分别核查，不能合并归属','跨区角色未唯一确定')
}
HEADINGS={
 'procedure':('审理经过','审理查明经过','本院受理','依法组成合议庭','法庭调查','开庭经过'),
 'claims':('诉讼请求','原告诉称','原告主张','公诉机关指控','上诉请求','上诉人认为','申请人称','赔偿请求人称'),
 'defense':('被告辩称','被告答辩','辩护人提出','答辩意见','被上诉人辩称','被申请人称','赔偿义务机关辩称'),
 'issues':('争议焦点','本案争议的焦点','本案焦点','争议问题'),
 'evidence':('证据材料','证据目录','证据质证','举证质证','质证意见'),
 'facts':('本院查明','经审理查明','法院查明','经查明'),
 'reasoning':('本院认为','法院认为','本院经审理认为'),
 'law':('裁判依据','法律依据'),
 'result':('判决如下','裁定如下','决定如下','裁判结果','判决主文','裁定主文'),
 'attachment':('附件','附录','附卷材料'),
 'signature':('审判长','审判员','书记员','法官助理')
}
HEADING_MAP={x:k for k,vs in HEADINGS.items() for x in vs}
# A heading must be at the start of a structural line, with a delimiter or
# a standalone title. Embedded words, including quoted court text, cannot
# open a new section. These are format delimiters, not retrieval keywords.
HEADING_ORDER=sorted(HEADING_MAP,key=len,reverse=True)
HEADING_RE=re.compile(r'^[\t \u3000]*(?:[一二三四五六七八九十0-9]+[、.．][\t ]*)?('+'|'.join(re.escape(x) for x in HEADING_ORDER)+r')(?=[：:，,。．\s]|$)')
SPEAKER_RE=re.compile(r'^[\t \u3000]*(原告|被告|上诉人|被上诉人|证人[甲乙丙丁]?|审判长|审判员|审|公诉人|辩护人|被代|原代|上代|书记员|赔偿请求人|赔偿义务机关)[：:]')
OPEN={'“':'”','‘':'’','「':'」','『':'』','《':'》','〈':'〉'}
CLOSE=set(OPEN.values())
BINARY_EXT=re.compile(r'\.(pdf|jpe?g|png|tiff?|bmp|webp|gif|zip|rar|7z|docx?|xlsx?|pptx?|mp[34]|wav|mov)$',re.I)

def sha_text(s):return hashlib.sha256(s.encode('utf-8')).hexdigest()
def sha_value(v):return sha_text(json.dumps(v,sort_keys=True,ensure_ascii=False,default=str,separators=(',',':')))
def _rows(v):return v if isinstance(v,list) else []
def _byte_map(s):
    p=[0]
    for ch in s:p.append(p[-1]+len(ch.encode('utf8')))
    return p
def _span(s,offsets,start,end):
    return {'start':start,'end':end,'utf8_byte_start':offsets[start],'utf8_byte_end':offsets[end],
            'sha256':sha_text(s[start:end])}

def _layout(text,role_override=None,boundaries=()):
    """Complete partition first; no query, no terms, no scoring/filtering."""
    byte=_byte_map(text);lines=[];sections=[];quotes=[];stack=[]
    heading='';role=role_override or 'unknown';section_start=0;speaker=None;pos=0
    def close_section(end):
        if end>section_start:
            sections.append({'section_id':len(sections)+1,'section':role,'heading':heading,'speaker_marker':speaker,
               **_span(text,byte,section_start,end)})
    # Explicit page boundaries are structural boundaries even when the supplied
    # extraction concatenates adjacent page text with no inserted newline.
    cuts={0,len(text),*boundaries};cursor=0
    for raw in text.splitlines(keepends=True):
        cursor+=len(raw);cuts.add(cursor)
    ordered=sorted(x for x in cuts if 0<=x<=len(text))
    for i,(a,b) in enumerate(zip(ordered,ordered[1:]),1):
        raw=text[a:b]
        start=pos;pos+=len(raw)
        # Do not allow a heading inside a quotation crossing a line.
        h=HEADING_RE.match(raw) if not stack and not role_override else None
        sp=SPEAKER_RE.match(raw) if not stack and not role_override else None
        # Court signature role only when a real label is present near the
        # end or a delimited transcript speaker. Never infer a speaker by name.
        if h and HEADING_MAP[h.group(1)]=='signature' and not sp and start<len(text)-3200:h=None
        if sp:
            # A transcript label is a source's reported utterance; a clear
            # court-section heading has precedence.
            close_section(start);section_start=start;heading=sp.group(1);speaker=sp.group(1);role='transcript'
        elif h:
            close_section(start);section_start=start;heading=h.group(1);role=HEADING_MAP[heading];speaker=None
        lines.append({'paragraph_id':i,**_span(text,byte,start,pos),'line_start':i,'line_end':i})
        for j,ch in enumerate(raw,start):
            if ch in OPEN:stack.append((j,ch,OPEN[ch]))
            elif ch in CLOSE and stack and stack[-1][2]==ch:
                q=stack.pop();quotes.append({'quoted_span':_span(text,byte,q[0],j+1),'balanced':True,'delimiter':q[1]})
            elif ch=='"':
                if stack and stack[-1][1]=='"':
                    q=stack.pop();quotes.append({'quoted_span':_span(text,byte,q[0],j+1),'balanced':True,'delimiter':'"'})
                else:stack.append((j,'"','"'))
    if pos!=len(text):raise AssertionError('MACHINE_TEXT_LINE_COVERAGE_LOST')
    close_section(len(text))
    for q in stack:quotes.append({'quoted_span':_span(text,byte,q[0],len(text)),'balanced':False,'delimiter':q[1]})
    for l in lines:
        ss=[x['section_id'] for x in sections if x['start']<l['end'] and l['start']<x['end']]
        l['section_ids']=ss
    if ''.join(text[l['start']:l['end']] for l in lines)!=text or ''.join(text[s['start']:s['end']] for s in sections)!=text:
        raise AssertionError('MACHINE_PARTITION_COVERAGE_LOST')
    return {'paragraphs':lines,'sections':sections,'quote_ranges':sorted(quotes,key=lambda q:(q['quoted_span']['start'],q['quoted_span']['end'])),
            'full_text_covered':True,'utf8_byte_length':byte[-1],'char_length':len(text)}

def _binary_claim(d):
    mt=str(d.get('mime_type') or d.get('media_type') or '').lower()
    refs=[d.get(k) for k in ('file_name','material_reference','file_uri','source_uri','path')]
    return bool(mt and (mt.startswith(('image/','audio/','video/')) or mt in
      ('application/pdf','application/zip','application/octet-stream','application/vnd.openxmlformats-officedocument.wordprocessingml.document',
       'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','application/msword')) or
      any(BINARY_EXT.search(str(r or '').split('?')[0]) for r in refs))

def _field(did,name,text,kind='text',cell=None,boundaries=()):
    result={'field_id':did+'::'+name,'field':name,'kind':kind,'exact_supplied_text':text,
       'content_sha256':sha_text(text),'structure':_layout(text,'table_cell' if kind=='table_cell' else None,boundaries)}
    if cell is not None:result['cell_coordinate']=cell
    return result

def _page_map(d,body,binary,issues):
    count=d.get('page_count');read=d.get('read_page_count');ps=d.get('pages')
    if d.get('body_complete') is False:issues.append('EXPLICIT_PARTIAL_BODY')
    if count is not None and (type(count) is not int or count<1):issues.append('INVALID_DECLARED_PAGE_COUNT')
    if read is not None and (type(read) is not int or type(count) is not int or read!=count):
        issues.append('READ_PAGE_COUNT_MISMATCH')
    byte=_byte_map(body)
    if ps is not None:
        if not isinstance(ps,list) or not ps:
            issues.append('PAGE_INVENTORY_EMPTY_OR_UNSUPPORTED');return [],'PAGES_NOT_VERIFIED'
        rows=[];cursor=0;valid=True
        for i,p in enumerate(ps,1):
            if not isinstance(p,dict) or p.get('page_number',p.get('page'))!=i or p.get('read_complete') is False or p.get('unreadable') is True:
                valid=False;continue
            a=p.get('start');b=p.get('end');raw=p.get('text',p.get('body'))
            if type(a) is not int or type(b) is not int or not 0<=a<=b<=len(body) or a!=cursor or not isinstance(raw,str) or body[a:b]!=raw or (a==b and not p.get('blank_page')):
                valid=False;continue
            rows.append({'page_number':i,**_span(body,byte,a,b),'source_page_text_reproduced_exactly':True});cursor=b
        if not valid or cursor!=len(body) or len(rows)!=len(ps) or (count is not None and count!=len(ps)) or (read is not None and read!=len(ps)):
            issues.append('PAGE_SPAN_COVERAGE_OR_TEXT_MISMATCH')
        return rows,'EXPLICIT_PAGE_MAP_CONTIGUOUS' if valid and cursor==len(body) and len(rows)==len(ps) and not (count is not None and count!=len(ps)) and not (read is not None and read!=len(ps)) else 'PAGE_MAP_INCOMPLETE'
    if '\f' in body:
        chunks=body.split('\f')
        if count is not None and len(chunks)!=count:issues.append('FORMFEED_PAGE_COUNT_MISMATCH')
        rows=[];cursor=0
        for i,x in enumerate(chunks,1):
            end=cursor+len(x)+(1 if i<len(chunks) else 0)
            rows.append({'page_number':i,**_span(body,byte,cursor,end),'scope':'SUPPLIED_FORM_FEED_TEXT_PARTITION'})
            cursor=end
        return rows,'FORMFEED_SUPPLIED_TEXT_PAGES'
    if binary:
        # Text or OCR of a raw image/PDF is not the file itself: a complete
        # independently addressable extraction representation is required.
        issues.append('BINARY_REPRESENTATION_PAGE_MAP_REQUIRED')
        return [],'BINARY_ORIGINAL_NOT_DECODED_BY_ENGINE'
    if count==1 and read==1 and body:
        return [{'page_number':1,**_span(body,byte,0,len(body)),'scope':'CALLER_REPORTED_SINGLE_PAGE_TEXT'}],'REPORTED_SINGLE_PAGE_TEXT'
    if type(count) is int and count>1:
        # This is an inline text representation with a page-count assertion,
        # not an actual PDF page manifest. No physical-page coordinates invented.
        return [],'INLINE_TEXT_COMPLETE_PHYSICAL_PAGE_BOUNDARIES_UNVERIFIED'
    return [],'INLINE_TEXT_WITHOUT_PHYSICAL_PAGE_METADATA'

def _tables(d,did,issues):
    ts=d.get('tables');decl=d.get('table_count')
    if (d.get('has_tables') is True or type(decl) is int and decl>0) and not ts:
        issues.append('DECLARED_TABLES_NOT_EXTRACTED')
    if ts is None:return []
    if not isinstance(ts,list) or (decl is not None and (type(decl) is not int or decl!=len(ts))):
        issues.append('TABLE_INVENTORY_INVALID');return []
    out=[]
    for ti,t in enumerate(ts):
        if not isinstance(t,dict) or t.get('complete') is False or t.get('unreadable') is True or not isinstance(t.get('rows'),list):
            issues.append('TABLE_STRUCTURE_MISSING:'+str(ti));continue
        rr=t['rows']
        if not rr or ('row_count' in t and t['row_count']!=len(rr)):
            issues.append('TABLE_ROW_COVERAGE_MISMATCH:'+str(ti));continue
        for ri,row in enumerate(rr):
            cells=row.get('cells') if isinstance(row,dict) else row
            if not isinstance(cells,list) or not cells or ('column_count' in t and len(cells)!=t['column_count']):
                issues.append('TABLE_CELL_COVERAGE_MISMATCH:'+str(ti)+':'+str(ri));continue
            for ci,cell in enumerate(cells):
                v=cell.get('value') if isinstance(cell,dict) and 'value' in cell else cell
                if (not isinstance(v,(str,int,float,bool,type(None))) or isinstance(cell,dict) and cell.get('unreadable') is True):
                    issues.append('TABLE_CELL_UNREADABLE:'+str(ti)+':'+str(ri)+':'+str(ci));continue
                text=v if isinstance(v,str) else json.dumps(v,ensure_ascii=False)
                name=f'tables[{ti}].rows[{ri}].cells[{ci}]'
                out.append(_field(did,name,text,'table_cell',{'table_index':ti,'row_index':ri,'column_index':ci,
                 'reported_page_number':t.get('page_number'),'original_cell_value':deepcopy(cell),
                 'coordinate_scope':'SUPPLIED_STRUCTURED_CELL_NOT_RAW_PDF_COORDINATE'}))
    return out

def _doc_projection(d,intake,batches,children):
    did=str(d.get('doc_id') or d.get('id') or '')
    issues=[];fields=[];aliases={};hash_to_field={}
    if not did:issues.append('UNIDENTIFIED_SOURCE')
    body=d.get('body') if isinstance(d.get('body'),str) else ''
    binary=_binary_claim(d)
    if d.get('unreadable') is True or d.get('decode_status') in ('FAILED','UNREADABLE','PARTIAL') or d.get('ocr_status') in ('FAILED','PARTIAL'):
        issues.append('SOURCE_DECODE_OR_EXTRACTION_NOT_COMPLETE')
    if not body.strip() and not d.get('tables'):issues.append('NO_READABLE_SUPPLIED_TEXT')
    if not body.strip() and d.get('tables') and d.get('body_complete') is not True:
        issues.append('TABLE_ONLY_BODY_SCOPE_NOT_DECLARED_COMPLETE')
    pages,page_state=_page_map(d,body,binary,issues)
    for name in TEXT_FIELDS:
        value=d.get(name)
        if not isinstance(value,str):continue
        h=sha_text(value)
        if h in hash_to_field:aliases[name]=hash_to_field[h];continue
        f=_field(did,name,value,boundaries=[p['start'] for p in pages] if name=='body' else ());fields.append(f);hash_to_field[h]=f['field_id'];aliases[name]=f['field_id']
    fields.extend(_tables(d,did,issues))
    # The file inventory stores declared raw identity and source, but never treats
    # a caller supplied digest as independently computed raw-binary SHA.
    raw_receipt=None
    if any(k in d and d[k] is not None for k in _RAW.RAW_FIELDS) or d.get('_raw_machine_receipt'):
        raw_receipt,raw_issues=_RAW.checked_receipt(d,children)
        issues.extend(raw_issues)
        if raw_receipt is None:issues.append('RAW_BINARY_BYTES_PRESENT_NOT_DECODED_BY_ENGINE')
        elif raw_receipt['format']=='PDF' and page_state=='EXPLICIT_PAGE_MAP_CONTIGUOUS':
            page_state='LOCAL_NATIVE_PDF_PHYSICAL_PAGE_MAP_REPLAYED'
        # Actual rendered page evidence remains distinct from supplied text or
        # a caller-reported original SHA. OCR candidates never open this gate.
    for f in fields:
        f['source_identity']={'doc_id':did,'source_root':str(d.get('source_root') or did),
         'intake_path':intake.get('intake_path') or d.get('original_intake_path'),'version_id':d.get('version_id') or d.get('revision_id'),
         'case_id':d.get('case_id'),'parent_doc_id':d.get('intake_parent_doc_id')}
    attached=set(str(x.get('original_supplied_identifier') or x['doc_id']) for x in children)
    declared=d.get('attachment_ids')
    if declared is not None and (not isinstance(declared,list) or not set(map(str,declared))<=attached):
        issues.append('DECLARED_ATTACHMENT_ID_NOT_SUPPLIED')
    ac=d.get('attachment_count')
    if ac is not None and (type(ac) is not int or ac!=len(children)):issues.append('ATTACHMENT_COUNT_MISMATCH')
    if d.get('has_attachments') is True and not children:issues.append('DECLARED_ATTACHMENTS_NOT_SUPPLIED')
    row={'doc_id':did,'source_root':str(d.get('source_root') or did),'intake_path':intake.get('intake_path') or d.get('original_intake_path'),
      'original_supplied_identifier':d.get('original_supplied_identifier') or did,'source_container':intake.get('source_container'),
      'case_id':d.get('case_id'),'source_title':d.get('title') or d.get('file_name'),'doc_type_reported':d.get('doc_type'),
      'source_reference':intake.get('source_reference') or d.get('file_uri') or d.get('material_reference'),
      # Formation and access are different reported clocks, not authentication.
      # No supplied clock means no new field; preserve undated original receipts.
      **({'reported_formation_times':{k:deepcopy(d[k]) for k in ('created_at','date','signed_at','issued_at') if d.get(k) is not None}}
         if any(d.get(k) is not None for k in ('created_at','date','signed_at','issued_at')) else {}),
      **({'reported_availability_times':{k:deepcopy(d[k]) for k in ('received_at','served_at','published_at','available_at') if d.get(k) is not None}}
         if any(d.get(k) is not None for k in ('received_at','served_at','published_at','available_at')) else {}),
      'reported_version':d.get('version_id') or d.get('revision_id') or d.get('date'),
      'reported_file_sha256_not_independently_verified':d.get('file_sha256') or d.get('raw_sha256'),
      'intake_parent_doc_id':d.get('intake_parent_doc_id'),'supplied_child_doc_ids':[x['doc_id'] for x in children],
      'reported_acquisition_batch_links':batches,'raw_source_authenticity_not_verified_by_text_hash':True,
      'machine_fields':fields,'text_field_aliases':aliases,'page_spans':pages,'page_scope':page_state,
      'declared_page_count':d.get('page_count'),'declared_read_page_count':d.get('read_page_count'),
      'binary_decoder_not_performed':binary,'completeness_scope':'ACTUAL_SUPPLIED_MACHINE_READABLE_REPRESENTATION_ONLY',
      'blocking_issues':sorted(set(issues))}
    if raw_receipt is not None:
        row['original_file_machine_receipt']=raw_receipt
        row['original_file_machine_receipt_sha256']=sha_value(raw_receipt)
        row['binary_decoder_not_performed']=not (raw_receipt['format']=='UTF8_TEXT' or raw_receipt.get('docx_views') or raw_receipt.get('pages'))
        row['completeness_scope']='ACTUAL_ORIGINAL_BYTES_LOCAL_MACHINE_COVERAGE_REPLAYED' if not issues else 'ACTUAL_ORIGINAL_BYTES_REGISTERED_WITH_EXPLICIT_MACHINE_COVERAGE_GAPS'
    return row

def build(documents,intake=None,acquisition_records=None):
    """Index every source occurrence and every supplied text field before any query."""
    docs=list(documents or []);intake=intake or {};raw_index={str(x.get('doc_id')):x for x in _rows(intake.get('input_paths'))}
    children=defaultdict(list)
    for d in docs:
        if isinstance(d,dict) and d.get('intake_parent_doc_id'):children[str(d['intake_parent_doc_id'])].append(d)
    batches=defaultdict(list)
    for r in _rows(acquisition_records):
        if not isinstance(r,dict):continue
        for did in _rows(r.get('document_ids')):
            batches[str(did)].append({k:deepcopy(r.get(k)) for k in ('case_id','record_id','method','volume_id','volume_kind','batch_id','inventory_id','source_anchor')})
    sources=[];seen=set();global_issues=[]
    for i,d in enumerate(docs):
        if not isinstance(d,dict):global_issues.append('NON_MAPPING_SOURCE:'+str(i));continue
        did=str(d.get('doc_id') or d.get('id') or '')
        if did in seen:global_issues.append('DUPLICATE_CORPUS_DOCUMENT_ID:'+did)
        seen.add(did)
        sources.append(_doc_projection(d,raw_index.get(did,{}),batches[did],children[did]))
    if intake.get('registered_source_ids') is not None and intake['registered_source_ids']!=[d['doc_id'] for d in sources]:
        global_issues.append('REGISTERED_SOURCE_SET_OR_ORDER_MISMATCH')
    missing=[{'doc_id':d['doc_id'],'intake_path':d['intake_path'],'source_reference':d['source_reference'],'issues':d['blocking_issues']}
             for d in sources if d['blocking_issues']]
    out={'contract_id':VERSION,'doc_count':len(docs),'source_occurrence_ids':[d['doc_id'] for d in sources],
      'sources':sources,'blocked_source_details':missing,'global_issues':global_issues,
      'search_open':not missing and not global_issues,'all_supplied_material_occurrences_retained':len(sources)==len(docs),
      'whole_text_structure_computed_before_query':True,'query_terms_used_in_machine_intake':False,
      'original_binary_or_entire_court_archive_not_certified':True,
      'objective_role_and_section_are_source_features_not_judicial_facts':True,
      'no_new_legal_facts_or_actor_or_liability_roots':True,
      'capability_boundary':'Exact supplied text and explicit page/structured cell maps only. No native PDF parsing, OCR, file retrieval or external authentication. Inline text without physical boundaries is not certified original pagination.'}
    if any('original_file_machine_receipt' in s for s in sources):
        out['capability_boundary']='Optional local original-byte adapter: plain visible native PDF or strict UTF-8 text with actual receipt; physical page/render/block positions and embedded originals replayed. Scanned/mixed OCR candidates, complex layouts, unknown/unreadable content remain blocked. No external authentication or nationwide archive certification.'
        out['raw_original_coverage_is_per_source_not_corpus_archive_authentication']=True
    out['corpus_sha256']=sha_value(out)
    return out


def verified_calculation_projection(documents,intake,full,acquisition_records=None):
    """A deterministic *view* of registered source occurrences, never a new fact ledger.

    The full corpus must first be rebuilt from original bytes. Only sources with
    no independent coverage issues, or native physical pages with a separately
    successful rendered-page receipt, may enter this limited calculation view.
    OCR text and unresolved raw identity/structure/attachment checks are never
    promoted. Original pointers and the complete failed coverage stay outside
    the legal provider input, in the final source-scope receipt.
    """
    verify(full,documents,intake,acquisition_records)
    if full['search_open'] or full['global_issues']:return None
    docs={d['doc_id']:d for d in documents};paths={r['doc_id']:r for r in intake['input_paths']}
    active=[];mappings=[];projected_paths=[];used=set(docs)
    def add(d,path,src,kind,page=None):
        active.append(d);projected_paths.append(path)
        mapping={'calculation_doc_id':d['doc_id'],'original_doc_id':src['doc_id'],
           'original_source_root':src['source_root'],'original_intake_path':src['intake_path'],
           'calculation_scope_kind':kind,'calculation_text_sha256':sha_text(d.get('body') or ''),
           'whole_original_document_not_certified_by_limited_view':kind!='VERIFIED_SOURCE_OCCURRENCE'}
        rec=src.get('original_file_machine_receipt') or {}
        if rec:mapping.update(raw_sha256=rec['raw_sha256'],original_receipt_sha256=src['original_file_machine_receipt_sha256'])
        if page is not None:mapping.update(original_physical_page_number=page['page_number'],original_physical_page_count=rec['physical_page_count'],page_render_sha256=page['render_sha256'],native_page_text_sha256=sha_text(page['native_text']),native_page_blocks=deepcopy(page.get('native_blocks') or []),native_page_character_span=[0,len(page['native_text'])])
        mappings.append(mapping)
    def native_pages(src,d):
        rec=src.get('original_file_machine_receipt') or {};pages=rec.get('pages') or []
        permitted={'EXPLICIT_PARTIAL_BODY','READ_PAGE_COUNT_MISMATCH','PAGE_SPAN_COVERAGE_OR_TEXT_MISMATCH'}
        # A non-page issue includes mismatching raw hash/receipt/body, malformed
        # document structure, missing object/embedded inventory, or unverified
        # declaration. It cannot be evaded by taking a page fragment.
        if rec.get('format')!='PDF' or not pages or len(pages)!=rec.get('physical_page_count') or [q.get('page_number') for q in pages]!=list(range(1,len(pages)+1)):return
        if any(not re.match(r'^P[1-9]\d*:',x) for x in rec.get('issues',[])):return
        if any(x not in permitted and not re.match(r'^P[1-9]\d*:',x) for x in src['blocking_issues']):return
        if not rec.get('raw_sha256') or not src.get('original_file_machine_receipt_sha256'):return
        for q in pages:
            body=q.get('native_text')
            if q.get('issues') or not isinstance(body,str) or not body.strip() or not q.get('render_sha256') or not q.get('native_blocks'):continue
            # A native verified physical page, not an asserted complete legal
            # document. Separate identity prevents an unseen page supplying a
            # whole-document actor/date/claim from its filename alone.
            did=src['doc_id']+'::VERIFIED_NATIVE_PAGE_'+str(q['page_number'])
            while did in used:did+='::VIEW'
            used.add(did);path=deepcopy(paths[src['doc_id']]);path.update(doc_id=did,
              intake_path=src['intake_path']+'.verified_native_page['+str(q['page_number'])+']',
              source_root=src['source_root']+'::PHYSICAL_PAGE_'+str(q['page_number']),
              content_sha256=sha_text(body),has_full_text_in_input=True,reference_only=False,body_complete_flag=True,
              page_count=1,read_page_count=1,original_supplied_identifier=src['doc_id'])
            view={'doc_id':did,'source_root':path['source_root'],'case_id':d.get('case_id'),
                'title':'经原件机器核证的独立物理页（非完整文书）','source_origin':'VERIFIED_ORIGINAL_PDF_NATIVE_PAGE_VIEW',
                'source_original_pdf_sha256':rec['raw_sha256'],'source_original_page_number':q['page_number'],
                'source_original_physical_pages':rec['physical_page_count'],'original_intake_path':path['intake_path'],
                'original_supplied_identifier':src['doc_id'],'body':body,'body_complete':True,'page_count':1,'read_page_count':1,
                'pages':[{'page_number':1,'start':0,'end':len(body),'text':body,'read_complete':True}]}
            add(view,path,src,'VERIFIED_NATIVE_PHYSICAL_PAGE_ONLY',q)
    # Retain exact independently read source bodies. Derived page views only
    # exist for the otherwise blocked original PDF when an actual page passed.
    for src in full['sources']:
        d=docs[src['doc_id']]
        if not src['blocking_issues']:add(deepcopy(d),deepcopy(paths[src['doc_id']]),src,'VERIFIED_SOURCE_OCCURRENCE')
        else:native_pages(src,d)
    def registry():
        ids=[d['doc_id'] for d in active]
        return {'input_material_count':len(active),'input_paths':projected_paths,'registered_source_ids':ids,
          'unread_material_ids':[],'explicitly_partial_ids':[],'registered_every_supplied_bucket_item':True,
          'relevance_filtering_forbidden_at_registration':True,'classification_must_not_remove_inputs':True,
          'scope':'VERIFIED_CALCULATION_OCCURRENCES_ONLY_NOT_ENTIRE_SUPPLIED_CORPUS'}
    if not active:return None
    # Rebuild the calculation view using the same actual structure machinery.
    # A missing attachment in the calculation view is not proof the parent was
    # unread; the original independently verified row remains in full scope.
    while True:
        reg=registry();scoped=build(active,reg,acquisition_records)
        if scoped['search_open']:break
        if scoped['global_issues']:return None
        blocked=set(x['doc_id'] for x in scoped['blocked_source_details'])
        if not blocked:return None
        retain=[];page_fallback=[]
        for d,r,m in zip(active,projected_paths,mappings):
            if d['doc_id'] not in blocked:retain.append((d,r,m));continue
            src=next(x for x in full['sources'] if x['doc_id']==m['original_doc_id'])
            # A raw parent with a now-out-of-scope embedded attachment is only
            # independently readable as its actually verified physical pages.
            # A plain supplied text parent remains a source-text view, while
            # the full attachment inventory and gap stay in the full receipt.
            if m['calculation_scope_kind']=='VERIFIED_SOURCE_OCCURRENCE' and not src['blocking_issues'] and not src.get('original_file_machine_receipt'):
                clean=deepcopy(d)
                for k in ('attachment_ids','attachment_count','has_attachments','attachments','embedded_attachments','embedded_files','children'):clean.pop(k,None)
                if clean!=d:
                    retain.append((clean,r,{**m,'calculation_scope_kind':'VERIFIED_TEXT_SCOPE_ATTACHMENTS_NOT_COMPUTED','whole_original_document_not_certified_by_limited_view':True}));continue
            if m['calculation_scope_kind']=='VERIFIED_SOURCE_OCCURRENCE' and not src['blocking_issues'] and src.get('original_file_machine_receipt',{}).get('format')=='PDF':page_fallback.append((src,d))
            # All other dependency-incomplete originals remain explicitly
            # blocked in the full scope rather than being silently released.
        previous=[d['doc_id'] for d in active]
        if retain:active,projected_paths,mappings=map(list,zip(*retain))
        else:active,projected_paths,mappings=[],[],[]
        for src,d in page_fallback:native_pages(src,d)
        if not active or [d['doc_id'] for d in active]==previous and not any(m['calculation_scope_kind']=='VERIFIED_TEXT_SCOPE_ATTACHMENTS_NOT_COMPUTED' for m in mappings):return None
    return active,reg,scoped,mappings

def verify(manifest,documents,intake=None,acquisition_records=None):
    if not isinstance(manifest,dict) or manifest!=build(documents,intake,acquisition_records):
        raise AssertionError('MACHINE_CONTEXT_CORPUS_COVERAGE_SOURCE_STRUCTURE_OR_SPAN_CHANGED')
    return True

def _paragraphs_for_span(f,start,end):
    return [p for p in f['structure']['paragraphs'] if p['start']<end and start<p['end']]
def capsule(source,f,start,end,offsets=None):
    text=f['exact_supplied_text']
    if type(start) is not int or type(end) is not int or not 0<=start<end<=len(text):raise ValueError('INVALID_CONTEXT_SOURCE_OFFSET')
    # A full source section is always retained in the corpus, and the capsule
    # includes full containing paragraphs plus adjacent same-section references.
    ps=_paragraphs_for_span(f,start,end);ss=[x for x in f['structure']['sections'] if x['start']<end and start<x['end']]
    qq=[x for x in f['structure']['quote_ranges'] if x['quoted_span']['start']<end and start<x['quoted_span']['end']]
    role=ss[0]['section'] if len(ss)==1 else 'mixed'
    parent_role=role
    if qq:role='quoted' if any(x['quoted_span']['start']<=start and end<=x['quoted_span']['end'] for x in qq) else 'mixed'
    use,speaker=STRUCTURE_ROLES[role]
    if role=='transcript' and len(ss)==1 and ss[0].get('speaker_marker'):speaker=ss[0]['speaker_marker']+'（原文发言标记，身份另核）'
    whole={'section_refs':deepcopy(ss),'full_field_id':f['field_id'],'full_field_sha256':f['content_sha256'],'context_scope':'FULL_SECTION_OR_SECTIONS_IN_CORPUS_NOT_HIT_WINDOW'}
    para_ids={p['paragraph_id'] for p in ps}
    related=[]
    for p in f['structure']['paragraphs']:
        near=any(abs(p['paragraph_id']-i)==1 for i in para_ids)
        if near and any(sid in {s['section_id'] for s in ss} for sid in p['section_ids']):related.append(deepcopy(p))
    pospages=[p['page_number'] for p in source['page_spans'] if p['start']<end and start<p['end']] if f['field']=='body' else []
    c={'doc_id':source['doc_id'],'source_root':source['source_root'],'intake_path':source['intake_path'],'reported_version':source['reported_version'],
       'reported_batch_links':source['reported_acquisition_batch_links'],'intake_parent_doc_id':source['intake_parent_doc_id'],
       'carrier_role':'SEPARATE_ATTACHMENT_NOT_PARENT_TEXT' if source['intake_parent_doc_id'] else 'INDEPENDENT_SOURCE_OCCURRENCE','source_field':f['field'],'field_id':f['field_id'],
       'field_sha256':f['content_sha256'],'exact_hit':text[start:end],**_span(text,offsets if offsets is not None else _byte_map(text),start,end),
       'original_page_numbers':pospages,'page_scope':source['page_scope'],'paragraph_ids':sorted(para_ids),
       'containing_paragraph_refs':deepcopy(ps),'adjacent_same_section_paragraph_refs':related,'section':role,'parent_section':parent_role,
       'speaker_role':speaker,'evidence_function':use,'quotation_refs':deepcopy(qq),'full_context_ref':whole,
       'source_role_or_legal_truth_not_proven':True,'cell_coordinate':deepcopy(f.get('cell_coordinate'))}
    if source.get('original_file_machine_receipt'):
        rec=source['original_file_machine_receipt'];native=[]
        if f['field']=='body':
            for p in source['page_spans']:
                a=max(start,p['start']);b=min(end,p['end'])
                if a>=b:continue
                q=next((x for x in rec.get('pages',[]) if x['page_number']==p['page_number']),None)
                if q is None:continue
                lo=a-p['start'];hi=b-p['start']
                native.append({'page_number':p['page_number'],'page_text_char_span':[lo,hi],'page_render_sha256':q.get('render_sha256'),
                               'native_spans':[deepcopy(z) for line in q.get('native_blocks',[]) for z in line['spans'] if z['page_text_start']<hi and lo<z['page_text_end']],
                               'coordinate_scope':'NATIVE_PDF_TEXT_SPAN_BBOX_NOT_EXACT_WORD_POLYGON'})
        c['actual_original_file_ref']={'raw_sha256':rec['raw_sha256'],'receipt_sha256':source['original_file_machine_receipt_sha256'],'native_pdf_location_candidates':native,
                                      'legal_truth_or_source_authentication_not_established':True}
    c['context_sha256']=sha_value(c)
    return c

class Session:
    """Opened only by full reconstruction/verification, never by a client flag."""
    def __init__(self,manifest,documents,intake=None,acquisition_records=None):
        verify(manifest,documents,intake,acquisition_records)
        if not manifest['search_open']:raise ValueError('MACHINE_CONTEXT_KEYWORD_GATE_CLOSED')
        self.manifest=manifest;self.sources={d['doc_id']:d for d in manifest['sources']}
        self.fields={(source['doc_id'],f['field_id']):(source,f) for source in manifest['sources'] for f in source['machine_fields']}
        self._offsets={key:_byte_map(pair[1]['exact_supplied_text']) for key,pair in self.fields.items()}
        self._cache={};self._search_cache={}
    def locate(self,did,field,start,end):
        source=self.sources.get(str(did))
        if not source:raise ValueError('UNREGISTERED_SOURCE')
        fid=source['text_field_aliases'].get(field,field)
        pair=self.fields.get((str(did),fid))
        if not pair:raise ValueError('UNREGISTERED_ORIGINAL_FIELD')
        key=(str(did),fid,start,end)
        if key not in self._cache:self._cache[key]=capsule(*pair,start,end,self._offsets[(str(did),fid)])
        return deepcopy(self._cache[key])
    def search(self,terms):
        """Only post-gate term finding; every occurrence keeps exact provenance."""
        words=tuple(sorted({str(w) for w in terms if w and str(w)}))
        if words in self._search_cache:
            yield from self._search_cache[words];return
        found=[]
        for source in self.manifest['sources']:
            for f in source['machine_fields']:
                text=f['exact_supplied_text']
                for w in words:
                    i=0
                    while True:
                        p=text.find(w,i)
                        if p<0:break
                        key=(source['doc_id'],f['field_id'],p,p+len(w))
                        if key not in self._cache:self._cache[key]=capsule(source,f,p,p+len(w),self._offsets[key[:2]])
                        hit=(w,self._cache[key]);found.append(hit);yield hit
                        i=p+1
        self._search_cache[words]=found
    def verify_capsule(self,row):
        try:
            expected=self.locate(row['doc_id'],row['field_id'],row['start'],row['end'])
        except (KeyError,TypeError,ValueError):return False
        return row==expected

def session_for_case(case):
    docs=case.get('documents') or []
    m=case.get('_machine_context_corpus')
    intake=case.get('_machine_context_input_registry') or {}
    ac=case.get('dossier_acquisition_records') or []
    if m is None:m=build(docs,intake,ac)
    return Session(m,docs,intake,ac)

def document_context(doc,start,end,field='body'):
    """Source-anchor helper for already registered case docs. Does not search."""
    source=doc.get('_machine_context_source')
    if not source:
        source=build([doc])['sources'][0]
    alias=source['text_field_aliases'].get(field,field)
    found=next((f for f in source['machine_fields'] if f['field_id']==alias),None)
    if not found:return None
    if isinstance(doc.get(field),str) and sha_text(doc[field])!=found['content_sha256']:
        raise AssertionError('MACHINE_CONTEXT_DOCUMENT_FIELD_CHANGED')
    return capsule(source,found,start,end)

