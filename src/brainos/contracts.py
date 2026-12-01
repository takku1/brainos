"""Compatibility shim: canonical location is brainos.kernel.contracts.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.kernel.contracts.
"""
import sys as _sys
from .kernel import contracts as _canonical
_sys.modules[__name__] = _canonical
