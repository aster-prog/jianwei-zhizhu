"""Lossless source-level procedural report adapters for the existing action root.

A source reports a date/action or a relationship. It is not the event's factual
or legal truth. Only exact parsed, in-corpus text and explicit document scope
can support a record. No independent liability ledger or cross-case identity.
"""
from collections import defaultdict
from hashlib import sha256
from datetime import date
import json,re
import docket_intake as docket
import machine_context_corpus as machine

DATE=r'(?P<day>(?:19|20)\d{2}年\d{1,2}月\d{1,2}日)'
ISO_CN=re.compile(r'([二〇○零一三四五六七八九]{4})年([一二三四五六七八九十]{1,3})月([一二三四五六七八九十]{1,3})日')
WORD=r'[\u3400-\u9fffA-Za-z0-9·]{2,36}?'
DKEY=re.compile(r'[（(](?:19|20)\d{2}[）)][\u3400-\u9fffA-Za-z0-9]{1,25}?\d{1,8}号')
_NEG=re.compile(r'未曾|未能|未收到|未提交|未提出|否认|假设|如果|是否|可能|据称|涉嫌|引用|转述')
_QUOTE=re.compile(r'原告(?:称|诉称|认为)|赔偿请求人(?:称|主张|认为)|申请人(?:称|主张)|被告(?:辩称|称)|代理人(?:称|认为)')
# Avoid interpreting a label inside free text as a formal document author.
COURT=re.compile(r'(?m)^\s*([^\n\r：:《》]{2,45}?人民法院(?:赔偿委员会)?)\s*(?:\n|$)')
SIGN=re.compile(r'(?m)^\s*审[^\S\n]*判[^\S\n]*(长|员)[^\S\n]*([\u3400-\u9fff](?:[^\S\n]*[\u3400-\u9fff]){1,4})[^\S\n]*$')
ANSWER_SIGN=re.compile(r'答辩人[：:]\s*([^\n\r：:]{2,45}?人民法院)\s*(?:\r?\n|$)')
# Each grammar matches the reported procedural act, not mentions of a word.
PATTERNS=[
 ('FILING_ACCEPTANCE','COURT',re.compile(r'(?:本院|法院)(?:于|在)?'+DATE+r'(?P<filing_action>立案审查|立案受理|立案)')),
 ('WITHDRAWAL_REQUEST','APPLICANT',re.compile(DATE+r'[，,]?(?P<subject>(?:原告|申请人)?'+WORD+r')(?:向本院)?(?:提出撤诉申请|申请撤回本案起诉|申请撤诉|提出撤回起诉申请)')),
 ('WITHDRAWAL_REQUEST','APPLICANT',re.compile(r'(?P<subject>(?:原告|申请人)'+WORD+r')于'+DATE+r'(?:向本院)?(?:提出撤诉申请|申请撤回本案起诉|申请撤诉)')),
 ('PRESERVATION_RELEASE_REQUEST','APPLICANT',re.compile(DATE+r'[，,]?(?P<subject>'+WORD+r')(?:向本院|向法院)(?:提交|递交|提出)(?:《)?解除(?:财产)?保全(?:措施)?申请(?:书)?(?:》)?')),
 ('PRESERVATION_RELEASE_REQUEST','APPLICANT',re.compile(r'(?P<subject>'+WORD+r')(?:自述最早|自述|称最早|称)?于'+DATE+r'向本院申请解除')),
 ('PRESERVATION_RELEASE_ORDER','COURT',re.compile(r'(?:本院|法院)于'+DATE+r'(?:作出|出具)[^。；]{0,105}?(?:裁定解除|解除[^。；]{0,18}?裁定书)')),
 ('PRESERVATION_RELEASE_EXECUTION','COURT',re.compile(r'(?:本院|法院)于'+DATE+r'解除[^。；]{0,160}?保全措施')),
 ('PRESERVATION_ORDER','COURT',re.compile(r'(?:本院|法院)(?:于)?'+DATE+r'(?:作出|出具)[^。；]{0,65}?民事裁定书[，,]?(?:裁定|裁定对)[^。；]{0,90}?(?:冻结|查封)')),
 ('PROCEDURAL_MODE_CHANGE','COURT',re.compile(r'本案转为普通程序审理')),
]

def dig(x):return sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),default=str).encode()).hexdigest()
def sh(x):return sha256(x.encode()).hexdigest()
def compact_map(s):
    # Map normalized whitespace-only lookup back to immutable original spans.
    idx=[i for i,c in enumerate(s) if not c.isspace() and c!='\u200b']
    return ''.join(s[i] for i in idx),idx
def iso(s):
    q=re.fullmatch(r'(\d{4})年(\d{1,2})月(\d{1,2})日',s)
    try:
        if q:return date(*map(int,q.groups())).isoformat()
        q=ISO_CN.fullmatch(s)
        if q:
            tab={v:i for i,v in enumerate('零一二三四五六七八九')};tab.update({'〇':0,'○':0})
            y,m,d=q.groups()
            def n(x):
                if '十' not in x:return tab[x]
                a,b=x.split('十',1);return (tab.get(a,1)*10)+tab.get(b,0)
            return date(int(''.join(str(tab[v]) for v in y)),n(m),n(d)).isoformat()
    except (ValueError,KeyError):pass
    return None

def own(d):
    return docket.parse_docket(d.get('case_id') or docket.title_docket(d.get('title')) or '') or {}
def base_doc_type(d):
    title=str(d.get('title') or d.get('doc_type') or '')
    # Source metadata supports only documentary carrier type; text has to
    # demonstrate court/party voice or a disposition before reporting actions.
    if '答辩' in title and '代理意见' not in title:return 'DEFENSE'
    if any(v in title for v in ('代理意见','代理词','补充意见','起诉状','申请书','申诉书')):return 'PARTY'
    if '立案审批表' in title:return 'FILING_FORM'
    if '裁定' in title:return 'RULING'
    if '决定' in title:return 'DECISION'
    if '判决' in title:return 'JUDGMENT'
    return None
def span(source,field,idx,a,b):
    if not 0<=a<b<=len(idx):raise ValueError('bad source extent')
    lo,hi=idx[a],idx[b-1]+1
    cap=machine.capsule(source,field,lo,hi)
    return {'doc_id':source['doc_id'],'source_root':source['source_root'],'field_id':field['field_id'],
            'field_sha256':field['content_sha256'],'start':lo,'end':hi,'exact':field['exact_supplied_text'][lo:hi],
            'sha256':sh(field['exact_supplied_text'][lo:hi]),'page_numbers':cap.get('original_page_numbers',[]),
            'section_role':cap.get('section'),'context_sha256':cap.get('context_sha256'),
            'source_context':cap,'record_not_fact':True}
def checked_anchor(corpus,a):
    try:
        s=next(x for x in corpus['sources'] if x['doc_id']==a['doc_id'])
        f=next(x for x in s['machine_fields'] if x['field_id']==a['field_id'])
        t=f['exact_supplied_text'];lo,hi=a['start'],a['end']
        return (s['source_root']==a['source_root'] and f['content_sha256']==a['field_sha256'] and
                0<=lo<hi<=len(t) and t[lo:hi]==a['exact'] and sh(t[lo:hi])==a['sha256'])
    except (StopIteration,KeyError,TypeError):return False
def references(text):
    vals=[]
    for m in DKEY.finditer(text):
        d=docket.parse_docket(m.group())
        if d and d.get('type_code') and d.get('normalized_docket'):
            vals.append((d['normalized_docket'],d['type_code'],m.start(),m.end()))
    return vals
def _target(typ,cid,refs,a,b,text):
    accepted=('民初','民终','民再','民特','商初') if typ in ('WITHDRAWAL_REQUEST','FILING_ACCEPTANCE','PROCEDURAL_MODE_CHANGE') else ('执保','执','执恢','民保令')
    choices={i for i,k,lo,hi in refs if k in accepted}
    own_d=docket.parse_docket(cid);own_id=own_d['normalized_docket'] if own_d and own_d.get('type_code') in accepted else None
    if own_id:choices.add(own_id)
    if len(choices)==1:return next(iter(choices)),None
    # A compensation decision may separately describe more than one
    # preservation docket. A specific, unique reference in the same complete
    # recorded matter can refine the scope without claiming the dates are
    # proven, the parties identical, or the underlying legal effect. Never
    # choose the nearest docket by distance. No cross-sentence invention.
    if len(choices)<2 or typ not in ('PRESERVATION_RELEASE_REQUEST','PRESERVATION_RELEASE_ORDER','PRESERVATION_RELEASE_EXECUTION','PRESERVATION_ORDER'):
        return None,None
    lo=max(text.rfind(mark,0,a) for mark in '。！？')+1
    stops=[i for mark in '。！？' if (i:=text.find(mark,b))>=0]
    hi=min(stops)+1 if stops else len(text)
    local=[(i,k,x,y) for i,k,x,y in refs if k in accepted and lo<=x<y<=hi]
    local_choices={v[0] for v in local}
    if own_id:local_choices.add(own_id)
    if len(local_choices)!=1 or not local:return None,None
    target=next(iter(local_choices))
    clause=text[lo:hi]
    # Explicit separate/comparative/negated scope in this very sentence is
    # not a common matter. A clause with a bare case number is not enough.
    if re.search(r'另案|另一案|其他案|另一保全|分别|与[^。；]{0,40}无关|不涉及|并非|假设',clause):
        return None,None
    candidates=[]
    for i,k,x,y in local:
        if i!=target:continue
        matched_literal=a<=x<y<=b
        linked=False
        if typ=='PRESERVATION_RELEASE_REQUEST' and x>=b:
            middle=text[b:x];after=text[y:hi]
            # An explicitly reported request to release preserved assets,
            # immediately followed within its sentence by the named court
            # release ruling. A request report is still only a report.
            linked=bool(re.search(r'保全[（(]?(?:冻结)?[）)]?(?:措施)?[^。！？；]{0,50}[；;](?:本院|法院|我院)于[^。！？；]{0,55}(?:作出|出具)[^。！？；]{0,20}$',middle)
                        and re.match(r'号?(?:之[一二三四五六七八九十]+)?[^。！？；]{0,35}?(?:裁定书[，,]?(?:裁定[：:]?)?|裁定)[^。！？；]{0,20}?解除',after))
        elif typ=='PRESERVATION_RELEASE_EXECUTION' and x>=b:
            middle=text[b:x];after=text[y:hi]
            linked=bool(re.search(r'[,，]?(?:于当日|同日)?向[^。！？；]{0,60}?送达[^。！？；]{0,15}$',middle)
                        and re.match(r'(?:之[一二三四五六七八九十]+)?[^。！？；]{0,30}?裁定书',after))
        if matched_literal or linked:candidates.append((x,y))
    if not candidates:return None,None
    return target,{'sentence_start':lo,'sentence_end':hi,'docket_spans':candidates,
        'scope_kind':'EXACT_LOCAL_RECORDED_PRESERVATION_MATTER_NOT_ACTUAL_IDENTITY'}
