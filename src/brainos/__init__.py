"""BrainOS 2.0: trusted kernel + developmental ecology in one package.

Layout (docs/current/57-package-organization.md):
- brainos.kernel: contracts, store, authority, resources, development
- brainos.ecology: cell, medium, scheduler, lifecycle, nets, edges,
  gating, topology, valuation, complement, seasons, controls, forest,
  structure
- brainos.cognition: goal0_seq (governed cognitive loop)
- brainos.app: runtime (composition root)
- brainos.experiments: exp1a/1b/1bc/1br/1e/1f, exp_goal0*, goal0 (deprecated)

Flat module names (brainos.forest, brainos.store, ...) remain as
compatibility shims with identical module identity.
"""
from .runtime import Runtime

__all__ = ["Runtime"]
