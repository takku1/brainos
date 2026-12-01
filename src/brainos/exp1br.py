"""Compatibility shim: canonical location is brainos.experiments.exp1br.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.experiments.exp1br.
"""
import sys as _sys
from .experiments import exp1br as _canonical
_sys.modules[__name__] = _canonical
