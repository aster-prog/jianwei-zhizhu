"""独立验收宪法树轻量反查、版本界限及具源主体条件；全部案情为合成。"""
import copy
import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from test_downstream_delivery import baseline, terminal, branches
from test_xiantian_dynamic_balance import public
from test_docket_first_main_controller import docket, profile_row, record
from test_dossier_responsibility_review import live
import constitutional_basis_graph as cb
import authority_universe as authority
import docket_intake as di
import machine_context_corpus as mc

ROOT=Path(__file__).resolve().parents[1]
DOMAINS={'PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL'}

def registry():
    return json.loads((ROOT/'rules/authority_universe.json').read_text(encoding='utf-8'))

def articleids(version):
    return {cb.article_key(a['article_id']):a for a in version['articles']}

def legal_catalog():
    return cb.validate_catalog(registry()['law_source_tree'])

class ConstitutionalCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=legal_catalog();cls.L=cb.Lookup(cls.catalog)

    def test_single_light_catalog_and_official_domains(self):
        tree=registry()['law_source_tree']
        self.assertTrue(tree.get('operative_basis_catalog'))
        c=self.catalog
        def walk(v):
            if isinstance(v,dict):
                self.assertNotIn('article_text',v)
                for x in v.values():walk(x)
            elif isinstance(v,list):
                for x in v:walk(x)
        walk(c)
        self.assertTrue(c['versions']);self.assertTrue(c['instruments'])
        manifest=tree['operative_basis_catalog']
        self.assertEqual(hashlib.sha256((ROOT/manifest['resource']).read_bytes()).hexdigest(),manifest['sha256'])
        for v in c['versions']:
            if not v.get('raw_sha256'):continue
            self.assertTrue(cb.exact_catalog_official_url(v['official_url']))
            self.assertRegex(v['raw_sha256'],r'^[0-9a-f]{64}$')
        for u in ('https://www.samr.gov.cn.evil.test/','http://www.samr.gov.cn/',
                  'https://u'+'@'+'www.samr.gov.cn/','https://ipc.court.gov.cn:443/',
                  'https://unlisted.court.gov.cn/','https://example.test/'):
            self.assertFalse(cb.exact_catalog_official_url(u))
            with self.assertRaises(ValueError):authority._official_url(u)
        for iid in ('INST:050','INST:052','INST:053','INST:054'):
            self.assertTrue(self.L.inst[self.L.canonical(iid)]['node_id'].startswith('PRC_PARTY_'))
        self.assertFalse(self.L.inst['INST:004']['node_id'].startswith('PRC_PARTY_'))

    def test_all_fourteen_registered_routes_without_document_keywords(self):
        existing={r['route_id'] for r in registry()['routes']}
        self.assertEqual(len(existing),14)
        self.assertTrue(existing<=set(self.catalog['existing_route_basis']))
        for rid in sorted(existing):
            with self.subTest(route=rid):
                # Empty law metadata, no lexical evidence, exact registered route ID only.
                refs=cb._metadata_lookup({'authority_and_behavior_time_version':{}},{'candidate_route':rid},self.L)
                self.assertTrue(refs)
                for iid,ref in refs.items():
                    self.assertTrue(self.L.inst[iid]['title_zh'])
                    row=self.L.find(iid,sorted(ref['keys']),'2026-12-25')
                    self.assertTrue(row['official_search_entry'])
                    self.assertTrue(row['name_not_same_as_established_legal_applicability'])
                    self.assertTrue(all(v['actual_applicability_or_penalty_not_determined'] for v in row['version_candidates']))
        fraud=cb._metadata_lookup({}, {'candidate_route':'CRIMINAL_FRAUD_266'},self.L)
        litigation=cb._metadata_lookup({}, {'candidate_route':'CRIMINAL_FALSE_LITIGATION_307_1'},self.L)
        civil=cb._metadata_lookup({}, {'candidate_route':'CIVIL_ORGANIZATION_ATTRIBUTION'},self.L)
        gov=cb._metadata_lookup({}, {'candidate_route':'ORGANIZATION_SUPERVISION'},self.L)
        self.assertIn('266',fraud['INST:004']['keys'])
        self.assertIn('307-1',litigation['INST:004']['keys'])
        self.assertTrue({'170','172','1191'}<=civil['INST:003']['keys'])
        self.assertEqual(self.L.inst['INST:015']['title_zh'],'中华人民共和国监察法')
        self.assertIn('INST:015',gov)

    def _boundary(self,iid,before,after,old_from,new_from,old_key,new_key):
        versions=self.L.versions[self.L.canonical(iid)]
        old=next(v for v in versions if v['effective_from']==old_from)
        new=next(v for v in versions if v['effective_from']==new_from)
        self.assertEqual(old['effective_until_exclusive'],after)
        self.assertEqual(self.L.version_status(old,before),'WITHIN_RECORDED_VERSION_WINDOW_CANDIDATE_NOT_APPLICABILITY')
        self.assertEqual(self.L.version_status(new,before),'BEFORE_THIS_VERSION_EFFECTIVE_HISTORICAL_OR_TRANSITION_REVIEW')
        self.assertEqual(self.L.version_status(old,after),'ON_OR_AFTER_RECORDED_SUCCESSOR_REVIEW_TRANSITION')
        self.assertIn(self.L.version_status(new,after),('WITHIN_RECORDED_VERSION_WINDOW_CANDIDATE_NOT_APPLICABILITY','ON_OR_AFTER_RECORDED_EFFECTIVE_DATE_SUBSEQUENT_CHANGES_AND_TRANSITION_PENDING'))
        self.assertIn(old_key,articleids(old))
        self.assertIn(new_key,articleids(new))
        row=self.L.find(iid,[old_key,new_key],after)
        self.assertTrue(row['name_not_same_as_established_legal_applicability'])
        self.assertTrue(all(v['actual_applicability_or_penalty_not_determined'] for v in row['version_candidates']))
        return old,new

    def test_timing_and_old_new_number_public_order(self):
        old,new=self._boundary('INST:010','2025-12-31','2026-01-01','2013-01-01','2026-01-01','77','90')
        self.assertTrue(articleids(old)['77']['article_sha256'])
        self.assertTrue(articleids(new)['90']['article_sha256'])
        self.assertNotEqual(articleids(old)['77']['article_sha256'],articleids(new)['90']['article_sha256'])
        penalty=self.L.find('INST:008',['37'],'2026-01-01')
        self.assertTrue(any(x['article_key']=='37' and x['article_sha256_at_catalog_check'] for v in penalty['version_candidates'] for x in v['article_locators']))

    def test_timing_and_old_new_number_supervision(self):
        self._boundary('INST:015','2025-05-31','2025-06-01','2018-03-20','2025-06-01','35','38')

    def test_timing_and_old_new_civil_procedure(self):
        # Historic and current editions remain separate, even where an old
        # locator is known but its independently verified article text is not.
        old,new=self._boundary('INST:006','2023-12-31','2024-01-01','2022-01-01','2024-01-01','207','211')
        self.assertNotEqual(old['version_id'],new['version_id'])

    def test_pending_names_never_become_unverified_article_text(self):
        # At minimum a deliberately unavailable article cannot be promoted just
        # because the instrument is known; use absurd ordinal as parser control.
        row=self.L.find('INST:004',['99999'],'2026-12-25')
        self.assertEqual(row['title_zh'],'中华人民共和国刑法')
        self.assertTrue(row['official_search_entry'])
        self.assertTrue(row['version_candidates'])
        for v in row['version_candidates']:
            self.assertIsNone(v['article_locators'][0]['article_sha256_at_catalog_check'])
            self.assertEqual(v['article_locators'][0]['source_locator_status'],'ARTICLE_OR_VERSION_LOCATOR_PENDING')
        pending=[i for i in self.catalog['instruments'] if not self.L.versions[i['instrument_id']]]
        for ins in pending[:3]:
            row=self.L.find(ins['instrument_id'],[],'2026-12-25')
            self.assertTrue(row['title_zh']);self.assertTrue(row['official_search_entry'])
            self.assertEqual(row['source_status'],'NAMED_NORM_OFFICIAL_ORIGINAL_AND_VERSION_PENDING')

    def test_other_jurisdiction_named_entry_condition_not_assumed(self):
        entries=cb._jurisdiction_entries({'forum':'MAINLAND'},self.catalog)
        self.assertTrue({'HKSAR','MACAU','TAIWAN','UK','INTERNATIONAL'}<={e['jurisdiction'] for e in entries})
        for e in entries:
            if e['jurisdiction']!='MAINLAND':
                self.assertEqual(e['case_scope_status'],'JURISDICTION_CONNECTION_REQUIRED_NOT_ASSUMED')
        hk=cb._jurisdiction_entries({'actual_forum':'HKSAR'},self.catalog)
        self.assertTrue(any(e['case_scope_status']=='USER_DECLARED_FORUM_CONDITION_NOT_ADJUDICATED' and e['jurisdiction']=='HKSAR' for e in hk))
        self.assertTrue(all(e['case_scope_status']=='JURISDICTION_CONNECTION_REQUIRED_NOT_ASSUMED' for e in hk if e['jurisdiction']!='HKSAR'))

