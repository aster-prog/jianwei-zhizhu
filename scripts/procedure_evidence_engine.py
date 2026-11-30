"""Evidence router provider: actor-first, case-specific procedure, burden and proof threshold.

Evidence review candidates, not findings, judicial rulings or invented legal exemptions.
"""
from __future__ import annotations
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]
REGISTRY=ROOT/'rules/procedure_evidence_registry.json'
PROCEDURES=('CIVIL','CRIMINAL','ADMINISTRATIVE','ENFORCEMENT','STATE_COMPENSATION','SUPERVISION')

def _li(x):return x if isinstance(x,list) else [x] if x else []

def _route(obj):
    raw=' '.join(str(obj.get(k) or '') for k in ('procedure_category','procedural_type','case_type','case_kind','docket_type','forum_type','case_id'))
    t=raw.lower()
    # Specialty tracks before parent litigation: 民事执行 / 刑事赔偿 etc.
    if any(x in t for x in ('国家赔偿','司法赔偿','行政赔偿','法赔','委赔','compensation')):return 'STATE_COMPENSATION'
    if any(x in t for x in ('执行','执异','执复','执恢','enforce')):return 'ENFORCEMENT'
    if any(x in t for x in ('行政诉讼','行政案件','行政一审','行政二审','行初','行终','administrative')):return 'ADMINISTRATIVE'
    if any(x in t for x in ('刑事','刑初','刑终','criminal','刑事控告')):return 'CRIMINAL'
    if any(x in t for x in ('民事','民初','民终','civil','合同纠纷','侵权纠纷')):return 'CIVIL'
    if any(x in t for x in ('监督','检察建议','举报','监察','supervision')):return 'SUPERVISION'
    return None

def _case_profiles(case,members):
    parent=_route(case)
    rows={};questions=[]
    for x in members:
        if not isinstance(x,dict):continue
        cid=str(x.get('case_id') or '')
        if not cid:continue
        typ=_route(x) or (_route({'case_id':cid})) or parent
        if not typ:questions.append({'case_id':cid,'missing':'CASE_PROCEDURE_TYPE','request':'核验立案登记、案由、案号与审理程序，依法识别适用程序及举证责任'})
        rows[cid]={'case_id':cid,'procedure':typ or 'UNCLASSIFIED','stage':x.get('case_stage') or x.get('procedural_status') or case.get('case_stage') or 'NOT_SPECIFIED','origin':'CASE_SPECIFIC' if _route(x) else 'DOCKET_OR_PARENT_INFERENCE_VERIFY','legal_version_verified':False}
    if not rows:
        rows['UNKNOWN_CASE']={'case_id':'UNKNOWN_CASE','procedure':parent or 'UNCLASSIFIED','stage':case.get('case_stage') or 'NOT_SPECIFIED','origin':'PARENT_CASE_OR_UNVERIFIED','legal_version_verified':False}
        if not parent:questions.append({'case_id':'UNKNOWN_CASE','missing':'CASE_PROCEDURE_TYPE','request':'核验实际司法程序后选用专属证据规则'})
    return rows,questions,parent

def _issue_classification(act,procedure):
    text=' '.join(str(act.get(k) or '') for k in ('behavior','selected_option','role_context','actual_effect','fact_to_prove','evidence_intended_use','fact_category'))
    if procedure=='CIVIL':
        if any(s in text for s in ('欺诈','恶意串通','胁迫','fraud','collusion')):return 'FRAUD_COLLUSION'
        if any(s in text for s in ('保全','回避','延期','财产冻结','interim')):return 'INTERIM_PROCEDURAL'
    if procedure=='CRIMINAL':
        if any(s in text for s in ('非法证据','刑讯','illegal_evidence')):return 'EXCLUSION'
        if any(s in text for s in ('控告','举报','线索','涉嫌','report','accusation')):return 'CRIME_LEAD'
        if not any(s in text for s in ('定罪','有罪','判处','公诉','自诉','犯罪构成','guilt','conviction')):return 'PROCEDURAL_RIGHT'
    if procedure=='ADMINISTRATIVE':
        if any(s in text for s in ('行政申请','行政不作为','行政损害','起诉条件','原告证明')):return 'PLAINTIFF_SPECIAL_FACTS'
    if procedure=='ENFORCEMENT':
        if any(s in text for s in ('异议之诉','案外人','执行异议之诉')):return 'EXECUTION_LAWSUIT'
    if procedure=='STATE_COMPENSATION':
        if any(s in text for s in ('羁押死亡','羁押失能','因果关系','detention')):return 'CAUSATION_EXCEPTION'
    if procedure=='SUPERVISION':return 'LEAD'
    return {'CIVIL':'GENERAL','CRIMINAL':'GUILT','ADMINISTRATIVE':'ACT_LEGALITY','ENFORCEMENT':'EXECUTION_OBJECTION','STATE_COMPENSATION':'ILLEGALITY_AND_DAMAGE'}.get(procedure,'UNCLASSIFIED')

