"""Explicit foreign official sources: deterministic fixtures, no real case data."""
import copy
import hashlib
import unittest
from unittest.mock import patch
import interjurisdiction_official_entry as f

TW={'foreign_entry_id':'TW-LEG','foreign_record_id':'B0000001','instrument_name':'民法','article_id':'1','occurrence_date':'2025-01-02'}
UK={'foreign_entry_id':'UK-CASE','foreign_record_id':'uksc/2024/37','instrument_name':'Synthetic Judgment v Synthetic Respondent','article_id':'1','occurrence_date':'2025-01-02'}
TW_HTML='''<!doctype html><html><body><script>do not parse me</script>
<table><tr><th>法規名稱：</th><td><a id="hlLawName" href="LawAll.aspx?pcode=B0000001">民法</a></td></tr>
<tr id="VaildState"><td>部分條文尚未生效</td></tr></table><div class="law-reg-content"><div class="row"><div class="col-no">第 1 條</div>
<div class="law-article"><div class="line-0000">合成條文　第一行</div><div class="line-0001">第二行</div></div></div></div><footer>非條文</footer></body></html>'''.encode()
UK_XML='''<akomaNtoso xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0" xmlns:uk="https://caselaw.nationalarchives.gov.uk/akn">
<judgment><meta><identification><FRBRWork><FRBRuri value="https://caselaw.nationalarchives.gov.uk/id/uksc/2024/37"/><FRBRdate date="2024-11-13"/><FRBRname value="Synthetic Judgment v Synthetic Respondent"/></FRBRWork>
<FRBRExpression><FRBRuri value="https://caselaw.nationalarchives.gov.uk/uksc/2024/37"/></FRBRExpression><FRBRManifestation><FRBRuri value="https://caselaw.nationalarchives.gov.uk/uksc/2024/37/data.xml"/></FRBRManifestation></identification><proprietary><uk:cite>[2024] UKSC 37</uk:cite></proprietary></meta>
<judgmentBody><paragraph eId="para_1"><num>1.</num><content><p>Synthetic paragraph <span>only</span>.</p></content></paragraph><paragraph eId="para_2"><num>2.</num><content><p>Unrequested paragraph.</p></content></paragraph></judgmentBody></judgment></akomaNtoso>'''.encode()

def transport(expected,raw):
    def call(url,method,body,headers):
        if url!=expected or method!='GET' or body is not None:raise AssertionError('foreign endpoint unexpectedly changed')
        return raw
    return call

