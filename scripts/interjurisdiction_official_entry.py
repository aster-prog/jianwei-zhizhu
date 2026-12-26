"""Explicit, bounded official-source lookup for foreign entries in the same law tree.

This is not a forum/choice-of-law classifier and never guesses a legal source.
Only public official URLs constructed from strict identifiers are fetched. The
current Taiwanese consolidated article is NOT a historical legal version; a UK
judgment paragraph is NOT legislation or verified precedent applicability.
No external package, full law database, automatic branch application or bypass.
"""
from datetime import date
from hashlib import sha256
from html.parser import HTMLParser
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

_ENTRIES = {
    'TW-LEG': ('TAIWAN','https://law.moj.gov.tw/'),
    'UK-CASE': ('UK','https://caselaw.nationalarchives.gov.uk/'),
    'UK-LEG': ('UK','https://www.legislation.gov.uk/'),
    'MO-GAZETTE': ('MACAU','https://bo.dsaj.gov.mo/'),
    'UN-TREATIES': ('INTERNATIONAL','https://treaties.un.org/'),
    'UNCITRAL-TEXT': ('INTERNATIONAL','https://uncitral.un.org/en/texts'),
}
_REQUEST_KEYS=('foreign_entry_id','foreign_record_id','instrument_name','article_id','occurrence_date','branch_id')
_MAX_BYTES=3_000_000
# One independently verified, official UN Treaty Series original, not a
# general treaty parser. A PDF download is NOT an exact article extraction.
_UN_CISG_RECORD='UNTS:1489:25567'
_UN_CISG_TITLE='United Nations Convention on Contracts for the International Sale of Goods'
_UN_CISG_URL='https://treaties.un.org/doc/Publication/UNTS/Volume%201489/volume-1489-I-25567-English.pdf'
_UN_CISG_SHA='5c39c1f773074a749b709ac3a48333c266f64fe5c089dac126ada683d7113b11'
_UN_CISG_REGISTRY='https://treaties.un.org/Pages/showDetails.aspx?objid=080000028003e60d'
_UN_CISG_DEPOSITARY='https://treaties.un.org/pages/ViewDetails.aspx?chapter=10&mtdsg_no=X-10&src=TREATY'
_UN_PDF_STATUS='OFFICIAL_UN_TREATY_PDF_ORIGINAL_FETCHED_ARTICLE_BOUNDARY_AND_TREATY_EFFECT_PENDING'
_UN_PDF_METHOD='UN_TREATY_SERIES_EXACT_REGISTERED_PDF_ORIGINAL_ONLY'
# Macao official Gazette HTML contains the decree and appended code. This
# exact confirmed original is downloadable, but its article boundary and
# authoritative PDF, revision history and commencement require separate review.
_MO_RECORD='MO-DL:39/99/M'
_MO_TITLE='第39/99/M號法令'
_MO_URL='https://bo.dsaj.gov.mo/bo/ba/i/99/31/codcivcn/declei39.asp'
_MO_SHA='b3c93ad490e101d34201d64c64a41ad138959139b731f082ae60738fb81f5c41'
_MO_LATER='https://bo.dsaj.gov.mo/bo/i/99/39/declei48_cn.asp?printer=1'
_MO_STATUS='OFFICIAL_MO_GAZETTE_HTML_ORIGINAL_FETCHED_ARTICLE_BOUNDARY_AND_EFFECT_PENDING'
_MO_METHOD='MO_GAZETTE_EXACT_REGISTERED_HTML_ORIGINAL_ONLY'
_PENDING={'OFFLINE_EXPLICIT_FOREIGN_OFFICIAL_ORIGINAL_PENDING','OFFLINE_EXPLICIT_NAMED_ORIGINAL_PENDING','REQUEST_BUDGET_PENDING','FOREIGN_OFFICIAL_ENTRY_OWN_TEXT_PARSER_PENDING','FOREIGN_OFFICIAL_FETCH_OR_EXACT_SOURCE_IDENTITY_PENDING'}
_METHODS={'TW-LEG':('TW_CURRENT_MOJ_SINGLE_ARTICLE_HTML','CURRENT_OFFICIAL_TW_ARTICLE_FETCHED_HISTORIC_DATE_UNVERIFIED'), 'UK-CASE':('UK_TNA_JUDGMENT_XML_PARAGRAPH','OFFICIAL_UK_JUDGMENT_PARAGRAPH_FETCHED_SUBSEQUENT_HISTORY_AND_APPLICATION_PENDING')}

