"""Actual locally generated PDF and OCR input, never a real court record."""
import base64
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
try:
    import fitz
    from PIL import Image,ImageDraw
except ImportError:
    fitz=None
from test_dossier_archive_review_main_controller import live
from test_downstream_delivery import baseline
import machine_context_corpus as mc
import machine_document_intake as adapter

ROOT=Path(__file__).resolve().parents[1]
def sha(b):return hashlib.sha256(b).hexdigest()
def rec(raw,did='SYN-NATIVE',**kw):
    return {'doc_id':did,'title':'合成机器阅读原件','mime_type':'application/pdf',
            'file_content_base64':base64.b64encode(raw).decode('ascii'),**kw}
def native(attachment=False,metadata=None):
    d=fitz.open()
    for title in ('原告诉称','本院查明'):
        p=d.new_page(width=400,height=300)
        p.insert_text((32,45),title+'：甲提交证据',fontname='china-s',fontsize=15)
    if attachment:d.embfile_add('synthetic.txt',b'SYNTHETIC INDEPENDENT ATTACHMENT')
    if metadata:d.set_metadata({'title':metadata})
    raw=d.tobytes();d.close();return raw
def scanned(mixed=False,chinese=False):
    d=fitz.open();p=d.new_page(width=430,height=300)
    if mixed:p.insert_text((30,30),'NATIVE HEADER ONLY',fontsize=12)
    if chinese:
        s=fitz.open();page=s.new_page(width=300,height=90)
        page.insert_text((15,38),'合成扫描正文',fontname='china-s',fontsize=24)
        im=page.get_pixmap(matrix=fitz.Matrix(3,3),alpha=False).tobytes('png');s.close()
    else:
        img=Image.new('RGB',(800,240),'white');ImageDraw.Draw(img).text((40,60),'SCANNED BODY ONLY',fill='black',font_size=44)
        f=io.BytesIO();img.save(f,format='PNG');im=f.getvalue()
    p.insert_image(fitz.Rect(30,75,400,205),stream=im);raw=d.tobytes();d.close();return raw
def table():
    d=fitz.open();p=d.new_page(width=400,height=300)
    for x in (30,160,290):p.draw_line((x,40),(x,120))
    for y in (40,80,120):p.draw_line((30,y),(290,y))
    for x,y,t in [(45,58,'Item'),(175,58,'Amount'),(45,99,'Synthetic'),(175,99,'5')]:p.insert_text((x,y),t)
    p.insert_text((30,152),'Footnote: amount provisional')
    raw=d.tobytes();d.close();return raw

def prepared(c):
    s,r=live._dossier_prepare(c,allow_blocked_delivery=True);return s,r['machine_context_intake']
def cli(c):
    with tempfile.TemporaryDirectory() as td:
        i,o=Path(td)/'i.json',Path(td)/'o.json';i.write_text(json.dumps(c,ensure_ascii=False),encoding='utf8')
        e=subprocess.run([sys.executable,str(ROOT/'scripts/live_engine.py'),'--input',str(i),'--output',str(o),'--full'],
                         env=dict(os.environ,JWZ_OFFICIAL_FETCH_MODE='OFFLINE_EXPLICIT'),cwd=ROOT,capture_output=True,text=True)
        if e.returncode:raise AssertionError(e.stderr[-4000:])
        return json.loads(o.read_text(encoding='utf8'))

