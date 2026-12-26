"""Synthetic public-entry proof for exact original-action review windows."""
import copy,unittest
from collections import Counter
from test_downstream_delivery import baseline,terminal,branches
from test_xiantian_dynamic_balance import public
import xiantian_conductor as xi
import xiantian_evidence_feedback as ef

FAMILY_COUNTS={'PROVIDER_REVERSE_LIABILITY_TO_PROOF_TASKS':10,'PROVIDER_EVIDENCE_BURDEN_PROOF_ACTIONS':1,'PROVIDER_HUMAN_INITIATED_ACTION_DEMANDS':1,'PROVIDER_RIGHTS_GENERATED_CLAIMANT_ACTIONS':1,'DYNAMIC_NORM_REQUEST':1}

def dynamic(r):return terminal(r)['xiantian_dynamic_conduction']
def models(r):return {m['definition']['scope']['review_kind']:m for m in dynamic(r)['models'] if m['adapter']=='EVIDENCE_FEEDBACK'}

def add(c,event_id,did,body,case_id=None):
    c['documents'].append({'doc_id':did,'source_root':did,'case_id':case_id or c['case_id'],'title':'合成补充原始核查记录','body':body,'body_complete':True,'page_count':1,'read_page_count':1})
    next(a for a in c['events'] if a['id']==event_id)['evidence_refs'].append(did)

