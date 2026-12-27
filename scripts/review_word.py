"""Create a detached, text-only Word review copy. No file access or editing.

LF separates paragraphs. Other XML-compatible characters (including CR, tabs
and spaces) are literal text. Tables, images, footnotes and layout are neither
imported nor inferred. Automated revisions do not identify any case actor.
"""
from io import BytesIO
from itertools import count, zip_longest
import re
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from rapidfuzz.distance import LCSseq, Levenshtein

from docx_views import W, PR, R, read_views

_TYPES = b'''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>'''
_REL = f'''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="{PR}">
<Relationship Id="rId1" Type="{R}/officeDocument" Target="word/document.xml"/>
</Relationships>'''.encode()
_INVALID = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]')


def _runs(a, b):
    """Keep unchanged text. Bound fine-grained alignment on long paragraphs."""
    if a == b:
        yield None, a
        return
    if max(len(a), len(b)) <= 12000:
        ops = Levenshtein.opcodes(a, b)
        if len(ops) <= 512:
            for op, i, j, k, l in ops:
                if op == 'equal':
                    yield None, a[i:j]
                else:
                    if i < j:
                        yield 'del', a[i:j]
                    if k < l:
                        yield 'ins', b[k:l]
            return
    yield 'del', a
    yield 'ins', b


def _paragraph_pairs(old, new):
    # A paragraph revision marks its terminating break. Leave the final
    # paragraph mark intact even when adding/removing a trailing line.
    # Lock unchanged blocks before comparing text within the gaps. Simple
    # substitution costs can otherwise erase an unchanged shifted paragraph.
    left = right = 0
    for x, y, size in LCSseq.opcodes(old[:-1], new[:-1]).as_matching_blocks():
        yield from zip_longest(old[left:x], new[right:y])
        yield from zip(old[x:x+size], new[y:y+size])
        left, right = x + size, y + size
    yield old[-1], new[-1]


def render(before: str, after: str) -> bytes:
    """Return a minimal OOXML package only if both revision views round-trip."""
    if not isinstance(before, str) or not isinstance(after, str):
        raise TypeError('REVIEW_PLAIN_TEXT_REQUIRED')
    if len(before) + len(after) > 1_000_000 or max(before.count('\n'), after.count('\n')) >= 12000:
        raise ValueError('REVIEW_TEXT_OR_PARAGRAPH_LIMIT')
    if _INVALID.search(before) or _INVALID.search(after):
        raise ValueError('REVIEW_INVALID_XML_CHARACTER')
    old, new = before.split('\n'), after.split('\n')
    doc = ET.Element('w:document', {'xmlns:w': W})
    body = ET.SubElement(doc, 'w:body')
    ids = count(1)

    def revision(parent, kind):
        number = next(ids)
        if number > 30000:
            raise ValueError('REVIEW_REVISION_LIMIT')
        return ET.SubElement(parent, 'w:' + kind,
                             {'w:id': str(number), 'w:author': 'Automated text comparison'})

    for a, b in _paragraph_pairs(old, new):
        p = ET.SubElement(body, 'w:p')
        if a is None or b is None:
            kind = 'ins' if a is None else 'del'
            marks = ET.SubElement(ET.SubElement(p, 'w:pPr'), 'w:rPr')
            revision(marks, kind)
            runs = [(kind, b if a is None else a)]
        else:
            runs = _runs(a, b)
        for kind, text in runs:
            if not text:
                continue
            container = revision(p, kind) if kind else p
            run = ET.SubElement(container, 'w:r')
            tag = 'w:delText' if kind == 'del' else 'w:t'
            ET.SubElement(run, tag, {'xml:space': 'preserve'}).text = text
    xml = ET.tostring(doc, encoding='utf-8', xml_declaration=True).replace(b'\r', b'&#13;')
    buf = BytesIO()
    with ZipFile(buf, 'w') as package:
        for name, payload in (('[Content_Types].xml', _TYPES), ('_rels/.rels', _REL),
                              ('word/document.xml', xml)):
            package.writestr(ZipInfo(name), payload, compress_type=ZIP_DEFLATED)
    raw = buf.getvalue()
    views = read_views(raw)
    if views['reject_view'] != old or views['accept_view'] != new:
        raise ValueError('REVIEW_REVISION_TEXT_REPLAY_FAILED')
    return raw