def _subject(s):return re.sub(r'^(?:原告|被告|申请人|赔偿请求人|被申请人)','',s or '')
_PARTY_SCOPE_MARKER=re.compile(
    r'(?P<claimant>赔偿请求人|请求人|申请人|原告|上诉人)[^。；！？：:]{0,48}?(?:提出赔偿申请称|诉称|主张|陈述称|称[，,：:]|请求[：:])'
    r'|(?P<respondent>赔偿义务机关|答辩人|被告|被上诉人|复议机关)[^。；！？：:]{0,45}?(?:答辩称|辩称|主张|称[，,：:]|请求[：:])'
    r'|(?P<named_request>[㐀-鿿A-Za-z0-9·]{2,36}?(?:公司|请求人|申请人|原告|被告))请求[：:](?=[（(][一二三四五六七八九十0-9]+[）)])')
_COURT_SCOPE_MARKER=re.compile(r'(?:本院赔偿委员会|本委员会|本院)(?:经(?:审理|审查)查明|查明|审查认为|认为)[：:]?|(?:决定|裁定|判决)如下[：:]')
def _inside_quote(text,at):
    """Conservatively include nested, unmatched and straight-quoted reports."""
    if text.count('"',0,at)%2:return True
    return any(text.count(op,0,at)>text.count(cl,0,at)
               for op,cl in [('“','”'),('「','」'),('『','』'),('‘','’')])


def _reported_only(text,at,lead):
    if _inside_quote(text,at):
        return 'QUOTED_RELATION_PENDING_CORROBORATION'
    if re.search(r'(?:未|并未|不予|不应|不曾|不得|不能|没有|无需|拒绝|不|否认|尚未|是否|可能|拟|如已|假设|请求|建议|申请|要求)(?:依法|予以|已经|曾|应予|予)?$',lead):
        return 'NEGATED_OR_CONDITIONAL_RELATION_PENDING'
    return None
def _party_scope(text,a):
    """Maintain the explicit document's speaking section, including numbered
    party requests across clauses. Do not treat quoted court words inside
    the party statement as a transition to the court's own adjudication."""
    party=[]
    for m in _PARTY_SCOPE_MARKER.finditer(text,0,a):
        if _inside_quote(text,m.start()):continue
        label='RESPONDENT_ACCOUNT_EMBEDDED_IN_COURT_DOCUMENT' if m.group('respondent') else 'CLAIMANT_OR_NAMED_PARTY_REQUEST_EMBEDDED_IN_COURT_DOCUMENT'
        party.append((m.start(),m.end(),label))
    if not party:return None
    last=party[-1]
    court=[m.start() for m in _COURT_SCOPE_MARKER.finditer(text,last[1],a) if not _inside_quote(text,m.start()) and
           (m.group().endswith(('：',':')) or m.start()==0 or text[m.start()-1] in '。；！？')]
    return None if court else last


def role_for(kind,text,a):
    # Outer carrier role controls epistemic attribution. A claim explicitly
    # quoted within a decision does not inherit the court's fact-finding role.
    start=max(text.rfind('。',0,a)+1,text.rfind('；',0,a)+1)
    lead=text[start:a]
    if _inside_quote(text,a):return 'QUOTED_REPORT_NOT_OUTER_VOICE'
    if '自述' in lead or _QUOTE.search(lead):return 'PARTY_REPORTED_IN_DOCUMENT'
    if re.search(r'赔偿义务机关(?:称|答辩称|认为)|复议机关(?:称|认为)',lead):return 'PARTY_REPORTED_IN_DOCUMENT'
    if kind=='DEFENSE':return 'COMPENSATION_OBLIGOR_OR_OPPOSING_PARTY_REPORTED'
    if kind=='PARTY':return 'CLAIMANT_OR_PARTY_REPORTED'
    if kind in ('RULING','DECISION','JUDGMENT'):
        return 'PARTY_REPORTED_IN_DOCUMENT' if _party_scope(text,a) else 'COURT_DOCUMENT_REPORT_NOT_ADJUDICATED_FACT'
    return 'VOICE_UNRESOLVED'
_NON_ISSUER=re.compile(r'据称|转述|假设|听说|引用|声称|据说|如果|仿制|摘录|节选|模拟|示例|复述|自述')
def _court_document_header(raw,cid):
    for m in COURT.finditer(raw[:400]):
        if m.start()>100 or _NON_ISSUER.search(m[1]):continue
        following=''.join(raw[m.end():m.end()+150].split())
        norm=following.replace('（','(').replace('）',')')
        if not re.match(r'(?:民事|刑事|行政|国家赔偿|不予受理案件|赔偿|执行)?(?:裁定书|决定书|判决书)',following):continue
        if cid.replace('（','(').replace('）',')') not in norm[:120]:continue
        return m
    return None

def _filing_target(d,source_kind,cid,raw,text,idx,refs,m):
    """Exact source report's filing/receiving scope. A decision about a
    previous civil docket may record its OWN later review filing. Never
    inherit the prior civil case merely because it is the only 民初 citation."""
    own_d=docket.parse_docket(cid) or {};own_code=own_d.get('type_code')
    civil=('民初','民终','民再','民特','商初')
    # A comma may introduce a new party's requests. Restrict explicit filing
    # references to the same actual procedural clause, not that next speaker.
    separators='。！？；;，,'
    a,b=m.start(),m.end()
    lo=max(text.rfind(mark,0,a) for mark in separators)+1
    stops=[i for mark in separators if (i:=text.find(mark,b))>=0]
    hi=min(stops)+1 if stops else len(text)
    current_header=_court_document_header(raw,cid)
    # The validated document header identifies the carrier, not a cited case
    # inside its first narrative clause. Compact whitespace must not join the
    # header with the first body sentence and manufacture a multi-case clause.
    header_refs=[(x,y) for i,k,x,y in refs if i==cid and x<a and current_header and
        current_header.end()<=idx[x]<current_header.end()+160 and '\n' in raw[idx[y-1]+1:idx[a]]]
    carrier_header=header_refs[0] if len(header_refs)==1 else None
    local=[(i,k,x,y) for i,k,x,y in refs if lo<=x<y<=hi and (x,y)!=carrier_header]
    choices={i for i,k,x,y in local}
    if len(choices)>1:return None,None
    # A specifically cited case in this clause needs a direct filing syntax,
    # not a naked docket mention. Distinguish references from own docket.
    if local:
        target=next(iter(choices));anchors=[]
        for i,k,x,y in local:
            if x>=b and re.fullmatch(r'(?:本案|该案|案件)?(?:[（(]?)?',text[b:x]) and re.match(r'(?:之[一二三四五六七八九十]+)?(?:案|案件)',text[y:hi]):
                anchors.append((x,y))
            elif y<=a and re.fullmatch(r'(?:案|案件)(?:中|的)?',text[y:a]):
                anchors.append((x,y))
        if not anchors:return None,None
        return target,{'sentence_start':lo,'sentence_end':hi,'docket_spans':anchors,
            'scope_kind':'EXACT_LOCAL_FILING_DOCKET_REFERENCE_NOT_ACTUAL_ACCEPTANCE'}
    filing=m.groupdict().get('filing_action')
    voice=role_for(source_kind,text,a)
    # Own signed/issued document header + specific judicial review filing in
    # its procedural opening; not a claim about a different court or a
    # retrospectively quoted prior decision. A separate party request after
    # this clause cannot reassign its own filing.
    prior_marker=any(text.find(mark,0,a)>=0 for mark in ('本院查明','经审查查明','本院认为','原审法院查明','原审法院认为'))
    prior_quoted=bool(re.search(r'原审(?:法院|判决)|原判决|前案法院|前案判决|另案(?:法院|判决)|引述|转述',text[max(lo,a-60):a]))
    if (filing=='立案审查' and own_code and current_header and len(header_refs)==1 and
        source_kind in ('DECISION','RULING','JUDGMENT') and voice=='COURT_DOCUMENT_REPORT_NOT_ADJUDICATED_FACT'
        and not prior_marker and not prior_quoted):
        return cid,{'sentence_start':lo,'sentence_end':hi,'docket_spans':header_refs,
            'scope_kind':'EXACT_OWN_DECISION_PROCEDURAL_OPENING_REVIEW_FILING_REPORT'}
    # Preserve the old exact original civil carrier path. A single-page
    # derivative can lack the full court header but retains its explicit own
    # case scope. A noncivil decision has no such civil fallback.
    if own_code in civil:
        original,scope=_target('FILING_ACCEPTANCE',cid,refs,a,b,text)
        if original==cid:return original,scope
    return None,None


