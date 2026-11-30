from neural_test_fixtures import make_paths
import importlib.util
from pathlib import Path
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]

def module(name):
    spec=importlib.util.spec_from_file_location(name, ROOT/'scripts'/(name+'.py'))
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

audit=module('procedural_foundation_audit')
core=module('litigation_core')


def record(record_id, issue='issue1', instance='FIRST', exhibit='ex1', **other):
    return {'record_id':record_id, 'issue_id':issue, 'instance':instance,
            'exhibit_id':exhibit, 'occurred_at':'2025-01-03',
            'source_ref':'卷宗原件:'+record_id, 'source_root':'root:'+record_id,
            'original_verified':True, **other}


def claim(**other):
    return {'claim_id':'j1','claim_type':'evidence_examined','instance':'FIRST',
            'issue_id':'issue1','exhibit_id':'ex1','source_ref':'判决书J-1',
            'text':'主要证据已经质证', **other}


class IndependentAuditTests(unittest.TestCase):
    def test_judgment_versus_primary_hearing_is_detected(self):
        case={'case_type':'民事','case_stage':'生效','judgment_claims':[claim()],
              'original_procedure_records':[record('h1',cross_exam_held=False,cross_exam_status='NOT_ORGANIZED')]}
        r=audit.audit(case)
        f=[x for x in r['findings'] if x['finding_type']=='JUDGMENT_ORIGINAL_CONTRADICTION']
        self.assertEqual(len(f),1)
        self.assertIn('h1', f[0]['record_refs'])
        remedy=[x for x in r['remedy_candidates'] if x['finding_type']=='JUDGMENT_ORIGINAL_CONTRADICTION'][0]
        self.assertIn('第二百一十一条第四项',[x['article'] for x in remedy['law_candidates']])
        self.assertIn('第二百一十一条第九项',[x['article'] for x in remedy['law_candidates']])

    def test_judgment_not_proof_by_itself(self):
        r=audit.audit({'judgment_claims':[claim()]})
        self.assertEqual(r['status'],'ORIGINALS_REQUIRED')
        kinds={x['finding_type'] for x in r['findings']}
        self.assertIn('JUDGMENT_CLAIM_NOT_INDEPENDENTLY_VERIFIED',kinds)
        self.assertNotIn('JUDGMENT_ORIGINAL_CONTRADICTION',kinds)

    def test_different_instance_no_false_contradiction(self):
        r=audit.audit({'judgment_claims':[claim()],
                       'original_procedure_records':[record('h2',instance='SECOND',cross_exam_held=False,cross_exam_status='NOT_ORGANIZED')]})
        self.assertFalse(any(x['finding_type']=='JUDGMENT_ORIGINAL_CONTRADICTION' for x in r['findings']))

    def test_formal_waiver_with_no_real_opportunity(self):
        r=audit.audit({'original_procedure_records':[record('h1',waiver_recorded=True,opportunity=False)]})
        self.assertIn('WAIVER_WITHOUT_REAL_OPPORTUNITY',{x['finding_type'] for x in r['findings']})
        self.assertTrue(r['no_final_judgment_self_proof'])

    def test_real_waiver_not_inferred_invalid(self):
        r=audit.audit({'original_procedure_records':[record('h1',waiver_recorded=True,opportunity=True,informed_waiver=True)]})
        self.assertNotIn('WAIVER_WITHOUT_REAL_OPPORTUNITY',{x['finding_type'] for x in r['findings']})

    def test_formally_regular_series_becomes_a_lead(self):
        seq=[]
        for idx,kind in enumerate(('notice','exclude','objection_rejection')):
            q=record('r'+str(idx), event_type=kind,occurred_at='2025-01-0'+str(idx+1),
                procedure_effect='RESTRICT',rights_target='EXHIBIT_EXAMINATION',
                formally_regular=True, actor_id='court-actor')
            seq.append(q)
        r=audit.audit({'case_type':'民事','case_stage':'生效','original_procedure_records':seq})
        chain=next(x for x in r['findings'] if x['finding_type']=='CUMULATIVE_RIGHTS_SUPPRESSION')
        self.assertTrue(chain['each_node_formally_regular'])
        self.assertFalse(chain['criminal_offense_found'])
        self.assertEqual([x['record_id'] for x in chain['ordered_events']],['r0','r1','r2'])
        self.assertTrue(r['no_automatic_sentencing_aggravation'])

    def test_unconnected_disparate_procedures_not_treated_as_conspiracy(self):
        r=audit.audit({'original_procedure_records':[
            record('a',event_type='notice',procedure_effect='RESTRICT',rights_target='ONE'),
            record('b',event_type='evidence',procedure_effect='DENY',rights_target='TWO')]})
        self.assertNotIn('CUMULATIVE_RIGHTS_SUPPRESSION',{x['finding_type'] for x in r['findings']})

    def test_criminal_supervision_law_separate(self):
        c={'case_type':'刑事','case_stage':'已生效','judgment_claims':[claim()],
           'original_procedure_records':[record('h',cross_exam_held=False,cross_exam_status='NOT_ORGANIZED')]}
        r=audit.audit(c)
        rem=next(x for x in r['remedy_candidates'] if x['finding_type']=='JUDGMENT_ORIGINAL_CONTRADICTION')
        self.assertNotIn('第二百一十一条第四项',[x['article'] for x in rem['law_candidates']])
        self.assertIn('第二百五十三条第四项',[x['article'] for x in rem['law_candidates']])

    def test_missing_record_content_does_not_become_original(self):
        r=audit.audit({'judgment_claims':[claim()], 'original_procedure_records':[
            {'record_id':'h', 'original_verified':True,'cross_exam_held':False, 'cross_exam_status':'NOT_ORGANIZED','instance':'FIRST','issue_id':'issue1','exhibit_id':'ex1'}]})
        self.assertNotIn('JUDGMENT_ORIGINAL_CONTRADICTION',{x['finding_type'] for x in r['findings']})

    def test_duplicate_evidence_root_deduplicated(self):
        r=audit.audit({'original_evidence_records':[
            record('e1',source_root='single'), record('e2',source_root='single')]})
        self.assertEqual(r['independent_source_root_count'],1)

    def test_duplicate_record_id_rejected(self):
        with self.assertRaisesRegex(ValueError,'unique'):
            audit.audit({'original_procedure_records':[record('same'), record('same')]})

    def test_full_litigation_entry_conserves_findings(self):
        captured=[]
        def fake(case):
            captured.append(case)
            paths,pipeline=make_paths('p-')
            return {'protected_goal':case['claim'], 'responsibility_ledger':paths,
                    'responsibility_pipeline':pipeline,'path_integrity':{'passed':True},
                    'foreign_litigation':{'claimant_procedural_rights_first':[]},
                    'strategy_six_questions':{'action_owner_target_document_deadline_status':[{'path_id':p['path_id']} for p in paths],'rights_to_preserve':[]}}
        real_load=core._load
        def fake_load(name,path):
            if name=='jwz_interregional_provider':return types.SimpleNamespace(run_unified_case=fake)
            return real_load(name,path)
        case={'claim':'审查被剥夺的质证机会，追究单位及个人责任','case_type':'民事','case_stage':'生效',
              'judgment_claims':[claim()],
              'original_procedure_records':[record('h1',cross_exam_held=False,cross_exam_status='NOT_ORGANIZED')]}
        with patch.object(core,'_load',side_effect=fake_load):
            out=core.run_unified_case(case)
        self.assertTrue(out['procedural_foundation_handoff']['findings_retained'])
        self.assertTrue(any(x.get('id','').startswith('FOUNDATION_') for x in captured[0]['procedural_issues']))
        self.assertEqual(len(out['substantive_realization']['unit_civil']),1)
        self.assertIn('independent_procedural_remedies',out['strategy_six_questions'])

