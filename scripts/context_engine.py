"""见薇知著：原文语境保真、判决结构切片、人工可控检索及规范关系研究。
所有偏移以输入原文字符为准；文本相似度不代表裁判权威或证明强度。
这是独立实现的规则辅助器，不调用未授权数据库，不自动认定事实或法律责任。
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from typing import Iterable, Mapping
from collections import Counter
from urllib.parse import urlsplit
import re
import unicodedata
from pathlib import Path
import sys
if str(Path(__file__).resolve().parent) not in sys.path:sys.path.insert(0,str(Path(__file__).resolve().parent))
import machine_context_corpus as machine

@dataclass(frozen=True)
class Document:
    doc_id: str
    body: str
    source_root: str
    doc_type: str = '未分类'
    date: str = '未核实'

@dataclass(frozen=True)
class Query:
    text: str
    kind: str
    source: str
    retrieval_only: bool = True

@dataclass(frozen=True)
class QueryPlan:
    original: str
    locked_goal: str
    queries: tuple[Query,...]
    unresolved_references: tuple[str,...] = ()

@dataclass(frozen=True)
class Span:
    doc_id: str
    start: int
    end: int
    content: str

@dataclass(frozen=True)
class ContextBlock:
    doc_id: str
    root: str
    start: int
    end: int
    exact_context: str
    matched_spans: tuple[Span,...]
    doc_type: str
    date: str
    over_budget: bool
    context_source: dict|None = None
    matched_contexts: tuple[dict,...] = ()


def query_plan(original: str, locked_goal: str, *, prior_subject: str|None=None,
               expansion_terms: Iterable[str]=()) -> QueryPlan:
    if not original.strip() or not locked_goal.strip():
        raise ValueError('原话与诉讼目标均不可为空')
    queries=[Query(original,'原始提问','当前用户原话')]
    unresolved=[]
    if any(x in original for x in ('它','这个','该问题','上述','继续','这里')):
        if prior_subject:
            queries.append(Query(prior_subject+'；'+original,'上下文补全','已确立的前轮对象'))
        else:
            unresolved.append('指代未唯一确定，不得擅自替换')
    for term in expansion_terms:
        if term and term.strip() and term.strip() not in original:
            queries.append(Query(original+'；检索同义/关联术语：'+term.strip(),'并行查询扩展','已验证相关词；仅供召回'))
    seen=set()
    return QueryPlan(original,locked_goal,tuple(q for q in queries if not(q.text in seen or seen.add(q.text))),tuple(unresolved))


def _ngrams(s:str)->set[str]:
    s=unicodedata.normalize('NFKC',s).lower()
    s=re.sub(r'\s+','',s)
    if len(s)<2:return {s} if s else set()
    return {s[i:i+2] for i in range(len(s)-1)} | {s[i:i+3] for i in range(max(0,len(s)-2))}


def _split_source(doc:Document)->list[Span]:
    out=[]; pos=0
    for line in doc.body.splitlines(keepends=True):
        clean=line.rstrip('\r\n')
        if clean.strip():out.append(Span(doc.doc_id,pos,pos+len(clean),clean))
        pos+=len(line)
    if not out and doc.body.strip():out.append(Span(doc.doc_id,0,len(doc.body),doc.body))
    return out


def _rank(query:str,spans:list[Span])->list[tuple[float,Span]]:
    qs=_ngrams(query);ranked=[]
    for sp in spans:
        s=_ngrams(sp.content)
        score=len(qs&s)/max(1,len(qs))
        if query and query in sp.content:score+=1.0
        if score>0:ranked.append((score,sp))
    return sorted(ranked,key=lambda x:(-x[0],x[1].doc_id,x[1].start))


def _source_session(docs):
    records=[{'doc_id':d.doc_id,'body':d.body,'source_root':d.source_root,
              'doc_type':d.doc_type,'date':d.date} for d in docs]
    corpus=machine.build(records)
    if len(set(d.doc_id for d in docs))!=len(docs):raise ValueError('重复doc_id；须区分每份原始文书')
    return machine.Session(corpus,records)

def restore_context(questions:str|QueryPlan, docs:Iterable[Document], *, top_k:int=5,
                    neighbor_lines:int=1,max_context_chars:int=6000,machine_session=None)->list[ContextBlock]:
    if top_k<1 or neighbor_lines<0 or max_context_chars<1:
        raise ValueError('top_k, max_context_chars应为正数；neighbor_lines不得为负')
    docs=list(docs)
    # Complete structured source ingestion first; scoring is only post-gate retrieval.
    session=machine_session or _source_session(docs)
    qs=[q.text for q in questions.queries] if isinstance(questions,QueryPlan) else [questions]
    span_map={};scores={}
    for d in docs:
        sf=session.sources.get(d.doc_id)
        f=next((x for x in (sf or {}).get('machine_fields',[]) if x['field_id']==(sf or {}).get('text_field_aliases',{}).get('body')),None)
        if f is None or f['exact_supplied_text']!=d.body:raise AssertionError('QUERY_SOURCE_NOT_IN_VERIFIED_CORPUS')
        span_map[d.doc_id]=[Span(d.doc_id,x['start'],x['start']+len(d.body[x['start']:x['end']].rstrip('\r\n')),d.body[x['start']:x['end']].rstrip('\r\n')) for x in f['structure']['paragraphs'] if d.body[x['start']:x['end']].strip()]
    for q in qs:
        for score,sp in _rank(q,[s for spans in span_map.values() for s in spans]):
            k=(sp.doc_id,sp.start,sp.end);scores[k]=max(scores.get(k,0),score)
    selected=sorted(scores,key=lambda k:(-scores[k],k[0],k[1]))
    output=[]
    for doc in docs:
        spans=span_map[doc.doc_id]
        source=session.sources[doc.doc_id];f=next(x for x in source['machine_fields'] if x['field']=='body')
        groups={}
        for sp in spans:
            if (sp.doc_id,sp.start,sp.end) not in selected:continue
            hit=session.locate(doc.doc_id,'body',sp.start,sp.end)
            refs=hit['full_context_ref']['section_refs']
            if not refs:continue
            a,b=refs[0]['start'],refs[-1]['end']
            groups.setdefault((a,b),[]).append((sp,hit))
        for (a,b),rows in sorted(groups.items()):
            exact=doc.body[a:b]
            # No context cropping, even if it exceeds presentation budget.
            con=session.locate(doc.doc_id,'body',a,b)
            output.append(ContextBlock(doc.doc_id,doc.source_root,a,b,exact,tuple(z[0] for z in rows),doc.doc_type,doc.date,len(exact)>max_context_chars,
              con,tuple(z[1] for z in rows)))
    return output

def audit_sources(docs:Iterable[Document])->dict:
    docs=list(docs); groups={}
    for d in docs:groups.setdefault(d.source_root,[]).append(d.doc_id)
    return {'documents':len(docs),'registered_root_groups':len(groups),'groups':groups,
            'warning':'不同root仍可能同源转述；须查原始出具者与形成过程'}


def verify_exact(block:ContextBlock,docs:Iterable[Document])->bool:
    matching=[d for d in docs if d.doc_id==block.doc_id and d.source_root==block.root]
    if len(matching)!=1 or matching[0].body[block.start:block.end]!=block.exact_context or not block.context_source or not block.matched_contexts:return False
    session=_source_session([matching[0]])
    if not session.verify_capsule(block.context_source) or not all(session.verify_capsule(x) for x in block.matched_contexts):return False
    if (block.context_source['start'],block.context_source['end'])!=(block.start,block.end):return False
    refs=block.context_source['full_context_ref']['section_refs']
    if (not refs or (refs[0]['start'],refs[-1]['end'])!=(block.start,block.end)):return False
    return [(s.start,s.end,s.content) for s in block.matched_spans]==[(x['start'],x['end'],x['exact_hit']) for x in block.matched_contexts]

# v0.9 直接在原语境引擎中扩展判决书检索，无第二套切片器。
JUDGMENT_HEADINGS=(
    ('procedure',r'审理经过|审理查明经过|本院受理|依法组成合议庭'),
    ('claims',r'诉讼请求|原告诉称|公诉机关指控|上诉请求'),
    ('defense',r'被告辩称|辩护人提出|答辩意见|上诉人认为'),
    ('issues',r'争议焦点|本案争议的焦点|本案焦点|争议问题'),
    ('facts',r'本院查明|经审理查明|法院查明|经查明'),
    ('reasoning',r'本院认为|法院认为|本院经审理认为'),
    ('law',r'裁判依据|依照《|依据《'),
    ('result',r'判决如下|裁定如下|裁判结果|判决主文|裁定主文')
)
HEADING_PATTERN=re.compile('(?m)('+ '|'.join('(?:'+pat+')' for _,pat in JUDGMENT_HEADINGS)+r')[：:]?')
SECTION_CLASS={phrase:kind for kind,pattern in JUDGMENT_HEADINGS for phrase in pattern.split('|')}
SOURCE_TIERS={'guiding_case':6,'court_library':5,'gazette':4,'official_typical':3,'reference':3,'consultative':2,'ordinary_judgment':1}
COURT_TIERS={'supreme':5,'high':4,'intermediate':3,'basic':2,'special':2}

def segment_judgment(doc:Document)->list[dict]:
    """Full structural partition; quoted or non-leading phrases are not headings."""
    session=_source_session([doc])
    field=next((x for x in session.sources[doc.doc_id]['machine_fields'] if x['field']=='body'),None)
    if not field:return []
    result=[]
    for row in field['structure']['sections']:
        a,b=row['start'],row['end']
        result.append({'doc_id':doc.doc_id,'section':'unclassified' if row['section']=='unknown' else row['section'],
            'heading':row['heading'],'start':a,'end':b,'text':doc.body[a:b],
            'context_source':session.locate(doc.doc_id,'body',a,b)})
    return result

def _keyword_positions(text:str,terms:Mapping[str,float],base:int=0)->list[dict]:
    matches=[]
    for word,weight in terms.items():
        if not word or weight<0:raise ValueError('关键词非空且权重不得为负')
        for m in re.finditer(re.escape(word),text,re.IGNORECASE):
            matches.append({'term':word,'start':base+m.start(),'end':base+m.end(),'weight':float(weight)})
    return sorted(matches,key=lambda x:(x['start'],x['end'],x['term']))

def _position_bars(total:int,hits:list[dict],terms:Mapping[str,float],bins:int=32)->list[dict]:
    result=[]
    for term in terms:
        positions=[h['start'] for h in hits if h['term']==term]
        counts=[0]*bins
        for pos in positions:counts[min(bins-1,int(pos*bins/max(1,total)))]+=1
        result.append({'term':term,'occurrences':len(positions),'visual_position_map':''.join('●' if n else '·' for n in counts),
                       'bins':counts,'unit':'document-relative-char-offset'})
    return result

def search_judgment(doc:Document,terms:Mapping[str,float],*,section_weights:Mapping[str,float]|None=None,
                    top_k:int=10,window:int=45)->dict:
    """频次与人工权重参与排名，但不把频次误当裁判理由；高亮偏移来自原文。"""
    if top_k<1 or window<0:raise ValueError('invalid top_k or window')
    section_weights=section_weights or {'facts':1.0,'issues':1.3,'reasoning':1.5,'result':1.1,
         'claims':0.8,'defense':0.85,'law':0.9,'procedure':0.6,'unclassified':0.4}
    session=_source_session([doc]);parts=segment_judgment(doc)
    results=[];counts=Counter();all_hits=[]
    for part in parts:
        hits=_keyword_positions(part['text'],terms,part['start'])
        for hit in hits:
            counts[hit['term']]+=1
            hit['context_source']=session.locate(doc.doc_id,'body',hit['start'],hit['end'])
        all_hits+=hits
        if not hits:continue
        w=float(section_weights.get(part['section'],1.0))
        if w<0:raise ValueError('section weight must be nonnegative')
        score=w*sum(h['weight'] for h in hits)
        # 排序以控制权重为主；命中密度仅作为诊断信息，不反向消解人为调整。
        highlights=[{'term':h['term'],'start':h['start'],'end':h['end'],
                     'context_start':part['start'],'context_end':part['end'],
                     'context':part['text'],'context_source':h['context_source']} for h in hits]
        results.append({'doc_id':doc.doc_id,'section':part['section'],'heading':part['heading'],
           'start':part['start'],'end':part['end'],'score':round(score,4),
           'frequency':len(hits),'highlights':highlights,'text':part['text']})
    results.sort(key=lambda r:(-r['score'],-r['frequency'],r['start']))
    return {'doc_id':doc.doc_id,'ranked_sections':results[:top_k],
       'navigation':[{'section':x['section'],'heading':x['heading'],'start':x['start'],'end':x['end'],'context_source':x['context_source']} for x in parts],
       'term_frequency':dict(counts),'keyword_map':all_hits,'keyword_position_bars':_position_bars(len(doc.body),all_hits,terms),
       'current_weights':dict(terms),
       'claim':'关键词热度是检索信息，不是法庭已认定事实'}

def judgment_timeline(doc:Document)->list[dict]:
    """只抽取原文显式日期及原始区间；程序节点由文书区域标示，绝不虚构阶段。"""
    session=_source_session([doc])
    dates=re.compile(r'(?<!\d)((?:19|20)\d{2})年(\d{1,2})月(\d{1,2})日')
    out=[]
    for sect in segment_judgment(doc):
        for m in dates.finditer(sect['text']):
            try:d=date(int(m.group(1)),int(m.group(2)),int(m.group(3))).isoformat()
            except ValueError:continue
            out.append({'date':d,'date_text':m.group(0),'section':sect['section'],
                        'start':sect['start']+m.start(),'end':sect['start']+m.end(),
                        'event_text':sect['text'],'context_source':session.locate(doc.doc_id,'body',sect['start']+m.start(),sect['start']+m.end())})
    return sorted(out,key=lambda x:(x['date'],x['start']))

def reverse_holding_trace(doc:Document,terms:Mapping[str,float])->dict:
    """结果→理由→查明→焦点，强制保留缺失环节，不从空白文本补造规则。"""
    session=_source_session([doc]);parts=segment_judgment(doc);by={}
    for p in parts:by.setdefault(p['section'],[]).append(p)
    order=('result','reasoning','facts','issues')
    return {'doc_id':doc.doc_id,'trace':[{'section':kind,'spans':[{'start':p['start'],'end':p['end'],
        'context_source':p['context_source'],'highlights':[{**h,'context_source':session.locate(doc.doc_id,'body',h['start'],h['end'])} for h in _keyword_positions(p['text'],terms,p['start'])]} for p in by.get(kind,[])]} for kind in order],
      'missing_sections':[x for x in order if x not in by],
      'status':'原文定位路径，不等于已抽取完整裁判规则'}

# 法源的效力/原文回查与法条图谱使用显式提供的来源记录，不自行臆造条文链接或案号。
NORMATIVE_KINDS={'law','statute','regulation','judicial_interpretation','judicial_normative'}

def norm_version_status(norm:dict,when:str|None)->str:
    if not when:return 'date_unknown'
    try:
        d=date.fromisoformat(when);start=date.fromisoformat(norm['effective_from'])
        end=date.fromisoformat(norm['effective_to']) if norm.get('effective_to') else None
    except (ValueError,TypeError,KeyError):return 'version_dates_unverified'
    if d<start:return 'not_effective_yet'
    if end and d>=end:return 'expired_at_event'
    return 'in_supplied_interval_official_verification_required'

def law_relationship_graph(norms:list[dict],relations:list[dict],events:list[dict])->dict:
    """图边只收调用方明确登记的法律关系；规范版本依行为日期分别判断。"""
    ids={}
    for n in norms:
        if not isinstance(n,dict) or not n.get('id') or n['id'] in ids:raise ValueError('duplicate or missing norm id')
        ids[n['id']]=n
    allowed={'higher_than','implements','quotes','amends','repeals','interprets','applies','linked_case','expert_comment','practice_guide'}
    edges=[];invalid=[]
    for r in relations:
        if r.get('from') not in ids or r.get('to') not in ids or r.get('type') not in allowed:
            invalid.append({'edge':r,'reason':'unverified_endpoint_or_relation'});continue
        edges.append({'from':r['from'],'to':r['to'],'type':r['type']})
    timeline=[]
    for ev in events:
        t=ev.get('time')
        timeline.append({'event_id':ev.get('id'),'time':t,
         'norms':[{'norm_id':n['id'],'status':norm_version_status(n,t)} for n in norms if n.get('kind') in NORMATIVE_KINDS]})
    return {'norms':norms,'relations':edges,'invalid_edges':invalid,'event_norm_alignment':timeline,
            'source_validation':'仅引用显式登记原文与链接；此模块未联网核对'}

# 2026-10 Alpha方法移植：在原研究核心就地维护，不生成第二个相互竞争的引擎。
# 事实图谱及其检索是确定性实现；没有训练时序GNN、语义嵌入模型或登录Alpha系统。
QUESTION_BY_TAG = (
 ('role', '谁在行为当时担任何种职务、承担何种职责？', ('role','职务','副院长','任职')),
 ('authority', '职权、授权、指挥或对外权限外观从何而来？', ('授权','职权','任命','指挥')),
 ('unit_name', '谁以何单位名义对外实施何种行为？', ('名义','医院','单位','公章')),
 ('performance', '谁组织、指挥、签署、实际履行或接受履行？', ('组织','指挥','签署','履行','交付')),
 ('reliance', '相对人在何时、依据哪些可见事实形成信赖？', ('信赖','外观','相对人')),
 ('denial', '单位事后作出何种表示，能否与先前客观行为并存？', ('否认','拒绝','未授权')),
 ('criminal', '具体行为人有哪些独立的涉嫌犯罪要件及主观认知线索？', ('刑事','诈骗','侵占','犯罪')),
 ('organizational', '同一行为触发哪些监督、军队及组织责任？', ('军队','纪检','监察','政治工作','保卫')),
)

def _original_anchor(documents:list[Document], quote:str, doc_id:str|None=None)->dict|None:
    session=_source_session(documents)
    if not quote:return None
    for doc in documents:
        if doc_id and doc.doc_id!=doc_id:continue
        start=doc.body.find(quote)
        if start>=0:return {'doc_id':doc.doc_id,'source_root':doc.source_root,
            'start':start,'end':start+len(quote),'exact':quote,'context_source':session.locate(doc.doc_id,'body',start,start+len(quote))}
    return None

def generate_element_questions(case:dict, documents:list[Document])->list[dict]:
    """动态命题提问：默认直接检索原始完整陈述，而非仅返回一个关键词。"""
    session=_source_session(documents)
    events=[e for e in case.get('events',[]) or [] if isinstance(e,dict)]
    actors=case.get('actors') or {}
    context=' '.join([str(case.get('claim') or case.get('protected_goal') or '')]+
         [str(e.get('description',''))+' '+str(e.get('kind','')) for e in events]+
         [str(x.get('role',''))+' '+str(x.get('name','')) for x in actors.values() if isinstance(x,dict)]+
         [d.body for d in documents])
    # 必备要素始终审查；条件要素按案件语义一次触发，不因缺证据阻塞责任研究。
    base={'role','authority','unit_name','performance','reliance'}
    questions=[]
    for field,prompt,triggers in QUESTION_BY_TAG:
        hits=[term for term in triggers if term in context]
        if field not in base and not hits:continue
        candidates=[];registered=set()
        for d in documents:
            offset=0
            for line in d.body.splitlines(keepends=True):
                original=line.rstrip('\r\n')
                matching=[term for term in hits if term in original]
                if matching and original.strip():
                    span=(d.doc_id,offset,offset+len(original))
                    if span not in registered:
                        candidates.append({'doc_id':d.doc_id,'source_root':d.source_root,
                           'start':span[1],'end':span[2],'exact':original,
                           'matched_terms':matching,'context_hits':[c for term,c in session.search(matching) if c['doc_id']==d.doc_id and offset<=c['start']<c['end']<=offset+len(original)],'source_role':'待核的原始陈述，并非法律事实认定'})
                        registered.add(span)
                offset+=len(line)
        # 原文没有命中，不机械要求用户先补件；保留真正需要审查的要素命题。
        questions.append({'field':field,'question':prompt,'trigger_terms':hits,
          'original_anchors':candidates,'answer_candidates':candidates,
          'status':'可回查原文陈述' if candidates else '事实要素问题已开启，原始证据未命中'})
    return questions


# Index hit -> original-material retrieval -> user-fact assumption, without creating a proof prerequisite.
DERIVATIVE_DOCUMENT_MARKERS=('目录','索引','清单','摘要','控告书','陈述','工作稿','证据说明','候选','catalog','index','summary','complaint')
PREVIEW_DOCUMENT_MARKERS=('节录','预览','截图','扫描节录','抽取','单页','部分原始页','preview','partial','incomplete')

def _evidence_document_tier(doc:Document)->str:
    tag=str(doc.doc_type or '').lower()
    if any(token in tag for token in DERIVATIVE_DOCUMENT_MARKERS):return 'catalog_or_party_account'
    if any(token in tag for token in PREVIEW_DOCUMENT_MARKERS):return 'partial_preview'
    if tag in ('未分类','unknown','unclassified'):return 'source_material_present'
    return 'source_material_present'

def resolve_evidence_refs(case:dict, documents:list[Document])->dict:
    """Actually search supplied original files, then emit scoped connector actions for absent ones.

    A source index is a retrieval directive, not an independent document.
    With no available original, run the user's fact as assumed-true analysis input;
    do not silently upgrade the inference to independently proven fact.
    """
    inventory=case.get('evidence_inventory') or {}
    if not isinstance(inventory,dict):inventory={}
    docs={d.doc_id:d for d in documents}
    by_root={}
    for d in documents:by_root.setdefault(d.source_root,[]).append(d)
    results={};queue=[]
    for e in case.get('events',[]) or []:
        if not isinstance(e,dict):continue
        for ref in e.get('evidence_refs',[]) or []:
            ref=str(ref)
            if ref in results:continue
            metadata=inventory.get(ref) if isinstance(inventory.get(ref),dict) else {}
            candidates=[]
            for did in [ref,*metadata.get('document_ids',[])]:
                if did in docs and did not in candidates:candidates.append(did)
            for did in metadata.get('source_roots',[]):
                for item in by_root.get(str(did),[]):
                    if item.doc_id not in candidates:candidates.append(item.doc_id)
            declared_partial=str(metadata.get('source_completeness') or '').lower() in ('partial','excerpt','incomplete','single_page')
            originals=[did for did in candidates if _evidence_document_tier(docs[did])=='source_material_present' and not declared_partial]
            partials=[did for did in candidates if _evidence_document_tier(docs[did])=='partial_preview' or
                      (declared_partial and did in candidates and _evidence_document_tier(docs[did])=='source_material_present')]
            derivative=[did for did in candidates if _evidence_document_tier(docs[did])=='catalog_or_party_account']
            if originals:state='original_material_located_in_supplied_documents'
            elif partials:state='partial_original_preview_only'
            elif derivative:state='derivative_index_not_original'
            else:state='original_not_loaded'
            result={'ref':ref,'retrieval_state':state,'original_doc_ids':originals,
                'partial_doc_ids':partials,'derivative_doc_ids':derivative,
                'case_fact_operator':'user_event_assumed_true_for_analysis',
                'not_automatically_claimed_in_court_as_proven':True,'external_tool_executed':False}
            if not originals:
                search=[str(x) for x in metadata.get('search_terms',[]) if x]
                if not search:
                    relevant=next((x for x in case.get('events',[]) if ref in (x.get('evidence_refs') or [])),{})
                    search=[str(relevant.get('description',''))[:85]] if relevant else [ref]
                action={'evidence_ref':ref,'action':'retrieve_original_using_available_connected_sources',
                    'priority':'immediate_after_index_match','search_terms':search,
                    'preferred_locator':metadata.get('drive_url') or metadata.get('file_url'),
                    'sources':['connected_Google_Drive','accessible_file_library','official_court_record_or_evidence_holder'],
                    'fallback_if_not_found':'preserve_user_fact_as_analysis_true_and_generate_targeted_seizure_or_production_request',
                    'status':'queued_not_claimed_as_network_call'}
                queue.append(action)
                result['next_action']=action['action']
            else:result['next_action']='compare_original_passage_and_proof_proposition'
            results[ref]=result
    return {'items':results,'retrieval_queue':queue,
        'original_material_found_count':sum(z['retrieval_state']=='original_material_located_in_supplied_documents' for z in results.values()),
        'retrieval_pending_count':len(queue),'truth_for_reasoning':'user_facts_are_default_true_for_calculation',
        'independence_rule':'catalog_and_complaint_are_not_independent_originals',
        'remote_execution':'none_in_deterministic_script; connector actions described for host to execute'}

def build_fact_time_graph(case:dict, documents:list[Document])->dict:
    """单一事实图，原始材料到事件、事件到三条责任候选路径，不因某条支路缺证失活。"""
    actors=case.get('actors',{}) or {};events=case.get('events',[]) or []
    docs={d.doc_id:d for d in documents}; nodes=[];edges=[];seen=set();exceptions=[]
    resolved=resolve_evidence_refs(case,documents)['items']
    for aid,a in actors.items():
        if isinstance(a,dict):nodes.append({'id':'actor:'+str(aid),'kind':'actor',
          'name':a.get('name') or a.get('role') or aid,'role':a.get('role')})
    for d in documents:
        nodes.append({'id':'source:'+d.doc_id,'kind':'evidence','source_root':d.source_root,
                      'doc_type':d.doc_type,'source_tier':_evidence_document_tier(d),
                      'source_document_date':d.date})
    for domain in ('personal_criminal','unit_civil','discipline_organizational'):
        nodes.append({'id':'domain:'+domain,'kind':'responsibility_question','status':'仅分析入口'})
    event_nodes=[]
    for e in events:
        if not isinstance(e,dict):continue
        eid=str(e.get('id',''))
        if not eid or eid in seen:
            exceptions.append({'type':'missing_or_duplicate_event_id','id':eid});continue
        seen.add(eid);node={'id':'event:'+eid,'kind':'event','event_id':eid,
          'event_type':e.get('kind'),'time':e.get('time'),'actor':e.get('actor'),
          'source_refs':list(e.get('evidence_refs') or []),
          'tags':list(e.get('tags') or []),'description':e.get('description',''),
          'truth_for_calculation':'user_fact_assumed_true',
          'proof_status':'source_review_independent_of_analysis_assumption'}
        nodes.append(node);event_nodes.append(node)
        if e.get('actor') in actors:
            edges.append({'from':'actor:'+str(e['actor']),'to':node['id'],
              'kind':'acted_in','source':eid,'status':'输入案情指派，非已认定'})
        elif e.get('actor'):exceptions.append({'type':'unknown_actor','event_id':eid,'actor':e['actor']})
        for ref in node['source_refs']:
            did=str(ref)
            if did not in docs:
                if 'source:'+did not in {n['id'] for n in nodes}:
                    nodes.append({'id':'source:'+did,'kind':'evidence','status':'document_not_loaded'})
                exceptions.append({'type':'evidence_reference_not_loaded','event_id':eid,'source_ref':did})
            tier=_evidence_document_tier(docs[did]) if did in docs else 'not_loaded'
            decision=resolved.get(did,{})
            edges.append({'from':'source:'+did,'to':node['id'],
                 'kind':'cited_for_event','source':did,
                 'source_root':docs[did].source_root if did in docs else None,
                 'original_document_loaded':bool(tier=='source_material_present' or decision.get('original_doc_ids')),
                 'source_tier':tier,
                 'truth_for_calculation':'user_fact_assumed_true',
                 'status':'事实按用户提供默认用于策略计算；证据可由原件进一步强化'})
        for rel in e.get('relations',[]) or []:
            if isinstance(rel,dict) and rel.get('from') and rel.get('to'):
                edges.append({'from':str(rel['from']),'to':str(rel['to']),
                  'kind':str(rel.get('type','related')),'source':eid,'status':'输入关系待证'})
        for domain in ('personal_criminal','unit_civil','discipline_organizational'):
            edges.append({'from':node['id'],'to':'domain:'+domain,
               'kind':'opens_review','status':'开放合法路径，非已满足构成要件',
               'source':eid,'evidence_refs':node['source_refs']})
    dated=sorted((n for n in event_nodes if n.get('time')),
                 key=lambda x:(str(x['time']),x['id']))
    for left,right in zip(dated,dated[1:]):
        if left['time']<right['time']:
            edges.append({'from':left['id'],'to':right['id'],
                          'kind':'occurred_before','source':'explicit_event_dates'})
    return {'nodes':nodes,'edges':edges,'exceptions':exceptions,
      'chronological_event_ids':[n['event_id'] for n in dated],
      'undated_event_ids':[n['event_id'] for n in event_nodes if not n.get('time')],
      'responsibility_domains':['personal_criminal','unit_civil','discipline_organizational'],
      'source_mode':'document_ids_bound_to_original_source_roots',
      'temporal_model':'deterministic_ordered_graph_not_trained_TGNN'}


def _link_signature(links:list[dict])->set[str]:
    return {str(l.get('relation') or l.get('kind') or l.get('type')) for l in links if isinstance(l,dict)}

def _safe_similarity(a:Iterable[str],b:Iterable[str])->float:
    x=set(map(str,a));y=set(map(str,b))
    return len(x&y)/max(1,len(x|y))

def joint_sparse_vector(case:dict)->dict[str,float]:
    """明确可见的联合查询向量：概念、结构、法律及裁判逻辑稀疏特征。"""
    from collections import Counter
    result=Counter()
    for field,prefix in (('factors','fact'),('issues','issue'),('norm_ids','norm'),
                         ('reasoning_edges','reason'),('event_types','time')):
        for v in case.get(field,[]) or []:result[prefix+':'+str(v)]+=1
    for link in case.get('relations',[]) or []:
        if isinstance(link,dict):result['relation:'+str(link.get('type') or link.get('kind') or link.get('relation'))]+=1
    return dict(result)


def cosine_joint_vector(a:dict[str,float],b:dict[str,float])->float:
    from math import sqrt
    if not a or not b:return 0.0
    dot=sum(v*b.get(k,0.0) for k,v in a.items())
    na=sqrt(sum(v*v for v in a.values()));nb=sqrt(sum(v*v for v in b.values()))
    return dot/(na*nb) if na*nb else 0.0


def cosine_dense_vector(a:list[float],b:list[float])->float:
    from math import sqrt,isfinite
    if not a or len(a)!=len(b) or any(not isinstance(v,(int,float)) or not isfinite(v) for v in a+b):
        raise ValueError('embedding must be same-dimensional finite numeric vectors')
    d=sum(x*y for x,y in zip(a,b));na=sqrt(sum(x*x for x in a));nb=sqrt(sum(x*x for x in b))
    return d/(na*nb) if na*nb else 0.0


def rank_causal_consistent_cases(target:dict, cases:list[dict], *,weights:dict|None=None)->list[dict]:
    """以事实、命题、关系、裁判推理、版本和时序同时筛选；反方类案继续保留。"""
    w=weights or {'facts':0.30,'issues':0.20,'relations':0.16,'reasoning':0.16,'norms':0.08,'temporal':0.10}
    if any(not isinstance(v,(int,float)) or v<0 for v in w.values()) or sum(w.values())<=0:
        raise ValueError('invalid joint weights')
    ret=[];target_rel=_link_signature(target.get('relations',[]))
    for c in cases:
        if not isinstance(c,dict):continue
        cs={'facts':_safe_similarity(target.get('factors',[]),c.get('factors',[])),
            'issues':_safe_similarity(target.get('issues',[]),c.get('issues',[])),
            'relations':_safe_similarity(target_rel,_link_signature(c.get('relations',[]))),
            'reasoning':_safe_similarity(target.get('reasoning_edges',[]),c.get('reasoning_edges',[])),
            'norms':_safe_similarity(target.get('norm_ids',[]),c.get('norm_ids',[])),
            'temporal':_safe_similarity(target.get('event_types',[]),c.get('event_types',[]))}
        invalid=[];known=set(map(str,c.get('fact_ids',[])))
        for edge in c.get('reasoning_links',[]) or []:
            if not isinstance(edge,dict) or not edge.get('fact_id') or not edge.get('outcome_id'):
                invalid.append('reasoning_edge_missing_endpoint');continue
            if str(edge['fact_id']) not in known:invalid.append('reasoning_fact_unanchored')
        for a in c.get('source_spans',[]) or []:
            if not isinstance(a,dict) or not a.get('doc_id') or not isinstance(a.get('start'),int):
                invalid.append('source_span_incomplete')
        order=c.get('event_dates') or []
        if any(str(order[i])>str(order[i+1]) for i in range(len(order)-1)):
            invalid.append('candidate_temporal_order_inverted')
        sparse=cosine_joint_vector(joint_sparse_vector(target),joint_sparse_vector(c))
        dense=None
        if isinstance(target.get('embedding'),list) and isinstance(c.get('embedding'),list):
            dense=cosine_dense_vector(target['embedding'],c['embedding'])
        # 决定性事实差异公开展示；缺项启动取证比较，不自动认定目标不满足构成要件。
        t=set(map(str,target.get('factors',[])));source=set(map(str,c.get('factors',[])))
        decisive=set(map(str,c.get('decisive_factors',[])))
        diff=sorted(decisive-t);extras=sorted(t-source)
        score=sum(w.get(k,0)*v for k,v in cs.items())/sum(w.values())
        ret.append({'id':c.get('id'),'score':round(score,5),
          'components':{k:round(v,5) for k,v in cs.items()},
          'joint_sparse_vector_cosine':round(sparse,5),
          'provided_dense_embedding_cosine':None if dense is None else round(dense,5),
          'causal_logic_flags':sorted(set(invalid)),'logic_consistent_on_supplied_data':not invalid,
          'decisive_facts_in_case_not_yet_shown_in_target':diff,
          'target_facts_unreported_in_case':extras,
          'distinctive_fact_questions':[{'fact':f,'question':'核原始材料是否存在该决定性事实；同时查看其出现时点与裁判说理'} for f in diff],
          'opposing_outcome_retained':bool(target.get('desired_outcome') and c.get('outcome')!=target['desired_outcome']),
          'candidate_source_tier':c.get('source_tier'),'court_tier':c.get('court_tier'),
          'url':c.get('url') if c.get('source_original_verified') else None,
          'result':c.get('outcome'),'purpose':'不同裁判需检查事实条件与理由，非胜诉概率',
          'method':'auditable_multi_axis_graph_reranking_not_trained_GNN'})
    return sorted(ret,key=lambda z:(bool(z['causal_logic_flags']),-z['score'],str(z['id'])))


def mine_case_associations(cases:list[dict], antecedent:list[str], outcome:str)->dict:
    """只计算样本条件频率，非法律因果、非胜诉概率；同源样本不重复计数。"""
    unique={}; discarded=[]
    for c in cases:
        if not isinstance(c,dict):continue
        rid=c.get('source_root') or c.get('id')
        if not rid:discarded.append('missing_source_root');continue
        if rid in unique:discarded.append('same_source_root_merged');continue
        unique[rid]=c
    n=len(unique);matched=[c for c in unique.values() if set(antecedent)<=set(c.get('factors',[]))]
    successes=[c for c in matched if c.get('outcome')==outcome]
    return {'sample_size':n,'matching_cases':len(matched),'matched_outcome_cases':len(successes),
        'support':(len(matched)/n if n else None),
        'conditional_frequency':(len(successes)/len(matched) if matched else None),
        'discarded':discarded, 'status':'描述性样本关联，需控制选案偏差、变量、法律版本；非因果及个案胜诉概率'}

def audit_generated_document(body:str, claims:list[dict],documents:list[Document],norms:list[dict],graph:dict)->list[dict]:
    """第二层一致性审查：精确定位、不给模型无依据改写用户事实的权力。"""
    suggestions=[];normindex={n['id']:n for n in norms if isinstance(n,dict) and n.get('id')}
    edges={(e.get('from'),e.get('to'),e.get('kind')) for e in graph.get('edges',[]) if isinstance(e,dict)}
    for i,claim in enumerate(claims):
        if not isinstance(claim,dict):continue
        text=str(claim.get('text') or ''); at=body.find(text) if text else -1
        if at<0:continue
        problem=None;resolution=None;status=''
        for source in claim.get('source_anchors',[]) or []:
            if not isinstance(source,dict):continue
            d=next((d for d in documents if d.doc_id==source.get('doc_id')),None)
            st,en=source.get('start'),source.get('end')
            if d is None or not isinstance(st,int) or not isinstance(en,int) or not 0<=st<=en<=len(d.body):
                problem='source_span_not_recoverable';resolution='回查原始文件区间，不改写已发生事实';break
            if 'exact' in source and d.body[st:en]!=source['exact']:
                problem='source_quote_mismatch';resolution='回查准确原文，保留原诉求';break
        if not problem:
            for nid in claim.get('norm_ids',[]) or []:
                if nid not in normindex:
                    problem='norm_id_unlinked';resolution='检索具体法条并核对版本，不直接删除有利主张';break
                dt=claim.get('event_date');state=norm_version_status(normindex[nid],dt)
                if state in ('expired_at_event','not_effective_yet'):
                    problem='norm_not_effective_at_event';resolution='核行为时有效条文，考虑当前程序适用规范';break
        if not problem and claim.get('relation'):
            rel=claim['relation'];link=(rel.get('from'),rel.get('to'),rel.get('kind'))
            if link not in edges:
                problem='unmapped_relation_not_disproved';resolution='寻找原始事实节点和证据，图谱缺边不能自动否定新关系'
        if problem:
            suggestions.append({'id':'QC'+str(i+1),'start':at,'end':at+len(text),'exact_original':text,
              'problem':problem,'proposal':resolution,'action':'review_only_no_auto_rewrite','applied':False})
    return suggestions


def rank_comparable_cases(cases:list[dict],required_factors:list[str],*,target_court_ancestors:Iterable[str]=(),
                          weights:Mapping[str,float]|None=None)->list[dict]:
    """事实、案例来源、法院层级分列排序；上级普通裁判不自动具有指导案例效力。"""
    weights=dict(weights or {'facts':0.6,'source':0.25,'court':0.15})
    if any(v<0 for v in weights.values()) or sum(weights.values())<=0:raise ValueError('invalid ranking weights')
    ancestors=set(target_court_ancestors);out=[]
    for c in cases:
        fs=set(map(str,c.get('factors',[])));q=set(map(str,required_factors))
        hit=sorted(fs&q);missing=sorted(q-fs)
        fact=len(hit)/max(1,len(q));src=SOURCE_TIERS.get(c.get('source_tier','ordinary_judgment'),1)/6
        court=COURT_TIERS.get(c.get('court_tier','basic'),1)/5
        local=1 if c.get('court_id') in ancestors else 0
        hierarchy=min(1,court*0.65+local*0.35)
        score=(weights.get('facts',0)*fact+weights.get('source',0)*src+weights.get('court',0)*hierarchy)/sum(weights.values())
        out.append({'id':c.get('id'),'title':c.get('title'),'url':c.get('url'),'score':round(score,5),
          'fact_score':round(fact,5),'source_score':round(src,5),'court_score':round(hierarchy,5),
          'common_factors':hit,'missing_factors':missing,
          'reason_spans':c.get('reason_spans',[]),'fact_spans':c.get('fact_spans',[]),
          'case_status':'guiding_case_requires_reference' if c.get('source_tier')=='guiding_case' else 'persuasive_only_no_automatic_binding',
          'usable_as_authority':bool(c.get('url') and c.get('source_original_verified'))})
    return sorted(out,key=lambda r:(-r['score'],-r['fact_score'],str(r['id'])))

def apply_review_rules(facts:list[dict],rules:list[dict])->dict:
    """按同一主体或事件对应标签，不把A的行为和B的情节拼成法律构成。"""
    evaluations=[];norms_used=set()
    for rule in rules:
        if not rule.get('id') or not rule.get('issue'):raise ValueError('rule must have id and issue')
        required=set(rule.get('required_fact_tags',[])); forbidden=set(rule.get('forbidden_fact_tags',[]))
        # scope='case' 须显式声明；默认按主体聚合，仅无自然人主体的事实进入单位层。
        scope=rule.get('scope','actor')
        if scope not in ('actor','event','case'):raise ValueError('invalid rule scope')
        groups={}
        for fact in facts:
            if scope=='case':key='CASE'
            elif scope=='event':key=str(fact.get('event_id') or fact.get('id') or 'UNKNOWN')
            else:key=str(fact.get('actor_id') or fact.get('subject_id') or fact.get('organization_id') or 'UNATTRIBUTED')
            groups.setdefault(key,[]).append(fact)
        groups=groups or {'UNATTRIBUTED':[]}
        for subject,items in groups.items():
            tagged={str(t) for f in items for t in f.get('tags',[])}
            matched=required<=tagged and not forbidden&tagged
            linked=sorted({str(f['id']) for f in items if f.get('id') and required&set(f.get('tags',[]))})
            if matched:norms_used.update(rule.get('norm_ids',[]))
            evaluations.append({'rule_id':rule['id'],'subject_or_event':subject,'scope':scope,
              'issue':rule['issue'],'triggered':matched,'supporting_fact_ids':linked,
              'norm_ids':rule.get('norm_ids',[]) if matched else [],
              'preferred_position':rule.get('preferred_position') if matched else None,
              'alternative_position':rule.get('alternative_position') if matched else None,
              'status':'待结合来源与真实规则判断' if matched else '未触发，不排除其他责任路径'})
    return {'evaluations':evaluations,'norm_ids_to_verify':sorted(norms_used),'preserves_parallel_liability':True}

def locate_document_revision(body:str,rule_results:dict,slots:list[dict])->list[dict]:
    """修订意见精确关联既有文书位置；默认只提供建议，不自动覆盖原文。"""
    proposals=[]
    for s in slots:
        a,b=s.get('start'),s.get('end')
        if not isinstance(a,int) or not isinstance(b,int) or not 0<=a<=b<=len(body):raise ValueError('invalid document span')
        rid=s.get('rule_id');m=next((r for r in rule_results['evaluations'] if r['rule_id']==rid and r['triggered']),None)
        if m:
            proposals.append({'rule_id':rid,'start':a,'end':b,'exact_original':body[a:b],
                              'preferred_position':m['preferred_position'],'alternative_position':m['alternative_position'],
                              'approval':'pending_user_or_counsel_confirmation','applied':False})
    return proposals


def build_event_evidence_index(case:dict, documents:list[Document])->dict:
    """逐事件可复用的来源依赖索引；不同责任路径共享同一原始事实。"""
    import hashlib,json
    docmap={d.doc_id:d for d in documents}
    resolved=resolve_evidence_refs(case,documents)['items']
    roots={}; assessments={}
    for event in case.get('events',[]) or []:
        if not isinstance(event,dict) or not event.get('id'):continue
        eid=str(event['id']);refs=list(map(str,event.get('evidence_refs') or []))
        known=sorted(set(r for r in refs if r in docmap))
        originals=sorted(set(did for ref in refs for did in resolved.get(ref,{}).get('original_doc_ids',[])))
        roots[eid]=sorted(set(docmap[r].source_root for r in originals if r in docmap))
        canonical=json.dumps({'actor':event.get('actor'),'kind':event.get('kind'),
            'time':event.get('time'),'description':event.get('description'),
            'refs':refs,'tags':event.get('tags',[])},ensure_ascii=False,sort_keys=True,default=str)
        docstate='|'.join(r+':'+docmap[r].source_root+':'+hashlib.sha256(docmap[r].body.encode()).hexdigest() for r in known)
        docstate+='|'+json.dumps([resolved.get(r,{}) for r in refs],sort_keys=True,ensure_ascii=False,default=str)
        actor_record=(case.get('actors') or {}).get(event.get('actor'),{})
        fingerprint=hashlib.sha256((canonical+'|'+docstate+'|'+json.dumps(actor_record,sort_keys=True,ensure_ascii=False,default=str)).encode()).hexdigest()
        assessments[eid]={'fingerprint':fingerprint,'event_id':eid,'actor':event.get('actor'),
          'source_refs':refs,'independent_source_root_groups':roots[eid],
          'missing_loaded_documents':sorted(r for r in refs if not resolved.get(r,{}).get('original_doc_ids')),
          'evidence_resolution':{r:resolved.get(r) for r in refs},
          'user_fact_operator':'assumed_true_for_analysis_even_if_original_unavailable',
          'domains':['personal_criminal','unit_civil','discipline_organizational'],
          'status':'控方用户事实直接作为分析算子；原件作为独立证明强度与可提交依据另追索'}
    return {'event_assessments':assessments,'source_roots_by_event':roots}


def update_evidence_index(previous_index:dict,case:dict,documents:list[Document])->dict:
    """确实复用未变化事件的证据审查缓存，仅对受影响事件重建索引。"""
    current=build_event_evidence_index(case,documents)
    previous=(previous_index or {}).get('event_assessments',{})
    result={};reused=[];recomputed=[]
    for eid,now in current['event_assessments'].items():
        old=previous.get(eid)
        if isinstance(old,dict) and old.get('fingerprint')==now['fingerprint']:
            result[eid]=old;reused.append(eid)
        else:result[eid]=now;recomputed.append(eid)
    removed=sorted(set(previous)-set(result))
    affected=bool(recomputed or removed)
    return {'event_assessments':result,'source_roots_by_event':current['source_roots_by_event'],
        'reused_event_ids':reused,'recomputed_event_ids':recomputed,
        'removed_event_ids':removed,
        'dependent_outputs_to_refresh':(['fact_time_graph','legal_issue_mapping',
           'case_ranking','draft_consistency'] if affected else []),
        'scope':'event-evidence-index incrementally reused; downstream full workflow not claimed incremental'}


def audit_responsibility_coverage(case:dict,graph:dict, draft_body:str='')->dict:
    """同一事件打开多种责任审查，判据为路径没有在中间结果被意外关闭。"""
    domains=tuple(graph.get('responsibility_domains',[]))
    nodes=[n for n in graph.get('nodes',[]) if n.get('kind')=='event']
    review_edges={(e.get('from'),e.get('to')) for e in graph.get('edges',[]) if e.get('kind')=='opens_review'}
    losses=[]
    for event in nodes:
        for domain in domains:
            if (event['id'],'domain:'+domain) not in review_edges:
                losses.append({'event_id':event['event_id'],'lost_domain':domain,
                     'remedy':'从同一事实恢复该责任候选；不因另外两轨判断关闭'})
    preserved=not losses and set(domains)=={'personal_criminal','unit_civil','discipline_organizational'}
    # 生成文书仍以用户诉求为主，未写全三轨只提示人工审查，不自动拼凑法律结论。
    covered={
      'personal_criminal':bool(re.search('刑事|犯罪|刑责|控告',draft_body)),
      'unit_civil':bool(re.search('民事|表见代理|职务代理|医院责任|单位责任|承担责任',draft_body)),
      'discipline_organizational':bool(re.search('纪检|监察|党纪|组织责任|政治工作|军队保卫',draft_body))}
    return {'paths_open':list(domains),'same_event_cross_domain_edges_complete':preserved,
       'lost_edges':losses,'draft_domain_mentions':covered if draft_body else None,
       'draft_status':'根据具体文种、己方目标确定是否需要涵盖全部责任；不得自动添加指控',
       'repair_mode':'only_actual_missing_runtime_links'}



# Unified evidence/legal verification phase, folded into the existing research packet.
# Research/Audit/Adjudication are auditable software phases, not claims of independent LLMs.
def _knowledge_source_type(kind:str)->str:
    if kind in ('statute','regulation','judicial_interpretation','judicial_normative'):return 'norm'
    if kind in ('judgment','guiding_case','reference_case','gazette_case','typical_case'):return 'case'
    if kind in ('expert','guide','commentary'):return 'commentary'
    if kind == 'administrative_decision':return 'administrative'
    return 'unsupported'


def _retrieval_evidence_ledger(case:dict,graph:dict)->dict:
    """LegalGraphRAG-inspired hierarchy and three visible verification phases; no external model call.

    Source-typed, source-root aware retrieval. A valid link is not proof that a page was opened.
    """
    records=case.get('legal_sources',[]) or []
    if not isinstance(records,list):raise ValueError('legal_sources must be list')
    issues=case.get('legal_issues',[]) or []
    query=' '.join([str(case.get('claim') or case.get('protected_goal') or '')]+[str(x) for x in issues])
    events={n['event_id']:n for n in graph.get('nodes',[]) if n.get('kind')=='event'}
    indexed=[];problems=[];seen_ids=set(); roots={}
    for raw in records:
        if not isinstance(raw,dict):problems.append({'issue':'invalid_source_record'});continue
        sid=raw.get('id');kind=_knowledge_source_type(str(raw.get('kind','')))
        if not sid or sid in seen_ids or kind=='unsupported':
            problems.append({'issue':'source_identity_or_type','source_id':sid});continue
        seen_ids.add(sid)
        body=raw.get('body') or '';quote=raw.get('quote') or '';url=raw.get('url')
        if not isinstance(body,str) or not isinstance(quote,str):
            problems.append({'issue':'invalid_original_text','source_id':sid});continue
        at=body.find(quote) if quote else -1
        verified_local=at>=0
        if quote and at<0:problems.append({'issue':'quote_not_in_supplied_original','source_id':sid})
        if not quote:problems.append({'issue':'no_verifiable_quote','source_id':sid})
        # No synonym fabrications: only actual term occurrences and explicitly declared links.
        terms=[str(t) for t in raw.get('search_terms',[]) if t]
        explicit=set(map(str,raw.get('linked_events',[]) or []))
        attached=sorted(explicit & set(events))
        for missing in sorted(explicit-set(events)):
            problems.append({'issue':'linked_event_not_found','source_id':sid,'event_id':missing})
        match_tokens=sum(1 for term in terms if term in query)
        # Three channels: exact original wording, user-confirmed semantic expansion, explicit graph links.
        # Expansion terms are candidate retrieval terms, not model-invented facts or embeddings.
        semantic_terms=[str(t) for t in case.get('retrieval_expansions',[]) or [] if t]
        semantic_hits=sum(1 for term in terms if term in semantic_terms)
        matched_issues=[str(t) for t in raw.get('linked_questions',[]) or [] if str(t) in set(map(str,issues))]
        srcroot=str(raw.get('source_root') or sid)
        roots.setdefault(srcroot,[]).append(sid)
        detail={'source_id':sid,'type':kind,'original_type':raw.get('kind'),
          'source_root':srcroot,'title':raw.get('title'), 'article_or_number':raw.get('article_or_number'),
          'linked_events':attached,'linked_questions':matched_issues,
          'retrieval_score':2*len(attached)+2*len(matched_issues)+match_tokens+semantic_hits,
          'retrieval_channels':{'original_keyword':match_tokens,'verified_query_expansions':semantic_hits,
             'declared_graph_links':len(attached)+len(matched_issues)},
          'verification':('original_excerpt_locally_matched' if verified_local else 'candidate_unverified'),
          'exact_quote':quote if verified_local else None,'body_span':[at,at+len(quote)] if verified_local else None,
          'url':url if isinstance(url,str) and url.startswith('https://') else None,
          'webpage_opened':False,'effective_from':raw.get('effective_from'),
          'effective_to':raw.get('effective_to'), 'declared_related_sources':list(raw.get('related_source_ids',[]) or [])}
        indexed.append(detail)
    indexed.sort(key=lambda a:(-a['retrieval_score'],a['source_id']))
    # Every link explicitly exists; no unobserved law-to-fact edge is invented.
    layers={'fact_event':[{'id':n['id'],'time':n.get('time')} for n in graph.get('nodes',[]) if n.get('kind')=='event'],
       'legal_issue':[{'name':str(x)} for x in issues],
       'norm':[z['source_id'] for z in indexed if z['type']=='norm'],
       'case':[z['source_id'] for z in indexed if z['type']=='case'],
       'commentary':[z['source_id'] for z in indexed if z['type']=='commentary']}
    edges=[{'from':'event:'+event,'to':'source:'+z['source_id'],'relationship':'declared_legal_reference'}
           for z in indexed for event in z['linked_events']]
    for z in indexed:
        for target in z['declared_related_sources']:
            if target not in seen_ids:
                problems.append({'issue':'linked_legal_source_not_found','source_id':z['source_id'],'target':target})
            else:
                edges.append({'from':'source:'+z['source_id'],'to':'source:'+target,
                              'relationship':'declared_source_relation_not_legal_precedence'})
    # An article referenced by an expert remains commentary, never becomes a statute.
    verified=[z for z in indexed if z['verification']=='original_excerpt_locally_matched']
    return {'researcher_candidates':indexed,'auditor_confirmed_local_excerpts':verified,
       'adjudicator_source_ids':[z['source_id'] for z in verified],
       'layers':layers,'edges':edges,'source_root_groups':roots,'anomalies':problems,
       'source_count':len(indexed),'locally_verified_count':len(verified),
       'external_calls_executed':False,
       'status':'本地原文摘录核对；法条效力、法院原文与链接仍须从权威原址核验'}


def _same_issue_evidence_audit(case:dict,documents:list[Document])->list[dict]:
    """Only audit explicit opposing claims about the SAME fact, actor and time; source-root counts kept separate."""
    facts=case.get('evidence_assertions',[]) or []
    if not isinstance(facts,list):raise ValueError('evidence_assertions must be list')
    by_key={};docs={d.doc_id:d for d in documents};exceptions=[]
    for a in facts:
        if not isinstance(a,dict):continue
        key=tuple(str(a.get(k) or '') for k in ('issue_id','actor_id','event_id','fact_time'))
        if not key[0]:continue
        doc=docs.get(a.get('doc_id'))
        start,end=a.get('start'),a.get('end');exact=a.get('exact')
        valid=(doc is not None and isinstance(start,int) and isinstance(end,int) and
            0<=start<end<=len(doc.body) and exact==doc.body[start:end])
        if not valid:
            exceptions.append({'type':'evidence_quote_unverified','issue_id':key[0],'doc_id':a.get('doc_id')});continue
        status=str(a.get('polarity') or '')
        by_key.setdefault(key,[]).append({'doc_id':doc.doc_id,'source_root':doc.source_root,'polarity':status,
                                           'span':[start,end],'exact':exact})
    for key,items in by_key.items():
        polarities={x['polarity'] for x in items}
        if {'supports','opposes'}<=polarities:
            exceptions.append({'type':'same_fact_opposing_evidence','issue_id':key[0],
              'actor_id':key[1],'event_id':key[2],'fact_time':key[3],
              'source_roots':sorted({z['source_root'] for z in items}),
              'source_excerpts':items,
              'better_action':'先保留两组原文；核同一主体、同一时点、形成过程及独立来源，再针对争点申请调查取证'})
    return exceptions


def _procedure_stage_comparison(case:dict)->list[dict]:
    """Shanghai procuratorial multi-agent inspired: compare stages without guessing errors or jurisdictions."""
    stages=case.get('procedure_records',[]) or []
    if not isinstance(stages,list):raise ValueError('procedure_records must be list')
    by_key={}
    for r in stages:
        if not isinstance(r,dict) or not r.get('event_id') or not r.get('stage'):continue
        key=(str(r['event_id']),str(r.get('field') or '认定'))
        by_key.setdefault(key,[]).append({'stage':str(r['stage']),'position':str(r.get('position') or ''),
          'source_id':r.get('source_id'),'time':r.get('time')})
    return [{'event_id':key[0],'issue':key[1],'stage_positions':vals,
      'difference':'同一事项阶段表述不同，须原文核对，非自动认定程序违法',
      'action':'将前后文书、形成时间、证据变化与理由逐项对应'}
        for key,vals in by_key.items() if len({v['position'] for v in vals})>1]


def _syllogism_rule_check(case:dict, ledger:dict,graph:dict,documents:list[Document])->list[dict]:
    """DISC-LawLLM-inspired explainable major/minor/consequence; no unsupported guilt judgments."""
    specs=case.get('legal_rule_checks',[]) or []
    if not isinstance(specs,list):raise ValueError('legal_rule_checks must be list')
    sources={a['source_id']:a for a in ledger['researcher_candidates']}
    facts={str(f['id']):f for f in case.get('fact_assertions',[]) or [] if isinstance(f,dict) and f.get('id')}
    existing_events={n['event_id'] for n in graph.get('nodes',[]) if n.get('kind')=='event'}
    doc_index={d.doc_id:d for d in documents}
    def anchored_assertion(f):
        anchors=f.get('verified_original_anchors') or []
        if not isinstance(anchors,list) or not anchors:return False
        for a in anchors:
            if not isinstance(a,dict):return False
            doc=doc_index.get(a.get('doc_id'))
            start,end=a.get('start'),a.get('end')
            if doc is None or not isinstance(start,int) or not isinstance(end,int) or not (0<=start<end<=len(doc.body)):
                return False
            if doc.body[start:end]!=a.get('exact'):return False
        return True
    result=[]
    for item in specs:
        if not isinstance(item,dict):continue
        sid=item.get('norm_source_id');source=sources.get(sid)
        conditions=[str(x) for x in item.get('required_fact_ids',[]) or []]
        missing=[f for f in conditions if f not in facts]
        present=[f for f in conditions if f in facts and facts[f].get('status') in ('supported','established')]
        denied=[f for f in conditions if f in facts and facts[f].get('status')=='opposed']
        # "supported" is a caller's characterization, never independent evidence.
        unanchored=[f for f in present if not anchored_assertion(facts[f])]
        invalid_event=[facts[f].get('event_id') for f in conditions if f in facts and facts[f].get('event_id') not in existing_events]
        result.append({'id':item.get('id'),'domain':item.get('domain'),'major_premise_source':sid,
          'norm_local_excerpt_verified':bool(source and source['type']=='norm' and source['verification']=='original_excerpt_locally_matched'),
          'minor_premise_supported_ids':present,'unanchored_premises':unanchored,'missing_conditions':missing,
          'opposed_conditions':denied,'invalid_fact_event_links':invalid_event,
          'proposed_effect':item.get('effect'),
          'conclusion_status':'conditional_issue_for_legal_review',
          'reason':'法律效力、行为时版本及实际要件须另核；事实支持不自动构成法律责任'})
    return result

def analyze_research_packet(case:dict,documents:list[Document])->dict:
    """统一研究包：不重跑民刑主引擎，只返回可供原治理入口复用的有来源片段与规则结果。"""
    _source_session(documents)
    goal=str(case.get('claim') or case.get('protected_goal') or case.get('question') or '')
    if not goal.strip():raise ValueError('missing protected goal')
    qs=query_plan(goal,goal,expansion_terms=case.get('retrieval_expansions',[]))
    keyweights=case.get('keyword_weights') or {'单位实际履行':2.0,'合理信赖':2.0,'表见代理':1.5}
    judgments=[d for d in documents if d.doc_type in ('判决书','裁定书','judgment')]
    search=[search_judgment(d,keyweights,section_weights=case.get('section_weights')) for d in judgments]
    timelines={d.doc_id:judgment_timeline(d) for d in judgments}
    traces=[reverse_holding_trace(d,keyweights) for d in judgments]
    element_questions=generate_element_questions(case,documents)
    # Once the evidence index is seen, seek original material before discussing its strength;
    # absence of the original never blocks the user's facts as inputs to strategic reasoning.
    original_pursuit=resolve_evidence_refs(case,documents)
    fact_graph=build_fact_time_graph(case,documents)
    evidence_index=build_event_evidence_index(case,documents)
    responsibility_audit=audit_responsibility_coverage(case,fact_graph,case.get('draft_body',''))
    # One graph, multiple research roles: findings never close the other legal branches.
    evidence_audit=_same_issue_evidence_audit(case,documents)
    legal_research=_retrieval_evidence_ledger(case,fact_graph)
    staged_differences=_procedure_stage_comparison(case)
    rule_checks=_syllogism_rule_check(case,legal_research,fact_graph,documents)
    src_case=case.get('comparison_cases',[])
    ranks=rank_comparable_cases(src_case,case.get('comparison_factors',[]),
                target_court_ancestors=case.get('target_court_ancestors',[]),weights=case.get('case_rank_weights'))
    joint_target=case.get('joint_query') or {'factors':case.get('comparison_factors',[]),
        'issues':case.get('legal_issues',[]),'relations':case.get('fact_relations',[]),
        'reasoning_edges':case.get('reasoning_edges',[]),'norm_ids':case.get('norm_ids',[])}
    graph_candidates=rank_causal_consistent_cases(joint_target,src_case,weights=case.get('joint_query_weights'))
    associations=[]
    for spec in case.get('association_queries',[]) or []:
        if isinstance(spec,dict) and spec.get('outcome'):
            associations.append(mine_case_associations(src_case,spec.get('antecedent',[]),spec['outcome']))
    law=law_relationship_graph(case.get('legal_nodes',[]),case.get('legal_edges',[]),case.get('events',[]))
    r=apply_review_rules(case.get('fact_tags',[]),case.get('review_rules',[]))
    edits={key:locate_document_revision(next((d.body for d in documents if d.doc_id==key),''),r,slots)
           for key,slots in case.get('document_revision_slots',{}).items()}
    quality=audit_generated_document(case.get('draft_body',''),case.get('draft_claims',[]),
       documents,case.get('legal_nodes',[]),fact_graph) if case.get('draft_body') else []
    return {'evidence_fact_exceptions':evidence_audit,'research_audit_adjudication':legal_research,
            'procedure_stage_differences':staged_differences,'legal_syllogisms':rule_checks,
            'dynamic_element_questions':element_questions,'fact_time_graph':fact_graph,
            'event_evidence_index':evidence_index,'original_evidence_pursuit':original_pursuit,
            'responsibility_consistency':responsibility_audit,
            'joint_case_ranking':graph_candidates,'case_associations':associations,
            'draft_consistency_review':quality,'locked_goal':qs.locked_goal,'query_plan':qs,
            'judgment_search':search,'judgment_timelines':timelines,'reverse_decision_traces':traces,
            'ranked_cases':ranks,'law_graph':law,'review_rules':r,'document_revision_proposals':edits,
            'responsibility_paths_preserved':['个人刑责','单位民事责任','组织及纪律监察责任'],
            'case_original_documents':[{ 'doc_id':d.doc_id,'source_root':d.source_root} for d in documents],
            'status':'本地原文处理已执行；在线法条/类案来源须另核验；文书修改尚未提交'}

def run_unified_case(case:dict)->dict:
    """供插件调用的唯一综合执行入口：治理旧主引擎＋当前研究核心，同案同源不互相关闭。"""
    from pathlib import Path
    import importlib.util
    import sys
    source=Path(__file__).with_name('governance_linker.py')
    spec=importlib.util.spec_from_file_location('jwz_existing_governance',source)
    engine=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)
    documents=[]
    for raw in case.get('documents',[]) or []:
        if isinstance(raw,dict) and raw.get('doc_id') and isinstance(raw.get('body'),str):
            documents.append(Document(str(raw['doc_id']),raw['body'],
                str(raw.get('source_root') or raw['doc_id']),
                str(raw.get('doc_type') or '未分类'),str(raw.get('date') or '未核实')))
    governance=engine.build_parallel_review(case)
    research=analyze_research_packet(case,documents)
    if isinstance(case.get('previous_event_evidence_index'),dict):
        research['incremental_evidence_review']=update_evidence_index(case['previous_event_evidence_index'],case,documents)
    return {'core':governance,'research':research,
        'protected_goal':case.get('claim') or case.get('protected_goal') or case.get('question'),
        'same_fact_network':True,'path_separation':['个人刑事','单位民事','组织党纪监察'],
        'recovery':'运行冲突由既有治理引擎处理；证据差异由研究层回原文核查'}


def _json_safe(value):
    from dataclasses import asdict,is_dataclass
    if is_dataclass(value):return _json_safe(asdict(value))
    if isinstance(value,dict):return {str(k):_json_safe(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [_json_safe(v) for v in value]
    return value


def main():
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description='见薇知著：原事实网络＋Alpha事实图谱一体化研究')
    p.add_argument('--input',required=True);p.add_argument('--full',action='store_true');p.add_argument('--output')
    args=p.parse_args()
    case=json.loads(Path(args.input).read_text(encoding='utf-8'))
    r=run_unified_case(case)
    if args.full: result=_json_safe(r)
    else:
        research=r['research'];core=r['core']
        result={'protected_goal':r['protected_goal'],'case_core':core.get('compact_case_view',{}),
                'alpha':{'element_questions':[{'field':q['field'],
                              'original_document_count':len({a['doc_id'] for a in q['original_anchors']}),
                              'status':q['status']} for q in research['dynamic_element_questions']],
                         'events':research['fact_time_graph']['chronological_event_ids'],
                         'parallel_domains':research['responsibility_paths_preserved'],
                         'joint_case_rank':research['joint_case_ranking'],
                         'responsibility_consistency':research['responsibility_consistency'],
                         'evidence_index':{'events':len(research['event_evidence_index']['event_assessments']),
                            'originals_found':research['original_evidence_pursuit']['original_material_found_count'],
                            'originals_to_retrieve':research['original_evidence_pursuit']['retrieval_pending_count'],
                            'user_facts_default_true_for_analysis':True,
                            'same_root_not_double_counted':True},
                         'draft_corrections':research['draft_consistency_review'],
                         'quality_audit':{'local_legal_excerpts':research['research_audit_adjudication']['locally_verified_count'],
                          'evidence_exceptions':len(research['evidence_fact_exceptions']),
                          'procedure_differences':len(research['procedure_stage_differences']),
                          'legal_rule_checks':len(research['legal_syllogisms'])}},
                'limitations':'图谱及多轴规则评分真实运行；未部署/训练时序GNN、VAE或Alpha私有模型'}
    rendered=json.dumps(result,ensure_ascii=False,indent=2)
    if args.output:Path(args.output).write_text(rendered+'\n',encoding='utf-8')
    else:print(rendered)

if __name__=='__main__':main()
