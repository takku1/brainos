"""Compatibility shim: canonical location is brainos.ecology.edges.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.ecology.edges.
"""
import sys as _sys
from .ecology import edges as _canonical
_sys.modules[__name__] = _canonical