def _review_subject(raw,cid,kind,own_code,code,before,after,*,allow_short=False):
    if (own_code,code) not in (('委赔监','委赔'),('民终','民初')):return None
    if not allow_short and not _court_document_header(raw,cid):return None
    if before.count('不服')!=1:return None
    lead,court=before.split('不服')
    if any(ref!=cid for ref,_,_,_ in references(lead)):return None
    if re.search(r'若|假设|倘|如果|是否|并非|未|否认|没有|无证据|转述|引用|曾经|另案|据称|声称|主张|陈述|载明|写道|提及|诉称|称[，,:：]|拟|可能|不曾|不予|并不|并无|并没有',lead):return None
    if own_code=='委赔监':
        if (kind=='DECISION' and re.fullmatch(r'(?:[㐀-鿿]{2,40}人民法院赔偿委员会(?:作出(?:的)?)?)?',court)
            and re.fullmatch(r'(?:国家赔偿|赔偿)?决定(?:书)?[，,]向本院(?:赔偿委员会)?提出申诉[。；]',after)):
            return 'COMMITTEE_SUPERVISION_TARGET_REPORTED'
    elif (kind in ('RULING','JUDGMENT') and re.fullmatch(r'(?:[㐀-鿿]{2,40}人民法院(?:作出(?:的)?)?)?',court)
          and re.fullmatch(r'(?:民事|一审)(?:判决|裁定)(?:书)?[，,](?:向本院|依法)提起上诉[。；]',after)):
        return 'CIVIL_APPEAL_TARGET_REPORTED'
    return None


def appeal_parent(doc,cid):
    kind=base_doc_type(doc)
    if kind not in ('RULING','JUDGMENT') or (docket.parse_docket(cid) or {}).get('type_code')!='民终':return None
    raw=doc.get('body') or ''
    text,_=compact_map(raw)
    short=not _court_document_header(raw,cid)
    if short and not re.match(r'^(?:民事(?:判决|裁定)书|本院审理上诉人|上诉人不服)',text):return None
    targets=set()
    for ref,code,lo,hi in references(text):
        if code!='民初' or role_for(kind,text,lo)!='COURT_DOCUMENT_REPORT_NOT_ADJUDICATED_FACT':continue
        a=max(text.rfind(mark,0,lo) for mark in '。；！？')+1
        b=min((i+1 for mark in '。；！？' if (i:=text.find(mark,hi))>=0),default=len(text))
        if _review_subject(raw,cid,kind,'民终',code,text[a:lo],text[hi:b],allow_short=short):targets.add(ref)
    return next(iter(targets)) if len(targets)==1 else None


