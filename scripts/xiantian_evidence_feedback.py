"""Original-action evidence/procedure review windows under the existing source lock.

This narrow adapter recognizes two explicit submitted propositions. It never
establishes their truth, authorizes a procedure, or changes original liability.
Only full ingested source fields explicitly referenced by that action are read.
A complete paragraph in an appropriate source role, bearing exact local actor
and date, may record support/countercontent; all other content stays a lead.
"""
from datetime import date
from hashlib import sha256
import json,re
from machine_context_corpus import capsule,sha_text

SOURCE='EVIDENCE_SOURCE_REVIEW'
PROCEDURE='PROCEDURE_RIGHT_REVIEW'
SOURCE_BITS=['PRIMARY_RECORD_AVAILABLE','PRIMARY_RECORD_REVIEWED','COUNTER_RECORD_AVAILABLE','COUNTER_RECORD_REVIEWED']
GATE='PROCEDURE_GATE_REVIEWED'
SOURCE_OPTIONS={'REQUEST_PRIMARY_RECORD','COMPARE_PRIMARY_RECORD','REQUEST_COUNTER_RECORD','COMPARE_COUNTER_RECORD'}
PROCEDURE_OPTIONS={'REQUEST_SERVICE_PROCEDURE_REVIEW','REQUEST_ATTENDANCE_PROCEDURE_REVIEW','COMPARE_PROCEDURE_GATE','PRESERVE_UNRESOLVED_SOURCE_CONFLICT'}


def _digest(value):
    return sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),default=str).encode()).hexdigest()


# Complete declaration grammar, not a document-keyword detector. The subject,
# procedural act, its specific material object, and the reported disposition
# must be present in one clause. A local actor/date/source is checked separately.
_PARTY=r'(?:原告|被告|申请人|被申请人|上诉人|被上诉人|赔偿请求人|赔偿义务机关|第三人|(?:委托)?诉讼代理人)'
_SERVICE_MATERIAL=r'(?:本案|该案)?(?:传票|开庭通知(?:书)?)(?:的)?送达(?:回证|回执|凭证)'
_SERVICE_DECLARATION=re.compile(_PARTY+r'(?:提交|递交)(?:了)?书面(?:(?:申请|请求)(?:要求|请求|申请)?(?:核对|核验|核实|查验)'+_SERVICE_MATERIAL+r'|(?:核对|核验|核实|查验)'+_SERVICE_MATERIAL+r'(?:的)?(?:申请|请求))' + r'[。；]?')
# Distinct court-document title/modifier slots allow the actual reported name,
# never a special test-fixture word. No cross-sentence or quoted-title match.
_COURT_DOCUMENT=r'(?:《[^《》\n。；！？]{0,40}裁定书》|[\u4e00-\u9fff]{0,20}裁定(?:书)?)'
_WITHDRAWAL_DECLARATION=re.compile(r'(?:人民法院|法院|本院|审判机关)在'+_COURT_DOCUMENT+r'中(?:明确)?记载原告(?:无正当理由)?未到庭[，,]?(?:并|遂)(?:按|按照)(?:自动)?撤诉处理[。；]?')
_REPORT_QUALIFIERS=r'涉嫌|疑似|据称|据悉|他人称|转述|引述|传闻|听说|声称|假设|如果|可能|否认|未曾|并非'


def _kind(text):
    if not isinstance(text,str) or re.search(_REPORT_QUALIFIERS,text):return None
    if _SERVICE_DECLARATION.fullmatch(text):return 'SERVICE_RECEIPT_REQUEST'
    if _WITHDRAWAL_DECLARATION.fullmatch(text):return 'NONATTENDANCE_WITHDRAWAL_RECORD'
    return None


def _local_token(text,local):
    return bool(local and re.search(r'(?<![A-Za-z0-9_-])'+re.escape(local)+r'(?![A-Za-z0-9_-])',text))


def _anchor(source,field,start,end):
    x=capsule(source,field,start,end)
    return {**x,'exact':x['exact_hit'],'text_sha256':x['sha256']}