class EvidenceFeedbackPublic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case=baseline(); cls.base=public(cls.case)
        changed=copy.deepcopy(cls.case)
        # Distinct ordinary legal phrasing, re-entered as a new supplied
        # proposition and source, rather than a fixture-specific keyword.
        next(a for a in changed['events'] if a['id']=='synthetic-a')['description']='原告提交书面核验本案开庭通知送达凭证的申请'
        next(a for a in changed['events'] if a['id']=='synthetic-b')['description']='法院在民事裁定书中记载原告无正当理由未到庭，并按撤诉处理'
        add(changed,'synthetic-a','EF-SUPPORT-A','证据材料：2025-01-02 party_a 原告提交书面核验本案开庭通知送达凭证的申请。')
        add(changed,'synthetic-a','EF-OTHER-ACTOR','审理经过：2025-01-02 party_a 核对材料。2025-01-02 party_b 未收到书面核对传票送达回执申请。')
        add(changed,'synthetic-a','EF-CLAIM-ONLY','原告诉称：2025-01-02 party_a 未收到书面核对传票送达回执申请。')
        add(changed,'synthetic-b','EF-SUPPORT-B','审理经过：2025-01-04 trial_court 法院在民事裁定书中记载原告无正当理由未到庭，并按撤诉处理。')
        add(changed,'synthetic-b','EF-COUNTER-B','证据材料：2025-01-04 trial_court 原告已到庭。')
        cls.updated=public(changed)
    def test_complete_declaration_grammar_accepts_real_legal_wording_not_fragments(self):
        for statement,kind in [
          ('申请人提交书面申请核验本案开庭通知书送达回证','SERVICE_RECEIPT_REQUEST'),
          ('原告提交书面核验本案开庭通知送达凭证的申请','SERVICE_RECEIPT_REQUEST'),
          ('人民法院在《民事裁定书》中明确记载原告无正当理由未到庭，并按照撤诉处理','NONATTENDANCE_WITHDRAWAL_RECORD')]:
            self.assertEqual(ef._kind(statement),kind)
        for statement in ('原告未提交书面申请核验本案开庭通知送达回证','据称原告提交书面申请核验本案传票送达回证','法院在民事裁定书中转述原告未到庭并按撤诉处理','原告提交书面申请核验本案传票送达回证，法院是否收到仍未知','传票送达回执','法院在民事裁定书中记载原告已经到庭并按撤诉处理'):
            self.assertIsNone(ef._kind(statement))
    def test_existing_unverified_records_and_exact_typed_paths(self):
        r=self.base;d=dynamic(r);b=branches(r);self.assertGreaterEqual(len(b),760);self.assertEqual(len(r['origin_master_action_ledger']['actions']),6);self.assertEqual(len(d['source_lock']['original_responsibility_path_ids']),60)
        mm=models(r);self.assertEqual(len(mm),2)
        all_bound=[]
        for m in mm.values():
            md=m['definition'];state=md['original_recorded_content_status'];self.assertFalse(state['support_recorded']);self.assertFalse(state['countercontent_recorded']);self.assertFalse(state['actual_occurrence_or_actor_attribution_verified'])
            self.assertEqual(len(md['original_action_ids']),1)
            binds=md['downstream_route_bindings'];self.assertEqual(dict(Counter(b[x['branch_id']]['family'] for x in binds)),FAMILY_COUNTS)
            all_bound.extend(x['branch_id'] for x in binds)
            self.assertTrue(all(x['specific_binding']['original_action_id']==md['original_action_ids'][0] and x['constitutional_lookup_ids'] for x in binds))
            self.assertTrue(any(c['gained_conditional_review_option_ids'] or c['lost_conditional_review_option_ids'] for e in m['transitions'] for c in e['downstream_review_changes']))
            self.assertTrue(all(row['decision_owner']=='USER' and row['selected_branch_id'] is None and not row['actual_evidence_or_legal_effect_established'] for s in m['states'] for row in s['downstream_condition_reviews']))
        self.assertEqual(len(set(all_bound)),28)
        strict=[z for m in d['models'] for z in m['definition']['downstream_route_bindings'] if z['binding_kind']=='EXACT_DOSSIER_SELECTION_EVIDENCE_PROCEDURE_TASK']
        self.assertEqual(len(strict),14);self.assertEqual(dict(Counter(b[z['branch_id']]['family'] for z in strict)),FAMILY_COUNTS)
        self.assertTrue(all('SYN-ACT5' in z['specific_binding']['original_action_id'] for z in strict))
        self.assertGreaterEqual(d['downstream_route_delivery_index']['status_counts']['EXACT_TYPED_CONDITIONAL_REVIEW_CALCULATED'],92)
    def test_real_source_update_conflict_and_subject_context_separation(self):
        base=models(self.base);now=models(self.updated);self.assertEqual(set(base),set(now));self.assertNotEqual(dynamic(self.base)['source_lock']['corpus_sha256'],dynamic(self.updated)['source_lock']['corpus_sha256'])
        a=now['SERVICE_RECEIPT_REQUEST']['definition'];c=now['NONATTENDANCE_WITHDRAWAL_RECORD']['definition']
        self.assertTrue(a['original_recorded_content_status']['support_recorded']);self.assertFalse(a['original_recorded_content_status']['countercontent_recorded'])
        self.assertTrue(c['original_recorded_content_status']['support_recorded']);self.assertTrue(c['original_recorded_content_status']['countercontent_recorded']);self.assertTrue(c['original_recorded_content_status']['conflicting_recorded_content'])
        self.assertFalse(c['original_recorded_content_status']['actual_occurrence_or_actor_attribution_verified'])
        excluded=[r for r in a['source_observations'] if r['source_anchor']['doc_id'] in {'EF-OTHER-ACTOR','EF-CLAIM-ONLY'}];self.assertEqual(len(excluded),2);self.assertTrue(all(not r['kind'].startswith('EXACT_') and r['actor_id'] is None for r in excluded))
        self.assertEqual([x['initial'] for x in a['dimensions'][:3]],[[1],[0],[0]])
        self.assertEqual([x['initial'] for x in c['dimensions'][:3]],[[1],[0],[1]])
        for key in now:self.assertNotEqual(base[key]['states'][0]['downstream_review_receipt'],now[key]['states'][0]['downstream_review_receipt'])
    def test_incremental_forced_full_replay_both_original_and_updated(self):
        for r in (self.base,self.updated):
            d=dynamic(r);actors={a['actor_id'] for a in r['all_participant_actor_root']['participants']}
            for m in models(r).values():
                fresh=xi._explore(m['definition'],ef.dynamic_calculate,d['source_lock'],actors,m['related_existing_branch_ids'],m['budget'],force_full_provider_recompute=True)
                for field in ('state_id','downstream_condition_reviews','downstream_review_receipt'):
                    self.assertEqual([s[field] for s in m['states']],[s[field] for s in fresh['states']])
                self.assertEqual([e['downstream_review_changes'] for e in m['transitions']],[e['downstream_review_changes'] for e in fresh['transitions']]);self.assertEqual(fresh['metrics']['cached_provider_reuses'],0)

if __name__=='__main__':unittest.main()
