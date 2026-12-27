"""Optional, local-only original-file adapter for the existing machine context gate.

No URI/path is opened. Supplied bytes are decoded in memory; no remote OCR or
automatic dependency installation. Rendering/OCR evidence is not legal truth.
Only bounded plain native PDF text with checked physical coverage or strict UTF-8
text is opened automatically. Scanned/mixed and complex layouts remain explicit
review gaps even if OCR produced plausible text.
"""
from __future__ import annotations
import base64
import binascii
import hashlib
import io
import os
import re
import shutil
import subprocess
import time
import zlib
from collections import Counter
from copy import deepcopy
from functools import lru_cache
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

RAW_FIELDS=('file_content_base64','raw_bytes','base64','binary')
MAX_BYTES=25*1024*1024
MAX_PAGES=128
MAX_PIXELS=6_000_000
MAX_ATTACHMENTS=64
MAX_OCR_CALLS_PER_FILE=12
MAX_OCR_REGIONS_PER_PAGE=4
MAX_OCR_SECONDS_PER_FILE=45
MAX_TRACE_GLYPHS_PER_PAGE=50000
CONTRACT='JWZ_LOCAL_ORIGINAL_MACHINE_READ_V1'

def digest(b):
    return hashlib.sha256(b).hexdigest()

def payload(item):
    """Return exact supplied bytes or an explicit failure; never dereference metadata."""
    present=[(k,item[k]) for k in RAW_FIELDS if k in item and item[k] is not None]
    if not present:return None,[]
    out=[]
    try:
        for k,v in present:
            if isinstance(v,str):
                if len(v)>MAX_BYTES*2:raise ValueError('size')
                raw=base64.b64decode(v,validate=True)
            elif k=='raw_bytes' and isinstance(v,(bytes,bytearray)):
                raw=bytes(v)
            elif k=='raw_bytes' and isinstance(v,list) and len(v)<=MAX_BYTES and all(type(x) is int and 0<=x<=255 for x in v):
                raw=bytes(v)
            else:raise ValueError('encoding')
            if not raw or len(raw)>MAX_BYTES:raise ValueError('size')
            out.append(raw)
    except (ValueError,TypeError,binascii.Error):return None,['ORIGINAL_BYTES_INVALID_OR_LIMIT_EXCEEDED']
    if any(v!=out[0] for v in out[1:]):return None,['CONFLICTING_ORIGINAL_BYTE_REPRESENTATIONS']
    return out[0],[]

def _bbox(v):
    return [round(float(x),4) for x in v]

def _ocr(pix,width,height,deadline=None):
    deadline=deadline if deadline is not None else time.monotonic()+MAX_OCR_SECONDS_PER_FILE
    def timeout(limit):
        remain=deadline-time.monotonic()
        if remain<=0:raise subprocess.TimeoutExpired("local OCR budget",0)
        return min(limit,remain)
    exe=shutil.which('tesseract')
    if not exe:return {'status':'LOCAL_OCR_DEPENDENCY_UNAVAILABLE','words':[]}
    png=pix.tobytes('png')
    try:
        listed=subprocess.run([exe,'--list-langs'],capture_output=True,check=True,timeout=timeout(5)).stdout.decode('utf8','replace').splitlines()
        lang=sorted(x.strip() for x in listed[1:] if x.strip())
        chosen='+'.join(k for k in ('chi_sim','chi_tra','eng') if k in lang) or None
        version=subprocess.run([exe,'--version'],capture_output=True,check=True,timeout=timeout(5)).stdout.decode('utf8','replace').splitlines()[0]
        model_dir=re.search(r'"([^"]+)"',listed[0]) if listed else None
        fingerprints={}
        if model_dir and chosen:
            for k in chosen.split('+'):
                f=Path(model_dir.group(1))/(k+'.traineddata')
                try:fingerprints[k]=digest(f.read_bytes()) if f.is_file() and f.stat().st_size<=MAX_BYTES else None
                except OSError:fingerprints[k]=None
        if not chosen:return {'status':'LOCAL_OCR_LANGUAGE_UNAVAILABLE','available_languages':lang,'words':[]}
        attempts=[]
        # Native header plus sparse image-body pages can defeat automatic page
        # segmentation. Keep each genuine local candidate, not an asserted OCR
        # truth; never treat more words or confidence as full spatial coverage.
        for mode in ('3','11','6'):
            if attempts and deadline-time.monotonic()<1:break
            r=subprocess.run([exe,'stdin','stdout','-l',chosen,'--psm',mode,'-c','tessedit_create_tsv=1'],input=png,capture_output=True,check=True,timeout=timeout(12))
            lines=r.stdout.decode('utf8','replace').splitlines()
            if not lines or not lines[0].startswith('level\tpage_num\tblock_num'):return {'status':'LOCAL_OCR_TSV_FORMAT_NOT_RETURNED','words':[]}
            words=[]
            for line in lines[1:]:
                p=line.split('\t',11)
                if len(p)!=12 or p[0]!='5' or not p[11].strip():continue
                try:
                    x,y,w,h=map(int,p[6:10]);conf=float(p[10]);ids=list(map(int,p[1:6]))
                except ValueError:continue
                words.append({'reported_text':p[11],'confidence':conf,'render_pixel_bbox':[x,y,x+w,y+h],
                    'page_bbox_candidate':_bbox((x*width/pix.width,y*height/pix.height,(x+w)*width/pix.width,(y+h)*height/pix.height)),
                    'block_paragraph_line_word_ids':ids,'not_verified_original_text':True})
            attempts.append({'page_segmentation_mode':mode,'words':words,'ocr_tsv_sha256':digest(r.stdout)})
            if mode=='11' and words:break
        row=max(attempts,key=lambda a:sum(len(w['reported_text']) for w in a['words']))
        return {'status':'OCR_CANDIDATES_ONLY_NOT_ORIGINAL_TEXT_VERIFIED' if row['words'] else 'OCR_NO_TEXT_CANDIDATE_COVERAGE_PENDING',
                'installed_languages':lang,'selected_languages':chosen,'chinese_ocr_available':bool('chi_sim' in lang or 'chi_tra' in lang),
                'local_ocr_engine_version':version,'language_model_sha256':fingerprints,'words':row['words'],
                'candidate_display_segmentation_mode':row['page_segmentation_mode'],'all_segmentation_attempts':attempts,
                'ocr_tsv_sha256':row['ocr_tsv_sha256'],'coverage_not_certified_by_nonempty_ocr':True}
    except (OSError,subprocess.SubprocessError):
        return {'status':'LOCAL_OCR_EXECUTION_FAILED_OR_TIMEOUT','words':[]}