def _hash(v):
    return sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def _text(v):
    return ' '.join(v.split())

def _iso(v):
    try:return isinstance(v,str) and date.fromisoformat(v).isoformat()==v
    except ValueError:return False

def normalize_request(r, registered_entry_ids=None):
    if not isinstance(r,dict):raise ValueError('FOREIGN_REQUEST_OBJECT_REQUIRED')
    if any(r.get(k) is not None for k in ('instrument_id','version_id','hk_cap','hk_section')):
        raise ValueError('FOREIGN_AND_OTHER_JURISDICTION_LOCATORS_MUST_NOT_MIX')
    req={k:r.get(k) for k in _REQUEST_KEYS}
    eid=req['foreign_entry_id']
    if not isinstance(eid,str) or eid not in _ENTRIES or (registered_entry_ids is not None and eid not in registered_entry_ids):
        raise ValueError('FOREIGN_ENTRY_ID_NOT_REGISTERED')
    for k in ('foreign_record_id','instrument_name','article_id'):
        v=req[k]
        if not isinstance(v,str) or not v.strip() or len(v)>500 or any(ord(c)<32 for c in v):raise ValueError('FOREIGN_EXPLICIT_TITLE_RECORD_AND_ARTICLE_REQUIRED')
        req[k]=v.strip()
    if not _iso(req['occurrence_date']):raise ValueError('FOREIGN_OCCURRENCE_DATE_ISO_REQUIRED')
    if req['branch_id'] is not None and (not isinstance(req['branch_id'],str) or not req['branch_id']):raise ValueError('FOREIGN_BRANCH_ID_INVALID')
    if eid=='TW-LEG':
        if not re.fullmatch(r'[A-Z][0-9]{7}',req['foreign_record_id']):raise ValueError('TW_MOJ_PCODE_REQUIRED')
        if not re.fullmatch(r'[1-9][0-9]{0,4}(?:-[1-9][0-9]{0,3})?',req['article_id']):raise ValueError('TW_EXACT_NUMBERED_ARTICLE_REQUIRED')
    if eid=='UK-CASE':
        # Only the public Supreme Court XML structure tested by this adapter.
        if not re.fullmatch(r'uksc/(?:19|20)[0-9]{2}/[1-9][0-9]{0,4}',req['foreign_record_id']):raise ValueError('UK_EXACT_UKSC_RECORD_ID_REQUIRED')
        if not re.fullmatch(r'[1-9][0-9]{0,4}',req['article_id']):raise ValueError('UK_EXACT_NUMBERED_PARAGRAPH_REQUIRED')
    return req

def _base(req):
    eid=req['foreign_entry_id'];jur,entry=_ENTRIES[eid]
    return {**req,'request_sha256':_hash(req),'jurisdiction':jur,'official_search_entry':entry,'actual_applicability_not_inferred':True}

def pending_result(req,status='FOREIGN_OFFICIAL_ENTRY_OWN_TEXT_PARSER_PENDING'):
    req=normalize_request(req)
    if status not in _PENDING:raise ValueError('FOREIGN_PENDING_STATUS_INVALID')
    return {**_base(req),'retrieval_status':status}

def _url(req):
    eid=req['foreign_entry_id'];record=req['foreign_record_id']
    if eid=='TW-LEG':return 'https://law.moj.gov.tw/LawClass/LawSingle.aspx?'+urllib.parse.urlencode({'pcode':record,'flno':req['article_id']})
    if eid=='UK-CASE':return 'https://caselaw.nationalarchives.gov.uk/'+record+'/data.xml'
    raise ValueError('FOREIGN_OWN_TEXT_PARSER_NOT_CONNECTED')

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        raise ValueError('FOREIGN_EXACT_OFFICIAL_URL_REDIRECT_UNVERIFIED')