def source_reports(d,source):
    own_d=own(d);cid=own_d.get('normalized_docket')
    kind=base_doc_type(d)
    if not cid or not kind:return None
    f=next((x for x in source['machine_fields'] if x.get('field')=='body'),None)
    if not f:return None
    raw=f['exact_supplied_text'];text,idx=compact_map(raw)
    if not text:return None
    refs=references(text)
    # A title alone is not enough. Require outer reported role or procedural
    # disposition/actual narrative, not academic quotation of a judgment.
    has_voice=bool(re.search(r'本院|本院赔偿委员会|我院|贵院|答辩人[：:]|原告.{0,20}?向本院|赔偿义务机关',text))
    has_main=bool(re.search(r'(?:裁定|决定|判决)如下[：:]|(?:准许|撤销|指令|驳回|不予受理)',text))
    if kind not in ('DEFENSE','PARTY','FILING_FORM') and not(has_voice or has_main):return None
    reports=[];seen=set();pending_filing=[]
    if kind=='FILING_FORM':
        head=re.match(r'^(?:[0-9-]+)?[㐀-鿿]{2,45}人民法院立案审批表',text)
        if not (head and not _NON_ISSUER.search(head[0]) and len(refs)==1 and refs[0][0]==cid and refs[0][2]==head.end()):return None
        for label,report in [('收件日期','FILING_MATERIAL_RECEIPT'),('立案日期','FILING_ACCEPTANCE')]:
            hits=list(re.finditer(r'(?m)^[ \t]*'+label+r'[ \t：:]*\s*'+r'(?:19|20)\d{2}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日[ \t]*$',raw))
            if len(hits)!=1 or text.count(label)!=1:continue
            a,b=hits[0].span()
            left=idx.index(a+len(raw[a:b])-len(raw[a:b].lstrip()))
            right=idx.index(a+len(raw[a:b].rstrip())-1)+1
            day=iso(text[left+len(label):right].lstrip('：:'))
            if not day:continue
            item={'report_kind':report,'reported_date':day,'reported_subject_text':'COURT_REPORTED_CONTEXT',
                'source_case_id':cid,'target_case_id':cid,'source_voice':'FILING_FORM_FIELD_REPORTED',
                'source_anchor':span(source,f,idx,left,right),'same_subject_text_is_not_verified_person_identity':True,
                'assertion_is_source_report_not_fact':True}
            if label=='立案日期':item['reported_filing_stage']='FILING_OPENING_REPORTED'
            reports.append(item)
    for typ,actor_kind,pattern in ([] if kind=='FILING_FORM' else PATTERNS):
        for m in pattern.finditer(text):
            if 'day' not in m.groupdict():continue
            day=iso(m['day'])
            if not day:continue
            context=text[max(0,m.start()-8):m.start()]
            if _NEG.search(context) or _NEG.search(m.group()):continue
            filing_stage=None
            if typ=='FILING_ACCEPTANCE':
                target,target_scope=_filing_target(d,kind,cid,raw,text,idx,refs,m)
                filing_stage={'立案':'FILING_OPENING_REPORTED','立案受理':'FILING_ACCEPTANCE_REPORTED',
                              '立案审查':'FILING_REVIEW_COMMENCEMENT_REPORTED'}[m['filing_action']]
            else:target,target_scope=_target(typ,cid,refs,m.start(),m.end(),text)
            if not target:
                if filing_stage:
                    a0=span(source,f,idx,m.start(),m.end())
                    pending_filing.append({'source_case_id':cid,'target_case_id':None,'reported_date':day,
                        'reported_filing_stage':filing_stage,'source_voice':role_for(kind,text,m.start()),
                        'scope_state':'UNRESOLVED_SOURCE_FILING_SCOPE_NOT_LEGAL_OR_ACTUAL_ACCEPTANCE',
                        'source_anchor':a0,'no_target_case_or_actual_receipt_inferred':True})
                continue
            report_kind='FILING_REVIEW_COMMENCEMENT' if filing_stage=='FILING_REVIEW_COMMENCEMENT_REPORTED' else typ
            subject=_subject(m.groupdict().get('subject')) if actor_kind=='APPLICANT' else 'COURT_REPORTED_CONTEXT'
            if not subject or subject in ('向本院','向法院','本院','法院'):continue
            if typ=='PRESERVATION_ORDER' and '解除' in m.group():continue
            a=span(source,f,idx,m.start(),m.end())
            # Subject self-report qualifier may be included in the matched
            # text, rather than preceding it.
            r=role_for(kind,text,m.start())
            if '自述' in m.group():r='PARTY_REPORTED_IN_DOCUMENT'
            if a.get('section_role')=='quoted':r='QUOTED_REPORT_NOT_OUTER_VOICE'
            key=(report_kind,day,subject,target,a['start'],a['end'])
            if any(z['report_kind']==report_kind and z['reported_date']==day and z['reported_subject_text']==subject and z['target_case_id']==target and max(z['source_anchor']['start'],a['start'])<min(z['source_anchor']['end'],a['end']) for z in reports):continue
            if key in seen:continue
            seen.add(key)
            rec={'report_kind':report_kind,'reported_date':day,'reported_subject_text':subject,'source_case_id':cid,'target_case_id':target,
                'source_voice':r,'source_anchor':a,'same_subject_text_is_not_verified_person_identity':True,
                'assertion_is_source_report_not_fact':True}
            if filing_stage:rec['reported_filing_stage']=filing_stage
            voice_scope=_party_scope(text,m.start()) if kind in ('RULING','DECISION','JUDGMENT') else None
            if r=='PARTY_REPORTED_IN_DOCUMENT' and voice_scope:
                v0,v1,vr=voice_scope;rec['speaker_scope_report']={'speaker_scope_kind':vr,'section_marker_anchor':span(source,f,idx,v0,v1),'not_court_adjudication_or_actual_fact':True}
            if target_scope:
                rec['target_scope_report']={'scope_kind':target_scope['scope_kind'],
                    'sentence_anchor':span(source,f,idx,target_scope['sentence_start'],target_scope['sentence_end']),
                    'docket_reference_anchors':[span(source,f,idx,x,y) for x,y in target_scope['docket_spans']],
                    'actual_application_identity_receipt_and_legal_effect_pending':True}
            reports.append(rec)
    scope_reports=[]
    if kind=='RULING':
        for m in re.finditer(r'本案移送(?P<court>[\u3400-\u9fff]{4,48}?人民法院)(?:处理|审理)',text):
            if not re.search(r'裁定如下[：:]?(?:[一二三四、，,：:]*)$',text[max(0,m.start()-120):m.start()]):continue
            if role_for(kind,text,m.start())!='COURT_DOCUMENT_REPORT_NOT_ADJUDICATED_FACT':continue
            scope_reports.append({'scope_kind':'TRANSFER_JURISDICTION_OPERATIVE_TEXT_REPORTED',
                'source_case_id':cid,'reported_transferee_court':m['court'],'target_docket':None,
                'source_anchor':span(source,f,idx,m.start(),m.end()),
                'jurisdiction_object':'original civil proceeding transfer only; actual acceptance, preservation jurisdiction and later compensation scope independently pending',
                'named_law_research_condition':'中华人民共和国民事诉讼法管辖移送及财产保全规则；实际适用条款与行为时版本另核',
                'no_target_docket_invented':True,'actual_receipt_or_effect_not_verified':True})
    links=[]
    # Clauses are restricted to the same sentence, except an explicitly
    # numbered operative instruction that follows a set-aside disposition.
    # A mere nearby docket / custody word is not a legal relationship.
    for ref,code,lo,hi in refs:
        if ref==cid:continue
        clause_start=max(text.rfind('。',0,lo),text.rfind('；',0,lo),text.rfind('！',0,lo),text.rfind('？',0,lo))+1
        clause_end=min((i for mark in '。；！？' if (i:=text.find(mark,hi))>=0),default=len(text))
        if clause_end<len(text):clause_end+=1
        before=text[clause_start:lo];after=text[hi:clause_end]
        cc=text[clause_start:clause_end];own_code=own_d.get('type_code')
        predicate=None;status=None;pos=clause_start;end=clause_end
        review_target=_review_subject(raw,cid,kind,own_code,code,before,after)
        if review_target:
            pos=clause_start+before.rfind('不服')
            predicate=review_target
            status='SOURCE_REPORTED_PROCEDURAL_SUCCESSION'
        elif code=='法赔' and own_code=='委赔' and kind in ('DECISION','RULING') and re.search(r'撤销[^。；]{0,80}$',before) and not any(references(before[before.rfind('撤销'):])) and re.match(r'《?(?:[^。；《》（(]{0,32}决定书|(?:不予受理(?:案件)?|国家赔偿|赔偿|不予赔偿|驳回赔偿申请)?决定》?(?=$|[。；，,！？、”」』"\u2019]))',after):
            beg=before.rfind('撤销');pos=clause_start+beg;predicate='REVIEW_SET_ASIDE_PRIOR_COMPENSATION_DECISION';status='COURT_NARRATIVE_RELATION_REPORT_NOT_OPERATIVE'
            # Require numbered/standalone disposition, not a quotation of
            # another court's earlier decision in the body of this decision.
            main=re.search(r'(?:决定|裁定)如下[：:]?(?:[一二三四、，,：:]*)(?:撤销)',text[max(0,pos-35):lo])
            if main and max(0,pos-35)+main.end()==pos+len('撤销'):
                status='OPERATIVE_TEXT_REPORTED_NOT_EFFECT_OR_AUTHENTICITY'
            # Include only a directly following operative instruction, not
            # the rest of the narrative or a different case number.
            next_clause=re.match(r'(?:[一二三四五]+、)?(?:指令|责令)[^。；]{2,90}?作出(?:赔偿)?决定[。；]?',text[end:])
            if next_clause and not any(q[0]!=ref for q in references(next_clause.group())):
                end+=next_clause.end()
        elif code in ('法赔','委赔') and own_code=='委赔' and re.search(r'不服[^。；]{0,85}$',before) and re.search(r'向.{0,30}?(?:赔偿委员会|人民法院)(?:提出赔偿申请|申请作出赔偿决定|申请赔偿|申请)',after):
            pos=clause_start+before.rfind('不服');predicate='REQUEST_NONACCEPTANCE_REVIEW';status='SOURCE_REPORTED_PROCEDURAL_SUCCESSION'
        elif code=='民初' and kind in ('DECISION','DEFENSE') and re.search(r'财产保全|国家赔偿|冻结|保全|撤诉|移送管辖',cc) and re.search(r'案件|民事裁定书|本案|案号|诉讼|审理|受理|撤诉',cc):
            predicate='UNDERLYING_CIVIL_PROCEEDING_EXPLICITLY_REFERENCED';status='SOURCE_REPORTED_SCOPE_LINK_NOT_PROOF_OF_IDENTICAL_TRANSACTION'
        elif code in ('执保','执') and kind in ('DECISION','DEFENSE') and re.search(r'保全|冻结|解除',cc) and re.search(r'裁定|申请|采取|执行|处理|审查|案号',cc):
            predicate='PRESERVATION_PROCEEDING_EXPLICITLY_REFERENCED';status='SOURCE_REPORTED_SCOPE_LINK_NOT_PROOF_OF_IDENTICAL_TRANSACTION'
        elif code=='委赔' and own_code=='法赔' and kind=='DECISION' and re.search(r'^(?:决定书|决定)[，,：:]?(?:决定[：:]?|撤销|指令|责令)',after):
            predicate='REMADE_DECISION_REPORTS_PRIOR_COMMITTEE_INSTRUCTION';status='SOURCE_REPORTED_PROCEDURAL_SUCCESSION'
            next_clause=re.match(r'(?:[一二三四五]+、)?(?:指令|责令)[^。；]{2,90}?作出(?:赔偿)?决定[。；]?',text[end:])
            if next_clause and not any(q[0]!=ref for q in references(next_clause.group())):
                end+=next_clause.end()
            if not re.search('指令|责令',text[pos:end]):continue
            if re.search('(?:未|没有|不予|拒绝|请求|是否|拟)(?:予以)?(?:指令|责令)',text[pos:end]):
                status='NEGATED_OR_CONDITIONAL_RELATION_PENDING'
        elif (kind=='PARTY' and own_code=='委赔' and code=='法赔'
              and re.search(r'请求事项[：:]?(?:一、|1[.、])?(?:请求)?(?:依法)?撤销$',before)
              and not re.search(r'曾提出|不再|放弃|撤回|并无|没有|未提出|否认|不包含|不涉及|未主张|原请求|转述|是否|假设|如果|不予|驳回',before)
              and re.match(r'(?:国家赔偿|赔偿)?决定(?:书)?[。；]',after) and not _inside_quote(text,lo)):
            predicate='PARTY_REQUEST_TO_SET_ASIDE_COMPENSATION_DECISION'
            status='PARTY_REPORTED_RELATION_PENDING_CORROBORATION'
        elif (kind in ('PARTY','DEFENSE') and code in ('法赔','委赔') and own_code=='委赔'
              and re.match(r'《决定书》(?:的冲突|明确[：:]|载明|记载|与|中)',after)
              and not _inside_quote(text,lo)
              and not re.search(r'(?:假设|如果|是否|并非|不涉及|未引用)[^。；]{0,25}$',before)):
            # Only an attributed comparison in a submission. Do not construct
            # an appeal, receipt, disposition or operative succession from it.
            predicate='PARTY_COMPENSATION_DECISION_COMPARISON'
            status='PARTY_REPORTED_RELATION_PENDING_CORROBORATION'
        if not predicate:continue
        voice=role_for(kind,text,lo)
        if kind in ('PARTY','DEFENSE') or voice=='PARTY_REPORTED_IN_DOCUMENT':
            # A person's or compensation obligor's own account is useful for
            # comparison but is not an authoritative procedural handoff.
            status='PARTY_REPORTED_RELATION_PENDING_CORROBORATION'
        else:
            guard=_reported_only(text,lo if _inside_quote(text,lo) else pos,text[clause_start:pos])
            if guard:
                # Retain the polarity and complete sentence for counter-review.
                status=guard
                pos=clause_start
        anchor=span(source,f,idx,pos,end)
        relation={'from_case_id':ref,'to_case_id':cid,'link_kind':predicate,'source_status':status,'source_voice':voice,'source_anchor':anchor,'same_transaction_not_asserted':True,'actual_link_or_legal_effect_not_adjudicated':True}
        voice_scope=_party_scope(text,lo) if kind in ('RULING','DECISION','JUDGMENT') else None
        if voice=='PARTY_REPORTED_IN_DOCUMENT' and voice_scope:
            v0,v1,vr=voice_scope;relation['speaker_scope_report']={'speaker_scope_kind':vr,'section_marker_anchor':span(source,f,idx,v0,v1),'not_court_adjudication_or_actual_fact':True}
        links.append(relation)
    # Header/signing-block identity; never equate a court named in a quote
    # with a person or take a watermark as a signature.
    signer=None;signers=[]
    # The PDF text layer frequently prints 审/判/员/姓/名 on separate
    # physical lines. Match the exact compact footer and map to the unmodified
    # byte/span; require a signing date and following clerk/title or document
    # end. A claimant mentioning a judge is not a signature.
    if kind in ('RULING','DECISION','JUDGMENT'):
        footer=re.compile(r'审判(?P<rank>长|员)(?P<name>[\u3400-\u9fff]{2,5}?)(?=(?:审判长|审判员|人民陪审员|[二〇○零一三四五六七八九]{4}年|(?:19|20)\d{2}年))')
        for m in footer.finditer(text):
            if idx[m.start()]<max(0,len(raw)-1800):continue
            trail=text[m.end():m.end()+130];dates=list(ISO_CN.finditer(trail))+list(re.finditer(DATE,trail))
            if not dates:continue
            dt=min(dates,key=lambda x:x.start());sd=iso(dt.group())
            if not sd:continue
            before=text[max(0,m.start()-250):m.start()]
            if not has_main and not re.search(r'(?:本裁定|本决定|本判决)(?:即|一经|为)?[^。；]{0,40}生效|裁定如下|决定如下|判决如下',before):continue
            # Explicit complete title/name typography, no roster mention.
            if not re.fullmatch(r'(?:(?:审判长|审判员|人民陪审员)[\u3400-\u9fff]{2,5})*',trail[:dt.start()]):continue
            a=span(source,f,idx,m.start(),m.end())
            signers.append({'name':m['name'],'role':'审判'+m['rank'],'signing_date':sd,'anchor':a,'subject_shape':'自然人'})
        if len(signers)==1:signer=signers[0]
    if signer is None and kind=='DEFENSE':
        last=list(ANSWER_SIGN.finditer(raw))
        if last:
            m=last[-1];a={'doc_id':source['doc_id'],'source_root':source['source_root'],'field_id':f['field_id'],'field_sha256':f['content_sha256'],'start':m.start(),'end':m.end(),'exact':m.group(),'sha256':sh(m.group()),'record_not_fact':True}
            signer={'name':m.group(1).strip(),'role':'人民法院','signing_date':None,'anchor':a,'subject_shape':'国家机关'}
    if signer is None and kind in ('DECISION','RULING','JUDGMENT'):
        mm=_court_document_header(raw,cid)
        if mm:
            a={'doc_id':source['doc_id'],'source_root':source['source_root'],'field_id':f['field_id'],'field_sha256':f['content_sha256'],'start':mm.start(),'end':mm.end(),'exact':mm.group(),'sha256':sh(mm.group()),'record_not_fact':True}
            signer={'name':mm.group(1).strip(),'role':'人民法院','signing_date':None,'anchor':a,'subject_shape':'国家机关'}
    written_date=None
    if signer and signer.get('signing_date'):
        written_date=signer['signing_date']
    elif len(signers)>1 and len({x['signing_date'] for x in signers})==1:
        written_date=signers[0]['signing_date']
    elif kind=='DECISION' and signer and '赔偿委员会' in signer['name'] and '决定如下' in text:
        footer_date=next((m for m in ISO_CN.finditer(text) if m.end()==len(text)),None)
        if footer_date and text[footer_date.start()-1]=='。' and not _inside_quote(text,footer_date.start()):
            written_date=iso(footer_date.group())
    elif kind=='PARTY' and any(r['link_kind']=='PARTY_REQUEST_TO_SET_ASIDE_COMPENSATION_DECISION' for r in links):
        tail=re.search(r'此致[^。；]{2,160}?(?:代理人|请求人)[：:][^。；]{1,60}?日期[：:]'+DATE+r'(?:证据一[：:])?$',text)
        if tail and not _inside_quote(text,tail.start()):written_date=iso(tail['day'])
    # For a partial source with explicit role but no dates or links, don't
    # create a new generic act. A real external document's disposition is
    # handled by the legacy documentary event without double counting.
    carrier_eligible=bool(reports or links or scope_reports or (signer and kind in ('RULING','DECISION','JUDGMENT') and (has_main or signer.get('signing_date'))))
    if not carrier_eligible and not pending_filing:return None
    authority=None
    mm=_court_document_header(raw,cid) if kind!='DEFENSE' else next(iter(reversed(list(ANSWER_SIGN.finditer(raw)))),None)
    if mm:
        # An office named in the document header/signing block is the
        # reported issuer only. Level/territory and actual adjudication
        # power still require the jurisdiction and behavior-time sources.
        authority={'reported_issuer_name':mm.group(1).strip(),'issuer_role':'OPPOSING_PARTY_DOCUMENT_AUTHOR' if kind=='DEFENSE' else 'COURT_DOCUMENT_ISSUER_REPORTED',
            'source_anchor':{'doc_id':source['doc_id'],'source_root':source['source_root'],'field_id':f['field_id'],'field_sha256':f['content_sha256'],'start':mm.start(),'end':mm.end(),'exact':mm.group(),'sha256':sh(mm.group()),'record_not_fact':True},
            'legal_power_not_verified':True}
    for row in links+scope_reports:
        row['document_issuer_report']=authority
    return {'doc_id':source['doc_id'],'case_id':cid,'kind':kind,'reports':reports,'links':links,'signer':signer,'source_root':source['source_root'],'source_body_sha256':f['content_sha256'],'jurisdiction_scope_reports':scope_reports,'signers':signers,'written_date':written_date,'pending_filing_scope_reports':pending_filing,'carrier_eligible':carrier_eligible}

