"""Compatibility shim: canonical location is brainos.ecology.cell.

Kept so historical imports (tests, runners, frozen evidence
scripts) keep working with identical module/class identity.
New code should import from brainos.ecology.cell.
"""
import sys as _sys
from .ecology import cell as _canonical
_sys.modules[__name__] = _canonical
