"""Compatibility shim: canonical location is brainos.kernel.development.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.kernel.development.
"""
import sys as _sys
from .kernel import development as _canonical
_sys.modules[__name__] = _canonical
