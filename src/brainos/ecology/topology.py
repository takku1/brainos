"""Topology: stable identity derivation and discovery bounds.

FIXED_GRAPH itself stays in edges.py as the experimental baseline.
Dynamic mode (E2) discovers pairs instead; this module holds the
shared derivation and budget constants so runners, tests, and future
neighborhood schemes use one definition. Forest re-exports every
name for backward compatibility.
"""
import hashlib

__all__ = ["edge_seed", "DISCOVERY_PER_CYCLE", "RETIRE_STREAK"]

# Dynamic discovery bounds (E2): at most this many new pairs proposed
# per cycle; a candidate retired after this many consecutive dormant
# verdicts. Discovery has no separate budget: each candidate pays the
# same reserve-then-charge price as any other edge candidate.
DISCOVERY_PER_CYCLE = 4
RETIRE_STREAK = 3


def edge_seed(seed, edge_id):
    """Stable edge-init derivation across interpreter processes.

    The old code used the salted builtin hash() over (seed, edge_id),
    so the same seed initialized different edges under different
    PYTHONHASHSEED values. This derivation is stable by construction.
    """
    return int(hashlib.sha256(("%s:%s" % (seed, edge_id)).encode())
               .hexdigest(), 16) % (2 ** 31)
