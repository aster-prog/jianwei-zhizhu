"""Read-only dossier discrepancy and purpose review over the incumbent action ledger."""
from collections import defaultdict
from copy import deepcopy
from datetime import date
import re

from dossier_archive_review import anchor, affirmative_record, direct_source_role, contains, norm, owned, rows, RULES, REGISTRY

DOMAINS=('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL')
GAPS={'LISTED_NOT_PROVIDED_IN_AUTHORIZED_SCOPE','NOT_SEEN_IN_SUPPLIED_AUTHORIZED_SCOPE',
      'AUTHORIZED_SCOPE_NOT_FULLY_PROVIDED','PRESENT_UNREAD_OR_PAGE_COUNT_MISMATCH',
      'SOURCE_REPORTED_NONEXISTENCE_NOT_ARCHIVE_ABSENCE_PROVED','CONFLICTING_SOURCE_REPORTS'}
CUES={
 'DUTY':('负责','职责','权限','受命办理'),
 'PRIOR_KNOWLEDGE':('已知悉','已签收','收到更正','已查验','已核对','已确认'),
 'AVAILABLE_CHOICE':('可提供','可复制','可补录','可更正','可恢复','可完整导出'),
 'ACTUAL_SELECTION':('决定不提供','选择不提供','指示不提供','选择排除','人工排除','拒绝提供','选择不归档','人为调换'),
 'DIRECTIONAL_EFFECT':('无法质证','无法举证','无法核对','未能反驳','丧失期限','减轻证明负担','逃避审查','规避核查','无法申请救济'),
 'CORRECTION_REQUEST':('申请补充','申请更正','提出异议','要求补齐'),
 'LAWFUL_RESTRICTION':('依法限制','不在授权范围','保密限制','另卷保存','副卷保存'),
 'SYSTEM_EXPORT':('系统导出失败','导出故障','自动重编号','导出异常','技术故障'),
 'MANAGEMENT_ERROR':('误操作','误归档','遗漏扫描','管理疏失','发现后补齐'),
 'ARCHIVE_ABSENCE':('馆藏核验未存','实际归档缺失','归档原件不存在'),
 'AUTH_SCOPE':('本项在授权范围','准许复制本项','准许查阅本项','属于授权查阅范围'),
 'DELIVERY_OMISSION':('完整交付清单未列','本批未提供','实际未提供','本次未交付'),
 'ORDER_EXPECTED':('排列在','应在','目录顺序'),
 'ORDER_OBSERVED':('实际顺序','导出顺序','实际排在')
}
UNATTRIBUTED={'AUTH_SCOPE','DELIVERY_OMISSION','ARCHIVE_ABSENCE','ORDER_EXPECTED','ORDER_OBSERVED'}
ACTOR_KINDS=set(CUES)-UNATTRIBUTED
ALTERNATIVES={'LAWFUL_RESTRICTION','SYSTEM_EXPORT','MANAGEMENT_ERROR'}
UNCERTAIN=('可能','涉嫌','推测','疑似','假设','否认','尚未核实','并非','未发现','如果','是否','未证实')

def _token(text,value):
    value=str(value or '')
    if not value:return False
    if value.isascii():
        return bool(re.search(r'(?<![A-Za-z0-9_-])'+re.escape(value)+r'(?![A-Za-z0-9_-])',text))
    return value in text

def _day(v):
    try:return date.fromisoformat(str(v)[:10]).isoformat()
    except (ValueError,TypeError):return None

def _complete_body(d):
    return (isinstance(d,dict) and isinstance(d.get('body'),str) and bool(d['body'].strip())
            and d.get('body_complete') is True and type(d.get('page_count')) is int
            and d['page_count']>0 and d.get('page_count')==d.get('read_page_count'))

def _review_source(docs,c,r,k,tokens):
    a=anchor(docs,c,r.get('source_anchor'),CUES[k])
    if not a or contains(a['exact'],UNCERTAIN) or not all(_token(a['exact'],t) for t in tokens):
        return None
    if k=='AUTH_SCOPE' and (not direct_source_role(a) or not affirmative_record(docs,a)):
        return None
    # Reject negation of the particular asserted observation, not a lawful alternative's proper negative phrase.
    if k in {'DUTY','PRIOR_KNOWLEDGE','AVAILABLE_CHOICE','ACTUAL_SELECTION','DIRECTIONAL_EFFECT','AUTH_SCOPE'}:
        if any(x+y in a['exact'] for x in ('未','没有','并未','不曾','不') for y in CUES[k]):
            return None
    day=_day(r.get('event_date'))
    # Date must be an exact calendar date explicitly anchored as part of this observation.
    if not day or not _token(a['exact'],day):return None
    return a,day

def _actor_names(result):
    return {str(x['actor_id']):x for x in result['all_participant_actor_root']['participants'] if x.get('actor_id')}

def _action_link(case,result,c,r,a,day,actors):
    """Exact original action, primary human operator, same case, source and day. No role inheritance."""
    # A quoted allegation or another speaker's submission cannot alone identify the original actor.
    if (a.get('context_source') or {}).get('section') in ('quoted','mixed','claims','defense','attachment','transcript','table_cell'):return None
    candidates=[]
    aid=str(r.get('action_id') or ''); rid=str(r.get('action_record_id') or '')
    actor=str(r.get('actor_id') or '')
    if not actor or actor not in actors or not (aid or rid):return None
    if not _token(a['exact'],str(r.get('actor_source_label') or '')):return None
    p=actors[actor]
    labels={actor,actor.rsplit('::',1)[-1]}
    for key in ('name','display_name','canonical_name','actor_name'):
        if isinstance(p.get(key),str):labels.add(p[key])
    # The incumbent case-role link, not name equality across cases, identifies the local person.
    local_ids={str(x.get('local_actor_id') or '') for x in p.get('case_roles',[]) if norm(x.get('case_id'))==c}
    def add_local(records):
        if isinstance(records,dict):
            records=[{'actor_id':k,**v} for k,v in records.items() if isinstance(v,dict)]
        for x in rows(records):
            if str(x.get('actor_id') or x.get('id') or '') in local_ids and isinstance(x.get('name'),str):
                labels.add(x['name'])
    if norm(case.get('case_id'))==c:add_local(case.get('actors'))
    for member in rows((case.get('case_family') or {}).get('cases')):
        if norm(member.get('case_id'))==c:add_local(member.get('actors'))
    if r.get('actor_source_label') not in labels:return None
    root={x['action_id']:x for x in result['all_participant_actor_root']['actions']}
    for x in result['origin_master_action_ledger']['actions']:
        if (aid and x['action_id']!=aid) or (rid and x['record_id']!=rid):continue
        rr=root.get(x['action_id'],{})
        if (norm(x['case_id'])!=c or rr.get('primary_actor_id')!=actor or actor not in x['actor_ids']
            or _day(x.get('occurred_at'))!=day or a['doc_id'] not in x['evidence_refs']):continue
        if not contains(str(rr.get('behavior') or ''),CUES[r['kind']]):continue
        candidates.append(x)
    if len(candidates)!=1:return None
    x=candidates[0]
    return {'action_id':x['action_id'],'actor_id':actor,'record_id':x['record_id'],
      'source_ref':a['doc_id'],'exact_path_ids_by_domain':deepcopy(x['responsibility_exact_path_ids_by_domain']),
      'binding_is_hypothesis_review_only':True}