def _fetch(url,transport=None):
    if transport is not None:
        raw=transport(url,'GET',None,{'Accept':'text/html, application/xml', 'User-Agent':'JWZ-Official-Entry/1.0'})
    else:
        request=urllib.request.Request(url,method='GET',headers={'Accept':'text/html, application/xml', 'User-Agent':'JWZ-Official-Entry/1.0'})
        with urllib.request.build_opener(_NoRedirect()).open(request,timeout=12) as res:
            if res.status!=200 or res.geturl()!=url:raise ValueError('FOREIGN_EXACT_OFFICIAL_RESPONSE_URL_OR_STATUS_UNVERIFIED')
            raw=res.read(_MAX_BYTES+1)
    if not isinstance(raw,bytes) or not raw or len(raw)>_MAX_BYTES:raise ValueError('FOREIGN_BOUNDED_ORIGINAL_BYTES_REQUIRED')
    return raw

class _TWPage(HTMLParser):
    """Capture only official anchor law-name, exact numbered article and state row."""
    _void={'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}
    def __init__(self):
        super().__init__(convert_charrefs=True);self.stack=[];self.active=[];self.captures={'title':[],'number':[],'article':[],'state':[]}
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs);classes=set((attrs.get('class') or '').split());ident=attrs.get('id');depth=len(self.stack)
        if tag in ('script','style'):self.stack.append(tag);return
        if tag=='br':
            for x in self.active:x['parts'].append('\n')
        if tag not in self._void:
            self.stack.append(tag)
            if tag=='a' and ident=='hlLawName':self.active.append({'kind':'title','depth':depth,'attrs':attrs,'parts':[]})
            elif tag=='div' and 'col-no' in classes:self.active.append({'kind':'number','depth':depth,'attrs':attrs,'parts':[]})
            elif tag=='div' and 'law-article' in classes:self.active.append({'kind':'article','depth':depth,'attrs':attrs,'parts':[]})
            elif tag=='tr' and ident=='VaildState':self.active.append({'kind':'state','depth':depth,'attrs':attrs,'parts':[]})
            elif tag in ('div','p'):
                for x in self.active:
                    if x['kind'] in ('article','state'):x['parts'].append('\n')
    def handle_endtag(self,tag):
        if tag not in self.stack:return
        depth=len(self.stack)-1-self.stack[::-1].index(tag)
        self.stack=self.stack[:depth]
        for x in list(self.active):
            if x['depth']>=depth:
                self.active.remove(x);self.captures[x['kind']].append((x['attrs'],_text(''.join(x['parts']))))
    def handle_data(self,data):
        if 'script' not in self.stack and 'style' not in self.stack:
            for x in self.active:x['parts'].append(data)

def _parse_tw(req,raw):
    parser=_TWPage();parser.feed(raw.decode('utf-8-sig'));parser.close();c=parser.captures
    if any(len(c[k])!=1 for k in ('title','number','article')):raise ValueError('TW_SINGLE_ARTICLE_OFFICIAL_STRUCTURE_NOT_UNIQUE')
    attrs,title=c['title'][0];link=urllib.parse.urlsplit(attrs.get('href',''));code=urllib.parse.parse_qs(link.query).get('pcode')
    if title!=req['instrument_name'] or link.path!='LawAll.aspx' or code!=[req['foreign_record_id']]:raise ValueError('TW_EXACT_TITLE_PCODE_DRIFT')
    num=re.sub(r'\s+','',c['number'][0][1]);article=c['article'][0][1]
    # The portal displays additions such as 第 166-1 條. No neighboring article.
    if num!='第'+req['article_id']+'條' or not article:raise ValueError('TW_EXACT_ARTICLE_NUMBER_DRIFT_OR_EMPTY')
    if len(c['state'])>1:raise ValueError('TW_MULTIPLE_EFFECT_STATUS_ROWS')
    record=req['foreign_record_id']
    return {'title':title,'article_text':article,'locator':num,'official_record_id':record,
            'source_type':'TAIWAN_CURRENT_CONSOLIDATED_STATUTE_ARTICLE',
            'version_identity_status':'CURRENT_PORTAL_TEXT_ONLY_HISTORICAL_VERSION_AND_COMMENCEMENT_UNVERIFIED',
            'official_effect_status_notice':c['state'][0][1] if c['state'] else None,
            'official_version_history_entry':'https://law.moj.gov.tw/LawClass/LawHistory.aspx?pcode='+record,
            'behavior_time_version_verified':False}