def _review_source(source, action, actor_local, other_actor_locals, kind):
    """All referenced body fields are already machine-ingested. Record full
    field hashes; inspect every paragraph in order. Unsupported role/identity
    never becomes positive or negative evidence by phrase matching alone."""
    rows=[];fields=[]; day=action['occurred_at'][:10]; description=action['original_human_context'].rstrip('。；')
    if source.get('case_id')!=action['case_id'] or source.get('blocking_issues'):return rows,fields
    for f in source.get('machine_fields',[]):
        if f.get('field')!='body':continue
        body=f.get('exact_supplied_text',''); struct=f.get('structure',{})
        if not struct.get('full_text_covered') or sha_text(body)!=f.get('content_sha256'):continue
        fields.append({'doc_id':source['doc_id'],'source_root':source['source_root'],'field_id':f['field_id'],'field_sha256':f['content_sha256'],'full_field_read':True})
        for p in struct.get('paragraphs',[]):
            at,end=p['start'],p['end'];text=body[at:end];
            if not text.strip():continue
            # Date, actor identifier and entire proposition are required in
            # the SAME complete sentence, not merely adjacent paragraphs or
            # another actor's sentence. Keep the enclosing machine context.
            anchor=_anchor(source,f,at,end); matched=False
            for sentence in re.finditer(r'[^。；！？\n]+[。；！？]?',text):
                phrase=sentence.group(); span=_anchor(source,f,at+sentence.start(),at+sentence.end())
                eligible=span['section'] in {'procedure','evidence','facts','result'} and _local_token(phrase,actor_local) and day in phrase and not any(_local_token(phrase,other) for other in other_actor_locals)
                unqualified=not re.search(r'转述|据称|假设|否认|并非|不实|可能|未曾',phrase)
                support=eligible and unqualified and description in phrase
                if kind=='SERVICE_RECEIPT_REQUEST':
                    contrary=eligible and unqualified and bool(re.search(r'(?:未递交|未收到|未收取)(?:书面)?(?:核对(?:传票)?送达回执的?申请|申请要求核对(?:传票)?送达回执)',phrase))
                else:
                    contrary=eligible and unqualified and bool(re.search(r'原告(?:已经|已|实际)到庭|未按撤诉处理|未作出(?:按)?撤诉处理',phrase))
                for status,yes in [('EXACT_CONTENT_SUPPORT_RECORDED_NOT_FACT',support),('EXACT_COUNTERCONTENT_RECORDED_NOT_FACT',contrary)]:
                    if yes:
                        matched=True;rows.append({'status':status,'source_anchor':span,'same_action_scope_actor_date':True})
            if not matched and len(rows)==0:
                other_dates=re.findall(r'\d{4}-\d{2}-\d{2}',text)
                status=('OTHER_RECORDED_DATE_NOT_REFUTATION' if other_dates and day not in other_dates else 'REFERENCED_SOURCE_CONTENT_NOT_EXACT_PROPOSITION_SUPPORT')
                rows.append({'status':status,'source_anchor':anchor,'same_action_scope_actor_date':False})
    return rows,fields


