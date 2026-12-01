"""Compatibility shim: canonical location is brainos.kernel.resources.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.kernel.resources.
"""
import sys as _sys
from .kernel import resources as _canonical
_sys.modules[__name__] = _canonical