def _render_ink_outside(pix,boxes,width,height):
    try:
        from PIL import Image,ImageDraw,ImageChops
        im=Image.frombytes('L',(pix.width,pix.height),pix.samples)
        # Actual visible ink, not page-text nonemptiness. A conservative
        # antialias/glyph padding accounts for rasterizer pixel rounding.
        ink=im.point(lambda p:255 if p<245 else 0)
        mask=Image.new('L',im.size,0);draw=ImageDraw.Draw(mask)
        for x0,y0,x1,y1 in boxes:
            sx=pix.width/width;sy=pix.height/height
            draw.rectangle((int(x0*sx)-3,int(y0*sy)-3,int(x1*sx)+3,int(y1*sy)+3),fill=255)
        outside=ImageChops.subtract(ink,mask)
        return {'ink_pixel_count':ink.histogram()[255],'outside_native_text_bbox_pixel_count':outside.histogram()[255],
                'text_bbox_padding_pixels':3}
    except (ImportError,ValueError,OSError):return None

def _trace_visibility(page,pix,width,height,native):
    """Visible-text guard independent of OCR and whole-page bbox union.

    Pixel evidence inside each glyph is necessary but not sufficient alone:
    white/transparent/ignored text and overlapping traces cannot borrow other
    glyphs' ink. Preserve the native candidates while refusing such uncertainty.
    """
    issues=[];rows=[]
    try:
        from PIL import Image
        im=Image.frombytes('L',(pix.width,pix.height),pix.samples)
        ink=im.point(lambda p:255 if p<245 else 0)
        trace=page.get_texttrace()
        if sum(len(t.get('chars',[])) for t in trace)>MAX_TRACE_GLYPHS_PER_PAGE or len(trace)>3000:
            return {'trace_span_count':len(trace),'coverage_status':'TRACE_LIMIT_PENDING','spans':[]},['NATIVE_GLYPH_VISIBILITY_TRACE_LIMIT']
        sx=pix.width/width;sy=pix.height/height;trace_chars=[];seen_origins=set()
        boxes=[]
        for t in trace:
            typ=t.get('type');color=t.get('color');opacity=t.get('opacity');cs=t.get('colorspace')
            box=_bbox(t['bbox']);bad_color=(not isinstance(color,(tuple,list)) or not color or any(not isinstance(c,(int,float)) for c in color))
            if not bad_color:bad_color=all(c<.02 for c in color) if cs==4 else all(c>.95 for c in color)
            if typ not in (0,1) or not isinstance(opacity,(int,float)) or opacity<.99 or bad_color:
                issues.append('NATIVE_HIDDEN_WHITE_TRANSPARENT_OR_IGNORED_TEXT_TRACE')
            glyphs=[]
            for ch in t.get('chars',[]):
                code=ch[0];value=chr(code) if isinstance(code,int) and 0<=code<=0x10ffff else '\ufffd'
                if value.isspace():continue
                trace_chars.append(value)
                b=_bbox(ch[3]);origin=_bbox(ch[2]);key=tuple(origin)
                if key in seen_origins:issues.append('NATIVE_OVERLAPPING_GLYPH_ORIGIN_PENDING')
                seen_origins.add(key)
                x0=max(0,int(b[0]*sx)-1);y0=max(0,int(b[1]*sy)-1);x1=min(pix.width,int(b[2]*sx)+2);y1=min(pix.height,int(b[3]*sy)+2)
                count=ink.crop((x0,y0,x1,y1)).histogram()[255] if x0<x1 and y0<y1 else 0
                if count==0:issues.append('NATIVE_GLYPH_WITHOUT_VISIBLE_RENDER_INK')
                if value=='\ufffd' or code==0:issues.append('NATIVE_UNMAPPED_TRACE_GLYPH')
                glyphs.append({'unicode_codepoint':code,'glyph_id':ch[1],'origin_points':origin,'bbox_points':b,'render_ink_pixels':count})
            if glyphs:
                for q in boxes:
                    iw=max(0,min(box[2],q[2])-max(box[0],q[0]));ih=max(0,min(box[3],q[3])-max(box[1],q[1]))
                    area=min(max(0,(box[2]-box[0])*(box[3]-box[1])),max(0,(q[2]-q[0])*(q[3]-q[1])))
                    if area>0 and iw*ih/area>.25:issues.append('NATIVE_OVERLAPPING_TEXT_TRACES_PENDING');break
                boxes.append(box)
            rows.append({'sequence':t.get('seqno'),'type':typ,'opacity':opacity,'color':list(color) if isinstance(color,(tuple,list)) else color,'color_space':cs,
                         'bbox_points':box,'glyphs':glyphs})
        if Counter(trace_chars)!=Counter(c for c in native if not c.isspace()):issues.append('NATIVE_TEXT_EXTRACTION_TRACE_GLYPH_MISMATCH')
        return {'trace_span_count':len(trace),'glyph_count':len(trace_chars),'spans':rows,
                'coverage_status':'VISIBILITY_CHECK_PASSED_NOT_AUTHENTICITY' if not issues else 'TRACE_VISIBILITY_PENDING'},sorted(set(issues))
    except (ImportError,ValueError,OSError,RuntimeError,TypeError,KeyError):
        return {'coverage_status':'TRACE_VISIBILITY_UNAVAILABLE','spans':[]},['NATIVE_GLYPH_VISIBILITY_CHECK_UNAVAILABLE']

