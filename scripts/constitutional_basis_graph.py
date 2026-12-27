"""Lightweight official legal-name/version reverse lookup for the existing law tree.

No full legal documents are stored here. The one authority_universe law_source_tree
manifest pins a compact version/locator index; original sources are fetched on
request and evidence/conditions stay separate from a user's decision. No actual
party affiliation or public authority is inferred from a job, entity or role.
"""
from collections import defaultdict, Counter
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from datetime import date
import json,re

ROOT=Path(__file__).resolve().parents[1]
CONTRACT_ID='JWZ_CONSTITUTIONAL_AUTHORITY_REVERSE_V1'
CATALOG_ID='JWZ_CONSTITUTIONAL_LIGHT_INDEX_V1'
POLICY={'decision_owner':'USER','selected_branch_id':None,'user_judgment':None,
        'original_article_and_behavior_time_applicability_separate':True,
        'no_adjudication_penalty_or_external_action':True,
        'no_party_affiliation_inferred_or_scored':True,
        'no_cross_jurisdiction_or_party_state_law_mixing':True,
        'source_names_and_pending_routes_preserved':True}

def digest(x):return sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),default=str).encode()).hexdigest()
def get(v,path):
    for k in path:
        if isinstance(v,dict):v=v.get(k)
        elif isinstance(v,list) and type(k) is int and 0<=k<len(v):v=v[k]
        else:return None
    return v

def _date(v):
    try:return date.fromisoformat(str(v)[:10])
    except (ValueError,TypeError):return None

def request_policy(case, used=0):
    """Budget counts distinct logical lookups, including failed ones."""
    import os
    mode = str(case.get('official_law_fetch_mode') or os.environ.get('JWZ_OFFICIAL_FETCH_MODE')
               or 'LIVE_LIMITED').upper()
    if mode not in ('LIVE_LIMITED', 'OFFLINE_EXPLICIT'):
        raise ValueError('invalid official law fetch mode')
    if case.get('offline_statutory_review') is True:
        mode = 'OFFLINE_EXPLICIT'
    limits = [case[k] for k in ('max_official_law_fetches','official_article_fetch_limit')
              if case.get(k) is not None]
    if any(type(v) is not int and not (isinstance(v,str) and re.fullmatch('[0-9]{1,9}',v))
           for v in limits) or any(int(v) < 0 for v in limits):
        raise ValueError('invalid official lookup budget')
    cap = min([12] + [int(v) for v in limits]) if limits else 4
    return mode, max(0, cap - used)


def _num(v):
    if not v or len(v)>12:
        return None
    if v.isdecimal():
        return int(v)
    # Only allow a complete unit sequence. Malformed characters must not
    # turn into a different, otherwise valid article or amendment.
    v = v.replace('〇','零').replace('两','二')
    digits = '零一二三四五六七八九'
    if all(c in digits for c in v):
        return int(''.join(str(digits.index(c)) for c in v))
    def section(text):
        if not text:
            return None
        number = 0
        pending = 0
        previous = 10000
        zero = False
        for i, c in enumerate(text):
            if c == '零':
                if not number or pending or zero:
                    return None
                zero = True
            elif c in digits:
                if pending:
                    return None
                pending = digits.index(c)
            else:
                unit = {'十':10,'百':100,'千':1000}.get(c)
                if not unit or unit>=previous or (not pending and (i or unit!=10)):
                    return None
                if number and (unit*10 < previous) != zero:
                    return None
                number += (pending or 1)*unit
                previous,pending,zero = unit,0,False
        if zero and not pending or (number and pending and (previous>10) != zero):
            return None
        return number+pending
    if '万' not in v:
        return section(v)
    high, _, low = v.partition('万')
    left = section(high)
    if not left or '万' in low:
        return None
    if not low:
        return left*10000
    right = section(low.removeprefix('零'))
    if not right or (right<1000) != low.startswith('零'):
        return None
    return left*10000+right

_CN='[零〇一二两三四五六七八九十百千万0-9]+'
def article_key(v):
    if not isinstance(v,str):return None
    # Cache only short immutable locators. Never retain document passages.
    return _article_key(v.strip()) if len(v) <= 64 else _article_key.__wrapped__(v.strip())


@lru_cache(maxsize=4096)
def _article_key(s):
    m=re.fullmatch(r'第('+_CN+r')条(?:之('+_CN+r'))?',s)
    if m:
        a,b=_num(m[1]),_num(m[2]) if m[2] else None
        if a and (not m[2] or b):return str(a)+('-'+str(b) if b is not None else '')
        return None
    if re.fullmatch(r'\d+(?:-\d+)?',s):
        if any(len(n)>12 for n in s.split('-')):return None
        return '-'.join(str(int(n)) for n in s.split('-')) if all(int(n)>0 for n in s.split('-')) else None
    if re.fullmatch(r'第'+_CN+r'项',s):
        number = _num(s[1:-1])
        return 'ITEM:'+str(number) if number else None
    return 'LOCATOR:'+s if s else None

def _article_mentions(s):
    # Only for a structured law locator, NEVER arbitrary user document text.
    if not isinstance(s,str):return []
    out=[]
    # Parse compound numbers before ranges. Never fall back to the parent
    # article if an amendment suffix is present, including an incomplete one.
    locator=r'第('+_CN+r')条(?:之('+_CN+r'))?(?!之)|第([0-9、,，—–\-至\s]+)条(?!之)'
    for m in re.finditer(locator,s):
        if m[1]:
            key=article_key(m[0])
            if key:out.append(key)
            continue
        for p in re.split(r'[、,，\s]+',m[3]):
            if len(p)>25:continue
            if p.isdigit() and len(p)<=12 and int(p)>0:out.append(str(int(p)))
            elif re.fullmatch(r'\d+[—–\-至]\d+',p):
                x,y=map(int,re.split(r'[—–\-至]',p))
                if x>0 and 0<=y-x<=100:out.extend(str(n) for n in range(x,y+1))
    return list(dict.fromkeys(out))

@lru_cache(maxsize=3)
def _parse_catalog(raw):return json.loads(raw)

def catalog(tree=None):
    if tree is None:tree=json.loads((ROOT/'rules/authority_universe.json').read_text(encoding='utf-8'))['law_source_tree']
    manifest=tree.get('operative_basis_catalog')
    if not manifest:return None
    if manifest.get('contract_id')!=CATALOG_ID or manifest.get('resource')!='rules/constitutional_authority_index.json':raise AssertionError('CONSTITUTIONAL_CATALOG_MANIFEST_MISSING')
    raw=(ROOT/manifest['resource']).read_bytes()
    if sha256(raw).hexdigest()!=manifest['sha256']:raise AssertionError('CONSTITUTIONAL_CATALOG_FILE_DRIFT')
    c=_parse_catalog(raw)
    return c

def validate_catalog(tree):
    c=catalog(tree)
    if c is None:raise AssertionError('CONSTITUTIONAL_CATALOG_REQUIRED')
    manifest=tree['operative_basis_catalog'];nodes={n['node_id']:n for n in tree['nodes']}; index={r['instrument_id']:r for r in c['instruments']}
    if len(index)!=len(c['instruments']) or len(index)!=manifest['canonical_instrument_count'] or len(c['versions'])!=manifest['version_count']:
        raise AssertionError('CONSTITUTIONAL_CATALOG_INSTRUMENT_ID_DRIFT')
    version_ids=set();art_count=0;channel_ids=set()
    for r in index.values():
        if r['node_id'] not in nodes or not r['title_zh'] or not r['official_index'].startswith('https://'):raise AssertionError('CONSTITUTIONAL_NAME_NODE_OR_ENTRY_MISSING')
    for v in c['versions']:
        vid=v['version_id'];iid=v['instrument_id']
        if vid in version_ids or iid not in index or v['node_id']!=index[iid]['node_id'] or not v['official_url'].startswith('https://'):
            raise AssertionError('CONSTITUTIONAL_VERSION_ID_NODE_OR_OFFICIAL_SOURCE_DRIFT')
        version_ids.add(vid);keys=set();start,end=_date(v.get('effective_from')),_date(v.get('effective_until_exclusive'))
        for k in ('published_date','effective_from','effective_until_exclusive'):
            if v.get(k) is not None and (not _date(v[k]) or len(v[k])!=10):raise AssertionError('CONSTITUTIONAL_VERSION_DATE_INVALID')
        if start and end and start>=end:raise AssertionError('CONSTITUTIONAL_VERSION_WINDOW_INVALID')
        if v.get('raw_sha256') and not re.fullmatch('[a-f0-9]{64}',v['raw_sha256']):raise AssertionError('CONSTITUTIONAL_SOURCE_HASH_INVALID')
        for alt in v.get('verified_alternate_official_sources',[]):
            from urllib.parse import urlsplit
            u=urlsplit(alt.get('official_url',''))
            if u.scheme!='https' or u.username or u.password or u.port or not u.hostname or not alt.get('full_article_fingerprints_match_primary') or alt.get('version_id')!=vid or alt.get('full_article_count')!=v.get('verified_document_article_count') or not re.fullmatch('[a-f0-9]{64}',alt.get('raw_sha256','')) or not re.fullmatch('[a-f0-9]{64}',alt.get('ordered_compact_document_sha256','')):
                raise AssertionError('CONSTITUTIONAL_ALTERNATE_SOURCE_EDITION_OR_FINGERPRINT_DRIFT')
            parts=alt.get('ordered_article_compact_sha256',[])
            if len(parts)!=alt['full_article_count'] or not all(re.fullmatch('[a-f0-9]{64}',x) for x in parts) or sha256(''.join(parts).encode()).hexdigest()!=alt['ordered_compact_document_sha256']:raise AssertionError('CONSTITUTIONAL_ALTERNATE_ORDERED_ARTICLE_HASH_DRIFT')
        for a in v['articles']:
            k=article_key(a['article_id']);art_count+=1
            if k in keys or not k or 'article_text' in a:raise AssertionError('CONSTITUTIONAL_ARTICLE_LOCATOR_DUPLICATED_OR_FULL_TEXT_IN_SOURCE')
            keys.add(k)
            if a.get('article_sha256') and (not v.get('raw_sha256') or not re.fullmatch('[a-f0-9]{64}',a['article_sha256'])):raise AssertionError('CONSTITUTIONAL_ARTICLE_HASH_WITHOUT_SOURCE')
        for ch in v['channels']:
            channel_ids.add(ch['channel_id'])
            if not ch['scope_zh'] or not ch['subject_condition_zh'] or 'article_text' in ch:raise AssertionError('CONSTITUTIONAL_CHANNEL_CONDITIONS_MISSING')
    if art_count!=manifest['indexed_article_locator_count'] or len(channel_ids)!=manifest['channel_count']:
        raise AssertionError('CONSTITUTIONAL_CATALOG_LOCATOR_COUNT_DRIFT')
    for old,new in c['aliases'].items():
        if new not in index or old in index:raise AssertionError('CONSTITUTIONAL_ALIAS_NOT_SINGLE_TRUTH')
    for old in tree['indexed_instruments']:
        if c['aliases'].get(old['instrument_id'],old['instrument_id']) not in index:raise AssertionError('CONSTITUTIONAL_OLD_NAME_LOST')
    for b in c['registry_bridges']:
        if b['instrument_id'] not in index or not b['original_title']:raise AssertionError('CONSTITUTIONAL_OLD_PROVIDER_NAME_BRIDGE_LOST')
    for route,b in c['existing_route_basis'].items():
        if any(x['instrument_id'] not in index for x in b):raise AssertionError('CONSTITUTIONAL_ROUTE_LAW_NAME_MISSING')
    # Party norms are in the separate party root, never state-law hierarchy.
    if any(v['instrument_id'] in ('INST:050','INST:051','INST:052','INST:053','INST:054') and not v['node_id'].startswith('PRC_PARTY_') for v in c['versions']):raise AssertionError('CONSTITUTIONAL_PARTY_STATE_LAW_MIXED')
    return c