def _burden(procedure,act,category,primary,law):
    if procedure=='CIVIL':
        return {'bearer':'ASSERTING_PARTY_FOR_ITS_OWN_ULTIMATE_FACTS','must_prove':'按诉请、抗辩、实体法律构成与举证倒置条款逐一分配', 'special':category in ('FRAUD_COLLUSION','INTERIM_PROCEDURAL')}
    if procedure=='CRIMINAL':
        return {'bearer':'PUBLIC_PROSECUTOR_FOR_PUBLIC_PROSECUTION_GUILT; PRIVATE_PROSECUTOR_FOR_PRIVATE_GUILT','must_prove':'控告线索提交不得套用定罪证明责任；侦检负依法全面取证义务；被告人不负自证有罪责任','special':category!='GUILT'}
    if procedure=='ADMINISTRATIVE':
        return {'bearer':'DEFENDANT_ADMIN_AGENCY_FOR_CHALLENGED_ACT','must_prove':'被诉行为的事实证据及规范依据；原告特定申请或损害事实依条文另核','special':True}
    if procedure=='ADMINISTRATIVE':
        if any(s in text for s in ('行政申请','行政不作为','行政损害','起诉条件','原告证明')):return 'PLAINTIFF_SPECIAL_FACTS'
    if procedure=='ENFORCEMENT':
        return {'bearer':'BY_OBJECTION_KIND_SUBSTANTIVE_RIGHT_AND_ACTOR','must_prove':'区分执行行为异议/复议、案外人异议/异议之诉及执行监督；不得统一推给申请人','special':True}
    if procedure=='STATE_COMPENSATION':
        return {'bearer':'CLAIM_SPECIFIC_PLUS_COMPENSATION_OBLIGOR_FOR_OFFICIAL_ACT_LEGALITY','must_prove':'赔偿双方各证其主张，赔偿义务机关证明职权行为合法，法定羁押因果例外另核','special':True}
    return {'bearer':'CLUE_PROVIDER_AND_LEGALLY_COMPETENT_REVIEWING_AUTHORITY_DISTINCT','must_prove':'线索提出与职务违法犯罪成立分层，不将终局裁判证明标准施加给申请人','special':True}

# Two separate gates: the private actor's right to REQUEST a process, and the
# public organ's lawful authority and standards for a binding disposition.
# Accepting a report, filing a case and finally finding guilt are NOT synonyms.
def _thresholds(procedure, registry):
    x=registry['dual_thresholds'].get(procedure,registry['dual_thresholds']['UNCLASSIFIED'])
    return deepcopy(x)


def _office_route(source, target, actor_sector, registry):
    routes=registry['organization_routes'].get(target,[])
    result=[]
    for row in routes:
        if row.get('condition')=='VERIFIED_PUBLIC_OFFICIAL' and actor_sector not in ('JUDGE','COURT_SUPPORT','PROCURATOR','POLICE','GOVERNMENT'):
            continue
        result.append(deepcopy(row))
    return result