class OnDemandSourceProtocol(unittest.TestCase):
    def setUp(self):
        # Pure parser/receipt control, never real statutory text. The known
        # official registry URL is fixed; a synthetic local catalog holds the
        # exact hash of the supplied test bytes, not a purported official law.
        self.url='https://ipc.court.gov.cn/zh-cn/news/view-6231.html'
        self.article='第五十二条 合成解析验证文字，不是真实法律条文。'
        self.raw=('<html><body><h1>中华人民共和国民事诉讼法</h1><p>2023年9月1日修正，自2024年1月1日起施行。</p><p>'+self.article+'</p><p>第五十三条 合成另一条。</p></body></html>').encode()
        self.version={'instrument_id':'INST:006','node_id':'PRC_NATIONAL_LAW','title_zh':'中华人民共和国民事诉讼法','version_id':'TEST-VERSION',
            'official_url':self.url,'issuer':'合成解析验证','published_date':'2023-09-01','effective_from':'2024-01-01',
            'effective_until_exclusive':None,'source_status':'SYNTHETIC_PARSER_PROTOCOL','raw_sha256':hashlib.sha256(self.raw).hexdigest(),
            'articles':[{'article_id':'第五十二条','locator':'synthetic parser fixture','article_sha256':hashlib.sha256(self.article.encode()).hexdigest(),'source_status':'SYNTHETIC_PARSER_PROTOCOL'}],'channels':[]}
        self.lookup=cb.Lookup({'instruments':[{'instrument_id':'INST:006','node_id':'PRC_NATIONAL_LAW','title_zh':'中华人民共和国民事诉讼法','official_index':self.url}],
                               'versions':[self.version],'aliases':{},'registry_bridges':[]})
    def test_exact_on_demand_receipt_fingerprint(self):
        got=[]
        def transport(u,method,body,headers):
            got.append(u);return self.raw
        r=cb.resolve_registered_article('INST:006','第五十二条','2026-12-25','TEST-VERSION',transport=transport,lookup=self.lookup)
        self.assertEqual(got,[self.url])
        self.assertEqual(r['version_id'],'TEST-VERSION')
        self.assertTrue(r['catalog_original_hash_equal'])
        rec=r['actual_official_article_receipt']
        self.assertEqual(rec['original_sha256'],hashlib.sha256(self.raw).hexdigest())
        self.assertEqual(rec['article_sha256'],hashlib.sha256(rec['article_text'].encode()).hexdigest())
        self.assertTrue(r['actual_applicability_not_inferred'])

    def test_wrong_version_article_or_different_title_never_verified(self):
        calls=[]
        def wrong(u,*args):
            calls.append(u);return self.raw.replace('中华人民共和国民事诉讼法'.encode(),'中华人民共和国刑事诉讼法'.encode())
        with self.assertRaises(ValueError):cb.resolve_registered_article('INST:006','第五十二条','2026-12-25','WRONG-VERSION',transport=wrong,lookup=self.lookup)
        with self.assertRaises(ValueError):cb.resolve_registered_article('INST:005','第五十二条','2026-12-25',transport=wrong,lookup=self.lookup)
        self.assertFalse(calls)
        r=cb.resolve_registered_article('INST:006','第五十二条','2026-12-25','TEST-VERSION',transport=wrong,lookup=self.lookup)
        # Exact title/version corpus mismatch cannot produce an accepted
        # concrete article receipt under the requested name and version.
        self.assertFalse(r.get('catalog_original_hash_equal',False))
        self.assertFalse(r.get('actual_official_article_receipt'))
        # A judicial interpretation contains the statute title, but is a
        # different instrument and numbering universe.
        other_title='最高人民法院关于适用《中华人民共和国民事诉讼法》的解释'
        other_bytes=self.raw.replace('中华人民共和国民事诉讼法'.encode(),other_title.encode())
        other=cb.resolve_registered_article('INST:006','第五十二条','2026-12-25','TEST-VERSION',transport=lambda *a:other_bytes,lookup=self.lookup)
        self.assertFalse(other.get('actual_official_article_receipt'))
        missing=cb.resolve_registered_article('INST:006','第九十九条','2026-12-25','TEST-VERSION',transport=lambda *a:self.raw,lookup=self.lookup)
        self.assertFalse(missing.get('actual_official_article_receipt'))


    def test_gzip_official_response_keeps_original_byte_fingerprint(self):
        import gzip
        raw=gzip.compress(self.raw,mtime=0)
        self.version['raw_sha256']=hashlib.sha256(raw).hexdigest()
        r=cb.resolve_registered_article('INST:006','第五十二条','2026-12-25','TEST-VERSION',transport=lambda *a:raw,lookup=self.lookup)
        self.assertTrue(r['catalog_original_hash_equal'])
        rec=r['actual_official_article_receipt']
        self.assertEqual(rec['original_sha256'],hashlib.sha256(raw).hexdigest())
        self.assertEqual(rec['article_sha256'],hashlib.sha256(rec['article_text'].encode()).hexdigest())

    def test_last_article_not_contaminated_by_website_footer(self):
        raw=('<html><body><h1>中华人民共和国民事诉讼法</h1><p>'+self.article+
             '</p><div>扫一扫在手机打开当前页</div><div>分享到:</div><div>主办：合成门户</div><div>京ICP备00000000号</div></body></html>').encode()
        self.version['raw_sha256']=hashlib.sha256(raw).hexdigest()
        r=cb.resolve_registered_article('INST:006','第五十二条','2026-12-25','TEST-VERSION',transport=lambda *a:raw,lookup=self.lookup)
        rec=r['actual_official_article_receipt']
        self.assertEqual(rec['article_text'],self.article)
        self.assertEqual(rec['article_sha256'],hashlib.sha256(self.article.encode()).hexdigest())

    def test_changed_page_same_title_only_version_pending(self):
        changed=self.raw.replace('合成解析验证文字'.encode(),'合成页面变化文字'.encode())
        r=cb.resolve_registered_article('INST:006','第五十二条','2026-12-25','TEST-VERSION',transport=lambda *a:changed,lookup=self.lookup)
        self.assertFalse(r.get('catalog_original_hash_equal',False))
        self.assertEqual(r['retrieval_status'],'OFFICIAL_ARTICLE_TEXT_RETURNED_CATALOG_VERSION_IDENTITY_PENDING')
        self.assertTrue(r['actual_applicability_not_inferred'])

    def test_forged_receipt_article_id_and_raw_identity_rejected(self):
        r=cb.resolve_registered_article('INST:006','第五十二条','2026-12-25','TEST-VERSION',transport=lambda *a:self.raw,lookup=self.lookup)
        q={'instrument_id':'INST:006','article_id':'第五十二条','version_id':'TEST-VERSION','occurrence_date':'2026-12-25'}
        case={'constitutional_article_requests':[q],'official_law_fetch_mode':'LIVE_LIMITED'}
        recorded={'request':{'instrument_id':'INST:006','article_key':'52','version_id':'TEST-VERSION','occurrence_date':'2026-12-25','branch_id':None},'result':r,
                  'independent_on_demand_not_automatic_branch_application':True}
        self.assertEqual(cb._requested_receipts(case,self.lookup,False,[recorded]),[recorded])
        for bad in ('wrong_article','wrong_raw'):
            forged=copy.deepcopy(recorded);receipt=forged['result']['actual_official_article_receipt']
            if bad=='wrong_article':
                receipt['article_id']='第五十三条';receipt['article_text']='第五十三条 合成另一条。'
                receipt['article_sha256']=hashlib.sha256(receipt['article_text'].encode()).hexdigest()
            else:receipt['original_sha256']='f'*64
            with self.subTest(bad=bad),self.assertRaises(AssertionError):
                cb._requested_receipts(case,self.lookup,False,[forged])