class Lookup:
    def __init__(self,c):
        self.c=c;self.inst={r['instrument_id']:r for r in c['instruments']};self.versions=defaultdict(list);self.byvid={};self.bytitle=defaultdict(set);self.byurl=defaultdict(set);self.bykey=defaultdict(list);self.channels=defaultdict(list)
        for i in c['instruments']:self.bytitle[i['title_zh']].add(i['instrument_id'])
        for v in c['versions']:
            iid=v['instrument_id'];self.versions[iid].append(v);self.byvid[v['version_id']]=v;self.bytitle[v['title_zh']].add(iid);self.byurl[v['official_url']].add(iid)
            for ch in v['channels']:self.channels[ch['channel_id']].append((v,ch))
        for b in c['registry_bridges']:
            self.bykey[b['source_key']].append(b);self.bytitle[b['original_title']].add(b['instrument_id'])
            if b.get('official_url'):self.byurl[b['official_url']].add(b['instrument_id'])
        self._resolved={}
    def canonical(self,iid):return self.c['aliases'].get(iid,iid)
    def version_status(self,v,when):
        t=_date(when);start=_date(v.get('effective_from'));end=_date(v.get('effective_until_exclusive'))
        if not t:return 'OCCURRENCE_DATE_UNKNOWN_REVIEW_VERSION'
        if start and t<start:return 'BEFORE_THIS_VERSION_EFFECTIVE_HISTORICAL_OR_TRANSITION_REVIEW'
        if end and t>=end:return 'ON_OR_AFTER_RECORDED_SUCCESSOR_REVIEW_TRANSITION'
        if not start:return 'EFFECTIVE_DATE_UNVERIFIED_REVIEW_VERSION'
        return 'WITHIN_RECORDED_VERSION_WINDOW_CANDIDATE_NOT_APPLICABILITY' if end else 'ON_OR_AFTER_RECORDED_EFFECTIVE_DATE_SUBSEQUENT_CHANGES_AND_TRANSITION_PENDING'
    def find(self,iid,article_ids,when):
        iid=self.canonical(iid);keys=tuple(dict.fromkeys(article_ids));cachekey=(iid,keys,when)
        if cachekey in self._resolved:return self._resolved[cachekey]
        inst=self.inst[iid];versions=[]
        for v in self.versions[iid]:
            indexed={article_key(a['article_id']):a for a in v['articles']};parts=[]
            for k in keys:
                a=indexed.get(k)
                parts.append({'article_key':k,'article_id':a['article_id'] if a else (_exact_article_display(v,k) or k),
                    'locator':a.get('locator') if a else '指定规范及版本的精确条款待通过官方原文定位',
                    'article_sha256_at_catalog_check':a.get('article_sha256') if a else None,
                    'source_locator_status':a.get('source_status') if a else 'ARTICLE_OR_VERSION_LOCATOR_PENDING',
                    'official_text_not_reproduced_or_permanently_current':True})
            channel_refs=[]
            for ch in v['channels']:
                if keys and not set(keys)&{article_key(x) for x in ch['article_ids']}:continue
                channel_refs.append({'channel_id':ch['channel_id'],'scope_zh':ch['scope_zh'],'subject_condition_zh':ch['subject_condition_zh'],'article_ids':ch['article_ids'],'limitations_zh':ch['limitations_zh'],
                    'related_norm_names':[{'instrument_id':i,'title_zh':self.inst[i]['title_zh'],'official_search_entry':self.inst[i]['official_index']} for i in ch['related_instrument_ids'] if i in self.inst],'conditional_not_applicability':True})
            versions.append({'instrument_id':iid,'version_id':v['version_id'],'official_url':v['official_url'],'issuer':v.get('issuer'),
                'published_date':v.get('published_date'),'effective_from':v.get('effective_from'),'effective_until_exclusive':v.get('effective_until_exclusive'),
                'recorded_version_date_relation':self.version_status(v,when),'version_note':v.get('version_note'),
                'source_status_at_catalog_check':v['source_status'],'raw_sha256_at_catalog_check':v.get('raw_sha256'),'article_locators':parts,
                'conditional_channel_basis':channel_refs,'on_demand_query':{'instrument_id':iid,'version_id':v['version_id'],'article_keys':list(keys),'official_url':v['official_url'],'occurrence_date':when},
                'actual_applicability_or_penalty_not_determined':True})
        row={'instrument_id':iid,'title_zh':inst['title_zh'],'source_node_id':inst['node_id'],'official_search_entry':inst['official_index'],'requested_article_keys':list(keys),'version_candidates':versions,
            'source_status':'REGISTERED_VERSION_LOCATORS' if versions else 'NAMED_NORM_OFFICIAL_ORIGINAL_AND_VERSION_PENDING',
            'pending_reason':None if versions else inst.get('pending_reason') or '以规范全名在官方入口检索行为时有效全文和配套解释',
            'version_cross_reference_notes':[n for n in self.c.get('version_cross_reference_notes',[]) if n['instrument_id']==iid],'name_not_same_as_established_legal_applicability':True}
        self._resolved[cachekey]=row;return row

# Explicit existing route metadata; never select a branch by matching a person's name.
_SUBJECT_FORMS={'自然人':'NATURAL_PERSON','个人':'NATURAL_PERSON','法人':'LEGAL_PERSON','企业法人':'LEGAL_PERSON','公司':'LEGAL_PERSON','机关法人':'STATE_ORGAN_LEGAL_PERSON','国家机关':'STATE_ORGAN','机关':'STATE_ORGAN','事业单位':'INSTITUTION','事业单位法人':'INSTITUTION','非法人组织':'UNINCORPORATED_ORGANIZATION','单位':'UNIT_UNSPECIFIED','组织':'ORGANIZATION_UNSPECIFIED','合伙企业':'UNINCORPORATED_ORGANIZATION'}
_PUBLIC_ROLES={'国家公职人员','国家工作人员','公职人员','公务员','人民警察','公安民警','公安人民警察','法官','审判长','审判员','检察官','检察员','司法工作人员','书记员','法官助理','检察官助理','监察官','行政执法人员','国家机关工作人员','人民法院工作人员','人民检察院工作人员','公安机关工作人员'}
_MIL_ROLES={'军人','现役军人','军官','士兵','军士','军队文职人员','军队公职人员','武警军人'}
_GOV_FORMS={'国家机关','机关法人','人民法院','人民检察院','公安机关','监察机关','军队单位','军事机关'}
_MEMBER={'中共党员','党员','中国共产党党员','中共正式党员','中共预备党员'}
_PARTY_NORMS=['INST:050','INST:052','INST:053','INST:054','NEW:party-internal-supervision','NEW:party-complaint-rule']
_NONMEMBER={'非党员','非中共党员','非中国共产党党员','群众','无党派人士','明确非党员'}
_EXPLICIT_OTHER={'民主党派成员','民主党派','民主党成员','无党派人士'}