def _bounded_embedded_stream(doc,xref,remaining):
    """Check declared and actual compressed bytes before bounded decompression."""
    try:
        size=doc.xref_get_key(xref,'Params/Size');length=doc.xref_get_key(xref,'Length')
        if size[0]!='int' or length[0]!='int':return None,'EMBEDDED_STREAM_SIZE_OR_LENGTH_UNKNOWN'
        size=int(size[1]);length=int(length[1])
        if size<=0 or length<=0 or size>remaining or length>MAX_BYTES:return None,'EMBEDDED_STREAM_SIZE_LIMIT'
        filt=doc.xref_get_key(xref,'Filter');parms=doc.xref_get_key(xref,'DecodeParms')
        if parms[0]!='null':return None,'EMBEDDED_STREAM_DECODE_PARAMETERS_PENDING'
        stored=doc.xref_stream_raw(xref)
        if not isinstance(stored,bytes) or len(stored)!=length:return None,'EMBEDDED_STREAM_RAW_LENGTH_MISMATCH'
        if filt[0]=='null':data=stored
        elif filt==('name','/FlateDecode'):
            decoder=zlib.decompressobj();data=decoder.decompress(stored,min(remaining,size)+1)
            if not decoder.eof or decoder.unconsumed_tail or decoder.unused_data:return None,'EMBEDDED_STREAM_BOUNDED_DECODE_FAILED'
        else:return None,'EMBEDDED_STREAM_FILTER_UNSUPPORTED'
        if len(data)!=size:return None,'EMBEDDED_STREAM_DECLARED_SIZE_MISMATCH'
        return digest(data),None
    except (ValueError,TypeError,OSError,RuntimeError,zlib.error):return None,'EMBEDDED_STREAM_BOUNDED_READ_FAILED'

def _attachment_declared_safe(info,remaining):
    size=info.get('size');length=info.get('length')
    return type(size) is int and type(length) is int and 0<size<=remaining and 0<length<=MAX_BYTES