class SubjectConditions(unittest.TestCase):
    def scenario(self,office='人民警察',reported=None,exception=None,entity=False,wrong_case=False,report_value=None):
        case_id=docket('民初')
        name='合成机构甲' if entity else '合成自然人甲'
        form='机关法人' if entity else '自然人'
        body=f'{name}，主体形态为{form}。\n{name}，岗位记载为{office}。'
        if reported:body+=f'\n{name}，党籍资料记载为{reported}。'
        d=record('SYN-SUBJECTS',docket('民初',2) if wrong_case else case_id,body)
        d.update(body_complete=True,page_count=1,read_page_count=1)
        fields=[('legal_subject_nature',form,f'{name}，主体形态为{form}'),
                ('statutory_office',office,f'{name}，岗位记载为{office}')]
        if reported:fields.append(('political_affiliation',report_value or reported,f'{name}，党籍资料记载为{reported}'))
        c={'case_id':case_id,'actual_forum':'MAINLAND','actors':{'p':{'name':name,'role':'被告'}},'documents':[d],
           'actor_profile_evidence':[profile_row('p',f,v,d,name,exact=s,observed_at='2026-12-25') for f,v,s in fields]}
        if exception:c['actors']['p']['political_affiliation']=exception
        corpus=mc.build([d]);self.assertTrue(corpus['search_open']);self.assertTrue(mc.verify(corpus,[d]))
        intake=di._profiles_input(c,[d])
        root={'participants':[{'actor_id':'SYN-CANONICAL-P','case_roles':[{'case_id':'','local_actor_id':'p'}]}]}
        result={'docket_subject_review':di.bind_subject_profiles(intake,root)}
        action={'actor_ids':['SYN-CANONICAL-P'],'case_id':case_id,'occurred_at':'2026-12-25'}
        rows=cb.subject_reviews(c,result,{'machine_context_intake':corpus},action)
        self.assertEqual(len(rows),1)
        return rows[0]

    def _neutral(self,row):
        self.assertFalse(row['actual_party_membership_decided'])
        self.assertIsNone(row['political_affiliation_probability'])
        self.assertTrue(row['public_state_law_and_disciplinary_basis_separate'])
        self.assertTrue(row['member_condition_branch']['no_party_discipline_applied_to_entity_or_unproved_person'])
        self.assertEqual(row['nonmember_condition_branch']['instruction'],'KEEP_INDEPENDENT_NATIONAL_LAW_AND_NONPARTY_OPTIONS')
        self.assertEqual(row['user_decision']['decision_owner'],'USER')

    def test_do_not_truncate_a_qualifier_or_assign_another_person(self):
        for wording in ('党员身份不明','合成乙为党员','非中共正式党员','党员，尚待核实','党员一事存疑'):
            with self.subTest(wording=wording):
                row=self.scenario(reported=wording,report_value='党员')
                self.assertEqual(row['party_membership_state'],'PARTY_MEMBERSHIP_UNKNOWN_NOT_INFERRED')
                self._neutral(row)

    def test_same_person_source_member_nonmember_unknown_and_owner_exception(self):
        for office in ('人民警察','现役军人'):
            with self.subTest(office=office):
                member=self.scenario(office,'党员');non=self.scenario(office,'非党员')
                unknown=self.scenario(office);exception=self.scenario(office,exception='非党员')
                self.assertEqual(member['party_membership_state'],'MEMBER_SOURCE_REPORT_NOT_ADJUDICATED_TIME_CHECK')
                self.assertEqual(non['party_membership_state'],'NONMEMBER_SOURCE_REPORT_NOT_ADJUDICATED_TIME_CHECK')
                self.assertEqual(unknown['party_membership_state'],'PARTY_MEMBERSHIP_UNKNOWN_NOT_INFERRED')
                self.assertEqual(exception['party_membership_state'],'PARTY_MEMBERSHIP_UNKNOWN_NOT_INFERRED')
                self.assertTrue(member['default_member_scenario_auto_expanded'])
                self.assertTrue(unknown['default_member_scenario_auto_expanded'])
                self.assertFalse(non['default_member_scenario_auto_expanded'])
                self.assertFalse(exception['default_member_scenario_auto_expanded'])
                self.assertTrue(exception['user_explicit_nonmember_scenario_input'])
                self.assertFalse(exception['party_membership_source_reports'])
                for row in (member,non,unknown,exception):
                    self._neutral(row)
                    self.assertEqual(row['actor_id'],'SYN-CANONICAL-P')
    def test_negative_membership_source_not_used_as_positive_substring(self):
        for source in ('非党员','非中共党员','非中国共产党党员'):
            row=self.scenario('人民警察',source,report_value='党员')
            self.assertNotEqual(row['party_membership_state'],'MEMBER_SOURCE_REPORT_NOT_ADJUDICATED_TIME_CHECK')
            self._neutral(row)

    def test_exact_single_case_root_profile_bridge_never_cross_case(self):
        # Actual public entry exposed a root profile under a literal local ID
        # and a distinct action actor under the same case-qualified local ID.
        case_id=docket('民初');local='SYN-LOCAL';aid=case_id+'::'+local
        body='合成身份甲，岗位记载为人民警察。\n合成身份甲，党籍资料记载为党员。'
        d=record('SYN-ROOT-ID',case_id,body)
        reports={}
        for f,value,line in [('statutory_office','人民警察',body.splitlines()[0]),('political_affiliation','党员',body.splitlines()[1])]:
            start=body.index(line);reports[f]={'observations':[{'value':value,'doc_id':d['doc_id'],'start':start,'end':start+len(line),'source_span_verified':True,'exact_sha256':hashlib.sha256(line.encode()).hexdigest()}]}
        root={'actor_id':local,'case_ids':[''],'case_roles':[{'case_id':'','local_actor_id':local,'source_field':'actors'}],'fields':reports}
        canonical={'actor_id':aid,'case_ids':[case_id],'case_roles':[{'case_id':case_id,'local_actor_id':local,'source_field':'events'}],'fields':{}}
        case={'case_id':case_id,'actual_forum':'MAINLAND','actors':{local:{'name':'合成身份甲'}}}
        result={'docket_subject_review':{'actor_profiles':[root,canonical]},'docket_procedure_intake':{'dockets':[{'parsed':{'normalized_docket':case_id}}]}}
        terminal0={'machine_context_intake':{'sources':[{'doc_id':d['doc_id'],'case_id':case_id,'machine_fields':[{'field':'body','exact_supplied_text':body}]}]}}
        action={'actor_ids':[aid],'case_id':case_id,'occurred_at':'2026-12-25'}
        row=cb.subject_reviews(case,result,terminal0,action)[0]
        self.assertTrue(row['default_member_scenario_auto_expanded']);self.assertTrue(row['exact_root_case_profile_binding']);self.assertEqual(row['party_membership_state'],'MEMBER_SOURCE_REPORT_NOT_ADJUDICATED_TIME_CHECK')
        other=copy.deepcopy(terminal0);other['machine_context_intake']['sources'][0]['case_id']=docket('民初',2)
        row=cb.subject_reviews(case,result,other,action)[0];self.assertFalse(row['default_member_scenario_auto_expanded']);self.assertFalse(row['party_membership_source_reports'])
        wrong=copy.deepcopy(case);wrong['case_id']=docket('民初',2)
        row=cb.subject_reviews(wrong,result,terminal0,action)[0];self.assertIsNone(row['exact_root_case_profile_binding']);self.assertFalse(row['default_member_scenario_auto_expanded'])

    def test_entity_no_party_assignment_or_cross_case_source_promotion(self):
        entity=self.scenario('公安机关','党员',entity=True)
        self.assertEqual(entity['party_membership_state'],'ENTITY_HAS_NO_INDIVIDUAL_PARTY_MEMBERSHIP_ASSIGNMENT')
        self.assertFalse(entity['party_membership_source_reports'])
        self.assertFalse(entity['default_member_scenario_auto_expanded'])
        self._neutral(entity)
        cross=self.scenario('人民警察','党员',wrong_case=True)
        self.assertFalse(cross['source_reported_public_office_condition'])
        self.assertFalse(cross['party_membership_source_reports'])
        self.assertFalse(cross['default_member_scenario_auto_expanded'])

class ConstitutionalRealCLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case=baseline();cls.r=public(cls.case);cls.t=terminal(cls.r)
        cls.tree=cls.t['constitutional_authority_reverse']
    def test_original_seventeen_documents_760_branches_and_three_domains(self):
        r,t,g=self.r,self.t,self.tree
        self.assertEqual(r['machine_context_intake']['doc_count'],17)
        old=branches(r);self.assertEqual(len(old),760)
        self.assertEqual(len(t['user_decision_delivery']['families_and_counts']),43)
        self.assertEqual({x['domain'] for x in r['responsibility_ledger']},DOMAINS)
        self.assertEqual(len(r['origin_master_action_ledger']['actions']),6)
        self.assertEqual(len(r['responsibility_ledger']),60)
        ingress=r['law_source_tree_network']['operative_basis_ingress']
        master={a['action_id']:a for a in r['origin_master_action_ledger']['actions']}
        self.assertEqual({a['action_id'] for a in ingress['per_original_action']},set(master))
        self.assertTrue(ingress['no_new_fact_or_responsibility_ledger'])
        self.assertEqual(g['upstream_tree_ingress_sha256'],cb.digest(ingress))
        route_ids={a['route_id'] for a in registry()['routes']}
        for a in ingress['per_original_action']:
            self.assertTrue(route_ids<=set(a['all_existing_route_names_available_without_keyword_hit']))
            self.assertEqual(a['original_path_ids_by_domain'],master[a['action_id']]['responsibility_exact_path_ids_by_domain'])
        rows={x['branch_id']:x for x in g['branch_reverse_rows']}
        self.assertEqual(set(rows),set(old))
        self.assertTrue(g['coverage']['all_branch_names_or_named_pending_entries_preserved'])
        L=cb.Lookup(legal_catalog())
        for bid,row in rows.items():
            b=old[bid]
            self.assertEqual(row['source_reference'],b['source_reference'])
            self.assertEqual(row['original_action_ids'],[a['action_id'] for a in b['original_actions']])
            self.assertTrue(row['source_legal_lookup_refs'])
            self.assertTrue(row['not_a_decision_or_legal_applicability'])
            self.assertIsNone(row['user_decision']['selected_branch_id'])
            for ref in row['source_legal_lookup_refs']:
                iid=ref['instrument_id']
                self.assertEqual(iid,L.canonical(iid))
                self.assertEqual(ref['title_zh'],L.inst[iid]['title_zh'])
                node=g['named_version_article_lookup_registry'][ref['lookup_id']]
                self.assertEqual(node['instrument_id'],iid)
                self.assertTrue(node['official_search_entry'])
                self.assertTrue(node['name_not_same_as_established_legal_applicability'])
        self.assertTrue(g['coverage']['no_global_law_exhaustiveness_claim'])

    def test_actual_validator_rejects_changed_both_receipt_copies(self):
        r,t=self.r,self.t
        refs=[r['constitutional_authority_reverse']['branch_reverse_rows'][0]['source_legal_lookup_refs'][0],
              t['constitutional_authority_reverse']['branch_reverse_rows'][0]['source_legal_lookup_refs'][0]]
        old=[x['title_zh'] for x in refs]
        try:
            for x in refs:x['title_zh']='SYN-故意替换的错误法律名称'
            with self.assertRaisesRegex(AssertionError,'CONSTITUTIONAL_REVERSE_'):
                live.validate_claimant_terminal_delivery(self.case,r,t)
        finally:
            for x,value in zip(refs,old):x['title_zh']=value

if __name__=='__main__':unittest.main()