def _target_specs(case, act, profiles, procedure, root_cases=None):
    specs=[]
    for origin in (_li(act.get('cross_procedure_uses'))+_li(act.get('receiving_procedures'))+
                   _li(act.get('receiving_case_ids'))+_li(case.get('cross_procedure_uses'))):
        if isinstance(origin,dict):
            if origin.get('action_id') and origin['action_id'] != act['action_id']:
                continue
            x=origin
        else:
            x={'target_procedure':str(origin)} if str(origin).upper() in PROCEDURES else {'target_case_id':str(origin)}
        cid=str(x.get('target_case_id') or x.get('case_id') or '')
        target=str(x.get('target_procedure') or x.get('procedure') or '').upper()
        if not target and cid in profiles:target=profiles[cid]['procedure']
        if not target and cid:target=_route({'case_id':cid}) or 'UNCLASSIFIED'
        if not cid:cid='PROCEDURE_CANDIDATE:'+target
        if target and (target!=procedure or cid not in (str(act.get('case_id')),'PROCEDURE_CANDIDATE:'+procedure)):
            specs.append({**x,'target_case_id':cid,'target_procedure':target,'link_trigger':'USER_EXPRESS_TARGET_TO_VERIFY'})
    # A single originally recorded act used in multiple case files is a candidate
    # *cross-procedure* source; it is never duplicate independent corroboration.
    for cid, typ in (root_cases or {}).get(act['action_id'],[]):
        if cid != str(act.get('case_id')) and typ in PROCEDURES:
            specs.append({'target_case_id':cid,'target_procedure':typ,
                          'link_trigger':'SHARED_ORIGINAL_SOURCE_ROOT_CASE_SPECIFIC_ADMISSIBILITY_PENDING'})
    # The exact original *act* of another procedure can be submitted as criminal
    # lead / legal supervision where a factual indicator exists. Do not silently
    # treat every lost case, public act or legal dispute as a criminal offense.
    text=' '.join(str(act.get(k) or '') for k in ('behavior','selected_option','actual_effect','fact_to_prove','role_context','alleged_abnormality'))
    suspected=any(x in text for x in ('伪造','倒签','篡改','虚假诉讼','涉嫌','故意违法','职务违法','职务犯罪','枉法','非法','规避','隐瞒'))
    if suspected:
        if procedure!='CRIMINAL':
            specs.append({'target_case_id':'PROCEDURE_CANDIDATE:CRIMINAL','target_procedure':'CRIMINAL',
                          'link_trigger':'FACT_SPECIFIC_POSSIBLE_CRIMINAL_LEAD'})
        if procedure!='SUPERVISION':
            specs.append({'target_case_id':'PROCEDURE_CANDIDATE:SUPERVISION','target_procedure':'SUPERVISION',
                          'link_trigger':'FACT_SPECIFIC_POSSIBLE_SUPERVISION_LEAD'})
    seen=set();ret=[]
    for x in specs:
        key=(x['target_case_id'],x['target_procedure'])
        if key not in seen and x['target_procedure'] in PROCEDURES:
            seen.add(key);ret.append(x)
    return ret