def _make_pdf(raw):
    try:import fitz
    except ImportError:return {'format':'PDF','issues':['LOCAL_PDF_DECODER_UNAVAILABLE'],'pages':[],'tables':[]},[]
    issues=[];pages=[];tables=[];embedded=[];unread_embedded=[];ocr_calls=0;ocr_deadline=None
    try:doc=fitz.open(stream=raw,filetype='pdf')
    except Exception:return {'format':'PDF','issues':['PDF_OPEN_FAILED'],'pages':[],'tables':[]},[]
    try:
        if doc.needs_pass:return {'format':'PDF','issues':['ENCRYPTED_PDF_NOT_READ'],'pages':[],'tables':[]},[]
        n=doc.page_count
        if not 0<n<=MAX_PAGES:return {'format':'PDF','physical_page_count':n,'issues':['PDF_PAGE_LIMIT_OR_EMPTY'],'pages':[],'tables':[]},[]
        if doc.is_repaired:issues.append('PDF_STRUCTURE_REPAIRED_NOT_INDEPENDENTLY_VERIFIED')
        names=doc.embfile_names()
        if len(names)>MAX_ATTACHMENTS:
            return {'format':'PDF','physical_page_count':n,'issues':['PDF_EMBEDDED_FILE_LIMIT'],'pages':[],'tables':[],
                    'unread_embedded_inventory':[{'name':name,'locator':'PDF_NAME_TREE_EMBEDDED_FILE','status':'FILE_COUNT_LIMIT'} for name in names]},[]
        filespec=0;streamcount=0;associated=False;embedded_stream_hashes=[];streamrefs=set();unknown_ef=False
        if doc.xref_length()>200_000:issues.append('PDF_OBJECT_INVENTORY_LIMIT');unknown_ef=True
        else:
            for i in range(1,doc.xref_length()):
                try:obj=doc.xref_object(i,compressed=True)
                except Exception:issues.append('PDF_OBJECT_READ_FAILED');unknown_ef=True;continue
                if re.search(r'/Type\s*/EmbeddedFile\b',obj):streamcount+=1;streamrefs.add(i)
                if re.search(r'/EF\s*(?:<<|\d+\s+\d+\s+R)',obj):
                    filespec+=1;matches=re.findall(r'/EF\s*<<([^>]+)>>',obj)
                    if not matches:unknown_ef=True
                    for segment in matches:
                        refs=re.findall(r'/(?:F|UF|DOS|Mac|Unix)\s*(\d+)\s+\d+\s+R',segment)
                        if not refs:unknown_ef=True
                        streamrefs.update(map(int,refs))
                if re.search(r'/AF\s*(?:\[|\d+\s+\d+\s+R)',obj):associated=True
        remaining=MAX_BYTES
        for i in sorted(streamrefs):
            h,problem=_bounded_embedded_stream(doc,i,remaining)
            if problem:
                issues.append(problem);unread_embedded.append({'locator':'PDF_STREAM_XREF_'+str(i),'status':problem})
            else:
                embedded_stream_hashes.append(h)
                remaining-=int(doc.xref_get_key(i,'Params/Size')[1])
        safe_streams=not unknown_ef and len(embedded_stream_hashes)==len(streamrefs)
        if unknown_ef:issues.append('UNRESOLVED_EMBEDDED_FILE_DICTIONARY')
        if associated:issues.append('PDF_ASSOCIATED_FILE_RELATIONSHIP_REVIEW_PENDING')
        for name in names:
            try:info=doc.embfile_info(name)
            except Exception:info={}
            remaining=MAX_BYTES-sum(len(z['raw']) for z in embedded)
            if not safe_streams or not _attachment_declared_safe(info,remaining):
                issues.append('PDF_EMBEDDED_FILE_SIZE_OR_STREAM_NOT_PREVERIFIED')
                unread_embedded.append({'name':name,'locator':'PDF_NAME_TREE_EMBEDDED_FILE','reported_size':info.get('size'),
                                       'reported_length':info.get('length'),'status':'PREDECODE_LIMIT_OR_UNKNOWN'})
                continue
            try:
                raw_child=doc.embfile_get(name)
                if len(raw_child)!=info['size'] or digest(raw_child) not in embedded_stream_hashes:
                    issues.append('PDF_EMBEDDED_FILE_POSTDECODE_IDENTITY_MISMATCH')
                    unread_embedded.append({'name':name,'locator':'PDF_NAME_TREE_EMBEDDED_FILE','status':'POSTDECODE_MISMATCH'})
                else:embedded.append({'name':name,'raw':raw_child,'locator':'PDF_NAME_TREE_EMBEDDED_FILE'})
            except Exception:issues.append('PDF_EMBEDDED_FILE_EXTRACTION_FAILED')
        for index,page in enumerate(doc):
            pn=index+1;pi=[];rect=page.rect;width=float(rect.width);height=float(rect.height)
            page_rec={'page_number':pn,'page_rect_points':_bbox(rect),'media_box_points':_bbox(page.mediabox),
                      'crop_box_points':_bbox(page.cropbox),'rotation_degrees':page.rotation,'coordinate_scope':'NATIVE_PDF_PAGE_POINTS'}
            if width<=0 or height<=0 or width*height*4>MAX_PIXELS:
                page_rec.update(issues=['PAGE_RENDER_LIMIT_OR_INVALID_DIMENSIONS'],native_text='',native_blocks=[])
                pages.append(page_rec);continue
            if page.rotation or page.cropbox!=page.mediabox:pi.append('PAGE_ROTATION_OR_CROP_LAYOUT_REVIEW_PENDING')
            txt=page.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES,sort=True)
            blocks=[];boxes=[];chunks=[];char_cursor=0
            for b in txt.get('blocks',[]):
                if b.get('type')!=0:continue
                for l in b.get('lines',[]):
                    line=[];spans=[]
                    for s in l.get('spans',[]):
                        v=s.get('text','');box=_bbox(s['bbox'])
                        if v:boxes.append(box)
                        if '\ufffd' in v or any(ord(c)<32 and c not in '\t\n\r' for c in v):pi.append('NATIVE_UNMAPPED_OR_CONTROL_GLYPH')
                        if v and (box[0]<-1 or box[1]<-1 or box[2]>width+1 or box[3]>height+1):pi.append('NATIVE_TEXT_OUTSIDE_VISIBLE_PAGE')
                        start=char_cursor+sum(len(v0) for v0 in line);line.append(v)
                        spans.append({'text':v,'bbox_points':box,'page_text_start':start,'page_text_end':start+len(v)})
                    value=''.join(line)
                    if value:
                        blocks.append({'native_block_number':b.get('number'),'line_bbox_points':_bbox(l['bbox']),
                                       'page_text_start':char_cursor,'page_text_end':char_cursor+len(value),'spans':spans})
                        chunks.append(value+'\n');char_cursor+=len(value)+1
            native=''.join(chunks)
            # Multiple disjoint text lines occupying the same row may encode a
            # table or multi-column reading order not established by extraction.
            for i,b in enumerate(blocks):
                a=b['line_bbox_points']
                if any(min(a[3],c['line_bbox_points'][3])-max(a[1],c['line_bbox_points'][1])>2 and
                       (a[2]+8<c['line_bbox_points'][0] or c['line_bbox_points'][2]+8<a[0]) for c in blocks[i+1:]):
                    pi.append('DISJOINT_TEXT_COLUMNS_OR_TABLE_ORDER_PENDING');break
            image_info=[{'bbox_points':_bbox(x['bbox']),'pixel_width':x.get('width'),'pixel_height':x.get('height')}
                        for x in page.get_image_info()]
            logs=page.get_bboxlog()
            visual_kinds=sorted(set(x[0] for x in logs))
            if image_info or 'fill-image' in visual_kinds:pi.append('IMAGE_OR_MIXED_NATIVE_TEXT_COVERAGE_PENDING')
            if any(k not in ('fill-text','stroke-text','fill-image') for k in visual_kinds):
                pi.append('NON_TEXT_OR_HIDDEN_RENDER_OPERATIONS_REVIEW_PENDING')
            # Inspect annotations and widgets without triggering external links.
            anns=[];annotations=list(page.annots() or [])
            for anno in annotations:
                typ=anno.type[1];anns.append({'type':typ,'bbox_points':_bbox(anno.rect),'xref':anno.xref})
                if typ=='FileAttachment':
                    try:
                        info=anno.file_info or {};name=info.get('filename') or 'attached-file';loc='PAGE_'+str(pn)+'_ANNOTATION_'+str(anno.xref)
                        if not safe_streams or not _attachment_declared_safe(info,MAX_BYTES-sum(len(z['raw']) for z in embedded)):
                            issues.append('PDF_ANNOTATION_FILE_SIZE_OR_STREAM_NOT_PREVERIFIED')
                            unread_embedded.append({'name':name,'locator':loc,'reported_size':info.get('size'),'reported_length':info.get('length'),'status':'PREDECODE_LIMIT_OR_UNKNOWN'})
                        else:
                            raw_child=anno.get_file()
                            if len(raw_child)!=info['size'] or digest(raw_child) not in embedded_stream_hashes:
                                issues.append('PDF_ANNOTATION_FILE_POSTDECODE_IDENTITY_MISMATCH')
                                unread_embedded.append({'name':name,'locator':loc,'status':'POSTDECODE_MISMATCH'})
                            else:embedded.append({'name':name,'raw':raw_child,'locator':loc})
                    except Exception:issues.append('PDF_ANNOTATION_FILE_EXTRACTION_FAILED')
                else:pi.append('PDF_ANNOTATION_CONTENT_REVIEW_PENDING')
            if page.get_links() or list(page.widgets() or []):pi.append('PDF_LINK_OR_FORM_FIELD_REVIEW_PENDING')
            draws=page.get_drawings()
            if draws:
                pi.append('VECTOR_LAYOUT_OR_TABLE_COMPLETENESS_PENDING')
                try:
                    finder=page.find_tables()
                    for ti,t in enumerate(finder.tables):
                        vals=t.extract();cells=[_bbox(c) if c else None for c in t.cells]
                        tables.append({'page_number':pn,'table_index':ti,'bbox_points':_bbox(t.bbox),'cell_bbox_points':cells,
                                       'rows':vals,'row_count':t.row_count,'column_count':t.col_count,
                                       'coverage_status':'EXTRACTED_CANDIDATE_MERGED_CELLS_FOOTNOTES_LAYOUT_NOT_VERIFIED'})
                except Exception:pi.append('PDF_TABLE_DETECTION_FAILED')
            pix=page.get_pixmap(matrix=fitz.Matrix(2,2),colorspace=fitz.csGRAY,alpha=False)
            ink=_render_ink_outside(pix,boxes,width,height)
            if ink is None:pi.append('RENDER_INK_COVERAGE_CHECK_UNAVAILABLE')
            elif ink['outside_native_text_bbox_pixel_count']>0:pi.append('RENDER_INK_OUTSIDE_NATIVE_TEXT_BBOX')
            if native.strip() and ink and ink['ink_pixel_count']==0:pi.append('NATIVE_TEXT_NOT_VISIBLE_IN_RENDER')
            if not native.strip() and ink and ink['ink_pixel_count']>0:pi.append('NONEMPTY_RENDER_WITHOUT_NATIVE_TEXT')
            visibility,trace_issues=_trace_visibility(page,pix,width,height,native);pi.extend(trace_issues)
            requires_ocr=bool(image_info or 'fill-image' in visual_kinds or not native.strip() and ink and ink['ink_pixel_count']>0)
            ocr=None
            if requires_ocr:
                if ocr_deadline is None:ocr_deadline=time.monotonic()+MAX_OCR_SECONDS_PER_FILE
                if ocr_calls>=MAX_OCR_CALLS_PER_FILE or time.monotonic()>=ocr_deadline:
                    ocr={'status':'LOCAL_OCR_FILE_CALL_OR_TIME_BUDGET_EXHAUSTED','words':[]}
                else:
                    ocr_calls+=1;ocr=_ocr(pix,width,height,ocr_deadline)
            if ocr:
                crop_ocr=[]
                for image in image_info[:MAX_OCR_REGIONS_PER_PAGE]:
                    bx=image['bbox_points'];clip=fitz.Rect(bx)&rect
                    if clip.is_empty or clip.width*clip.height*4>MAX_PIXELS:continue
                    crop=page.get_pixmap(matrix=fitz.Matrix(2,2),clip=clip,colorspace=fitz.csGRAY,alpha=False)
                    if ocr_calls>=MAX_OCR_CALLS_PER_FILE or time.monotonic()>=ocr_deadline:
                        cr={'status':'LOCAL_OCR_FILE_CALL_OR_TIME_BUDGET_EXHAUSTED','words':[]}
                    else:
                        ocr_calls+=1;cr=_ocr(crop,clip.width,clip.height,ocr_deadline)
                    crop_ocr.append({'image_placement_bbox_points':bx,'crop_render_sha256':digest(crop.samples),
                                     'coordinate_scope':'OCR_WORD_PAGE_BBOX_RELATIVE_TO_IMAGE_CROP_ORIGIN',
                                     'crop_origin_page_points':[clip.x0,clip.y0],'result':cr})
                ocr['image_region_candidates']=crop_ocr
                if len(image_info)>MAX_OCR_REGIONS_PER_PAGE:pi.append('IMAGE_REGION_OCR_ENUMERATION_LIMIT')
                ocr_words=' '.join(w['reported_text'] for w in ocr.get('words',[]))
                ocr['native_text_sha256']=digest(native.encode())
                ocr['native_and_ocr_candidate_normalized_text_differ']=re.sub(r'\s+','',native)!=re.sub(r'\s+','',ocr_words)
                pi.append('OCR_TEXT_AND_VISUAL_COVERAGE_NOT_INDEPENDENTLY_VERIFIED')
            page_rec.update(native_text=native,native_blocks=blocks,image_placements=image_info,visual_operations=visual_kinds,
                annotation_inventory=anns,render_sha256=digest(pix.samples),render_pixels=[pix.width,pix.height],
                ink_coverage=ink,native_glyph_visibility=visibility,ocr_candidate=ocr,issues=sorted(set(pi)),
                actually_blank_render=bool(not native.strip() and ink and ink['ink_pixel_count']==0 and not pi))
            pages.append(page_rec)
        if len(embedded)>MAX_ATTACHMENTS:issues.append('PDF_EMBEDDED_FILE_LIMIT')
        if max(filespec,streamcount,len(streamrefs))>len(embedded) or set(embedded_stream_hashes)-{digest(x['raw']) for x in embedded if isinstance(x['raw'],bytes)}:
            issues.append('UNENUMERATED_EMBEDDED_FILE_OBJECTS')
        if any(not isinstance(x['raw'],bytes) or not x['raw'] or len(x['raw'])>MAX_BYTES for x in embedded):issues.append('EMBEDDED_FILE_EMPTY_OR_LIMIT')
        if sum(len(x['raw']) for x in embedded)>MAX_BYTES:issues.append('EMBEDDED_FILE_AGGREGATE_LIMIT')
        for p in pages:issues.extend('P'+str(p['page_number'])+':'+e for e in p['issues'])
        return {'format':'PDF','physical_page_count':n,'issues':sorted(set(issues)),'pages':pages,'tables':tables,
            'ocr_budget':{'max_calls_per_file':MAX_OCR_CALLS_PER_FILE,'actual_calls':ocr_calls,'max_seconds_from_first_ocr':MAX_OCR_SECONDS_PER_FILE,'max_image_regions_per_page':MAX_OCR_REGIONS_PER_PAGE,'remaining_images_never_certified_complete':True},
            'unread_embedded_inventory':unread_embedded,
            'embedded_object_inventory':{'name_tree_count':len(names),'file_spec_count':filespec,'embedded_stream_count':streamcount,
                                          'associated_file_relation_present':associated,'enumerated_stream_sha256':embedded_stream_hashes}},embedded
    except Exception as e:
        return {'format':'PDF','physical_page_count':doc.page_count,'issues':sorted(set(issues+['PDF_LOCAL_EXTRACTION_FAILED:'+type(e).__name__])),
                'pages':pages,'tables':tables,'unread_embedded_inventory':unread_embedded},embedded
    finally:doc.close()

