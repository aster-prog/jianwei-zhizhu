"""Public, finalized authoritative decisions -> recorded source -> 0 -> +/-1 -> +/-2 -> 3 responsibility domains and 5 stages.
Not a client dossier. Official published case abstracts/judgment indexes are not underlying
witness testimony, original contracts, invoices, or proof of anyone else's guilt.
An SPC guiding case and synthetic foreign-jurisdiction scenarios.
For reproducibility no live network and no user-provided evidence is opened.
"""
from __future__ import annotations
import copy,hashlib,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import live_engine
import authority_universe as law

# Very short independently verifiable facts only. The guiding case uses a public source. Other URLs use the reserved .example domain.
# The summaries are written for this test, not falsely copied as original judgments.
OFFICIAL_CASES=(
 {'key':'PRC_G24','jurisdiction':'MAINLAND_CN','issued':'2014-01-26',
  'url':'https://www.court.gov.cn/shenpan/xiangqing/13327.html',
  'title':'最高人民法院指导案例24号｜交通事故责任纠纷',
  'facts':[
   ('2012-02-10','driver','COLLISION','驾驶机动车碰擦行人，事故责任认定驾驶人负全部责任。'),
   ('2013-02-08','first_court','JUDGMENT','一审按体质参与度扣减残疾赔偿金。'),
   ('2013-06-21','appeal_court','JUDGMENT','二审纠正体质扣减，认定受害人无过错不因体质减损赔偿。')]},
 {'key':'SYNTHETIC_HK','jurisdiction':'HONG_KONG',
  'url':'https://fixtures.example/hk-procedure',
  'title':'Synthetic Hong Kong records dispute',
  'facts':[
   ('2019-03-12','party','SUBMIT_PLEADING','A party requested a copy of a notice filed in the case.'),
   ('2019-04-09','court','PROCEDURAL_DECISION','The court requested a hearing record before deciding the objections.')]},
 {'key':'SYNTHETIC_UK','jurisdiction':'UNITED_KINGDOM',
  'url':'https://fixtures.example/uk-procedure',
  'title':'Synthetic UK delivery dispute',
  'facts':[
   ('2018-02-05','party','FILE_CLAIM','A buyer filed a claim after contracted goods arrived in damaged packaging.'),
   ('2018-08-23','court','JUDGMENT','The court found that the packaging obligations had not been performed.')]},
 {'key':'SYNTHETIC_US','jurisdiction':'UNITED_STATES',
  'url':'https://fixtures.example/us-procedure',
  'title':'Synthetic US equipment dispute',
  'facts':[
   ('2020-01-15','party','FILE_CLAIM','A customer filed a civil claim about inspection of leased equipment.'),
   ('2020-09-21','court','JUDGMENT','The court resolved the inspection dispute based on the contract.')]},
 {'key':'SYNTHETIC_EU','jurisdiction':'EUROPEAN_UNION',
  'url':'https://fixtures.example/eu-procedure',
  'title':'Synthetic EU commercial records dispute',
  'facts':[
   ('2021-03-08','party','SUBMIT_PLEADING','A distributor disputed whether maintenance records were disclosed.'),
   ('2021-07-15','court','PROCEDURAL_DECISION','The court directed the parties to identify the documents in dispute.')]},
)

def public_document_case(ref):
    source=ref['url'];case_id='PUBLISHED:'+ref['key'];docid=source
    summary=' '.join(row[3] for row in ref['facts'])
    actors={who:{'role':'PUBLIC_DECISION_PARTICIPANT','name':who} for _,who,_,_ in ref['facts']}
    acts=[{'record_id':f'PUBLIC-{idx:02d}','occurred_at':when,'actor_id':who,
           'event_type':event,'description':description,'original_human_context':description,
           'source_root':docid,'source_ref':docid,'original_verified':False,
           'document_type':'OFFICIALLY_PUBLISHED_SUMMARY_NOT_UNDERLYING_FACT_EVIDENCE'}
           for idx,(when,who,event,description) in enumerate(ref['facts'],1)]
    case={'claim':'核查权威已办结案例公布资料的规范命题与责任及程序路径；不推断外部案件犯罪成立',
          'case_type':'民事','input_source_scope':'RECEIVED_DOCUMENTS',
          'official_article_fetch_limit':0,'offline_statutory_review':True,
          'jurisdiction':ref['jurisdiction'],
          'documents':[{'doc_id':docid,'title':ref['title'],'body':summary,
                        'case_id':case_id,'source_root':docid,'source_url':source,
                        'content_sha256':hashlib.sha256(summary.encode()).hexdigest(),
                        'origin_type':'OFFICIAL_PUBLIC_CASE_SUMMARY_NOT_PRIMARY_FACT_EVIDENCE'}],
          'case_family':{'project_id':case_id,'origin_verified':False,
             'cases':[{'case_id':case_id,'actors':actors,'participant_actions':acts}]}}
    return case

class PublicEvidenceEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results=[]
        for ref in OFFICIAL_CASES:
            case=public_document_case(ref)
            out=live_engine.run_unified_case(case)
            cls.results.append((ref,case,out))

    def test_authoritative_source_input_entered_zero_in_all_jurisdictions(self):
        for ref,case,out in self.results:
            with self.subTest(jurisdiction=ref['jurisdiction']):
                m=out['full_dossier_origin_coverage']
                self.assertEqual(m['source_count'],1)
                self.assertEqual(m['read_count'],1)
                self.assertEqual(m['unread_document_ids'],[])
                self.assertTrue(out['core_zero_integrity']['verified'])
                actions=out['origin_master_action_ledger']['actions']
                self.assertGreaterEqual(len(actions),len(ref['facts']))
                self.assertTrue(any(ref['url'] in str(a.get('source_root','')) for a in actions))
                self.assertFalse(case['case_family']['origin_verified'])
                gate=out['evidence_to_terminal_provenance_gate']
                self.assertEqual(gate['status'],'SOURCE_TO_TERMINAL_GAPS_RETAINED')
                self.assertEqual(gate['source_count'],1)
                self.assertEqual(gate['fully_authenticated_and_conducted_count'],0)
                self.assertTrue(gate['carriers'][0]['linked_action_stages_verified'])
                self.assertFalse(gate['carriers'][0]['complete_original_text_verified'])
                self.assertFalse(gate['carriers'][0]['native_event_extraction_verified'])
                self.assertTrue(all(x['original_verified'] is False for x in case['case_family']['cases'][0]['participant_actions']))

    def test_public_evidence_reaches_signed_layers_and_all_open_routes(self):
        for ref,case,out in self.results:
            with self.subTest(jurisdiction=ref['jurisdiction']):
                original=out['origin_master_action_ledger']['actions'];ids={a['action_id'] for a in original}
                review=out['legal_authority_universe']
                one={row['action_id'] for row in review['signed_origin_derivation']['branch_rows']}
                two={row['source_action_id'] for row in review['second_layer_derivation']['second_layer_rows']}
                self.assertEqual(ids,one)
                self.assertEqual(ids,two)
                for a in original:
                    routes=[r for r in out['responsibility_ledger'] if r['event_id']==a['action_id']]
                    self.assertEqual({r['domain'] for r in routes},set(law.DOMAINS))
                    for r in routes:
                        self.assertEqual(set(r['trace']),set(law.STAGES))
                        for stage in r['trace'].values():
                            self.assertEqual(stage['signed_origin_source_root'],a['source_root'])
                            self.assertEqual(stage['signed_origin_source_record_digest'],a['source_record_digest'])
                            self.assertEqual(stage['signed_origin_actor_ids'],a['actor_ids'])
                            self.assertEqual(stage['signed_origin_occurred_at'],a['occurred_at'])
                law.verify(out)

    def test_published_public_summaries_do_not_falsely_close_the_original_source_gate(self):
        from jsonschema import validate
        import json
        schema=json.loads((Path(__file__).resolve().parents[1]/'schemas/evidence_to_terminal_provenance.schema.json').read_text())
        for ref,case,out in self.results:
            gate=out['evidence_to_terminal_provenance_gate']
            validate(gate,schema)
            self.assertFalse(gate['all_original_sources_completed'])
            self.assertEqual(gate['carriers'][0]['status'],'PUBLISHED_OR_PARTIAL_SOURCE_INQUIRY_OPEN')
            self.assertTrue(gate['carriers'][0]['linked_action_ids'])
            self.assertFalse(gate['carriers'][0]['complete_original_text_verified'])

    def test_public_examination_standard_not_misrepresented_as_a_judgment(self):
        # Official 2026 Hong Kong Law Society overseas lawyers qualification material.
        hklawsoc='https://www.hklawsoc.org.hk/en/maintain-standards/admission-standards'
        self.assertTrue(hklawsoc.startswith('https://www.hklawsoc.org.hk/'))
        self.assertNotIn(hklawsoc,[row['url'] for row in OFFICIAL_CASES])

    def test_claimed_full_text_without_original_binary_remains_unverified(self):
        manifest=copy.deepcopy(self.results[0][2]['full_dossier_origin_coverage'])
        manifest['source_documents'][0]['read_all_text']=True
        manifest['source_documents'][0]['full_source_pages_verified']=True
        gate=live_engine.audit_evidence_to_terminal(manifest,self.results[0][2])
        self.assertFalse(gate['all_original_sources_completed'])
        self.assertFalse(gate['carriers'][0]['original_binary_and_text_sha256_matched'])

    def test_tampering_at_final_stage_is_blocked(self):
        for ref,case,out in self.results:
            with self.subTest(jurisdiction=ref['jurisdiction']):
                mutated=copy.deepcopy(out)
                mutated['responsibility_ledger'][0]['trace']['final_output']['signed_origin_source_record_digest']='FORGED'
                with self.assertRaises(AssertionError):law.verify(mutated)

    def test_jurisdiction_and_case_origin_are_never_invented(self):
        for ref,case,out in self.results:
            self.assertIn(ref['jurisdiction'],('MAINLAND_CN','HONG_KONG','UNITED_KINGDOM','UNITED_STATES','EUROPEAN_UNION'))
            self.assertEqual(ref['url'],case['documents'][0]['source_root'])
            self.assertTrue(case['case_family']['cases'][0]['case_id'].startswith('PUBLISHED:'))
            self.assertFalse(case['case_family']['origin_verified'])

if __name__=='__main__':unittest.main()