_A='{http://docs.oasis-open.org/legaldocml/ns/akn/3.0}'
_U='{https://caselaw.nationalarchives.gov.uk/akn}'
def _one(node,path):
    rows=node.findall(path)
    if len(rows)!=1:raise ValueError('UK_EXACT_XML_IDENTITY_ELEMENT_NOT_UNIQUE')
    return rows[0]

def _parse_uk(req,raw):
    if re.search(br'<!\s*(?:DOCTYPE|ENTITY)',raw,re.I):raise ValueError('UK_UNTRUSTED_XML_DECLARATION')
    root=ET.fromstring(raw)
    if root.tag!=_A+'akomaNtoso':raise ValueError('UK_OFFICIAL_AKOMA_NTOSO_REQUIRED')
    judgment=_one(root,_A+'judgment');meta=_one(judgment,_A+'meta');work=_one(meta,_A+'identification/'+_A+'FRBRWork')
    title=_one(work,_A+'FRBRname').get('value');uri=_one(work,_A+'FRBRuri').get('value');jd=_one(work,_A+'FRBRdate').get('date')
    expr=_one(meta,_A+'identification/'+_A+'FRBRExpression');manifest=_one(meta,_A+'identification/'+_A+'FRBRManifestation')
    eid=req['foreign_record_id'];year,number=eid.split('/')[1:];citation='['+year+'] UKSC '+number
    prop=_one(meta,_A+'proprietary')
    if title!=req['instrument_name'] or uri!='https://caselaw.nationalarchives.gov.uk/id/'+eid or not _iso(jd) or jd[:4]!=year or _one(expr,_A+'FRBRuri').get('value')!='https://caselaw.nationalarchives.gov.uk/'+eid or _one(manifest,_A+'FRBRuri').get('value')!=_url(req) or _one(prop,_U+'cite').text!=citation:
        raise ValueError('UK_EXACT_TITLE_NEUTRAL_CITATION_RECORD_DATE_DRIFT')
    n=req['article_id'];paras=[p for p in judgment.iter(_A+'paragraph') if p.get('eId')=='para_'+n]
    if len(paras)!=1:raise ValueError('UK_EXACT_PARAGRAPH_LOCATOR_NOT_UNIQUE')
    p=paras[0];label=_one(p,_A+'num').text
    if _text(label or '')!=n+'.' or any(z is not p for z in p.iter(_A+'paragraph')):raise ValueError('UK_EXACT_PARAGRAPH_NUMBER_OR_NESTED_BOUNDARY_UNVERIFIED')
    article=_text(' '.join(_text(''.join(x.itertext())) for x in p if x.tag!=_A+'num'))
    if not article:raise ValueError('UK_PARAGRAPH_TEXT_EMPTY')
    return {'title':title,'article_text':article,'locator':'para_'+n,'official_record_id':eid,
            'source_type':'PUBLIC_UK_SUPREME_COURT_JUDGMENT_NOT_STATUTE', 'neutral_citation':citation,'judgment_date':jd,
            'judgment_date_relation_to_occurrence':'JUDGMENT_POSTDATES_OCCURRENCE' if jd>req['occurrence_date'] else 'JUDGMENT_ON_OR_BEFORE_OCCURRENCE_NOT_APPLICABILITY',
            'version_identity_status':'OFFICIAL_CURRENT_ARCHIVE_REPRESENTATION_SUBSEQUENT_HISTORY_AND_AUTHORITY_UNVERIFIED',
            'behavior_time_version_verified':False}

