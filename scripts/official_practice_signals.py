"""Public cases + central judicial/practical signals at zero-root; no second fact ledger.

A published enforcement focus affects attention/routing only. It never creates
case facts, fills an offense element, changes a norm's effective version, or
raises the assessed chance of success without empirical comparator data.
"""
from __future__ import annotations
from copy import deepcopy
from datetime import date
from pathlib import Path
from urllib.parse import urlparse
import json

ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'rules'/'official_practice_sources.json'
ALLOWED={
 'SUPREME_PEOPLES_COURT':('www.court.gov.cn',),
 'SUPREME_PEOPLES_PROCURATORATE':('www.spp.gov.cn',),
 'MINISTRY_JUSTICE':('www.moj.gov.cn',),
 'MINISTRY_PUBLIC_SECURITY':('www.mps.gov.cn','www.xinhuanet.com','gaj.gz.gov.cn'),
}
FALLBACK={'www.xinhuanet.com','gaj.gz.gov.cn'}
FROZEN_ORDER=('EXPOSED_PROHIBITION_LIABILITY','ALL_ACTOR_CRIMINAL_ELEMENTS','CLAIMANT_RELIEF_STRUCTURAL_LEVERAGE')

def _read():
    d=json.loads(DB.read_text(encoding='utf-8'))
    seen=set()
    for p in d['sources']:
        if p['source_id'] in seen:raise AssertionError('PUBLIC_SIGNAL_DUPLICATE_SOURCE')
        seen.add(p['source_id'])
        host=urlparse(p['official_url']).hostname
        if urlparse(p['official_url']).scheme!='https' or host not in ALLOWED[p['issuer']]:
            raise AssertionError('PUBLIC_SIGNAL_NOT_AUTHENTICATED_OFFICIAL_OR_MIRROR')
        if host in FALLBACK and not p['source_original_level'].startswith(('GOVERNMENT_RELEASE_REPRINT','GOVERNMENT_SITE_REPRINT')):
            raise AssertionError('PUBLIC_SIGNAL_MIRROR_NOT_DISCLOSED')
        if p['source_id'] in d['withdrawn_guiding_case_ids']:
            raise AssertionError('PUBLIC_SIGNAL_WITHDRAWN_GUIDING_CASE')
        date.fromisoformat(p['published_at'])
        if not p['fact_triggers'] or not p['candidate_practical_route']:
            raise AssertionError('PUBLIC_SIGNAL_WITHOUT_ACTION_LEVER')
    return d

def build(case:dict,result:dict,*,as_of:str|None=None)->dict:
    """Bind public signals to unchanged ORIGINAL actions, not legal/proof records."""
    data=_read();today=date.fromisoformat(as_of or case.get('official_practice_as_of') or data['snapshot_date'])
    master=result['origin_master_action_ledger'];actions=master['actions']
    links=[];source_map={}
    for p in data['sources']:
        pub=date.fromisoformat(p['published_at'])
        if pub>today:continue
        hit=[]
        for a in actions:
            original=str(a.get('original_human_context') or '')
            triggers=[q for q in p['fact_triggers'] if q in original]
            subject=p.get('required_subject_domain_any') or []
            if subject and not any(q in original for q in subject):
                triggers=[]  # legal-subject mismatch: generic litigation is not IP litigation
            if triggers:
                hit.append({'action_id':a['action_id'],'actor_ids':list(a.get('actor_ids') or []),
                    'case_id':a.get('case_id'), 'matched_conduct_spans':triggers,
                    'original_source_record_digest':a.get('source_record_digest'),
                    'evidence_refs':list(a.get('evidence_refs') or []),
                    'matching_is_attention_candidate_not_rule_or_proof':True})
        # Source exists in historical public-index independent of relevance, and
        # becomes actionable ONLY when matched to an original disclosed behavior.
        source_map[p['source_id']]={'source_id':p['source_id'],'issuer':p['issuer'],
            'publication_kind':p['publication_kind'],'published_at':p['published_at'],
            'title':p['title'],'url':p['official_url'],'source_original_level':p['source_original_level'],
            'category':p['category'],'legal_holding_limitation':p['legal_holding'],
            'current_public_attention_not_legal_force':True}
        if not hit:continue
        elapsed=(today-pub).days
        # Signals present for strategic review, NOT scores for adjudicative odds.
        recency='NEW_FOCUS_90D' if elapsed<=90 else 'ONGOING_FOCUS_365D' if elapsed<=365 else 'HISTORICAL'
        links.append({'signal_id':p['source_id'],'issuer':p['issuer'],
            'publication_kind':p['publication_kind'],'published_at':p['published_at'],
            'source_url':p['official_url'],'source_original_level':p['source_original_level'],
            'related_action_ids':[x['action_id'] for x in hit],
            'original_fact_match':hit,'practical_route_for_claimant':p['candidate_practical_route'],
            'publication_attention':recency,
            'law_article_and_jurisdiction_require_separate_verification':True,
            'not_case_evidence_or_offense_element':True,
            'not_new_right_or_automatic_procedure':True,
            'outcome_probability_not_inferred':True})
    links.sort(key=lambda x:({'NEW_FOCUS_90D':0,'ONGOING_FOCUS_365D':1,'HISTORICAL':2}[x['publication_attention']],
                             0 if x['publication_kind']=='GUIDING_CASE' else 1,
                             x['signal_id']))
    byact={a['action_id']:[] for a in actions}
    for l in links:
        for aid in l['related_action_ids']:byact[aid].append(l['signal_id'])
    return {'snapshot_date':today.isoformat(),'sources_indexed':source_map,'sources_indexed_count':len(source_map),
            'related_public_signals':links,'by_original_action_id':byact,
            'source_release_is_separate_from_case_evidence':True,
            'no_anachronistic_rule_applied_to_conduct':True,
            'withdrawn_guiding_case_ids':list(data['withdrawn_guiding_case_ids']),
            'withdrawal_source':data['withdrawal_source'],
            'guiding_typical_department_and_policy_force_distinguished':True,
            'official_signal_cannot_override_case_goal_or_three_liabilities':True,
            'no_news_as_proof_or_guaranteed_result':True}

