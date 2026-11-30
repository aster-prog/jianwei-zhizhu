"""Distribution policy: release tests use only public decided-case references or generic mathematical corruption inputs.
Private case-specific regression fixtures may be archived externally, never shipped.
"""
from pathlib import Path
import unittest,json
from jsonschema import Draft202012Validator
from test_public_authority_source_to_terminal_v11347 import OFFICIAL_CASES,public_document_case
ROOT=Path(__file__).resolve().parents[1]

class PublicReleasePolicy(unittest.TestCase):
    def test_source_allowlist_and_provenance_classification(self):
        self.assertEqual(len(OFFICIAL_CASES),5)
        for item in OFFICIAL_CASES:
            if item['key'].startswith('SYNTHETIC_'):
                self.assertTrue(item['url'].startswith('https://fixtures.example/'))
            else:
                self.assertEqual(item['key'],'PRC_G24')
                self.assertTrue(item['url'].startswith('https://www.court.gov.cn/'))
            case=public_document_case(item)
            self.assertFalse(case['case_family']['origin_verified'])
            self.assertTrue(all(not a['original_verified'] for a in case['case_family']['cases'][0]['participant_actions']))
            self.assertTrue(case['offline_statutory_review'])
    def test_no_dossier_loader_bundled_in_release_suite(self):
        tests=list((ROOT/'tests').glob('test_*.py'))
        for p in tests:
            source=p.read_text(encoding='utf-8')
            self.assertNotIn('JWZ_'+'REAL_DOSSIER_INPUT',source)
            self.assertNotIn('JWZ_'+'CASE_INPUT',source)
            self.assertNotIn('google'+'-drive://',source)
    def test_explicit_schema_for_partial_and_full_source_integrity(self):
        path=ROOT/'schemas/evidence_to_terminal_provenance.schema.json'
        schema=json.loads(path.read_text())
        Draft202012Validator.check_schema(schema)
        self.assertIn('native_event_extraction_verified',schema['properties']['carriers']['items']['required'])

if __name__=='__main__':unittest.main()
