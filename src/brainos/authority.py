"""Compatibility shim: canonical location is brainos.kernel.authority.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.kernel.authority.
"""
import sys as _sys
from .kernel import authority as _canonical
_sys.modules[__name__] = _canonical