class ForeignOfficialTests(unittest.TestCase):
    def test_tw_exact_single_article_never_historical(self):
        url=f._url(TW);r=f.resolve_request(TW,transport=transport(url,TW_HTML));a=r['actual_official_article_receipt']
        self.assertEqual(a['article_text'],'合成條文 第一行 第二行')
        self.assertEqual(a['locator'],'第1條');self.assertEqual(a['original_sha256'],hashlib.sha256(TW_HTML).hexdigest())
        self.assertIn('尚未生效',a['official_effect_status_notice']);self.assertFalse(a['behavior_time_version_verified']);self.assertTrue(f.verify_result(TW,r))
    def test_uk_exact_neutral_citation_paragraph_not_statute(self):
        r=f.resolve_request(UK,transport=transport(f._url(UK),UK_XML));a=r['actual_official_article_receipt']
        self.assertEqual(a['article_text'],'Synthetic paragraph only.');self.assertNotIn('Unrequested',a['article_text']);self.assertEqual(a['neutral_citation'],'[2024] UKSC 37')
        self.assertEqual(a['source_type'],'PUBLIC_UK_SUPREME_COURT_JUDGMENT_NOT_STATUTE');self.assertFalse(a['behavior_time_version_verified']);self.assertTrue(f.verify_result(UK,r))
    def test_uk_judgment_after_action_is_retained_and_flagged(self):
        req={**UK,'occurrence_date':'2023-01-02'};r=f.resolve_request(req,transport=transport(f._url(req),UK_XML));self.assertEqual(r['actual_official_article_receipt']['judgment_date_relation_to_occurrence'],'JUDGMENT_POSTDATES_OCCURRENCE')
        self.assertTrue(r['actual_applicability_not_inferred']);self.assertTrue(f.verify_result(req,r))
    def test_wrong_title_code_or_number_does_not_extract(self):
        for req,raw in (({**TW,'instrument_name':'刑法'},TW_HTML),({**TW,'foreign_record_id':'C0000001'},TW_HTML),({**TW,'article_id':'2'},TW_HTML),({**UK,'instrument_name':'Other title'},UK_XML),({**UK,'foreign_record_id':'uksc/2024/38'},UK_XML),({**UK,'article_id':'3'},UK_XML)):
            with self.subTest(req=req):
                r=f.resolve_request(req,transport=transport(f._url(req),raw));self.assertEqual(r['retrieval_status'],'FOREIGN_OFFICIAL_FETCH_OR_EXACT_SOURCE_IDENTITY_PENDING');self.assertNotIn('actual_official_article_receipt',r);self.assertTrue(f.verify_result(req,r))
    def test_duplicate_article_or_dtd_rejected(self):
        for req,raw in ((TW,TW_HTML.replace(b'</body>',b'<div class="law-article">duplicate</div></body>')),(UK,b'<!DOCTYPE x [<!ENTITY x "external">]>'+UK_XML)):
            self.assertNotIn('actual_official_article_receipt',f.resolve_request(req,transport=transport(f._url(req),raw)))
    def test_replay_tampered_receipt_and_request_rejected(self):
        r=f.resolve_request(TW,transport=transport(f._url(TW),TW_HTML))
        for mutate in ('article_text','official_record_id','original_sha256','occurrence_date','behavior_time_version_verified'):
            bad=copy.deepcopy(r);bad['actual_official_article_receipt'][mutate]='tampered'
            with self.subTest(mutate=mutate),self.assertRaises(AssertionError):f.verify_result(TW,bad)
        with self.assertRaises(AssertionError):f.verify_result({**TW,'occurrence_date':'2025-01-03'},r)
    def test_explicit_and_no_cross_jurisdiction_locator(self):
        for bad in ({**TW,'instrument_id':'INST:001'},{**TW,'version_id':'FAKE'},{**TW,'foreign_entry_id':'CN-NPC'},{**TW,'foreign_record_id':'https://example.com'},{**TW,'occurrence_date':'2025-99-99'},{**TW,'article_id':'1&foo=evil'},{**UK,'foreign_record_id':'../../evil'}):
            with self.subTest(bad=bad),self.assertRaises(ValueError):f.normalize_request(bad)
        with self.assertRaises(ValueError):f.normalize_request(TW,{'UK-CASE'})
    def test_unimplemented_entries_remain_named_pending_without_fetch(self):
        for entry in ('UK-LEG','MO-GAZETTE','UN-TREATIES','UNCITRAL-TEXT'):
            req={**TW,'foreign_entry_id':entry,'foreign_record_id':'explicit-id'}
            with self.subTest(entry=entry):
                r=f.resolve_request(req,transport=lambda *args: self.fail('unexpected fetch'));self.assertEqual(r['retrieval_status'],'FOREIGN_OFFICIAL_ENTRY_OWN_TEXT_PARSER_PENDING');self.assertTrue(f.verify_result(req,r))
    def test_un_exact_original_download_not_article_or_treaty_effect(self):
        req={**TW,'foreign_entry_id':'UN-TREATIES','foreign_record_id':f._UN_CISG_RECORD,'instrument_name':f._UN_CISG_TITLE}
        raw=b'%PDF-1.6 synthetic original, no article extracted';fingerprint=hashlib.sha256(raw).hexdigest()
        with patch.object(f,'_UN_CISG_SHA',fingerprint):
            r=f.resolve_request(req,transport=transport(f._UN_CISG_URL,raw));a=r['actual_official_original_receipt']
            self.assertNotIn('actual_official_article_receipt',r);self.assertFalse(a['article_text_extracted']);self.assertFalse(a['contracting_party_status_reservations_territorial_application_verified']);self.assertTrue(f.verify_result(req,r))
            bad=copy.deepcopy(r);bad['actual_official_original_receipt']['article_text_extracted']=True
            with self.assertRaises(AssertionError):f.verify_result(req,bad)
            self.assertNotIn('actual_official_original_receipt',f.resolve_request(req,transport=transport(f._UN_CISG_URL,b'%PDF-1.6 wrong original')))
    def test_mo_exact_original_download_not_article_or_gazette_pdf(self):
        req={**TW,'foreign_entry_id':'MO-GAZETTE','foreign_record_id':f._MO_RECORD,'instrument_name':f._MO_TITLE}
        raw=b'<html>synthetic multiple texts</html>';fingerprint=hashlib.sha256(raw).hexdigest()
        with patch.object(f,'_MO_SHA',fingerprint):
            r=f.resolve_request(req,transport=transport(f._MO_URL,raw));a=r['actual_official_original_receipt']
            self.assertNotIn('actual_official_article_receipt',r);self.assertFalse(a['article_page_or_boundary_verified']);self.assertFalse(a['authoritative_gazette_pdf_and_revision_chain_verified']);self.assertTrue(f.verify_result(req,r))
            bad=copy.deepcopy(r);bad['actual_official_original_receipt']['article_text']='fake'
            with self.assertRaises(AssertionError):f.verify_result(req,bad)
            self.assertNotIn('actual_official_original_receipt',f.resolve_request(req,transport=transport(f._MO_URL,b'<html>wrong original</html>')))
    def test_same_constitution_tree_offline_and_live_replay(self):
        import constitutional_basis_graph as cb
        L=cb.Lookup(cb.catalog());case={'constitutional_article_requests':[TW,UK], 'official_law_fetch_mode':'OFFLINE_EXPLICIT'}
        rows=cb._requested_receipts(case,L,True,None);self.assertEqual(len(rows),2);self.assertTrue(all(r['result']['retrieval_status']=='OFFLINE_EXPLICIT_NAMED_ORIGINAL_PENDING' for r in rows))
        self.assertEqual(rows,cb._requested_receipts(case,L,False,rows))
        case['official_law_fetch_mode']='LIVE_LIMITED';orig=f.resolve_request
        def fetch(req):
            return orig(req,transport=transport(f._url(req),TW_HTML if req['foreign_entry_id']=='TW-LEG' else UK_XML))
        with patch.object(f,'resolve_request',side_effect=fetch):rows=cb._requested_receipts(case,L,True,None)
        self.assertTrue(all(r['result']['actual_official_article_receipt'] for r in rows));self.assertEqual(rows,cb._requested_receipts(case,L,False,rows))
        bad=copy.deepcopy(rows);bad[0]['result']['actual_official_article_receipt']['article_text']='tampered'
        with self.assertRaises(AssertionError):cb._requested_receipts(case,L,False,bad)

if __name__=='__main__':unittest.main()