def _documentary_models(result, corpus):
    """One existing-state model per related report comparison, not a finding
    that the reported conduct or actor is identical. Every occurrence must
    bind its own original master action, source root and exact text span."""
    from documentary_source_conduction import checked_anchor
    master={a['action_id']:a for a in (result.get('origin_master_action_ledger') or {}).get('actions',[])}
    output=[]
    for group in (result.get('documentary_source_review') or {}).get('date_variant_review_paths',[]):
        reports=group.get('original_source_reports',[])
        exact=[];actions={}
        for report in reports:
            anchor=report['source_anchor'];aid=report['original_action_id'];a=master.get(aid)
            if (not a or a.get('source_record_digest')!=report.get('original_action_digest') or
                a.get('case_id')!=report['source_case_id'] or anchor['doc_id'] not in a.get('evidence_refs',[]) or
                not checked_anchor(corpus,anchor)):
                raise AssertionError('DOCUMENTARY_REVIEW_ORIGINAL_SOURCE_BINDING_DRIFT')
            actions[aid]=a
            scope_report=report.get('target_scope_report')
            voice_report=report.get('speaker_scope_report')
            if voice_report and not checked_anchor(corpus,voice_report['section_marker_anchor']):
                raise AssertionError('DOCUMENTARY_REVIEW_EMBEDDED_SPEAKER_SCOPE_ANCHOR_DRIFT')
            if scope_report and not all(checked_anchor(corpus,b) for b in [scope_report['sentence_anchor'],*scope_report['docket_reference_anchors']]):
                raise AssertionError('DOCUMENTARY_REVIEW_LOCAL_TARGET_SCOPE_ANCHOR_DRIFT')
            exact.append({'report_id':report.get('report_id'),'original_action_id':aid,
                'original_action_digest':a['source_record_digest'],'source_case_id':a['case_id'],
                'target_case_id':report['target_case_id'],'report_kind':report['report_kind'],
                'reported_date':report['reported_date'],'reported_subject_text':report['reported_subject_text'],
                **({'reported_filing_stage':report['reported_filing_stage']} if report.get('reported_filing_stage') else {}),
                'reporting_role':report.get('source_voice'),
                'source_anchor':{k:v for k,v in anchor.items() if k!='source_context'},
                **({'speaker_scope_report':{'speaker_scope_kind':voice_report['speaker_scope_kind'],
                    'section_marker_anchor':{k:v for k,v in voice_report['section_marker_anchor'].items() if k!='source_context'},
                    'not_court_adjudication_or_actual_fact':True}} if voice_report else {}),
                **({'target_scope_report':{'scope_kind':scope_report['scope_kind'],
                    'sentence_anchor':{k:v for k,v in scope_report['sentence_anchor'].items() if k!='source_context'},
                    'docket_reference_anchors':[{k:v for k,v in q.items() if k!='source_context'} for q in scope_report['docket_reference_anchors']],
                    'actual_application_identity_receipt_and_legal_effect_pending':True}} if scope_report else {}),
                'not_actual_fact_or_same_actor_identity':True})
        if len({r['reported_date'] for r in exact})<2 or len({r['source_anchor']['source_root'] for r in exact})<2:continue
        aid=sorted(actions)[0];a=actions[aid]
        action_scopes=[{'action_id':v['action_id'],'case_id':v['case_id'],'source_root':v.get('source_root'),
            'source_action_date':str(v.get('occurred_at') or '')[:10],
            'source_record_digest':v['source_record_digest'],'actor_ids':list(v.get('actor_ids') or []),
            'evidence_refs':list(v.get('evidence_refs') or []),
            'original_path_ids':sorted({p for ids in (v.get('responsibility_exact_path_ids_by_domain') or {}).values() for p in ids})}
            for k,v in sorted(actions.items())]
        evidence=sorted({r['source_anchor']['doc_id'] for r in exact})
        roots=sorted({r['source_anchor']['source_root'] for r in exact})
        actor=a['actor_ids'][0] if len(a.get('actor_ids') or [])==1 else None
        mid='DOCUMENTARY-FEEDBACK-'+_digest([group['review_id'],[(v['action_id'],v['source_record_digest']) for v in action_scopes]])[:24]
        dims=[{'id':i,'label':label,'actor_ref':None,'initial':[bit],'source_refs':evidence,
               'epistemic_state':'DISTINCT_RECORDED_CONTENT_OR_HYPOTHETICAL_REVIEW_NOT_TRUTH'}
              for i,label,bit in zip(SOURCE_BITS+[GATE],['原载体中的一组日期记载可供核查','模拟核对原日期记载',
                '独立来源中的不同日期记载可供核查','模拟核对不同日期记载','模拟核对法定程序与管辖范围'],[1,0,1,0,0])]
        output.append({'model_id':mid,'scope':{'case_id':a['case_id'],'action_id':aid,'source_root':a.get('source_root'),
              'source_action_date':str(a.get('occurred_at') or '')[:10],'review_kind':'DOCUMENTARY_DATE_VARIANTS',
              'reported_event_scope':group['reported_event_scope'],'review_id':group['review_id']},
            'evidence_refs':evidence,'source_roots':roots,'original_action_ids':sorted(actions),
            'original_path_ids':sorted({p for v in action_scopes for p in v['original_path_ids']}),
            'comparison_action_scopes':action_scopes,'dimensions':dims,
            'providers':{SOURCE:{'reads':SOURCE_BITS[:],'depends_on':[]},PROCEDURE:{'reads':SOURCE_BITS+[GATE],'depends_on':[SOURCE]}},
            'actors':{SOURCE:None,PROCEDURE:None,'DECLARED_ACTION_ACTOR':actor},'declared_actor_ref':actor,
            'original_record_digest':a.get('source_record_digest'),'original_declared_proposition':a['original_human_context'],
            'source_field_audit':exact,'original_recorded_content_status':{'support_recorded':True,'countercontent_recorded':True,
               'conflicting_recorded_content':True,'reported_date_variants':group['recorded_date_variants'],
               'same_action_identity_pending':True,'actual_occurrence_or_actor_attribution_verified':False},
            'source_observations':[{'observation_id':mid+':'+_digest([r['original_action_id'],r['source_anchor']['sha256']])[:24],
               'event_date':r['reported_date'],'kind':'DISTINCT_DOCUMENTARY_DATE_REPORT_NOT_FACT','actor_id':None,
               'source_anchor':r['source_anchor'],'source_root':r['source_anchor']['source_root'],
               'source_report_scope':{k:r[k] for k in ('original_action_id','source_case_id','target_case_id','report_kind','reporting_role')},
               'legal_effect_not_established':True} for r in exact],
            'behavior_time_authority_candidates':[],'behavior_time_authority_state':'EXACT_DOWNSTREAM_BRANCH_NAMED_LAW_LOOKUP_AND_ACTUAL_APPLICABILITY_PENDING',
            'history_sensitive_dimension_ids':[],'evidence_route_ids':sorted({v for a in actions.values() for v in a.get('evidence_proof_route_ids',[])}),
            'norm_route_ids':sorted({v for a in actions.values() for v in a.get('duty_legal_norm_binding_ids',[])}),
            'decision_owner':'USER','no_actual_legal_effect_established':True})
    return output


