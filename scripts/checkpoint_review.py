"""Offline, read-only adapter preflight. Never imports a model or starts training."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import unicodedata

PATTERNS = {
    "identity": r"(?<![0-9])[1-9]\d{5}(?:19|20)\d{9}[0-9Xx](?![0-9])",
    "phone": r"(?<![0-9])1[3-9]\d{9}(?![0-9])",
    "email": r"[A-Za-z0-9_.+-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}",
    "credential": r"-{5}BEGIN [A-Z ]*PRIVATE KEY-{5}|ya29[.][\w.-]{8,}|4/0A[b-z][\w-]{12,}|"
                  r"AIza[A-Za-z0-9_-]{35}|gh[pous]_[A-Za-z0-9]{24,}|Bearer +[\w.-]{16,}",
}
TEXT = {k: re.compile(v) for k, v in PATTERNS.items()}
HEX = re.compile(r"(?<![0-9a-fA-F])(?:[A-Fa-f0-9]{64}|[A-Fa-f0-9]{40}|[A-Fa-f0-9]{32})(?![0-9a-fA-F])")
ASCII_RUN = re.compile(rb"[ -~]{6,}")
HIDDEN = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")
ESCAPED = re.compile(r"\\u([a-fA-F0-9]{4})")


def findings(text):
    text = ESCAPED.sub(lambda m: chr(int(m[1], 16)), text)
    text = HIDDEN.sub("", unicodedata.normalize("NFKC", text))
    result = Counter()
    for key in ("email", "credential"):
        if key == "email" and "@" not in text:
            continue
        result.update(key for _ in TEXT[key].finditer(text))
    text = HEX.sub(lambda m: " " if re.search(r"[a-fA-F]", m[0]) else m[0], text)
    for key in ("identity", "phone"):
        result.update(key for _ in TEXT[key].finditer(text))
    return result


def adapter_shapes():
    return {
        f"base_model.model.model.layers.{layer}.self_attn.{name}_proj.lora_{side}.weight":
        [64, 5120] if side == "A" else [1024 if name in ("k", "v") else 5120, 64]
        for layer in range(48) for name in ("q", "k", "v", "o") for side in "AB"
    }


def binary_findings(stream, h):
    counts = Counter()
    pending = bytearray()
    printable = bytes(range(32, 127))
    while block := stream.read(4 * 1024**2):
        h.update(block)
        cut = len(block.rstrip(printable))
        if len(pending) + (cut or len(block)) > 16 * 1024**2:
            raise ValueError("oversized printable run")
        if not cut:
            pending.extend(block)
            continue
        pending.extend(block[:cut])
        for match in ASCII_RUN.finditer(pending):
            if len(match[0]) >= 10 or b"@" in match[0]:
                counts.update(findings(match[0].decode("ascii")))
        pending = bytearray(block[cut:])
    counts.update(findings(pending.decode("ascii")))
    return counts


WEIGHTS = "adapter_model.safetensors"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), "duplicate field")
    return data


def read(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 4 * 1024**2,
            "missing, linked or oversized receipt")
    return path.read_bytes()


def pin(raw):
    return hashlib.sha256(raw).hexdigest()


def inspect_layout(stream, size):
    length = int.from_bytes(stream.read(8), "little")
    require(0 < length <= 4 * 1024**2, "invalid header length")
    header = json.loads(stream.read(length).decode("utf-8"), object_pairs_hook=unique)
    require(type(header) is dict and header.pop("__metadata__", {}) in ({}, {"format": "pt"}), "metadata")
    shapes = adapter_shapes()
    require(header.keys() == shapes.keys(), "tensor inventory")
    ranges = []
    for name, shape in shapes.items():
        row = header[name]
        width = {"BF16": 2, "F16": 2, "F32": 4}.get(row["dtype"])
        start, end = row["data_offsets"]
        require(width and row["shape"] == shape and all(type(i) is int for i in row["shape"])
                and type(start) is type(end) is int and end - start == width * shape[0] * shape[1],
                "invalid tensor")
        ranges.append((start, end))
    cursor = 0
    for start, end in sorted(ranges):
        require(start == cursor, "gap or overlap")
        cursor = end
    require(8 + length + cursor == size, "truncated or trailing data")
    return len(shapes)


def scan_adapter(file, expected):
    require(file.is_file() and not file.is_symlink(), "missing or linked adapter")
    h = hashlib.sha256()
    with file.open("rb") as stream:
        count = inspect_layout(stream, file.stat().st_size)
        stream.seek(0)
        hits = binary_findings(stream, h)
    require(h.hexdigest() == expected, "adapter digest mismatch")
    return dict(total=1, reviewed=1, findings=sum(hits.values()), counts=dict(hits),
                candidate_sha256=expected, tensors=count, scope="SAFETENSORS_LAYOUT_AND_ASCII_ONLY")


def verify_chain(root, tip):
    """Verify the named tip and every recorded ancestor. Never alter checkpoints."""
    require(root.is_dir() and not root.is_symlink(), "missing or linked root")
    seen = set()
    reviewed = 0
    identity = None
    while True:
        require(type(tip) is dict and set(tip) == {"batch", "run", "done", "privacy"}
                and all(type(v) is str and re.fullmatch("[0-9a-f]{64}", v) for v in tip.values()),
                "invalid tip")
        require(tip["batch"] not in seen, "cycle in ancestry")
        seen.add(tip["batch"])
        batch = root / tip["batch"]
        run = batch / tip["run"]
        require(not batch.is_symlink() and not run.is_symlink(), "linked batch or run")
        inputs = read(batch / "batch.json")
        config = read(run / "run.json")
        require(pin(inputs) == tip["batch"] and pin(config) == tip["run"], "parent digest mismatch")
        meta = json.loads(inputs, object_pairs_hook=unique)
        settings = json.loads(config, object_pairs_hook=unique)
        require(settings["batch"] == tip["batch"] and settings["scope"] == meta["scope"], "wrong run")
        current = ([meta[k] for k in ("scope", "parents", "generated", "isolation")],
                   [settings[k] for k in ("model", "revision", "adapter")])
        require(identity is None or current == identity, "changed lineage")
        identity = current
        previous = tip["run"]
        offset = 0
        paths = sorted(run.glob("sft-*"))
        require(paths, "empty checkpoint chain")
        for path in paths:
            hold = path / "privacy.hold.json"
            require(path.is_dir() and not path.is_symlink() and not hold.is_symlink() and not hold.exists(),
                    "quarantined or linked checkpoint")
            raw = read(path / "done.json")
            require(read(path / "done.sha256") == pin(raw).encode(), "checkpoint digest mismatch")
            row = json.loads(raw, object_pairs_hook=unique)
            require(row["parent_sha256"] == previous and row["stage"] == "sft" and type(row["epoch"]) is int
                    and row["epoch"] == 0 and type(row["offset"]) is int and offset < row["offset"]
                    and re.fullmatch(f'sft-000-{row["offset"]:07}-[0-9]+', path.name), "broken checkpoint chain")
            actual = scan_adapter(path / WEIGHTS, row["files"][WEIGHTS])
            require(type(actual["findings"]) is int and actual["findings"] == 0, "adapter privacy findings")
            receipt = read(path / "privacy.json")
            recorded = json.loads(receipt, object_pairs_hook=unique)
            require(json.dumps(recorded, sort_keys=True) == json.dumps(actual, sort_keys=True), "stale privacy report")
            previous, offset = pin(raw), row["offset"]
            reviewed += 1
        require(type(meta["count"]) is int and offset == meta["count"] and previous == tip["done"]
                and pin(receipt) == tip["privacy"], "incomplete batch")
        if "parent" not in meta:
            break
        tip = meta["parent"]
    return dict(status="CHECKED", batches=len(seen), checkpoints=reviewed, training_authorized=False,
                scope="ADAPTER_LAYOUT_ASCII_AND_RECEIPT_CHAIN_ONLY")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--tip", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = verify_chain(args.root, json.loads(read(args.tip), object_pairs_hook=unique))
    except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError, RecursionError):
        print(json.dumps(dict(status="HOLD", training_authorized=False)))
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
