"""见薇知著｜程序规则编译与FITS证据定位 (v1.7.0).

A small deterministic rules layer, not a second legal reasoning model.
Single CLI entry invokes the existing court_foundation_engine exactly once.
FITS here names the internal Fact→Issue→Time→Source mapping, not a claimed
implementation of an unavailable proprietary model.
"""
from __future__ import annotations
from collections import defaultdict
from datetime import datetime
from copy import deepcopy
from pathlib import Path
import argparse
import importlib.util
import json
import re
import sys

CIVIL_LAW = 'https://policy.mofcom.gov.cn/claw/clawContent.shtml?id=98636'
EVIDENCE_RULE = 'https://www.court.gov.cn/zixun/xiangqing/13241.html'
REMAND_RULE = 'https://www.court.gov.cn/zixun/xiangqing/13628.html'

GROUND = {
 'new_evidence': 1, 'fact_support': 2, 'forged_evidence': 3,
 'cross_exam': 4, 'investigation_request': 5, 'applicable_law': 6,
 'trial_panel': 7, 'necessary_party': 8, 'debate': 9,
 'summons_default': 10, 'claim_scope': 11, 'underlying_instrument': 12,
 'judicial_misconduct': 13,
}
# Typed templates: only listed direct input facts can satisfy a branch.
RULES = [
 {'id':'cross_exam','q':'判决主要证据是否经过有效质证？', 'inputs':('adopted','major','cross_examined','pretrial_accepted','explained_at_hearing','waived_after_opportunity'), 'records':('判决书','庭审笔录','证据交换记录','审前认可'), 'effect':'第211条第4项：主证未经质证的独立再审候选'},
 {'id':'debate','q':'当事人是否依法获得陈述、辩论机会？', 'inputs':('debate_allowed','severe_restriction','hearing_required','hearing_held'), 'records':('传票','庭审笔录','庭审音视频'), 'effect':'第211条第9项：剥夺辩论权的独立再审候选'},
 {'id':'summons_default','q':'是否依法传票传唤，缺席裁判与实际送达有何关系？', 'inputs':('summons_legally_served','default_judgment','service_date','hearing_date','served_party'), 'records':('传票','送达回证','电子送达日志','庭审笔录','判决书'), 'effect':'第211条第10项：未经传票传唤缺席判决的独立再审候选'},
 {'id':'trial_panel','q':'合议庭组成、独任与回避是否符合法定要求？', 'inputs':('panel_legal','recusal_required','recusal_honored'), 'records':('合议庭组成通知','回避申请','回避决定'), 'effect':'第211条第7项：审判组织或回避的独立再审候选'},
 {'id':'necessary_party','q':'必要共同诉讼人、无诉讼行为能力人的法定代理是否参加？', 'inputs':('necessary_party_absent','absence_attributable_to_party','legal_representative_present'), 'records':('起诉状','追加当事人申请','传票','庭审笔录'), 'effect':'第211条第8项：必要诉讼参加问题的独立再审候选'},
 {'id':'investigation_request','q':'主要证据客观不能自行收集，书面申请与法院处理为何？', 'inputs':('evidence_major','objective_inability','written_request','court_did_not_collect'), 'records':('书面调查取证申请','法院处理记录'), 'effect':'第211条第5项：主要证据调查收集未履行的独立再审候选'},
 {'id':'claim_scope','q':'原始诉请、变更诉请及裁判主文逐项对应否？', 'inputs':('claim_omitted','claim_exceeded'), 'records':('起诉状','变更申请','上诉状','裁判主文'), 'effect':'第211条第11项：遗漏或超出诉请的独立再审候选'},
]
# Never replace litigation type or user-protected claimant goal.
DOC_WEIGHTS = {'送达回证':2.0, '电子送达日志':2.0,'庭审笔录':2.0,'庭审音视频':2.1,
               '证据交换记录':1.9,'判决书':1.5,'裁定书':1.5,'调查取证申请':1.7,
               '起诉状':1.3,'上诉状':1.3,'代理词':1.0,'目录':0.45,'当事人陈述':0.7}


