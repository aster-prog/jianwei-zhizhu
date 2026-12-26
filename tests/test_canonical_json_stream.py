"""Anonymous byte-conservation checks for bounded JSON provider fingerprints."""
import hashlib
import json
import unittest

from canonical_json_stream import fingerprint
import downstream_provider_trace as trace
import xiantian_conductor as xi


class CanonicalFingerprint(unittest.TestCase):
    def assertCanonical(self, value, default=str):
        raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), default=default).encode("utf-8")
        expected = hashlib.sha256(raw).hexdigest(), len(raw)
        self.assertEqual(fingerprint(value, default=default), expected)
        self.assertEqual(fingerprint(value, default=default, force_stream=True), expected)

    def test_nested_large_unicode_default_and_numeric_keys(self):
        rows = [{"actor": "匿名甲", "field": "制\n作\r者\x00\"\\🌊",
                 "seq": i, "conditions": {"valid": False, "result": None},
                 "amount": -0.0, "observed": (1, 2, 3)}
                for i in range(5000)]
        self.assertCanonical({"z": rows, "a:null}": [rows, payload_default()]})
        self.assertCanonical({3.5: rows, 0: [True, False], -1: "次"})
        self.assertCanonical({"unknown": {3, 5}}, default=trace._json_default)
        self.assertEqual(xi.digest(rows), fingerprint(rows)[0])

    def test_empty_scalar_and_control_character(self):
        for v in (None, float("inf"), float("nan"), [], {}, "", (),
                  {"\x00\n": "匿名", "": ([], {})}, [None,True,-7,0.2]):
            with self.subTest(v=v):
                self.assertCanonical(v)

    def test_cycles_and_invalid_json_keys_still_rejected(self):
        circular = []
        circular.append(circular)
        for v, kind in ((circular, ValueError), ({0: None, "a": None}, TypeError)):
            with self.subTest(kind=kind):
                with self.assertRaises(kind):
                    fingerprint(v, force_stream=True)
        mixed = {0: "注", "a": "匿名"}
        # Existing trace-specific mixed-map fallback remains deterministic.
        self.assertEqual(trace._digest(mixed), trace._digest(dict(reversed(list(mixed.items())))))

    def test_nested_change_invalidates_fingerprint(self):
        body = {"models": [{"states": [{"condition": 1, "source": "匿名"}]}]}
        old = fingerprint(body, force_stream=True)[0]
        body["models"][0]["states"][0]["condition"] = 0
        self.assertNotEqual(old, fingerprint(body, force_stream=True)[0])


def payload_default():
    return {"unknown": object.__name__}


class ModelReplay(unittest.TestCase):
    def test_complete_rebuild_matches_bounded_validation_and_tamper_fails(self):
        import os
        from pathlib import Path
        from unittest.mock import patch
        import live_engine as live

        case = json.loads((Path(__file__).resolve().parents[1] /
                           "examples/synthetic-case.json").read_text())
        case["docket_number"] = "（2026）甲01委赔监1号"
        with patch.dict(os.environ, {"JWZ_OFFICIAL_FETCH_MODE": "OFFLINE_EXPLICIT"}):
            result = live.run_unified_case(case)
        terminal = result["claimant_terminal_delivery"]
        data = terminal["xiantian_dynamic_conduction"]
        adapters = (("DOSSIER", live._ARCHIVE_RESPONSIBILITY), ("DOCKET", live._DOCKET_INTAKE))
        self.assertTrue(data["models"])
        rebuilt = xi.build(result, terminal, adapters, data["provider_schedule"])
        self.assertEqual(rebuilt, data)
        del rebuilt
        self.assertTrue(xi.validate(result, terminal, adapters))
        state = data["models"][0]["states"][0]
        for obj, key, bad in ((state["provider_trace"][0], "output_sha256", "tampered"),
                              (state, "code", -1)):
            with self.subTest(key=key):
                original = obj[key]
                obj[key] = bad
                try:
                    with self.assertRaisesRegex(AssertionError, "TAMPERED_OR_BRANCH_LOST"):
                        xi.validate(result, terminal, adapters)
                finally:
                    obj[key] = original
        self.assertTrue(xi.validate(result, terminal, adapters))
