"""Compatibility shim: canonical location is brainos.ecology.seasons.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.ecology.seasons.
"""
import sys as _sys
from .ecology import seasons as _canonical
_sys.modules[__name__] = _canonical
