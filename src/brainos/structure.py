"""Compatibility shim: canonical location is brainos.ecology.structure.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.ecology.structure.
"""
import sys as _sys
from .ecology import structure as _canonical
_sys.modules[__name__] = _canonical
