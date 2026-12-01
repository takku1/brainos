"""Compatibility shim: canonical location is brainos.cognition.goal0_seq.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.cognition.goal0_seq.
"""
import sys as _sys
from .cognition import goal0_seq as _canonical
_sys.modules[__name__] = _canonical