@unittest.skipIf(fitz is None,'optional native PDF/Pillow adapter not installed')
class ActualOriginalMachine(unittest.TestCase):
    def test_native_pdf_real_pages_and_distinct_context(self):
        raw=native();s,g=prepared({'documents':[rec(raw)]});row=g['sources'][0];r=row['original_file_machine_receipt']
        self.assertTrue(g['search_open']);self.assertEqual(r['raw_sha256'],sha(raw))
        self.assertEqual(r['physical_page_count'],2);self.assertEqual(r['format'],'PDF')
        self.assertEqual([x['page_number'] for x in r['pages']],[1,2])
        for p in r['pages']:
            self.assertTrue(p['native_blocks']);self.assertTrue(p['render_sha256'])
            self.assertEqual(p['ink_coverage']['outside_native_text_bbox_pixel_count'],0)
        hits=[h for _,h in mc.session_for_case(s).search(['甲提交证据'])]
        self.assertEqual([h['section'] for h in hits],['claims','facts'])
        self.assertEqual([h['original_page_numbers'] for h in hits],[[1],[2]])
        self.assertTrue(all(h['actual_original_file_ref']['raw_sha256']==sha(raw) and h['actual_original_file_ref']['native_pdf_location_candidates'] for h in hits))
        forged=copy.deepcopy(hits[0]);forged['actual_original_file_ref']['raw_sha256']='a'*64
        self.assertFalse(mc.session_for_case(s).verify_capsule(forged))
    def test_original_bytes_change_same_visible_text_invalidates_old_receipt(self):
        a,b=native(metadata='synthetic A'),native(metadata='synthetic B')
        sa,ga=prepared({'documents':[rec(a)]});sb,gb=prepared({'documents':[rec(b)]})
        self.assertTrue(ga['search_open'] and gb['search_open'])
        self.assertEqual(ga['sources'][0]['machine_fields'][0]['content_sha256'],gb['sources'][0]['machine_fields'][0]['content_sha256'])
        self.assertNotEqual(ga['corpus_sha256'],gb['corpus_sha256'])
        self.assertNotEqual(ga['sources'][0]['original_file_machine_receipt']['raw_sha256'],gb['sources'][0]['original_file_machine_receipt']['raw_sha256'])
        bad=copy.deepcopy(sa['documents']);bad[0]['file_content_base64']=base64.b64encode(b).decode()
        with self.assertRaises(AssertionError):mc.verify(ga,bad,sa['_machine_context_input_registry'])
        self.assertFalse(mc.build(bad,sa['_machine_context_input_registry'])['search_open'])
    def test_native_pdf_embedded_child_is_real_new_original(self):
        raw=native(attachment=True);s,g=prepared({'documents':[rec(raw)]})
        self.assertTrue(g['search_open'])
        root,child=g['sources'];e=root['original_file_machine_receipt']['embedded_inventory'][0]
        self.assertEqual(e['raw_sha256'],sha(b'SYNTHETIC INDEPENDENT ATTACHMENT'))
        self.assertEqual(child['intake_parent_doc_id'],root['doc_id'])
        self.assertEqual(child['original_file_machine_receipt']['raw_sha256'],e['raw_sha256'])
        self.assertEqual(child['original_file_machine_receipt']['format'],'UTF8_TEXT')
        self.assertEqual(child['machine_fields'][0]['exact_supplied_text'],'SYNTHETIC INDEPENDENT ATTACHMENT')
        changed=copy.deepcopy(s['documents']);changed.pop()
        self.assertFalse(mc.build(changed,s['_machine_context_input_registry'])['search_open'])
    def test_hidden_unenumerated_embedded_stream_is_not_a_complete_file(self):
        d=fitz.open();p=d.new_page();p.insert_text((70,70),'Synthetic native')
        x=d.get_new_xref();data=b'UNLISTED SYNTHETIC ATTACHMENT';d.update_object(x,'<< /Type /EmbeddedFile /Params << /Size '+str(len(data))+' >> >>');d.update_stream(x,data)
        raw=d.tobytes(garbage=0);d.close()
        _,g=prepared({'documents':[rec(raw)]})
        self.assertFalse(g['search_open']);r=g['sources'][0]['original_file_machine_receipt']
        self.assertIn('UNENUMERATED_EMBEDDED_FILE_OBJECTS',r['issues'])
        self.assertTrue(r['embedded_object_inventory']['enumerated_stream_sha256'])
    def test_unknown_embedded_size_stays_unread_without_unbounded_decompression(self):
        d=fitz.open();p=d.new_page();p.insert_text((70,70),'Synthetic native')
        x=d.get_new_xref();d.update_object(x,'<< /Type /EmbeddedFile >>');d.update_stream(x,b'UNLISTED UNKNOWN SIZE')
        raw=d.tobytes(garbage=0);d.close()
        _,g=prepared({'documents':[rec(raw)]});r=g['sources'][0]['original_file_machine_receipt']
        self.assertFalse(g['search_open']);self.assertIn('EMBEDDED_STREAM_SIZE_OR_LENGTH_UNKNOWN',r['issues'])
        self.assertTrue(r['unread_embedded_inventory']);self.assertFalse(r['embedded_object_inventory']['enumerated_stream_sha256'])
    def test_scanned_and_mixed_pdf_nonempty_native_text_never_certifies_page(self):
        for mixed in (False,True):
            with self.subTest(mixed=mixed):
                raw=scanned(mixed);_,g=prepared({'documents':[rec(raw)]});r=g['sources'][0]['original_file_machine_receipt'];p=r['pages'][0]
                self.assertFalse(g['search_open']);self.assertEqual(r['raw_sha256'],sha(raw))
                self.assertTrue(p['image_placements']);self.assertTrue(p['render_sha256']);self.assertGreater(p['ink_coverage']['outside_native_text_bbox_pixel_count'],0)
                self.assertEqual(bool(p['native_text'].strip()),mixed)
                if p['ocr_candidate']['status']=='OCR_CANDIDATES_ONLY_NOT_ORIGINAL_TEXT_VERIFIED':
                    words=p['ocr_candidate']['words'];self.assertTrue(words)
                    self.assertTrue(all(x['not_verified_original_text'] and len(x['page_bbox_candidate'])==4 for x in words))
                    self.assertTrue(p['ocr_candidate']['native_and_ocr_candidate_normalized_text_differ'])
                self.assertIn('P1:OCR_TEXT_AND_VISUAL_COVERAGE_NOT_INDEPENDENTLY_VERIFIED',r['issues'])
    def test_chinese_scan_actual_optional_local_ocr_remains_candidate(self):
        raw=scanned(True,True);_,g=prepared({'documents':[rec(raw)]})
        p=g['sources'][0]['original_file_machine_receipt']['pages'][0]
        self.assertFalse(g['search_open']);self.assertTrue(p['native_text'])
        o=p['ocr_candidate']
        if o.get('chinese_ocr_available'):
            self.assertTrue(o['language_model_sha256'].get('chi_sim') or o['language_model_sha256'].get('chi_tra'))
            self.assertTrue(any(any('\u4e00'<=z<='\u9fff' for z in w['reported_text']) for w in o['words']),o['words'])
        self.assertNotIn('合成扫描正文',p['native_text'])
    def test_drawn_table_cells_and_footnote_are_candidates_not_certified(self):
        _,g=prepared({'documents':[rec(table())]});r=g['sources'][0]['original_file_machine_receipt']
        self.assertFalse(g['search_open'])
        self.assertIn('P1:VECTOR_LAYOUT_OR_TABLE_COMPLETENESS_PENDING',r['issues'])
        self.assertTrue(r['tables'],r['issues'])
        self.assertIn('Footnote',r['pages'][0]['native_text'])
        t=r['tables'][0];self.assertTrue(t['cell_bbox_points']);self.assertEqual(t['rows'][1][1],'5')
        self.assertIn('FOOTNOTES_LAYOUT_NOT_VERIFIED',t['coverage_status'])
    def test_white_transparent_ignored_and_overlaid_native_text_cannot_borrow_visible_ink(self):
        for kind in ('white','transparent','ignored','overlap'):
            with self.subTest(kind=kind):
                d=fitz.open();p=d.new_page(width=400,height=300);p.insert_text((32,45),'VISIBLE HEADER')
                if kind=='white':p.insert_text((32,80),'HIDDEN FALSE CLAIM',color=(1,1,1))
                if kind=='transparent':p.insert_text((32,80),'HIDDEN FALSE CLAIM',fill_opacity=.1)
                if kind=='ignored':p.insert_text((32,80),'HIDDEN FALSE CLAIM',render_mode=3)
                if kind=='overlap':p.insert_text((32,45),'HIDDEN FALSE CLAIM')
                raw=d.tobytes();d.close();_,g=prepared({'documents':[rec(raw)]});r=g['sources'][0]['original_file_machine_receipt'];page=r['pages'][0]
                self.assertFalse(g['search_open']);self.assertEqual(r['raw_sha256'],sha(raw))
                trace=page['native_glyph_visibility'];self.assertEqual(trace['coverage_status'],'TRACE_VISIBILITY_PENDING')
                if kind=='overlap':self.assertTrue(any('OVERLAPPING' in x for x in page['issues']))
                else:self.assertIn('NATIVE_HIDDEN_WHITE_TRANSPARENT_OR_IGNORED_TEXT_TRACE',page['issues'])
                self.assertTrue(trace['spans']);self.assertTrue(page['native_text'])
    def test_file_ocr_budget_still_reads_physical_inventory(self):
        s=fitz.open(stream=scanned(),filetype='pdf');d=fitz.open();d.insert_pdf(s);d.insert_pdf(s);s.close()
        raw=d.tobytes();d.close()
        with patch.object(adapter,'MAX_OCR_CALLS_PER_FILE',1):
            adapter._extract.cache_clear()
            try:_,g=prepared({'documents':[rec(raw)]})
            finally:adapter._extract.cache_clear()
        r=g['sources'][0]['original_file_machine_receipt'];self.assertFalse(g['search_open'])
        self.assertEqual(r['physical_page_count'],2);self.assertEqual(len(r['pages']),2);self.assertEqual(r['ocr_budget']['actual_calls'],1)
        self.assertTrue(all(x['render_sha256'] for x in r['pages']))
        self.assertEqual(r['pages'][1]['ocr_candidate']['status'],'LOCAL_OCR_FILE_CALL_OR_TIME_BUDGET_EXHAUSTED')
    def test_invalid_unreadable_or_supplied_mismatched_bytes_fail_closed(self):
        raw=native()
        cases=[rec(raw,body='not actual PDF'),rec(raw,raw_sha256='0'*64),
               {'doc_id':'BROKEN','mime_type':'application/pdf','file_content_base64':'not valid base64'},
               rec(b'%PDF-corrupt'),rec(raw,base64=base64.b64encode(b'different').decode())]
        for c in cases:
            with self.subTest(c=c.get('doc_id')):
                _,g=prepared({'documents':[c]});self.assertFalse(g['search_open']);self.assertTrue(g['blocked_source_details'])
    def test_real_main_entry_raw_native_and_blocked_mixed(self):
        c=baseline();c['documents'].append(rec(native(attachment=True),case_id=c['case_id']))
        out=cli(c);t=out['claimant_terminal_delivery']
        self.assertTrue(t['machine_context_intake']['search_open'])
        self.assertEqual(t['machine_context_intake']['doc_count'],19)
        self.assertIn('origin_master_action_ledger',out)
        bad={'claim':'合成不可完整核验','documents':[rec(scanned(True))],'official_law_fetch_mode':'OFFLINE_EXPLICIT'}
        r=cli(bad);q=r['claimant_terminal_delivery']
        self.assertFalse(q['keyword_calculation_open']);self.assertEqual(q['original_supplied_input_preserved'],bad)
        self.assertNotIn('origin_master_action_ledger',r)
        self.assertTrue(q['machine_context_intake']['sources'][0]['original_file_machine_receipt']['pages'][0]['ocr_candidate'])

class LegacyTextPreservation(unittest.TestCase):
    def test_original_17_source_machine_hash_unchanged(self):
        _,g=prepared(baseline())
        self.assertEqual(g['corpus_sha256'],'8dc8dab7012df5c7ed53c6d23411dfd13383d65cc3d317d5b0bf14a9cc882b19')
        self.assertTrue(g['search_open']);self.assertEqual(g['doc_count'],17)
        self.assertFalse(any('original_file_machine_receipt' in s for s in g['sources']))