def _procedural_scope_models(result, corpus):
    """Review a specific original-source procedure relation using the same
    condition provider. No identity, merits, personal mandate or territorial
    jurisdiction is transmitted merely because a docket was cited."""
    from documentary_source_conduction import checked_anchor
    master=(result.get('origin_master_action_ledger') or {}).get('actions',[])
    actual_rows=(result.get('strategy_six_questions',{}).get('case_family_and_foundation_first') or {}).get('proceeding_links',[])
    by_relation={}
    for row in actual_rows:
        if not isinstance(row,dict) or not row.get('link_id') or not row.get('source_anchor') or not row.get('jurisdiction_scope'):continue
        if not checked_anchor(corpus,row['source_anchor']):raise AssertionError('PROCEDURE_SCOPE_ORIGINAL_ANCHOR_DRIFT')
        anchor=row['source_anchor'];source_id=anchor['doc_id']
        source=next((d for d in corpus.get('sources',[]) if d.get('doc_id')==source_id),None)
        if not source:continue
        matches=[a for a in master if a.get('case_id')==source.get('case_id') and source_id in a.get('evidence_refs',[])]
        if len(matches)!=1:continue
        a=matches[0]
        key=(row['from_case_id'],row['to_case_id'],row['link_kind'])
        by_relation.setdefault(key,[]).append((row,a))
    output=[]
    for key,items in sorted(by_relation.items()):
        actions={a['action_id']:a for _,a in items};aid=sorted(actions)[0];a=actions[aid]
        scopes=[{'action_id':v['action_id'],'case_id':v['case_id'],'source_root':v.get('source_root'),
            'source_action_date':str(v.get('occurred_at') or '')[:10],
            'source_record_digest':v['source_record_digest'],'actor_ids':list(v.get('actor_ids') or []),
            'evidence_refs':list(v.get('evidence_refs') or []),
            'original_path_ids':sorted({p for ids in (v.get('responsibility_exact_path_ids_by_domain') or {}).values() for p in ids})}
            for k,v in sorted(actions.items())]
        refs=sorted({r['source_anchor']['doc_id'] for r,a in items});roots=sorted({r['source_anchor']['source_root'] for r,a in items})
        reports=[{'relation_id':r['link_id'],'exact_relation_record_sha256':_digest(r),'original_action_id':a['action_id'],
            'original_action_digest':a['source_record_digest'],'source_case_id':a['case_id'],
            'from_case_id':r['from_case_id'],'to_case_id':r['to_case_id'],'link_kind':r['link_kind'],
            'source_status':r.get('source_status'),'source_voice':r.get('source_voice'),
            'jurisdiction_scope':r['jurisdiction_scope'],'source_anchor':{k:v for k,v in r['source_anchor'].items() if k!='source_context'},
            'no_identity_or_actual_legal_power_assumed':True} for r,a in items]
        mid='PROCEDURAL-SCOPE-FEEDBACK-'+_digest([key,sorted(r['exact_relation_record_sha256'] for r in reports)])[:24]
        actor=a['actor_ids'][0] if len(a.get('actor_ids') or [])==1 else None
        dims=[{'id':i,'label':label,'actor_ref':None,'initial':[bit],'source_refs':refs,'epistemic_state':'SOURCE_REPORTED_RELATION_OR_HYPOTHETICAL_REVIEW_NOT_LEGAL_POWER'}
              for i,label,bit in zip(SOURCE_BITS+[GATE],['载体中具体前案与后案的程序关系记载可供复核','模拟复核原文关系和权限',
                '独立相反或范围限定原件可供复核','模拟复核相反或限定材料','模拟复核具体管辖法律条件和继承范围'],[1,0,0,0,0])]
        output.append({'model_id':mid,'scope':{'case_id':a['case_id'],'action_id':aid,'source_root':a.get('source_root'),
              'source_action_date':str(a.get('occurred_at') or '')[:10],'review_kind':'DOCUMENTARY_PROCEDURAL_SCOPE',
              'reported_procedure_relation_scope':list(key),'review_id':mid},'evidence_refs':refs,'source_roots':roots,
            'original_action_ids':sorted(actions),'original_path_ids':sorted({p for v in scopes for p in v['original_path_ids']}),
            'comparison_action_scopes':scopes,'dimensions':dims,'providers':{SOURCE:{'reads':SOURCE_BITS[:],'depends_on':[]},PROCEDURE:{'reads':SOURCE_BITS+[GATE],'depends_on':[SOURCE]}},
            'actors':{SOURCE:None,PROCEDURE:None,'DECLARED_ACTION_ACTOR':actor},'declared_actor_ref':actor,
            'original_record_digest':a.get('source_record_digest'),'original_declared_proposition':a['original_human_context'],
            'source_field_audit':reports,'original_recorded_content_status':{'support_recorded':True,'countercontent_recorded':False,
                'conflicting_recorded_content':False,'actual_jurisdiction_and_legal_inheritance_pending':True,'actual_occurrence_or_actor_attribution_verified':False},
            'source_observations':[{'observation_id':mid+':'+r['relation_id'],'event_date':None,'kind':'SPECIFIC_PROCEDURAL_RELATION_REPORT_NOT_LEGAL_POWER',
                'actor_id':None,'source_anchor':r['source_anchor'],'source_root':r['source_anchor']['source_root'],
                'source_report_scope':{k:r[k] for k in ('original_action_id','source_case_id','from_case_id','to_case_id','link_kind')},'legal_effect_not_established':True} for r in reports],
            'behavior_time_authority_candidates':[],'behavior_time_authority_state':'EXACT_DOWNSTREAM_BRANCH_NAMED_LAW_LOOKUP_AND_ACTUAL_APPLICABILITY_PENDING',
            'history_sensitive_dimension_ids':[],'evidence_route_ids':sorted({v for a in actions.values() for v in a.get('evidence_proof_route_ids',[])}),
            'norm_route_ids':sorted({v for a in actions.values() for v in a.get('duty_legal_norm_binding_ids',[])}),
            'decision_owner':'USER','no_actual_legal_effect_established':True})
    return output


