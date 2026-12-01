"""Compatibility shim: canonical location is brainos.ecology.topology.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.ecology.topology.
"""
import sys as _sys
from .ecology import topology as _canonical
_sys.modules[__name__] = _canonical
