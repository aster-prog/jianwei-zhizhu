"""Prospective lifecycle calculations over source-anchored original reports.
No report, option, condition assignment or zero bit establishes legal effect.
"""
from copy import deepcopy
from collections import defaultdict
import hashlib
import json
import re
from datetime import date
from machine_context_corpus import capsule,sha_text
from dossier_archive_review import RULES

NEGATIVE_SECTIONS={'claims','defense','quoted','mixed','transcript','law','attachment','table_cell','reasoning','issues','signature'}
REPORTS={
    'UNILATERAL_WITHDRAWAL':('书面表示单方不再继续本轮核查','未表示放弃法定权利'),
    'BILATERAL_AGREEMENT':('签字记录','双方经协商同意不再追究本轮核查事项'),
    'OBJECTIVE_PAUSE':('说明因客观材料尚未取得暂缓下一步申请','取得材料后重新提出'),
    'ADJUDICATION_PERFORMANCE':('记录合成裁判已生效','本轮程序终结','有关义务已经履行','法律效果仍按实际法源复核'),
}
# Synthetic wording is also admitted without the explicit synthetic qualifier.
REPORTS['ADJUDICATION_PERFORMANCE']=('裁判已生效','本轮程序终结','有关义务已经履行','法律效果仍按实际法源复核')

def _id(v):
    return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()[:24]

def _day(v):
    try:return date.fromisoformat(str(v)[:10]).isoformat()
    except (ValueError,TypeError):return None

def _token(text,t):
    t=str(t or '')
    if not t:return False
    return bool(re.search(r'(?<![A-Za-z0-9_-])'+re.escape(t)+r'(?![A-Za-z0-9_-])',text)) if t.isascii() else t in text

def _classify(text):
    # Only report-type templates with the complete explicit qualifying sentence;
    # phrases inside denial, allegation or conditional speech do not qualify.
    if re.search(r'涉嫌|疑似|推测|他人称|据称|转述|假设|如果|倘若|否认|尚未核实|可能|并非|未曾|没有|不曾',text):return None
    found=[k for k,t in REPORTS.items() if all(x in text for x in t)]
    if ('本轮暂未采取下一步' in text or '本轮暂时未采取下一步' in text or '本轮暂无下一步行动' in text) and ('保留继续' in text or '条件未变' in text):found.append('TEMPORARY_INACTION')
    if ('因客观材料尚未取得暂缓下一步申请' in text and ('收到材料后可重新提出' in text or '取得材料后重新提出' in text) and 'OBJECTIVE_PAUSE' not in found):found.append('OBJECTIVE_PAUSE')
    if len(found)!=1:return None
    k=found[0]
    if k=='UNILATERAL_WITHDRAWAL' and ('未书面表示' in text or '未单方' in text):return None
    if k=='BILATERAL_AGREEMENT' and ('未签字' in text or '未同意' in text or '不同意' in text):return None
    if k=='OBJECTIVE_PAUSE' and ('未暂缓' in text or '不暂缓' in text):return None
    if k=='ADJUDICATION_PERFORMANCE' and ('未终结' in text or '未履行' in text or '未生效' in text):return None
    return k

def _anchored_report(source,description,case_id,day):
    if source.get('case_id')!=case_id or source.get('blocking_issues'):return None
    if not description or not _token(description,day):return None
    for f in source.get('machine_fields',[]):
        if f.get('field')!='body' or not f.get('structure',{}).get('full_text_covered'):continue
        body=f['exact_supplied_text']
        if sha_text(body)!=f.get('content_sha256'):continue
        # Full original behavior must occur as a complete standalone report,
        # rather than a cropped phrase inside a longer sentence.
        positions=[m.start() for m in re.finditer(re.escape(description),body)]
        if len(positions)!=1:continue
        at=positions[0];end=at+len(description)
        pre=body[:at].rsplit('\n',1)[-1];post=body[end:].split('\n',1)[0]
        if pre.strip() or post.strip():continue
        ref=capsule(source,f,at,end)
        if ref['section'] in NEGATIVE_SECTIONS:continue
        return ref
    return None