def attach(case:dict,result:dict,terminal:dict)->dict:
    atlas=build(case,result)
    master=result['origin_master_action_ledger']
    # One original fact root, foreign public publication as indexed OUTSIDE dossier sources.
    master['official_practice_signal_atlas']=deepcopy(atlas)
    result['official_practice_signals']=deepcopy(atlas)
    result['strategy_six_questions']['official_practice_signal_atlas']=deepcopy(atlas)
    for t in terminal['tier1_exposed_prohibited_conduct_and_liability']:
        t['official_practice_signal_ids']=list(atlas['by_original_action_id'][t['action_id']])
    for t in terminal['tier2_all_actor_offense_and_entry_elements']:
        t['official_practice_inquiries_without_guilt_inference']=sorted({
            sid for aid in t['original_action_ids'] for sid in atlas['by_original_action_id'][aid]})
    by_first={row['action_id']:row for row in terminal['tier1_exposed_prohibited_conduct_and_liability']}
    terminal['tier3_claimant_relief_and_structural_procedure']['official_practice_current_focus_routes']=[{
        'signal_id':l['signal_id'],'related_action_ids':l['related_action_ids'],
        'source_url':l['source_url'],'practical_route_for_claimant':l['practical_route_for_claimant'],
        'publication_attention':l['publication_attention'],
        'existing_exact_liability_path_ids':sorted({pid for aid in l['related_action_ids']
            for pids in by_first[aid]['three_responsibility_paths'].values() for pid in pids}),
        'existing_law_article_candidates':sorted({str(z['law_article']) for aid in l['related_action_ids']
            for z in by_first[aid]['normative_fit_candidates'] if z.get('law_article')}),
        'specific_law_article_pending_when_empty':not any(z.get('law_article')
            for aid in l['related_action_ids'] for z in by_first[aid]['normative_fit_candidates']),
        'strategic_attention_not_merits_or_probability':True,
        'legal_requirement_not_waived':True} for l in atlas['related_public_signals']]
    terminal['official_practice_signal_atlas']=deepcopy(atlas)
    verify(case,result,terminal)
    return atlas

def verify(case:dict,result:dict,terminal:dict)->None:
    master=result['origin_master_action_ledger'];expected=build(case,result)
    for other in (result.get('official_practice_signals'),master.get('official_practice_signal_atlas'),
                  result['strategy_six_questions'].get('official_practice_signal_atlas'),
                  terminal.get('official_practice_signal_atlas')):
        if other!=expected:raise AssertionError('PUBLIC_SIGNAL_ZERO_ROOT_TERMINAL_OR_SOURCE_TAMPERED')
    for row in terminal['tier1_exposed_prohibited_conduct_and_liability']:
        if row.get('official_practice_signal_ids')!=expected['by_original_action_id'][row['action_id']]:
            raise AssertionError('PUBLIC_SIGNAL_EXPOSED_ACTION_BROKEN')
    for row in terminal['tier2_all_actor_offense_and_entry_elements']:
        want=sorted({sid for aid in row['original_action_ids'] for sid in expected['by_original_action_id'][aid]})
        if row.get('official_practice_inquiries_without_guilt_inference')!=want:
            raise AssertionError('PUBLIC_SIGNAL_CRIME_INQUIRY_BROKEN')
    tier1={row['action_id']:row for row in terminal['tier1_exposed_prohibited_conduct_and_liability']}
    want=[{'signal_id':l['signal_id'],'related_action_ids':l['related_action_ids'],
        'source_url':l['source_url'],'practical_route_for_claimant':l['practical_route_for_claimant'],
        'publication_attention':l['publication_attention'],
        'existing_exact_liability_path_ids':sorted({pid for aid in l['related_action_ids']
            for pids in tier1[aid]['three_responsibility_paths'].values() for pid in pids}),
        'existing_law_article_candidates':sorted({str(z['law_article']) for aid in l['related_action_ids']
            for z in tier1[aid]['normative_fit_candidates'] if z.get('law_article')}),
        'specific_law_article_pending_when_empty':not any(z.get('law_article')
            for aid in l['related_action_ids'] for z in tier1[aid]['normative_fit_candidates']),
        'strategic_attention_not_merits_or_probability':True,
        'legal_requirement_not_waived':True} for l in expected['related_public_signals']]
    if terminal['tier3_claimant_relief_and_structural_procedure'].get('official_practice_current_focus_routes')!=want:
        raise AssertionError('PUBLIC_SIGNAL_RELIEF_ANNOTATION_BROKEN')
    if tuple(terminal['priority_order'])!=FROZEN_ORDER:raise AssertionError('PUBLIC_SIGNAL_CHANGING_CLAIMANT_ORDER')