def _effective_sources(c,day,operation):
    candidates=[]
    def add(key,locator,condition):
        s=REGISTRY['sources'][key]
        candidates.append({'source_id':key,'url':s['url'],'locator':locator,'condition':condition,
          'version_state':('BEHAVIOR_TIME_PUBLIC_VERSION_CANDIDATE'
            if day and s.get('effective_from') and day>=s['effective_from'] else 'BEHAVIOR_TIME_VERSION_PENDING')})
    code=c.get('type_code') or ''
    if code.startswith('民'):add('civil','第52条、第69条','民事当事人依法查阅复制；第69条为收取证据出具收据，不是查阅授权本身')
    if code.startswith('委赔'):add('comp_cross','第4、21、22条','质证材料及适用质证程序；第21条仅在证明赔偿义务机关持证无正当理由拒绝提供时，由赔委依法判断；不适用于任意交付人员')
    if operation=='ONLINE':add('online_operation','第20、24、26、30、32、35条','在线系统的取卷、交付、电子卷宗与权限留痕；阅卷与送达不是同一行为')
    add('archive_law','第9、12、14、21、37、42、48条','归档责任、档案原件保护、电子档案规范及监督；第48条各项责任前提独立核，不将复制缺项等同丢失或拒绝整改')
    sr=REGISTRY['sources']['judicial_responsibility_2026']
    state=('BEHAVIOR_TIME_PUBLIC_VERSION_CANDIDATE_TRANSITION_REVERIFY' if day and day>=sr['public_release_date'] else
           'PROMULGATION_TIMING_OR_TRANSITION_PENDING' if day and day>=sr['document_date'] else
           'HISTORICAL_BEHAVIOR_EARLIER_RULE_REVIEW_REQUIRED' if day else 'BEHAVIOR_DATE_PENDING')
    candidates.append({'source_id':'judicial_responsibility_2026','url':sr['url'],'locator':'第2、5、7、8（三）（七）、9、14、19–21、33、44、47条',
      'condition':'仅审判人员及审判辅助人员履行审判职责时适用；第8条故意隐瞒等或严重侵权，第9条重大过失及对应严重后果分别证明；逐人核职责权限、指导或技术分工、合理解释、客观原因和补救。督察部门依法调查，不自动构罪，不跨主体归责',
      'version_state':state,'document_date':sr['document_date'],'public_release_date':sr['public_release_date']})
    return candidates

def _kind(c,v,m,did):
    row=next((d for d in v['directory_items'] if d['document_id']==did),None)
    if row and row['status']=='LISTED_NOT_PROVIDED_IN_AUTHORIZED_SCOPE':
        return 'DIRECTORY_LISTED_COPY_NOT_PROVIDED'
    if m['material_status'] in GAPS:return m['material_status']
    return 'NO_INTAKE_GAP_REPORTED'

def _candidate(c,v,m,did,batch,docs,comp,observations):
    orig=docs.get(did);rep=docs.get(str(comp.get('copied_document_id') or ''))
    cid=str(comp.get('copied_document_id') or '')
    scope=any(a['volume_id']==v['volume_id'] and a['batch_id']==batch and cid in a['document_ids'] for a in c['acquisition_records'])
    ca=anchor(docs,c['case_id'],comp.get('comparison_anchor'),('同一材料','原件与复制件','重编号'))
    scope=bool(scope and ca and all(_token(ca['exact'],token) for token in (v['volume_id'],batch,did,cid)))
    identical=(scope and _complete_body(orig) and _complete_body(rep) and owned(orig)==c['case_id']
               and owned(rep)==c['case_id'] and orig['body']==rep['body'] and orig.get('title')==rep.get('title'))
    flags={x['kind'] for x in observations}
    order_expected={(x['order_reference_document_id'],x['order_relation']) for x in observations if x['kind']=='ORDER_EXPECTED'}
    order_observed={(x['order_reference_document_id'],x['order_relation']) for x in observations if x['kind']=='ORDER_OBSERVED'}
    order_diff=any(a==b and r!=s for a,r in order_expected for b,s in order_observed)
    material_status=_kind(c,v,m,did)
    item_identity=bool(any(x['document_id']==did and x['item_code']==m['item_code'] for x in v['directory_items'])
        or contains(str((orig or {}).get('title') or ''),RULES[m['item_code']]['material_aliases'])
        or any(contains(x['source_anchor']['exact'],RULES[m['item_code']]['material_aliases']) for x in observations))

    if identical:status='SAME_COMPLETE_REPORTED_TEXT_NOT_OMISSION'
    elif item_identity and {'AUTH_SCOPE','DELIVERY_OMISSION'}<=flags and material_status in GAPS|{'DIRECTORY_LISTED_COPY_NOT_PROVIDED'} and not {'LAWFUL_RESTRICTION'}&flags:
        status='SOURCE_REPORTED_AUTHORIZED_COPY_OMISSION'
    elif order_diff:status='SOURCE_REPORTED_ORDER_DIFFERENCE_NATIONAL_CONFORMITY_PENDING'
    else:status='INTAKE_DISCREPANCY_OR_SCOPE_PENDING'
    if 'AUTH_SCOPE' in flags and 'LAWFUL_RESTRICTION' in flags and not identical:
        status='SCOPE_AND_RESTRICTION_REPORTS_CONFLICT'
    roots=sorted({x['source_anchor']['source_root'] for x in observations})
    return {'case_id':c['case_id'],'volume_id':v['volume_id'],'volume_kind':v['volume_kind'],'batch_id':batch,
        'item_code':m['item_code'],'document_id':did,'intake_material_status':material_status,'copy_comparison_state':status,
        'same_complete_reported_text':identical,'comparison_anchor':ca if scope else None,'copy_is_not_court_archive':True,
        'item_identity_source_candidate':item_identity,
        'order_difference_reported':order_diff,'order_same_direction_reported':bool(order_expected.intersection(order_observed)),
        'archive_absence_state':('SOURCE_REPORTED_ABSENCE_REQUIRES_ORIGINAL_ARCHIVE_VERIFICATION'
            if 'ARCHIVE_ABSENCE' in flags else 'ACTUAL_ARCHIVE_ABSENCE_NOT_PROVED'),
        'national_order_rule_state':'FULL_NATIONAL_RULE_TEXT_AND_TRANSITION_PENDING',
        'original_directory_rows':deepcopy([x for x in v['directory_items'] if x['document_id']==did]),
        'scope_and_delivery_source_anchors':deepcopy(v['source_anchors']),
        'procedural_material_source_anchors':deepcopy(m['source_anchors']+ [x['source_anchor'] for x in m['trigger_reports']]+[x['source_anchor'] for x in m['confirmation_reports']]),
        'observations':observations,'independent_reported_source_roots':roots,
        'claimant_rights_effect_to_test':m['claimant_effect_to_test'],'counterparty_rights_effect_to_test':m['counterparty_effect_to_test'],
        'procedural_exception_to_test':m['counter_evidence_or_exception'],
        'material_norm':{'source_id':m['source_id'],'locator':m['locator'],'version_state':m['law_version_state']},
        'open_purpose_and_responsibility_questions':{
          'selection':'谁控制本次取卷、核对、复制、交付或排列；实际在何种权限下选择了什么；缺口是否稳定指向某一方的取证、抗辩或救济负担',
          'lawful_restriction':'核本项授权范围、限制与另卷依据、是否可由有权机关调取',
          'system_export':'对同批原件、导出及重编号记录逐项核对',
          'management_error':'核扫描、移送、质检与发现问题后的补救及同类缺陷',
          'responsibility':'逐人查实际职责与知悉、连续行为、双方具体行权后果及因果，并沿既有个人刑责、单位民责、组织责任独立判断'},
        'actual_legal_effect_or_liability_established':False}


DECISION_POLICY={'decision_owner':'USER','selected_branch_id':None,'user_judgment':None,
                 'no_model_selection_ranking_or_probability':True,
                 'user_choice_does_not_change_evidence_or_legal_elements':True,
                 'all_branches_are_conditional_not_findings':True}