def dynamic_models(result):
    corpus=result.get('machine_context_intake') or {}
    if not corpus.get('search_open'):return []
    docs={d['doc_id']:d for d in corpus.get('sources',[])}
    people={p['actor_id']:p for p in (result.get('all_participant_actor_root') or {}).get('participants',[])}
    out=[]
    for a in (result.get('origin_master_action_ledger') or {}).get('actions',[]):
        kind=_kind(a.get('original_human_context'));case=a.get('case_id');aid=a['action_id']
        if not kind or not case:continue
        try:day=date.fromisoformat(str(a.get('occurred_at'))[:10]).isoformat()
        except (ValueError,TypeError):continue
        actors=a.get('actor_ids') or []; actor=actors[0] if len(actors)==1 and actors[0] in people else None
        local_ids={str(r['local_actor_id']) for r in people.get(actor,{}).get('case_roles',[]) if r.get('case_id')==case and r.get('local_actor_id')}
        local=next(iter(local_ids)) if len(local_ids)==1 else None
        if not actor or not local:continue
        others={str(r['local_actor_id']) for p in people.values() if p['actor_id']!=actor for r in p.get('case_roles',[]) if r.get('case_id')==case and r.get('local_actor_id')}
        rows=[];fields=[]
        for did in dict.fromkeys(a.get('evidence_refs') or []):
            if did not in docs:continue
            r,f=_review_source(docs[did],a,local,others,kind);rows.extend(r);fields.extend(f)
        if not fields or not rows:continue
        evidence=sorted({f['doc_id'] for f in fields});roots=sorted({docs[d]['source_root'] for d in evidence})
        primary=any(r['status']=='EXACT_CONTENT_SUPPORT_RECORDED_NOT_FACT' for r in rows)
        counter=any(r['status']=='EXACT_COUNTERCONTENT_RECORDED_NOT_FACT' for r in rows)
        mid='EVIDENCE-FEEDBACK-'+_digest([case,aid,a.get('source_root'),day,kind])[:24]
        dims=[]
        for id,label,initial in [(SOURCE_BITS[0],'同一原行为的原始申请或裁定记录可供核查',[int(primary)]),(SOURCE_BITS[1],'模拟完成原始材料核对',[0]),(SOURCE_BITS[2],'同一行为的相反材料可供核查',[int(counter)]),(SOURCE_BITS[3],'模拟完成反向材料核对',[0]),(GATE,'模拟完成程序、期限、权限及救济条件复核',[0])]:
            dims.append({'id':id,'label':label,'actor_ref':actor if id==SOURCE_BITS[0] else None,'initial':initial,'source_refs':evidence,'epistemic_state':'RECORD_AVAILABILITY_ONLY_OR_HYPOTHETICAL_TASK_NOT_FACT_OR_LAW'})
        paths=sorted({p for ids in (a.get('responsibility_exact_path_ids_by_domain') or {}).values() for p in ids})
        out.append({'model_id':mid,'scope':{'case_id':case,'action_id':aid,'source_root':a.get('source_root'),'source_action_date':day,'review_kind':kind},'evidence_refs':evidence,'source_roots':roots,'original_action_ids':[aid],'original_path_ids':paths,'dimensions':dims,'providers':{SOURCE:{'reads':SOURCE_BITS[:],'depends_on':[]},PROCEDURE:{'reads':SOURCE_BITS+[GATE],'depends_on':[SOURCE]}},'actors':{SOURCE:None,PROCEDURE:None,'DECLARED_ACTION_ACTOR':actor},'declared_actor_ref':actor,'original_record_digest':a.get('source_record_digest'),'original_declared_proposition':a['original_human_context'],'source_field_audit':fields,'original_recorded_content_status':{'support_recorded':primary,'countercontent_recorded':counter,'conflicting_recorded_content':primary and counter,'actual_occurrence_or_actor_attribution_verified':False},'source_observations':[{'observation_id':mid+':'+_digest([r['status'],r['source_anchor']['context_sha256']])[:24],'event_date':day,'kind':r['status'],'actor_id':actor if r['same_action_scope_actor_date'] else None,'source_anchor':r['source_anchor'],'source_root':r['source_anchor']['source_root'],'legal_effect_not_established':True} for r in rows],'behavior_time_authority_candidates':[],'behavior_time_authority_state':'EXACT_DOWNSTREAM_BRANCH_NAMED_LAW_LOOKUP_AND_ACTUAL_APPLICABILITY_PENDING','history_sensitive_dimension_ids':[],'evidence_route_ids':a.get('evidence_proof_route_ids',[]),'norm_route_ids':a.get('duty_legal_norm_binding_ids',[]),'decision_owner':'USER','no_actual_legal_effect_established':True})
    return out + _documentary_models(result,corpus) + _procedural_scope_models(result,corpus)


