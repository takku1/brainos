"""Shared imports and helpers for the observatory engine package.

Re-exports the dependency surface the Engine mixins use so each
mixin module sees exactly what the monolith saw.
"""
import argparse
import json
import math
import queue
import sqlite3
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

# sys.path and provenance are established by observatory_server
# before this package is imported.

from brainos.kernel.authority import Authority, Scope  # noqa: E402
from brainos.ecology.complement import (complementarity_index,  # noqa: E402
                                differentiation_index, error_report,
                                pearson)
from brainos.ecology.controls import ENVS  # noqa: E402
from brainos.ecology.edges import EdgeAdapter  # noqa: E402
from brainos.ecology.nets import TinyNet  # noqa: E402
from brainos.ecology.forest import Forest, edge_seed  # noqa: E402
from brainos.kernel.resources import Budgets  # noqa: E402
from brainos.ecology.seasons import QUAL_SEEDS, Seasons  # noqa: E402
from brainos.kernel.store import Store  # noqa: E402

import intent0_env as ienv  # noqa: E402  (demo-local, side-effect free)
import telemetry as T  # noqa: E402  (demo-local telemetry overhaul)
import cyber as CY  # noqa: E402  (demo-only SOC translation)
import operational as OPV  # noqa: E402  (per-cell record wording, doc 72)
from cyber_env import CyberSeasons  # noqa: E402  (demo-only scenario)
from division import DivisionController  # noqa: E402  (demo-only)
import tasks as TSK  # noqa: E402  (demo-only task learning)
from creation import CreationController  # noqa: E402  (demo-only)
from devops import OPERATIONS as DEVOP_CATALOGUE, DevOps  # noqa: E402
from population_cap import AdaptiveCap  # noqa: E402  (demo-only)

class IntentService:
    """Intent-0 service demand as a Forest seasons duck-type.

    Regimes rotate which demand drivers matter, so a predictor that
    was useful can go stale mid-run. Training blocks come from the
    same deterministic streams as the live demand ticks.
    """
    name = "intent"

    def schedule(self):
        return list(ienv.TRAIN_SCHEDULE)

    def train_block(self, regime, seed, salt=0):
        return ienv.train_block(regime, seed, salt=salt)


ENVIRONMENTS = {"seasons": Seasons}
ENVIRONMENTS.update(ENVS)
ENVIRONMENTS["intent"] = IntentService
ENVIRONMENTS["cyber"] = CyberSeasons  # demo-only SOC scenario
EDGE_MODES = ("none", "fixed", "learned", "dynamic")
DEVELOPMENT_MODES = ("measured", "legacy")
INTEGRATION_PROFILES = {
    'minimal-origin-v1': dict(nets=1, env='cyber', cyber_mode='procedural',
                              development='measured', edge_mode='dynamic',
                              growth=False, activity_profile='serial', domain_research=True),
}


def check_integration_profile(name, configuration):
    """Validate composition metadata without activating any mechanism."""
    if name is None:
        return
    from brainos.kernel.contracts import Refused
    if not isinstance(name, str) or name not in INTEGRATION_PROFILES:
        raise Refused('unknown integration profile')
    differences = [key for key, expected in INTEGRATION_PROFILES[name].items()
                   if (configuration.get(key) != expected
                       or type(configuration.get(key)) is not type(expected))]
    if differences:
        raise Refused('incompatible integration profile: ' + ', '.join(differences))

HISTORY_CAP = 1200
# Per-cycle resource categories (training budget unless noted):
# cell training, edge messages/evidence, structural development
# windows, and the separate measurement budget.
BURN_KEYS = ("cell_train", "edge_total", "development", "measured")
PROBE_REFRESH = 8          # visits before an unchanged cell is re-probed anyway


def _guard_seed(seed):
    if seed in QUAL_SEEDS:
        raise ValueError("QUAL seed sealed: refused in the observatory")


def _clean(o):
    """Replace non-finite floats with None, recursively.

    Checkpoints must never carry Infinity/NaN: Python's json writes
    them as bare Infinity tokens (invalid JSON, read back as inf),
    which then poisons every future snapshot serialization. The
    frontend already renders null as 'not visited' / skips it.
    """
    if isinstance(o, float) and (o != o or o in (float("inf"), float("-inf"))):
        return None
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    return o


def _finite_or_none(v):
    """Boundary mapping: the engine's inf sentinel for 'unevaluated'
    must never reach JSON or the browser. Finite stays, everything
    else becomes explicit unknown (None)."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)) and math.isfinite(v):
        return v
    return None


def _num(v, default=0.0):
    """Restore helper: coerce to finite float, falling back to default.
    Keeps engine-internal sentinels (e.g. inf probe) out of restored
    state confusion -- the boundary mapper turns them into None."""
    if isinstance(v, bool):
        return default
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    return f if math.isfinite(f) else default


def _int(v, default=0):
    if isinstance(v, bool):
        return default
    try:
        return int(v)
    except (TypeError, ValueError):
        return default