def _cross_procedure_flow(case, actor_root, evidence_routes, profiles, registry):
    actions={a['action_id']:a for a in actor_root.get('actions') or []}
    actors={x['actor_id']:x for x in actor_root.get('participants') or []}
    transfers=[];port_ledger=[]
    by_root=defaultdict(list)
    for x in evidence_routes:
        if x['source_root'] and x['procedure'] in PROCEDURES:
            by_root[x['source_root']].append((x['case_id'],x['procedure']))
    for source in evidence_routes:
        act=actions[source['action_id']];origin=source['procedure'];aid=source['actor_id']
        actor=actors.get(aid) or {}
        role_text=' '.join(str(x.get('role') or '') for x in actor.get('case_roles',[]))+' '+str(act.get('role_context') or '')
        sector=actor.get('sector') or actor.get('role_sector') or ('JUDGE' if any(z in role_text for z in ('法官','审判员','审判长')) else
            'PROCURATOR' if '检察' in role_text else 'POLICE' if '公安' in role_text else
            'GOVERNMENT' if any(z in role_text for z in ('公务员','行政机关','政府部门')) else
            'COURT_SUPPORT' if '书记员' in role_text else 'PARTY_OR_UNCLASSIFIED')
        specs=_target_specs(case,act,profiles,origin,{act['action_id']:by_root.get(source['source_root'],[]) if source['source_root'] else []})
        port_ledger.append({'action_id':source['action_id'],'origin_case_id':source['case_id'],
            'origin_procedure':origin,'actor_id':aid,'source_root':source['source_root'],
            'candidate_receiving_procedures':[s['target_procedure'] for s in specs],
            'unspecified_target_not_deleted':not bool(specs),
            'missing_target_request':'查明同一行为是否关联其他案件或程序，调取各程序原始卷宗及收件记录',
            'cannot_infer_new_procedure_or_crime_from_act_alone':True})
        for x in specs:
            target=x['target_procedure'];law=registry['routes'].get(target)
            lead=target in ('CRIMINAL','SUPERVISION') and x['link_trigger']!='USER_EXPRESS_TARGET_TO_VERIFY'
            category='CRIME_LEAD' if target=='CRIMINAL' and (lead or x.get('use_as')!='CONVICTION') else ('LEAD' if target=='SUPERVISION' else _issue_classification(act,target))
            std=(law or {}).get('standards',{}).get(category,'TARGET_ISSUE_STANDARD_REQUIRES_VERIFICATION')
            if target=='CRIMINAL' and category=='CRIME_LEAD':std='CLUE_SUBMISSION_NOT_GUILT_PROOF'
            burden=_burden(target,act,category,profiles.get(x['target_case_id'],{}),law)
            tid='TRANSFER:'+source['action_id']+'->'+x['target_case_id']+':'+target
            transfers.append({'transfer_id':tid,'source_action_id':source['action_id'],
              'origin_evidence_route_id':source['evidence_route_id'], 'source_case_id':source['case_id'],
              'source_procedure':origin,'target_case_id':x['target_case_id'],'target_procedure':target,
              'actor_id':aid,'actor_sector':sector,'source_root':source['source_root'],
              'source_refs':list(source['source_refs']),'link_trigger':x['link_trigger'],
              'choice_mode':'ACTIVE_OR_REACTIVE_CHOICE_TO_VERIFY',
              'choice_mode_claimed_in_source':act.get('choice_voluntariness_allegation') or 'UNVERIFIED',
              'action_response_links':list(act.get('prior_action_refs') or []),
              'choice_evidence_required':['先前知悉及收到通知时间','可实际选择的其他合法程序方案',
                  '该人主动申请/被动应诉/受指令履职的原始凭证','授权、指令、回应与实施时间','程序实际效果'],
              'choice_intent_is_not_proven_by_procedure_result':True,
              'origin_evidence_alone_does_not_prove_target_fact':True,
              'proof_fact':x.get('fact_to_prove') or act.get('fact_to_prove') or '具体行为人为何作出该程序选择及对待证事实、权利或职权的影响',
              'target_issue_category':category,'target_burden':burden,
              'target_proof_standard':std,'target_legal_sources':deepcopy((law or {}).get('sources',[])),
              'target_legal_version_verified':False,
              'transfer_admissibility':{'original_integrity':'SOURCE_ORIGINAL_AND_METADATA_REQUIRED',
                  'lawful_collection':'TARGET_PROCEDURE_SPECIFIC_RULE_PENDING',
                  'relevance':'IDENTIFY_TARGET_FACT_AND_ACTOR_CHOICE',
                  'real_examination_or_contestation':'TARGET_ACTUAL_OPPORTUNITY_TO_VERIFY',
                  'independent_corroboration':False,
                  'judgment_self_certification_prohibited':True,
                  'not_sufficient_to_conclude_same_actor_intent_or_offense':True},
              'competent_receiving_org_candidates':_office_route(origin,target,sector,registry),
              'target_reception_conditions_verified':False,
              'claimant_positive_theory':'以原程序具体人的选择、行为及其前后记录证明乙程序待证事实，优先请求核证来源、先前知悉、真实选择、行为关联与程序后果',
              'claimant_request':'向具有该事项职权的受理或监督机关提出行为证据调取、保全及跨程序使用申请，并依乙程序规定请求独立审查',
              'instrument':'跨程序证据使用及具体行为人主观认知、权利影响核查申请',
              'legal_effect':'保全并依法评价证据；启动或推进法定程序与依法最终决定分开审查',
              'status':'EVIDENCE_USE_CANDIDATE_NOT_ADMITTED_NOT_ADJUDICATED',
              'actual_transmission_to_government':False})
    ids=[t['transfer_id'] for t in transfers]
    if len(ids)!=len(set(ids)):
        raise AssertionError('duplicate cross procedure transfer id')
    steps=('source_act','participant_and_choice','target_filing_gate','admissibility',
           'target_merits_gate','claimant_request','liability','final_output')
    pipeline={s:{tid:'CONSERVE_CANDIDATE' for tid in ids} for s in steps}
    return {'ports':port_ledger,'transfers':transfers,'pipeline':pipeline,
        'no_cross_case_evidence_automatically_admitted':True,
        'government_system_api_transfer_not_claimed':True,
        'one_source_root_never_counts_as_multiple_independent_evidence':True}