def _source_profile_values(profile,field,corpus,case_id,*,exact_case_only=False):
    sources={x['doc_id']:x for x in corpus.get('sources',[])};rows=[]
    for o in (profile.get('fields',{}).get(field,{}).get('observations') or []):
        did=o.get('doc_id');doc=sources.get(did) or {}
        if o.get('source_span_verified') and did in sources and (doc.get('case_id')==case_id if exact_case_only else doc.get('case_id') in (case_id,None,'')):
            # Re-read the exact already fully ingested field. No positive party
            # report may be created from a negative substring (非党员 contains 党员)
            # or from an ambiguous/conditional source span. Never infer actual status.
            body=next((x.get('exact_supplied_text') for x in doc.get('machine_fields',[]) if x.get('field')=='body'),None)
            if isinstance(body,str):
                start,end=o.get('start'),o.get('end')
                if type(start) is not int or type(end) is not int or not 0<=start<end<=len(body):continue
                exact=body[start:end]
                if sha256(exact.encode()).hexdigest()!=o.get('exact_sha256'):continue
                if field=='political_affiliation':
                    value=o.get('value')
                    if o.get('actor_anchor'):
                        from docket_intake import explicit_profile_statement
                        if not explicit_profile_statement(body,start,end,o['actor_anchor'],value,field):continue
                    if value in _MEMBER and any(n in exact for n in ('非党员','非中共党员','非中国共产党党员','不是党员','不是中共党员','不属于中共党员','党籍待核','党籍不明','党员身份待核','是否党员')):continue
                    if value in _NONMEMBER|_MEMBER and any(n in exact for n in ('尚未核实','未核实党籍','党籍未知','或为党员','是否为党员')):continue
            elif field=='political_affiliation':
                # No exact machine text means no positive membership report.
                continue
            # Exact field observations from the existing machine-gated profile.
            rows.append({'value':o.get('value'),'source_doc_id':did,'source_root':o.get('source_root'),'start':o.get('start'),'end':o.get('end'),'exact_sha256':o.get('exact_sha256'),'observed_at':o.get('observed_at'),'source_status':'SOURCE_ANCHORED_REPORTED_NOT_ADJUDICATED'})
    return rows

def _declared_exception(case,profile,case_id):
    # Only explicit structured owner input bound to the exact canonical role.
    # It steers a hypothetical scenario and is not an affiliation finding.
    values=[];groups={str(x.get('case_id') or ''):x for x in (case.get('case_family') or {}).get('cases',[]) if isinstance(x,dict)}
    groups['']=case
    for role in profile.get('case_roles',[]):
        scope=str(role.get('case_id') or '');local=str(role.get('local_actor_id') or '')
        if scope not in ('',case_id) or not local or scope not in groups:continue
        actors=groups[scope].get('actors') or {};row=actors.get(local) if isinstance(actors,dict) else next((r for r in actors if isinstance(r,dict) and str(r.get('actor_id') or r.get('id'))==local),None)
        if not isinstance(row,dict):continue
        for k in ('political_affiliation','party_membership','political_status'):
            value=row.get(k)
            if isinstance(value,str) and value in _NONMEMBER|_EXPLICIT_OTHER:
                values.append({'input_scope':scope,'local_actor_id':local,'field':k,'declared_value':value,'not_verified_affiliation':True})
    return values

def subject_reviews(case,result,terminal,action):
    corpus=terminal['machine_context_intake'];profiles={r['actor_id']:r for r in (result.get('docket_subject_review') or {}).get('actor_profiles',[])};cid=action.get('case_id');when=action.get('occurred_at')
    dockets=(result.get('docket_procedure_intake') or {}).get('dockets',[])
    inland=any(d.get('parsed',{}).get('normalized_docket')==cid for d in dockets)
    forum=case.get('actual_forum') or case.get('forum') or case.get('jurisdiction');inland=inland or forum in ('MAINLAND','中国内地','中华人民共和国','中国大陆')
    if forum in ('香港','HKSAR','澳门','MACAU','台湾','TAIWAN','UK','英国'):inland=False
    out=[]
    for aid in action.get('actor_ids',[]):
        profile=profiles.get(aid) or {};profile_inputs=[(profile,False)];bridge=None
        # A single-case public input may keep the root identity profile under
        # its explicit local ID while the canonical action is scoped by docket.
        # Bridge only the literal root case/local actor ID and exactly same-case
        # source documents; never merge records by a name, alias or a different
        # docket, and never modify the original participant/action ledgers.
        if cid and str(case.get('case_id') or '')==cid and isinstance(case.get('actors'),dict):
            roles={str(r.get('local_actor_id') or '') for r in profile.get('case_roles',[]) if str(r.get('case_id') or '')==cid and r.get('local_actor_id')}
            if len(roles)==1:
                local=next(iter(roles));root_profile=profiles.get(local) or {}
                declared=case['actors'].get(local)
                root_roles=[r for r in root_profile.get('case_roles',[]) if str(r.get('case_id') or '')=='' and r.get('local_actor_id')==local and r.get('source_field')=='actors']
                if root_profile is not profile and isinstance(declared,dict) and len(root_roles)==1 and all(str(r.get('case_id') or '')=='' and r.get('local_actor_id')==local for r in root_profile.get('case_roles',[])):
                    profile_inputs.append((root_profile,True));bridge={'canonical_action_actor_id':aid,'root_profile_actor_id':local,'explicit_root_case_id':cid,'canonical_case_role_local_actor_id':local,'basis':'EXACT_ROOT_CASE_AND_LOCAL_ACTOR_ID_SAME_CASE_MACHINE_SOURCE_ONLY','no_participant_merge_or_name_matching':True}
        rows={}
        for f in ('legal_subject_nature','organization_legal_form','statutory_office','organization_role','procedural_identity','political_affiliation'):
            vals=[]
            for q,strict in profile_inputs:
                for x in _source_profile_values(q,f,corpus,cid,exact_case_only=strict):
                    if strict:x={**x,'source_profile_actor_id':q['actor_id'],'source_binding':'EXACT_ROOT_CASE_LOCAL_ACTOR_ID'}
                    vals.append(x)
            rows[f]=list({digest(x):x for x in vals}.values())
        # Machine-conserved split-typography signatures (审/判/员/姓/名)
        # use the existing exact action and canonical local-ID binding. A
        # whitespace-normalized role is never asserted from an unrelated
        # person's name, an unbound claimant statement or a docket label.
        import documentary_source_conduction as docsource
        signature_bindings=[]
        for sig in (result.get('documentary_source_review') or {}).get('source_signature_role_bindings',[]):
            if sig.get('actor_id')!=aid or sig.get('case_id')!=cid or sig.get('original_action_id')!=action.get('action_id') or sig.get('original_action_digest')!=action.get('source_record_digest'):continue
            v=sig['actor_role_report'];a=v['anchor'];compact=''.join(a['exact'].split())
            if not docsource.checked_anchor(corpus,a) or v['name'] not in compact or v['role'] not in compact:continue
            val=v['role']; shape=v['subject_shape']
            datum={'source_doc_id':a['doc_id'],'source_root':a['source_root'],'start':a['start'],'end':a['end'],'exact_sha256':a['sha256'],'observed_at':v.get('signing_date'),'source_status':'EXACT_DOCUMENT_SIGNING_ROLE_REPORTED_NOT_ADJUDICATED','source_binding':'EXACT_CANONICAL_ACTOR_LOCAL_ID_AND_DOCUMENT_SOURCE_WITH_WHITESPACE_ONLY_NORMALIZATION'}
            if val in _PUBLIC_ROLES|_MIL_ROLES|_GOV_FORMS:rows['statutory_office'].append({**datum,'value':val})
            if shape in _SUBJECT_FORMS:rows['legal_subject_nature'].append({**datum,'value':shape})
            signature_bindings.append({'original_action_id':action['action_id'],'actor_id':aid,'source_doc_id':a['doc_id'],'exact_sha256':a['sha256'],'reported_role':val,'subject_shape_candidate':shape,'actual_mandate_or_membership_not_established':True})
        forms={_SUBJECT_FORMS[o['value']] for f in ('legal_subject_nature','organization_legal_form') for o in rows[f] if o['value'] in _SUBJECT_FORMS}
        offices={o['value'] for f in ('statutory_office','organization_role','procedural_identity') for o in rows[f]};goventity=bool(offices&_GOV_FORMS or forms&{'STATE_ORGAN','STATE_ORGAN_LEGAL_PERSON'})
        declared_offices={o.get('value') for f in ('statutory_office','organization_role','procedural_identity') for q,_ in profile_inputs for o in (q.get('fields',{}).get(f,{}).get('observations') or []) if o.get('status')=='DECLARED_UNVERIFIED' and isinstance(o.get('value'),str)}
        # Distinguish entity form from any individual's personal membership.
        entity=bool(forms-{'NATURAL_PERSON'}) or goventity
        reported_public=bool(offices&_PUBLIC_ROLES) and not entity;reported_military=bool(offices&_MIL_ROLES) and not entity
        memberships={o['value'] for o in rows['political_affiliation']};is_member=bool(memberships&_MEMBER);is_non=bool(memberships&_NONMEMBER)
        exception=list({digest(x):x for q,_ in profile_inputs for x in _declared_exception(case,q,cid)}.values())
        if entity:
            report_status='ENTITY_HAS_NO_INDIVIDUAL_PARTY_MEMBERSHIP_ASSIGNMENT'
        elif is_member and is_non:report_status='CONFLICTING_SOURCE_REPORTS_PARTY_MEMBERSHIP_PENDING'
        elif is_member:report_status='MEMBER_SOURCE_REPORT_NOT_ADJUDICATED_TIME_CHECK'
        elif is_non:report_status='NONMEMBER_SOURCE_REPORT_NOT_ADJUDICATED_TIME_CHECK'
        else:report_status='PARTY_MEMBERSHIP_UNKNOWN_NOT_INFERRED'
        declared_role_condition=bool(declared_offices&(_PUBLIC_ROLES|_MIL_ROLES)) and not entity
        default_context=bool(inland and (reported_public or reported_military or goventity or declared_role_condition))
        default_member=bool(default_context and not entity and not (is_non and not is_member) and not exception)
        # Even with an explicit user exception or reported nonmembership, retain
        # the member legal lookup as a distinct conditional alternative, not a
        # default calculation or current legal applicability.
        out.append({'actor_id':aid,'case_id':cid,'behavior_date':when,'subject_shape_candidates':sorted(forms) or ['SUBJECT_FORM_UNKNOWN'],
            'jurisdiction_context':'MAINLAND_PROCEDURAL_CONTEXT_CANDIDATE' if inland else 'MAINLAND_CONNECTION_NOT_ESTABLISHED',
            'identity_source_reports':{f:v for f,v in rows.items() if f!='political_affiliation'},'exact_root_case_profile_binding':bridge,'exact_document_signing_role_bindings':signature_bindings,
            'source_reported_public_office_condition':reported_public,'source_reported_military_condition':reported_military,'governance_entity_condition':goventity,
            'user_declared_public_or_military_role_condition_unverified':declared_role_condition,
            'party_membership_state':report_status,'party_membership_source_reports':rows['political_affiliation'] if not entity else [],
            'user_explicit_nonmember_scenario_input':exception if not entity else [],
            'default_member_scenario_auto_expanded':default_member,
            'user_default_policy':'USER_REQUESTED_MAINLAND_PUBLIC_OFFICE_OR_MILITARY_MEMBER_CONDITIONAL_CALCULATION_NOT_A_FACT',
            'member_condition_branch':{'condition':'该具体自然人在行为时具党员资格且有关党纪范围和主管机关、行为及时间条件符合；非实际认定',
                'role_in_default_calculation':'PERSONAL_MEMBER_SCENARIO_AUTOMATIC' if default_member else 'CONDITIONAL_ALTERNATIVE_NOT_DEFAULT',
                'instrument_ids':list(_PARTY_NORMS),'no_party_discipline_applied_to_entity_or_unproved_person':True},
            'nonmember_condition_branch':{'condition':'该具体自然人行为时非党员；党员专属党纪不得自动适用，国家法、法定岗位及其他适用规范独立审查','instruction':'KEEP_INDEPENDENT_NATIONAL_LAW_AND_NONPARTY_OPTIONS'},
            'governance_entity_personnel_membership_scenario':{'condition':'如果同一行为涉及治理单位中有独立来源指认的具体工作人员，另按该人党籍条件计算；不对单位赋予党籍、不借给未归属主体','auto_consider_personnel_member_conditions':bool(default_context and entity),'instrument_ids':list(_PARTY_NORMS)},
            'public_state_law_and_disciplinary_basis_separate':True,'actual_party_membership_decided':False,'political_affiliation_probability':None,'user_decision':{'decision_owner':'USER','selected_branch_id':None,'user_judgment':None}})
    if not out:out=[{'actor_id':None,'case_id':cid,'behavior_date':when,'subject_shape_candidates':['ORIGINAL_ACTOR_UNASSIGNED'],'party_membership_state':'UNASSIGNED_SUBJECT_NO_PERSONAL_MEMBERSHIP_ASSIGNED','default_member_scenario_auto_expanded':False,'user_default_policy':'IF_LATER_EXACT_PUBLIC_OFFICE_OR_MILITARY_PERSON_IDENTIFIED_CONSIDER_BOTH_CONDITIONS','actual_party_membership_decided':False,'user_decision':{'decision_owner':'USER','selected_branch_id':None,'user_judgment':None}}]
    return out