@lru_cache(maxsize=3)
def _extract(raw,kind,runtime_signature):
    if raw.startswith(b'%PDF-'):
        data,embedded=_make_pdf(raw)
    elif kind=='DOCX':
        from docx_views import inspect_original
        data,embedded=inspect_original(raw),[]
    elif kind=='TEXT':
        try:
            s=raw.decode('utf-8','strict')
            if '\x00' in s:raise UnicodeError('NUL')
            data={'format':'UTF8_TEXT','physical_page_count':None,'issues':[],'pages':[],'tables':[],'native_text':s};embedded=[]
        except UnicodeError:data={'format':'TEXT','issues':['UTF8_TEXT_DECODE_FAILED'],'pages':[],'tables':[]};embedded=[]
    elif raw.startswith((b'\x89PNG\r\n\x1a\n',b'\xff\xd8\xff',b'II*\x00',b'MM\x00*')):
        # Local image OCR evidence, still never certify semantic completeness.
        try:
            import fitz
            from PIL import Image
            im=Image.open(io.BytesIO(raw));n=getattr(im,'n_frames',1);frames=[];calls=0;deadline=time.monotonic()+MAX_OCR_SECONDS_PER_FILE
            if n>MAX_PAGES:raise ValueError('frames')
            for i in range(n):
                im.seek(i);w,h=im.size
                if w*h>MAX_PIXELS:raise ValueError('pixels')
                gray=im.convert('L');pix=fitz.Pixmap(fitz.csGRAY,w,h,gray.tobytes(),False)
                if calls>=MAX_OCR_CALLS_PER_FILE or time.monotonic()>=deadline:
                    o={'status':'LOCAL_OCR_FILE_CALL_OR_TIME_BUDGET_EXHAUSTED','words':[]}
                else:calls+=1;o=_ocr(pix,w,h,deadline)
                frames.append({'page_number':i+1,'native_text':'','render_pixels':[w,h],'render_sha256':digest(pix.samples),
                               'ocr_candidate':o,'issues':['IMAGE_OCR_SEMANTIC_COVERAGE_PENDING']})
            data={'format':'IMAGE','physical_page_count':n,'issues':['IMAGE_OCR_SEMANTIC_COVERAGE_PENDING'],'pages':frames,'tables':[],
                  'ocr_budget':{'max_calls_per_file':MAX_OCR_CALLS_PER_FILE,'actual_calls':calls,'max_seconds_from_first_ocr':MAX_OCR_SECONDS_PER_FILE,
                                'remaining_images_never_certified_complete':True}};embedded=[]
        except Exception as e:data={'format':'IMAGE','issues':['LOCAL_IMAGE_DECODER_FAILED_OR_LIMIT:'+type(e).__name__],'pages':[],'tables':[]};embedded=[]
    else:data={'format':'UNSUPPORTED_BINARY','issues':['ORIGINAL_BINARY_FORMAT_NOT_SUPPORTED'],'pages':[],'tables':[]};embedded=[]
    data.update(contract_id=CONTRACT,raw_sha256=digest(raw),raw_byte_count=len(raw),
                original_supplied_bytes_hash_verified=True,authentication_or_legal_truth_not_verified=True,
                physical_visual_coverage_scope='PLAIN_NATIVE_TEXT_RENDER_BBOX_AND_INVENTORY_ONLY',
                full_document_machine_gate_pass=not data['issues'],
                embedded_inventory=[{'name':x['name'],'locator':x['locator'],'raw_sha256':digest(x['raw']),'raw_byte_count':len(x['raw'])}
                                   for x in embedded if isinstance(x['raw'],bytes)])
    if data['format']=='DOCX':
        data['physical_visual_coverage_scope']='MAIN_PART_REVISION_VIEWS_ONLY'
    return data,embedded