def _branch_sources(c,row,day,operation):
    src=REGISTRY['sources'][row['material_norm']['source_id']]
    material={**row['material_norm'],'url':src['url'],'condition':'同一程序事项实际发生、材料对应和行为时规范适用；不以案号推定'}
    return [material]+_effective_sources(c,day,operation)

def _evidence_list(items):
    out=[]; seen=set()
    for x in items:
        a=x['source_anchor'];k=(x['kind'],a['doc_id'],a['start'],a['end'])
        if k in seen:continue
        seen.add(k)
        out.append({key:deepcopy(x.get(key)) for key in ('observation_id','kind','event_date','source_anchor',
                    'actor_id','canonical_action_binding','effect_side','direction','order_reference_document_id','order_relation')})
    return sorted(out,key=lambda x:(x['event_date'],x['source_anchor']['doc_id'],x['source_anchor']['start']))

def _branch_map(c,row,choice,duty,knowledge,available,effects,all_actor_obs):
    """Enumerate conditional directions and consequences, never adjudicate a branch."""
    obs=row['observations']; t=choice['event_date'] if choice else None
    def kinds(*ks):return [x for x in obs if x['kind'] in ks]
    restricted=kinds('LAWFUL_RESTRICTION'); export=kinds('SYSTEM_EXPORT'); error=kinds('MANAGEMENT_ERROR')
    scope=kinds('AUTH_SCOPE'); omission=kinds('DELIVERY_OMISSION'); order=kinds('ORDER_EXPECTED','ORDER_OBSERVED')
    reported_corrections=kinds('CORRECTION_REQUEST'); archive_absence=kinds('ARCHIVE_ABSENCE')
    actual=[choice] if choice else kinds('ACTUAL_SELECTION')
    temporal=duty+knowledge+available+actual
    nonprior_actor_context=[x for x in all_actor_obs if t and x['kind'] in ('DUTY','PRIOR_KNOWLEDGE','AVAILABLE_CHOICE') and x['event_date']>=t]
    opposing_reported_choices=[x for x in kinds('ACTUAL_SELECTION') if choice and x.get('canonical_action_binding') and
        x['canonical_action_binding']['action_id']!=choice['canonical_action_binding']['action_id']]
    actual_effects=effects if choice else kinds('DIRECTIONAL_EFFECT')
    by_direction={side:[x for x in actual_effects if x.get('direction')==side]
                  for side in ('FAVORS_CLAIMANT','FAVORS_COUNTERPARTY')}
    all_laws=_branch_sources(c,row,t,choice.get('operation') if choice else None)
    paths=choice['canonical_action_binding']['exact_path_ids_by_domain'] if choice and choice.get('canonical_action_binding') else {}
    common_unknown=[
      '核对应原档真实保管、形成和交付内容，复制件差异不等于法院原档灭失',
      '核双方实际行权、效果与该人该行为的因果，不把结果方向等同于目的',
      '法律时点、主体权限及法定例外分别核；全国归档排列全文及过渡仍待核']
    if not choice:common_unknown.append('实际决定、操作者及其既有原行为归属未明，不借用其他人责任路径')
    else:
        if not duty:common_unknown.append('同一行为人在本次选择前的具体职责或权限原件尚缺')
        if not knowledge:common_unknown.append('该行为人选择前知悉的证据尚缺；其余人员知悉及同日/事后知悉不得移用')
        if not available:common_unknown.append('该行为人当时实际可选择的处理方式原件尚缺')
    if not actual_effects:common_unknown.append('尚无对应本项及方向的后续权益影响报告')
    if not scope:common_unknown.append('材料纳入本次真实法定及授权范围的原文尚缺')
    if not omission:common_unknown.append('本次实际未交付的独立来源报告尚缺')
    if t and scope and not any(x['event_date']<=t for x in scope):common_unknown.append('授权范围报告仅在行为之后，行为时范围仍需核实')
    if t and omission and not any(x['event_date']>=t for x in omission):common_unknown.append('现有未交付报告早于本次选择，不能据此归因为本次行为')
    if order and not row['order_difference_reported']:common_unknown.append('现有顺序报告未形成同一参考件的相反顺序；应核具体原件')
    common_fact_anchors=deepcopy(row['original_directory_rows'])
    facts={'copy_comparison_state':row['copy_comparison_state'],'same_complete_reported_text':row['same_complete_reported_text'],
           'comparison_anchor':row['comparison_anchor'],'order_difference_reported':row['order_difference_reported'],
           'order_same_direction_reported':row['order_same_direction_reported'],'archive_absence_state':row['archive_absence_state'],
           'national_order_rule_state':row['national_order_rule_state'],
           'directory_rows':common_fact_anchors,'scope_and_delivery_source_anchors':row['scope_and_delivery_source_anchors'],
           'procedural_material_source_anchors':row['procedural_material_source_anchors']}
    branches=[]
    def add(code,title,premise,choice_paths,support,counter,additional_unknown,claimant,counterparty,domain_conditions,user_options,
            observable_counterfacts=()):
        evidence=_evidence_list(support); tension=_evidence_list(counter)
        branches.append({'branch_id':code,'title':title,'conditional_purpose_or_mechanism':premise,
          'historical_choice_paths_not_recommendations':choice_paths,
          'supporting_or_relevant_observations':evidence,
          'counterevidence_or_conflicting_observations':tension,
          'objective_counterfacts_or_boundaries':list(observable_counterfacts),
          'support_source_roots':sorted({x['source_anchor']['source_root'] for x in evidence}),
          'counter_source_roots':sorted({x['source_anchor']['source_root'] for x in tension}),
          'premises_and_unknowns_to_verify':common_unknown+additional_unknown,
          'possible_rights_effects_if_premises_hold':{
            'CLAIMANT':claimant+'；本项对应权利核查：'+row['claimant_rights_effect_to_test'],
            'COUNTERPARTY':counterparty+'；本项对应权利核查：'+row['counterparty_rights_effect_to_test']},
          'possible_responsibility_if_separate_elements_proved':{
            d:{'existing_path_ids':deepcopy(paths.get(d,[])),'conditional_effect':domain_conditions[d],
               'requires_separate_actual_actor_duty_act_causation_elements':True} for d in DOMAINS},
          'behavior_time_authority_candidates':deepcopy(all_laws),
          'possible_user_procedural_paths_not_executed':[{'condition':k,'option':v,'filed':False} for k,v in user_options],
          'decision':deepcopy(DECISION_POLICY)})
    directed_domains={
      'PERSONAL_CRIMINAL':'只有行为人、具体行为、主观要件、法定行为方式、情节和结果符合各罪构成才进入相应刑责审查；不能由受益方向直接认定犯罪',
      'UNIT_CIVIL':'另核义务主体、具有法律效力的单位行为、损害及因果、国家赔偿或其他适用责任的独立前提',
      'ORGANIZATIONAL':'分别核司法人员职责权限、故意违反审判职责或重大过失及对应后果、监督指导义务；行为时条例适用后由有权机关审查'}
    lawful_domains={
      'PERSONAL_CRIMINAL':'合法行使职权的条件与例外如实核对；刑责仍独立审查，不凭合法外观或单纯限制断定有无犯罪',
      'UNIT_CIVIL':'核限制的法律依据、范围、通知与可替代救济，独立审查单位行为及实际损害，不自动免责或归责',
      'ORGANIZATIONAL':'核真实限制权限及程序、解释与补救；若超越权限或违反规定再依具体人员分工与行为时责任规范审查'}
    error_domains={
      'PERSONAL_CRIMINAL':'技术或管理差错不等同故意；是否另涉特定过失犯罪仍须独立满足法定主体、行为、过错、结果等构成',
      'UNIT_CIVIL':'核相关单位自身义务及技术/管理环节因果、实际损失和适用责任前提',
      'ORGANIZATIONAL':'按工作人员、技术人员、审判指导和监督管理的职责分开；一般瑕疵、重大过失及严重后果、解释与补救分别核查'}
    review_choices=[('已定位可核对的本案材料及具体差异','申请同批原始目录、交付范围、完整材料及操作说明的核对、补充或更正'),
       ('案件程序允许且当事人客观不能自行取得','向有权审查机关申请调取、查验另卷或原件及有关操作记录'),
       ('具体人员职责、行为与过错/结果条件具备','选择依法提出司法责任或档案监督审查请求，保留反证；刑责、单位民责分别按实际构成与程序审查')]
    order_choices=[('同一参考件的顺序或编号差异可定位','申请核对完整原件排列、编号映射、适用的行为时归档规范和同批导出清单'),
       ('原始归档或移送记录由有权机关保管','申请依程序调验、补正或保全对应的原始记录'),
       ('具体行为及责任门槛已有来源证据','依法选择对应程序权利、组织责任及其他三轨独立审查入口')]
    conditional_order_unknown=['核同件原始编目及交付排序、排序时点、是否仅导出重编号；不能以全国规则全文未核而判法定顺序违规']
    if not row['order_difference_reported']:conditional_order_unknown.append('本项尚无同一参考件的相反顺序报告；仅保留条件路径，不把调换当既成事实')
    if row['same_complete_reported_text']:
        omission_boundary=[{'fact':'同卷同批原件与复制件报告文本完全一致且读页完整；本份材料缺失说法须与该反证对照','anchor':row['comparison_anchor']}]
    else:omission_boundary=[]
    order_boundary=[{'fact':'同一参考件有相同先后关系的报告；并存时与相反顺序报告逐项对照','observations':_evidence_list(order)}] if row['order_same_direction_reported'] else []
    # Display two party directions independently; even contradictory directions remain visible.
    for side,other,zh,claim_effect,counter_effect in [
        ('FAVORS_CLAIMANT','FAVORS_COUNTERPARTY','请求方方向','可能暂时减少请求方须面对的不利材料或程序审查，仍须核双方平等行权及请求方真实受损','可能使相对方无法完整了解、质证或反驳请求方材料'),
        ('FAVORS_COUNTERPARTY','FAVORS_CLAIMANT','相对方方向','可能使请求方无法核对、举证、质证、反驳或行使相应救济','可能暂时减少相对方被核对、抗辩或证明的负担，不能据此推定相对方参与')]:
        add('SELECTIVE_OMISSION_'+side,'选择性遗漏｜'+zh,
          '若确有本项依法应交付而未交付且同一行为人可以选择处理，并以特定方向影响行权，则存在利用材料可见性改变双方取证与证明条件的目的分支。',
          ['完整提供或依法明确限制的可选路径','在能够控制交付时选择排除本项的条件路径','后续不补交、补正或说明另核，并不假定任何路径实际发生'],
          temporal+scope+omission+by_direction[side],restricted+export+error+reported_corrections+by_direction[other]+nonprior_actor_context,
          ([] if by_direction[side] else ['尚未见该方向的对应后果原证，不排除分支也不补造事实'])+
          ([] if row['item_identity_source_candidate'] else ['具体材料身份仍需原件定位']),
          claim_effect,counter_effect,directed_domains,review_choices,omission_boundary)
        add('ORDER_OBSCURING_'+side,'顺序调换｜'+zh,
          '若具体顺序差异来自该人有意识的重新安排而非正常编目或技术导出，并指向该方向，则可能使关键时序或材料关系不易核对的目的分支。',
          ['按行为时合法规则排列或说明重编号','实际掌握排序权限时人为调换的条件路径','事后恢复对应关系或仍不恢复，分别核查'],
          temporal+order+by_direction[side],restricted+export+error+reported_corrections+by_direction[other]+nonprior_actor_context,
          conditional_order_unknown+([] if by_direction[side] else ['尚未见该方向的对应后果原证']),
          claim_effect+'；原件的发生前后顺序可能难以重建',counter_effect+'；可能影响对应时序反证的可查阅性',
          directed_domains,order_choices,order_boundary)
    add('ACCOUNTABILITY_OBSCURING','影响对办案或归档环节的审查',
      '若选择性缺项、排列变化或真实归档缺失指向难以追踪相关履职环节，则存在避免某行为、职责或流程被审查的目的分支；潜在受益人独立查证，并非必定为本案一方。',
      ['完整提供、解释、补正与保留留痕','有控制权限时不提供、调换或不记录的条件路径','事后申请更正、说明、反复差异的连续路径待核'],
      temporal+scope+omission+order+archive_absence+reported_corrections+actual_effects,
      restricted+export+error+nonprior_actor_context, ['核缺项或顺序是否真正阻断对某具体职责、权限、发生时点或程序合法性的复核；不能由岗位或机构推定保护对象'],
      '可能难以核实作出不利决定或交付行为的职责、原证与救济依据','也可能损害相对方知悉真实程序经过、抗辩及公平审理；谁获益尚待核',directed_domains,review_choices,omission_boundary+order_boundary)
    add('LAWFUL_RESTRICTION_OR_OTHER_VOLUME','依法限制、另卷保管或范围区别',
      '若该材料依法不在本次授权查阅范围，或须由有权机关另卷调阅，则实际交付范围小于法院保存范围可能源自法定权限、保密或其他合法限制。',
      ['依权限提供授权范围内材料','另卷或依法限制并说明具体依据','在允许时由有权机关另行调取或补正'],
      restricted+scope,omission+actual+actual_effects+archive_absence,
      ['核同件具体限制规范及日期、权限、书面说明、授权冲突和替代查阅机制；不以概括保密理由当然成立'],
      '可能无法直接阅到部分原件，但仍应核相应知情、举证和程序救济权','可能保护其依法应保密的资料；也须核双方平等质证与合法抗辩权',
      lawful_domains,[('限制理由及范围可依法询问','申请书面说明授权和限制具体依据，并核该材料是否可参照或由有权机关查验'),('符合法定调取或补正条件','依法申请法院调验或补充交付；不请求非法公开秘密内容')])
    add('SYSTEM_EXPORT_OR_RENUMBER','系统导出、分批、重编号或技术环节',
      '若交付差异发生在导出、扫描、分册、接口、格式转换或自动编目，实际缺项或排列变化可能属于技术机制，不必然反映办理人员的主观选择。',
      ['从原系统正常导出并核对文件','系统按权限、批次或编号生成复制件','核失败日志、重试、补交及原件对应映射'],
      export+order+reported_corrections,actual+scope+omission+archive_absence,
      ['核同批日志、任务号、配置、原件与复制件映射及校验结果，能否解释具体差异与连续方向'],
      '可能因技术错误暂时不能核查程序或证据；可依法申请补充复核','同样可能丢失相对方需要的材料或产生误解；技术修正可能恢复双方查阅',
      error_domains,[('导出或编号异常可定位','申请核对原卷与同批复制件、编号表、技术日志或重导结果'),('技术修正仍不能恢复具体权益','继续依实际资料审查程序救济及单位或组织责任条件')],
      omission_boundary+order_boundary)
    add('MANAGEMENT_ERROR_OR_OMISSION','管理疏失、操作差错或未履行检查职责',
      '若差异源于扫描、移送、归档、复核或交付环节的疏忽，则可能是履职质量而非已证特定目的；过错程度、连续同向性与实际选择仍需比较。',
      ['按职责检查、移送、归档或交付','误漏、误归档或未完成必要复核的条件路径','发现后纠正、报告、补救或不予纠正分别核查'],
      error+reported_corrections+omission+archive_absence,knowledge+available+actual+actual_effects+restricted+export,
      ['核工作分工、质量检查、随机缺陷分布、是否收到明确纠正申请及之后的措施、是否重大过失且产生对应严重后果'],
      '可能因疏失受到无法及时阅卷或举证等实质损害；核补救是否恢复权利','可能同样承担延误或误读风险，不能因暂时受益认定策划或参与',
      error_domains,[('实际差异及管理节点明确','申请逐件核对、补充交付、书面说明整改、保存现有记录'),('已见特定职责违反、过错及相应后果','选择依法提出监督或责任审查；区分一般瑕疵和重大过失等门槛')])
    add('MIXED_STAGES_DIFFERENT_ACTORS','多环节并存、不同主体分别承担条件责任',
      '若材料形成、归档、授权、导出、交付和裁判为不同人或不同系统的连续环节，合法限制、技术错误、管理疏失与实际选择也可能同时存在；不得把任何一人的知悉、目的或责任传给其他人。',
      ['分别定位原件形成、保管、授权、操作及交付者','逐人对照其各自职责、实际选择和时间线','核后续纠正、独立裁判或其他环节产生的结果'],
      actual+opposing_reported_choices+restricted+export+error+reported_corrections+archive_absence,
      nonprior_actor_context,['每一环节实际责任人、各自合法权限、明确因果、与其他主体的真实联系及相互独立的反证；同案、同机构或同结果不证明共同计划'],
      '可能因任一环节差异导致查阅或救济负担，须定位具体因果及可救济节点','相对方也可能在不同环节受限或暂时获益；须逐人查证、不能集体推定',
      directed_domains,[('多个环节各有来源证据','分别申请核对每个环节的权限、原件、记录、实际操作者和交付对应关系'),('存在独立的责任或权利条件','分别提出可依法选择的程序、个人、单位及组织责任审查路径，不绑定其他人的责任')],
      omission_boundary+order_boundary+[{'fact':'本项已绑定的不同主体数量，只表示原证涉及人数，不表示各环节共同或独立计划','actor_ids':sorted({x['actor_id'] for x in obs if x['actor_id']})}])
    return {'objective_context':facts,'branches':sorted(branches,key=lambda x:x['branch_id']),
            'display_order_is_index_not_rank':True,'decision':deepcopy(DECISION_POLICY)}