def _as_date(value):
    if value is None or value == '':return None
    text=str(value).strip()
    for fmt in ('%Y-%m-%d','%Y/%m/%d','%Y年%m月%d日','%Y-%m-%dT%H:%M:%S'):
        try:return datetime.strptime(text,fmt).date()
        except ValueError:pass
    return None


def _documents(case):
    return {str(d['doc_id']):d for d in case.get('documents',[]) if isinstance(d,dict) and d.get('doc_id') and isinstance(d.get('body'),str)}


def _anchor(anchor, docs):
    if not isinstance(anchor,dict):return {'verified':False,'reason':'no_anchor'}
    ident=str(anchor.get('doc_id') or ''); d=docs.get(ident)
    if not d:return {'verified':False,'reason':'original_not_loaded','doc_id':ident}
    a,b=anchor.get('start'),anchor.get('end')
    if not all(isinstance(k,int) for k in (a,b)) or not 0<=a<b<=len(d['body']):
        return {'verified':False,'reason':'invalid_range','doc_id':ident}
    if anchor.get('exact')!=d['body'][a:b]:
        return {'verified':False,'reason':'quotation_mismatch','doc_id':ident}
    out={'verified':True,'doc_id':ident,'start':a,'end':b,'exact':d['body'][a:b],
         'source_root':d.get('source_root') or ident,'doc_type':d.get('doc_type') or '未分类',
         'origin_class':d.get('origin_class') or 'origin_class_unclassified'}
    if d.get('url'):out['url']=d['url']
    if d.get('page'):out['page']=d['page']
    if anchor.get('media_time'):out['media_time']=anchor['media_time']
    return out


def _value_row(ruleid,row,docs):
    anchors=[_anchor(a,docs) for a in [row.get('anchor'),row.get('judgment_anchor'),row.get('record_anchor'),row.get('opportunity_anchor'),row.get('waiver_anchor')] if isinstance(a,dict)]
    positive=[x for x in anchors if x['verified']]
    status='requires_source_retrieval' if not positive else 'source_anchored_legal_review'
    # Only explicit contradictory conditions trigger candidate legal relief. No "unmentioned=illegal".
    defect=False
    if ruleid=='cross_exam':
        used=row.get('adopted') is True and row.get('major') is True
        waiver=(row.get('pretrial_accepted') is True and row.get('explained_at_hearing') is True and
                _anchor(row.get('pretrial_anchor'),docs)['verified'] and
                _anchor(row.get('explanation_anchor'),docs)['verified'])
        waiver|=(row.get('waived_after_opportunity') is True and
                 _anchor(row.get('waiver_anchor'),docs)['verified'] and
                 _anchor(row.get('opportunity_anchor'),docs)['verified'])
        defect=used and row.get('cross_examined') is False and not waiver
    elif ruleid=='debate':
        defect=(row.get('debate_allowed') is False or row.get('severe_restriction') is True or
                (row.get('hearing_required') is True and row.get('hearing_held') is False))
    elif ruleid=='summons_default':
        defect=row.get('default_judgment') is True and (row.get('summons_legally_served') is False or row.get('served_party') is False)
    elif ruleid=='trial_panel':
        defect=row.get('panel_legal') is False or (row.get('recusal_required') is True and row.get('recusal_honored') is False)
    elif ruleid=='necessary_party':
        defect=row.get('necessary_party_absent') is True and row.get('absence_attributable_to_party') is False or (row.get('legal_representative_present') is False and row.get('incapacitated_party') is True)
    elif ruleid=='investigation_request':
        defect=all(row.get(k) is True for k in ('evidence_major','objective_inability','written_request','court_did_not_collect'))
    elif ruleid=='claim_scope':
        defect=row.get('claim_omitted') is True or row.get('claim_exceeded') is True
    if defect:status='legal_elements_claimed_original_to_check' if not positive else 'documented_candidate_requires_legal_test'
    timeline=[]
    for name in ('service_date','hearing_date','filing_date','judgment_date','event_date'):
        dat=_as_date(row.get(name))
        if dat:timeline.append({'field':name,'date':dat.isoformat()})
    timeline.sort(key=lambda x:(x['date'],x['field']))
    exception=[]
    if ruleid=='summons_default' and row.get('service_date') and row.get('hearing_date'):
        a,b=_as_date(row['service_date']),_as_date(row['hearing_date'])
        if a and b and a>b:exception.append('service_after_hearing_requires_context_review')
    if ruleid=='cross_exam' and row.get('adopted') is True and row.get('major') is True and row.get('cross_examined') is None:
        exception.append('adopted_major_evidence_hearing_status_unresolved')
    return {'record_status':status,'facts_as_claimed':{k:row.get(k) for k in row if k not in ('anchor','judgment_anchor','record_anchor','opportunity_anchor','waiver_anchor')},
            'original_refs':anchors,'timeline':timeline,'source_roots':sorted({x['source_root'] for x in positive}),
            'original_process_record_verified':any(x['origin_class'] in ('court_original','official_process_original','hearing_audio_original') for x in positive),
            'statutory_candidate':bool(defect),'attention_nodes':exception}