def _dual_gates(evidence_routes,registry):
    ledger=[]
    for r in evidence_routes:
        ledger.append({'gate_id':'THRESHOLD:'+r['action_id'],'evidence_route_id':r['evidence_route_id'],
             'action_id':r['action_id'],'origin_procedure':r['procedure'],
             'actual_stage':r['stage'],'institutional_authority_verification_required':True,
             'initiation_gate':_thresholds(r['procedure'],registry)['initiation'],
             'state_disposition_gate':_thresholds(r['procedure'],registry)['disposition'],
             'filing_or_acceptance_not_equal_merits_or_guilt':True,
             'separate_actor_claimant_request':'依法按启动及受理门槛提出申请、控告、异议、监督线索并取得法定程序处理',
             'separate_public_decision_request':'督促法定机关按其职权与证据标准独立审查，履行调查、说明理由及作出相应决定职责',
             'not_a_claim_of_proceeding_filed_or_accepted':True})
    return ledger


def validate_transfer(out, actor_root):
    flow=out['cross_procedure_evidence_flow'];rows=out['routes'];actions={a['action_id'] for a in actor_root.get('actions') or []}
    if {p['action_id'] for p in flow['ports']}!=actions or len(flow['ports'])!=len(actions):
        raise AssertionError('source procedural action did not reach cross-procedure evidence port')
    ids={t['transfer_id'] for t in flow['transfers']}
    if len(ids)!=len(flow['transfers']):raise AssertionError('duplicate cross-procedure link')
    if any(set(p)!=ids for p in flow['pipeline'].values()):raise AssertionError('cross-procedure transfer neural path disconnected')
    sr={r['evidence_route_id']:r for r in rows}
    for t in flow['transfers']:
        r=sr.get(t['origin_evidence_route_id'])
        if not r or r['action_id']!=t['source_action_id'] or r['source_root']!=t['source_root']:
            raise AssertionError('cross-procedure event lost original source/actor')
        if not t['target_proof_standard'] or not t['target_burden'].get('bearer') or not t['claimant_request'] or not t['competent_receiving_org_candidates']:
            raise AssertionError('target court/procuratorate/police/supervision routing or proof threshold missing')
        if t['target_procedure']=='CRIMINAL' and t['target_issue_category']=='CRIME_LEAD' and t['target_proof_standard']!='CLUE_SUBMISSION_NOT_GUILT_PROOF':
            raise AssertionError('wrongful substitution of guilt standard for criminal reporting')
        if not t['transfer_admissibility']['judgment_self_certification_prohibited'] or t['actual_transmission_to_government']:
            raise AssertionError('cross-procedure candidate mistaken for admitted/transmitted evidence')
    gates=out['dual_threshold_ledger']
    if {x['action_id'] for x in gates}!=actions or len(gates)!=len(actions):
        raise AssertionError('initiation vs adjudication threshold not traced for every action')
    for g in gates:
        i=g['initiation_gate'];d=g['state_disposition_gate']
        if not i['legal_source'] or not d['legal_source'] or i['purpose']==d['purpose'] or not g['filing_or_acceptance_not_equal_merits_or_guilt']:
            raise AssertionError('procedural commencement and state judgment standards conflated')