def fragment_groups(documents):
    """Same declared underlying original, same case and acquisition,
    distinct consecutive expressly numbered document pages. Metadata is a
    candidate continuity proof; conflicting duplicates never get merged.
    """
    by=defaultdict(list)
    for d in documents:
        identity=d.get('same_underlying_document');cid=own(d).get('normalized_docket')
        ac=d.get('source_original_acquisition')
        title=str(d.get('title') or '')
        pg=re.search(r'第\s*(\d{1,4})\s*页',title)
        if not(isinstance(identity,str) and identity and cid and isinstance(ac,str) and ac and pg):continue
        # The document case and title identity must not contradict other
        # explicit case numbers; do not merge on a filename number alone.
        norm_ac=re.sub(r'第\s*\d{1,4}\s*页','第#页',ac)
        by[(cid,identity,norm_ac)].append((int(pg.group(1)),d))
    out={}
    for (cid,identity,ac),items in by.items():
        items=sorted(items,key=lambda q:q[0]);numbers=[q[0] for q in items]
        if len(items)<2 or numbers!=list(range(numbers[0],numbers[-1]+1)) or numbers[0]!=1:continue
        first=''.join(str(items[0][1].get('body') or '').split())
        # OCR may drop 号 before 之一. Require the exact case identifier,
        # not just format or same courthouse.
        q=cid.replace('（','(').replace('）',')');head=first[:650].replace('（','(').replace('）',')')
        if q not in head and q.removesuffix('号')+'之一' not in head:continue
        # Ending page must display disposition/signing structure; a numbered
        # exhibit with a separate docket or new heading is not a continuation.
        last=''.join(str(items[-1][1].get('body') or '').split())
        if not re.search(r'(?:裁定|判决|决定)如下|审判(?:长|员)',last):continue
        if any(DKEY.search(''.join(str(d.get('body') or '').split())[:100]) for _,d in items[1:]):continue
        ds=[str(d['doc_id']) for _,d in items]
        g={'group_id':'DOCUMENT-PAGE-GROUP:'+dig([cid,identity,ac,ds])[:24],
           'case_id':cid,'doc_ids':ds,'reported_same_underlying_document':identity,
           'reported_page_numbers':numbers,'source_acquisition_scope':ac,
           'source_status':'EXACT_SCOPE_AND_PAGE_SEQUENCE_REPORTED_SAME_DOCUMENT_NOT_AUTHENTICATED',
           'same_underlying_document_not_independent_acts':True}
        for did in ds:out[did]=g
    return out


def _member(family,cid):
    cases=family.setdefault('cases',[])
    r=next((x for x in cases if isinstance(x,dict) and str(x.get('case_id'))==cid),None)
    if r is not None:return r
    parsed=docket.parse_docket(cid) or {}
    code=parsed.get('type_code') or ''
    typ='国家赔偿' if code.startswith(('法赔','委赔')) else '执行' if code.startswith('执') else '民事' if code.startswith('民') else None
    r={'case_id':cid,'actors':[],'original_procedure_records':[],'dossier_document_ids':[]}
    if typ:r['case_type']=typ
    cases.append(r);return r

def _explicit_doc_events(case):
    out=defaultdict(list)
    groups=[case]+[m for m in (case.get('case_family') or {}).get('cases',[]) if isinstance(m,dict)]
    for g in groups:
        for field in ('events','original_procedure_records','original_evidence_records','original_official_conduct_records'):
            for r in g.get(field) or []:
                if isinstance(r,dict):
                    # An event referencing multiple docs in evidence_refs is
                    # not necessarily the action of each of those authors.
                    did=str(r.get('source_ref') or '')
                    cid=str(r.get('case_id') or g.get('case_id') or case.get('case_id') or '')
                    if did:out[did].append((cid,r,field))
    return out