# OCR availability and wall-time are observations, not a pure function. Scope
# the authoritative result to a single public input execution; do not promote
# caller receipts, or reuse a previous execution's time-budget observation.
_EXTRACTION_EPOCH=ContextVar("jwz_original_extraction_epoch",default=None)

@contextmanager
def extraction_epoch():
    prior=_EXTRACTION_EPOCH.get()
    if prior is not None:
        yield prior
        return
    cache={}
    token=_EXTRACTION_EPOCH.set(cache)
    try:yield cache
    finally:
        _EXTRACTION_EPOCH.reset(token)

def extraction(item):
    raw,issues=payload(item)
    if raw is None:return None,[],issues
    mime=str(item.get('mime_type') or item.get('media_type') or '').lower()
    name=str(item.get('file_name') or '')
    kind='TEXT' if mime.startswith('text/plain') or name.lower().endswith('.txt') else 'AUTO'
    if name.lower().endswith('.docx') or mime=='application/vnd.openxmlformats-officedocument.wordprocessingml.document':
        kind='DOCX'
    signature=os.environ.get("TESSDATA_PREFIX","")
    epoch=_EXTRACTION_EPOCH.get()
    if epoch is None:
        d,children=_extract(raw,kind,signature)
    else:
        key=(digest(raw),len(raw),kind,signature)
        # Re-read and independently hash the actual provided bytes on every
        # invocation. The private in-process cache is populated exclusively by
        # the real decoder, not a previously supplied receipt. Structurally
        # validate the subsequent text/page/attachment projection as before.
        if key not in epoch:
            # Do not let the compatibility LRU (used by standalone callers)
            # leak timed OCR observations between different case executions.
            epoch[key]=_extract.__wrapped__(raw,kind,signature)
        d,children=epoch[key]
    return deepcopy(d),deepcopy(children),[]