def dynamic_calculate(model,provider_name,values,dependency_outputs):
    spec=model['providers'].get(provider_name)
    if not spec or any(type(values.get(k)) is not int or values[k] not in (0,1) for k in spec['reads']):return {'options':[],'effects':[],'unsupported':['EVIDENCE_FEEDBACK_BITS_OR_PROVIDER_PENDING']}
    a,b,c,d=SOURCE_BITS;kind=model['scope']['review_kind'];options=[]
    def add(id,conditions,changes,description):
        if all(values[k]==v for k,v in conditions.items()):options.append({'option_id':id,'actor_ref':None,'procedural_role':'EVIDENCE_OR_PROCEDURE_REVIEW_TASK_ACTOR_TO_VERIFY','conditions':conditions,'changes':changes,'description':description,'source_refs':model['evidence_refs'],'no_external_action':True,'decision_owner':'USER','not_legal_right_loss_or_factual_finding':True})
    if provider_name==SOURCE:
        subject='具名原程序、审查范围、裁判主文和实际主管机构权限原件' if kind=='DOCUMENTARY_PROCEDURAL_SCOPE' else '独立原始日期材料及实际签收、签发、送达、执行或申请登记（依具体行为类型）' if kind=='DOCUMENTARY_DATE_VARIANTS' else '书面核对送达回执申请、提交凭证及收件记录' if kind=='SERVICE_RECEIPT_REQUEST' else '记载未到庭、按撤诉处理的裁定原件、庭审和送达记录'
        contrary='其他主管机构、事项权限、实际移送签收和相反裁判或限定范围材料' if kind=='DOCUMENTARY_PROCEDURAL_SCOPE' else '不同日期的原始记载、各陈述主体和独立形成过程' if kind=='DOCUMENTARY_DATE_VARIANTS' else '未收件或同日不一致的回执、原件形成及收件日志' if kind=='SERVICE_RECEIPT_REQUEST' else '到庭签到、庭审笔录、另行裁定或相反程序记录'
        add('REQUEST_PRIMARY_RECORD',{a:0},{a:1},'假设取得同案同人同日'+subject+'；不代表真实取得。')
        add('COMPARE_PRIMARY_RECORD',{a:1,b:0},{b:1},'模拟核对'+subject+'的制作人、位置、形成及原件真实性；不认定事实。')
        add('REQUEST_COUNTER_RECORD',{c:0},{c:1},'假设取得'+contrary+'，不代表相反事实已证。')
        add('COMPARE_COUNTER_RECORD',{c:1,d:0},{d:1},'模拟分别核对'+contrary+'与原声明，保留冲突。')
    elif provider_name==PROCEDURE:
        upstream=dependency_outputs.get(SOURCE) or {}; pending={o['option_id'] for o in upstream.get('options',[])}
        # Upstream actual response options determine available downstream
        # procedural review windows; no unverified merits bit is set.
        if 'REQUEST_PRIMARY_RECORD' in pending and kind not in ('DOCUMENTARY_DATE_VARIANTS','DOCUMENTARY_PROCEDURAL_SCOPE'):
            op='REQUEST_SERVICE_PROCEDURE_REVIEW' if kind=='SERVICE_RECEIPT_REQUEST' else 'REQUEST_ATTENDANCE_PROCEDURE_REVIEW'
            add(op,{a:0},{a:1},'假设依具体法定程序取得原申请、回执或裁定及到庭记录；受理主体、身份、送达期限另核。')
        if 'COMPARE_PRIMARY_RECORD' not in pending:
            add('COMPARE_PROCEDURE_GATE',{a:1,b:1,GATE:0},{GATE:1},('以已模拟复核原件为前提，逐来源核查程序主管机构、事项和实际审查范围及行为时法律条件；不推定同一事实、期限或责任。' if kind in ('DOCUMENTARY_DATE_VARIANTS','DOCUMENTARY_PROCEDURAL_SCOPE') else '以已模拟复核原件为前提，分别核查行为时送达、到庭、裁定及相关救济条件；其效力仍未认定。'))
        if 'COMPARE_COUNTER_RECORD' not in pending:
            add('PRESERVE_UNRESOLVED_SOURCE_CONFLICT',{a:1,c:1,d:1,GATE:1},{GATE:0},'保留相反材料并重新打开本轮程序复核任务，不撤销已有效力、不作事实取舍。')
    return {'options':options,'effects':[{'actual_recorded_content_status':model['original_recorded_content_status'],'simulated_current_bits':dict(values),'actual_evidence_or_legal_effect_established':False,'original_action_id':model['scope']['action_id'],'review_kind':kind,'no_user_decision':True}], 'unsupported':[]}
