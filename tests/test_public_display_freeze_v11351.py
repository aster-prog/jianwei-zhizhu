"""Never overwrite public display fields while updating the engine core."""
import json,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1]
class FrozenPublicMetadata(unittest.TestCase):
    def test_frozen_interface_and_two_manifests(self):
        frozen=json.loads((R/'rules/public_facing_metadata_frozen.json').read_text())
        root=json.loads((R/'plugin.json').read_text())
        overlay=json.loads((R/'.codex-plugin/plugin.json').read_text())
        self.assertEqual(root['description'],frozen['shortDescription'])
        self.assertEqual(overlay['description'],frozen['shortDescription'])
        self.assertEqual(root['extensions']['com.openai']['interface'],frozen)
        self.assertEqual(overlay['interface'],frozen)
        self.assertEqual(root['version'],overlay['version'])
if __name__=='__main__':unittest.main()