def ingress(tree,actions):
    c=validate_catalog(tree);channels=sorted({ch['channel_id'] for v in c['versions'] for ch in v['channels']})
    return {'catalog_sha256':tree['operative_basis_catalog']['sha256'],'source_tree_id':tree['tree_id'],'available_channel_ids':channels,
       'per_original_action':[{'action_id':a['action_id'],'source_record_digest':a.get('source_record_digest'),'actor_ids':a.get('actor_ids',[]),'case_id':a.get('case_id'),'occurred_at':a.get('occurred_at'),'original_path_ids_by_domain':a.get('responsibility_exact_path_ids_by_domain',{}),'all_existing_route_names_available_without_keyword_hit':sorted(c['existing_route_basis']),'all_catalog_channels_available_for_condition_review_not_automatic_application':True} for a in actions.values()],
       'no_new_fact_or_responsibility_ledger':True}

_SHORT_TITLES={'刑法':'INST:004','民法典':'INST:003','民事诉讼法':'INST:006','刑事诉讼法':'INST:005','行政诉讼法':'INST:007','监察法':'INST:015','治安管理处罚法':'INST:010','国家赔偿法':'INST:011','民诉法解释':'INST:040','民事诉讼法解释':'INST:040','公职人员政务处分法':'INST:017','人民法院组织法':'INST:013','人民检察院组织法':'INST:014','法官法':'INST:018','检察官法':'INST:019','人民警察法':'INST:024'}
_BASE_DOMAIN={'PERSONAL_CRIMINAL':['INST:004','INST:005'],'UNIT_CIVIL':['INST:003','INST:006'],'ORGANIZATIONAL':['INST:015','INST:017','INST:013','INST:014']}

def _jurisdiction_entries(case,c):
    forum=case.get('actual_forum') or case.get('forum') or case.get('jurisdiction');labels={'香港':'HKSAR','HKSAR':'HKSAR','澳门':'MACAU','MACAU':'MACAU','台湾':'TAIWAN','TAIWAN':'TAIWAN','英国':'UK','UK':'UK','英格兰':'UK','中国内地':'MAINLAND','中华人民共和国':'MAINLAND','MAINLAND':'MAINLAND','中国大陆':'MAINLAND'}
    known=labels.get(forum)
    return [{'entry_id':e['entry_id'],'jurisdiction':e['jurisdiction'],'name':e['name'],'url':e['url'],'scope_condition':e['scope_condition'],'verification_status':e['verification_status'],
              'case_scope_status':'USER_DECLARED_FORUM_CONDITION_NOT_ADJUDICATED' if known==e['jurisdiction'] else 'JURISDICTION_CONNECTION_REQUIRED_NOT_ASSUMED'} for e in c['jurisdiction_entries']]

def _metadata_lookup(branch,raw,L):
    found=defaultdict(lambda:{'keys':set(),'reasons':set()})
    def add(iid,keys,reason):
        iid=L.canonical(iid)
        if iid in L.inst:found[iid]['keys'].update(keys);found[iid]['reasons'].add(reason)
    # Route codes are exact structured identifiers. Hypothesis IDs carry the
    # specific registered route suffix, not a document-keyword hit.
    routeids=set()
    for r in (raw,branch.get('source_record_identifiers') or {}):
        for k in ('candidate_route','candidate_law_route','candidate_legal_route','route_id'):
            if isinstance(r.get(k),str) and r[k] in L.c['existing_route_basis']:routeids.add(r[k])
        hid=r.get('hypothesis_id')
        if isinstance(hid,str):
            end=hid.rsplit(':',1)[-1]
            if end in L.c['existing_route_basis']:routeids.add(end)
    # Traversal order feeds reverse-basis and downstream binding digests.
    # Order only unordered candidates, never the user's source passages.
    for rid in sorted(routeids):
        for r in L.c['existing_route_basis'][rid]:add(r['instrument_id'],r['article_keys'],'EXACT_EXISTING_ROUTE_ID_AND_REGISTERED_LAW_LOCATOR:'+rid)
    # A specific source ID or source URL may be recognized only from the actual
    # law metadata. A source key by itself must be unambiguous in the bridge.
    laws=branch.get('authority_and_behavior_time_version') or {}
    def visit(value):
        if isinstance(value,dict):
            matched=set();ids=[]
            for k in ('source_id','authority_id','norm_id','rule_id','instrument_id'):
                x=value.get(k)
                if isinstance(x,str):ids.append(x)
            ids.extend(x for x in value.get('authority_refs',[]) if isinstance(x,str)) if isinstance(value.get('authority_refs'),list) else None
            for key in ids:
                if L.canonical(key) in L.inst:matched.add(L.canonical(key));continue
                candidates={r['instrument_id'] for r in L.bykey.get(key,[])}
                if len(candidates)==1:matched.update(candidates)
            for k in ('official_url','url','official_source','legal_source_url','law_source_url','source_url'):
                u=value.get(k)
                if isinstance(u,str):
                    matches=L.byurl.get(u,set())
                    if len(matches)==1:matched.update(matches)
            for k in ('title','title_zh','instrument_title','law','norm_title'):
                n=value.get(k)
                if isinstance(n,str):
                    matches=L.bytitle.get(n,set())
                    if len(matches)==1:matched.update(matches)
            locators=[]
            for k in ('locator','article_id','article','law_article','law_article_zh'):
                if isinstance(value.get(k),str):locators.extend(_article_mentions(value[k]))
            if len(matched)==1:
                for iid in matched:add(iid,locators,'EXACT_LAW_METADATA_SOURCE_ID_OR_TITLE_OR_URL')
            elif len(matched)>1:
                for iid in sorted(matched):add(iid,[],'MULTIPLE_NAMED_AUTHORITY_CANDIDATES_LOCATOR_NOT_ASSIGNED_ACROSS_NORMS')
            # Each key within an actual source-registry object is an explicit
            # declared reference, not a word from case evidence.
            if isinstance(value.get('authority_source_registry_records'),dict):
                for key in value['authority_source_registry_records']:
                    xs={b['instrument_id'] for b in L.bykey.get(key,[])}
                    if len(xs)==1:
                        for iid in xs:add(iid,[],'EXACT_DOCKET_AUTHORITY_REGISTRY_ID')
            for v in value.values():
                if isinstance(v,(dict,list)):visit(v)
                elif isinstance(v,str):named(v)
        elif isinstance(value,list):
            for v in value:visit(v)
    def named(s):
        # A legal-specific string with an exact title/short title adjacent to
        # a locator. Split norm clauses, never transfer bare numbers to another
        # instrument. A title alone remains a named candidate, not applicability.
        for part in re.split(r'[；;\n]',s):
            # Long title first; preserve 民诉法解释 vs 民诉法 distinction.
            candidates=[]
            for title,ids in L.bytitle.items():
                if len(ids)==1 and len(title)>=4:
                    token=part.strip().lstrip('《')
                    if token.startswith(title) and (len(token)==len(title) or token[len(title)] in '》（(第、：: '):candidates.append((title,next(iter(ids))))
            for title,iid in _SHORT_TITLES.items():
                token=part.strip().lstrip('《')
                if token.startswith(title) and (len(token)==len(title) or token[len(title)] in '》（(第、：: '):candidates.append((title,iid))
            if not candidates:continue
            title,iid=max(candidates,key=lambda x:len(x[0]));rest=part.split(title,1)[-1]
            add(iid,_article_mentions(rest),'EXACT_NORM_TITLE_WITH_STRUCTURED_LEGAL_LOCATOR')
    visit(laws)
    for key in ('law_article_zh','law_article','law_source_url','authority_refs','behavior_time_authority_candidates','statutory_basis_candidate'):
        if key in raw:visit({key:raw[key]})
    return found

