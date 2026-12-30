"""Offline integration and corruption tests. All inputs are synthetic."""
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import branch_receipts as receipts
import branch_replay
import live_engine

ROOT = Path(__file__).resolve().parents[1]


def envelope(event):
    raw = json.dumps(event, ensure_ascii=False)
    return raw.encode(), hashlib.sha256(raw.encode()).hexdigest()


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = json.loads((ROOT / "examples/synthetic-receipt.json").read_text())
        cls.result = live_engine.run_unified_case(cls.case, review_branches=True)
        cls.review = cls.result["branch_review"]
        cls.native = cls.result["claimant_terminal_delivery"]["xiantian_dynamic_conduction"]
        cls.proof = next(b["proof_request"] for b in cls.review["branches"]
                         if len(b.get("proof_request", {}).get("items", [])) > 1)
        keys = [i["item"] for i in cls.proof["items"]]
        cls.request = dict(schema=receipts.FORMAT, id="req", request="req", task=cls.proof["binding"],
                           page="1", root="first", exposed="2025-03-01T12:00:00+08:00",
                           requested=keys, addressed=[], declined=[])
        cls.reply = dict(cls.request, id="answer", requested=[], root="other", addressed=keys[:1],
                         exposed="2025-03-01T12:01:00+08:00")

    def test_inventory_and_no_inference(self):
        rows = self.review["branches"]
        self.assertEqual(self.review["counts"], dict(MATERIAL_ONLY=278, UNKNOWN=43,
                                                     CONDITIONAL_CHANGE=83, BOUND_NO_CHANGE=2))
        self.assertEqual({b["id"] for b in rows}, {i["branch_id"] for i in self.native["branch_inventory"]})
        self.assertEqual(self.review["proof_request_changes"]["items"], {"UNKNOWN": 674})
        self.assertEqual(self.review["proof_request_changes"]["eligible"], 248)
        self.assertIsNone(self.review["decision"])
        self.assertIs(self.review["formal_coverage_verified"], False)

    def test_real_entry_reply_has_no_effect_on_ledger_or_original_branches(self):
        packets = list(map(envelope, (self.request, self.reply)))
        result = live_engine.run_unified_case(self.case, proof_receipts=packets)
        self.assertEqual(result["origin_master_action_ledger"], self.result["origin_master_action_ledger"])
        self.assertEqual(result["claimant_terminal_delivery"]["user_decision_delivery"],
                         self.result["claimant_terminal_delivery"]["user_decision_delivery"])
        report = result["branch_review"]["proof_request_changes"]
        self.assertEqual((report["branches"], report["events"], report["items"]["COMPARE"]), (1, 2, 1))
        self.assertIsNone(report["legal_conclusions"])

    def simulate(self, *events):
        return receipts.delivery(self.proof["task"], [(e, envelope(e)[1]) for e in events])

    def test_pending_and_refusal(self):
        self.assertEqual(self.simulate(self.request)["items"][0]["state"], "PENDING")
        refusal = dict(self.reply, declined=self.reply["addressed"], addressed=[])
        self.assertEqual(self.simulate(self.request, refusal)["items"][0]["state"], "DECLINED")

    def test_conflict_and_same_root_copies(self):
        copy = dict(self.reply, id="copy")
        refusal = dict(copy, id="refusal", declined=copy["addressed"], addressed=[])
        out = self.simulate(self.request, self.reply, copy, refusal)
        self.assertEqual(out["items"][0]["state"], "CONFLICT")
        self.assertEqual(out["items"][0]["response_roots"], ["other"])
        self.assertEqual(len(out["history"]), 4)
        self.assertIsNone(out["legal_effect"])

    def test_wrong_scope_or_time(self):
        for edits in (dict(exposed="2025-03-01T03:59:00Z"), dict(exposed="2025-03-01T13:00"),
                      dict(task="0"*64), dict(root="first"), dict(request="elsewhere"),
                      dict(declined=self.reply["addressed"]), dict(addressed=["unknown"]), dict(addressed=[])):
            with self.subTest(edits=edits), self.assertRaises(ValueError):
                self.simulate(self.request, dict(self.reply, **edits))
        with self.assertRaises(ValueError):
            self.simulate(dict(self.request, exposed="2024-12-31T23:59:00Z"))

    def test_duplicate_receipt_and_unknown_task(self):
        for events in ((self.request, self.request), (dict(self.request, task="0"*64),)):
            with self.assertRaises(ValueError):
                receipts.attach(dict(branches=[]), {}, list(map(envelope, events)))

    def test_packet_integrity(self):
        raw, digest = envelope(self.request)
        packets = receipts.parse_packets(json.dumps([dict(raw=raw.decode(), sha256=digest)]).encode())
        self.assertEqual(receipts.record(*packets[0]), self.request)
        with self.assertRaises(ValueError):
            receipts.record(raw + b" ", digest)
        with self.assertRaises(ValueError):
            receipts.parse_packets(b'[{"raw":"x","raw":"y","sha256":""}]')
        with self.assertRaises(ValueError):
            receipts.parse_packets(b'[]')

    def test_reject_changed_transition(self):
        edge = self.native["models"][0]["transitions"][0]
        with patch.dict(edge, option_sha256="0"*64), self.assertRaises(ValueError):
            branch_replay.replay(self.result)

    def test_reject_incomplete_projection(self):
        index = self.native["downstream_route_delivery_index"]
        row = next(r for r in index["rows"] if r.get("projected_condition"))
        with patch.dict(row, projected_condition=None), self.assertRaises(ValueError):
            branch_replay.replay(self.result)

    def test_missing_or_duplicate_branch(self):
        index = self.native["downstream_route_delivery_index"]
        rows = index["rows"]
        for replacement in (rows[1:], rows + rows[:1]):
            with patch.dict(index, rows=replacement), self.assertRaises(ValueError):
                branch_replay.replay(self.result)

    def test_unverified_inputs(self):
        case = {"claim": "合成核查", "documents": [{"doc_id": "S", "mime_type": "image/png", "file_uri": "opaque://scan"}]}
        self.assertEqual(live_engine.run_unified_case(case, review_branches=True)["branch_review"]["status"],
                         "NO_VERIFIED_TASKS")
        with self.assertRaises(ValueError):
            live_engine.run_unified_case(case, proof_receipts=[envelope(self.request)])