def dynamic_models(result):
    corpus=result.get('machine_context_intake') or {}
    if not corpus.get('search_open'):return []
    docs={s['doc_id']:s for s in corpus.get('sources',[])}
    people={p['actor_id']:p for p in (result.get('all_participant_actor_root') or {}).get('participants',[])}
    root_actions={a['action_id']:a for a in (result.get('all_participant_actor_root') or {}).get('actions',[])}
    actions=(result.get('origin_master_action_ledger') or {}).get('actions',[])
    def labels(actor,case_id):
        return {str(r['local_actor_id']) for r in people.get(actor,{}).get('case_roles',[])
                if r.get('case_id')==case_id and r.get('local_actor_id')}
    grouped={}
    for a in actions:
        case_id=a.get('case_id');day=_day(a.get('occurred_at'))
        text=a.get('original_human_context')
        if not case_id or not day or not isinstance(text,str):continue
        kind=_classify(text)
        if not kind:continue
        p=root_actions.get(a['action_id'],{})
        primary=p.get('primary_actor_id')
        # Actor must be the actual canonical primary on this same original act,
        # its own local identifier present in this complete report. No name match
        # across other case IDs. Unbound records remain unassigned.
        actor=primary if primary in a.get('actor_ids',[]) and any(_token(text,x) for x in labels(primary,case_id)) else None
        for did in a.get('evidence_refs',[]):
            source=docs.get(did)
            if not source:continue
            ref=_anchored_report(source,text,case_id,day)
            if ref is None:continue
            key=(case_id,source['source_root'],day,kind,text)
            row=grouped.setdefault(key,{'actors':set(),'actions':{},'refs':{},'unassigned_actions':set()})
            row['actions'][a['action_id']]=a
            row['refs'][ref['context_sha256']]=ref
            if actor is None:row['unassigned_actions'].add(a['action_id'])
            else:row['actors'].add(actor)
    scopes=[]
    for c in (result.get('dossier_responsibility_review') or {}).get('by_case',[]):
        for row in c.get('discrepancy_reviews',[]):
            k={j:row.get(j) for j in ('case_id','volume_id','batch_id','item_code','document_id')}
            if all(k.values()) and k not in scopes:scopes.append(k)

    models=[]
    for (case_id,source_root,day,kind,text),row in sorted(grouped.items()):
        actor_ids=sorted(row['actors'])
        # A two-party signature report is counted once per source and sentence,
        # with independently anchored original actions for each possible actor.
        affected=actor_ids[:]
        if not affected:affected=[None]
        if kind=='BILATERAL_AGREEMENT':
            if len(affected)==1:affected.append(None)
            if len(affected)>2:affected=[None,None]
        if kind=='UNILATERAL_WITHDRAWAL' and len(affected)!=1:affected=[None]
        if kind in ('OBJECTIVE_PAUSE','TEMPORARY_INACTION') and len(affected)!=1:affected=[None]
        # A separate unchanged task slot is explicit even where counterpart
        # identity is unverified. Do not infer the counterpart from a name.
        task_actors=list(affected)
        if kind in ('UNILATERAL_WITHDRAWAL','OBJECTIVE_PAUSE','TEMPORARY_INACTION'):
            others=[]
            for p in people.values():
                aid=p['actor_id']
                if aid in affected:continue
                rr=[r for r in p.get('case_roles',[]) if r.get('case_id')==case_id and
                      r.get('role') in {'原告','被告','申请人','被申请人','上诉人','被上诉人','相对方','赔偿请求人','赔偿义务机关'}]
                # A same-case stated role is only a role candidate; still
                # require a source-linked original action and report ID.
                if rr and any(a.get('case_id')==case_id and aid in a.get('actor_ids',[]) and
                              any(d in docs and docs[d].get('case_id')==case_id for d in a.get('evidence_refs',[])) for a in actions):others.append(aid)
            task_actors.append(others[0] if len(others)==1 else None)
        refs=sorted(row['refs'].values(),key=lambda r:(r['doc_id'],r['start']))
        ids=sorted({r['doc_id'] for r in refs})
        model_id='LIFECYCLE-'+_id([case_id,source_root,day,kind,text])
        def dim(id,label,initial,actor=None,epistemic='COUNTERFACTUAL_TASK_WINDOW_NOT_ACTUAL'):
            return {'id':id,'label':label,'actor_ref':actor,'initial':initial,'source_refs':ids,'epistemic_state':epistemic}
        dims=[dim('REPORT_ACCEPTED','本轮假设接受该原始报告为任务调整条件',[0,1],None,'HYPOTHETICAL_REPORT_CONDITION_NOT_FACT'),
              dim('LEGAL_EFFECT_VERIFIED','相关法源、权限、范围及生效条件经另行核实的假设',[0,1],None,'HYPOTHETICAL_LEGAL_GATE_NOT_ESTABLISHED'),
              dim('RESTART_CONDITION','新的合法核查条件或原缺材料已取得的假设',[0,1],None,'HYPOTHETICAL_NEW_CONDITION_NOT_ESTABLISHED'),
              dim('REPORT_CONSIDERED','本次报告调整已在模拟中使用（不是发生）',[0])]
        windows=[]
        for i,actor in enumerate(task_actors):
            k='TASK_WINDOW:'+str(i)
            role=('REPORTED_ACTOR_TASK' if i<len(affected) else 'OTHER_PARTY_TASK')
            if kind=='ADJUDICATION_PERFORMANCE':role='PROCEDURE_CLOSURE_TASK_CANDIDATE'
            windows.append({'dimension':k,'actor_ref':actor,'procedural_role':role})
            dims.append(dim(k,'本轮条件任务窗口 '+str(i),[1],actor))
        affected_dims=[w['dimension'] for w in windows[:len(affected)]]
        providers={'LIFE_REPORT':{'reads':['REPORT_ACCEPTED','LEGAL_EFFECT_VERIFIED','REPORT_CONSIDERED']+[w['dimension'] for w in windows],'depends_on':[]},
                   'REVIEW_CONTINUATION':{'reads':['REPORT_ACCEPTED','LEGAL_EFFECT_VERIFIED','RESTART_CONDITION','REPORT_CONSIDERED']+[w['dimension'] for w in windows],'depends_on':['LIFE_REPORT']}}
        links=[]
        for scope in scopes:
            if scope['case_id']!=case_id or not all(_token(text,scope[k]) for k in ('volume_id','batch_id','document_id')):continue
            aliases=(RULES.get(scope['item_code']) or {}).get('material_aliases',[])
            item_match=next((x for x in [scope['item_code']]+list(aliases) if _token(text,x)),None)
            if not item_match or not re.search(r'核查本项|本项核查|核对本项|本项材料|本项阅卷|该项核查',text):continue
            for i,actor in enumerate(affected):
                if actor is None:continue  # no explicit actor anchor, no cross-model assignment.
                anchor_refs=[{**r,'exact':r['exact_hit'],'text_sha256':r['sha256']} for r in refs]
                links.append({'kind':'LIFECYCLE_DOSSIER',**scope,'source_doc_ids':ids,
                              'source_anchor_refs':anchor_refs,'actor_ref':actor,'report_kind':kind,
                              'task_dimension':'TASK_WINDOW:'+str(i),'role_explicitly_anchored':True,
                              'actor_labels_in_original':[l for l in sorted(labels(actor,case_id)) if _token(text,l)],
                              'item_code_source_label':item_match,'exact_scoped_report_not_factual_transition':True})
        models.append({'model_id':model_id,'scope':{'case_id':case_id,'report_date':day,'source_root':source_root,'report_kind':kind},
                       'evidence_refs':ids,'source_roots':[source_root],
                       'original_action_ids':sorted(row['actions']),
                       'original_path_ids':sorted({p for a in row['actions'].values() for pp in a['responsibility_exact_path_ids_by_domain'].values() for p in pp}),
                       'dimensions':dims,'providers':providers,'task_windows':windows,'affected_task_dimensions':affected_dims,
                       'actors':{'REPORTED_PRIMARY':affected[0],'REPORTED_SECOND':affected[1] if len(affected)>1 else None},
                       'source_report_kind':kind,'source_report_text':text,'source_report_anchors':refs,
                       'source_report_date':day,'source_report_count':1,'unattributed_original_action_ids':sorted(row['unassigned_actions']),
                       'scope_link_candidates':links,'history_sensitive_dimension_ids':['REPORT_ACCEPTED','LEGAL_EFFECT_VERIFIED','RESTART_CONDITION','REPORT_CONSIDERED'],
                       'source_observations':[{'observation_id':model_id+':'+r['context_sha256'],'kind':kind,'event_date':day,'actor_id':affected[0] if len(affected)==1 else None,'source_anchor':{**r,'exact':r['exact_hit'],'text_sha256':r['sha256']},'source_root':source_root,'legal_effect_not_established':True} for r in refs],
                       'behavior_time_authority_candidates':[],'behavior_time_authority_state':'ACTUAL_JURISDICTION_SCOPE_VERSION_AND_LEGAL_EFFECT_PENDING',
                       'actor_attribution_not_legal_finding':True,
                       'decision_owner':'USER','no_actual_legal_effect_established':True})
    # Competing reports remain separate alternatives; no date or source count
    # selects which report is legally effective.
    for m in models:
        ac={w['actor_ref'] for w in m['task_windows'] if w['actor_ref'] is not None}
        m['competing_report_model_ids']=[x['model_id'] for x in models if x['model_id']!=m['model_id']
            and x['scope']['case_id']==m['scope']['case_id'] and ac & {w['actor_ref'] for w in x['task_windows'] if w['actor_ref'] is not None}]
    return models

