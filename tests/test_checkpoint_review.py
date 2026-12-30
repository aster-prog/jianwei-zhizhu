"""Read-only tests on tiny in-memory data. No trained weights are used."""
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import checkpoint_review as check


def data(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def fixture(root, parent=None, marker=None):
    batch = dict(scope="synthetic", count=1, parents="x", generated="y", isolation="z")
    if parent:
        batch["parent"] = parent
    batch_id = check.pin(data(batch))
    config = dict(scope=batch["scope"], model="fixture", revision="1", adapter="fixture", batch=batch_id)
    run_id = check.pin(data(config))
    folder = root / batch_id / run_id / "sft-000-0000001-1"
    folder.mkdir(parents=True)
    (folder.parent.parent / "batch.json").write_bytes(data(batch))
    (folder.parent / "run.json").write_bytes(data(config))
    header = data({"a": dict(dtype="F16", shape=[2, 2], data_offsets=[0, 8])})
    payload = len(header).to_bytes(8, "little") + header + (marker or bytes(8))
    digest = check.pin(payload)
    (folder / check.WEIGHTS).write_bytes(payload)
    raw = data(dict(stage="sft", epoch=0, offset=1, parent_sha256=run_id, files={check.WEIGHTS: digest}))
    (folder / "done.json").write_bytes(raw)
    (folder / "done.sha256").write_text(check.pin(raw))
    report = data(dict(total=1, reviewed=1, findings=0, counts={}, candidate_sha256=digest,
                       tensors=1, scope="SAFETENSORS_LAYOUT_AND_ASCII_ONLY"))
    (folder / "privacy.json").write_bytes(report)
    return dict(batch=batch_id, run=run_id, done=check.pin(raw), privacy=check.pin(report)), folder


class Checkpoints(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        shape = patch.object(check, "adapter_shapes", return_value={"a": [2, 2]})
        shape.start()
        self.addCleanup(shape.stop)

    def test_clean_chain_never_authorizes_training(self):
        older, _ = fixture(self.root)
        tip, _ = fixture(self.root, older)
        report = check.verify_chain(self.root, tip)
        self.assertEqual((report["batches"], report["checkpoints"]), (2, 2))
        self.assertFalse(report["training_authorized"])

    def test_quarantined_parent(self):
        older, folder = fixture(self.root)
        tip, _ = fixture(self.root, older)
        (folder / "privacy.hold.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "quarantined"):
            check.verify_chain(self.root, tip)

    def test_stale_zero_findings_cannot_override_scan(self):
        older, _ = fixture(self.root, marker=b"\0a" + b"@" + b"x.zz\0")
        tip, _ = fixture(self.root, older)
        with self.assertRaisesRegex(ValueError, "privacy findings"):
            check.verify_chain(self.root, tip)

    def test_missing_receipt_and_changed_weights(self):
        tip, folder = fixture(self.root)
        report = folder / "privacy.json"
        report.unlink()
        with self.assertRaises(ValueError):
            check.verify_chain(self.root, tip)
        report.write_text("{}")
        with self.assertRaisesRegex(ValueError, "stale"):
            check.verify_chain(self.root, tip)
        adapter = folder / check.WEIGHTS
        adapter.write_bytes(adapter.read_bytes()[:-1] + b"x")
        with self.assertRaisesRegex(ValueError, "digest"):
            check.verify_chain(self.root, tip)

    def test_corrupt_parent_or_tip(self):
        tip, folder = fixture(self.root)
        for key in tuple(tip):
            with self.subTest(key=key), self.assertRaises(ValueError):
                check.verify_chain(self.root, dict(tip, **{key: "0"*64}))
        (folder / "done.sha256").write_text("0"*64)
        with self.assertRaises(ValueError):
            check.verify_chain(self.root, tip)

    def test_truncation_and_link(self):
        tip, folder = fixture(self.root)
        adapter = folder / check.WEIGHTS
        new_path = folder / "copy"
        adapter.rename(new_path)
        adapter.symlink_to(new_path)
        with self.assertRaisesRegex(ValueError, "linked"):
            check.verify_chain(self.root, tip)
        adapter.unlink()
        adapter.write_bytes(new_path.read_bytes()[:-1])
        with self.assertRaisesRegex(ValueError, "truncated"):
            check.verify_chain(self.root, tip)

    def test_block_boundary_and_digest(self):
        fake = b"a" + b"@" + b"x.zz"
        for shift in (0, 2, 6):
            buf = bytes(4 * 1024**2 - shift) + fake + bytes(2)
            digest = hashlib.sha256()
            self.assertEqual(check.binary_findings(io.BytesIO(buf), digest), {"email": 1})
            self.assertEqual(digest.hexdigest(), check.pin(buf))

    def test_normalization(self):
        self.assertEqual(check.findings("a" + "\\u0040" + "x.\u200bzz"), {"email": 1})