if __name__=='__main__': unittest.main()

class LaterCureTests(unittest.TestCase):
    def test_later_examination_preserves_first_instance_violation(self):
        c={'case_type':'民事','case_stage':'生效','judgment_claims':[claim()],
           'original_procedure_records':[
               record('first',occurred_at='2025-01-01',cross_exam_held=False,cross_exam_status='NOT_ORGANIZED'),
               record('second',instance='SECOND',occurred_at='2025-02-01',cross_exam_held=True,opportunity=True)]}
        r=audit.audit(c)
        f=next(x for x in r['findings'] if x['finding_type']=='JUDGMENT_ORIGINAL_CONTRADICTION')
        self.assertEqual(f['subsequent_cure_audit']['later_record_ids'],['second'])
        self.assertTrue(f['subsequent_cure_audit']['cannot_erase_original_claim_automatically'])
        self.assertEqual(f['duty_behavior_opportunity_evidence_effect']['actual_procedure'][0]['record_id'],'first')
        self.assertFalse(r['originals_directly_inspected'])

class ReversalAndCrossResponsibilityTests(unittest.TestCase):
    def test_posthoc_minutes_evidence_not_cure(self):
        case={'case_type':'民事','case_stage':'生效', 'judgment_claims':[claim()],
              'original_procedure_records':[
                record('prior',occurred_at='2025-01-01',cross_exam_held=False,cross_exam_status='NOT_ORGANIZED'),
                record('after',occurred_at='2025-02-03',record_kind='SUPPLEMENTAL_MINUTES',
                       document_created_at='2025-02-03',claimed_procedure_at='2025-01-01',
                       cross_exam_held=True,opportunity=True,party_effective_participation=False)]}
        r=audit.audit(case)
        fs={f['finding_type']:f for f in r['findings']}
        self.assertIn('RETROSPECTIVE_DOCUMENT_AS_DEFECT_EVIDENCE',fs)
        later=fs['JUDGMENT_ORIGINAL_CONTRADICTION']['subsequent_cure_audit']
        self.assertIn('after',later['posthoc_document_ids'])
        self.assertEqual(later['actual_activity_candidate_ids'],[])
        self.assertEqual(later['actual_restoration_evidenced_ids'],[])
        self.assertTrue(later['posthoc_document_as_evidence_of_prior_defect'])
        self.assertIn('CIVIL_211_9',[k for k,v in __import__('json').loads((ROOT/'rules/procedural_audit_authorities.json').read_text()).items()
             if v in next(x for x in r['remedy_candidates'] if x['finding_type']=='RETROSPECTIVE_DOCUMENT_AS_DEFECT_EVIDENCE')['law_candidates']])

    def test_real_rehearing_separately_recorded_without_erasure(self):
        r=audit.audit({'original_procedure_records':[
            record('prior',occurred_at='2025-01-01',waiver_recorded=True,opportunity=False),
            record('real',occurred_at='2025-02-03',event_type='REAL_HEARING',opportunity=True,
                   cross_exam_held=True,actual_procedural_activity_verified=True,
                   party_effective_participation=True,restoration_effect_verified=True)]})
        finding=next(x for x in r['findings'] if x['finding_type']=='WAIVER_WITHOUT_REAL_OPPORTUNITY')
        later=finding['subsequent_cure_audit']
        self.assertEqual(later['actual_restoration_evidenced_ids'],['real'])
        self.assertTrue(later['cannot_erase_original_claim_automatically'])
        self.assertFalse(later['posthoc_document_ids'])

    def test_official_conduct_evidence_supports_procedure_without_conviction(self):
        c={'case_type':'民事','case_stage':'生效',
           'original_procedure_records':[record('first',actor_id='judge1',opportunity=False)],
           'original_official_conduct_records':[
               record('conduct',actor_id='judge1',exceeded_authority=True,linked_original_record_ids=['first'])]}
        r=audit.audit(c)
        fs={x['finding_type']:x for x in r['findings']}
        self.assertIn('OFFICIAL_CONDUCT_SUPPORTS_PROCEDURAL_CHALLENGE',fs)
        f=fs['OFFICIAL_CONDUCT_SUPPORTS_PROCEDURAL_CHALLENGE']
        self.assertTrue(f['no_criminal_conviction_precondition_for_other_procedural_grounds'])
        self.assertEqual(f['criminal_status'],'UNDETERMINED_NOT_REQUIREMENT_FOR_PROCEDURAL_CLAIM')
        self.assertIn('conduct',f['record_refs'])
        remedy=next(x for x in r['remedy_candidates'] if x['finding_type']==f['finding_type'])
        self.assertIn('第二百一十一条第九项',[x['article'] for x in remedy['law_candidates']])

    def test_official_allegation_without_original_link_is_not_proof(self):
        r=audit.audit({'original_official_conduct_records':[
            record('unlinked',actor_id='judge1',issue='a',exceeded_authority=True)]})
        self.assertFalse(any(f['finding_type']=='OFFICIAL_CONDUCT_SUPPORTS_PROCEDURAL_CHALLENGE' for f in r['findings']))

    def test_full_strategy_returns_same_sources_to_rights_and_parallel_paths(self):
        def fake(case):
            paths,pipeline=make_paths('p-')
            return {'protected_goal':case['claim'], 'responsibility_ledger':paths,
                'responsibility_pipeline':pipeline,'path_integrity':{'passed':True},
                'foreign_litigation':{'claimant_procedural_rights_first':[]},
                'strategy_six_questions':{'action_owner_target_document_deadline_status':[{'path_id':p['path_id']} for p in paths], 'rights_to_preserve':[]}}
        real=core._load
        def loader(name,path):
            if name=='jwz_interregional_provider': return types.SimpleNamespace(run_unified_case=fake)
            return real(name,path)
        c={'claim':'以原审程序违法争取再审，追究职务违法与单位责任',
           'case_type':'民事','case_stage':'生效','original_procedure_records':[
            record('first',actor_id='judge1',cross_exam_held=False,cross_exam_status='NOT_ORGANIZED'),
            record('supplement',occurred_at='2025-02-03',record_kind='SUPPLEMENTAL_MINUTES',
                   document_created_at='2025-02-03',claimed_procedure_at='2025-01-01')],
           'original_official_conduct_records':[
               record('official',actor_id='judge1',exceeded_authority=True)]}
        with patch.object(core,'_load',side_effect=loader): result=core.run_unified_case(c)
        net=result['fact_to_procedure_to_liability']
        self.assertTrue(net['official_conduct'])
        self.assertTrue(net['posthoc_document_evidence'])
        self.assertTrue(net['official_conduct'][0]['procedural_right_ids'])
        self.assertTrue(net['posthoc_document_evidence'][0]['right_ids'])
        self.assertEqual(len(net['official_conduct'][0]['unit_civil_paths']),1)
        self.assertEqual(len(net['official_conduct'][0]['personal_criminal_paths']),1)
        self.assertEqual(len(net['official_conduct'][0]['organizational_paths']),1)
        self.assertTrue(any('后补文书' in r['procedural_attack_defense'] for r in result['procedural_rights_ledger']))
        self.assertTrue(any('涉职权行为' in r['claimant_request'] for r in result['procedural_rights_ledger']))