def _kind_check(rule_id,case):
    # Accept own typed facts or map older foundation schemas without mutating them.
    typed=[x for x in case.get('procedural_rule_facts',[]) if isinstance(x,dict) and x.get('rule_id')==rule_id]
    if typed:return typed
    if rule_id=='cross_exam':
        return [dict(e,rule_id='cross_exam',major=e.get('major',e.get('decisive')),
                     adopted=e.get('adopted',e.get('used_in_judgment'))) for e in case.get('evidence_chain',[]) if isinstance(e,dict)]
    if rule_id=='debate':return [dict(e,rule_id='debate') for e in case.get('hearing_rights',[]) if isinstance(e,dict)]
    if rule_id=='summons_default':return [dict(e,rule_id='summons_default') for e in case.get('service_chain',[]) if isinstance(e,dict)]
    return []


def compile_procedural_fits(case):
    if not isinstance(case,dict):raise TypeError('case must be a mapping')
    docs=_documents(case)
    kind=str(case.get('litigation_type') or case.get('proceeding_type') or '未分类')
    civil=(any(s in kind.lower() for s in ('民事','民刑','civil')) or kind in ('民事待核','未分类'))
    case_stage=str(case.get('case_stage') or case.get('procedural_status') or '')
    final=any(t in case_stage for t in ('生效','再审','监督','抗诉'))
    goal=str(case.get('protected_goal') or case.get('raw_question') or case.get('claim') or '')
    results=[]; actions=[]; timeline_global=[]
    for rule in RULES:
        rows=[]
        for row in _kind_check(rule['id'],case):
            val=_value_row(rule['id'],row,docs)
            if val['statutory_candidate'] or val['attention_nodes']:
                target=str(row.get('object_id') or row.get('evidence_id') or row.get('event_id') or row.get('service_id') or rule['id'])
                entry={'id':rule['id'],'object_id':target,'stage':row.get('stage','审级待核'),**val}
                rows.append(entry)
                for t in val['timeline']:
                    timeline_global.append({'date':t['date'],'field':t['field'],'rule_id':rule['id'],'object_id':target,'stage':entry['stage'],'original_refs':val['original_refs']})
                if val['statutory_candidate']:
                    legal='民事诉讼法第211条第'+str(GROUND[rule['id']])+'项' if civil else '本程序类型应适用专门现行法，民事211条不可直接套用'
                    primary=('申请再审并据事由选择提审、指令再审等法定方式' if final else
                             '在法定期限内上诉，要求独立审查程序侵害并依法撤销发回或纠正') if civil else '依法向对应机关提出程序监督和相应救济'
                    actions.append({'priority':'claimant_right_first','source_rule':rule['id'],'object_id':target,
                                    'positive_claim':rule['effect'],'law':legal,'law_url':CIVIL_LAW if civil else None,
                                    'request':primary,'alternative':'保留实体改判、个人刑责、单位民责及组织监督的独立合法路径',
                                    'status':'independent_retrial_ground_candidate_not_adjudicated',
                                    'filing':'再审申请书及原始程序资料索引' if final else '上诉状及程序侵害专项异议',
                                    'deadline':'依判决生效、知悉或送达时间按对应法定期间核算，不预设已逾期',
                                    'source_docs':[a.get('doc_id') for a in val['original_refs'] if a['verified']]})
        results.append({'rule_id':rule['id'],'question':rule['q'],'civil_retrial_ground':f'民事诉讼法第211条第{GROUND[rule["id"]]}项' if civil else None,
                        'rule_source_url':CIVIL_LAW,'templates':rule['records'],'matched':rows})
    # Other 6 grounds remain in original court foundation 13-ground compiled map.
    # Source-aware keyword retrieval is advisory, never a legal verdict.
    retrieval=[]
    tuned=case.get('document_type_weights') or {}
    if not isinstance(tuned,dict):tuned={}
    for ident,doc in docs.items():
        dtype=str(doc.get('doc_type') or '未分类')
        weight=max((v for k,v in {**DOC_WEIGHTS, **{str(k):v for k,v in tuned.items() if isinstance(v,(int,float)) and v>=0}}.items() if k in dtype),default=0.5)
        retrieval.append({'doc_id':ident,'doc_type':dtype,'user_tunable_type_weight':weight,'source_root':doc.get('source_root') or ident})
    return {'model':'FITS_fact_issue_timeline_source','version':'1.7.0','protected_goal':goal,
            'legal_domain':kind,'document_total':len(docs),'cases':results,'claimant_requests_first':actions,
            'chronological_process_timeline':sorted(timeline_global,key=lambda x:(x['date'],x['stage'],x['rule_id'])),
            'decision_count':len(actions),'retrieval_document_weights':retrieval,
            'all_13_civil_grounds_preserved_in_existing_core':True,
            'no_presumption_from_missing_records':'未加载原始材料→可继续主张、触发调卷；不自动推断法院违法或依法完成',
            'three_domain_tracks_locked_open':['criminal_personal','civil_unit','organization_supervision'],
            'action_order':['积极提出权利主张','索取并定位原始记录','分审级适用程序规则','实体三轨不关闭','事实反向压力测试']}


