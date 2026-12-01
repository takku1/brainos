"""Compatibility shim: canonical location is brainos.experiments.exp_goal0.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.experiments.exp_goal0.
"""
import sys as _sys
from .experiments import exp_goal0 as _canonical
_sys.modules[__name__] = _canonical