def _fallback(branch,raw,action_rows,L):
    family=branch['family'];domain=branch.get('domain') or raw.get('domain')
    ids=list(_BASE_DOMAIN.get(domain,[]))
    if family.startswith('DOCKET_') or family.startswith('DOSSIER_') or family.startswith('PROCEDURAL_') or 'PROCEDUR' in family or 'COURT' in family or 'FOUNDATION' in family:
        # Name the possible procedural norms, not assign all as applicable.
        ids+=['INST:006','INST:005','INST:007','INST:013','INST:014','INST:011']
    if 'OFFICIAL_SOURCE' in family or 'LAW_SOURCE_TREE' in family:ids+=['INST:001','INST:002']
    if not ids:ids=['INST:001','INST:002','INST:003','INST:004','INST:005','INST:006','INST:007','INST:015']
    return [L.canonical(i) for i in dict.fromkeys(ids) if L.canonical(i) in L.inst]

def _han(n):
    v='零一二三四五六七八九';s='';
    for unit,power in (('千',1000),('百',100),('十',10),('',1)):
        q,n=divmod(n,power)
        if q:
            if not(s=='' and power==10 and q==1):s+=v[q]
            s+=unit
        elif s and n and not s.endswith('零'):s+='零'
    return s.rstrip('零') or '零'

def _exact_article_display(v,key):
    for a in v.get('articles',[]):
        if article_key(a['article_id'])==key:return a['article_id']
    if re.fullmatch(r'\d+(?:-\d+)?',key):
        a,*b=key.split('-')
        if not 0<int(a)<=9999 or (b and not 0<int(b[0])<=9999):return None
        return '第'+_han(int(a))+'条'+('之'+_han(int(b[0])) if b else '')
    return None

def exact_catalog_official_url(url):
    # The existing strict transport may accept exactly a previously verified
    # declared public URL. No wildcard hostname or unverified caller URL.
    try:c=catalog()
    except (OSError,ValueError,KeyError,AssertionError):return False
    return bool(c and any((v['official_url']==url and v.get('raw_sha256')) or any(x['official_url']==url and x.get('raw_sha256') and x.get('full_article_fingerprints_match_primary') for x in v.get('verified_alternate_official_sources',[])) for v in c['versions']))

def _resolve_flk_pending(L,iid,key,when,version,transport):
    title=L.inst[iid]['title_zh'];base={'instrument_id':iid,'title_zh':title,'article_key':key,'occurrence_date':when,'official_search_entry':L.inst[iid]['official_index'],'actual_applicability_not_inferred':True}
    if version:base.update({'version_id':version['version_id'],'version_date_relation':L.version_status(version,when)})
    display=_exact_article_display(version or {},key)
    # Do not search categories, party norms, military internal rules, or other
    # jurisdictions through mainland FLK. Exact title only, not approximate law.
    node=L.inst[iid]['node_id']
    if not display or not _date(when) or node not in ('PRC_CONSTITUTION','PRC_NATIONAL_LAW','PRC_JUDICIAL_INTERPRETATION','PRC_ADMIN_REG','PRC_LAW_INTERPRETATION','PRC_SUPERVISION_REG'):
        return {**base,'retrieval_status':'EXACT_VERSION_CHOICE_OR_DATE_PENDING','version_candidate_ids':[v['version_id'] for v in L.versions[iid]]}
    import authority_universe as authority
    try:
        rec=authority.resolve_specific_official_article(title=title,article=display,occurrence_date=when,transport=transport)
        if not rec.get('article_text'):return {**base,'retrieval_status':rec.get('status','OFFICIAL_FLK_EXACT_NAME_PENDING'),'official_version_candidates':rec.get('candidate_version_ids',[])}
        if rec.get('title')!=title or article_key(rec.get('article_id'))!=key or rec.get('occurrence_date')!=when or sha256(rec['article_text'].encode()).hexdigest()!=rec.get('article_sha256'):raise ValueError('FLK exact name/article/date mismatch')
        if version and version.get('effective_from') and rec.get('commencement_date')!=version['effective_from']:
            return {**base,'retrieval_status':'OFFICIAL_FLK_VERSION_DIFFERS_FROM_REQUESTED_REGISTERED_VERSION','discovered_official_version_id':rec.get('official_version_id')}
        if version and not version.get('effective_from'):
            ym=re.search(r'(?:19|20)[0-9]{2}',version['version_id'])
            if ym and not str(rec.get('publication_date') or '').startswith(ym[0]):
                return {**base,'retrieval_status':'OFFICIAL_FLK_VERSION_DIFFERS_FROM_REQUESTED_REGISTERED_VERSION','discovered_official_version_id':rec.get('official_version_id')}
        raw_equal=bool(version and rec.get('original_sha256')==version.get('raw_sha256'))
        anchor=next((a for a in (version or {}).get('articles',[]) if article_key(a['article_id'])==key),None)
        if anchor and anchor.get('article_sha256') and not (rec['article_sha256']==anchor['article_sha256'] or sha256(re.sub(r'\s+','',rec['article_text']).encode()).hexdigest()==anchor.get('compact_article_sha256')):raise ValueError('registered FLK original article boundary mismatch')
        return {**base,'article_id':display,'official_url':rec['official_record_url'],'retrieval_status':rec['status'],'actual_official_article_receipt':rec,'source_method':'FLK_EXACT_NAMED_DOCX','catalog_original_hash_equal':raw_equal,'version_identity_and_applicability_require_review_even_if_text_found':True}
    except (OSError,ValueError,KeyError,TimeoutError,UnicodeError,authority._zipfile.BadZipFile) as err:
        return {**base,'retrieval_status':'OFFICIAL_FLK_EXACT_NAME_ORIGINAL_PENDING','fetch_error':type(err).__name__+': '+str(err)[:180]}

def _resolve_hk_registered(L,iid,article_id,when,hk_cap,hk_section,transport):
    cap=str(hk_cap or ('614' if iid=='INST:058' else '')).upper();section=str(hk_section or '').upper()
    base={'instrument_id':iid,'title_zh':L.inst[iid]['title_zh'],'article_key':article_key(article_id),'occurrence_date':when,'hk_cap':cap,'hk_section':section,'official_search_entry':L.inst[iid]['official_index'],'actual_applicability_not_inferred':True}
    if iid not in ('INST:057','INST:058') or (iid=='INST:058' and cap!='614') or not cap or not section or not _date(when) or str(article_id).strip().lower() not in (section.lower(),'section '+section.lower()):
        return {**base,'retrieval_status':'EXPLICIT_HK_CHAPTER_SECTION_AND_DATE_REQUIRED_OR_OTHER_ENTRY_PENDING'}
    import authority_universe as authority
    try:
        rec=authority.resolve_specific_official_article(title='Cap.'+cap,article='section '+section,occurrence_date=when,jurisdiction='HKSAR',hk_cap=cap,hk_section=section,transport=transport)
        if rec.get('title')!='Cap.'+cap or rec.get('article_id')!='section '+section or rec.get('occurrence_date')!=when or sha256(rec.get('article_text','').encode()).hexdigest()!=rec.get('article_sha256'):raise ValueError('HK exact source identity mismatch')
        return {**base,'article_id':rec['article_id'],'official_url':rec['official_record_url'],'retrieval_status':rec['status'],'actual_official_article_receipt':rec,'source_method':'HK_CURRENT_OFFICIAL_XML','version_identity_and_applicability_require_review_even_if_text_found':True}
    except (OSError,ValueError,KeyError,TimeoutError,UnicodeError,authority._zipfile.BadZipFile,authority._ET.ParseError) as err:
        return {**base,'retrieval_status':'HK_OFFICIAL_CHAPTER_XML_PENDING','fetch_error':type(err).__name__+': '+str(err)[:180]}

