"""Anonymous exact-source limited execution, no real case identifiers or content."""
import base64,copy,unittest,sys,json,jsonschema
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import live_engine as live
import machine_context_corpus as mc
import xiantian_conductor as xi
import xiantian_evidence_feedback as ef
from test_documentary_dynamic_conduction import case,doc,CIV
from test_machine_original_intake import rec

OTHER='（2025）乙0101民初2号'
def inputs():
    c=case();a,b,_=c['documents'];unrelated=doc('SYN-UNRELATED',OTHER,'匿名民事裁定书',f'示范人民法院\n民事裁定书\n{OTHER}\n裁定如下：准许另案申请。')
    base={**c,'documents':[a,unrelated]};blocked=copy.deepcopy(b);blocked['body_complete']=False;blocked['body']+='\nUNVERIFIED-EXCLUSIVE-MARKER （2025）丙0101民初3号'
    mixed=copy.deepcopy(base);mixed['documents'].append(blocked)
    mixed['events']=[{'record_id':'PENDING-MIXED','actor_id':'MIXED','event_type':'FILE_APPEAL','source_ref':'SYN-COMP','evidence_refs':['SYN-CIV','SYN-COMP'],'description':'UNVERIFIED-EXCLUSIVE-MARKER'}]
    mixed['actors']={'UNVERIFIED-ACTOR':{'name':'不得进入','source_ref':'SYN-COMP','identity_verified':True,'identity_evidence_refs':['SYN-COMP']}}
    available=copy.deepcopy(base);available['documents'].append(copy.deepcopy(b))
    changed=copy.deepcopy(available);changed['documents'][-1]['body']=changed['documents'][-1]['body'].replace('2025年4月5日','2025年4月7日')
    return base,mixed,available,changed

def actions(r):return {x['action_id']:x for x in r['origin_master_action_ledger']['actions']}
def variants(r):return (r.get('documentary_source_review') or {}).get('date_variant_review_paths',[])
def preview_scope(c):
    with mc._RAW.extraction_epoch():return live._candidate_machine_scope(c)

class VerifiedCalculationScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base,cls.mixed,cls.available,cls.changed=inputs()
        cls.a=live.run_unified_case(cls.base);cls.b=live.run_unified_case(cls.mixed);cls.c=live.run_unified_case(cls.available);cls.d=live.run_unified_case(cls.changed)
    def test_bad_material_does_not_close_independent_paths_and_cannot_leak(self):
        r=self.b;t=r['claimant_terminal_delivery'];full=r['machine_calculation_scope'];self.assertFalse(full['full_machine_context_intake']['search_open']);self.assertTrue(r['machine_context_intake']['search_open'])
        self.assertEqual(full['full_machine_context_intake']['source_occurrence_ids'],['SYN-CIV','SYN-UNRELATED','SYN-COMP'])
        self.assertEqual(r['machine_context_intake']['source_occurrence_ids'],['SYN-CIV','SYN-UNRELATED'])
        self.assertEqual(actions(self.a),actions(r));self.assertEqual(self.a['responsibility_ledger'],r['responsibility_ledger'])
        self.assertEqual(0,len(variants(r)));self.assertFalse(r['full_dossier_origin_coverage']['complete'])
        self.assertFalse(any('UNVERIFIED-EXCLUSIVE-MARKER' in str(q) for q in r['origin_master_action_ledger']['actions']))
        self.assertNotIn('（2025）丙0101民初3号',[z['parsed']['normalized_docket'] for z in r['docket_procedure_intake']['dockets']])
        self.assertFalse(any('UNVERIFIED-ACTOR' in q['actor_id'] for q in r['all_participant_actor_root']['participants']))
        self.assertEqual(len(full['held_supplied_records']),2);self.assertEqual(full['original_supplied_input_preserved'],self.mixed)
        self.assertEqual(t['machine_calculation_scope'],full)
        live.validate_claimant_terminal_delivery(self.mixed,r,t)
        jsonschema.validate(t,json.loads((Path(__file__).resolve().parents[1]/'contracts/claimant-substantive-delivery.schema.json').read_text()))
    def test_add_replace_delete_real_dependency_affects_only_existing_relevant_source(self):
        self.assertEqual(variants(self.c)[0]['recorded_date_variants'],['2025-04-03','2025-04-05'])
        self.assertEqual(variants(self.d)[0]['recorded_date_variants'],['2025-04-03','2025-04-07'])
        for r in (self.c,self.d):
            for k,v in actions(self.a).items():
                current=actions(r)[k]
                for field in ('action_id','case_id','source_root','source_record_digest','occurred_at','original_human_context','actor_ids','evidence_refs','responsibility_exact_path_ids_by_domain'):self.assertEqual(v[field],current[field])
                if v['case_id']==OTHER:self.assertEqual(v,current)
            dyn=r['claimant_terminal_delivery']['xiantian_dynamic_conduction'];m=next(q for q in dyn['models'] if q['scope'].get('review_kind')=='DOCUMENTARY_DATE_VARIANTS')
            self.assertTrue(m['definition']['downstream_route_bindings']);self.assertTrue(any(x['gained_conditional_review_option_ids'] or x['lost_conditional_review_option_ids'] for e in m['transitions'] for x in e['downstream_review_changes']))
            fresh=xi._explore(m['definition'],ef.dynamic_calculate,dyn['source_lock'],{a['actor_id'] for a in r['all_participant_actor_root']['participants']},m['related_existing_branch_ids'],m['budget'],force_full_provider_recompute=True)
            self.assertEqual([s['downstream_condition_reviews'] for s in m['states']],[s['downstream_condition_reviews'] for s in fresh['states']]);self.assertEqual([e['downstream_review_changes'] for e in m['transitions']],[e['downstream_review_changes'] for e in fresh['transitions']]);self.assertEqual(fresh['metrics']['cached_provider_reuses'],0)
        self.assertEqual(variants(self.a),[]);self.assertEqual(variants(self.b),[])
    def test_whole_source_and_scope_tamper_refused(self):
        for field in ('full_corpus_sha256','calculation_corpus_sha256','held_supplied_records','calculation_source_occurrences'):
            with self.subTest(field=field):
                bad=dict(self.b);bad['machine_calculation_scope']=copy.deepcopy(self.b['machine_calculation_scope']);bad['machine_calculation_scope'][field]='tampered';t=dict(self.b['claimant_terminal_delivery']);t['machine_calculation_scope']=bad['machine_calculation_scope']
                with self.assertRaises(AssertionError):live.validate_claimant_terminal_delivery(self.mixed,bad,t)
    def test_empty_or_all_blocked_no_phantom_action(self):
        r=live.run_unified_case({'case_id':OTHER,'documents':[],'claim':'匿名程序条件导航'})
        self.assertEqual(r['origin_master_action_ledger']['actions'],[]);self.assertEqual(r['responsibility_ledger'],[]);self.assertTrue(r['claimant_terminal_delivery']['docket_navigation']['dockets'])
        jsonschema.validate(r['claimant_terminal_delivery'],json.loads((Path(__file__).resolve().parents[1]/'contracts/source-only-conditional-navigation.schema.json').read_text()))
        only={'claim':'匿名未知','documents':[self.mixed['documents'][-1]]};blocked=live.run_unified_case(only)
        self.assertFalse(blocked['claimant_terminal_delivery']['keyword_calculation_open']);self.assertNotIn('origin_master_action_ledger',blocked);self.assertTrue(live.validate_machine_context_blocked(only,blocked))
    def test_native_page_noncontiguous_no_ocr_or_broken_raw_identity(self):
        import fitz
        d=fitz.open();p=d.new_page();p.insert_text((60,60),'hidden page',color=(1,1,1));p=d.new_page();p.insert_text((60,60),'independent visible native text');raw=d.tobytes();d.close()
        src=rec(raw);c={'claim':'anonymous native-page scope','documents':[src]};x=preview_scope(c);scope=x[3];self.assertIsNotNone(scope)
        self.assertEqual(len(scope['calculation_source_occurrences']),1);m=scope['calculation_source_occurrences'][0];self.assertEqual(m['original_physical_page_number'],2);self.assertEqual(m['calculation_scope_kind'],'VERIFIED_NATIVE_PHYSICAL_PAGE_ONLY');self.assertFalse(scope['full_source_search_open'])
        self.assertNotIn('hidden page',x[0]['documents'][0]['body']);self.assertIn('independent visible native',x[0]['documents'][0]['body']);self.assertTrue(m['raw_sha256']);self.assertTrue(m['page_render_sha256']);
        c['documents'][0]['raw_sha256']='0'*64;self.assertIsNone(preview_scope(c)[3])
    def test_known_bad_source_root_and_relation_not_released(self):
        c=copy.deepcopy(self.mixed);c['case_family']={'identity_links':[{'identity_verified':True,'identity_evidence_refs':['SYN-COMP']}],'asserted_same_transaction':True,'origin_evidence_refs':['SYN-COMP'],'cases':[{'case_id':OTHER,'parent_case_id':CIV,'parent_stage_source_ref':'SYN-COMP'}]}
        p=preview_scope(c);f=p[0]['case_family'];self.assertNotIn('origin_evidence_refs',f);self.assertNotIn('asserted_same_transaction',f);self.assertFalse(f['identity_links']);self.assertNotIn('parent_case_id',f['cases'][0]);self.assertGreaterEqual(len(p[3]['held_supplied_records']),4)
if __name__=='__main__':unittest.main()