def projection(rec):
    if rec['format']=='DOCX':return '',None
    if rec['format']=='UTF8_TEXT':return rec.get('native_text',''),None
    pages=[];cursor=0
    for p in rec.get('pages',[]):
        s=p.get('native_text','')
        pages.append({'page_number':p['page_number'],'text':s,'start':cursor,'end':cursor+len(s),
                      'read_complete':not p.get('issues'),'blank_page':p.get('actually_blank_render',False)})
        cursor+=len(s)
    return ''.join(p['text'] for p in pages),pages

def prepare(item):
    """Before ordinary registration, add actual local extraction and embedded originals."""
    if not any(k in item and item[k] is not None for k in RAW_FIELDS):return item
    rec,children,issues=extraction(item)
    if rec is None:
        item['_raw_machine_input_issues']=issues;return item
    body,pages=projection(rec);problems=[]
    for field in ('body','text','original_text','extracted_text','transcript','content','ocr_text'):
        supplied=item.get(field)
        if isinstance(supplied,str) and supplied and supplied!=body:problems.append('SUPPLIED_'+field.upper()+'_DIFFERS_FROM_ACTUAL_NATIVE_EXTRACTION')
    supplied_body=item.get('body')
    if isinstance(supplied_body,str) and supplied_body and supplied_body!=body:item['_raw_machine_supplied_body']=supplied_body
    if isinstance(item.get('pages'),list) and item['pages']!=pages:item['_raw_machine_supplied_pages']=deepcopy(item['pages']);problems.append('SUPPLIED_PAGE_MAP_DIFFERS_FROM_ACTUAL_NATIVE_EXTRACTION')
    if any(item.get(k) is not None and item[k]!=rec['raw_sha256'] for k in ('file_sha256','raw_sha256')):problems.append('DECLARED_RAW_SHA_MISMATCH')
    if pages is not None:
        for k,v in [('page_count',rec.get('physical_page_count')),('read_page_count',len([p for p in pages if p['read_complete']]))]:
            if item.get(k) is not None and item[k]!=v:problems.append('DECLARED_'+k.upper()+'_DIFFERS_FROM_ACTUAL_PHYSICAL_READ')
            if v is not None:item[k]=v
        item['pages']=pages
    if item.get('body_complete') is False:problems.append('EXPLICIT_ORIGINAL_INPUT_PARTIAL')
    item['body']=body;item['body_complete']=bool(rec['full_document_machine_gate_pass'] and not problems)
    item['_raw_machine_receipt']=rec;item['_raw_machine_input_issues']=sorted(set(problems))
    # Children remain the exact embedded bytes, not text substituted into parent.
    if children:
        declared=item.get('embedded_attachments') or []
        if not isinstance(declared,list):
            item['_raw_machine_input_issues'].append('EXISTING_EMBEDDED_ATTACHMENT_INVENTORY_INVALID');declared=[]
        actual=[]
        for i,c in enumerate(children,1):
            if not isinstance(c['raw'],bytes) or not c['raw'] or len(c['raw'])>MAX_BYTES:continue
            if i>MAX_ATTACHMENTS:break
            name=str(c['name']);raw=c['raw']
            if sum(len(z['raw']) for z in children[:i])>MAX_BYTES:break
            actual.append({'doc_id':str(item['doc_id'])+'::EMBEDDED_FILE_'+str(i),'source_root':str(item.get('source_root') or item['doc_id'])+'::EMBEDDED_FILE_'+str(i),
                'file_name':name,'file_content_base64':base64.b64encode(raw).decode('ascii'),
                'file_sha256':digest(raw),'embedded_original_locator':c['locator']})
        item['embedded_attachments']=declared+actual
    # Receipts and derived extraction are replayed from the original bytes at build.
    return item