def _hypothesis(c,row,actor):
    obs=row['observations']; own=[x for x in obs if x['actor_id']==actor]
    def events(k):return [x for x in own if x['kind']==k and x.get('canonical_action_binding')]
    choices=events('ACTUAL_SELECTION'); conclusions=[]
    for choice in choices:
        t=choice['event_date']
        def prior(k):return [x for x in events(k) if x['event_date']<t]
        duty=prior('DUTY'); knowledge=prior('PRIOR_KNOWLEDGE'); available=prior('AVAILABLE_CHOICE')
        effects=[x for x in obs if x['kind']=='DIRECTIONAL_EFFECT' and x['event_date']>t and x.get('direction') in ('FAVORS_CLAIMANT','FAVORS_COUNTERPARTY')]
        distinct_roots=sorted({x['source_anchor']['source_root'] for x in duty+knowledge+available+[choice]+effects})
        effect_sides=sorted({x['direction'] for x in effects})
        branch_map=_branch_map(c,row,choice,duty,knowledge,available,effects,own)
        conclusions.append({'actor_id':actor,'selection_action':choice['canonical_action_binding'],'choice_date':t,
          'knowledge_before_choice':knowledge,'duty_before_choice':duty,'available_choice_before_action':available,
          'same_day_or_later_actor_knowledge': [x for x in events('PRIOR_KNOWLEDGE') if x['event_date']>=t],
          'actual_selection':choice,'later_reported_effects':effects,'effect_side_candidates':effect_sides,
          'causal_link_to_specific_effect_not_established':True,
          'correction_requests':events('CORRECTION_REQUEST'),
          'purpose_branch_map':branch_map,'independent_support_roots':distinct_roots,
          'all_domains_parallel':{d:{'existing_path_ids':choice['canonical_action_binding']['exact_path_ids_by_domain'].get(d,[]),
            'review':'核该行为人的对应构成、单位/组织独立归责与因果；不因其他轨道结论成立或缺失自动推定',
            'no_legal_finding_issued_by_this_layer':True} for d in DOMAINS},
          'behavior_time_authority_candidates':_effective_sources(c,t,choice.get('operation')),
          'no_legal_intent_finding_issued_by_this_layer':True,'benefit_or_burden_direction_not_identity_proof':True})
    return conclusions