def audit(case,participant_root,members):
    registry=json.loads(REGISTRY.read_text(encoding='utf-8'))
    profiles,gaps,default=_case_profiles(case,members)
    actions=participant_root.get('actions') or []
    rows=[];pipeline={k:{} for k in ('actor','procedure','burden','evidence','proof_standard','strategy','final_output')}
    for act in actions:
        cid=str(act.get('case_id') or 'UNKNOWN_CASE')
        profile=profiles.get(cid)
        if profile is None:
            resolved=_route({'case_id':cid}) or default
            profile={'case_id':cid,'procedure':resolved or 'UNCLASSIFIED','stage':case.get('case_stage') or 'NOT_SPECIFIED','origin':'ACTION_CASE_OR_UNVERIFIED','legal_version_verified':False}
            profiles[cid]=profile
        procedure=profile['procedure']; law=registry['routes'].get(procedure)
        standard_key=_issue_classification(act,procedure)
        burden=_burden(procedure,act,standard_key,profile,law)
        rid='EVIDENCE:'+act['action_id']
        sources=list(dict.fromkeys(str(x) for x in _li(act.get('evidence_refs')) if x))
        row={'evidence_route_id':rid,'action_id':act['action_id'],'actor_id':act.get('primary_actor_id'),
             'case_id':cid,'procedure':procedure,'stage':profile['stage'],
             'legal_source':[dict(x) for x in law['sources']] if law else [],
             'verbatim_law_anchors':[dict(v,anchor_id=k) for k,v in registry.get('verbatim_chinese_anchors',{}).items() if (procedure=='CIVIL' and k.startswith('CIVIL')) or (procedure=='CRIMINAL' and k.startswith('CRIMINAL')) or (procedure=='ADMINISTRATIVE' and k.startswith('ADMIN')) or (procedure=='STATE_COMPENSATION' and k.startswith('STATE_COMP'))],
             'legal_version_checked':False,'issue_category':standard_key,
             'fact_to_prove':act.get('fact_to_prove'),'fact_proponent_actor_id':act.get('fact_proponent_actor_id'),
             'burden_bearer_actor_id':(act.get('fact_proponent_actor_id') if procedure=='CIVIL' else None),
             'affected_actor_id':act.get('affected_actor_id'),'case_specific_burden_subject_pending':not bool(act.get('fact_proponent_actor_id')) if procedure=='CIVIL' else procedure in ('ADMINISTRATIVE','ENFORCEMENT','STATE_COMPENSATION'),
             'intended_use':act.get('evidence_intended_use'),'evidence_original_type':act.get('evidence_original_type'),
             'usage_phase':profile['stage'],'source_independence_never_inferred_from_number_of_exhibits':True,
             'evidence_types_to_authenticate':['书证/物证','电子数据及形成元数据','证人或当事人陈述','鉴定意见及原始基础材料','原始诉讼行为记录'],
             'admissibility':{'authenticity':'SOURCE_ORIGINAL_AUTHENTICATION_PENDING','legality':'ACQUISITION_AND_USE_GATE_PENDING',
                            'relevance':'CLAIM_FACT_LINK_REQUIRED','effective_party_challenge':'ACTUAL_EXAMINATION_OR_CONFRONTATION_TO_VERIFY',
                            'independent_source_root':act.get('source_root') or None,
                            'cross_case_use':'TRANSFER_NOT_AUTOMATICALLY_VALID_AND_NOT_INDEPENDENT_CORROBORATION',
                            'later_created_document_not_proof_of_earlier_hearing':True,
                            'original_procedure_and_actual_contestation_necessary':True,
                            'earlier_final_judgment_not_self_authenticating_in_new_case':True},
             'burden':burden,'standard_key':standard_key,'standard':(law or {}).get('standards',{}).get(standard_key,'PROCEDURE_AND_ISSUE_IDENTIFICATION_PENDING'),
             'burden_failure_favorable_effect_to_plead':'依法主张负证方未达到本程序该项待证事实的证明要求；申请法院按适用规则评价不利后果及证据能力',
             'claimant_favorable_argument':('核实对方应负举证责任的事实及证据缺口，并依本程序标准争取排除、限缩证明力或纠正事实认定' if procedure!='CRIMINAL' else '区分犯罪线索提出与有罪证明，审查形成原始证据链及涉嫌犯罪要件，并行争取程序和实体救济'),
             'claimant_request':('请求依法核查'+('本案程序性质和具体证据规则' if not law else law['primary_law']+'适用的举证责任、证明标准、原始证据与实际质证机会')+',保全并调取相关原件，逐项确定不利举证后果与救济'),
             'target':'按程序确认有管辖权的审判、再审、侦查、检察或赔偿机关',
             'instrument':'程序分类与举证责任表、证据三性及证明标准审计、原始卷证保全与救济请求',
             'legal_effect':'争取本程序项下证据评价、程序纠错、实体责任与相应监督',
             'source_refs':sources,'source_root':act.get('source_root') or None,
             'claimant_proposition_status':'LEGAL_EVIDENCE_ROUTE_NOT_ADJUDICATED',
             'responsibility_domains_to_preserve':['PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'],
             'parallel_criminal_lead':({'standard':'CLUE_SUBMISSION_NOT_GUILT_PROOF',
                 'claimant_action':'依法移送具体人行为、证据制作和程序连续性的涉嫌犯罪线索；与本案举证标准分别审查',
                 'status':'SOURCE_AND_OFFENSE_ELEMENTS_PENDING'} if procedure!='CRIMINAL' and any(t in ' '.join(str(act.get(k) or '') for k in ('behavior','fact_to_prove','evidence_intended_use','selected_option')) for t in ('涉嫌犯罪','虚假诉讼','职务犯罪','刑事控告')) else None),
             'candidate_practical_actions':(law or {}).get('actions') or ['核实程序后匹配相应法源和专属实务动作'],
             'not_proof_of_offense_or_evidence_legality':True}
        rows.append(row)
        for k in pipeline:pipeline[k][rid]='OPEN_LEGAL_SOURCE_CHECK' if not law and k in ('procedure','proof_standard') else 'PRESERVED'
    if len(rows)!=len({r['evidence_route_id'] for r in rows}):raise AssertionError('evidence route collision')
    # Evidence source root is not counted once per action/document/court ruling.
    roots=defaultdict(list)
    for row in rows:
        if row['source_root']:roots[row['source_root']].append(row['evidence_route_id'])
    shared=[{'source_root':key,'use_route_ids':ids,'independent_corroboration':False,
             'cross_case_procedural_admissibility_review_required':True} for key,ids in sorted(roots.items()) if len(ids)>1]
    cross=_cross_procedure_flow(case,participant_root,rows,profiles,registry)
    dual=_dual_gates(rows,registry)
    return {'registry_id':registry['registry_id'],'routes':rows,'procedure_by_case':list(profiles.values()),
            'cross_procedure_evidence_flow':cross,'dual_threshold_ledger':dual,
            'case_classification_gaps':gaps,'source_reuse_audit':shared,
            'evidence_path_pipeline':pipeline,'all_actions_reach_proof_review':len(rows)==len(actions),
            'applicability_not_inferred_from_news_or_title':True,'cannot_transfer_standards_across_procedures':True,
            'scope':'CANDIDATES_ONLY_NO_COURT_FINDINGS'}

