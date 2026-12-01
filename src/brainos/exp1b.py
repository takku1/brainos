"""Compatibility shim: canonical location is brainos.experiments.exp1b.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.experiments.exp1b.
"""
import sys as _sys
from .experiments import exp1b as _canonical
_sys.modules[__name__] = _canonical