def review(case,archive,result):
    docs={str(d['doc_id']):d for d in case.get('documents',[]) if isinstance(d,dict) and d.get('doc_id')}
    actors=_actor_names(result); rejected=[]; out=[]
    for c in archive['by_case']:
        cid=c['case_id']; volumes={v['volume_id']:v for v in c['volume_reviews']}
        items={m['item_code']:m for m in c['current_stage_material_review']}
        if not volumes:continue
        keys={}; comparisons={}
        for v in volumes.values():
            for m in items.values():
                if m['material_status'] not in GAPS:continue
                # Broad missing-item clues survive even without a missing directory row; never assigned to a person by default.
                directory=[x for x in m['directory_matches'] if x['volume_id']==v['volume_id']]
                for did in [x['document_id'] for x in directory] or [m['item_code']]:
                    keys[(v['volume_id'],'',m['item_code'],did)]=[]
        def identify(r):
            v=str(r.get('volume_id') or ''); b=str(r.get('batch_id') or '');i=str(r.get('item_code') or '');d=str(r.get('document_id') or '')
            if norm(r.get('case_id'))!=cid or v not in volumes or i not in items or b not in volumes[v]['batch_ids'] or not d:return None
            return v,b,i,d
        for comp in rows(case.get('dossier_copy_comparisons')):
            k=identify(comp)
            if not k:continue
            if k in comparisons:
                rejected.append({'case_id':cid,'volume_id':k[0],'batch_id':k[1],'item_code':k[2],'document_id':k[3],'reason':'DUPLICATE_COMPARISON_REQUIRES_REVIEW'})
                comparisons[k]={}
            else:comparisons[k]=comp
            keys.setdefault(k,[])
        for r in rows(case.get('dossier_responsibility_observations')):
            k=identify(r); kind=r.get('kind')
            if norm(r.get('case_id'))!=cid:continue
            if not k or kind not in CUES:
                rejected.append({'case_id':cid,'observation_id':r.get('observation_id'),'reason':'EXACT_BATCH_VOLUME_ITEM_OR_OBSERVATION_KIND_PENDING'});continue
            keys.setdefault(k,[])
            if kind in ('ORDER_EXPECTED','ORDER_OBSERVED') and not str(r.get('reference_document_id') or ''):
                rejected.append({'case_id':cid,'observation_id':r.get('observation_id'),'reason':'ORDER_REFERENT_PENDING'});continue
            tokens=(k[0],k[1],k[3])+((str(r['reference_document_id']),) if kind in ('ORDER_EXPECTED','ORDER_OBSERVED') else ())
            source=_review_source(docs,cid,r,kind,tokens)
            if not source:
                rejected.append({'case_id':cid,'observation_id':r.get('observation_id'),'reason':'CASE_SCOPE_DATE_OR_ORIGINAL_SPAN_PENDING'});continue
            a,day=source
            linked=_action_link(case,result,cid,r,a,day,actors) if kind in ACTOR_KINDS else None
            side=r.get('effect_side')
            side_tokens={'CLAIMANT':('请求方','申请方','赔偿请求人'),
                         'COUNTERPARTY':('相对方','对方','被申请方','赔偿义务机关')}
            if kind!='DIRECTIONAL_EFFECT' or side not in side_tokens or not contains(a['exact'],side_tokens[side]):
                side=None
            benefit=contains(a['exact'],('减轻证明负担','逃避审查','规避核查'))
            burden=contains(a['exact'],('无法质证','无法举证','无法核对','未能反驳','丧失期限','无法申请救济'))
            direction=None
            if side and benefit!=burden:
                direction=('FAVORS_CLAIMANT' if (side=='CLAIMANT')==benefit else 'FAVORS_COUNTERPARTY')
            relation=r.get('order_relation')
            order_terms={'BEFORE':('之前','以前','先于'),'AFTER':('之后','以后','后于')}
            if kind.startswith('ORDER_') and (relation not in order_terms or not contains(a['exact'],order_terms[relation])):
                rejected.append({'case_id':cid,'observation_id':r.get('observation_id'),'reason':'ORDER_RELATION_PENDING'});continue
            item={'observation_id':r.get('observation_id'),'kind':kind,'event_date':day,'source_anchor':a,
                'actor_id':linked['actor_id'] if linked else None,'canonical_action_binding':linked,
                'operation':r.get('operation') if r.get('operation') in ('ONLINE','PHYSICAL') else None,
                'effect_side':side,'direction':direction,
                'reported_benefit_or_burden_text':a['exact'] if kind=='DIRECTIONAL_EFFECT' else None,
                'order_reference_document_id':r.get('reference_document_id') if kind.startswith('ORDER_') else None,
                'order_relation':relation if kind.startswith('ORDER_') else None,
                'source_report_not_independent_legal_finding':True}
            if kind in ACTOR_KINDS and not linked and kind not in ALTERNATIVES:
                # Retain unbound evidence as a clue; it cannot support an actor-specific inference.
                item['actor_attribution_pending']=True
            if not any((x['kind'],x['source_anchor'],x['actor_id'])==(item['kind'],a,item['actor_id']) for x in keys[k]):keys[k].append(item)
        findings=[]; hypotheses=[]; unbound=[]; related_action_reviews=[]
        for (v,b,i,d),ob in sorted(keys.items()):
            if not b and any(x[0]==v and x[2:]==(i,d) and x[1] for x in keys):continue
            # Preserve matching, conflicting and incomplete order reports; only matched referents can establish a reported difference.
            row=_candidate(c,volumes[v],items[i],d,b,docs,comparisons.get((v,b,i,d),{}),ob)
            findings.append(row)
            bound_hypotheses=[]
            for actor in sorted({x['actor_id'] for x in ob if x['actor_id']}):
                for h in _hypothesis(c,row,actor):
                    h.update({'volume_id':v,'batch_id':b,'item_code':i,'document_id':d})
                    hypotheses.append(h);bound_hypotheses.append(h)
            related_action_reviews.extend({'case_id':cid,'volume_id':v,'batch_id':b,'item_code':i,'document_id':d,
               'observation':deepcopy(x),'existing_action_binding':deepcopy(x['canonical_action_binding']),
               'role_in_timeline_not_automatic_choice_or_intent':True}
              for x in ob if x.get('canonical_action_binding'))
            if not bound_hypotheses or any(x['kind']=='ACTUAL_SELECTION' and not x.get('canonical_action_binding') for x in ob):
                unbound.append({'volume_id':v,'batch_id':b,'item_code':i,'document_id':d,'actor_id':None,'selection_action':None,
                  'purpose_branch_map':_branch_map(c,row,None,[],[],[],[],[]),'no_actor_or_responsibility_path_invented':True})
        # Record factual co-occurrence, regardless of competing explanations or missing prior knowledge.
        # Conflicting reported directions may each appear; do not rank the purposes.
        groups=defaultdict(list)
        for h in hypotheses:
            for side in h['effect_side_candidates']:
                groups[(h['actor_id'],side)].append(h)
        patterns=[]
        for (actor,side), hs in sorted(groups.items()):
            roots={h['actual_selection']['source_anchor']['source_root'] for h in hs}
            days={h['choice_date'] for h in hs}
            ids={h['selection_action']['action_id'] for h in hs}
            targets={(h['volume_id'],h['batch_id'],h['item_code'],h['document_id']) for h in hs}
            if min(len(ids),len(targets))<2:continue
            patterns.append({'actor_id':actor,'same_direction_effect_side_candidates':[side],
              'selection_actions':[h['selection_action'] for h in sorted(hs,key=lambda x:x['choice_date'])],
              'distinct_source_roots':sorted(roots),'different_reported_days':sorted(days),
              'multiple_reported_source_roots':len(roots)>1,'same_day_order_unresolved':len(days)<len(ids),
              'observation':'DISTINCT_SELECTIONS_SAME_REPORTED_EFFECT_DIRECTION',
              'counterevidence_and_other_branches_remain_visible':True,
              'test_against':'不同方向材料的样本、时间与操作者记录、同一系统缺陷、真实授权/保密依据、补发、更正和其他因果',
              'intent_or_shared_plan_proved':False,'decision':deepcopy(DECISION_POLICY)})
        out.append({'case_id':cid,'type_code':c['type_code'],'discrepancy_reviews':findings,'actor_purpose_hypotheses':hypotheses,
           'unattributed_purpose_hypotheses':unbound,'actor_related_action_reviews':related_action_reviews,
           'continuous_directional_patterns':patterns,'unbound_gap_review_remains_open':True,
           'purpose_user_selection_contract':deepcopy(DECISION_POLICY),
           'responsibility_and_purpose_are_not_intake_findings':True})
    return {'by_case':out,'rejected_observations':rejected,'national_directory_status':archive['national_directory_status'],
          'purpose_user_selection_contract':deepcopy(DECISION_POLICY),
          'existing_single_action_ledger_only':True,'no_new_actions_or_responsibility_paths':True,
          'no_legal_intent_liability_or_actual_archive_absence_proven_by_this_layer':True}

