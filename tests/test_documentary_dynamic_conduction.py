"""Anonymous real-entry comparisons; no external case/data."""
from collections import Counter
import copy
import base64
import hashlib
import unittest
from unittest.mock import patch
from test_xiantian_dynamic_balance import public
import machine_document_intake as adapter
import xiantian_conductor as xi
import xiantian_evidence_feedback as ef

CIV='（2025）甲0102民初7号'
COMP='（2025）甲0102法赔8号'
REV='（2025）甲01委赔9号'
def doc(did,cid,title,body):
    return {'doc_id':did,'source_root':did+'-root','case_id':cid,'title':title,'body':body,
            'body_complete':True,'page_count':1,'read_page_count':1}
def case(variant='2025年4月5日',second_subject='甲某'):
    return {'case_id':CIV,'claim':'合成文书程序范围审查','actors':{},'events':[],
      'documents':[
        doc('SYN-CIV',CIV,CIV+' 民事裁定书',
            '示范人民法院\n民事裁定书\n'+CIV+'\n本院审理过程中，原告甲某于2025年4月3日申请撤诉。\n裁定如下：准许原告甲某撤诉。'),
        doc('SYN-COMP',COMP,COMP+' 国家赔偿决定书',
            '示范人民法院\n国家赔偿决定书\n'+COMP+'\n本院审查查明，'+CIV+'案中原告'+second_subject+'于'+variant+'申请撤诉。\n决定如下：不予受理。'),
        doc('SYN-REV',REV,REV+' 国家赔偿决定书',
            '示范中级人民法院\n国家赔偿决定书\n'+REV+'\n决定如下：撤销示范人民法院'+COMP+'决定；责令示范人民法院重新作出决定。')]}

class DocumentaryDynamic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=public(case())
    def test_exact_origins_dates_roles_and_paths(self):
        r=self.base;t=r['claimant_terminal_delivery']; d=t['xiantian_dynamic_conduction']
        review=r['documentary_source_review']; groups=review['date_variant_review_paths']
        self.assertEqual(len(groups),1)
        self.assertEqual(groups[0]['recorded_date_variants'],['2025-04-03','2025-04-05'])
        self.assertTrue(groups[0]['same_event_identity_and_truth_pending'])
        self.assertTrue(all(v['assertion_is_source_report_not_fact'] for v in groups[0]['original_source_reports']))
        master=r['origin_master_action_ledger']['actions']; ids={v['action_id'] for v in master}
        self.assertTrue(master);self.assertEqual({row['original_action_id'] for row in groups[0]['original_source_reports']},ids&{row['original_action_id'] for row in groups[0]['original_source_reports']})
        self.assertEqual(set(master[0]['responsibility_exact_path_ids_by_domain']),{'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'})
        model=next(m for m in d['models'] if m['scope'].get('review_kind')=='DOCUMENTARY_DATE_VARIANTS')
        self.assertGreaterEqual(len(model['definition']['original_action_ids']),2)
        b={v['branch_id']:v for v in t['user_decision_delivery']['branches']}
        tied=[v for v in model['definition']['downstream_route_bindings'] if b[v['branch_id']]['family']=='EXACT_THREE_DOMAIN_PATH']
        self.assertTrue(tied);self.assertEqual({x['specific_binding']['domain'] for x in tied},{'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'})
        self.assertTrue(any(x['gained_conditional_review_option_ids'] or x['lost_conditional_review_option_ids'] for e in model['transitions'] for x in e['downstream_review_changes']))
        self.assertTrue(all(not v['actual_evidence_or_legal_effect_established'] for s in model['states'] for v in s['downstream_condition_reviews']))
    def test_independent_replay_and_original_scope_tamper(self):
        r=self.base;d=r['claimant_terminal_delivery']['xiantian_dynamic_conduction']
        m=next(v for v in d['models'] if v['scope'].get('review_kind')=='DOCUMENTARY_DATE_VARIANTS')
        root={a['action_id']:a for a in r['origin_master_action_ledger']['actions']}
        bad=copy.deepcopy(m['definition']);bad['comparison_action_scopes'][0]['source_record_digest']='0'*64
        with self.assertRaises(AssertionError):xi._check_evidence_feedback_scope(bad,root)
        fresh=xi._explore(m['definition'],ef.dynamic_calculate,d['source_lock'],{a['actor_id'] for a in r['all_participant_actor_root']['participants']},m['related_existing_branch_ids'],m['budget'],force_full_provider_recompute=True)
        self.assertEqual([s['downstream_condition_reviews'] for s in m['states']],[s['downstream_condition_reviews'] for s in fresh['states']])
        self.assertEqual([e['downstream_review_changes'] for e in m['transitions']],[e['downstream_review_changes'] for e in fresh['transitions']])
        self.assertEqual(fresh['metrics']['cached_provider_reuses'],0)
    def test_same_subject_required_not_similar_case_only(self):
        r=public(case(second_subject='乙某'))
        self.assertEqual(r['documentary_source_review']['date_variant_review_paths'],[])
        self.assertFalse(any(m['scope'].get('review_kind')=='DOCUMENTARY_DATE_VARIANTS' for m in r['claimant_terminal_delivery']['xiantian_dynamic_conduction']['models']))
    def test_named_procedure_relation_calculates_only_review(self):
        d=self.base['claimant_terminal_delivery']['xiantian_dynamic_conduction']
        scopes=[m for m in d['models'] if m['scope'].get('review_kind')=='DOCUMENTARY_PROCEDURAL_SCOPE']
        self.assertTrue(scopes)
        bindings=[b for m in scopes for b in m['definition']['downstream_route_bindings'] if b['binding_kind']=='EXACT_PROCEDURAL_JURISDICTION_SCOPE_REVIEW_WINDOWS']
        self.assertTrue(bindings)
        self.assertTrue(all(b['original_legal_gate_not_changed'] for b in bindings))

class ExtractionEpoch(unittest.TestCase):
    def test_more_than_lru_capacity_same_raw_once_new_epoch_rechecks(self):
        items=[{'mime_type':'text/plain','file_content_base64':base64.b64encode(('synthetic '+str(n)).encode()).decode()} for n in range(6)]
        current=adapter._extract.__wrapped__;calls=[]
        def observed(raw,kind,sig):
            calls.append(hashlib.sha256(raw).hexdigest())
            return current(raw,kind,sig)
        with patch.object(adapter._extract,'__wrapped__',observed):
            with adapter.extraction_epoch():
                first=[adapter.extraction(v)[0] for v in items]
                second=[adapter.extraction(v)[0] for v in items]
                self.assertEqual(first,second);self.assertEqual(len(calls),6)
                second[0]['raw_sha256']='bad-caller-mutation'
                self.assertNotEqual(second[0],adapter.extraction(items[0])[0])
            with adapter.extraction_epoch():
                self.assertEqual(adapter.extraction(items[0])[0],first[0]);self.assertEqual(len(calls),7)
