"""Offline checks for the pinned Concordia and ACHIX files and their public APIs."""
from hashlib import sha1, sha256
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

from achix.diagnosticity import rank_diagnostic_evidence
from achix.evidence import EvidenceGrade, EvidenceItem
from achix.hypotheses import Hypothesis
from achix.matrix import ACHMatrix, Consistency
from concordia_document import Document
import concordia_questions as questions


class UpstreamComponents(unittest.TestCase):
    def test_pinned_originals_licenses_and_excerpt(self):
        raw = (ROOT / 'third_party/perspective_sources.json').read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),
                         '487e99cac72d53b20366c701afb06abc241373c0fa4c3bafb65d2e831090206c')
        manifest = json.loads(raw)
        for path, data in manifest['local_only'].items():
            self.assertEqual(sha256((ROOT / path).read_bytes()).hexdigest(), data['sha256'])
        for name, source in manifest['sources'].items():
            self.assertIn(f'third_party/{name}-LICENSE.txt', source['files'])
            prefix = f"https://github.com/{source['repository']}/blob/{source['commit']}/"
            for path, data in source['files'].items():
                with self.subTest(path=path):
                    content = (ROOT / path).read_bytes()
                    self.assertEqual(data['url'], prefix + data['path'])
                    self.assertEqual(sha256(content).hexdigest(), data['sha256'])
                    if data['mode'] == 'verbatim':
                        git_object = f'blob {len(content)}\0'.encode() + content
                        self.assertEqual(sha1(git_object, usedforsecurity=False).hexdigest(),
                                         data['git_blob'])
                    else:
                        self.assertEqual(path, 'scripts/concordia_questions.py')
                        self.assertIn(source['copyright'].encode(), content)
                        self.assertIn(b'Modified by', content)
                        excerpt = content[content.index(b'SITUATION_PERCEPTION_QUESTION ='):]
                        self.assertEqual(sha256(excerpt).hexdigest(), data['excerpt_sha256'])

    def test_question_scope(self):
        exported = {key for key in vars(questions) if key.isupper()}
        self.assertEqual(exported, {'SITUATION_PERCEPTION_QUESTION',
                                    'PERSON_BY_SITUATION_QUESTION', 'AVAILABLE_OPTIONS_QUESTION',
                                    'BEST_OPTION_PERCEPTION_QUESTION'})
        for key in exported:
            self.assertIn('甲', getattr(questions, key).format(agent_name='甲'))

    def test_shared_observation_and_unknown_do_not_distinguish_explanations(self):
        doc = Document()
        doc.append('request', tags=['甲', '乙'])
        doc.append('private_note', tags=['乙'])
        doc.append('unclear', tags=['甲'])
        doc.append('reply', tags=['甲', 'later'])
        hypotheses = [Hypothesis('H1', '等待批准'), Hypothesis('H2', '主动推迟')]
        for exclude, expected in [(['later'], []), ([], ['reply'])]:
            visible = [c.text for c in doc.view(include_tags=['甲'], exclude_tags=exclude)]
            self.assertEqual(visible, ['request', 'unclear'] + expected)
            m = ACHMatrix(hypotheses, [EvidenceItem(k, k, EvidenceGrade.OBSERVED)
                                      for k in visible])
            for key in visible:
                values = {'request': '++', 'unclear': '+?', 'reply': '+-'}[key]
                for h, value in zip(hypotheses, values):
                    m.set(key, h.id, Consistency(value))
            distinguishing = [key for key, score in rank_diagnostic_evidence(m) if score > 0]
            self.assertEqual(distinguishing, expected)
            self.assertEqual([cell.evidence_id for cell in m.contradictions('H2')], expected)


if __name__ == '__main__':
    unittest.main()