def terminal(review):
    return {'full_review_field':'dossier_responsibility_review','by_case':deepcopy(review['by_case']),
       'national_directory_status':review['national_directory_status'],
       'rejected_observations':deepcopy(review['rejected_observations']),
       'purpose_user_selection_contract':deepcopy(DECISION_POLICY),
       'existing_single_action_ledger_only':True,'no_new_actions_or_responsibility_paths':True,
       'no_legal_intent_liability_or_actual_archive_absence_proven_by_this_layer':True}


# Prospective, scope-bound feedback state; never written into the original action
# ledger. Unknown authority/access remain alternative assignments, not findings.
_DYNAMIC_PROVIDERS=('REQUESTER','HANDLER','COUNTERPARTY_JOINT')

def dynamic_models(result):
    import hashlib,json
    review=result.get('dossier_responsibility_review') or {}
    participants=(result.get('all_participant_actor_root') or {}).get('participants',[])
    models=[]
    def anchors(value):
        if isinstance(value,dict):
            if value.get('doc_id') and value.get('source_root') and 'start' in value and 'end' in value:
                yield value
            for item in value.values():yield from anchors(item)
        elif isinstance(value,list):
            for item in value:yield from anchors(item)
    for c in review.get('by_case',[]):
        case_id=c['case_id']
        for row in c.get('discrepancy_reviews',[]):
            scope={k:row[k] for k in ('case_id','volume_id','batch_id','item_code','document_id')}
            refs=list(anchors(row))
            evidence=sorted({a['doc_id'] for a in refs})
            roots=sorted({a['source_root'] for a in refs})
            obs=row.get('observations',[])
            bindings=[o['canonical_action_binding'] for o in obs if o.get('canonical_action_binding')]
            handlers=sorted({o['actor_id'] for o in obs if o.get('actor_id') and o.get('canonical_action_binding') and o['kind'] in ('DUTY','ACTUAL_SELECTION','AVAILABLE_CHOICE')})
            # Do not attribute an unbound potential response to a previously bound handler.
            if not handlers or any(o['kind']=='ACTUAL_SELECTION' and not o.get('canonical_action_binding') for o in obs):
                handlers.append(None)
            def party(roles):
                found={}
                for p in participants:
                    for r in p.get('case_roles',[]):
                        if norm(r.get('case_id'))==case_id and r.get('source_ref') in evidence and r.get('role') in roles:
                            found.setdefault(p['actor_id'],set()).add(r['source_ref'])
                return (next(iter(found)),sorted(next(iter(found.values())))) if len(found)==1 else (None,[])
            requester,requester_refs=party({'原告','申请人','赔偿请求人','请求人','申请方','请求方','上诉人'})
            counter,counter_refs=party({'被告','被申请人','赔偿义务机关','相对方','被上诉人'})
            # A same-scope correction request with exact original action binding
            # identifies a requester for THIS review, not a procedural merits finding.
            requests=[o for o in obs if o['kind']=='CORRECTION_REQUEST' and o.get('canonical_action_binding')]
            request_actors={o['actor_id'] for o in requests}
            if len(request_actors)==1 and (requester is None or requester in request_actors):
                requester=next(iter(request_actors));requester_refs=sorted(set(requester_refs)|{o['source_anchor']['doc_id'] for o in requests})
            elif len(request_actors)>1 or (request_actors and requester not in request_actors):
                requester,requester_refs=None,[]
            if requester is not None and requester==counter:requester,counter,requester_refs,counter_refs=None,None,[],[]
            source_observations=[{'observation_id':o['observation_id'],'kind':o['kind'],'event_date':o['event_date'],
                'actor_id':o['actor_id'],'source_anchor':{k:o['source_anchor'][k] for k in
                  ('doc_id','source_root','start','end','exact','text_sha256') if k in o['source_anchor']},
                'canonical_action_binding':o.get('canonical_action_binding')} for o in obs]
            restriction_refs=sorted({o['source_anchor']['doc_id'] for o in obs if o['kind'] in ('AUTH_SCOPE','LAWFUL_RESTRICTION')})
            conflicting_scope=row['copy_comparison_state']=='SCOPE_AND_RESTRICTION_REPORTS_CONFLICT'
            for handler in handlers:
                own=[b for b in bindings if handler is not None and b['actor_id']==handler]
                hr=sorted({b['source_ref'] for b in own})
                def dim(id,label,initial,actor=None,source_refs=None,epistemic='PROSPECTIVE_TASK_STATE_NOT_OCCURRED'):
                    return {'id':id,'label':label,'actor_ref':actor,'initial':initial,
                            'source_refs':source_refs if source_refs is not None else evidence,
                            'epistemic_state':epistemic}
                dimensions=[
                    dim('REQUEST_OPEN','本轮核查申请任务', [0,1] if requests else [0],requester,requester_refs,
                        'SOURCE_ANCHORED_REQUEST_REPORTED_CURRENT_OPEN_STATUS_PENDING' if requests else
                        'PROSPECTIVE_NEW_REQUEST_TASK_NOT_OCCURRED'),
                    dim('MATERIAL_RESPONSE','本轮有可核对材料回复（假设）',[0],handler),
                    dim('REASON_RESPONSE','本轮有书面说明回复（假设）',[0],handler),
                    dim('BOTH_ACCESS','双方分别有合法核查范围与适当访问方式',[0,1],None,[], 'UNKNOWN_INDEPENDENT_CONDITION_NOT_ESTABLISHED_BY_ONE_COPY'),
                    dim('RESTRICTION_LAWFUL','具体限制的主体权限、行为时法源和范围均经核实',[0,1],handler,restriction_refs, 'CONFLICTING_SCOPE_REPORTS_BOTH_ASSIGNMENTS_RETAINED' if conflicting_scope else 'UNKNOWN_LAWFUL_RESTRICTION_CONDITION'),
                    dim('MATERIAL_AVAILABLE','经手者有权且实际上能够依法提供本项材料',[0,1],handler,hr,'UNKNOWN_CAPACITY_AND_AUTHORITY_CONDITION'),
                    dim('REQUESTER_REVIEWED','申请方本轮实物核查任务完成（假设）',[0],requester),
                    dim('COUNTER_REVIEWED','相对方本轮实物核查任务完成（假设）',[0],counter),
                    dim('ROUND_CLOSED','双方本轮材料核查或各自保留意见的任务窗口已结束（假设）',[0]),
                    # Append, never renumber the original nine assignment bits. A written
                    # reason is not interchangeable with a hypothetical restrictive response.
                    dim('REASON_RESTRICTION','本轮书面回复采用限制/另卷原因类别（假设；非已认定合法）',[0],handler,restriction_refs,
                        'PROSPECTIVE_RESPONSE_CAUSE_NOT_OBSERVED_OR_LEGALLY_VERIFIED'),
                ]
                providers={
                    'REQUESTER':{'reads':['REQUEST_OPEN','MATERIAL_RESPONSE','REASON_RESPONSE','BOTH_ACCESS','REQUESTER_REVIEWED','ROUND_CLOSED','REASON_RESTRICTION'],'depends_on':[]},
                    'HANDLER':{'reads':['REQUEST_OPEN','MATERIAL_RESPONSE','REASON_RESPONSE','RESTRICTION_LAWFUL','MATERIAL_AVAILABLE','ROUND_CLOSED','REASON_RESTRICTION'],'depends_on':['REQUESTER']},
                    'COUNTERPARTY_JOINT':{'reads':['REQUEST_OPEN','MATERIAL_RESPONSE','REASON_RESPONSE','BOTH_ACCESS','REQUESTER_REVIEWED','COUNTER_REVIEWED','ROUND_CLOSED','REASON_RESTRICTION'],'depends_on':['HANDLER','REQUESTER']},
                }
                key=json.dumps([scope,handler],ensure_ascii=False,sort_keys=True,separators=(',',':'))
                models.append({'model_id':'DOSSIER-FEEDBACK-'+hashlib.sha256(key.encode()).hexdigest()[:24],
                    'scope':scope,'evidence_refs':evidence,'source_roots':roots,
                    'original_action_ids':sorted({b['action_id'] for b in own}),
                    'original_path_ids':sorted({path for b in own for ids in b['exact_path_ids_by_domain'].values() for path in ids}),
                    'requester_context_action_ids':sorted({o['canonical_action_binding']['action_id'] for o in requests if o['actor_id']==requester}),
                    'source_observations':source_observations,
                    'actors':{'REQUESTER':requester,'HANDLER':handler,'COUNTERPARTY_JOINT':counter},
                    'actor_source_refs':{'REQUESTER':requester_refs,'HANDLER':hr,'COUNTERPARTY_JOINT':counter_refs},
                    'dimensions':dimensions,'providers':providers,
                    'history_sensitive_dimension_ids':['REASON_RESPONSE','REASON_RESTRICTION'],
                    'material_norm':deepcopy(row['material_norm']),
                    'behavior_time_authority_candidates':_branch_sources(c,row,None,None),
                    'source_review_state':row['copy_comparison_state'],
                    'scope_is_exact_batch':bool(scope['batch_id']),
                    'decision_owner':'USER','no_actual_external_actions':True,
                    'model_limit':'仅核查申请、假设回应、双方各自核验及再次核查的任务窗口；未知主体不归责，具体提交资格、答复期限、主管机关、权限与诉讼救济仍须确证。'})
    return models


