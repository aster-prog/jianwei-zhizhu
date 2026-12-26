"""Law-source repair contract; synthetic controls use no real case material."""
import sys,json,unittest,hashlib,copy,io,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import constitutional_basis_graph as cb
import authority_universe as authority
h=lambda b:hashlib.sha256(b).hexdigest()

class Repair(unittest.TestCase):
 def test_registered_source_and_exact_allowlist(self):
  c=cb.validate_catalog(json.loads((ROOT/'rules/authority_universe.json').read_text())['law_source_tree'])
  by={v['version_id']:v for v in c['versions']}
  fraud=by['FRAUD_2011_PENDING']
  self.assertEqual(fraud['effective_from'],'2011-04-08');self.assertEqual(len(fraud['articles']),11)
  self.assertEqual(fraud['source_status'],'FULL_TEXT_OFFICIAL_VERIFIED')
  for vid,count in [('public_order_2012',119),('public_order_2025',144)]:
   alt=by[vid]['verified_alternate_official_sources'][0];self.assertEqual(alt['full_article_count'],count)
   self.assertEqual(h(''.join(alt['ordered_article_compact_sha256']).encode()),alt['ordered_compact_document_sha256'])
   self.assertTrue(cb.exact_catalog_official_url(alt['official_url']))
   self.assertFalse(cb.exact_catalog_official_url(alt['official_url']+'?random=1'))
   with self.assertRaises(ValueError):authority._official_url(alt['official_url']+'?random=1')
  for url in ('https://www.court.gov.cn:0/x','https://www.court.gov.cn:/x','https://www.court.gov.cn:443/x'):
   with self.assertRaises(ValueError):authority._official_url(url)
  from urllib.request import Request
  with self.assertRaises(ValueError):authority._NoCrossDomainRedirect().redirect_request(Request('https://www.court.gov.cn/x'),None,302,'',{},'https://www.gov.cn/x')

 def test_alternate_exact_edition_and_tamper(self):
  L=cb.Lookup(cb.catalog());v=copy.deepcopy(L.byvid['public_order_2012']);L.byvid[v['version_id']]=v;L.versions[v['instrument_id']]=[v]
  # Local synthetic replay source only; registered URLs are fixed and real.
  t='第一条 合成条一。';u='第二条 合成条二。';raw=('<html><body><p>'+t+'</p><p>'+u+'</p></body></html>').encode()
  compact=lambda x:h(x.replace(' ','').encode())
  hashes=[compact(t),compact(u)];alt=v['verified_alternate_official_sources'][0]
  alt.update({'full_article_count':2,'raw_sha256':h(raw),'ordered_article_compact_sha256':hashes,'ordered_compact_document_sha256':h(''.join(hashes).encode())})
  v['articles']=[{'article_id':'第一条','article_sha256':h(t.encode()),'compact_article_sha256':hashes[0]}]
  calls=[]
  def transport(url,*args):
   calls.append(url)
   if url==v['official_url']:raise TimeoutError('synthetic primary timeout')
   return raw
  got=cb.resolve_registered_article('INST:010','第一条','2024-01-02',v['version_id'],transport=transport,lookup=L)
  self.assertEqual(calls,[v['official_url'],alt['official_url']])
  self.assertEqual(got['retrieval_status'],'OFFICIAL_SAME_VERSION_ALTERNATE_FULL_ARTICLE_FINGERPRINT_MATCHED')
  self.assertTrue(got['article_boundary_matches_registered_locator'])
  q={'instrument_id':'INST:010','article_id':'第一条','version_id':v['version_id'],'occurrence_date':'2024-01-02'}
  req={'instrument_id':'INST:010','article_key':'1','version_id':v['version_id'],'occurrence_date':'2024-01-02','branch_id':None};r={'request':req,'result':got,'independent_on_demand_not_automatic_branch_application':True}
  self.assertEqual(cb._requested_receipts({'constitutional_article_requests':[q]},L,False,[r]),[r])
  forged=copy.deepcopy(r);receipt=forged['result']['actual_official_article_receipt'];receipt['article_text']='第一条 偽造。';receipt['article_sha256']=h(receipt['article_text'].encode())
  with self.assertRaises(AssertionError):cb._requested_receipts({'constitutional_article_requests':[q]},L,False,[forged])
  def wrong(url,*args):
   if url==v['official_url']:raise TimeoutError()
   return raw.replace('合成条二'.encode(),'不同版本'.encode())
  bad=cb.resolve_registered_article('INST:010','第一条','2024-01-02',v['version_id'],transport=wrong,lookup=L)
  self.assertNotIn('actual_official_article_receipt',bad)

 def test_named_flk_real_protocol_and_scope(self):
  L=cb.Lookup(cb.catalog());title=L.inst['INST:020']['title_zh'];bbbs='a'*32
  data=io.BytesIO()
  with zipfile.ZipFile(data,'w') as z:z.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>第二条 合成原文测试。</w:t></w:r></w:p></w:body></w:document>')
  raw=data.getvalue();calls=[]
  def transport(url,method,body,headers):
   calls.append(url)
   if method=='POST':
    self.assertEqual(json.loads(body)['searchContent'],title)
    return json.dumps({'rows':[{'title':title,'sxrq':'2018-01-01','gbrq':'2017-09-01','bbbs':bbbs}]}).encode()
   if 'flfgDetails' in url:return json.dumps({'data':{'bbbs':bbbs}}).encode()
   if 'download/pc' in url:return json.dumps({'data':{'url':'https://flkoss.obs-bj2.cucloud.cn/synthetic.docx'}}).encode()
   return raw
  got=cb.resolve_registered_article('INST:020','第二条','2025-01-02',transport=transport,lookup=L)
  self.assertEqual(got['source_method'],'FLK_EXACT_NAMED_DOCX');self.assertEqual(len(calls),4)
  self.assertEqual(got['actual_official_article_receipt']['original_sha256'],h(raw))
  self.assertTrue(got['actual_applicability_not_inferred'])
  q={'instrument_id':'INST:020','article_id':'第二条','occurrence_date':'2025-01-02'}
  req={'instrument_id':'INST:020','article_key':'2','version_id':None,'occurrence_date':'2025-01-02','branch_id':None};r={'request':req,'result':got,'independent_on_demand_not_automatic_branch_application':True}
  self.assertEqual(cb._requested_receipts({'constitutional_article_requests':[q]},L,False,[r]),[r])
  calls.clear();bad=cb.resolve_registered_article('INST:059','第二条','2025-01-02',transport=transport,lookup=L)
  self.assertFalse(calls);self.assertNotIn('actual_official_article_receipt',bad)

 def test_hk_exact_cap_section_and_current_only(self):
  xml='<subLeg xmlns="http://www.xml.gov.hk/schemas/hklm/1.0" xmlns:dc="http://purl.org/dc/elements/1.1/" identifier="/hk/cap1A!zh-Hant-HK"><meta><docNumber>1A</docNumber><dc:publisher>DoJ</dc:publisher><dc:date>2018-12-13</dc:date></meta><main><section name="s1" temporalId="s1" status="operational" id="ID_1" startPeriod="2018-12-13"><num value="1">1.</num><content>合成章条测试，不是真实原文。</content></section></main></subLeg>'
  d=io.BytesIO()
  with zipfile.ZipFile(d,'w') as z:z.writestr('cap_1A_zh-Hant_c/cap_1A_20181213000000_zh-Hant_c.xml',xml)
  raw=d.getvalue();calls=[]
  def transport(url,*args):calls.append(url);return raw
  got=cb.resolve_registered_article('INST:057','1','2025-01-02',hk_cap='1A',hk_section='1',transport=transport)
  self.assertEqual(got['retrieval_status'],'CURRENT_OFFICIAL_HK_TEXT_FETCHED_HISTORIC_DATE_UNVERIFIED')
  self.assertEqual(got['actual_official_article_receipt']['original_sha256'],h(xml.encode()))
  q={'instrument_id':'INST:057','article_id':'1','hk_cap':'1A','hk_section':'1','occurrence_date':'2025-01-02'}
  req={'instrument_id':'INST:057','article_key':'1','version_id':None,'occurrence_date':'2025-01-02','branch_id':None,'hk_cap':'1A','hk_section':'1'};r={'request':req,'result':got,'independent_on_demand_not_automatic_branch_application':True}
  self.assertEqual(cb._requested_receipts({'constitutional_article_requests':[q]},cb.Lookup(cb.catalog()),False,[r]),[r])
  x=cb.resolve_registered_article('INST:057','1','2025-01-02',hk_cap='1',hk_section='1',transport=transport)
  self.assertNotIn('actual_official_article_receipt',x)
  calls.clear();x=cb.resolve_registered_article('INST:058','1','2025-01-02',hk_cap='1A',hk_section='1',transport=transport)
  self.assertFalse(calls);self.assertNotIn('actual_official_article_receipt',x)

if __name__=='__main__':unittest.main()