def _register_actor(case,member,doc,signer,preferred_id=None):
    if not signer:return None
    name=signer['name'];role=signer['role'];cid=member['case_id']
    # Preserve literal supplied same-scope actor ID if uniquely matched.
    # No cross-case identity merge merely because a signature name repeats.
    rows=member.get('actors') or []
    if isinstance(rows,dict):rows=[{'actor_id':k,**v} for k,v in rows.items() if isinstance(v,dict)]
    hits=[r for r in rows if isinstance(r,dict) and r.get('name')==name and r.get('actor_id')]
    root_case=str(case.get('case_id') or '')
    # Explicit same-case root actor declarations are eligible for a literal
    # local-ID bridge (the current participant controller still scopes it).
    if root_case==cid and isinstance(case.get('actors'),dict):
        hits.extend({'actor_id':k,**v} for k,v in case['actors'].items() if isinstance(v,dict) and v.get('name')==name)
    ids={str(r['actor_id']) for r in hits}
    if len(ids)>1:return None
    if preferred_id and (not ids or preferred_id in ids):ids.add(preferred_id)
    aid=next(iter(ids)) if ids else 'DOCUMENT-SIGNER:'+dig([cid,name,role])[:20]
    anchor=signer['anchor'];exact=anchor['exact']
    local=next((r for r in rows if str(r.get('actor_id'))==aid),None)
    if local is None:
        local={'actor_id':aid,'name':name,'role':role,'source_ref':doc['doc_id'],'capacity_source_status':'EXACT_NAMED_DOCUMENT_SIGNER_OR_AUTHOR_REPORTED_NOT_MANDATE_OR_AUTHENTICITY',
               'legal_subject_nature':signer['subject_shape'],'statutory_office':role}
        rows.append(local);member['actors']=rows
    # The anchor verifier requires literal field value and person name.
    # Whitespace-separated typography remains declared review pending; title
    # recognition alone does not promote a role to adjudicated fact.
    if role in exact and name in exact:
        ev={'actor_id':aid,'case_id':cid,'field':'statutory_office','value':role,
            'doc_id':anchor['doc_id'],'actor_anchor':name,'start':anchor['start'],'end':anchor['end'],'exact':exact}
        member.setdefault('actor_profile_evidence',[])
        if ev not in member['actor_profile_evidence']:member['actor_profile_evidence'].append(ev)
    return aid


# Official legal research locators, not additional adjudication criteria. These
# are public statutory names and behavior-time article candidates; the existing
# constitutional catalog retains source authenticity/version separately.
_SCOPE_COMP=[{'instrument_id':'INST:011','article_keys':['24','38'],'condition':'作为赔偿义务机关的法院先行处理、上级法院赔偿委员会申请及民事行政司法赔偿审查范围'},
    {'instrument_id':'NEW:COMP_COMMITTEE_2011','article_keys':['1','2'],'condition':'赔偿委员会程序对象、申请材料及受理主体独立核查'},
    {'instrument_id':None,'title_zh':'最高人民法院关于国家赔偿案件立案工作的规定','article_keys':['5','6','10'],'official_url':'https://www.court.gov.cn/zixun/xiangqing/3663.html','effective_from_reported':'2012-02-15','condition':'原不予受理错误时直接审查或交原机关决定；是否符合行为时受理条件另核'}]
_SCOPE_CIVIL=[{'instrument_id':'INST:006','article_keys':['18','19','22','34','35','37','38','39','103','104','105','108'],'condition':'级别、地域、专属、协议、移送与保全审查的各自法定范围；具体行为时条款及权限待核'}]
_SCOPE_PRESERVE=[{'instrument_id':'INST:011','article_keys':['38'],'condition':'违法保全或执行错误及损害的司法赔偿审查对象；不等于民事实体裁判'},
    {'instrument_id':'NEW:COMP_CIVIL_ADMIN_2016','article_keys':['3','21'],'condition':'具体保全行为及司法赔偿范围、时点与审查条件另核'},
    {'instrument_id':None,'title_zh':'最高人民法院关于人民法院办理财产保全案件若干问题的规定','article_keys':['23'],'official_url':'https://www.court.gov.cn/zixun/xiangqing/30101.html','effective_from_reported':'2016-12-01','condition':'解除申请、裁定与实际解除分别核；行为时有效修订及适用条件待核'}]

def relation_scope(r):
    policy={
        'COMMITTEE_SUPERVISION_TARGET_REPORTED':('COMPENSATION_SUPERVISION_TARGET','仅核申诉所指原赔委决定及监督范围，后续赔偿决定另核，不继承其结论',[{'instrument_id':'INST:011','article_keys':['30'],'condition':'核赔偿委员会决定监督对象、处理方式与行为时版本'}]),
        'CIVIL_APPEAL_TARGET_REPORTED':('CIVIL_APPEAL_TARGET','仅核上诉所指原审裁判、上诉范围与二审处理，不推定送达、生效或再审',_SCOPE_CIVIL),
        'PARTY_REQUEST_TO_SET_ASIDE_COMPENSATION_DECISION':('PARTY_COMPENSATION_REQUEST','仅为当事人请求撤销具名决定，待核收件与实际处理',_SCOPE_COMP),
        'PARTY_COMPENSATION_DECISION_COMPARISON':('PARTY_COMPENSATION_COMPARISON','当事人对具名决定的转述或争议，仅比对原文、陈述主体及相反材料，不证明受理、承接或决定效力',_SCOPE_COMP),
        'REVIEW_SET_ASIDE_PRIOR_COMPENSATION_DECISION':('STATE_COMPENSATION_REVIEW','原不予受理或者被审查赔偿决定，仅限原文主文所指事项；是否另令作决定须有明确文本',_SCOPE_COMP),
        'REQUEST_NONACCEPTANCE_REVIEW':('STATE_COMPENSATION_REVIEW','具体赔偿决定的复审申请；实际收件、审查范围和主管机关独立待核',_SCOPE_COMP),
        'REMADE_DECISION_REPORTS_PRIOR_COMMITTEE_INSTRUCTION':('STATE_COMPENSATION_REMADE_DECISION','上级赔委指令记载与新决定的程序承接；不扩张实体争议',_SCOPE_COMP),
        'PRESERVATION_PROCEEDING_EXPLICITLY_REFERENCED':('PRESERVATION_EXECUTION_AND_COMPENSATION_SCOPE','所引保全案号与具体保全行为；不将民事实体或责任归属自动带入',_SCOPE_PRESERVE),
        'UNDERLYING_CIVIL_PROCEEDING_EXPLICITLY_REFERENCED':('CIVIL_AND_COMPENSATION_SCOPE','所引原民事程序及该引文明确事项；原实体、保全与赔偿事项独立',_SCOPE_CIVIL+_SCOPE_PRESERVE)}
    name,obj,law=policy[r['link_kind']]
    return {'candidate':name,'review_object_scope':obj,'actual_court_region_level_special_matter_and_power_not_verified':True,
        'issuer_report':{k:v for k,v in (r.get('document_issuer_report') or {}).items() if k!='source_anchor'},'explicit_scope_anchor_ref':{k:r['source_anchor'].get(k) for k in ('doc_id','field_id','start','end','sha256','source_root')},
        'authority_and_scope_conditions':{'territorial':'核具体受理法院与联系地/法定例外','level':'核上下级及专属事项主管关系','special_matter':'独立核具体案件类型与专门/专属管辖','review_power':'核裁判主文和法定审查对象','actual_transfer_or_receipt':'核送达、收件、移卷及效力原件'},
        'named_law_research_condition':'; '.join(v.get('title_zh') or v['instrument_id'] for v in law),
        'law_locator_candidates':law,'not_inherited':['personal identity','actual jurisdiction','merits','individual liability','party membership','civil transaction identity']}

def transfer_scope(r):
    return {'candidate':'CIVIL_TRANSFER_JURISDICTION','review_object_scope':'原件主文所指本案移送、受移送法院；原受理、保全权限、赔偿权限彼此独立',
        'reported_transferee_court':r['reported_transferee_court'],'issuer_report':{k:v for k,v in (r.get('document_issuer_report') or {}).items() if k!='source_anchor'},'explicit_scope_anchor_ref':{k:r['source_anchor'].get(k) for k in ('doc_id','field_id','start','end','sha256','source_root')},
        'actual_court_region_level_special_matter_and_power_not_verified':True,'authority_and_scope_conditions':{'territorial':'核原案法定地域联系','level':'核级别、专属及指定管辖','special_matter':'核移送范围','review_power':'核移送裁定及保全权力分别成立条件','actual_transfer_or_receipt':'核受移送法院收件、受理及后续案号原件'},
        'law_locator_candidates':_SCOPE_CIVIL,'not_inherited':['personal identity','actual jurisdiction','merits','individual liability','party membership','later docket identity']}