def _un_cisg_exact(req):
    return (req['foreign_entry_id']=='UN-TREATIES' and req['foreign_record_id']==_UN_CISG_RECORD and
            req['instrument_name']==_UN_CISG_TITLE and bool(re.fullmatch(r'[1-9][0-9]{0,2}',req['article_id'])))

def _resolve_un_original(req,transport):
    base=_base(req)
    try:
        raw=_fetch(_UN_CISG_URL,transport)
        if not raw.startswith(b'%PDF-') or sha256(raw).hexdigest()!=_UN_CISG_SHA:
            raise ValueError('UN_EXACT_REGISTERED_PDF_FINGERPRINT_OR_CONTAINER_UNVERIFIED')
        receipt={**req,'request_sha256':base['request_sha256'],'official_record_url':_UN_CISG_URL,
                 'official_treaty_registration_entry':_UN_CISG_REGISTRY,'official_depositary_status_entry':_UN_CISG_DEPOSITARY,
                 'original_sha256':_UN_CISG_SHA,'original_file_size':len(raw),'original_format':'PDF',
                 'source_type':'OFFICIAL_UN_REGISTERED_TREATY_TEXT_ORIGINAL_NOT_EXTRACTED_ARTICLE',
                 'article_text_extracted':False,'article_page_or_boundary_verified':False,
                 'behavior_time_version_verified':False,'contracting_party_status_reservations_territorial_application_verified':False,
                 'actual_applicability_not_inferred':True}
        receipt['receipt_sha256']=_hash(receipt)
        out={**base,'official_url':_UN_CISG_URL,'source_method':_UN_PDF_METHOD,'retrieval_status':_UN_PDF_STATUS,
             'actual_official_original_receipt':receipt}
        verify_result(req,out)
        return out
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,AssertionError) as err:
        return {**pending_result(req,'FOREIGN_OFFICIAL_FETCH_OR_EXACT_SOURCE_IDENTITY_PENDING'),'fetch_error':type(err).__name__+': '+str(err)[:160]}

def _mo_exact(req):
    return (req['foreign_entry_id']=='MO-GAZETTE' and req['foreign_record_id']==_MO_RECORD and
            req['instrument_name']==_MO_TITLE and bool(re.fullmatch(r'[1-9][0-9]{0,2}',req['article_id'])))

def _resolve_mo_original(req,transport):
    base=_base(req)
    try:
        raw=_fetch(_MO_URL,transport)
        if not raw.lstrip().lower().startswith(b'<html') or sha256(raw).hexdigest()!=_MO_SHA:
            raise ValueError('MO_EXACT_REGISTERED_HTML_FINGERPRINT_OR_CONTAINER_UNVERIFIED')
        receipt={**req,'request_sha256':base['request_sha256'],'official_record_url':_MO_URL,
                 'official_later_commencement_amendment_reference':_MO_LATER,
                 'original_sha256':_MO_SHA,'original_file_size':len(raw),'original_format':'HTML_BIG5',
                 'source_type':'OFFICIAL_MO_GAZETTE_DECREED_CODE_HTML_ORIGINAL_NOT_EXTRACTED_ARTICLE',
                 'article_text_extracted':False,'article_page_or_boundary_verified':False,
                 'behavior_time_version_verified':False,'authoritative_gazette_pdf_and_revision_chain_verified':False,
                 'actual_applicability_not_inferred':True}
        receipt['receipt_sha256']=_hash(receipt)
        out={**base,'official_url':_MO_URL,'source_method':_MO_METHOD,'retrieval_status':_MO_STATUS,
             'actual_official_original_receipt':receipt}
        verify_result(req,out)
        return out
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,AssertionError) as err:
        return {**pending_result(req,'FOREIGN_OFFICIAL_FETCH_OR_EXACT_SOURCE_IDENTITY_PENDING'),'fetch_error':type(err).__name__+': '+str(err)[:160]}