def validate(out, actor_root):
    validate_transfer(out,actor_root)
    rows=out['routes'];actids={a['action_id'] for a in actor_root.get('actions') or []}
    if {x['action_id'] for x in rows}!=actids or len(rows)!=len(actids):raise AssertionError('human action dropped before evidence/burden/proof calculation')
    ids={x['evidence_route_id'] for x in rows}
    if len(ids)!=len(rows):raise AssertionError('duplicate evidence-route identity')
    if any(set(stage)!=ids for stage in out['evidence_path_pipeline'].values()):raise AssertionError('evidence burden proof transmission interrupted')
    for x in rows:
        if not x['burden'].get('bearer') or not x.get('standard') or not x.get('claimant_request') or not x.get('instrument') or not x.get('target'):
            raise AssertionError('evidence rule not delivered to claimant request')
        if x['procedure']=='CRIMINAL' and x['issue_category']=='CRIME_LEAD' and x['standard']!='CLUE_SUBMISSION_NOT_GUILT_PROOF':raise AssertionError('crime-lead standard illegally raised to guilt threshold')
        if x['procedure']=='ADMINISTRATIVE' and x['burden']['bearer']!='DEFENDANT_ADMIN_AGENCY_FOR_CHALLENGED_ACT':raise AssertionError('administrative burden changed to plaintiff')