def run_case(case):
    original=Path(__file__).with_name('court_foundation_engine.py')
    spec=importlib.util.spec_from_file_location('jwz_foundation_core',original)
    if spec is None or spec.loader is None:raise RuntimeError('original court foundation core not found')
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    core=module.run_unified_case(deepcopy(case))
    extra=compile_procedural_fits(case)
    # Never replace prior claimant routes; preserve core's original keys and ordering.
    return {**core, 'procedural_rule_compiler':extra,
            'single_invocation_verified_by_structure':True,
            'execution_order':["original_rights_and_foundation_core_once","typed_procedural_FITS_projections","parallel_domains_preserved"]}


def main():
    p=argparse.ArgumentParser(description='见薇知著：一体化程序规则编译与原裁判基础引擎')
    p.add_argument('--input',required=True);p.add_argument('--output');p.add_argument('--full',action='store_true')
    args=p.parse_args()
    case=json.loads(Path(args.input).read_text('utf-8'))
    output=run_case(case)
    if not args.full and isinstance(output.get('original_case_engine'),dict):
        output['original_case_engine_summary']={'preserved_paths':output['original_case_engine'].get('path_separation')}
        del output['original_case_engine']
    blob=json.dumps(output,ensure_ascii=False,indent=2,default=str)+'\n'
    if args.output:Path(args.output).write_text(blob,encoding='utf-8')
    else:print(blob)

if __name__=='__main__':main()