def dynamic_calculate(model,provider_name,values,dependency_outputs):
    if provider_name not in model['providers']:return {'options':[],'effects':[],'unsupported':['UNKNOWN_LIFECYCLE_PROVIDER']}
    required=model['providers'][provider_name]['reads']
    if any(type(values.get(k)) is not int or values[k] not in (0,1) for k in required):
        return {'options':[],'effects':[],'unsupported':['LIFECYCLE_BITS_PENDING']}
    options=[];kind=model['source_report_kind'];mid=model['model_id']
    windows=model['task_windows'];affected=model['affected_task_dimensions']
    def add(code,conditions,changes,description,actor=None,role='LIFECYCLE_CONDITIONAL_REVIEW'):
        if not all(values.get(k)==v for k,v in conditions.items()):return
        options.append({'option_id':code,'actor_ref':actor,'procedural_role':role,'conditions':conditions,'changes':changes,
                        'description':description,'no_external_action':True,'decision_owner':'USER',
                        'not_legal_right_loss_or_factual_finding':True})
    if provider_name=='LIFE_REPORT':
        cond={'REPORT_ACCEPTED':1,'REPORT_CONSIDERED':0}
        if kind=='ADJUDICATION_PERFORMANCE':cond['LEGAL_EFFECT_VERIFIED']=1
        descriptions={'UNILATERAL_WITHDRAWAL':'单方本轮任务停止，不替另一人停止，不推定放弃法定权利。',
                      'BILATERAL_AGREEMENT':'双方报告经接受的模拟任务停止；不等于和解有效或排除法定救济。',
                      'OBJECTIVE_PAUSE':'原材料欠缺引起本轮暂缓，保留取得材料后再次提出。',
                      'TEMPORARY_INACTION':'明确报告本轮暂未采取下一步且保留继续可能；条件任务暂缓，不由沉默推断停止或放弃。',
                      'ADJUDICATION_PERFORMANCE':'假设生效、权限、终结及履行的法律条件另经核实，本轮程序任务可结束；报告不证明法律效果。'}
        add('LIFE_APPLY_REPORT:'+mid,cond,{**{k:0 for k in affected},'REPORT_CONSIDERED':1},descriptions[kind],
            model['actors']['REPORTED_PRIMARY'] if kind in ('UNILATERAL_WITHDRAWAL','OBJECTIVE_PAUSE','TEMPORARY_INACTION') else None)
        return {'options':options,'effects':[{'kind':'SOURCE_REPORT_CONDITIONAL_REVIEW','report_kind':kind,
                  'hypothetical_report_accepted':values['REPORT_ACCEPTED'],'hypothetical_legal_gate':values['LEGAL_EFFECT_VERIFIED'],
                  'report_considered':values['REPORT_CONSIDERED'],'actual_legal_effect_established':False,
                  'task_windows':{w['dimension']:values[w['dimension']] for w in windows}}],
                'report_input_state':{k:values[k] for k in required},'actual_occurrence_proved':False}
    upstream=dependency_outputs.get('LIFE_REPORT') or {}
    if any(values.get(k)!=v for k,v in (upstream.get('report_input_state') or {}).items()) or not upstream.get('report_input_state'):
        return {'options':[],'effects':[],'unsupported':['LIFECYCLE_REPORT_CALCULATION_PENDING']}
    for i,w in enumerate(windows):
        k=w['dimension'];actor=w['actor_ref'];role=w['procedural_role']
        add('LIFE_CONTINUE:'+mid+':'+str(i),{k:1},{},'本轮任务仍有条件核查窗口；不表示已行权或取得权限。',actor,role)
        if k in affected:
            add('LIFE_RESTART:'+mid+':'+str(i),{k:0,'RESTART_CONDITION':1,'REPORT_CONSIDERED':1},{k:1},
                ('法律终结报告后的新独立法定条件路径，须核新程序权源及期间；不撤销既有效力。' if kind=='ADJUDICATION_PERFORMANCE' else '原暂缓/本轮停止后的新材料或新合法条件路径；须重新核实权源、期间及程序条件。'),actor,role)
    return {'options':options,'effects':[{'kind':'LIFECYCLE_TASK_WINDOW_ONLY','task_windows':{w['dimension']:values[w['dimension']] for w in windows},
             'zero_only_current_task_window_not_legal_end':True,'actual_legal_effect_established':False}],
             'actual_occurrence_proved':False}