def prepare(case,documents,corpus):
    """Populate only existing source procedure records and exact report metadata."""
    if not corpus.get('search_open'):return {'covered_doc_ids':[],'reports':[],'links':[],'fragment_groups':[]}
    docs={d['doc_id']:d for d in documents};family=case.setdefault('case_family',{})
    original_event=_explicit_doc_events(case);groups=fragment_groups(documents)
    # Restrict explicit documentary carriers to a uniquely supplied written
    # act with identical source, record, case and root. No title-only match.
    carriers=[]
    for did,entries in original_event.items():
        doc=docs.get(did)
        if not doc or len(entries)!=1 or not base_doc_type(doc):continue
        cid,record,field=entries[0]
        if (field=='events' and record.get('source_document_written_action_only') is True
                and record.get('id') and cid==doc.get('case_id') and did in (record.get('evidence_refs') or [])
                and record.get('source_root') and record['source_root']==doc.get('source_root')):
            local=record.get('actor_id')
            declarations=case.get('actors')
            shadowed=any(isinstance(member,dict) and member.get('case_id')==cid
                         and local in (member.get('actors') or {}) for member in family.get('cases',[]))
            unambiguous=(isinstance(local,str) and local and isinstance(declarations,dict)
                         and isinstance(declarations.get(local),dict) and not shadowed)
            carriers.append({'case_id':cid,'doc_id':did,'source_root':record['source_root'],
                             'declared_local_actor_id':local if unambiguous else None,
                             'record_id':record['id'],'document_kind':base_doc_type(doc)})
    links=[];reports=[];scope_reports=[];signature_roles=[];pending_filing=[];covered=set();analyses={}
    for source in corpus.get('sources',[]):
        d=docs[source['doc_id']];a=source_reports(d,source)
        if a:analyses[source['doc_id']]=a
    # If a supplied report explicitly concerns a named signed document but not
    # its actual physical act, retain its text while adding only source-
    # reported metadata. No extra event for a uniquely matched source action.
    for did,a in analyses.items():
        reports.extend(a['reports']);links.extend(a['links']);scope_reports.extend(a.get('jurisdiction_scope_reports',[]));pending_filing.extend(a.get('pending_filing_scope_reports',[]))
        # Unresolved filing text is evidence inventory, never cause to invent
        # an additional action. Preserve the existing legacy source handling.
        if not a.get('carrier_eligible',True):continue
        if did in covered:continue
        g=groups.get(did);group_ids=(g['doc_ids'] if g else [did])
        if g and did!=group_ids[0] and group_ids[0] in analyses:continue
        matches=[]
        for i in group_ids:
            matches.extend((c,r,f) for c,r,f in original_event.get(i,[]) if c==a['case_id'])
        if g and not matches:
            # One explicit original document action may cite every split page.
            for c,rr,f in [z for vals in original_event.values() for z in vals]:
                if c==a['case_id'] and set(group_ids)<=set(rr.get('evidence_refs') or []):matches.append((c,rr,f))
        # Never choose between ambiguous caller-supplied source actions.
        mid=group_ids[0];member=_member(family,a['case_id'])
        if len({id(r) for _,r,_ in matches})!=1:
            signers=[analyses[x]['signer'] for x in group_ids if x in analyses and analyses[x].get('signer')]
            persons={dig([v['name'],v['role'],v['anchor']['sha256']]):v for v in signers if v['subject_shape']=='自然人'}
            signer=next(iter(persons.values())) if len(persons)==1 else next((v for v in signers if v['subject_shape']=='国家机关'),None)
            actor=_register_actor(case,member,docs[signer['anchor']['doc_id']] if signer else docs[did],signer)
            root=g['group_id'] if g else a['source_root']
            text='\n'.join(str(docs[x].get('body') or '') for x in group_ids)
            rec={'record_id':'DOCUMENTARY-SOURCE:'+dig([a['case_id'],group_ids])[:32],
                 'event_type':'DOCUMENTARY_PROCEDURAL_SOURCE_REPORT','case_id':a['case_id'],
                 'source_ref':mid,'evidence_refs':group_ids,'source_root':root,'description':text,
                 'occurred_at':a.get('written_date') if not g else (signer.get('signing_date') if signer else None),
                 'fact_status':'DOCUMENTARY_SOURCE_REPORT_NOT_VERIFIED_ACT_OR_LEGAL_EFFECT',
                 'documentary_event_only_not_verified_filing_or_truth':True,
                 'source_material_occurrence_ids':group_ids,'original_document_group':g}
            if actor:
                rec['actor_id']=actor
                signature_roles.append({'case_id':a['case_id'],'local_actor_id':actor,'actor_role_report':signer,'related_document_ids':group_ids})
            member.setdefault('original_procedure_records',[]).append(rec)
        else:
            c,rr,f=matches[0]
            # Do not rewrite any supplied actor/action/time/description fields.
            # Register independently anchored signer role under same local ID
            # only if the existing supplied actor's name literally matches.
            if a.get('signer'):
                signer=a['signer'];preferred=None
                rid=str(rr.get('actor_id') or rr.get('issuer_actor_id') or '')
                # Exact source-reference action in this scope explicitly carries
                # this local actor. A supplied literal name matching the actual
                # signer can anchor the SAME local role, not a new identity.
                supplied=(case.get('actors') or {}).get(rid) if isinstance(case.get('actors'),dict) else None
                if isinstance(supplied,dict) and supplied.get('name')==signer['name']:preferred=rid
                aid=_register_actor(case,member,docs[did],signer,preferred)
                if aid:signature_roles.append({'case_id':a['case_id'],'local_actor_id':aid,'actor_role_report':signer,'related_document_ids':group_ids})
        covered.update(group_ids)
    # Some fragmented documents have only a heading/signature page and no
    # date report matching above. The existing original document carrier is
    # still valid, but exactly one record, not a per-page pseudo-action.
    for did,g in groups.items():
        if did in covered or did!=g['doc_ids'][0]:continue
        matches=[]
        for c,r,f in [z for vals in original_event.values() for z in vals]:
            if c==g['case_id'] and (r.get('source_ref') in g['doc_ids'] or set(g['doc_ids'])<=set(r.get('evidence_refs') or [])):matches.append(r)
        if not matches:
            member=_member(family,g['case_id']);member.setdefault('original_procedure_records',[]).append({
                'record_id':'DOCUMENTARY-SOURCE:'+dig([g['case_id'],g['doc_ids']])[:32],
                'case_id':g['case_id'],'event_type':'PROCEDURAL_DECISION','source_ref':did,'source_root':g['group_id'],'evidence_refs':g['doc_ids'],
                'description':'\n'.join(str(docs[x].get('body') or '') for x in g['doc_ids']),
                'source_material_occurrence_ids':g['doc_ids'],'original_document_group':g,
                'fact_status':'SAME_DOCUMENT_CONTINUATION_REPORTED_NOT_DISTINCT_ACTIONS','documentary_event_only_not_verified_filing_or_truth':True})
        covered.update(g['doc_ids'])
    # Cross-case source links are precise reported relations, not evidence of
    # identical underlying trade or litigation, nor adjudicated jurisdiction.
    existing={m.get('case_id') for m in family.get('cases',[]) if isinstance(m,dict)}
    links=[x for x in links if x['to_case_id'] in existing or x['to_case_id']==case.get('case_id')]
    for r in links:
        r['jurisdiction_scope']=relation_scope(r)
        a=r['source_anchor']
        # Identical words can occur in independent records or different voices.
        occurrence=[a[k] for k in ('source_root','doc_id','field_id','start','end','sha256')]
        r['link_id']='DOCUMENT-RELATION:'+dig([r['from_case_id'],r['to_case_id'],r['link_kind'],occurrence,r['source_voice'],r['source_status']])[:28]
    for r in scope_reports:
        r['jurisdiction_scope']=transfer_scope(r)
    # Source anchor rechecked now; downstream rechecks against the same
    # corpus and only the existing master action IDs, never a new ledger.
    assert all(checked_anchor(corpus,r['source_anchor']) for r in reports+links+scope_reports+pending_filing)
    assert all(checked_anchor(corpus,r['speaker_scope_report']['section_marker_anchor']) for r in reports+links if r.get('speaker_scope_report'))
    assert all(checked_anchor(corpus,a) for r in reports if r.get('target_scope_report') for a in [r['target_scope_report']['sentence_anchor'],*r['target_scope_report']['docket_reference_anchors']])
    distinct={}
    for r in links:
        if distinct.setdefault(r['link_id'],r)!=r:
            raise AssertionError('DOCUMENT_RELATION_OCCURRENCE_CONFLICT')
    family['source_reported_procedural_links']=[distinct[k] for k in sorted(distinct)]
    return {'written_carriers':carriers,'covered_doc_ids':sorted(covered),'reports':reports,'links':family['source_reported_procedural_links'],
            'fragment_groups':list({g['group_id']:g for g in groups.values()}.values()),'jurisdiction_scope_reports':scope_reports,'signature_roles':signature_roles,'unresolved_filing_scope_reports':pending_filing}


