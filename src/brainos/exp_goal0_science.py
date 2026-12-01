"""Compatibility shim: canonical location is brainos.experiments.exp_goal0_science.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.experiments.exp_goal0_science.
"""
import sys as _sys
from .experiments import exp_goal0_science as _canonical
_sys.modules[__name__] = _canonical