def resolve_registered_article(instrument_id,article_id,occurrence_date,version_id=None,*,transport=None,lookup=None,hk_cap=None,hk_section=None):
    """The same official resolver, addressed by canonical name+version+article.
    Full source is fetched on demand; no embedded permanent statute text.
    """
    L=lookup or Lookup(catalog());iid=L.canonical(instrument_id);key=article_key(article_id)
    if iid not in L.inst or not key:raise ValueError('CONSTITUTIONAL_NORM_OR_ARTICLE_ID_NOT_REGISTERED')
    if L.inst[iid]['node_id'].startswith('HKSAR_'):
        if version_id:raise ValueError('HK version must be established through official historical record')
        return _resolve_hk_registered(L,iid,article_id,occurrence_date,hk_cap,hk_section,transport)
    versions=L.versions[iid]
    if version_id:
        candidates=[v for v in versions if v['version_id']==version_id]
        if not candidates:raise ValueError('CONSTITUTIONAL_VERSION_NOT_OF_REQUESTED_INSTRUMENT')
    else:
        candidates=[v for v in versions if L.version_status(v,occurrence_date) in ('WITHIN_RECORDED_VERSION_WINDOW_CANDIDATE_NOT_APPLICABILITY','ON_OR_AFTER_RECORDED_EFFECTIVE_DATE_SUBSEQUENT_CHANGES_AND_TRANSITION_PENDING')]
        if len(candidates)!=1:
            if not versions or (len(versions)==1 and not versions[0].get('raw_sha256')):
                return _resolve_flk_pending(L,iid,key,occurrence_date,versions[0] if versions else None,transport)
            return {'instrument_id':iid,'title_zh':L.inst[iid]['title_zh'],'article_key':key,'occurrence_date':occurrence_date,'retrieval_status':'EXACT_VERSION_CHOICE_OR_DATE_PENDING','official_search_entry':L.inst[iid]['official_index'],'version_candidate_ids':[v['version_id'] for v in versions],'actual_applicability_not_inferred':True}
    v=candidates[0];display=_exact_article_display(v,key)
    base={'instrument_id':iid,'title_zh':L.inst[iid]['title_zh'],'version_id':v['version_id'],'article_key':key,'article_id':display,'occurrence_date':occurrence_date,'official_url':v['official_url'],'version_date_relation':L.version_status(v,occurrence_date),'actual_applicability_not_inferred':True}
    if not v.get('raw_sha256') or str(v.get('raw_file') or '').endswith('.docx'):
        return _resolve_flk_pending(L,iid,key,occurrence_date,v,transport)
    if not display or v.get('retrieval_format')=='PDF':
        return {**base,'retrieval_status':'NAMED_OFFICIAL_ENTRY_TEXT_FORMAT_OR_VERSION_REQUIRES_INDEPENDENT_RETRIEVAL'}
    # No geographic/jurisdiction mixing. The index may point to other official
    # entry systems; the mainland Chinese article parser does not resolve them.
    if v['node_id'].startswith('HKSAR_') or v.get('jurisdiction') in ('MACAU','TAIWAN','UK','INTERNATIONAL'):
        return {**base,'retrieval_status':'OTHER_JURISDICTION_OFFICIAL_ENTRY_REQUIRES_OWN_PARSER'}
    try:
        import authority_universe as authority
        from html.parser import HTMLParser
        # Download the exact registered page once. A different page carrying
        # the same article number is not evidence of this instrument/version.
        raw=authority._official_http(v['official_url'],transport=transport,timeout=12)
        raw_hash=sha256(raw).hexdigest();same_raw=raw_hash==v.get('raw_sha256')
        class HeadingParser(HTMLParser):
            def __init__(self):super().__init__(convert_charrefs=True);self.stack=[];self.headings=[]
            def handle_starttag(self,tag,attrs):
                if tag in ('title','h1','h2','h3'):self.stack.append((tag,[]))
            def handle_data(self,text):
                for _,parts in self.stack:parts.append(text)
            def handle_endtag(self,tag):
                if self.stack and self.stack[-1][0]==tag:
                    _,parts=self.stack.pop();self.headings.append(re.sub(r'\s+','', ''.join(parts)))
        hp=HeadingParser();hp.feed(authority._official_html_content(raw))
        title0=re.sub(r'\s+','',L.inst[iid]['title_zh']);title1=re.sub(r'\s+','',v['title_zh'])
        def exact_heading(x):
            # A different interpretation or decision can contain the statute's
            # name. Never treat substring identity as that statute's own title.
            x=x.strip('《》')
            for title in (title0,title1):
                if x==title:return True
                if re.fullmatch(re.escape(title)+r'[（(](?:[0-9]{4}年)?(?:修正|修订|修改|现行有效|全文)[）)]',x):return True
            return False
        title_seen=any(exact_heading(x) for x in hp.headings if x)
        if not same_raw and not title_seen:
            if v.get('verified_alternate_official_sources'):raise ValueError('primary registered title/version proof missing')
            return {**base,'retrieval_status':'OFFICIAL_PAGE_EXPECTED_NORM_TITLE_OR_VERSION_UNVERIFIED','retrieved_page_sha256':raw_hash,'catalog_original_hash_equal':False}
        def exact_transport(url,method,body,headers):
            if url!=v['official_url'] or method!='GET' or body is not None:raise ValueError('unexpected source request')
            return raw
        fetched=authority.resolve_specific_official_article(title=L.inst[iid]['title_zh'],article=display,occurrence_date=occurrence_date,official_html_url=v['official_url'],transport=exact_transport)
        text=fetched.get('article_text')
        if not text or sha256(text.encode()).hexdigest()!=fetched.get('article_sha256'):raise ValueError('official article text hash missing or invalid')
        anchor=next((a for a in v['articles'] if article_key(a['article_id'])==key),None)
        compact_hash=sha256(re.sub(r'\s+','',text).encode()).hexdigest()
        exact_boundary=(fetched.get('article_sha256')==anchor.get('article_sha256') or compact_hash==anchor.get('compact_article_sha256')) if anchor and anchor.get('article_sha256') else None
        if same_raw and exact_boundary is False:
            if v.get('verified_alternate_official_sources'):raise ValueError('primary article boundary differs')
            return {**base,'retrieval_status':'OFFICIAL_ORIGINAL_LOCATED_EXACT_ARTICLE_BOUNDARY_PENDING','retrieved_page_sha256':raw_hash,'catalog_original_hash_equal':True,'parsed_excerpt_sha256':fetched['article_sha256'],'registered_article_sha256':anchor['article_sha256'],'official_article_boundary_review_required':True}
        if not same_raw and v.get('verified_alternate_official_sources'):raise ValueError('primary page changed; checking independently pinned same-version alternate')
        return {**base,'retrieval_status':fetched['status'] if same_raw else 'OFFICIAL_ARTICLE_TEXT_RETURNED_CATALOG_VERSION_IDENTITY_PENDING','actual_official_article_receipt':fetched,'catalog_original_hash_equal':same_raw,'page_title_evidence_matches_registered_norm':title_seen or same_raw,'article_boundary_matches_registered_locator':exact_boundary if same_raw else None,'version_identity_and_applicability_require_review_even_if_text_found':True}
    except (OSError,ValueError,KeyError,TimeoutError,UnicodeError) as err:
        primary_error=type(err).__name__+': '+str(err)[:180]
    attempts=[{'official_url':v['official_url'],'error':primary_error}]
    for alt in v.get('verified_alternate_official_sources',[]):
        url=alt['official_url']
        try:
            raw=authority._official_http(url,transport=transport,timeout=12);raw_hash=sha256(raw).hexdigest()
            def exact_alt(url0,method,body,headers):
                if url0!=url or method!='GET' or body is not None:raise ValueError('unexpected alternate request')
                return raw
            # Verify the full ordered article fingerprint against the prior
            # crosschecked *same edition*; both content drift and wrong versions fail.
            hashes=[];fetched=None
            for n in range(1,alt['full_article_count']+1):
                ar='第'+_han(n)+'条'
                rec=authority.resolve_specific_official_article(title=L.inst[iid]['title_zh'],article=ar,occurrence_date=occurrence_date,official_html_url=url,transport=exact_alt)
                hashes.append(sha256(re.sub(r'\s+','',rec['article_text']).encode()).hexdigest())
                if ar==display:fetched=rec
            full_match=sha256(''.join(hashes).encode()).hexdigest()==alt['ordered_compact_document_sha256']
            if not full_match or not fetched:raise ValueError('alternate version ordered full-text fingerprint or article mismatch')
            return {**base,'official_url':url,'primary_registered_url':v['official_url'],'source_method':'SAME_VERSION_VERIFIED_ALTERNATE_HTML','retrieval_status':'OFFICIAL_SAME_VERSION_ALTERNATE_FULL_ARTICLE_FINGERPRINT_MATCHED','actual_official_article_receipt':fetched,'catalog_original_hash_equal':False,'alternate_raw_hash_equal':raw_hash==alt['raw_sha256'],'alternate_full_document_sha256':alt['ordered_compact_document_sha256'],'article_boundary_matches_registered_locator':True,'primary_retrieval_attempts':attempts,'version_identity_and_applicability_require_review_even_if_text_found':True}
        except (OSError,ValueError,KeyError,TimeoutError,UnicodeError) as err:
            attempts.append({'official_url':url,'error':type(err).__name__+': '+str(err)[:180]})
    return {**base,'retrieval_status':'OFFICIAL_ORIGINAL_RETRIEVAL_PENDING','fetch_error':primary_error,'retrieval_attempts':attempts}

