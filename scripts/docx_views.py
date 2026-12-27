"""Two read-only views of Word revisions. No write-back or layout certification.

qn and view_paras from Big Stephen's docx-trackdiff scripts/verify_tracked.py
at 1b873b586b1c12b6e831f4bac8c121be102a39ab, MIT. See third_party.
"""
from hashlib import sha256
import io
import zipfile
import zlib
from xml.etree import ElementTree as ET
from rapidfuzz.distance import Levenshtein

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PR = 'http://schemas.openxmlformats.org/package/2006/relationships'
NS = {'w': W, 'm': M, 'r': R}

def qn(tag):
    pre, local = tag.split(':')
    return '{%s}%s' % ({'w': W, 'm': M, 'r': R}[pre], local)

def view_paras(tree, mode):
    """mode='accept': keep ins, drop del.  mode='reject': keep del(as text), drop ins.
    Paragraph-level marks: ins paragraph -> only in accept; del paragraph -> only in reject."""
    out = []
    for p in tree.findall('.//w:p', NS):
        pPr = p.find(qn('w:pPr'))
        para_ins = para_del = False
        if pPr is not None:
            rPr = pPr.find(qn('w:rPr'))
            if rPr is not None:
                para_ins = rPr.find(qn('w:ins')) is not None
                para_del = rPr.find(qn('w:del')) is not None
        if mode == 'accept' and para_del:
            continue
        if mode == 'reject' and para_ins:
            continue
        texts = []
        def walk(el, in_ins=False, in_del=False):
            tag = el.tag
            if tag == qn('w:ins'): in_ins = True
            if tag == qn('w:del'): in_del = True
            if tag == qn('w:t') or tag == qn('m:t'):
                if mode == 'accept' and not in_del:
                    texts.append(el.text or '')
                if mode == 'reject' and not in_ins:
                    texts.append(el.text or '')
            elif tag == qn('w:delText'):
                if mode == 'reject' and not in_ins:
                    texts.append(el.text or '')
            for c in el:
                walk(c, in_ins, in_del)
        walk(p)
        out.append(''.join(texts))
    return out


def read_views(raw, limit=16_000_000):
    """Read the main part, inventory every part by digest, never follow links."""
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries = z.infolist()
        if len(entries) > 1024 or len(set(z.namelist())) != len(entries):
            raise ValueError('DOCX_AMBIGUOUS_PARTS_OR_LIMIT')
        if sum(e.file_size for e in entries) > limit:
            raise ValueError('DOCX_PART_LIMIT')
        parts = {}
        xml = None
        for info in entries:
            if info.flag_bits & 1 or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise ValueError('DOCX_UNSUPPORTED_PART_ENCODING')
            with z.open(info) as stream:
                content = stream.read(info.file_size + 1)
            if len(content) != info.file_size:
                raise ValueError('DOCX_PART_LENGTH_DRIFT')
            parts[info.filename] = sha256(content).hexdigest()
            if info.filename == 'word/document.xml':
                xml = content
    if not xml or b'\0' in xml or b'<!DOCTYPE' in xml or b'<!ENTITY' in xml:
        raise ValueError('DOCX_MAIN_PART_INVALID_OR_UNSUPPORTED')
    tree = ET.fromstring(xml.decode('utf-8-sig'))
    if tree.tag != qn('w:document') or tree.find(qn('w:body')) is None:
        raise ValueError('DOCX_INVALID_TEXT_ROOT')
    risky = {qn('w:'+n) for n in ('moveFrom','moveTo','vanish','webHidden','specVanish','instrText',
                                 'fldSimple','altChunk','object','drawing','pict','txbxContent',
                                 'delText','rPrChange','pPrChange','del','ins','fldChar','tab','br','cr')}
    inventory, flags = [], set()
    count = 0
    stack = [(tree, 0)]
    while stack:
        element, depth = stack.pop()
        count += 1
        if count > 220000 or depth > 100:
            raise ValueError('DOCX_XML_STRUCTURE_LIMIT')
        if element.tag in risky:
            flags.add(element.tag.split('}')[-1])
        if element.tag in (qn('w:ins'), qn('w:del')):
            inventory.append({'operation': element.tag.split('}')[-1],
                              **{k:element.get(qn('w:'+k)) for k in ('id','author','date')}})
        if element.tag == qn('w:p') and any(x is not element and x.tag == qn('w:p') for x in element.iter()):
            raise ValueError('DOCX_NESTED_PARAGRAPHS_REQUIRE_LAYOUT')
        stack.extend((child, depth+1) for child in reversed(element))
    before, after = view_paras(tree, 'reject'), view_paras(tree, 'accept')
    old, new = '\n'.join(before), '\n'.join(after)
    differences = None
    if max(len(old), len(new)) <= 12000:
        differences = [list(op) for op in Levenshtein.opcodes(old,new) if op.tag != 'equal']
    return {'part_sha256': parts, 'main_part': 'word/document.xml', 'revisions': inventory,
            'reject_view': before, 'accept_view': after, 'changed_character_ranges': differences,
            'content_flags': sorted(flags), 'other_parts_used_as_proof': False,
            'physical_pages_verified': False, 'revisions_applied': False}


def inspect_original(raw):
    rec = {'format':'DOCX', 'physical_page_count':None, 'tables':[], 'pages':[],
           'issues':['DOCX_LAYOUT_AND_OTHER_PARTS_REVIEW_PENDING']}
    try:
        rec['docx_views'] = read_views(raw)
        if rec['docx_views']['content_flags']:
            rec['issues'].append('DOCX_REVISION_OR_VISIBILITY_REVIEW_PENDING')
    except (ValueError, zipfile.BadZipFile, ET.ParseError, OSError, RuntimeError, EOFError, zlib.error):
        rec['issues'].append('DOCX_UNREADABLE_OR_LIMIT')
    return rec