def resolve_request(req,*,transport=None):
    req=normalize_request(req);base=_base(req);eid=req['foreign_entry_id']
    if _un_cisg_exact(req):return _resolve_un_original(req,transport)
    if _mo_exact(req):return _resolve_mo_original(req,transport)
    if eid not in _METHODS:return pending_result(req)
    try:
        url=_url(req);raw=_fetch(url,transport);details=(_parse_tw if eid=='TW-LEG' else _parse_uk)(req,raw)
        method,status=_METHODS[eid]
        receipt={**details,'foreign_entry_id':eid,'jurisdiction':base['jurisdiction'],'article_id':req['article_id'],'occurrence_date':req['occurrence_date'],
                 'request_sha256':base['request_sha256'],'official_record_url':url,'original_sha256':sha256(raw).hexdigest(),'original_file_size':len(raw),
                 'article_sha256':sha256(details['article_text'].encode()).hexdigest(), 'actual_applicability_not_inferred':True}
        receipt['receipt_sha256']=_hash(receipt)
        out={**base,'official_url':url,'source_method':method,'retrieval_status':status,'actual_official_article_receipt':receipt}
        verify_result(req,out)
        return out
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,ET.ParseError,AssertionError) as err:
        return {**pending_result(req,'FOREIGN_OFFICIAL_FETCH_OR_EXACT_SOURCE_IDENTITY_PENDING'),'fetch_error':type(err).__name__+': '+str(err)[:160]}

