"""Anonymous exact documentary scope, role and original-path controls."""
import copy, unittest, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import documentary_source_conduction as ds
import machine_context_corpus as mc
import procedural_foundation_audit as pfa
import continuity_conductor as cc
import constitutional_basis_graph as cb

A='（2025）甲0102法赔7号';B='（2025）甲01委赔8号';C='（2025）甲0102法赔9号';M='（2025）甲0102民初10号';E='（2025）甲0102执保11号';OTHER='（2025）甲01委赔监12号'
def d(id,cid,title,body):return {'doc_id':id,'source_root':id,'case_id':cid,'title':title,'body':body}
def parse(row):
    corpus=mc.build([row]);assert corpus['search_open'];return ds.source_reports(row,corpus['sources'][0]),corpus

def main_decision():return d('SYN-B',B,'匿名赔偿委员会决定书',f'甲地中级人民法院赔偿委员会\n决定书\n{B}\n赔偿请求人甲某不服甲地人民法院作出的{A}不予受理案件决定书，向本院赔偿委员会申请作出赔偿决定。\n决定如下：一、撤销甲地人民法院作出的{A}《不予受理案件决定书》；二、指令甲地人民法院作出决定。\n本决定为生效决定。')

class DocumentaryJurisdiction(unittest.TestCase):
    def test_explicit_operative_review_not_merits_or_same_transaction(self):
        q,corpus=parse(main_decision());links=q['links'];self.assertEqual({x['from_case_id'] for x in links},{A});self.assertTrue(any(x['link_kind']=='REQUEST_NONACCEPTANCE_REVIEW' for x in links));
        op=next(x for x in links if x['link_kind']=='REVIEW_SET_ASIDE_PRIOR_COMPENSATION_DECISION');self.assertIn('指令',op['source_anchor']['exact']);self.assertEqual(op['source_status'],'OPERATIVE_TEXT_REPORTED_NOT_EFFECT_OR_AUTHENTICITY');self.assertTrue(ds.checked_anchor(corpus,op['source_anchor']));scope=ds.relation_scope(op);self.assertTrue(scope['actual_court_region_level_special_matter_and_power_not_verified']);self.assertIn('merits',scope['not_inherited']);self.assertIn('party membership',scope['not_inherited']);self.assertTrue(any(x.get('article_keys')==['5','6','10'] for x in scope['law_locator_candidates']))
    def test_no_same_sentence_relation_from_adjacent_keyword(self):
        q,_=parse(d('SYN-X',C,'匿名决定书',f'甲地人民法院\n决定书\n{C}\n本院查阅案号{OTHER}。另案保全尚待审查。\n本院复核案号{E}。另有保全裁定。\n决定如下：不予赔偿。'));self.assertFalse(q['links']);
    def test_defense_relation_keeps_party_role(self):
        q,_=parse(d('SYN-X',B,'赔偿义务机关答辩状',f'我院曾在{E}案作出保全裁定。\n答辩人：甲地人民法院\n'));self.assertTrue(q['links']);self.assertTrue(all(x['source_status']=='PARTY_REPORTED_RELATION_PENDING_CORROBORATION' for x in q['links']));self.assertEqual(q['signer']['subject_shape'],'国家机关')
    def test_transfer_is_no_invented_target_docket(self):
        q,corp=parse(d('SYN-M',M,'民事裁定书',f'甲地人民法院\n民事裁定书\n{M}\n本院认为本案应由异地法院管辖。\n裁定如下：本案移送乙省乙市人民法院处理。\n审\n判\n员\n甲\n某\n二〇二五年二月三日\n书记员乙某'));scope=q['jurisdiction_scope_reports'][0];self.assertIsNone(scope['target_docket']);self.assertEqual(scope['reported_transferee_court'],'乙省乙市人民法院');self.assertTrue(ds.checked_anchor(corp,scope['source_anchor']));self.assertEqual(q['signer']['role'],'审判员');self.assertEqual(q['signer']['name'],'甲某');self.assertIn('\n',q['signer']['anchor']['exact']);self.assertEqual(q['signer']['signing_date'],'2025-02-03')
    def test_stage_does_not_inherit_other_case_action_paths(self):
        q,_=parse(main_decision());ref=next(q for q in q['links'] if q['link_kind']=='REVIEW_SET_ASIDE_PRIOR_COMPENSATION_DECISION');ref['jurisdiction_scope']=ds.relation_scope(ref);ref['link_id']='SYN-REL'
        act=lambda id,cid,doc,txt:{'action_id':id,'case_id':cid,'evidence_refs':[doc],'original_human_context':txt,'source_root':doc}
        actions={a['action_id']:a for a in [act('old',A,'SYN-A',f'{A} 不予受理决定书'),act('unrelated',A,'SYN-U','另一次保全行为'),act('receipt',B,'SYN-B','决定如下'),act('other',B,'SYN-O','其他事项')]}
        ev={k:{'exact_event_liability_links':{d:[d+':'+k] for d in cc.DOMAINS}} for k in actions};family={'case_matrix':[{'case_id':A},{'case_id':B}],'proceeding_links':[ref],'origin_status':'UNLINKED_REVIEW_PENDING'}
        scope=cc._project_case_links(family,actions,ev)[0]
        self.assertEqual(scope['source_action_ids'],['old']);self.assertEqual(scope['target_action_ids'],['receipt']);self.assertTrue(scope['scope_limited_to_exact_source_document_actions_not_whole_docket']);self.assertTrue(all('unrelated' not in s and 'other' not in s for v in scope['exact_liability_path_ids_by_domain'].values() for s in v));self.assertFalse(scope['documentary_stage_link_verified']);self.assertTrue(scope['no_personal_mandate_automatically_inherited'])
    def test_exact_split_signature_and_public_member_conditional_no_organization_membership(self):
        text=f'甲地人民法院\n民事裁定书\n{M}\n裁定如下：本案移送乙省乙市人民法院处理。\n审\n判\n员\n甲\n某\n二〇二五年二月三日\n书记员乙某';row=d('SYN-S',M,'民事裁定书',text);q,corp=parse(row)
        actor='SYN-MEMBER';act={'action_id':'SYN-ACT','case_id':M,'source_record_digest':'exact','actor_ids':[actor],'occurred_at':'2025-02-03','evidence_refs':['SYN-S']}
        sig={'case_id':M,'actor_id':actor,'original_action_id':'SYN-ACT','original_action_digest':'exact','actor_role_report':q['signer']}
        result={'documentary_source_review':{'source_signature_role_bindings':[sig]},'docket_procedure_intake':{'dockets':[{'parsed':{'normalized_docket':M}}]}}
        v=cb.subject_reviews({'case_id':M},result,{'machine_context_intake':corp},act)[0];self.assertTrue(v['source_reported_public_office_condition']);self.assertTrue(v['default_member_scenario_auto_expanded']);self.assertEqual(v['party_membership_state'],'PARTY_MEMBERSHIP_UNKNOWN_NOT_INFERRED');self.assertFalse(v['actual_party_membership_decided']);
        bad=copy.deepcopy(sig);bad['original_action_digest']='wrong';result['documentary_source_review']['source_signature_role_bindings']=[bad];self.assertFalse(cb.subject_reviews({'case_id':M},result,{'machine_context_intake':corp},act)[0]['default_member_scenario_auto_expanded'])
        answer=d('SYN-D',M,'赔偿义务机关答辩状',f'我院曾在{E}案作出保全裁定。\n答辩人：甲地人民法院\n');a,oc=parse(answer);sig['actor_role_report']=a['signer'];result['documentary_source_review']['source_signature_role_bindings']=[sig];v=cb.subject_reviews({'case_id':M},result,{'machine_context_intake':oc},{**act,'evidence_refs':['SYN-D']})[0];self.assertTrue(v['governance_entity_condition']);self.assertFalse(v['default_member_scenario_auto_expanded']);self.assertTrue(v['governance_entity_personnel_membership_scenario']['auto_consider_personnel_member_conditions']);self.assertEqual(v['party_membership_state'],'ENTITY_HAS_NO_INDIVIDUAL_PARTY_MEMBERSHIP_ASSIGNMENT')

if __name__=='__main__':unittest.main()