def dynamic_calculate(model, provider_name, values, dependency_outputs):
    """Calculate enabled conditional task options from the exact supplied state.
    Upstream outputs are recomputed, not treated as completed historical actions.
    """
    if provider_name not in _DYNAMIC_PROVIDERS:
        return {'options':[],'effects':[],'unsupported':['UNKNOWN_PROVIDER']}
    required=set(model['providers'][provider_name]['reads'])
    if any(k not in values or type(values[k]) is not int or values[k] not in (0,1) for k in required):
        return {'options':[],'effects':[],'unsupported':['INCOMPLETE_BINARY_STATE']}
    options=[]
    actor=model['actors'].get(provider_name)
    def add(code,conditions,changes,description,actor_ref=actor,role=provider_name):
        if not all(values.get(k)==v for k,v in conditions.items()):return
        options.append({'option_id':code,'actor_ref':actor_ref,'procedural_role':role,
            'conditions':conditions,'changes':changes,'description':description,
            'no_external_action':True,'decision_owner':'USER',
            'no_legal_right_removed':True,'source_refs':model['evidence_refs']})
    def upstream(name):
        out=dependency_outputs.get(name)
        return (isinstance(out,dict) and not out.get('unsupported') and
                out.get('round_state')=={k:values[k] for k in ('REQUEST_OPEN','ROUND_CLOSED')})
    if provider_name=='REQUESTER':
        add('REQUEST_CLARIFICATION',{'REQUEST_OPEN':0,'ROUND_CLOSED':0},{'REQUEST_OPEN':1},
            '条件路径：确定范围后申请核对原目录、授权、交付差异与编号；未实际提交。')
        add('REQUESTER_INSPECT',{'REQUEST_OPEN':1,'MATERIAL_RESPONSE':1,'REQUESTER_REVIEWED':0,'ROUND_CLOSED':0},
            {'REQUESTER_REVIEWED':1},'条件路径：依法取得材料后核对来源、页码、原副本和上下文，并保留意见。')
        reason_state={'REQUEST_OPEN':1,'MATERIAL_RESPONSE':0,'REASON_RESPONSE':1,'ROUND_CLOSED':0}
        add('REQUESTER_REQUEST_REASON',{**reason_state,'REASON_RESTRICTION':0},
            {'REASON_RESPONSE':0,'REASON_RESTRICTION':0},'条件路径：普通书面说明未能消除疑问时，要求补充具体保管状态、交付范围、目录或编号差异并提供核对依据。')
        add('REQUESTER_REQUEST_RESTRICTION_BASIS',{**reason_state,'REASON_RESTRICTION':1},
            {'REASON_RESPONSE':0,'REASON_RESTRICTION':0},'条件路径：单独核实限制/另卷的具体授权、行为时有效法源、限制范围及例外、可依法替代的核查方式；不预认限制合法，恢复本轮待回复任务不表示材料自动开放。')
        add('REQUESTER_REOPEN',{'ROUND_CLOSED':1},
            {'ROUND_CLOSED':0,'REQUEST_OPEN':1,'MATERIAL_RESPONSE':0,'REASON_RESPONSE':0,'REQUESTER_REVIEWED':0,'COUNTER_REVIEWED':0,'REASON_RESTRICTION':0},
            '条件路径：出现新材料或仍有具体差异后开启下一轮独立核查；不撤销既有证据。')
    elif provider_name=='HANDLER':
        if not upstream('REQUESTER'):
            return {'options':[],'effects':[],'unsupported':['REQUESTER_OUTPUT_PENDING']}
        open_state={'REQUEST_OPEN':1,'ROUND_CLOSED':0,'MATERIAL_RESPONSE':0,'REASON_RESPONSE':0,'REASON_RESTRICTION':0}
        add('HANDLER_SUPPLEMENT',{**open_state,'MATERIAL_AVAILABLE':1},{'MATERIAL_RESPONSE':1},
            '假设经手人确有权限且原件可提供，依法补交或更正重导。')
        add('HANDLER_EXPLAIN',open_state,{'REASON_RESPONSE':1,'REASON_RESTRICTION':0},
            '条件路径：答复具体范围、编号或实际保管状态，不认定归档缺失。')
        add('HANDLER_RESTRICT',{**open_state,'RESTRICTION_LAWFUL':1},{'REASON_RESPONSE':1,'REASON_RESTRICTION':1},
            '假设具体限制权源、范围及例外均核实，依法说明限制或另卷及合法替代途径。')
        add('HANDLER_PENDING',open_state,{},'假设尚待核实/本轮未回复；不等于拒绝，也不推定责任。')
    else:
        if not upstream('REQUESTER') or not upstream('HANDLER'):
            return {'options':[],'effects':[],'unsupported':['UPSTREAM_OUTPUT_PENDING']}
        both={'REQUEST_OPEN':1,'MATERIAL_RESPONSE':1,'BOTH_ACCESS':1,'ROUND_CLOSED':0}
        add('COUNTERPARTY_INSPECT',{**both,'COUNTER_REVIEWED':0},{'COUNTER_REVIEWED':1},
            '假设相对方也依法独立获准核查，核对所涉材料并保留意见。')
        add('BOTH_INSPECT',{**both,'REQUESTER_REVIEWED':0,'COUNTER_REVIEWED':0},{'REQUESTER_REVIEWED':1,'COUNTER_REVIEWED':1},
            '条件路径：双方可分别核查同一来源并各自保留意见；不是任何一方放弃质证。',None,'BOTH_PARTIES')
        add('BOTH_FINISH',{**both,'REQUESTER_REVIEWED':1,'COUNTER_REVIEWED':1},{'ROUND_CLOSED':1,'REQUEST_OPEN':0},
            '条件路径：双方本轮核查任务已完成，可保留意见；法定权利不因此消灭。',None,'BOTH_PARTIES')
        add('COUNTERPARTY_ACCESS_PENDING',{'REQUEST_OPEN':1,'MATERIAL_RESPONSE':1,'BOTH_ACCESS':0,'ROUND_CLOSED':0},{},
            '相对方的独立核查权限或方式仍未证实；保留进一步依法核查的可能。')
        reason_state={'REQUEST_OPEN':1,'REASON_RESPONSE':1,'ROUND_CLOSED':0}
        add('BOTH_REASON_REVIEW',{**reason_state,'REASON_RESTRICTION':0},{},
            '条件路径：分别核对普通说明所涉目录、实际保管状态、交付清单及编号；保留不同意见。',None,'BOTH_PARTIES')
        add('BOTH_RESTRICTION_BASIS_REVIEW',{**reason_state,'REASON_RESTRICTION':1},{},
            '条件路径：分别核对具体限制权源、行为时法律版本及例外、另卷范围和合法替代核查途径；所需法源及许可待确证，不将未知独立查阅权或未回复等同于权利消灭。',None,'BOTH_PARTIES')
    effects=[{'option_id':o['option_id'],'actor_ref':o['actor_ref'],'procedural_role':o['procedural_role'],
              'conditional_task_window_available':True,'not_a_legal_right_finding':True,
              'conditions':deepcopy(o['conditions']),'changes':deepcopy(o['changes'])} for o in options]
    return {'options':options,'effects':effects,'unsupported':[],
            'round_state':{k:values[k] for k in ('REQUEST_OPEN','ROUND_CLOSED')},
            'all_paths_hypothetical':True,'no_external_action':True,'decision_owner':'USER'}
