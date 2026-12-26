"""Bounded-memory canonical JSON fingerprints, byte-identical to compact dumps.

The data contract remains ordinary JSON. Small values use the existing fast
one-shot encoder. For large plain JSON containers, split only on complete
container/item boundaries, still using the standard encoder for every bounded
fragment, with identical key sorting, Unicode and default conversion.
No hash-only equality is substituted for structural verification.
"""
import hashlib
import json

_LIMIT = 32768


def _cost(value, limit=_LIMIT):
    """Bounded traversal; the result is a scheduling cost, never a proof/hash."""
    pending = [iter((value,))]
    seen = 0
    while pending:
        for item in pending[-1]:
            seen += 1
            if isinstance(item, str):
                seen += len(item) // 64
            if seen >= limit:
                return limit
            if type(item) is dict:
                # Account for keys as well as values; no intermediate list.
                seen += len(item)
                if seen >= limit:
                    return limit
                pending.append(iter(item.values()))
                break
            if type(item) in (list, tuple):
                pending.append(iter(item))
                break
        else:
            pending.pop()
    return seen


def fingerprint(value, *, default=str, force_stream=False):
    """Return canonical compact SHA256 and UTF-8 byte length, with exact format."""
    kwargs = dict(ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=default)
    def dump(v):
        return json.dumps(v, **kwargs)
    if not force_stream and _cost(value) < _LIMIT:
        raw = dump(value).encode("utf-8")
        return hashlib.sha256(raw).hexdigest(), len(raw)
    sha = hashlib.sha256()
    size = 0
    active = set()

    def feed(text):
        nonlocal size
        payload = text.encode("utf-8")
        size += len(payload)
        sha.update(payload)

    def visit(v):
        # Nonstandard elements retain the built-in encoder's error/default
        # semantics. Only plain JSON containers are split, including tuples
        # which the standard encoder renders as arrays.
        if type(v) not in (dict, list, tuple):
            feed(dump(v))
            return
        if id(v) in active:
            raise ValueError("Circular reference detected")
        active.add(id(v))
        try:
            mapping = type(v) is dict
            feed("{" if mapping else "[")
            items = ((k, v[k]) for k in sorted(v)) if mapping else enumerate(v)
            batch = {} if mapping else []
            used = 0
            started = False

            def delim():
                nonlocal started
                if started:
                    feed(",")
                started = True

            def flush():
                nonlocal batch, used
                if batch:
                    delim()
                    # Remove only the surrounding braces/brackets: all inner
                    # formatting is produced by the standard compact encoder.
                    feed(dump(batch)[1:-1])
                    batch = {} if mapping else []
                    used = 0

            for k, item in items:
                cost = _cost(item)
                if mapping and isinstance(k, str):
                    cost += len(k) // 64 + 1
                if cost >= _LIMIT:
                    flush()
                    delim()
                    if mapping:
                        # Obtain the actual standard JSON key spelling,
                        # including control characters and legal numeric keys.
                        # Strip only leading '{' and fixed trailing 'null}'.
                        feed(dump({k: None})[1:-5])
                    visit(item)
                else:
                    if used + cost >= _LIMIT:
                        flush()
                    if mapping:
                        batch[k] = item
                    else:
                        batch.append(item)
                    used += cost
            flush()
            feed("}" if mapping else "]")
        finally:
            active.remove(id(v))

    visit(value)
    return sha.hexdigest(), size