def _requested_receipts(case,L,perform_fetch,provided,*,used=0):
    requests=case.get('constitutional_article_requests') or []
    if not isinstance(requests,list):raise ValueError('constitutional_article_requests must be list')
    mode,limit=request_policy(case,used)
    old=provided or [];result=[];cache={}
    for i,r in enumerate(requests):
        if not isinstance(r,dict):raise ValueError('constitutional article request must be object')
        if r.get('foreign_entry_id'):
            # Explicit jurisdiction request is separate from mainland law IDs.
            # Uses the single existing on-demand budget, not an automatic legal
            # application or a second jurisdiction-selection system.
            import interjurisdiction_official_entry as foreign
            req=foreign.normalize_request(r,{e['entry_id'] for e in L.c['jurisdiction_entries']})
            k=('FOREIGN',tuple(sorted(req.items())))
            if not perform_fetch:
                if i>=len(old) or old[i]['request']!=req:raise AssertionError('FOREIGN_OFFICIAL_REQUEST_SOURCE_DRIFT')
                out=old[i]['result'];foreign.verify_result(req,out)
            elif mode=='OFFLINE_EXPLICIT':out=foreign.pending_result(req,'OFFLINE_EXPLICIT_NAMED_ORIGINAL_PENDING')
            elif k in cache:out=cache[k]
            elif len(cache)>=limit:out=foreign.pending_result(req,'REQUEST_BUDGET_PENDING')
            else:
                out=foreign.resolve_request(req);foreign.verify_result(req,out);cache[k]=out
            result.append({'request':req,'result':out,'independent_on_demand_not_automatic_branch_application':True})
            continue
        iid=L.canonical(r.get('instrument_id'));key=article_key(r.get('article_id'));vid=r.get('version_id');when=r.get('occurrence_date')
        req={'instrument_id':iid,'article_key':key,'version_id':vid,'occurrence_date':when,'branch_id':r.get('branch_id')}
        if 'hk_cap' in r or 'hk_section' in r:req.update({'hk_cap':r.get('hk_cap'),'hk_section':r.get('hk_section')})
        known=iid in L.inst and key is not None
        if not known:
            out={'retrieval_status':'UNKNOWN_NAMED_INSTRUMENT_OR_ARTICLE_REQUEST_REQUIRES_SPECIFICATION','requested_name':r.get('instrument_name'),'official_search_entry':'https://flk.npc.gov.cn/','actual_applicability_not_inferred':True}
        elif not perform_fetch:
            if i>=len(old) or old[i]['request']!=req:raise AssertionError('CONSTITUTIONAL_RETRIEVAL_REQUEST_SOURCE_DRIFT')
            out=old[i]['result'];receipt=out.get('actual_official_article_receipt') or {}
            if receipt:
                if receipt.get('official_record_url')!=out.get('official_url') or not receipt.get('original_sha256') or sha256(receipt.get('article_text','').encode()).hexdigest()!=receipt.get('article_sha256') or out.get('instrument_id')!=iid or out.get('article_key')!=key or (vid is not None and out.get('version_id')!=vid):raise AssertionError('CONSTITUTIONAL_ACTUAL_OFFICIAL_RETRIEVAL_FINGERPRINT_OR_ID_DRIFT')
                method=out.get('source_method')
                if receipt.get('occurrence_date')!=when or out.get('occurrence_date')!=when or out.get('title_zh')!=L.inst[iid]['title_zh']:raise AssertionError('CONSTITUTIONAL_FETCHED_ARTICLE_DATE_TITLE_OR_RAW_IDENTITY_DRIFT')
                if method=='HK_CURRENT_OFFICIAL_XML':
                    cap=str(r.get('hk_cap') or ('614' if iid=='INST:058' else '')).upper();sec=str(r.get('hk_section') or '').upper()
                    if iid not in ('INST:057','INST:058') or (iid=='INST:058' and cap!='614') or receipt.get('jurisdiction')!='HKSAR' or receipt.get('title')!='Cap.'+cap or receipt.get('article_id')!='section '+sec or out.get('hk_cap')!=cap or out.get('hk_section')!=sec or receipt.get('official_record_url')!='https://www.elegislation.gov.hk/hk/cap'+cap or out.get('retrieval_status')!='CURRENT_OFFICIAL_HK_TEXT_FETCHED_HISTORIC_DATE_UNVERIFIED':raise AssertionError('CONSTITUTIONAL_HK_SCOPE_DRIFT')
                elif method=='FLK_EXACT_NAMED_DOCX':
                    import base64
                    fv=receipt.get('official_version_id','');expected_url='https://flk.npc.gov.cn/detail2.html?'+base64.urlsafe_b64encode(fv.encode()).decode()
                    if not re.fullmatch('[a-fA-F0-9]{32}',fv) or receipt.get('official_record_url')!=expected_url or receipt.get('title')!=L.inst[iid]['title_zh'] or receipt.get('jurisdiction')!='MAINLAND' or article_key(receipt.get('article_id'))!=key or receipt.get('original_file_type')!='docx' or not out.get('version_identity_and_applicability_require_review_even_if_text_found'):raise AssertionError('CONSTITUTIONAL_FLK_EXACT_NAME_OR_VERSION_DRIFT')
                    if out.get('version_id'):
                        v=L.byvid.get(out['version_id'])
                        if not v or v['instrument_id']!=iid or (v.get('effective_from') and v['effective_from']!=receipt.get('commencement_date')):raise AssertionError('CONSTITUTIONAL_FLK_REGISTERED_VERSION_DRIFT')
                        if bool(out.get('catalog_original_hash_equal'))!=(receipt.get('original_sha256')==v.get('raw_sha256')):raise AssertionError('CONSTITUTIONAL_FLK_RAW_IDENTITY_DRIFT')
                        a=next((a for a in v['articles'] if article_key(a['article_id'])==key),None)
                        if a and a.get('article_sha256') and not (receipt['article_sha256']==a['article_sha256'] or sha256(re.sub(r'\s+','',receipt['article_text']).encode()).hexdigest()==a.get('compact_article_sha256')):raise AssertionError('CONSTITUTIONAL_FLK_ARTICLE_FINGERPRINT_DRIFT')
                        ym=re.search(r'(?:19|20)[0-9]{2}',v['version_id'])
                        if not v.get('effective_from') and ym and not str(receipt.get('publication_date') or '').startswith(ym[0]):raise AssertionError('CONSTITUTIONAL_FLK_PENDING_EDITION_YEAR_DRIFT')
                else:
                    v=L.byvid.get(out.get('version_id'))
                    if not v or v['instrument_id']!=iid:raise AssertionError('CONSTITUTIONAL_FETCHED_VERSION_OR_LINK_DRIFT')
                    if method=='SAME_VERSION_VERIFIED_ALTERNATE_HTML':
                        alt=next((a for a in v.get('verified_alternate_official_sources',[]) if a['official_url']==out['official_url']),None)
                        if not alt or out.get('primary_registered_url')!=v['official_url'] or out.get('alternate_full_document_sha256')!=alt.get('ordered_compact_document_sha256') or bool(out.get('alternate_raw_hash_equal'))!=(receipt.get('original_sha256')==alt['raw_sha256']):raise AssertionError('CONSTITUTIONAL_ALTERNATE_VERSION_DRIFT')
                        if not key.isdigit() or not 1<=int(key)<=alt['full_article_count'] or sha256(re.sub(r'\s+','',receipt['article_text']).encode()).hexdigest()!=alt['ordered_article_compact_sha256'][int(key)-1] or out.get('article_boundary_matches_registered_locator') is not True:raise AssertionError('CONSTITUTIONAL_ALTERNATE_ARTICLE_FINGERPRINT_DRIFT')
                    elif v['official_url']!=out.get('official_url'):raise AssertionError('CONSTITUTIONAL_FETCHED_VERSION_OR_LINK_DRIFT')
                    if article_key(receipt.get('article_id'))!=key or article_key(out.get('article_id'))!=key or bool(out.get('catalog_original_hash_equal'))!=(receipt.get('original_sha256')==v.get('raw_sha256')):raise AssertionError('CONSTITUTIONAL_FETCHED_ARTICLE_DATE_TITLE_OR_RAW_IDENTITY_DRIFT')
                    anchor=next((a for a in v['articles'] if article_key(a['article_id'])==key),None)
                    if (out.get('catalog_original_hash_equal') or method=='SAME_VERSION_VERIFIED_ALTERNATE_HTML') and anchor and anchor.get('article_sha256'):
                        exact=receipt.get('article_sha256')==anchor['article_sha256'] or sha256(re.sub(r'\s+','',receipt['article_text']).encode()).hexdigest()==anchor.get('compact_article_sha256')
                        if not exact or out.get('article_boundary_matches_registered_locator') is not True:raise AssertionError('CONSTITUTIONAL_ARTICLE_BOUNDARY_FINGERPRINT_DRIFT')
        elif mode=='OFFLINE_EXPLICIT':out={'instrument_id':iid,'title_zh':L.inst[iid]['title_zh'],'article_key':key,'retrieval_status':'OFFLINE_EXPLICIT_NAMED_ORIGINAL_PENDING','official_search_entry':L.inst[iid]['official_index'],'actual_applicability_not_inferred':True}
        elif (iid,key,vid,when,r.get('hk_cap'),r.get('hk_section')) in cache:out=cache[(iid,key,vid,when,r.get('hk_cap'),r.get('hk_section'))]
        elif len(cache)>=limit:out={'instrument_id':iid,'title_zh':L.inst[iid]['title_zh'],'article_key':key,'retrieval_status':'REQUEST_BUDGET_PENDING','official_search_entry':L.inst[iid]['official_index'],'actual_applicability_not_inferred':True}
        else:
            try:out=resolve_registered_article(iid,r['article_id'],when,vid,lookup=L,hk_cap=r.get('hk_cap'),hk_section=r.get('hk_section'))
            except ValueError as er:out={'instrument_id':iid,'title_zh':L.inst[iid]['title_zh'],'article_key':key,'retrieval_status':'REQUESTED_VERSION_OR_ARTICLE_UNRESOLVED','query_error':str(er),'official_search_entry':L.inst[iid]['official_index'],'actual_applicability_not_inferred':True}
            cache[(iid,key,vid,when,r.get('hk_cap'),r.get('hk_section'))]=out
        result.append({'request':req,'result':out,'independent_on_demand_not_automatic_branch_application':True})
    if not perform_fetch and result!=old:raise AssertionError('CONSTITUTIONAL_RETRIEVAL_LEDGER_DRIFT')
    return result

