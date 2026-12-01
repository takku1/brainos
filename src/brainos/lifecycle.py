"""Compatibility shim: canonical location is brainos.ecology.lifecycle.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.ecology.lifecycle.
"""
import sys as _sys
from .ecology import lifecycle as _canonical
_sys.modules[__name__] = _canonical