def checked_receipt(item,children):
    rec,embedded,issues=extraction(item)
    if rec is None:return None,issues or (['RAW_MACHINE_RECEIPT_WITHOUT_ORIGINAL_BYTES'] if item.get('_raw_machine_receipt') else [])
    checks=list(rec['issues'])
    if item.get('_raw_machine_receipt')!=rec:checks.append('RAW_MACHINE_RECEIPT_MISSING_OR_CHANGED')
    body,pages=projection(rec)
    if item.get('body')!=body or pages is not None and item.get('pages')!=pages:checks.append('RAW_MACHINE_TEXT_PAGE_PROJECTION_CHANGED')
    for k in ('file_sha256','raw_sha256'):
        if item.get(k) is not None and item[k]!=rec['raw_sha256']:checks.append('DECLARED_RAW_SHA_MISMATCH')
    for field in ('text','original_text','extracted_text','transcript','content','ocr_text','_raw_machine_supplied_body'):
        if isinstance(item.get(field),str) and item[field] and item[field]!=body:checks.append('SUPPLIED_'+field.upper()+'_DIFFERS_FROM_ACTUAL_NATIVE_EXTRACTION')
    if item.get('_raw_machine_supplied_pages') is not None:checks.append('SUPPLIED_PAGE_MAP_DIFFERS_FROM_ACTUAL_NATIVE_EXTRACTION')
    checks.extend(item.get('_raw_machine_input_issues') or [])
    for i,c in enumerate(embedded,1):
        did=str(item['doc_id'])+'::EMBEDDED_FILE_'+str(i)
        found=[x for x in children if x.get('doc_id')==did]
        if len(found)!=1 or payload(found[0])[0]!=c['raw'] or found[0].get('embedded_original_locator')!=c['locator']:
            checks.append('RAW_EMBEDDED_FILE_MISSING_OR_CHANGED:'+str(i))
    return rec,sorted(set(checks))