def bind(plan,result,corpus):
    actions=(result.get('origin_master_action_ledger') or {}).get('actions',[])
    by_action={a['action_id']:a for a in actions};bydoc=defaultdict(list)
    for a in actions:
        for ref in a.get('evidence_refs') or []:bydoc[ref].append(a)
    out=[]
    for r in plan.get('reports',[]):
        assert checked_anchor(corpus,r['source_anchor'])
        if r.get('speaker_scope_report'):assert checked_anchor(corpus,r['speaker_scope_report']['section_marker_anchor'])
        if r.get('target_scope_report'):
            assert all(checked_anchor(corpus,a) for a in [r['target_scope_report']['sentence_anchor'],*r['target_scope_report']['docket_reference_anchors']])
        did=r['source_anchor']['doc_id']
        same=[a for a in bydoc[did] if a.get('case_id')==r['source_case_id']]
        if len(same)!=1:continue
        a=same[0]
        out.append({**r,'original_action_id':a['action_id'],'original_action_digest':a['source_record_digest'],
            'source_binding':'EXACT_SOURCE_OCCURRENCE_AND_SAME_SOURCE_CASE_EXISTING_ACTION_NOT_UNDERLYING_ACTOR_PROOF'})
    unresolved=[]
    for r in plan.get('unresolved_filing_scope_reports',[]):
        assert checked_anchor(corpus,r['source_anchor'])
        did=r['source_anchor']['doc_id'];same=[a for a in bydoc[did] if a.get('case_id')==r['source_case_id']]
        unresolved.append({**r,'original_action_id':same[0]['action_id'] if len(same)==1 else None,
            'original_action_digest':same[0]['source_record_digest'] if len(same)==1 else None,
            'no_dynamic_target_or_new_action_created':True})
    bykey=defaultdict(list)
    for row in out:
        key=(row['target_case_id'],row['report_kind'],row['reported_subject_text'])
        if row.get('reported_filing_stage'):key=key+(row['reported_filing_stage'],)
        bykey[key].append(row)
    variants=[]
    for key,rows in bykey.items():
        dates=sorted({r['reported_date'] for r in rows});roots={r['source_anchor']['source_root'] for r in rows}
        if len(dates)<2 or len(roots)<2:continue
        variants.append({'review_id':'DOCUMENTARY-DATE-PAIR:'+dig([key,sorted(r['source_anchor']['sha256'] for r in rows)])[:30],
            'reported_event_scope':list(key),'recorded_date_variants':dates,'original_source_reports':rows,
            'same_event_identity_and_truth_pending':True,'no_party_claim_merged_with_court_fact':True,
            'review_tasks':['核原申请/裁定与签收记录','核同期程序登记、签发、送达与实际执行','分别核陈述主体、具体行为及法定权限'],
            'not_legal_deadline_or_culpability_finding':True})
    signature_roles=[];participants=(result.get('all_participant_actor_root') or {}).get('participants') or []
    for r in plan.get('signature_roles') or []:
        a=r['actor_role_report']['anchor'];assert checked_anchor(corpus,a)
        candidates=[p['actor_id'] for p in participants if any(q.get('case_id')==r['case_id'] and str(q.get('local_actor_id'))==r['local_actor_id'] for q in p.get('case_roles',[]))]
        if len(candidates)!=1:continue
        acts=[v for v in bydoc[a['doc_id']] if v.get('case_id')==r['case_id'] and candidates[0] in v.get('actor_ids',[])]
        if len(acts)!=1:continue
        signature_roles.append({**r,'actor_id':candidates[0],'original_action_id':acts[0]['action_id'],'original_action_digest':acts[0]['source_record_digest'],'not_a_party_membership_or_mandate_finding':True})
    carriers=[]
    for ref in plan.get('written_carriers',[]):
        row=dict(ref);local=ref.get('declared_local_actor_id')
        if local:
            peers=[p['actor_id'] for p in participants if any(
                q.get('case_id')==ref['case_id'] and q.get('local_actor_id')==local
                for q in p.get('case_roles',[]))]
            matches=[a for a in bydoc[ref['doc_id']] if a['case_id']==ref['case_id']
                     and a['record_id']==ref['record_id'] and a['source_root']==ref['source_root']]
            if len(peers)==len(matches)==1 and matches[0]['actor_ids']==peers:
                row['written_role_record']={'action_id':matches[0]['action_id'],'actor_id':peers[0],
                    'local_actor_id':local,'case_id':ref['case_id'],'record_id':ref['record_id'],
                    'source_record_digest':matches[0]['source_record_digest'],'source_ref':ref['doc_id'],
                    'not_an_identity_or_authority_finding':True}
        carriers.append(row)
    return {'explicit_written_carriers':carriers,'document_source_reports':out,'source_signature_role_bindings':signature_roles,'source_reported_procedural_links':plan.get('links',[]),
            'same_document_fragment_groups':plan.get('fragment_groups',[]),'date_variant_review_paths':variants,'jurisdiction_scope_reports':plan.get('jurisdiction_scope_reports',[]),
            'unbound_report_count':len(plan.get('reports',[]))-len(out),'unresolved_filing_scope_reports':unresolved,'uses_existing_original_action_ids_only':True,
            'decision_owner':'USER','not_a_second_ledger_or_fact_finding':True}


def verified_carriers(result, docs, occupied=()):
    """Supply the same locked, unambiguous original to all material checks."""
    from collections import Counter
    from machine_context_corpus import sha_text
    corpus=result['machine_context_intake']
    declared=result.get('documentary_source_review',{}).get('explicit_written_carriers',[])
    actions=result['origin_master_action_ledger']['actions']
    occurrences=Counter((a.get('case_id'),doc) for a in actions for doc in a.get('evidence_refs',[]))
    for a in actions:
        aid=a['action_id'];case=a.get('case_id');root=a.get('source_root')
        refs=a.get('evidence_refs') or []
        if (aid in occupied or not root or not case or not refs or not a.get('source_record_digest')
                or any(occurrences[case,k]!=1 for k in refs) or len(a.get('actor_ids') or [])>1):
            continue
        did=refs[0];group=None
        if len(refs)>1:
            # Only the producer's declared, consecutive original page group.
            # A list of other corroborating materials is not a continuation.
            groups=[g for g in result.get('documentary_source_review',{}).get('same_document_fragment_groups',[])
                    if g['case_id']==case and g['doc_ids']==refs and g['group_id']==root
                    and g.get('same_underlying_document_not_independent_acts') is True
                    and g['reported_page_numbers']==list(range(1,len(refs)+1))]
            if len(groups)!=1:continue
            group=groups[0]
        anchors=[]
        for ref in refs:
            doc=docs.get(ref) or {}
            if doc.get('case_id')!=case or (not group and doc.get('source_root')!=root):break
            fields=[v for v in doc['machine_fields'] if v['field']=='body' and v['exact_supplied_text'].strip()]
            if len(fields)!=1:break
            field=fields[0];text=field['exact_supplied_text']
            anchor={'doc_id':ref,'source_root':doc['source_root'],'field_id':field['field_id'],'start':0,'end':len(text),
                    'exact':text,'sha256':sha_text(text),'field_sha256':field['content_sha256'],'record_not_fact':True}
            if not checked_anchor(corpus,anchor):raise AssertionError('DOCUMENTARY_CARRIER_ANCHOR_DRIFT')
            anchors.append(anchor)
        if len(anchors)!=len(refs):continue
        kind=a.get('documented_procedure_event_type')
        typed=kind=='DOCUMENTARY_PROCEDURAL_SOURCE_REPORT' or (group and kind=='PROCEDURAL_DECISION')
        if kind=='JUDGMENT' and not group and a['record_id']=='DOCUMENTARY-SOURCE:'+dig([case,refs])[:32]:
            text=anchors[0]['exact']
            header=_court_document_header(text,case)
            compact=''.join(text.split())
            typed=bool(header and re.match(r'民事判决书',''.join(text[header.end():].split()))
                       and re.search(r'判决如下[：:]',compact) and disposition(anchors,case))
        generated=(typed and a['record_id'].startswith('DOCUMENTARY-SOURCE:')
                   and a['original_human_context']=='\n'.join(v['exact'] for v in anchors))
        matches=[r for r in declared if (r['case_id'],r['record_id'],r['doc_id'],r['source_root'])
                 ==(case,a['record_id'],did,root)]
        if not generated and (group or len(matches)!=1):continue
        yield a,anchors,group,matches


# A repeated, identical machine watermark immediately before a numbered
# page break may interrupt the disposition heading. Never rewrite evidence,
# accept a single arbitrary intervening line or bridge two different files.
_HEADING_BREAK = re.compile(
    r'((?:裁定|决定|判决)如)[ \t]*\r?\n'
    r'(?P<mark>[㐀-鿿]{2,70}[A-Z0-9]{10,24})[ \t]*\r?\n'
    r'(?:(?P=mark)[ \t]*\r?\n){1,8}[ \t]*[-－]\s*\d{1,4}\s*[-－][ \t]*\r?\n'
    r'(?=下[：:])')


def disposition(anchors, cid, page_group=False):
    """Read a unique operative section, separately from factual recitals."""
    if not anchors or not cid or (len(anchors) > 1 and not page_group):
        return ''
    text = ''.join(''.join(_HEADING_BREAK.sub(r'\1', v['exact']).split()) for v in anchors)
    text = text.replace('（', '(').replace('）', ')')
    case = cid.replace('（', '(').replace('）', ')')
    if page_group and case.removesuffix('号') + '之一' in text[:200]:
        case = case.removesuffix('号') + '之一'
    if re.search(r'转述|据称|援引|引述|当事人称|申请人称|原告称|被告称|答辩称|主张', text[:200].split('人民法院',1)[0]):
        return ''
    if not re.match(r'^[-0-9]*[㐀-鿿]{2,42}人民法院(?:赔偿委员会)?(?:民事|国家赔偿|不予受理案件)?(?:决定|裁定|判决)书'
                    + re.escape(case) + r'(?!之[一二三四五六七八九十\d])', text[:200]):
        return ''
    parts = re.split(r'(?:裁定|决定|判决)如下[：:]', text)
    if len(parts) != 2 or not re.match(r'(?:[一二三四五六七八九十\d]+[、.])?[㐀-鿿][^。；]{1,400}[。；]', parts[1]):
        return ''
    return parts[1]
