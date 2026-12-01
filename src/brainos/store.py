"""Compatibility shim: canonical location is brainos.kernel.store.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.kernel.store.
"""
import sys as _sys
from .kernel import store as _canonical
_sys.modules[__name__] = _canonical