def build_terminal_reverse(case,result,terminal,*,perform_fetch=True,provided=None):
    tree=json.loads((ROOT/'rules/authority_universe.json').read_text(encoding='utf-8'))['law_source_tree']; c=validate_catalog(tree);L=Lookup(c)
    ingress0=result['law_source_tree_network']['operative_basis_ingress'];manifest=tree['operative_basis_catalog']
    if ingress0['catalog_sha256']!=manifest['sha256']:raise AssertionError('CONSTITUTIONAL_UPSTREAM_TREE_SOURCE_DRIFT')
    actions={a['action_id']:a for a in result['origin_master_action_ledger']['actions']};subject={aid:subject_reviews(case,result,terminal,a) for aid,a in actions.items()}
    resolution=(result.get('legal_authority_universe') or {}).get('official_article_resolution') or {}
    requests=_requested_receipts(case,L,perform_fetch,provided,used=resolution.get('distinct_attempt_count',0))
    from source_citation_review import review_citations
    citations=review_citations(L,terminal['machine_context_intake'],actions,requests)
    import documentary_source_conduction as ds
    scope_by_action=defaultdict(list)
    for stage in (result.get('case_continuity_conduction') or {}).get('stage_inheritance',[]):
        for rel in stage.get('source_reported_scope_relations',[]):
            if not ds.checked_anchor(terminal['machine_context_intake'],rel.get('source_anchor') or {}):continue
            src=rel['source_anchor'];scope=rel['jurisdiction_scope']
            for aid in rel.get('exact_receiving_source_actions',[])+rel.get('specific_prior_document_action_candidates',[]):
                if aid not in actions:continue
                scope_by_action[aid].append({'scope_id':rel['link_id'],'source_ref':{k:src.get(k) for k in ('doc_id','field_id','start','end','sha256','source_root')},'law_locator_candidates':scope.get('law_locator_candidates',[]),'scope_type':scope.get('candidate'),'not_actual_jurisdiction_or_liability':True})
    review=result.get('documentary_source_review') or {}
    for rel in review.get('jurisdiction_scope_reports',[]):
        src=rel['source_anchor'];scope=rel.get('jurisdiction_scope') or {}
        if not ds.checked_anchor(terminal['machine_context_intake'],src):continue
        hits=[a for a in actions.values() if a.get('case_id')==rel.get('source_case_id') and src['doc_id'] in (a.get('evidence_refs') or [])]
        if len(hits)!=1:continue
        scope_by_action[hits[0]['action_id']].append({'scope_id':'TRANSFER:'+src['sha256'],'source_ref':{k:src.get(k) for k in ('doc_id','field_id','start','end','sha256','source_root')},'law_locator_candidates':scope.get('law_locator_candidates',[]),'scope_type':scope.get('candidate'),'not_actual_jurisdiction_or_liability':True})
    # The precise date-report groups also reverse to named legal sources. A
    # comparison of reported dates is deliberately not a legal deadline.
    for group in review.get('date_variant_review_paths',[]):
        report_kind=group['reported_event_scope'][1]
        law=(ds._SCOPE_PRESERVE if report_kind.startswith('PRESERVATION_') else ds._SCOPE_CIVIL if report_kind in ('FILING_ACCEPTANCE','WITHDRAWAL_REQUEST','PROCEDURAL_MODE_CHANGE') else [])
        for rel in group.get('original_source_reports',[]):
            aid=rel['original_action_id'];src=rel['source_anchor']
            if aid not in actions or rel.get('original_action_digest')!=actions[aid].get('source_record_digest') or not ds.checked_anchor(terminal['machine_context_intake'],src):continue
            scope_by_action[aid].append({'scope_id':group['review_id'],'source_ref':{k:src.get(k) for k in ('doc_id','field_id','start','end','sha256','source_root')},'law_locator_candidates':law,'scope_type':'REPORTED_DATE_VARIANTS_REVIEW','not_actual_jurisdiction_or_liability':True})
    lookup_registry={};rows=[];counts=Counter()
    for b in terminal['user_decision_delivery']['branches']:
        ref=b['source_reference'];raw=get(result if ref['origin']=='result' else terminal,ref['path']);
        if digest(raw)!=ref['source_record_sha256']:raise AssertionError('CONSTITUTIONAL_BRANCH_ORIGINAL_RECORD_CHANGED')
        raw=raw if isinstance(raw,dict) else {};aids=[a['action_id'] for a in b.get('original_actions',[])]; dates=list(dict.fromkeys(actions[x].get('occurred_at') for x in aids if x in actions)) or [None]
        direct=_metadata_lookup(b,raw,L);fallback=[] if direct else _fallback(b,raw,[subject[x] for x in aids if x in subject],L)
        # Public personnel and possible membership conditions are explicit
        # parallel lookups, never substituted for the branch's state-law base.
        party_ids=[];gov_ids=[]
        for aid in aids:
            for p in subject.get(aid,[]):
                if p.get('default_member_scenario_auto_expanded') or (p.get('governance_entity_personnel_membership_scenario') or {}).get('auto_consider_personnel_member_conditions') or p.get('party_membership_state') in ('MEMBER_SOURCE_REPORT_NOT_ADJUDICATED_TIME_CHECK','CONFLICTING_SOURCE_REPORTS_PARTY_MEMBERSHIP_PENDING'):
                    party_ids+=list(_PARTY_NORMS)
                if p.get('source_reported_public_office_condition') or p.get('governance_entity_condition') or p.get('user_declared_public_or_military_role_condition_unverified'):gov_ids+=['INST:015','INST:016','INST:017','INST:034']
                if p.get('source_reported_military_condition'):gov_ids+=['INST:025','INST:026','INST:047','INST:048']
        refs=[]
        groups=[(iid,sorted(v['keys']),sorted(v['reasons']),'EXACT_BRANCH_LAW_METADATA') for iid,v in direct.items()]+[(iid,[],['NAMED_REVIEW_ENTRY_FROM_ORIGINAL_BRANCH_CATEGORY_OR_DOMAIN'],'CONDITIONAL_RESEARCH_NAME_NOT_APPLICABILITY') for iid in fallback]+[(L.canonical(i),[],['SOURCE_BOUND_PUBLIC_OFFICE_OR_MILITARY_CONDITIONAL_BASIS'],'CONDITIONAL_STATUTORY_ROLE_REVIEW') for i in dict.fromkeys(gov_ids) if L.canonical(i) in L.inst]+[(L.canonical(i),[],['USER_DEFAULT_PARTY_MEMBER_CONDITIONAL_SCENARIO_ONLY'],'CONDITIONAL_PARTY_DISCIPLINE_NOT_STATE_LAW') for i in dict.fromkeys(party_ids) if L.canonical(i) in L.inst]
        jurisdiction_refs=[];external_law_entries=[];scope_law_map=defaultdict(lambda:{'keys':set(),'scopes':set()})
        for aid in aids:
            for row in scope_by_action.get(aid,[]):
                jurisdiction_refs.append({k:v for k,v in row.items() if k!='law_locator_candidates'})
                for law in row['law_locator_candidates']:
                    iid=L.canonical(law.get('instrument_id'))
                    if iid in L.inst:
                        scope_law_map[iid]['keys'].update(law['article_keys']);scope_law_map[iid]['scopes'].add(row['scope_id'])
                    elif law.get('official_url'):
                        external_law_entries.append({**law,'source_scope_id':row['scope_id'],'named_locator_only_not_catalog_verified_article_or_version':True})
        for iid,v in scope_law_map.items():
            groups.append((iid,sorted(v['keys']),['EXACT_SOURCE_JURISDICTION_OR_DATE_REVIEW:'+sid for sid in sorted(v['scopes'])],'CONDITIONAL_DOCUMENTARY_SCOPE_RESEARCH_NOT_LEGAL_APPLICABILITY'))
        for iid,keys,reasons,kind in groups:
            for when in dates:
                key=digest([iid,keys,when]);
                if key not in lookup_registry:lookup_registry[key]=L.find(iid,keys,when)
                refs.append({'lookup_id':key,'instrument_id':iid,'title_zh':L.inst[iid]['title_zh'],'behavior_date':when,'binding_kind':kind,'binding_reasons':reasons})
        if not refs:raise AssertionError('CONSTITUTIONAL_BRANCH_NORM_NAME_AND_SEARCH_ENTRY_LOST')
        counts['exact_metadata_branches']+=bool(direct);counts['named_conditional_fallback_branches']+=not bool(direct);counts['party_scenario_branches']+=bool(party_ids)
        r={'branch_id':b['branch_id'],'family':b['family'],'source_reference':ref,'original_action_ids':aids,'source_legal_lookup_refs':refs,'source_subject_scenario_action_ids':[a for a in aids if a in subject],
           'actual_on_demand_request_indices':[i for i,q in enumerate(requests) if q['request'].get('branch_id')==b['branch_id'] and any(ref['instrument_id']==q['request'].get('instrument_id') for ref in refs)],
           'not_a_decision_or_legal_applicability':True,'user_decision':{'decision_owner':'USER','selected_branch_id':None,'user_judgment':None}}
        if jurisdiction_refs:
            r['documentary_jurisdiction_or_date_scope_refs']=list({digest(x):x for x in jurisdiction_refs}.values())
            r['additional_named_official_scope_locators_pending_catalog_article_version']=list({digest(x):x for x in external_law_entries}.values())
        rows.append(r)
    return {'contract_id':CONTRACT_ID,'policy':POLICY,'same_existing_constitution_tree_id':tree['tree_id'],'catalog_manifest':manifest,'source_epoch_sha256':terminal['machine_context_intake']['corpus_sha256'],
       'upstream_tree_ingress_sha256':digest(ingress0),'per_action_subject_scenarios':subject,'branch_reverse_rows':rows,'named_version_article_lookup_registry':lookup_registry,
       'source_citation_reviews':citations,'on_demand_retrievals':requests,'jurisdiction_official_entries':_jurisdiction_entries(case,c),
       'coverage':{**dict(counts),'original_branch_count':len(rows),'all_branch_names_or_named_pending_entries_preserved':True,'lookup_count':len(lookup_registry),'original_action_count':len(actions),'no_global_law_exhaustiveness_claim':True}}

def validate_terminal_reverse(case,result,terminal):
    actual=terminal.get('constitutional_authority_reverse')
    if not isinstance(actual,dict) or actual!=result.get('constitutional_authority_reverse'):raise AssertionError('CONSTITUTIONAL_REVERSE_RECEIPT_MISSING_OR_CHANGED')
    expected=build_terminal_reverse(case,result,terminal,perform_fetch=False,provided=actual['on_demand_retrievals'])
    if actual!=expected:raise AssertionError('CONSTITUTIONAL_REVERSE_NAME_VERSION_SOURCE_OR_SCENARIO_CHANGED')
    return True