def verify_result(req,out):
    """Replay request/identity/receipt conservation. No network during validation."""
    req=normalize_request(req);base=_base(req);eid=req['foreign_entry_id']
    if not isinstance(out,dict) or any(out.get(k)!=v for k,v in base.items()):raise AssertionError('FOREIGN_REQUEST_IDENTITY_DRIFT')
    status=out.get('retrieval_status');receipt=out.get('actual_official_article_receipt')
    orig=out.get('actual_official_original_receipt')
    if orig and _mo_exact(req):
        if receipt or status!=_MO_STATUS or out.get('source_method')!=_MO_METHOD or out.get('official_url')!=_MO_URL or not isinstance(orig,dict):raise AssertionError('MO_GAZETTE_ORIGINAL_SOURCE_IDENTITY_DRIFT')
        expected={**req,'request_sha256':base['request_sha256'],'official_record_url':_MO_URL,'official_later_commencement_amendment_reference':_MO_LATER,'original_sha256':_MO_SHA,'original_format':'HTML_BIG5','source_type':'OFFICIAL_MO_GAZETTE_DECREED_CODE_HTML_ORIGINAL_NOT_EXTRACTED_ARTICLE','article_text_extracted':False,'article_page_or_boundary_verified':False,'behavior_time_version_verified':False,'authoritative_gazette_pdf_and_revision_chain_verified':False,'actual_applicability_not_inferred':True}
        if any(orig.get(k)!=v for k,v in expected.items()) or 'article_text' in orig or 'article_sha256' in orig or type(orig.get('original_file_size')) is not int or not 1<=orig['original_file_size']<=_MAX_BYTES or orig.get('receipt_sha256')!=_hash({k:v for k,v in orig.items() if k!='receipt_sha256'}):raise AssertionError('MO_GAZETTE_ORIGINAL_RECEIPT_OR_LIMITATIONS_DRIFT')
        return True
    if orig:
        if receipt or not _un_cisg_exact(req) or status!=_UN_PDF_STATUS or out.get('source_method')!=_UN_PDF_METHOD or out.get('official_url')!=_UN_CISG_URL or not isinstance(orig,dict):raise AssertionError('UN_PDF_ORIGINAL_SOURCE_IDENTITY_DRIFT')
        expected={**req,'request_sha256':base['request_sha256'],'official_record_url':_UN_CISG_URL,'official_treaty_registration_entry':_UN_CISG_REGISTRY,'official_depositary_status_entry':_UN_CISG_DEPOSITARY,'original_sha256':_UN_CISG_SHA,'original_format':'PDF','source_type':'OFFICIAL_UN_REGISTERED_TREATY_TEXT_ORIGINAL_NOT_EXTRACTED_ARTICLE','article_text_extracted':False,'article_page_or_boundary_verified':False,'behavior_time_version_verified':False,'contracting_party_status_reservations_territorial_application_verified':False,'actual_applicability_not_inferred':True}
        if any(orig.get(k)!=v for k,v in expected.items()) or 'article_text' in orig or 'article_sha256' in orig or type(orig.get('original_file_size')) is not int or not 1<=orig['original_file_size']<=_MAX_BYTES or orig.get('receipt_sha256')!=_hash({k:v for k,v in orig.items() if k!='receipt_sha256'}):raise AssertionError('UN_PDF_ORIGINAL_RECEIPT_OR_LIMITATIONS_DRIFT')
        return True
    if not receipt:
        if status not in _PENDING or out.get('official_url') or out.get('source_method'):raise AssertionError('FOREIGN_PENDING_RECEIPT_DRIFT')
        return True
    if eid not in _METHODS or (out.get('source_method'),status)!=_METHODS[eid] or out.get('official_url')!=_url(req) or not isinstance(receipt,dict):raise AssertionError('FOREIGN_EXACT_SOURCE_METHOD_OR_URL_DRIFT')
    expected={'title':req['instrument_name'],'official_record_id':req['foreign_record_id'],'foreign_entry_id':eid,'jurisdiction':base['jurisdiction'], 'article_id':req['article_id'],'occurrence_date':req['occurrence_date'],'official_record_url':_url(req),'request_sha256':base['request_sha256'],'actual_applicability_not_inferred':True,'behavior_time_version_verified':False}
    if any(receipt.get(k)!=v for k,v in expected.items()):raise AssertionError('FOREIGN_EXACT_RECEIPT_IDENTITY_DRIFT')
    article=receipt.get('article_text');rawhash=receipt.get('original_sha256');size=receipt.get('original_file_size')
    if not isinstance(article,str) or not article or not isinstance(rawhash,str) or not re.fullmatch('[a-f0-9]{64}',rawhash) or type(size) is not int or not 1<=size<=_MAX_BYTES or receipt.get('article_sha256')!=sha256(article.encode()).hexdigest() or receipt.get('receipt_sha256')!=_hash({k:v for k,v in receipt.items() if k!='receipt_sha256'}):raise AssertionError('FOREIGN_RECEIPT_ORIGINAL_OR_ARTICLE_FINGERPRINT_DRIFT')
    if eid=='TW-LEG':
        if receipt.get('locator')!='第'+req['article_id']+'條' or receipt.get('source_type')!='TAIWAN_CURRENT_CONSOLIDATED_STATUTE_ARTICLE' or receipt.get('version_identity_status')!='CURRENT_PORTAL_TEXT_ONLY_HISTORICAL_VERSION_AND_COMMENCEMENT_UNVERIFIED' or receipt.get('official_version_history_entry')!='https://law.moj.gov.tw/LawClass/LawHistory.aspx?pcode='+req['foreign_record_id']:raise AssertionError('TW_ARTICLE_VERSION_LOCATOR_DRIFT')
    else:
        year,n=req['foreign_record_id'].split('/')[1:];jd=receipt.get('judgment_date')
        if not _iso(jd) or jd[:4]!=year or receipt.get('locator')!='para_'+req['article_id'] or receipt.get('neutral_citation')!='['+year+'] UKSC '+n or receipt.get('source_type')!='PUBLIC_UK_SUPREME_COURT_JUDGMENT_NOT_STATUTE' or receipt.get('version_identity_status')!='OFFICIAL_CURRENT_ARCHIVE_REPRESENTATION_SUBSEQUENT_HISTORY_AND_AUTHORITY_UNVERIFIED' or receipt.get('judgment_date_relation_to_occurrence')!=('JUDGMENT_POSTDATES_OCCURRENCE' if jd>req['occurrence_date'] else 'JUDGMENT_ON_OR_BEFORE_OCCURRENCE_NOT_APPLICABILITY'):raise AssertionError('UK_JUDGMENT_DATE_CITATION_PARAGRAPH_DRIFT')
    return True
