"""Deterministic helpers for preparing public Clash Royale datasets.

Class IDs are compacted after unsupported labels are removed. Validation
assignment is stable across machines and independent of file enumeration order.
"""
import hashlib

from royal_ai.opponent import canonical_card_for_unit


def build_class_map(names):
    """Return sorted canonical card keys, old-to-new IDs, and dropped labels."""
    pairs = []
    dropped = []
    seen = set()
    for old_id, raw in enumerate(names):
        key = canonical_card_for_unit(str(raw)) or canonical_card_for_unit(
            str(raw).replace("-", "_").replace(" ", "_")
        )
        if not key:
            dropped.append(str(raw))
            continue
        if key in seen:
            dropped.append(str(raw))
            continue
        seen.add(key)
        pairs.append((key, old_id))
    pairs.sort(key=lambda item: item[0])
    keys = [key for key, _ in pairs]
    remap = {old_id: new_id for new_id, (_, old_id) in enumerate(pairs)}
    return keys, remap, dropped


def split_for(sample_id):
    """Assign roughly one fifth of stable sample IDs to validation."""
    digest = hashlib.sha256(str(sample_id).encode("utf-8")).digest()
    return "val" if int.from_bytes(digest[:4], "big") % 5 == 0 else "train"
