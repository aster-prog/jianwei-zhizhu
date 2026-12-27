"""Detached text revision tests using synthetic strings and no source file."""
import io
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import review_word
from docx_views import NS, qn, read_views


class TextReview(unittest.TestCase):
    def check_views(self, old, new):
        raw = review_word.render(old, new)
        views = read_views(raw)
        self.assertEqual(views['reject_view'], old.split('\n'))
        self.assertEqual(views['accept_view'], new.split('\n'))
        self.assertFalse(views['revisions_applied'])
        self.assertFalse(views['physical_pages_verified'])
        return raw, views

    def test_blank_lines_whitespace_terminal_marks_and_literal_xml(self):
        for old, new in [('', ''), ('', '新增'), ('删除', ''), ('\n', '\n\n'), ('\n 甲 \n', '乙\n'),
                         ('\t编号\r\n甲\r乙', '\t编号\r\n甲乙\r'), ('尾段', '尾段\n追加'), ('段\n尾', '段'),
                         (' <w:t>甲 & "乙"</w:t> ', '　甲\t乙\u00a0丙😀\n')]:
            with self.subTest(old=old, new=new):
                self.check_views(old, new)

    def test_exact_original_no_edit_and_deterministic_copy(self):
        original = '甲陈述\n\n甲陈述\n尾段'
        raw, data = self.check_views(original, original)
        self.assertEqual(data['revisions'], [])
        self.assertEqual(raw, review_word.render(original, original))

    def test_shifted_unchanged_paragraph_stays_outside_insertions_and_deletions(self):
        raw, _ = self.check_views('旧段\n原文保留\n末段', '原文保留\n新增\n末段')
        with ZipFile(io.BytesIO(raw)) as z:
            doc = ET.fromstring(z.read('word/document.xml'))
        self.assertIn('原文保留', [t.text for t in doc.findall('.//w:p/w:r/w:t', NS)])

    def test_changed_character_and_inserted_paragraph_use_real_revision_marks(self):
        old = '证据材料\n甲未收到款项。\n收据\n收据\n结尾'
        new = '证据材料\n甲已收到款项。\n收据\n收据\n合成新增段\n结尾'
        raw, data = self.check_views(old, new)
        with ZipFile(io.BytesIO(raw)) as z:
            root = ET.fromstring(z.read('word/document.xml'))
        deleted = [t.text for t in root.findall('.//w:del/w:r/w:delText', NS)]
        self.assertEqual(deleted, ['未'])
        self.assertIn('已', [t.text for t in root.findall('.//w:ins/w:r/w:t', NS)])
        self.assertTrue(root.findall('.//w:pPr/w:rPr/w:ins', NS))
        self.assertTrue(all(r['author'] for r in data['revisions']))
        self.assertEqual(len(data['revisions']), len({r['id'] for r in data['revisions']}))
        reverse, _ = self.check_views(new, old)
        with ZipFile(io.BytesIO(reverse)) as z:
            tree = ET.fromstring(z.read('word/document.xml'))
        self.assertTrue(tree.findall('.//w:pPr/w:rPr/w:del', NS))

    def test_markup_is_literal_no_image_table_or_external_part(self):
        raw, data = self.check_views('|金额|100|', '|金额|200|\n![示意](file.png)\n<w:object/>')
        self.assertEqual(set(data['part_sha256']), {'[Content_Types].xml','_rels/.rels','word/document.xml'})
        with ZipFile(io.BytesIO(raw)) as z:
            doc = ET.fromstring(z.read('word/document.xml'))
            rel = ET.fromstring(z.read('_rels/.rels'))
        self.assertIsNone(doc.find('.//w:tbl', NS))
        self.assertIsNone(doc.find('.//w:object', NS))
        self.assertIsNone(doc.find('.//w:drawing', NS))
        self.assertEqual([r.get('Target') for r in rel], ['word/document.xml'])
        self.assertTrue(all(not r.get('TargetMode') for r in rel))
        self.assertEqual(doc.tag, qn('w:document'))

    def test_limits_invalid_text_and_replay_failure_stop_output(self):
        for invalid in (None, b'raw', {}, 1):
            with self.assertRaises(TypeError):
                review_word.render('text', invalid)
        for invalid in ('\x00', '\x0b', '\ud800', '\uffff', 'A' * 1_000_001, '\n' * 12000):
            with self.assertRaises(ValueError):
                review_word.render(invalid, 'text')
        with patch.object(review_word, 'read_views', return_value={'reject_view':['原'], 'accept_view':['错']}):
            with self.assertRaisesRegex(ValueError, 'REPLAY_FAILED'):
                review_word.render('原', '新')
        self.check_views('甲' * 12001, '乙' * 12001)

    @unittest.skipUnless(shutil.which('pandoc'), 'optional independent DOCX reader unavailable')
    def test_independent_reader_accept_and_reject(self):
        old = '原告主张\n甲未收到款项。\n末段'
        new = '原告主张\n新增一段\n甲已收到款项。\n末段'
        raw = review_word.render(old, new)
        for view, expected in [('accept', new), ('reject', old)]:
            converted = subprocess.run(['pandoc', '--track-changes=' + view, '-f', 'docx', '-t', 'plain'],
                                       input=raw, capture_output=True, check=True, timeout=20)
            self.assertEqual(converted.stdout.decode().strip().split('\n\n'), expected.split('\n'))
